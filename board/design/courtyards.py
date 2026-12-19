#!/usr/bin/env python3
"""Read every footprint's courtyard out of the KiCad board and write design/courtyards.json.

Run it with KiCad's own Python (it needs `pcbnew`):

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \
        -I design/courtyards.py

What a courtyard is: the area a part needs on the board, body plus assembly margin (IPC-7351
style), drawn on the footprint's F.CrtYd / B.CrtYd layer. KiCad's rule check refuses two
courtyards that overlap. The outlines in placement.json are the bodies only, so they are
smaller.

What this writes: each part's courtyard in THE PART'S OWN FRAME, the same frame placement.json
uses for the part: the origin is the part's "x", "y" and the axes are turned by its "rotation"
(degrees counter-clockwise on screen, y down). So

    rotation 0:   board = (x + lx, y + ly)        rotation 90:  board = (x + ly, y - lx)
    rotation 180: board = (x - lx, y - ly)        rotation 270: board = (x - ly, y + lx)

and a courtyard moves and turns with its part. tests/placement/test_placement.py places them
that way and checks that no two overlap.

The board is only READ. Loading a board makes KiCad drop a lock file beside it, so this script
copies the .kicad_pcb to a temporary folder and loads the copy: nothing under kicad/ is
touched. It never saves a board.

A board built from an OLDER placement.json still works: the script finds, for each part, where
the board has it (a position and a quarter-turn that puts every pin of placement.json on the
board pad OF THE SAME NAME) and expresses the courtyard relative to that. The pad names come
from kicad/pinmap.json (placement pin name -> KiCad pad number), the map the board was built
with; that is what tells a part turned half a turn in its own holes from one that was not.
Without that file only positions are compared, and if a moved part's pads then fit more than one
way with different results the script stops and says so; rebuild the board then.

Standard library plus pcbnew only.
"""

import hashlib
import json
import math
import os
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BOARD = os.path.join(ROOT, "kicad", "build", "unrouted.kicad_pcb")
PLACEMENT = os.path.join(HERE, "placement.json")
PINMAP = os.path.join(ROOT, "kicad", "pinmap.json")      # read only: placement pin name -> KiCad pad number
OUT = os.path.join(HERE, "courtyards.json")

PIN_TOL = 0.002          # mm: a pad counts as "on" a pin within this
ROTATIONS = (0, 90, 180, 270)


# --------------------------------------------------------------------------------------
# the placement's frame (same convention as design/placement.py)
# --------------------------------------------------------------------------------------

def turn(lx, ly, rot):
    """A local vector turned by rot (degrees counter-clockwise on screen, y down)."""
    rot = int(round(rot)) % 360
    if rot == 0:
        return lx, ly
    if rot == 90:
        return ly, -lx
    if rot == 180:
        return -lx, -ly
    if rot == 270:
        return -ly, lx
    raise ValueError("rotation %r is not a multiple of 90" % rot)


def to_board(pt, ox, oy, rot):
    dx, dy = turn(pt[0], pt[1], rot)
    return ox + dx, oy + dy


def to_local(pt, ox, oy, rot):
    return turn(pt[0] - ox, pt[1] - oy, (360 - int(round(rot))) % 360)


def r4(v):
    v = round(v, 4)
    return 0.0 if v == 0 else v


# --------------------------------------------------------------------------------------
# reading the board
# --------------------------------------------------------------------------------------

def load_board_copy(path):
    """Load a COPY of the board, so that KiCad's lock file does not land beside the real one."""
    import pcbnew
    tmp = tempfile.mkdtemp(prefix="courtyards_")
    copy = os.path.join(tmp, "board.kicad_pcb")
    shutil.copyfile(path, copy)
    try:
        board = pcbnew.LoadBoard(copy)
    finally:
        pass
    return board, tmp


