#!/usr/bin/env python3
"""Checks for the part placement (design/placement.json).

    python3 -I tests/placement/test_placement.py

Exit code 0 only if every check passes. After the checks it prints a "wiring difficulty"
report, which is information and not a pass/fail result.

How it is built
---------------
Every check is a plain function  check(P, N) -> list of error strings  where P is the
placement (the parsed placement.json) and N is the netlist (the parsed netlist.json).
The unittest class at the bottom wraps each one. tests/placement/mutants.py runs the same
functions on deliberately broken copies of the placement to prove they notice.

The checks read the body of a part from its "outline" and its pins from "pins" (the fields
the case and the board are built from). The numbers a footprint must have are typed here
from design/parts_mechanical.md, NOT imported from design/placement.py.
"""

import json
import math
import os
import sys

sys.dont_write_bytecode = True    # leave no __pycache__ beside the design files
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DESIGN = os.path.join(ROOT, "design")
PLACEMENT_JSON = os.path.join(DESIGN, "placement.json")
NETLIST_JSON = os.path.join(DESIGN, "netlist.json")
SVG = os.path.join(DESIGN, "placement.svg")
PNG = os.path.join(DESIGN, "placement.png")
COURTYARDS_JSON = os.path.join(DESIGN, "courtyards.json")     # written by design/courtyards.py from the KiCad board

BOARD_W, BOARD_H = 150.0, 100.0
TOL = 0.006          # positions are given to 0.01 mm

# ---- rules from the placement brief --------------------------------------------------
BODY_GAP = 0.5               # between part bodies
PAD_GAP = 0.6                # copper clearance between pads of different parts
EDGE_MARGIN = 1.0            # body to board outline, unless it is an edge connector
PAD_EDGE_MARGIN = 0.5        # pad copper to board outline
CASE_HOLE_DIA, CASE_HOLE_CLEAR, CASE_HOLE_EDGE_MIN, CASE_HOLE_CORNER_MAX = 3.2, 7.0, 4.0, 8.0
AMP_HOLE_CLEAR = 6.0
COURTYARD_GAP = 0.05         # between two footprints' courtyards; touching counts as overlapping
GANGED_ALLOWED = {frozenset(("J2", "J10")): 1.0}   # the only courtyards that may overlap, and by how much (mm)
AMP_SIZE = (84.07, 50.8)             # parts_mechanical.md 5
AMP_HOLE_RECT = (76.2, 43.94)        # parts_mechanical.md 5
AMP_OVERALL_HEIGHT = 24.13           # parts_mechanical.md 5 (0.95 in)
AMP_UNDER_MARGIN = 3.0               # nothing taller than standoff - 3 under the amplifier
AMP_OUTLINE_TOLERANCE = 1.0          # where the outline really sits relative to its holes
AMP_EAST_MIN = 1.5                   # amplifier's east edge inside the board's east edge (case fit test)
WIRE_ROOM_MIN, WIRE_ROOM_MAX = 12.0, 20.0   # J2/J10 wire-entry face to the amplifier's terminal edge
SOUTH_HOUSING_GAP = 3.0
GRID = 0.635
MODULE_PITCH, MODULE_X0 = 2.54, 0.635
HEATSINK_CLEAR = 8.0
Q2_WALL_MIN = 10.0           # revision B.4 note: Q2 at least 10 mm from any case wall

# ---- footprint numbers from design/parts_mechanical.md (section in brackets) ---------
PICO_PINS = [  # physical pin 1..40 [1]
    "GP0", "GP1", "GND_3", "GP2", "GP3", "GP4", "GP5", "GND_8", "GP6", "GP7",
    "GP8", "GP9", "GND_13", "GP10", "GP11", "GP12", "GP13", "GND_18", "GP14", "GP15",
    "GP16", "GP17", "GND_23", "GP18", "GP19", "GP20", "GP21", "GND_28", "GP22", "RUN",
    "GP26", "GP27", "AGND", "GP28", "ADC_VREF", "3V3", "3V3_EN", "GND_38", "VSYS", "VBUS"]
PICO_ROW_SPACING = 17.78        # [1]
PICO_PITCH = 2.54               # [1]
PICO_PIN1_FROM_USB_EDGE = 1.37  # [1]
PICO_ROW_FROM_LONG_EDGE = 1.61  # [1]
PICO_PCB = (51.0, 21.0)         # [1] length, width
PICO_USB_OVERHANG = 1.3         # [1]
FX_TOP_ROW = ["VIN", "GND_1", "BUS", "TX", "RX", "UG", "CS", "GND_2", "R", "L", "GND_3"]   # [2] USB at the left
FX_BOTTOM_ROW = ["RST", "T0", "T1", "T2", "T3", "T4", "T5", "T6", "T7", "ACT", "GND_4"]    # [2]
FX_ROW_SPACING = 20.32          # [2]
FX_FIRST_PIN_FROM_USB_EDGE = 7.239   # [2]
FX_PCB = (38.1, 22.86)          # [2]
FX_USB_OVERHANG = (0.0, 0.5)    # [2] NOT CONFIRMED
REG_ROW = ["PG", "EN", "VIN", "GND", "VOUT"]   # [3] top view, row at the bottom edge, left to right
REG_PITCH = 2.54                # [3]
POLOLU_SIZE = 17.78             # [3] 0.7 in square
POLOLU_ROW_FROM_EDGE = 1.27     # [3]
MURATA_KEEPOUT = (10.9, 3.7, 5.6)   # [4] width, in front of the row, behind the row
TO220_ORDER = ["G", "D", "S"]   # [6e] from the printed front, left to right
TO220_PITCH = 2.54              # [6e]
TO220_WIDTH = 10.7              # [6e]
DIP_ROW_SPACING = 7.62          # [6f]
DIP_PITCH = 2.54
TACT_HOLES = (6.5, 4.5)         # [6f]
SCREW_TERMINALS = {"J1B": 2, "J2": 2, "J10": 2}            # [6b]
SCREW_PITCH, SCREW_DRILL, SCREW_ROW_TO_ENTRY, SCREW_DEPTH = 5.08, 1.3, 4.6, 9.8
PLUGGABLES = {"J11": 2, "J4": 4, "J5": 3, "J6": 3}         # [6c]
PLUG_PITCH, PLUG_DRILL, PLUG_ROW_TO_FACE, PLUG_END = 3.81, 1.4, 8.0, 2.5
PLUG_TOP_Z, PLUG_STICKS_OUT = 11.6, 9.0
XH_HEADERS = {"J3": 3, "J8": 2}                            # [6d]
XH_PITCH = 2.5
JACK_PADS = {"2": (0.0, 7.7), "3": (4.8, 10.55), "1": (0.0, 13.5)}   # [6a, 6a-2] across, back from the front face
JACK_AXIS_Z = 6.4               # [6a, 6a-2]
JACK_BODY_WIDTH = 9.0           # [6a, 6a-2]
# revision B.5: two jacks of one body. J1 (12V IN, 2.0 mm centre pin, takes the adapter's 5.5 x 2.1 plug)
# opens west; J7 (UV OUT, 2.5 mm centre pin) opens south, so the adapter's 2.1 mm plug cannot go into it.
JACKS = {"J1": ("W", 2.0), "J7": ("S", 2.5)}   # [6a] 694106301002, [6a-2] 694108301002
RESISTOR_SPACING = 10.16        # brief
DIODE_SPACING = {"D1": 7.62, "D2": 7.62, "D5": 7.62, "D6": 7.62, "D3": 10.16, "D4": 15.24}   # [6i, 6m]
DO35_DRILL = 0.8                # [6i, 6m]

SOUTH_ORDER = ["J7", "J11", "J4", "J5", "J6"]
SOUTH_LABELS = {"J7": "UV OUT", "J11": "SPEAKER", "J4": "BUTTON", "J5": "RING 1 FRONT", "J6": "RING 2 BACK"}
REQUIRED_OPENINGS = ["J1", "J7", "J11", "J4", "J5", "J6", "U1-USB", "U2-USB", "VOL"]
GROUP_12V = ["J1", "J1B", "F1", "Q1", "D1", "R23", "C1", "C5", "U3"]
GROUP_UV = ["Q2", "Q3", "F2", "D2", "D4", "R13", "R18", "R24", "J7"]
GROUP_AUDIO = ["R5", "R6", "JP1", "JP3", "J3"]
MULTI_PAD_NAMES = {("SW1", "1"): 2, ("SW1", "2"): 2, ("F2", "2"): 2}
SIDE_VEC = {"N": (0.0, -1.0), "S": (0.0, 1.0), "E": (1.0, 0.0), "W": (-1.0, 0.0)}


# --------------------------------------------------------------------------------------
# loading and small helpers
# --------------------------------------------------------------------------------------

def load():
    with open(PLACEMENT_JSON, "r", encoding="utf-8") as fh:
        P = json.load(fh)
    with open(NETLIST_JSON, "r", encoding="utf-8") as fh:
        N = json.load(fh)
    return P, N


def parts_by_ref(P):
    return {p["ref"]: p for p in P["parts"]}


def pin_xy(p, name):
    for q in p["pins"]:
        if q["name"] == name:
            return (q["x"], q["y"])
    raise KeyError("%s has no pin %s" % (p["ref"], name))


def close(a, b, tol=TOL):
    return abs(a - b) <= tol


def pt_close(a, b, tol=TOL):
    return close(a[0], b[0], tol) and close(a[1], b[1], tol)


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def rect(x0, y0, x1, y1):
    return {"type": "rect", "x0": min(x0, x1), "y0": min(y0, y1), "x1": max(x0, x1), "y1": max(y0, y1)}


def circ(cx, cy, r):
    return {"type": "circle", "cx": cx, "cy": cy, "r": r}


def body(p):
    """The body of a part, from its required "outline" field."""
    o = p["outline"]
    xs = [v[0] for v in o]
    ys = [v[1] for v in o]
    if len(o) == 4:
        return rect(min(xs), min(ys), max(xs), max(ys))
    cx, cy = sum(xs) / len(o), sum(ys) / len(o)
    return circ(cx, cy, max(math.hypot(x - cx, y - cy) for x, y in o))


def bbox(s):
    if s["type"] == "rect":
        return s["x0"], s["y0"], s["x1"], s["y1"]
    return s["cx"] - s["r"], s["cy"] - s["r"], s["cx"] + s["r"], s["cy"] + s["r"]


def gap(a, b):
    """Distance between two shapes; zero or negative when they touch or overlap."""
    ta, tb = a["type"], b["type"]
    if ta == "rect" and tb == "rect":
        dx = max(a["x0"] - b["x1"], b["x0"] - a["x1"])
        dy = max(a["y0"] - b["y1"], b["y0"] - a["y1"])
        if dx > 0 and dy > 0:
            return math.hypot(dx, dy)
        return max(dx, dy)
    if ta == "circle" and tb == "circle":
        return math.hypot(a["cx"] - b["cx"], a["cy"] - b["cy"]) - a["r"] - b["r"]
    if ta == "circle":
        a, b = b, a
    dx = max(a["x0"] - b["cx"], 0.0, b["cx"] - a["x1"])
    dy = max(a["y0"] - b["cy"], 0.0, b["cy"] - a["y1"])
    d = math.hypot(dx, dy)
    if d > 0:
        return d - b["r"]
    inside = min(b["cx"] - a["x0"], a["x1"] - b["cx"], b["cy"] - a["y0"], a["y1"] - b["cy"])
    return -inside - b["r"]


def pad_shape(q):
    if "pad_size" in q:
        w, h = q["pad_size"]
        return rect(q["x"] - w / 2.0, q["y"] - h / 2.0, q["x"] + w / 2.0, q["y"] + h / 2.0)
    return circ(q["x"], q["y"], q["pad"] / 2.0)


def tallest(p):
    return max(p.get("height", 0.0), p.get("height_if_fitted", 0.0), p.get("mated_height", 0.0))


def amp_rect(P):
    o = P["amplifier"]["outline"]
    return rect(min(v[0] for v in o), min(v[1] for v in o), max(v[0] for v in o), max(v[1] for v in o))


def holes_by_ref(P):
    return {h["ref"]: h for h in P["holes"]}


def in_line(pts, pitch):
    """True if the points lie on one straight line at a constant pitch, in the order given."""
    if len(pts) < 2:
        return True
    step = sub(pts[1], pts[0])
    if not close(math.hypot(*step), pitch):
        return False
    for i in range(2, len(pts)):
        if not pt_close(sub(pts[i], pts[i - 1]), step):
            return False
    return True


def unit(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n)


def net_of(N, ref, pin):
    return N["parts"][ref]["pins"].get(pin)


def pins_on_net(N, p, net):
    return [(q["x"], q["y"]) for q in p["pins"] if net_of(N, p["ref"], q["name"]) == net]


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


# --------------------------------------------------------------------------------------
# the checks
# --------------------------------------------------------------------------------------

