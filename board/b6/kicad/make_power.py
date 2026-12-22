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
    for t in b.GetTracks():
        if t.GetClass() != 'PCB_VIA' and t.GetNetname() != netname:
            p0, p1 = t.GetStart(), t.GetEnd()
            ax, ay, bx, by = tomm(p0.x), tomm(p0.y), tomm(p1.x), tomm(p1.y)
            dx, dy = bx - ax, by - ay
            u = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / ((dx * dx + dy * dy) or 1.0)))
            if math.hypot(x - ax - u * dx, y - ay - u * dy) < r + tomm(t.GetWidth()) / 2 + 0.25:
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


# Room for the four wires at U7 (design/briefs/J_U7_lane_plan.md)
BOTTOM_EDGE_Y = 95.35                 # bottom copper stops here (not 96.1) where FR_DRV_OUT passes J2's and J7's peg holes
TRIM_X = {'PGND_UV': (90.2, 95.8), 'UV_SW': (109.8, 115.3)}
UV_INF_SHAVE = 92.0                   # UV_IN_F stripe, BOTTOM layer only: east edge 93.5 -> 92.0 (the signal lanes)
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
        if a['net'] in ('PGND_UV', 'UV_SW'):
            lo, hi = TRIM_X[a['net']]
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
        if a['net'] == 'UV_IN_F' and any(abs(r[2] - 93.5) < 0.06 for r in rects):
            # the top keeps its width (C11 pad 1 needs it); the stitching vias go on the narrower, common part
            copper(a['net'], ['top'], rects, prio=2)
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
    # brief O: no via copper within 0.1 mm of a factory-soldered pad.  Three of the four FR_SW vias at Q8 pad 5 had to move
    # off it.  All four stay in the FR_SW square on both layers with drills 0.5 apart, which takes the fourth along too; none
    # goes east of the square, where it would narrow FR_OUT_P (gate G4).  (net, x, y) of the square's corner -> new spot
    moved = {('FR_SW', 137.05, 83.3): (136.85, 83.0), ('FR_SW', 137.95, 83.3): (136.85, 83.82),
             ('FR_SW', 137.05, 84.2): (137.15, 84.57), ('FR_SW', 137.95, 84.2): (137.95, 84.27)}
    for n, cx, cy in sq:
        for dx, dy in ((-0.45, -0.45), (0.45, 0.45), (-0.45, 0.45), (0.45, -0.45)):
            x, y = moved.pop((n, round(cx + dx, 3), round(cy + dy, 3)), (cx + dx, cy + dy))
            via(n, x, y)
            VIAS.append((n, x, y))
    if moved:
        raise SystemExit('make_power: fridge vias to move not found: %s' % sorted(moved))
    copper('FR_IN', ['top'], [(125.2, 82.5, 127.8, 88.0)], prio=2)
    # FR_IN_F: F3 pin 2 up the bottom layer, up to Q6's drain pad through vias beside it
    copper('FR_IN_F', ['bottom'], [(126.6, 62.9, 128.6, 77.6), (126.6, 62.9, 130.3, 67.2)], prio=2)
    copper('FR_IN_F', ['top'], [(128.2, 62.9, 130.3, 67.1)], prio=2)
    vrow('FR_IN_F', 129.3, 63.7, 2, 0, 1.2)
    vrow('FR_IN_F', 128.89, 66.1, 1, 0, 0)          # third of the row: off the tip of Q6 pad 5's lead (brief O)
    # SRC_FR: bar over Q6's three source pads, down through vias, along the bottom, up to Q7's source column
    copper('SRC_FR', ['top'], [(129.6, 67.85, 133.25, 69.6), (134.9, 64.7, 137.3, 67.95)], prio=2)
    copper('SRC_FR', ['bottom'], [(129.6, 68.4, 136.4, 70.4), (134.4, 64.4, 136.4, 70.4)], prio=2)
    vrow('SRC_FR', 130.4, 69.2, 3, 1.0, 0)          # 0.1 mm clear of Q6 pads 1-3 and Q7 pads 1-3 (brief O)
    vrow('SRC_FR', 135.38, 65.4, 3, 0, 1.0)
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


