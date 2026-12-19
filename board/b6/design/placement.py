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
PLAN['plates'] = list(PLAN['plates']) + [('PGND_UV', 'T', (95.0, 44.5, 97.25, 53.5))]
# brief E / checker fixes: the UV copper must reach the pads it serves, 0.25 between nets, bodies 0.5 apart
PLAN['plates'] = [(n, l, ((102.7, 38.4, 120.0, 43.75) if (n, l, r) == ('UV_12V', 'B', (102.6, 38.4, 120.0, 43.75)) else r)) for n, l, r in PLAN['plates']]
PLAN['plates'].append(('UV_SW', 'TB', (104.5, 85.9, 109.0, 96.1)))                 # to J7's pads (107.25, 89.8 and 94.5)
PLAN['plates'].append(('UV_SW', 'TB', (109.0, 91.9, 114.4, 96.1)))                 # on to J7's sleeve pad (112, 94)
PLAN['paths'] = {k: list(v) for k, v in PLAN['paths'].items()}
PLAN['paths']['UV_IN'] = [(89.55, 77.75, 95.5, 89.5)]                              # XF2 pins (y 79.25) to J2 centre pad (93, 88)
PLAN['paths']['UV_IN_F'] = [(87.5, 31.5, 93.5, 66.0)]                              # on to XF2's far pins (y 65.75)
PLAN['paths']['PGND_UV'] = [(97.25, 44.0, 101.5, 96.1), (90.0, 91.9, 97.25, 96.1)]   # down to J2's side pads (97.75, 89.8 and 94.5) and sleeve pad (93, 94)
PLAN['paths']['UV_12V'] = list(PLAN['paths']['UV_12V']) + [(110.0, 85.9, 115.4, 89.5)]   # to J7's centre pad (112, 88)
PLAN['set']['C16'] = (128.5, 34.1, 270)
# brief F: the fridge zone starts at x 125.5, y 47.75. J3 cannot stand wholly inside it (it keeps its v2 place: see PLACEMENT_NOTES): J3 + J12 need 22.1 mm of the bottom edge, H4's 7 mm ring leaves 14.
PLAN['zones'] = dict(PLAN['zones'])
PLAN['zones']['FRIDGE'] = [(125.5, 47.75, 149.5, 86.0)]
PLAN['set']['C17'] = (PLAN['set']['C17'][0], PLAN['set']['C17'][1] - 0.7, PLAN['set']['C17'][2])                                            # C15-C16 gap 0.14 -> 0.7 (13.0 mm cans)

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

EDGE_MIN = 1.5                                              # loose parts keep their courtyards 1.2 from the board edge (body 1.0 rule)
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


FENCE = {'ring': None}      # the UV ring's cells, filled in by build() once the board stands


def fence_ok(ref, r):
    """A part that is not on the fridge nets stays out of the fridge fence; one that is not on the UV ring's nets stays out of the ring (brief F)."""
    if ref not in _NETLIST:
        return True
    nets = part_nets(ref)
    if r[2] > FENCE_FR[0] + 0.01 and r[3] > FENCE_FR[1] + 0.01 and not nets & set(FR_FENCE_NETS):
        return False
    ring = FENCE['ring']
    if ring is not None and ref not in DRIVER_GROUP and not nets & set(UV_RING_NETS + UV_CURRENT_NETS):
        for i in range(int((r[0] + 0.05) / G), int((r[2] - 0.05) / G) + 1):
            for j in range(int((r[1] + 0.05) / G), int((r[3] - 0.05) / G) + 1):
                if (i, j) in ring:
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
                    if not B.M.free(r) or not ab.allowed(ref, (r[0] + spare / 2, r[1] + spare / 2, r[2] - spare / 2, r[3] - spare / 2)) or not fence_ok(ref, r):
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
    movable = [r for r in B.at if r not in B.fixed_refs and r not in HAND and r not in ('SW3', 'SW4') and r not in PLAN['set'] and r not in ab.COPPER and r in ab.C]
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
            got = search(B, ref, zs, spare, window=(x, y, float(os.environ.get('IMPROVE_WIN', 9.0))), step=0.5)
            if got and got[0] < old - 0.05:
                B.put(ref, got[1], got[2], got[3], spare)
                moved += 1
            else:
                B.put(ref, x, y, t, spare)
        say('   improve pass %d: moved %d parts' % (p + 1, moved))





# ------------------------------------------------------------------------------------------------ brief F item 3: the real wire length and crossings

def net_points(B):
    nets = {}
    for ref, (b, ps) in B.where.items():
        for k, n, bb, h in ps:
            if n and n != 'GND':
                nets.setdefault(n, []).append((ref, ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)))
    return nets


def net_edges(pts):
    return [(a, b, d) for a, b, d in mst([p for _, p in pts])]


