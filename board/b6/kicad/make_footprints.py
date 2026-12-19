#!/usr/bin/env python3
"""Writes b6/kicad/MagicMillipod.pretty and b6/kicad/pinmap.json for the MagicMillipod carrier board, revision B.6.

    python3 -I b6/kicad/make_footprints.py [output folder]

Standard library only; it does not need pcbnew. Run check_footprints.py (KiCad's Python) afterwards.

Three kinds of footprint are used on this board:
  1. KiCad 10's own, unchanged (named "Library:Name" in pinmap.json).
  2. Copies of KiCad's own with one documented change (bigger drill, solid copper joins). Each text edit is counted,
     so a changed KiCad library stops this script instead of slipping through.
  3. Drawn here, from the datasheet figures in design/parts_mechanical.md (section named on each one).

This file does NOT read drawings.py. check_footprints.py compares the two, so a slip in either one shows.

Units: mm. Footprint frame: seen from the component side, x right, y DOWN.
Adapted from B.5's kicad/make_footprints.py (same conventions: holes at least 0.2 mm over the lead's diagonal, copper ring
at least 0.30 mm, courtyard 0.25 mm outside body and pads, silk 0.15 mm).
"""
import json
import os
import sys

SILK_W, FAB_W, CRT_W, CRT_GAP = 0.15, 0.10, 0.05, 0.25
STOCK_DIR = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'
HERE = os.path.dirname(os.path.abspath(__file__))
WIDTHS = {'SilkS': SILK_W, 'Fab': FAB_W, 'CrtYd': CRT_W}


def f(v):
    s = ('%.4f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


class FP:
    def __init__(self, name, descr, tags, attr='through_hole', model=None):
        self.name, self.descr, self.tags, self.attr, self.model = name, descr, tags, attr, model
        self.items, self.padboxes = [], []
        self.ref_at, self.val_at = (0, -2), (0, 2)

    @staticmethod
    def _w(layer, w):
        return w if w is not None else WIDTHS[layer.split('.')[1]]

    def line(self, x1, y1, x2, y2, layer, w=None):
        self.items.append('\t(fp_line (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (layer "%s"))'
                          % (f(x1), f(y1), f(x2), f(y2), f(self._w(layer, w)), layer))

    def rect(self, x0, y0, x1, y1, layer, w=None):
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            self.line(a[0], a[1], b[0], b[1], layer, w)

    def silk(self, x1, y1, x2, y2, clear=0.2):
        """A straight silk line (horizontal or vertical), broken wherever it would come within `clear` of a pad."""
        vert = x1 == x2
        a, b = (min(y1, y2), max(y1, y2)) if vert else (min(x1, x2), max(x1, x2))
        at, g = (x1 if vert else y1), clear + SILK_W / 2
        cuts = []
        for bx0, by0, bx1, by1 in self.padboxes:
            lo, hi, p0, p1 = (bx0, bx1, by0, by1) if vert else (by0, by1, bx0, bx1)
            if lo - g < at < hi + g:
                cuts.append((p0 - g, p1 + g))
        pos = a
        for c0, c1 in sorted(cuts) + [(b, b)]:
            if c0 - pos > 0.3:
                self.line(*((at, pos, at, c0) if vert else (pos, at, c0, at)), 'F.SilkS')
            pos = max(pos, c1)

    def silk_rect(self, x0, y0, x1, y1):
        self.silk(x0, y0, x1, y0)
        self.silk(x0, y1, x1, y1)
        self.silk(x0, y0, x0, y1)
        self.silk(x1, y0, x1, y1)

    def circle(self, cx, cy, r, layer, w=None):
        self.items.append('\t(fp_circle (center %s %s) (end %s %s) (stroke (width %s) (type solid)) (fill no) (layer "%s"))'
                          % (f(cx), f(cy), f(cx + r), f(cy), f(self._w(layer, w)), layer))

    def poly(self, pts, layer, w=None, fill=False):
        self.items.append('\t(fp_poly (pts %s) (stroke (width %s) (type solid)) (fill %s) (layer "%s"))'
                          % (' '.join('(xy %s %s)' % (f(x), f(y)) for x, y in pts), f(self._w(layer, w)), 'yes' if fill else 'no', layer))

    def text(self, txt, x, y, layer='F.Fab', size=1.0, thick=0.15, rot=0):
        mir = ' (justify mirror)' if layer.startswith('B.') else ''
        self.items.append('\t(fp_text user "%s" (at %s %s %s) (layer "%s") (effects (font (size %s %s) (thickness %s))%s))'
                          % (txt, f(x), f(y), f(rot), layer, f(size), f(size), f(thick), mir))

    def pad(self, num, x, y, w, h=None, drill=None, shape='circle', slot=None):
        h = h if h is not None else w
        d = '(drill oval %s %s)' % (f(slot[0]), f(slot[1])) if slot else '(drill %s)' % f(drill)
        self.items.append('\t(pad "%s" thru_hole %s (at %s %s) (size %s %s) %s (layers "*.Cu" "*.Mask") (remove_unused_layers no))'
                          % (num, shape, f(x), f(y), f(w), f(h), d))
        self.padboxes.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))

    def npth(self, x, y, d):
        self.items.append('\t(pad "" np_thru_hole circle (at %s %s) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask"))' % (f(x), f(y), f(d), f(d), f(d)))
        self.padboxes.append((x - d / 2, y - d / 2, x + d / 2, y + d / 2))

    def write(self, libdir):
        out = ['(footprint "%s"' % self.name, '\t(version 20240108)', '\t(generator "magicmillipod_b6_make_footprints")', '\t(layer "F.Cu")',
               '\t(descr "%s")' % self.descr.replace('"', "'"), '\t(tags "%s")' % self.tags,
               '\t(property "Reference" "REF**" (at %s %s 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))'
               % (f(self.ref_at[0]), f(self.ref_at[1])),
               '\t(property "Value" "%s" (at %s %s 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))'
               % (self.name, f(self.val_at[0]), f(self.val_at[1])),
               '\t(attr %s)' % self.attr]
        out += self.items
        out.append('\t(fp_text user "${REFERENCE}" (at %s %s 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))'
                   % (f(self.val_at[0]), f(self.val_at[1] - 2)))
        if self.model:
            mpath, off, rot = self.model
            out.append('\t(model "%s" (offset (xyz %s %s %s)) (scale (xyz 1 1 1)) (rotate (xyz %s %s %s)))'
                       % ((mpath,) + tuple(f(v) for v in off) + tuple(f(v) for v in rot)))
        out.append(')')
        with open(os.path.join(libdir, self.name + '.kicad_mod'), 'w') as fh:
            fh.write('\n'.join(out) + '\n')


