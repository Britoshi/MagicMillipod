#!/usr/bin/env python3
"""Independent checker for b6/design/placement.json (MagicMillipod carrier board B.6).

    python3 b6/tests/placement/check_placement.py b6/design/placement.json [--verbose] [--json FILE] [--fr-drv-budget MM]

Exit 0 only if every gated check passes. It restarts itself under KiCad's own Python, because it reads the real footprints.

Status words
    PASS / FAIL  a gated check: the rules or a datasheet give the limit
    INFO         a figure the rules give no limit for
    LOOK         a person should look (it does not fail the run)
    OPEN         a rule that could not be tested, and why

Every position, pad, body and copper area is worked out here from the footprint files named in b6/kicad/pinmap.json and from each
part's x, y, rotation and side. What the placement says about itself (pins, sizes, areas) is only compared, never used.

Frame: mm, origin top left, x right, y down, rotation in degrees anticlockwise as seen on the screen (as KiCad and B.5).
"""
import json
import math
import os
import re
import sys

sys.dont_write_bytecode = True
KPY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
try:
    import pcbnew
except ImportError:
    if os.path.exists(KPY) and os.path.realpath(sys.executable) != os.path.realpath(KPY) and not os.environ.get("B6_REEXEC"):
        os.environ["B6_REEXEC"] = "1"
        os.execv(KPY, [KPY, "-I", os.path.abspath(sys.argv[0])] + sys.argv[1:])
    raise

HERE = os.path.dirname(os.path.abspath(__file__))
B6 = os.path.dirname(os.path.dirname(HERE))
KICAD_SHARE = "/Applications/KiCad/KiCad.app/Contents/SharedSupport"
FOOTPRINTS = os.path.join(KICAD_SHARE, "footprints")
TEMPLATE = os.path.join(KICAD_SHARE, "template", "Arduino_Mega", "Arduino_Mega.kicad_pcb")

# ------------------------------------------------------------------------------------------------------------ limits
# Each with where it comes from. "reading" = the rule gives no number and this is how I read its words.
POS_TOL = 0.02          # mm. Placement is written to 0.01 mm; the template's J13 sits 0.004 from FACTS section 5
LEFT = 12.5             # x_board = x_mega - 12.5                                   decisions.md 10, STEP2_BRIEF "board frame"
MEGA_W, MEGA_H = 101.6, 53.34   # KiCad template Edge.Cuts; FACTS 5 says 101.5 x 53.3
BODY_GAP = 0.5          # brief C rule 14
PAD_GAP = 0.6           # brief C rule 14
EDGE_GAP = 1.0          # brief C rule 14
CU_CLR = 0.25           # copper to another net's pad, and between two drawn coppers: settled answer 8 (areas and power fills 0.25)
CU_CLR_MIN = CU_CLR     # kept as a name: the least gap between two drawn coppers is the same 0.25
HOLE_CLR = 0.25         # copper to a bare hole                                     kicad/board_setup.json (B.5) hole_to_copper
CU_EDGE = 0.5           # copper to the board edge                                  kicad/board_setup.json (B.5) copper_to_edge
FET_AREA = 645.0        # decisions.md 4.5, brief C rule 3, gate G2 ("on each layer")
U11_AREA = 600.0        # decisions.md 2.1, brief C rule 3, gate G3
UV_WIDTH = 4.2          # decisions.md 4.3, brief C rule 4, gate G1
WIDTH_TOL = 0.01        # rounding of curves in the width search
JACK_FET = 15.0         # decisions.md 4.5, brief C rule 5
SIM_LOOP_NH = 20.0      # decisions.md 4.7: what the simulation assumed
PLUG_BODY = 11.0        # widest barrel-plug body B.5 allowed for (design/placement.json case_openings "plug_allowed"); real plugs NOT CONFIRMED
FACE_TOL = 0.5          # reading of "openings at the board edge"
J8_EDGE = 5.0           # reading of "J8 on the top long edge": body this near the edge, nothing between
BYPASS = 5.0            # brief C rule 8: "say so where one is over 5 mm"
FR_DRV_MAX = 230.0      # settled answer 6 (brief C rule 7): FR_DRV_OUT wire at most 230 mm
MODULE_UNDER = 11.04    # parts_mechanical.md 23: our board to the sound board's underside
UNDER_MAX = 8.0         # settled answer 5: bodies under the sound board up to 8.0 mm
MODULE_SPARE = 3.0      # brief C rule 10: "with 3 mm to spare"
BATTERY_LIMIT = 4.0     # parts_mechanical.md 23: at most 4 high below the battery connector
BATTERY_ZONE = (-8.6, 6.2, -1.1, 14.2)   # parts_mechanical.md 23, from Vin, USB toward -x
MODULE_HOLES = (46.482, 18.542)          # parts_mechanical.md 23 (FACTS 4: 46.48 x 18.54), centred on the 50.8 x 22.86 outline
MODULE_TOP = 25.0       # parts_mechanical.md 23 (estimate)
USB_PLUG_W, USB_PLUG_Z = 11.0, 9.0       # B.5 design/placement.json case opening "SOUND USB": moulded body up to 11 x 8.5, lowest point 8.99
USB_EDGE = 3.0          # reading of "stays reachable": the plug's moulded body must get outside our board. AREA_BUDGET 4 has it 1.0 inside
CLIP = 2.0              # AREA_BUDGET.md 5: leads over the Mega stick out 2.0 at most
ICSP_MARGIN = 1.5       # AREA_BUDGET.md 5: 1.5 round the plastic
# The two ICSP headers' plastic, Mega x0, y0, x1, y1 (y up). The first is drawn in KiCad's template and is read from there when this runs.
# The second is in NO source but AREA_BUDGET.md 5 (from Arduino's board file): its keep-out less the 1.5 margin, at Y_OFF 74.
ICSP1_RECT = (14.5, 43.7, 22.1, 48.8)
MEGA_SOCKETS = {"USB-B": (-6.0, 32.0, 10.0, 43.5), "DC jack": (-3.0, 3.0, 11.0, 12.0)}      # FACTS 5 (scaled, +/-1 mm)
WUERTH_PLUG_OUT = 9.0   # parts_mechanical.md 19: the plug stands 9.0 out of the open face
PIN_TO_FACE = {"J1": (12.0, "PJ-063AH sheet p2"), "J2": (12.0, "GlobTek drawing"), "J3": (12.0, "GlobTek drawing"),
               "J7": (12.0, "GlobTek drawing"), "J12": (10.9, "PJ-031DH sheet p2")}          # centre terminal to the plug face
BOTTOM_JACKS = ["J1", "J2", "J7", "J3", "J12"]
TOP_TERMINALS = ["J4", "J5", "J6"]
EDGE_PARTS = set(BOTTOM_JACKS + TOP_TERMINALS + ["J8", "J11"])
HEADERS = ["J13", "J14", "J15", "J16", "J17", "J18", "J19"]
MEGA_HOLES = {"H9": (66.04, 7.62), "H10": (66.04, 35.56), "H11": (90.17, 50.80), "H12": (96.52, 2.54)}   # FACTS 5, decisions.md 9.3
MAY_BE_LEFT_OUT = {"F2", "J9"}                                                                            # brief C
UV_NETS = ["UV_IN", "UV_IN_F", "SRC_UV", "UV_12V", "UV_SW", "PGND_UV"]
UV_LEGS = [("4a", "UV_IN", ("J2", "centre"), ("XF2", "1")), ("4b", "UV_IN_F", ("XF2", "2"), ("Q3", "D")),
           ("4c", "SRC_UV", ("Q3", "S"), ("Q4", "S")), ("4d", "UV_12V", ("Q4", "D"), ("J7", "centre")),
           ("4e", "UV_SW", ("J7", "sleeve"), ("Q5", "D")), ("4f", "PGND_UV", ("Q5", "S"), ("J2", "sleeve"))]
# Height above the board and lead length below it, by pinmap family: parts_mechanical.md summary table. "cut" = long leads, always cut.
FAMILY = {
    "jack_globtek": (10.0, 2.2), "jack_pj063ah": (9.0, 3.2), "jack_pj031dh": (7.6, 3.3), "nmos": (1.1, None), "lm74502": (1.1, None),
    "ucc27524a": (1.75, None), "lm2937": (4.83, None), "ahct125": (10.3, 3.45), "oki78sr": (16.5, 3.3), "fuse_holder": (20.0, 2.8),
    "ptc300": (19.4, "cut"), "ptc185": (19.4, "cut"), "tvs": (2.61, None), "sb560": (5.5, "cut"), "do41": (2.9, "cut"), "do35": (1.9, "cut"),
    "led3": (5.5, "cut"), "r_axial": (2.8, "cut"), "r0805": (0.6, None), "c0805": (1.45, None), "c1206": (1.8, None), "c1210": (2.7, None), "sod123": (1.35, None), "r1206": (0.6, None),
    "cap125": (22.0, "cut"), "cap10": (17.5, "cut"), "cap6": (12.5, "cut"), "cap8": (13.0, "cut"), "cap5": (12.5, "cut"),
    "tact": (4.5, 3.5), "dip4": (6.95, 3.9), "term4": (12.5, 3.8), "term3": (12.5, 3.8), "term2": (12.5, 3.8), "mkds2": (13.8, 3.5),
    "jstxh2": (9.8, 3.4), "mega_header": (1.4, None), "hdr10": (8.6, 3.0), "ada2217": (9.0, 3.4), "nettie": (0.0, None),
    "jumper2": (0.0, None), "testpoint": (0.0, 0.0), "hole_m3": (0.0, None), "hole_m25": (0.0, None), "hole_bare": (0.0, None)}
# Largest body from the maker's sheet where the fabrication outline is the nominal one: parts_mechanical.md 8, 13-16.
# ("dia", d) round, or ("box", along the pins, across) centred between the pads.
MAX_BODY = {"cap125": ("dia", 13.0), "cap10": ("dia", 10.5), "cap6": ("dia", 6.8), "cap8": ("dia", 8.5), "cap5": ("dia", 5.5),
            "sb560": ("box", 9.5, 5.3), "do41": ("box", 5.2, 2.7), "do35": ("box", 3.9, 1.7), "r_axial": ("box", 6.8, 2.6),
            "led3": ("dia", 4.3), "ahct125": ("box", 10.16, 19.69)}
# Bypass capacitors: capacitor, its supply pad, the pin it serves, its other pad, that pin's partner, where the rule stands
BYPASS_CAPS = [
    ("C24", "1", "U7", "VDD", "2", "GND", "4.4 'at pin 6'"), ("C25", "1", "U7", "VDD", "2", "GND", "4.4 'at pin 6'"),
    ("C26", "1", "U4", "VCC", "2", "GND", "8.1 'at U4'"), ("C27", "1", "U6", "VCC", "2", "GND", "7.4 'at U6'"),
    ("C9", "1", "U2", "VIN", "2", "GND_1", "3.1 'at the sound board's Vin pin'"),
    ("C8", "1", "U2", "VIN", "2", "GND_1", "3.1 'at the sound board's Vin pin'"),
    ("C5", "1", "U3", "VIN", "2", "GND", "3.1 'at U3's input'"), ("C7", "1", "U5", "VIN", "2", "GND", "3.1 'at U5's input'"),
    ("C35", "1", "U11", "IN", "2", "GND_2", "2.1 'at U11's input'"), ("C34", "1", "U11", "OUT", "2", "GND_2", "2.1 'at U11's output'"),
    ("C2", "1", "U8", "VCAP", "2", "VS", "2.1 (VCAP)"), ("C12", "1", "U9", "VCAP", "2", "VS", "4.1 (VCAP)"),
    ("C20", "1", "U10", "VCAP", "2", "VS", "5.1 (VCAP)")]
OTHER_CAPS = [("C1", "1", "U8", "VS"), ("C11", "1", "U9", "VS"), ("C19", "1", "U10", "VS"), ("C3", "1", "U8", "OV"), ("C13", "1", "U9", "OV"),
              ("C21", "1", "U10", "OV"), ("C6", "1", "U3", "VOUT"), ("C10", "1", "J17", "A1"), ("C23", "1", "D8", "K"), ("C23", "2", "Q8", "S")]
GUARDS = {"U8": ("J1", "SETUP", ["D1", "C1", "C2", "R1", "R2", "C3", "Q1", "Q2", "D16", "R37", "C32", "R38"]),
          "U9": ("J2", "UV", ["D2", "C11", "C12", "R6", "R7", "C13", "Q3", "Q4", "D17", "R8", "C14", "R39"]),
          "U10": ("J3", "FRIDGE", ["D3", "C19", "C20", "R12", "R13", "C21", "Q6", "Q7", "D18", "R40", "C33", "R41"])}
HOT = ["Q3", "Q4", "Q5", "Q1", "Q2", "Q6", "Q7", "Q8", "D4", "D8", "U11", "J2", "J7", "R11", "R16", "R42"]


# ---------------------------------------------------------------------------------------------------------- geometry
class Sh:
    """A shape: a core (1 point, 2 points or a closed polygon) grown by a radius. Distances are exact, with few corners."""
    __slots__ = ("core", "r", "_bb")

    def __init__(self, core, r=0.0):
        self.core = [(float(x), float(y)) for x, y in core]
        self.r = float(r)
        self._bb = None

    @property
    def bb(self):
        if self._bb is None:
            xs = [p[0] for p in self.core]
            ys = [p[1] for p in self.core]
            self._bb = (min(xs) - self.r, min(ys) - self.r, max(xs) + self.r, max(ys) + self.r)
        return self._bb

    def moved(self, f):
        return Sh([f(p) for p in self.core], self.r)

    def grown(self, d):
        return Sh(self.core, self.r + d)

    @property
    def mid(self):
        b = self.bb
        return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)