def sig_via(netname, x, y):
    via(netname, x, y)
    VIAS.append((netname, x, y))


def stage_wires():
    """The short critical wires (brief item 3).  What is drawn here and what is left to the signal router is in BOARD_NOTES.md."""
    # --- NT1: PGND_UV copper from Q5's strip to NT1 pin 1 (1.0 wide landing), GND from U7 pin 3 to NT1 pin 2
    copper('PGND_UV', ['top'], [(99.6, 39.9, 101.6, 41.0)], prio=2)
    # --- GND: U7 pin 3 to NT1.2 round the WEST of pin 4, so the slot under U7's pins 4 and 5 stays free for FR_DRV_OUT
    track('GND', 'top', 1.0, [(95.12, 35.64), (93.4, 35.64), (93.4, 39.15), (97.4, 39.15)])
    # --- then down the strip to the GND fill (gate W.GND, 2 A): 1.0 wide, 0.8 in lane 2 through the gap at XF2 pin 2
    track('GND', 'top', 1.0, [(96.4, 44.9), (96.4, 39.5)])
    track('GND', 'top', 1.0, [(95.4, 46.4), (96.4, 44.9)])
    track('GND', 'top', 1.0, [(95.4, 58.0), (95.4, 46.4)])
    track('GND', 'top', 0.8, [(95.4, 58.0), (95.4, 59.85), (95.85, 60.3), (95.85, 75.0), (95.45, 75.4), (86.0, 75.4)])
    copper('GND', ['top'], [(95.4, 38.4, 96.6, 40.0)], prio=2)          # NT2 pin 2 to the GND wire
    # --- C24, C25 ground pads back to U7 pin 3, north of pin 1
    track('GND', 'top', 0.25, [(105.0, 32.9), (102.5, 32.9)])
    track('GND', 'top', 0.25, [(102.5, 32.9), (102.5, 32.2), (93.4, 32.2), (93.4, 35.64)])
    # --- PGND_FR: Q8's own source pins to NT2 pin 1 (brief G item 3), 1.0 wide, bottom layer. From NT2 down the strip
    # (lane 3 through the gap at XF2 pin 2), west under the signal wires south of XF2 pin 2, down the channel west of
    # XF2 pin 1, then x 85.6 to the bottom edge, past J3 at y 98.95, up x 132.8 and onto two vias by Q8's source pads.
    track('PGND_FR', 'bottom', 1.0, [(94.55, 44.6), (94.55, 56.0), (95.65, 57.1), (95.65, 60.8), (96.45, 61.6), (96.45, 76.3),
                                      (95.75, 77.0), (87.9, 77.0), (87.55, 77.35), (87.55, 81.5), (85.6, 83.45), (85.6, 98.95),
                                      (132.8, 98.95), (132.8, 82.6), (134.4, 81.0), (134.4, 79.5)])
    copper('PGND_FR', ['top'], [(94.0, 43.8, 95.1, 45.6)], prio=2)
    vrow('PGND_FR', 94.55, 44.7, 2, 0, 0.8)
    vrow('PGND_FR', 134.4, 79.7, 2, 0, 0.8)          # Q8 end: lands in the top PGND_FR copper beside source pads 1-3
    # --- U7 pin 7 (UV_DRV_OUT) to R9: on the bottom past C24/C25 pin 1, so those can join V8_REG on top
    track('UV_DRV_OUT', 'top', 0.3, [(100.07, 34.36), (101.46, 34.25)])
    sig_via('UV_DRV_OUT', 101.46, 34.25)          # 0.1 mm clear of U7 pad 7 (brief O)
    track('UV_DRV_OUT', 'bottom', 0.3, [(101.46, 34.25), (103.0, 36.9)])
    sig_via('UV_DRV_OUT', 103.0, 36.9)
    track('UV_DRV_OUT', 'top', 0.3, [(103.0, 36.9), (103.85, 37.99)])
    # --- R9 to R10 and on to Q5's gate through the 0.97 gap under the chip
    track('UV_GATE', 'top', 0.3, [(104.36, 39.81), (104.9, 39.81), (104.9, 38.3), (107.08, 38.3), (107.08, 37.4)])
    track('UV_GATE', 'top', 0.3, [(101.0, 49.16), (102.0, 49.16), (102.0, 40.6), (103.6, 40.6), (103.6, 40.0)])   # last step onto R9 pad 2 (it ended 0.12 short)
    # --- Q3's gate through the 0.97 gap under the chip to U9 pin 6; Q4's gate pad out to the left
    track('GATE_UV', 'top', 0.3, [(107.25, 1.7), (106.265, 1.7), (106.265, 6.95), (113.48, 6.95), (113.48, 9.6),
                                  (113.245, 9.835), (113.245, 13.2), (112.245, 14.2)])     # between R7's and C13's pads to D17.2
    track('GATE_UV', 'top', 0.3, [(112.245, 14.2), (111.3, 14.2), (111.3, 11.82), (110.135, 11.82)])          # D17.2 to U9 pin 6
    # --- the U9 corner (brief L): short wires as drawn, so no wire fences U9 in
    track('OV_UV', 'top', 0.25, [(110.135, 11.18), (112.3, 11.18)])                        # U9.7 to C13.1
    track('OV_UV', 'top', 0.25, [(110.135, 8.49), (112.565, 8.49)])                        # R6.2 to R7.1
    track('OV_UV', 'top', 0.25, [(112.4, 8.49), (112.4, 11.18)])                           # R7.1 to C13.1
    track('UV_IN_F', 'top', 0.25, [(108.1, 8.49), (108.1, 10.53), (107.865, 10.53)])       # R6.1 to U9.1
    track('UV_IN_F', 'top', 0.25, [(110.135, 12.47), (110.135, 15.7), (107.6, 15.7), (106.55, 14.65)])   # U9.5 to C12.2
    track('SRC_UV', 'top', 0.25, [(110.135, 10.53), (109.0, 10.53), (109.0, 9.74)])        # U9.8
    sig_via('SRC_UV', 109.0, 9.74)
    track('SRC_UV', 'bottom', 0.3, [(109.0, 9.74), (109.0, 5.5)])                          # into the SRC_UV bottom area
    track('GATE_UV', 'top', 0.3, [(135.69, 5.75), (134.0, 5.75), (134.0, 7.2)])
    # --- C18 / D4 loop: UV_12V top copper at C18 and under D4 joined to the bottom copper
    vrow('UV_12V', 104.75, 41.5, 3, 0, 0.9)
    for x in (111.0, 113.0, 115.0, 117.0):
        for y in (39.2, 41.5):
            if via_ok('UV_12V', x, y):
                via('UV_12V', x, y)
                VIAS.append(('UV_12V', x, y))