def c_schema(P, N):
    """placement.json has the agreed shape."""
    e = []
    if P.get("units") != "mm":
        e.append("units must be mm")
    if "top-left" not in str(P.get("origin", "")):
        e.append("origin must say top-left, x right, y down")
    b = P.get("board", {})
    if (b.get("width"), b.get("height"), b.get("thickness"), b.get("corner_radius")) != (150.0, 100.0, 1.6, 2.0):
        e.append("board must be 150 x 100 x 1.6 with corner radius 2.0, got %r" % (b,))
    for h in P.get("holes", []):
        for k in ("ref", "x", "y", "diameter", "purpose"):
            if k not in h:
                e.append("hole %r lacks %s" % (h.get("ref"), k))
    seen = set()
    for p in P.get("parts", []):
        r = p.get("ref")
        if r in seen:
            e.append("part %s is listed twice" % r)
        seen.add(r)
        for k in ("ref", "what", "x", "y", "rotation", "outline", "height", "confirmed", "source", "pins"):
            if k not in p:
                e.append("part %s lacks %s" % (r, k))
        if p.get("rotation") not in (0, 90, 180, 270):
            e.append("part %s rotation %r" % (r, p.get("rotation")))
        if not isinstance(p.get("confirmed"), bool):
            e.append("part %s: confirmed must be true or false" % r)
        if not (is_num(p.get("height")) and p["height"] >= 0):
            e.append("part %s: bad height" % r)
        if not (is_num(p.get("x")) and is_num(p.get("y"))):
            e.append("part %s: bad position" % r)
        o = p.get("outline", [])
        if len(o) < 4 or not all(len(v) == 2 and is_num(v[0]) and is_num(v[1]) for v in o):
            e.append("part %s: bad outline" % r)
        if not p.get("pins"):
            e.append("part %s has no pins" % r)
        for q in p.get("pins", []):
            if not isinstance(q.get("name"), str) or not all(is_num(q.get(k)) for k in ("x", "y", "drill", "pad")):
                e.append("part %s: bad pin %r" % (r, q))
            elif q["pad"] <= q["drill"]:
                e.append("part %s pin %s: pad %.2f is not larger than its hole %.2f" % (r, q["name"], q["pad"], q["drill"]))
    a = P.get("amplifier", {})
    for k in ("outline", "standoff_height", "top_height", "holes", "shaft", "terminals_face"):
        if k not in a:
            e.append("amplifier lacks %s" % k)
    if a.get("holes") != ["H5", "H6", "H7", "H8"]:
        e.append("amplifier.holes must be H5..H8")
    s = a.get("shaft", {})
    for k in ("edge", "y", "z_above_board_top", "diameter", "protrusion", "confirmed"):
        if k not in s:
            e.append("amplifier.shaft lacks %s" % k)
    for o in P.get("case_openings", []):
        for k in ("ref", "label", "edge", "centre_along_edge", "width", "z_bottom", "z_top", "confirmed", "note"):
            if k not in o:
                e.append("case opening %r lacks %s" % (o.get("ref"), k))
        if o.get("edge") not in ("N", "S", "E", "W"):
            e.append("case opening %r: bad edge" % o.get("ref"))
    return e


def c_netlist_refs(P, N):
    """Every netlist part is placed and every placed part is in the netlist (holes excepted)."""
    e = []
    net_parts = {r for r, v in N["parts"].items() if v.get("kind") != "hole"}
    net_holes = {r for r, v in N["parts"].items() if v.get("kind") == "hole"}
    placed = set(parts_by_ref(P))
    for r in sorted(net_parts - placed):
        e.append("%s is in the netlist but not placed" % r)
    for r in sorted(placed - net_parts):
        e.append("%s is placed but not in the netlist" % r)
    holes = set(holes_by_ref(P))
    for r in sorted(net_holes ^ holes):
        e.append("hole %s is in only one of netlist and placement" % r)
    return e


def c_netlist_pins(P, N):
    """Pin names of every footprint equal the netlist's pin names."""
    e = []
    for p in P["parts"]:
        r = p["ref"]
        if r not in N["parts"]:
            continue
        want = set(N["parts"][r]["pins"])
        have = [q["name"] for q in p["pins"]]
        if set(have) != want:
            e.append("%s: footprint pins %s, netlist pins %s" % (r, sorted(set(have) - want), sorted(want - set(have))))
        for name in set(have):
            n = have.count(name)
            if n != MULTI_PAD_NAMES.get((r, name), 1):
                e.append("%s: %d pads named %s" % (r, n, name))
    return e


def c_shapes(P, N):
    """Every pin lies inside its own part's outline; the helper "shape" agrees with the outline."""
    e = []
    for p in P["parts"]:
        x0, y0, x1, y1 = bbox(body(p))
        for q in p["pins"]:
            if not (x0 - TOL <= q["x"] <= x1 + TOL and y0 - TOL <= q["y"] <= y1 + TOL):
                e.append("%s pin %s (%.2f, %.2f) is outside the part's own outline" % (p["ref"], q["name"], q["x"], q["y"]))
        s = p.get("shape")
        if s:
            b = bbox(s)
            if not all(close(u, v, 0.05) for u, v in zip(b, (x0, y0, x1, y1))):
                e.append("%s: shape and outline disagree" % p["ref"])
        if x1 - x0 < 0.5 or y1 - y0 < 0.5:
            e.append("%s: outline is degenerate" % p["ref"])
    return e


def c_inside_board(P, N):
    """Bodies at least 1 mm inside the outline (edge connectors may reach their own edge); pads on the board."""
    e = []
    for p in P["parts"]:
        x0, y0, x1, y1 = bbox(body(p))
        margins = {"W": x0, "N": y0, "E": BOARD_W - x1, "S": BOARD_H - y1}
        for side, m in margins.items():
            if p.get("edge") == side:
                if m < -TOL:
                    e.append("%s hangs %.2f mm over the %s edge" % (p["ref"], -m, side))
            elif m < EDGE_MARGIN - TOL:
                e.append("%s is %.2f mm from the %s edge (minimum %.1f)" % (p["ref"], m, side, EDGE_MARGIN))
        for v in p["outline"]:
            for cx, cy in ((2.0, 2.0), (148.0, 2.0), (2.0, 98.0), (148.0, 98.0)):
                in_corner = (abs(v[0] - cx) > 0 and (v[0] - cx) * (cx - 75.0) > 0 and (v[1] - cy) * (cy - 50.0) > 0)
                if in_corner and dist(v, (cx, cy)) > 2.0 + TOL:
                    e.append("%s reaches into the rounded corner at (%.0f, %.0f)" % (p["ref"], cx, cy))
        for q in p["pins"]:
            a, b, c, d = bbox(pad_shape(q))
            if min(a, b, BOARD_W - c, BOARD_H - d) < PAD_EDGE_MARGIN - TOL:
                e.append("%s pad %s is closer than %.1f mm to the board edge" % (p["ref"], q["name"], PAD_EDGE_MARGIN))
    return e


def c_no_overlap(P, N):
    """At least 0.5 mm between any two part bodies (blocks of one terminal row may touch)."""
    e = []
    parts = P["parts"]
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            a, b = parts[i], parts[j]
            g = gap(body(a), body(b))
            if a.get("ganged_with") == b["ref"] and b.get("ganged_with") == a["ref"]:
                if g < -TOL:
                    e.append("%s and %s (one terminal row) overlap by %.2f mm" % (a["ref"], b["ref"], -g))
                continue
            if g < BODY_GAP - TOL:
                e.append("%s and %s: bodies %.2f mm apart (minimum %.1f)" % (a["ref"], b["ref"], g, BODY_GAP))
    return e


# --------------------------------------------------------------------------------------
# courtyards (the KiCad footprints' own keep-clear areas, from design/courtyards.json)
# --------------------------------------------------------------------------------------

_COURTYARDS = {}


def load_courtyards(path=COURTYARDS_JSON):
    """design/courtyards.json, read again only when the file changes."""
    st = os.stat(path)
    key = (path, st.st_mtime_ns, st.st_size)
    if _COURTYARDS.get("key") != key:
        with open(path, encoding="utf-8") as f:
            _COURTYARDS["data"] = json.load(f)
        _COURTYARDS["key"] = key
    return _COURTYARDS["data"]


def cy_turn(lx, ly, rot):
    """A vector in a part's own frame turned onto the board (rot counter-clockwise on screen, y down)."""
    if rot == 0:
        return lx, ly
    if rot == 90:
        return ly, -lx
    if rot == 180:
        return -lx, -ly
    if rot == 270:
        return -ly, lx
    raise ValueError("rotation %r" % (rot,))


def cy_place(shape, ox, oy, rot):
    """One courtyard shape put on the board at a part's position and rotation."""
    if shape["type"] == "circle":
        dx, dy = cy_turn(shape["centre"][0], shape["centre"][1], rot)
        return {"type": "circle", "c": (ox + dx, oy + dy), "r": shape["radius"]}
    pts = []
    for x, y in shape["points"]:
        dx, dy = cy_turn(x, y, rot)
        pts.append((ox + dx, oy + dy))
    return {"type": "polygon", "pts": pts}


def cy_bbox(s):
    if s["type"] == "circle":
        return s["c"][0] - s["r"], s["c"][1] - s["r"], s["c"][0] + s["r"], s["c"][1] + s["r"]
    xs = [p[0] for p in s["pts"]]
    ys = [p[1] for p in s["pts"]]
    return min(xs), min(ys), max(xs), max(ys)


def pt_seg(p, a, b):
    """Distance from point p to the segment a-b."""
    ab = sub(b, a)
    l2 = dot(ab, ab)
    if l2 == 0:
        return dist(p, a)
    t = max(0.0, min(1.0, dot(sub(p, a), ab) / l2))
    return dist(p, (a[0] + t * ab[0], a[1] + t * ab[1]))


def segs_meet(a, b, c, d):
    """True if segments a-b and c-d cross or touch."""
    def side(p, q, r):
        v = cross(sub(q, p), sub(r, p))
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)

    def within(p, q, r):
        return (min(p[0], q[0]) - 1e-9 <= r[0] <= max(p[0], q[0]) + 1e-9
                and min(p[1], q[1]) - 1e-9 <= r[1] <= max(p[1], q[1]) + 1e-9)
    s1, s2, s3, s4 = side(a, b, c), side(a, b, d), side(c, d, a), side(c, d, b)
    if s1 != s2 and s3 != s4:
        return True
    return ((s1 == 0 and within(a, b, c)) or (s2 == 0 and within(a, b, d))
            or (s3 == 0 and within(c, d, a)) or (s4 == 0 and within(c, d, b)))


def pt_in_poly(p, pts):
    """True if p is strictly inside the polygon (even-odd rule)."""
    inside = False
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]):
            x = a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x > p[0]:
                inside = not inside
    return inside


def poly_edges(pts):
    return [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]


def cy_gap(a, b):
    """Clear distance between two placed courtyard shapes: 0 if they touch, negative if they overlap.

    For two overlapping polygons the negative figure is how far one reaches into the other along
    x or y, whichever is less (exact for rectangles, which is what nearly every courtyard is).
    """
    if a["type"] == "circle" and b["type"] == "circle":
        return dist(a["c"], b["c"]) - a["r"] - b["r"]
    if a["type"] == "circle":
        a, b = b, a
    if b["type"] == "circle":
        d = min(pt_seg(b["c"], p, q) for p, q in poly_edges(a["pts"]))
        if pt_in_poly(b["c"], a["pts"]):
            return -d - b["r"]
        return d - b["r"]
    ea, eb = poly_edges(a["pts"]), poly_edges(b["pts"])
    meet = any(segs_meet(p, q, r, s) for p, q in ea for r, s in eb)
    if meet or pt_in_poly(a["pts"][0], b["pts"]) or pt_in_poly(b["pts"][0], a["pts"]):
        ax0, ay0, ax1, ay1 = cy_bbox(a)
        bx0, by0, bx1, by1 = cy_bbox(b)
        return -max(0.0, min(min(ax1, bx1) - max(ax0, bx0), min(ay1, by1) - max(ay0, by0)))
    return min(min(pt_seg(p, r, s), pt_seg(q, r, s), pt_seg(r, p, q), pt_seg(s, p, q))
               for p, q in ea for r, s in eb)


def courtyards_placed(P, C):
    """(ref -> {layer: [placed shapes]}, errors). Each courtyard follows its part's x, y and rotation."""
    e = []
    placed = {}
    things = [(p["ref"], p["x"], p["y"], p.get("rotation", 0),
               sorted([str(q["name"]), q["x"], q["y"]] for q in p["pins"])) for p in P["parts"]]
    things += [(h["ref"], h["x"], h["y"], 0, [["hole", h["x"], h["y"]]]) for h in P["holes"]]
    known = C.get("parts", {})
    for ref, ox, oy, rot, pins in things:
        c = known.get(ref)
        if c is None:
            e.append("%s has no courtyard in courtyards.json (run design/courtyards.py)" % ref)
            continue
        # the courtyard must belong to the footprint the placement has now: same pins in the part's frame
        want = sorted((n, x, y) for n, x, y in c.get("pins_local", []))
        have = []
        for n, x, y in pins:
            lx, ly = cy_turn(x - ox, y - oy, (360 - rot) % 360)
            have.append((n, round(lx, 4) + 0.0, round(ly, 4) + 0.0))
        have.sort()
        if len(want) != len(have) or any(w[0] != h[0] or not close(w[1], h[1], 0.002) or not close(w[2], h[2], 0.002)
                                         for w, h in zip(want, have)):
            e.append("%s: courtyards.json was made for a different footprint (pins differ); run design/courtyards.py" % ref)
            continue
        layers = {}
        for layer in ("F.CrtYd", "B.CrtYd"):
            if c.get(layer):
                layers[layer] = [cy_place(s, ox, oy, rot) for s in c[layer]]
        if not layers:
            e.append("%s: courtyards.json holds no courtyard shape for it" % ref)
            continue
        placed[ref] = layers
    for ref in sorted(set(known) - set(t[0] for t in things)):
        e.append("courtyards.json has %s, which is not in the placement" % ref)
    return placed, e