def hull(pts):
    pts = sorted(set((round(x, 6), round(y, 6)) for x, y in pts))
    if len(pts) <= 2:
        return pts

    def half(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return half(pts) + half(reversed(pts))


def rect(x0, y0, x1, y1):
    return Sh([(min(x0, x1), min(y0, y1)), (max(x0, x1), min(y0, y1)), (max(x0, x1), max(y0, y1)), (min(x0, x1), max(y0, y1))])


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def edges(core):
    n = len(core)
    if n == 1:
        return [(core[0], core[0])]
    if n == 2:
        return [(core[0], core[1])]
    return [(core[i], core[(i + 1) % n]) for i in range(n)]


def crossing(a, b, c, d):
    def s(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    s1, s2, s3, s4 = s(a, b, c), s(a, b, d), s(c, d, a), s(c, d, b)
    return s1 * s2 < 0 and s3 * s4 < 0


def inside(p, core):
    if len(core) < 3:
        return False
    c = False
    for a, b in edges(core):
        if (a[1] > p[1]) != (b[1] > p[1]) and a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) > p[0]:
            c = not c
    return c


def gap(a, b):
    """Clear distance between two shapes; zero or negative when they touch or overlap (then roughly how deep)."""
    ea, eb = edges(a.core), edges(b.core)
    over = inside(a.core[0], b.core) or inside(b.core[0], a.core)
    d = None
    if not over:
        d = 1e9
        for p, q in ea:
            for r, s in eb:
                if crossing(p, q, r, s):
                    over = True
                    break
                d = min(d, pt_seg(p, r, s), pt_seg(q, r, s), pt_seg(r, p, q), pt_seg(s, p, q))
            if over:
                break
    if over:
        A, B = a.bb, b.bb
        return -max(0.001, min(min(A[2], B[2]) - max(A[0], B[0]), min(A[3], B[3]) - max(A[1], B[1])))
    return d - a.r - b.r


def far(a, b, lim):
    """True if the bounding boxes alone prove the gap is over lim."""
    A, B = a.bb, b.bb
    return A[0] - B[2] > lim or B[0] - A[2] > lim or A[1] - B[3] > lim or B[1] - A[3] > lim


def best_gap(sa, sb):
    return min(gap(a, b) for a in sa for b in sb)


# copper: KiCad's own polygon arithmetic
PSET = pcbnew.SHAPE_POLY_SET
ROUND = pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS
ERR = pcbnew.FromMM(0.004)


def iu(v):
    return int(round(v * 1e6))


def ps_of(pts):
    q = PSET()
    q.NewOutline()
    for x, y in pts:
        q.Append(iu(x), iu(y))
    return q


def ps_shape(sh, grow=0.0):
    r = sh.r + grow
    if r <= 1e-9:
        return ps_of(sh.core)
    convex = len(sh.core) < 3 or len(hull(sh.core)) == len(sh.core)
    if convex:
        k = 64
        rr = r / math.cos(math.pi / k)       # circumscribed: never smaller than the true curve
        return ps_of(hull([(x + rr * math.cos(2 * math.pi * i / k), y + rr * math.sin(2 * math.pi * i / k)) for x, y in sh.core for i in range(k)]))
    q = ps_of(sh.core)
    q.Inflate(iu(r), ROUND, ERR)
    return q


def ps_union(items):
    q = PSET()
    for p in items:
        q.Append(p)
    q.Simplify()
    return q


def ps_minus(a, b):
    q = PSET(a)
    q.BooleanSubtract(b)
    return q


def ps_and(a, b):
    q = PSET(a)
    q.BooleanIntersection(b)
    return q


def ps_area(a):
    return a.Area() / 1e12


def ps_grow(a, d):
    q = PSET(a)
    if d > 0:
        q.Inflate(iu(d), ROUND, ERR)
    elif d < 0:
        q.Deflate(iu(-d), ROUND, ERR)
    return q


def ps_pieces(a):
    a = PSET(a)
    a.Simplify()
    out = []
    for i in range(a.OutlineCount()):
        q = PSET()
        q.AddOutline(a.COutline(i))
        for h in range(a.HoleCount(i)):
            q.AddHole(a.CHole(i, h))
        out.append(q)
    return out


def shoelace(pts):
    return abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))) / 2


# ------------------------------------------------------------------------------------------- footprints, read when this runs
class Pad:
    __slots__ = ("num", "kind", "sh", "hole", "pos", "drill")     # kind: smd, th, npth


class Foot:
    pass


_FOOT = {}


def _mm(v):
    return (v.x / 1e6, v.y / 1e6)


def _pad_shape(p):
    """The pad as a core and a radius, checked against KiCad's own polygon of the same pad."""
    k = PSET()
    layer = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
    p.TransformShapeToPolygon(k, layer, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_INSIDE)
    x, y = _mm(p.GetPosition())
    ox, oy = _mm(p.GetOffset())
    w, h = p.GetSizeX() / 1e6, p.GetSizeY() / 1e6
    t = math.radians(p.GetOrientationDegrees())
    s = p.GetShape()
    r = None
    if s == pcbnew.PAD_SHAPE_CIRCLE:
        r = w / 2
    elif s == pcbnew.PAD_SHAPE_RECTANGLE:
        r = 0.0
    elif s == pcbnew.PAD_SHAPE_OVAL:
        r = min(w, h) / 2
    elif s == pcbnew.PAD_SHAPE_ROUNDRECT:
        r = p.GetRoundRectRadiusRatio() * min(w, h)
    if r is not None:
        a, b = w / 2 - r, h / 2 - r
        core = [(-a, -b), (a, -b), (a, b), (-a, b)]
        core = [(cx + ox, cy + oy) for cx, cy in core]
        core = [(x + cx * math.cos(t) + cy * math.sin(t), y - cx * math.sin(t) + cy * math.cos(t)) for cx, cy in core]
        core = hull(core)
        sh = Sh(core, r)
        kb = k.BBox()
        bb = (kb.GetLeft() / 1e6, kb.GetTop() / 1e6, kb.GetRight() / 1e6, kb.GetBottom() / 1e6)
        if max(abs(u - v) for u, v in zip(bb, sh.bb)) < 0.01 and abs(ps_area(ps_shape(sh)) - ps_area(k)) < 0.01 * ps_area(k) + 0.01:
            return sh
    o = k.COutline(0)
    return Sh([(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())])


def _graphic_points(g):
    s = g.GetShape()
    if s == pcbnew.SHAPE_T_SEGMENT:
        return [_mm(g.GetStart()), _mm(g.GetEnd())], None
    if s == pcbnew.SHAPE_T_RECTANGLE:
        return [_mm(v) for v in g.GetRectCorners()], None
    if s == pcbnew.SHAPE_T_CIRCLE:
        c, r = _mm(g.GetCenter()), g.GetRadius() / 1e6
        return [(c[0] + r * math.cos(i * math.pi / 24), c[1] + r * math.sin(i * math.pi / 24)) for i in range(48)], (c, r)
    if s == pcbnew.SHAPE_T_ARC:
        return [_mm(g.GetStart()), _mm(g.GetArcMid()), _mm(g.GetEnd())], None
    if s == pcbnew.SHAPE_T_POLY:
        o = g.GetPolyShape().COutline(0)
        return [(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())], None
    q = PSET()
    g.TransformShapeToPolygon(q, g.GetLayer(), 0, ERR, pcbnew.ERROR_INSIDE)
    o = q.COutline(0)
    return [(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())], None


def _loops(segs):
    """Closed loops made of straight segments."""
    segs = [(tuple(round(v, 3) for v in a), tuple(round(v, 3) for v in b)) for a, b in segs]
    out = []
    while segs:
        a, b = segs.pop(0)
        chain = [a, b]
        grown = True
        while grown and chain[0] != chain[-1]:
            grown = False
            for i, (p, q) in enumerate(segs):
                if p == chain[-1] or q == chain[-1]:
                    chain.append(q if p == chain[-1] else p)
                    segs.pop(i)
                    grown = True
                    break
        if chain[0] == chain[-1] and len(chain) > 3:
            out.append(chain[:-1])
    return out


def load_foot(fpid):
    """One footprint file as plain shapes at rotation 0, origin at the footprint's origin."""
    lib, name = fpid.split(":", 1)
    path = os.path.join(B6, "kicad", "MagicMillipod.pretty") if lib == "MagicMillipod" else os.path.join(FOOTPRINTS, lib + ".pretty")
    f_ = os.path.join(path, name + ".kicad_mod")
    key = (f_, os.path.getmtime(f_))
    if key in _FOOT:
        return _FOOT[key]
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise ValueError("KiCad cannot load %s" % fpid)
    F = Foot()
    F.pads, F.fab, F.bfab, F.segs, F.circle = [], [], [], [], None
    for p in fp.Pads():
        npth = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
        if not npth and not (p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu)):
            continue                                                    # solder-paste windows are not copper
        q = Pad()
        q.num, q.pos = p.GetNumber(), _mm(p.GetPosition())
        q.kind = "npth" if npth else ("th" if p.GetDrillSizeX() > 0 else "smd")
        q.drill = (min(p.GetDrillSizeX(), p.GetDrillSizeY()) / 1e6, max(p.GetDrillSizeX(), p.GetDrillSizeY()) / 1e6)
        q.sh = _pad_shape(p) if not npth else Sh([q.pos], q.drill[1] / 2)
        q.hole = None
        if q.drill[0] > 0:
            t = math.radians(p.GetOrientationDegrees())
            hx, hy = p.GetDrillSizeX() / 1e6, p.GetDrillSizeY() / 1e6
            r = min(hx, hy) / 2
            a, b = hx / 2 - r, hy / 2 - r
            q.hole = Sh(hull([(q.pos[0] + s * (a * math.cos(t) + b * math.sin(t)), q.pos[1] + s * (-a * math.sin(t) + b * math.cos(t))) for s in (-1, 1)]), r)
        F.pads.append(q)
    big = None
    for g in fp.GraphicalItems():
        if g.GetClass() != "PCB_SHAPE" or g.GetLayer() not in (pcbnew.F_Fab, pcbnew.B_Fab):
            continue
        pts, circ = _graphic_points(g)
        (F.fab if g.GetLayer() == pcbnew.F_Fab else F.bfab).extend(pts)
        if g.GetLayer() == pcbnew.F_Fab:
            if g.GetShape() == pcbnew.SHAPE_T_SEGMENT:
                F.segs.append(tuple(pts))
            if circ and (big is None or circ[1] > big[1]):
                big = circ
    if big and all(dist(p, big[0]) <= big[1] + 0.06 for p in F.fab):
        F.circle = big
    F.cy = {}
    fp.BuildCourtyardCaches()
    for side, layer in (("F", pcbnew.F_CrtYd), ("B", pcbnew.B_CrtYd)):
        c = fp.GetCourtyard(layer)
        shapes = []
        for i in range(c.OutlineCount()):
            o = c.COutline(i)
            pts = [(o.CPoint(k).x / 1e6, o.CPoint(k).y / 1e6) for k in range(o.PointCount())]
            x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
            x1, y1 = max(p[0] for p in pts), max(p[1] for p in pts)
            m, r = ((x0 + x1) / 2, (y0 + y1) / 2), (x1 - x0) / 2
            if len(pts) > 12 and all(abs(dist(p, m) - r) < 0.01 for p in pts):
                shapes.append(Sh([m], r))
            else:
                shapes.append(Sh(pts))
        F.cy[side] = shapes
    _FOOT[key] = F
    return F


# ------------------------------------------------------------------------------------------------- the Mega, from KiCad's template
def _sexpr(text):
    tok = re.compile(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)')
    stack, cur = [], []
    for m in tok.finditer(text):
        if m.group(2) == "(":
            stack.append(cur)
            cur = []
        elif m.group(2) == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        else:
            cur.append(m.group(1) if m.group(1) is not None else m.group(3))
    return cur[0]


_TPL = {}


def mega_template():
    """({(our header, our pin key): (mega x, mega y)}, {hole positions}, ICSP rectangle) read from KiCad's Arduino_Mega template."""
    if _TPL:
        return _TPL["v"]
    with open(TEMPLATE, encoding="utf-8") as f:
        t = _sexpr(f.read())

    def sub(n, k):
        return [c for c in n if isinstance(c, list) and c and c[0] == k]
    pins, holes, seen = {}, [], {}
    for fp in sub(t, "footprint"):
        at = [float(v) for v in sub(fp, "at")[0][1:]]
        a = math.radians(at[2] if len(at) > 2 else 0.0)
        pads = []
        for p in sub(fp, "pad"):
            q = [float(v) for v in sub(p, "at")[0][1:3]]
            X = at[0] + q[0] * math.cos(a) + q[1] * math.sin(a)
            Y = at[1] - q[0] * math.sin(a) + q[1] * math.cos(a)
            n = sub(p, "net")
            pads.append((round(X - 100, 4), round(100 - Y, 4), n[0][-1] if n else ""))
        if len(pads) == 1:
            holes.append(pads[0][:2])
            continue
        xs = [p[0] for p in pads]
        top = pads[0][1] > 26
        two_rows = len(pads) == 36
        ours = "J19" if two_rows else "J13" if len(pads) == 10 else \
            ("J14" if min(xs) < 60 else "J15") if top else ("J16" if min(xs) < 40 else "J17" if min(xs) < 60 else "J18")
        for x, y, net in pads:
            n = net.lstrip("/").replace("*", "")
            m = re.search(r"\{slash\}(\d+)$", n)
            if ours == "J13" and n[:3] in ("SCL", "SDA"):
                key = n[:3]
            elif m:
                key = "D" + m.group(1)
            elif n.isdigit():
                key = "D" + n
            elif n == "+5V":
                key = ("5V_1" if x < 95 else "5V_2") if two_rows else "5V"
            elif n == "GND":
                key = ("GND_35" if x < 95 else "GND_36") if two_rows else "GND" if ours == "J13" else ("GND_6" if x < 42 else "GND_7")
            else:
                key = {"~{RESET}": "RESET", "+3V3": "3V3", "VCC": "VIN"}.get(n, "NC" if n.startswith("unconnected") else n)
            if (ours, key) in pins:
                raise ValueError("template pin %s %s found twice" % (ours, key))
            pins[(ours, key)] = (x, y)
            seen.setdefault(ours, 0)
            seen[ours] += 1
    icsp = None
    for g in sub(t, "gr_rect"):
        if sub(g, "layer")[0][1] == "Dwgs.User":
            s, e = [[float(v) for v in sub(g, k)[0][1:]] for k in ("start", "end")]
            icsp = (min(s[0], e[0]) - 100, 100 - max(s[1], e[1]), max(s[0], e[0]) - 100, 100 - min(s[1], e[1]))
    if len(pins) != 86 or icsp is None or len(holes) != 6:
        raise ValueError("KiCad's template did not read as expected: %d pins, %d holes, ICSP %s" % (len(pins), len(holes), icsp))
    _TPL["v"] = (pins, holes, icsp)
    return _TPL["v"]


# FACTS.md section 5, typed: first and last pin of each header, to hold the template against
FACTS_ENDS = {"J13": (("SCL", 18.80, 50.80), ("D8", 41.66, 50.80)), "J14": (("D7", 45.72, 50.80), ("D0", 63.50, 50.80)),
              "J15": (("D14", 68.58, 50.80), ("D21", 86.36, 50.80)), "J16": (("NC", 27.94, 2.54), ("VIN", 45.72, 2.54)),
              "J17": (("A0", 50.80, 2.54), ("A7", 68.58, 2.54)), "J18": (("A8", 73.66, 2.54), ("A15", 91.44, 2.54)),
              "J19": (("5V_1", 93.98, 50.80), ("GND_36", 96.52, 7.62))}


# ---------------------------------------------------------------------------------------- reading placement.json (the one adapter)
def load_json(path):
    """JSON that remembers keys written twice in one object (json keeps only the last one)."""
    dup = []

    def pairs(items):
        seen = set()
        for k, _ in items:
            if k in seen:
                dup.append(k)
            seen.add(k)
        return dict(items)
    with open(path, encoding="utf-8") as f:
        d = json.load(f, object_pairs_hook=pairs)
    return d, dup


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


LAYER_WORDS = {"f.cu": "F", "top": "F", "f": "F", "front": "F", "b.cu": "B", "bottom": "B", "b": "B", "back": "B"}