def relocate(B, spare, passes=2, radius=float(os.environ.get('RELOC_RAD', 26.0)), step=1.0, lam=6.0):
    """Moves each loose part to the legal spot that lowers (straight-line wire length + lam x crossings) of the nets it touches, measured as the
    spanning tree of each net (the same figure placement.json reports). Legal = free, inside its rules, outside the fences."""
    movable = [r for r in B.at if r not in B.fixed_refs and r not in HAND and r not in ('SW3', 'SW4') and r not in PLAN['set'] and r not in ab.COPPER and r in ab.C
               and r in _NETLIST]
    for p in range(passes):
        moved, gain = 0, 0.0
        random.shuffle(movable)
        for ref in movable:
            x, y, t = B.at[ref]
            nets = net_points(B)
            mine = {n for _, n, _, _ in B.where[ref][1] if n and n != 'GND'}
            others = [(a, b, n) for n, pts in nets.items() if n not in mine for a, b, d in net_edges(pts)]

            def score(ps):
                tot, cr = 0.0, 0
                for n in mine:
                    pts = [(o, c) for o, c in nets.get(n, []) if o != ref] + [(ref, ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)) for k, nn, b, h in ps if nn == n]
                    es = net_edges(pts)
                    tot += sum(d for _, _, d in es)
                    for a, b, d in es:
                        cr += sum(1 for c, e, m in others if seg_cross(a, b, c, e))
                return tot + lam * cr
            cur = score(B.where[ref][1])
            zs = PLAN['zones'].get(ZONE[ref], PLAN['zones']['SETUP'])
            B.take(ref, spare)
            cands = []
            for t2 in (0, 90, 180, 270):
                b0 = ab.turned(ab.C[ref][0], t2, 0, 0)
                ps0 = ab.pads(ref, 0, 0, t2)
                a_, c_ = b0[2] - b0[0] + spare, b0[3] - b0[1] + spare
                for zx0, zy0, zx1, zy1 in zs:
                    zx0, zy0, zx1, zy1 = max(zx0, EDGE_MIN, x - radius), max(zy0, EDGE_MIN, y - radius), min(zx1, W - EDGE_MIN, x + radius), min(zy1, H - EDGE_MIN, y + radius)
                    for j in range(max(0, int((zy1 - zy0 - c_) / step) + 1)):
                        for i in range(max(0, int((zx1 - zx0 - a_) / step) + 1)):
                            bx, by = round((zx0 + i * step) / G) * G, round((zy0 + j * step) / G) * G
                            xx, yy = bx - b0[0] + spare / 2, by - b0[1] + spare / 2
                            ps = shifted(ps0, xx, yy)
                            cands.append((cost_of(B, ref, ps), xx, yy, t2, ps, (bx, by, bx + a_, by + c_)))
            cands.sort(key=lambda q: q[0])
            best, tried = (cur, None), 0
            for cst, xx, yy, t2, ps, r in cands:
                if tried >= 14:
                    break
                if not B.M.free(r) or not ab.allowed(ref, (r[0] + spare / 2, r[1] + spare / 2, r[2] - spare / 2, r[3] - spare / 2)) or not fence_ok(ref, r) or not hard_ok(B, ref, ps):
                    continue
                tried += 1
                sc = score(ps)
                if sc < best[0] - 0.5:
                    best = (sc, (xx, yy, t2))
            if best[1]:
                B.put(ref, *best[1], spare)
                moved += 1
                gain += cur - best[0]
            else:
                B.put(ref, x, y, t, spare)
        say('   relocate pass %d: moved %d parts, score down %.0f' % (p + 1, moved, gain))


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
          'J11': 'SPEAKER', 'J10': 'SPEAKER WIRE FROM SOUND BOARD', 'SW3': 'VOL+', 'SW4': 'VOL-', 'SW1': 'STAFF BTN', 'SW2': 'DIP', 'XF2': 'UV FUSE', 'F1': 'FUSE', 'U2': 'SOUND BOARD',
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


LEADERS = []


def svg_write(path, parts, extra):
    del LEADERS[:]
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-16 -9 %g %g" width="1800" height="%d" font-family="Helvetica, Arial, sans-serif">' % (W + 22, H + 22, int(1800 * (H + 22) / (W + 22))),
         '<rect x="-16" y="-9" width="%g" height="%g" fill="#ffffff"/>' % (W + 22, H + 22)]
    o.append('<text x="%g" y="-5.2" font-size="3.2" font-weight="bold">MagicMillipod carrier board B.6, seen from above, 150 x 100 mm (Mega underneath: pale green)</text>' % (-14))
    o.append('<text x="-14" y="-1.6" font-size="2.0" fill="#444">Orange/red/purple/blue areas are the thick copper for the 12 V lamp strip; teal/blue-green is the fridge circuit. Dashed red = no through-hole legs allowed above the Mega\'s programming pins.</text>')
    # Mega underneath
    o.append('<rect x="%g" y="%g" width="101.6" height="53.34" fill="#e8f5e9" stroke="#66bb6a" stroke-width=".3" stroke-dasharray="1.2 .8"/>' % (-ab.X_OFF, Y_OFF - 53.34))
    o.append('<text x="%g" y="%g" font-size="1.7" fill="#2e7d32" font-weight="bold">Arduino Mega</text>' % (-ab.X_OFF + 0.5, Y_OFF - 53.34 + 2.6))       # both lines end left of the board edge (x 0)
    o.append('<text x="%g" y="%g" font-size="1.7" fill="#2e7d32">2560, below</text>' % (-ab.X_OFF + 0.5, Y_OFF - 53.34 + 4.6))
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
    byref_ = {p['ref']: p for p in parts}
    for lb in extra['label_boxes']:
        x0, y0, x1, y1 = lb['box']
        pp = byref_.get(lb['ref'])
        if pp:                                              # a thin leader line to the part when the label does not stand on it
            bb = pp.get('body') or pp['courtyard_bbox']
            pcx, pcy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
            if not (x0 <= pcx <= x1 and y0 <= pcy <= y1):
                LEADERS.append((lb['ref'], ((x0 + x1) / 2, (y0 + y1) / 2), (pcx, pcy)))
                o.append('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="#b45309" stroke-width=".25" stroke-dasharray=".6 .4"/><circle cx="%g" cy="%g" r=".6" fill="#b45309"/>' % ((x0 + x1) / 2, (y0 + y1) / 2, pcx, pcy, pcx, pcy))
        o.append('<rect x="%g" y="%g" width="%g" height="%g" rx=".5" fill="#fffbe6" fill-opacity=".92" stroke="#b45309" stroke-width=".18"/>' % (x0, y0, x1 - x0, y1 - y0))
        ls = lb.get('lines') or [lb['text']]
        for k, line in enumerate(ls):
            o.append('<text x="%g" y="%g" font-size="%g" font-weight="bold" text-anchor="middle" fill="#7c2d12">%s</text>' % ((x0 + x1) / 2, y0 + 0.45 + (k + 1) * (LABEL_FS + 0.3) - 0.3 - 0.35, LABEL_FS, line))
    o.append('</svg>')
    open(path, 'w').write('\n'.join(o))
    cr = []                                             # brief F item 4: no leader line across another label button
    for ref, a_, b_ in LEADERS:
        for lb in extra['label_boxes']:
            if lb['ref'] != ref:
                x0, y0, x1, y1 = lb['box']
                if any(seg_cross(a_, b_, c_, d_) for c_, d_ in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))) or (x0 <= a_[0] <= x1 and y0 <= a_[1] <= y1):
                    cr.append('%s across %s' % (ref, lb['ref']))
    say('  leader lines across another label button: %s' % (cr or 'none'))


