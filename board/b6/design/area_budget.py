#!/usr/bin/env python3
"""Area budget for the B.6 carrier board: does everything fit 150 x 100 mm? Numbers for AREA_BUDGET.md.

    KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
    $KP -I b6/design/area_budget.py [A|B ...] [--w 150] [--yoff 74] [--svg FILE] [--where]

It reads the real courtyards from the KiCad footprints named in b6/kicad/pinmap.json (so a changed footprint changes the answer), then
  1. adds up courtyards, copper areas and keep-outs, and does the same sum for B.5 with the same function;
  2. measures the two long edges;
  3. packs every part into its zone of the floorplan, without overlap, with growing spare room round every part, until it no longer fits.
     In plan A the parts of the UV section's tight corners are placed by hand, and the nearness rules (PLAN['A']['rules']) must hold as well:
     a part with a rule only goes where its pad is near enough to the pad it serves. "It packs" means it packs with these rules on;
  4. checks plan A's copper: the UV path joined up and 4.2 mm wide, pads against foreign copper, the six wires to U7, nothing cut off by the UV
     ring, and the inductance of the switching loop Q5 - D4 - C18.
The packing is a test of room, NOT a placement: apart from these checks it knows nothing of wiring.

A = the jack order decided in decisions.md section 10 (J1, J2, J7, J3, J12).  B = the fridge jacks between SETUP and UV (J1, J3, J12, J2, J7).
Board frame: mm, origin top left, x right, y down. Exit code 1 if the recommended plan does not pack.
"""
import json
import math
import os
import sys

sys.dont_write_bytecode = True
import pcbnew  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(HERE, '..', 'kicad'))
import drawings  # noqa: E402

STOCK = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'
X_OFF, EDGE = 12.5, 0.5                       # Mega x of our left edge (brief); nothing nearer the board edge than this, except edge connectors
G = 0.25                                      # packing grid
mm = pcbnew.ToMM
RECOMMENDED = 'A'
CLEAR, GATE_WIRE = 0.2, 0.3                     # least gap between nets (B.5's rule file), width of a gate wire
G1_WIDTH = 4.2                                # gate G1
LOOP_MAX = 20.0                               # nH, the switching loop: what decisions.md section 4.7 assumes for Q5's drain overshoot
args = sys.argv[1:]


def opt(name, default):
    return type(default)(args[args.index(name) + 1]) if name in args else default


W, H, Y_OFF = opt("--w", 150.0), 100.0, opt("--yoff", 74.0)


def mega(x, y):
    return x - X_OFF, Y_OFF - y


# ---------------------------------------------------------------- courtyards, from the footprints themselves

def courtyards(pinmap, pretty):
    """ref -> (bbox at rotation 0 about the footprint origin, true courtyard area)"""
    out, cache = {}, {}
    for ref, e in json.load(open(pinmap))['parts'].items():
        name = e.get('footprint')
        if not name:
            continue
        if name not in cache:
            lib, fpn = name.split(':', 1)
            fp = pcbnew.FootprintLoad(pretty if lib == 'MagicMillipod' else os.path.join(STOCK, lib + '.pretty'), fpn)
            fp.BuildCourtyardCaches()
            c = fp.GetCourtyard(pcbnew.F_CrtYd)
            if c.OutlineCount():
                b, area = c.BBox(), c.Area() / 1e12
                box = (mm(b.GetLeft()), mm(b.GetTop()), mm(b.GetRight()), mm(b.GetBottom()))
            else:                                              # net ties: KiCad gives no courtyard; pads plus 0.25
                bs = [p.GetBoundingBox() for p in fp.Pads()]
                box = (min(mm(b.GetLeft()) for b in bs) - .25, min(mm(b.GetTop()) for b in bs) - .25, max(mm(b.GetRight()) for b in bs) + .25, max(mm(b.GetBottom()) for b in bs) + .25)
                area = (box[2] - box[0]) * (box[3] - box[1])
            cache[name] = (box, area)
        out[ref] = cache[name]
    return out


C = courtyards(os.path.join(HERE, '..', 'kicad', 'pinmap.json'), os.path.join(HERE, '..', 'kicad', 'MagicMillipod.pretty'))
PINS = json.load(open(os.path.join(HERE, '..', 'kicad', 'pinmap.json')))['parts']
SMD = {r for r, e in PINS.items() if not e.get('drill')}
HEIGHT = {r: d['h'] for d in drawings.PARTS.values() for r in d['refs']}


def size(ref):
    b = C[ref][0]
    return b[2] - b[0], b[3] - b[1]


def R(a, b):
    return ['R%d' % i for i in range(a, b + 1)]


GROUPS = {
    'SETUP': 'F1 D1 C1 U8 C2 R1 R2 C3 Q1 Q2 D16 R37 C32 R38 C4 C35 C34 R42 D7 TP1 TP2 U3 C5 C6 U5 C7 C8 LED1 R5 TP3 TP4 TP5 TP10 R3 R4 C10'.split(),
    'UV': 'D2 C11 U9 C12 R6 R7 C13 D17 R8 C14 R39 C18 R9 R10 LED2 R11 TP6 TP8 TP11 XF2 C15 C16 C17 D4'.split(),
    'FRIDGE': 'F3 D3 C19 U10 C20 R12 R13 C21 Q6 Q7 D18 R40 C33 R41 C22 C23 F4 Q8 R14 R15 D8 LED3 R16 TP7 TP9'.split(),
    'DRIVER': 'U7 C24 C25 NT1 NT2'.split(),        # beside Q5: inside the UV ring
    'DRIVER INPUTS': R(17, 20),
    'SOUND': 'JP1 D9 D10 D11 D12 D13 D14 D15 C27 R27 R28 R29 R30 C9'.split(),
    'BUTTONS': 'R31 R32 C28 D5 SW1 R33 R34 C29 D6 SW3 R35 C30 SW4 R36 C31 SW2'.split(),
    'RINGS': 'U4 C26'.split() + R(21, 26),
    'MIXED': 'U6 J10 J9'.split(),
}
COPPER = {'Q3': ('UV_IN_F', 645.0), 'Q4': ('UV_12V', 645.0), 'Q5': ('UV_SW', 645.0), 'U11': ('GND, tab', 600.0)}
HOLES = {'H1': (4.0, 4.0), 'H2': (W - 4, 4.0), 'H3': (4.0, 96.0), 'H4': (W - 4, 96.0)}
for _h, _p in drawings.MEGA_HOLES.items():
    HOLES[_h] = mega(*_p)
RING = {'H5': 3.0, 'H6': 3.0, 'H7': 3.0, 'H8': 3.0, 'H11': 1.85}

# The sound board: left edge 1.0 inside ours (as B.5's 1.016); its top socket row on Mega y 41.7 (why: AREA_BUDGET.md section 4)
U2_VIN = (1.0 + 7.62, Y_OFF - 41.7)
U2_BOX = (U2_VIN[0] - 7.62, U2_VIN[1] - 1.27, U2_VIN[0] + 43.18, U2_VIN[1] + 21.59)
for _h, (_dx, _dy) in drawings.U2_HOLES.items():
    HOLES[_h] = (U2_VIN[0] + _dx, U2_VIN[1] + _dy)