def layers_of(v):
    if isinstance(v, str):
        v = [v]
    out = set()
    for s in v or []:
        w = str(s).strip().lower()
        if w in ("both", "*.cu", "all"):
            out |= {"F", "B"}
        elif w in LAYER_WORDS:
            out.add(LAYER_WORDS[w])
        else:
            out.add("?" + str(s))
    return out


def points_of(v):
    """A polygon as [(x, y)], from [[x, y], ...], [{x, y}, ...] or {"points": ...}. None if it is none of these."""
    if isinstance(v, dict):
        v = v.get("points") or v.get("polygon") or v.get("pts")
    if not isinstance(v, list) or len(v) < 3:
        return None
    out = []
    for p in v:
        if isinstance(p, dict):
            p = [p.get("x"), p.get("y")]
        if not (isinstance(p, (list, tuple)) and len(p) >= 2 and num(p[0]) and num(p[1])):
            return None
        out.append((float(p[0]), float(p[1])))
    if dist(out[0], out[-1]) < 1e-9:
        out.pop()
    return out if len(out) >= 3 else None


def listed_areas(e):
    """[(key, layer or None, number)] for everything in a copper entry that claims to be a size."""
    out = []
    for k, v in e.items():
        kl = k.lower()
        if not ("area" in kl or "mm2" in kl) or re.search(r"min|limit|need|require|target|gate", kl):
            continue
        if num(v):
            out.append((k, None, float(v)))
        elif isinstance(v, dict):
            for a, b in v.items():
                if num(b) and not re.search(r"min|limit|need|require|target|gate", a.lower()):
                    lay = layers_of(a)
                    out.append(("%s.%s" % (k, a), next(iter(lay)) if lay <= {"F", "B"} and len(lay) == 1 else None, float(b)))
    return out


class Copper:
    pass


class Placed:
    """One part put on the board: real pads, bodies and courtyards at its x, y, rotation."""

    def xf(self, p):
        x, y = p[0] - self.anchor[0], p[1] - self.anchor[1]
        X, Y = x * self.c + y * self.s, -x * self.s + y * self.c
        if self.mir:          # bottom side: turned by 'rotation' as seen from the top, then flipped left-right about the part's x (SetOrientation, then Flip)
            X = -X
        return (self.x + X, self.y + Y)

    def xfs(self, shapes):
        return [s.moved(self.xf) for s in shapes]

    def pads_of(self, key):
        return [p for p in self.pads if p["key"] == key]

    @property
    def centre(self):
        b = [s.bb for s, _, _ in self.bodies] or [p["sh"].bb for p in self.pads]
        return ((min(v[0] for v in b) + max(v[2] for v in b)) / 2, (min(v[1] for v in b) + max(v[3] for v in b)) / 2)

    @property
    def smd(self):
        return not any(p["kind"] in ("th", "npth") for p in self.pads)


def build_part(ref, raw, pm, nl):
    q = Placed()
    q.ref, q.raw, q.pm, q.fam = ref, raw, pm, pm["family"]
    q.x, q.y = float(raw["x"]), float(raw["y"])
    q.rot = float(raw.get("rotation") or 0) + float(pm.get("rotation_offset") or 0)
    a = math.radians(q.rot % 360)
    q.c, q.s = round(math.cos(a), 12), round(math.sin(a), 12)
    q.side = str(raw.get("side", "")).strip().lower()
    q.mir = q.side == "bottom"
    F = load_foot(pm["footprint"])
    by_num = {}
    for k, v in (pm.get("pads") or {}).items():
        for n in (v if isinstance(v, list) else [v]):
            if n is not None:
                by_num[str(n)] = k
    q.anchor = (0.0, 0.0)
    if pm.get("anchor_pin") is not None:
        v = pm["pads"][pm["anchor_pin"]]
        n = str(v[0] if isinstance(v, list) else v)
        q.anchor = min((p.pos for p in F.pads if p.num == n), key=lambda t: dist(t, (0, 0)))
    nets = nl.get("pins") or {}
    q.pads = []
    for p in F.pads:
        k = by_num.get(p.num) if p.kind != "npth" else None
        q.pads.append({"ref": ref, "num": p.num, "key": k, "net": nets.get(k), "kind": p.kind, "pos": q.xf(p.pos), "drill": p.drill,
                       "sh": p.sh.moved(q.xf), "hole": p.hole.moved(q.xf) if p.hole else None})
    q.unmapped = [k for k, n in nets.items() if n is not None and not any(p["key"] == k for p in q.pads)]
    q.height, q.below = FAMILY.get(q.fam, (None, None))
    if q.fam not in FAMILY:
        q.height = None
    # bodies: (shape, bottom z, top z). The sound board is two sockets on the board and a module above them.
    local, q.module, q.under = [], None, []
    if q.fam == "ada2217":
        loops = _loops(F.segs)
        outer = max(loops, key=shoelace)
        q.module = Sh(outer).moved(q.xf)
        q.usb_reach = [q.xf(v) for v in F.fab]
        for row in sorted(set(round(p.pos[1], 2) for p in F.pads)):
            xs = [p.pos[0] for p in F.pads if abs(p.pos[1] - row) < 0.05]
            local.append(rect(min(xs) - 1.27, row - 1.27, max(xs) + 1.27, row + 1.27))
    elif q.fam == "mega_header":
        b = [p.sh.bb for p in F.pads]
        local.append(rect(min(v[0] for v in b), min(v[1] for v in b), max(v[2] for v in b), max(v[3] for v in b)))
        q.under = q.xfs([Sh(hull(F.bfab))])
    elif q.fam.startswith("hole_"):
        pass
    elif F.fab:
        local.append(Sh([F.circle[0]], F.circle[1]) if F.circle else Sh(hull(F.fab)))
        if q.fam in MAX_BODY:
            cu = [p for p in F.pads if p.kind != "npth"]
            m = (sum(p.pos[0] for p in cu) / len(cu), sum(p.pos[1] for p in cu) / len(cu))
            big = MAX_BODY[q.fam]
            local.append(Sh([m], big[1] / 2) if big[0] == "dia" else rect(m[0] - big[1] / 2, m[1] - big[2] / 2, m[0] + big[1] / 2, m[1] + big[2] / 2))
    else:
        pts = []
        for p in F.pads:
            b = p.sh.bb
            pts += [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])]
        local.append(Sh([F.pads[0].pos], F.pads[0].sh.r) if len(F.pads) == 1 and len(F.pads[0].sh.core) == 1 else Sh(hull(pts)))
    q.bodies = [(s, 0.0, q.height) for s in q.xfs(local)]
    q.fab_bb = Sh(hull(F.fab)).moved(q.xf).bb if F.fab else None
    q.cy = {("B" if k == "F" else "F") if q.mir else k: q.xfs(v) for k, v in F.cy.items()}
    q.clear = None
    if q.fam.startswith("hole_"):
        q.clear = Sh([q.xf((0, 0))], float(pm["clear_diameter"]) / 2)
    return q


class Model:
    """Everything the checks need. P is the parsed placement.json."""

    def __init__(self, P, N, PM, dup=(), notes="", budget=None):
        self.P, self.N, self.PM, self.notes, self.budget = P, N["parts"], PM["parts"], notes, budget
        self.problems = ["key %r is written twice in one JSON object" % k for k in dup]
        b = P.get("board") or {}
        self.W = b.get("width", P.get("width"))
        self.H = b.get("height", P.get("height"))
        if not (num(self.W) and num(self.H) and self.W > 0 and self.H > 0):
            self.problems.append("board width and height are missing or not numbers")
            self.W, self.H = 0.0, 0.0
        for k in ("Y_OFF", "not_placed", "keepouts", "copper_areas", "clip_leads"):
            if k not in P:
                self.problems.append("field %r is missing (brief C)" % k)
        self.yoff = P.get("Y_OFF") if num(P.get("Y_OFF")) else None
        if "Y_OFF" in P and self.yoff is None:
            self.problems.append("Y_OFF is not a number")
        items = []
        for name in ("parts", "holes"):
            v = P.get(name)
            if v is None:
                if name == "parts":
                    self.problems.append("field 'parts' is missing")
                continue
            if isinstance(v, dict):
                v = [dict(d, ref=r) for r, d in v.items()]
            items += [(name, d) for d in v]
        self.refs, self.parts, self.where = [], {}, {}
        for name, d in items:
            r = d.get("ref")
            self.refs.append(r)
            self.where.setdefault(r, []).append((name, d))
            if r == "F2":
                continue
            if r not in self.PM or r not in self.N:
                continue
            bad = [k for k in ("x", "y") if not num(d.get(k))]
            if not num(d.get("rotation", 0 if name == "holes" else None)):
                bad.append("rotation")
            if "side" not in d and name != "holes":
                bad.append("side")
            elif str(d.get("side", "top")).strip().lower() not in ("top", "bottom"):
                bad.append("side=%r" % d.get("side"))
            if bad:
                self.problems.append("%s: missing or wrong %s" % (r, ", ".join(bad)))
            if any(k in ("x", "y") for k in bad) or r in self.parts:
                continue
            if not num(d.get("rotation", 0)):
                d = dict(d, rotation=0)
            if name == "holes" and "side" not in d:
                d = dict(d, side="top")
            self.parts[r] = build_part(r, d, self.PM[r], self.N[r])
        np_ = P.get("not_placed") or []
        self.not_placed = {}
        for d in np_:
            r = d.get("ref") if isinstance(d, dict) else d
            self.not_placed[r] = (d.get("reason") or "") if isinstance(d, dict) else ""
        # drawn copper: copper_areas, and any other top-level list whose entries carry a net and a polygon
        self.copper, self.bad_copper = [], []
        for name, v in P.items():
            if not isinstance(v, list) or name in ("parts", "holes", "keepouts"):
                continue
            for i, e in enumerate(v):
                if not isinstance(e, dict) or "net" not in e or not any(k in e for k in ("polygon", "points", "outline")):
                    if name == "copper_areas":
                        self.bad_copper.append("copper_areas[%d] has no net or no polygon" % i)
                    continue
                c = Copper()
                c.name = "%s[%d]" % (name, i)
                c.owner = str(e.get("owner", "")).strip()
                c.net = e["net"]
                c.pts = points_of(e.get("polygon") or e.get("points") or e.get("outline"))
                c.layers = layers_of(e.get("layers") or e.get("layer"))
                c.listed = listed_areas(e)
                tag = "%s (%s, %s)" % (c.name, c.owner or "no owner", c.net)
                if c.pts is None:
                    self.bad_copper.append("%s: polygon is not a list of at least three x, y points" % tag)
                    continue
                if not c.layers or any(x.startswith("?") for x in c.layers):
                    self.bad_copper.append("%s: layers %s not understood (use F.Cu, B.Cu)" % (tag, e.get("layers")))
                    c.layers = {x for x in c.layers if not x.startswith("?")}
                if c.net not in self.netset():
                    self.bad_copper.append("%s: no such net in netlist.json" % tag)
                c.sh = Sh(c.pts)
                c.ps = ps_of(c.pts)
                c.ps.Simplify()
                c.gross = ps_area(c.ps)
                if c.ps.OutlineCount() != 1 or abs(c.gross - shoelace(c.pts)) > 0.01:
                    self.bad_copper.append("%s: polygon crosses itself" % tag)
                self.copper.append(c)
        self._obs = {}

    def netset(self):
        if not hasattr(self, "_nets"):
            self._nets = {n for p in self.N.values() for n in (p.get("pins") or {}).values() if n}
        return self._nets

    def pads(self):
        for q in self.parts.values():
            for p in q.pads:
                yield p

    def pad(self, ref, key):
        """The pads of one pin; [] if the part is not placed."""
        return self.parts[ref].pads_of(key) if ref in self.parts else []

    def main_pad(self, ref, key):
        """A jack's sleeve has case lugs on the same pad number: the terminal itself is the largest pad."""
        v = self.pad(ref, key)
        if ref in BOTTOM_JACKS and len(v) > 1:
            return [max(v, key=lambda p: (p["sh"].bb[2] - p["sh"].bb[0]) * (p["sh"].bb[3] - p["sh"].bb[1]))]
        return v

    # -- copper
    def board_ps(self):
        return ps_of([(CU_EDGE, CU_EDGE), (self.W - CU_EDGE, CU_EDGE), (self.W - CU_EDGE, self.H - CU_EDGE), (CU_EDGE, self.H - CU_EDGE)])

    def obstacles(self, net, layer, clr):
        """Everything copper of this net must stay off on this layer: other nets' pads with clr, bare holes, kept-clear rings."""
        k = (net, layer, clr)
        if k not in self._obs:
            v = []
            for q in self.parts.values():
                if q.clear:
                    v.append(ps_shape(q.clear))
                if q.fam == "nettie" and layer == "F" and net not in [p["net"] for p in q.pads]:
                    v.append(ps_shape(q.bodies[0][0], clr))
                for p in q.pads:
                    if p["kind"] == "npth":
                        if not q.clear:
                            v.append(ps_shape(p["sh"], HOLE_CLR))
                    elif p["net"] != net or net is None:
                        if layer == "F" or p["kind"] == "th":
                            v.append(ps_shape(p["sh"], clr))
            self._obs[k] = ps_union(v)
        return self._obs[k]

    def drawn(self, net, layer, entries=None):
        v = [c.ps for c in (self.copper if entries is None else entries) if c.net == net and layer in c.layers]
        if not v:
            return None
        return ps_grow(ps_grow(ps_union(v), 0.01), -0.01)         # outlines that share an edge become one

    def real(self, net, layer, entries=None, clr=CU_CLR):
        d = self.drawn(net, layer, entries)
        return None if d is None else ps_minus(ps_and(d, self.board_ps()), self.obstacles(net, layer, clr))


def width_between(region, t1, t2, reach1, reach2, want=UV_WIDTH):
    """Widest disc that can travel through region from one set of pads to the other (its edge ends within reach of the pad)."""
    if region is None or not t1 or not t2 or region.OutlineCount() == 0:
        return 0.0

    def ok(w):
        e = ps_grow(region, -w / 2)
        if e.OutlineCount() == 0:
            return False
        a = ps_union([ps_shape(p["sh"], w / 2 + reach1) for p in t1])
        b = ps_union([ps_shape(p["sh"], w / 2 + reach2) for p in t2])
        return any(ps_area(ps_and(x, a)) > 1e-7 and ps_area(ps_and(x, b)) > 1e-7 for x in ps_pieces(e))
    lo, hi = (want - WIDTH_TOL, 25.0) if ok(want - WIDTH_TOL) else (0.0, want - WIDTH_TOL)
    if lo == 0.0 and not ok(0.1):
        return 0.0
    for _ in range(11):
        m = (lo + hi) / 2
        if ok(m):
            lo = m
        else:
            hi = m
    return lo


def reach_of(pads, layer):
    """How near the pad the copper must come: 0.6 on a pad's own layer; 3.0 under an SMD pad, where stitching vias round the pad join it."""
    return 3.0 if layer == "B" and all(p["kind"] == "smd" for p in pads) else 0.6