def make_labels(parts, extra):
    """One plain-words label per thing the owner touches; placed over the part, moved off any other label; checked to stay on the board."""
    boxes, out = [], []
    refs = ['J1', 'J2', 'J7', 'J3', 'J12', 'J4', 'J5', 'J6', 'J8', 'J11', 'J10', 'SW3', 'SW4', 'SW1', 'SW2', 'XF2', 'F1', 'U2']
    byref = {p['ref']: p for p in parts}
    def hide_box(p):          # what a label must not cover: the body and every pad (not the empty courtyard margin)
        xs = [q['x'] - q['size'][0] / 2 for q in p['pins']] + [q['x'] + q['size'][0] / 2 for q in p['pins']]
        ys = [q['y'] - q['size'][1] / 2 for q in p['pins']] + [q['y'] + q['size'][1] / 2 for q in p['pins']]
        b = list(p['body']) if p.get('body') else [min(xs), min(ys), max(xs), max(ys)]
        return (min(b[0], min(xs)), min(b[1], min(ys)), max(b[2], max(xs)), max(b[3], max(ys)))
    obst = [(p['ref'], hide_box(p)) for p in parts if p.get('courtyard_bbox') and p['ref'] != 'U2' and p['ref'][0] != 'H' and p['pins']]
    for ref in refs:
        if ref not in byref:
            continue
        cb = byref[ref]['body'] if ref in ('SW3', 'SW4', 'SW1', 'U2') and byref[ref].get('body') else byref[ref]['courtyard_bbox']
        text = LABELS[ref]
        import textwrap
        cw0 = cb[2] - cb[0]
        lines = textwrap.wrap(text, width=max(11, int(cw0 / 1.45)) if ref != 'U2' else 30) or [text]
        w, h = max(len(l) for l in lines) * LABEL_FS * 0.72 + 1.0, len(lines) * (LABEL_FS + 0.3) + 0.6
        cx, cy = (cb[0] + cb[2]) / 2, (cb[1] + cb[3]) / 2
        if ref == 'U2':
            cx, cy = (ab.U2_BOX[0] + ab.U2_BOX[2]) / 2, ab.U2_BOX[1] + 15
        on_part = ref[0] == 'J' or ref == 'U2'                 # connectors and the sound board carry their own name; buttons, fuses and the DIP switch get theirs beside them
        offs = sorted(((dx, dy) for dx in [k * 1.0 for k in range(-40, 41)] for dy in [k * 0.6 for k in range(-30, 31)]), key=lambda o: o[0] ** 2 + o[1] ** 2)
        tries = ([(0, 0)] if on_part else []) + offs
        for dx, dy in tries:
            b = (cx + dx - w / 2, cy + dy - h / 2, cx + dx + w / 2, cy + dy + h / 2)
            if b[0] < 0.3 or b[1] < 0.3 or b[2] > W - 0.3 or b[3] > H - 0.3:
                continue
            if any(ab.over(b, q, 0.0) for q in boxes):
                continue
            if any(ab.over(b, o, 0.0) for r2, o in obst if not (on_part and r2 == ref)):
                continue
            boxes.append(b)
            out.append(dict(ref=ref, text=text, lines=lines, box=[round(v, 2) for v in b]))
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
    full = abs(sum(poly[k][0] * poly[(k + 1) % len(poly)][1] - poly[(k + 1) % len(poly)][0] * poly[k][1] for k in range(len(poly)))) / 2
    if not foreign:
        return full
    cut, y = 0, by0 + step / 2
    while y < by1:
        x = bx0 + step / 2
        while x < bx1:
            if in_poly(x, y, poly) and any(f[0] < x < f[2] and f[1] < y < f[3] for f in foreign):
                cut += 1
            x += step
        y += step
    return full - cut * step * step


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


# ------------------------------------------------------------------------------------------------ fridge zone: a short optimiser (brief E, items 1, 2, 4)

FR_PARTS = ['F3', 'D3', 'Q6', 'Q7', 'Q8', 'F4', 'D8', 'C22', 'C23', 'R14', 'R15']      # the big ones that carry the current (routed first)
FR_NETS = ['FR_IN', 'FR_IN_F', 'SRC_FR', 'FR_24V', 'FR_OUT_P', 'FR_SW', 'PGND_FR', 'FR_GATE', 'GATE_FR']
FR_DRV_PT = (133.5, 86.0)          # where FR_DRV_OUT arrives (nearness rule of the floorplan)
FR_REGION = (125.5, 47.75, 148.6)  # box left limit, top limit, right limit (F4 body at least 1.0 from the edge)
_PADC = {}