# The Mega's two ICSP headers (2 x 3 pins, about 8.5 high): no through-hole leads above them. Centres: KiCad's template (ICSP) and Arduino's
# board file (ICSP1); half sizes = plastic 3.81 x 2.54 plus 1.5 all round.
ICSP = {}
for _n, _x, _y, _a, _b in (('ICSP', 64.897, 27.94, 4.04, 5.31), ('ICSP1', 18.288, 46.228, 5.31, 4.04)):
    _cx, _cy = mega(_x, _y)
    ICSP[_n] = (_cx - _a, _cy - _b, _cx + _a, _cy + _b)
UNDER_MAX = 7.0                                # tallest part under the sound board (11.04 gap, less its solder joints and air)

# ---------------------------------------------------------------- the two floorplans: fixed parts, copper, zones

TOP_EDGE = [('J8', 8.5), ('J4', 17.5), ('J5', 35.5), ('J6', 49.75), ('J11', 64.0)]      # courtyard left sides along y = 0
JACK_A = {'J1': 24.0, 'J2': 93.0, 'J7': 112.0, 'J3': 126.0, 'J12': 138.0}
JACK_B = {'J1': 24.0, 'J3': 52.0, 'J12': 67.0, 'J2': 101.0, 'J7': 121.0}

# Copper rectangles (x0, y0, x1, y1) by FET / regulator. A FET stands on the edge of its own rectangle: only its leads stick out.
# Zones are lists of rectangles, tried in turn. Over the Mega they hang on the two header rows, so they move with Y_OFF.
YT, YB = Y_OFF - 50.8, Y_OFF - 2.54              # the two header rows
U11_TOP = math.ceil(4 * (YB + 1.2)) / 4
U11_W = math.ceil(4 * 600.0 / (85.9 - U11_TOP)) / 4
TOPBAND = (EDGE, 10.0, 80.0, YT - 1.2)           # between the top-edge connectors and J13-J15
MID_R = (U2_BOX[2] + 0.25, YT + 1.2, 80.0, YB - 1.2)      # right of the sound board
MID_T = (EDGE, YT + 1.2, 80.0, U2_BOX[1] + 1.0)  # between J13/J14 and the sound board
UNDER = (EDGE, U2_BOX[1], U2_BOX[2], U2_BOX[3])  # under the sound board: low parts only
LOWMID = (EDGE, U2_BOX[3] + 0.25, 57.5, YB - 1.2)         # between the sound board and J16/J17
# ---------------------------------------------------------------- real pads, so that nets and distances can be checked

NETS = json.load(open(os.path.join(HERE, 'netlist.json')))['parts']
TURN = {0: lambda x, y: (x, y), 90: lambda x, y: (-y, x), 180: lambda x, y: (-x, -y), 270: lambda x, y: (y, -x)}      # clockwise, seen from above
_pads = {}


def turned(b, t, x, y):
    (xa, ya), (xb, yb) = TURN[t](b[0], b[1]), TURN[t](b[2], b[3])
    return x + min(xa, xb), y + min(ya, yb), x + max(xa, xb), y + max(ya, yb)


def pads(ref, x=0.0, y=0.0, t=0):
    """[(pad number, net, box, has a hole)] of a part whose origin is at x, y, turned t degrees clockwise (KiCad counts the other way)."""
    name = PINS[ref]['footprint']
    if name not in _pads:
        lib, fpn = name.split(':', 1)
        fp = pcbnew.FootprintLoad(os.path.join(HERE, '..', 'kicad', 'MagicMillipod.pretty') if lib == 'MagicMillipod' else os.path.join(STOCK, lib + '.pretty'), fpn)
        out = []
        for p in fp.Pads():
            if p.GetNumber():
                b = p.GetBoundingBox()
                out.append((p.GetNumber(), (mm(b.GetLeft()), mm(b.GetTop()), mm(b.GetRight()), mm(b.GetBottom())), p.GetDrillSize().x > 0))
        _pads[name] = out
    net = {}
    for key, n in PINS[ref]['pads'].items():
        for k in (n if isinstance(n, list) else [n]):
            net[k] = NETS[ref]['pins'].get(key)
    return [(k, net.get(k), turned(b, t, x, y), hole) for k, b, hole in _pads[name]]


def mid(b):
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def apart(a, b):
    return math.hypot(max(a[0] - b[2], b[0] - a[2], 0), max(a[1] - b[3], b[1] - a[3], 0))


# ---------------------------------------------------------------- the two floorplans