# --------------------------------------------------------------------------------------------------------------- the checks
class Row:
    def __init__(self, id, status, what, measured, limit="", source="", details=()):
        self.id, self.status, self.what, self.measured, self.limit, self.source = id, status, what, measured, limit, source
        self.details = list(details)


def gate(id, bad, what, measured, limit, source, seen=1):
    """A gated row. Nothing examined is a failure, never a pass."""
    bad = list(bad)
    if not seen:
        bad.insert(0, "nothing could be examined")
    return Row(id, "FAIL" if bad else "PASS", what, measured, limit, source, bad)


def padname(p):
    return "%s.%s" % (p["ref"], p["key"] or p["num"] or "peg")


def c_inventory(M):
    rows = []
    want = set(M.N)
    have = set(M.refs)
    left = set(M.not_placed)
    missing = sorted(want - have - left)
    extra = sorted(str(r) for r in have - want)
    bad = ["%s is neither placed nor in not_placed" % r for r in missing] + ["%s is not in the netlist" % r for r in extra]
    rows.append(gate("0a", bad, "every part of the netlist is there", "%d placed + %d left out of %d" % (len(have & want), len(left & want), len(want)),
                     "all", "netlist.json, brief C", len(M.refs)))
    bad = ["%s appears %d times (%s)" % (r, len(v), "; ".join("%s at %s, %s" % (n, d.get("x"), d.get("y")) for n, d in v))
           for r, v in sorted(M.where.items(), key=lambda t: str(t[0])) if len(v) > 1]
    bad += ["%s is both placed and in not_placed" % r for r in sorted(left & have)]
    rows.append(gate("0b", bad, "no part placed twice", "%d entries, %d refs" % (len(M.refs), len(have)), "once each", "brief C", len(M.refs)))
    bad = ["%s may not be left out" % r for r in sorted(str(x) for x in left - MAY_BE_LEFT_OUT)]
    bad += ["%s has no reason" % r for r in sorted(left & MAY_BE_LEFT_OUT) if not str(M.not_placed[r]).strip()]
    rows.append(gate("0c", bad, "only F2, J9 are left out, each with a reason", ", ".join(sorted(str(x) for x in left)) or "none", "F2, J9", "brief C, settled answer 1"))
    rows.append(gate("0d", M.problems, "every field is there and readable", "%d problems" % len(M.problems), "0", "brief C, B.5's format"))
    bad = ["%s: pin %s has a net but no pad" % (q.ref, k) for q in M.parts.values() for k in q.unmapped]
    fpname = 0
    for q in M.parts.values():
        f = q.raw.get("footprint")
        if f:
            fpname += 1
            if f.split(":")[-1] != q.pm["footprint"].split(":")[-1]:
                bad.append("%s: placement names footprint %s, pinmap.json %s" % (q.ref, f, q.pm["footprint"]))
    rows.append(gate("0e", bad, "every wired pin has a pad in its footprint", "%d parts" % len(M.parts), "all", "pinmap.json, netlist.json", len(M.parts)))
    # what the placement says about its own pins
    bad, n, none = [], 0, []
    for q in M.parts.values():
        pins = q.raw.get("pins")
        if not q.pads or q.clear:
            d = q.raw.get("diameter")
            if num(d) and q.pads and abs(d - q.pads[0]["drill"][1]) > 0.011:
                bad.append("%s: hole listed %.2f, footprint %.2f" % (q.ref, d, q.pads[0]["drill"][1]))
            continue
        if isinstance(pins, dict):
            pins = [dict(v, name=k) if isinstance(v, dict) else {"name": k, "x": v[0], "y": v[1]} for k, v in pins.items()]
        if not pins:
            none.append(q.ref)
            continue
        named, worst = set(), (0, None)
        for p in pins:
            k = str(p.get("name", p.get("key", p.get("pad", ""))))
            own = q.pads_of(k) or [t for t in q.pads if t["num"] == k]
            if not own or not (num(p.get("x")) and num(p.get("y"))):
                bad.append("%s: listed pin %r is not a pin of the part" % (q.ref, k))
                continue
            n += 1
            named.add(own[0]["key"])
            d = min(min(dist((p["x"], p["y"]), t["pos"]), dist((p["x"], p["y"]), t["sh"].mid)) for t in own)
            if d > worst[0]:
                worst = (d, k)
        if worst[0] > POS_TOL:
            bad.append("%s: pin %s is listed %.2f mm from where its footprint puts it" % (q.ref, worst[1], worst[0]))
        lost = sorted({t["key"] for t in q.pads if t["key"]} - named)
        if lost:
            bad.append("%s: pins %s are not listed" % (q.ref, ", ".join(lost)))
    if none:
        bad.append("no pins listed for %d parts (%s ...)" % (len(none), ", ".join(none[:6])))
    rows.append(gate("0f", bad, "listed pins are where the footprints put them", "%d pins compared" % n, "%.2f mm" % POS_TOL, "footprint files, B.5's format", n))
    look = []
    for q in M.parts.values():
        h = q.raw.get("height")
        if num(h) and q.height is not None and not q.clear and q.fam != "ada2217" and h < q.height - 0.25:
            look.append("%s: height listed %.1f, parts_mechanical.md %.1f" % (q.ref, h, q.height))
        o = points_of(q.raw.get("outline"))
        if o and q.bodies and q.fam not in ("mega_header",):
            a, b = Sh(o).bb, q.module.bb if q.module else q.fab_bb or q.bodies[0][0].bb
            d = max(a[0] - b[0], a[1] - b[1], b[2] - a[2], b[3] - a[3])
            if d > 0.3:
                look.append("%s: listed outline is %.1f mm short of the body in the footprint" % (q.ref, d))
    rows.append(Row("0g", "LOOK" if look else "INFO", "listed heights and outlines against mine (mine are used)", "%d differ" % len(look), "", "parts_mechanical.md", look))
    return rows


def c_mega(M):
    rows = []
    pins, holes, _ = mega_template()
    src = "KiCad Arduino_Mega template, FACTS 5"
    for h, ends in FACTS_ENDS.items():
        for k, x, y in ends:
            if dist(pins[(h, k)], (x, y)) > 0.006:
                rows.append(Row("1x", "FAIL", "template against FACTS 5", "%s %s differ" % (h, k), "0.006", src))
    if M.yoff is None:
        return rows + [gate("1" + c, ["Y_OFF is missing"], w, "-", "", src) for c, w in
                       (("a", "Mega header pins"), ("b", "one Y_OFF for all"), ("c", "H9, H10, H12 on the Mega's holes"), ("d", "H11"), ("e", "gap D8 to D7"))]
    bad, n, worst, offs = [], 0, 0.0, {}
    for h in HEADERS:
        q = M.parts.get(h)
        if not q:
            bad.append("%s is not placed" % h)
            continue
        wrong = []
        for k in M.N[h]["pins"]:
            p = q.pads_of(k)
            if len(p) != 1 or (h, k) not in pins:
                bad.append("%s pin %s: no pad, or not in the template" % (h, k))
                continue
            mx, my = pins[(h, k)]
            d = dist(p[0]["pos"], (mx - LEFT, M.yoff - my))
            n += 1
            worst = max(worst, d)
            offs.setdefault(h, []).append(p[0]["pos"][1] + my)
            if d > POS_TOL:
                there = [a[1] for a, b in pins.items() if a[0] == h and dist(p[0]["pos"], (b[0] - LEFT, M.yoff - b[1])) <= POS_TOL]
                wrong.append("%s%s" % (k, " sits on the Mega's %s" % there[0] if there else " off by %.2f" % d))
        if wrong:
            bad.append("%s: %d of %d pins wrong: %s" % (h, len(wrong), len(M.N[h]["pins"]), ", ".join(wrong[:4]) + (" ..." if len(wrong) > 4 else "")))
    rows.append(gate("1a", bad, "Mega header pins, by name, over the Mega's own", "%d of 86 right, worst %.3f mm" % (n - sum(int(b.split(": ")[1].split()[0]) for b in bad if " pins wrong" in b), worst),
                     "%.2f mm" % POS_TOL, src, n))
    if n != 86 and rows[-1].status == "PASS":
        rows[-1].status, rows[-1].details = "FAIL", ["only %d of 86 pins compared" % n]
    for h in ("H9", "H10", "H11", "H12"):
        if h in M.parts:
            offs[h] = [M.parts[h].y + MEGA_HOLES[h][1]]
    each = {k: sum(v) / len(v) for k, v in offs.items()}
    bad = ["%s stands at Y_OFF %.3f" % (k, v) for k, v in sorted(each.items()) if abs(v - M.yoff) > POS_TOL]
    rows.append(gate("1b", bad, "one Y_OFF for headers and holes", "%.3f to %.3f from %d parts" % (min(each.values()), max(each.values()), len(each)) if each else "-",
                     "Y_OFF = %.3f" % M.yoff, "brief C rule 1", len(each)))
    bad, txt = [], []
    for h in ("H9", "H10", "H12"):
        if h not in M.parts:
            bad.append("%s is not placed" % h)
            continue
        if min(dist(MEGA_HOLES[h], t) for t in holes) > 0.006:
            bad.append("%s: FACTS 5 and the template differ" % h)
        d = dist((M.parts[h].x, M.parts[h].y), (MEGA_HOLES[h][0] - LEFT, M.yoff - MEGA_HOLES[h][1]))
        txt.append("%s %.3f" % (h, d))
        if d > POS_TOL:
            bad.append("%s is %.2f mm off the Mega's hole" % (h, d))
    rows.append(gate("1c", bad, "H9, H10, H12 on the Mega's holes", ", ".join(txt), "%.2f mm" % POS_TOL, "FACTS 5, decisions 9.3"))
    if "H11" in M.parts:
        d = dist((M.parts["H11"].x, M.parts["H11"].y), (MEGA_HOLES["H11"][0] - LEFT, M.yoff - MEGA_HOLES["H11"][1]))
        rows.append(gate("1d", ["H11 is %.2f mm off" % d] if d > POS_TOL else [], "H11, the bare hole, on the Mega's hole", "%.3f" % d, "%.2f mm" % POS_TOL, "FACTS 5, parts_mechanical 25"))
    else:
        rows.append(gate("1d", ["H11 is not placed"], "H11, the bare hole, on the Mega's hole", "missing", "placed", "settled answer 1, decisions 17.4, parts_mechanical 25"))
    a, b = M.pad("J13", "D8"), M.pad("J14", "D7")
    if a and b:
        d = b[0]["pos"][0] - a[0]["pos"][0]
        rows.append(gate("1e", [] if abs(d - 4.064) <= POS_TOL else ["the 4.06 gap is not between D8 (left) and D7 (right): mirrored or shifted"],
                         "mirror detector: D8 to D7, left to right", "%.3f" % d, "4.06", "STEP2_BRIEF"))
    else:
        rows.append(gate("1e", ["J13 or J14 missing"], "mirror detector", "-", "4.06", "STEP2_BRIEF"))
    x = max(v[2] for v in MEGA_SOCKETS.values()) - LEFT
    rows.append(gate("1f", [] if x < 0 else ["socket under the board"], "the Mega's USB and DC jack end left of our edge", "x %.1f" % x, "< 0 (+/-1)", "FACTS 5, STEP2_BRIEF 6"))
    return rows


def jack_axis(M, r):
    """(point of the plug face on the axis, unit vector out of the opening), from the terminals alone."""
    c, s = M.pad(r, "centre"), M.pad(r, "sleeve")
    if not c or not s:
        return None
    c = c[0]["pos"]
    m = (sum(p["pos"][0] for p in s) / len(s), sum(p["pos"][1] for p in s) / len(s))
    L = dist(c, m)
    u = ((m[0] - c[0]) / L, (m[1] - c[1]) / L)
    d = PIN_TO_FACE[r][0]
    return (c[0] + u[0] * d, c[1] + u[1] * d), u


def row_face(q):
    """Pluggable terminals: (face middle, outward unit vector, half width). The face is the side of the body farther from the pins (8.0 against 1.2)."""
    a, b = q.pads[0]["pos"], q.pads[-1]["pos"]
    L = dist(a, b)
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (-t[1], t[0])
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    core = q.bodies[0][0].core
    d = [(p[0] - m[0]) * n[0] + (p[1] - m[1]) * n[1] for p in core]
    w = [(p[0] - m[0]) * t[0] + (p[1] - m[1]) * t[1] for p in core]
    if -min(d) > max(d):
        n, far_ = (-n[0], -n[1]), -min(d)
    else:
        far_ = max(d)
    mid = (max(w) + min(w)) / 2
    return (m[0] + n[0] * far_ + t[0] * mid, m[1] + n[1] * far_ + t[1] * mid), n, (max(w) - min(w)) / 2


def band(p, u, half, length):
    """A rectangle from point p along unit vector u, half wide to each side."""
    t = (-u[1], u[0])
    return Sh([(p[0] + t[0] * half, p[1] + t[1] * half), (p[0] - t[0] * half, p[1] - t[1] * half),
               (p[0] - t[0] * half + u[0] * length, p[1] - t[1] * half + u[1] * length), (p[0] + t[0] * half + u[0] * length, p[1] + t[1] * half + u[1] * length)])


