#!/usr/bin/env python3
"""make_assembly.py OUT_DIR STEM DECISIONS.md SOURCE_BOARD: JLCPCB CPL and BOM, list of parts left out, manifest.

Reads OUT_DIR/board_facts.json (pcbnew), OUT_DIR/STEM-pos-kicad.csv (kicad-cli pos export, --smd-only) and the SMD
table of decisions.md section 15b (LCSC numbers, by reference). A part with no LCSC number is listed, never guessed.
Positions: KiCad's, except where a footprint's anchor is more than 0.05 mm from the middle of its pads (then the
middle of the pads is written, and said so). Rotations are KiCad's: NOT CONFIRMED against JLCPCB's part library.
"""
import csv
import hashlib
import json
import os
import re
import sys
import zipfile


def natural(ref):
    m = re.match(r"([A-Za-z]+)(\d+)", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def lcsc_table(path):
    """{ref: (C number, part text)} from the SMD parts table of section 15b."""
    t = open(path, encoding="utf-8").read()
    t = t[t.index("## 15b."):]
    t = t[t.index("**SMD parts, rev 3"):t.index("- **No SMD part is flagged")]
    out = {}
    for line in t.splitlines():
        c = [x.strip() for x in line.split("|")]
        if len(c) < 8 or not re.match(r"C\d+$", c[4]):
            continue
        refs = re.sub(r"\([^)]*\)", "", c[1])
        for item in refs.split(","):
            r = re.match(r"\s*([A-Z]+)(\d+)(?:\s*[–-]\s*[A-Z]+(\d+))?\s*$", item)
            if not r:
                raise SystemExit("cannot read reference %r in 15b" % item)
            for n in range(int(r.group(2)), int(r.group(3) or r.group(2)) + 1):
                ref = "%s%d" % (r.group(1), n)
                if ref in out:
                    raise SystemExit("%s twice in 15b" % ref)
                out[ref] = (c[4], c[2])
    return out


def main():
    out_dir, stem, decisions, source = sys.argv[1:5]
    facts = json.load(open(os.path.join(out_dir, "board_facts.json")))
    table = lcsc_table(decisions)
    fps = {f["ref"]: f for f in facts["footprints"]}
    pads = {}
    for p in facts["pads"]:
        if "F.Cu" in p["layers"]:
            pads.setdefault(p["ref"], []).append(p["bbox"])
    with open(os.path.join(out_dir, stem + "-pos-kicad.csv"), newline="") as f:
        pos = list(csv.DictReader(f))
    cpl, moved = [], []
    for row in sorted(pos, key=lambda r: natural(r["Ref"])):
        ref = row["Ref"]
        b = pads[ref]
        cx = (min(x[0] for x in b) + max(x[2] for x in b)) / 2
        cy = (min(x[1] for x in b) + max(x[3] for x in b)) / 2
        x, y = float(row["PosX"]), float(row["PosY"])
        if abs(x - cx) > 0.05 or abs(y + cy) > 0.05:
            moved.append("%s: KiCad anchor (%.3f, %.3f), written as the middle of its pads (%.3f, %.3f)" % (ref, x, y, cx, -cy))
            x, y = cx, -cy
        cpl.append([ref, "%.4f" % x, "%.4f" % y, {"top": "Top", "bottom": "Bottom"}[row["Side"]], "%g" % float(row["Rot"])])
    with open(os.path.join(out_dir, stem + "-cpl.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writerows(cpl)

    groups, none = {}, []
    for row in cpl:
        ref = row[0]
        if ref not in table:
            none.append(ref)
            continue
        code, part = table[ref]
        fpn = fps[ref]["footprint"].split(":")[-1]
        groups.setdefault((code, fpn), (part, []))[1].append(ref)
    with open(os.path.join(out_dir, stem + "-bom.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #", "Quantity"])
        for (code, fpn), (part, refs) in sorted(groups.items(), key=lambda g: natural(g[1][1][0])):
            w.writerow([part, ",".join(refs), fpn, code, len(refs)])
        for ref in none:
            w.writerow([fps[ref]["value"], ref, fps[ref]["footprint"].split(":")[-1], "", 1])

    in_cpl = {r[0] for r in cpl}
    cats = {}
    for ref, fp in fps.items():
        if ref in in_cpl:
            continue
        if re.match(r"H\d", ref):
            c = "mounting holes"
        elif re.match(r"TH\d", ref):
            c = "tooling holes for assembly (no part)"
        elif re.match(r"TP\d", ref):
            c = "test points"
        elif ref.startswith("JP"):
            c = "solder jumper (copper only)"
        elif ref.startswith("NT"):
            c = "net ties (copper only)"
        elif fp["dnp"]:
            c = "not fitted (DNP)"
        else:
            c = "through-hole parts (owner solders)"
        cats.setdefault(c, []).append(ref)
    lines = ["In the CPL and BOM: %d SMD parts, top side." % len(cpl),
             "Left out: %d footprints." % (len(fps) - len(cpl))]
    lines += ["  %s (%d): %s" % (k, len(v), ", ".join(sorted(v, key=natural))) for k, v in sorted(cats.items())]
    lines += ["SMD parts with no LCSC number in decisions.md 15b: %s" % (", ".join(none) or "none")]
    lines += ["Positions not at KiCad's anchor: %d" % len(moved)] + ["  " + m for m in moved]
    open(os.path.join(out_dir, "assembly_left_out.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))

    def sha(data):
        return hashlib.sha1(data).hexdigest()

    zp = os.path.join(out_dir, stem + "-fab.zip")
    with zipfile.ZipFile(zp) as z:
        members = {n: sha(z.read(n)) for n in z.namelist()}
    manifest = {"board": os.path.basename(source), "board_sha1": facts["source_sha1"],
                "zip": os.path.basename(zp), "zip_sha1": sha(open(zp, "rb").read()), "members": members,
                "assembly": {n: sha(open(os.path.join(out_dir, n), "rb").read()) for n in (stem + "-bom.csv", stem + "-cpl.csv")}}
    json.dump(manifest, open(os.path.join(out_dir, "manifest.json"), "w"), indent=1)
    print("board sha1 %s, zip sha1 %s" % (manifest["board_sha1"], manifest["zip_sha1"]))


if __name__ == "__main__":
    main()
