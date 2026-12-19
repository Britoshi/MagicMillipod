#!/usr/bin/env python3
"""Planted-fault test for check_board.py.

Usage:
    python3 tests/kicad/mutants.py [BOARD.kicad_pcb] [--out DIR] [--only NAME,NAME] [--keep-going]

For each fault: copy the board (and its .kicad_pro, .kicad_dru, fp-lib-table) into its own folder
under DIR, plant exactly one fault in the copy with pcbnew (or by editing the copied .kicad_pro),
run check_board.py on the copy with --json, and compare the failing check IDs with those of an
untouched CONTROL copy (loaded and saved by pcbnew the same way, with no change).

A mutant is CAUGHT when it adds at least one new failing check ID in the group(s) it targets.
A control mutant (a change that is allowed) PASSES when it adds no new failing ID in its group.
The original board files are hashed before and after: they must not change.

Some faults need a part that is clean in the control (for example "rotate a TO-220"): the mutant
lists candidates and uses the first one with no failing check in the control, so the test still
works while the board under test has unrelated failures.

Exit 0 only if every mutant is caught, every control passes, and the originals are unchanged.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

KICAD_PY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
try:
    import pcbnew
except ImportError:
    if os.path.exists(KICAD_PY) and os.path.realpath(sys.executable) != os.path.realpath(KICAD_PY):
        os.execv(KICAD_PY, [KICAD_PY, os.path.abspath(__file__)] + sys.argv[1:])
    sys.stderr.write("pcbnew not found; run with KiCad's Python: %s\n" % KICAD_PY)
    sys.exit(2)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CHECK = HERE / "check_board.py"
# Scratch copies go to the system temp folder, so the suite runs from any folder on any machine.
DEFAULT_OUT = os.path.join(tempfile.gettempdir(), "magicmillipod_kicad_mutants")

nm = pcbnew.FromMM
mm = pcbnew.ToMM


def V(x, y):
    return pcbnew.VECTOR2I(nm(x), nm(y))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# --------------------------------------------------------------------------- helpers used by faults
def fp(b, ref):
    for f in b.GetFootprints():
        if f.GetReference() == ref:
            return f
    raise KeyError(ref)


def pad(b, ref, num, index=0):
    ps = [q for q in fp(b, ref).Pads() if q.GetNumber() == num]
    return ps[index]


def deg(a):
    return pcbnew.EDA_ANGLE(a, pcbnew.DEGREES_T)


def rotate_keep_copper(f, centre, angle=180):
    """Rotate a footprint about centre, then give every pad back the number and net that the
    pad at that position had before.  The copper (what connects where) is unchanged; only the
    footprint's drawing (marks, outline, tab, notch) is turned round.  Used for group-C-only faults."""
    before = {}
    for q in f.Pads():
        p = q.GetPosition()
        before[(round(mm(p.x), 3), round(mm(p.y), 3))] = (q.GetNumber(), q.GetNetCode())
    f.Rotate(centre, deg(angle))
    for q in f.Pads():
        p = q.GetPosition()
        key = (round(mm(p.x), 3), round(mm(p.y), 3))
        best = min(before, key=lambda k: (k[0] - key[0]) ** 2 + (k[1] - key[1]) ** 2)
        num, net = before[best]
        q.SetNumber(num)
        q.SetNetCode(net)