def c_edges(M):
    rows, bad, txt, faces = [], [], [], {}
    for r in BOTTOM_JACKS:
        a = jack_axis(M, r) if r in M.parts else None
        if not a:
            bad.append("%s is not placed" % r)
            continue
        f, u = a
        faces[r] = f
        txt.append("%s %+.2f" % (r, f[1] - M.H))
        if u[1] < 0.9998:
            bad.append("%s opens towards (%+.1f, %+.1f), not towards the bottom edge" % (r, u[0], u[1]))
        elif abs(f[1] - M.H) > FACE_TOL:
            bad.append("%s: plug face is %.2f mm %s the edge" % (r, abs(f[1] - M.H), "inside" if f[1] < M.H else "outside"))
        elif not 0 < f[0] < M.W:
            bad.append("%s is beside the board" % r)
    rows.append(gate("2a", bad, "J1, J2, J7, J3, J12 open at the bottom edge", "face to edge: " + ", ".join(txt), "0 +/-%.1f, facing down" % FACE_TOL,
                     "brief C rule 2; 'at the edge' read as 0.5; pin to face: makers' drawings", len(faces)))
    bad, txt = [], []
    for r in TOP_TERMINALS:
        if r not in M.parts:
            bad.append("%s is not placed" % r)
            continue
        f, u, _ = row_face(M.parts[r])
        txt.append("%s %+.2f" % (r, f[1]))
        if u[1] > -0.9998:
            bad.append("%s opens towards (%+.1f, %+.1f), not towards the top edge" % (r, u[0], u[1]))
        elif abs(f[1]) > FACE_TOL:
            bad.append("%s: open face is at y %.2f" % (r, f[1]))
    rows.append(gate("2b", bad, "J4, J5, J6 open at the top edge", "face y: " + ", ".join(txt), "0 +/-%.1f, facing up" % FACE_TOL, "brief C rule 2; parts_mechanical 19", len(txt)))
    if "J8" in M.parts:
        q = M.parts["J8"]
        b = q.bodies[0][0].bb
        bad = [] if 0 <= b[1] <= J8_EDGE else ["J8's body starts %.1f mm from the top edge" % b[1]]
        lane = rect(b[0], 0, b[2], b[1]) if b[1] > 0.01 else None
        if lane:
            bad += ["%s stands between J8 and the edge" % o.ref for o in M.parts.values() if o is not q and any(gap(lane, s) < -0.01 for s, _, _ in o.bodies)]
        rows.append(gate("2c", bad, "J8 along the top edge, nothing in front of it", "%.2f mm from the edge" % b[1], "<= %.0f (my reading)" % J8_EDGE, "brief C rule 2"))
    else:
        rows.append(gate("2c", ["J8 is not placed"], "J8 along the top edge", "-", "", "brief C rule 2"))
    need = PLUG_BODY + BODY_GAP
    order = sorted(faces, key=lambda r: faces[r][0])
    bad, txt = [], []
    for a, b in zip(order, order[1:]):
        d = faces[b][0] - faces[a][0]
        txt.append("%s-%s %.1f" % (a, b, d))
        if d < need - 1e-6:
            bad.append("%s and %s are %.2f apart: two %.0f mm plugs leave %.2f" % (a, b, d, PLUG_BODY, d - PLUG_BODY))
    rows.append(gate("2d", bad, "room for two plugs side by side", ", ".join(txt), ">= %.1f (plugs %.0f, NOT CONFIRMED, + %.1f)" % (need, PLUG_BODY, BODY_GAP),
                     "B.5 case openings allowed 11 mm plug bodies; AREA_BUDGET 3; brief C rule 14", len(faces) > 1))
    if "J11" in M.parts:
        q = M.parts["J11"]
        f, u, h = row_face(q)
        lane = band(f, u, h, WUERTH_PLUG_OUT)
        bad = ["%s stands where J11's plug goes" % o.ref for o in M.parts.values() if o is not q and any(gap(lane, s) < 0 for s, _, _ in o.bodies)]
        if M.parts.get("U2") and M.parts["U2"].module and gap(lane, M.parts["U2"].module) < 0:
            bad.append("the sound board hangs over J11's plug")
        out = [f[0] + u[0] * WUERTH_PLUG_OUT, f[1] + u[1] * WUERTH_PLUG_OUT]
        rows.append(gate("2e", bad, "J11's plug has its 9 mm", "clear to (%.1f, %.1f)" % tuple(out) if not bad else "blocked", "%.0f mm in front" % WUERTH_PLUG_OUT, "parts_mechanical 19"))
    else:
        rows.append(gate("2e", ["J11 is not placed"], "J11's plug has its 9 mm", "-", "", "parts_mechanical 19"))
    case = []
    for a, b in (("J2", "J7"), ("J7", "J3"), ("J2", "J3")):
        if a in M.parts and b in M.parts:
            case.append("%s-%s %.1f" % (a, b, gap(M.parts[a].bodies[0][0], M.parts[b].bodies[0][0])))
    rows.append(Row("2f", "INFO", "order along the bottom edge; gap between metal jack cases on different nets", "%s; %s" % (" ".join(order), ", ".join(case)), "must not touch", "parts_mechanical 1"))
    return rows


AREAS = [("3a", "Q3", "D", FET_AREA), ("3b", "Q4", "D", FET_AREA), ("3c", "Q5", "D", FET_AREA), ("3d", "U11", "GND_TAB", U11_AREA)]


def owner_entries(M, ref, net):
    return [c for c in M.copper if re.sub(r"[ _-]*(drain|tab|area|copper|pad)s?$", "", c.owner, flags=re.I).strip().upper() == ref and c.net == net]


def region_at_pad(M, ref, key, net, layer, ents, clr, top=None):
    """(area joined to the pad, area after leaving out what hangs on by a neck under UV_WIDTH, the joined region) on one layer."""
    r = M.real(net, layer, ents, clr)
    if r is None:
        return 0.0, 0.0, None
    if layer == "F":
        t = ps_union([ps_shape(p["sh"]) for p in M.pad(ref, key)])
        need = 0.1
    else:
        if top is None:
            return 0.0, 0.0, None
        t, need = top, 1.0                                       # room for stitching vias between the layers
    keep = [x for x in ps_pieces(r) if ps_area(ps_and(x, t)) > need]
    if not keep:
        return 0.0, 0.0, None
    u = ps_union(keep)
    e = ps_grow(u, -(UV_WIDTH - WIDTH_TOL) / 2)
    t2 = ps_grow(ps_union([ps_shape(p["sh"]) for p in M.pad(ref, key)]), UV_WIDTH / 2 + 0.6)
    lost = [x for x in ps_pieces(e) if ps_area(ps_and(x, t2)) < 1e-7]
    neck = sum(ps_area(ps_and(ps_grow(x, UV_WIDTH / 2), u)) for x in lost)
    return ps_area(u), ps_area(u) - neck, u


def c_areas(M):
    rows = []
    src = {"Q": "decisions 4.5, brief C rule 3, gate G2", "U": "decisions 2.1, brief C rule 3, gate G3"}
    cover, onpad, info = [], [], []
    M.area_region = {}
    for id, ref, key, need in AREAS:
        net = M.N[ref]["pins"][key]
        ents = owner_entries(M, ref, net)
        what = "%s's copper on %s, each layer" % (ref, net)
        if not ents or ref not in M.parts:
            rows.append(gate(id, ["no copper_areas entry with owner %s and net %s" % (ref, net) if ref in M.parts else "%s is not placed" % ref], what, "none", ">= %.0f mm2" % need, src[ref[0]]))
            continue
        got, neck, alt = {}, {}, {}
        top = None
        for layer in "FB":
            a, k, u = region_at_pad(M, ref, key, net, layer, ents, CU_CLR, top)
            got[layer], neck[layer] = a, k
            M.area_region[(ref, layer)] = u
            if layer == "F":
                top = u
        for clr in (0.20, 0.30):
            t = None
            for layer in "FB":
                a, _, u = region_at_pad(M, ref, key, net, layer, ents, clr, t)
                alt[(clr, layer)] = a
                if layer == "F":
                    t = u
        gated = "F" if ref == "U11" else "FB"      # settled answer 7: U11's gate is the top layer, the bottom is reported
        bad = ["%s.Cu: %.1f mm2, %.1f short" % (l, got[l], need - got[l]) for l in gated if got[l] < need]
        rows.append(gate(id, bad, what, "top %.1f, bottom %.1f mm2%s" % (got["F"], got["B"], " (bottom reported, not gated)" if ref == "U11" else ""),
                         ">= %.0f mm2 on %s" % (need, "the top layer" if ref == "U11" else "each layer"),
                         src[ref[0]] + "; settled answer 7" * (ref == "U11") + "; pads of other nets taken off with %.2f" % CU_CLR))
        if ref == "U11" and got["B"] < need:
            info.append("U11 bottom layer %.1f mm2, below %.0f: reported only (settled answer 7)" % (got["B"], need))
        info.append("%s: with 0.20 clearance %.1f / %.1f, with 0.30 %.1f / %.1f; room for %d stitching vias of 0.3 mm before the limit" % (
            ref, alt[(0.20, "F")], alt[(0.20, "B")], alt[(0.30, "F")], alt[(0.30, "B")], max(0, int((min(got.values()) - need) / 0.0707))))
        if ref != "U11" and min(neck.values()) < need <= min(got.values()):
            info.append("LOOK %s: %.1f / %.1f mm2 without the parts that hang on by a neck under %.1f mm" % (ref, neck["F"], neck["B"], UV_WIDTH))
        # foreign pads under it
        for q in M.parts.values():
            for p in q.pads:
                if p["net"] == net and p["kind"] != "npth":
                    continue
                for c in ents:
                    if far(c.sh, p["sh"], 0):
                        continue
                    ov = ps_area(ps_and(c.ps, ps_shape(p["sh"])))
                    if ov < 0.005:
                        continue
                    if p["kind"] in ("th", "npth"):
                        s = "%s's area covers %s (%s)" % (ref, padname(p), p["net"] or "no net")
                        (cover if ref != "U11" else info).append(s if ref != "U11" else "LOOK " + s)
                    elif q.ref != ref:
                        info.append("LOOK %s's area runs over SMD pad %s (%s): taken off" % (ref, padname(p), p["net"] or "no net"))
        # its own pads
        d = ps_union([ps_shape(p["sh"]) for p in M.pad(ref, key)])
        dr = M.drawn(net, "F", ents)
        share = ps_area(ps_and(d, dr)) / ps_area(d) if dr is not None else 0.0
        info.append("%s: %.0f %% of its %s pad lies on the area" % (ref, share * 100, "tab" if ref == "U11" else "drain"))
        if share < 0.6:
            onpad.append("%s: only %.0f %% of its %s pad lies on its copper" % (ref, share * 100, "tab" if ref == "U11" else "drain"))
        if ref != "U11" and dr is not None:
            for p in M.pad(ref, "S"):
                s = ps_area(ps_and(ps_shape(p["sh"]), dr)) / ps_area(ps_shape(p["sh"]))
                if s > 0.5:
                    onpad.append("%s: the drain copper covers its source pad %s: turned round?" % (ref, p["num"]))
    rows.append(gate("3e", cover, "no through-hole pad or hole of another net inside Q3's, Q4's, Q5's areas", "%d found" % len(cover), "0", "brief C rule 3"))
    rows.append(gate("3f", onpad, "each area lies under its own part's drain (tab) pad, not its source", "%d wrong" % len(onpad), ">= 60 % of the pad (my reading)", "decisions 4.5, gate G2"))
    # sizes the placement lists for itself
    bad, n = [], 0
    for c in M.copper:
        for key, layer, v in c.listed:
            n += 1
            if re.search("gross|raw|drawn|polygon|outline", key.lower()):
                mine, name = c.gross, "drawn polygon"
            else:
                ls = [layer] if layer else sorted(c.layers)
                ref = re.split(r"[ _-]", c.owner)[0]
                mates = [e for e in M.copper if e.owner == c.owner and e.net == c.net]
                vals = []
                for l in ls:
                    for es in ([c], mates):
                        r = M.real(c.net, l, es, CU_CLR_MIN)
                        vals.append(ps_area(r) if r is not None else 0.0)
                mine, name = max(vals or [0.0]), "real copper"
            if v > mine + max(1.0, 0.005 * mine):
                bad.append("%s %s: %s says %.1f, %s is %.1f mm2" % (c.name, c.owner, key, v, name, mine))
    rows.append(gate("3g", bad, "no area is listed larger than it is", "%d listed sizes compared" % n, "+1 mm2", "brief D"))
    if not n:
        rows[-1].status, rows[-1].details = "LOOK", ["no sizes are listed (brief C asks for them); mine are used anyway"]
    rows.append(gate("3h", M.bad_copper, "copper entries are sound: net, layers, outline", "%d entries, %d faults" % (len(M.copper), len(M.bad_copper)), "0 faults", "brief C", len(M.copper)))
    bad, least = [], None
    for i, a in enumerate(M.copper):
        for b in M.copper[i + 1:]:
            if a.net == b.net or not (a.layers & b.layers) or far(a.sh, b.sh, 1.0):
                continue
            ov = ps_area(ps_and(a.ps, b.ps))
            g = -ov if ov > 1e-4 else gap(a.sh, b.sh)
            if least is None or g < least[0]:
                least = (g, a, b)
            if ov > 1e-4:
                bad.append("%s %s and %s %s overlap by %.1f mm2 on %s" % (a.owner, a.net, b.owner, b.net, ov, "/".join(sorted(a.layers & b.layers))))
            elif g < CU_CLR_MIN - 0.005:
                bad.append("%s %s and %s %s are %.2f mm apart" % (a.owner, a.net, b.owner, b.net, g))
    rows.append(gate("3i", bad, "copper of different nets does not meet (also G6: no GND in the UV loop)",
                     "nearest over 1 mm" if least is None else "nearest %.2f (%s, %s)" % (max(0, least[0]), least[1].net, least[2].net), ">= %.2f mm" % CU_CLR_MIN, "settled answer 8, gate G6", len(M.copper)))
    look = [s[5:] for s in info if s.startswith("LOOK")]
    rows.append(Row("3j", "LOOK" if look else "INFO", "how the areas react to clearance and vias", "%d remarks" % len(info), "", "settled answer 8: 0.25 gated; 0.20 and 0.30 shown for information", look + [s for s in info if not s.startswith("LOOK")]))
    return rows


def c_uv_path(M):
    rows = []
    for id, net, (ra, ka), (rb, kb) in UV_LEGS:
        a, b = M.main_pad(ra, ka), M.main_pad(rb, kb)
        what = "%s: %s to %s, room for the fill" % (net, ra, rb)
        src = "decisions 4.3, brief C rule 4, gate G1"
        lim = ">= %.1f mm, both layers" % UV_WIDTH
        if not a or not b:
            rows.append(gate(id, ["%s or %s is not placed" % (ra, rb)], what, "-", lim, src))
            continue
        w, bad = {}, []
        for layer in "FB":
            r = M.real(net, layer)
            w[layer] = width_between(r, a, b, reach_of(a, layer), reach_of(b, layer)) if r is not None else 0.0
            if w[layer] < UV_WIDTH - WIDTH_TOL:
                if r is None:
                    bad.append("%s.Cu: no %s copper is drawn in copper_areas" % (layer, net))
                elif w[layer] == 0:
                    bad.append("%s.Cu: the drawn %s copper does not join %s %s to %s %s" % (layer, net, ra, ka, rb, kb))
                else:
                    bad.append("%s.Cu: only %.2f mm wide at its narrowest" % (layer, w[layer]))
                others = ps_union([c.ps for c in M.copper if c.net != net and layer in c.layers] or [PSET()])
                free = ps_minus(ps_minus(M.board_ps(), M.obstacles(net, layer, CU_CLR)), ps_grow(others, CU_CLR))
                bad[-1] += " (with every free spot used, %.1f mm would fit)" % width_between(free, a, b, reach_of(a, layer), reach_of(b, layer))
        rows.append(gate(id, bad, what, "top %.2f, bottom %.2f" % (w["F"], w["B"]), lim, src))
        rows[-1].wide = min(w.values())
    ok = [r for r in rows if r.status == "PASS"]
    rows.append(Row("4g", "INFO", "legs with 6 mm on both layers", "%d of %d" % (sum(1 for r in ok if r.wide >= 6 - WIDTH_TOL), len(UV_LEGS)), "6 where possible", "decisions 4.3"))
    return rows


