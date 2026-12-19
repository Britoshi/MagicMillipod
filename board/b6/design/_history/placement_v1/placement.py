#!/usr/bin/env python3
"""B.6 part placement: writes b6/design/placement.json, courtyards.json, placement.svg (and --png).

    KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
    $KP -I b6/design/placement.py [--png] [--quiet]

Frame: mm, origin = board top-left seen from the component side, x right, y DOWN. Rotation in placement.json is KiCad's: degrees,
counter-clockwise on screen (area_budget.py counts clockwise; rotation = (360 - t) % 360).

It starts from the floorplan of area_budget.py (read, not copied: its courtyards, zones, hand-placed UV parts, copper rectangles and
nearness rules), packs every other part with its nearness rules and then improves the loose parts by moving each one to the spot that
shortens its signal wires, with courtyards kept apart. The fridge zone, the SETUP zone and the copper are finished by hand below
(HAND). Every rule of C_placement.md that can be computed is checked at the end (check()) and the numbers are printed.
"""
import copy
import json
import math
import os
import random
import sys

sys.dont_write_bytecode = True
MY_ARGS = sys.argv[1:]
sys.argv = sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import area_budget as ab  # noqa: E402
import pcbnew  # noqa: E402

B6 = os.path.abspath(os.path.join(HERE, '..'))
PRETTY = os.path.join(B6, 'kicad', 'MagicMillipod.pretty')
OUT_JSON, OUT_SVG, OUT_CY = (os.path.join(HERE, n) for n in ('placement.json', 'placement.svg', 'courtyards.json'))
SCRATCH = 'SCRATCH/b6place'
W, H, Y_OFF = ab.W, ab.H, ab.Y_OFF
G = ab.G
mm, FromMM = pcbnew.ToMM, pcbnew.FromMM
PIN = ab.PINS                                                  # pinmap parts
NET = ab.NETS                                                  # netlist parts
random.seed(6)


def say(*a):
    if '--quiet' not in MY_ARGS:
        print(*a)


# ------------------------------------------------------------------------------------------------ plan: floorplan plus my changes

PLAN = copy.deepcopy(ab.PLAN['A'])
PLAN['rules'] = list(PLAN['rules'])
# settled item 10: the PGND_UV strip is only 3.0 wide beside Q5's gate pad on top; widen it on the top layer to x 96.05 from y 47.5 to 50.5
PLAN['plates'] = list(PLAN['plates']) + [('PGND_UV', 'T', (96.05, 47.5, 97.25, 50.5))]

# bypass and supply capacitors at their chips: (part, net, to, limit). Pad centre to pad centre, mm.
BYPASS = [
    ('C26', '+5V', 'U4.14', 5), ('C27', '+5V_MEGA', 'U6.14', 5), 
    ('C19', 'FR_IN_F', 'U10', 5), ('C19', 'PGND_FR', 'U10', 5), ('C20', 'VCAP_FR', 'U10', 5), ('C20', 'FR_IN_F', 'U10', 5), ('C21', 'OV_FR', 'U10', 5),
    ('C1', 'VIN_SETUP_F', 'U8', 5), ('C2', 'VCAP_S', 'U8', 5), ('C2', 'VIN_SETUP_F', 'U8', 5), ('C3', 'OV_S', 'U8', 5),
    ('C34', 'V8_REG', 'U11.3', 5), ('C35', 'VIN_PROT', 'U11.1', 5), ('C5', 'VIN_PROT', 'U3.1', 8), ('C7', 'VIN_PROT', 'U5.1', 8), ('C6', '+5V', 'U3.3', 10),
    ('C9', '+5V_SFX', 'U2.1', 5), ('C8', '+5V_SFX', 'U2.1', 12),
    ('C23', 'FR_24V', 'D8', 5),
]
PLAN['rules'] += BYPASS
ZONE = dict(ab.ZONE_OF)
ZONE.update(C8='TOPSTRIP', C9='VINPIN', C26='RINGS', C27='MIXED')
ZONE.update({r: 'SETUP' for r in ()})
SOUND_TOP = (0.5, 23.6, 14.0, 31.1)                       # above the sound board's top row, beside its Vin pin: C8 can stand here
PLAN['zones'] = dict(PLAN['zones'])
PLAN['zones']['TOPSTRIP'] = [SOUND_TOP]
PLAN['zones']['VINPIN'] = [ab.UNDER]
PLAN['zones']['SETUP'] = list(PLAN['zones']['SETUP'])
RULED = list(ab.RULED) + ['C8', 'C9', 'C26', 'C27', 'C19', 'C20', 'C21', 'C1', 'C2', 'C3', 'C34', 'C35', 'C5', 'C7', 'C6', 'C23']
RULED = [r for r in RULED if r not in ('C8', 'U8')]

EDGE_MIN = 1.4                                              # loose parts keep their courtyards 1.2 from the board edge (body 1.0 rule)
KP_ANGLE = lambda t: (360 - t) % 360                     # ab's clockwise turn -> KiCad's counter-clockwise angle


# ------------------------------------------------------------------------------------------------ footprints, real geometry

_fp = {}


def footprint(ref):
    name = PIN[ref]['footprint']
    if name not in _fp:
        lib, fpn = name.split(':', 1)
        _fp[name] = pcbnew.FootprintLoad(PRETTY if lib == 'MagicMillipod' else os.path.join(ab.STOCK, lib + '.pretty'), fpn)
    return _fp[name]


def placed_footprint(ref, x, y, kicad_angle):
    """A fresh copy of the footprint, put where the placement puts it (this is how KiCad itself would read it)."""
    fp = pcbnew.FOOTPRINT(footprint(ref))
    fp.SetPosition(pcbnew.VECTOR2I(FromMM(x), FromMM(y)))
    fp.SetOrientationDegrees(kicad_angle)
    return fp


def box_of(b):
    return (mm(b.GetLeft()), mm(b.GetTop()), mm(b.GetRight()), mm(b.GetBottom()))


def geometry(ref, x, y, angle):
    """pads [(number, net, (x0,y0,x1,y1), (cx,cy), drill, shape, size)], body box (F.Fab) and courtyard polygons, all at the placed position."""
    fp = placed_footprint(ref, x, y, angle)
    key2net = {}
    for key, n in PIN[ref]['pads'].items():
        for k in (n if isinstance(n, list) else [n]):
            key2net[k] = (key, NET[ref]['pins'].get(key))
    pads = []
    for p in fp.Pads():
        if not p.GetNumber():
            continue
        c = p.GetPosition()
        key, net = key2net.get(p.GetNumber(), (None, None))
        pads.append(dict(pad=p.GetNumber(), name=key, net=net, box=box_of(p.GetBoundingBox()), c=(mm(c.x), mm(c.y)), drill=mm(p.GetDrillSize().x),
                         shape=str(p.GetShape()), size=(mm(p.GetSize().x), mm(p.GetSize().y))))
    fab = [g.GetBoundingBox() for g in fp.GraphicalItems() if g.GetLayerName() == 'F.Fab' and g.GetClass() == 'PCB_SHAPE']
    body = None
    if fab:
        body = (min(mm(b.GetLeft()) for b in fab), min(mm(b.GetTop()) for b in fab), max(mm(b.GetRight()) for b in fab), max(mm(b.GetBottom()) for b in fab))
    fp.BuildCourtyardCaches()
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    polys = []
    for i in range(cy.OutlineCount()):
        o = cy.Outline(i)
        polys.append([(mm(o.CPoint(j).x), mm(o.CPoint(j).y)) for j in range(o.PointCount())])
    return pads, body, polys