Y5 = 47.25                                       # Q5's centre
Q5_OUT = (102.0, Y5 - 3.08)                      # where Q5's gate wire comes out from under the chip
Q3_OUT = (106.27, 6.7)                           # the same for Q3
FR_IN_ZONE = (133.5, 86.0)                       # where FR_DRV_OUT comes up between J3 and J12
PLAN = {
    # Plan A. Both layers carry the 13.5 A, so no other current path may cross it: the plus side is an arch (J2 centre, XF2, Q3, Q4, J7 centre) and
    # the minus side (J7 sleeve, Q5, J2 sleeve) lies inside it. "copper" and "paths" are on both layers; "plates" on one layer (T top, B bottom).
    # "set" = parts placed by hand: origin x, y and turn (clockwise). Their pads are checked against every copper rectangle.
    'A': dict(jacks=JACK_A,
              copper={'Q3': [(77.5, 0.5, 104.25, 21.0), (87.5, 21.0, 104.25, 31.5)],
                      'Q4': [(134.5, 8.0, 149.5, 47.5), (120.0, 40.0, 134.5, 47.5)],
                      'Q5': [(102.5, Y5 - 3.25, 119.75, Y5 + 3.25), (101.75, Y5 + 3.25, 119.75, 81.5), (101.75, 81.5, 109.5, 86.0)],
                      'U11': [(EDGE, U11_TOP, EDGE + U11_W, 85.9)]},
              paths={'UV_IN': [(90.0, 82.75, 95.0, 86.0)], 'UV_IN_F': [(87.5, 31.5, 93.5, 62.25)], 'SRC_UV': [(106.75, 0.5, 140.75, 6.0)],
                     'UV_12V': [(120.0, 47.5, 125.25, 86.0), (110.25, 81.75, 120.0, 86.0)], 'PGND_UV': [(97.25, Y5 - 3.25, 101.5, 86.0)]},
              plates=[('PGND_UV', 'TB', (97.25, 40.65, 101.1, Y5 - 3.25)), ('PGND_UV', 'B', (97.25, 38.15, 102.4, 40.65)), ('PGND_UV', 'B', (97.25, 31.75, 134.25, 38.15)), ('PGND_UV', 'B', (104.5, 6.5, 134.25, 31.75)),
                      ('UV_12V', 'B', (102.6, 38.4, 120.0, Y5 - 3.5)), ('UV_12V', 'T', (102.9, 41.0, 105.25, Y5 - 3.5)), ('UV_12V', 'T', (109.75, 38.2, 120.0, Y5 - 3.5)),
                      ('UV_12V', 'T', (108.5, 32.5, 134.5, 38.2)), ('UV_12V', 'T', (120.0, 38.2, 134.5, 40.0)), ('UV_12V', 'T', (129.0, 17.0, 134.5, 20.0)),
                      ('UV_SW', 'T', (105.5, 39.5, 109.5, Y5 - 3.25))],
              set={'XF2': (89.8, 79.25, 270), 'Q3': (104.5, 3.6, 180), 'Q4': (137.6, 8.5, 90), 'Q5': (103.75, Y5, 0), 'U9': (109.0, 11.5, 0),
                   'C18': (102.0, 42.4, 180), 'D4': (123.0, 41.25, 180), 'R9': (103.85, 38.9, 90), 'R10': (107.08, 36.25, 270), 'U7': (97.6, 35.0, 0), 'C25': (102.5, 34.2, 270), 'C24': (104.75, 34.15, 270),
                   'NT1': (99.4, 39.15, 180), 'NT2': (94.7, 41.2, 270), 'D2': (95.35, 52.0, 0), 'C11': (95.37, 57.5, 0),
                   'C15': (114.8, 34.1, 270), 'C16': (127.94, 34.1, 270), 'C17': (130.4, 18.4, 180), 'TP11': (112.0, 62.0, 0), 'TP6': (130.0, 44.0, 0), 'TP8': (106.1, 30.2, 0)},
              keep_clear={'wires to U7': (93.5, 45.0, 97.25, 62.25), 'wires beside XF2': (95.25, 62.25, 97.25, 78.0)},          # the six wires, after they pass under XF2
              zones={'UV': [(104.5, 6.25, 134.5, 38.15)], 'FRIDGE': [(125.25, 47.5, 149.5, 86.0)], 'DRIVER': [], 'DRIVER INPUTS': [(62.0, YB + 1.2, 86.5, 99.5)],
                     'SETUP': [LOWMID, (EDGE, YB + 1.2, 62.0, 99.5), (57.5, YB - 12, 80.0, YB - 1.2)],
                     'RINGS': [TOPBAND, MID_R, MID_T, UNDER], 'BUTTONS': [TOPBAND, MID_R, MID_T, UNDER], 'MIXED': [MID_R], 'SOUND': [UNDER, MID_T, MID_R]},
              # (part, net, to what, at most mm): pad centre to pad centre on the same net; "to" = part, part.pad, 'copper' (edge of that net's copper) or a point.
              # 5 mm = brief C rule 8 (bypass parts); the 10 mm ones are our own choice.
              rules=[('C24', 'V8_REG', 'U7.6', 5), ('C25', 'V8_REG', 'U7.6', 5), ('NT1', 'GND', 'U7.3', 5), ('NT2', 'GND', 'U7.3', 5), ('NT1', 'PGND_UV', 'copper', 1.5),
                     ('U7', 'UV_DRV_OUT', Q5_OUT, 10), ('R9', 'UV_GATE', Q5_OUT, 5), ('R10', 'UV_GATE', 'R9', 5), ('TP8', 'UV_GATE', 'R9', 10),
                     ('C18', 'PGND_UV', 'Q5', 5), ('D2', 'UV_IN_F', 'copper', 0.5), ('D2', 'PGND_UV', 'copper', 0.5), ('C11', 'UV_IN_F', 'copper', 0.5), ('C11', 'PGND_UV', 'copper', 0.5),
                     ('U9', 'GATE_UV', Q3_OUT, 10), ('C12', 'VCAP_UV', 'U9.4', 5), ('C12', 'UV_IN_F', 'U9.5', 5), ('C13', 'OV_UV', 'U9.7', 5), ('R7', 'OV_UV', 'U9.7', 5), ('R6', 'OV_UV', 'U9.7', 5),
                     ('D17', 'GATE_UV', 'U9.6', 10), ('R8', 'DVDT_UV_D', 'D17', 10), ('C14', 'DVDT_UV', 'R8', 5), ('R39', 'DVDT_UV', 'C14', 5),
                     ('R11', 'UV_12V', 'copper', 5), ('LED2', 'LED2_A', 'R11', 10), ('LED2', 'PGND_UV', 'copper', 1),
                     ('Q8', 'FR_GATE', FR_IN_ZONE, 10), ('R14', 'FR_GATE', 'Q8', 5), ('R15', 'FR_GATE', 'Q8', 5), ('LED3', 'LED3_A', 'R16', 10), ('R16', 'FR_24V', 'C22', 10)]),
    'B': dict(jacks=JACK_B,
              copper={'Q3': [(87.5, 8.0, 106.5, 42.0)], 'Q4': [(124.5, 8.0, 143.5, 42.0)], 'Q5': [(104.0, 46.0, 120.5, 85.5)], 'U11': [(EDGE, U11_TOP, EDGE + U11_W, 85.9)]},
              zones={'UV': [(95.0, 0.5, 149.5, 86.0), (86.0, 0.5, 149.5, 86.0)], 'FRIDGE': [(41.5, YB + 1.2, 80.0, 99.5), (57.5, YB - 13, 80.0, YB - 1.2)],
                     'DRIVER': [(74.0, YB + 1.2, 95.0, 99.5)], 'DRIVER INPUTS': [(74.0, YB + 1.2, 95.0, 99.5)], 'SETUP': [LOWMID, (EDGE, YB + 1.2, 45.5, 99.5)],
                     'RINGS': [TOPBAND, MID_R, MID_T, UNDER], 'BUTTONS': [TOPBAND, MID_R, MID_T, UNDER], 'MIXED': [MID_R], 'SOUND': [UNDER, MID_T, MID_R]}),
}
ORDER = ['DRIVER', 'UV', 'DRIVER INPUTS', 'FRIDGE', 'SETUP', 'SOUND', 'MIXED', 'RINGS', 'BUTTONS']
ZONE_OF = {r: z for z, rs in GROUPS.items() for r in rs}
ZONE_OF.update(Q3='UV', Q4='UV', Q5='UV', U11='SETUP')
# ruled parts are placed first, in this order: what others are measured from comes before them; wide parts before the small ones round them
RULED = 'R11 LED2 C12 C13 R7 R6 D17 R8 C14 R39 C22 Q8 R14 R15 R16 LED3'.split()


# ---------------------------------------------------------------- occupancy map: one integer of bits per 0.25 mm row

class Map:
    def __init__(self):
        self.nx, self.ny = int(round(W / G)), int(round(H / G))
        self.rows = [0] * self.ny

    def span(self, a, b, n):
        return max(0, int(math.floor(a / G + 1e-6))), min(n, int(math.ceil(b / G - 1e-6)))

    def rect(self, x0, y0, x1, y1):
        a, b = self.span(x0, x1, self.nx)
        c, d = self.span(y0, y1, self.ny)
        m = ((1 << (b - a)) - 1) << a if b > a else 0
        return m, c, d

    def free(self, r):
        m, c, d = self.rect(*r)
        return not any(self.rows[j] & m for j in range(c, d))

    def put(self, r):
        m, c, d = self.rect(*r)
        for j in range(c, d):
            self.rows[j] |= m

    def disc(self, x, y, r):
        for j in range(self.ny):
            dy = (j + 0.5) * G - y
            if abs(dy) < r:
                w = math.sqrt(r * r - dy * dy)
                m, _, _ = self.rect(x - w, 0, x + w, G)
                self.rows[j] |= m


def solid(plan):
    """Both-layer copper as (net, rectangle)."""
    return [(COPPER[q][0], r) for q, rs in plan['copper'].items() for r in rs] + [(n, r) for n, rs in plan.get('paths', {}).items() for r in rs]


