#!/usr/bin/env python3
"""fab_mutants.py: planted-fault proof for check_fab.py. Python standard library only.

    fab_mutants.py [OUT_DIR] [--scratch DIR] [--placement placement.json]

Copies the files of OUT_DIR (default kicad/fab/out/; its top-level files: the zip, the loose Gerbers and drill files,
board_facts.json) into one folder per fault under the scratch folder, plants ONE fault per copy INSIDE THE ZIP (and in
the loose copy of the same file, so the two still agree), runs check_fab.py on each, and requires:
  - the unmodified copy passes (exit 0);
  - every faulty copy fails (exit 1) AND the check named for that fault is among the failed ones.
OUT_DIR itself is only read. Exit 0 only if all of that holds.
"""
import argparse
import concurrent.futures
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "out")
# Scratch copies go to the system temp folder, or --scratch.
DEFAULT_SCRATCH = tempfile.gettempdir()
BOARD = os.path.normpath(os.path.join(HERE, "..", "magicmillipod_b6.kicad_pcb"))
DEFAULT_PLACEMENT = os.path.normpath(os.path.join(HERE, "..", "..", "design", "placement.json"))


def member(m, suffix):
    hits = [k for k in m if k.endswith(suffix)]
    if len(hits) != 1:
        raise RuntimeError("expected one zip member ending %s, found %s" % (suffix, hits))
    return hits[0]


def text(m, suffix):
    k = member(m, suffix)
    return k, m[k].decode("ascii")


def lines_of(s):
    return s.split("\n")


# ---- Excellon helpers ------------------------------------------------------------------------------------------

def drill_tools(s):
    """{tool number: (dia, attr)} from the header."""
    tools, pending = {}, None
    for ln in lines_of(s):
        m = re.match(r";\s*#@!\s*TA\.AperFunction,(.*)$", ln)
        if m:
            pending = m.group(1)
        m = re.match(r"T(\d+)C([\d.]+)$", ln.strip())
        if m:
            tools[int(m.group(1))] = (float(m.group(2)), pending or "")
            pending = None
        if ln.strip() == "%":
            break
    return tools


def body_start(lines):
    return lines.index("%") + 1


def first_hit_of_tool(lines, tool):
    """Index of the first plain hit line after the body's select of `tool`."""
    start = body_start(lines)
    cur = None
    for i in range(start, len(lines)):
        ln = lines[i].strip()
        m = re.match(r"T(\d+)$", ln)
        if m:
            cur = int(m.group(1))
            continue
        if cur == tool and re.match(r"X[-\d.]+Y[-\d.]+$", ln):
            return i
    raise RuntimeError("tool T%d has no hit" % tool)


def mut_pth_hit_deleted(m):
    k, s = text(m, "-PTH.drl")
    tools = drill_tools(s)
    L = lines_of(s)
    for t in sorted(t for t, (d, a) in tools.items() if "ComponentDrill" in a):
        try:
            i = first_hit_of_tool(L, t)   # the slot tool has no plain hit: take the next tool
            break
        except RuntimeError:
            continue
    gone = L.pop(i)
    m[k] = "\n".join(L).encode()
    return "deleted pad hole %s (T%d) from the PTH file" % (gone.strip(), t)


def mut_via_hit_deleted(m):
    k, s = text(m, "-PTH.drl")
    tools = drill_tools(s)
    vt = [t for t, (d, a) in tools.items() if "ViaDrill" in a]
    if not vt:
        raise RuntimeError("no via tool")
    L = lines_of(s)
    i = first_hit_of_tool(L, vt[0])
    gone = L.pop(i)
    m[k] = "\n".join(L).encode()
    return "deleted via hole %s from the PTH file" % gone.strip()


def _shift_excellon(s, dx):
    out = []
    for ln in lines_of(s):
        mm = re.match(r"^(G0[01])?X([-\d.]+)(.*)$", ln)
        if mm and not ln.startswith(";"):
            v = ("%.3f" % (float(mm.group(2)) + dx)).rstrip("0")
            ln = "%sX%s%s" % (mm.group(1) or "", v + "0" if v.endswith(".") else v, mm.group(3))
        out.append(ln)
    return "\n".join(out)