def courtyard_gaps(P, C=None, within=1.0):
    """[(gap, ref a, ref b)] for every pair of courtyards closer than `within`, nearest first."""
    C = load_courtyards() if C is None else C
    placed, _ = courtyards_placed(P, C)
    refs = sorted(placed)
    boxes = {}
    for r in refs:
        for layer, shapes in placed[r].items():
            for s in shapes:
                boxes.setdefault(r, []).append((layer, s, cy_bbox(s)))
    out = []
    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            best = None
            for la, sa, ba in boxes[refs[i]]:
                for lb, sb, bb in boxes[refs[j]]:
                    if la != lb:
                        continue
                    if (ba[0] - bb[2] > within or bb[0] - ba[2] > within
                            or ba[1] - bb[3] > within or bb[1] - ba[3] > within):
                        continue
                    g = cy_gap(sa, sb)
                    if best is None or g < best:
                        best = g
            if best is not None and best <= within:
                out.append((best, refs[i], refs[j]))
    out.sort()
    return out


def c_courtyards(P, N):
    """No two footprint courtyards overlap or come closer than 0.05 mm, except J2/J10 (declared as one ganged row)."""
    e = []
    try:
        C = load_courtyards()
    except (OSError, ValueError) as exc:
        return ["cannot read design/courtyards.json (%s): run design/courtyards.py with KiCad's Python" % exc]
    _, errs = courtyards_placed(P, C)
    e.extend(errs)
    declared = {}
    for g in P.get("ganged", []):
        pair = frozenset(g.get("refs", []))
        if pair not in GANGED_ALLOWED:
            e.append("ganged pair %s is not allowed: only J2/J10 may have overlapping courtyards" % sorted(g.get("refs", [])))
            continue
        if len(str(g.get("reason", "")).strip()) < 20:
            e.append("ganged pair %s must give its reason" % sorted(pair))
            continue
        if g.get("courtyards_overlap_by") != GANGED_ALLOWED[pair]:
            e.append("ganged pair %s must declare courtyards_overlap_by = %.2f" % (sorted(pair), GANGED_ALLOWED[pair]))
            continue
        declared[pair] = GANGED_ALLOWED[pair]
    by = parts_by_ref(P)
    for g, a, b in courtyard_gaps(P, C, within=COURTYARD_GAP + 0.5):
        pair = frozenset((a, b))
        if pair in declared:
            pa, pb = by.get(a, {}), by.get(b, {})
            if pa.get("ganged_with") != b or pb.get("ganged_with") != a:
                e.append("%s and %s are declared ganged but their parts do not name each other" % (a, b))
            if -g > declared[pair] + 0.01:
                e.append("courtyards of %s and %s overlap by %.2f mm, more than the %.2f mm their ganging allows"
                         % (a, b, -g, declared[pair]))
            continue
        if g < -TOL:
            e.append("courtyards of %s and %s overlap by %.2f mm" % (a, b, -g))
        elif g < COURTYARD_GAP - 1e-6:
            e.append("courtyards of %s and %s are %.3f mm apart (minimum %.2f; touching counts as overlapping)"
                     % (a, b, max(g, 0.0) + 0.0, COURTYARD_GAP))
    return e


def c_pad_clearance(P, N):
    """At least 0.6 mm of clearance between pads of different parts."""
    e = []
    pads = [(p["ref"], q["name"], pad_shape(q)) for p in P["parts"] for q in p["pins"]]
    for i in range(len(pads)):
        ri, ni, si = pads[i]
        bi = bbox(si)
        for j in range(i + 1, len(pads)):
            rj, nj, sj = pads[j]
            if ri == rj:
                continue
            bj = bbox(sj)
            if bj[0] - bi[2] > 1.0 or bi[0] - bj[2] > 1.0 or bj[1] - bi[3] > 1.0 or bi[1] - bj[3] > 1.0:
                continue
            g = gap(si, sj)
            if g < PAD_GAP - TOL:
                e.append("pads %s.%s and %s.%s are %.2f mm apart (minimum %.1f)" % (ri, ni, rj, nj, g, PAD_GAP))
    return e


def c_mounting_holes(P, N):
    """H1-H4: 3.2 mm, near the corners, 4 mm or more from each edge, 7 mm clear. H5-H8: 76.2 x 43.94, 6 mm clear."""
    e = []
    H = holes_by_ref(P)
    for r in ("H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8"):
        if r not in H:
            e.append("hole %s is missing" % r)
    if e:
        return e
    corners = set()
    for r in ("H1", "H2", "H3", "H4"):
        h = H[r]
        if not close(h["diameter"], CASE_HOLE_DIA):
            e.append("%s diameter %.2f, want %.1f" % (r, h["diameter"], CASE_HOLE_DIA))
        dx, dy = min(h["x"], BOARD_W - h["x"]), min(h["y"], BOARD_H - h["y"])
        if dx < CASE_HOLE_EDGE_MIN - TOL or dy < CASE_HOLE_EDGE_MIN - TOL:
            e.append("%s is closer than %.0f mm to an edge" % (r, CASE_HOLE_EDGE_MIN))
        if dx > CASE_HOLE_CORNER_MAX or dy > CASE_HOLE_CORNER_MAX:
            e.append("%s at (%.2f, %.2f) is not near a corner (see the report: say where it moved)" % (r, h["x"], h["y"]))
        corners.add((h["x"] < 75.0, h["y"] < 50.0))
    if len(corners) != 4:
        e.append("H1-H4 do not cover four different corners")
    a = H["H5"], H["H6"], H["H7"], H["H8"]
    xs = sorted(h["x"] for h in a)
    ys = sorted(h["y"] for h in a)
    if not (close(xs[0], xs[1]) and close(xs[2], xs[3]) and close(xs[2] - xs[0], AMP_HOLE_RECT[0])):
        e.append("H5-H8 are not %.2f mm apart in x" % AMP_HOLE_RECT[0])
    if not (close(ys[0], ys[1]) and close(ys[2], ys[3]) and close(ys[2] - ys[0], AMP_HOLE_RECT[1])):
        e.append("H5-H8 are not %.2f mm apart in y" % AMP_HOLE_RECT[1])
    for h in a:
        if not 2.6 <= h["diameter"] <= 2.9:
            e.append("%s diameter %.2f is not an M2.5 clearance hole" % (h["ref"], h["diameter"]))
    for h in P["holes"]:
        clear = (CASE_HOLE_CLEAR if h["ref"] in ("H1", "H2", "H3", "H4") else AMP_HOLE_CLEAR) / 2.0
        zone = circ(h["x"], h["y"], clear)
        for p in P["parts"]:
            if gap(zone, body(p)) < -TOL:
                e.append("%s: the body of %s is inside its %.0f mm clear area" % (h["ref"], p["ref"], 2 * clear))
            for q in p["pins"]:
                if gap(zone, pad_shape(q)) < -TOL:
                    e.append("%s: pad %s.%s is inside its clear area" % (h["ref"], p["ref"], q["name"]))
        for g in P["holes"]:
            if g is not h and dist((g["x"], g["y"]), (h["x"], h["y"])) < clear + g["diameter"] / 2.0:
                e.append("%s and %s are too close" % (h["ref"], g["ref"]))
    return e


def plug_envelopes(P):
    """Space taken outside the board by plugs and by the volume shaft: (owner, rect)."""
    out = []
    by = parts_by_ref(P)
    for r in PLUGGABLES:
        if r in by and "mating" in by[r]:
            p = by[r]
            x0, y0, x1, y1 = bbox(body(p))
            d = SIDE_VEC[p["mating"]["side"]]
            out.append((r + " plug", rect(x0 + min(d[0], 0) * PLUG_STICKS_OUT, y0 + min(d[1], 0) * PLUG_STICKS_OUT,
                                          x1 + max(d[0], 0) * PLUG_STICKS_OUT, y1 + max(d[1], 0) * PLUG_STICKS_OUT)))
    for r in ("U1", "U2"):
        if r in by and "usb" in by[r]:
            u = by[r]["usb"]
            d = SIDE_VEC[u["edge"]]
            c, f = u["centre_along_edge"], u["face_coord"]
            if u["edge"] in "EW":
                out.append((r + " USB plug", rect(f, c - 5.5, f + d[0] * 30.0, c + 5.5)))
            else:
                out.append((r + " USB plug", rect(c - 5.5, f, c + 5.5, f + d[1] * 30.0)))
    if "J1" in by:
        x0, y0, x1, y1 = bbox(body(by["J1"]))
        out.append(("J1 plug", rect(x0 - 30.0, y0, x0, y1)))
    if "J7" in by:
        x0, y0, x1, y1 = bbox(body(by["J7"]))
        out.append(("J7 plug", rect(x0, y1, x1, y1 + 30.0)))
    a = P["amplifier"]
    ar = amp_rect(P)
    s = a["shaft"]
    out.append(("volume shaft", rect(ar["x1"], s["y"] - 6.0, ar["x1"] + s["protrusion"], s["y"] + 6.0)))
    return out


def c_screwdriver_access(P, N):
    """A 7 mm column above each case screw H1-H4 is free with every part, plug and the amplifier fitted."""
    e = []
    H = holes_by_ref(P)
    ar = amp_rect(P)
    for r in ("H1", "H2", "H3", "H4"):
        if r not in H:
            continue
        col = circ(H[r]["x"], H[r]["y"], CASE_HOLE_CLEAR / 2.0)
        if gap(col, ar) < -TOL:
            e.append("%s is covered by the amplifier" % r)
        for p in P["parts"]:
            if gap(col, body(p)) < -TOL:
                e.append("%s is covered by %s" % (r, p["ref"]))
        for who, env in plug_envelopes(P):
            if gap(col, env) < -TOL:
                e.append("%s is covered by the %s" % (r, who))
    return e


def c_amplifier(P, N):
    """Amplifier: right size, in the north-east, inputs east, terminals west, on H5-H8, heights add up."""
    e = []
    a = P["amplifier"]
    ar = amp_rect(P)
    w, h = ar["x1"] - ar["x0"], ar["y1"] - ar["y0"]
    if not (close(w, AMP_SIZE[0]) and close(h, AMP_SIZE[1])):
        e.append("amplifier outline is %.2f x %.2f, want %.2f x %.2f (long side along x)" % (w, h, AMP_SIZE[0], AMP_SIZE[1]))
    if ar["x0"] < 0 or ar["y0"] < 0 or ar["x1"] > BOARD_W or ar["y1"] > BOARD_H:
        e.append("amplifier is not wholly over the board")
    if not ((ar["x0"] + ar["x1"]) / 2.0 > 75.0 and (ar["y0"] + ar["y1"]) / 2.0 < 50.0):
        e.append("amplifier is not in the north-east")
    if BOARD_W - ar["x1"] > 2.0:
        e.append("amplifier's east edge is %.2f mm from the board's east edge (want 2 mm or less)" % (BOARD_W - ar["x1"]))
    if a.get("terminals_face") != "W":
        e.append("amplifier terminals must face west")
    if a.get("inputs_face", "E") != "E":
        e.append("amplifier inputs must face east")
    H = holes_by_ref(P)
    if all(r in H for r in ("H5", "H6", "H7", "H8")):
        xs = [H[r]["x"] for r in ("H5", "H6", "H7", "H8")]
        ys = [H[r]["y"] for r in ("H5", "H6", "H7", "H8")]
        mx = (AMP_SIZE[0] - AMP_HOLE_RECT[0]) / 2.0
        my = (AMP_SIZE[1] - AMP_HOLE_RECT[1]) / 2.0
        if not (close(min(xs) - ar["x0"], mx, 0.01) and close(ar["x1"] - max(xs), mx, 0.01)
                and close(min(ys) - ar["y0"], my, 0.01) and close(ar["y1"] - max(ys), my, 0.01)):
            e.append("H5-H8 are not centred in the amplifier outline (3.935 and 3.43 mm in from its edges)")
    so = a.get("standoff_height", 0)
    if not 6.0 <= so <= 12.0:
        e.append("standoff height %.1f is outside 6 to 12 mm" % so)
    if not close(a.get("top_height", 0), so + AMP_OVERALL_HEIGHT, 0.01):
        e.append("amplifier top height must be standoff + %.2f" % AMP_OVERALL_HEIGHT)
    s = a["shaft"]
    if s.get("edge") != "E" or s.get("diameter") != 6.0 or s.get("protrusion") != 14.0 or s.get("confirmed") is not False:
        e.append("amplifier.shaft must be edge E, 6.0 diameter, 14.0 long, confirmed false")
    if not ar["y0"] + 4 <= s.get("y", -1) <= ar["y1"] - 4:
        e.append("volume shaft y is outside the amplifier")
    if not so < s.get("z_above_board_top", -1) < a.get("top_height", 0):
        e.append("volume shaft height is not between the amplifier's underside and its top")
    return e