def remove_copy(tmp):
    """Remove the temporary copy, file by file; leave the folder alone if anything odd is in it."""
    try:
        for name in sorted(os.listdir(tmp)):
            full = os.path.join(tmp, name)
            if os.path.isfile(full) and (name.startswith("board.") or name.startswith("~board.")
                                         or name.endswith(".lck")):
                os.remove(full)
        os.rmdir(tmp)
    except OSError:
        pass


def courtyard_shapes(fp, layer):
    """The courtyard on one layer, in board mm.

    A courtyard drawn as one circle is kept as a true circle. Anything else is taken from the
    closed outline KiCad itself builds for its rule check (lines, rectangles and polygons come
    out exact; an arc would come out as short straight pieces).
    """
    import pcbnew
    items = [g for g in fp.GraphicalItems() if g.GetLayer() == layer]
    if not items:
        return []
    circles = [g for g in items if g.GetShape() == pcbnew.SHAPE_T_CIRCLE]
    if len(circles) == len(items) == 1:
        c = circles[0].GetCenter()
        return [{"type": "circle", "centre": (pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)),
                 "radius": pcbnew.ToMM(circles[0].GetRadius())}]
    arcs = any(g.GetShape() in (pcbnew.SHAPE_T_ARC, pcbnew.SHAPE_T_CIRCLE, pcbnew.SHAPE_T_BEZIER)
               for g in items)
    if hasattr(fp, "BuildCourtyardCaches"):
        fp.BuildCourtyardCaches()
    poly = fp.GetCourtyard(layer)
    shapes = []
    for i in range(poly.OutlineCount()):
        if poly.HoleCount(i):
            raise SystemExit("%s: its courtyard has a hole in it; this script does not handle that"
                             % fp.GetReference())
        o = poly.Outline(i)
        pts = [(pcbnew.ToMM(o.CPoint(k).x), pcbnew.ToMM(o.CPoint(k).y)) for k in range(o.PointCount())]
        shapes.append({"type": "polygon", "points": pts, "curved": bool(arcs)})
    if not shapes:
        raise SystemExit("%s: courtyard lines on %s do not close into an outline"
                         % (fp.GetReference(), "F.CrtYd/B.CrtYd"))
    return shapes


def read_board(path):
    import pcbnew
    board, tmp = load_board_copy(path)
    try:
        out = {}
        for fp in board.GetFootprints():
            ref = fp.GetReference()
            if ref in out:
                raise SystemExit("two footprints are called %s" % ref)
            pads = []
            for p in fp.Pads():
                pos = p.GetPosition()
                pads.append((str(p.GetNumber()), pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)))
            layers = {}
            for name, layer in (("F.CrtYd", pcbnew.F_CrtYd), ("B.CrtYd", pcbnew.B_CrtYd)):
                s = courtyard_shapes(fp, layer)
                if s:
                    layers[name] = s
            pos = fp.GetPosition()
            out[ref] = {
                "footprint": str(fp.GetFPID().GetUniStringLibItemName()),
                "kicad_position": (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)),
                "kicad_rotation": fp.GetOrientation().AsDegrees(),
                "pads": pads,
                "layers": layers,
            }
        version = pcbnew.GetBuildVersion()
    finally:
        del board
        remove_copy(tmp)
    return out, version


# --------------------------------------------------------------------------------------
# matching the board to the placement
# --------------------------------------------------------------------------------------

def placed_things(P):
    """ref -> (x, y, rotation, [(pin name, x, y)]) for every part and hole in placement.json."""
    things = {}
    for p in P["parts"]:
        things[p["ref"]] = (p["x"], p["y"], p.get("rotation", 0),
                            [(str(q["name"]), q["x"], q["y"]) for q in p["pins"]])
    for h in P["holes"]:
        things[h["ref"]] = (h["x"], h["y"], 0, [("hole", h["x"], h["y"])])
    return things


