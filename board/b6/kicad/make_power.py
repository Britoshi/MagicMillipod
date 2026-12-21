#!/usr/bin/env python3
"""Adds the B.6 power copper, the short critical wires, the GND fill and the silkscreen to build/unrouted.kicad_pcb and writes
magicmillipod_b6.kicad_pcb (zones filled, saved, loaded again, filled, saved).   Run with KiCad's Python (build.sh does).
Reads  build/unrouted.kicad_pcb, design/placement.json (copper_areas, labels, keepouts), design/netlist.json, board_setup.json.
Stage functions below are called in order at the end; each one is switched on by the PROGRESS.md step that finished it.
Overrides to the frozen placement (at most 0.5 mm, each with its reason) are in OVERRIDES."""
import json
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(HERE, 'build')
SRC = os.path.join(BUILD, 'unrouted.kicad_pcb')
OUT = os.path.join(HERE, 'magicmillipod_b6.kicad_pcb')
PLC = json.load(open(os.path.join(ROOT, 'design', 'placement.json')))
SET = json.load(open(os.path.join(HERE, 'board_setup.json')))
OVERRIDES = []       # (ref, dx, dy, reason): applied to the board file, never to placement.json

mm = pcbnew.FromMM
tomm = pcbnew.ToMM
FCU, BCU = pcbnew.F_Cu, pcbnew.B_Cu
LAYER = {'top': FCU, 'bottom': BCU}

b = pcbnew.LoadBoard(SRC)
NETS = {n: b.FindNet(n) for n in b.GetNetsByName().keys()} if False else {}


def net(name):
    ni = b.FindNet(name)
    if ni is None:
        raise SystemExit('make_power: net %s not on the board' % name)
    return ni


def V(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


# ---------------------------------------------------------------- helpers
FPS = {fp.GetReference(): fp for fp in b.GetFootprints()}
PADS = []      # (ref, number, net, x0, y0, x1, y1) in mm
for ref, fp in FPS.items():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        PADS.append((ref, p.GetNumber(), p.GetNetname(), tomm(bb.GetX()), tomm(bb.GetY()),
                     tomm(bb.GetX() + bb.GetWidth()), tomm(bb.GetY() + bb.GetHeight())))
HOLES = [(p['x'], p['y'], p.get('courtyard_bbox')) for p in PLC['parts'] if p['kind'] == 'hole']
ZONES = {}      # (net, layer name) -> zone
ZPOLY = {}      # (net, layer name) -> union of its rectangles
SPECS = []      # (net, layers, [rects]) copper drawn, for the via search


ZSET = {}       # (net, layer name) -> settings


def zone(netname, lname, rects, prio=1, solid=True, clearance=0.2, name=None, tag=''):
    """Collects the union of rectangles (x0, y0, x1, y1) or polygons (list of points) for (net, layer); finalize_zones() makes
    the zones (KiCad 10 saves one outline per zone, so every separate piece becomes its own zone of the same net)."""
    key = (netname, lname, tag)
    if key not in ZPOLY:
        ZPOLY[key] = pcbnew.SHAPE_POLY_SET()
        ZSET[key] = dict(prio=prio, solid=solid, clearance=clearance, name=name or '%s %s' % (netname, lname))
        ZONES[key] = True
    ps = ZPOLY[key]
    for r in rects:
        pts = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])] if len(r) == 4 and not isinstance(r[0], (list, tuple)) else r
        one = pcbnew.SHAPE_POLY_SET()
        i = one.NewOutline()
        for x, y in pts:
            one.Append(mm(x), mm(y), i)
        ps.BooleanAdd(one)


def finalize_zones():
    """One zone per separate piece of copper (outer contour with its holes)."""
    for key in list(ZPOLY):
        netname, lname = key[0], key[1]
        st = ZSET[key]
        ps = ZPOLY[key]
        ps.Simplify()
        for i in range(ps.OutlineCount()):
            z = pcbnew.ZONE(b)
            z.SetLayer(LAYER[lname])
            z.SetNet(net(netname))
            z.SetZoneName('%s %d' % (st['name'], i + 1))
            z.SetLocalClearance(mm(st['clearance']))
            z.SetMinThickness(mm(0.2))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if st['solid'] else pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetAssignedPriority(st['prio'])
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            ol = z.Outline()
            ol.RemoveAllContours()
            o = ps.COutline(i)
            k = ol.NewOutline()
            for j in range(o.PointCount()):
                p = o.CPoint(j)
                ol.Append(p.x, p.y, k)
            for h in range(ps.HoleCount(i)):
                ho = ps.CHole(i, h)
                hk = ol.NewHole(k)
                for j in range(ho.PointCount()):
                    p = ho.CPoint(j)
                    ol.Append(p.x, p.y, k, hk)
            b.Add(z)


def copper(netname, layers, rects, prio=1, **kw):
    for ln in layers:
        zone(netname, ln, rects, prio, **kw)
    SPECS.append((netname, layers, [r for r in rects if len(r) == 4 and not isinstance(r[0], (list, tuple))]))


def track(netname, lname, width, pts):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(x0, y0))
        t.SetEnd(V(x1, y1))
        t.SetWidth(mm(width))
        t.SetLayer(LAYER[lname])
        t.SetNet(net(netname))
        b.Add(t)