def c_amp_east_margin(P, N):
    """Amplifier's east edge at least 1.5 mm inside the board's east edge: clear of the case wall with the full outline tolerance."""
    e = []
    a = P["amplifier"]
    ar = amp_rect(P)
    margin = BOARD_W - ar["x1"]
    if margin < AMP_EAST_MIN - TOL:
        e.append("amplifier's east edge is only %.2f mm inside the board's east edge (minimum %.1f)" % (margin, AMP_EAST_MIN))
    H = holes_by_ref(P)
    if "H6" in H and "H8" in H:
        # the same figure from the holes the amplifier is really screwed to
        from_holes = BOARD_W - (max(H["H6"]["x"], H["H8"]["x"]) + (AMP_SIZE[0] - AMP_HOLE_RECT[0]) / 2.0)
        if from_holes < AMP_EAST_MIN - TOL:
            e.append("H6/H8 put the amplifier's east edge only %.2f mm inside the board's east edge (minimum %.1f)"
                     % (from_holes, AMP_EAST_MIN))
    else:
        e.append("H6/H8 are missing")
    if not close(a.get("east_edge_inside_board_by", -1), margin, 0.01):
        e.append("amplifier.east_edge_inside_board_by does not match the outline (%.2f)" % margin)
    if a.get("outline_tolerance") != AMP_OUTLINE_TOLERANCE:
        e.append("amplifier.outline_tolerance must be %.1f" % AMP_OUTLINE_TOLERANCE)
    elif margin - a["outline_tolerance"] < 0.5 - TOL:
        e.append("amplifier's east edge is less than 0.5 mm inside the board once the outline tolerance is used up")
    return e


def c_under_amplifier(P, N):
    """Nothing taller than (standoff - 3 mm) under the amplifier; no socketed module under it at all."""
    e = []
    ar = amp_rect(P)
    limit = P["amplifier"]["standoff_height"] - AMP_UNDER_MARGIN
    for p in P["parts"]:
        if gap(body(p), ar) < -TOL:
            if tallest(p) > limit + TOL:
                e.append("%s (%.1f mm tall) is under the amplifier (limit %.1f mm)" % (p["ref"], tallest(p), limit))
            if p["ref"] in ("U1", "U2"):
                e.append("%s cannot be pulled straight up: it is under the amplifier" % p["ref"])
    return e


def c_amp_hookup(P, N):
    """J2/J10 just west of the amplifier's terminals with 12 mm of wire room; wires do not cross; J3 in reach."""
    e = []
    by = parts_by_ref(P)
    ar = amp_rect(P)
    a = P["amplifier"]
    term = {t["name"]: t["y"] for t in a.get("terminals", [])}
    for r in ("J2", "J10"):
        p = by[r]
        if p.get("wire_entry", {}).get("side") != "E":
            e.append("%s wire entry must face east, toward the amplifier" % r)
            continue
        xs = [q["x"] for q in p["pins"]]
        ys = [q["y"] for q in p["pins"]]
        worst_face = max(xs) + (SCREW_DEPTH - SCREW_ROW_TO_ENTRY)     # if the row is 5.2 from the entry face
        room = ar["x0"] - worst_face
        if room < WIRE_ROOM_MIN - TOL:
            e.append("%s: only %.2f mm of wire room to the amplifier (minimum %.0f)" % (r, room, WIRE_ROOM_MIN))
        if room > WIRE_ROOM_MAX:
            e.append("%s is %.1f mm from the amplifier's terminals: not 'just west' of them" % (r, room))
        if min(ys) < ar["y0"] or max(ys) > ar["y1"]:
            e.append("%s is not opposite the amplifier's terminal edge" % r)
        zone = rect(max(xs) + SCREW_ROW_TO_ENTRY, min(ys) - 2.54, ar["x0"], max(ys) + 2.54)
        for o in P["parts"]:
            if o["ref"] not in ("J2", "J10") and gap(zone, body(o)) < -TOL and tallest(o) > 0:
                e.append("%s stands in the wire path between %s and the amplifier" % (o["ref"], r))

    def order(ref, net_a, net_b, t_a, t_b):
        ya = pins_on_net(N, by[ref], net_a)
        yb = pins_on_net(N, by[ref], net_b)
        if len(ya) != 1 or len(yb) != 1 or t_a not in term or t_b not in term:
            e.append("%s: cannot find %s / %s or amplifier terminals %s / %s" % (ref, net_a, net_b, t_a, t_b))
            return
        if (ya[0][1] - yb[0][1]) * (term[t_a] - term[t_b]) <= 0:
            e.append("%s: the wires to %s and %s would cross" % (ref, t_a, t_b))

    order("J2", "+12V", "GND", "PWR+", "PWR-")
    order("J10", "SPK_P", "SPK_N", "R+", "R-")
    j2y = [q["y"] for q in by["J2"]["pins"]]
    j10y = [q["y"] for q in by["J10"]["pins"]]
    if "PWR+" in term and "R+" in term:
        if (sum(j2y) / 2.0 - sum(j10y) / 2.0) * (term["PWR+"] - term["R+"]) <= 0:
            e.append("J2 and J10 are in the opposite order to the amplifier's power and right-speaker terminals")
    # J3 to the amplifier's line-in: the cable is 300 mm
    j3 = by["J3"]
    cx = sum(q["x"] for q in j3["pins"]) / 3.0
    cy = sum(q["y"] for q in j3["pins"]) / 3.0
    li = a.get("line_in", {})
    if li:
        run = abs(cx - (li["x0"] + li["x1"]) / 2.0) + abs(cy - li["y"]) + a["top_height"]
        if run > 250.0:
            e.append("J3 is %.0f mm of cable from the amplifier's line-in (the cable is 300 mm)" % run)
    else:
        e.append("amplifier.line_in is missing")
    for r in ("J2", "J3", "J10"):
        if gap(body(by[r]), ar) < 0.5:
            e.append("%s is under or against the amplifier: its screws or plug cannot be reached" % r)
    return e


def c_edge_map(P, N):
    """West: sound USB, Pico USB, J1 (J1B near). South: J7 (jack, flush), J11, J4, J5, J6 in that order, 3 mm apart. North: nothing."""
    e = []
    by = parts_by_ref(P)
    at = {}
    for p in P["parts"]:
        if "edge" in p:
            at.setdefault(p["edge"], set()).add(p["ref"])
    if at.get("W", set()) != {"U1", "U2", "J1"}:
        e.append("west edge must hold exactly U1 (Pico USB), U2 (sound USB) and J1, got %s" % sorted(at.get("W", [])))
    if at.get("S", set()) - {"J1B"} != set(SOUTH_ORDER):
        e.append("south edge must hold J7, J11, J4, J5, J6 (and optionally J1B), got %s" % sorted(at.get("S", [])))
    if at.get("N") or at.get("E"):
        e.append("no part may sit on the north or east edge: %s" % sorted(at.get("N", set()) | at.get("E", set())))
    for p in P["parts"]:
        for k in ("wire_entry", "mating", "usb"):
            side = p.get(k, {}).get("side") or p.get(k, {}).get("edge")
            if side == "N":
                e.append("%s faces the north edge: nothing that needs a cable may be there" % p["ref"])
            if side and "edge" in p and side != p["edge"]:
                e.append("%s sits on the %s edge but opens toward %s" % (p["ref"], p["edge"], side))
    for o in P["case_openings"]:
        if o["edge"] == "N":
            e.append("case opening %s is on the north edge" % o["ref"])
    # J1: face flush with the west edge
    if "J1" in by:
        x0 = bbox(body(by["J1"]))[0]
        if not -TOL <= x0 <= 0.5:
            e.append("J1's front face is %.2f mm from the west edge" % x0)
        if by["J1"].get("mating", {}).get("side") != "W":
            e.append("J1 must open toward the west")
    # J1B near J1
    if "J1" in by and "J1B" in by:
        g = gap(body(by["J1"]), body(by["J1B"]))
        if g > 15.0:
            e.append("J1B is %.1f mm from J1: not near it" % g)
    # south-edge connectors: open face at the edge, in order, 3 mm apart
    row = [r for r in ["J1B"] + SOUTH_ORDER if r in by and by[r].get("edge") == "S"]
    for r in row:
        p = by[r]
        if r in JACKS:
            # a barrel jack: its front face flush with the edge, like J1 on the west edge
            y1 = bbox(body(p))[3]
            if p.get("mating", {}).get("side") != "S":
                e.append("%s must open toward the south" % r)
            if not BOARD_H - 0.5 - TOL <= y1 <= BOARD_H + TOL:
                e.append("%s's front face is %.2f mm from the south edge (want flush, 0 to 0.5)" % (r, BOARD_H - y1))
        elif r in PLUGGABLES:
            face = max(q["y"] for q in p["pins"]) + PLUG_ROW_TO_FACE
            if p.get("mating", {}).get("side") != "S":
                e.append("%s's open face must point south" % r)
            if not BOARD_H - 1.0 - TOL <= face <= BOARD_H + TOL:
                e.append("%s's open face is at y = %.2f, want 99 to 100" % (r, face))
        else:
            row_y = max(q["y"] for q in p["pins"])
            if p.get("wire_entry", {}).get("side") != "S":
                e.append("%s's wire entry must point south" % r)
            lo, hi = row_y + SCREW_ROW_TO_ENTRY, row_y + (SCREW_DEPTH - SCREW_ROW_TO_ENTRY)
            if lo < BOARD_H - 1.0 - TOL or hi > BOARD_H + TOL:
                e.append("%s's wire-entry face is at y = %.2f to %.2f, want 99 to 100" % (r, lo, hi))
    xs = {r: bbox(body(by[r])) for r in row}
    mids = [(xs[r][0] + xs[r][2]) / 2.0 for r in SOUTH_ORDER if r in xs]
    if mids != sorted(mids) or len(mids) != len(SOUTH_ORDER):
        e.append("south edge order must be J7, J11, J4, J5, J6 from west to east")
    ordered = sorted(row, key=lambda r: xs[r][0])
    for a, b in zip(ordered, ordered[1:]):
        g = xs[b][0] - xs[a][2]
        if g < SOUTH_HOUSING_GAP - TOL:
            e.append("%s and %s housings are %.2f mm apart (minimum %.0f)" % (a, b, g, SOUTH_HOUSING_GAP))
    for r, text in SOUTH_LABELS.items():
        if r in by and by[r].get("label") != text:
            e.append("%s must be labelled %r, got %r" % (r, text, by[r].get("label")))
    if P["amplifier"]["shaft"].get("edge") != "E":
        e.append("the volume shaft must be on the east edge")
    return e


def c_usb(P, N):
    """Module USB connectors point west with the outer face 0 to 1 mm inside the board edge."""
    e = []
    by = parts_by_ref(P)
    spec = {"U1": ("GP0", PICO_PIN1_FROM_USB_EDGE, (PICO_USB_OVERHANG, PICO_USB_OVERHANG), "VBUS"),
            "U2": ("VIN", FX_FIRST_PIN_FROM_USB_EDGE, FX_USB_OVERHANG, "RST")}
    for r, (first, inset, (lo, hi), other) in spec.items():
        p = by[r]
        u = p.get("usb", {})
        if u.get("edge") != "W":
            e.append("%s USB must point west" % r)
            continue
        fx, fy = pin_xy(p, first)
        west_most = min(q["x"] for q in p["pins"])
        if not close(fx, west_most):
            e.append("%s: pin %s is not at the USB (west) end" % (r, first))
        pcb_edge = fx - inset
        face_min, face_max = pcb_edge - hi, pcb_edge - lo
        nominal = pcb_edge - (lo + hi) / 2.0
        if not close(u.get("face_coord", -99), nominal, 0.01):
            e.append("%s: usb.face_coord %.3f, worked out from the pins %.3f" % (r, u.get("face_coord", -99), nominal))
        if not -TOL <= nominal <= 1.0 + TOL:
            e.append("%s USB face is %.2f mm inside the edge (want 0 to 1)" % (r, nominal))
        if face_min < -0.05 or face_max > 1.05:
            e.append("%s USB face could be %.2f to %.2f mm inside the edge" % (r, face_min, face_max))
        centre = (fy + pin_xy(p, other)[1]) / 2.0
        if not close(u.get("centre_along_edge", -99), centre, 0.01):
            e.append("%s: USB centre along the edge %.2f, worked out from the pins %.2f" % (r, u.get("centre_along_edge", -99), centre))
        # room to pull the module straight up: nothing else over its outline
        b = body(p)
        if gap(b, amp_rect(P)) < 2.0:
            e.append("%s is under or against the amplifier" % r)
        for who, env in plug_envelopes(P):
            if not who.startswith(r) and gap(b, env) < -TOL:
                e.append("%s is under the %s" % (r, who))
    return e