def chain(plan):
    """Does the UV current find its way? Each step: the two things must touch (0.6 allowed for jack pads that stand just below the jack line)."""
    jp = lambda ref, x, y, w, h: [(plan['jacks'][ref] + x - w / 2, H + y - h / 2, plan['jacks'][ref] + x + w / 2, H + y + h / 2)]
    cu, pa = plan['copper'], plan['paths']
    pin = lambda ref, net: [b for _, n, b, _ in pads(ref, *plan['set'][ref]) if n == net]
    steps = [('J2 centre to UV_IN', jp('J2', 0, -12, 3, 3), pa['UV_IN'], 0.6), ('UV_IN to XF2', pa['UV_IN'], pin('XF2', 'UV_IN'), 2.1), ('XF2 to UV_IN_F', pin('XF2', 'UV_IN_F'), pa['UV_IN_F'], 2.1),
             ('UV_IN_F to Q3 area', pa['UV_IN_F'], cu['Q3'], 0.1), ('Q3 area to Q3', cu['Q3'], pin('Q3', 'UV_IN_F'), 0.1), ('Q3 to SRC_UV', pin('Q3', 'SRC_UV'), pa['SRC_UV'], 0.3),
             ('SRC_UV to Q4', pa['SRC_UV'], pin('Q4', 'SRC_UV'), 0.3), ('Q4 to its area', pin('Q4', 'UV_12V'), cu['Q4'], 0.1), ('Q4 area to UV_12V', cu['Q4'], pa['UV_12V'], 0.1),
             ('UV_12V to J7 centre', pa['UV_12V'], jp('J7', 0, -12, 3, 3), 0.6), ('J7 lug to Q5 area', jp('J7', -4.75, -10.2, 2, 3.2), cu['Q5'], 2.5), ('Q5 area to Q5', cu['Q5'], pin('Q5', 'UV_SW'), 0.1),
             ('Q5 to PGND_UV', pin('Q5', 'PGND_UV'), pa['PGND_UV'], 0.1), ('PGND_UV to J2 lug', pa['PGND_UV'], jp('J2', 4.75, -10.2, 2, 3.2), 2.5)]
    gap = lambda a, b: min(apart(p, q) for p in a for q in b)
    return ['UV current path broken: %s, %.2f apart' % (n, gap(a, b)) for n, a, b, tol in steps if gap(a, b) > tol + 0.001]


def joined(plan):
    """Every one-layer plate must hang on to the both-layer copper of its net, directly or through other plates (vias where they overlap)."""
    bad = []
    for net in sorted({n for n, _, _ in plan['plates']}):
        main, rest = [r for n, r in solid(plan) if n == net], [r for n, _, r in plan['plates'] if n == net]
        while True:
            near = [r for r in rest if any(apart(r, q) < 0.001 for q in main)]
            if not near:
                break
            main += near
            rest = [r for r in rest if r not in near]
        bad += ['%s plate at (%g, %g) hangs loose' % (net, r[0], r[1]) for r in rest]
    return bad


WIRES = {'GND': 1.0, 'PGND_FR': 1.0, 'FR_DRV_OUT': 0.4, 'V8_REG': 0.25, 'UV_DRV': 0.2, 'FR_DRV': 0.2}        # mm wide


def wires(plan):
    """The six wires to U7, after they came in under XF2: three a layer beside XF2's clips, GND alone on top between the pads of D2 and C11."""
    pin = lambda ref, net: [b for _, n, b, _ in pads(ref, *plan['set'][ref]) if n == net]
    strip = plan['paths']['PGND_UV'][0][0]
    clip, edge = max(b[2] for b in pin('XF2', 'UV_IN_F') + pin('XF2', 'UV_IN')), max(r[2] for r in plan['paths']['UV_IN_F'])
    row = [('beside XF2, top', clip, strip, ('GND', 'V8_REG', 'UV_DRV')), ('beside XF2, bottom', clip, strip, ('PGND_FR', 'FR_DRV_OUT', 'FR_DRV')),
           ('past D2 and C11, bottom', edge, strip, ('PGND_FR', 'FR_DRV_OUT', 'FR_DRV', 'V8_REG', 'UV_DRV'))]
    row += [('between the pads of ' + r, max(b[2] for b in pin(r, 'UV_IN_F')), min(b[0] for b in pin(r, 'PGND_UV')), ('GND',)) for r in ('D2', 'C11')]
    row.append(('past NT2, top', max(b[2] for b in pin('NT2', 'PGND_FR')), strip, ('GND',)))
    out = [(n, b - a, sum(WIRES[w] for w in ws) + CLEAR * (len(ws) + 1)) for n, a, b, ws in row]
    return ['wires %s: %.2f of room, %.2f needed' % t for t in out if t[1] < t[2] - 0.001]


def pad_clash(plan):
    """Every pad of a part placed by hand against every copper rectangle of another net (top pads: top copper; pads with a hole: both layers),
    and the gap under Q3 and Q5 where the gate wire leaves."""
    bad, cu = [], [(n, 'TB', r) for n, r in solid(plan)] + plan['plates']
    for i, (n, l, a) in enumerate(cu):
        for n2, l2, b in cu[i + 1:]:
            if n != n2 and set(l) & set(l2) and apart(a, b) < CLEAR - 0.001:
                bad.append('%s and %s copper only %.2f apart' % (n, n2, apart(a, b)))
    for ref, at in plan['set'].items():
        for k, net, b, hole in pads(ref, *at):
            for n, l, r in cu:
                if n != net and (hole or 'T' in l) and apart(b, r) < CLEAR - 0.001:
                    if hole and l == 'B':
                        continue                               # a hole through a one-layer plate just gets its ring of clearance
                    if ref in ('Q3', 'Q4') and net == 'GATE_UV' and n == 'SRC_UV':
                        continue                               # the source copper is notched round the gate pad
                    if ref == 'Q5' and net == 'UV_GATE' and n == 'PGND_UV':
                        continue
                    if ref == 'Q5' and net == 'PGND_UV' and n == 'UV_SW' or ref in ('Q3', 'Q4') and net == 'SRC_UV' and n == COPPER[ref][0]:
                        continue                               # seen by chain(): the fill stops at the chip's own pads
                    bad.append('%s pad %s (%s) is %.2f from %s copper' % (ref, k, net, apart(b, r), n))
    p = {k: b for k, _, b, _ in pads('Q5')}
    if p['5'][0] - p['1'][2] < GATE_WIRE + 2 * CLEAR:
        bad.append('gap between leads and drain pad %.2f: no room for a gate wire' % (p['5'][0] - p['1'][2]))
    return bad