def midpoint(b, ref, n1, n2):
    a = pad(b, ref, n1).GetPosition()
    c = pad(b, ref, n2).GetPosition()
    return pcbnew.VECTOR2I((a.x + c.x) // 2, (a.y + c.y) // 2)


def board_text(b, needle):
    out = []
    for d in b.GetDrawings():
        if d.GetClass() in ("PCB_TEXT", "PCB_TEXTBOX") and needle in " ".join(d.GetText().split()):
            out.append(d)
    if not out:
        raise KeyError("no board text containing %r" % needle)
    return out


def add_track(b, net, x0, y0, x1, y1, w, layer=None):
    ni = b.FindNet(net)
    if ni is None:
        raise KeyError(net)
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(V(x0, y0))
    t.SetEnd(V(x1, y1))
    t.SetWidth(nm(w))
    t.SetLayer(pcbnew.F_Cu if layer is None else layer)
    b.Add(t)
    t.SetNetCode(ni.GetNetCode())   # by number: SetNet(NETINFO_ITEM) through SWIG mixed up two nets


def rule_area(b, name):
    for z in b.Zones():
        if z.GetIsRuleArea() and z.GetZoneName() == name:
            return z
    for z in b.Zones():
        if z.GetIsRuleArea() and z.GetZoneName().startswith(name):
            return z
    raise KeyError(name)


# --------------------------------------------------------------------------- faults
# Each: name -> (groups that must gain a failing ID, candidates or None, board edit fn(b, ref) or
# None, project edit fn(dict) or None, control?)
def m_swap_nets(b, ref):          # two pins of a part swap nets
    p2, p3 = pad(b, ref, "2"), pad(b, ref, "3")
    n2, n3 = p2.GetNetCode(), p3.GetNetCode()
    p2.SetNetCode(n3)
    p3.SetNetCode(n2)


def m_rotate_180(b, ref):         # whole footprint turned 180 about its origin
    f = fp(b, ref)
    f.Rotate(f.GetPosition(), deg(180))


def m_move_03(b, ref):
    fp(b, ref).Move(V(0.3, 0.0))


def m_delete(b, ref):
    b.Remove(fp(b, ref))


def m_duplicate(b, ref):           # a second footprint with the same reference, 5 mm away
    d = pcbnew.Cast_to_FOOTPRINT(fp(b, ref).Duplicate(False))
    d.Move(V(5.0, 0.0))
    b.Add(d)


def m_bogus_net(b, ref):
    ni = pcbnew.NETINFO_ITEM(b, "BOGUS")
    b.Add(ni)
    pad(b, ref, "4").SetNet(ni)     # U2 pad 4 = TX


def unc_pads(b):
    out = []
    for f in b.GetFootprints():
        for q in f.Pads():
            if q.GetNetname().startswith("unconnected-("):
                out.append((f.GetReference(), q))
    if not out:
        raise KeyError("board has no unconnected-(...) nets")
    return out


def m_unc_on_real_pin(b, ref):     # a pin with a real net gets a KiCad unconnected-(...) net
    q = pad(b, ref, "2")
    ni = pcbnew.NETINFO_ITEM(b, "unconnected-(%s-Pad2)" % ref)
    b.Add(ni)
    q.SetNetCode(ni.GetNetCode())


def m_unc_shared(b, ref):          # two unused pads share one unconnected-(...) net
    ps = unc_pads(b)
    same = [x for x in ps if x[0] == ps[0][0]]
    a, c = (same[0], same[1]) if len(same) > 1 else (ps[0], ps[1])
    c[1].SetNetCode(a[1].GetNetCode())


def m_track_on_unc(b, ref):        # a short track leaves an unused pad
    r, q = unc_pads(b)[0]
    p = q.GetPosition()
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(p)
    t.SetEnd(pcbnew.VECTOR2I(p.x, p.y + nm(0.8)))
    t.SetWidth(nm(0.25))
    t.SetLayer(pcbnew.F_Cu)
    b.Add(t)
    t.SetNetCode(q.GetNetCode())


def m_reverse_polarity(b, ref):   # electrolytic put in backwards: + pad (net and all) on the - position
    f = fp(b, ref)
    f.Rotate(midpoint(b, ref, "1", "2"), deg(180))


def m_flip_bottom(b, ref):
    f = fp(b, ref)
    f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)


def m_swap_pico_pads(b, ref):     # two Pico pads swap places (numbers and nets travel with them)
    a, c = pad(b, ref, "4"), pad(b, ref, "5")
    pa, pc = a.GetPosition(), c.GetPosition()
    a.SetPosition(pc)
    c.SetPosition(pa)