def c_pico(P, N):
    """Pico socket: two rows 17.78 apart at 2.54, pin 1 (GP0) at the USB end, numbering as on the datasheet."""
    e = []
    p = parts_by_ref(P)["U1"]
    if len(p["pins"]) != 40:
        return ["U1 has %d pins, want 40" % len(p["pins"])]
    # Datasheet top view, USB at the top: pin 1 top-left, 20 bottom-left, 21 bottom-right, 40 top-right.
    # Turn it a quarter turn counter-clockwise so the USB points west: pin 1 is the west end of the
    # SOUTH row, pins 1 to 20 run east; pin 40 is the west end of the NORTH row.
    g = pin_xy(p, "GP0")
    for n in range(1, 21):
        want = (g[0] + PICO_PITCH * (n - 1), g[1])
        if not pt_close(pin_xy(p, PICO_PINS[n - 1]), want):
            e.append("U1 pin %d (%s) at %s, want %s" % (n, PICO_PINS[n - 1], pin_xy(p, PICO_PINS[n - 1]), want))
    for n in range(21, 41):
        want = (g[0] + PICO_PITCH * (40 - n), g[1] - PICO_ROW_SPACING)
        if not pt_close(pin_xy(p, PICO_PINS[n - 1]), want):
            e.append("U1 pin %d (%s) at %s, want %s" % (n, PICO_PINS[n - 1], pin_xy(p, PICO_PINS[n - 1]), want))
    x0, y0, x1, y1 = bbox(body(p))
    pcb = (g[0] - PICO_PIN1_FROM_USB_EDGE, g[1] - PICO_ROW_SPACING - PICO_ROW_FROM_LONG_EDGE,
           g[0] - PICO_PIN1_FROM_USB_EDGE + PICO_PCB[0], g[1] + PICO_ROW_FROM_LONG_EDGE)
    if x0 > pcb[0] + TOL or y0 > pcb[1] + TOL or x1 < pcb[2] - TOL or y1 < pcb[3] - TOL:
        e.append("U1 outline does not cover the 51 x 21 mm Pico")
    if (x1 - x0) > PICO_PCB[0] + 1.0 or (y1 - y0) > PICO_PCB[1] + 1.0:
        e.append("U1 outline is more than 1 mm larger than the Pico")
    for q in p["pins"]:
        if not 0.95 <= q["drill"] <= 1.1:
            e.append("U1 pin %s drill %.2f (socket strips want about 1.0)" % (q["name"], q["drill"]))
            break
    if p.get("height", 0) < 12.04:
        e.append("U1 height is below the Pico's own board (12.04 mm up in sockets)")
    return e


def c_audiofx(P, N):
    """Sound board socket: rows 20.32 apart, 11 + 11 pins, order as printed on the board, first pin 7.239 from the USB edge."""
    e = []
    p = parts_by_ref(P)["U2"]
    if len(p["pins"]) != 22:
        return ["U2 has %d pins, want 22" % len(p["pins"])]
    # Top view with the USB at the left (west): top (north) row then bottom (south) row, west to east.
    v = pin_xy(p, "VIN")
    for i, name in enumerate(FX_TOP_ROW):
        if not pt_close(pin_xy(p, name), (v[0] + 2.54 * i, v[1])):
            e.append("U2 %s at %s, want %s" % (name, pin_xy(p, name), (v[0] + 2.54 * i, v[1])))
    for i, name in enumerate(FX_BOTTOM_ROW):
        if not pt_close(pin_xy(p, name), (v[0] + 2.54 * i, v[1] + FX_ROW_SPACING)):
            e.append("U2 %s at %s, want %s" % (name, pin_xy(p, name), (v[0] + 2.54 * i, v[1] + FX_ROW_SPACING)))
    x0, y0, x1, y1 = bbox(body(p))
    want = (v[0] - FX_FIRST_PIN_FROM_USB_EDGE, v[1] - (FX_PCB[1] - FX_ROW_SPACING) / 2.0)
    if not (close(x0, want[0], 0.01) and close(y0, want[1], 0.01)
            and close(x1 - x0, FX_PCB[0], 0.01) and close(y1 - y0, FX_PCB[1], 0.01)):
        e.append("U2 outline is not the 38.1 x 22.86 board with VIN 7.239 mm from its USB edge")
    return e


def c_regulator(P, N):
    """U3: five holes PG, EN, VIN, GND, VOUT at 2.54; Murata front and Pololu body on the correct sides."""
    e = []
    p = parts_by_ref(P)["U3"]
    if [q["name"] for q in p["pins"]] != REG_ROW:
        e.append("U3 pins must be listed PG, EN, VIN, GND, VOUT")
    try:
        pts = [pin_xy(p, n) for n in REG_ROW]
    except KeyError as exc:
        return e + [str(exc)]
    if not in_line(pts, REG_PITCH):
        e.append("U3: PG, EN, VIN, GND, VOUT are not in one row at 2.54 mm in that order")
        return e
    d = unit(sub(pts[4], pts[0]))                     # along the row, PG toward VOUT
    front = (-d[1], d[0])                             # the side for which cross(d, front) > 0
    # Seen from above with the row reading PG..VOUT left to right, the Murata's front faces the
    # viewer (bottom of the page) and the Pololu reaches away from the viewer.
    m, po = p.get("murata_body"), p.get("pololu_body")
    if not m or not po:
        return e + ["U3 lacks murata_body / pololu_body"]
    gnd = pts[3]

    def extent(shape, direction):
        x0, y0, x1, y1 = bbox(shape)
        return max(dot(sub(c, gnd), direction) for c in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)))

    w, f, b = MURATA_KEEPOUT
    if not (close(extent(m, front), f, 0.01) and close(extent(m, (-front[0], -front[1])), b, 0.01)):
        e.append("U3: Murata body must reach %.1f mm in front of the row and %.1f behind it" % (f, b))
    if not (close(extent(m, d), w / 2.0, 0.01) and close(extent(m, (-d[0], -d[1])), w / 2.0, 0.01)):
        e.append("U3: Murata body must be %.1f wide, centred on GND" % w)
    back = (-front[0], -front[1])
    if not (close(extent(po, back), POLOLU_SIZE - POLOLU_ROW_FROM_EDGE, 0.01)
            and close(extent(po, front), POLOLU_ROW_FROM_EDGE, 0.01)):
        e.append("U3: Pololu must reach 16.51 mm behind the row (away from the Murata's front) and 1.27 in front")
    along_lo = extent(po, (-d[0], -d[1])) - 3 * REG_PITCH      # beyond PG
    along_hi = extent(po, d) + 3 * REG_PITCH                    # beyond PG, toward VOUT
    if not (close(along_lo, POLOLU_ROW_FROM_EDGE, 0.01) and close(along_hi, POLOLU_SIZE - POLOLU_ROW_FROM_EDGE, 0.01)):
        e.append("U3: Pololu must start 1.27 mm before PG and end 16.51 mm after it along the row")
    x0, y0, x1, y1 = bbox(body(p))
    for s in (m, po):
        a = bbox(s)
        if a[0] < x0 - TOL or a[1] < y0 - TOL or a[2] > x1 + TOL or a[3] > y1 + TOL:
            e.append("U3 outline does not cover both regulators")
    for q in p["pins"]:
        if not 1.0 <= q["drill"] <= 1.1:
            e.append("U3 hole %s is %.2f mm, want 1.0 to 1.1" % (q["name"], q["drill"]))
    return e


def c_to220(P, N):
    """Q1, Q2, Q3: upright TO-220, G D S at 2.54 reading left to right from the printed front, tab behind."""
    e = []
    by = parts_by_ref(P)
    for r in ("Q1", "Q2", "Q3"):
        p = by[r]
        try:
            g, d, s = (pin_xy(p, n) for n in TO220_ORDER)
        except KeyError as exc:
            e.append(str(exc))
            continue
        if not in_line([g, d, s], TO220_PITCH):
            e.append("%s: G, D, S are not in a row at 2.54 mm with D in the middle" % r)
            continue
        side = p.get("tab", {}).get("side")
        if side not in SIDE_VEC:
            e.append("%s: tab side is not given" % r)
            continue
        t = SIDE_VEC[side]
        # Looking from the front toward the tab, G is on the left and S on the right.
        if cross(sub(s, g), t) >= 0:
            e.append("%s: pin row is mirrored (from the printed front it must read G, D, S left to right)" % r)
        x0, y0, x1, y1 = bbox(body(p))
        along = (x1 - x0) if abs(t[1]) > 0 else (y1 - y0)
        deep = (y1 - y0) if abs(t[1]) > 0 else (x1 - x0)
        if not close(along, TO220_WIDTH, 0.01):
            e.append("%s body is %.2f wide, want %.1f" % (r, along, TO220_WIDTH))
        if not 4.9 - TOL <= deep <= 6.0:
            e.append("%s body is %.2f deep, want 4.9 to 6.0" % (r, deep))
        mid = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
        if abs(dot(sub(mid, d), (abs(t[1]), abs(t[0])))) > 0.01:
            e.append("%s body is not centred on the drain pin" % r)
        if p["height"] < 17.8:
            e.append("%s is not standing upright (height %.1f)" % (r, p["height"]))
        for q in p["pins"]:
            if not 1.2 <= q["drill"] <= 1.4:
                e.append("%s hole %s is %.2f mm, want about 1.3" % (r, q["name"], q["drill"]))
    return e


def c_dip_parts(P, N):
    """U4 (DIP-14, rows 7.62), SW2 (rows 7.62), SW1 (6.5 x 4.5), J1 and J7 (three slots as on the Wurth drawing; 2.0 / 2.5 mm pins)."""
    e = []
    by = parts_by_ref(P)
    u = by["U4"]
    try:
        left = [pin_xy(u, str(i)) for i in range(1, 8)]
        right = [pin_xy(u, str(i)) for i in range(8, 15)]
        if not (in_line(left, DIP_PITCH) and in_line(right, DIP_PITCH)):
            e.append("U4: pins 1-7 and 8-14 must each be a row at 2.54 mm")
        elif not (close(dist(left[0], right[6]), DIP_ROW_SPACING) and close(dist(left[6], right[0]), DIP_ROW_SPACING)):
            e.append("U4: rows are not 7.62 mm apart with pin 14 opposite pin 1")
        elif cross(sub(left[6], left[0]), sub(right[0], left[6])) >= 0:
            e.append("U4: numbering is mirrored (seen from above it must run counter-clockwise)")
    except KeyError as exc:
        e.append(str(exc))
    s = by["SW2"]
    try:
        a = [pin_xy(s, "%dA" % i) for i in range(1, 5)]
        b = [pin_xy(s, "%dB" % i) for i in range(1, 5)]
        if not (in_line(a, DIP_PITCH) and in_line(b, DIP_PITCH)):
            e.append("SW2: each row must be at 2.54 mm")
        elif not all(close(dist(a[i], b[i]), DIP_ROW_SPACING) for i in range(4)):
            e.append("SW2: rows are not 7.62 mm apart")
    except KeyError as exc:
        e.append(str(exc))
    t = by["SW1"]
    ones = sorted((q["x"], q["y"]) for q in t["pins"] if q["name"] == "1")
    twos = sorted((q["x"], q["y"]) for q in t["pins"] if q["name"] == "2")
    if len(ones) != 2 or len(twos) != 2:
        e.append("SW1 must have two holes named 1 and two named 2")
    else:
        if not (close(dist(ones[0], ones[1]), TACT_HOLES[0]) and close(dist(twos[0], twos[1]), TACT_HOLES[0])):
            e.append("SW1: holes with the same name must be 6.5 mm apart")
        if not close(min(dist(ones[0], w) for w in twos), TACT_HOLES[1]):
            e.append("SW1: the two rows must be 4.5 mm apart")
    for ref, (want_side, want_pin) in JACKS.items():
        if ref not in by:
            e.append("%s (barrel jack) is missing" % ref)
            continue
        j = by[ref]
        side = j.get("mating", {}).get("side")
        if side != want_side:
            e.append("%s must open toward %s, got %s" % (ref, want_side, side))
        if side in SIDE_VEC:
            out = SIDE_VEC[side]
            into = (-out[0], -out[1])
            x0, y0, x1, y1 = bbox(body(j))
            face = {"W": x0, "E": x1, "N": y0, "S": y1}[side]
            p1 = pin_xy(j, "1")
            right = (-into[1], into[0])                    # terminal 3 is on this side (cross(into, right) > 0)
            for name, (across, back) in JACK_PADS.items():
                q = pin_xy(j, name)
                depth = dot(q, into) - face * (into[0] + into[1])
                off = dot(sub(q, p1), right)
                if not (close(depth, back, 0.01) and close(off, across, 0.01)):
                    e.append("%s terminal %s is %.2f behind the face and %.2f across, want %.2f and %.2f"
                             % (ref, name, depth, off, back, across))
            if not all("slot" in q for q in j["pins"]) or len(j["pins"]) != 3:
                e.append("%s's three holes must be slots" % ref)
        else:
            e.append("%s: mating side is not given" % ref)
        if j.get("mating", {}).get("centre_pin") != want_pin:
            e.append("%s must be the %.1f mm centre-pin jack, got %r" % (ref, want_pin, j.get("mating", {}).get("centre_pin")))
    return e