def via(netname, x, y, dia=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(V(x, y))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(FCU, BCU)
    v.SetWidth(mm(dia))
    v.SetDrill(mm(drill))
    v.SetNet(net(netname))
    b.Add(v)
    return v


VIAS = []       # (net, x, y)


def via_ok(netname, x, y, r=0.3, own_rects=None):
    """A via at (x, y) keeps 0.35 from other-net pads, 0.15 + r from every pad of its own net, 0.7 from the board edge,
    and stays out of mounting-hole clear circles and of other vias (1.0 pitch)."""
    if not (0.8 <= x <= 149.2 and 0.8 <= y <= 99.2):
        return False
    for ref, num, pn, x0, y0, x1, y1 in PADS:
        gap = 0.55 if pn != netname else 0.2
        if x0 - gap - r < x < x1 + gap + r and y0 - gap - r < y < y1 + gap + r:
            return False
    for hx, hy, cb in HOLES:
        if cb and cb[0] - 0.5 < x < cb[2] + 0.5 and cb[1] - 0.5 < y < cb[3] + 0.5:
            return False
    for n, vx, vy in VIAS:
        if math.hypot(x - vx, y - vy) < 1.0:
            return False
    for n, layers, rects in SPECS:
        if n == netname:
            continue
        for r_ in rects:
            if r_[0] - 0.6 < x < r_[2] + 0.6 and r_[1] - 0.6 < y < r_[3] + 0.6 and len(layers) == 2:
                return False
    return True


def stitch(netname, rects, pitch=3.0, inset=1.0, dia=0.6, drill=0.3, extra=()):
    n = 0
    for r in rects:
        x = r[0] + inset
        while x <= r[2] - inset + 1e-9:
            y = r[1] + inset
            while y <= r[3] - inset + 1e-9:
                if via_ok(netname, round(x, 3), round(y, 3)):
                    via(netname, x, y, dia, drill)
                    VIAS.append((netname, x, y))
                    n += 1
                y += pitch
            x += pitch
    return n


DECOMP = {0: [(77.5, 0.5, 104.25, 21.0), (87.5, 21.0, 104.25, 31.5),
              (104.25, 0.5, 105.75, 1.3), (104.25, 5.9, 105.75, 8.0)],   # reach the drain pad's top and bottom edges (G2 solid >= 60 %); x 105.75 keeps 0.97 gap under the chip free
          1: [(134.5, 8.0, 149.5, 47.5), (120.0, 40.0, 134.5, 47.5)],
          2: [(102.5, 44.0, 119.75, 50.5), (101.75, 50.5, 119.75, 81.5), (101.75, 81.5, 109.5, 86.0)]}


def uv_rects(a, i):
    if i in DECOMP:
        return DECOMP[i]
    xs = [p[0] for p in a['polygon']]
    ys = [p[1] for p in a['polygon']]
    return [(min(xs), min(ys), max(xs), max(ys))]


BOTTOM_EDGE_Y = 95.35
TRIM_LOCAL = os.environ.get('TRIM_LOCAL', '0') == '1'      # brief I: cut the bottom copper only where FR_DRV_OUT passes the peg holes
TRIM_X = {'PGND_UV': (90.2, 95.8), 'UV_SW': (109.8, 115.3)}
DRV_TRIM = os.environ.get('DRV_TRIM', '0') == '1'       # experiment: trim the bottom copper above J2's and J7's peg holes (BOARD_NOTES.md)
UV_INF_SHAVE = float(os.environ.get('UV_INF_SHAVE', '0'))
UV_IN_SHAVE = float(os.environ.get('UV_IN_SHAVE', '0'))
PITCH = {'SRC_UV': 2.0, 'PGND_UV': 2.0}
DROP = {}     # PGND_UV plate beside D2 and C11 (x 95-97.25, y 44.5-53.5): D2.2's pad already touches the PGND_UV strip; the wire strip needs the room


def stage_uv():
    CA = PLC['copper_areas']
    todo = []
    for i, a in enumerate(CA[:25]):
        if a['net'] == 'GND' or i in DROP:
            continue
        rects = uv_rects(a, i)
        # brief H: FR_DRV_OUT runs along the bottom edge above J2's and J7's peg holes, so the bottom copper of PGND_UV (J2) and
        # UV_SW (J7) stops at BOTTOM_EDGE_Y instead of 96.1 (0.75 mm less, between the sleeve lugs' own pads)
        if a['net'] in ('PGND_UV', 'UV_SW') and DRV_TRIM:
            lo, hi = TRIM_X[a['net']] if TRIM_LOCAL else (-1e9, 1e9)
            nr = []
            for r in rects:
                if abs(r[3] - 96.1) < 0.05 and r[0] < hi and r[2] > lo:
                    if r[0] < lo:
                        nr.append((r[0], r[1], lo, r[3]))
                    nr.append((max(r[0], lo), r[1], min(r[2], hi), min(r[3], BOTTOM_EDGE_Y)))
                    if r[2] > hi:
                        nr.append((hi, r[1], r[2], r[3]))
                else:
                    nr.append(r)
            rects = nr
        if a['net'] == 'UV_IN' and UV_IN_SHAVE:
            # brief I: the signal wires pass west of the UV_IN plate (x 89.55 to 95.5, y 77.75 to 89.5); its west edge moves east
            rects = [(max(r[0], UV_IN_SHAVE), r[1], r[2], r[3]) if abs(r[0] - 89.55) < 0.06 else r for r in rects]
        if a['net'] == 'UV_IN_F' and UV_INF_SHAVE:
            # brief I: signal lanes west of the strip: the east edge of the UV_IN_F stripe (x 87.5 to 93.5, y 31.5 to 66) moves west
            rects = [(r[0], r[1], min(r[2], UV_INF_SHAVE), r[3]) if abs(r[2] - 93.5) < 0.06 else r for r in rects]
        copper(a['net'], a['layers'], rects, prio=2)
        todo.append((a, rects))
    for a, rects in todo:
        if a['layers'] == ['top', 'bottom']:
            stitch(a['net'], rects, pitch=PITCH.get(a['net'], 2.5))


def vrow(netname, x, y, n, dx, dy):
    for k in range(n):
        via(netname, x + k * dx, y + k * dy)
        VIAS.append((netname, x + k * dx, y + k * dy))


def stage_fridge(widen=0.2):
    """The fridge current loop (gate G4). FR_IN, FR_OUT_P and FR_SW come from placement.json's 'fridge current copper'
    rectangles (the placement script's router, 1.5 wide), widened by `widen` on each side; FR_IN_F, SRC_FR, FR_24V and PGND_FR
    are drawn here (the placement's squares leave their pad landings short). Bottom copper has no SMD pads in the way."""
    CA = PLC['copper_areas']
    sq = []
    for i, a in enumerate(CA):
        if not a['owner'].startswith('fridge') or a['net'] not in ('FR_IN', 'FR_OUT_P', 'FR_SW'):
            continue
        x0, y0, x1, y1 = (min(p[0] for p in a['polygon']), min(p[1] for p in a['polygon']),
                          max(p[0] for p in a['polygon']), max(p[1] for p in a['polygon']))
        r = (x0 - widen, y0 - widen, x1 + widen, y1 + widen)
        if a['layers'] == ['top', 'bottom']:
            sq.append((a['net'], (x0 + x1) / 2, (y0 + y1) / 2))
        copper(a['net'], a['layers'], [r], prio=2)
    for n, cx, cy in sq:
        for dx, dy in ((-0.45, -0.45), (0.45, 0.45), (-0.45, 0.45), (0.45, -0.45)):
            via(n, cx + dx, cy + dy)
            VIAS.append((n, cx + dx, cy + dy))
    copper('FR_IN', ['top'], [(125.2, 82.5, 127.8, 88.0)], prio=2)
    # FR_IN_F: F3 pin 2 up the bottom layer, up to Q6's drain pad through vias beside it
    copper('FR_IN_F', ['bottom'], [(126.6, 62.9, 128.6, 77.6), (126.6, 62.9, 130.3, 67.2)], prio=2)
    copper('FR_IN_F', ['top'], [(128.2, 62.9, 130.3, 67.1)], prio=2)
    vrow('FR_IN_F', 129.3, 63.7, 3, 0, 1.2)
    # SRC_FR: bar over Q6's three source pads, down through vias, along the bottom, up to Q7's source column
    copper('SRC_FR', ['top'], [(129.6, 67.85, 133.25, 69.6), (134.9, 64.7, 137.3, 67.95)], prio=2)
    copper('SRC_FR', ['bottom'], [(129.6, 68.4, 136.4, 70.4), (134.4, 64.4, 136.4, 70.4)], prio=2)
    vrow('SRC_FR', 130.4, 69.1, 3, 1.0, 0)
    vrow('SRC_FR', 135.55, 65.4, 3, 0, 1.0)
    # FR_24V: Q7's drain pad to F4 pin 1, TP7 and D8's cathode
    copper('FR_24V', ['top'], [(141.0, 60.9, 145.6, 69.0), (143.5, 66.5, 146.2, 71.5)], prio=2)
    # PGND_FR: J3's sleeve to Q8's source pads (through D3 pin 2 and R15 pin 2)
    # J3's own sleeve pad (126, 94) and its four lugs are separate copper: join them (case lugs are on the sleeve's net)
    copper('PGND_FR', ['top'], [(129.8, 91.0, 131.7, 93.3), (127.9, 93.1, 130.0, 95.0)], prio=2)
    copper('PGND_FR', ['top'], [(130.8, 82.2, 132.8, 89.2), (130.8, 80.3, 135.6, 82.3), (133.8, 78.7, 135.6, 82.3)], prio=2)


GND_OUTLINE = [(0.0, 0.0), (77.0, 0.0), (77.0, 21.5), (86.8, 21.5), (86.8, 100.0), (0.0, 100.0)]
SOUND = [(0.8, 24.5, 51.8, 54.2), (23.9, 53.6, 26.6, 57.0)]     # the sound board's own ground: area under U2 + the way to U5's pin
SOUND_GAP = 0.5


def rect_poly(r, grow=0.0):
    o = pcbnew.SHAPE_POLY_SET()
    i = o.NewOutline()
    for x, y in ((r[0] - grow, r[1] - grow), (r[2] + grow, r[1] - grow), (r[2] + grow, r[3] + grow), (r[0] - grow, r[3] + grow)):
        o.Append(mm(x), mm(y), i)
    return o


def stage_gnd():
    """One GND fill on both layers outside the UV ring and the fridge corner (outline: left of the UV copper, x < 77 above y 21.5
    and x < 86.8 below), priority 0 so every other net's copper wins, stitched with 0.3 mm vias every 6 mm.
    G7: the sound board has its own ground: a top-layer pour (SOUND) of its own, cut out of the main fill with SOUND_GAP all round,
    that reaches U5's ground pad (25.255, 57.955) by a short 1 mm track on F.Cu. The main fill reaches that pad from below and the
    sides; with the pad taken away the two are apart. The bottom layer under the sound board has no ground fill."""
    for ln in ('top', 'bottom'):
        zone('GND', ln, [GND_OUTLINE], prio=0, solid=False, clearance=0.3, name='GND fill %s' % ln)
        for r in SOUND:
            ZPOLY[('GND', ln, '')].BooleanSubtract(rect_poly(r, SOUND_GAP))
    zone('GND', 'top', SOUND, prio=0, solid=False, clearance=0.3, name='GND sound board (own trace to U5)', tag='sound')
    track('GND', 'top', 1.0, [(25.255, 56.6), (25.255, 57.955)])
    n = 0
    y = 3.0
    while y < 98:
        x = 3.0
        while x < 86:
            inside = x < 77.0 or y > 21.5
            if inside and via_ok('GND', x, y) and not any(r[0] - 1.2 < x < r[2] + 1.2 and r[1] - 1.2 < y < r[3] + 1.2 for r in SOUND):
                via('GND', x, y)
                VIAS.append(('GND', x, y))
                n += 1
            x += 6.0
        y += 6.0


GND_Y = float(os.environ.get('GND_Y', '75.0'))      # where the strip's GND wire turns west into the fill
PLAN_S = os.environ.get('PLAN_S', '0') == '1'
REROUTE = os.environ.get('DRV_REROUTE', '0') == '1'     # experiment: draw FR_DRV_OUT first and redraw the walling hand wires (see BOARD_NOTES.md)


def stage_wires():
    """The short critical wires (brief item 3).  What is drawn here and what is left to the signal router is in BOARD_NOTES.md."""
    # --- NT1: PGND_UV copper from Q5's strip to NT1 pin 1 (1.0 wide landing), GND from U7 pin 3 to NT1 pin 2
    copper('PGND_UV', ['top'], [(99.6, 39.9, 101.6, 41.0)], prio=2)
    # --- GND: U7 pin 3 and NT1.2/NT2.2, then down the strip beside XF2's upper clip to the GND fill (top layer, 1.0 wide)
    if PLAN_S:
        # brief I: U7 pin 3 to NT1 pin 2 round the WEST of pin 4, so the slot under U7's pins 4 and 5 (y 37.2 to 38.15) stays free
        track('GND', 'top', 1.0, [(95.12, 35.64), (93.4, 35.64), (93.4, 39.15), (97.4, 39.15)])
    elif not REROUTE:
        track('GND', 'top', 1.0, [(97.4, 39.0), (97.4, 35.5), (95.3, 35.5)])
    else:
        copper('GND', ['top'], [(96.4, 38.2, 98.4, 40.1)], prio=2)
    track('GND', 'top', 1.0, [(96.4, 44.9), (96.4, 39.5)])
    track('GND', 'top', 1.0, [(95.4, 46.4), (96.4, 44.9)])
    track('GND', 'top', 1.0, [(86.0, GND_Y), (95.4, GND_Y), (95.4, 46.4)])
    copper('GND', ['top'], [(95.4, 38.4, 96.6, 40.0)], prio=2)          # NT2 pin 2 to the GND wire
    # --- C24, C25 ground pads to the same GND wire
    if not REROUTE and not PLAN_S:
        track('GND', 'top', 0.25, [(105.0, 32.9), (102.5, 32.9)])
        track('GND', 'top', 0.25, [(102.5, 33.2), (102.5, 32.3), (98.0, 32.3), (98.0, 35.5)])
    # --- PGND_FR: Q8's own source pins to NT2 pin 1 (brief G item 3), 1.0 wide, bottom layer, along the bottom edge.
    # 2026-12-19 (drafted without KiCad, NOT YET RUN): the link used to end on J3's sleeve (124.5, 94.5), so the fridge
    # current's drop between Q8 and J3 sat inside the gate driver's ground loop. It now passes J3 at y 98.95, goes up
    # x 132.8 between J3's right lugs (x <= 131.75) and FR_SW's bottom copper (x >= 133.8), and lands on two vias at
    # x 134.4 inside the top PGND_FR copper that touches Q8's source pads 1-3 (x 135.3). Hand-measured gaps: 0.50 to
    # FR_SW, 0.55 to J3's lugs, 0.55 to the board edge, 0.6 from the vias to Q8's pads. Rerun make_power.py and
    # check_board.py --power (G5.link) before trusting it.
    track('PGND_FR', 'bottom', 1.0, [(94.55, 44.6), (94.55, 60.6), (95.4, 63.0), (95.4, 75.9), (85.6, 75.9), (85.6, 98.95),
                                      (132.8, 98.95), (132.8, 82.6), (134.4, 81.0), (134.4, 79.5)])
    copper('PGND_FR', ['top'], [(94.0, 43.8, 95.1, 45.6)], prio=2)
    vrow('PGND_FR', 94.55, 44.7, 2, 0, 0.8)
    vrow('PGND_FR', 134.4, 79.7, 2, 0, 0.8)          # Q8 end: lands in the top PGND_FR copper beside source pads 1-3
    # --- U7 pin 7 (UV_DRV_OUT) to R9, R9 to R10 and on to Q5's gate through the 0.97 gap under the chip
    if not REROUTE or PLAN_S:
        track('UV_DRV_OUT', 'top', 0.3, [(100.4, 34.37), (101.4, 34.37), (101.4, 37.7), (103.6, 37.7)])
    if PLAN_S:
        # brief I: both wires leave U7 through the slot under pins 4 and 5 (y 37.2 to 38.15) on a via each, onto the bottom lane x 94 to 97
        track('FR_DRV_OUT', 'top', 0.4, [(100.0, 36.9), (99.5, 37.75), (96.0, 37.75)])
        via('FR_DRV_OUT', 96.0, 37.75, dia=0.6, drill=0.3); VIAS.append(('FR_DRV_OUT', 96.0, 37.75))
        if os.environ.get('PLAN_LANE', '0') == '1':
            track('FR_DRV_OUT', 'bottom', 0.3, [(96.0, 37.75), (96.9, 39.1), (96.9, 86.0)])      # hugs the east edge of the lane, x 96.75 to 97.05
        track('FR_DRV', 'top', 0.25, [(95.12, 36.9), (94.55, 37.8)])
        via('FR_DRV', 94.55, 37.8, dia=0.6, drill=0.3); VIAS.append(('FR_DRV', 94.55, 37.8))
    track('UV_GATE', 'top', 0.3, [(104.36, 39.81), (104.9, 39.81), (104.9, 38.3), (107.08, 38.3), (107.08, 37.4)])
    track('UV_GATE', 'top', 0.3, [(101.0, 49.16), (102.0, 49.16), (102.0, 40.6), (103.6, 40.6)])
    # --- Q3's gate through the 0.97 gap under the chip to U9 pin 6; Q4's gate pad out to the left
    track('GATE_UV', 'top', 0.3, [(107.25, 1.7), (106.265, 1.7), (106.265, 9.74), (111.2, 9.74), (111.2, 11.82), (110.5, 11.82)])
    track('GATE_UV', 'top', 0.3, [(135.69, 5.75), (134.0, 5.75), (134.0, 7.2)])
    # --- C18 / D4 loop: UV_12V top copper at C18 and under D4 joined to the bottom copper
    vrow('UV_12V', 104.75, 41.5, 3, 0, 0.9)
    for x in (111.0, 113.0, 115.0, 117.0):
        for y in (39.2, 41.5):
            if via_ok('UV_12V', x, y):
                via('UV_12V', x, y)
                VIAS.append(('UV_12V', x, y))


SILK = SET['silk']
TEXTS = []      # ink boxes of the silk texts placed so far (x0, y0, x1, y1)
SILK_FAILED = []
GAP_SILK = 0.12      # clear air between our ink and any other silkscreen
GAP_PAD = 0.20       # between our ink and a pad (the mask opening is a little wider than the pad)
GAP_BODY = 0.10      # between our ink and another part's body
CELL = 2.0
OBST = {}            # grid cell -> boxes (x0, y0, x1, y1, kind, owner)
OBST_BUILT = []


def _add_obst(x0, y0, x1, y1, kind, owner):
    box = (x0, y0, x1, y1, kind, owner)
    for i in range(int(math.floor(x0 / CELL)), int(math.floor(x1 / CELL)) + 1):
        for j in range(int(math.floor(y0 / CELL)), int(math.floor(y1 / CELL)) + 1):
            OBST.setdefault((i, j), []).append(box)


def _add_seg(p0, p1, w, owner):
    """A silk line piece as boxes of at most 0.5 mm, so a diagonal does not become one big box."""
    (x0, y0), (x1, y1) = p0, p1
    n = max(1, int(math.ceil(math.hypot(x1 - x0, y1 - y0) / 0.5)))
    h = w / 2.0
    for k in range(n):
        ax, ay = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
        bx, by = x0 + (x1 - x0) * (k + 1) / n, y0 + (y1 - y0) * (k + 1) / n
        _add_obst(min(ax, bx) - h, min(ay, by) - h, max(ax, bx) + h, max(ay, by) + h, 'silk', owner)


def _pt(v):
    return (tomm(v.x), tomm(v.y))


def _text_box_of(t):
    bb = t.GetEffectiveTextShape().BBox()
    h = tomm(t.GetTextThickness()) / 2.0
    return (tomm(bb.GetX()) - h, tomm(bb.GetY()) - h, tomm(bb.GetX() + bb.GetWidth()) + h, tomm(bb.GetY() + bb.GetHeight()) + h)


def build_obstacles():
    """Everything our silk texts must keep clear of, read from the board itself: silk lines, silk texts, pads, other parts' bodies."""
    if OBST_BUILT:
        return
    OBST_BUILT.append(1)
    for ref, fp in FPS.items():
        items = list(fp.GraphicalItems()) + list(fp.GetFields())
        for g in items:
            if g.GetLayer() != pcbnew.F_SilkS:
                continue
            cls = g.GetClass()
            if cls in ('PCB_TEXT', 'PCB_FIELD'):
                if g.IsVisible() and g.GetText():
                    _add_obst(*_text_box_of(g), 'silk', ref)
                continue
            w = tomm(g.GetWidth())
            st = g.GetShape()
            if st == pcbnew.SHAPE_T_SEGMENT:
                _add_seg(_pt(g.GetStart()), _pt(g.GetEnd()), w, ref)
            elif st == pcbnew.SHAPE_T_RECT:
                (x0, y0), (x1, y1) = _pt(g.GetStart()), _pt(g.GetEnd())
                for a, c in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                    _add_seg(a, c, w, ref)
            elif st == pcbnew.SHAPE_T_CIRCLE:
                cx, cy = _pt(g.GetCenter())
                r = tomm(g.GetRadius())
                pts = [(cx + r * math.cos(2 * math.pi * k / 40), cy + r * math.sin(2 * math.pi * k / 40)) for k in range(41)]
                for a, c in zip(pts, pts[1:]):
                    _add_seg(a, c, w, ref)
            elif st == pcbnew.SHAPE_T_ARC:
                cx, cy = _pt(g.GetCenter())
                sx, sy = _pt(g.GetStart())
                ex, ey = _pt(g.GetEnd())
                mx, my = _pt(g.GetArcMid())
                r = math.hypot(sx - cx, sy - cy)
                a0 = math.atan2(sy - cy, sx - cx)
                a1 = math.atan2(ey - cy, ex - cx)
                am = math.atan2(my - cy, mx - cx)
                d = (a1 - a0) % (2 * math.pi)
                if (am - a0) % (2 * math.pi) > d:
                    d -= 2 * math.pi
                pts = [(cx + r * math.cos(a0 + d * k / 24), cy + r * math.sin(a0 + d * k / 24)) for k in range(25)]
                for a, c in zip(pts, pts[1:]):
                    _add_seg(a, c, w, ref)
            elif st == pcbnew.SHAPE_T_POLY:
                ol = g.GetPolyShape().Outline(0)
                pts = [(tomm(ol.CPoint(k).x), tomm(ol.CPoint(k).y)) for k in range(ol.PointCount())]
                for a, c in zip(pts, pts[1:] + pts[:1]):
                    _add_seg(a, c, w, ref)
            else:
                bb = g.GetBoundingBox()
                _add_obst(tomm(bb.GetX()), tomm(bb.GetY()), tomm(bb.GetX() + bb.GetWidth()), tomm(bb.GetY() + bb.GetHeight()), 'silk', ref)
        for p in fp.Pads():
            if p.IsOnLayer(FCU) or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                bb = p.GetBoundingBox()
                _add_obst(tomm(bb.GetX()), tomm(bb.GetY()), tomm(bb.GetX() + bb.GetWidth()), tomm(bb.GetY() + bb.GetHeight()), 'pad', ref)
    for p in PLC['parts']:
        bb = p.get('body')
        if bb:
            _add_obst(bb[0], bb[1], bb[2], bb[3], 'body', p['ref'])
    for hx, hy, cb in HOLES:
        if cb:
            _add_obst(cb[0], cb[1], cb[2], cb[3], 'body', 'hole')


_GAPS = {'silk': GAP_SILK, 'pad': GAP_PAD, 'body': GAP_BODY}


def box_ok(bx, own=None):
    x0, y0, x1, y1 = bx
    m = SILK['edge_margin']
    if x0 < m or y0 < m or x1 > 150 - m or y1 > 100 - m:
        return False
    g = 0.3
    seen = set()
    for i in range(int(math.floor((x0 - g) / CELL)), int(math.floor((x1 + g) / CELL)) + 1):
        for j in range(int(math.floor((y0 - g) / CELL)), int(math.floor((y1 + g) / CELL)) + 1):
            for o in OBST.get((i, j), ()):
                if id(o) in seen:
                    continue
                seen.add(id(o))
                if o[4] == 'body' and o[5] == own:
                    continue
                gp = _GAPS[o[4]]
                if x0 < o[2] + gp and x1 > o[0] - gp and y0 < o[3] + gp and y1 > o[1] - gp:
                    return False
    return True


_INK = {}


def ink_rel(txt, size, vertical, thick):
    """Ink box of the text as KiCad draws it, relative to the text's own position (centre-justified)."""
    key = (txt, size, vertical, thick)
    if key not in _INK:
        t = pcbnew.PCB_TEXT(b)
        t.SetText(txt)
        t.SetPosition(V(0, 0))
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(thick))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        if vertical:
            t.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
        _INK[key] = _text_box_of(t)
    return _INK[key]


