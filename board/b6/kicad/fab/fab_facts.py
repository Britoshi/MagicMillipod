#!/usr/bin/env python3
"""fab_facts.py: fill zones on a COPY of the board, save it, then write what the fab check needs from the board.

Run with KiCad's Python (make_fab.sh does this):
    fab_facts.py WORK_BOARD SOURCE_BOARD OUT_DIR

WORK_BOARD   the copy in out/work/ (filled and saved in place; the source board is never written)
SOURCE_BOARD the board the copy was made from (only hashed and named in the facts)
OUT_DIR      where board_facts.json and the parts list go

Writes:
  OUT_DIR/board_facts.json      pads (position, drill, plated or not), vias, zones, footprints, rules. check_fab.py
                                takes hole SIZES, plating and counts from here; hole POSITIONS come from placement.json.
  OUT_DIR/<stem>-parts.csv      parts to buy: Reference, Value, Footprint, Quantity, from the board's footprints,
                                leaving out DNP parts and the parts the board marks "exclude from BOM".
Exit 1 if a zone is left unfilled.
"""
import csv
import hashlib
import json
import math
import os
import re
import sys

import pcbnew


def mm(v):
    return round(pcbnew.ToMM(v), 6)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def natural_key(ref):
    m = re.match(r"([A-Za-z_]+)(\d*)(.*)", ref)
    if not m:
        return (ref, 0, "")
    return (m.group(1), int(m.group(2) or 0), m.group(3))


def long_axis_deg(pad):
    """Direction of the hole's long axis on the board, degrees in the board frame (x right, y down), 0..180."""
    ds = pad.GetDrillSize()
    a = math.radians(pad.GetOrientationDegrees())
    # KiCad turns counter-clockwise as seen on screen (y down): local (1,0) -> (cos a, -sin a), (0,1) -> (sin a, cos a)
    if ds.x >= ds.y:
        vx, vy = math.cos(a), -math.sin(a)
    else:
        vx, vy = math.sin(a), math.cos(a)
    ang = math.degrees(math.atan2(vy, vx)) % 180.0
    if ang > 179.999:
        ang = 0.0
    return round(ang, 3)