def c_jack_heat(M):
    bad, txt = [], []
    n = 0
    for j in ("J2", "J7"):
        best = None
        for q in ("Q3", "Q4", "Q5"):
            if j in M.parts and q in M.parts:
                fet = [s for s, _, _ in M.parts[q].bodies] + [p["sh"] for p in M.parts[q].pads]
                for p in M.parts[j].pads:
                    if p["kind"] == "th":
                        g = best_gap([p["sh"]], fet)
                        n += 1
                        if best is None or g < best[0]:
                            best = (g, q, padname(p))
        if best:
            txt.append("%s-%s %.1f" % (j, best[1], best[0]))
            if best[0] < JACK_FET:
                bad.append("%s is %.1f mm from %s" % (best[2], best[0], best[1]))
        else:
            bad.append("%s or the FETs are not placed" % j)
    rows = [gate("5a", bad, "J2's and J7's pads to the nearest of Q3, Q4, Q5 (edge to edge)", ", ".join(txt), ">= %.0f mm" % JACK_FET, "decisions 4.5, brief C rule 5", n)]
    ins = []
    for ref in ("Q3", "Q4", "Q5"):
        for c in owner_entries(M, ref, M.N[ref]["pins"]["D"]):
            ins += ["%s lies in %s's area" % (padname(p), ref) for j in ("J2", "J7") if j in M.parts for p in M.parts[j].pads
                    if p["kind"] == "th" and not far(c.sh, p["sh"], 0) and ps_area(ps_and(c.ps, ps_shape(p["sh"]))) > 0.01]
    rows.append(Row("5b", "LOOK" if ins else "INFO", "jack pads inside the FET areas", "%d" % len(ins), "'outside the 645 mm2 areas'", "decisions 4.5", ins))
    return rows


def loop_numbers(M, cap):
    need = [("Q5", "D"), ("D4", "A"), ("D4", "K"), (cap, "1"), (cap, "2"), ("Q5", "S")]
    pts = []
    for r, k in need:
        v = M.pad(r, k)
        if not v:
            return None
        pts.append((sum(p["sh"].mid[0] for p in v) / len(v), sum(p["sh"].mid[1] for p in v) / len(v)))
    seg = [dist(pts[i], pts[(i + 1) % 6]) for i in range(6)]
    a = ps_of(pts)
    a.Simplify()
    area = ps_area(a)
    P, wire = sum(seg), 0.65
    nh = 0.2 * P * max(0.0, math.log(max(16 * area / (P * wire), 1.0001)) - 2) if area > 0 else 0.0
    gaps = [best_gap([p["sh"] for p in M.pad(*need[i])], [p["sh"] for p in M.pad(*need[i + 1])]) for i in (0, 2, 4)]
    return {"P": P, "A": area, "nh": nh, "seg": seg, "gaps": gaps}


def c_switching_loop(M):
    L = loop_numbers(M, "C18")
    if not L:
        return [gate("6b", ["Q5, D4 or C18 is not placed"], "C18 is the capacitor of the fast loop", "-", "", "decisions 4.1, 4.7")]
    s = L["seg"]
    rows = [Row("6a", "LOOK" if L["nh"] > SIM_LOOP_NH else "INFO", "switching loop Q5 drain > D4 > C18 > Q5 source, through the parts",
                "%.1f mm round, %.0f mm2, about %.0f nH" % (L["P"], L["A"], L["nh"]), "simulation assumed %.0f nH" % SIM_LOOP_NH, "decisions 4.7",
                ["drain to D4 %.1f, through D4 %.1f, D4 to C18 %.1f, through C18 %.1f, C18 to source %.1f, through Q5 %.1f (pad centres)" % tuple(s),
                 "copper gaps between the pads: %.1f + %.1f + %.1f mm" % tuple(L["gaps"]),
                 "estimate: L = 0.2 nH/mm x P x (ln(16 A / (P a)) - 2), the round-loop formula with the loop's own length P and area A, a = 0.65 mm (D4's lead). "
                 "Copper right under the loop lowers it, the parts' own inductance (not stated) adds to it."])]
    others = {}
    for c in ("C15", "C16", "C17"):
        o = loop_numbers(M, c)
        if o:
            others[c] = o["P"]
    bad = ["the loop through %s (%.1f mm) is shorter than through C18 (%.1f mm)" % (c, v, L["P"]) for c, v in others.items() if v <= L["P"]]
    rows.append(gate("6b", bad, "C18 closes the shortest loop, not a bulk capacitor", "C18 %.1f mm; %s" % (L["P"], ", ".join("%s %.1f" % t for t in others.items())), "C18 shortest", "decisions 4.1 'in the tight loop'", len(others)))
    if others:
        n = min(others, key=others.get)
        g = min(best_gap([p["sh"] for p in M.pad(n, "1")], [p["sh"] for p in M.pad("D4", "K")]), best_gap([p["sh"] for p in M.pad(n, "2")], [p["sh"] for p in M.pad("Q5", "S")]))
        rows.append(Row("6c", "INFO", "nearest bulk capacitor to D4 or Q5", "%s, %.1f mm" % (n, g), "'at least one near'", "brief C rule 6"))
    return rows


def pad_gap(M, a, b):
    """(copper to copper, centre to centre) between two pins."""
    A, B = M.pad(*a), M.pad(*b)
    if not A or not B:
        return None
    return min((gap(p["sh"], q["sh"]), dist(p["sh"].mid, q["sh"].mid)) for p in A for q in B)


def c_gate_drive(M):
    rows, bad, n = [], [], 0
    chips = [r for r in ("U2", "U3", "U4", "U5", "U6", "U7", "U8", "U9", "U10", "U11") if r in M.parts]

    def to(a, b):
        return best_gap([s for s, _, _ in M.parts[a].bodies], [s for s, _, _ in M.parts[b].bodies])
    if all(r in M.parts for r in ("U7", "Q5", "Q8")):
        n += 1
        if to("U7", "Q5") >= to("U7", "Q8"):
            bad.append("U7 is nearer Q8 (%.1f) than Q5 (%.1f)" % (to("U7", "Q8"), to("U7", "Q5")))
    else:
        bad.append("U7, Q5 or Q8 is not placed")
    for r in ("NT1", "NT2", "C24", "C25"):
        if r not in M.parts or "U7" not in chips:
            bad.append("%s is not placed" % r)
            continue
        n += 1
        near = min(chips, key=lambda u: to(r, u))
        if near != "U7":
            bad.append("%s stands at %s (%.1f mm), not at U7 (%.1f mm)" % (r, near, to(r, near), to(r, "U7")))
    rows.append(gate("7a", bad, "U7 at Q5; NT1, NT2, C24, C25 at U7 (nearest chip)", "%d compared" % n, "no number in the rules: nearest counts", "brief C rule 7", n))
    bad, n = [], 0
    gates = ["Q%d" % i for i in range(1, 9) if "Q%d" % i in M.parts]
    for r, key, fet in (("R9", "2", "Q5"), ("R14", "2", "Q8"), ("R15", "1", "Q8")):
        if r not in M.parts or fet not in gates:
            bad.append("%s or %s is not placed" % (r, fet))
            continue
        n += 1
        near = min(gates, key=lambda g: pad_gap(M, (r, key), (g, "G"))[0])
        if near != fet:
            bad.append("%s is nearer %s's gate than %s's" % (r, near, fet))
    if "R14" in M.parts and "Q8" in M.parts and "U7" in M.parts:
        a, b = pad_gap(M, ("R14", "2"), ("Q8", "G"))[0], pad_gap(M, ("R14", "1"), ("U7", "OUTB"))[0]
        if a >= b:
            bad.append("R14 stands at U7 (%.1f mm), not at Q8's gate (%.1f mm)" % (b, a))
    rows.append(gate("7b", bad, "R9 at Q5's gate, R14 and R15 at Q8's", "%d compared" % n, "nearest counts", "brief C rule 7", n))
    d = []
    for name, a, b in (("R9 to Q5 gate", ("R9", "2"), ("Q5", "G")), ("R9 to U7 OUTA", ("R9", "1"), ("U7", "OUTA")), ("R10 to Q5 gate", ("R10", "1"), ("Q5", "G")),
                       ("R14 to Q8 gate", ("R14", "2"), ("Q8", "G")), ("R15 to Q8 gate", ("R15", "1"), ("Q8", "G")),
                       ("NT1 GND side to U7 GND", ("NT1", "2"), ("U7", "GND")), ("NT2 GND side to U7 GND", ("NT2", "2"), ("U7", "GND")),
                       ("NT1 PGND_UV side to Q5 source", ("NT1", "1"), ("Q5", "S"))):
        g = pad_gap(M, a, b)
        if g:
            d.append((g[0], "%s: %.1f mm" % (name, g[0])))
    far_ = [t for g, t in d if g > BYPASS]
    rows.append(Row("7c", "LOOK" if far_ else "INFO", "gate drive and star point, pad to pad", "%d over 5 mm" % len(far_), "'at': no number", "brief C rule 7",
                    ["over 5 mm: " + t for t in far_] + [t for g, t in d if g <= BYPASS]))
    g = pad_gap(M, ("U7", "OUTB"), ("R14", "1"))
    if g:
        A, B = M.pad("U7", "OUTB")[0]["pos"], M.pad("R14", "1")[0]["pos"]
        man = abs(A[0] - B[0]) + abs(A[1] - B[1])
        lim = M.budget or FR_DRV_MAX
        rows.append(gate("7d", ["even a straight wire is longer: %.0f mm" % g[1]] if g[1] > lim else [], "wire FR_DRV_OUT, U7 to R14 (straight line, the shortest it can be)",
                         "straight %.0f, square %.0f mm" % (g[1], man), "<= %.0f mm" % lim, "--fr-drv-budget" if M.budget else "settled answer 6, brief C rule 7"))
        if g[1] <= lim < man:
            rows[-1].details.append("a square run of %.0f mm would be over; the straight line is within" % man)
    # 7e: PGND_FR must leave from Q8's own source pins (settled answer 6)
    if "Q8" in M.parts and "NT2" in M.parts:
        cu = [c for c in M.copper if c.net == "PGND_FR"]
        if not cu:
            rows.append(Row("7e", "LOOK", "PGND_FR copper from Q8's source pins to NT2", "none drawn", "link starts at Q8's own source pins", "settled answer 6",
                            ["no copper_areas entry on PGND_FR: where the link leaves cannot be seen. Draw it, or the router must start it at Q8's source pads."]))
        else:
            bad = []
            d = M.drawn("PGND_FR", "F")
            if d is None:
                bad.append("PGND_FR copper is not on the top layer")
            else:
                for p_ in M.pad("Q8", "S"):
                    sh = ps_shape(p_["sh"])
                    if ps_area(ps_and(sh, d)) < 0.5 * ps_area(sh):
                        bad.append("Q8 source pad %s is not on the PGND_FR copper" % p_["num"])
                if not any(ps_area(ps_and(ps_shape(p_["sh"]), d)) > 0.3 * ps_area(ps_shape(p_["sh"])) for p_ in M.pad("NT2", "1")):
                    bad.append("the PGND_FR copper does not reach NT2 pad 1")
                pieces = [x for x in ps_pieces(d)
                          if any(ps_area(ps_and(x, ps_shape(p_["sh"]))) > 1e-6 for p_ in M.pad("Q8", "S"))]
                if pieces and not any(ps_area(ps_and(x, ps_shape(p_["sh"]))) > 1e-6 for x in pieces for p_ in M.pad("NT2", "1")):
                    bad.append("Q8's source copper and NT2 are not one piece of copper")
            rows.append(gate("7e", bad, "PGND_FR copper: Q8's source pads and NT2 pad 1 lie on one drawn piece (where else it leaves from is not seen)", "%d outlines" % len(cu), "source pads on it", "settled answer 6, brief C rule 7"))
    return rows


def c_bypass(M):
    rows, bad, look, txt, n = [], [], [], [], 0
    for c, k, u, pin, k2, pin2, src in BYPASS_CAPS:
        a, b = pad_gap(M, (c, k), (u, pin)), pad_gap(M, (c, k2), (u, pin2))
        if not a:
            bad.append("%s or %s is not placed" % (c, u))
            continue
        n += 1
        line = "%s to %s.%s: %.1f mm (centres %.1f); other side to %s %.1f" % (c, u, pin, a[0], a[1], pin2, b[0])
        if a[0] > BYPASS:
            said = [l.strip() for l in M.notes.splitlines() if re.search(r"\b%s\b" % c, l) and any(min(abs(float(v) - a[0]), abs(float(v) - a[1])) <= 0.5 for v in re.findall(r"\d+(?:\.\d+)?", l))]
            if said:
                look.append("%s. The notes say so: %s" % (line, said[0][:110]))
            else:
                bad.append("%s. Over 5 and PLACEMENT_NOTES.md does not say so [decisions %s]" % (line, src))
        else:
            txt.append(line)
    # 8d: C8 stands at the sound board's Vin pin and not in the SETUP zone (settled answer 4): nearest supply pin of any chip must be U2's Vin
    r8d = None
    if M.parts.get("C8") and M.parts.get("U2"):
        near = []
        for c, k, u, pin, k2, pin2, src_ in BYPASS_CAPS + [("C8", "1", "U3", "VOUT", "2", "GND", ""), ("C8", "1", "U11", "OUT", "2", "GND", "")]:
            if u in M.parts and (u, pin) != ("U2", "VIN"):
                g = pad_gap(M, ("C8", "1"), (u, pin))
                if g:
                    near.append((g[0], "%s.%s" % (u, pin)))
        mine = pad_gap(M, ("C8", "1"), ("U2", "VIN"))
        other = min(near) if near else (9e9, "-")
        bad8 = [] if mine and mine[0] < other[0] else ["C8 is %.1f mm from U2's Vin pad but %.1f mm from %s" % (mine[0] if mine else -1, other[0], other[1])]
        r8d = gate("8d", bad8, "C8 stands at the sound board's Vin pin, nearer it than to any other chip's supply pin",
                         "%.1f mm from Vin; next nearest %s %.1f mm" % (mine[0] if mine else -1, other[1], other[0]), "nearest (a reading: no number)", "settled answer 4, decisions 3.1", 1)
    rows.append(gate("8a", bad, "bypass capacitors at their chips' supply pins", "%d of %d within 5 mm" % (len(txt), len(BYPASS_CAPS)),
                     "<= %.0f mm, or stated in PLACEMENT_NOTES.md" % BYPASS, "brief C rule 8", n))
    if rows[0].status == "PASS":
        rows[0].verbose = txt
    if look:
        rows.append(Row("8b", "LOOK", "bypass capacitors over 5 mm that the notes admit", "%d" % len(look), "", "brief C rule 8", look))
    d = []
    for c, k, u, pin in OTHER_CAPS:
        g = pad_gap(M, (c, k), (u, pin))
        if g:
            d.append("%s to %s.%s %.1f" % (c, u, pin, g[0]))
    rows.append(Row("8c", "INFO", "other capacitors and the pin they belong to, pad to pad", "%d" % len(d), "", "decisions 2.1, 4.1, 5.1", ["; ".join(d)]))
    if r8d:
        rows.append(r8d)
    return rows


