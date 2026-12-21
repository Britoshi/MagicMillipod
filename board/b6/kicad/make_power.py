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


PITCH = {'SRC_UV': 2.0, 'PGND_UV': 2.0}
DROP = {}     # PGND_UV plate beside D2 and C11 (x 95-97.25, y 44.5-53.5): D2.2's pad already touches the PGND_UV strip; the wire strip needs the room


def stage_uv():
    CA = PLC['copper_areas']
    todo = []
    for i, a in enumerate(CA[:25]):
        if a['net'] == 'GND' or i in DROP:
            continue
        rects = uv_rects(a, i)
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


def stage_wires():
    """The short critical wires (brief item 3).  What is drawn here and what is left to the signal router is in BOARD_NOTES.md."""
    # --- NT1: PGND_UV copper from Q5's strip to NT1 pin 1 (1.0 wide landing), GND from U7 pin 3 to NT1 pin 2
    copper('PGND_UV', ['top'], [(99.6, 39.9, 101.6, 41.0)], prio=2)
    # --- GND: U7 pin 3 and NT1.2/NT2.2, then down the strip beside XF2's upper clip to the GND fill (top layer, 1.0 wide)
    track('GND', 'top', 1.0, [(97.4, 39.0), (97.4, 35.5), (95.3, 35.5)])
    track('GND', 'top', 1.0, [(96.4, 44.9), (96.4, 39.5)])
    track('GND', 'top', 1.0, [(95.4, 46.4), (96.4, 44.9)])
    track('GND', 'top', 1.0, [(86.0, 75.0), (95.4, 75.0), (95.4, 46.4)])
    copper('GND', ['top'], [(95.4, 38.4, 96.6, 40.0)], prio=2)          # NT2 pin 2 to the GND wire
    # --- C24, C25 ground pads to the same GND wire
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
    track('UV_DRV_OUT', 'top', 0.3, [(100.4, 34.37), (101.4, 34.37), (101.4, 37.7), (103.6, 37.7)])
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
TEXTS = []      # boxes of silk texts placed so far (x0, y0, x1, y1)


def text_box(txt, cx, cy, size, vertical):
    """Box of the text as KiCad itself draws it (stroke font), centred on (cx, cy)."""
    t = pcbnew.PCB_TEXT(b)
    t.SetText(txt)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(0.15))
    bb = t.GetBoundingBox()
    w, h = tomm(bb.GetWidth()) + 0.1, tomm(bb.GetHeight()) + 0.1
    w, h = w * 0.8, h * 0.8            # GetBoundingBox adds room round the ink: measured against KiCad's own render, 80 % is the ink
    return (cx - h / 2, cy - w / 2, cx + h / 2, cy + w / 2) if vertical else (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def box_free(bx, skip=(), own=None):
    x0, y0, x1, y1 = bx
    if x0 < SILK['edge_margin'] or y0 < SILK['edge_margin'] or x1 > 150 - SILK['edge_margin'] or y1 > 100 - SILK['edge_margin']:
        return False
    for ref, num, pn, a0, b0, a1, b1 in PADS:
        if ref in skip:
            continue
        if x0 < a1 + 0.3 and x1 > a0 - 0.3 and y0 < b1 + 0.3 and y1 > b0 - 0.3:
            return False
    for p in PLC['parts']:
        bb = p.get('body')
        if bb and p['ref'] != own and x0 < bb[2] + 0.1 and x1 > bb[0] - 0.1 and y0 < bb[3] + 0.1 and y1 > bb[1] - 0.1:
            return False
    for hx, hy, cb in HOLES:
        if cb and x0 < cb[2] and x1 > cb[0] and y0 < cb[3] and y1 > cb[1]:
            return False
    for t in TEXTS:
        if x0 < t[2] + 0.2 and x1 > t[0] - 0.2 and y0 < t[3] + 0.2 and y1 > t[1] - 0.2:
            return False
    return True


def silk_text(txt, cx, cy, size=None, vertical=False, thick=None, force=False, own=None, half=None):
    size = size or SILK['label_size']
    bx = text_box(txt, cx, cy, size, vertical) if half is None else (cx - half[0], cy - half[1], cx + half[0], cy + half[1])
    if not force and not box_free(bx, own=own):
        return False
    t = pcbnew.PCB_TEXT(b)
    t.SetText(txt)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(V(cx, cy))
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(thick or SILK['label_thickness']))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    if vertical:
        t.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    b.Add(t)
    TEXTS.append(bx)
    return True