def mut_drill_offset_1mm(m):
    k, s = text(m, "-PTH.drl")
    m[k] = _shift_excellon(s, 1.0).encode()
    return "every X in the PTH file moved +1.000 mm"


def mut_hole_shrunk(m):
    k, s = text(m, "-PTH.drl")
    tools = drill_tools(s)
    comp = sorted((d, t) for t, (d, a) in tools.items() if "ComponentDrill" in a)
    big = [(d, t) for (d, t) in comp if d >= 1.0][0]
    small = max((d, t) for (d, t) in comp if d < big[0])
    L = lines_of(s)
    i = first_hit_of_tool(L, big[1])
    hit = L.pop(i)
    j = L.index("M30")
    L[j:j] = ["T%d" % small[1], hit]
    m[k] = "\n".join(L).encode()
    return "hole %s moved from T%d (%.3f) to T%d (%.3f)" % (hit.strip(), big[1], big[0], small[1], small[0])


def mut_slot_to_round(m):
    k, s = text(m, "-PTH.drl")
    L = lines_of(s)
    for i, ln in enumerate(L):
        g = re.match(r"G00X([-\d.]+)Y([-\d.]+)$", ln.strip())
        if g and L[i + 1].strip() == "M15":
            e = re.match(r"G01X([-\d.]+)Y([-\d.]+)$", L[i + 2].strip())
            assert e and L[i + 3].strip() == "M16" and L[i + 4].strip() == "G05"
            x = (float(g.group(1)) + float(e.group(1))) / 2
            y = (float(g.group(2)) + float(e.group(2))) / 2
            L[i:i + 5] = ["X%gY%g" % (x, y)]
            m[k] = "\n".join(L).encode()
            return "routed slot at (%g, %g) replaced by a round hit of the same tool" % (x, -y)
    raise RuntimeError("no routed slot found")


def mut_slot_shortened(m):
    k, s = text(m, "-PTH.drl")
    L = lines_of(s)
    for i, ln in enumerate(L):
        g = re.match(r"G00X([-\d.]+)Y([-\d.]+)$", ln.strip())
        if g and L[i + 1].strip() == "M15":
            e = re.match(r"G01X([-\d.]+)Y([-\d.]+)$", L[i + 2].strip())
            x0, y0, x1, y1 = float(g.group(1)), float(g.group(2)), float(e.group(1)), float(e.group(2))
            L0 = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            ux, uy = (x1 - x0) / L0, (y1 - y0) / L0
            L[i] = "G00X%gY%g" % (round(x0 + 0.1 * ux, 4), round(y0 + 0.1 * uy, 4))
            L[i + 2] = "G01X%gY%g" % (round(x1 - 0.1 * ux, 4), round(y1 - 0.1 * uy, 4))
            m[k] = "\n".join(L).encode()
            return "J1 slot at (%g, %g) shortened 0.1 mm at each end, centre kept" % ((x0 + x1) / 2, -(y0 + y1) / 2)
    raise RuntimeError("no routed slot found")


def mut_drill_inch(m):
    k, s = text(m, "-PTH.drl")
    m[k] = s.replace("\nMETRIC\n", "\nINCH\n", 1).encode()
    return "PTH header says INCH, numbers left as they were (unit mix-up)"


def mut_h1_moved(m):
    k, s = text(m, "-NPTH.drl")
    s2 = s.replace("\nX4.0Y-4.0\n", "\nX4.05Y-4.0\n", 1)
    if s2 == s:
        raise RuntimeError("H1 hit not found")
    m[k] = s2.encode()
    return "H1 moved 0.05 mm in x in the NPTH file"


def _tooling_hit(L, ref):
    want = {"TH1": "X2.1Y-7.75", "TH2": "X142.25Y-2.1", "TH3": "X147.9Y-92.25"}[ref]
    hits = [i for i, ln in enumerate(L) if ln.strip() == want]
    if len(hits) != 1:
        raise RuntimeError("tooling hole %s: %d hits %s" % (ref, len(hits), want))
    return hits[0]


def mut_tooling_missing(m):
    k, s = text(m, "-NPTH.drl")
    L = lines_of(s)
    gone = L.pop(_tooling_hit(L, "TH2"))
    m[k] = "\n".join(L).encode()
    return "tooling hole TH2 (%s) deleted from the NPTH file" % gone.strip()