# ------------------------------------------------------------------------------------------------ the state of the board while it is being filled

class Board:
    def __init__(self):
        self.problems = []
        self.M, self.boxes, self.where = ab.fixed(PLAN, self.problems)
        self.at = {}                    # ref -> (x, y, t clockwise)     origin and turn
        self.box = {}                   # ref -> courtyard box (exact)
        for ref, (x, y, t) in PLAN['set'].items():
            self.at[ref] = (x, y, t)
            self.box[ref] = ab.turned(ab.C[ref][0], t, x, y)
        # fixed parts: jacks, top edge, headers, sound board, holes
        for ref, x in PLAN['jacks'].items():
            self.at[ref] = (x, H, 0)
        for ref, x in ab.TOP_EDGE:
            c = ab.C[ref][0]
            if ref == 'J8':
                self.at[ref] = (x - c[0], -c[1], 0)
            else:
                self.at[ref] = (x + c[2], c[3], 180)
        for ref, ((mx, my), _) in ab.drawings.MEGA.items():
            self.at[ref] = ab.mega(mx, my) + (0,)
        self.at['U2'] = ab.U2_VIN + (0,)
        for ref, (x, y) in ab.HOLES.items():
            self.at[ref] = (x, y, 0)
        for ref, (x, y, t) in self.at.items():
            if ref in ab.C and ref not in self.box:
                self.box[ref] = ab.turned(ab.C[ref][0], t, x, y)
        self.where['U2'] = (ab.U2_BOX, ab.pads('U2', *ab.U2_VIN, 0))
        for ref, (x, y, t) in self.at.items():
            if ref in PIN and PIN[ref].get('pads') and ref not in self.where:
                self.where[ref] = (self.box[ref], ab.pads(ref, x, y, t))
        self.fixed_refs = set(self.at)
        self.idx = {}
        for ref, (b, ps) in self.where.items():
            self._index(ref, ps)
        self.copper_refs = set(ab.COPPER)

    def _index(self, ref, ps):
        for k, n, b, h in ps:
            if n:
                self.idx.setdefault(n, {}).setdefault(ref, []).append(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2))

    def _unindex(self, ref):
        for n in list(self.idx):
            self.idx[n].pop(ref, None)

    def put(self, ref, x, y, t, spare):
        self.at[ref] = (x, y, t)
        b = ab.turned(ab.C[ref][0], t, x, y)
        self.box[ref] = b
        self.where[ref] = (b, ab.pads(ref, x, y, t))
        self._index(ref, self.where[ref][1])
        self.M.put((b[0] - spare / 2, b[1] - spare / 2, b[2] + spare / 2, b[3] + spare / 2))

    def take(self, ref, spare):
        b = self.box[ref]
        self.M.unput((b[0] - spare / 2, b[1] - spare / 2, b[2] + spare / 2, b[3] + spare / 2))
        self._unindex(ref)
        del self.at[ref], self.box[ref], self.where[ref]


def unput(self, r):
    m, c, d = self.rect(*r)
    for j in range(c, d):
        self.rows[j] &= ~m


ab.Map.unput = unput

SKIP_NETS = {'GND'}
HEAVY = {'PGND_UV', 'PGND_FR', 'UV_12V', 'UV_IN_F', 'UV_SW', 'FR_24V', 'FR_IN_F', 'VIN_PROT', 'V8_REG', '+5V', '+5V_MEGA', '+5V_SFX', 'VIN_SETUP_F', 'VIN_MEGA'}
NETSIZE = {}
for _r, _p in NET.items():
    for _k, _n in _p['pins'].items():
        if _n:
            NETSIZE[_n] = NETSIZE.get(_n, 0) + 1


def net_weight(n):
    if not n or n in SKIP_NETS:
        return 0.0
    if NETSIZE.get(n, 0) > 14:
        return 0.0
    return 0.4 if n in HEAVY else 1.0


def cost_of(B, ref, ps):
    """Sum over my signal pads of the distance to the nearest pad of the same net on any other placed part."""
    tot = 0.0
    for k, n, b, hole in ps:
        w = NW.get(n)
        if w is None:
            w = NW[n] = net_weight(n)
        if not w:
            continue
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        best = None
        for o, cs in B.idx.get(n, {}).items():
            if o == ref:
                continue
            for (x2, y2) in cs:
                d = math.hypot(x2 - cx, y2 - cy)
                if best is None or d < best:
                    best = d
        if best is not None:
            tot += w * best
    return tot


NW = {}


def shifted(ps, x, y):
    return [(k, n, (b[0] + x, b[1] + y, b[2] + x, b[3] + y), h) for k, n, b, h in ps]


def hard_ok(B, ref, trial_ps):
    for q in PLAN['rules']:
        if q[0] != ref:
            continue
        o = q[2].partition('.')[0] if isinstance(q[2], str) else None
        tw = {ref: (None, trial_ps)}
        if o in B.where:
            tw[o] = B.where[o]
        d = ab.span_of(q, tw, PLAN)
        if d is not None and d > q[3]:
            return False
    return True


def search(B, ref, zones, spare, window=None, rots=(0, 90, 180, 270), step=0.5, use_cost=True, hard=True):
    """Best free spot for ref: (cost, x, y, t). window = (cx, cy, r) limits the search to a square round a point."""
    best = None
    for t in rots:
        b0 = ab.turned(ab.C[ref][0], t, 0, 0)
        ps0 = ab.pads(ref, 0, 0, t)
        a, c = b0[2] - b0[0] + spare, b0[3] - b0[1] + spare
        for zx0, zy0, zx1, zy1 in zones:
            zx0, zy0, zx1, zy1 = max(zx0, EDGE_MIN), max(zy0, EDGE_MIN), min(zx1, W - EDGE_MIN), min(zy1, H - EDGE_MIN)
            if window:
                zx0, zy0, zx1, zy1 = max(zx0, window[0] - window[2]), max(zy0, window[1] - window[2]), min(zx1, window[0] + window[2]), min(zy1, window[1] + window[2])
            nx, ny = int((zx1 - zx0 - a) / step) + 1, int((zy1 - zy0 - c) / step) + 1
            for j in range(max(0, ny)):
                by = zy0 + j * step
                for i in range(max(0, nx)):
                    bx = zx0 + i * step
                    bx, by_ = round(bx / G) * G, round(by / G) * G
                    x, y = bx - b0[0] + spare / 2, by_ - b0[1] + spare / 2
                    ps = shifted(ps0, x, y)
                    cst = cost_of(B, ref, ps) if use_cost else 0.0
                    if best is not None and cst >= best[0] - 1e-9:
                        continue
                    r = (bx, by_, bx + a, by_ + c)
                    if not B.M.free(r) or not ab.allowed(ref, (r[0] + spare / 2, r[1] + spare / 2, r[2] - spare / 2, r[3] - spare / 2)):
                        continue
                    if hard and not hard_ok(B, ref, ps):
                        continue
                    best = (cst, x, y, t)
    return best