def inside(plan, where):
    """Parts that need a net which lives inside the UV ring must be reachable from PGND_UV without crossing the ring's copper (both layers are taken
    there). Walls: the UV current copper, the fuse, Q3, Q4, and the line of jack pads (y 86). Returns the parts that cannot be reached."""
    M, nets = Map(), {'PGND_UV', 'UV_GATE', 'UV_DRV_OUT', 'GATE_UV', 'SRC_UV', 'OV_UV', 'DVDT_UV', 'DVDT_UV_D', 'LED2_A'}
    for n, r in solid(plan):
        if n not in ('PGND_UV', 'GND, tab'):
            M.put(r)
    for r in [where[q][0] for q in ('XF2', 'Q3', 'Q4')] + [(0, 86.0, W, H)]:
        M.put(r)
    x0, y0, x1, y1 = plan['paths']['PGND_UV'][0]
    todo, seen = [(int((x0 + x1) / 2 / G), int(y0 / G) + 2)], set()
    while todo:
        i, j = todo.pop()
        if (i, j) in seen or not (0 <= i < M.nx and 0 <= j < M.ny) or M.rows[j] >> i & 1:
            continue
        seen.add((i, j))
        todo += [(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)]
    bad = []
    for ref, (box, ps) in where.items():
        if ref in ('XF2', 'Q3', 'Q4') or ref[0] == 'J':
            continue
        for k, net, b, _ in ps:
            x, y = mid(b)
            if net in nets and (int(x / G), int(y / G)) not in seen:
                bad.append('%s.%s' % (ref, k))
    return bad


def span_of(rule, where, plan):
    """The distance a nearness rule speaks of, or None when its other end is not placed yet."""
    ref, net, to, _ = rule
    mine = [b for _, n, b, _ in where[ref][1] if n == net]
    if isinstance(to, tuple):
        return min(math.dist(mid(b), to) for b in mine)
    if to == 'copper':
        return min(apart(mid(b) * 2, r) for b in mine for n, r in solid(plan) + [(n, r) for n, _, r in plan['plates']] if n == net)
    other, _, pad = to.partition('.')
    if other not in where:
        return None
    return min(math.dist(mid(b), mid(c)) for b in mine for k, n, c, _ in where[other][1] if n == net and (not pad or k == pad))


# ---------------------------------------------------------------- the switching loop: Q5 drain, D4, C18, Q5 source

def loop(plan):
    """The stretches of the loop, from the pads where the plan puts them: (name, from, to (x, y, z), width, filaments, layers)."""
    pin = lambda ref, net: [mid(b) for _, n, b, _ in pads(ref, *plan['set'][ref]) if n == net]
    av = lambda ps: (sum(p[0] for p in ps) / len(ps), sum(p[1] for p in ps) / len(ps))
    src, drn, a, k = av(pin('Q5', 'PGND_UV')), av(pin('Q5', 'UV_SW')), pin('D4', 'UV_SW')[0], pin('D4', 'UV_12V')[0]
    cp, cm = pin('C18', 'UV_12V')[0], pin('C18', 'PGND_UV')[0]
    via, turn, zd = (cp[0] + 1.3, cp[1]), (109.75, k[1]), 3.0   # D4's axis: half its 5.3 body and a little air; from x 109.75 on UV_12V lies under it on both layers
    hole = [b for _, n, b, _ in pads('D4', *plan['set']['D4']) if n == 'UV_SW'][0]
    under = [r for n, l, r in plan['plates'] if (n, l) == ('UV_12V', 'B')][0]
    slot = max(0.3, hole[1] - CLEAR - under[1]) + max(0.3, under[3] - hole[3] - CLEAR)      # what the anode's hole leaves of the bottom copper
    return inductance([
        ('C18 itself', cp + (0.8,), cm + (0.8,), 2.5, 5, [0]), ('PGND_UV', cm + (0,), src + (0,), 3.0, 5, [0, -1.6]), ('Q5 itself', src + (0.5,), drn + (0.5,), 4.0, 5, [0]),
        ('UV_SW to D4', drn + (0,), a + (0,), 4.0, 5, [0]), ('D4 lead', a + (0,), a + (zd,), 1.3, 1, [0]), ('D4', a + (zd,), k + (zd,), 1.3, 1, [0]), ('D4 lead', k + (zd,), k + (0,), 1.3, 1, [0]),
        ('UV_12V under D4', k + (0,), turn + (0,), 5.0, 7, [0, -1.6]), ('UV_12V past the anode', turn + (-1.6,), via + (-1.6,), slot, 7, [0]), ('vias', via + (-1.6,), via + (0,), 1.8, 4, [0]),
        ('C18 pad', via + (0,), cp + (0,), 2.5, 5, [0])])


def inductance(stretches):
    """nH of a closed loop. Every stretch is cut into thin parallel filaments; the current shares itself so that the stored energy is least (how fast
    edges behave). Copper that is not part of the loop is left out: it could only lower the figure. One filament = a round wire of that diameter."""
    fil, sec = [], []
    for s, (_, p, q, w, n, layers) in enumerate(stretches):
        dx, dy = q[0] - p[0], q[1] - p[1]
        l = math.hypot(dx, dy)
        nx, ny = (-dy / l, dx / l) if l > 1e-6 else (0.0, 1.0)
        for z in layers:
            for i in range(n):
                o = ((i + 0.5) / n - 0.5) * w
                fil.append(((p[0] + nx * o, p[1] + ny * o, p[2] + z), (q[0] + nx * o, q[1] + ny * o, q[2] + z), 0.2235 * (w / n + 0.035) if n > 1 else w / 2))
                sec.append(s)
    gp = [(-0.9061798459, 0.2369268851), (-0.5384693101, 0.4786286705), (0.0, 0.5688888889), (0.5384693101, 0.4786286705), (0.9061798459, 0.2369268851)]

    def mutual(f, g):
        (p, q, r), (u, v, r2) = f, g
        d1, d2 = [q[i] - p[i] for i in range(3)], [v[i] - u[i] for i in range(3)]
        dot = sum(x * y for x, y in zip(d1, d2))
        if abs(dot) < 1e-9:
            return 0.0
        l1, l2 = math.sqrt(sum(x * x for x in d1)), math.sqrt(sum(x * x for x in d2))
        if abs(dot) > 0.999999 * l1 * l2:                      # parallel: the exact integral
            e = [x / l1 for x in d1]
            s1 = sum((u[i] - p[i]) * e[i] for i in range(3))
            s2 = sum((v[i] - p[i]) * e[i] for i in range(3))
            d = max(math.sqrt(sum((u[i] - p[i] - s1 * e[i]) ** 2 for i in range(3))), min(r, r2))
            G2 = lambda z: z * math.asinh(z / d) - math.hypot(z, d)
            return 0.1 * (G2(s2) - G2(s2 - l1) + G2(s1 - l1) - G2(s1))
        tot = 0.0
        for c in range(4):
            for t, wt in gp:
                for c2 in range(4):
                    for t2, wt2 in gp:
                        s1, s2 = (c + (t + 1) / 2) / 4, (c2 + (t2 + 1) / 2) / 4
                        tot += wt * wt2 / 64 / math.sqrt(sum((p[i] + d1[i] * s1 - u[i] - d2[i] * s2) ** 2 for i in range(3)) + (max(r, r2) * 0.5) ** 2)
        return 0.1 * dot * tot                                 # mu0 / 4 pi = 0.1 nH per mm

    n, m = len(fil), len(stretches)
    A = [[0.0] * (n + m + 1) for _ in range(n + m)]
    for i in range(n):
        for j in range(i, n):
            if i == j:
                l = math.dist(fil[i][0], fil[i][1])
                v = 0.2 * (l * math.log((l + math.hypot(l, fil[i][2])) / fil[i][2]) - math.hypot(l, fil[i][2]) + fil[i][2])
            else:
                v = mutual(fil[i], fil[j])
            A[i][j] = A[j][i] = v
        A[i][n + sec[i]] = A[n + sec[i]][i] = 1.0
    for s in range(m):
        A[n + s][n + m] = 1.0
    M = [row[:] for row in A]
    for c in range(n + m):                                     # Gauss
        p = max(range(c, n + m), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n + m):
            f = M[r][c] / M[c][c]
            if f:
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    x = [0.0] * (n + m)
    for c in range(n + m - 1, -1, -1):
        x[c] = (M[c][n + m] - sum(M[c][j] * x[j] for j in range(c + 1, n + m))) / M[c][c]
    return sum(x[i] * A[i][j] * x[j] for i in range(n) for j in range(n))