def mut_tooling_1mm(m):
    k, s = text(m, "-NPTH.drl")
    tools = drill_tools(s)
    L = lines_of(s)
    hit = L.pop(_tooling_hit(L, "TH1"))
    new = max(tools) + 1
    pct = L.index("%")
    L[pct:pct] = ["; #@! TA.AperFunction,NonPlated,NPTH,ComponentDrill", "T%dC1.000" % new]
    j = L.index("M30")
    L[j:j] = ["T%d" % new, hit]
    m[k] = "\n".join(L).encode()
    return "tooling hole TH1 drilled 1.000 mm"


def mut_via_in_q8_pad(m):
    k, s = text(m, "-PTH.drl")
    tools = drill_tools(s)
    small = min((d, n) for n, (d, a) in tools.items() if "ViaDrill" in a)[1]
    L = lines_of(s)
    j = L.index("M30")
    L[j:j] = ["T%d" % small, "X139.0Y-81.0"]            # inside Q8 pad 5 (FR_SW)
    m[k] = "\n".join(L).encode()
    for suffix in ("-F_Cu.gtl", "-B_Cu.gbl"):
        kk, g = text(m, suffix)
        ap = re.search(r"%TA\.AperFunction,ViaPad\*%\n%ADD(\d+)C,0\.600000\*%", g).group(1)
        add = "%%TA.AperFunction,ViaPad*%%\n%%TO.N,FR_SW*%%\nD%s*\nX139000000Y-81000000D03*\n%%TD*%%\n" % ap
        g = g.replace("M02*", add + "M02*", 1)
        m[kk] = g.encode()
    return "a 0.6/0.3 via added inside Q8 pad 5 at (139.0, 81.0), hole and copper on both layers"


def mut_npth_into_pth(m):
    kn, sn = text(m, "-NPTH.drl")
    kp, sp = text(m, "-PTH.drl")
    nt = drill_tools(sn)
    pt = drill_tools(sp)
    Ln, Lp = lines_of(sn), lines_of(sp)
    hits = []
    cur = None
    keep = Ln[:body_start(Ln)]
    for ln in Ln[body_start(Ln):]:
        mm = re.match(r"T(\d+)$", ln.strip())
        if mm:
            cur = int(mm.group(1))
            keep.append(ln)
            continue
        if re.match(r"X[-\d.]+Y[-\d.]+$", ln.strip()):
            hits.append((cur, ln))
            continue
        keep.append(ln)
    base = max(pt) + 1
    hdr = []
    for t, (d, a) in sorted(nt.items()):
        hdr += ["; #@! TA.AperFunction,Plated,PTH,ComponentDrill", "T%dC%.3f" % (base + t, d)]
    pct = Lp.index("%")
    Lp[pct:pct] = hdr
    j = Lp.index("M30")
    add = []
    for t, ln in hits:
        add += ["T%d" % (base + t), ln]
    Lp[j:j] = add
    m[kp] = "\n".join(Lp).encode()
    m[kn] = "\n".join(keep).encode()
    return "the %d non-plated holes moved into the plated file (they would be plated)" % len(hits)


# ---- Gerber helpers --------------------------------------------------------------------------------------------

def _shift_gerber_x(s, dx_units):
    out = []
    for ln in lines_of(s):
        mm = re.match(r"^(G0[123])?X(-?\d+)(.*)$", ln)
        if mm:
            ln = "%sX%d%s" % (mm.group(1) or "", int(mm.group(2)) + dx_units, mm.group(3))
        out.append(ln)
    return "\n".join(out)


def mut_outline_inch(m):
    k, s = text(m, "-Edge_Cuts.gm1")
    m[k] = s.replace("%MOMM*%", "%MOIN*%", 1).encode()
    return "Edge.Cuts units MM -> IN: outline scaled by 25.4"


def mut_square_corners(m):
    k, s = text(m, "-Edge_Cuts.gm1")
    head = s[:s.index("D10*")]
    body = ("D10*\nX0Y0D02*\nX150000000Y0D01*\nX150000000Y-100000000D01*\nX0Y-100000000D01*\nX0Y0D01*\nM02*\n")
    m[k] = (head + body).encode()
    return "Edge.Cuts redrawn as a plain 150 x 100 rectangle (square corners)"