def courtyard_rect(fp, x0, y0, x1, y1, layer='F.CrtYd', gap=CRT_GAP):
    fp.rect(x0 - gap, y0 - gap, x1 + gap, y1 + gap, layer)


# ---------------------------------------------------------------- 3. drawn here

def jack(lib, name, descr, pads, pegs, half_w, depth, plus, minus):
    """Right-angle DC jack. Origin = centre of the plug face, face toward +y (put it ON the board edge), body toward -y.
    pads: (number, x, y, pad w, pad h, slot (x, y) or round drill). The courtyard stops at the plug face (the board edge)."""
    p = FP(name, descr, 'DC barrel jack')
    for num, x, y, w, h, hole in pads:
        if isinstance(hole, tuple):
            p.pad(num, x, y, w, h, slot=hole, shape='rect')
        else:
            p.pad(num, x, y, w, h, drill=hole, shape='circle')
    for x, y, d in pegs:
        p.npth(x, y, d)
    p.rect(-half_w, -depth, half_w, 0, 'F.Fab')
    p.text('plug face = board edge', 0, -1.1, 'F.Fab', 0.5, 0.08)
    s = half_w + 0.12
    p.silk(-s, -depth - 0.12, s, -depth - 0.12)
    p.silk(-s, -depth - 0.12, -s, -0.6)          # the front line is left out: it would print on the board edge
    p.silk(s, -depth - 0.12, s, -0.6)
    p.text('+', plus[0], plus[1], 'F.SilkS', 1.0, 0.18)
    p.text('-', minus[0], minus[1], 'F.SilkS', 1.0, 0.18)
    g = CRT_GAP
    x1 = max([half_w] + [b[2] for b in p.padboxes])
    x0 = min([-half_w] + [b[0] for b in p.padboxes])
    y0 = min([-depth] + [b[1] for b in p.padboxes])
    p.rect(x0 - g, y0 - g, x1 + g, 0, 'F.CrtYd')
    p.ref_at, p.val_at = (0, -8.6), (0, -depth - 2.5)
    p.write(lib)


def jacks(lib):
    # sec. 1. GlobTek JACK-C-PC-10A-RA(R) and JACK-L-PC-10A-RA(R): one hole pattern. Slots 0.1 over the drawn 3.0 x 0.8 and
    # 2.0 x 0.8, round holes 0.1 over the drawn 1.4 and 1.6 (both drawn +0.1/-0). Terminal 1 = centre = pad 1;
    # terminal 2 = sleeve = pad 2; the four metal-case lugs are ALSO pad 2, so they can only take the sleeve's net.
    jack(lib, 'BarrelJack_GlobTek_JACK-C_JACK-L_PC-10A-RA',
         'GlobTek JACK-C-PC-10A-RA(R) (2.0 mm pin) or JACK-L-PC-10A-RA(R) (2.5 mm pin) 5.5 mm DC jack, 10 A, right angle. Pad 1 = centre pin, '
         'pad 2 = sleeve AND the four metal-case lugs. Origin = plug-face centre. Source: b6 parts_mechanical.md section 1',
         [('1', 0, -12.0, 3.0, 3.0, 1.5), ('2', 0, -6.0, 4.4, 2.2, (3.1, 0.9)),
          ('2', -4.75, -5.5, 2.0, 3.2, (0.9, 2.1)), ('2', 4.75, -5.5, 2.0, 3.2, (0.9, 2.1)),
          ('2', -4.75, -10.2, 2.0, 3.2, (0.9, 2.1)), ('2', 4.75, -10.2, 2.0, 3.2, (0.9, 2.1))],
         [(0, -2.75, 1.7)], 5.0, 13.0, (-2.5, -12.0), (0, -4.2))
    # sec. 2. Same Sky PJ-063AH. Same pads and slots as KiCad's BarrelJack_CUI_PJ-063AH_Horizontal, redrawn so that all five jacks
    # share one frame, and with the two shield tabs numbered 2 (sleeve) instead of MP.
    jack(lib, 'BarrelJack_SameSky_PJ-063AH',
         'Same Sky PJ-063AH 5.5 x 2.1 mm DC jack (2.0 mm pin), 8 A 24 V, right angle. Pad 1 = centre pin, pad 2 = sleeve and the two shield tabs. '
         'Origin = plug-face centre. Source: b6 parts_mechanical.md section 2',
         [('1', 0, -12.0, 4.0, 2.0, (3.0, 1.0)), ('2', 0, -6.0, 3.3, 2.0, (2.3, 1.0)),
          ('2', -4.5, -5.0, 2.0, 3.5, (1.0, 2.5)), ('2', 4.5, -5.0, 2.0, 3.5, (1.0, 2.5))],
         [(0, -3.0, 1.6)], 5.0, 13.0, (-3.0, -12.0), (0, -4.3))
    # sec. 3. Same Sky PJ-031DH, 3.5 x 1.35 mm. Pad 3 = switch contact: it rests on the sleeve while no plug is in.
    jack(lib, 'BarrelJack_SameSky_PJ-031DH',
         'Same Sky PJ-031DH 3.5 x 1.35 mm DC jack (1.3 mm pin), 3.5 A 24 V, right angle. Pad 1 = centre pin, pad 2 = sleeve, pad 3 = switch contact '
         '(joined to the sleeve inside while no plug is in: no net, keep other copper clear). Origin = plug-face centre. Source: b6 parts_mechanical.md section 3',
         [('1', 0, -10.9, 2.7, 2.0, (1.5, 1.0)), ('2', 0, -6.0, 2.5, 2.0, (1.5, 1.0)), ('3', 2.8, -8.3, 2.0, 2.5, (1.0, 1.5))],
         [], 2.5, 11.1, (-1.4, -9.2), (-1.4, -7.6))