def put_text(txt, size, vertical, thick, cx, cy):
    """Add the text so that its ink box is centred on (cx, cy)."""
    r = ink_rel(txt, size, vertical, thick)
    px, py = cx - (r[0] + r[2]) / 2, cy - (r[1] + r[3]) / 2
    t = pcbnew.PCB_TEXT(b)
    t.SetText(txt)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(V(px, py))
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(thick))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    if vertical:
        t.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    b.Add(t)
    bx = (px + r[0], py + r[1], px + r[2], py + r[3])
    TEXTS.append(bx)
    _add_obst(*bx, 'silk', 'text')
    return bx


def _gap(bx, body):
    dx = max(body[0] - bx[2], bx[0] - body[2], 0.0)
    dy = max(body[1] - bx[3], bx[1] - body[3], 0.0)
    return math.hypot(dx, dy)


def _near(bx, body, others):
    """Distance score of a label box to its own part, plus a penalty when another named part is about as close (a label
    between two buttons could be read as either one's)."""
    g = _gap(bx, body)
    pen = 0.0
    for o in others:
        d = _gap(bx, o)
        if d < g + 1.5:
            pen = max(pen, 3.0 + (g + 1.5 - d))
    return 2.0 * g + pen


def line_splits(words):
    out = [' '.join(words)]
    n = len(words)
    if n >= 2:
        for k in range(1, n):
            out.append(' '.join(words[:k]) + '\n' + ' '.join(words[k:]))
    if n >= 3:
        for k in range(1, n - 1):
            for m in range(k + 1, n):
                out.append(' '.join(words[:k]) + '\n' + ' '.join(words[k:m]) + '\n' + ' '.join(words[m:]))
    return out