def mut_gnd_pad_deleted(m):
    k, s = text(m, "-F_Cu.gtl")
    mm = re.search(r"(%TO\.P,([^,*]+),([^*]+)\*%\n%TO\.N,GND\*%\n)(X-?\d+Y-?\d+D03\*\n)", s)
    if not mm:
        raise RuntimeError("no GND pad flash")
    s2 = s[:mm.start(4)] + s[mm.end(4):]
    m[k] = s2.encode()
    return "F.Cu flash of GND pad %s.%s deleted (the pour still surrounds it)" % (mm.group(2), mm.group(3))


def mut_gnd_fill_removed(m):
    k, s = text(m, "-B_Cu.gbl")
    out, net, skip, n = [], None, False, 0
    for ln in lines_of(s):
        t = re.match(r"%TO\.N,(.*)\*%$", ln)
        if t:
            net = t.group(1)
        if ln == "%TD*%":
            net = None
        if ln == "G36*" and net == "GND":
            skip = True
            n += 1
            continue
        if skip:
            if ln == "G37*":
                skip = False
            continue
        out.append(ln)
    if not n:
        raise RuntimeError("no GND region on B.Cu")
    m[k] = "\n".join(out).encode()
    return "%d GND fill region(s) removed from B.Cu" % n


def mut_track_near_edge(m):
    k, s = text(m, "-B_Cu.gbl")
    add = "%ADD99C,0.250000*%\nD99*\nX10000000Y-300000D02*\nX40000000Y-300000D01*\n"
    m[k] = s.replace("M02*", add + "M02*", 1).encode()
    return "0.25 mm B.Cu track added along y = 0.30 (0.175 mm from the north edge)"


def _delete_first_flash(m, suffix):
    k, s = text(m, suffix)
    mm = re.search(r"\nX-?\d+Y-?\d+D03\*\n", s)
    s2 = s[:mm.start()] + "\n" + s[mm.end():]
    m[k] = s2.encode()
    return mm.group(0).strip()


def mut_bmask_opening_deleted(m):
    return "B.Mask opening %s deleted" % _delete_first_flash(m, "-B_Mask.gbs")


def mut_fcu_shift(m):
    k, s = text(m, "-F_Cu.gtl")
    m[k] = _shift_gerber_x(s, 1000000).encode()
    return "F.Cu moved +1.000 mm in x"


def mut_silk_shift(m):
    k, s = text(m, "-F_Silkscreen.gto")
    m[k] = _shift_gerber_x(s, 1000000).encode()
    return "F.Silkscreen moved +1.000 mm in x"


def mut_layers_swapped(m):
    a, b = member(m, "-F_Cu.gtl"), member(m, "-B_Cu.gbl")
    m[a], m[b] = m[b], m[a]
    return "F.Cu and B.Cu contents swapped, names kept"


def mut_drop_bmask(m):
    k = member(m, "-B_Mask.gbs")
    del m[k]
    return "B.Mask left out of the zip"


def mut_extra_paste(m):
    k = member(m, "-F_Mask.gts")
    m[k.replace("F_Mask.gts", "B_Paste.gbp")] = m[k]
    return "a bottom paste layer added to the zip"


def mut_drop_paste(m):
    del m[member(m, "-F_Paste.gtp")]
    return "F.Paste left out of the zip"


def mut_paste_flash_deleted(m):
    return "F.Paste opening %s deleted" % _delete_first_flash(m, "-F_Paste.gtp")


# ---- assembly faults: these edit the loose CPL / BOM in the fault's folder ------------------------------------

def _csv_edit(d, suffix, fn):
    name = [f for f in os.listdir(d) if f.endswith(suffix)][0]
    with open(os.path.join(d, name), newline="") as f:
        rows = list(csv.reader(f))
    what = fn(rows)
    with open(os.path.join(d, name), "w", newline="") as f:
        csv.writer(f).writerows(rows)
    return what


def asm_tht_in_cpl(d):
    def f(rows):
        rows.append(["J1", "24.0000", "-94.0000", "Top", "0"])
        return "through-hole jack J1 added to the CPL"
    return _csv_edit(d, "-cpl.csv", f)


