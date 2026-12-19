#!/usr/bin/env python3
"""Route the SIGNAL copper of the MagicMillipod carrier (rev B.5) with a grid maze router, headless.

One command (from anywhere):
    python3 kicad/route/route_signals.py           # re-runs itself under KiCad's Python if needed

Reads   kicad/route/power_routed.kicad_pcb (power copper routed and locked; never written)
Writes  kicad/magicmillipod.kicad_pcb (beside magicmillipod.kicad_pro / .kicad_dru / .kicad_sch, which are only read)
        kicad/route/signals_*.svg / .png (each copper layer, signal copper only, 3D renders), kicad/route/signals_drc.json

Method (see SIGNALS.md): a Lee/A* maze router on a 0.15875 mm (1.27/8) grid, two layers. The search state is
(cell, layer, heading); a step may turn by 45 degrees at most, so every track runs at a multiple of 45 degrees and no
two segments of a track meet at an acute or right angle. Obstacles are rasterised from the real copper: every
other-net pad, the locked power tracks, vias and zone outlines, the hole keep-outs, the Pico antenna keep-out and the
board edge, each grown by the clearance plus half the moving track (or via) plus a 0.025 mm margin. Costs: B.Cu
steps cost 3x (5x for audio), a via costs 50 cells (7.9 mm), each 45 degree turn 3 cells; soft costs keep tracks off
the thermal spokes of GND pads, out of a 5 mm halo round the UV loop, Q2 and D4 for the audio and button nets, and
off B.Cu under the UV loop. Junctions are only made at pads (no T-junctions). A net that cannot be routed is routed
again with the other signal tracks made passable at a cost; the nets it crosses are ripped up and queued again, and
the crossed cells get a history cost (PathFinder style). After routing the zones are refilled, GND stitching vias
are added where a GND fill island would be lost or a long B.Cu cut splits the plane, and kicad-cli DRC (with
schematic parity) gates the exit code. Starved GND thermals that DRC reports are fixed by protecting two spokes
and re-routing the nets that cut them.
"""
import hashlib
import heapq
import json
import math
import os
import shutil
import subprocess
import sys
import time
from array import array
from fnmatch import fnmatch

KICAD_PY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
try:
    import pcbnew  # noqa: E402
except ImportError:  # plain python3: re-run under KiCad's own interpreter
    if os.path.exists(KICAD_PY) and os.path.realpath(sys.executable) != os.path.realpath(KICAD_PY):
        os.execv(KICAD_PY, [KICAD_PY] + sys.argv)
    sys.exit("pcbnew not importable and KiCad's Python not found at " + KICAD_PY)

HERE = os.path.dirname(os.path.abspath(__file__))     # ROOT/kicad/route
KDIR = os.path.dirname(HERE)                          # ROOT/kicad
ROOT = os.path.dirname(KDIR)
SRC = os.path.join(HERE, "power_routed.kicad_pcb")
OUT = os.path.join(KDIR, "magicmillipod.kicad_pcb")
PRO = os.path.join(KDIR, "magicmillipod.kicad_pro")
DRC_JSON = os.path.join(HERE, "signals_drc.json")
CHECKER = os.path.join(ROOT, "tests", "kicad", "check_board.py")
CLI = shutil.which("kicad-cli") or "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
NOT_MINE = [os.path.join(KDIR, f) for f in ("magicmillipod.kicad_pro", "magicmillipod.kicad_dru",
                                            "magicmillipod.kicad_sch", "fp-lib-table")] + \
           [os.path.join(HERE, "power_routed" + e) for e in (".kicad_pcb", ".kicad_pro", ".kicad_dru")]

F, B = pcbnew.F_Cu, pcbnew.B_Cu
LAYERS = (F, B)
NM = 1e-6
mm = pcbnew.FromMM

# ---------------------------------------------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------------------------------------------
P = 1.27 / 8           # grid pitch, mm: every 1.27 mm multiple (and the Pico's 3.175 + 2.54 n) is a grid line
MARGIN = 0.025         # added to every clearance; covers the 0.02 mm a 45-degree step can cut into a sharp corner
CLR = 0.20             # board minimum clearance (kicad_pro), mm
EDGE = 0.50            # copper to board edge
HOLE_CLR = 0.25        # copper to hole
HOLE_HOLE = 0.50       # hole to hole
COST_B = 3.0           # cost of one B.Cu step relative to F.Cu (5 and 8 were tried: more vias, longer tracks)
COST_B_AUDIO = 5.0     # the same for the audio nets
COST_VIA = 50.0        # one via, in grid steps (about 7.9 mm of F.Cu track)
COST_TURN = 3.0        # one 45-degree turn
COST_SPOKE = 25.0      # per cell inside the keep-clear of a GND pad's thermal spoke
COST_B_UV = 12.0       # per B.Cu cell within 2 mm of UV-loop copper (its return current runs there in the plane)
NOISE_R = 5.0          # halo round the UV loop, Q2 and D4 for the audio and button nets, mm
COST_NOISE = 3.0       # per cell per mm of halo depth
COST_CONFLICT = 40.0   # rip-up search: per cell over another net's track
HIST_STEP = 4.0        # history cost added to a contested cell each time it is contested
HEUR_W = 1.15          # A* heuristic weight (1.0 = exact; a little more is much faster, paths stay near-optimal)
MAX_EXPAND = 1_500_000
# the searches tried for one connection, in turn: (direction, expansion limit, heuristic weight, coarse-guided)
# a "coarse" search steers by a cost-to-go field computed on a 4x coarser grid (hierarchical A*): it knows where
# the walls of power copper are and what a via costs, so it does not flood the wrong side of a wall
COARSE = 4
SEARCHES = (("fwd", 250_000, HEUR_W, False), ("rev", 250_000, HEUR_W, False),
            ("fwd", 400_000, HEUR_W, True), ("rev", 400_000, HEUR_W, True),
            ("fwd", 600_000, 1.35, True), ("rev", 600_000, 1.35, True), ("fwd", MAX_EXPAND, 1.8, True))
SEARCHES_FAR = (("fwd", 300_000, HEUR_W, True), ("rev", 300_000, HEUR_W, True),
                ("fwd", 600_000, 1.35, True), ("rev", 600_000, 1.35, True), ("fwd", MAX_EXPAND, 1.8, True))
DRC_ROUNDS = 8         # fill + stitch + DRC rounds while starved thermal reliefs are being fixed
PROTECT_EXT = (0.0, 3.0, 6.0)   # mm: how far protected spoke corridors reach past the spoke, per escalation
FAR = 20.0             # mm: connections longer than this start with the coarse-guided search
MAX_ROUTES = 600       # total net routings allowed in the rip-up loop
LONG_CUT = 10.0        # a B.Cu run longer than this gets GND stitching vias on both sides
SQ2 = math.sqrt(2.0)
DEBUG = bool(os.environ.get("ROUTE_DEBUG"))
# the problem messages that belong to each gate (for the summary line under RESULT)
GATE_KEYS = {"routing (all nets)": ["unrouted nets"], "DRC + parity": ["DRC gate"], "geometry": ["geometry audit"],
             "locked copper": ["locked copper changed"], "files not mine": ["changed a file"]}

AUDIO = {"AUD_L", "AUD_R", "AUD_MIX", "AMP_IN_A", "AMP_IN_B"}
BUTTONS = {"BTN_EXT", "BTN_IN", "STAFF_EXT", "STAFF_BTN"}
UV_CLASS = {"UV_PSU_P", "UV_LIGHT_P", "UV_LIGHT_N"}      # rev B.5: UV_PSU_RAW merged into VIN_RAW
UV_PWM = {"UV_3V3", "UV_5V", "UV_GATE"}
NOISY_PARTS = ("Q2", "D4")
ALLOWED_DRC = [("courtyards_overlap", {"J2", "J10"}), ("silk_edge_clearance", {"J1B"})]   # rev B.5: J7 is a jack, no MKDS triangle

# 8 headings, 45 degrees apart: E, SE, S, SW, W, NW, N, NE (y grows downwards)
DX = (1, 1, 0, -1, -1, -1, 0, 1)
DY = (0, 1, 1, 1, 0, -1, -1, -1)
STEP = tuple(SQ2 if DX[d] and DY[d] else 1.0 for d in range(8))
NEXT = [(d, (d + 1) % 8, (d - 1) % 8) for d in range(8)] + [tuple(range(8))]   # index 8 = no heading yet


def log(*a):
    print(*a, flush=True)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


# ---------------------------------------------------------------------------------------------------------------
# Rasterising: which grid cells have their centre inside a shape
# ---------------------------------------------------------------------------------------------------------------
class Grid:
    def __init__(self, w_mm, h_mm):
        self.W = int(math.floor(w_mm / P + 1e-9)) + 1
        self.H = int(math.floor(h_mm / P + 1e-9)) + 1
        self.N = self.W * self.H

    def poly_spans(self, ps):
        """Spans (row, c0, c1) of cells whose centres lie inside SHAPE_POLY_SET ps (even-odd per polygon)."""
        W, H = self.W, self.H
        out = []
        for oi in range(ps.OutlineCount()):
            conts = [ps.Outline(oi)] + [ps.Hole(oi, h) for h in range(ps.HoleCount(oi))]
            edges = []
            ymin, ymax = 1e18, -1e18
            for c in conts:
                n = c.PointCount()
                pts = []
                for j in range(n):
                    v = c.CPoint(j)
                    pts.append((v.x * NM, v.y * NM))
                for j in range(n):
                    x1, y1 = pts[j]
                    x2, y2 = pts[j + 1 - n]
                    if y1 == y2:
                        continue
                    edges.append((x1, y1, x2, y2))
                    ymin = min(ymin, y1, y2)
                    ymax = max(ymax, y1, y2)
            if not edges:
                continue
            r0 = max(0, int(math.ceil(ymin / P)))
            r1 = min(H - 1, int(math.floor(ymax / P)))
            for r in range(r0, r1 + 1):
                yc = r * P
                xs = [x1 + (yc - y1) * (x2 - x1) / (y2 - y1) for (x1, y1, x2, y2) in edges if (y1 > yc) != (y2 > yc)]
                if len(xs) < 2:
                    continue
                xs.sort()
                for a in range(0, len(xs) - 1, 2):
                    c0 = max(0, int(math.ceil(xs[a] / P - 1e-9)))
                    c1 = min(W - 1, int(math.floor(xs[a + 1] / P + 1e-9)))
                    if c0 <= c1:
                        out.append((r, c0, c1))
        return out

    def seg_spans(self, x1, y1, x2, y2, R):
        """Cells whose centres are within R of segment (x1,y1)-(x2,y2) (mm)."""
        W, H = self.W, self.H
        out = []
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        L = math.sqrt(L2)
        r0 = max(0, int(math.ceil((min(y1, y2) - R) / P)))
        r1 = min(H - 1, int(math.floor((max(y1, y2) + R) / P)))
        for r in range(r0, r1 + 1):
            yc = r * P
            lo, hi = 1e18, -1e18
            for cx, cy in ((x1, y1), (x2, y2)):
                h = R * R - (yc - cy) ** 2
                if h >= 0:
                    s = math.sqrt(h)
                    lo, hi = min(lo, cx - s), max(hi, cx + s)
            if L2 > 0:
                if dx == 0:
                    t = (yc - y1) * dy / L2
                    if 0 <= t <= 1:
                        lo, hi = min(lo, x1 - R), max(hi, x1 + R)
                elif dy == 0:
                    if abs(yc - y1) <= R:
                        lo, hi = min(lo, min(x1, x2)), max(hi, max(x1, x2))
                else:
                    # projection t in [0, 1]:  (x - x1) dx + (yc - y1) dy in [0, L2]
                    ta = (0 - (yc - y1) * dy) / dx + x1
                    tb = (L2 - (yc - y1) * dy) / dx + x1
                    a1, b1 = min(ta, tb), max(ta, tb)
                    # perpendicular |(x - x1) dy - (yc - y1) dx| <= R L
                    pa = (-R * L + (yc - y1) * dx) / dy + x1
                    pb = (R * L + (yc - y1) * dx) / dy + x1
                    a2, b2 = min(pa, pb), max(pa, pb)
                    a, b = max(a1, a2), min(b1, b2)
                    if a <= b:
                        lo, hi = min(lo, a), max(hi, b)
            if lo <= hi:
                c0 = max(0, int(math.ceil(lo / P - 1e-9)))
                c1 = min(W - 1, int(math.floor(hi / P + 1e-9)))
                if c0 <= c1:
                    out.append((r, c0, c1))
        return out

    def cells(self, spans):
        W = self.W
        for r, c0, c1 in spans:
            b = r * W
            for i in range(b + c0, b + c1 + 1):
                yield i