def place_label(text, ref, orig, body, others=(), radius=16.0):
    """Nearest free spot beside the part: sizes 1.0 to 0.8 mm, one to three lines, flat or upright."""
    best = None
    ox, oy = (body[0] + body[2]) / 2, (body[1] + body[3]) / 2      # the search is centred on the part, the old box only breaks ties
    qx, qy = orig
    variants = []
    for size in (1.0, 0.9, 0.8):
        thick = 0.18 if size >= 0.9 else 0.15
        for tx in line_splits(text.split(' ')):
            lines = tx.count('\n') + 1
            for vert in (False, True):
                pen = (1.0 - size) * 10 + (lines - 1) * 1.2 + (1.5 if vert else 0.0)
                variants.append((pen, tx, size, vert, thick))
    variants.sort()
    for pen, tx, size, vert, thick in variants:
        if best is not None and pen >= best[0]:
            break
        r = ink_rel(tx, size, vert, thick)
        w, h = r[2] - r[0], r[3] - r[1]
        step = 0.3
        n = int(radius / step)
        for ia in range(-n, n + 1):
            for ib in range(-n, n + 1):
                cx, cy = ox + ia * step, oy + ib * step
                bx = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                sc = pen + _near(bx, body, others) + 0.05 * math.hypot(cx - qx, cy - qy)
                if best is not None and sc >= best[0]:
                    continue
                if box_ok(bx, ref if ref in INSIDE_OK else None):
                    best = (sc, tx, size, vert, thick, cx, cy)
    if best is None:
        return None
    sc, tx, size, vert, thick, cx, cy = best
    # fine pass: slide up to 0.4 mm in 0.1 steps to the spot nearest the part
    r = ink_rel(tx, size, vert, thick)
    w, h = r[2] - r[0], r[3] - r[1]
    b2 = best
    for ia in range(-4, 5):
        for ib in range(-4, 5):
            x, y = cx + ia * 0.1, cy + ib * 0.1
            bx = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
            s2 = pen_of(tx, size, vert) + _near(bx, body, others) + 0.05 * math.hypot(x - qx, y - qy)
            if s2 < b2[0] and box_ok(bx, ref if ref in INSIDE_OK else None):
                b2 = (s2, tx, size, vert, thick, x, y)
    sc, tx, size, vert, thick, cx, cy = b2
    put_text(tx, size, vert, thick, cx, cy)
    return (tx.replace('\n', '/'), size, vert, round(cx, 2), round(cy, 2))