def asm_smd_missing(d):
    def f(rows):
        i = [r[0] for r in rows].index("U7")
        rows.pop(i)
        return "U7 removed from the CPL"
    return _csv_edit(d, "-cpl.csv", f)


def asm_cpl_moved(d):
    def f(rows):
        r = rows[[r[0] for r in rows].index("U11")]
        r[1] = "%.4f" % (float(r[1]) - 1.875)
        return "U11 written at its footprint anchor, 1.875 mm off centre"
    return _csv_edit(d, "-cpl.csv", f)


def asm_bom_lcsc(d):
    def f(rows):
        old = rows[1][3]
        rows[1][3] = old[:-1] + str((int(old[-1]) + 1) % 10)
        return "BOM line 1: LCSC %s changed to %s" % (old, rows[1][3])
    return _csv_edit(d, "-bom.csv", f)


def asm_bom_count(d):
    def f(rows):
        rows[1][4] = str(int(rows[1][4]) + 1)
        return "BOM line 1: Quantity one too high"
    return _csv_edit(d, "-bom.csv", f)


def asm_bom_ref_dropped(d):
    def f(rows):
        r = [r for r in rows[1:] if "," in r[1]][0]
        gone = r[1].split(",")[-1]
        r[1] = ",".join(r[1].split(",")[:-1])
        r[4] = str(int(r[4]) - 1)
        return "%s dropped from its BOM line (count adjusted to match)" % gone
    return _csv_edit(d, "-bom.csv", f)


def asm_other_board(d):
    with open(BOARD, "rb") as f:
        data = f.read()
    with open(os.path.join(d, "other.kicad_pcb"), "wb") as f:
        f.write(data + b"\n")
    return "checked against a board one byte different from the one the zip was made from"


ASSEMBLY_MUTANTS = [
    ("cpl_has_through_hole", asm_tht_in_cpl, "cpl"),
    ("cpl_missing_smd", asm_smd_missing, "cpl"),
    ("cpl_U11_off_centre", asm_cpl_moved, "cpl"),
    ("bom_wrong_lcsc", asm_bom_lcsc, "bom"),
    ("bom_wrong_count", asm_bom_count, "bom"),
    ("bom_missing_ref", asm_bom_ref_dropped, "bom"),
    ("zip_not_from_this_board", asm_other_board, "board_hash"),
]