def load_pad_names(path=PINMAP):
    """ref -> {KiCad pad number: placement pin name}, or {} if the map is not there."""
    try:
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        return {}
    out = {}
    for ref, part in m.get("parts", {}).items():
        pads = part.get("pads")
        if isinstance(pads, dict) and pads:
            out[ref] = {str(number): str(name) for name, number in pads.items()}
    return out


def on_a_pad(name, pt, pads, names):
    """True if a board pad lies at pt and, where the pad names are known, it is the pad of this pin."""
    for number, qx, qy in pads:
        if abs(pt[0] - qx) <= PIN_TOL and abs(pt[1] - qy) <= PIN_TOL:
            if not names or names.get(number) == name:
                return True
    return False


def board_frames(ref, ox, oy, rot, pins, pads, names):
    """Every (x, y, rotation) the part can have ON THE BOARD so that all its pins land on their pads.

    If the board was built from this placement the answer is just (ox, oy, rot). If the part has
    been moved or turned since, the pads say where the board has it.
    """
    local = [to_local((x, y), ox, oy, rot) for _, x, y in pins]
    if all(on_a_pad(n, (x, y), pads, names) for n, x, y in pins):
        return [(ox, oy, rot)]
    found = []
    for r in ROTATIONS:
        d0 = turn(local[0][0], local[0][1], r)
        for _, px, py in pads:
            bx, by = px - d0[0], py - d0[1]              # origin that puts pin 0 on this pad
            if all(on_a_pad(p[0], to_board(l, bx, by, r), pads, names) for p, l in zip(pins, local)):
                if not any(abs(bx - f[0]) < PIN_TOL and abs(by - f[1]) < PIN_TOL and r == f[2] for f in found):
                    found.append((bx, by, r))
    if not found:
        raise SystemExit("%s: the board's pads do not fit this part's pins in placement.json in any "
                         "position (a different footprint?)" % ref)
    return found


def shape_to_local(s, frame):
    bx, by, r = frame
    if s["type"] == "circle":
        c = to_local(s["centre"], bx, by, r)
        return {"type": "circle", "centre": [r4(c[0]), r4(c[1])], "radius": r4(s["radius"])}
    pts = [to_local(p, bx, by, r) for p in s["points"]]
    pts = [[r4(x), r4(y)] for x, y in pts]
    # a fixed starting corner and direction, so the file does not depend on how the part is turned
    k = min(range(len(pts)), key=lambda i: (pts[i][0], pts[i][1]))
    pts = pts[k:] + pts[:k]
    area2 = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                for i in range(len(pts)))
    if area2 < 0:
        pts = [pts[0]] + pts[:0:-1]
    d = {"type": "polygon", "points": pts}
    if s.get("curved"):
        d["curved"] = True
    return d


def bbox(shapes):
    xs, ys = [], []
    for s in shapes:
        if s["type"] == "circle":
            xs += [s["centre"][0] - s["radius"], s["centre"][0] + s["radius"]]
            ys += [s["centre"][1] - s["radius"], s["centre"][1] + s["radius"]]
        else:
            xs += [p[0] for p in s["points"]]
            ys += [p[1] for p in s["points"]]
    return [r4(min(xs)), r4(min(ys)), r4(max(xs)), r4(max(ys))]