def pen_of(tx, size, vert):
    return (1.0 - size) * 10 + (tx.count('\n')) * 1.2 + (1.5 if vert else 0.0)


PLACED = []
# Names may stand inside their own part's body only where the body does not hide them: the plug-in connectors' headers (read before
# a cable goes on) and the sound board.  A jack, the fuse holder, the DIP switch stand over the board and would cover the ink.
INSIDE_OK = ('J4', 'J5', 'J6', 'J8', 'J11', 'U2')


def stage_silk():
    """Pin names at J4 J5 J6 J8 J10 J11, J9's mark, then each part's name from placement.json 'labels' (nearest free spot).
    Every spot is tested against the real silk lines, silk texts, pads and bodies on the board (build_obstacles).  The jacks'
    own footprints already print + and -, so none is added here.  A text with no free spot is listed in SILK_FAILED."""
    build_obstacles()
    for p in PLC['parts']:
        if p['ref'] not in ('J4', 'J5', 'J6', 'J8', 'J10', 'J11'):
            continue
        for q in p['pins']:
            name = (q['net'] or '').replace('_', '\n')       # two short lines: the pins are only 3.8 mm apart
            if not name:
                continue
            done = False
            for dx, dy, vert in ((0, 1, True), (0, -1, True), (1, 0, False), (-1, 0, False)):
                for off in (1.9, 2.3, 2.8, 3.4, 4.2, 5.0, 6.0):
                    r = ink_rel(name, 0.8, vert, 0.15)
                    L = (r[3] - r[1]) if vert else (r[2] - r[0])
                    cx = q['x'] if vert else q['x'] + dx * (off + L / 2)
                    cy = q['y'] + dy * (off + L / 2) if vert else q['y']
                    bx = (cx - (r[2] - r[0]) / 2, cy - (r[3] - r[1]) / 2, cx + (r[2] - r[0]) / 2, cy + (r[3] - r[1]) / 2)
                    if box_ok(bx, p['ref']):
                        put_text(name, 0.8, vert, 0.15, cx, cy)
                        done = True
                        break
                if done:
                    break
            if not done:
                SILK_FAILED.append('%s.%s %s' % (p['ref'], q['pad'], name.replace(chr(10), '_')))
    j9 = [p for p in PLC['parts'] if p['ref'] == 'J9'][0]
    ys = [q['y'] for q in j9['pins']]
    r = ink_rel('DO NOT POPULATE', 0.8, True, 0.15)
    cy = (min(ys) + max(ys)) / 2
    for dx in (-2.6, -2.9, -3.2, 2.6, 2.9):
        bx = (j9['x'] + dx + r[0], cy + r[1], j9['x'] + dx + r[2], cy + r[3])
        if box_ok(bx, 'J9'):
            put_text('DO NOT POPULATE', 0.8, True, 0.15, j9['x'] + dx, cy)
            break
    else:
        SILK_FAILED.append('J9 mark')
    parts = {p['ref']: p for p in PLC['parts']}
    lab_refs = {l['ref'] for l in PLC['labels']}
    labels = sorted(PLC['labels'], key=lambda l: -len(l['text']))
    for l in labels:
        x0, y0, x1, y1 = l['box']
        p = parts[l['ref']]
        body = p.get('body') or p.get('courtyard_bbox') or l['box']
        others = [q.get('body') for q in PLC['parts'] if q['ref'] in lab_refs and q['ref'] != l['ref'] and q.get('body')]
        res = place_label(l['text'], l['ref'], ((x0 + x1) / 2, (y0 + y1) / 2), body, others)
        if res is None:
            SILK_FAILED.append(l['text'])
        else:
            PLACED.append((l['ref'],) + res)