MUTANTS = [
    # name, function, the check that must fail
    ("pth_hit_deleted", mut_pth_hit_deleted, "holes_pth"),
    ("via_hit_deleted", mut_via_hit_deleted, "holes_pth"),
    ("outline_scaled_25.4", mut_outline_inch, "outline"),
    ("outline_square_corners", mut_square_corners, "outline"),
    ("pth_offset_1mm", mut_drill_offset_1mm, "holes_pth"),
    ("zip_without_B.Mask", mut_drop_bmask, "zip"),
    ("zip_extra_paste_layer", mut_extra_paste, "zip"),
    ("hole_shrunk", mut_hole_shrunk, "holes_pth"),
    ("slot_to_round_hole", mut_slot_to_round, "slots"),
    ("slot_0.2mm_short", mut_slot_shortened, "slots"),
    ("pth_units_inch", mut_drill_inch, "formats"),
    ("H1_moved_0.05mm", mut_h1_moved, "holes_npth"),
    ("npth_holes_plated", mut_npth_into_pth, "holes_pth"),
    ("F.Cu_gnd_pad_flash_deleted", mut_gnd_pad_deleted, "copper_pads"),
    ("B.Cu_gnd_fill_removed", mut_gnd_fill_removed, "copper_content"),
    ("B.Cu_track_0.18mm_from_edge", mut_track_near_edge, "edge_clearance"),
    ("B.Mask_opening_deleted", mut_bmask_opening_deleted, "mask_openings"),
    ("F.Cu_shifted_1mm", mut_fcu_shift, "copper_pads"),
    ("F.Silkscreen_shifted_1mm", mut_silk_shift, "origin"),
    ("F.Cu_B.Cu_swapped", mut_layers_swapped, "formats"),
    ("zip_without_F.Paste", mut_drop_paste, "zip"),
    ("F.Paste_opening_deleted", mut_paste_flash_deleted, "paste"),
    ("via_in_Q8_pad", mut_via_in_q8_pad, "via_pad_gap"),
    ("tooling_hole_missing", mut_tooling_missing, "tooling_holes"),
    ("tooling_hole_1.0mm", mut_tooling_1mm, "tooling_holes"),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", nargs="?", default=DEFAULT_OUT)
    ap.add_argument("--scratch", default=DEFAULT_SCRATCH if os.path.isdir(DEFAULT_SCRATCH) else None)
    ap.add_argument("--placement", default=DEFAULT_PLACEMENT)
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    zips = [f for f in os.listdir(out) if f.endswith("-fab.zip")]
    if len(zips) != 1:
        print("fab_mutants: expected one *-fab.zip in %s, found %s" % (out, zips))
        return 2
    scratch = a.scratch or tempfile.mkdtemp(prefix="fab_mutants_")
    root = os.path.join(scratch, "fab_mutants")
    os.makedirs(root, exist_ok=True)
    zname = zips[0]
    with zipfile.ZipFile(os.path.join(out, zname)) as zf:
        orig = {n: zf.read(n) for n in zf.namelist()}
    top_files = [f for f in os.listdir(out) if os.path.isfile(os.path.join(out, f))]

    def run_one(idx, name, fn, asm=None):
        d = os.path.join(root, "%02d_%s" % (idx, name))
        os.makedirs(d, exist_ok=True)
        for f in top_files:
            shutil.copy2(os.path.join(out, f), os.path.join(d, f))
        m = dict(orig)
        what = fn(m) if fn else "no change"
        zp = os.path.join(d, zname)
        if m != orig:                       # an untouched zip stays the very file that was made (its hash is checked)
            with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as zf:
                for n in sorted(m):
                    zf.writestr(n, m[n])
        for n, data in m.items():          # keep the loose copy equal to the zip's (a stale zip is its own fault)
            if orig.get(n) != data:
                with open(os.path.join(d, n), "wb") as f:
                    f.write(data)
        if asm:
            what = asm(d)
        board = os.path.join(d, "other.kicad_pcb") if asm is asm_other_board else BOARD
        res_json = os.path.join(d, "check_report.json")
        p = subprocess.run([sys.executable, os.path.join(HERE, "check_fab.py"), zp, "--facts",
                            os.path.join(d, "board_facts.json"), "--placement", a.placement, "--json", res_json,
                            "--report", os.path.join(d, "check_report.txt"), "--board", board],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        failed = []
        if os.path.exists(res_json):
            failed = [c["name"] for c in json.load(open(res_json))["checks"] if not c["ok"]]
        return p.returncode, failed, what, p.stdout

    print("fab_mutants: copies under %s" % root)
    rc, failed, _, outtxt = run_one(0, "unchanged", None)
    base_ok = rc == 0 and not failed
    print("%-30s exit %d  %s" % ("00 unchanged copy", rc, "PASSES, as it must" if base_ok else "FAILS: " + ", ".join(failed)))
    if not base_ok:
        print(outtxt)
    all_ok = base_ok
    caught = 0
    plan = [(n, f, None, w) for n, f, w in MUTANTS] + [(n, None, a_, w) for n, a_, w in ASSEMBLY_MUTANTS]
    pool = concurrent.futures.ThreadPoolExecutor(os.cpu_count() or 4)     # each fault has its own folder
    jobs = [pool.submit(run_one, i, n, f, a_) for i, (n, f, a_, _) in enumerate(plan, 1)]
    for i, (name, fn, asm, want) in enumerate(plan, 1):
        try:
            rc, failed, what, outtxt = jobs[i - 1].result()
        except Exception as e:  # a mutant that cannot be planted is a failure of this proof
            print("%02d %-27s COULD NOT PLANT: %s" % (i, name, e))
            all_ok = False
            continue
        good = rc == 1 and want in failed
        caught += good
        all_ok &= good
        print("%02d %-27s exit %d  %s  [%s]  failed: %s" % (
            i, name, rc, "CAUGHT" if good else "NOT CAUGHT (expected %s to fail)" % want, what, ", ".join(failed) or "-"))
    print("")
    print("%d of %d planted faults caught by the named check; unchanged copy %s"
          % (caught, len(plan), "passes" if base_ok else "FAILS"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