def m_overlap_pad(b, ref):        # TP2 pad grown so it touches its neighbours
    q = list(fp(b, ref).Pads())[0]
    q.SetSize(pcbnew.F_Cu, V(6.0, 6.0))
    q.SetSize(V(6.0, 6.0))


def m_undnp(b, ref):
    fp(b, ref).SetDNP(False)


def m_drill_shrink(b, ref):
    for q in fp(b, ref).Pads():
        d = q.GetDrillSize()
        q.SetDrillSize(pcbnew.VECTOR2I(d.x - nm(0.3), d.y - nm(0.3)))


def m_mark_reversed(b, ref):      # polarity / band / flat / tab drawn on the wrong side, copper unchanged
    f = fp(b, ref)
    ps = sorted(f.Pads(), key=lambda q: (q.GetPosition().x, q.GetPosition().y))
    a, c = ps[0].GetPosition(), ps[-1].GetPosition()
    rotate_keep_copper(f, pcbnew.VECTOR2I((a.x + c.x) // 2, (a.y + c.y) // 2))


def m_renumber_pico(b, ref):      # pad numbers 4 and 5 swapped, nets stay where they are
    a, c = pad(b, ref, "4"), pad(b, ref, "5")
    a.SetNumber("5")
    c.SetNumber("4")


def m_jack_slot_turned(b, ref):   # J1 shunt slot turned 90 degrees
    q = pad(b, ref, "3")
    d = q.GetDrillSize()
    q.SetDrillSize(pcbnew.VECTOR2I(d.y, d.x))
    s = q.GetSize(pcbnew.F_Cu)
    q.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(s.y, s.x))


def m_remove_keepout(b, ref):
    b.Remove(rule_area(b, ref + " "))


def m_move_hole(b, ref):
    fp(b, ref).Move(V(0.5, 0.0))


def m_hole_drill(b, ref):
    q = list(fp(b, ref).Pads())[0]
    q.SetDrillSize(V(3.2, 3.2))


def m_delete_arc(b, ref):
    arcs = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts and d.GetClass() == "PCB_SHAPE"
            and d.GetShape() == pcbnew.SHAPE_T_ARC]
    b.Remove(arcs[0])


def m_keepout_allows_fill(b, ref):
    rule_area(b, ref + " ").SetDoNotAllowZoneFills(False)


def m_narrow_uv_track(b, ref):
    add_track(b, "UV_LIGHT_N", 90, 30, 110, 30, 0.25)


def m_wide_uv_track(b, ref):      # control: wide enough, must not fail group D
    add_track(b, "UV_LIGHT_N", 90, 40, 110, 40, 3.0)


def m_narrow_gnd_track_in_pour(b, ref):   # control: thin, but inside the GND pour, so allowed
    add_track(b, "GND", 90, 35, 110, 35, 0.25)


def m_courtyard_into_neighbour(b, ref):   # R10 slid 0.45 mm toward R14: courtyards overlap, pads stay apart
    f, g = fp(b, ref), fp(b, "R14")
    dx = 0.45 if g.GetPosition().x > f.GetPosition().x else -0.45
    f.Move(V(dx, 0.0))


def m_ganged_pushed_closer(b, ref):        # J10 pushed 0.5 mm into J2: deeper than the declared overlap
    f, g = fp(b, ref), fp(b, "J2")
    dy = 0.5 if g.GetPosition().y > f.GetPosition().y else -0.5
    f.Move(V(0.0, dy))


def m_remove_gnd_pours(b, ref):
    for z in list(b.Zones()):
        if not z.GetIsRuleArea() and z.GetNetname() == "GND":
            b.Remove(z)


def m_delete_text(b, ref):
    for t in board_text(b, ref):
        b.Remove(t)


def m_rev_text(b, ref):
    for t in board_text(b, "rev B.5"):
        t.SetText(t.GetText().replace("rev B.5", "rev B.4"))


