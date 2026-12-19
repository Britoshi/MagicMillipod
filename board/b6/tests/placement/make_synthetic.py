#!/usr/bin/env python3
"""Made-up, legal placements of all 170 parts for testing check_placement.py (it is NOT a design).

    $KP -I make_synthetic.py OUTDIR            # writes OUTDIR/synth_large.json and OUTDIR/synth_small.json
    then:  $KP -I check_placement.py OUTDIR/synth_large.json --notes OUTDIR/synth_notes.md

Two boards: large 340 x 200 mm with Y_OFF 120, small 320 x 170 with Y_OFF 95. One writer (`build`) puts every part, its pins, the
outlines and the copper areas, so the mutants (mutants.py) can start from the same writer and change one thing.
Positions come from the rules and the footprints (pads read through check_placement.build_part), not from any design file.
Copper strips are drawn 5 mm or more wide, with room round the pads of other nets.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE in sys.path:
    sys.path.remove(HERE)
sys.path.insert(0, HERE)
import check_placement as C   # noqa: E402

N, PM = C.design()
PINS, _HOLES, _ICSP = C.mega_template()
PINS_TPL = (PINS, _HOLES, _ICSP)
BOARDS = {"large": (340.0, 200.0, 120.0), "small": (320.0, 170.0, 95.0)}


class Lay:
    def __init__(self, W, H, Y):
        self.W, self.H, self.Y = W, H, Y
        self.p = {}              # ref -> [x, y, rot]
        self.areas = []
        self.reserved = []
        self.side = {}                # ref -> "bottom" (only the mutants use it)
        self.nobox = set()
        self._cache = {}

    # -- geometry of one part at x = y = 0
    def model(self, ref, rot, side="top"):
        k = (ref, rot, side)
        if k not in self._cache:
            self._cache[k] = C.build_part(ref, {"ref": ref, "x": 0, "y": 0, "rotation": rot, "side": side}, PM["parts"][ref], N["parts"][ref])
        return self._cache[k]

    def pad(self, ref, key, rot):
        v = self.model(ref, rot).pads_of(key)
        return (sum(p["pos"][0] for p in v) / len(v), sum(p["pos"][1] for p in v) / len(v))

    def cy(self, ref, rot):
        q = self.model(ref, rot)
        b = [s.bb for s in q.cy["F"]] if q.cy.get("F") else [p["sh"].bb for p in q.pads]
        return (min(t[0] for t in b), min(t[1] for t in b), max(t[2] for t in b), max(t[3] for t in b))

    # -- putting parts
    def at(self, ref, x, y, rot=0):
        self.p[ref] = [round(x, 3), round(y, 3), rot]

    def pad_to(self, ref, key, x, y, rot=0):
        a = self.pad(ref, key, rot)
        self.at(ref, x - a[0], y - a[1], rot)

    def near(self, ref, key, other, okey, dx, dy, rot=0):
        o = self.pad_abs(other, okey)
        self.pad_to(ref, key, o[0] + dx, o[1] + dy, rot)

    def pad_abs(self, ref, key):
        x, y, rot = self.p[ref]
        a = self.pad(ref, key, rot)
        return (x + a[0], y + a[1])

    def box(self, ref):
        x, y, rot = self.p[ref]
        b = self.cy(ref, rot)
        return (x + b[0], y + b[1], x + b[2], y + b[3])

    def flow(self, refs, x0, y0, x1, y1, rot=0, gap=1.4, rots=None):
        """Shelf-pack courtyards left to right, top to bottom inside a rectangle."""
        x, y, row = x0, y0, 0.0
        for r in refs:
            ro = (rots or {}).get(r, rot)
            b = self.cy(r, ro)
            w, h = b[2] - b[0], b[3] - b[1]
            if x + w > x1 + 1e-9:
                x, y, row = x0, y + row + gap, 0.0
            if y + h > y1 + 1e-9:
                raise RuntimeError("no room for %s in %s" % (r, (x0, y0, x1, y1)))
            self.at(r, x - b[0], y - b[1], ro)
            x += w + gap
            row = max(row, h)


    # -- free-space search
    def free(self, b, margin=1.0, skip=()):
        for r in self.p:
            if r in skip or r in self.nobox:
                continue
            o = self.box(r)
            if b[0] < o[2] + margin and b[2] > o[0] - margin and b[1] < o[3] + margin and b[3] > o[1] - margin:
                return False
        for o in self.reserved:
            if b[0] < o[2] + 0.3 and b[2] > o[0] - 0.3 and b[1] < o[3] + 0.3 and b[3] > o[1] - 0.3:
                return False
        return True

    def reserve(self, x0, y0, x1, y1):
        self.reserved.append((x0, y0, x1, y1))

    def fill(self, refs, region, rot=0, step=1.0, margin=1.2, rots=None):
        """First-fit, biggest first, scanning a rectangle (x0, y0, x1, y1)."""
        def size(r):
            b = self.cy(r, (rots or {}).get(r, rot))
            return -(b[2] - b[0]) * (b[3] - b[1])
        for r in sorted(refs, key=size):
            ro = (rots or {}).get(r, rot)
            b = self.cy(r, ro)
            w, h = b[2] - b[0], b[3] - b[1]
            y = region[1]
            done = False
            while y + h <= region[3] + 1e-9 and not done:
                x = region[0]
                while x + w <= region[2] + 1e-9:
                    bb = (x, y, x + w, y + h)
                    if self.free(bb, margin):
                        self.at(r, x - b[0], y - b[1], ro)
                        done = True
                        break
                    x += step
                y += step
            if not done:
                raise RuntimeError("no room for %s in %s" % (r, region))

    def nearfree(self, ref, key, other, okey, rmin=2.0, rmax=7.0, rots=(0, 90, 180, 270), margin=0.9, within=None):
        """Put ref with its pad `key` as near as it goes to pad okey of a placed part, on free ground."""
        o = self.pad_abs(other, okey)
        import math
        r = rmin
        while r <= rmax:
            for ang in range(0, 360, 20):
                px, py = o[0] + r * math.cos(math.radians(ang)), o[1] + r * math.sin(math.radians(ang))
                for ro in rots:
                    a = self.pad(ref, key, ro)
                    x, y = px - a[0], py - a[1]
                    b = self.cy(ref, ro)
                    bb = (x + b[0], y + b[1], x + b[2], y + b[3])
                    if bb[0] < 1.5 or bb[1] < 1.5 or bb[2] > self.W - 1.5 or bb[3] > self.H - 1.5:
                        continue
                    if within and not (within[0] <= bb[0] and bb[2] <= within[2] and within[1] <= bb[1] and bb[3] <= within[3]):
                        continue
                    if self.free(bb, margin):
                        self.at(ref, x, y, ro)
                        return
            r += 0.5
        raise RuntimeError("no free place for %s near %s.%s" % (ref, other, okey))
    def area(self, owner, net, poly, layers=("F.Cu", "B.Cu")):
        self.areas.append({"owner": owner, "net": net, "layers": list(layers), "polygon": [[round(a, 3), round(b, 3)] for a, b in poly]})


def R(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def build(W, H, Y, name="synthetic"):
    L = Lay(W, H, Y)
    d = lambda v: H - v                      # y at a distance v above the bottom edge

    # ---- 1. Mega headers and holes: FACTS 5, one Y_OFF
    for r, v in PM["parts"].items():
        if r in C.HEADERS:
            m = PINS[(r, v["anchor_pin"])]
            L.at(r, m[0] - C.LEFT, Y - m[1], 0)
    for r, m in C.MEGA_HOLES.items():
        L.at(r, m[0] - C.LEFT, Y - m[1], 0)
    L.nobox |= set(C.HEADERS) | set(C.MEGA_HOLES)
    L.reserve(-20, Y - 55, 92, Y + 3)                       # the Mega: nothing else goes over it except the sound board
    # corners
    for r, (x, y) in zip(("H1", "H2", "H3", "H4"), ((6, 6), (W - 6, 6), (6, H - 6), (W - 6, H - 6))):
        L.at(r, x, y, 0)
        L.reserve(x - 7.5, y - 7.5, x + 7.5, y + 7.5)
    L.nobox |= {"H1", "H2", "H3", "H4"}

    # ---- 2. jacks on the bottom edge, plug face on the edge: J1 J2 J7 J3 J12
    xJ1, xJ2, xQ5, xJ7 = 40.0, 110.0, 140.0, 170.0
    xJ12 = W - 32.0
    xJ3 = xJ12 - 50.0
    for r, x in (("J1", xJ1), ("J2", xJ2), ("J7", xJ7), ("J3", xJ3), ("J12", xJ12)):
        L.at(r, x, H, 0)

    # ---- 3. sound board over the Mega's left half (USB 2 mm from the left edge), its four holes, J10, J11
    ax, ay = 12.0, Y - 45.7
    L.at("U2", ax, ay, 0)
    cx, cy = ax + 17.78, ay + 10.16
    for r, (sx, sy) in zip(("H5", "H6", "H7", "H8"), ((cx - 23.241, cy - 9.271), (cx + 23.241, cy - 9.271), (cx - 23.241, cy + 9.271), (cx + 23.241, cy + 9.271))):
        L.at(r, sx, sy, 0)
    L.nobox |= {"U2", "H5", "H6", "H7", "H8"}
    L.at("J11", 50.0, Y - 72.0, 0)                           # open face downwards (+y): plug lane 9 mm beyond it
    L.at("J10", 75.0, Y - 66.0, 0)
    L.reserve(44, Y - 72 + 8.0, 58, Y - 72 + 17.5)
    L.at("C8", 0, 0, 0)
    L.pad_to("C8", "1", 12.0, Y - 58.0, 0)
    L.at("C9", 0, 0, 0)
    L.near("C9", "1", "U2", "VIN", 1.2, 3.4, 0)
    L.clip = []

    # ---- 4. UV power path (nets drawn as copper on both layers)
    L.at("Q5", 140.0, d(10.3), 0)
    L.at("Q3", 140.0, d(48.0), 180)
    L.at("Q4", 152.5, d(45.4), 0)
    L.at("XF2", 110.0, d(37.0), 0)
    L.pad_to("D4", "A", 163.0, d(30.0), 90)
    if L.pad_abs("D4", "K")[1] > L.pad_abs("D4", "A")[1]:
        L.pad_to("D4", "A", 163.0, d(30.0), 270)
    # copper: UV_IN strip, UV_IN_F area, SRC_UV strip, UV_12V area, UV_12V strip, UV_SW area, PGND_UV strip
    L.area("J2 strip", "UV_IN", R(107.5, d(38.5), 112.5, d(10.0)))
    L.area("Q3 drain", "UV_IN_F", R(116.0, d(62.0), 141.5, d(34.0)))
    L.area("Q3-Q4 source", "SRC_UV", R(142.0, d(49.25), 150.5, d(44.15)))
    L.area("Q4 drain", "UV_12V", R(151.5, d(62.0), 178.0, d(36.5)))
    L.area("J7 centre strip", "UV_12V", R(167.5, d(37.0), 172.5, d(10.5)))
    L.area("Q5 drain", "UV_SW", R(139.0, d(33.0), 165.5, d(8.0)))
    L.area("J7 sleeve link", "UV_SW", R(158.0, d(8.5), 169.0, d(3.0)))
    L.area("Q5 source", "PGND_UV", R(113.75, d(15.8), 137.75, d(9.05)))
    L.area("J2 sleeve link", "PGND_UV", R(113.75, d(15.8), 120.0, d(3.0)))
    L.area("J2 sleeve link 2", "PGND_UV", R(107.0, d(8.0), 120.0, d(3.0)))
    for r in ("J2", "J7", "Q5", "Q3", "Q4", "XF2", "D4", "J1", "J3", "J12"):
        pass
    L.reserve(107.0, d(39.0), 113.0, d(9.5))
    L.reserve(116.0, d(62.5), 141.6, d(33.6))
    L.reserve(141.9, d(49.6), 150.6, d(43.8))
    L.reserve(151.4, d(62.5), 178.2, d(36.2))
    L.reserve(167.0, d(37.0), 173.0, d(10.0))
    L.reserve(138.8, d(33.2), 165.7, d(7.7))
    L.reserve(157.8, d(8.7), 169.2, d(2.8))
    L.reserve(113.5, d(16.0), 138.0, d(8.9))
    L.reserve(106.8, d(16.0), 120.2, d(2.8))
    # U7 cluster between the strips, C18 in the loop
    L.at("U7", 127.5, d(25.0), 0)
    L.at("C18", 0, 0, 90)
    L.pad_to("C18", "2", 135.0, d(17.6), 90)
    if L.pad_abs("C18", "1")[1] > L.pad_abs("C18", "2")[1]:
        L.pad_to("C18", "2", 135.0, d(17.6), 270)
    return L, d, xJ2, xJ12, xJ3


def finish(L, d, xJ2, xJ12, xJ3):
    W, H, Y = L.W, L.H, L.Y
    # U7 cluster
    for r in ("C24", "C25"):
        L.nearfree(r, "1", "U7", "VDD", rmin=2.5, rmax=7.0)
    for r in ("NT1", "NT2"):
        L.nearfree(r, "1", "U7", "GND", rmin=3.0, rmax=9.0)
    L.nearfree("R9", "2", "Q5", "G", rmin=2.0, rmax=9.0)
    L.nearfree("R10", "1", "Q5", "G", rmin=2.0, rmax=9.0)
    L.fill(["R17", "R18", "R19", "R20"], (113.5, d(31.0), 138.0, d(16.5)))
    # J1 guard
    L.at("U8", 14.0, Y + 12.0, 0)
    L.nearfree("C2", "1", "U8", "VCAP", rmin=2.5, rmax=6.0)
    L.fill(["F1", "D1", "C1", "R1", "R2", "C3", "Q1", "Q2", "D16", "R37", "C32", "R38"], (5.0, Y + 5.0, 52.0, H - 16.0))
    # setup supply with U11 and its 600 mm2 top copper
    L.at("U11", 76.0, Y + 19.0, 0)
    L.area("U11 tab", "GND", R(76.0 - 3.2, Y + 19.0 - 13.0, 76.0 - 3.2 + 28.0, Y + 19.0 + 13.0))
    L.reserve(72.0, Y + 5.5, 105.0, Y + 33.0)
    L.nearfree("C35", "1", "U11", "IN", rmin=3.0, rmax=8.0)
    L.nearfree("C34", "1", "U11", "OUT", rmin=3.5, rmax=9.0)
    L.fill(["U3", "U5"], (54.0, Y + 34.0, 104.0, H - 16.0))
    L.nearfree("C5", "1", "U3", "VIN", rmin=3.0, rmax=8.0)
    L.nearfree("C7", "1", "U5", "VIN", rmin=3.0, rmax=8.0)
    L.nearfree("C6", "1", "U3", "VOUT", rmin=3.0, rmax=9.0)
    L.fill(["R42", "D7", "TP1", "TP2", "TP3", "TP4", "TP5", "LED1", "R5"], (54.0, Y + 34.0, 104.0, H - 16.0))
    # UV east: bulk capacitors and the UV guard
    L.fill(["C15", "C16", "C17"], (180.5, d(62.0), 195.5, d(14.0)))
    L.at("U9", 205.0, d(58.0), 0)
    L.nearfree("C12", "1", "U9", "VCAP", rmin=2.5, rmax=6.0)
    L.fill(["D2", "C11", "R6", "R7", "C13", "D17", "R8", "C14", "R39"], (197.0, d(82.0), 216.0, d(36.0)))
    L.fill(["LED2", "R11", "TP6", "TP8", "TP11"], (180.5, d(12.0), 214.0, d(1.8)))
    # fridge
    x0 = xJ3 - 12.0
    L.at("U10", xJ3 + 6.0, d(40.0), 0)
    L.nearfree("C20", "1", "U10", "VCAP", rmin=2.5, rmax=6.0)
    L.fill(["F3", "D3", "C19", "R12", "R13", "C21", "Q6", "Q7", "D18", "R40", "C33", "R41", "C22", "C23", "F4"], (x0, d(80.0), W - 14.0, d(16.0)))
    L.fill(["Q8"], (xJ12 - 14.0, d(60.0), W - 14.0, d(20.0)))
    L.nearfree("R14", "2", "Q8", "G", rmin=2.0, rmax=8.0)
    L.nearfree("R15", "1", "Q8", "G", rmin=2.0, rmax=8.0)
    L.fill(["D8", "LED3", "R16", "TP7", "TP9"], (x0, d(80.0), W - 14.0, d(16.0)))
    # top edge terminals and J8
    xs = 104.0
    for r in ("J4", "J5", "J6"):
        b = L.cy(r, 180)
        L.at(r, xs - b[0], 8.3, 180)
        xs += (b[2] - b[0]) + 3.0
    L.at("J8", xs + 3.0, 3.0, 0)
    # sound extras, buttons, the rest
    L.fill(["U6"], (100.0, 14.0, 200.0, d(82.0)), rot=90)
    L.nearfree("C27", "1", "U6", "VCC", rmin=2.5, rmax=6.0)
    L.fill(["U4"], (100.0, 14.0, W - 12.0, d(82.0)), rot=90)
    L.nearfree("C26", "1", "U4", "VCC", rmin=2.5, rmax=6.0)
    rest = [r for r in PM["parts"] if r not in L.p and r not in ("F2", "J9")]
    L.fill(rest, (100.0, 14.0, W - 12.0, d(82.0)))
    return L


def pins_of(L, r):
    """The pins a placement would list for itself: one point per pin name, in board coordinates."""
    x, y, rot = L.p[r]
    q = L.model(r, rot, L.side.get(r, "top"))
    out, seen = {}, set()
    for p in q.pads:
        k = p["key"]
        if k is None or k in seen:
            continue
        seen.add(k)
        out[k] = {"name": k, "x": round(x + p["pos"][0], 3), "y": round(y + p["pos"][1], 3)}
    return list(out.values())          # B.5 writes pins as a list of {name, x, y, ...}


def icsp_keepouts(Y):
    _, _, r1 = PINS_TPL
    out = []
    for name, r in (("ICSP by the ATmega2560", r1), ("ICSP1 by the 16U2", C.ICSP1_RECT)):
        out.append({"name": name + " (to check)", "kind": "ICSP", "to_check": True,
                    "rect": [round(r[0] - C.LEFT - 1.6, 2), round(Y - r[3] - 1.6, 2), round(r[2] - C.LEFT + 1.6, 2), round(Y - r[1] + 1.6, 2)]})
    return out


def write(L, path, extra=None):
    W, H, Y = L.W, L.H, L.Y
    parts, holes = [], []
    for r, v in L.p.items():
        q = L.model(r, v[2], L.side.get(r, "top"))
        if q.clear:                      # B.5 keeps the holes in their own list, with a diameter
            holes.append({"ref": r, "x": v[0], "y": v[1], "diameter": q.pads[0]["drill"][1], "clear_diameter": float(PM["parts"][r]["clear_diameter"]), "plated": False})
            continue
        parts.append({"ref": r, "x": v[0], "y": v[1], "rotation": v[2], "side": L.side.get(r, "top"), "pins": pins_of(L, r)})
    P = {"board": {"width": W, "height": H}, "Y_OFF": Y, "parts": parts, "holes": holes,
         "not_placed": [{"ref": "F2", "reason": "stands in for XF2 (the fuse sits in the holder)"}, {"ref": "J9", "reason": "not populated"}],
         "keepouts": icsp_keepouts(Y), "copper_areas": L.areas, "clip_leads": list(getattr(L, "clip", []))}
    if extra:
        P.update(extra)
    with open(path, "w") as f:
        json.dump(P, f, indent=0)
    return P


def finalise(name):
    W, H, Y = BOARDS[name]
    L, d, xJ2, xJ12, xJ3 = build(W, H, Y, name)
    return finish(L, d, xJ2, xJ12, xJ3)


def notes_for(P):
    """What a placement's PLACEMENT_NOTES.md would say about the one bypass capacitor that stands over 5 mm from its pin."""
    M = C.Model(P, N, PM)
    a = C.pad_gap(M, ("C8", "1"), ("U2", "VIN"))
    return ("# Notes for the synthetic boards\n\nBypass capacitors over 5 mm: C8 is %.1f mm (centres %.1f mm) from U2's Vin pin. "
            "The module's pad row and the Mega's J13 row leave no room nearer for a 12.5 mm high part.\n" % (a[0], a[1]))


if __name__ == "__main__":
    out = sys.argv[1]
    for name in BOARDS:
        L = finalise(name)
        P = write(L, os.path.join(out, "synth_%s.json" % name))
        print(name, len(L.p), "parts")
    with open(os.path.join(out, "synth_notes.md"), "w") as f:      # never PLACEMENT_NOTES.md: that name belongs to the placer
        f.write(notes_for(P))