# Order matters: the wire with the fewest ways out first.  The hand-drawn UV_DRV_OUT wire, the GND wire from U7 pin 3 and the C24/C25
# grounds wall in pins 5, 6 and 8, so they are drawn here after FR_DRV_OUT and V8_REG (REROUTE); if the router cannot place one, the hand
# version is drawn instead (HAND_FALLBACK).
TODO = [
    ('FR_DRV_OUT', (0.4, 0.3), [(('pad', 'U7', '5'), ('pad', 'R14', '1'))]),
    ('UV_DRV_OUT', (0.3,), [(('pad', 'U7', '7'), ('pad', 'R9', '1'))]),
    ('V8_REG', (0.3, 0.25), [(('pad', 'U7', '6'), ('pad', 'U7', '8')), (('tree',), ('pad', 'U7', '1')),
                             (('tree',), ('pad', 'C25', '1')), (('tree',), ('pad', 'C24', '1')),
                             (('tree',), ('pad', 'U11', '3')), (('tree',), ('pad', 'C34', '1'))]),
    ('UV_DRV', (0.25, 0.2), [(('pad', 'U7', '2'), ('pad', 'R17', '2')), (('tree',), ('pad', 'R18', '1'))]),
    ('FR_DRV', (0.25, 0.2), [(('pad', 'U7', '4'), ('pad', 'R19', '2')), (('tree',), ('pad', 'R20', '1'))]),
    ('GND', (1.0,), [(('pad', 'NT1', '2'), ('pad', 'U7', '3'))]),
    ('GND', (0.25,), [(('pad', 'C25', '2'), ('tree',)), (('pad', 'C24', '2'), ('tree',))]),
]
REROUTE_TODO = TODO
LANE_X = {'FR_DRV_OUT': 96.9, 'FR_DRV': 96.4, 'UV_DRV': 95.9, 'V8_REG': 95.4}      # where each wire likes to run in the strip lane (x, mm)
PLAN_TODO = [
    ('UV_DRV', (0.25, 0.2), [(('pad', 'U7', '2'), ('pad', 'R17', '2')), (('tree',), ('pad', 'R18', '1'))]),
    ('V8_REG', (0.3, 0.25), [(('pad', 'U7', '6'), ('pad', 'U7', '8')), (('tree',), ('pad', 'U7', '1')),
                             (('tree',), ('pad', 'C25', '1')), (('tree',), ('pad', 'C24', '1')),
                             (('tree',), ('pad', 'U11', '3')), (('tree',), ('pad', 'C34', '1'))]),
    ('FR_DRV', (0.25, 0.2), [(('xy', 94.55, 37.8), ('pad', 'R19', '2')), (('tree',), ('pad', 'R20', '1'))]),
    ('FR_DRV_OUT', (0.3,), [(('xy', 96.0, 37.75) if os.environ.get('PLAN_LANE', '0') != '1' else ('xy', 96.9, 86.0), ('pad', 'R14', '1'))]),
    ('GND', (0.25,), [(('pad', 'C25', '2'), ('pad', 'U7', '3')), (('pad', 'C24', '2'), ('pad', 'U7', '3'))]),
]
# What is drawn by default: nothing.  Every one of the four wires is stuck (BOARD_NOTES.md section 4 gives the pinch point and the
# smallest change for each).  DRV_WIRES=UV_DRV,FR_DRV,... draws the named wires anyway (experiments; UV_DRV and FR_DRV route but lower gate
# W.GND:U7.GND-J1.sleeve to 0.61 and 0.53 mm, below 0.78); DRV_REROUTE=1 DRV_TRIM=1 also redraws the walling hand wires and trims the bottom copper.
DEFAULT_TODO = [t for t in TODO if t[0] in (os.environ.get('DRV_WIRES') or '-').split(',')]
HAND_FALLBACK = {
    ('UV_DRV_OUT', 'U7.7-R9.1'): [('UV_DRV_OUT', 'top', 0.3, [(100.4, 34.37), (101.4, 34.37), (101.4, 37.7), (103.6, 37.7)])],
    ('GND', 'NT1.2-U7.3'): [('GND', 'top', 1.0, [(97.4, 39.0), (97.4, 35.5), (95.3, 35.5)])],
    ('GND', 'C25.2-tree'): [('GND', 'top', 0.25, [(102.5, 33.2), (102.5, 32.3), (98.0, 32.3), (98.0, 35.5)])],
    ('GND', 'C24.2-tree'): [('GND', 'top', 0.25, [(105.0, 32.9), (102.5, 32.9)])],
}
DRV_FAILED = []


