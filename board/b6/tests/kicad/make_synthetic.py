#!/usr/bin/env python3
"""Build a correct but SYNTHETIC B.6 board from pads.py and netlist.json, so that check_board.py and mutants.py can run
before the real board exists.  It is a test object only: bodies may overlap and nothing about it is meant to be made.

    python3 b6/tests/kicad/make_synthetic.py [OUT.kicad_pcb]      (default: b6/tests/kicad/_work/synthetic.kicad_pcb)
"""
import json
import math
import os
import sys
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD_PY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
try:
    import pcbnew
except ImportError:
    if os.path.realpath(sys.executable) != os.path.realpath(KICAD_PY):
        os.execv(KICAD_PY, [KICAD_PY, "-I", os.path.abspath(__file__)] + sys.argv[1:])
    raise
sys.path.insert(0, HERE)
import copper as C    # noqa: E402
import pads as T      # noqa: E402
from router import Router, P as GRID   # noqa: E402

ROOT = Path(HERE).parents[2]
NL = json.loads((ROOT / "b6" / "design" / "netlist.json").read_text())["parts"]
F, B = pcbnew.F_Cu, pcbnew.B_Cu
W, H = 150.0, 100.0
YOFF = 64.0
mm = pcbnew.FromMM


def V(x, y):
    return pcbnew.VECTOR2I(int(round(mm(float(x)))), int(round(mm(float(y)))))


def turn(p, q):
    """Turn a point by q quarter turns, clockwise on screen (y down)."""
    x, y = p
    for _ in range(q % 4):
        x, y = -y, x
    return x, y


# ------------------------------------------------------------------------------------------------------- placement
# ref: (x, y, quarter turns).  Origin of each pattern as in pads.py.
PLACE = {
    "J1": (12, 100, 0), "J3": (42, 100, 0), "J12": (64, 100, 0), "J2": (88, 100, 0), "J7": (134, 100, 0),
    "Q1": (22, 72, 3), "Q2": (33.5, 75, 1), "Q3": (109, 20, 3), "Q4": (136.5, 24, 1), "Q5": (109, 72, 1),
    "Q6": (45, 70, 3), "Q7": (58.5, 74, 1), "Q8": (55.5, 88, 1),
    "U11": (14, 50, 0), "U7": (74, 74, 0), "U4": (61, 33, 0), "U6": (19, 28.5, 1), "SW2": (71, 30, 0),
    "U8": (22, 85, 0), "U9": (122, 32, 0), "U10": (73, 88, 0),
    "U3": (62, 18, 0), "U5": (3.5, 27, 1), "XF2": (88, 57.25, 3), "SW1": (60, 53, 0), "SW3": (71, 53, 0), "SW4": (71, 44.5, 0),
    "J4": (22, 4, 0), "J5": (38, 4, 0), "J6": (52, 4, 0), "J8": (10, 4, 0), "J10": (57.5, 45.5, 0), "J11": (64, 57.5, 0), "J9": (77.5, 19, 1),
    "U2": (0.5, 17, 0),
}
TWO = {   # ref: (pad 1, pad 2) in board mm.  Parts whose place matters; all the others are placed by place_small()
    "F1": ((12, 82), (12, 76.9)), "D1": ((7.5, 68), (3, 68)), "C1": ((7.5, 73), (3, 73)),
    "F3": ((42, 82.6), (42, 77.5)), "F4": ((59.5, 79.5), (64.6, 79.5)), "D8": ((54.5, 80), (60.2, 86.5)),
    "C22": ((49, 79.8), (47.8, 85.4)), "C23": ((52.4, 81.2), (51.3, 84.6)), "D3": ((39.4, 77.6), (38.4, 84.2)),
    "D2": ((98, 34.8), (98, 41.2)), "C11": ((103, 34.8), (103, 41.2)),
    "C15": ((110, 45), (105, 45)), "C16": ((110, 51), (105, 51)), "C17": ((110, 57), (105, 57)),
    "D4": ((120, 61), (120, 69.5)), "C18": ((109.5, 62.5), (105.2, 62.5)),
    "NT2": ((70, 67), (72.5, 67)), "NT1": ((77.6, 80.5), (75, 80.5)),
}
RADIAL = {"C4": 3.5, "C5": 3.5, "C6": 5.0, "C7": 3.5, "C8": 3.5, "C34": 3.5, "C22": 5.0}
HOLES = {"H1": (4, 4), "H2": (146, 4), "H3": (4, 96), "H4": (146, 96)}