# ------------------------------------------------------------------------------------------------ the packing, then the improvement

def candidates(B, ref, zones, spare, step=0.5):
    """Every free spot of ref in the zones, cheapest first: [(cost, x, y, t)]."""
    out = []
    for t in (0, 90, 180, 270):
        b0 = ab.turned(ab.C[ref][0], t, 0, 0)
        ps0 = ab.pads(ref, 0, 0, t)
        a, c = b0[2] - b0[0] + spare, b0[3] - b0[1] + spare
        for zx0, zy0, zx1, zy1 in zones:
            for j in range(max(0, int((zy1 - zy0 - c) / step) + 1)):
                for i in range(max(0, int((zx1 - zx0 - a) / step) + 1)):
                    bx, by = round((zx0 + i * step) / G) * G, round((zy0 + j * step) / G) * G
                    r = (bx, by, bx + a, by + c)
                    if not B.M.free(r) or not ab.allowed(ref, (r[0] + spare / 2, r[1] + spare / 2, r[2] - spare / 2, r[3] - spare / 2)):
                        continue
                    x, y = bx - b0[0] + spare / 2, by - b0[1] + spare / 2
                    out.append((cost_of(B, ref, shifted(ps0, x, y)), x, y, t))
    out.sort()
    return out


CLUSTERS = {'U10': ['C19', 'C20', 'C21'], 'U8': ['C1', 'C2', 'C3'], 'U3': ['C5', 'C6'], 'U5': ['C7'], 'U4': ['C26'], 'U6': ['C27']}


def place_cluster(B, chip, caps, spare, tries=120):
    zs = PLAN['zones'].get(ZONE[chip], PLAN['zones']['SETUP'])
    if chip in ('U3', 'U5'):
        zs = [(EDGE_MIN, 54.0, 80.0, 99.0)]
    for n, (cst, x, y, t) in enumerate(candidates(B, chip, zs, spare)[:tries]):
        B.put(chip, x, y, t, spare)
        done = []
        for cap in caps:
            cx, cy = (B.box[chip][0] + B.box[chip][2]) / 2, (B.box[chip][1] + B.box[chip][3]) / 2
            g = search(B, cap, [(0.5, 0.5, W - 0.5, H - 0.5)], spare, window=(cx, cy, 14.0), step=0.25)
            if not g:
                break
            B.put(cap, g[1], g[2], g[3], spare)
            done.append(cap)
        if len(done) == len(caps):
            return True
        for cap in done:
            B.take(cap, spare)
        B.take(chip, spare)
    return False