def main():
    work, source, out_dir = sys.argv[1:4]
    copied_sha = sha256(work)  # the copy as made, before the fill: what the files are exported from
    with open(work, "rb") as f:
        copied_sha1 = hashlib.sha1(f.read()).hexdigest()  # for manifest.json: the board as copied, before the fill
    board = pcbnew.LoadBoard(work)

    # 1. Fill every copper zone (rule areas are keepouts and have no fill), save the copy, reload what was saved.
    filler = pcbnew.ZONE_FILLER(board)
    ok = filler.Fill(board.Zones())
    board.Save(work)
    board = pcbnew.LoadBoard(work)

    attr_name = {pcbnew.PAD_ATTRIB_PTH: "PTH", pcbnew.PAD_ATTRIB_NPTH: "NPTH",
                 pcbnew.PAD_ATTRIB_SMD: "SMD", pcbnew.PAD_ATTRIB_CONN: "CONN"}
    pads, fps = [], []
    for fp in board.GetFootprints():
        fps.append({
            "ref": fp.GetReference(),
            "value": fp.GetValue(),
            "footprint": fp.GetFPIDAsString(),
            "dnp": bool(fp.IsDNP()),
            "exclude_from_bom": bool(fp.IsExcludedFromBOM()),
            "board_only": bool(fp.IsBoardOnly()),
            "pad_count": len(fp.Pads()),
            "x": mm(fp.GetPosition().x), "y": mm(fp.GetPosition().y),
            "rotation": round(fp.GetOrientationDegrees(), 4),
            "bottom": bool(fp.IsFlipped()),
            "smd": bool(fp.GetAttributes() & pcbnew.FP_SMD),
            "through_hole": bool(fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE),
            "exclude_from_pos": bool(fp.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_POS_FILES),
        })
        for p in fp.Pads():
            pos, ds, sz = p.GetPosition(), p.GetDrillSize(), p.GetSize(pcbnew.F_Cu)
            layers = [board.GetLayerName(l) for l in p.GetLayerSet().Seq()]
            layers = [l for l in layers if not re.match(r"In\d+\.Cu", l)]  # 2-layer board: inner layers do not exist
            entry = {
                "ref": fp.GetReference(), "number": p.GetNumber(), "net": p.GetNetname(),
                "x": mm(pos.x), "y": mm(pos.y),
                "attr": attr_name.get(p.GetAttribute(), str(p.GetAttribute())),
                "orientation": round(p.GetOrientationDegrees(), 4),
                "size": [mm(sz.x), mm(sz.y)],
                "layers": layers,
                "bbox": [mm(p.GetBoundingBox().GetLeft()), mm(p.GetBoundingBox().GetTop()),
                         mm(p.GetBoundingBox().GetRight()), mm(p.GetBoundingBox().GetBottom())],
            }
            if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
                oval = p.GetDrillShape() == pcbnew.PAD_DRILL_SHAPE_OBLONG
                entry["drill_shape"] = "oval" if oval else "circle"
                entry["drill"] = [mm(ds.x), mm(ds.y)]
                if oval:
                    entry["slot_width"] = min(entry["drill"])
                    entry["slot_length"] = max(entry["drill"])
                    entry["slot_axis_deg"] = long_axis_deg(p)
            pads.append(entry)

    vias = []
    for t in board.GetTracks():
        if isinstance(t, pcbnew.PCB_VIA):
            pos = t.GetPosition()
            vias.append({"x": mm(pos.x), "y": mm(pos.y), "drill": mm(t.GetDrillValue()),
                         "width": mm(t.GetWidth(pcbnew.F_Cu)), "net": t.GetNetname()})

    zones = []
    unfilled = []
    for z in board.Zones():
        layers = [board.GetLayerName(l) for l in z.GetLayerSet().Seq()]
        layers = [l for l in layers if not re.match(r"In\d+\.Cu", l)]
        rec = {"net": z.GetNetname(), "layers": layers, "rule_area": bool(z.GetIsRuleArea()),
               "filled": bool(z.IsFilled()), "priority": z.GetAssignedPriority()}
        if not z.GetIsRuleArea():
            z.CalculateFilledArea()
            rec["filled_area_mm2"] = round(z.GetFilledArea() / 1e12, 2)
            if not z.IsFilled():
                unfilled.append(rec)
        zones.append(rec)

    ds = board.GetDesignSettings()
    bb = board.GetBoardEdgesBoundingBox()
    tb = board.GetTitleBlock()
    facts = {
        "made_by": "kicad/fab/fab_facts.py",
        "source_board": os.path.abspath(source),
        "source_sha256": copied_sha,
        "source_sha1": copied_sha1,
        "source_unchanged_during_export": sha256(source) == copied_sha,
        "filled_copy": os.path.abspath(work),
        "filled_copy_sha256": sha256(work),
        "kicad_version": pcbnew.GetBuildVersion(),
        "title": tb.GetTitle(), "revision": tb.GetRevision(),
        "copper_layers": board.GetCopperLayerCount(),
        "edge_bbox_incl_line_width": [mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())],
        "rules": {"copper_edge_clearance": mm(ds.m_CopperEdgeClearance),
                  "min_clearance": mm(ds.m_MinClearance),
                  "min_track_width": mm(ds.m_TrackMinWidth),
                  "min_through_hole": mm(ds.m_MinThroughDrill),
                  "aux_origin": [mm(ds.GetAuxOrigin().x), mm(ds.GetAuxOrigin().y)]},
        "zone_fill_ok": bool(ok),
        "counts": {
            "footprints": len(fps),
            "pads": len(pads),
            "pads_PTH": sum(1 for p in pads if p["attr"] == "PTH"),
            "pads_NPTH": sum(1 for p in pads if p["attr"] == "NPTH"),
            "pads_SMD": sum(1 for p in pads if p["attr"] == "SMD"),
            "vias": len(vias),
            "tracks": sum(1 for t in board.GetTracks() if not isinstance(t, pcbnew.PCB_VIA)),
            "zones_copper": sum(1 for z in zones if not z["rule_area"]),
            "zones_unfilled": len(unfilled),
        },
        "pads": pads, "vias": vias, "zones": zones, "footprints": fps,
    }
    with open(os.path.join(out_dir, "board_facts.json"), "w") as f:
        json.dump(facts, f, indent=1)

    # 2. Parts list for buying: one row per (value, footprint), DNP and exclude-from-BOM footprints left out.
    stem = os.path.splitext(os.path.basename(work))[0]
    groups, left_out = {}, []
    for fp in fps:
        if fp["dnp"] or fp["exclude_from_bom"]:
            left_out.append(fp["ref"] + (" (DNP)" if fp["dnp"] else " (not a part: exclude-from-BOM)"))
            continue
        groups.setdefault((fp["value"], fp["footprint"]), []).append(fp["ref"])
    rows = []
    for (value, footprint), refs in groups.items():
        refs.sort(key=natural_key)
        rows.append((refs, value, footprint))
    rows.sort(key=lambda r: natural_key(r[0][0]))
    parts_csv = os.path.join(out_dir, stem + "-parts.csv")
    with open(parts_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Reference", "Value", "Footprint", "Quantity"])
        for refs, value, footprint in rows:
            w.writerow([", ".join(refs), value, footprint, len(refs)])

    c = facts["counts"]
    print("zones: %d copper zones filled (%s), %d unfilled" % (c["zones_copper"], "ok" if ok else "FILLER REPORTED A PROBLEM",
                                                            c["zones_unfilled"]))
    print("board: %d footprints, %d pads (%d PTH, %d NPTH, %d SMD), %d vias, %d tracks" % (
        c["footprints"], c["pads"], c["pads_PTH"], c["pads_NPTH"], c["pads_SMD"], c["vias"], c["tracks"]))
    print("parts list: %d lines, %d parts -> %s" % (len(rows), sum(len(r[0]) for r in rows), parts_csv))
    print("left out of the parts list: " + ", ".join(sorted(left_out, key=natural_key)))
    if not facts["source_unchanged_during_export"]:
        print("WARNING: %s changed after it was copied: the files are from the copy (sha256 %s...); run again"
              % (source, copied_sha[:12]))
    if unfilled or not ok:
        print("ERROR: zone fill incomplete: %s" % unfilled)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