# Power copper: rectangles per net, on both layers
ZONES = {
    "VIN_SETUP": [(10, 80.6, 14, 89.5)], "VIN_SETUP_F": [(5.8, 66, 24.3, 78.4)], "SRC_S": [(25.2, 71, 30.25, 76.3)],
    "VIN_PROT": [(31.25, 71, 35.4, 82)],
    "FR_IN": [(40.5, 81.6, 43.5, 90)], "FR_IN_F": [(38.5, 67.5, 47.3, 79)], "SRC_FR": [(48.2, 69, 55.3, 75.2)],
    "FR_24V": [(56.25, 69, 61.7, 82), (47.6, 77.8, 61.7, 82)], "FR_OUT_P": [(63, 78, 66.2, 90.2)],
    "FR_SW": [(53.25, 84, 61.7, 99), (53.25, 91.2, 68.5, 99)],
    "PGND_FR": [(35.8, 83, 39.4, 99), (35.8, 91.2, 52.3, 99), (45, 84, 52.27, 89.2), (45, 89, 50.8, 99)],
    "UV_IN": [(85, 62, 91, 90)], "UV_IN_F": [(86, 2, 111.3, 36), (86, 2, 93, 52)], "SRC_UV": [(112.2, 19, 133.25, 25.2)],
    "UV_12V": [(134.3, 16, 148.5, 66), (108.1, 40, 148.5, 64), (131, 60, 137, 89.8)],
    "UV_SW": [(106.6, 66, 130.3, 99), (106.6, 91.2, 143, 99), (137.7, 88, 143, 99)],
    "PGND_UV": [(95.5, 40, 106.9, 64), (91.7, 62, 105.77, 73.2), (91.7, 73, 104.3, 99), (76.6, 79, 84.4, 99), (76.6, 91.2, 105.77, 99)],
}
WIDE = {"+5V": 0.45, "+5V_SFX": 0.45, "VIN_PROT": 0.45, "GND_SFX": 0.45}       # half widths; the rest is 0.125
REGIONS = [  # where small parts may go
    (1, 1, 84, 11), (56, 16, 79.5, 59), (28, 21, 41, 36.5), (9, 21, 28, 23.5), (1, 31, 8, 60), (9, 42, 12, 60), (8, 33.5, 28, 36.5),
    (17, 80, 35.5, 99), (62.5, 67.5, 69, 77), (69.2, 82, 76, 99), (69, 64, 76, 72), (112.5, 26, 133.5, 39.2), (94, 36.6, 107.5, 39.6),
    (113, 2, 133, 17), (1, 76, 9, 90), (1, 44, 20, 46), (78.5, 64, 84, 78)]
KEEP_GND = (19, 40.2, 50, 59.6)      # top copper kept free of signals: U11's tab cools into this GND fill


class Build:
    def __init__(self):
        self.b = pcbnew.BOARD()
        self.b.SetCopperLayerCount(2)
        self.nets = {}
        self.pads = []          # (ref, num, net, x, y, w, h, shape, hole, layers)
        self.rects = []         # taken areas for place_small
        self.unused = 0

    def net(self, name):
        if name not in self.nets:
            n = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(n)
            self.nets[name] = n
        return self.nets[name]

    def fp(self, ref, value=""):
        f = pcbnew.FOOTPRINT(self.b)
        f.SetReference(ref)
        f.SetValue(value[:40])
        f.Reference().SetVisible(False)
        f.Value().SetVisible(False)
        self.b.Add(f)
        return f

    def pad(self, f, num, net, x, y, w, h, hole=None, round_=False, npth=False, log=None):
        ref = f.GetReference()
        p = pcbnew.PAD(f)
        p.SetNumber(num)
        if npth:
            p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
            p.SetLayerSet(p.UnplatedHoleMask())
        elif hole:
            p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
            p.SetLayerSet(p.PTHMask())
        else:
            p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            p.SetLayerSet(p.SMDMask())
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE if round_ else pcbnew.PAD_SHAPE_OVAL if hole and abs(w - h) > 0.01 else pcbnew.PAD_SHAPE_RECT)
        p.SetSize(V(w, h))
        if hole:
            p.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_CIRCLE if abs(hole[0] - hole[1]) < 0.01 else pcbnew.PAD_DRILL_SHAPE_OBLONG)
            p.SetDrillSize(V(*hole))
        p.SetPosition(V(x, y))
        if net is None and not npth:
            net = "unconnected-(%s-Pad%s-%d)" % (ref, num, self.unused)
            self.unused += 1
        if net:
            p.SetNet(self.net(net))
        f.Add(p)
        if log is not False:
            self.pads.append((ref, num, net, x, y, w, h, round_ or bool(hole), hole, npth))
        return p

    def line(self, f, pts, layer=pcbnew.F_SilkS, w=0.12):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            s = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(V(x0, y0))
            s.SetEnd(V(x1, y1))
            s.SetLayer(layer)
            s.SetWidth(mm(w))
            f.Add(s)

    def rect(self, f, x0, y0, x1, y1, layer=pcbnew.F_Fab):
        self.line(f, [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], layer, 0.1)

    def take(self, x0, y0, x1, y1):
        self.rects.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))