def m_add_w1_text(b, ref):        # rev B.4's warning put back on the silkscreen
    t = pcbnew.PCB_TEXT(b)
    t.SetText("UV SUPPLY HERE, OR FIT W1 (NOT BOTH)")
    t.SetPosition(V(100.0, 50.0))
    t.SetLayer(pcbnew.F_SilkS)
    b.Add(t)


def m_sleeve_to_gnd(b, ref):      # UV OUT's sleeve (pin 2) joined to GND: the light could not be switched off
    pad(b, ref, "2").SetNetCode(b.FindNet("GND").GetNetCode())


def m_jack_part_swapped(b, ref):  # UV OUT given J1's 2.1 mm-pin jack: the 12 V adapter's plug would fit it
    fp(b, ref).SetFPID(pcbnew.LIB_ID("MagicMillipod", "BarrelJack_Wuerth_694106301002"))


def m_close_tracks(b, ref):        # two nets 0.1 mm apart (crossing tracks would be merged into one
    add_track(b, "+5V", 95, 25, 115, 25, 0.7)     # net by pcbnew when the copy is saved)
    add_track(b, "+3V3", 95, 25.8, 115, 25.8, 0.7)


def m_move_text(b, ref):          # control: label nudged 0.5 mm, still present and near its part
    for t in board_text(b, ref):
        t.Move(V(0.5, 0.0))


def pl_unganged(place):
    place["ganged"] = [g for g in place.get("ganged", []) if set(g.get("refs", [])) != {"J2", "J10"}]


def p_narrow_uv(pro):
    for c in pro["net_settings"]["classes"]:
        if c["name"] == "UV":
            c["track_width"] = 1.0


def p_move_vin_raw(pro):
    pats = pro["net_settings"].get("netclass_patterns") or []
    hit = False
    for p in pats:
        if p.get("pattern") == "VIN_RAW":
            p["netclass"] = "PWR12"
            hit = True
    if not hit:
        raise KeyError("no VIN_RAW netclass pattern")


def p_clearance_warning(pro):
    pro["board"]["design_settings"]["rule_severities"]["clearance"] = "warning"