def fixed(plan, problems):
    """Everything whose place is given: jacks, top-edge connectors, header joints, holes, sockets, copper areas, and the parts placed by hand."""
    M, boxes, where = Map(), [], {}

    def add(name, r, kind='part'):
        if not M.free(r):
            problems.append('%s overlaps something fixed' % name)
        M.put(r)
        boxes.append((name, r, kind))
    for ref, (x, y) in HOLES.items():
        r = RING.get(ref, 3.5)
        for ref2, (x2, y2) in HOLES.items():
            if ref2 > ref and math.hypot(x - x2, y - y2) < r + RING.get(ref2, 3.5):
                problems.append('%s and %s: %.2f apart, rings need %.2f' % (ref, ref2, math.hypot(x - x2, y - y2), r + RING.get(ref2, 3.5)))
        boxes.append((ref, (x - r, y - r, x + r, y + r), 'hole'))
    for ref, ((mx, my), _) in drawings.MEGA.items():
        b, (x, y) = C[ref][0], mega(mx, my)
        add(ref, (x + b[0], y + b[1], x + b[2], y + b[3]), 'header')
    for yy in (0, 20.32):
        add('U2 socket', (U2_VIN[0] - 1.52, U2_VIN[1] + yy - 1.52, U2_VIN[0] + 34.54, U2_VIN[1] + yy + 1.52), 'header')
    for ref, x in plan['jacks'].items():
        b = C[ref][0]
        add(ref, (x + b[0], H + b[1], x + b[2], H), 'edge')
    for ref, x in TOP_EDGE:
        w, h = size(ref)
        add(ref, (x, 0, x + w, h), 'edge')
    for ref, rs in plan['copper'].items():
        net, need = COPPER[ref]
        area = sum((r[2] - r[0]) * (r[3] - r[1]) for r in rs)
        if area < need:
            problems.append('%s copper: %.0f mm2, needs %.0f' % (ref, area, need))
        for r in rs:
            add('%s %s' % (ref, net), r, 'copper')
    for name, rs in plan.get('paths', {}).items():
        for r in rs:
            add(name, r, 'path')
            wide = r[2] - r[0] if name == 'UV_IN' else min(r[2] - r[0], r[3] - r[1])       # UV_IN is a short link that runs along y
            if wide < G1_WIDTH:
                problems.append('%s: only %.2f wide, gate G1 wants %.1f' % (name, wide, G1_WIDTH))
    for name, r in plan.get('keep_clear', {}).items():
        M.put(r)
        boxes.append((name, r, 'wires'))
    for ref, (x, y, t) in plan.get('set', {}).items():
        b = turned(C[ref][0], t, x, y)
        for n, o, k in boxes:
            if k in ('set', 'header', 'edge') and over(b, o, 0.001) or k == 'wires' and over(b, o, 0.001) and ref not in ('D2', 'C11', 'XF2'):
                problems.append('%s overlaps %s' % (ref, n))
        M.put(b)
        boxes.append((ref, b, 'set'))
        where[ref] = (b, pads(ref, x, y, t))
    if 'set' in plan:
        problems += chain(plan) + joined(plan) + wires(plan) + pad_clash(plan)
    for ref, (x, y) in HOLES.items():                          # last, so that a header joint touching a ring is seen
        r = RING.get(ref, 3.5)
        hit = [n for n, b, k in boxes if k != 'hole' and math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3])) < r - 0.01]
        if hit:
            problems.append('%s: its clear ring touches %s' % (ref, ', '.join(hit)))
        M.disc(x, y, r)
    return M, boxes, where


def over(a, b, tol=0.0):
    return a[0] < b[2] - tol and a[2] > b[0] + tol and a[1] < b[3] - tol and a[3] > b[1] + tol


def recheck(boxes):
    """The same question asked again without the 0.25 mm map: exact rectangles and circles, every pair. Parts placed by hand may stand on copper
    (their pads are checked by pad_clash) and D2, C11 over the wires."""
    bad = []
    for i, (n, a, k) in enumerate(boxes):
        if k != 'edge' and (a[0] < -0.01 or a[1] < -0.01 or a[2] > W + 0.01 or a[3] > H + 0.01) and k != 'hole':
            bad.append(n + ' leaves the board')
        for n2, b, k2 in boxes[i + 1:]:
            if 'set' in (k, k2) and {k, k2} & {'copper', 'path', 'wires'}:
                continue
            if 'hole' in (k, k2):
                if k == k2:
                    continue
                c, o = (a, b) if k == 'hole' else (b, a)
                x, y, r = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2, (c[2] - c[0]) / 2
                hit = math.hypot(max(o[0] - x, 0, x - o[2]), max(o[1] - y, 0, y - o[3])) < r - 0.01
            else:
                hit = over(a, b, 0.06)                         # 0.05 = the courtyard line's own width
            if hit:
                bad.append(n + '/' + n2)
    return bad


def allowed(ref, r):
    """Not under the sound board if tall or to be reached; no leads over the Mega's two ICSP headers."""
    tall = HEIGHT.get(ref, 0) > UNDER_MAX or ref[:2] in ('SW', 'TP', 'LE')
    return not (tall and over(r, U2_BOX) or ref not in SMD and any(over(r, k) for k in ICSP.values()))


def by_rule(ref, plan, M, where, spare):
    """The free spot in the part's zone that keeps all its rules, with the least total distance. None if there is none."""
    mine = [q for q in plan['rules'] if q[0] == ref]
    best = None
    for x0, y0, x1, y1 in plan['zones'][ZONE_OF[ref]]:
        for t in (0, 90, 180, 270):
            b = turned(C[ref][0], t, 0, 0)
            b = (b[0] - spare / 2, b[1] - spare / 2, b[2] + spare / 2, b[3] + spare / 2)
            ps = pads(ref, 0, 0, t)
            for j in range(int((y1 - y0 - (b[3] - b[1])) / G) + 1):
                for i in range(int((x1 - x0 - (b[2] - b[0])) / G) + 1):
                    x, y = x0 + i * G - b[0], y0 + j * G - b[1]
                    tot = 0.0
                    trial = {ref: (None, [(k, n, (c[0] + x, c[1] + y, c[2] + x, c[3] + y), h) for k, n, c, h in ps])}
                    for q in mine:
                        o = q[2].partition('.')[0] if isinstance(q[2], str) else None
                        if o in where:
                            trial[o] = where[o]
                        d = span_of(q, trial, plan)
                        if d is None:
                            continue
                        if d > q[3]:
                            tot = None
                            break
                        tot += d
                    if tot is None or best and tot >= best[0] - 1e-9:
                        continue
                    r = (x + b[0], y + b[1], x + b[2], y + b[3])
                    if M.free(r) and allowed(ref, r):
                        best = (tot, r, turned(C[ref][0], t, x, y), trial[ref][1])
    return best