def partner_center(B, ref):
    """Where the placed partners of ref's signal nets are, as the middle of their pads (None if none is placed)."""
    xs, ys = [], []
    for k, n in NET[ref]['pins'].items():
        if not n or not net_weight(n):
            continue
        for o, cs in B.idx.get(n, {}).items():
            if o != ref:
                for c in cs:
                    xs.append(c[0])
                    ys.append(c[1])
    if not xs:
        return None
    xs.sort()
    ys.sort()
    return xs[len(xs) // 2], ys[len(ys) // 2]


BROKEN = []
ANCHORS = ['U3', 'U5', 'U8', 'U10', 'U4', 'U6', 'J10', 'J9', 'SW2', 'SW1', 'SW3', 'SW4', 'F1', 'D1', 'D16', 'D7', 'C4', 'C6']


def initial_pack(B, spare):
    left = []

    def one(ref, step, radius):
        zs = PLAN['zones'].get(ZONE[ref], PLAN['zones']['SETUP'])
        if any(q[0] == ref for q in PLAN['rules']):
            zs = [(0.5, 0.5, W - 0.5, H - 0.5)]                  # a part with a nearness rule goes wherever it can keep it
        pc = partner_center(B, ref)
        got = None
        if pc and radius:
            got = search(B, ref, zs, spare, window=(pc[0], pc[1], radius), step=step)
        if not got:
            got = search(B, ref, zs, spare, step=0.5 if radius else step, use_cost=bool(pc))
        if not got:                                              # last resort: drop the nearness rule, and say so
            got = search(B, ref, [(0.5, 0.5, W - 0.5, H - 0.5)], spare, step=0.5, use_cost=bool(pc), hard=False)
            if got:
                BROKEN.append(ref)
        if got:
            B.put(ref, got[1], got[2], got[3], spare)
        else:
            left.append(ref)
    for chip, caps in CLUSTERS.items():
        if chip not in B.at and not place_cluster(B, chip, [c for c in caps if c not in B.at], spare):
            left.append(chip)
    for ref in ANCHORS:
        if ref in ab.C and ref not in B.at:
            one(ref, 0.25, 12.0)
    for ref in [r for r in RULED if r in ab.C and r not in B.at]:
        one(ref, 0.25, 14.0)
    for zone in ab.ORDER:
        refs = list(ab.GROUPS[zone]) + {'UV': ['Q3', 'Q4', 'Q5'], 'SETUP': ['U11']}.get(zone, [])
        for ref in sorted(refs, key=lambda r: -ab.size(r)[0] * ab.size(r)[1]):
            if ref in B.at or ref in left or ref in ('Q3', 'Q4', 'Q5', 'U11'):
                continue
            one(ref, 0.25, 12.0)
    return left


def improve(B, spare, passes=2):
    movable = [r for r in B.at if r not in B.fixed_refs and r not in PLAN['set'] and r not in ab.COPPER and r in ab.C]
    random.shuffle(movable)
    for p in range(passes):
        moved = 0
        for ref in movable:
            x, y, t = B.at[ref]
            old = cost_of(B, ref, B.where[ref][1])
            zs = PLAN['zones'].get(ZONE[ref], PLAN['zones']['SETUP'])
            # window round the centroid of the nearest partners
            B.take(ref, spare)
            cx, cy = (B.box.get(ref) or ab.turned(ab.C[ref][0], t, x, y))[0:2] if ref in B.box else (x, y)
            got = search(B, ref, zs, spare, window=(x, y, 9.0), step=0.5)
            if got and got[0] < old - 0.05:
                B.put(ref, got[1], got[2], got[3], spare)
                moved += 1
            else:
                B.put(ref, x, y, t, spare)
        say('   improve pass %d: moved %d parts' % (p + 1, moved))




# ------------------------------------------------------------------------------------------------ hand placement: boxes given by their top-left corner

def origin_for_box(ref, x0, y0, t):
    b = ab.turned(ab.C[ref][0], t, 0, 0)
    return x0 - b[0], y0 - b[1], t


def seed(B, ref, x0, y0, t, spare=0.25):
    x, y, t = origin_for_box(ref, x0 + spare / 2, y0 + spare / 2, t)
    if not B.M.free((x0, y0, x0 + (ab.turned(ab.C[ref][0], t, 0, 0)[2] - ab.turned(ab.C[ref][0], t, 0, 0)[0]) + spare, y0 + (ab.turned(ab.C[ref][0], t, 0, 0)[3] - ab.turned(ab.C[ref][0], t, 0, 0)[1]) + spare)):
        say('   seed %s at (%.2f, %.2f) is not free' % (ref, x0, y0))
    B.put(ref, x, y, t, spare)


# ------------------------------------------------------------------------------------------------ the finished parts list

LABELS = {'J1': 'SETUP 9V', 'J2': 'UV IN', 'J7': 'UV OUT', 'J3': 'FRIDGE IN', 'J12': 'FRIDGE OUT', 'J4': 'BUTTON + RING 3', 'J5': 'RING 1', 'J6': 'RING 2', 'J8': 'STAFF BTN CABLE',
          'J11': 'SPEAKER', 'J10': 'SPK FROM BOARD', 'SW3': 'VOL+', 'SW4': 'VOL-', 'SW1': 'STAFF BTN', 'SW2': 'DIP', 'XF2': 'UV FUSE', 'F1': 'FUSE', 'U2': 'SOUND BOARD',
          'U4': 'RING DRIVER', 'U6': 'LEVEL SHIFT', 'F3': 'FUSE', 'F4': 'FUSE'}


def finalize(B):
    parts = []
    for ref in sorted(NET, key=lambda r: (r[0], int(''.join(c for c in r if c.isdigit()) or 0), r)):
        if ref not in B.at:
            continue
        x, y, t = B.at[ref]
        angle = KP_ANGLE(t)
        pads, body, polys = geometry(ref, x, y, angle)
        p = dict(ref=ref, what=NET[ref]['value'], kind=NET[ref]['kind'], footprint=PIN[ref]['footprint'].split(':')[1], x=round(x, 4), y=round(y, 4), rotation=angle,
                 side='top', fitted=bool(NET[ref].get('fitted', True)), through_hole=ref not in ab.SMD and ref in ab.PINS and bool(PIN[ref].get('drill')),
                 height=ab.HEIGHT.get(ref, 0.0),
                 pins=[dict(pad=q['pad'], name=q['name'], net=q['net'], x=round(q['c'][0], 4), y=round(q['c'][1], 4), drill=round(q['drill'], 3), size=[round(q['size'][0], 3), round(q['size'][1], 3)], shape=q['shape'])
                       for q in pads])
        if body:
            p['body'] = [round(v, 3) for v in body]
        p['courtyard_bbox'] = [round(v, 3) for v in ab.turned(ab.C[ref][0], t, x, y)] if ref in ab.C else None
        p['_pads'], p['_polys'] = pads, polys
        parts.append(p)
    return parts


# ------------------------------------------------------------------------------------------------ the picture (placement.svg)

NETCOL = {'UV_IN': '#b91c1c', 'UV_IN_F': '#dc2626', 'SRC_UV': '#ea580c', 'UV_12V': '#f59e0b', 'UV_SW': '#7c3aed', 'PGND_UV': '#2563eb',
          'FR_24V': '#0891b2', 'FR_IN_F': '#0e7490', 'FR_SW': '#6d28d9', 'PGND_FR': '#1d4ed8', 'FR_IN': '#0e7490', 'FR_OUT_P': '#0891b2', 'GND': '#16a34a', 'GND, tab': '#16a34a'}
LABEL_FS = 2.0


def svg_write(path, parts, extra):
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-16 -9 %g %g" width="1800" height="%d" font-family="Helvetica, Arial, sans-serif">' % (W + 22, H + 22, int(1800 * (H + 22) / (W + 22))),
         '<rect x="-16" y="-9" width="%g" height="%g" fill="#ffffff"/>' % (W + 22, H + 22)]
    o.append('<text x="%g" y="-5.2" font-size="3.2" font-weight="bold">MagicMillipod carrier board B.6, seen from above, 150 x 100 mm (Mega underneath: pale green)</text>' % (-14))
    o.append('<text x="-14" y="-1.6" font-size="2.0" fill="#444">Orange/red/purple/blue areas are the thick copper for the 12 V lamp strip; teal/blue-green is the fridge circuit. Dashed red = no through-hole legs allowed above the Mega\'s programming pins.</text>')
    # Mega underneath
    o.append('<rect x="%g" y="%g" width="101.6" height="53.34" fill="#e8f5e9" stroke="#66bb6a" stroke-width=".3" stroke-dasharray="1.2 .8"/>' % (-ab.X_OFF, Y_OFF - 53.34))
    o.append('<text x="%g" y="%g" font-size="2.0" fill="#2e7d32">Arduino Mega 2560 (underneath)</text>' % (-ab.X_OFF + 0.5, Y_OFF - 53.34 + 3))
    o.append('<rect x="0" y="0" width="%g" height="%g" rx="2" fill="#f7f7f2" fill-opacity=".85" stroke="#000" stroke-width=".35"/>' % (W, H))
    o.append('<rect x="%g" y="%g" width="%g" height="%g" fill="#fbcfe8" fill-opacity=".45" stroke="#be185d" stroke-width=".25" stroke-dasharray="1 .6"/>' % (ab.U2_BOX[0], ab.U2_BOX[1], ab.U2_BOX[2] - ab.U2_BOX[0], ab.U2_BOX[3] - ab.U2_BOX[1]))
    for k in extra['keepouts']:
        r = k['rect']
        o.append('<rect x="%g" y="%g" width="%g" height="%g" fill="#ef4444" fill-opacity=".10" stroke="#dc2626" stroke-width=".3" stroke-dasharray=".9 .6"/>' % (r[0], r[1], r[2] - r[0], r[3] - r[1]))
    for ca in extra['copper_areas']:
        pts = ' '.join('%g,%g' % tuple(p) for p in ca['polygon'])
        c = NETCOL.get(ca['net'], '#888')
        bottom_only = ca['layers'] == ['bottom']
        o.append('<polygon points="%s" fill="%s" fill-opacity="%s" stroke="%s" stroke-width=".15"%s/>' % (pts, c, '.10' if bottom_only else '.28', c, ' stroke-dasharray=".7 .5"' if bottom_only else ''))
    for h in ab.HOLES.items():
        pass
    for p in sorted(parts, key=lambda q: -(((q['courtyard_bbox'] or [0, 0, 0, 0])[2] - (q['courtyard_bbox'] or [0, 0, 0, 0])[0]) * ((q['courtyard_bbox'] or [0, 0, 0, 0])[3] - (q['courtyard_bbox'] or [0, 0, 0, 0])[1]))):
        ref = p['ref']
        if ref.startswith('H'):
            hx, hy = p['x'], p['y']
            ring = ab.RING.get(ref, 3.5)
            o.append('<circle cx="%g" cy="%g" r="%g" fill="none" stroke="#9ca3af" stroke-width=".2" stroke-dasharray=".6 .4"/><circle cx="%g" cy="%g" r="1.35" fill="#fff" stroke="#111" stroke-width=".3"/>' % (hx, hy, ring, hx, hy))
            o.append('<text x="%g" y="%g" font-size="1.4" text-anchor="middle" fill="#555">%s</text>' % (hx, hy + 0.45, ref))
            continue
        body = p.get('body') or p['courtyard_bbox']
        fam = p['footprint']
        if ref in ('U2',):
            continue
        if 'Radial' in fam or fam.startswith('LED_D'):
            o.append('<ellipse cx="%g" cy="%g" rx="%g" ry="%g" fill="#e5e7eb" stroke="#374151" stroke-width=".2"/>' % ((body[0] + body[2]) / 2, (body[1] + body[3]) / 2, (body[2] - body[0]) / 2, (body[3] - body[1]) / 2))
        else:
            o.append('<rect x="%g" y="%g" width="%g" height="%g" fill="#d1d5db" fill-opacity=".8" stroke="#374151" stroke-width=".2"/>' % (body[0], body[1], body[2] - body[0], body[3] - body[1]))
        for q in p['_pads']:
            b = q['box']
            th = q['drill'] > 0
            if 'CIRCLE' in q['shape'] or ('OVAL' in q['shape'] and abs(q['size'][0] - q['size'][1]) < 0.01):
                o.append('<circle cx="%g" cy="%g" r="%g" fill="%s" stroke="#7c2d12" stroke-width=".08"/>' % (q['c'][0], q['c'][1], (b[2] - b[0]) / 2, '#fbbf24' if th else '#ef4444'))
            else:
                o.append('<rect x="%g" y="%g" width="%g" height="%g" fill="%s" stroke="#7c2d12" stroke-width=".08"/>' % (b[0], b[1], b[2] - b[0], b[3] - b[1], '#fbbf24' if th else '#ef4444'))
            if th:
                o.append('<circle cx="%g" cy="%g" r="%g" fill="#fff"/>' % (q['c'][0], q['c'][1], q['drill'] / 2))
    # small ref texts
    for p in parts:
        ref = p['ref']
        if ref.startswith('H') or ref in LABELS or ref.startswith('J1') and ref[1:] in '3456789' or ref == 'U2':
            continue
        cb = p['courtyard_bbox']
        cx, cy = (cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2
        fs = 1.15 if len(ref) <= 3 else 1.0
        if (cb[2] - cb[0]) < len(ref) * fs * .6 + .2 and (cb[3] - cb[1]) < len(ref) * fs * .6 + .2:
            fs = 0.8
        o.append('<text x="%g" y="%g" font-size="%g" text-anchor="middle" fill="#1e3a8a" stroke="#fff" stroke-width=".25" paint-order="stroke">%s</text>' % (cx, cy + fs * .35, fs, ref))
    for lb in extra['label_boxes']:
        x0, y0, x1, y1 = lb['box']
        o.append('<rect x="%g" y="%g" width="%g" height="%g" rx=".5" fill="#fffbe6" fill-opacity=".92" stroke="#b45309" stroke-width=".18"/>' % (x0, y0, x1 - x0, y1 - y0))
        o.append('<text x="%g" y="%g" font-size="%g" font-weight="bold" text-anchor="middle" fill="#7c2d12">%s</text>' % ((x0 + x1) / 2, y1 - 0.55, LABEL_FS, lb['text']))
    o.append('</svg>')
    open(path, 'w').write('\n'.join(o))


def make_labels(parts, extra):
    """One plain-words label per thing the owner touches; placed over the part, moved off any other label; checked to stay on the board."""
    boxes, out = [], []
    refs = ['J1', 'J2', 'J7', 'J3', 'J12', 'J4', 'J5', 'J6', 'J8', 'J11', 'J10', 'SW3', 'SW4', 'SW1', 'SW2', 'XF2', 'F1', 'U2']
    byref = {p['ref']: p for p in parts}
    for ref in refs:
        if ref not in byref:
            continue
        cb = byref[ref]['body'] if ref in ('SW3', 'SW4', 'SW1', 'U2') and byref[ref].get('body') else byref[ref]['courtyard_bbox']
        text = LABELS[ref]
        w, h = len(text) * LABEL_FS * 0.72 + 1.0, LABEL_FS + 0.9
        cx, cy = (cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2
        if ref == 'U2':
            cx, cy = (ab.U2_BOX[0] + ab.U2_BOX[2]) / 2, ab.U2_BOX[1] + 15
        tries = [(0, 0)] + [(dx, dy) for k in range(1, 12) for dx, dy in ((0, k * 1.6), (0, -k * 1.6), (k * 2.5, 0), (-k * 2.5, 0))]
        for dx, dy in tries:
            b = (cx + dx - w / 2, cy + dy - h / 2, cx + dx + w / 2, cy + dy + h / 2)
            if b[0] < 0.3 or b[1] < 0.3 or b[2] > W - 0.3 or b[3] > H - 0.3:
                continue
            if any(ab.over(b, q, 0.0) for q in boxes):
                continue
            boxes.append(b)
            out.append(dict(ref=ref, text=text, box=[round(v, 2) for v in b]))
            break
        else:
            out.append(dict(ref=ref, text=text, box=None))
    return out


# ------------------------------------------------------------------------------------------------ copper areas

def rect_poly(r):
    return [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]


def in_poly(x, y, poly):
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def area_after_clearance(poly, net, layer, parts, clear=0.25, step=0.1):
    """mm2 of the polygon left after the pads of other nets (holes on both layers, SMD pads on the top) and their 0.25 mm clearance are cut out."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    bx0, by0, bx1, by1 = min(xs), min(ys), max(xs), max(ys)
    foreign = []
    for p in parts:
        for q in p['_pads']:
            b = q['box']
            if q['net'] == net:
                continue
            if b[2] < bx0 - clear or b[0] > bx1 + clear or b[3] < by0 - clear or b[1] > by1 + clear:
                continue
            if q['drill'] > 0 or layer == 'top':
                foreign.append((b[0] - clear, b[1] - clear, b[2] + clear, b[3] + clear))
    n, i = 0, 0
    y = by0 + step / 2
    while y < by1:
        x = bx0 + step / 2
        while x < bx1:
            if in_poly(x, y, poly) and not any(f[0] < x < f[2] and f[1] < y < f[3] for f in foreign):
                n += 1
            x += step
        y += step
    return n * step * step


def uv_copper():
    """Plan A's copper as polygons. Drain areas are one outline each (the rectangles joined)."""
    c = PLAN['copper']
    L = {'Q3': [(77.5, 0.5), (104.25, 0.5), (104.25, 31.5), (87.5, 31.5), (87.5, 21.0), (77.5, 21.0)],
         'Q4': [(134.5, 8.0), (149.5, 8.0), (149.5, 47.5), (120.0, 47.5), (120.0, 40.0), (134.5, 40.0)],
         'Q5': [(102.5, ab.Y5 - 3.25), (119.75, ab.Y5 - 3.25), (119.75, 81.5), (109.5, 81.5), (109.5, 86.0), (101.75, 86.0), (101.75, ab.Y5 + 3.25), (102.5, ab.Y5 + 3.25)]}
    out = []
    for q, poly in L.items():
        out.append(dict(owner=q, net=ab.COPPER[q][0], layers=['top', 'bottom'], polygon=poly, kind='drain area'))
    for name, rs in PLAN['paths'].items():
        for r in rs:
            out.append(dict(owner=name, net=name, layers=['top', 'bottom'], polygon=rect_poly(r), kind='current path'))
    for net, l, r in PLAN['plates']:
        out.append(dict(owner=net + ' plate', net=net, layers=['top'] if l == 'T' else ['bottom'] if l == 'B' else ['top', 'bottom'], polygon=rect_poly(r), kind='one-layer copper'))
    r = c['U11'][0]
    out.append(dict(owner='U11', net='GND', layers=['top'], polygon=rect_poly(r), kind='tab copper'))
    return out


# ------------------------------------------------------------------------------------------------ the build

FRIDGE_ZONE = (125.25, 47.5, 149.5, 86.0)
HAND = {     # ref: (box left, box top, ab turn t clockwise): courtyard boxes of the fridge's big parts, chosen by hand (see PLACEMENT_NOTES.md, fridge zone)
    'F3': (125.3, 66.8, 270),        # upright, pad 1 (FR_IN) at the bottom, nearest J3's centre pin
    'Q8': (129.6, 79.5, 0),          # between the two jacks' sleeves: source (PGND_FR) to the left, drain (FR_SW) to the right
    'F4': (136.8, 82.1, 180),        # along the bottom: pad 2 (FR_OUT_P) nearest J12's centre pin
    'D8': (130.5, 72.9, 180),        # anode (FR_SW) at the left end over Q8's drain, cathode (FR_24V) at the right
    'R14': (125.3, 80.0, 0), 'R15': (125.3, 82.4, 180),     # at Q8's gate, in the corner by J3
    'Q6': (125.3, 59.4, 90), 'Q7': (125.3, 52.0, 270),      # source to source, drain of Q6 down to F3's pad 2
    'C22': (133.0, 47.6, 0),
}


def place_c8(B, spare):
    """C8 is 12.5 high, so it cannot stand under the sound board (11.04 up) and the strip above the board is 0.3 mm too narrow for it:
    it goes where the nearest free legal spot to the Vin pad is. Returns the distance."""
    vin = [((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for k, n, b, h in B.where['U2'][1] if k == '1'][0]
    best = None
    for t in (0, 90, 180, 270):
        b0 = ab.turned(ab.C['C8'][0], t, 0, 0)
        ps0 = ab.pads('C8', 0, 0, t)
        for j in range(int((99.5 - 10.0) / G)):
            for i in range(int(79.0 / G)):
                bx, by = 0.5 + i * G, 10.0 + j * G
                r = (bx, by, bx + b0[2] - b0[0] + spare, by + b0[3] - b0[1] + spare)
                x, y = bx - b0[0] + spare / 2, by - b0[1] + spare / 2
                d = min(math.dist(((p[2][0] + p[2][2]) / 2 + x, (p[2][1] + p[2][3]) / 2 + y), vin) for p in ps0)
                if best and d >= best[0]:
                    continue
                if B.M.free(r) and ab.allowed('C8', (r[0] + spare / 2, r[1] + spare / 2, r[2] - spare / 2, r[3] - spare / 2)):
                    best = (d, x, y, t)
    B.put('C8', best[1], best[2], best[3], spare)
    return best[0]


def build(spare=0.5):
    B = Board()
    B.put('U11', 41.5, 79.0, 180, 0.0)           # on the right-hand end of its 600 mm2 copper: tab on the copper, leads pointing right, clear of it
    B.c8_distance = place_c8(B, spare)
    for ref, (x0, y0, t) in HAND.items():
        seed(B, ref, x0, y0, t, spare)
    for chip, caps in (('U11', ['C34', 'C35']), ('U2', ['C9']), ('D8', ['C23'])):         # the chips that stand already: their capacitors now, before the room is gone
        for cap in caps:
            g = search(B, cap, [(0.5, 0.5, W - 0.5, H - 0.5)], spare, window=((B.box[chip][0] + B.box[chip][2]) / 2, (B.box[chip][1] + B.box[chip][3]) / 2, 18.0) if chip != 'U2' else (8.6, 32.3, 12.0), step=0.25)
            if g:
                B.put(cap, g[1], g[2], g[3], spare)
    left = initial_pack(B, spare)
    improve(B, spare, passes=2)
    left += [r for r in NET if r not in B.at and r not in left and r != 'F2']
    return B, left


# ------------------------------------------------------------------------------------------------ fridge copper, keep-outs, clipped leads

def fridge_copper(parts):
    byref = {p['ref']: p for p in parts}
    q8 = [q for q in byref['Q8']['_pads'] if q['net'] == 'PGND_FR']
    x0, x1 = min(q['box'][0] for q in q8) - 0.5, max(q['box'][2] for q in q8)
    y0, y1 = min(q['box'][1] for q in q8), max(q['box'][3] for q in q8)
    out = [dict(owner='Q8 source stub (PGND_FR)', net='PGND_FR', layers=['top'], polygon=rect_poly((x0, y0, x1, y1)), kind='fridge return, starts at Q8 source pins (1.5 wide)')]
    # reserved corridor on the bottom layer, straight down from the stub under Q8's gate pad to J3's lug (the top layer is blocked by Q8's gate pad and R14/R15)
    j3 = [q for q in byref['J3']['_pads'] if q['net'] == 'PGND_FR']
    lug = min(j3, key=lambda q: math.hypot(q['c'][0] - (x0 + x1) / 2, q['c'][1] - y1))
    out.append(dict(owner='PGND_FR corridor to J3 lug', net='PGND_FR', layers=['bottom'], polygon=rect_poly((x0, y0, x1, lug['c'][1])), kind='fridge return corridor, 1.5 wide, bottom layer'))
    return out


def keepouts_list(parts):
    k = [dict(owner='ICSP', purpose='Mega ICSP (template position): no through-hole lead, no bottom part; TO CHECK on a real ELEGOO', rect=list(ab.ICSP['ICSP']), to_check=True, max_height=0.0),
         dict(owner='ICSP1', purpose='Mega ICSP1 (Arduino board file): no through-hole lead, no bottom part; TO CHECK on a real ELEGOO', rect=list(ab.ICSP['ICSP1']), to_check=True, max_height=0.0),
         dict(owner='U2', purpose='under the sound board: bodies up to 8.0 mm', rect=list(ab.U2_BOX), max_height=8.0),
         dict(owner='U2 battery connector', purpose='nothing at all under the battery-connector end', rect=[ab.U2_VIN[0] - 8.6, ab.U2_VIN[1] + 6.2, ab.U2_VIN[0] - 1.1, ab.U2_VIN[1] + 14.2], max_height=0.0)]
    for h in ('H1', 'H2', 'H3', 'H4'):
        x, y = ab.HOLES[h]
        k.append(dict(owner=h, purpose='7 mm clear round the screw head', rect=[x - 3.5, y - 3.5, x + 3.5, y + 3.5], max_height=0.0))
    return k


def clip_list(parts):
    mega = (-ab.X_OFF, Y_OFF - 53.34, -ab.X_OFF + 101.6, Y_OFF)
    out = []
    for p in parts:
        r = p['ref']
        if r[0] == 'H' or r in ab.drawings.MEGA or r == 'U2' or not p['through_hole']:
            continue
        b = p['courtyard_bbox']
        if b and ab.over(b, mega):
            out.append(r)
    return out


# ------------------------------------------------------------------------------------------------ checks

def mst(points):
    if len(points) < 2:
        return []
    inn, edges = {0}, []
    while len(inn) < len(points):
        d, i, j = min((math.dist(points[i], points[j]), i, j) for i in inn for j in range(len(points)) if j not in inn)
        inn.add(j)
        edges.append((points[i], points[j], d))
    return edges


def seg_cross(a, b, c, d):
    def o(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def check(B, parts, ca, ko, clips):
    R = []                                          # (rule, text, ok)
    byref = {p['ref']: p for p in parts}

    def rep(rule, text, ok):
        R.append((rule, text, ok))
        say('  [%s] %s: %s' % ('ok ' if ok else 'BAD', rule, text))
    # all parts there
    missing = [r for r in NET if r not in byref and r not in ('F2',)]
    rep('all parts', '%d placed, missing %s (F2 stands in XF2)' % (len(parts), missing or 'none'), not missing)
    # courtyards
    bad = []
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            ca_, cb_ = a['courtyard_bbox'], b['courtyard_bbox']
            if 'U2' in (a['ref'], b['ref']) or ca_ is None or cb_ is None:
                continue                                             # low parts under the sound board are allowed (checked under rule 10)
            if a['ref'][0] == 'H' or b['ref'][0] == 'H':
                h, o = (a, b) if a['ref'][0] == 'H' else (b, a)
                if o['ref'][0] == 'H':
                    continue
                x, y, r = h['x'], h['y'], ab.RING.get(h['ref'], 3.5)
                bx = o['courtyard_bbox']
                if math.hypot(max(bx[0] - x, 0, x - bx[2]), max(bx[1] - y, 0, y - bx[3])) < r - 0.01:
                    bad.append('%s/%s' % (a['ref'], b['ref']))
            elif ab.over(ca_, cb_, 0.01):
                bad.append('%s/%s' % (a['ref'], b['ref']))
    rep('14 courtyards overlap (box test)', '%d pairs %s' % (len(bad), bad[:12]), not bad)
    # pad gaps
    pg = []
    pads = [(p['ref'], q) for p in parts for q in p['_pads']]
    for i, (ra, qa) in enumerate(pads):
        for rb, qb in pads[i + 1:]:
            if ra == rb:
                continue
            a, b = qa['box'], qb['box']
            if qa['net'] and qa['net'] == qb['net']:
                continue
            d = ab.apart(a, b)
            if d < 0.6 - 1e-6:
                pg.append((round(d, 2), ra, qa['pad'], rb, qb['pad']))
    pg.sort()
    rep('14 pad to pad of different parts >= 0.6 (other nets)', '%d pairs under 0.6, smallest %s' % (len(pg), pg[:6]), not pg)
    # bodies
    bb = []
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            x, y = a.get('body'), b.get('body')
            if x and y and not (a['ref'][0] == 'H' or b['ref'][0] == 'H'):
                d = ab.apart(x, y)
                if d < 0.5 - 1e-6 and 'U2' not in (a['ref'], b['ref']):
                    bb.append((round(d, 2), a['ref'], b['ref']))
    bb.sort()
    rep('14 bodies 0.5 apart (Fab outlines, boxes)', '%d pairs under 0.5, smallest %s' % (len(bb), bb[:8]), not bb)
    # edges
    eb = []
    for p in parts:
        r = p['ref']
        if r[0] == 'H' or r in ('J1', 'J2', 'J3', 'J7', 'J12', 'J4', 'J5', 'J6', 'J8', 'J11') or not p.get('body'):
            continue
        b = p['body']
        m = min(b[0], b[1], W - b[2], H - b[3])
        if m < 1.0 - 1e-6:
            eb.append((round(m, 2), r))
    rep('14 bodies >= 1.0 from the edge', '%d under, %s' % (len(eb), sorted(eb)[:8]), not eb)
    # holes
    hb = []
    for h in ('H1', 'H2', 'H3', 'H4'):
        x, y = ab.HOLES[h]
        for p in parts:
            if p['ref'][0] != 'H' and p['courtyard_bbox']:
                b = p['courtyard_bbox']
                d = math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3]))
                if d < 3.5 - 0.01:
                    hb.append((round(d, 2), h, p['ref']))
    rep('14 7 mm round H1-H4', '%d parts inside the ring %s' % (len(hb), hb[:6]), not hb)
    # jacks to FETs
    jd = {}
    for j in ('J2', 'J7'):
        jd[j] = min(math.dist(a['c'], b['c']) for a in byref[j]['_pads'] for q in ('Q3', 'Q4', 'Q5') for b in byref[q]['_pads'])
        jd[j + 'pad'] = min(ab.apart(a['box'], b['box']) for a in byref[j]['_pads'] for q in ('Q3', 'Q4', 'Q5') for b in byref[q]['_pads'])
    rep('5 J2/J7 pads >= 15 from Q3/Q4/Q5', 'J2 %.1f, J7 %.1f (pad edge to pad edge)' % (jd['J2pad'], jd['J7pad']), min(jd['J2pad'], jd['J7pad']) >= 15)
    # UV copper
    for q in ('Q3', 'Q4', 'Q5'):
        c = [x for x in ca if x['owner'] == q][0]
        rep('3 %s drain area' % q, '%.0f mm2 top, %.0f bottom after pads and 0.25 clearance (need 645)' % (c['area_top'], c['area_bottom']), min(c['area_top'], c['area_bottom']) >= 645)
    c = [x for x in ca if x['owner'] == 'U11'][0]
    rep('3 U11 tab copper (top)', '%.0f mm2 (need 600), bottom reported: not drawn' % c['area_top'], c['area_top'] >= 600)
    # ab's own checks of the UV part with my changes
    pl = copy.deepcopy(PLAN)
    probs = ab.chain(pl) + ab.joined(pl) + ab.wires(pl) + ab.pad_clash(pl)
    rep('4 UV path, plates, six wires, pad clearances (area_budget.py checks)', '%d problems %s' % (len(probs), probs[:4]), not probs)
    nh = ab.loop(pl)
    rep('6 switching loop Q5-D4-C18', 'about %.1f nH (simulation assumed 20; NT1 path 0.5 mOhm / 1 nH not checked)' % nh, nh <= 20)
    # rules (nearness, incl. bypass)
    far = []
    for q in PLAN['rules']:
        if q[0] in B.where:
            d = ab.span_of(q, B.where, PLAN)
            if d is not None:
                far.append((q, d))
    over5 = [(q[0], q[1], round(d, 1), q[3]) for q, d in far if d > q[3]]
    rep('7/8 nearness rules (bypass caps, U7 parts, R9, R14/R15)', '%d rules, over limit: %s' % (len(far), over5 or 'none'), not over5)
    byp = [(q[0], q[1], q[2], round(d, 1)) for q, d in far if q[0] in {c for c, *_ in BYPASS}]
    say('     bypass pad-to-pad (mm): ' + '; '.join('%s %s->%s %.1f' % (a, b, c, d) for a, b, c, d in byp))
    # ICSP and clip
    bad_icsp = [p['ref'] for p in parts if p['through_hole'] and p['courtyard_bbox'] and p['ref'][0] != 'H' and p['ref'] not in ab.drawings.MEGA and p['ref'] != 'U2' and any(ab.over(p['courtyard_bbox'], k) for k in ab.ICSP.values())]
    rep('3/11 no through-hole part over an ICSP keep-out', 'offenders %s' % (bad_icsp or 'none'), not bad_icsp)
    smd_bottom = [p['ref'] for p in parts if p['side'] != 'top']
    rep('12 SMD and bodies on top', 'parts not on top: %s' % (smd_bottom or 'none'), not smd_bottom)
    rep('11 leads to clip over the Mega', '%d parts: %s' % (len(clips), ' '.join(clips)), True)
    # under the sound board
    ub = [(p['ref'], p['height']) for p in parts if p['courtyard_bbox'] and p['ref'] not in ('U2',) and p['ref'][0] != 'H' and p['ref'] not in ab.drawings.MEGA and ab.over(p['courtyard_bbox'], ab.U2_BOX) and p['height'] > 8.0]
    ub += [(p['ref'], 0) for p in parts if p['ref'][:2] in ('SW', 'TP', 'LE') and p['courtyard_bbox'] and ab.over(p['courtyard_bbox'], ab.U2_BOX)]
    rep('10 under the sound board: bodies <= 8.0, no switches, LEDs, test points', 'offenders %s' % (ub or 'none'), not ub)
    bat = (ab.U2_VIN[0] - 8.6, ab.U2_VIN[1] + 6.2, ab.U2_VIN[0] - 1.1, ab.U2_VIN[1] + 14.2)
    ob = [p['ref'] for p in parts if p['courtyard_bbox'] and p['ref'] not in ('U2',) and p['ref'][0] != 'H' and p['ref'] not in ab.drawings.MEGA and ab.over(p['courtyard_bbox'], bat)]
    rep('10 nothing under the battery-connector end', 'offenders %s' % (ob or 'none'), not ob)
    # ratsnest
    nets = {}
    for p in parts:
        for q in p['_pads']:
            if q['net'] and q['net'] != 'GND':
                nets.setdefault(q['net'], []).append(q['c'])
    tot, edges = 0.0, []
    for n, pts in nets.items():
        for a, b, d in mst(pts):
            tot += d
            edges.append((a, b, n))
    cross = sum(1 for i in range(len(edges)) for j in range(i + 1, len(edges)) if edges[i][2] != edges[j][2] and seg_cross(edges[i][0], edges[i][1], edges[j][0], edges[j][1]))
    say('  ratsnest (GND left out): total %.0f mm over %d nets, %d straight-line crossings' % (tot, len(nets), cross))
    # channel beside the Mega headers: J13..J15 row sits at y 23.2, J16..J18 at 71.46; count free gap between sound board top and J13 row
    gap = ab.U2_BOX[1] - (Y_OFF - 50.8 + 1.195)
    say('  channel between J13-J15 and the sound board: %.2f mm free (courtyard to courtyard)' % gap)
    return R, dict(ratsnest_mm=round(tot), crossings=cross, nets=len(nets), channel_mm=round(gap, 2))


def finish_copper(parts, ca):
    for c in ca:
        c['polygon'] = [[round(x, 3), round(y, 3)] for x, y in c['polygon']]
        for ly in ('top', 'bottom'):
            c['area_' + ly] = round(area_after_clearance(c['polygon'], c['net'], ly, parts), 1) if ly in c['layers'] else 0.0
        c['area_mm2'] = c['area_top'] if 'top' in c['layers'] else c['area_bottom']


def courtyards_json(parts):
    cy = {}
    for p in parts:
        ref = p['ref']
        fp = footprint(ref)
        fp.BuildCourtyardCaches()
        c = fp.GetCourtyard(pcbnew.F_CrtYd)
        shapes = []
        for i in range(c.OutlineCount()):
            o = c.Outline(i)
            shapes.append({'type': 'polygon', 'points': [[round(mm(o.CPoint(j).x), 4), round(mm(o.CPoint(j).y), 4)] for j in range(o.PointCount())]})
        bb = c.BBox() if c.OutlineCount() else None
        cy[ref] = {'footprint': PIN[ref]['footprint'].split(':')[1], 'F.CrtYd': shapes,
                   'F.CrtYd_bbox': [round(mm(bb.GetLeft()), 4), round(mm(bb.GetTop()), 4), round(mm(bb.GetRight()), 4), round(mm(bb.GetBottom()), 4)] if bb else None,
                   'pins_local': [[q.GetNumber(), round(mm(q.GetX()), 4), round(mm(q.GetY()), 4)] for q in footprint(ref).Pads()]}
    head = {'generated_by': "b6/design/placement.py (KiCad's Python, pcbnew)", 'units': 'mm', 'what': "each footprint's courtyard as drawn in the KiCad footprint, in the part's own frame",
            'frame': "origin at the part's x, y; turned by its rotation (degrees counter-clockwise on screen, y down). rotation 0: board = (x + lx, y + ly); 90: (x + ly, y - lx); 180: (x - lx, y - ly); 270: (x - ly, y + lx)",
            'pins_local_means': 'pad number, x, y in the same frame'}
    head.update(cy)
    return head


def main():
    B, left = build()
    say('left over: %s; nearness rule dropped for: %s; C8 is %.1f mm from the Vin pad' % (left, sorted(set(BROKEN)), B.c8_distance))
    parts = finalize(B)
    ca = uv_copper() + fridge_copper(parts)
    finish_copper(parts, ca)
    ko, clips = keepouts_list(parts), clip_list(parts)
    R, rat = check(B, parts, ca, ko, clips)
    labels = make_labels(parts, {})
    extra = dict(keepouts=ko[:2], copper_areas=ca, label_boxes=[l for l in labels if l['box']])
    svg_write(OUT_SVG, parts, extra)
    out_parts = []
    for p in parts:
        q = {k: v for k, v in p.items() if not k.startswith('_')}
        out_parts.append(q)
    doc = dict(revision='B.6', generated_by='b6/design/placement.py', units='mm', origin='top-left of the board seen from the component side, x right, y down',
               rotation='degrees, counter-clockwise positive as seen on screen (KiCad)', Y_OFF=Y_OFF, y_board='Y_OFF - y_mega; x_board = x_mega - 12.5',
               board=dict(width=W, height=H, thickness=1.6, layers=2, corner_radius=2.0), parts=out_parts,
               holes=[dict(ref=h, x=x, y=y, clear_diameter=2 * ab.RING.get(h, 3.5)) for h, (x, y) in ab.HOLES.items()],
               not_placed=[dict(ref='F2', reason='stands in XF2 (the fuse holder); no footprint of its own')],
               keepouts=ko, copper_areas=[{k: v for k, v in c.items()} for c in ca], clip_leads=clips,
               labels=[dict(ref=l['ref'], text=l['text'], box=l['box']) for l in labels],
               courtyards=dict(file='b6/design/courtyards.json', made_by='b6/design/placement.py'),
               routability=rat, nearness_rules_dropped=sorted(set(BROKEN)),
               checks=[dict(rule=a, text=b, ok=c) for a, b, c in R])
    json.dump(doc, open(OUT_JSON, 'w'), indent=1)
    json.dump(courtyards_json(parts), open(OUT_CY, 'w'), indent=1)
    if '--png' in MY_ARGS:
        import subprocess
        subprocess.run(['perl', '-e', 'alarm 35; exec @ARGV', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '--headless=new', '--user-data-dir=' + SCRATCH + '/chrome', '--no-first-run',
                        '--disable-gpu', '--hide-scrollbars', '--window-size=1800,1300', '--screenshot=' + OUT_SVG.replace('.svg', '.png'), 'file://' + OUT_SVG], capture_output=True)
    return 0 if all(c for _, _, c in R) else 1


if __name__ == '__main__':
    sys.exit(main())