TO220 = ["Q2", "Q3", "Q1"]
# name, groups that must gain a failing ID, candidate refs, board edit, project edit, control?,
# check-ID prefixes that must be clean for a candidate in the control
MUTANTS = [
    ("swap_nets_U4_pins_2_3", ["A"], ["U4"], m_swap_nets, None, False, ["A."]),
    ("rotate_TO220_180", ["A"], TO220, m_rotate_180, None, False, ["A."]),
    ("move_resistor_0.3mm", ["A"], ["R10", "R11", "R12", "R5", "R6"], m_move_03, None, False, ["A."]),
    ("delete_part", ["A"], ["C3", "C4"], m_delete, None, False, ["A."]),
    ("duplicate_reference", ["A"], ["R10", "R11", "R12"], m_duplicate, None, False, ["A."]),
    ("unconnected_net_on_real_pin", ["A.pin"], ["U4"], m_unc_on_real_pin, None, False, ["A."]),
    ("two_pads_share_unconnected_net", ["A.uncshared"], [None], m_unc_shared, None, False, []),
    ("track_on_unconnected_pad", ["A.unctouch"], [None], m_track_on_unc, None, False, []),
    ("extra_net_on_U2_TX", ["A"], ["U2"], m_bogus_net, None, False, ["A."]),
    ("electrolytic_backwards", ["A"], ["C1", "C2", "C5"], m_reverse_polarity, None, False, ["A."]),
    ("electrolytic_flipped_to_bottom", ["A"], ["C2", "C1", "C5"], m_flip_bottom, None, False, ["A."]),
    ("swap_two_pico_pins", ["A"], ["U1"], m_swap_pico_pads, None, False, ["A."]),
    ("pad_overlaps_neighbour", ["A"], ["TP2"], m_overlap_pad, None, False, ["A.overlap"]),
    ("unfitted_part_marked_fitted", ["A"], ["J9"], m_undnp, None, False, ["A.dnp"]),
    ("shrink_drill_0.3", ["C"], ["D4", "D3", "C1"], m_drill_shrink, None, False, ["C.drill"]),
    ("cap_plus_mark_wrong_side", ["C"], ["C1", "C2", "C5"], m_mark_reversed, None, False, ["C.plus", "C.audit"]),
    ("diode_band_wrong_end", ["C"], ["D1", "D2", "D5", "D6", "D3", "D4"], m_mark_reversed, None, False, ["C.band", "C.audit"]),
    ("TO220_tab_wrong_side", ["C"], TO220, m_mark_reversed, None, False, ["C.to220", "C.audit"]),
    ("LED_flat_wrong_side", ["C"], ["LED1"], m_mark_reversed, None, False, ["C.ledflat", "C.audit"]),
    ("U3_outline_turned", ["C"], ["U3"], m_mark_reversed, None, False, ["C.murata", "C.pololu", "C.audit"]),
    ("U4_notch_wrong_end", ["C"], ["U4"], m_mark_reversed, None, False, ["C.dip14", "C.audit"]),
    ("pluggable_open_face_turned", ["C"], ["J4", "J5", "J6", "J11"], m_mark_reversed, None, False, ["C.plug", "C.audit"]),
    ("pico_pad_numbers_4_5_swapped", ["C"], ["U1"], m_renumber_pico, None, False, ["C.pico", "C.audit"]),
    # jack candidates must be clean in C.jack:<ref> (the colon keeps out C.jackedge:<ref>, a standing NOT CONFIRMED)
    ("jack_shunt_slot_turned", ["C"], ["J1"], m_jack_slot_turned, None, False, ["C.jack:", "C.audit"]),
    ("UV_OUT_jack_shunt_slot_turned", ["C.jack:J7"], ["J7"], m_jack_slot_turned, None, False, ["C.jack:", "C.audit"]),
    ("J7_pin_2_joined_to_GND", ["C.jack:J7.sleeve"], ["J7"], m_sleeve_to_gnd, None, False, ["C.jack:"]),
    ("UV_OUT_jack_is_the_2.1mm_part", ["C.jack:J7"], ["J7"], m_jack_part_swapped, None, False, ["C.jack:"]),
    ("remove_hole_keepout", ["B"], ["H5"], m_remove_keepout, None, False, ["B.keepout"]),
    ("move_hole_0.5mm", ["B"], ["H1"], m_move_hole, None, False, ["B.hole"]),
    ("M2.5_hole_drilled_3.2", ["B"], ["H5"], m_hole_drill, None, False, ["B.hole"]),
    ("delete_outline_arc", ["B"], [None], m_delete_arc, None, False, []),
    ("keepout_allows_fill", ["B"], ["H2"], m_keepout_allows_fill, None, False, ["B.keepout"]),
    ("narrow_UV_netclass", ["D"], [None], None, p_narrow_uv, False, []),
    ("VIN_RAW_in_PWR12_class", ["D"], [None], None, p_move_vin_raw, False, []),
    ("narrow_UV_track", ["D"], [None], m_narrow_uv_track, None, False, []),
    ("remove_GND_pours", ["D"], [None], m_remove_gnd_pours, None, False, []),
    ("delete_UV_OUT_label", ["E"], ["UV OUT"], m_delete_text, None, False, []),
    ("W1_warning_text_back", ["E.text:noW1"], [None], m_add_w1_text, None, False, []),
    ("rev_text_B.4", ["E"], [None], m_rev_text, None, False, []),
    ("delete_BUTTON_label", ["E"], ["BUTTON"], m_delete_text, None, False, []),
    ("clearance_rule_downgraded", ["F"], [None], None, p_clearance_warning, False, []),
    ("tracks_too_close", ["F"], [None], m_close_tracks, None, False, []),
    ("undeclared_courtyard_overlap", ["F.drc.courtyards_overlap"], ["R10"], m_courtyard_into_neighbour, None, False, []),
    ("J2_J10_removed_from_ganged", ["F.drc.courtyards_overlap"], [None], None, pl_unganged, False, []),
    ("ganged_pair_overlaps_deeper", ["F.drc.courtyards_overlap"], ["J10"], m_ganged_pushed_closer, None, False, []),
    # controls: allowed changes that must NOT add a failure in their group
    ("CONTROL_wide_UV_track", ["D"], [None], m_wide_uv_track, None, True, []),
    ("CONTROL_thin_GND_track_in_pour", ["D"], [None], m_narrow_gnd_track_in_pour, None, True, []),
    ("CONTROL_label_nudged", ["E"], ["BUTTON"], m_move_text, None, True, []),
]
BY_NAME = {m[0]: m for m in MUTANTS}