def pack(plan, spare):
    """First the parts with a nearness rule, each at the spot that keeps its rules; then every other part in its zone, biggest first, first free spot.
    spare = extra gap between courtyards. Returns (boxes, what did not fit, problems, where the pads are)."""
    problems = []
    M, boxes, where = fixed(plan, problems)
    left = []
    if 'rules' in plan:
        for ref in RULED:
            got = by_rule(ref, plan, M, where, spare)
            if got:
                M.put(got[1])
                boxes.append((ref, got[2], ZONE_OF[ref]))
                where[ref] = (got[2], got[3])
            else:
                left.append(ref)
    for zone in ORDER:
        refs = list(GROUPS[zone]) + {'UV': ['Q3', 'Q4', 'Q5'], 'SETUP': ['U11']}.get(zone, [])
        for ref in sorted(refs, key=lambda r: -size(r)[0] * size(r)[1]):
            if ref in where or ref in left:
                continue
            w, h = size(ref)
            if ref in COPPER and ref[0] == 'Q':
                w = 4.0                                        # plan B only: the drain pad lies on its own copper; what sticks out beside it: leads and gate
            if ref == 'U11':
                w = 7.5                                        # as above: the tab is on the 600 mm2, leads and gap stick out
            spot = None
            for x0, y0, x1, y1 in plan['zones'][zone]:
                for (a, b) in ((w, h), (h, w)):
                    a, b = a + spare, b + spare
                    ny, nx = int((y1 - y0 - b) / G) + 1, int((x1 - x0 - a) / G) + 1
                    for j in range(max(0, ny)):
                        y = y0 + j * G
                        m, c, d = M.rect(0, y, a, y + b)
                        col = 0
                        for k in range(c, d):
                            col |= M.rows[k]
                        for i in range(max(0, nx)):
                            x = x0 + i * G
                            s = int(round(x / G))
                            if not (col >> s) & m:
                                r = (x, y, x + a, y + b)
                                if not allowed(ref, r):
                                    continue
                                spot = r
                                break
                        if spot:
                            break
                    if spot:
                        break
                if spot:
                    break
            if spot:
                M.put(spot)
                boxes.append((ref, (spot[0] + spare / 2, spot[1] + spare / 2, spot[2] - spare / 2, spot[3] - spare / 2), zone))
            else:
                left.append(ref)
    return boxes, left, problems, where