def c_connectors(P, N):
    """Pitches: screw terminals 5.08, pluggable headers 3.81, JST-XH 2.50; pin 1 on the correct end."""
    e = []
    by = parts_by_ref(P)

    def row(p, n):
        return [pin_xy(p, str(i)) for i in range(1, n + 1)]

    for r, n in SCREW_TERMINALS.items():
        p = by[r]
        try:
            pts = row(p, n)
        except KeyError as exc:
            e.append(str(exc))
            continue
        if len(p["pins"]) != n or not in_line(pts, SCREW_PITCH):
            e.append("%s: %d pins in a row at 5.08 mm expected" % (r, n))
            continue
        side = p.get("wire_entry", {}).get("side")
        if side not in SIDE_VEC:
            e.append("%s: wire-entry side not given" % r)
            continue
        if abs(dot(sub(pts[-1], pts[0]), SIDE_VEC[side])) > TOL:
            e.append("%s: wire entry must be square to the pin row" % r)
        if r != "J10" and cross(sub(pts[-1], pts[0]), SIDE_VEC[side]) <= 0:
            e.append("%s: pin 1 must be at the left seen from the wire side" % r)
        x0, y0, x1, y1 = bbox(body(p))
        width = (x1 - x0) if side in "NS" else (y1 - y0)
        depth = (y1 - y0) if side in "NS" else (x1 - x0)
        if not close(width, SCREW_PITCH * n, 0.01):
            e.append("%s body is %.2f wide, want %.2f" % (r, width, SCREW_PITCH * n))
        if not SCREW_DEPTH - TOL <= depth <= 2 * (SCREW_DEPTH - SCREW_ROW_TO_ENTRY) + TOL:
            e.append("%s body is %.2f deep, want 9.8 to 10.4" % (r, depth))
        if any(not close(q["drill"], SCREW_DRILL) for q in p["pins"]):
            e.append("%s holes must be 1.3 mm" % r)
        if p["height"] < 13.8:
            e.append("%s height must be 13.8" % r)
    for r, n in PLUGGABLES.items():
        p = by[r]
        try:
            pts = row(p, n)
        except KeyError as exc:
            e.append(str(exc))
            continue
        if len(p["pins"]) != n or not in_line(pts, PLUG_PITCH):
            e.append("%s: %d pins in a row at 3.81 mm expected" % (r, n))
            continue
        side = p.get("mating", {}).get("side")
        if side not in SIDE_VEC:
            e.append("%s: open face not given" % r)
            continue
        m = SIDE_VEC[side]
        if cross(sub(pts[-1], pts[0]), m) <= 0:
            e.append("%s: pin 1 must be at the left seen from the open face" % r)
        x0, y0, x1, y1 = bbox(body(p))
        length = (x1 - x0) if side in "NS" else (y1 - y0)
        if not close(length, PLUG_PITCH * (n - 1) + 2 * PLUG_END, 0.01):
            e.append("%s body is %.2f long, want %.2f" % (r, length, PLUG_PITCH * (n - 1) + 2 * PLUG_END))
        face = {"W": x0, "E": x1, "N": y0, "S": y1}[side]
        if not close(abs(face - dot(pts[0], (abs(m[0]), abs(m[1])))), PLUG_ROW_TO_FACE, 0.01):
            e.append("%s: pin row must be 8.0 mm behind the open face" % r)
        if any(not close(q["drill"], PLUG_DRILL) for q in p["pins"]):
            e.append("%s holes must be 1.4 mm" % r)
    for r, n in XH_HEADERS.items():
        p = by[r]
        try:
            pts = row(p, n)
        except KeyError as exc:
            e.append(str(exc))
            continue
        if len(p["pins"]) != n or not in_line(pts, XH_PITCH):
            e.append("%s: %d pins in a row at 2.50 mm expected" % (r, n))
            continue
        side = p.get("slotted_face")
        if side not in SIDE_VEC:
            e.append("%s: slotted face not given" % r)
        elif cross(sub(pts[-1], pts[0]), SIDE_VEC[side]) >= 0:
            e.append("%s: pin 1 must be the right-hand pin seen from the slotted face" % r)
        x0, y0, x1, y1 = bbox(body(p))
        if not close(max(x1 - x0, y1 - y0), XH_PITCH * (n - 1) + 4.9, 0.01):
            e.append("%s body must be %.1f long" % (r, XH_PITCH * (n - 1) + 4.9))
    j9 = by["J9"]
    try:
        if not in_line(row(j9, 10), 2.54):
            e.append("J9: 10 pins at 2.54 mm expected")
    except KeyError as exc:
        e.append(str(exc))
    return e


def c_compass(P, N):
    """Which way round every keyed part sits, in compass terms worked out by hand from the datasheet views."""
    e = []
    by = parts_by_ref(P)

    def pin(ref, name):
        return pin_xy(by[ref], name)

    def west_of(a, b):
        return a[0] < b[0] - 1.0 and close(a[1], b[1])

    def north_of(a, b):
        return a[1] < b[1] - 1.0 and close(a[0], b[0])

    def side(ref, key, field="side"):
        return by[ref].get(key, {}).get(field)

    u3 = by["U3"]
    row_x = pin("U3", "PG")[0]
    mur, pol = u3.get("murata_body") or {}, u3.get("pololu_body") or {}
    facts = [
        # TO-220, datasheet: seen from the printed front, G D S left to right, tab behind.
        ("Q1: tab south, so the gate is the east pin", lambda: side("Q1", "tab") == "S" and west_of(pin("Q1", "S"), pin("Q1", "G"))),
        ("Q2: tab north, so the gate is the west pin", lambda: side("Q2", "tab") == "N" and west_of(pin("Q2", "G"), pin("Q2", "S"))),
        ("Q3: tab north, so the gate is the west pin", lambda: side("Q3", "tab") == "N" and west_of(pin("Q3", "G"), pin("Q3", "S"))),
        # Regulator row runs north to south PG..VOUT; that turns the datasheet's "front toward the
        # viewer" to the west and the Pololu's board to the east.
        ("U3: PG at the north end of the row, VOUT at the south end", lambda: north_of(pin("U3", "PG"), pin("U3", "VOUT"))),
        ("U3: Murata front faces west (3.7 mm west of the row, 5.6 mm east)",
         lambda: close(row_x - mur["x0"], 3.7, 0.01) and close(mur["x1"] - row_x, 5.6, 0.01)),
        ("U3: Pololu board lies east of the row (16.51 mm)", lambda: close(pol["x1"] - row_x, 16.51, 0.01) and close(row_x - pol["x0"], 1.27, 0.01)),
        # Barrel jack: looking into the opening, terminal 3 is on the right. The opening faces west,
        # so the viewer looks east and "right" is south.
        ("J1: opens west, sleeve pad then centre pad going east, terminal 3 south of the plug axis",
         lambda: side("J1", "mating") == "W" and west_of(pin("J1", "2"), pin("J1", "1")) and pin("J1", "3")[1] > pin("J1", "1")[1] + 4.0),
        # JST-XH: seen from the slotted face, pin 1 is the right-hand pin.
        ("J3: slotted face south, pin 1 at the east end", lambda: by["J3"].get("slotted_face") == "S" and west_of(pin("J3", "3"), pin("J3", "1"))),
        # J8 was turned half a turn to keep its courtyard off the Pico's: seen from the west, right-hand is south.
        ("J8: slotted face west, pin 1 at the south end", lambda: by["J8"].get("slotted_face") == "W" and north_of(pin("J8", "2"), pin("J8", "1"))),
        # Pluggable headers: seen from the open face, pin 1 is at the left. Open face south: left is west.
        ("J11, J4, J5, J6: open face south, pin 1 at the west end",
         lambda: all(side(r, "mating") == "S" and west_of(pin(r, "1"), pin(r, str(n))) for r, n in PLUGGABLES.items())),
        # Looking into J7's opening from the south the viewer faces north, so "right" is east.
        ("J7: opens south, sleeve pad then centre pad going north, terminal 3 east of the plug axis",
         lambda: side("J7", "mating") == "S" and north_of(pin("J7", "1"), pin("J7", "2")) and pin("J7", "3")[0] > pin("J7", "1")[0] + 4.0),
        ("J1B: wires enter from the south, pin 1 at the west end",
         lambda: side("J1B", "wire_entry") == "S" and west_of(pin("J1B", "1"), pin("J1B", "2"))),
        ("J2: wires leave east, pin 2 (ground) north of pin 1", lambda: side("J2", "wire_entry") == "E" and north_of(pin("J2", "2"), pin("J2", "1"))),
        ("J10: wires leave east, pin 1 (speaker +) north of pin 2", lambda: side("J10", "wire_entry") == "E" and north_of(pin("J10", "1"), pin("J10", "2"))),
        ("J2 is north of J10 (power terminals are north of the right-speaker terminals on the turned amplifier)",
         lambda: pin("J2", "1")[1] < pin("J10", "1")[1]),
        # DIP-14 turned a quarter turn counter-clockwise: notch west, pins 1-7 along the south side.
        ("U4: pin 1 at the west end of the south row, pin 7 at its east end, pin 14 straight north of pin 1",
         lambda: west_of(pin("U4", "1"), pin("U4", "7")) and north_of(pin("U4", "14"), pin("U4", "1")) and north_of(pin("U4", "8"), pin("U4", "7"))),
        # DIP switch turned a quarter turn clockwise: what was the south row (A) is now the west column.
        ("SW2: row A (to the Pico) is the west column, row B (to ground) the east column, position 1 at the north end",
         lambda: west_of(pin("SW2", "1A"), pin("SW2", "1B")) and north_of(pin("SW2", "1A"), pin("SW2", "4A"))),
        ("U1: USB west; GP0 is the south-west pin, VBUS the north-west pin, GP15 the south-east pin",
         lambda: side("U1", "usb", "edge") == "W" and north_of(pin("U1", "VBUS"), pin("U1", "GP0")) and west_of(pin("U1", "GP0"), pin("U1", "GP15"))),
        ("U2: USB west; VIN is the north-west pin, RST the south-west pin, GND_3 the north-east pin",
         lambda: side("U2", "usb", "edge") == "W" and north_of(pin("U2", "VIN"), pin("U2", "RST")) and west_of(pin("U2", "VIN"), pin("U2", "GND_3"))),
        ("amplifier: terminals west, inputs east", lambda: P["amplifier"].get("terminals_face") == "W" and P["amplifier"].get("inputs_face") == "E"),
    ]
    for text, fn in facts:
        try:
            ok = fn()
        except (KeyError, TypeError, IndexError):
            ok = False
        if not ok:
            e.append("not true: " + text)
    return e


def c_two_lead_parts(P, N):
    """Resistors flat on 10.16; diodes on 7.62 / 10.16 / 15.24; C1, F1 on 5.08; no W1 (revision B.5)."""
    e = []
    by = parts_by_ref(P)

    def spacing(p):
        a, b = p["pins"][0], p["pins"][1]
        return dist((a["x"], a["y"]), (b["x"], b["y"]))

    for r, p in by.items():
        if N["parts"].get(r, {}).get("kind") == "resistor":
            if len(p["pins"]) != 2 or not close(spacing(p), RESISTOR_SPACING):
                e.append("%s must lie flat on 10.16 mm pads" % r)
            if p["height"] > 3.5:
                e.append("%s is not lying flat" % r)
    for r, want in DIODE_SPACING.items():
        p = by[r]
        if not close(spacing(p), want):
            e.append("%s pad spacing %.2f, want %.2f" % (r, spacing(p), want))
        if want == 7.62 and any(not close(q["drill"], DO35_DRILL) for q in p["pins"]):
            e.append("%s (DO-35) holes must be 0.8 mm" % r)
        if [q["name"] for q in p["pins"]] != ["A", "K"]:
            e.append("%s pins must be A, K" % r)
    if any(q["drill"] < 1.5 for q in by["D4"]["pins"]):
        e.append("D4 (SB560, 1.32 mm leads) needs 1.5 mm holes or larger")
    if not 4.5 <= spacing(by["C1"]) <= 5.5:
        e.append("C1 lead spacing must be 5.0 +/-0.5")
    if bbox(body(by["C1"]))[2] - bbox(body(by["C1"]))[0] < 10.5 - 0.1:
        e.append("C1 outline must be at least 10.5 mm across")
    if by["C1"]["height"] < 17.5:
        e.append("C1 height must allow 17.5")
    if not 4.4 <= spacing(by["F1"]) <= 5.8:
        e.append("F1 lead spacing must be 5.1 +/-0.7")
    if "W1" in by:
        e.append("W1 (the ONE SUPPLY link) was removed in revision B.5 and must not be placed")
    if by["J9"].get("fitted") is not False:
        e.append("J9 must be marked not fitted")
    return e


def on_grid(v, pitch=GRID, origin=0.0):
    k = (v - origin) / pitch
    return abs(k - round(k)) * pitch < 0.002


def c_grid(P, N):
    """Module sockets on the 2.54 grid; every other part's reference pin on the 0.635 grid unless it says why not."""
    e = []
    for p in P["parts"]:
        r = p["ref"]
        if r in ("U1", "U2"):
            for q in p["pins"]:
                if not (on_grid(q["x"], MODULE_PITCH, MODULE_X0) and on_grid(q["y"], MODULE_PITCH)):
                    e.append("%s pin %s (%.3f, %.3f) is off the 2.54 mm socket grid" % (r, q["name"], q["x"], q["y"]))
                    break
            continue
        if p.get("off_grid"):
            continue
        x, y = pin_xy(p, p["grid_pin"]) if "grid_pin" in p else (p["x"], p["y"])
        if not (on_grid(x) and on_grid(y)):
            e.append("%s reference point (%.3f, %.3f) is off the 0.635 mm grid" % (r, x, y))
    return e