# The four wires at U7, by the lane plan of design/briefs/J_U7_lane_plan.md. Lanes through the gap at XF2 pin 2
# (x 94.95 to 97.0): top FR_DRV | GND | FR_DRV_OUT, bottom V8_REG | UV_DRV | PGND_FR. West of XF2, bottom layer,
# north to south under H12's rule area: FR_DRV (y 75.1), V8_REG (y 75.6), UV_DRV (y 76.1).
def wire_uv_drv():
    track('UV_DRV', 'top', 0.25, [(95.12, 34.36), (96.7, 34.36)])
    sig_via('UV_DRV', 96.7, 34.36)
    track('UV_DRV', 'bottom', 0.25, [(96.7, 34.36), (93.15, 34.36), (93.15, 61.0), (95.575, 63.425), (95.575, 75.4),
                                      (94.875, 76.1), (75.6, 76.1), (74.95, 76.75)])
    sig_via('UV_DRV', 74.95, 76.75)
    track('UV_DRV', 'top', 0.25, [(74.95, 76.75), (73.89, 76.5)])          # R17 pin 2
    track('UV_DRV', 'top', 0.25, [(74.95, 76.75), (76.07, 76.99)])         # R18 pin 1


def wire_fr_drv():
    track('FR_DRV', 'top', 0.25, [(95.12, 36.9), (96.4, 36.9), (96.65, 36.65)])
    sig_via('FR_DRV', 96.65, 36.65)
    track('FR_DRV', 'bottom', 0.25, [(96.65, 36.65), (93.7, 36.65), (93.7, 59.6), (94.6, 60.5)])
    sig_via('FR_DRV', 94.6, 60.5)
    track('FR_DRV', 'top', 0.25, [(94.6, 60.5), (94.6, 61.5), (95.075, 61.975), (95.075, 68.4), (94.475, 69.0), (90.0, 69.0),
                                   (89.5, 69.5), (89.5, 70.0)])
    sig_via('FR_DRV', 89.5, 70.0)
    track('FR_DRV', 'bottom', 0.25, [(89.5, 70.0), (89.5, 74.625), (89.0, 75.125), (74.1, 75.125), (72.97, 74.0)])
    sig_via('FR_DRV', 72.97, 74.0)
    track('FR_DRV', 'top', 0.25, [(72.97, 74.0), (71.89, 74.0)])           # R19 pin 2
    track('FR_DRV', 'top', 0.25, [(72.97, 74.0), (74.07, 74.0)])           # R20 pin 1