def mark(arr, spans, nid, W):
    """Merge an obstacle of net nid into an owner array: -1 free, k = only net k may use it, -2 nobody may."""
    if nid == -2:
        for r, c0, c1 in spans:
            b = r * W
            arr[b + c0:b + c1 + 1] = array("i", [-2]) * (c1 - c0 + 1)
        return
    for r, c0, c1 in spans:
        b = r * W
        for i in range(b + c0, b + c1 + 1):
            v = arr[i]
            if v != nid:
                arr[i] = nid if v == -1 else -2


def merge_into(dst, src):
    """dst = merge(dst, src) cell by cell (both owner arrays)."""
    for i, v in enumerate(src):
        if v == -1:
            continue
        d = dst[i]
        if d == -1:
            dst[i] = v
        elif d != v:
            dst[i] = -2


def seg_dist(ax, ay, bx, by, cx, cy, dx, dy):
    """Distance between segments AB and CD (mm)."""
    def pt_seg(px, py, x1, y1, x2, y2):
        vx, vy = x2 - x1, y2 - y1
        l2 = vx * vx + vy * vy
        t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / l2))
        return math.hypot(px - x1 - t * vx, py - y1 - t * vy)

    def cross(ox, oy, px, py, qx, qy):
        return (px - ox) * (qy - oy) - (py - oy) * (qx - ox)
    d1, d2 = cross(ax, ay, bx, by, cx, cy), cross(ax, ay, bx, by, dx, dy)
    d3, d4 = cross(cx, cy, dx, dy, ax, ay), cross(cx, cy, dx, dy, bx, by)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 * d2 != 0 and d3 * d4 != 0:
        return 0.0
    return min(pt_seg(ax, ay, cx, cy, dx, dy), pt_seg(bx, by, cx, cy, dx, dy),
               pt_seg(cx, cy, ax, ay, bx, by), pt_seg(dx, dy, ax, ay, bx, by))


def item_poly(item, layer, grow):
    ps = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(ps, layer, mm(grow), mm(0.005), pcbnew.ERROR_OUTSIDE)
    return ps


def grown(ps, grow):
    s = pcbnew.SHAPE_POLY_SET(ps)
    if grow > 0:
        s.Inflate(mm(grow), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.005))
    elif grow < 0:
        s.Deflate(mm(-grow), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.005))
    return s


def poly_points(ps):
    """All contours of a SHAPE_POLY_SET as lists of (x, y) mm."""
    out = []
    for oi in range(ps.OutlineCount()):
        for c in [ps.Outline(oi)] + [ps.Hole(oi, h) for h in range(ps.HoleCount(oi))]:
            out.append([(c.CPoint(j).x * NM, c.CPoint(j).y * NM) for j in range(c.PointCount())])
    return out