def c_groups(P, N):
    """Things that must sit together, and things that must stay apart."""
    e = []
    by = parts_by_ref(P)

    def g(a, b):
        return gap(body(by[a]), body(by[b]))

    # 12 V parts together near the west edge
    boxes = [bbox(body(by[r])) for r in GROUP_12V]
    x1 = max(b[2] for b in boxes)
    span_y = max(b[3] for b in boxes) - min(b[1] for b in boxes)
    if x1 > 56.0:
        e.append("the 12V parts reach x = %.1f: not near the west edge (limit 56)" % x1)
    if span_y > 34.0:
        e.append("the 12V parts are spread over %.1f mm in y (limit 34)" % span_y)
    # the regulator and the UV switch away from the audio parts
    u2 = by["U2"]
    audio_pts = [pin_xy(u2, "R"), pin_xy(u2, "L")]
    d = min(gap(body(by["U3"]), circ(x, y, 0.0)) for x, y in audio_pts)
    if d < 20.0:
        e.append("U3 is %.1f mm from the sound board's audio pins (minimum 20)" % d)
    for r in ["U3"] + GROUP_UV:
        for x, y in audio_pts:
            if gap(body(by[r]), circ(x, y, 0.0)) < 20.0:
                e.append("%s is closer than 20 mm to the sound board's audio pins" % r)
        for a in GROUP_AUDIO:
            if g(r, a) < 20.0:
                e.append("%s is %.1f mm from audio part %s (minimum 20)" % (r, g(r, a), a))
    # one ground point for the amplifier: J2 ground, J3 ground and a sound-board ground pin
    j2g = pins_on_net(N, by["J2"], "GND")
    j3g = pins_on_net(N, by["J3"], "GND")
    u2g = pins_on_net(N, u2, "GND")
    if len(j2g) != 1 or len(j3g) != 1 or not u2g:
        e.append("cannot find the ground pins of J2, J3 and U2")
    else:
        if dist(j2g[0], j3g[0]) > 10.0:
            e.append("J2 ground and J3 ground are %.1f mm apart (limit 10)" % dist(j2g[0], j3g[0]))
        best = min(max(dist(q, j2g[0]), dist(q, j3g[0])) for q in u2g)
        if best > 20.0:
            e.append("no sound-board ground pin is within 20 mm of both J2 and J3 ground (nearest %.1f)" % best)
    # decoupling
    c3 = pins_on_net(N, by["C3"], "+5V")
    if len(c3) != 1 or dist(c3[0], pin_xy(by["U4"], "14")) > 5.0:
        e.append("C3's +5V lead must be within 5 mm of U4 pin 14")
    if g("C3", "U4") > 5.0:
        e.append("C3 is %.1f mm from U4 (limit 5)" % g("C3", "U4"))
    # 10 mm (it was 8): C5 had to move 3.2 mm west to get its courtyard clear of F1, J1B and U3.
    if dist(pin_xy(by["C5"], "+"), pin_xy(by["U3"], "VIN")) > 10.0:
        e.append("C5 + is %.1f mm from U3 VIN (limit 10)" % dist(pin_xy(by["C5"], "+"), pin_xy(by["U3"], "VIN")))
    r29 = pins_on_net(N, by["R29"], "+5V")
    near = [pin_xy(by["C2"], "+"), pin_xy(by["U3"], "VOUT")]
    if len(r29) != 1 or min(dist(r29[0], q) for q in near) > 10.0:
        e.append("R29's +5V lead must be within 10 mm of C2 + or U3 VOUT")
    # pull-ups and series resistors between the Pico and the sound board
    for r in ("R1", "R2", "R3", "R4", "R19", "R20", "R21", "R22"):
        if min(g(r, "U1"), g(r, "U2")) > 5.0:
            e.append("%s is %.1f mm from the nearer module (limit 5)" % (r, min(g(r, "U1"), g(r, "U2"))))
    # visitor-button network by J4
    for r in ("R26", "R27", "C4", "D5"):
        if g(r, "J4") > 25.0:
            e.append("%s is %.1f mm from J4 (limit 25)" % (r, g(r, "J4")))
    btn = pins_on_net(N, by["J4"], "BTN_EXT")
    for r in ("R26", "R27"):
        near = pins_on_net(N, by[r], "BTN_EXT")
        if len(btn) != 1 or not near or dist(near[0], btn[0]) > 10.0:
            e.append("%s's button-side lead must be within 10 mm of J4's button pin" % r)
    # staff-button network by J8
    if g("D6", "R28") > 5.0 or g("D6", "J8") > 10.0:
        e.append("D6 must be next to R28 (5 mm) and J8 (10 mm)")
    # protection parts next to their transistor
    for a, b in (("D1", "Q1"), ("R23", "Q1"), ("D2", "Q3"), ("R18", "Q2")):
        if g(a, b) > 3.0:
            e.append("%s is %.1f mm from %s (limit 3)" % (a, g(a, b), b))
    # revision B.5: F2 is fed straight from the 12 V input (VIN_RAW), and the UV loop to J7 is short
    f2in = pins_on_net(N, by["F2"], "VIN_RAW")
    vin = [q for r in ("J1", "J1B", "F1") for q in pins_on_net(N, by[r], "VIN_RAW")]
    if len(f2in) != 1 or not vin or min(dist(f2in[0], q) for q in vin) > 50.0:
        e.append("F2's 12V lead must be within 50 mm of J1, J1B or F1's raw-12V pin")
    for jp, net, part, limit in (("1", "UV_LIGHT_P", "Q3", 8.0), ("2", "UV_LIGHT_N", "D4", 12.0)):
        a = pins_on_net(N, by["J7"], net)
        b = pins_on_net(N, by[part], net)
        if len(a) != 1 or not b:
            e.append("cannot find %s on J7 pin %s and %s" % (net, jp, part))
        elif min(dist(a[0], q) for q in b) > limit:
            e.append("J7's %s pin is %.1f mm from %s's (limit %.0f): keep the UV loop short"
                     % (net, min(dist(a[0], q) for q in b), part, limit))
    return e


def c_q2_heatsink(P, N):
    """8 mm behind Q2's tab is empty (room for a clip-on heatsink), on the board and not under the amplifier."""
    e = []
    by = parts_by_ref(P)
    p = by["Q2"]
    side = p.get("tab", {}).get("side")
    if side not in SIDE_VEC:
        return ["Q2: tab side is not given"]
    t = SIDE_VEC[side]
    x0, y0, x1, y1 = bbox(body(p))
    if side == "N":
        zone = rect(x0, y0 - HEATSINK_CLEAR, x1, y0)
    elif side == "S":
        zone = rect(x0, y1, x1, y1 + HEATSINK_CLEAR)
    elif side == "W":
        zone = rect(x0 - HEATSINK_CLEAR, y0, x0, y1)
    else:
        zone = rect(x1, y0, x1 + HEATSINK_CLEAR, y1)
    # the tab really is on that side: the lead row is nearer the tab face than the front (2.9 against 2.8)
    d = pin_xy(p, "D")
    tab_face = {"N": y0, "S": y1, "W": x0, "E": x1}[side]
    if not 2.0 - TOL <= abs(tab_face - dot(d, (abs(t[0]), abs(t[1])))) <= 2.9 + TOL:
        e.append("Q2: lead row must be 2.0 to 2.9 mm from the tab face")
    zb = bbox(zone)
    if zb[0] < 0 or zb[1] < 0 or zb[2] > BOARD_W or zb[3] > BOARD_H:
        e.append("Q2's heatsink space runs off the board")
    # hot part: 10 mm or more from any case wall (the wall is outside the board edge)
    for b in (bbox(body(p)), zb):
        m = min(b[0], b[1], BOARD_W - b[2], BOARD_H - b[3])
        if m < Q2_WALL_MIN - TOL:
            e.append("Q2 or its heatsink space is %.1f mm from a board edge (minimum %.0f)" % (m, Q2_WALL_MIN))
    if gap(zone, amp_rect(P)) < -TOL:
        e.append("Q2's heatsink space is under the amplifier")
    for o in P["parts"]:
        if o["ref"] == "Q2":
            continue
        if gap(zone, body(o)) < -TOL:
            e.append("%s is in the 8 mm space behind Q2's tab" % o["ref"])
    for h in P["holes"]:
        if gap(zone, circ(h["x"], h["y"], h["diameter"] / 2.0)) < -TOL:
            e.append("%s is in the 8 mm space behind Q2's tab" % h["ref"])
    return e


def c_terminal_access(P, N):
    """Nothing tall blocks a screw terminal's screws or wire holes, a header's plug, or a top-entry plug."""
    e = []
    by = parts_by_ref(P)
    ar = amp_rect(P)
    for r in list(SCREW_TERMINALS) + list(PLUGGABLES) + list(XH_HEADERS) + list(JACKS):
        p = by[r]
        b = body(p)
        if gap(b, ar) < -TOL:
            e.append("%s is under the amplifier: it cannot be reached" % r)
        side = p.get("wire_entry", {}).get("side") or p.get("mating", {}).get("side")
        if side not in SIDE_VEC:
            continue
        x0, y0, x1, y1 = bbox(b)
        reach = 10.0
        zone = {"N": rect(x0, y0 - reach, x1, y0), "S": rect(x0, y1, x1, y1 + reach),
                "W": rect(x0 - reach, y0, x0, y1), "E": rect(x1, y0, x1 + reach, y1)}[side]
        for o in P["parts"]:
            if o["ref"] == r or o.get("ganged_with") == r:
                continue
            if gap(zone, body(o)) < -TOL and tallest(o) > 3.0:
                e.append("%s (%.1f mm tall) stands in front of %s's wire or plug side" % (o["ref"], tallest(o), r))
        for h in P["holes"]:
            if h["ref"] in ("H1", "H2", "H3", "H4") and gap(zone, circ(h["x"], h["y"], 2.0)) < -TOL:
                e.append("case screw %s is in front of %s's wire or plug side" % (h["ref"], r))
    return e


def c_case_openings(P, N):
    """One case opening per outside connector: on the right edge, centred on the connector, large enough."""
    e = []
    by = parts_by_ref(P)
    ops = {}
    for o in P["case_openings"]:
        if o["ref"] in ops:
            e.append("case opening %s is listed twice" % o["ref"])
        ops[o["ref"]] = o
    for r in REQUIRED_OPENINGS:
        if r not in ops:
            e.append("no case opening for %s" % r)
    if e:
        return e

    def want(ref, edge, centre, min_width, z_lo, z_hi):
        o = ops[ref]
        if o["edge"] != edge:
            e.append("opening %s is on edge %s, want %s" % (ref, o["edge"], edge))
        if not close(o["centre_along_edge"], centre, 0.011):
            e.append("opening %s is centred at %.2f, its connector at %.2f" % (ref, o["centre_along_edge"], centre))
        if o["width"] < min_width - TOL:
            e.append("opening %s is %.2f wide, needs %.2f" % (ref, o["width"], min_width))
        if o["z_bottom"] > z_lo + TOL or o["z_top"] < z_hi - TOL:
            e.append("opening %s spans z %.2f to %.2f, needs %.2f to %.2f" % (ref, o["z_bottom"], o["z_top"], z_lo, z_hi))

    def mid(ref, axis):
        v = [q[axis] for q in by[ref]["pins"]]
        return (min(v) + max(v)) / 2.0

    j1 = by["J1"]
    want("J1", "W", pin_xy(j1, "1")[1], JACK_BODY_WIDTH + 2.0, JACK_AXIS_Z - 5.5, JACK_AXIS_Z + 5.5)
    u1, u2 = by["U1"], by["U2"]
    c1 = (pin_xy(u1, "GP0")[1] + pin_xy(u1, "VBUS")[1]) / 2.0
    c2 = (pin_xy(u2, "VIN")[1] + pin_xy(u2, "RST")[1]) / 2.0
    # micro-USB plug: moulded body about 11 x 8 mm; the connector sits on the module's board
    z1 = 8.5 + 2.54 + 1.0                     # parts_mechanical.md 1: socket + pin-strip body + Pico board
    want("U1-USB", "W", c1, 11.0, z1 - 2.5, z1 + 5.5)
    want("U2-USB", "W", c2, 11.0, z1 - 2.5, z1 + 5.5)
    j7 = by["J7"]
    want("J7", "S", pin_xy(j7, "1")[0], JACK_BODY_WIDTH + 2.0, JACK_AXIS_Z - 5.5, JACK_AXIS_Z + 5.5)
    for r, n in PLUGGABLES.items():
        want(r, "S", mid(r, "x"), PLUG_PITCH * (n - 1) + 2 * PLUG_END, 0.0, PLUG_TOP_Z)
    s = P["amplifier"]["shaft"]
    want("VOL", "E", s["y"], s["diameter"] + 1.0, s["z_above_board_top"] - 3.5, s["z_above_board_top"] + 3.5)
    if "J1B" in ops:
        want("J1B", "S", mid("J1B", "x"), SCREW_PITCH * 2, 2.3, 5.1)
    # openings whose height rests on an estimate in parts_mechanical.md's NOT CONFIRMED list
    estimated = {"U1-USB", "U2-USB", "VOL", "J1B"} | set(PLUGGABLES)
    for r, o in ops.items():
        if o["z_bottom"] >= o["z_top"]:
            e.append("opening %s: z_bottom is not below z_top" % r)
        if not o.get("plug_allowed"):
            e.append("opening %s does not say which plug it allows" % r)
        if r in estimated and o["confirmed"] is not False:
            e.append("opening %s rests on an estimate and must say confirmed false" % r)
        part = by.get(o.get("part", r))
        if part is not None and part["confirmed"] is False and o["confirmed"] is not False:
            e.append("opening %s: its part is not confirmed, so the opening is not either" % r)
        if o["confirmed"] is False and not (is_num(o.get("tolerance")) and o["tolerance"] > 0):
            e.append("opening %s is an estimate and must carry a tolerance in mm" % r)
        if not is_num(o.get("tolerance")):
            e.append("opening %s has no tolerance" % r)
        ta, tz = o.get("tolerance_along_edge"), o.get("tolerance_z")
        if not (is_num(ta) and is_num(tz) and ta >= 0 and tz >= 0):
            e.append("opening %s must give tolerance_along_edge and tolerance_z" % r)
        elif is_num(o.get("tolerance")) and not close(o["tolerance"], max(ta, tz)):
            e.append("opening %s: tolerance must be the larger of tolerance_along_edge and tolerance_z" % r)
        length = BOARD_H if o["edge"] in "EW" else BOARD_W
        lo, hi = o["centre_along_edge"] - o["width"] / 2.0, o["centre_along_edge"] + o["width"] / 2.0
        if lo < 3.0 or hi > length - 3.0:
            e.append("opening %s runs into a corner of the case" % r)
    for edge in "NSEW":
        # widened by their tolerances, two openings still leave 1.5 mm of wall between them
        row = sorted((o["centre_along_edge"] - o["width"] / 2.0 - (o.get("tolerance_along_edge") or 0.0),
                      o["centre_along_edge"] + o["width"] / 2.0 + (o.get("tolerance_along_edge") or 0.0), o["ref"])
                     for o in ops.values() if o["edge"] == edge)
        for a, b in zip(row, row[1:]):
            if b[0] - a[1] < 1.5:
                e.append("openings %s and %s, widened by their tolerances, leave only %.2f mm of wall"
                         % (a[2], b[2], b[0] - a[1]))
    if ops["VOL"].get("tolerance", 0) < 1.0:
        e.append("the volume opening's tolerance must cover a guessed shaft height")
    return e