def wire_fr_drv_out():
    track('FR_DRV_OUT', 'top', 0.3, [(100.07, 36.9), (99.6, 36.9), (98.85, 37.65), (96.9, 37.65)])
    sig_via('FR_DRV_OUT', 96.9, 37.6)
    track('FR_DRV_OUT', 'bottom', 0.3, [(96.9, 37.6), (96.85, 38.0), (96.85, 59.0), (96.65, 59.5)])
    sig_via('FR_DRV_OUT', 96.65, 59.5)
    track('FR_DRV_OUT', 'top', 0.3, [(96.65, 59.5), (96.65, 76.6), (95.9, 77.35), (87.9, 77.35), (87.6, 77.65),
                                      (87.6, 86.8)])
    sig_via('FR_DRV_OUT', 87.6, 86.8)
    # along the bottom edge: at J2's and J7's peg holes it runs at y 95.9, above them (the UV copper is trimmed to 95.35 there)
    track('FR_DRV_OUT', 'bottom', 0.3, [(87.6, 86.8), (86.8, 87.75), (86.8, 96.55), (90.65, 96.55), (91.3, 95.9), (94.7, 95.9), (95.35, 96.55),
                                         (110.25, 96.55), (110.65, 95.9), (114.65, 95.9), (115.3, 96.55), (122.7, 96.55),
                                         (124.65, 95.9), (128.65, 95.9), (129.15, 96.4)])
    sig_via('FR_DRV_OUT', 129.15, 96.4)
    track('FR_DRV_OUT', 'top', 0.3, [(129.15, 96.4), (129.3, 96.55), (132.2, 96.55), (133.8, 88.9), (133.995, 88.39)])   # R14 pin 1


def wire_v8_reg():
    # pins 1, 8 and 6 on top (the bridge passes west of pin 7); C25 and C24 pin 1 from pin 6
    track('V8_REG', 'top', 0.25, [(95.12, 33.1), (100.07, 33.1)])
    track('V8_REG', 'top', 0.25, [(98.7, 33.1), (98.7, 35.64), (100.07, 35.64)])
    track('V8_REG', 'top', 0.25, [(100.07, 35.64), (101.3, 35.64), (101.8, 35.15), (102.5, 35.15), (104.75, 35.62)])
    sig_via('V8_REG', 96.7, 33.1)
    track('V8_REG', 'bottom', 0.25, [(96.7, 33.1), (92.6, 33.1), (92.6, 61.35), (95.075, 63.825), (95.075, 74.9), (94.375, 75.6),
                                      (58.5, 75.6), (57.8, 74.9), (54.7, 74.9), (54.04, 75.56), (54.04, 76.54)])
    track('V8_REG', 'top', 0.25, [(54.04, 76.54), (49.15, 76.46)])         # C34 pin 1 to U11 pin 3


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


STAGES = [stage_uv, stage_fridge, stage_wires, wire_uv_drv, wire_fr_drv, wire_fr_drv_out, wire_v8_reg, stage_gnd, stage_silk]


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