SILK_FAILED = []


def stage_silk():
    """Plain names from placement.json 'labels' (their boxes), signal names at every wire position of J4 J5 J6 J8 J10 J11,
    plus and minus at the power jacks, J9 marked.  A text that finds no free spot is listed in SILK_FAILED (printed)."""
    for l in PLC['labels']:
        x0, y0, x1, y1 = l['box']
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        size = SILK['label_size']
        # the box is the room the placement reserved: shrink the text until it fits its width
        if l['ref'] in ('J4', 'J5', 'J6', 'J8', 'J11'):          # the name goes along the top edge; the signal names take the room below it
            bw = text_box(l['text'], 0, 0, size, False)
            cy = 1.5
            cx = max(cx, 8.0 + (bw[2] - bw[0]) / 2) if l['ref'] == 'J8' else cx
        if not silk_text(l['text'], cx, cy, size, force=True):
            SILK_FAILED.append(l['text'])
        else:
            pass
    for p in PLC['parts']:
        if p['ref'] not in ('J4', 'J5', 'J6', 'J8', 'J10', 'J11'):
            continue
        for q in p['pins']:
            name = (q['net'] or '').replace('_', '\n')       # two short lines: the pins are only 3.8 mm apart
            if not name:
                continue
            done = False
            for dx, dy, vert in ((0, 1, True), (0, -1, True), (1, 0, False), (-1, 0, False)):
                for off in (1.9, 2.3, 2.8, 3.4, 4.2, 5.0):
                    bw = text_box(name, 0, 0, 0.8, vert)
                    L = (bw[3] - bw[1]) if vert else (bw[2] - bw[0])
                    cx = q['x'] + dx * (off + (0 if vert else L / 2)) if not vert else q['x']
                    cy = q['y'] + dy * (off + L / 2) if vert else q['y']
                    if silk_text(name, cx, cy, 0.8, vertical=vert, thick=0.15, own=p['ref']):
                        done = True
                        break
                if done:
                    break
            if not done:
                SILK_FAILED.append('%s.%s %s' % (p['ref'], q['pad'], name.replace(chr(10), '_')))
    for p in PLC['parts']:
        if p['ref'] in ('J1', 'J2', 'J3', 'J7', 'J12'):
            px = p['x']
            pin1 = [q for q in p['pins'] if q['pad'] == '1'][0]
            sl = [q for q in p['pins'] if q['pad'] == '2'][0]
            dx = -3.0 if p['ref'] != 'J12' else -3.2
            if p['ref'] == 'J1':
                dx = -2.8
            for txt, q, cands, hf in (('+', pin1, (-2.6, -2.8, -3.0, 2.6, 2.9, -3.3), (0.55, 0.55)),
                                      ('-', sl, (-2.98, -3.2, -2.7, -3.4, 3.0, 3.3, 2.7, (0.0, -3.4), (0.0, -3.7)), (0.4, 0.4))):
                if not any(silk_text(txt, q['x'] + (ddx if isinstance(ddx, float) else ddx[0]), q['y'] + (0.0 if isinstance(ddx, float) else ddx[1]), 1.2, thick=0.2, own=p['ref'], half=hf) for ddx in cands):
                    SILK_FAILED.append('%s %s' % (p['ref'], txt))
    j9 = [p for p in PLC['parts'] if p['ref'] == 'J9'][0]
    ys = [q['y'] for q in j9['pins']]
    if not silk_text('DO NOT POPULATE', j9['x'] - 2.6, (min(ys) + max(ys)) / 2, 0.8, vertical=True, thick=0.15):
        SILK_FAILED.append('J9 mark')


STAGES = [stage_uv, stage_fridge, stage_wires, stage_gnd, stage_silk]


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
    if SILK_FAILED:
        print('SILK TEXTS WITHOUT A FREE SPOT: ' + '; '.join(SILK_FAILED))
    print('power copper: %d zones, %d vias -> %s' % (len(list(b2.Zones())), len(VIAS), os.path.relpath(OUT, ROOT)))


if __name__ == '__main__':
    main()