def c_guards(M):
    bad, n, info = [], 0, []
    for u, (jack, name, refs) in GUARDS.items():
        for r in refs:
            if r not in M.parts or any(k not in M.parts for k in GUARDS):
                bad.append("%s or a controller is not placed" % r)
                continue
            n += 1
            d = {k: dist(M.parts[r].centre, M.parts[k].centre) for k in GUARDS}
            o = min(d, key=d.get)
            if o != u:
                bad.append("%s (%s guard) is nearer %s (%.0f mm) than its own %s (%.0f mm)" % (r, name, o, d[o], u, d[u]))
        have = [r for r in refs if r in M.parts]
        if u in M.parts and have:
            w = max(have, key=lambda r: dist(M.parts[r].centre, M.parts[u].centre))
            t = "%s: farthest part %s, %.0f mm from %s" % (name, w, dist(M.parts[w].centre, M.parts[u].centre), u)
            if jack in M.parts:
                j = {k: dist(M.parts[u].centre, M.parts[k].centre) for k in ("J1", "J2", "J3") if k in M.parts}
                t += "; %s to %s %.0f mm%s" % (u, jack, j[jack], "" if min(j, key=j.get) == jack else " (nearer to %s)" % min(j, key=j.get))
            info.append(t)
    return [gate("9a", bad, "each guard's TVS, FETs and small parts stand with their own controller", "%d parts" % n, "no number in the rule: nearest controller", "brief C rule 9", n),
            Row("9b", "INFO", "how far each guard spreads, and from its jack", "%d guards" % len(info), "", "brief C rule 9", info)]


def c_sound(M):
    q = M.parts.get("U2")
    if not q or M.yoff is None:
        return [gate("10" + c, ["U2 is not placed, or Y_OFF is missing"], "sound board", "-", "", "brief C rule 10") for c in "abcde"]
    rows = []
    c = q.module.mid
    x1 = MEGA_W / 2 - LEFT
    bad = [] if -LEFT <= c[0] <= x1 and M.yoff - MEGA_H <= c[1] <= M.yoff else ["its middle is at (%.1f, %.1f)" % c]
    rows.append(gate("10a", bad, "sound board's middle over the Mega's left half", "(%.1f, %.1f)" % c, "x <= %.1f, y %.1f to %.1f" % (x1, M.yoff - MEGA_H, M.yoff), "brief C rule 10"))
    m = q.module.mid
    vin, last = M.pad("U2", "VIN")[0]["pos"], M.pad("U2", "GND_3")[0]["pos"]
    L = dist(vin, last)
    u = ((vin[0] - last[0]) / L, (vin[1] - last[1]) / L)            # towards the USB end
    t = (-u[1], u[0])
    want = [(m[0] + a * u[0] * MODULE_HOLES[0] / 2 + b * t[0] * MODULE_HOLES[1] / 2, m[1] + a * u[1] * MODULE_HOLES[0] / 2 + b * t[1] * MODULE_HOLES[1] / 2) for a in (-1, 1) for b in (-1, 1)]
    bad, used, worst = [], set(), 0
    for h in ("H5", "H6", "H7", "H8"):
        if h not in M.parts:
            bad.append("%s is not placed" % h)
            continue
        i = min(range(4), key=lambda k: dist(want[k], (M.parts[h].x, M.parts[h].y)))
        d = dist(want[i], (M.parts[h].x, M.parts[h].y))
        worst = max(worst, d)
        if d > 0.1 or i in used:
            bad.append("%s is %.2f mm from the sound board's hole%s" % (h, d, " (taken twice)" if i in used else ""))
        used.add(i)
    rows.append(gate("10b", bad, "H5-H8 under the sound board's four holes", "worst %.3f mm" % worst, "0.10 (my reading; its holes are 2.5 for M2.5)", "parts_mechanical 23, FACTS 4"))
    low = UNDER_MAX
    zone = Sh([(BATTERY_ZONE[0], BATTERY_ZONE[1]), (BATTERY_ZONE[2], BATTERY_ZONE[1]), (BATTERY_ZONE[2], BATTERY_ZONE[3]), (BATTERY_ZONE[0], BATTERY_ZONE[3])]).moved(q.xf)
    b1, b2, under, strict = [], [], [], []
    for o in M.parts.values():
        if o is q or o.clear:
            continue
        hit = [s for s, _, _ in o.bodies if gap(s, q.module) < 0]
        if not hit:
            continue
        under.append(o)
        if o.height is None:
            b1.append("%s: height not known" % o.ref)
        elif o.height > low + 1e-6:
            b1.append("%s is %.1f high" % (o.ref, o.height))
        if any(gap(s, zone) < 0 for s in hit):
            b2.append("%s (%s high) stands under the battery connector end" % (o.ref, "%.1f" % o.height if o.height is not None else "unknown height"))
    top = max([o.height or 0 for o in under] or [0])
    rows.append(gate("10c", b1, "parts under the sound board", "%d parts, tallest %.1f" % (len(under), top), "<= %.1f" % low, "settled answer 5 (parts_mechanical 23: %.2f - 3 = %.2f; AREA_BUDGET 4: 7)" % (MODULE_UNDER, MODULE_UNDER - MODULE_SPARE)))
    rows.append(gate("10d", b2, "no part at all under its battery connector end", "%d parts" % len(b2), "none", "settled answer 5; zone from parts_mechanical 23"))
    if strict:
        rows.append(Row("10g", "LOOK", "under the battery connector with the full 3 mm to spare only 2.0 is left", ", ".join(strict), "2.04", "brief C rule 10 against parts_mechanical 23"))
    r = max(q.usb_reach, key=lambda p: p[0] * u[0] + p[1] * u[1])
    back = [p for p in q.usb_reach if abs((p[0] - r[0]) * u[0] + (p[1] - r[1]) * u[1]) < 0.01]
    f = (sum(p[0] for p in back) / len(back), sum(p[1] for p in back) / len(back))
    ds = []
    for k, lo, hi in ((0, 0.0, M.W), (1, 0.0, M.H)):
        if abs(u[k]) > 1e-6:
            ds.append(((hi if u[k] > 0 else lo) - f[k]) / u[k])
    d = min(ds)
    lane = band(f, u, USB_PLUG_W / 2, max(d, 0.01))
    bad = ["%s stands in front of the socket" % o.ref for o in M.parts.values() if o is not q and not o.clear and (o.height or 0) > USB_PLUG_Z and any(gap(s, lane) < 0 for s, _, _ in o.bodies)]
    rows.append(gate("10e", bad, "sound board's micro-USB can be reached: nothing over %.0f high between its socket and the board edge" % USB_PLUG_Z, "lane %.2f mm long, %d parts in it" % (max(d, 0), len(bad)),
                     "nothing in the lane", "brief C rule 10 ('stays reachable')", 1))
    rows.append(Row("10i", "INFO" if d <= USB_EDGE else "LOOK", "how far the sound board's USB face stands inside the board edge it faces", "%.2f mm" % d, "no number in the rules; 3 mm was my first reading, B.5 had 0 to 1",
                    "brief C rule 10, brief D ('no number: information')", ["a micro-USB plug is pushed in along this line: parts above %.0f mm are not allowed in it (10e)" % USB_PLUG_Z]))
    v = []
    for j in ("J10", "J11"):
        if j in M.parts:
            v.append("%s %.1f mm beside it" % (j, best_gap([s for s, _, _ in M.parts[j].bodies], [q.module])))
    end = band((m[0] - u[0] * 25.4, m[1] - u[1] * 25.4), (-u[0], -u[1]), 11.43, 10.0)
    tall = ["%s (%.1f high, %.1f away)" % (o.ref, o.height, gap(s, q.module)) for o in M.parts.values() if o is not q and not o.clear and (o.height or 0) > MODULE_UNDER + 1.6
            for s in [o.bodies[0][0]] if gap(s, end) < 0]
    v.append("higher than its terminals within 10 mm of that end: " + (", ".join(tall) or "nothing"))
    rows.append(Row("10f", "INFO", "J10 and J11, and room at its speaker terminals", "%d remarks" % len(v), "no number", "brief C rule 10", v))
    quiet = [("sound board", [q.module])]
    for r_ in ("J10", "J11", "U6", "D9", "D10", "D11", "D12", "D13", "D14", "D15", "R27", "R28", "R29", "R30"):
        if r_ in M.parts:
            quiet.append((r_, [s for s, _, _ in M.parts[r_].bodies]))
    out = []
    for net in ("UV_SW", "FR_SW"):
        cu = [p["sh"] for p in M.pads() if p["net"] == net] + [c_.sh for c_ in M.copper if c_.net == net]
        if cu and quiet:
            best = min((best_gap(cu, s), nm) for nm, s in quiet)
            out.append("%s: %.1f mm from the sound board, nearest audio part %s at %.1f mm" % (net, best_gap(cu, [q.module]), best[1], best[0]))
    rows.append(Row("10h", "INFO", "switched copper to the audio parts (gate G8)", "; ".join(out) or "-", "as far as it goes", "brief C rule 10, gate G8"))
    return rows


def icsp_zones(M):
    """[(name, plastic, with margin)] in board frame."""
    _, _, r1 = mega_template()
    out = []
    for name, r in (("ICSP by the ATmega2560", r1), ("ICSP1 by the 16U2", ICSP1_RECT)):
        p = rect(r[0] - LEFT, M.yoff - r[3], r[2] - LEFT, M.yoff - r[1])
        b = p.bb
        out.append((name, p, rect(b[0] - ICSP_MARGIN, b[1] - ICSP_MARGIN, b[2] + ICSP_MARGIN, b[3] + ICSP_MARGIN)))
    return out


def c_under(M):
    if M.yoff is None:
        return [gate("11" + c, ["Y_OFF is missing"], "leads over the Mega", "-", "", "brief C rule 11") for c in "abcd"]
    rows, kos, bad, look = [], [], [], []
    for i, k in enumerate(M.P.get("keepouts") or []):
        if not isinstance(k, dict) or "ICSP" not in json.dumps(k).upper():
            continue
        r = k.get("rect")
        sh = rect(*r) if isinstance(r, (list, tuple)) and len(r) == 4 and all(num(v) for v in r) else None
        if sh is None:
            p = points_of(k.get("polygon") or k.get("points") or k.get("outline"))
            sh = Sh(p) if p else None
        if sh is None and all(num(k.get(v)) for v in ("x0", "y0", "x1", "y1")):
            sh = rect(k["x0"], k["y0"], k["x1"], k["y1"])
        if sh is None:
            bad.append("keepouts[%d] speaks of the ICSP but has no rect or polygon" % i)
            continue
        if not re.search(r"to.?check|not confirmed", json.dumps(k), re.I):
            bad.append("keepouts[%d] is not marked to-check" % i)
        kos.append(sh)
    zones = icsp_zones(M)
    marg = []
    for name, plastic, _ in zones:
        pb = plastic.bb
        best = None
        for s in kos:
            b = s.bb
            g = min(pb[0] - b[0], pb[1] - b[1], b[2] - pb[2], b[3] - pb[3])
            best = g if best is None else max(best, g)
        if best is None or best < -0.02:
            bad.append("no ICSP keep-out covers the %s (x %.1f to %.1f, y %.1f to %.1f)" % (name, pb[0], pb[2], pb[1], pb[3]))
        else:
            marg.append("%.2f" % best)
            if best < ICSP_MARGIN - 0.11:
                look.append("%s: margin %.2f, AREA_BUDGET 5 took 1.5" % (name, best))
    rows.append(gate("11a", bad, "both ICSP headers have a keep-out, marked to-check", "%d keep-outs, margins %s" % (len(kos), ", ".join(marg) or "-"), "covers the plastic",
                     "STEP2_BRIEF 6, brief C; ICSP1's place only in AREA_BUDGET 5"))
    if look:
        rows.append(Row("11e", "LOOK", "ICSP keep-out margins", "%d tight" % len(look), "1.5", "AREA_BUDGET 5", look))
    th = [p for p in M.pads() if p["kind"] == "th" and p["ref"] not in HEADERS]
    bad = []
    for p in th:
        lead = p["hole"].grown(-0.1)                             # pinmap drill rule: the hole is at least 0.2 over the lead
        bad += ["%s's lead is over the %s" % (padname(p), name) for name, _, z in zones if gap(lead, z) <= 0]
    near = min([(gap(p["hole"].grown(-0.1), z), padname(p)) for p in th for _, _, z in zones] or [(0, "-")])
    rows.append(gate("11b", bad, "no through-hole lead over an ICSP header (1.5 margin)", "nearest %s, %.2f outside" % (near[1], near[0]) if not bad else "%d leads" % len(bad), "none",
                     "AREA_BUDGET 5, brief C rule 11; decisions 10 would allow one clipped to 1.5", len(th)))
    bad, n = [], 0
    plast = [(h, s) for h in HEADERS if h in M.parts for s in M.parts[h].under]
    for p in th:
        for h, s in plast:
            n += 1
            if not far(p["sh"], s, 0) and gap(p["sh"], s) < 0:
                bad.append("%s's pad is under %s's plastic" % (padname(p), h))
    rows.append(gate("11c", bad, "no lead or solder joint under the Mega headers' plastic", "%d found" % len(bad), "0", "brief C rule 11, parts_mechanical 22", n))
    mega = rect(-LEFT, M.yoff - MEGA_H, MEGA_W - LEFT, M.yoff)
    over = {}
    for p in th:
        if inside(p["pos"], mega.core):
            over.setdefault(p["ref"], 0)
            over[p["ref"]] += 1
    clip = M.P.get("clip_leads")
    clip = [c.get("ref") if isinstance(c, dict) else c for c in clip] if isinstance(clip, list) else []
    must = [r for r in over if M.parts[r].below == "cut" or (num(M.parts[r].below) and M.parts[r].below - 1.6 > CLIP + 1e-9)]
    bad = ["%s stands over the Mega with a lead over %.0f mm below the board, not in clip_leads" % (r, CLIP) for r in sorted(must) if r not in clip]
    bad += ["%s: lead length not known" % r for r in over if M.parts[r].fam not in FAMILY]
    rows.append(gate("11d", bad, "clip_leads names every long lead over the Mega", "%d parts over it, %d must be clipped, %d listed" % (len(over), len(must), len(clip)), "all",
                     "brief C, AREA_BUDGET 5 (2.0), parts_mechanical lead lengths"))
    odd = [str(r) for r in clip if r not in over]
    if odd:
        rows.append(Row("11f", "LOOK", "clip_leads names parts with no lead over the Mega", ", ".join(odd[:12]), "", "brief C"))
    return rows


def c_sides(M):
    bad, b2, n, m, look = [], [], 0, 0, []
    for q in M.parts.values():
        if q.clear:
            continue
        if q.smd:
            n += 1
            if q.side != "top":
                bad.append("%s (SMD) is on side %r" % (q.ref, q.side))
        elif q.ref in HEADERS:
            if q.side == "bottom":
                look.append(q.ref)
        else:
            m += 1
            if q.side != "top":
                b2.append("%s is on side %r" % (q.ref, q.side))
    rows = [gate("12a", bad, "every SMD part on the top side", "%d parts" % n, "top", "brief C rule 12, STEP2_BRIEF 2", n),
            gate("12b", b2, "every through-hole body on the top side", "%d parts" % m, "top", "brief C rule 12", m)]
    if look:
        rows.append(Row("12c", "LOOK", "Mega headers written as side 'bottom'", ", ".join(look), "", "pinmap.json",
                        ["their footprints are drawn from above: the board script must place them on the top side and never flip them, or they come out mirrored"]))
    return rows