def keystone(lib):
    """sec. 10. Keystone 3557-2: two clips, two legs each, 13.5 x 3.4. The legs are 1.57 x 0.41: 1.62 across the corners, so
    Keystone's 1.60 hole is a press fit; 1.85 follows the board's own rule (0.2 over the diagonal)."""
    p = FP('FuseHolder_Blade_ATO_Keystone_3557-2',
           'Keystone 3557-2 fuse holder for one ATO/ATOF blade fuse standing up, 30 A. Pad 1 = one clip (two legs), pad 2 = the other. Source: b6 parts_mechanical.md section 10',
           'blade fuse holder ATO Keystone 3557')
    for num, x in (('1', 0), ('2', 13.5)):
        for y in (0, 3.4):
            p.pad(num, x, y, 3.0, drill=1.85)
    x0, y0, x1, y1 = 6.75 - 9.9, 1.7 - 3.4, 6.75 + 9.9, 1.7 + 3.4
    p.rect(x0, y0, x1, y1, 'F.Fab')
    p.silk_rect(x0 - 0.12, y0 - 0.12, x1 + 0.12, y1 + 0.12)
    courtyard_rect(p, x0, y0, x1, y1)
    p.ref_at, p.val_at = (6.75, 1.7), (6.75, y1 + 1.2)
    p.write(lib)


def ptc(lib, name, pad, drill, descr):
    """sec. 11. Bourns MF-R, two leads in line 5.1 apart, body 12.0 x 3.0 standing on edge."""
    p = FP(name, descr, 'PTC resettable fuse Bourns MF-R')
    p.pad('1', 0, 0, pad, drill=drill)
    p.pad('2', 5.1, 0, pad, drill=drill)
    x0, y0, x1, y1 = 2.55 - 6.0, -1.5, 2.55 + 6.0, 1.5
    p.rect(x0, y0, x1, y1, 'F.Fab')
    p.silk_rect(x0 - 0.12, y0 - 0.12, x1 + 0.12, y1 + 0.12)
    courtyard_rect(p, x0, y0, x1, y1)
    p.ref_at, p.val_at = (2.55, y0 - 1.2), (2.55, y1 + 1.2)
    p.write(lib)


def wuerth_381(lib, n):
    """sec. 19, carried over from B.5. Open (plug) face toward +y, pin 1 at the left, pin row 8.0 behind the open face."""
    pitch, end, front, rear = 3.81, 2.5, 8.0, 1.2
    name = 'TerminalBlock_Wuerth_6913223100%02d_1x%02d_P3.81mm_Horizontal' % (n, n)
    p = FP(name, 'Wurth WR-TBL series 322 3.81 mm horizontal pluggable header, %d pins, open (plug) face toward +y. Source: b6 parts_mechanical.md section 19%s'
           % (n, '' if n in (3, 4) else ' (2-way drawing not read: length worked out)'), 'terminal block pluggable header 3.81 Wurth',
           model=('${KICAD10_3DMODEL_DIR}/Connector_Phoenix_MC.3dshapes/PhoenixContact_MC_1,5_%d-G-3.81_1x%02d_P3.81mm_Horizontal.step' % (n, n), (0, 0, 0), (0, 0, 0)))
    for k in range(n):
        p.pad(str(k + 1), pitch * k, 0, 2.4, drill=1.4, shape='rect' if k == 0 else 'circle')
    x0, x1 = -end, pitch * (n - 1) + end
    p.rect(x0, -rear, x1, front, 'F.Fab')
    p.text('plug side', pitch * (n - 1) / 2, front - 1.0, 'F.Fab', 0.8, 0.12)
    p.line(x0 - 0.1, -1.5, x1 + 0.1, -1.5, 'F.SilkS')
    p.line(x0 - 0.1, -1.5, x0 - 0.1, front - 0.5, 'F.SilkS')
    p.line(x1 + 0.1, -1.5, x1 + 0.1, front - 0.5, 'F.SilkS')
    p.line(x0 - 0.1, front - 0.5, x1 + 0.1, front - 0.5, 'F.SilkS')       # 0.5 inside the open face, so it stays on the board
    p.poly([(0, -1.65), (-0.5, -2.35), (0.5, -2.35)], 'F.SilkS', fill=True)
    g = CRT_GAP
    p.rect(x0 - g, -1.5 - g, x1 + g, front + g, 'F.CrtYd')
    p.ref_at, p.val_at = (pitch * (n - 1) / 2, 3.5), (pitch * (n - 1) / 2, 5.5)
    p.write(lib)


def dip_switch(lib):
    """sec. 18, carried over from B.5. Numbered like a DIP-8: pole n joins pad n and pad 9-n."""
    p = FP('SW_DIP_x04_Wuerth_418117270904_W7.62mm_P2.54mm',
           'Wurth WS-DITV 418117270904 4-pole DIP switch, 2.54 mm, rows 7.62 apart; pole n joins pads n and 9-n. Source: b6 parts_mechanical.md section 18',
           'DIP switch 4 Wurth 418117270904')
    for k in range(4):
        p.pad(str(k + 1), 0, 2.54 * k, 1.6, drill=0.85, shape='rect' if k == 0 else 'circle')
        p.pad(str(8 - k), 7.62, 2.54 * k, 1.6, drill=0.85)
    x0, y0, x1, y1 = 3.81 - 4.95, 3.81 - 5.58, 3.81 + 4.95, 3.81 + 5.58
    p.rect(x0, y0, x1, y1, 'F.Fab')
    p.silk_rect(x0 - 0.12, y0 - 0.12, x1 + 0.12, y1 + 0.12)
    for k in range(4):
        p.rect(2.81, 2.54 * k - 0.45, 4.81, 2.54 * k + 0.45, 'F.Fab')
    p.text('1', 1.6, 0, 'F.SilkS', 0.8, 0.15)
    courtyard_rect(p, x0, y0, x1, y1)
    p.ref_at, p.val_at = (3.81, 3.81), (3.81, y1 + 1.2)
    p.write(lib)