# --------------------------------------------------------------------------- runner
def stage_copy(src, dst_dir):
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / src.name
    shutil.copy2(src, dst)
    for ext in (".kicad_pro", ".kicad_dru"):
        q = src.with_suffix(ext)
        if q.exists():
            shutil.copy2(q, dst.with_suffix(ext))
    t = src.parent / "fp-lib-table"
    if t.exists():
        # point the copy's project library at the original folder's library
        (dst_dir / "fp-lib-table").write_text(t.read_text().replace("${KIPRJMOD}", str(src.parent)))
    return dst


def run_check(board, workdir, extra):
    out = workdir / "check.json"
    cmd = [sys.executable, str(CHECK), str(board), "--json", str(out), "--workdir", str(workdir / "stage")] + extra
    p = subprocess.run(cmd, capture_output=True, text=True)
    if not out.exists():
        raise RuntimeError("check_board produced no JSON (exit %d): %s" % (p.returncode, (p.stdout + p.stderr)[-800:]))
    data = json.loads(out.read_text())
    return p.returncode, {i["id"]: i for i in data["items"] if i["status"] == "FAIL"}, data


def fresh_dir(path):
    if path.exists():
        trash = Path.home() / ".Trash" / ("%s_%d" % (path.name, int(time.time() * 1000)))
        shutil.move(str(path), str(trash))   # never rm -rf; old runs go to the Trash
    path.mkdir(parents=True)


def apply_one(name, ref, board_path):
    """Child process: load the copy, plant one fault (none for the control), save it."""
    b = pcbnew.LoadBoard(board_path)
    if name:
        BY_NAME[name][3](b, ref or None)
    pcbnew.SaveBoard(board_path, b)
    return 0