def _pc(ref, t):
    if (ref, t) not in _PADC:
        b0 = ab.turned(ab.C[ref][0], t, 0, 0)
        _PADC[(ref, t)] = (b0, [(n, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for k, n, b, h in ab.pads(ref, 0, 0, t) if n])
    return _PADC[(ref, t)]


def fr_geom(ref, bx, by, t, spare):
    """courtyard box top-left (inflated by spare/2 like seed()) -> inflated rect, pads [(net, x, y)]"""
    b0, pc = _pc(ref, t)
    ox, oy = bx + spare / 2 - b0[0], by + spare / 2 - b0[1]
    r = (bx, by, bx + b0[2] - b0[0] + spare, by + b0[3] - b0[1] + spare)
    return r, [(n, x + ox, y + oy) for n, x, y in pc]


FR_ALL = [r for r in ab.ZONE_OF if ab.ZONE_OF[r] == 'FRIDGE']                          # every part of the fridge zone: the annealing packs them all, so the small ones are not left without room
FR_RULES = [q for q in PLAN['rules'] if q[0] in FR_ALL]
FR_ALL_SMALL = ['U10', 'C19', 'C20', 'C21', 'R16', 'LED3']
_STATIC = {}


def fr_cost(B, st, spare, detail=False):
    pads_by = {}
    for ref, (bx, by, t) in st.items():
        for n, x, y in fr_geom(ref, bx, by, t, spare)[1]:
            if n != 'GND':
                pads_by.setdefault(n, []).append((x, y))
    for n in list(pads_by):
        for ref in ('J3', 'J12'):
            pads_by[n].extend(B.idx.get(n, {}).get(ref, []))
    pads_by.setdefault('FR_DRV_OUT', []).append(FR_DRV_PT)
    segs, tot = [], 0.0
    for n, pts in pads_by.items():
        if n == 'GATE_FR':
            w = 0.5
        elif n == 'FR_GATE':
            w = 3.0
        elif n == 'FR_DRV_OUT':
            w = 0.7
        elif n in FR_NETS:
            w = 1.0
        else:
            w = 0.4
        for a, b, d in mst(pts):
            tot += w * d
            if n in FR_NETS or n == 'FR_DRV_OUT':
                segs.append((n, a, b))
    cross = 0
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            if segs[i][0] != segs[j][0] and seg_cross(segs[i][1], segs[i][2], segs[j][1], segs[j][2]):
                cross += 1
    if 'D3' in st:                       # brief F: D3 (the input TVS) nearer J3 and F3: its FR_IN_F pad to F3's, its PGND_FR pad to J3's
        d3 = fr_geom('D3', *st['D3'], spare)[1]
        f3 = [(x, y) for n, x, y in fr_geom('F3', *st['F3'], spare)[1] if n == 'FR_IN_F'] if 'F3' in st else []
        j3 = B.idx.get('PGND_FR', {}).get('J3', [])
        for n, pts in (('FR_IN_F', f3), ('PGND_FR', j3)):
            for nn, x, y in d3:
                if nn == n and pts:
                    tot += D3_WEIGHT * min(math.hypot(x - u, y - v) for u, v in pts)
    rule_pen = 0.0
    tw = {}
    for ref, (bx, by, t) in st.items():
        b0 = ab.turned(ab.C[ref][0], t, 0, 0)
        tw[ref] = (None, shifted(ab.pads(ref, 0, 0, t), bx + spare / 2 - b0[0], by + spare / 2 - b0[1]))
    for q in FR_RULES:
        o = q[2].partition('.')[0] if isinstance(q[2], str) else None
        w2 = dict(tw)
        if o in B.where and o not in w2:
            w2[o] = B.where[o]
        d = ab.span_of(q, {k: v for k, v in w2.items() if k == q[0] or k == o}, PLAN)
        if d is not None and d > q[3]:
            rule_pen += 8.0 * (d - q[3]) + 5
    if detail:
        return tot, cross, rule_pen
    return tot + 25.0 * cross + rule_pen


def fr_static(B, ref, bx, by, t, spare):
    key = (ref, bx, by, t)
    if key not in _STATIC:
        r = fr_geom(ref, bx, by, t, spare)[0]
        pen = 20 * (max(0, FR_REGION[0] - r[0]) + max(0, FR_REGION[1] - r[1]) + max(0, r[2] - FR_REGION[2]) + max(0, r[3] - (H - 1.2)))
        k = 0
        for i in range(6):
            for j in range(6):
                x, y = r[0] + (r[2] - r[0] - 0.1) * i / 5, r[1] + (r[3] - r[1] - 0.1) * j / 5
                if not B.M.free((x, y, x + 0.1, y + 0.1)):
                    k += 1
        pen += 3 * k
        if not ab.allowed(ref, (r[0] + spare / 2, r[1] + spare / 2, r[2] - spare / 2, r[3] - spare / 2)):
            pen += 50
        _STATIC[key] = (pen, r)
    return _STATIC[key]


def fr_overlap(a, q):
    ox, oy = min(a[2], q[2]) - max(a[0], q[0]), min(a[3], q[3]) - max(a[1], q[1])
    return 10 + 4 * ox * oy if ox > 0 and oy > 0 else 0.0


def fr_pen_part(B, st, ref, spare):
    pen, r = fr_static(B, ref, *st[ref], spare)
    for o in st:
        if o != ref:
            pen += fr_overlap(r, fr_static(B, o, *st[o], spare)[1])
    return pen


def fr_pen(B, st, spare):
    tot = 0.0
    refs = list(st)
    for i, ref in enumerate(refs):
        tot += fr_static(B, ref, *st[ref], spare)[0]
        r = fr_static(B, ref, *st[ref], spare)[1]
        for o in refs[i + 1:]:
            tot += fr_overlap(r, fr_static(B, o, *st[o], spare)[1])
    return tot


D3_WEIGHT = float(os.environ.get('D3_WEIGHT', 6.0))
FR_SPARE = float(os.environ.get('FR_SPARE', 0.5))         # courtyard to courtyard inside the fridge zone
LOW = [1e9, None]      # lowest penalty seen by the last annealing (diagnosis)


def fr_anneal(B, spare, seed_no, iters=70000, t0=25.0, parts=None, init=None):
    parts = parts or FR_ALL
    rnd = random.Random(seed_no)
    st = {}
    for ref in parts:
        if init and ref in init:
            st[ref] = tuple(init[ref])
            continue
        st[ref] = (round(rnd.uniform(FR_REGION[0], FR_REGION[2] - 8) * 4) / 4, round(rnd.uniform(FR_REGION[1], 80) * 4) / 4, rnd.choice((0, 90, 180, 270)))
    pen = fr_pen(B, st, spare)
    cur = fr_cost(B, st, spare) + pen
    best = None
    for it in range(iters):
        temp = t0 * (1 - it / iters) ** 2 + 0.05
        ref = rnd.choice(parts)
        bx, by, t = st[ref]
        k = rnd.random()
        if k < 0.12:
            t = rnd.choice((0, 90, 180, 270))
        else:
            sc = rnd.choice((0.25, 0.5, 1.0, 2.0, 4.0)) if k < 0.9 else 14.0
            bx, by = round((bx + rnd.uniform(-sc, sc)) * 4) / 4, round((by + rnd.uniform(-sc, sc)) * 4) / 4
        old = st[ref]
        p_old = fr_pen_part(B, st, ref, spare)
        st[ref] = (bx, by, t)
        npen = pen - p_old + fr_pen_part(B, st, ref, spare)
        c = fr_cost(B, st, spare) + npen
        if c < cur or rnd.random() < math.exp((cur - c) / temp):
            cur, pen = c, npen
            if pen < 1e-6 and (best is None or c < best[0]):
                best = (c, dict(st))
            if pen < LOW[0]:
                LOW[0], LOW[1] = pen, dict(st)
        else:
            st[ref] = old
    return best


def _anneal_job(a):
    seed_no, iters, t0, init = a if isinstance(a, tuple) else (a, 70000, 25.0, None)
    B = build_board_only()
    return fr_anneal(B, FR_SPARE, seed_no, iters=iters, t0=t0, init=init)


def build_board_only():
    B = Board()
    B.put('U11', 41.5, 79.0, 180, 0.0)
    return B


def optimise_fridge(runs=16, procs=12, iters=70000, t0=25.0, init=None):
    import multiprocessing
    with multiprocessing.Pool(procs) as pool:
        res = [r for r in pool.map(_anneal_job, [(i, iters, t0, init) for i in range(runs)]) if r]
    res.sort(key=lambda r: r[0])
    return res


# ------------------------------------------------------------------------------------------------ fridge copper: a grid router (brief E, item 3)
# Every fridge current net gets copper at least 1.5 mm wide along its whole path, 0.25 mm clear of every other net's pads and copper,
# either layer (a via square joins them). Square cells of 1.5 mm on a 0.25 mm grid: a cell is free when its square keeps 0.25 from foreign things.

import heapq

RW, RCLEAR, RSTEP = 1.5, 0.25, 0.25
ROUTE_ORDER = ['PGND_FR', 'FR_SW', 'FR_24V', 'FR_IN_F', 'FR_OUT_P', 'FR_IN', 'SRC_FR']
RX0, RX1, RY0, RY1 = 118.0, 148.9, 46.0, 99.0


def _blocked_maps(B, net, others):
    """sets of blocked cell centres (i, j) per layer for copper of `net`; others = list of (net, layers, rect)"""
    nx, ny = int((RX1 - RX0) / RSTEP) + 1, int((RY1 - RY0) / RSTEP) + 1
    blk = {'top': set(), 'bottom': set()}
    infl = RW / 2 + RCLEAR

    def add(layer, r):
        i0, i1 = int(math.floor((r[0] - infl + 1e-9 - RX0) / RSTEP)) + 1, int(math.ceil((r[2] + infl - 1e-9 - RX0) / RSTEP)) - 1
        j0, j1 = int(math.floor((r[1] - infl + 1e-9 - RY0) / RSTEP)) + 1, int(math.ceil((r[3] + infl - 1e-9 - RY0) / RSTEP)) - 1
        for i in range(max(i0, 0), min(i1, nx - 1) + 1):
            for j in range(max(j0, 0), min(j1, ny - 1) + 1):
                blk[layer].add((i, j))
    for ref, (b, ps) in B.where.items():
        for k, n, pb, h in ps:
            if n == net:
                continue
            for ly in (('top', 'bottom') if h else ('top',)):
                add(ly, pb)
    for n, layers, r in others:
        if n == net:
            continue
        for ly in layers:
            add(ly, r)
    for h, (x, y) in ab.HOLES.items():
        for ly in ('top', 'bottom'):
            add(ly, (x - 3.5, y - 3.5, x + 3.5, y + 3.5))
    # board edge: copper at least 0.5 from the edge
    for i in range(nx):
        for j in range(ny):
            x, y = RX0 + i * RSTEP, RY0 + j * RSTEP
            if x > W - 0.5 - RW / 2 or y > H - 0.5 - RW / 2 or x < 0.5 + RW / 2 or y < 0.5 + RW / 2:
                blk['top'].add((i, j))
                blk['bottom'].add((i, j))
    return blk, nx, ny


def _pad_goal_cells(box, thole, blk, bar=None):
    """cells whose centre lies in the pad box (or bar) and are free, per layer"""
    out = {}
    r = bar or box
    i0, i1 = int(math.ceil((r[0] - RX0) / RSTEP - 1e-9)), int(math.floor((r[2] - RX0) / RSTEP + 1e-9))
    j0, j1 = int(math.ceil((r[1] - RY0) / RSTEP - 1e-9)), int(math.floor((r[3] - RY0) / RSTEP + 1e-9))
    for ly in (('top', 'bottom') if thole else ('top',)):
        out[ly] = {(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1) if (i, j) not in blk[ly]}
    return out


def bars_of(B, net):
    """one copper bar over each SMD pad group of the net (1.5 wide where that keeps 0.25 from other nets' pads, else the pads' own box)"""
    pads = []
    for ref in FR_PARTS:
        if ref in B.where:
            for k, n, pb, h in B.where[ref][1]:
                if n == net and not h:
                    pads.append((ref, pb))
    groups = []
    for ref, pb in pads:
        for g in groups:
            if g[0] == ref and ab.over(pb, g[1], 1.0):
                g[1] = (min(g[1][0], pb[0]), min(g[1][1], pb[1]), max(g[1][2], pb[2]), max(g[1][3], pb[3]))
                g[2] += 1
                break
        else:
            groups.append([ref, pb, 1])
    out = []
    half = RW / 2
    for ref, bx, cnt in groups:
        if cnt < 2:
            continue
        wide = bx
        if bx[2] - bx[0] < RW:
            c = (bx[0] + bx[2]) / 2
            wide = (c - half, wide[1], c + half, wide[3])
        if wide[3] - wide[1] < RW:
            c = (wide[1] + wide[3]) / 2
            wide = (wide[0], c - half, wide[2], c + half)
        ok = True
        for r2, (b2, ps) in B.where.items():
            for k, n, pb, h in ps:
                if n != net and pb[0] < wide[2] + RCLEAR and wide[0] < pb[2] + RCLEAR and pb[1] < wide[3] + RCLEAR and wide[1] < pb[3] + RCLEAR:
                    ok = False
        out.append(wide if ok else bx)
    return out


def route_net(B, net, others, done_rects):
    """returns (list of copper entries, None) or (None, reason). done_rects: this net's earlier copper is not needed."""
    blk, nx, ny = _blocked_maps(B, net, others)
    pads = []                                  # (ref, box, thole)
    for ref in FR_PARTS + ['J3', 'J12']:
        if ref in B.where:
            for k, n, pb, h in B.where[ref][1]:
                if n == net:
                    pads.append((ref, pb, bool(h)))
    # group SMD pads of one part that stand within 1.0 of each other into one bar
    groups = []
    for ref, pb, th in pads:
        for g in groups:
            if g['ref'] == ref and not th and not g['th'] and ab.over(pb, g['box'], 1.0):
                g['box'] = (min(g['box'][0], pb[0]), min(g['box'][1], pb[1]), max(g['box'][2], pb[2]), max(g['box'][3], pb[3]))
                break
        else:
            groups.append(dict(ref=ref, box=pb, th=th))
    for g in groups:
        g['cells'] = _pad_goal_cells(g['box'], g['th'], blk)
        if not any(g['cells'].values()):
            return None, 'no free cell at a pad of %s (%s)' % (g['ref'], net)
    jack = [g for g in groups if g['ref'] in ('J3', 'J12')]
    others_g = [g for g in groups if g['ref'] not in ('J3', 'J12')]
    # all pads of a jack on this net are alternatives: any one is enough
    todo = [dict(alts=[g for g in jack if g['ref'] == j]) for j in sorted({g['ref'] for g in jack})] + [dict(alts=[g]) for g in others_g]
    tree = {'top': set(), 'bottom': set()}
    segs = []                                  # (layer, (i, j), (i2, j2))
    first = todo.pop(0)
    # start from the first group's best cell: choose the alternative nearest to the rest
    def centre(g):
        return ((g['box'][0] + g['box'][2]) / 2, (g['box'][1] + g['box'][3]) / 2)
    c0 = centre(todo[0]['alts'][0]) if todo else (0, 0)
    g0 = min(first['alts'], key=lambda g: math.dist(centre(g), c0))
    for ly, cs in g0['cells'].items():
        tree[ly] |= cs
    start_groups = [g0]
    while todo:
        # nearest remaining target to the tree
        tc = [centre(g) for g in start_groups]
        todo.sort(key=lambda t: min(math.dist(centre(g), c) for g in t['alts'] for c in tc))
        t = todo.pop(0)
        goals = {}
        for g in t['alts']:
            for ly, cs in g['cells'].items():
                goals.setdefault(ly, set()).update(cs)
        path = _astar(tree, goals, blk, nx, ny)
        if path is None:
            return None, 'no path for %s to %s' % (net, '/'.join(g['ref'] for g in t['alts']))
        # which alt was reached
        end = path[-1]
        hit = [g for g in t['alts'] if end[2] in g['cells'] and (end[0], end[1]) in g['cells'][end[2]]]
        start_groups.append(hit[0])
        for ly, cs in hit[0]['cells'].items():
            tree[ly] |= cs
        segs.append(path)
        for a in path:
            tree[a[2]].add((a[0], a[1]))
    out = []
    half = RW / 2

    def sq(i, j):
        x, y = RX0 + i * RSTEP, RY0 + j * RSTEP
        return (x - half, y - half, x + half, y + half)
    for path in segs:
        k = 0
        while k < len(path) - 1:
            a = path[k]
            m = k + 1
            if path[m][2] != a[2]:                         # via: a square on both layers
                out.append((['top', 'bottom'], sq(a[0], a[1])))
                k = m
                continue
            di, dj = path[m][0] - a[0], path[m][1] - a[1]
            while m + 1 < len(path) and path[m + 1][2] == a[2] and (path[m + 1][0] - path[m][0], path[m + 1][1] - path[m][1]) == (di, dj):
                m += 1
            ra, rb = sq(a[0], a[1]), sq(path[m][0], path[m][1])
            out.append(([a[2]], (min(ra[0], rb[0]), min(ra[1], rb[1]), max(ra[2], rb[2]), max(ra[3], rb[3]))))
            k = m
    out.extend((['top'], r) for r in bars_of(B, net))
    return out, None


def _astar(tree, goals, blk, nx, ny):
    open_, best = [], {}
    for ly, cs in tree.items():
        for (i, j) in cs:
            if (i, j) in blk[ly]:
                continue
            st = (i, j, ly, 0)
            best[st] = 0.0
            heapq.heappush(open_, (0.0, 0.0, i, j, ly, 0, None))
    gl = [(i, j) for ly, cs in goals.items() for (i, j) in cs]
    if not gl:
        return None
    gx, gy = sum(i for i, j in gl) / len(gl), sum(j for i, j in gl) / len(gl)
    parent = {}
    cnt = 0
    while open_:
        f, g, i, j, ly, d, par = heapq.heappop(open_)
        key = (i, j, ly, d)
        if best.get(key, 1e18) < g - 1e-9:
            continue
        if (i, j) in goals.get(ly, ()):
            path, k = [], key
            while k is not None:
                path.append((k[0], k[1], k[2]))
                k = parent.get(k)
            return path[::-1]
        moves = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        for dd, (di, dj) in enumerate(moves):
            ni, nj = i + di, j + dj
            if not (0 <= ni < nx and 0 <= nj < ny) or (ni, nj) in blk[ly]:
                continue
            ng = g + 1.0 + (2.0 if d != dd + 1 and d != 0 else 0.0)
            nk = (ni, nj, ly, dd + 1)
            if ng < best.get(nk, 1e18) - 1e-9:
                best[nk] = ng
                parent[nk] = key
                heapq.heappush(open_, (ng + abs(ni - gx) + abs(nj - gy) * 0.0 + 0.0, ng, ni, nj, ly, dd + 1, key))
        ol = 'bottom' if ly == 'top' else 'top'
        if (i, j) not in blk[ol]:
            ng = g + 14.0
            nk = (i, j, ol, 0)
            if ng < best.get(nk, 1e18) - 1e-9:
                best[nk] = ng
                parent[nk] = key
                heapq.heappush(open_, (ng, ng, i, j, ol, 0, key))
    return None


def route_fridge(B):
    """routes all fridge current nets; returns (entries, problems)"""
    others = []
    for c in uv_copper():
        xs, ys = [p[0] for p in c['polygon']], [p[1] for p in c['polygon']]
        others.append((c['net'], c['layers'], (min(xs), min(ys), max(xs), max(ys))))
    entries, problems = [], []
    for net in ROUTE_ORDER:
        for r in bars_of(B, net):
            others.append((net, ['top'], r))
    for net in ROUTE_ORDER:
        res, why = route_net(B, net, others, None)
        if res is None:
            problems.append(why)
            continue
        for lay, r in res:
            others.append((net, lay, r))
            entries.append(dict(owner='fridge %s' % net, net=net, layers=lay, polygon=rect_poly(r), kind='fridge current copper, 1.5 wide (router)'))
    return entries, problems



# ------------------------------------------------------------------------------------------------ the two fences (brief F, part 2 item 1)
FENCE_FR = (125.5, 47.75, None, None)                     # the fridge zone: x >= 125.5, y >= 47.75, down to the board's bottom edge
FR_FENCE_NETS = 'FR_IN FR_IN_F SRC_FR FR_24V FR_OUT_P FR_SW PGND_FR GATE_FR VCAP_FR OV_FR DVDT_FR DVDT_FR_D FR_GATE LED3_A'.split()
UV_RING_NETS = 'PGND_UV UV_GATE UV_DRV_OUT GATE_UV SRC_UV OV_UV DVDT_UV DVDT_UV_D LED2_A'.split()      # nets that live inside the UV ring (area_budget.inside)
UV_CURRENT_NETS = 'UV_IN UV_IN_F UV_12V UV_SW'.split()
_NETLIST = json.load(open(os.path.join(HERE, 'netlist.json')))['parts']


DRIVER_GROUP = ('U7', 'NT1', 'NT2', 'C24', 'C25')            # brief C rule 7: they stand at Q5, inside the ring, on nets (V8_REG, GND) the ring does not own


def part_nets(ref):
    return {v for v in _NETLIST[ref]['pins'].values() if isinstance(v, str)}


def ring_map(B):
    """The cells inside the UV ring: what a walker can reach from the PGND_UV strip without crossing UV copper (area_budget.inside), plus the UV copper itself."""
    M = ab.Map()
    cu = [r for n, r in ab.solid(PLAN) if n not in ('GND, tab',)]
    for n, r in ab.solid(PLAN):
        if n not in ('PGND_UV', 'GND, tab'):
            M.put(r)
    for r in [B.where[q][0] for q in ('XF2', 'Q3', 'Q4')] + [(0, 86.0, W, H)]:
        M.put(r)
    x0, y0, x1, y1 = PLAN['paths']['PGND_UV'][0]
    todo, seen = [(int((x0 + x1) / 2 / G), int(y0 / G) + 2)], set()
    while todo:
        i, j = todo.pop()
        if (i, j) in seen or not (0 <= i < M.nx and 0 <= j < M.ny) or M.rows[j] >> i & 1:
            continue
        seen.add((i, j))
        todo += [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
    for r in cu:
        a, b = M.span(r[0], r[2], M.nx)
        c, d = M.span(r[1], r[3], M.ny)
        seen.update((i, j) for i in range(a, b) for j in range(c, d))
    return seen


def fence_report(B, boxes):
    """boxes: ref -> courtyard bbox. Returns (rows, text lines). Fridge fence: parts on a fridge net wholly inside, every other part wholly outside.
    UV ring: parts on a ring-interior net inside it, no other part inside."""
    ring = ring_map(B)
    cells = lambda b: [(i, j) for i in range(int((b[0] + 0.05) / G), int((b[2] - 0.05) / G) + 1) for j in range(int((b[1] + 0.05) / G), int((b[3] - 0.05) / G) + 1)]
    out = {'fr_out': [], 'fr_in': [], 'ring_out': [], 'ring_in': []}
    for ref, b in boxes.items():
        if b is None or ref not in _NETLIST:
            continue
        nets = part_nets(ref)
        on_fr = bool(nets & set(FR_FENCE_NETS)) and ref != 'NT2'
        in_fr = b[0] >= FENCE_FR[0] - 0.01 and b[1] >= FENCE_FR[1] - 0.01
        touch_fr = b[2] > FENCE_FR[0] + 0.01 and b[3] > FENCE_FR[1] + 0.01
        if on_fr and not in_fr:
            out['fr_out'].append((ref, round(max(FENCE_FR[0] - b[0], FENCE_FR[1] - b[1], 0), 2)))
        if not on_fr and touch_fr and ref[0] != 'H':
            out['fr_in'].append(ref)
        on_ring = bool(nets & set(UV_RING_NETS)) and ref not in ('XF2', 'Q3', 'Q4') and ref[0] != 'J'
        cs = cells(b)
        n_in = sum(1 for c in cs if c in ring)
        if on_ring and n_in < len(cs):
            out['ring_out'].append((ref, '%d of %d cells' % (len(cs) - n_in, len(cs))))
        ring_part = bool(nets & set(UV_RING_NETS + UV_CURRENT_NETS)) or on_ring or ref in DRIVER_GROUP or ref[0] == 'H'
        if not ring_part and n_in:
            out['ring_in'].append(ref)
    return out


# ------------------------------------------------------------------------------------------------ the build

FRIDGE_ZONE = (125.25, 47.5, 149.5, 86.0)
HAND = {     # ref: (box left, box top, ab turn t clockwise): the fridge zone as found by optimise_fridge() (brief F: all 25 parts of the zone annealed together, spare 0.25)
    'F3': (125.5, 73.0, 270), 'D3': (129.5, 75.5, 90), 'C19': (126.0, 65.25, 90), 'U10': (128.75, 69.25, 0), 'C20': (129.5, 73.0, 0), 'R12': (128.25, 59.5, 180), 'R13': (128.5, 54.75, 0), 'C21': (133.75, 71.75, 90), 'Q6': (128.75, 61.75, 270), 'Q7': (135.25, 63.75, 0), 'D18': (136.25, 70.25, 180), 'R40': (132.0, 58.0, 270), 'C33': (128.25, 57.0, 180), 'R41': (126.0, 59.5, 90), 'C22': (137.25, 48.75, 270), 'C23': (137.0, 73.0, 180), 'F4': (135.25, 59.75, 180), 'Q8': (134.75, 77.75, 0), 'R14': (132.75, 85.5, 270), 'R15': (131.0, 83.25, 180), 'D8': (142.25, 70.25, 90), 'LED3': (132.0, 49.75, 180), 'R16': (132.25, 54.75, 180), 'TP7': (142.75, 65.25, 90), 'TP9': (135.0, 84.25, 0),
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


def place_vol_pair(B, spare, sw1=None):
    """Brief E item 5: VOL- (SW4) left and VOL+ (SW3) right, side by side on one row, 8 to 15 mm between centres, nothing between them,
    both turned the same way; the staff button (SW1) at least 15 mm away. Cheapest legal pair by signal-wire length."""
    zs = [(max(z[0], EDGE_MIN), max(z[1], EDGE_MIN), min(z[2], W - EDGE_MIN), min(z[3], H - EDGE_MIN)) for z in PLAN['zones'][ZONE['SW3']]]
    best = None
    for t in (0, 90):
        b0 = ab.turned(ab.C['SW3'][0], t, 0, 0)
        ps0 = ab.pads('SW3', 0, 0, t)
        a, c = b0[2] - b0[0] + spare, b0[3] - b0[1] + spare
        for zx0, zy0, zx1, zy1 in zs:
            for j in range(int((zy1 - zy0 - c) / 0.5) + 1):
                by = round((zy0 + j * 0.5) / G) * G
                for i in range(int((zx1 - zx0 - a) / 0.5) + 1):
                    bx = round((zx0 + i * 0.5) / G) * G
                    x, y = bx - b0[0] + spare / 2, by - b0[1] + spare / 2
                    ps4 = shifted(ps0, x, y)
                    r4 = (bx, by, bx + a, by + c)
                    c4 = cost_of(B, 'SW4', ps4)
                    if best and c4 >= best[0]:
                        continue
                    if not B.M.free(r4) or not ab.allowed('SW4', (r4[0] + spare / 2, r4[1] + spare / 2, r4[2] - spare / 2, r4[3] - spare / 2)):
                        continue
                    for d in (8.0, 8.5, 9.0, 9.5, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0):
                        r3 = (bx + d, by, bx + d + a, by + c)
                        if r3[2] > zx1 + 0.01 or not B.M.free(r3) or not B.M.free((r4[2], by, r3[0], by + c)):
                            continue
                        if not ab.allowed('SW3', (r3[0] + spare / 2, r3[1] + spare / 2, r3[2] - spare / 2, r3[3] - spare / 2)):
                            continue
                        c3 = cost_of(B, 'SW3', shifted(ps0, x + d, y))
                        tot = c3 + c4
                        if sw1 and math.dist(((r4[0] + r4[2]) / 2, (r4[1] + r4[3]) / 2), sw1) < 17.0:
                            continue
                        if best is None or tot < best[0]:
                            best = (tot, x, y, t, d)
    tot, x, y, t, d = best
    B.put('SW4', x, y, t, spare)
    B.put('SW3', x + d, y, t, spare)
    gap = ((B.box['SW4'][2] + B.box['SW3'][0]) / 2)
    B.M.put((B.box['SW4'][2], B.box['SW4'][1], B.box['SW3'][0], B.box['SW3'][3]))      # nothing may stand between them
    return d


def build(spare=0.5):
    B = Board()
    FENCE['ring'] = ring_map(B)
    for net, l, r in PLAN['plates'][-2:]:                       # the two new UV_SW plates at J7 are reserved too (parts must not stand on them)
        B.M.put((r[0] - 0.25, r[1] - 0.25, r[2] + 0.25, r[3] + 0.25))
    B.put('U11', 41.5, 79.0, 180, 0.0)           # on the right-hand end of its 600 mm2 copper: tab on the copper, leads pointing right, clear of it
    B.c8_distance = place_c8(B, spare)
    for ref, (x0, y0, t) in HAND.items():
        seed(B, ref, x0, y0, t, spare)
    B.fr_copper, B.fr_problems = route_fridge(B)
    for e in B.fr_copper:                                     # the fridge copper is reserved: nothing else may stand on it
        r = e['polygon']
        B.M.put((r[0][0] - 0.25, r[0][1] - 0.25, r[2][0] + 0.25, r[2][1] + 0.25))
    for chip, caps in (('U11', ['C34', 'C35']), ('U2', ['C9']), ('D8', ['C23'])):         # the chips that stand already: their capacitors now, before the room is gone
        for cap in caps:
            g = search(B, cap, [(0.5, 0.5, W - 0.5, H - 0.5)], spare, window=((B.box[chip][0] + B.box[chip][2]) / 2, (B.box[chip][1] + B.box[chip][3]) / 2, 18.0) if chip != 'U2' else (8.6, 32.3, 12.0), step=0.25)
            if g:
                B.put(cap, g[1], g[2], g[3], spare)
    B.vol_distance = place_vol_pair(B, spare, sw1=(17.0, 18.0))
    left = initial_pack(B, spare)
    improve(B, spare, passes=int(os.environ.get('IMPROVE_PASSES', 2)))
    relocate(B, spare, passes=int(os.environ.get('RELOC_PASSES', 4)), lam=float(os.environ.get('RELOC_LAM', 3.0)))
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
    # the two fences
    fe = fence_report(B, {p['ref']: p['courtyard_bbox'] for p in parts})
    rep('F1 fridge fence: parts on a fridge net wholly inside x>=125.5, y>=47.75', 'outside: %s' % (fe['fr_out'] or 'none'), not fe['fr_out'])
    rep('F1 fridge fence: no other part inside it', 'inside: %s' % (fe['fr_in'] or 'none'), not fe['fr_in'])
    rep('F1 UV ring: parts on a ring net wholly inside', 'not inside: %s' % (fe['ring_out'] or 'none'), not fe['ring_out'])
    rep('F1 UV ring: no other part inside', 'inside: %s' % (fe['ring_in'] or 'none'), not fe['ring_in'])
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
    ca = uv_copper() + B.fr_copper
    if B.fr_problems:
        say('FRIDGE COPPER PROBLEMS: %s' % B.fr_problems)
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