# ---------------------------------------------------------------------------------------------------------------
# The router
# ---------------------------------------------------------------------------------------------------------------
class Router:
    def __init__(self, board):
        self.board = board
        self.gnd_nid = board.FindNet("GND").GetNetCode()
        bb = board.GetBoardEdgesBoundingBox()
        self.bx0, self.by0 = bb.GetX() * NM, bb.GetY() * NM
        self.bx1, self.by1 = bb.GetRight() * NM, bb.GetBottom() * NM
        self.g = Grid(self.bx1, self.by1)
        W, N = self.g.W, self.g.N
        self.W, self.N = W, N
        self.classes = self.read_classes()
        self.nets = {}           # name -> dict(nid, pads, width, via, sens)
        self.pads = []           # every pad record
        self.read_pads()
        # owner arrays: static (pads, locked copper, keep-outs, edge), dynamic (routed signal copper), combined
        self.Ts = [array("i", [-1]) * N for _ in LAYERS]
        self.Vs = array("i", [-1]) * N
        self.cost = [array("f", [0.0]) * N for _ in LAYERS]
        self.vcost = array("f", [0.0]) * N
        self.noise = array("f", [0.0]) * N
        self.hist = [array("f", [0.0]) * N for _ in LAYERS]
        self.routes = {}         # net name -> {"segs": [(layer, x1, y1, x2, y2)], "vias": [(x, y)]}
        self.spoke_info = []     # (pad record, layer index, [spoke segments])
        self.protected = {}      # (ref, num, layer index) -> how many times its spokes were protected
        self.prot_cells = set()  # (layer index, cell) hard-blocked by protect_spokes
        self.failed = {}
        self.pwm_cost = None
        self.audio_halo = None
        self.audio_dirty = True

    # ----- inputs -----
    def read_classes(self):
        with open(PRO) as f:
            pro = json.load(f)
        ns = pro["net_settings"]
        cls = {c["name"]: c for c in ns["classes"]}
        pats = [(p["pattern"], p["netclass"]) for p in ns.get("netclass_patterns", [])]
        self._pats = pats
        return cls

    def net_class(self, name):
        for pat, c in self._pats:
            if fnmatch(name, pat):
                return self.classes[c]
        return self.classes["Default"]

    def read_pads(self):
        b = self.board
        for fp in b.GetFootprints():
            for p in fp.Pads():
                rec = {"ref": fp.GetReference(), "num": p.GetNumber(), "pad": p, "net": p.GetNetname(),
                       "code": p.GetNetCode(), "x": p.GetPosition().x * NM, "y": p.GetPosition().y * NM,
                       "layers": [li for li, L in enumerate(LAYERS) if p.IsOnLayer(L)],
                       "npth": p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH,
                       "drill": max(p.GetDrillSize().x, p.GetDrillSize().y) * NM}
                self.pads.append(rec)

    def choose_nets(self):
        """Signal nets: >= 2 pads and no copper yet (everything the power router left)."""
        b = self.board
        has_copper = {t.GetNetname() for t in b.GetTracks()}
        has_copper |= {z.GetNetname() for z in b.Zones() if not z.GetIsRuleArea()}
        by_net = {}
        for rec in self.pads:
            if rec["net"] and not rec["net"].startswith("unconnected-"):
                by_net.setdefault(rec["net"], []).append(rec)
        for name, pads in sorted(by_net.items()):
            if len(pads) < 2 or name in has_copper:
                continue
            c = self.net_class(name)
            self.nets[name] = {"name": name, "nid": pads[0]["code"], "pads": pads, "width": c["track_width"],
                               "via": (c["via_diameter"], c["via_drill"]), "clr": max(CLR, c["clearance"]),
                               "cls": c["name"], "sens": name in AUDIO or name in BUTTONS, "audio": name in AUDIO}
        widths = {(n["width"], n["via"], n["clr"]) for n in self.nets.values()}
        if len(widths) != 1:
            sys.exit("route_signals: the signal nets use more than one width/via/clearance set: %s" % widths)
        self.hw = self.nets[next(iter(self.nets))]["width"] / 2
        self.vr = self.nets[next(iter(self.nets))]["via"][0] / 2
        self.vdrill = self.nets[next(iter(self.nets))]["via"][1]
        self.clr = self.nets[next(iter(self.nets))]["clr"]
        hw, vr, c, m = self.hw, self.vr, self.clr, MARGIN
        self.R_TT = hw + c + hw + m       # track centre to track centre
        self.R_TV = hw + c + vr + m       # track centre to via centre
        self.R_VV = max(vr + c + vr, self.vdrill + HOLE_HOLE) + m
        for name, n in self.nets.items():
            for rec in n["pads"]:
                rec["term"] = {}
                for li in rec["layers"]:
                    ps = item_poly(rec["pad"], LAYERS[li], 0.0)
                    inner = grown(ps, -(hw + 0.01))
                    rec["term"][li] = set(self.g.cells(self.g.poly_spans(inner)))
                    if not rec["term"][li]:   # pad too small for a deflated region: its centre cell only
                        rec["term"][li] = {self.cell_of(rec["x"], rec["y"])}
        return self.nets

    def cell_of(self, x, y):
        return int(round(y / P)) * self.W + int(round(x / P))

    def xy(self, i):
        y, x = divmod(i, self.W)
        return x * P, y * P

    # ----- static obstacles -----
    def build_static(self):
        b, g, W = self.board, self.g, self.W
        hw, vr, m = self.hw, self.vr, MARGIN
        t0 = time.time()
        for rec in self.pads:
            p = rec["pad"]
            nid = rec["code"] if rec["code"] > 0 else -2
            if rec["npth"] or not rec["layers"]:
                hole = pcbnew.SHAPE_POLY_SET()
                # NPTH: no copper, only the hole
                d = rec["drill"]
                for li in range(2):
                    mark(self.Ts[li], g.seg_spans(rec["x"], rec["y"], rec["x"], rec["y"],
                                                  d / 2 + HOLE_CLR + hw + m), -2, W)
                mark(self.Vs, g.seg_spans(rec["x"], rec["y"], rec["x"], rec["y"],
                                          d / 2 + max(HOLE_CLR + vr, HOLE_HOLE + self.vdrill / 2) + m), -2, W)
                continue
            for li in rec["layers"]:
                L = LAYERS[li]
                c = max(self.clr, p.GetOwnClearance(L) * NM)
                mark(self.Ts[li], g.poly_spans(item_poly(p, L, c + hw + m)), nid, W)
            L = LAYERS[rec["layers"][0]]
            c = max(self.clr, p.GetOwnClearance(L) * NM)
            mark(self.Vs, g.poly_spans(item_poly(p, L, c + vr + m)), -2, W)   # no via in or next to any pad
        t1 = time.time()
        for t in b.GetTracks():
            code = t.GetNetCode()
            if t.Type() == pcbnew.PCB_VIA_T:
                r = t.GetWidth(F) * NM / 2
                x, y = t.GetPosition().x * NM, t.GetPosition().y * NM
                for li in range(2):
                    mark(self.Ts[li], g.seg_spans(x, y, x, y, r + self.clr + hw + m), code, W)
                mark(self.Vs, g.seg_spans(x, y, x, y, max(r + self.clr + vr, t.GetDrillValue() * NM / 2 +
                                                           HOLE_HOLE + self.vdrill / 2) + m), code, W)
            else:
                li = LAYERS.index(t.GetLayer())
                w2 = t.GetWidth() * NM / 2
                sx, sy, ex, ey = t.GetStart().x * NM, t.GetStart().y * NM, t.GetEnd().x * NM, t.GetEnd().y * NM
                mark(self.Ts[li], g.seg_spans(sx, sy, ex, ey, w2 + self.clr + hw + m), code, W)
                mark(self.Vs, g.seg_spans(sx, sy, ex, ey, w2 + self.clr + vr + m), code, W)
        t2 = time.time()
        zones = list(b.Zones())
        for fp in b.GetFootprints():
            zones += list(fp.Zones())
        for z in zones:
            if z.GetIsRuleArea():
                for li, L in enumerate(LAYERS):
                    if not z.GetLayerSet().Contains(L):
                        continue
                    if z.GetDoNotAllowTracks():
                        mark(self.Ts[li], g.poly_spans(grown(z.Outline(), hw + m + 0.02)), -2, W)
                    if z.GetDoNotAllowVias():
                        mark(self.Vs, g.poly_spans(grown(z.Outline(), vr + m + 0.02)), -2, W)
            elif z.GetNetname() != "GND":
                # power zone (locked): keep off its whole outline so its fill cannot change
                c = max(self.clr, (z.GetLocalClearance() or 0) * NM)
                for li, L in enumerate(LAYERS):
                    if z.GetLayerSet().Contains(L):
                        mark(self.Ts[li], g.poly_spans(grown(z.Outline(), c + hw + m)), z.GetNetCode(), W)
                        mark(self.Vs, g.poly_spans(grown(z.Outline(), c + vr + m)), z.GetNetCode(), W)
        t3 = time.time()
        # board edge: a rounded rectangle; block cells closer than EDGE + half width to it
        rad = 2.0
        cxm, cym = (self.bx0 + self.bx1) / 2, (self.by0 + self.by1) / 2
        hx, hy = (self.bx1 - self.bx0) / 2 - rad, (self.by1 - self.by0) / 2 - rad
        band = EDGE + vr + m + rad + 0.5
        nb = int(band / P) + 2
        for li_arr, lim in ((self.Ts[0], EDGE + hw + m), (self.Ts[1], EDGE + hw + m), (self.Vs, EDGE + vr + m)):
            for r in range(self.g.H):
                y = r * P
                if nb <= r < self.g.H - nb:
                    cols = list(range(0, nb)) + list(range(W - nb, W))
                else:
                    cols = range(W)
                for c in cols:
                    x = c * P
                    qx, qy = abs(x - cxm) - hx, abs(y - cym) - hy
                    sdf = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - rad
                    if -sdf < lim:
                        li_arr[r * W + c] = -2
        log("  static obstacles: pads %.1fs, locked tracks %.1fs, zones/keep-outs %.1fs, edge %.1fs" %
            (t1 - t0, t2 - t1, t3 - t2, time.time() - t3))

    # ----- soft costs -----
    def build_costs(self):
        b, g, W = self.board, self.g, self.W
        hw = self.hw
        gnd = [z for z in b.Zones() if z.GetNetname() == "GND" and not z.GetIsRuleArea()]
        gap = max(z.GetThermalReliefGap() for z in gnd) * NM
        spoke_w = max(z.GetThermalReliefSpokeWidth() for z in gnd) * NM
        zclr = max((z.GetLocalClearance() or 0) * NM for z in gnd)
        zone_conn = gnd[0].GetPadConnection()
        self.spoke_R = spoke_w / 2 + zclr + hw
        n_sp = 0
        for rec in self.pads:
            if rec["net"] != "GND" or rec["npth"]:
                continue
            p = rec["pad"]
            conn = p.GetLocalZoneConnection()
            if conn == pcbnew.ZONE_CONNECTION_INHERITED:
                conn = zone_conn
            if conn not in (pcbnew.ZONE_CONNECTION_THERMAL, pcbnew.ZONE_CONNECTION_THT_THERMAL):
                continue
            ang0 = p.GetThermalSpokeAngleDegrees() + p.GetOrientationDegrees()
            for li in rec["layers"]:
                L = LAYERS[li]
                pts = poly_points(item_poly(p, L, 0.0))[0]
                spokes = []
                for k in range(4):
                    a = math.radians(ang0 + 90 * k)
                    ux, uy = math.cos(a), math.sin(a)     # y down
                    rb = self.ray_exit(rec["x"], rec["y"], ux, uy, pts)
                    s0 = (rec["x"] + ux * rb, rec["y"] + uy * rb)
                    s1 = (rec["x"] + ux * (rb + gap + 0.30), rec["y"] + uy * (rb + gap + 0.30))
                    spokes.append((s0, s1))
                    for i in g.cells(g.seg_spans(s0[0], s0[1], s1[0], s1[1], self.spoke_R)):
                        self.cost[li][i] += COST_SPOKE
                    for i in g.cells(g.seg_spans(s0[0], s0[1], s1[0], s1[1], self.spoke_R + self.vr - hw)):
                        self.vcost[i] += COST_SPOKE * 4
                    n_sp += 1
                self.spoke_info.append((rec, li, spokes))
        # copper of the UV loop and of Q2 / D4: halo for audio and buttons; B.Cu under the loop is dear
        polys = []
        for t in b.GetTracks():
            if t.GetNetname() in UV_CLASS:
                polys.append(item_poly(t, t.GetLayer() if t.Type() != pcbnew.PCB_VIA_T else F, 0.0))
        for z in b.Zones():
            if not z.GetIsRuleArea() and z.GetNetname() in UV_CLASS:
                polys.append(pcbnew.SHAPE_POLY_SET(z.Outline()))
        for rec in self.pads:
            if rec["net"] in UV_CLASS or rec["ref"] in NOISY_PARTS:
                polys.append(item_poly(rec["pad"], LAYERS[rec["layers"][0]], 0.0))
        self.noise_polys = polys
        for ring in range(1, int(NOISE_R) + 1):
            val = COST_NOISE * (NOISE_R + 1 - ring)
            seen = set()
            for ps in polys:
                for i in g.cells(g.poly_spans(grown(ps, ring))):
                    if i not in seen:
                        seen.add(i)
                        if self.noise[i] < val:
                            self.noise[i] = val
        seen = set()
        for ps in polys:
            for i in g.cells(g.poly_spans(grown(ps, 2.0))):
                if i not in seen:
                    seen.add(i)
                    self.cost[1][i] += COST_B_UV
        log("  soft costs: %d GND thermal spokes kept clear, UV halo %.0f mm" % (n_sp, NOISE_R))

    @staticmethod
    def ray_exit(x, y, ux, uy, pts):
        """Distance from (x, y) along (ux, uy) to the last crossing of the polygon outline pts."""
        best = 0.0
        n = len(pts)
        for j in range(n):
            ax, ay = pts[j]
            bx, by = pts[j + 1 - n]
            ex, ey = bx - ax, by - ay
            den = ux * ey - uy * ex
            if abs(den) < 1e-12:
                continue
            t = ((ax - x) * ey - (ay - y) * ex) / den
            s = ((ax - x) * uy - (ay - y) * ux) / den
            if t >= 0 and 0 <= s <= 1:
                best = max(best, t)
        return best

    # ----- dynamic copper -----
    def raster_route(self, geo):
        """Spans of a route for the track arrays (per layer) and the via array."""
        g = self.g
        t = ([], [])
        v = []
        for li, x1, y1, x2, y2 in geo["segs"]:
            t[li].extend(g.seg_spans(x1, y1, x2, y2, self.R_TT))
            v.extend(g.seg_spans(x1, y1, x2, y2, self.R_TV))
        for x, y in geo["vias"]:
            for li in range(2):
                t[li].extend(g.seg_spans(x, y, x, y, self.R_TV))
            v.extend(g.seg_spans(x, y, x, y, self.R_VV))
        return t, v

    def rebuild_dynamic(self):
        W = self.W
        self.Td = [array("i", [-1]) * self.N for _ in LAYERS]
        self.Vd = array("i", [-1]) * self.N
        for name, geo in self.routes.items():
            nid = self.nets[name]["nid"]
            t, v = self.raster_route(geo)
            for li in range(2):
                mark(self.Td[li], t[li], nid, W)
            mark(self.Vd, v, nid, W)
        self.Tc = [array("i", self.Ts[li]) for li in range(2)]
        self.Vc = array("i", self.Vs)
        for li in range(2):
            merge_into(self.Tc[li], self.Td[li])
        merge_into(self.Vc, self.Vd)
        self.Copen, self.Cvia = self.coarse_of(self.Tc, self.Vc)

    def commit(self, name, geo):
        W, Q, Wc = self.W, COARSE, self.Wc
        nid = self.nets[name]["nid"]
        self.routes[name] = geo
        t, v = self.raster_route(geo)
        for li in range(2):
            mark(self.Td[li], t[li], nid, W)
            mark(self.Tc[li], t[li], nid, W)
        mark(self.Vd, v, nid, W)
        mark(self.Vc, v, nid, W)
        # the coarse cells under the new copper may have closed
        for arr, co, spans in ((self.Tc[0], self.Copen[0], t[0]), (self.Tc[1], self.Copen[1], t[1]),
                               (self.Vc, self.Cvia, v)):
            touched = set()
            for r, c0, c1 in spans:
                cy = r // Q
                for cx in range(c0 // Q, c1 // Q + 1):
                    touched.add((cy, cx))
            for cy, cx in touched:
                k = cy * Wc + cx
                if co[k]:
                    co[k] = self.coarse_cell_open(arr, cy, cx)

    def coarse_of(self, tarrs, varr):
        """Coarse open flags (COARSE x COARSE fine cells): open on a layer if any of its fine cells is free;
        open for a via if any fine cell may take one."""
        Q, W, H, Wc = COARSE, self.W, self.g.H, self.Wc
        out = []
        for arr in list(tarrs) + [varr]:
            co = bytearray(Wc * self.Hc)
            for r in range(H):
                base = r * W
                cb = (r // Q) * Wc
                for cx in range(Wc):
                    if co[cb + cx]:
                        continue
                    a = base + cx * Q
                    if -1 in arr[a:min(base + W, a + Q)]:
                        co[cb + cx] = 1
            out.append(co)
        return out[:2], out[2]

    def coarse_cell_open(self, arr, cy, cx):
        Q, W, H = COARSE, self.W, self.g.H
        for r in range(cy * Q, min(H, cy * Q + Q)):
            a = r * W + cx * Q
            if -1 in arr[a:r * W + min(W, cx * Q + Q)]:
                return 1
        return 0

    def rip(self, names):
        for n in names:
            self.routes.pop(n, None)
        self.rebuild_dynamic()

    # ----- search -----
    def astar(self, net, srcs, tgt_pads, xblk, xvblk, soft, limit=MAX_EXPAND, weight=HEUR_W, coarse=False):
        """srcs: list of (cell, layer index, start cost); tgt_pads: pads any of which ends the search.
        Returns a list of (cell, layer) or None; self.last_status is 'found', 'exhausted' or 'limit'."""
        W = self.W
        nid = net["nid"]
        if soft:
            A = self.Ts
            AV = self.Vs
            D = self.Td
            DV = self.Vd
        else:
            A = self.Tc
            AV = self.Vc
            D = DV = None
        A0, A1 = A
        C0, C1 = self.cost
        H0, H1 = self.hist
        CV = self.vcost
        NZ = self.noise if net["sens"] else (self.pwm_cost if net["name"] in UV_PWM else self.audio_halo)
        costb = COST_B_AUDIO if net["audio"] else COST_B
        via_c = COST_VIA
        stepc = ([STEP[d] for d in range(8)], [STEP[d] * costb for d in range(8)])
        offs = [DX[d] + DY[d] * W for d in range(8)]
        tgt = {}
        boxes = []
        for tp in tgt_pads:
            tx0 = ty0 = 10 ** 9
            tx1 = ty1 = -1
            cx, cy = tp["x"], tp["y"]
            for li, cells in tp["term"].items():
                for i in cells:
                    x, y = i % W, i // W
                    tgt[(i << 1) | li] = math.hypot(x * P - cx, y * P - cy) / P
                    tx0, tx1, ty0, ty1 = min(tx0, x), max(tx1, x), min(ty0, y), max(ty1, y)
            boxes.append((tx0, ty0, tx1, ty1))
        hwt = weight
        tx0, ty0, tx1, ty1 = boxes[0]

        def heur1(i, li):
            x, y = i % W, i // W
            ddx = tx0 - x if x < tx0 else (x - tx1 if x > tx1 else 0)
            ddy = ty0 - y if y < ty0 else (y - ty1 if y > ty1 else 0)
            if ddx > ddy:
                return (ddx + 0.41421356 * ddy) * hwt
            return (ddy + 0.41421356 * ddx) * hwt

        def heurn(i, li):
            x, y = i % W, i // W
            best = 1e18
            for bx0, by0, bx1, by1 in boxes:
                ddx = bx0 - x if x < bx0 else (x - bx1 if x > bx1 else 0)
                ddy = by0 - y if y < by0 else (y - by1 if y > by1 else 0)
                h = ddx + 0.41421356 * ddy if ddx > ddy else ddy + 0.41421356 * ddx
                if h < best:
                    best = h
            return best * hwt
        heur = heur1 if len(boxes) == 1 else heurn
        if coarse:
            Dc = self.coarse_field(net, tgt_pads, tgt, soft)
            Q, Wc = COARSE, self.Wc
            slack = 2 * COARSE
            plain = heur

            def heur(i, li):
                y, x = divmod(i, W)
                dv = Dc[((y // Q) * Wc + x // Q) * 2 + li]
                if dv >= 1e17:
                    return plain(i, li)
                return (dv - slack if dv > slack else 0.0) * hwt

        gbest = {}
        parent = {}
        heap = []
        for i, li, c0 in srcs:
            s = (((i << 1) | li) * 9) + 8
            if c0 < gbest.get(s, 1e18):
                gbest[s] = c0
                parent[s] = -1
                heap.append((c0 + heur(i, li), c0, s))
        heapq.heapify(heap)
        goal_g = 1e18
        goal_s = None
        expanded = 0
        status = "exhausted"
        hpush, hpop = heapq.heappush, heapq.heappop
        self.dbg_hist = {}
        closed = set()            # weighted search: a state is expanded once (no re-opening)
        while heap:
            f, gc, s = hpop(heap)
            if f >= goal_g:
                break
            if gc > gbest.get(s, 1e18) or s in closed:
                continue
            closed.add(s)
            expanded += 1
            if expanded > limit:
                status = "limit"
                break
            if DEBUG:
                kk = (s // 9) >> 1
                bin_ = ((kk % W) * P // 5, (kk // W) * P // 5, (s // 9) & 1)
                self.dbg_hist[bin_] = self.dbg_hist.get(bin_, 0) + 1
            d = s % 9
            key = s // 9
            li = key & 1
            i = key >> 1
            ec = tgt.get(key)
            if ec is not None and gc + ec < goal_g:
                goal_g = gc + ec
                goal_s = s
                continue
            if li == 0:
                Al, Cl, Hl, Dl = A0, C0, H0, (D[0] if D else None)
            else:
                Al, Cl, Hl, Dl = A1, C1, H1, (D[1] if D else None)
            sc = stepc[li]
            for nd in NEXT[d]:
                j = i + offs[nd]
                o = Al[j]
                if o != -1 and o != nid:
                    continue
                k2 = (j << 1) | li
                if k2 in xblk:
                    continue
                ng = gc + sc[nd] + Cl[j] + Hl[j]
                if nd != d and d != 8:
                    ng += COST_TURN
                if NZ is not None:
                    ng += NZ[j]
                if Dl is not None:
                    o2 = Dl[j]
                    if o2 != -1 and o2 != nid:
                        ng += COST_CONFLICT
                s2 = k2 * 9 + nd
                if ng < gbest.get(s2, 1e18):
                    gbest[s2] = ng
                    parent[s2] = s
                    hpush(heap, (ng + heur(j, li), ng, s2))
            # via: change layer here
            o = AV[i]
            if (o == -1 or o == nid) and i not in xvblk:
                ng = gc + via_c + CV[i]
                if DV is not None:
                    o2 = DV[i]
                    if o2 != -1 and o2 != nid:
                        ng += COST_CONFLICT * 4
                k2 = (i << 1) | (1 - li)
                if k2 not in xblk:
                    o3 = (A1 if li == 0 else A0)[i]
                    if o3 == -1 or o3 == nid:
                        s2 = k2 * 9 + 8
                        if ng < gbest.get(s2, 1e18):
                            gbest[s2] = ng
                            parent[s2] = s
                            hpush(heap, (ng + heur(i, 1 - li), ng, s2))
        self.last_expanded = expanded
        self.last_cost = goal_g
        if goal_s is None:
            self.last_status = status
            return None
        self.last_status = "found"
        path = []
        s = goal_s
        while s != -1:
            key = s // 9
            path.append((key >> 1, key & 1))
            s = parent[s]
        path.reverse()
        return path

    def build_coarse(self):
        """Coarse grid sizes and the static-only coarse flags (used by the rip-up searches)."""
        Q = COARSE
        self.Wc, self.Hc = (self.W + Q - 1) // Q, (self.g.H + Q - 1) // Q
        self.CopenS, self.CviaS = self.coarse_of(self.Ts, self.Vs)
        # the cheapest soft cost (spoke corridors, B.Cu under the UV loop) inside each coarse cell
        W, H, Wc = self.W, self.g.H, self.Wc
        self.Cmin = []
        for li in range(2):
            arr = self.cost[li]
            cm = array("f", [1e9]) * (Wc * self.Hc)
            for r in range(H):
                base = r * W
                cb = (r // Q) * Wc
                for cx in range(Wc):
                    a = base + cx * Q
                    m = min(arr[a:min(base + W, a + Q)])
                    if m < cm[cb + cx]:
                        cm[cb + cx] = m
            self.Cmin.append(cm)

    def coarse_field(self, net, tgt_pads, tgt, soft):
        """Dijkstra from the target pads over the coarse grid: a lower-bound-like cost to go, per coarse cell
        and layer (index (cy * Wc + cx) * 2 + layer)."""
        Q, W, Wc, Hc = COARSE, self.W, self.Wc, self.Hc
        costb = COST_B_AUDIO if net["audio"] else COST_B
        INF = 1e18
        D = array("d", [INF]) * (Wc * Hc * 2)
        heap = []
        for key in tgt:
            i, li = key >> 1, key & 1
            y, x = divmod(i, W)
            c = ((y // Q) * Wc + x // Q) * 2 + li
            if D[c] > 0:
                D[c] = 0.0
                heap.append((0.0, c))
        heapq.heapify(heap)
        steps = []
        for d in range(8):
            steps.append((DX[d] + DY[d] * Wc, DX[d], DY[d], Q * STEP[d]))
        Co0, Co1 = self.CopenS if soft else self.Copen
        Cv = self.CviaS if soft else self.Cvia
        # the net's own pads and tracks are open to it
        Co0, Co1, Cv = bytearray(Co0), bytearray(Co1), bytearray(Cv)
        own = set()
        for rec in net["pads"]:
            for li, cells in rec["term"].items():
                for i in cells:
                    y, x = divmod(i, W)
                    own.add((y // Q) * Wc + x // Q)
        for li, x1, y1, x2, y2 in self.routes.get(net["name"], {"segs": []})["segs"]:
            n = max(1, int(math.hypot(x2 - x1, y2 - y1) / (P * Q)) * 2)
            for k in range(n + 1):
                x, y = x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n
                own.add(int(y / P + 0.5) // Q * Wc + int(x / P + 0.5) // Q)
        for c in own:
            Co0[c] = Co1[c] = Cv[c] = 1
        Cm0, Cm1 = self.Cmin
        while heap:
            dist, c = heapq.heappop(heap)
            if dist > D[c]:
                continue
            li = c & 1
            cc = c >> 1
            cy, cx = divmod(cc, Wc)
            co = Co0 if li == 0 else Co1
            cm = Cm0 if li == 0 else Cm1
            mult = 1.0 if li == 0 else costb
            for off, dx, dy, ln in steps:
                nx, ny = cx + dx, cy + dy
                if nx < 0 or ny < 0 or nx >= Wc or ny >= Hc:
                    continue
                n2 = cc + off
                if not co[n2]:
                    continue
                nd = dist + ln * mult + Q * cm[n2]
                k = n2 * 2 + li
                if nd < D[k]:
                    D[k] = nd
                    heapq.heappush(heap, (nd, k))
            if Cv[cc]:
                k = cc * 2 + (1 - li)
                nd = dist + COST_VIA
                if nd < D[k]:
                    D[k] = nd
                    heapq.heappush(heap, (nd, k))
        return D

    def path_geo(self, path):
        """Grid path -> segments (layer, x1, y1, x2, y2) and vias (x, y), collinear steps merged."""
        segs, vias = [], []
        W = self.W
        if len(path) < 2:
            return segs, vias
        start = path[0]
        prev = path[0]
        pdir = None
        for cur in path[1:]:
            if cur[0] == prev[0]:        # layer change
                if start != prev:
                    segs.append((start[1],) + self.xy(start[0]) + self.xy(prev[0]))
                vias.append(self.xy(cur[0]))
                start = cur
                pdir = None
            else:
                y0, x0 = divmod(prev[0], W)
                y1, x1 = divmod(cur[0], W)
                dirn = (x1 - x0, y1 - y0)
                if pdir is not None and dirn != pdir:
                    segs.append((start[1],) + self.xy(start[0]) + self.xy(prev[0]))
                    start = prev
                pdir = dirn
            prev = cur
        if start[0] != prev[0]:
            segs.append((start[1],) + self.xy(start[0]) + self.xy(prev[0]))
        return segs, vias

    def own_blocks(self, name, geo, allowed_pads):
        """Cells this net's own committed copper blocks for its next connection (no T-junctions, no overlaps),
        minus the inside of the pads the next connection may start or end in."""
        g = self.g
        xblk, xvblk = set(), set()
        for li, x1, y1, x2, y2 in geo["segs"]:
            for i in g.cells(g.seg_spans(x1, y1, x2, y2, self.R_TT)):
                xblk.add((i << 1) | li)
            for i in g.cells(g.seg_spans(x1, y1, x2, y2, self.R_TV)):
                xvblk.add(i)
        for x, y in geo["vias"]:
            for li in range(2):
                for i in g.cells(g.seg_spans(x, y, x, y, self.R_TV)):
                    xblk.add((i << 1) | li)
            for i in g.cells(g.seg_spans(x, y, x, y, self.R_VV)):
                xvblk.add(i)
        for rec in allowed_pads:
            for li, cells in rec["term"].items():
                for i in cells:
                    xblk.discard((i << 1) | li)
        return xblk, xvblk

    def route_net(self, name, soft=False):
        """Connect every pad of the net: Prim-style, each new pad joined to the nearest already-joined pad.
        Returns (geo, None) or (None, (failed pad, tree)) ."""
        net = self.nets[name]
        pads = net["pads"]
        # start from the pad nearest the others' centroid ... use the first pad of the cheapest MST edge
        tree = [pads[0]]
        rest = pads[1:]
        geo = {"segs": [], "vias": []}
        while rest:
            # nearest remaining pad to the tree (straight-line)
            best = None
            for r in rest:
                d = min(math.hypot(r["x"] - t["x"], r["y"] - t["y"]) for t in tree)
                if best is None or d < best[0]:
                    best = (d, r)
            target = best[1]
            others = [r for r in rest if r is not target]
            xblk, xvblk = self.own_blocks(name, geo, tree + [target])
            for r in others:                      # never run over a pad of this net that is not joined yet
                for li, cells in r["term"].items():
                    for i in cells:
                        xblk.add((i << 1) | li)
                for i in self.g.cells(self.g.poly_spans(item_poly(r["pad"], LAYERS[r["layers"][0]],
                                                                  self.hw + self.clr))):
                    for li in r["layers"]:
                        xblk.add((i << 1) | li)
            def terms(pads_):
                out = []
                for t in pads_:
                    for li, cells in t["term"].items():
                        for i in cells:
                            x, y = self.xy(i)
                            out.append((i, li, math.hypot(x - t["x"], y - t["y"]) / P))
                return out
            # forward (tree -> new pad), then backward (new pad -> tree): a search that starts on the open side
            # of a wall floods that side before it pays for the crossing, so the other direction is often far
            # cheaper; last a long forward search
            path = None
            exhausted = 0
            far = min(math.hypot(target["x"] - t["x"], target["y"] - t["y"]) for t in tree) > FAR
            for direction, limit, wgt, crs in (SEARCHES_FAR if far else SEARCHES):
                t_a = time.time()
                if direction == "fwd":
                    path = self.astar(net, terms(tree), [target], xblk, xvblk, soft, limit, wgt, crs)
                else:
                    path = self.astar(net, terms([target]), tree, xblk, xvblk, soft, limit, wgt, crs)
                    if path is not None:
                        path.reverse()
                if DEBUG:
                    log("      %s %s->%s.%s %s w%.2f coarse=%s: %s, %d expanded, %.1fs" % (
                        name, direction, target["ref"], target["num"], "soft" if soft else "hard", wgt, crs,
                        self.last_status, self.last_expanded, time.time() - t_a))
                    top = sorted(self.dbg_hist.items(), key=lambda kv: -kv[1])[:6]
                    log("        busiest 5 mm bins (x0, y0, layer: count): " + ", ".join(
                        "(%d,%d,%d):%d" % (k[0] * 5, k[1] * 5, k[2], v) for k, v in top))
                if path is not None:
                    break
                if self.last_status == "exhausted":
                    exhausted += 1
                    if exhausted >= 1:
                        break
            if path is None:
                return None, (target, tree, geo)
            segs, vias = self.path_geo(path)
            geo["segs"] += segs
            geo["vias"] += vias
            tree.append(target)
            rest = others
        return geo, None

    def conflicts(self, name, geo):
        """Committed nets whose copper is too close to geo."""
        hits = set()
        m = MARGIN * 0.5
        for other, og in self.routes.items():
            if other == name:
                continue
            found = False
            for la, ax, ay, bx, by in geo["segs"]:
                for lb, cx, cy, dx, dy in og["segs"]:
                    if la == lb and seg_dist(ax, ay, bx, by, cx, cy, dx, dy) < self.R_TT - m:
                        found = True
                        break
                if found:
                    break
                for vx, vy in og["vias"]:
                    if seg_dist(ax, ay, bx, by, vx, vy, vx, vy) < self.R_TV - m:
                        found = True
                        break
                if found:
                    break
            if not found:
                for vx, vy in geo["vias"]:
                    for lb, cx, cy, dx, dy in og["segs"]:
                        if seg_dist(vx, vy, vx, vy, cx, cy, dx, dy) < self.R_TV - m:
                            found = True
                            break
                    if found:
                        break
                    for wx, wy in og["vias"]:
                        if math.hypot(vx - wx, vy - wy) < self.R_VV - m:
                            found = True
                            break
                    if found:
                        break
            if found:
                hits.add(other)
        return hits

    def run(self, order):
        queue = list(order)
        attempts = {}
        total = 0
        self.rebuild_dynamic()
        while queue:
            name = queue.pop(0)
            if name in self.routes:
                continue
            total += 1
            if total > MAX_ROUTES:
                self.failed[name] = "rip-up budget used up"
                continue
            attempts[name] = attempts.get(name, 0) + 1
            t0 = time.time()
            self.prep(name)
            geo, fail = self.route_net(name)
            if geo is not None:
                self.commit(name, geo)
                if name in AUDIO:
                    self.audio_dirty = True
                log("  %-11s routed  (%d segs, %d vias, %.1fs, %d expanded)" %
                    (name, len(geo["segs"]), len(geo["vias"]), time.time() - t0, self.last_expanded))
                continue
            # rip-up: route again with other signal copper passable at a cost; rip what it crosses
            geo2, fail2 = self.route_net(name, soft=True)
            if geo2 is None:
                self.failed[name] = "no path even through other signal tracks (pad %s.%s)" % (
                    fail2[0]["ref"], fail2[0]["num"])
                log("  %-11s FAILED: %s" % (name, self.failed[name]))
                continue
            victims = self.conflicts(name, geo2)
            self.add_history_soft(geo2, name)
            log("  %-11s blocked; ripping up %s" % (name, ", ".join(sorted(victims)) or "(nothing?)"))
            if not victims or attempts[name] > 12:
                self.failed[name] = "could not clear a path (attempt %d)" % attempts[name]
                continue
            self.rip(victims)
            queue.insert(0, name)
            for v in sorted(victims):
                if v not in queue:
                    queue.append(v)
        return not self.failed

    def prep(self, name):
        """The net-dependent soft costs, brought up to date before a net is routed."""
        if name in UV_PWM:
            self.build_pwm_cost()
        elif name not in AUDIO and name not in BUTTONS and self.audio_dirty:
            self.build_audio_halo()

    def build_audio_halo(self):
        """For every other non-audio net: a 3 mm halo round the audio copper (pads and audio tracks)."""
        self.audio_halo = self.halo(AUDIO, ((1.0, 4.0), (2.0, 2.0), (3.0, 1.0)))
        self.audio_dirty = False

    def build_pwm_cost(self):
        """For the UV PWM logic nets (UV_3V3, UV_5V, UV_GATE): a 5 mm halo round the button and audio copper
        (pads and the tracks routed so far), so the switching edges keep off those inputs."""
        self.pwm_cost = self.halo(AUDIO | BUTTONS, ((1.0, 8.0), (2.0, 5.0), (3.0, 3.0), (4.0, 2.0), (5.0, 1.0)))

    def halo(self, names, rings):
        g = self.g
        arr = array("f", [0.0]) * self.N
        for name in sorted(names):
            if name not in self.nets:
                continue
            for R, val in rings:
                cells = set()
                for rec in self.nets[name]["pads"]:
                    cells.update(g.cells(g.poly_spans(item_poly(rec["pad"], LAYERS[rec["layers"][0]], R))))
                for li, x1, y1, x2, y2 in self.routes.get(name, {"segs": []})["segs"]:
                    cells.update(g.cells(g.seg_spans(x1, y1, x2, y2, R + self.hw)))
                for i in cells:
                    if arr[i] < val:
                        arr[i] = val
        return arr

    def add_history_soft(self, geo, name):
        g = self.g
        nid = self.nets[name]["nid"]
        for li, x1, y1, x2, y2 in geo["segs"]:
            for i in g.cells(g.seg_spans(x1, y1, x2, y2, self.R_TT)):
                o = self.Td[li][i]
                if o != -1 and o != nid:
                    self.hist[li][i] += HIST_STEP

    # ----- protect spokes after DRC -----
    def protect_spokes(self, rec, li, ext=0.0):
        """Hard-block spoke corridors of a GND pad on one layer and return the nets that cross them (to be
        ripped up). ext == 0: the two neighbouring spokes the routes cross least. ext > 0: all four spokes,
        each corridor carried on up to `ext` mm past the spoke's end (stopping at a pad, locked copper or a
        keep-out), so the pour can reach the pad from further out when the pocket round it is boxed in."""
        nid_gnd = self.gnd_nid
        for prec, pli, spokes in self.spoke_info:
            if prec is not rec or pli != li:
                continue
            cnt = []
            crossers = []
            lines = []
            for (s0, s1) in spokes:
                dx, dy = s1[0] - s0[0], s1[1] - s0[1]
                ln = math.hypot(dx, dy) or 1.0
                ux, uy = dx / ln, dy / ln
                e = s1
                t = 0.0
                while t < ext:
                    t = min(ext, t + P)
                    q = (s1[0] + ux * t, s1[1] + uy * t)
                    ci = self.cell_of(q[0], q[1])
                    o = self.Ts[li][ci]
                    if o != -1 and o != nid_gnd and (li, ci) not in self.prot_cells:
                        break
                    e = q
                lines.append((s0, e))
                who = set()
                for name, geo in self.routes.items():
                    for sl, x1, y1, x2, y2 in geo["segs"]:
                        if sl == li and seg_dist(x1, y1, x2, y2, s0[0], s0[1], e[0], e[1]) < self.spoke_R + 0.02:
                            who.add(name)
                    for vx, vy in geo["vias"]:
                        if seg_dist(vx, vy, vx, vy, s0[0], s0[1], e[0], e[1]) < self.spoke_R + self.vr:
                            who.add(name)
                cnt.append(len(who))
                crossers.append(who)
            best = min(range(4), key=lambda k: (cnt[k] + cnt[(k + 1) % 4], k))
            rip = set()
            for k in ((best, (best + 1) % 4) if ext <= 0 else range(4)):
                s0, e = lines[k]
                spans = self.g.seg_spans(s0[0], s0[1], e[0], e[1], self.spoke_R + 0.02)
                self.prot_cells.update((li, ci) for ci in self.g.cells(spans))
                mark(self.Ts[li], spans, -2, self.W)
                mark(self.Vs, self.g.seg_spans(s0[0], s0[1], e[0], e[1], self.spoke_R + self.vr), -2, self.W)
                rip |= crossers[k]
            return rip
        return set()


# ---------------------------------------------------------------------------------------------------------------
# Board I/O, zones, stitching, DRC
# ---------------------------------------------------------------------------------------------------------------
def locked_signature(board):
    sig = []
    for t in board.GetTracks():
        if t.IsLocked():
            if t.Type() == pcbnew.PCB_VIA_T:
                sig.append(("via", t.GetNetname(), t.GetPosition().x, t.GetPosition().y, t.GetWidth(F), t.GetDrillValue()))
            else:
                sig.append(("trk", t.GetNetname(), t.GetLayer(), t.GetStart().x, t.GetStart().y, t.GetEnd().x,
                            t.GetEnd().y, t.GetWidth()))
    for z in board.Zones():
        if z.IsLocked():
            o = z.Outline()
            pts = tuple((o.CVertex(i).x, o.CVertex(i).y) for i in range(o.TotalVertices()))
            sig.append(("zone", z.GetNetname(), z.GetLayer(), z.GetAssignedPriority(), pts))
    return sorted(sig, key=repr)


def write_routes(board, router):
    added = []
    for name, geo in sorted(router.routes.items()):
        n = board.FindNet(name)
        w = router.nets[name]["width"]
        vd, vdr = router.nets[name]["via"]
        for li, x1, y1, x2, y2 in geo["segs"]:
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pcbnew.VECTOR2I(mm(x1), mm(y1)))
            t.SetEnd(pcbnew.VECTOR2I(mm(x2), mm(y2)))
            t.SetWidth(mm(w))
            t.SetLayer(LAYERS[li])
            t.SetNet(n)
            board.Add(t)
            added.append(t)
        for x, y in geo["vias"]:
            v = pcbnew.PCB_VIA(board)
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetLayerPair(F, B)
            v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
            v.SetWidth(mm(vd))
            v.SetDrill(mm(vdr))
            v.SetNet(n)
            board.Add(v)
            added.append(v)
    return added


def remove_items(board, items):
    for it in items:
        board.Remove(it)


def fill(board):
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def gnd_zones(board):
    return [z for z in board.Zones() if z.GetNetname() == "GND" and not z.GetIsRuleArea()]


def interior_point(ps1):
    """A point (VECTOR2I) inside a one-outline SHAPE_POLY_SET."""
    bb = ps1.BBox()
    c = bb.Centre()
    if ps1.Contains(c):
        return c
    for n in (4, 8, 16, 32):
        for a in range(1, n):
            for b in range(1, n):
                q = pcbnew.VECTOR2I(bb.GetX() + bb.GetWidth() * a // n, bb.GetY() + bb.GetHeight() * b // n)
                if ps1.Contains(q):
                    return q
    o = ps1.Outline(0)
    return o.CPoint(0)


def lost_islands(board):
    """GND fill islands that island removal drops: filled with removal off, minus filled with removal on."""
    zs = gnd_zones(board)
    modes = [z.GetIslandRemovalMode() for z in zs]
    for z in zs:
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
    fill(board)
    full = {z.GetLayer(): pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(z.GetLayer())) for z in zs}
    for z, mde in zip(zs, modes):
        z.SetIslandRemovalMode(mde)
    fill(board)
    kept = {z.GetLayer(): pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(z.GetLayer())) for z in zs}
    lost = []
    for L in sorted(full):
        ps = full[L]
        for oi in range(ps.OutlineCount()):
            one = ps.UnitSet(oi)
            q = interior_point(one)
            if not kept[L].Contains(q):
                lost.append((L, one, one.Area() * 1e-12))
    # each stitch placed constrains the next (legal() keeps them apart), so the order must not depend on the
    # order of the filler's outlines
    lost.sort(key=lambda t: (t[0],) + poly_key(t[1]))
    return lost, kept


def poly_key(ps):
    """A sort key for a polygon set from its geometry alone: bounding box, then area."""
    bb = ps.BBox()
    return (bb.GetX(), bb.GetY(), bb.GetRight(), bb.GetBottom(), round(ps.Area()))


def stitch(board, router, kept_cache=None):
    """GND vias: (1) into every GND fill island island-removal would drop (area >= 1 mm2), where the other layer
    has connected GND fill; (2) on both sides of every B.Cu run longer than LONG_CUT."""
    gnd = board.FindNet("GND")
    gc = router.net_class("GND")
    vd, vdr = gc["via_diameter"], gc["via_drill"]
    R = vd / 2 + 0.35
    W, g = router.W, router.g
    code = gnd.GetNetCode()
    added = []
    placed = []

    def legal(i):
        y, x = divmod(i, W)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                o = router.Vc[i + dx + dy * W]
                if o != -1 and o != code:
                    return False
        px, py = x * P, y * P
        for qx, qy in placed:
            if math.hypot(px - qx, py - qy) < vd + CLR + 0.3:
                return False
        return True

    def add(x, y, why):
        v = pcbnew.PCB_VIA(board)
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(F, B)
        v.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        v.SetWidth(mm(vd))
        v.SetDrill(mm(vdr))
        v.SetNet(gnd)
        board.Add(v)
        added.append((v, why))
        placed.append((x, y))       # (stitches are re-made every DRC round, so nothing is marked in the router)

    def place_in(one, other, why):
        inner = grown(one, -R)
        inner_o = grown(other, -R)
        best = None
        cxy = one.BBox().Centre()
        for i in g.cells(g.poly_spans(inner)):
            x, y = router.xy(i)
            q = pcbnew.VECTOR2I(mm(x), mm(y))
            if not inner_o.Contains(q) or not legal(i):
                continue
            d = math.hypot(x - cxy.x * NM, y - cxy.y * NM)
            if best is None or (d, y, x) < (best[0], best[2], best[1]):
                best = (d, x, y)
        if best:
            add(best[1], best[2], why)
        return best is not None

    lost, kept = lost_islands(board)
    for L, one, area in lost:
        if area >= 1.0:
            place_in(one, kept[B if L == F else F], "island %.1f mm2 on %s that would be dropped" %
                     (area, board.GetLayerName(L)))
    # islands that are kept only because a GND pad sits in them (no via, not the main pour): tie them to the
    # other layer too, or their thermal spokes count as going nowhere (starved_thermal)
    gvias = [(t.GetPosition()) for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]
    for L in sorted(kept):
        ps = kept[L]
        if ps.OutlineCount() < 2:
            continue
        units = sorted((ps.UnitSet(oi) for oi in range(ps.OutlineCount())), key=poly_key)
        areas = [u.Area() for u in units]
        main = max(range(len(areas)), key=lambda k: (areas[k], -k))
        for oi, one in enumerate(units):
            if oi == main or areas[oi] * 1e-12 < 1.0:
                continue
            if any(one.Collide(v, mm(0.3)) for v in gvias) or \
                    any(one.Collide(pcbnew.VECTOR2I(mm(x), mm(y)), mm(0.3)) for x, y in placed):
                continue
            place_in(one, kept[B if L == F else F], "island %.1f mm2 on %s held only by a pad" %
                     (areas[oi] * 1e-12, board.GetLayerName(L)))
    # long B.Cu runs: chain consecutive B.Cu segments of one net
    for name, geo in sorted(router.routes.items()):
        bsegs = [s for s in geo["segs"] if s[0] == 1]
        if not bsegs:
            continue
        length = sum(math.hypot(s[3] - s[1], s[4] - s[2]) for s in bsegs)
        if length < LONG_CUT:
            continue
        for s in bsegs:
            sl = math.hypot(s[3] - s[1], s[4] - s[2])
            if sl < 2.0:
                continue
            ux, uy = (s[3] - s[1]) / sl, (s[4] - s[2]) / sl
            nx, ny = -uy, ux
            k = max(1, int(sl // LONG_CUT))
            for j in range(k + 1):
                t = sl * (j + 0.5) / (k + 1)
                for side in (1, -1):
                    for off in (1.1, 1.4, 1.8, 2.3):
                        x, y = s[1] + ux * t + nx * off * side, s[2] + uy * t + ny * off * side
                        i = router.cell_of(x, y)
                        x, y = router.xy(i)
                        q = pcbnew.VECTOR2I(mm(x), mm(y))
                        if kept[F].Contains(q) and kept[B].Contains(q) and legal(i):
                            add(x, y, "B.Cu run of %s (%.1f mm)" % (name, length))
                            break
    return added


def find_stub(board, router, rec, li, used):
    """A second connection for a starved GND pad: a short straight GND track (class GND width, else 0.5 mm) at a
    multiple of 45 degrees, from just inside the pad out into GND fill on the same layer. Its far end must land
    in fill that reaches more than this pad: the main pour, or a piece holding another GND pad or a GND via.
    Clearances come from the router's own owner arrays (pads, locked copper, keep-outs, edge, signal tracks).
    `used` holds directions already used for this pad. Returns a dict or None."""
    L = LAYERS[li]
    zs = [z for z in gnd_zones(board) if z.GetLayer() == L]
    if not zs:
        return None
    fl = zs[0].GetFilledPolysList(L)
    n = fl.OutlineCount()
    if n == 0:
        return None
    outlines = sorted((fl.UnitSet(oi) for oi in range(n)), key=poly_key)    # a fixed order, not the filler's
    areas = [o.Area() for o in outlines]
    main = max(range(n), key=lambda k: (areas[k], -k))
    gap = zs[0].GetThermalReliefGap() * NM
    me = rec["pad"]
    others = [p for p in board.GetPads() if p.GetNetname() == "GND" and p.IsOnLayer(L) and
              not (abs(p.GetPosition().x * NM - rec["x"]) < 0.01 and abs(p.GetPosition().y * NM - rec["y"]) < 0.01)]
    gvias = [t.GetPosition() for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]

    def rank(oi):
        """0 main pour, 1 holds another GND pad, 2 holds a GND via, None: only this pad (useless)."""
        if oi == main:
            return 0
        o = outlines[oi]
        for p in others:
            r = max(p.GetSize(L).x, p.GetSize(L).y) * NM / 2 + gap + 0.1
            if o.Collide(p.GetPosition(), mm(r)):
                return 1
        if any(o.Collide(v, mm(0.1)) for v in gvias):
            return 2
        return None

    ranks = {}
    pad_ps = item_poly(me, L, 0.0)
    gnd_w = router.net_class("GND")["track_width"]
    gnid = router.gnd_nid
    best = None
    for w in (gnd_w, 0.5):
        for k in range(8):
            if k in used:
                continue
            ln = math.hypot(DX[k], DY[k])
            ux, uy = DX[k] / ln, DY[k] / ln
            e = 0.0
            while e < 6.0 and pad_ps.Contains(pcbnew.VECTOR2I(mm(rec["x"] + ux * (e + 0.02)), mm(rec["y"] + uy * (e + 0.02)))):
                e += 0.02
            sx, sy = rec["x"] + ux * max(0.0, e - 0.1), rec["y"] + uy * max(0.0, e - 0.1)
            for extra in (1.4, 1.7, 2.0, 2.4, 2.8, 3.3, 4.0):
                ex, ey = rec["x"] + ux * (e + extra), rec["y"] + uy * (e + extra)
                ok = True
                for ci in router.g.cells(router.g.seg_spans(sx, sy, ex, ey, max(0.0, w / 2 - router.hw) + 0.02)):
                    o = router.Tc[li][ci]
                    if o != -1 and o != gnid and (li, ci) not in router.prot_cells:
                        ok = False
                        break
                if not ok:
                    break                                   # longer is blocked too
                endp = pcbnew.VECTOR2I(mm(ex), mm(ey))
                # the whole centre line must lie on the pad or on fill: across the thermal gap that means on top
                # of a spoke (a stub over the bare gap would be a GND track outside the pour)
                if not covered(fl, pad_ps, sx, sy, ex, ey):
                    break
                hit = [oi for oi in range(n) if outlines[oi].Contains(endp)]
                if not hit:
                    continue
                if hit[0] not in ranks:
                    ranks[hit[0]] = rank(hit[0])
                r = ranks[hit[0]]
                if r is None:
                    continue
                cand = (r, extra, k)
                if best is None or cand < best[0]:
                    best = (cand, {"key": (rec["ref"], rec["num"], li), "li": li, "dir": k, "w": w,
                                   "pad_xy": (rec["x"], rec["y"]),
                                   "seg": (sx, sy, ex, ey), "into": ("main pour", "fill with another GND pad",
                                                                    "fill with a GND via")[r]})
                break
        if best is not None:
            return best[1]
    return None


def covered(fl, pad_ps, sx, sy, ex, ey, step=0.05):
    """Every point of the segment's centre line (every `step` mm) lies on the pad or in the fill."""
    n = max(1, int(math.hypot(ex - sx, ey - sy) / step))
    for j in range(n + 1):
        q = pcbnew.VECTOR2I(mm(sx + (ex - sx) * j / n), mm(sy + (ey - sy) * j / n))
        if not (pad_ps.Contains(q) or fl.Contains(q)):
            return False
    return True


def add_stub_to_router(router, st):
    """Keep signal tracks and vias clear of a stub when nets are re-routed later."""
    li, (sx, sy, ex, ey), w = st["li"], st["seg"], st["w"]
    g = router.g
    mark(router.Ts[li], g.seg_spans(sx, sy, ex, ey, w / 2 + router.clr + router.hw + MARGIN), router.gnd_nid, router.W)
    mark(router.Vs, g.seg_spans(sx, sy, ex, ey, w / 2 + router.clr + router.vr + MARGIN), -2, router.W)
    router.rebuild_dynamic()


def write_stubs(board, stubs):
    gnd = board.FindNet("GND")
    out = []
    for st in stubs:
        sx, sy, ex, ey = st["seg"]
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I(mm(sx), mm(sy)))
        t.SetEnd(pcbnew.VECTOR2I(mm(ex), mm(ey)))
        t.SetWidth(mm(st["w"]))
        t.SetLayer(LAYERS[st["li"]])
        t.SetNet(gnd)
        board.Add(t)
        out.append(t)
    return out


def run_drc(path, out_json, parity=True):
    cmd = [CLI, "pcb", "drc", "--format", "json", "--severity-all", "--units", "mm", "--refill-zones", "-o", out_json]
    if parity:
        cmd.append("--schematic-parity")
    r = subprocess.run(cmd + [path], capture_output=True, text=True)
    if r.returncode not in (0, 5) or not os.path.exists(out_json):
        log(r.stdout, r.stderr[-2000:])
        sys.exit("kicad-cli pcb drc failed (exit %d)" % r.returncode)
    with open(out_json) as f:
        return json.load(f)


def refs_of(v):
    import re
    out = set()
    for it in v.get("items", []):
        m = re.search(r"(?:Footprint|of) ([A-Z]+[0-9]+[A-Z]?)\b", it["description"])
        if m:
            out.add(m.group(1))
    return out


def judge_drc(d):
    """(ok, unexpected violations, unconnected, parity)."""
    allowed = list(ALLOWED_DRC)
    bad = []
    for v in d.get("violations", []):
        r = refs_of(v)
        hit = None
        for k, (typ, refs) in enumerate(allowed):
            if v["type"] == typ and r == refs:
                hit = k
                break
        if hit is None:
            bad.append(v)
        else:
            allowed.pop(hit)
    unc = d.get("unconnected_items", [])
    par = d.get("schematic_parity", [])
    return (not bad and not unc and not par and not allowed), bad, unc, par, allowed


def starved_pads(d, router):
    """(pad record, layer index) for every starved_thermal violation."""
    import re
    out = []
    for v in d.get("violations", []):
        if v["type"] != "starved_thermal":
            continue
        layer = None
        pad = None
        for it in v["items"]:
            m = re.search(r"pad (\S+) \[GND\] of (\S+)", it["description"])
            if m:
                px, py = it["pos"]["x"], it["pos"]["y"]
                for rec in router.pads:
                    if rec["ref"] == m.group(2) and rec["num"] == m.group(1) and \
                            abs(rec["x"] - px) < 0.05 and abs(rec["y"] - py) < 0.05:
                        pad = rec
            if "on F.Cu" in it["description"]:
                layer = 0
            elif "on B.Cu" in it["description"]:
                layer = 1
        if pad is not None:
            for li in ([layer] if layer is not None else pad["layers"]):
                out.append((pad, li))
    # fixed order: each fix changes the router's state for the next, and kicad-cli does not promise an order
    return sorted(out, key=lambda pl: (pl[0]["ref"], pl[0]["num"], pl[1], round(pl[0]["x"], 3), round(pl[0]["y"], 3)))


# ---------------------------------------------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------------------------------------------
def item_segments(board, names):
    """Copper of the named nets as (kind, layer, segments [(x1,y1,x2,y2)], radius) for distance checks."""
    out = []
    for t in board.GetTracks():
        if t.GetNetname() not in names:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            x, y = t.GetPosition().x * NM, t.GetPosition().y * NM
            out.append((t.GetNetname(), None, [(x, y, x, y)], t.GetWidth(F) * NM / 2))
        else:
            out.append((t.GetNetname(), t.GetLayer(), [(t.GetStart().x * NM, t.GetStart().y * NM, t.GetEnd().x * NM,
                                                         t.GetEnd().y * NM)], t.GetWidth() * NM / 2))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() in names:
                for L in LAYERS:
                    if p.IsOnLayer(L):
                        for pts in poly_points(item_poly(p, L, 0.0)):
                            segs = [(pts[j][0], pts[j][1], pts[j + 1 - len(pts)][0], pts[j + 1 - len(pts)][1])
                                    for j in range(len(pts))]
                            out.append((p.GetNetname() + " " + fp.GetReference() + "." + p.GetNumber(), L, segs, 0.0))
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() in names:
            for L in LAYERS:
                if z.GetLayerSet().Contains(L):
                    for pts in poly_points(z.GetFilledPolysList(L)):
                        segs = [(pts[j][0], pts[j][1], pts[j + 1 - len(pts)][0], pts[j + 1 - len(pts)][1])
                                for j in range(len(pts))]
                        out.append((z.GetNetname() + " zone", L, segs, 0.0))
    return out


def min_distance(board, set_a, set_b):
    """Smallest edge-to-edge distance (any layer, mm) between copper of nets set_a and nets set_b."""
    A = item_segments(board, set_a)
    Bv = item_segments(board, set_b)

    def bbox(segs, r):
        xs = [s[0] for s in segs] + [s[2] for s in segs]
        ys = [s[1] for s in segs] + [s[3] for s in segs]
        return min(xs) - r, min(ys) - r, max(xs) + r, max(ys) + r
    best = (1e9, None, None)
    bbA = [bbox(a[2], a[3]) for a in A]
    bbB = [bbox(b[2], b[3]) for b in Bv]
    for ia, a in enumerate(A):
        for ib, b in enumerate(Bv):
            ba, bb_ = bbA[ia], bbB[ib]
            gx = max(ba[0] - bb_[2], bb_[0] - ba[2], 0)
            gy = max(ba[1] - bb_[3], bb_[1] - ba[3], 0)
            if math.hypot(gx, gy) >= best[0]:
                continue
            for s in a[2]:
                for t in b[2]:
                    dd = seg_dist(*s, *t) - a[3] - b[3]
                    if dd < best[0]:
                        best = (max(dd, 0.0), a[0], b[0])
    return best


def class_stats(board, router):
    stats = {}
    for t in board.GetTracks():
        cname = router.net_class(t.GetNetname())["name"] if t.GetNetname() else "-"
        s = stats.setdefault(cname, {"len": 0.0, "lenB": 0.0, "vias": 0, "narrow": None, "segs": 0})
        if t.Type() == pcbnew.PCB_VIA_T:
            s["vias"] += 1
        else:
            ln = t.GetLength() * NM
            s["len"] += ln
            s["segs"] += 1
            if t.GetLayer() == B:
                s["lenB"] += ln
            w = t.GetWidth() * NM
            s["narrow"] = w if s["narrow"] is None else min(s["narrow"], w)
    return stats


def geometry_audit(board, router):
    """Every signal segment at a multiple of 45 degrees; no acute angle where two segments of a net meet;
    every track end on a pad, a via or another track end of its net."""
    probs = []
    ends = {}
    segs = []
    for t in board.GetTracks():
        if t.GetNetname() not in router.nets:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            continue
        sx, sy, ex, ey = t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y
        dx, dy = ex - sx, ey - sy
        ang = math.degrees(math.atan2(dy, dx)) % 45.0
        if min(ang, 45.0 - ang) > 0.01:
            probs.append("off-45 segment %s (%.2f,%.2f)-(%.2f,%.2f)" % (t.GetNetname(), sx * NM, sy * NM, ex * NM, ey * NM))
        segs.append(t)
        for p in ((sx, sy), (ex, ey)):
            ends.setdefault((t.GetNetname(), t.GetLayer(), p), []).append(t)
    vias = {(t.GetNetname(), t.GetPosition().x, t.GetPosition().y) for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T}
    padpolys = {}
    for rec in router.pads:
        if rec["net"] in router.nets:
            for li in rec["layers"]:
                padpolys.setdefault((rec["net"], LAYERS[li]), []).append(item_poly(rec["pad"], LAYERS[li], 0.0))
    for (net, layer, p), ts in ends.items():
        on_pad = any(ps.Contains(pcbnew.VECTOR2I(int(p[0]), int(p[1]))) for ps in padpolys.get((net, layer), []))
        on_via = (net, p[0], p[1]) in vias
        if not on_pad and not on_via and len(ts) < 2:
            probs.append("dangling end %s at (%.2f, %.2f)" % (net, p[0] * NM, p[1] * NM))
        if len(ts) >= 2:
            # angle between each pair meeting here
            dirs = []
            for t in ts:
                a, b_ = (t.GetStart(), t.GetEnd()) if (t.GetStart().x, t.GetStart().y) == p else (t.GetEnd(), t.GetStart())
                dirs.append(math.atan2(b_.y - a.y, b_.x - a.x))
            for i in range(len(dirs)):
                for j in range(i + 1, len(dirs)):
                    da = abs(math.degrees(dirs[i] - dirs[j])) % 360
                    da = min(da, 360 - da)
                    if da < 90 - 0.01 and not on_pad:
                        probs.append("acute angle %.0f deg on %s at (%.2f, %.2f)" % (da, net, p[0] * NM, p[1] * NM))
    return probs


def pictures(out_pcb):
    """F.Cu and B.Cu as made (pours included), signal copper only on both layers, and 3D renders."""
    tmp = os.path.join(HERE, "_signals_only.kicad_pcb")
    b = pcbnew.LoadBoard(out_pcb)
    for z in list(b.Zones()):
        if z.GetNetname() == "GND" and not z.GetIsRuleArea():
            b.Remove(z)
    b.Save(tmp)
    svg = ["pcb", "export", "svg", "--mode-single", "--exclude-drawing-sheet", "--page-size-mode", "2"]
    cmds = [
        svg + ["--layers", "F.Cu,Edge.Cuts", "-o", os.path.join(HERE, "signals_top_copper.svg"), out_pcb],
        svg + ["--layers", "B.Cu,Edge.Cuts", "-o", os.path.join(HERE, "signals_bottom_copper_seen_from_top.svg"),
               out_pcb],
        svg + ["--layers", "B.Cu,F.Cu,Edge.Cuts", "-o", os.path.join(HERE, "signals_both_layers_no_pours.svg"), tmp],
        ["pcb", "render", "--side", "top", "-w", "2400", "-h", "1650", "--quality", "basic", "--background",
         "opaque", "-o", os.path.join(HERE, "signals_render_top.png"), out_pcb],
        ["pcb", "render", "--side", "bottom", "-w", "2400", "-h", "1650", "--quality", "basic", "--background",
         "opaque", "-o", os.path.join(HERE, "signals_render_bottom.png"), out_pcb],
    ]
    ok = True
    for c in cmds:
        r = subprocess.run([CLI] + c, capture_output=True, text=True)
        if r.returncode != 0:
            log("picture step failed: %s\n%s" % (" ".join(c[:3]), r.stderr[-500:]))
            ok = False
    base = tmp[:-len(".kicad_pcb")]
    for ext in (".kicad_pcb", ".kicad_prl", ".kicad_pro"):
        if os.path.exists(base + ext):
            os.remove(base + ext)
    magick = shutil.which("magick")
    if magick:
        for name in ("signals_top_copper", "signals_bottom_copper_seen_from_top", "signals_both_layers_no_pours"):
            subprocess.run([magick, "-density", "300", os.path.join(HERE, name + ".svg"), "-background", "white",
                            "-flatten", os.path.join(HERE, name + ".png")], capture_output=True)
    return ok


def run_checker():
    """tests/kicad/check_board.py --routed on the finished board, and the same checker (without DRC) on the
    input board, so the failures already present before signal routing can be told apart."""
    res = {}
    for tag, pcb, extra in (("out", OUT, []), ("in", SRC, ["--no-drc"])):
        js = os.path.join(HERE, "_check_%s.json" % tag)
        r = subprocess.run([KICAD_PY, CHECKER, pcb, "--routed", "--json", js] + extra, cwd=ROOT,
                           capture_output=True, text=True)
        try:
            with open(js) as f:
                data = json.load(f)
        except Exception:
            data = None
        if os.path.exists(js):
            os.remove(js)
        res[tag] = (r.returncode, data, r.stdout)
    return res


def fails_of(data):
    """Ids of the failing checks in check_board.py's --json output ({"items": [{"id", "status", ...}]})."""
    if data is None:
        return set()
    return {it["id"] for it in data.get("items", []) if it.get("status") == "FAIL"}


# ---------------------------------------------------------------------------------------------------------------
def main():
    t_start = time.time()
    hashes = {p: sha(p) for p in NOT_MINE if os.path.exists(p)}
    log("route_signals: reading %s" % os.path.relpath(SRC, ROOT))
    board = pcbnew.LoadBoard(SRC)
    sig_in = locked_signature(board)
    router = Router(board)
    nets = router.choose_nets()
    log("  %d signal nets, %d pads; grid %d x %d at %.5f mm" %
        (len(nets), sum(len(n["pads"]) for n in nets.values()), router.W, router.g.H, P))
    log("  widths: track %.2f mm, via %.2f/%.2f mm, clearance %.2f mm (class %s)" %
        (router.hw * 2, router.vr * 2, router.vdrill, router.clr, next(iter(nets.values()))["cls"]))
    router.build_static()
    router.build_costs()
    router.build_coarse()

    # order: audio first, then buttons, then the rest by their spanning-tree length (short first)
    def mst_len(n):
        pads = n["pads"]
        inn = [pads[0]]
        rest = pads[1:]
        tot = 0.0
        while rest:
            # ties go to the earlier pad in the list (not to the lower id(), a memory address that can change from
            # run to run)
            d, k = min((min(math.hypot(r["x"] - t["x"], r["y"] - t["y"]) for t in inn), k) for k, r in enumerate(rest))
            tot += d
            inn.append(rest.pop(k))
        return tot
    order = sorted(nets, key=lambda k: (0 if k in AUDIO else 1 if k in BUTTONS else 2, mst_len(nets[k]), k))
    log("routing %d nets" % len(order))
    t0 = time.time()
    router.run(order)
    log("  routing took %.0f s" % (time.time() - t0))
    if os.environ.get("ROUTE_DUMP"):           # development aid: the routes as JSON
        with open(os.environ["ROUTE_DUMP"], "w") as f:
            json.dump(router.routes, f)

    added = []
    stitches = []
    stubs = []               # second connections for starved GND pads (kept from round to round)
    stub_items = []
    used_dirs = {}
    d = None
    for rnd in range(DRC_ROUNDS):
        remove_items(board, [a for a in added])
        remove_items(board, [s[0] for s in stitches])
        remove_items(board, stub_items)
        added = write_routes(board, router)
        stub_items = write_stubs(board, stubs)
        fill(board)
        stitches = stitch(board, router)
        fill(board)
        # drop stitches that do not touch fill on both layers
        gz = {z.GetLayer(): z.GetFilledPolysList(z.GetLayer()) for z in gnd_zones(board)}
        keep = []
        for v, why in stitches:
            if all(gz[L].Collide(v.GetPosition(), v.GetWidth(F) // 2) for L in LAYERS):
                keep.append((v, why))
            else:
                board.Remove(v)
        stitches = keep
        fill(board)
        board.Save(OUT)
        d = run_drc(OUT, DRC_JSON)
        ok, bad, unc, par, missing = judge_drc(d)
        starved = starved_pads(d, router)
        log("DRC round %d: %d violations not allowed, %d unconnected, %d parity, %d starved thermals" %
            (rnd + 1, len(bad), len(unc), len(par), len(starved)))
        if ok or not starved:
            break
        rip = set()
        new_stubs = 0
        for rec, li in starved:
            key = (rec["ref"], rec["num"], li)
            # first choice: a short GND track from the pad into connected pour (board as filled for this DRC)
            st = find_stub(board, router, rec, li, used_dirs.setdefault(key, set()))
            if st is not None:
                used_dirs[key].add(st["dir"])
                stubs.append(st)
                add_stub_to_router(router, st)
                new_stubs += 1
                sx, sy, ex, ey = st["seg"]
                log("  GND stub for pad %s.%s on %s: %.2f mm wide, (%.2f, %.2f)-(%.2f, %.2f), into the %s" %
                    (rec["ref"], rec["num"], ("F.Cu", "B.Cu")[li], st["w"], sx, sy, ex, ey, st["into"]))
                continue
            # no room for one: move the signal tracks off its spokes (corridors carried further out each time)
            while router.protected.get(key, 0) < len(PROTECT_EXT):
                level = router.protected.get(key, 0)
                router.protected[key] = level + 1
                got = router.protect_spokes(rec, li, PROTECT_EXT[level])
                log("  no room for a GND stub at %s.%s on %s; protecting its spokes (+%.0f mm); re-routing %s" %
                    (rec["ref"], rec["num"], ("F.Cu", "B.Cu")[li], PROTECT_EXT[level], ", ".join(sorted(got)) or "-"))
                rip |= got
                if got:
                    break
        if not rip and not new_stubs:
            break
        if rip:
            router.build_coarse()
            router.rip(rip)
            router.run(sorted(rip, key=lambda k: (0 if k in AUDIO else 1 if k in BUTTONS else 2, k)))

    # ---------------- report ----------------
    board = pcbnew.LoadBoard(OUT)
    ok, bad, unc, par, missing = judge_drc(d)
    log("\nDRC (kicad-cli %s, --schematic-parity --refill-zones --severity-all):" % d.get("kicad_version", "?"))
    log("  violations: %d (allowed: J2/J10 courtyard, J1B silk-to-edge)" % len(d.get("violations", [])))
    for v in bad:
        log("  NOT ALLOWED %s (%s): %s | %s" % (v["type"], v["severity"], v["description"],
                                            " ; ".join("%s @(%.2f,%.2f)" % (i["description"], i["pos"]["x"], i["pos"]["y"])
                                                       for i in v["items"])))
    for typ, refs in missing:
        log("  note: expected %s %s not reported" % (typ, sorted(refs)))
    log("  unconnected items: %d   schematic parity differences: %d" % (len(unc), len(par)))
    for u in unc[:20]:
        log("  UNCONNECTED: " + " | ".join(i["description"] for i in u["items"]))
    problems = []
    if not ok:
        problems.append("DRC gate")
    if router.failed:
        problems.append("unrouted nets: " + ", ".join(sorted(router.failed)))

    sig_out = locked_signature(board)
    if sig_in != sig_out:
        problems.append("locked copper changed")
    log("  locked power copper: %d items, %s" % (len(sig_in), "unchanged" if sig_in == sig_out else "CHANGED"))

    stats = class_stats(board, router)
    log("\nPer net class (all copper on the board, tracks and vias):")
    log("  %-8s %9s %9s %6s %10s" % ("class", "length", "on B.Cu", "vias", "narrowest"))
    for c, s in sorted(stats.items()):
        log("  %-8s %7.1fmm %7.1fmm %6d %8.2fmm" % (c, s["len"], s["lenB"], s["vias"], s["narrow"] or 0))
    sigl = sum(math.hypot(s[3] - s[1], s[4] - s[2]) for g in router.routes.values() for s in g["segs"])
    sigb = sum(math.hypot(s[3] - s[1], s[4] - s[2]) for g in router.routes.values() for s in g["segs"] if s[0] == 1)
    nv = sum(len(g["vias"]) for g in router.routes.values())
    nconn = sum(len(n["pads"]) - 1 for n in router.nets.values())
    log("\nSignal routing: %d nets, %d connections, %.1f mm of track (F.Cu %.1f mm, B.Cu %.1f mm), %d signal vias, "
        "%d GND stitching vias" % (len(router.routes), nconn, sigl, sigl - sigb, sigb, nv, len(stitches)))
    for v, why in stitches:
        log("  stitch via at (%.2f, %.2f): %s" % (v.GetPosition().x * NM, v.GetPosition().y * NM, why))
    # GND stubs: each must still end in GND fill, with its midpoint in fill too, on the finished board
    log("GND stubs for starved thermal reliefs: %d" % len(stubs))
    problems_stub = []
    gfill = {z.GetLayer(): z.GetFilledPolysList(z.GetLayer()) for z in gnd_zones(board)}
    for st in stubs:
        sx, sy, ex, ey = st["seg"]
        fl_ = gfill.get(LAYERS[st["li"]])
        fp_ = board.FindFootprintByReference(st["key"][0])
        pad_ = [p_ for p_ in fp_.Pads() if p_.GetNumber() == st["key"][1] and
                abs(p_.GetPosition().x * NM - st["pad_xy"][0]) < 0.01 and abs(p_.GetPosition().y * NM - st["pad_xy"][1]) < 0.01]
        inside = fl_ is not None and bool(pad_) and covered(fl_, item_poly(pad_[0], LAYERS[st["li"]], 0.0), sx, sy, ex, ey)
        log("  %s.%s %s: %.2f mm, (%.2f, %.2f)-(%.2f, %.2f), into the %s%s" %
            (st["key"][0], st["key"][1], ("F.Cu", "B.Cu")[st["li"]], st["w"], sx, sy, ex, ey, st["into"],
             ", on its pad and in fill end to end" if inside else "  NOT ON PAD/FILL END TO END"))
        if not inside:
            problems_stub.append("%s.%s" % st["key"][:2])
    for name in sorted(router.routes):
        g = router.routes[name]
        bl = sum(math.hypot(s[3] - s[1], s[4] - s[2]) for s in g["segs"] if s[0] == 1)
        if bl > 0 or g["vias"]:
            log("  %-11s B.Cu %5.1f mm, %d vias" % (name, bl, len(g["vias"])))
    audit = geometry_audit(board, router) + ["GND stub %s leaves the pad and fill" % k for k in problems_stub]
    log("\nGeometry audit (45-degree segments, no acute angles, no dangling ends): %s" %
        ("clean" if not audit else "%d problems" % len(audit)))
    for a in audit[:20]:
        log("  " + a)
    if audit:
        problems.append("geometry audit")

    dist = {}
    for label, a, b_ in (("audio to UV loop nets", AUDIO, UV_CLASS), ("audio to UV PWM logic nets", AUDIO, UV_PWM),
                         ("buttons to UV loop nets", BUTTONS, UV_CLASS), ("buttons to UV PWM logic nets", BUTTONS, UV_PWM)):
        dist[label] = min_distance(board, a, b_)
        log("  smallest distance %-30s %6.2f mm  (%s / %s)" % (label, dist[label][0], dist[label][1], dist[label][2]))

    if "--no-pictures" not in sys.argv:
        pictures(OUT)
    if "--no-checker" not in sys.argv:
        res = run_checker()
        rc, data, out = res["out"]
        f_out = fails_of(data)
        f_in = fails_of(res["in"][1])
        new = sorted(f_out - f_in)
        log("\ntests/kicad/check_board.py --routed: exit %d, %d failing checks; %d of them also fail on the input "
            "board (power_routed, before signal routing), %d new" % (rc, len(f_out), len(f_out & f_in), len(new)))
        for line in out.splitlines():
            if line.startswith("group ") or line.startswith("RESULT"):
                log("  " + line)
        for n_ in new:
            log("  NEW FAIL: " + n_)
        if data is None:
            problems.append("checker gave no result")
        elif new:
            problems.append("checker: %d new failures" % len(new))
        elif rc != 0:
            # the brief gates on the checker's exit code; its remaining failures predate signal routing (SIGNALS.md)
            problems.append("checker exit %d (%d failures, all already on the input board, 0 new)" % (rc, len(f_out)))
    # files not mine must be untouched (checked last, after DRC, pictures and the checker have run)
    changed = [p for p, h in hashes.items() if sha(p) != h]
    log("\nfiles this script does not own: %d checked, %s" % (len(hashes), "changed: " + ", ".join(changed)
                                                                  if changed else "all unchanged"))
    for p in changed:
        problems.append("changed a file it does not own: " + p)
    gates = ["routing (all nets)", "DRC + parity", "geometry", "locked copper", "files not mine"]
    failed_gates = [g for g in gates if any(k in "; ".join(problems) for k in GATE_KEYS[g])]
    passed = [g for g in gates if g not in failed_gates]
    log("\nRESULT: %s  (%.0f s)" % ("PASS" if not problems else "FAIL: " + "; ".join(problems), time.time() - t_start))
    if problems:
        log("  gates passed: %s" % (", ".join(passed) or "none"))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