def main():
    if len(sys.argv) == 5 and sys.argv[1] == "--apply":
        return apply_one(sys.argv[2], sys.argv[3], sys.argv[4])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board", nargs="?", default=str(ROOT / "kicad" / "build" / "unrouted.kicad_pcb"))
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--only", default=None, help="comma-separated mutant names")
    ap.add_argument("--check-args", default="", help="extra arguments for check_board.py, e.g. '--routed'")
    a = ap.parse_args()

    src = Path(a.board).resolve()
    out = Path(a.out)
    originals = [src] + [src.with_suffix(e) for e in (".kicad_pro", ".kicad_dru")] + [src.parent / "fp-lib-table"]
    before = {str(p): sha(p) for p in originals if p.exists()}
    fresh_dir(out)
    extra = a.check_args.split() if a.check_args else []

    # control: copy, load and save with pcbnew, no change
    cdir = out / "CONTROL"
    cb = stage_copy(src, cdir)
    p = subprocess.run([sys.executable, __file__, "--apply", "", "", str(cb)], capture_output=True, text=True)
    if p.returncode != 0:
        print("control load/save failed: %s" % (p.stdout + p.stderr)[-500:])
        return 2
    _, control_fail, cdata = run_check(cb, cdir, extra)
    control_flagged = set(control_fail) | {i["id"] for i in cdata["items"] if i["status"] == "NOTCONF"}
    print("control: %d failing checks (these are the board's own failures, not counted against mutants)" % len(control_fail))

    def mentions(k, ref):
        tail = k.split(":", 1)[1] if ":" in k else ""
        return tail == ref or tail.startswith(ref + ".") or tail.startswith(ref + ":") or tail.startswith(ref + "@")

    def clean(ref, prefixes):
        # a candidate is usable when no failing (or not-audited) check of the kind the fault
        # targets already names it in the control
        return not any(k.startswith(tuple(prefixes)) and mentions(k, ref) for k in control_flagged)

    only = set(a.only.split(",")) if a.only else None
    rows = []
    bad = 0
    for name, groups, cands, bfn, pfn, is_control, needs in MUTANTS:
        if only and name not in only:
            continue
        ref = None
        if needs:
            usable = [c for c in cands if clean(c, needs)]
            if not usable:
                rows.append((name, "SKIPPED", "no clean candidate among %s in the control" % cands))
                bad += 1
                continue
            ref = usable[0]
        elif cands:
            ref = cands[0]
        mdir = out / name
        mb = stage_copy(src, mdir)
        mextra = extra
        try:
            if bfn:   # each edit runs in its own KiCad process, so one edit cannot disturb the next
                p = subprocess.run([sys.executable, __file__, "--apply", name, ref or "", str(mb)],
                                   capture_output=True, text=True)
                if p.returncode != 0:
                    raise RuntimeError("edit failed: " + (p.stdout + p.stderr).strip().splitlines()[-1])
            if pfn and pfn.__name__.startswith("pl_"):
                place = json.loads((ROOT / "design" / "placement.json").read_text())
                pfn(place)
                (mdir / "placement.json").write_text(json.dumps(place, indent=1))
                mextra = extra + ["--placement", str(mdir / "placement.json")]
            elif pfn:
                pp = mb.with_suffix(".kicad_pro")
                pro = json.loads(pp.read_text())
                pfn(pro)
                pp.write_text(json.dumps(pro, indent=2))
            _, fails, _ = run_check(mb, mdir, mextra)
        except Exception as e:  # noqa: BLE001
            rows.append((name, "ERROR", repr(e)))
            bad += 1
            continue
        new = sorted(k for k in fails if k not in control_fail)
        new_in = [k for k in new if k.split(".")[0] in groups or k.startswith(tuple(g for g in groups if "." in g))]
        target = "%s%s" % (name, " (" + ref + ")" if ref else "")
        if is_control:
            ok = not new_in
            rows.append((target, "PASS" if ok else "FALSE ALARM",
                         "no new failure in group %s" % "/".join(groups) if ok else "new: " + "; ".join(new_in[:3])))
        else:
            ok = bool(new_in)
            rows.append((target, "CAUGHT" if ok else "MISSED",
                         ("%d new in %s, e.g. %s" % (len(new_in), "/".join(groups), new_in[0])) if ok else
                         ("no new failure in group %s (new elsewhere: %s)" % ("/".join(groups), "; ".join(new[:3])))))
        if not ok:
            bad += 1

    after = {str(p): sha(p) for p in originals if p.exists()}
    w = max(len(r[0]) for r in rows) if rows else 10
    for r in rows:
        print("%-*s  %-11s %s" % (w, r[0], r[1], r[2]))
    n_m = sum(1 for r in rows if r[1] in ("CAUGHT", "MISSED", "ERROR", "SKIPPED") and not r[0].startswith("CONTROL"))
    n_c = sum(1 for r in rows if r[1] == "CAUGHT")
    n_ctl = sum(1 for r in rows if r[0].startswith("CONTROL"))
    n_ctl_ok = sum(1 for r in rows if r[0].startswith("CONTROL") and r[1] == "PASS")
    print("\nmutants caught: %d of %d; controls passed: %d of %d" % (n_c, n_m, n_ctl_ok, n_ctl))
    same = before == after
    print("original board files unchanged: %s" % ("yes" if same else "NO"))
    if not same:
        bad += 1
    print("RESULT: %s" % ("PASS" if bad == 0 else "FAIL"))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