def build(out):
    t0 = time.time()
    K = Build()
    b = K.b
    e = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    e.SetStart(V(0, 0))
    e.SetEnd(V(W, H))
    e.SetLayer(pcbnew.Edge_Cuts)
    e.SetWidth(mm(0.1))
    b.Add(e)
    t = pcbnew.PCB_TEXT(b)
    t.SetText("SYNTHETIC TEST BOARD - NOT FOR MANUFACTURE\nH11: bare hole, no standoff")
    t.SetPosition(V(45, 50))
    t.SetLayer(pcbnew.Cmts_User)
    b.Add(t)

    # ---- patterns from the datasheets
    def pattern(ref, pat, key_of, size):
        x0, y0, q = PLACE[ref]
        f = K.fp(ref, NL[ref]["value"])
        f.SetPosition(V(x0, y0))
        n = 0
        for num, fn, x, y, hole, _ in pat["pads"]:
            x, y = turn((x, y), q)
            w, h = size(num, fn, hole)
            hl = hole
            if q % 2:
                w, h = h, w
                hl = hole[::-1] if hole else None
            if hole is None and NL[ref]["kind"] not in ("nmos",) and ref not in T.SMD:
                hl = (1.0, 1.0)
            net = NL[ref]["pins"].get(key_of(num, fn))
            if num == "MS":
                n += 1
                num = "MS%d" % n
            K.pad(f, num, net, x0 + x, y0 + y, w, h, hl, round_=bool(hl) and abs(w - h) < 0.01)
        for num, fn, ax0, ay0, ax1, ay1 in pat.get("areas", []):
            (ax0, ay0), (ax1, ay1) = turn((ax0, ay0), q), turn((ax1, ay1), q)
            K.pad(f, num, NL[ref]["pins"][fn], x0 + (ax0 + ax1) / 2, y0 + (ay0 + ay1) / 2, abs(ax1 - ax0), abs(ay1 - ay0))
        return f

    def holes(num, fn, hole):
        return (hole[0] + (0.8 if fn == "shield" else 1.0), hole[1] + (0.8 if fn == "shield" else 1.0))
    for ref, pat in T.JACKS.items():
        f = pattern(ref, pat, lambda num, fn: "sleeve" if fn == "shield" else fn, holes)
        x, y, _ = PLACE[ref]
        K.rect(f, x - pat["half"], y - pat["depth"], x + pat["half"], y)
        K.take(x - pat["half"] - 1, y - pat["depth"] - 1, x + pat["half"] + 1, y)
    for ref in T.FETS:
        f = pattern(ref, T.DFN5, lambda num, fn: fn, lambda *a: (0.75, 1.0))
        x, y, q = PLACE[ref]
        c = [turn(p, q) for p in ((-2.6, -3), (2.6, 4.4))]
        K.take(x + c[0][0], y + c[0][1], x + c[1][0], y + c[1][1])
        m = [turn(p, q) for p in ((-2.9, 3.4), (-2.9, 4.0))]
        K.line(f, [(x + a, y + d) for a, d in m])
    f = pattern("U11", T.KTT, lambda num, fn: fn, lambda *a: (2.16, 1.07))
    K.take(12, 45, 29, 55)
    for ref, pat in list(T.ICS.items()) + [("SW2", T.DIPSW)]:
        thru = ref in ("U4", "U6", "SW2")
        sz = (1.6, 1.6) if thru else (1.05, 0.45) if ref in ("U8", "U9", "U10") else (1.55, 0.6)
        f = pattern(ref, pat, lambda num, fn: fn, lambda *a, sz=sz: sz)
        x, y, q = PLACE[ref]
        xs, ys = [p[2] for p in pat["pads"]], [p[3] for p in pat["pads"]]
        c = [turn(p, q) for p in ((min(xs) - 1.2, min(ys) - 0.8), (max(xs) + 1.2, max(ys) + 0.8))]
        K.take(x + c[0][0], y + c[0][1], x + c[1][0], y + c[1][1])
        K.rect(f, x + c[0][0], y + c[0][1], x + c[1][0], y + c[1][1])
        m = [turn(p, q) for p in ((xs[0] - 1.3, ys[0] - 0.5), (xs[0] - 1.3, ys[0] - 1.1))]
        K.line(f, [(x + a, y + d) for a, d in m])
    for ref in ("U3", "U5"):
        f = pattern(ref, T.OKI, lambda num, fn: fn, lambda *a: (1.9, 1.9))
        x, y, q = PLACE[ref]
        c = [turn(p, q) for p in ((-5.45, -5.6), (5.45, 3.7))]
        K.rect(f, x + c[0][0], y + c[0][1], x + c[1][0], y + c[1][1])
        m = [turn(p, q) for p in ((-3.8, -1.1), (3.8, 1.1))]
        K.take(x + m[0][0], y + m[0][1], x + m[1][0], y + m[1][1])
    pins = NL["XF2"]["pins"]
    f = pattern("XF2", T.XF2, lambda num, fn: "1" if fn == "clip1" else "2", holes)
    for p in f.Pads():
        p.SetNumber("1" if p.GetNumber() == "a" else "2")
    K.take(85, 47, 92, 67)
    for ref in T.SWITCHES:
        f = pattern(ref, T.B3F, lambda num, fn: "1" if fn == "side1" else "2", lambda *a: (1.8, 1.8))
        x, y, _ = PLACE[ref]
        K.take(x - 4.3, y - 3.3, x + 4.3, y + 3.3)
        for p in f.Pads():
            p.SetNumber("1" if p.GetNumber() == "a" else "2")
    for ref, (n, pitch, _) in T.ROWS.items():
        pat = {"pads": [(str(i + 1), str(i + 1), i * pitch, 0.0, (1.0, 1.0), True) for i in range(n)]}
        f = pattern(ref, pat, lambda num, fn: num, lambda *a, pitch=pitch: (1.6, 1.6) if pitch < 3 else (2.2, 2.2))
        if not NL[ref]["fitted"]:
            f.SetDNP(True)
        x, y, q = PLACE[ref]
        c = [turn(p, q) for p in ((-1.4, -1.4), ((n - 1) * pitch + 1.4, 1.4))]
        K.take(x + c[0][0], y + c[0][1], x + c[1][0], y + c[1][1])
    # ---- sound board and its holes
    x0, y0, _ = PLACE["U2"]
    f = K.fp("U2", NL["U2"]["value"])
    for num, key, x, y, _, _ in T.U2["pads"]:
        K.pad(f, num, NL["U2"]["pins"][key], x0 + x, y0 + y, 1.7, 1.7, (1.0, 1.0), round_=True)
    K.take(x0 + 6.5, y0 + 0.2, x0 + 42, y0 + 2.4)
    K.take(x0 + 6.5, y0 + 20.5, x0 + 42, y0 + 22.7)
    for h, (x, y) in zip(T.U2_HOLES, T.U2["holes"]):
        HOLES[h] = (x0 + x, y0 + y)
    for h in ("H9", "H10", "H11", "H12"):
        x, y = T.MEGA_HOLES[h]
        HOLES[h] = (x - T.LEFT_EDGE, YOFF - y)
    for h, (x, y) in HOLES.items():
        d = 2.7 if h in T.U2_HOLES else 3.2
        f = K.fp(h, NL[h]["value"])
        f.SetPosition(V(x, y))
        K.pad(f, "", "", x, y, d, d, (d, d), round_=True, npth=True)
        K.take(x - d / 2 - 0.4, y - d / 2 - 0.4, x + d / 2 + 0.4, y + d / 2 + 0.4)
    # ---- Mega headers, on the underside
    for ref in T.HEADERS:
        f = K.fp(ref, NL[ref]["value"])
        mine = [(k, x - T.LEFT_EDGE, YOFF - y) for h, k, x, y in T.mega_pins() if h == ref]
        c = mine[0][1]
        f.SetPosition(V(c, mine[0][2]))
        for i, (k, x, y) in enumerate(mine):
            p = K.pad(f, str(i + 1), NL[ref]["pins"][k], 2 * c - x, y, 1.7, 1.7, (1.0, 1.0), round_=True, log=False)
            K.pads.append((ref, str(i + 1), p.GetNetname(), x, y, 1.7, 1.7, True, (1.0, 1.0), False))
        f.Flip(V(c, mine[0][2]), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        K.take(min(m[1] for m in mine) - 1, min(m[2] for m in mine) - 1, max(m[1] for m in mine) + 1, max(m[2] for m in mine) + 1)

    # ---- two-pad parts
    def two(ref, a, c):
        part = NL[ref]
        f = K.fp(ref, part["value"])
        f.SetPosition(V(*a))
        kind = part["kind"]
        n1, n2 = ("K", "A") if kind in ("diode", "led") else ("1", "2")
        smd = ref in T.SMD
        if ref in T.EITHER:
            smd = not ref.startswith("TP")
        for num, key, (x, y) in (("1", n1, a), ("2", n2, c)):
            if kind == "testpoint" and num == "2":
                continue
            if kind == "net_tie":
                K.pad(f, num, part["pins"][key], x, y, 1.5, 1.5, None)
            elif smd:
                big = ref in ("D1", "D2", "D3", "C18")
                K.pad(f, num, part["pins"][key], x, y, 2.0 if big else 1.2, 2.0 if big else 1.2)
            else:
                d = 2.0 if ref in ("F1", "F3", "F4", "D4", "D8", "C15", "C16", "C17", "C22") else 1.6
                K.pad(f, num, part["pins"][key], x, y, d, d, (d / 2, d / 2), round_=True)
        K.take(min(a[0], c[0]) - 1, min(a[1], c[1]) - 1, max(a[0], c[0]) + 1, max(a[1], c[1]) + 1)
        L = math.hypot(c[0] - a[0], c[1] - a[1])
        if L == 0:
            return f
        u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
        if kind in ("diode", "led"):          # the band: a stroke across the body near the cathode
            m = (a[0] + u[0] * L * 0.3, a[1] + u[1] * L * 0.3)
            K.line(f, [(m[0] - u[1], m[1] + u[0]), (m[0] + u[1], m[1] - u[0])])
        if kind == "capacitor_polarised":     # a plus beside pad 1
            m = (a[0] - u[0] * 1.6, a[1] - u[1] * 1.6)
            K.line(f, [(m[0] - 0.5, m[1]), (m[0] + 0.5, m[1])])
            K.line(f, [(m[0], m[1] - 0.5), (m[0], m[1] + 0.5)])
        if kind == "net_tie":
            s = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_RECT)
            s.SetStart(V(min(a[0], c[0]), a[1] - 0.6))
            s.SetEnd(V(max(a[0], c[0]), a[1] + 0.6))
            s.SetFilled(True)
            s.SetWidth(0)
            s.SetLayer(F)
            f.Add(s)
            f.AddNetTiePadGroup("1,2")
        return f
    for ref, (a, c) in TWO.items():
        two(ref, a, c)

    def place_small():
        """Greedy: each remaining part goes to the free spot nearest the pads it connects to."""
        rest = [r for r in NL if NL[r]["kind"] != "hole" and r not in PLACE and r not in TWO and r not in T.HEADERS and r != "F2"]
        near_first = ["C35", "C34", "D7", "R42", "C9", "C8", "C5", "C7", "C24", "C25", "C27", "C26", "C2", "C12", "C20", "R9"]
        rest.sort(key=lambda r: (near_first.index(r) if r in near_first else 99, list(NL).index(r)))
        own = {"C35": ("U11", "VIN_PROT"), "C34": ("U11", "V8_REG"), "C9": ("U2", "+5V_SFX"), "C8": ("U2", "+5V_SFX"), "C5": ("U3", "VIN_PROT"), "C7": ("U5", "VIN_PROT"),
               "C24": ("U7", "V8_REG"), "C25": ("U7", "V8_REG"), "C27": ("U6", "+5V_MEGA"), "C26": ("U4", "+5V"), "D7": ("U11", "V8_REG"), "R42": ("U11", "V8_REG")}
        taken = list(K.rects) + [r for z in ZONES.values() for r in z] + [KEEP_GND, (36, 63.4, 71, 65), (69.2, 63.4, 71, 68)]
        spots = [(x0 + i * 0.5, y0 + j * 0.5, q) for q in (0, 1) for x0, y0, x1, y1 in REGIONS for i in range(int((x1 - x0) * 2) + 1) for j in range(int((y1 - y0) * 2) + 1)]
        for ref in rest:
            kind = NL[ref]["kind"]
            L = RADIAL.get(ref, 2.54)
            if ref in T.SMD or ref == "JP1":
                L = 2.4
            if kind == "testpoint":
                L = 0.0
            nets = [NL[ref]["pins"].get(k) for k in (("K", "A") if kind in ("diode", "led") else ("1", "2"))]
            tg = []
            for i, n in enumerate(nets):
                at = [(p[3], p[4]) for p in K.pads if p[2] == n and (ref not in own or own[ref] == (p[0], n))] if n and n != "GND" else []
                if not at and n and n != "GND":
                    at = [((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) for r in ZONES.get(n, [])]
                tg.append(at)

            def cost(s):
                x, y, q = s
                c = 0
                for i, at in enumerate(tg):
                    px, py = x + (L * i if q == 0 else 0), y + (L * i if q else 0)
                    if at:
                        c += min(abs(px - a) + abs(py - d) for a, d in at)
                return c
            m = 1.15
            for x, y, q in sorted(spots, key=cost):
                x1, y1 = x + (L if q == 0 else 0), y + (L if q else 0)
                r = (x - m, y - m, x1 + m, y1 + m)
                if not any(r[0] < t_[2] and t_[0] < r[2] and r[1] < t_[3] and t_[1] < r[3] for t_ in taken) and r[0] > 0.6 and r[1] > 0.6 and r[2] < W - 0.6 and r[3] < H - 0.6:
                    break
            else:
                raise SystemExit("no room for " + ref)
            two(ref, (x, y), (x1, y1))
            taken.append(r)
    place_small()
    print("placed %d footprints in %.1f s" % (len(list(b.GetFootprints())), time.time() - t0))

    # ---- keep-out over the ICSP header
    x0, y0, x1, y1 = T.ICSP_RECT
    rule(b, [(x0 - T.LEFT_EDGE - 1, YOFF - y1 - 1), (x1 - T.LEFT_EDGE + 1, YOFF - y1 - 1), (x1 - T.LEFT_EDGE + 1, YOFF - y0 + 1), (x0 - T.LEFT_EDGE - 1, YOFF - y0 + 1)], [B], fps=True)

    # ---- zones
    def zone(net, rects, prio, conn=pcbnew.ZONE_CONNECTION_FULL):
        ps = pcbnew.SHAPE_POLY_SET()
        for x0, y0, x1, y1 in rects:
            ps.NewOutline()
            for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                ps.Append(mm(x), mm(y))
        ps.Simplify()
        assert ps.OutlineCount() == 1, net
        z = pcbnew.ZONE(b)
        ls = pcbnew.LSET()
        ls.AddLayer(F)
        ls.AddLayer(B)
        z.SetLayerSet(ls)
        z.SetNet(K.net(net))
        z.Outline().RemoveAllContours()
        z.Outline().Append(ps)
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(mm(0.2))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(conn)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        b.Add(z)
        return z
    for i, (n, r) in enumerate(ZONES.items()):
        zone(n, r, i + 1)
    zone("GND", [(0.6, 0.6, W - 0.6, H - 0.6)], 0)

    def track(net, pts, w, layer):
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(V(*a))
            t.SetEnd(V(*c))
            t.SetWidth(mm(w))
            t.SetLayer(layer)
            b.Add(t)
            t.SetNetCode(K.net(net).GetNetCode())

    def via(net, x, y, d=0.6, drill=0.3):
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(V(x, y))
        v.SetWidth(mm(d))
        v.SetDrill(mm(drill))
        v.SetLayerPair(F, B)
        b.Add(v)
        v.SetNetCode(K.net(net).GetNetCode())

    # ---- what the router must respect
    R = Router(W, H)
    R.block("edge", ("rect", -1, -1, W + 1, 0.3), clr=0.3)
    R.block("edge", ("rect", -1, H - 0.3, W + 1, H + 1), clr=0.3)
    R.block("edge", ("rect", -1, -1, 0.3, H + 1), clr=0.3)
    R.block("edge", ("rect", W - 0.3, -1, W + 1, H + 1), clr=0.3)
    SFXG = {("U2", None), ("C8", None), ("C9", None)}          # pads of the sound board's own ground branch
    terms = {}
    for i, (ref, num, net, x, y, w, h, rnd, hole, npth) in enumerate(K.pads):
        layers = (0, 1) if hole else (0,)
        if npth:
            R.block("hole%d" % i, ("disc", x, y, w / 2), clr=0.3)
            continue
        n = net if net and not net.startswith("unconnected") else "nc%d" % i
        if n == "GND" and (ref, None) in SFXG:
            n = "GND_SFX"
        shape = ("disc", x, y, w / 2) if hole and abs(w - h) < 0.01 else ("rect", x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        R.block("U5_GND" if n == "GND" and ref == "U5" else n, shape, layers)       # shared: the sound board's branch lands here too
        s = 0.1
        c = R.cells([(x - w / 2 * (0.7 if hole else 1) + (0 if hole else s), y - h / 2 * (0.7 if hole else 1) + (0 if hole else s),
                      x + w / 2 * (0.7 if hole else 1) - (0 if hole else s), y + h / 2 * (0.7 if hole else 1) - (0 if hole else s), layers)])
        terms.setdefault(n, []).append((ref, num, x, y, c or R.cells([(x - 0.13, y - 0.13, x + 0.13, y + 0.13, layers)])))
    for n, rects in ZONES.items():
        for r in rects:
            R.block(n, ("rect",) + r)
    R.block("keep", ("rect",) + KEEP_GND, layers=(0,), clr=0.0)
    # fixed copper: the fridge ground's way to U7, on the bottom
    strip = [(36.6, 88), (36.6, 64.2), (70, 64.2), (70, 67)]
    track("PGND_FR", strip, 1.2, B)
    for a, c in zip(strip, strip[1:]):
        R.block("PGND_FR", ("seg",) + a + c + (0.6,), layers=(1,))
    for x, y in ((69.5, 66.4), (70.5, 66.4), (69.5, 67.6), (70.5, 67.6)):
        via("PGND_FR", x, y)
        R.block("PGND_FR", ("disc", x, y, 0.3))
    for ref in ("NT1", "NT2"):                  # the tie's bare copper
        (x0, y0), (x1, y1) = TWO[ref]
        R.block(ref, ("rect", min(x0, x1) + 0.8, y0 - 0.6, max(x0, x1) - 0.8, y0 + 0.6), layers=(0,))

    # stitching
    def ring(net, cx, cy, pts):
        for dx, dy in pts:
            via(net, cx + dx, cy + dy)
    side = [(-3.6, y) for y in (-3, -2, -1, 0, 1, 2, 3)] + [(x, s) for x in (-2.6, -1.6, -0.6, 0.4, 1.4) for s in (-3.4, 3.4)]
    ring("UV_IN_F", 109, 20, side)
    ring("UV_12V", 136.5, 24, [(-x, y) for x, y in side])
    ring("UV_SW", 109, 72, [(-x, y) for x, y in side])
    grid = [(i * 1.2, j * 1.2) for i in range(4) for j in range(4)]
    ring("SRC_UV", 114.4, 20.2, grid)
    ring("SRC_UV", 127.5, 20.2, grid)
    ring("PGND_UV", 99.5, 69, grid)
    ring("VIN_PROT", 32.2, 80.8, [(0, 0), (1.2, 0), (2.4, 0)])       # nets whose pads are all SMD: join the bottom fill to the top
    ring("SRC_S", 27.7, 72.5, [(0, 0), (0, 1.2), (0, 2.4)])
    ring("SRC_FR", 51.7, 70.5, [(0, 0), (0, 1.2), (0, 2.4)])

    nets = {}
    for n, ts in terms.items():
        if n.startswith("nc"):
            continue
        tree = set()
        if n in ZONES:
            tree = R.cells([(r[0] + 0.5, r[1] + 0.5, r[2] - 0.5, r[3] - 0.5, (0, 1)) for r in ZONES[n]])
        if n == "PGND_FR":
            tree |= R.cells([(36.4, 65, 36.8, 88, (1,)), (40, 64.0, 69.8, 64.4, (1,))])
        need = [t[4] for t in ts if not (t[4] & tree)]
        if n == "GND_SFX":
            tree = [t for t in terms["GND"] if t[0] == "U5"][0][4]
        if not need or (not tree and len(need) < 2):
            continue
        hw = WIDE.get(n, 0.125)
        xs, ys = [t[2] for t in ts], [t[3] for t in ts]
        nets[n] = {"hw": hw, "vr": 0.45 if hw > 0.2 else 0.3, "terms": need, "tree": tree, "span": max(xs) - min(xs) + max(ys) - min(ys)}
    nets["GND"]["also"] = ["GND_TRUNK", "U5_GND", "keep"]
    nets["GND_SFX"]["also"] = ["U5_GND"]
    star = {("J1", "2"), ("U3", "2"), ("U5", "2"), ("J4", "3"), ("J5", "3"), ("J6", "3"), ("U7", "3")}
    nets["GND_TRUNK"] = {"hw": 0.45, "vr": 0.45, "terms": [t[4] for t in terms["GND"] if (t[0], t[1]) in star], "tree": set(), "also": ["GND", "U5_GND", "keep"], "span": 0}
    print("routing %d nets" % len(nets))
    res = R.route(nets)
    for n, paths in res.items():
        real = "GND" if n.startswith("GND_") else n
        for p in paths:
            for s, layers in R.shapes(p, nets[n]["hw"], nets[n]["vr"]):
                if s[0] == "disc":
                    via(real, s[1], s[2], 2 * s[3], 0.5 if s[3] > 0.4 else 0.3)
                    if n == "GND_SFX":
                        keep_off(b, [(s[1] - 0.8, s[2] - 0.8, s[1] + 0.8, s[2] + 0.8)], [F, B])
                else:
                    track(real, [s[1:3], s[3:5]], 2 * s[5], F if layers[0] == 0 else B)
                    if n == "GND_SFX":
                        seg_off(b, s[1:5], s[5] + 0.3, F if layers[0] == 0 else B)
    for f in b.GetFootprints():
        if f.GetReference() in ("U2", "C8", "C9"):
            for p in f.Pads():
                if p.GetNetname() == "GND":
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_NONE)
    # ground: stitch wherever there is room, then join every pad the pour still misses
    Hd, So = R.hard, R.soft
    n = 0
    for j in range(8, R.ny - 8, 8):
        for i in range(8, R.nx - 8, 8):
            k = j * R.nx + i
            if not any(Hd[(0.45, l)][k] or So[(0.45, l)][k] for l in (0, 1)):
                via("GND", i * GRID, j * GRID, 0.9, 0.5)
                R.block("GND", ("disc", i * GRID, j * GRID, 0.45))
                n += 1
    print("%d ground vias, %.1f s" % (n, time.time() - t0))
    for _ in range(4):                        # a stitching via in a pocket without a ground pad joins nothing: take it out
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        cu = C.Copper(b)
        main = main_pieces(cu)
        lone = [v for v in cu.by_net["GND"] if v.kind == "via" and not any(C.touches(v.polys[l], p) for l, p in main)]
        for v in lone:
            b.Delete(v.obj)
        if not lone:
            break
        print("took out %d ground vias that joined nothing" % len(lone))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    pcbnew.SaveBoard(str(out), b)
    b = pcbnew.LoadBoard(str(out))            # fill once more as a loaded board is filled, so the stored fill is the final one
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(str(out), b)
    print("wrote %s, %.1f s" % (out, time.time() - t0))


def main_pieces(cu):
    """The pieces of GND copper joined to J1's sleeve, both layers."""
    nodes, edges = cu.graph("GND", 0.0)
    j1 = [i for i in cu.by_net["GND"] if i.ref == "J1" and i.num == "2"]
    seen = {i for i, (l, p) in enumerate(nodes) if any(l in t.polys and C.touches(p, t.polys[l]) for t in j1)}
    grew = True
    while grew:
        grew = False
        for i, j, _ in edges:
            if (i in seen) != (j in seen):
                seen |= {i, j}
                grew = True
    return [nodes[i] for i in seen]


def rule(b, pts, layers, fps=False, fill=False):
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetDoNotAllowFootprints(fps)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowTracks(False)
    z.SetDoNotAllowVias(False)
    z.SetDoNotAllowZoneFills(fill)
    for x, y in pts:
        z.AppendCorner(V(x, y), -1)
    b.Add(z)


def keep_off(b, rects, layers):
    for x0, y0, x1, y1 in rects:
        rule(b, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layers, fill=True)


def seg_off(b, s, r, layer):
    x0, y0, x1, y1 = s
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = ((x1 - x0) / L * r, (y1 - y0) / L * r) if L else (r, 0)
    rule(b, [(x0 - ux - uy, y0 - uy + ux), (x1 + ux - uy, y1 + uy + ux), (x1 + ux + uy, y1 + uy - ux), (x0 - ux + uy, y0 - uy - ux)], [layer], fill=True)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "_work", "synthetic.kicad_pcb"))