def build(board_path=BOARD, placement_path=PLACEMENT):
    with open(placement_path, encoding="utf-8") as f:
        P = json.load(f)
    fps, version = read_board(board_path)
    things = placed_things(P)
    pad_names = load_pad_names()
    missing = sorted(set(things) - set(fps))
    extra = sorted(set(fps) - set(things))
    if missing or extra:
        raise SystemExit("board and placement.json do not hold the same parts: not on the board %s, "
                         "not in placement.json %s" % (missing, extra))
    parts = {}
    moved = []
    for ref in sorted(things):
        ox, oy, rot, pins = things[ref]
        fp = fps[ref]
        if not fp["layers"]:
            raise SystemExit("%s: footprint %s has no courtyard" % (ref, fp["footprint"]))
        frames = board_frames(ref, ox, oy, rot, pins, fp["pads"], pad_names.get(ref, {}))
        versions = []
        for fr in frames:
            v = {name: [shape_to_local(s, fr) for s in shapes] for name, shapes in sorted(fp["layers"].items())}
            if v not in versions:
                versions.append(v)
        if len(versions) != 1:
            raise SystemExit("%s has been moved since the board was built and its pads fit more than one "
                             "way (no pad names for it in kicad/pinmap.json), so its courtyard cannot be "
                             "turned back with certainty. Rebuild the board from the current "
                             "placement.json, then run this again." % ref)
        if frames[0] != (ox, oy, rot) or len(frames) > 1:
            moved.append(ref)
        layers = versions[0]
        d = {"footprint": fp["footprint"]}
        for name, shapes in layers.items():
            d[name] = shapes
            d[name + "_bbox"] = bbox(shapes)
        d["pins_local"] = sorted([name, r4(l[0]), r4(l[1])] for (name, x, y), l in
                                 zip(pins, [to_local((x, y), ox, oy, rot) for _, x, y in pins]))
        parts[ref] = d
    with open(board_path, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    return {
        "generated_by": "design/courtyards.py (KiCad's Python, pcbnew %s)" % version,
        "source_board": os.path.relpath(board_path, ROOT),
        "source_board_sha256": sha,
        "units": "mm",
        "what": "each footprint's courtyard (body plus assembly margin) as drawn in the KiCad footprint",
        "frame": "each part's own frame, as in placement.json: origin at the part's x, y; turned by its "
                 "rotation (degrees counter-clockwise on screen, y down). rotation 0: board = (x + lx, y + ly); "
                 "90: (x + ly, y - lx); 180: (x - lx, y - ly); 270: (x - ly, y + lx)",
        "pins_local_means": "the part's pins in the same frame, so a reader can tell that this courtyard "
                            "belongs to the footprint placement.json now has",
        "pad_names_from": (os.path.relpath(PINMAP, ROOT) if pad_names else None),
        "moved_since_board_was_built": moved,
        "parts": parts,
    }, moved


def dumps(data):
    """Readable JSON: one line per shape."""
    lines = ["{"]
    keys = [k for k in data if k != "parts"]
    for k in keys:
        lines.append("  %s: %s," % (json.dumps(k), json.dumps(data[k])))
    lines.append('  "parts": {')
    refs = list(data["parts"])
    for i, ref in enumerate(refs):
        d = data["parts"][ref]
        lines.append("    %s: {" % json.dumps(ref))
        ks = list(d)
        for j, k in enumerate(ks):
            lines.append("      %s: %s%s" % (json.dumps(k), json.dumps(d[k]), "," if j < len(ks) - 1 else ""))
        lines.append("    }%s" % ("," if i < len(refs) - 1 else ""))
    lines.append("  }")
    lines.append("}")
    return "\n".join(lines) + "\n"


def main(argv):
    board = BOARD
    out = OUT
    args = list(argv[1:])
    while args:
        a = args.pop(0)
        if a == "--board":
            board = args.pop(0)
        elif a == "--out":
            out = args.pop(0)
        else:
            raise SystemExit("usage: courtyards.py [--board FILE.kicad_pcb] [--out FILE.json]")
    data, moved = build(board)
    text = dumps(data)
    json.loads(text)                                   # it must parse
    old = None
    if os.path.exists(out):
        with open(out, encoding="utf-8") as f:
            old = f.read()
    if old == text:
        print("unchanged %s (%d courtyards)" % (out, len(data["parts"])))
    else:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print("wrote %s (%d courtyards)" % (out, len(data["parts"])))
    if moved:
        print("moved since the board was built (courtyard taken from where the board has them): %s"
              % ", ".join(moved))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