def sound_board(lib):
    """sec. 23. Adafruit 2217 in two 1x14 sockets. Pads 1-14 = top row from the USB end, 15-28 = bottom row from the USB end.
    Origin = Vin. The courtyard covers only the two socket strips: low parts may stand under the module (height limits in
    AREA_BUDGET.md). The four M2.5 holes are separate footprints, H5-H8."""
    top = ['Vin', 'Gnd', 'BUS', 'PB', 'TX', 'RX', 'UG', 'V+', 'V-', 'CS', 'Gnd', 'R', 'L', 'Gnd']
    bot = ['Rst', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'Act', 'Gnd']
    p = FP('AudioFX_Amp_2217_2x14_P2.54mm_Socketed',
           'Adafruit 2217 Audio FX Sound Board + 2x2W amp in two 1x14 2.54 mm sockets 20.32 mm apart. Pads 1-14 top row (Vin first), 15-28 bottom row '
           '(Rst first), micro-USB toward -x. Courtyard = the two sockets only. Source: b6 parts_mechanical.md section 23 (Adafruit board file)',
           'Adafruit 2217 AudioFX sound board socket')
    for k in range(14):
        p.pad(str(k + 1), 2.54 * k, 0, 1.8, drill=1.15, shape='rect' if k == 0 else 'circle')
        p.pad(str(k + 15), 2.54 * k, 20.32, 1.8, drill=1.15)
        p.text(top[k], 2.54 * k, 2.6, 'F.SilkS', 0.8, 0.12, 90)
        p.text(bot[k], 2.54 * k, 17.72, 'F.SilkS', 0.8, 0.12, 90)
    x0, y0, x1, y1 = -7.62, -1.27, 43.18, 21.59
    p.rect(x0, y0, x1, y1, 'F.Fab')
    p.rect(x0 - 0.25, 10.16 - 4.0, x0 + 5.0, 10.16 + 4.0, 'F.Fab')
    p.text('USB', x0 + 2.4, 10.16, 'F.Fab', 1.0, 0.15, 90)
    for yy in (0, 20.32):
        sx0, sy0, sx1, sy1 = -1.4, yy - 1.4, 33.02 + 1.4, yy + 1.4
        p.silk_rect(sx0, sy0, sx1, sy1)
        courtyard_rect(p, -1.27, yy - 1.27, 33.02 + 1.27, yy + 1.27)
    for cx, sx in ((x0, 1), (x1, -1)):              # corner ticks show where the module ends
        for cy, sy in ((y0, 1), (y1, -1)):
            p.line(cx, cy, cx + 2 * sx, cy, 'F.SilkS')
            p.line(cx, cy, cx, cy + 2 * sy, 'F.SilkS')
    p.ref_at, p.val_at = (17.78, 8.5), (17.78, 13.5)
    p.write(lib)