def c_reach(M):
    rows, bad, n = [], [], 0
    mod = M.parts["U2"].module if "U2" in M.parts else None
    for r in ("SW1", "SW2", "SW3", "SW4", "XF2"):
        if r not in M.parts:
            bad.append("%s is not placed" % r)
            continue
        n += 1
        if mod and any(gap(s, mod) < 0 for s, _, _ in M.parts[r].bodies):
            bad.append("%s is under the sound board" % r)
    rows.append(gate("13a", bad, "buttons, DIP switch and fuse have nothing above them", "%d of 5" % n, "open to the top", "brief C rule 13", n and mod is not None))
    info, look = [], []
    if "XF2" in M.parts:
        f = M.parts["XF2"].bodies[0][0]
        hot = sorted((best_gap([s for s, _, _ in M.parts[h].bodies], [f]), h) for h in HOT if h in M.parts)
        info.append("fuse to hot parts: " + ", ".join("%s %.1f (%.1f high)" % (h, g, M.parts[h].height) for g, h in hot[:3]))
        look += ["%s, %.1f high, is %.1f mm from the fuse" % (h, M.parts[h].height, g) for g, h in hot if g < 10 and M.parts[h].height > 7.4]
        tall = sorted((best_gap([s for s, _, _ in o.bodies], [f]), o.ref, o.height) for o in M.parts.values() if o.ref != "XF2" and o.bodies and (o.height or 0) > 12)
        info.append("tall parts near the fuse: " + (", ".join("%s %.1f (%.0f high)" % (r, g, h) for g, r, h in tall[:3]) or "none"))
    for r in ("SW1", "SW2", "SW3", "SW4"):
        if r in M.parts:
            o = sorted((best_gap([s for s, _, _ in p.bodies], [M.parts[r].bodies[0][0]]), p.ref, p.height) for p in M.parts.values()
                       if p.ref != r and p.bodies and (p.height or 0) > M.parts[r].height + 3)
            if o and o[0][0] < 5:
                info.append("%s: %s, %.0f high, is %.1f mm away" % (r, o[0][1], o[0][2], o[0][0]))
    if mod:
        look += ["%s is under the sound board and cannot be seen" % r for r in ("LED1", "LED2", "LED3") if r in M.parts and gap(M.parts[r].bodies[0][0], mod) < 0]
    rows.append(Row("13b", "LOOK" if look else "INFO", "room for fingers at the fuse and the buttons", "%d remarks" % len(look + info), "no number", "brief C rule 13", look + info))
    return rows


def c_clearances(M):
    rows = []
    P = [q for q in M.parts.values() if not q.clear]
    # bodies
    bad, least, n = [], (9e9, ""), 0
    items = [(q, s) for q in P for s, _, _ in q.bodies]
    for i, (a, s) in enumerate(items):
        for b, t in items[i + 1:]:
            if a is b or far(s, t, 1.5):
                continue
            g = gap(s, t)
            n += 1
            if g < least[0]:
                least = (g, "%s-%s" % (a.ref, b.ref))
            if g < BODY_GAP - 0.005:
                bad.append((g, "%s and %s: bodies %s" % (a.ref, b.ref, "%.2f mm apart" % g if g > 0 else "overlap")))
    mod = M.parts["U2"].module if "U2" in M.parts else None
    if mod:
        for q in P:
            if q.ref != "U2" and (q.height is None or q.height > UNDER_MAX):
                for s, _, _ in q.bodies:
                    g = gap(s, mod)
                    if 0 <= g < BODY_GAP - 0.005:
                        bad.append((g, "%s (%s high) stands %.2f mm beside the sound board" % (q.ref, q.height, g)))
    bad = sorted(set(bad))
    rows.append(gate("14a", [t for _, t in bad], "gap between bodies", "least %.2f (%s)" % least if n else "none within 1.5 mm", ">= %.1f mm" % BODY_GAP,
                     "brief C rule 14; bodies: fabrication layer, and the maker's largest size", len(items) > 1))
    # pads
    bad, least, pads = [], (9e9, ""), list(M.pads())
    boxes = sorted(pads, key=lambda p: p["sh"].bb[0])
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if b["sh"].bb[0] - a["sh"].bb[2] > 1.0:
                if b["sh"].bb[0] - a["sh"].bb[0] > 14:
                    break
                continue
            if a["ref"] == b["ref"] or far(a["sh"], b["sh"], 1.0) or (a["kind"] == "npth" and b["kind"] == "npth"):
                continue
            g = gap(a["sh"], b["sh"])
            if g < least[0]:
                least = (g, "%s-%s" % (padname(a), padname(b)))
            if g < PAD_GAP - 0.005:
                bad.append((g, "%s and %s: %.2f mm" % (padname(a), padname(b), g)))
    rows.append(gate("14b", [t for _, t in sorted(bad)], "gap between pads of different parts", "least %.2f (%s)" % least if least[1] else "none within 1 mm", ">= %.1f mm" % PAD_GAP,
                     "brief C rule 14", len(pads) > 1))
    # courtyards
    bad, n, least = [], 0, (9e9, "")
    for side in "FB":
        cy = [(q, s) for q in M.parts.values() for s in q.cy.get(side, [])]
        n += len(cy)
        for i, (a, s) in enumerate(cy):
            for b, t in cy[i + 1:]:
                if a is b or far(s, t, 0.5):
                    continue
                g = gap(s, t)
                if g < least[0]:
                    least = (g, "%s-%s" % (a.ref, b.ref))
                if g < -0.001:
                    bad.append("%s and %s overlap%s" % (a.ref, b.ref, " on the underside" if side == "B" else ""))
    rows.append(gate("14c", bad, "courtyards", "%d, least gap %.2f (%s)" % ((n,) + least) if least[1] else "%d, none within 0.5" % n, "no overlap", "brief C rule 14; KiCad's own courtyards", n))
    # board edge
    bad, least = [], (9e9, "")
    W, H = M.W, M.H

    def inset(s):
        b = s.bb
        return min(b[0], b[1], W - b[2], H - b[3])
    for q in P:
        if q.ref in EDGE_PARTS:
            continue
        for s in ([q.module] if q.module else []) + [s for s, _, _ in q.bodies] + q.under:
            g = inset(s)
            if g < least[0]:
                least = (g, q.ref)
            if g < EDGE_GAP - 0.005:
                bad.append("%s: body %s" % (q.ref, "%.2f mm from the edge" % g if g >= 0 else "runs %.2f mm off the board" % -g))
    for r in EDGE_PARTS & set(M.parts):
        b = M.parts[r].bodies[0][0].bb
        if b[0] < -0.01 or b[2] > W + 0.01:
            bad.append("%s runs off the side of the board" % r)
    rows.append(gate("14d", sorted(set(bad)), "bodies to the board edge (edge connectors left out)", "least %.2f (%s)" % least, ">= %.1f mm" % EDGE_GAP, "brief C rule 14", len(P)))
    bad, least = [], (9e9, "")
    for p in pads:
        if p["kind"] != "npth" or p["ref"][0] != "H":
            g = inset(p["sh"])
            if g < least[0]:
                least = (g, padname(p))
            if g < CU_EDGE - 0.005:
                bad.append("%s is %.2f mm from the board edge" % (padname(p), g))
    rows.append(gate("14e", bad, "pads to the board edge", "least %.2f (%s)" % least, ">= %.1f mm" % CU_EDGE, "B.5 board_setup copper_to_edge", len(pads)))
    # rings round the holes
    for id, refs, src in (("14f", ["H1", "H2", "H3", "H4"], "brief C rule 14 (7 mm across, as pinmap clear_diameter)"),
                          ("14g", ["H5", "H6", "H7", "H8", "H9", "H10", "H11", "H12"], "pinmap clear_diameter; brief C rule 10")):
        bad, n, least = [], 0, (9e9, "")
        for h in refs:
            q = M.parts.get(h)
            if not q:
                if h not in M.not_placed:
                    bad.append("%s is not placed" % h)
                continue
            n += 1
            if inset(q.pads[0]["sh"]) < 0:
                bad.append("%s is off the board" % h)
            for o in M.parts.values():
                if o is q:
                    continue
                things = [("body", s) for s, _, _ in o.bodies] + [("plastic below", s) for s in o.under] + [("pad", p["sh"]) for p in o.pads if not o.clear] + \
                    ([("ring", o.clear)] if o.clear else [])
                for nm, s in things:
                    if far(s, q.clear, 2.0):
                        continue
                    g = gap(s, q.clear)
                    if g < least[0]:
                        least = (g, "%s-%s" % (h, o.ref))
                    if g < -0.005:
                        bad.append("%s's ring is entered by %s's %s" % (h, o.ref, nm))
        if id == "14g" and M.parts.get("U2") and M.parts["U2"].module:
            over = [h for h in refs if h in M.parts and h not in ("H5", "H6", "H7", "H8") and gap(M.parts[h].clear, M.parts["U2"].module) < -0.005]
            if over:
                rows.append(Row("14h", "LOOK", "the sound board hangs over the rings of " + ", ".join(over), "%d holes" % len(over), "its 8 mm of room under it is above a screw head",
                                "parts_mechanical 25 (rings kept clear of parts), rule 10", ["the module floats 11 mm over the board, a screw head is about 3 mm: the screw must go in before the module (my reading, not in the rules)"]))
        rows.append(gate(id, sorted(set(bad)), "kept-clear rings of %s to %s" % (refs[0], refs[-1]), "least %.2f outside (%s)" % least if least[1] else "nothing within 2 mm", "nothing inside", src, n))
    return rows


def c_testpoints(M):
    bad, n, least = [], 0, (9e9, "")
    mod = M.parts["U2"].module if "U2" in M.parts else None
    lanes = []
    if "J11" in M.parts:
        f, u, h = row_face(M.parts["J11"])
        lanes.append(("J11's plug", band(f, u, h, WUERTH_PLUG_OUT)))
    for i in range(1, 12):
        r = "TP%d" % i
        if r not in M.parts:
            bad.append("%s is not placed" % r)
            continue
        n += 1
        s = M.parts[r].pads[0]["sh"]
        if mod:
            g = gap(s, mod)
            if g < least[0]:
                least = (g, r)
            if g < BODY_GAP - 0.005:
                bad.append("%s is %s" % (r, "under the sound board" if g < 0 else "%.2f mm from the sound board's edge" % g))
        bad += ["%s is under %s" % (r, nm) for nm, l in lanes if gap(s, l) < 0]
    return [gate("15a", bad, "test points clear of the fitted sound board", "%d points, nearest %s %.1f mm" % (n, least[1], least[0]) if least[1] else "%d points" % n,
                 ">= %.1f mm beside it" % BODY_GAP, "brief C rule 15 (rule 14's body gap used)", n and mod is not None)]


def c_wiring(M):
    by = {}
    for p in M.pads():
        if p["net"]:
            by.setdefault(p["net"], []).append(p["pos"])
    tot, per = 0.0, []
    for net, pts in by.items():
        todo, d, length = pts[1:], {}, 0.0
        d = {i: dist(pts[0], q) for i, q in enumerate(todo)}
        while d:
            i = min(d, key=d.get)
            length += d.pop(i)
            for k in d:
                d[k] = min(d[k], dist(todo[i], todo[k]))
        tot += length
        per.append((length, net))
    per.sort(reverse=True)
    return [Row("16a", "INFO", "straight-line wiring, all nets", "%.0f mm" % tot, "", "information only", ["longest: " + ", ".join("%s %.0f" % (n, l) for l, n in per[:6])])]


CHECKS = [c_inventory, c_mega, c_edges, c_areas, c_uv_path, c_jack_heat, c_switching_loop, c_gate_drive, c_bypass, c_guards, c_sound, c_under, c_sides, c_reach,
          c_clearances, c_testpoints, c_wiring]


def run(P, N, PM, dup=(), notes="", budget=None, only=None):
    M = Model(P, N, PM, dup, notes, budget)
    rows = []
    for f in CHECKS:
        if only and f.__name__ not in only:
            continue
        rows += f(M)
    return M, rows


def design():
    with open(os.path.join(B6, "design", "netlist.json"), encoding="utf-8") as f:
        N = json.load(f)
    with open(os.path.join(B6, "kicad", "pinmap.json"), encoding="utf-8") as f:
        PM = json.load(f)
    return N, PM


def show(rows, verbose=False, out=sys.stdout):
    for r in rows:
        out.write("%-4s  %-4s %s: %s%s%s\n" % (r.status, r.id, r.what, r.measured, "   limit %s" % r.limit if r.limit else "", "   [%s]" % r.source if r.source else ""))
        extra = getattr(r, "verbose", []) if verbose else []
        lines = r.details + extra
        if r.status in ("PASS",) and not verbose:
            lines = []
        cut = len(lines) if verbose else 12
        for d in lines[:cut]:
            out.write("            - %s\n" % d)
        if len(lines) > cut:
            out.write("            - ... and %d more (--verbose)\n" % (len(lines) - cut))


def main(argv):
    import argparse
    a = argparse.ArgumentParser(description="Independent placement checker, MagicMillipod B.6")
    a.add_argument("placement")
    a.add_argument("--verbose", action="store_true")
    a.add_argument("--json", metavar="FILE")
    a.add_argument("--notes", metavar="FILE", help="PLACEMENT_NOTES.md (default: beside the placement)")
    a.add_argument("--fr-drv-budget", type=float, metavar="MM", help="longest allowed FR_DRV_OUT wire")
    o = a.parse_args(argv)
    P, dup = load_json(o.placement)
    N, PM = design()
    np_ = o.notes or os.path.join(os.path.dirname(os.path.abspath(o.placement)), "PLACEMENT_NOTES.md")
    notes = open(np_, encoding="utf-8").read() if os.path.exists(np_) else ""
    M, rows = run(P, N, PM, dup, notes, o.fr_drv_budget)
    print("Placement check: %s, board %s x %s mm, Y_OFF %s, %d parts" % (o.placement, M.W, M.H, M.yoff, len(M.parts)))
    show(rows, o.verbose)
    n = {s: sum(1 for r in rows if r.status == s) for s in ("PASS", "FAIL", "LOOK", "OPEN", "INFO")}
    print("\nGated checks: %d pass, %d fail. To look at: %d. Not testable: %d. Information: %d." % (n["PASS"], n["FAIL"], n["LOOK"], n["OPEN"], n["INFO"]))
    if n["FAIL"]:
        print("FAILED: " + ", ".join(r.id for r in rows if r.status == "FAIL"))
    if o.json:
        with open(o.json, "w", encoding="utf-8") as f:
            json.dump([{k: getattr(r, k) for k in ("id", "status", "what", "measured", "limit", "source", "details")} for r in rows], f, indent=1)
    return 1 if n["FAIL"] or not n["PASS"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