def c_labels(P, N):
    """Board text: every label the netlist gives a part; UV OUT at J7; none of revision B.4's two-supply text."""
    e = []
    by = parts_by_ref(P)
    have = {(l["ref"], l["text"]) for l in P.get("labels", [])}
    for r, v in N["parts"].items():
        lab = v.get("label")
        if lab and r in by:
            mine = by[r].get("label", "")
            if not (mine == lab or mine.startswith(lab)):
                e.append("%s: netlist label %r, placement label %r" % (r, lab, mine))
    for item in [("J7", "UV OUT"),
                 ("J11", "SPEAKER"), ("J4", "BUTTON"), ("J5", "RING 1 FRONT"), ("J6", "RING 2 BACK")]:
        if item not in have:
            e.append("label %r for %s is missing from the label list" % (item[1], item[0]))
    # revision B.5 has one supply: the B.4 text about a second UV supply or the W1 link must be gone
    for l in P.get("labels", []):
        t = str(l.get("text", "")).upper()
        if l.get("ref") == "W1" or "ONE SUPPLY" in t or "UV SUPPLY" in t or "FIT W1" in t:
            e.append("board text %r (%s) belongs to revision B.4's two-supply design" % (l.get("text"), l.get("ref")))
    for o in P.get("case_openings", []):
        if "UV SUPPLY" in str(o.get("extra_text", "")).upper() or "W1" in str(o.get("extra_text", "")):
            e.append("case opening %s still carries the B.4 text %r" % (o["ref"], o.get("extra_text")))
    return e


def c_confirmed_flags(P, N):
    """Every footprint names its source; anything not traceable to parts_mechanical.md says confirmed false and why."""
    e = []
    for p in P["parts"]:
        r = p["ref"]
        src = p.get("source", "")
        d = p.get("confirmed_detail")
        if not src:
            e.append("%s has no source" % r)
        if not isinstance(d, dict) or set(d) != {"pins", "outline", "height"}:
            e.append("%s lacks confirmed_detail" % r)
            continue
        if p["confirmed"] != (d["pins"] and d["outline"] and d["height"]):
            e.append("%s: confirmed does not agree with confirmed_detail" % r)
        from_file = "parts_mechanical.md section" in src
        feature = src.startswith("board feature")
        if p["confirmed"] and not (from_file or feature):
            e.append("%s says confirmed but its source is not a section of parts_mechanical.md" % r)
        if not p["confirmed"] and len(p.get("note", "")) < 20:
            e.append("%s is not confirmed and does not say what to check" % r)
    by = parts_by_ref(P)
    for r in ("D5", "D6"):
        if "6m" not in by[r]["source"]:
            e.append("%s (BAT85) must cite parts_mechanical.md section 6m" % r)
    listed = {u["ref"] for u in P.get("unconfirmed", [])}
    actual = {p["ref"] for p in P["parts"] if not p["confirmed"]}
    if listed != actual:
        e.append("the 'unconfirmed' list does not match the parts marked confirmed false")
    return e


def c_files_fresh(P, N):
    """placement.json is exactly what design/placement.py produces now; the SVG and PNG exist and are current."""
    e = []
    sys.path.insert(0, DESIGN)
    try:
        import placement
        built = json.loads(json.dumps(placement.build()))
        if built != P:
            e.append("placement.json is stale: run python3 -I design/placement.py --png")
    except Exception as exc:                                  # noqa: BLE001
        e.append("design/placement.py cannot be run: %r" % (exc,))
    finally:
        sys.path.pop(0)
    try:
        with open(SVG, "r", encoding="utf-8") as fh:
            svg = fh.read()
        for p in P["parts"]:
            if ">%s<" % p["ref"] not in svg and ">%s " % p["ref"] not in svg:
                e.append("the drawing has no label for %s" % p["ref"])
        for text in list(SOUTH_LABELS.values()) + ["SOUND USB", "PICO USB", "12V IN", "VOLUME", "150 x 100"]:
            if text not in svg:
                e.append("the drawing lacks the text %r" % text)
        if "stroke-dasharray" not in svg:
            e.append("the amplifier is not drawn dashed")
    except OSError:
        e.append("placement.svg is missing")
    try:
        with open(PNG, "rb") as fh:
            head = fh.read(24)
        if head[:8] != b"\x89PNG\r\n\x1a\n":
            e.append("placement.png is not a PNG file")
        else:
            w = int.from_bytes(head[16:20], "big")
            h = int.from_bytes(head[20:24], "big")
            if w < 1500 or h < 1000:
                e.append("placement.png is only %d x %d pixels" % (w, h))
        if os.path.getmtime(PNG) + 1.0 < os.path.getmtime(SVG):
            e.append("placement.png is older than placement.svg")
    except OSError:
        e.append("placement.png is missing")
    return e


CHECKS = [
    ("schema", c_schema),
    ("netlist_refs", c_netlist_refs),
    ("netlist_pins", c_netlist_pins),
    ("shapes", c_shapes),
    ("inside_board", c_inside_board),
    ("no_overlap", c_no_overlap),
    ("courtyards", c_courtyards),
    ("pad_clearance", c_pad_clearance),
    ("mounting_holes", c_mounting_holes),
    ("screwdriver_access", c_screwdriver_access),
    ("amplifier", c_amplifier),
    ("amp_east_margin", c_amp_east_margin),
    ("under_amplifier", c_under_amplifier),
    ("amp_hookup", c_amp_hookup),
    ("edge_map", c_edge_map),
    ("usb", c_usb),
    ("pico", c_pico),
    ("audiofx", c_audiofx),
    ("regulator", c_regulator),
    ("to220", c_to220),
    ("dip_parts", c_dip_parts),
    ("connectors", c_connectors),
    ("compass", c_compass),
    ("two_lead_parts", c_two_lead_parts),
    ("grid", c_grid),
    ("groups", c_groups),
    ("q2_heatsink", c_q2_heatsink),
    ("terminal_access", c_terminal_access),
    ("case_openings", c_case_openings),
    ("labels", c_labels),
    ("confirmed_flags", c_confirmed_flags),
    ("files_fresh", c_files_fresh),
]
NOT_FOR_MUTANTS = {"files_fresh"}


def run_checks(P, N, skip=()):
    """name -> list of errors, for every check not in skip. A check that crashes counts as failed."""
    out = {}
    for name, fn in CHECKS:
        if name in skip:
            continue
        try:
            out[name] = fn(P, N)
        except Exception as exc:                              # noqa: BLE001
            out[name] = ["check crashed: %r" % (exc,)]
    return out


# --------------------------------------------------------------------------------------
# wiring difficulty (a report, not a pass/fail check)
# --------------------------------------------------------------------------------------

def ratsnest(P, N):
    """Shortest tree of straight lines per net. Pads of one part with one name count as joined."""
    pos = {}
    for p in P["parts"]:
        for q in p["pins"]:
            pos.setdefault((p["ref"], q["name"]), []).append((q["x"], q["y"]))
    nets = {}
    for ref, part in N["parts"].items():
        for pin, net in part["pins"].items():
            if net is None:
                continue
            for xy in pos.get((ref, pin), []):
                nets.setdefault(net, []).append((ref, pin, xy))
    lines = []
    for net in sorted(nets):
        pts = nets[net]
        done, left = [0], list(range(1, len(pts)))
        while left:
            best = None
            for i in done:
                for j in left:
                    same = pts[i][0] == pts[j][0] and pts[i][1] == pts[j][1]
                    d = 0.0 if same else dist(pts[i][2], pts[j][2])
                    if best is None or d < best[0]:
                        best = (d, i, j)
            d, i, j = best
            left.remove(j)
            done.append(j)
            if d > 0:
                lines.append((net, d, pts[i], pts[j]))
    return lines


def crosses(a, b, c, d):
    def side(p, q, r):
        v = cross(sub(q, p), sub(r, p))
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)
    s1, s2, s3, s4 = side(a, b, c), side(a, b, d), side(c, d, a), side(c, d, b)
    return s1 * s2 < 0 and s3 * s4 < 0


def wiring_report(P, N):
    lines = ratsnest(P, N)
    total = sum(l[1] for l in lines)
    no_gnd = [l for l in lines if l[0] != "GND"]

    def count(ls):
        n = 0
        for i in range(len(ls)):
            for j in range(i + 1, len(ls)):
                if ls[i][0] != ls[j][0] and crosses(ls[i][2][2], ls[i][3][2], ls[j][2][2], ls[j][3][2]):
                    n += 1
        return n

    pins = sum(len(p["pins"]) for p in P["parts"])
    grid_pins = sum(1 for p in P["parts"] for q in p["pins"] if on_grid(q["x"]) and on_grid(q["y"]))
    return {
        "connections": len(lines), "total_mm": total,
        "connections_without_gnd": len(no_gnd), "total_without_gnd_mm": sum(l[1] for l in no_gnd),
        "crossings": count(lines), "crossings_without_gnd": count(no_gnd),
        "longest": sorted(lines, key=lambda l: -l[1])[:10],
        "pins": pins, "pins_on_grid": grid_pins,
    }


def print_wiring_report(P, N, out=sys.stdout):
    r = wiring_report(P, N)
    w = out.write
    w("\nWIRING DIFFICULTY (information only; straight lines pin to pin, shortest tree per net)\n")
    w("  connections: %d, total length %.0f mm\n" % (r["connections"], r["total_mm"]))
    w("  without GND (it becomes a copper fill): %d connections, %.0f mm\n"
      % (r["connections_without_gnd"], r["total_without_gnd_mm"]))
    w("  crossings between lines of different nets: %d (%d without GND)\n" % (r["crossings"], r["crossings_without_gnd"]))
    w("  pins on the 0.635 mm grid: %d of %d\n" % (r["pins_on_grid"], r["pins"]))
    w("  ten longest connections:\n")
    for net, d, a, b in r["longest"]:
        w("    %6.1f mm  %-12s %s.%s -> %s.%s\n" % (d, net, a[0], a[1], b[0], b[1]))


def print_courtyard_report(P, out=sys.stdout):
    w = out.write
    w("\nCOURTYARDS (information only; the check above is what passes or fails)\n")
    try:
        gaps = courtyard_gaps(P, within=1.0)
    except (OSError, ValueError) as exc:
        w("  cannot read design/courtyards.json: %s\n" % exc)
        return
    allowed = [g for g in gaps if frozenset((g[1], g[2])) in GANGED_ALLOWED]
    others = [g for g in gaps if frozenset((g[1], g[2])) not in GANGED_ALLOWED]
    for g, a, b in allowed:
        w("  %s / %s: overlap %.2f mm (one ganged terminal row, declared)\n" % (a, b, -g))
    if others:
        w("  smallest gap between any other two courtyards: %.3f mm (%s / %s)\n" % others[0])
        w("  the ten closest pairs:\n")
        for g, a, b in others[:10]:
            w("    %7.3f mm  %s / %s\n" % (g, a, b))


# --------------------------------------------------------------------------------------
# unittest wrapper
# --------------------------------------------------------------------------------------

class PlacementChecks(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.P, cls.N = load()


def _make(fn):
    def test(self):
        errors = fn(self.P, self.N)
        self.assertEqual(errors, [], "\n  " + "\n  ".join(errors))
    test.__doc__ = fn.__doc__
    return test


for _i, (_name, _fn) in enumerate(CHECKS, 1):
    setattr(PlacementChecks, "test_%02d_%s" % (_i, _name), _make(_fn))


def main():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(PlacementChecks)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    try:
        P, N = load()
        print_wiring_report(P, N)
        print_courtyard_report(P)
    except Exception as exc:                                  # noqa: BLE001
        print("wiring report not available: %r" % (exc,))
    print("\n%d checks, %d failed" % (result.testsRun, len(result.failures) + len(result.errors)))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