def mega_header(lib, cols, rows):
    """sec. 22. Male header on the UNDERSIDE of our board, drawn as seen from ABOVE and placed on the top side WITHOUT flipping.
    cols = 1: one row of `rows` pins along +x (Mega x). cols = 2: 2 x 18, pads 1 and 2 at the top, odd pads at x = 0,
    down the page (Mega y falling). The plastic is drawn on the bottom layers, the solder joints take the top side."""
    n = cols * rows
    name = 'MegaHeader_%dx%02d_P2.54mm_Male_Underside' % (cols, rows)
    p = FP(name, 'Male 2.54 mm header soldered from the top, plastic and pins on the UNDERSIDE, plugging down into an Arduino Mega. Drawn as seen from '
           'above: place on the top side, do NOT flip. Source: b6 parts_mechanical.md section 22', 'pin header Arduino Mega underside')
    for i in range(n):
        x, y = (2.54 * i, 0) if cols == 1 else (2.54 * (i % 2), 2.54 * (i // 2))
        p.pad(str(i + 1), x, y, 1.8, drill=1.15, shape='rect' if i == 0 else 'circle')
    xe, ye = (2.54 * (n - 1), 0) if cols == 1 else (2.54, 2.54 * (rows - 1))
    p.rect(-1.27, -1.27, xe + 1.27, ye + 1.27, 'B.Fab')
    p.rect(-1.4, -1.4, xe + 1.4, ye + 1.4, 'B.SilkS')
    courtyard_rect(p, -1.27, -1.27, xe + 1.27, ye + 1.27, 'B.CrtYd')
    courtyard_rect(p, -0.9, -0.9, xe + 0.9, ye + 0.9, 'F.CrtYd')           # top side: only the solder joints
    p.poly([(-1.2, 0), (-1.8, -0.45), (-1.8, 0.45)], 'F.SilkS', fill=True)   # pin 1
    p.text('pins under the board', xe / 2, ye / 2, 'F.Fab', 0.6, 0.1, 0 if cols == 1 else 90)
    p.ref_at = (xe / 2, -1.9) if cols == 1 else (xe / 2, -2.2)
    p.val_at = (xe / 2, 2.6) if cols == 1 else (xe / 2, ye + 2.6)
    p.write(lib)


def hole(lib, name, drill, clear, descr):
    """sec. 25. Unplated hole. clear = the circle kept free of parts and copper on both sides (screw head or standoff)."""
    p = FP(name, descr + '. Source: b6 parts_mechanical.md section 25', 'mounting hole', attr='exclude_from_pos_files exclude_from_bom')
    p.npth(0, 0, drill)
    p.circle(0, 0, clear / 2, 'F.CrtYd')
    p.circle(0, 0, clear / 2, 'B.CrtYd')
    p.circle(0, 0, clear / 2, 'F.Fab')
    p.ref_at, p.val_at = (0, -clear / 2 - 1), (0, clear / 2 + 1)
    p.write(lib)


# ---------------------------------------------------------------- 2. copies of KiCad's own, each edit counted

def _once(text, old, new, what):
    n = text.count(old)
    if n != 1:
        raise SystemExit('make_footprints: expected one "%s" in the stock file (%s), found %d' % (old, what, n))
    return text.replace(old, new)


def stock_copy(lib, src_lib, src_name, new_name, descr_note, edits):
    t = open(os.path.join(STOCK_DIR, src_lib + '.pretty', src_name + '.kicad_mod')).read()
    t = _once(t, '(footprint "%s"' % src_name, '(footprint "%s"' % new_name, 'name')
    t = _once(t, '(property "Value" "%s"' % src_name, '(property "Value" "%s"' % new_name, 'value')
    i = t.index('(descr "') + len('(descr "')
    j = t.index('")', i)
    t = t[:j] + ' -- MagicMillipod B.6 copy of %s:%s, %s' % (src_lib, src_name, descr_note) + t[j:]
    for old, new, count in edits:
        n = t.count(old)
        if n != count:
            raise SystemExit('make_footprints: %s: expected %d of "%s", found %d' % (src_name, count, old, n))
        t = t.replace(old, new)
    with open(os.path.join(lib, new_name + '.kicad_mod'), 'w') as fh:
        fh.write(t)


def copies(lib):
    # KiCad's own pad 5 says "zone_connect 0": a copper fill would NOT join the drain pad at all. 2 = solid, as gate G2 wants.
    # The source pads are made solid too: they carry up to 13.5 A and have no room for spokes.
    edits = [('(zone_connect 0)', '(zone_connect 2)', 1)]
    for num, y in (('1', '-1.905'), ('2', '-0.635'), ('3', '0.635')):
        head = '(pad "%s" smd roundrect\n\t\t(at -2.74725 %s)\n\t\t(size 1 0.75)\n' % (num, y)
        edits.append((head, head + '\t\t(zone_connect 2)\n', 1))
    stock_copy(lib, 'Package_SO', 'ONSemi_SO-8FL_488AA', 'ONSemi_SO-8FL_488AA_SolidDrainSource',
               'copper fills join pads 1-3 (source) and 5 (drain) solidly; KiCad sets pad 5 to not join at all', edits)
    stock_copy(lib, 'Package_TO_SOT_SMD', 'TO-263-3_TabPin4', 'TO-263-3_TabPin4_SolidTab', 'copper fills join the tab (pad 4) solidly',
               [('(pad "4" smd roundrect\n\t\t(at 1.5 0)\n', '(pad "4" smd roundrect\n\t\t(at 1.5 0)\n\t\t(zone_connect 2)\n', 1)])
    stock_copy(lib, 'Package_DIP', 'DIP-14_W7.62mm_Socket', 'DIP-14_W7.62mm_Socket_Drill1.0mm',
               'drill 0.8 -> 1.0 mm, the Assmann A 14-LC-TT socket recommended hole; courtyard 0.9 longer at each end, because the chip in the '
               'socket can be 19.69 long and the stock courtyard is 18.41',
               [('(drill 0.8)', '(drill 1)', 14), ('(start -1.52 -1.59)\n\t\t(end 9.14 16.82)', '(start -1.62 -2.48)\n\t\t(end 9.24 17.72)', 1)])
    stock_copy(lib, 'Converter_DCDC', 'Converter_DCDC_Murata_OKI-78SR_Vertical', 'Converter_DCDC_Murata_OKI-78SR_Vertical_Drill1.1mm',
               'drill 1.0 -> 1.1 mm (pin 0.81 max), pads 1.8 unchanged (ring 0.35)', [('(drill 1)', '(drill 1.1)', 3)])
    src = 'TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal'
    stock_copy(lib, 'TerminalBlock_Phoenix', src, src + '_Drill1.5mm', 'drill 1.3 -> 1.5 mm (pin 0.9 x 0.9, 1.27 diagonal); pads 2.6 unchanged (ring 0.55)',
               [('(drill 1.3)', '(drill 1.5)', 2)])
    stock_copy(lib, 'Connector_JST', 'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical', 'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical_Drill1.15mm',
               'drill 1.0 -> 1.15 mm (post 0.64 square, 0.905 diagonal), pads 1.7 x 2 -> 1.8 x 2.05',
               [('(drill 1)', '(drill 1.15)', 2), ('(size 1.7 2)', '(size 1.8 2.05)', 2)])
    stock_copy(lib, 'Connector_PinHeader_2.54mm', 'PinHeader_1x10_P2.54mm_Vertical', 'PinHeader_1x10_P2.54mm_Vertical_Drill1.15mm',
               'drill 1.0 -> 1.15 mm (pin 0.64 square, 0.905 diagonal), pads 1.7 -> 1.8', [('(drill 1)', '(drill 1.15)', 10), ('(size 1.7 1.7)', '(size 1.8 1.8)', 10)])


def build(out):
    lib = os.path.join(out, 'MagicMillipod.pretty')
    os.makedirs(lib, exist_ok=True)
    jacks(lib)
    keystone(lib)
    ptc(lib, 'Fuse_PTC_Radial_P5.1mm_L12.0mm_W3.0mm_Drill1.1mm', 2.0, 1.1,
        'Bourns MF-R300 resettable fuse: lead spacing 5.1 +/-0.7, lead 0.81, body 12.0 x 3.0. Source: b6 parts_mechanical.md section 11')
    ptc(lib, 'Fuse_PTC_Radial_P5.1mm_L12.0mm_W3.0mm_Drill0.8mm', 1.8, 0.8,
        'Bourns MF-R185 resettable fuse: lead spacing 5.1 +/-0.7, lead 0.51, body 12.0 x 3.0. Source: b6 parts_mechanical.md section 11')
    for n in (2, 3, 4):
        wuerth_381(lib, n)
    dip_switch(lib)
    sound_board(lib)
    mega_header(lib, 1, 8)
    mega_header(lib, 1, 10)
    mega_header(lib, 2, 18)
    hole(lib, 'MountingHole_3.2mm_M3_Clear7.0mm', 3.2, 7.0, 'M3 hole with a 7.0 mm circle kept clear for the screw head or a 5.5 mm hex standoff (6.35 across corners)')
    hole(lib, 'MountingHole_2.7mm_M2.5_Clear6.0mm', 2.7, 6.0, 'M2.5 hole with a 6.0 mm circle kept clear for the screw head or a 5 mm hex standoff (5.77 across corners)')
    hole(lib, 'Hole_3.2mm_Bare', 3.2, 3.7, 'Bare 3.2 mm hole, NO standoff and no screw (H11: a 5.5 mm hex does not fit between the header bodies)')
    copies(lib)
    return lib


# ---------------------------------------------------------------- pinmap.json

MM = 'MagicMillipod:'
TWO = {'1': '1', '2': '2'}
KA = {'K': '1', 'A': '2'}
JACK = {'centre': '1', 'sleeve': '2', 'switch': None}


def seq(names, first=1):
    return {n: str(first + i) for i, n in enumerate(names)}


# family: (footprint, derived_from, {pin key: pad number, list of pad numbers, or None}, anchor key, lead, hole, map source)
FAMILIES = {
    'jack_globtek': (MM + 'BarrelJack_GlobTek_JACK-C_JACK-L_PC-10A-RA', None, JACK, None, 'not on the drawing', 'slots 3.1 x 0.9 and 2.1 x 0.9, round 1.5: each 0.1 over the drawn hole (+0.1/-0)',
                     'sec. 1: terminal 1 = centre, 2 = sleeve; the four case lugs are pad 2 as well'),
    'jack_pj063ah': (MM + 'BarrelJack_SameSky_PJ-063AH', 'Connector_BarrelJack:BarrelJack_CUI_PJ-063AH_Horizontal', JACK, None, 'tabs 2.5 x 0.40, 1.8 x 0.25, 2.0 wide', 'slots as drawn: 3.0, 2.3 and 2.5 x 1.0',
                     'sec. 2: 1 = centre, 2 = sleeve; the two shield tabs are pad 2 as well; the 2025 sheet shows no switch contact'),
    'jack_pj031dh': (MM + 'BarrelJack_SameSky_PJ-031DH', None, dict(JACK, switch='3'), None, 'tabs 1.0 x 0.40 and 1.0 x 0.20', 'slots as drawn: 1.5 x 1.0',
                     'sec. 3: 1 = centre, 2 = sleeve, 3 = switch (rests on 2 while no plug is in)'),
    'nmos': (MM + 'ONSemi_SO-8FL_488AA_SolidDrainSource', 'Package_SO:ONSemi_SO-8FL_488AA', {'S': ['1', '2', '3'], 'G': '4', 'D': '5'}, None, 'SMD', None, 'sec. 4: pins 1-3 source, 4 gate, 5 and tab drain (Style 1)'),
    'lm74502': ('Package_TO_SOT_SMD:SOT-23-8', None, seq(['EN/UVLO', 'GND', 'NC', 'VCAP', 'VS', 'GATE', 'OV', 'SRC']), None, 'SMD', None, 'sec. 5: sheet p. 3'),
    'ucc27524a': ('Package_SO:SOIC-8_3.9x4.9mm_P1.27mm', None, seq(['ENA', 'INA', 'GND', 'INB', 'OUTB', 'VDD', 'OUTA', 'ENB']), None, 'SMD', None, 'sec. 6: sheet p. 3'),
    'lm2937': (MM + 'TO-263-3_TabPin4_SolidTab', 'Package_TO_SOT_SMD:TO-263-3_TabPin4', {'IN': '1', 'GND_2': '2', 'OUT': '3', 'GND_TAB': '4'}, None, 'SMD', None, 'sec. 7: sheet p. 3; KiCad numbers the tab 4'),
    'ahct125': (MM + 'DIP-14_W7.62mm_Socket_Drill1.0mm', 'Package_DIP:DIP-14_W7.62mm_Socket',
                seq(['OE_1', '1A', '1Y', 'OE_4', '2A', '2Y', 'GND', '3Y', '3A', 'OE_10', '4Y', '4A', 'OE_13', 'VCC']), 'OE_1', 'socket tail 0.61 x 0.43', 1.0, 'sec. 8: sheet p. 3'),
    'oki78sr': (MM + 'Converter_DCDC_Murata_OKI-78SR_Vertical_Drill1.1mm', 'Converter_DCDC:Converter_DCDC_Murata_OKI-78SR_Vertical', {'VIN': '1', 'GND': '2', 'VOUT': '3'}, 'VIN', '0.81', 1.1, 'sec. 9: label side toward +y'),
    'fuse_holder': (MM + 'FuseHolder_Blade_ATO_Keystone_3557-2', None, TWO, '1', '1.57 x 0.41, 1.62 diagonal', 1.85, 'sec. 10: each clip has two legs, both with its number'),
    'ptc300': (MM + 'Fuse_PTC_Radial_P5.1mm_L12.0mm_W3.0mm_Drill1.1mm', None, TWO, '1', '0.81', 1.1, 'sec. 11'),
    'ptc185': (MM + 'Fuse_PTC_Radial_P5.1mm_L12.0mm_W3.0mm_Drill0.8mm', None, TWO, '1', '0.51', 0.8, 'sec. 11'),
    'tvs': ('Diode_SMD:D_SMB', None, TWO, None, 'SMD', None, 'sec. 12: bidirectional, no polarity'),
    'sb560': ('Diode_THT:D_DO-201AD_P15.24mm_Horizontal', None, KA, 'K', '1.32', 1.6, 'sec. 13: pad 1 = cathode (band)'),
    'do41': ('Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal', None, KA, 'K', '0.86', 1.1, 'sec. 13: pad 1 = cathode (band)'),
    'do35': ('Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal', None, KA, 'K', '0.6', 0.8, 'sec. 13: pad 1 = cathode (band)'),
    'led3': ('LED_THT:LED_D3.0mm', None, KA, 'K', '0.5 square, 0.71 diagonal', 0.9, 'sec. 14: pad 1 = cathode (flat side, short lead)'),
    'r_axial': ('Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', None, TWO, '1', '0.60', 0.8, 'sec. 15'),
    'sod123': ('Diode_SMD:D_SOD-123', None, KA, None, 'SMD', None, 'sec. 13: 1N4148W, pad 1 = cathode'),
    'r1206': ('Resistor_SMD:R_1206_3216Metric', None, TWO, None, 'SMD', None, 'sec. 15'),
    'r0805': ('Resistor_SMD:R_0805_2012Metric', None, TWO, None, 'SMD', None, 'sec. 15'),
    'c0805': ('Capacitor_SMD:C_0805_2012Metric', None, TWO, None, 'SMD', None, 'sec. 15'),
    'c1206': ('Capacitor_SMD:C_1206_3216Metric', None, TWO, None, 'SMD', None, 'sec. 15'),
    'c1210': ('Capacitor_SMD:C_1210_3225Metric', None, TWO, None, 'SMD', None, 'sec. 15'),
    'cap5': ('Capacitor_THT:CP_Radial_D5.0mm_P2.00mm', None, TWO, '1', '0.5', 0.8, 'sec. 16: pad 1 = plus'),
    'cap6': ('Capacitor_THT:CP_Radial_D6.3mm_P2.50mm', None, TWO, '1', '0.5', 0.8, 'sec. 16: pad 1 = plus'),
    'cap8': ('Capacitor_THT:CP_Radial_D8.0mm_P3.50mm', None, TWO, '1', '0.6', 0.8, 'sec. 16: pad 1 = plus'),
    'cap10': ('Capacitor_THT:CP_Radial_D10.0mm_P5.00mm', None, TWO, '1', '0.6', 1.0, 'sec. 16: pad 1 = plus'),
    'cap125': ('Capacitor_THT:CP_Radial_D12.5mm_P5.00mm', None, TWO, '1', '0.65', 1.2, 'sec. 16: pad 1 = plus'),
    'tact': ('Button_Switch_THT:SW_TH_Tactile_Omron_B3F-100x', None, TWO, None, '0.7 x 0.3, 0.76 diagonal', 1.0, 'sec. 17: the two pads 6.5 apart share a number'),
    'dip4': (MM + 'SW_DIP_x04_Wuerth_418117270904_W7.62mm_P2.54mm', None,
             {'1A': '1', '2A': '2', '3A': '3', '4A': '4', '1B': '8', '2B': '7', '3B': '6', '4B': '5'}, '1A', '0.6 x 0.2, 0.63 diagonal', 0.85, 'sec. 18: pole n joins pads n and 9-n'),
    'term4': (MM + 'TerminalBlock_Wuerth_691322310004_1x04_P3.81mm_Horizontal', None, seq('1234'), '1', '0.8 square, 1.13 diagonal', 1.4, 'sec. 19: open face toward +y, pin 1 at the left'),
    'term3': (MM + 'TerminalBlock_Wuerth_691322310003_1x03_P3.81mm_Horizontal', None, seq('123'), '1', '0.8 square, 1.13 diagonal', 1.4, 'sec. 19: open face toward +y, pin 1 at the left'),
    'term2': (MM + 'TerminalBlock_Wuerth_691322310002_1x02_P3.81mm_Horizontal', None, TWO, '1', '0.8 square, 1.13 diagonal', 1.4, 'sec. 19: 2-way drawing not read'),
    'mkds2': (MM + 'TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal_Drill1.5mm', 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal', TWO, '1',
              '0.9 square, 1.27 diagonal', 1.5, 'sec. 20: wire entry toward +y'),
    'jstxh2': (MM + 'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical_Drill1.15mm', 'Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical', TWO, '1', '0.64 square, 0.905 diagonal', 1.15, 'sec. 21'),
    'hdr10': (MM + 'PinHeader_1x10_P2.54mm_Vertical_Drill1.15mm', 'Connector_PinHeader_2.54mm:PinHeader_1x10_P2.54mm_Vertical', seq([str(i) for i in range(1, 11)]), '1', '0.64 square, 0.905 diagonal', 1.15, 'sec. 22'),
    'ada2217': (MM + 'AudioFX_Amp_2217_2x14_P2.54mm_Socketed', None,
                dict(seq(['VIN', 'GND_1', 'BUS', 'PB', 'TX', 'RX', 'UG', 'VOL+', 'VOL-', 'CS', 'GND_2', 'R', 'L', 'GND_3']),
                     **seq(['RST', 'T0', 'T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'T8', 'T9', 'T10', 'ACT', 'GND_4'], 15)), 'VIN', '0.64 square (socket tail not read)', 1.15, 'sec. 23'),
    'nettie': ('NetTie:NetTie-2_SMD_Pad2.0mm', None, TWO, None, 'copper only', None, 'sec. 24: bridge 2.0 mm wide'),
    'jumper2': ('Jumper:SolderJumper-2_P1.3mm_Open_Pad1.0x1.5mm', None, TWO, None, 'copper only', None, 'sec. 24'),
    'testpoint': ('TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm', None, {'1': '1'}, '1', 'wire loop, optional', 1.0, 'sec. 24'),
    'mega_header': (None, None, None, None, '0.64 square, 0.905 diagonal', 1.15, 'sec. 22: positions and names checked against the Arduino_Mega template'),
    'hole_m3': (MM + 'MountingHole_3.2mm_M3_Clear7.0mm', None, {}, None, None, 3.2, 'sec. 25'),
    'hole_m25': (MM + 'MountingHole_2.7mm_M2.5_Clear6.0mm', None, {}, None, None, 2.7, 'sec. 25'),
    'hole_bare': (MM + 'Hole_3.2mm_Bare', None, {}, None, None, 3.2, 'sec. 25: no standoff at H11'),
}

BY_REF = {
    'J1': 'jack_pj063ah', 'J2': 'jack_globtek', 'J3': 'jack_globtek', 'J7': 'jack_globtek', 'J12': 'jack_pj031dh', 'F1': 'ptc300', 'F3': 'ptc185', 'F4': 'ptc185', 'XF2': 'fuse_holder',
    'U2': 'ada2217', 'U3': 'oki78sr', 'U5': 'oki78sr', 'U4': 'ahct125', 'U6': 'ahct125', 'U7': 'ucc27524a', 'U8': 'lm74502', 'U9': 'lm74502', 'U10': 'lm74502', 'U11': 'lm2937',
    'D4': 'sb560', 'D8': 'sb560', 'D7': 'do41', 'C18': 'c1210', 'C4': 'cap6', 'C8': 'cap6', 'C5': 'cap5', 'C7': 'cap5', 'C34': 'cap5', 'C6': 'cap8', 'C22': 'cap10', 'C15': 'cap125', 'C16': 'cap125',
    'C17': 'cap125', 'J4': 'term4', 'J5': 'term3', 'J6': 'term3', 'J11': 'term2', 'J10': 'mkds2', 'J8': 'jstxh2', 'J9': 'hdr10', 'SW2': 'dip4', 'JP1': 'jumper2', 'H11': 'hole_bare',
}
for _r in ('C1', 'C11', 'C19', 'C23', 'C24', 'C35'):
    BY_REF[_r] = 'c1206'
# Axial only where the part runs warm or faces an outside cable (coordinator, rev 3.5); every other resistor is 0805.
for _r in ('R11', 'R24', 'R25', 'R26', 'R31', 'R32', 'R33', 'R34', 'R42'):
    BY_REF[_r] = 'r_axial'
BY_REF['R16'] = 'r1206'    # decisions.md 17.5: 10k, 1206
for _r in ('D16', 'D17', 'D18'):
    BY_REF[_r] = 'sod123'    # decisions.md 17.5: 1N4148W, SOD-123
for _r in ('H5', 'H6', 'H7', 'H8'):
    BY_REF[_r] = 'hole_m25'
BY_KIND = {'resistor': 'r0805', 'capacitor': 'c0805', 'tvs_bidirectional': 'tvs', 'nmos': 'nmos', 'diode': 'do35', 'led': 'led3', 'net_tie': 'nettie',
           'testpoint': 'testpoint', 'tactile_switch': 'tact', 'mega_header': 'mega_header', 'hole': 'hole_m3'}

# Mega headers: pin keys in physical order (PINKEYS.md). Pad 1 = first name; along Mega x for the single rows, down the page for J19.
MEGA = {
    'J13': (1, 10, ['SCL', 'SDA', 'AREF', 'GND', 'D13', 'D12', 'D11', 'D10', 'D9', 'D8']),
    'J14': (1, 8, ['D7', 'D6', 'D5', 'D4', 'D3', 'D2', 'D1', 'D0']),
    'J15': (1, 8, ['D14', 'D15', 'D16', 'D17', 'D18', 'D19', 'D20', 'D21']),
    'J16': (1, 8, ['NC', 'IOREF', 'RESET', '3V3', '5V', 'GND_6', 'GND_7', 'VIN']),
    'J17': (1, 8, ['A0', 'A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'A7']),
    'J18': (1, 8, ['A8', 'A9', 'A10', 'A11', 'A12', 'A13', 'A14', 'A15']),
    'J19': (2, 18, ['5V_1', '5V_2'] + ['D%d' % n for n in range(22, 54)] + ['GND_35', 'GND_36']),
}

ABOUT = [
    'Netlist pin key -> KiCad pad number for every part of b6/design/netlist.json, and the footprint each part uses. Written by make_footprints.py, checked by check_footprints.py.',
    'pads: a string is one pad number (several physical pads may carry it: jack lugs, fuse-clip legs, switch legs). A list is several pad numbers that all take the net of that key '
    '(a MOSFET source is pads 1, 2 and 3). null means the part has no such contact, so there is no pad.',
    'As in B.5: the pad of pins[anchor_pin] lands on that pin\'s coordinate in placement.json; anchor_pin null = the footprint origin lands on the placement origin; '
    'the footprint is turned by the placement rotation + rotation_offset.',
    'All five jacks have their origin at the centre of the plug face, the face toward +y: rotation 0 with y = 100 puts the plug face on the bottom board edge.',
    'J13-J19 are drawn as seen from above although the part sits on the underside: place them on the top side at rotation 0 and do NOT flip them.',
    'F2 has no footprint: it stands in XF2, which carries both of its nets.',
    'clear_diameter (holes): circle kept free of parts and of copper on both sides.',
]


def pinmap(netlist):
    parts = {}
    for ref, part in netlist['parts'].items():
        entry = {'family': None, 'kind': part['kind'], 'value': part['value'], 'fitted': part['fitted']}
        if ref == 'F2':
            entry.update(family='fuse_in_holder', footprint=None, pads={}, sits_in='XF2', map_source='sec. 10')
            parts[ref] = entry
            continue
        fam = BY_REF.get(ref) or BY_KIND[part['kind']]
        fp, derived, pads, anchor, lead, drill, src = FAMILIES[fam]
        if fam == 'mega_header':
            cols, rows, names = MEGA[ref]
            fp, pads, anchor = MM + 'MegaHeader_%dx%02d_P2.54mm_Male_Underside' % (cols, rows), seq(names), names[0]
            entry['side'] = 'underside part, footprint placed on the top side, not flipped'
        if set(pads) != set(part['pins']):
            raise SystemExit('make_footprints: %s: pin map keys differ from netlist.json: %s' % (ref, sorted(set(pads) ^ set(part['pins']))))
        entry.update(family=fam, footprint=fp, custom=fp.startswith(MM), pads={k: pads[k] for k in part['pins']}, anchor_pin=anchor, rotation_offset=0,
                     lead=lead, drill=drill, map_source='b6/design/parts_mechanical.md ' + src, dnp=not part['fitted'])
        if derived:
            entry['derived_from'] = derived
        if part['kind'] == 'hole':
            entry['clear_diameter'] = {'hole_m3': 7.0, 'hole_m25': 6.0, 'hole_bare': 3.7}[fam]
            entry['plated'] = False
        parts[ref] = entry
    return {'about': ABOUT, 'libraries': {'MagicMillipod': 'b6/kicad/MagicMillipod.pretty, written by b6/kicad/make_footprints.py',
                                          'all others': 'KiCad 10 library under %s, used unchanged' % STOCK_DIR},
            'drill_rule': 'hole at least 0.2 mm over the largest size of the lead (its diagonal if square or flat), copper ring at least 0.30 mm; slots as drawn by the maker or up to 0.1 larger',
            'parts': parts}


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else HERE
    lib = build(out)
    with open(os.path.join(HERE, '..', 'design', 'netlist.json')) as fh:
        pm = pinmap(json.load(fh))
    with open(os.path.join(out, 'pinmap.json'), 'w') as fh:
        json.dump(pm, fh, indent=1, ensure_ascii=False)
        fh.write('\n')
    print('%d footprints in %s, %d parts in pinmap.json' % (len([n for n in os.listdir(lib) if n.endswith('.kicad_mod')]), lib, len(pm['parts'])))