DRV_REPORT = []
GND_NECK = tuple(float(v) for v in os.environ['GND_NECK'].split(',')) if os.environ.get('GND_NECK') else (83.0, 72.5, 90.0, 77.5)
DRV_ONLY = os.environ.get('DRV_ONLY')        # debugging: comma list of nets to route


def stage_drv():
    """Brief H item 2: the four wires at U7 (V8_REG, UV_DRV, FR_DRV, FR_DRV_OUT), found by drv_router.py (grid A*, every other net's
    copper a wall) and drawn as ordinary tracks.  A wire that finds no way is listed in DRV_REPORT (never drawn half way)."""
    import time
    if not (REROUTE or PLAN_S or os.environ.get('DRV_WIRES') or os.environ.get('DRV_MAP')):
        print('drv: no wire drawn (see BOARD_NOTES.md section 4)')
        return
    sys.path.insert(0, HERE)
    import drv_router as dr
    G = dr.G
    parts = {p['ref']: p for p in PLC['parts']}
    keep = [tuple(parts[r]['body']) for r in ('J2', 'J7', 'Q3', 'Q4', 'Q5') if parts[r].get('body')]
    t0 = time.time()
    # the GND wire from the strip ends at (86, 75) in the GND fill: gate check W.GND (U7.GND to J1's sleeve, 0.78 mm for 2 A) measures
    # the fill's neck there, so no other wire may cut the fill round that end
    neck = [GND_NECK] if GND_NECK else []
    R = dr.Router(pcbnew, b, SPECS, HOLES, keep, neck)
    padinfo = {}
    for ref, fp in FPS.items():
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            padinfo[(ref, p.GetNumber())] = (tomm(bb.GetX()), tomm(bb.GetY()), tomm(bb.GetX() + bb.GetWidth()), tomm(bb.GetY() + bb.GetHeight()),
                                             tomm(p.GetPosition().x), tomm(p.GetPosition().y), p.IsOnLayer(BCU))

    def nodes_of(ref, num):
        x0, y0, x1, y1, cx, cy, both = padinfo[(ref, num)]
        out = set()
        for l in ((0, 1) if both else (0,)):
            for i in range(int(math.ceil(x0 / G - 1e-9)), int(math.floor(x1 / G + 1e-9)) + 1):
                for j in range(int(math.ceil(y0 / G - 1e-9)), int(math.floor(y1 / G + 1e-9)) + 1):
                    out.add((l, i, j))
        return out

    def center(ref, num):
        return padinfo[(ref, num)][4:6]

    def length_of(netname):
        return sum(tomm(t.GetLength()) for t in b.GetTracks() if t.GetNetname() == netname and t.GetClass() != 'PCB_VIA')

    trees = {}          # net -> set of nodes already drawn

    def connect(netname, widths, src, dst, via_cost=60, window=None, via_ok=True):
        """src, dst: ('pad', ref, num) or ('tree',).  Draws the wire, True if it was found."""
        for w in widths:
            if src[0] == 'tree':
                s = set(trees[netname])
            elif src[0] == 'xy':
                s = {(l, i, j) for l in (0, 1) for i in range(int(round(src[1] / G)) - 2, int(round(src[1] / G)) + 3)
                     for j in range(int(round(src[2] / G)) - 2, int(round(src[2] / G)) + 3)}
            else:
                s = nodes_of(src[1], src[2])
            tg = set(trees[netname]) if dst[0] == 'tree' else nodes_of(dst[1], dst[2])
            t1 = time.time()
            pf = None
            if PLAN_S and netname in LANE_X:
                xt = LANE_X[netname]
                pf = lambda l, i, j, xt=xt: 12.0 * abs(i * G - xt) if (95.0 <= i * G <= 97.3 and 40.0 <= j * G <= 90.0) else 0.0
            path = R.route(netname, w, s, tg, via_ok=via_ok, window=window, via_cost=via_cost, prefer=pf)
            dt = time.time() - t1
            if path is None:
                DRV_REPORT.append('%s %s -> %s w=%.2f: no way (%d nodes, %.0f s)' % (netname, src[1:], dst[1:], w, R.last_nodes, dt))
                print(DRV_REPORT[-1], flush=True)
                if os.environ.get('DRV_FLOOD'):
                    cells = {}
                    for k in R.last_done:
                        l, rem = divmod(k, dr.NX * dr.NY)
                        j, i = divmod(rem, dr.NX)
                        cells.setdefault((int(j * G // 2), int(i * G // 2)), set()).add(l)
                    for cj in range(0, 50):
                        print('%3d ' % (cj * 2) + ''.join(('B' if cells[(cj, ci)] == {1} else 'T' if cells[(cj, ci)] == {0} else '*') if (cj, ci) in cells else '.' for ci in range(0, 75)))
                continue
            fm = R._fm
            lines, vias = R.polyline(path)
            # stubs from the pad centres, then pull straight where the corridor allows
            first = path[0]
            lastn = path[-1]
            drawn = []
            for k, (layer, pts) in enumerate(lines):
                pts = R.pull(layer, pts, fm)
                if k == 0 and src[0] == 'pad':
                    cx, cy = center(src[1], src[2])
                    if (cx, cy) != pts[0]:
                        pts = [(cx, cy)] + pts
                if k == len(lines) - 1 and dst[0] == 'pad':
                    cx, cy = center(dst[1], dst[2])
                    if (cx, cy) != pts[-1]:
                        pts = pts + [(cx, cy)]
                drawn.append((layer, pts))
            for layer, pts in drawn:
                lname = 'top' if layer == 0 else 'bottom'
                track(netname, lname, w, pts)
                for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                    R.add_seg(layer, netname, x0, y0, x1, y1, w)
            for (vx, vy) in vias:
                via(netname, vx, vy)
                VIAS.append((netname, vx, vy))
                for l in (0, 1):
                    R.add(l, netname, vx - 0.3, vy - 0.3, vx + 0.3, vy + 0.3)
            trees.setdefault(netname, set()).update(path)
            DRV_REPORT.append('%s %s -> %s: drawn %.2f wide, %d via(s), %d nodes, %.0f s' % (netname, src[1:], dst[1:], w, len(vias), R.last_nodes, dt))
            print(DRV_REPORT[-1], flush=True)
            return True
        return False

    todo = PLAN_TODO if PLAN_S else (REROUTE_TODO if REROUTE else DEFAULT_TODO)
    if REROUTE and os.environ.get('DRV_WIRES'):
        todo = [t for t in todo if t[0] in os.environ['DRV_WIRES'].split(',')]
    if os.environ.get('DRV_MAP'):
        nm, w, x0, y0, x1, y1, lay = os.environ['DRV_MAP'].split(',')
        fm = R.free_map(nm, float(w))[int(lay)]
        for y in range(int(float(y0) / 0.05), int(float(y1) / 0.05), 2):
            print('%6.2f ' % (y * 0.05) + ''.join('.' if fm[y * dr.NX + x] else '#' for x in range(int(float(x0) / 0.05), int(float(x1) / 0.05), 2)))
        return
    for netname, widths, conns in todo:
        if DRV_ONLY and netname not in DRV_ONLY.split(','):
            continue
        for src, dst in conns:
            if (src[0] == 'tree' or dst[0] == 'tree') and netname not in trees:
                continue
            ok = connect(netname, widths, src, dst)
            key = (netname, '%s.%s-%s' % (src[1], src[2], 'tree' if dst[0] == 'tree' else '%s.%s' % (dst[1], dst[2])) if src[0] == 'pad' else '')
            if not ok:
                DRV_FAILED.append(key)
                for nn, ln, w, pts in HAND_FALLBACK.get(key, ()):
                    track(nn, ln, w, pts)
                    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                        R.add_seg(0, nn, x0, y0, x1, y1, w)
                    print('  hand-drawn instead:', key, flush=True)
    print('drv: %d s, FR_DRV_OUT length %.1f mm' % (time.time() - t0, length_of('FR_DRV_OUT')), flush=True)


STAGES = [stage_uv, stage_fridge, stage_wires, stage_drv, stage_gnd, stage_silk]


def main():
    for s in STAGES:
        s()
    finalize_zones()
    # (later stages add GND, silk) ---- save, load again, fill, save
    pcbnew.SaveBoard(OUT, b)
    b2 = pcbnew.LoadBoard(OUT)
    pcbnew.ZONE_FILLER(b2).Fill(b2.Zones())
    pcbnew.SaveBoard(OUT, b2)
    want = {(round(x, 3), round(y, 3)): n for n, x, y in VIAS}
    bad = []
    for t in b2.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            k = (round(tomm(t.GetPosition().x), 3), round(tomm(t.GetPosition().y), 3))
            if k in want and want[k] != t.GetNetname():
                bad.append('via %s should be %s, file says %s' % (k, want[k], t.GetNetname()))
    if bad:
        print('VIAS WHOSE NET KiCad CHANGED (they sit on other copper):\n  ' + '\n  '.join(bad))
    for pl in PLACED:
        print('silk label', pl)
    if SILK_FAILED:
        print('SILK TEXTS WITHOUT A FREE SPOT: ' + '; '.join(SILK_FAILED))
    print('power copper: %d zones, %d vias -> %s' % (len(list(b2.Zones())), len(VIAS), os.path.relpath(OUT, ROOT)))


if __name__ == '__main__':
    main()