def svg(path, boxes, plan):
    col = {'part': '#888', 'wires': '#bbb', 'set': '#111', 'header': '#444', 'edge': '#1f6feb', 'copper': '#d9822b', 'path': '#eab308', 'hole': '#999', 'UV': '#c2410c', 'FRIDGE': '#0e7490', 'SETUP': '#15803d', 'DRIVER': '#7c3aed', 'DRIVER INPUTS': '#7c3aed',
           'SOUND': '#be185d', 'BUTTONS': '#4d7c0f', 'RINGS': '#0369a1', 'MIXED': '#6b7280'}
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-14 -2 %g %g" width="1600" height="1600" font-family="Helvetica" font-size="1.6">' % (W + 16, W + 16), '<rect x="-14" y="-2" width="100%" height="100%" fill="#fff"/>',
         '<rect x="0" y="0" width="%g" height="%g" fill="#f6f6f2" stroke="#000" stroke-width=".3"/>' % (W, H)]
    o.append('<rect x="%g" y="%g" width="101.6" height="53.34" fill="none" stroke="#0a0" stroke-width=".3" stroke-dasharray="1.5 1"/>' % (-X_OFF, Y_OFF - 53.34))
    o.append('<rect x="%g" y="%g" width="%g" height="%g" fill="#fce7f3" stroke="#be185d" stroke-width=".25"/>' % (U2_BOX[0], U2_BOX[1], U2_BOX[2] - U2_BOX[0], U2_BOX[3] - U2_BOX[1]))
    for n, (x0, y0, x1, y1) in ICSP.items():
        o.append('<rect x="%g" y="%g" width="%g" height="%g" fill="none" stroke="#d00" stroke-width=".25" stroke-dasharray=".8 .5"/>' % (x0, y0, x1 - x0, y1 - y0))
    for n, l, (x0, y0, x1, y1) in plan.get('plates', []):
        c = {'PGND_UV': '#2563eb', 'UV_12V': '#dc2626', 'UV_SW': '#d9822b'}[n]
        o.append('<rect x="%g" y="%g" width="%g" height="%g" fill="%s" fill-opacity=".10" stroke="%s" stroke-width=".2" stroke-dasharray="%s"/>' % (x0, y0, x1 - x0, y1 - y0, c, c, '1 .6' if l == 'B' else 'none'))
    for n, (x0, y0, x1, y1), k in sorted(boxes, key=lambda t: t[2] == 'set'):
        if k == 'hole':
            o.append('<circle cx="%g" cy="%g" r="%g" fill="none" stroke="#777" stroke-width=".2"/><text x="%g" y="%g" text-anchor="middle">%s</text>' % ((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (x0 + x1) / 2, (y0 + y1) / 2 + .6, n))
            continue
        o.append('<rect x="%g" y="%g" width="%g" height="%g" fill="%s" fill-opacity="%s" stroke="%s" stroke-width=".15"/>' % (x0, y0, x1 - x0, y1 - y0, col[k], .3, col[k]))
        o.append('<text x="%g" y="%g" text-anchor="middle">%s</text>' % ((x0 + x1) / 2, (y0 + y1) / 2 + .6 if k != 'copper' else y1 - 1, n.split()[0] if k != 'copper' else n))
    o.append('</svg>')
    open(path, 'w').write('\n'.join(o))


# ---------------------------------------------------------------- the report

def total(c, skip=()):
    return sum(v[1] for r, v in c.items() if r not in skip)


def main():
    bad = 0
    print('== 1. Area on the top side (mm2), board %g x %g = %g, Y_OFF %g' % (W, H, W * H, Y_OFF))
    s = {}
    for g, refs in GROUPS.items():
        s[g] = sum(C[r][1] for r in refs)
    s['FETs and U11'] = sum(C[r][1] for r in COPPER)
    s['jacks'] = sum(C[r][1] for r in JACK_A)
    s['top-edge connectors'] = sum(C[r][1] for r, _ in TOP_EDGE)
    s['Mega header joints'] = sum(C[r][1] for r in drawings.MEGA)
    s['sound board sockets'] = C['U2'][1]
    s['hole rings H1-H12'] = sum(C['H%d' % i][1] for i in range(1, 13))
    for k, v in s.items():
        print('   %-24s %7.0f' % (k, v))
    parts = total(C)
    assert abs(parts - sum(s.values())) < 1, (parts, sum(s.values()), set(C) - set(sum(GROUPS.values(), [])))
    copper = sum(v for _, v in COPPER.values())
    on = sum(C[q][1] for q in COPPER)
    print('   %-24s %7.0f' % ('all courtyards', parts))
    print('   %-24s %7.0f  (3 x 645 + 600)' % ('copper areas', copper))
    occ = parts + copper - on
    print('   %-24s %7.0f  (the FETs and U11 stand on their own copper, counted once)' % ('occupied', occ))
    board = W * H
    b5 = courtyards(os.path.join(ROOT, 'kicad', 'pinmap.json'), os.path.join(ROOT, 'kicad', 'MagicMillipod.pretty'))
    b5h = json.load(open(os.path.join(ROOT, 'design', 'placement.json')))
    holes5 = sum(math.pi * h['clear_diameter'] ** 2 / 4 for h in b5h['holes'] if h['ref'] not in b5)
    amp = b5h['amplifier']['shape']
    amp_a = (amp['x1'] - amp['x0']) * (amp['y1'] - amp['y0'])
    p5 = total(b5) + holes5
    shadow = (U2_BOX[2] - U2_BOX[0]) * (U2_BOX[3] - U2_BOX[1])
    whole = parts + shadow - C['U2'][1]
    print('   B.6 with the sound board counted whole: courtyards %.0f = %.1f %%; with the copper areas %.0f = %.1f %%' % (whole, 100 * whole / board, whole + copper - on, 100 * (whole + copper - on) / board))
    drawn = sum((r[2] - r[0]) * (r[3] - r[1]) for q in ('Q3', 'Q4', 'Q5') for r in PLAN['A']['copper'][q]) - 3 * 645
    print('   with the drain areas as plan A draws them (%.0f mm2 more): %.1f %% and, low parts under the sound board, %.1f %%' % (drawn, 100 * (whole + copper - on + drawn) / board, 100 * (occ + drawn) / board))
    print('   B.6: courtyards %.1f %%; with the copper areas %.1f %%; with the whole sound board shadow blocked as well %.1f %%' % (100 * parts / board, 100 * occ / board, 100 * (occ + shadow - C['U2'][1]) / board))
    print('   B.5: courtyards %.1f %% (%d parts); with the amplifier\'s shadow (%.0f mm2) blocked %.1f %%' % (100 * p5 / 15000, len(b5), amp_a, 100 * (p5 + amp_a) / 15000))

    for name in ('A', 'B'):
        fr = s['FRIDGE'] + C['J3'][1] + C['J12'][1]
        ring = math.pi * 3.5 ** 2
        left = occ - s['UV'] - 3 * 645 - fr - C['J2'][1] - C['J7'][1] - 2 * ring
        left += fr if name == 'B' else -s['DRIVER']             # plan A: U7 and its parts stand beside Q5
        left += sum(max(0, min(r[2], 86) - r[0]) * (r[3] - r[1]) for q in ('Q3', 'Q4', 'Q5') for r in PLAN[name]['copper'][q])
        print('   plan %s: left of x 86: %.0f of 8600 = %.0f %%; right of it: %.0f of %.0f = %.0f %%' % (name, left, left / 86, occ - left, (W - 86) * 100, (occ - left) / (W - 86)))
    print('== 2. Long edges')
    for name in ('A', 'B'):
        j = sorted(PLAN[name]['jacks'].items(), key=lambda t: t[1])
        gaps = [(a[0], b[0], b[1] - a[1], b[1] + C[b[0]][0][0] - a[1] - C[a[0]][0][2]) for a, b in zip(j, j[1:])]
        print('   bottom %s: %s' % (name, ', '.join('%s x %g' % t for t in j)))
        print('      ' + '; '.join('%s-%s pitch %.1f, courtyards %.2f apart' % g for g in gaps))
    need = sum(size(r)[0] for r in JACK_A)
    print('   five jack courtyards side by side: %.1f mm of the %.1f between the rings of H3 and H4' % (need, W - 15))
    print('   top: J8, J4, J5, J6, J11 courtyards %.1f mm of %.1f between the rings of H1 and H2; they end at x %.1f' % (sum(size(r)[0] for r, _ in TOP_EDGE), W - 15, TOP_EDGE[-1][1] + size(TOP_EDGE[-1][0])[0]))

    print('== 3. Trial packing')
    names = [a for a in args if a in PLAN] or ['A', 'B']
    for name in names:
        plan, best = PLAN[name], None
        for step in range(0, 13):
            boxes, left, problems, where = pack(plan, step * 0.25)
            if step == 0:
                for p in problems:
                    print('   plan %s: PROBLEM %s' % (name, p))
                first = left
            if left or problems:
                break
            best = (step * 0.25, boxes, where)
        if best is None:
            print('   plan %s: DOES NOT PACK, left over: %s' % (name, ' '.join(first) or '-'))
            bad |= name == RECOMMENDED
            boxes, left, problems, where = pack(plan, 0)
        else:
            print('   plan %s: packs, with up to %.2f mm of spare room between neighbouring courtyards; at %.2f mm left over: %s' % (name, best[0], best[0] + 0.25, ' '.join(left)))
            boxes = best[1]
            clash = recheck(boxes)
            print('      exact check of all %d outlines, pair by pair: %s' % (len(boxes), ', '.join(clash) or 'no overlap'))
            bad |= bool(clash) and name == RECOMMENDED
            if 'rules' in plan:
                cut = inside(plan, best[2])
                print('      parts cut off from their nets by the UV ring: %s' % (' '.join(cut) or 'none'))
                far = [(q, span_of(q, best[2], plan)) for q in plan['rules']]
                over_ = ['%s %s %.1f' % (q[0], q[1], d) for q, d in far if d > q[3]]
                print('      nearness rules: %d, broken: %s' % (len(far), ', '.join(over_) or 'none'))
                hand = [(apart(a, b), n + '/' + n2) for i, (n, a, k) in enumerate(boxes) for n2, b, k2 in boxes[i + 1:] if k == k2 == 'set']
                print('      parts placed by hand: %d, their courtyards at least %.2f apart (%s)' % ((len(plan['set']),) + min(hand)))
                print('      drain areas: ' + ', '.join('%s %.0f mm2' % (q, sum((r[2] - r[0]) * (r[3] - r[1]) for r in plan['copper'][q])) for q in ('Q3', 'Q4', 'Q5')))
                nh = loop(plan)
                print('      switching loop Q5, D4, C18: about %.1f nH (decisions.md takes %.0f)' % (nh, LOOP_MAX))
                bad |= bool(cut or over_ or nh > LOOP_MAX) and name == RECOMMENDED
                if '--where' in args:
                    for q, d in far:
                        print('         %-5s %-11s to %-16s %5.1f of %g' % (q[0], q[1], q[2] if isinstance(q[2], str) else '(%.1f, %.1f)' % q[2], d, q[3]))
        for z in ORDER:
            rs = [b[1] for b in boxes if b[2] == z]
            if rs and '--where' in args:
                print('      %-13s x %.1f to %.1f, y %.1f to %.1f' % (z, min(r[0] for r in rs), max(r[2] for r in rs), min(r[1] for r in rs), max(r[3] for r in rs)))
        if '--svg' in args:
            f = opt('--svg', '')
            svg(f.replace('.svg', '_%s.svg' % name), boxes, plan)
    print('RESULT: plan %s %s' % (RECOMMENDED, 'does not pack' if bad else 'packs' if RECOMMENDED in names else 'not tried'))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
