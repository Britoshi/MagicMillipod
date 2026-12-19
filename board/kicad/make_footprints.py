#!/usr/bin/env python3
"""Writes kicad/MagicMillipod.pretty: the footprints the stock KiCad 10 library does not have.

Run with KiCad's bundled Python (make_board.py calls build() itself, so normally you do not run this alone).

Two kinds of footprint are made here:
  1. Drawn from scratch from the datasheet figures in design/parts_mechanical.md (section named on each one).
     These never read placement.json: make_board.py then checks them against placement.json, so a mistake
     in either file shows up as a pad more than 0.05 mm from its pin.
  2. Copies of stock KiCad footprints with one documented change (a bigger drill, or swapped pad numbers).

Units: mm. KiCad footprint frame: x right, y DOWN, origin = the anchor pad unless noted.
"""
import os

SILK_W = 0.15   # silkscreen line width (JLCPCB asks 0.15 or more)
FAB_W = 0.10
CRT_W = 0.05
CRT_GAP = 0.25  # courtyard drawn 0.25 mm outside the body (and outside every pad)
STOCK_DIR = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'


def f(v):
    s = ('%.4f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


class FP:
    def __init__(self, name, descr, tags, attr='through_hole', model=None):
        self.name, self.descr, self.tags, self.attr, self.model = name, descr, tags, attr, model
        self.items = []
        self.ref_at = (0, -2)
        self.val_at = (0, 2)

    def line(self, x1, y1, x2, y2, layer, w=None):
        w = w if w is not None else {'F.SilkS': SILK_W, 'F.Fab': FAB_W, 'F.CrtYd': CRT_W}[layer]
        self.items.append('\t(fp_line (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (layer "%s"))'
                          % (f(x1), f(y1), f(x2), f(y2), f(w), layer))

    def rect(self, x0, y0, x1, y1, layer, w=None):
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            self.line(a[0], a[1], b[0], b[1], layer, w)

    def circle(self, cx, cy, r, layer, w=None):
        w = w if w is not None else {'F.SilkS': SILK_W, 'F.Fab': FAB_W, 'F.CrtYd': CRT_W}[layer]
        self.items.append('\t(fp_circle (center %s %s) (end %s %s) (stroke (width %s) (type solid)) (fill no) (layer "%s"))'
                          % (f(cx), f(cy), f(cx + r), f(cy), f(w), layer))

    def poly(self, pts, layer, w=None, fill=False):
        w = w if w is not None else {'F.SilkS': SILK_W, 'F.Fab': FAB_W, 'F.CrtYd': CRT_W}[layer]
        self.items.append('\t(fp_poly (pts %s) (stroke (width %s) (type solid)) (fill %s) (layer "%s"))'
                          % (' '.join('(xy %s %s)' % (f(x), f(y)) for x, y in pts), f(w), 'yes' if fill else 'no', layer))

    def text(self, txt, x, y, layer='F.Fab', size=1.0, thick=0.15, rot=0):
        self.items.append('\t(fp_text user "%s" (at %s %s %s) (layer "%s") (effects (font (size %s %s) (thickness %s))))'
                          % (txt, f(x), f(y), f(rot), layer, f(size), f(size), f(thick)))

    def pad(self, num, x, y, w, h=None, drill=None, shape='circle', slot=None, smd=False, rot=0):
        h = h if h is not None else w
        if smd:
            self.items.append('\t(pad "%s" smd %s (at %s %s %s) (size %s %s) (layers "F.Cu" "F.Mask"))'
                              % (num, shape, f(x), f(y), f(rot), f(w), f(h)))
            return
        d = '(drill oval %s %s)' % (f(slot[0]), f(slot[1])) if slot else '(drill %s)' % f(drill)
        self.items.append('\t(pad "%s" thru_hole %s (at %s %s %s) (size %s %s) %s (layers "*.Cu" "*.Mask") (remove_unused_layers no))'
                          % (num, shape, f(x), f(y), f(rot), f(w), f(h), d))

    def write(self, libdir):
        out = ['(footprint "%s"' % self.name,
               '\t(version 20240108)',
               '\t(generator "magicmillipod_make_footprints")',
               '\t(layer "F.Cu")',
               '\t(descr "%s")' % self.descr.replace('"', "'"),
               '\t(tags "%s")' % self.tags,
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
                       % (mpath, f(off[0]), f(off[1]), f(off[2]), f(rot[0]), f(rot[1]), f(rot[2])))
        out.append(')')
        with open(os.path.join(libdir, self.name + '.kicad_mod'), 'w') as fh:
            fh.write('\n'.join(out) + '\n')


def courtyard_rect(fp, x0, y0, x1, y1):
    g = CRT_GAP
    fp.rect(x0 - g, y0 - g, x1 + g, y1 + g, 'F.CrtYd')


# ---------------------------------------------------------------- from-scratch footprints

def audiofx_mini(lib):
    """parts_mechanical.md section 2 (Adafruit 2341 .brd + fab print). Origin = Vin (top row, position 1)."""
    first_pin_from_usb = 7.239     # .brd: 19.939 - 12.7
    row_gap = 20.32                # rows 20.32 apart
    row_from_edge = 1.27           # row centre from the long board edge
    L, W = 38.1, 22.86             # board outline
    usb_over = 0.25                # USB overhang past the board edge: NOT CONFIRMED (0 to 0.5), 0.25 as placement.json
    x0, x1 = -first_pin_from_usb, -first_pin_from_usb + L
    y0, y1 = -row_from_edge, -row_from_edge + W
    p = FP('AudioFX_Mini_2x11_P2.54mm_Socketed',
           'Adafruit Audio FX Mini Sound Board (product 2341) in two 1x11 2.54 mm female socket strips. Top row (pads 1-11): Vin, Gnd, BUS, TX, RX, UG, CS, Gnd, R, L, Gnd; bottom row (pads 12-22): Rst, 0-7, Act, G. Micro-USB toward -x. Source: parts_mechanical.md section 2 (Adafruit EZ-SFX Mini .brd and fab print)',
           'Adafruit AudioFX Mini sound board socket')
    names_top = ['VIN', 'GND', 'BUS', 'TX', 'RX', 'UG', 'CS', 'GND', 'R', 'L', 'GND']
    names_bot = ['RST', '0', '1', '2', '3', '4', '5', '6', '7', 'ACT', 'G']
    for k in range(11):
        p.pad(str(k + 1), 2.54 * k, 0, 1.7, drill=1.0, shape='rect' if k == 0 else 'circle')
        p.pad(str(k + 12), 2.54 * k, row_gap, 1.7, drill=1.0)
        p.text(names_top[k], 2.54 * k, 2.45, 'F.SilkS', 0.8, 0.15, 90)
        p.text(names_bot[k], 2.54 * k, row_gap - 2.45, 'F.SilkS', 0.8, 0.15, 90)
    # module board outline (silk + fab), USB connector
    p.rect(x0, y0, x1, y1, 'F.Fab')
    p.rect(x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1, 'F.SilkS')
    ucy = (y0 + y1) / 2
    p.rect(x0 - usb_over, ucy - 4.0, x0 + 5.0, ucy + 4.0, 'F.Fab')
    p.text('USB', x0 + 2.0, ucy, 'F.SilkS', 1.0, 0.15, 90)
    p.text('SOUND BOARD', 12.7, row_gap / 2 - 2.2, 'F.Fab', 1.5, 0.2)   # clear of the Fab reference just below centre
    # pin-1 triangle outside the outline, above pad 1
    p.poly([(0, y0 - 0.35), (-0.5, y0 - 1.05), (0.5, y0 - 1.05)], 'F.SilkS', fill=True)
    courtyard_rect(p, x0 - usb_over, y0, x1, y1)
    p.ref_at = (12.7, row_gap / 2 - 2.5)
    p.val_at = (12.7, row_gap / 2 + 2.5)
    p.write(lib)


def regulator_row(lib):
    """parts_mechanical.md sections 3 (Pololu D24V22F5) and 4 (Murata OKI-78SR-5/1.5-W36-C vertical, page 17 keep-out).
    Pads 1-5 = PG, EN, VIN, GND, VOUT along +x, pitch 2.54. Murata front (label, inductor) toward +y."""
    p = FP('Regulator_5Hole_PG-EN-VIN-GND-VOUT_P2.54mm',
           'Five holes in a row, PG EN VIN GND VOUT (pads 1-5), pitch 2.54: takes a Murata OKI-78SR-5/1.5-W36-C (vertical, pins in VIN GND VOUT, front toward +y) or a Pololu D24V22F5 (all five, lying flat component side up, board toward -y). Sources: parts_mechanical.md sections 3 and 4',
           'regulator Murata OKI-78SR Pololu D24V22F5')
    names = ['PG', 'EN', 'VIN', 'GND', 'OUT']
    for k in range(5):
        p.pad(str(k + 1), 2.54 * k, 0, 1.7, drill=1.1, shape='rect' if k == 0 else 'circle')
        p.text(names[k], 2.54 * k, 2.35, 'F.SilkS', 0.8, 0.15, 90)
    gx = 2.54 * 3                                   # GND hole: Murata pin 2 sits here
    mur = (gx - 5.45, -5.6, gx + 5.45, 3.7)         # page 17 keep-out 10.9 x 9.3, row 3.7 from the front
    pol = (-1.27, -16.51, -1.27 + 17.78, 1.27)      # 17.78 square, row 1.27 from its edge (section 3)
    p.rect(*mur, 'F.Fab')
    p.rect(*pol, 'F.Fab')
    p.text('Murata front', gx, 3.1, 'F.Fab', 0.6, 0.1)
    p.text('Pololu (if fitted)', 7.62, -12.0, 'F.Fab', 1.0, 0.15)   # clear of the Fab reference at -8.5
    # silk: the Murata outline (the default part): front and back lines, and the sides only behind the hole row
    # (its body stands over the EN hole, so a full outline would cross pad 2 and the pin names)
    sx0, sy0, sx1, sy1 = mur[0] - 0.1, mur[1] - 0.1, mur[2] + 0.1, mur[3] + 0.1
    p.line(sx0, sy0, sx1, sy0, 'F.SilkS')
    p.line(sx0, sy1, sx1, sy1, 'F.SilkS')
    p.line(sx0, sy0, sx0, -1.3, 'F.SilkS')
    p.line(sx1, sy0, sx1, -1.3, 'F.SilkS')
    # silk: the Pololu outline where it does not cross the Murata outline
    p.line(pol[0] - 0.1, pol[1] - 0.1, pol[2] + 0.1, pol[1] - 0.1, 'F.SilkS')
    p.line(pol[0] - 0.1, pol[1] - 0.1, pol[0] - 0.1, pol[3] + 0.1, 'F.SilkS')
    p.line(pol[2] + 0.1, pol[1] - 0.1, pol[2] + 0.1, pol[3] + 0.1, 'F.SilkS')
    p.line(pol[0] - 0.1, pol[3] + 0.1, -1.0, pol[3] + 0.1, 'F.SilkS')   # stops short of the PG and EN names
    p.line(sx1, pol[3] + 0.1, pol[2] + 0.1, pol[3] + 0.1, 'F.SilkS')
    g = CRT_GAP
    cy = [(pol[0] - g, pol[1] - g), (pol[2] + g, pol[1] - g), (pol[2] + g, pol[3] + g), (mur[2] + g, pol[3] + g),
          (mur[2] + g, mur[3] + g), (mur[0] - g, mur[3] + g), (mur[0] - g, pol[3] + g), (pol[0] - g, pol[3] + g)]
    p.poly(cy + [cy[0]], 'F.CrtYd')
    p.ref_at = (7.62, -12.0)
    p.val_at = (7.62, -6.5)
    p.write(lib)


def barrel_jack(lib, part='694106301002', plug='5.5 x 2.1', section='6a'):
    """parts_mechanical.md 6a, Wurth 694106301002, 'Recommended Hole Pattern'. Origin = centre of the plug-entry face,
    the face toward +y (down the page), the body toward -y. Also 6a-2, Wurth 694108301002 (5.5 x 2.5 mm, J7 UV OUT):
    its drawing gives the same body and the same hole pattern, only the centre pin is 2.5 mm, so the geometry is shared
    and only the name and the description differ."""
    p = FP('BarrelJack_Wuerth_%s' % part,
           'Wurth WR-DC %s %s mm right-angle THT jack, three plated slots. 1 = centre pin, 2 = sleeve, 3 = switch contact. Origin = plug-entry face centre. Source: parts_mechanical.md %s (datasheet rev 002.000)' % (part, plug, section),
           'barrel jack DC power Wurth %s' % part)
    # terminal, centre (x, y), copper pad (w, h), slot (w, h): all from the 6a table, y negated (KiCad y down)
    # slots 0.1 longer than the drawing's 3.2 / 2.8: the tabs are 2.8 and 2.4 wide +/-0.3, so the drawn slots clear
    # the widest tab by only 0.1; 3.3 / 2.9 give 0.2 (terminal 3's tab is not dimensioned: taken as terminal 2's).
    # Pads unchanged: 0.45 copper beyond each slot end, 0.5 along the sides.
    p.pad('1', 0, -13.5, 4.2, 1.7, shape='rect', slot=(3.3, 0.7))
    p.pad('2', 0, -7.7, 3.8, 1.7, shape='rect', slot=(2.9, 0.7))
    p.pad('3', 4.8, -10.55, 1.7, 3.8, shape='rect', slot=(0.7, 2.9))
    bx, by = 4.5, 14.5
    p.rect(-bx, -by, bx, 0, 'F.Fab')
    p.text('plug face', 0, -1.2, 'F.Fab', 0.8, 0.12)
    s = bx + 0.12
    # silk body outline, broken where terminal 3 crosses the right wall
    p.line(-s, -by - 0.12, s, -by - 0.12, 'F.SilkS')
    p.line(-s, -by - 0.12, -s, -0.6, 'F.SilkS')
    p.line(s, -by - 0.12, s, -10.55 - 1.9 - 0.3, 'F.SilkS')
    p.line(s, -10.55 + 1.9 + 0.3, s, -0.6, 'F.SilkS')
    p.text('+', -3.2, -13.5, 'F.SilkS', 1.2, 0.2)
    p.text('-', -3.2, -7.7, 'F.SilkS', 1.2, 0.2)
    g = CRT_GAP
    # courtyard: the body, plus a tab round terminal 3 where its pad sticks out of the body's right wall
    t3 = (4.8 + 0.85 + g, -10.55 - 1.9 - g, -10.55 + 1.9 + g)
    cy = [(-bx - g, -by - g), (bx + g, -by - g), (bx + g, t3[1]), (t3[0], t3[1]), (t3[0], t3[2]), (bx + g, t3[2]),
          (bx + g, 0), (-bx - g, 0)]
    p.poly(cy + [cy[0]], 'F.CrtYd')
    p.ref_at = (0, -4.0)
    p.val_at = (0, -16)
    p.write(lib)


def cap_radial(lib, name, d_body, d_tol, pitch, pad, drill, model):
    p = FP(name, 'Radial electrolytic, diameter %s mm (%s with tolerance), leads %s mm apart, pad 1 = +. Source: parts_mechanical.md 6g / placement.json notes' % (d_body, d_body + d_tol, pitch),
           'CP radial electrolytic', model=model)
    p.pad('1', 0, 0, pad, drill=drill, shape='rect')
    p.pad('2', pitch, 0, pad, drill=drill)
    cx, r = pitch / 2, (d_body + d_tol) / 2
    p.circle(cx, 0, d_body / 2, 'F.Fab')
    p.circle(cx, 0, r + 0.1, 'F.SilkS')
    # "+" beside pad 1, inside the body
    px, py = -min(1.6, r - 1.6), -min(2.0, r - 1.2)
    px = cx - r + 1.25 if r < 4 else px
    p.line(px - 0.5, py, px + 0.5, py, 'F.SilkS')
    p.line(px, py - 0.5, px, py + 0.5, 'F.SilkS')
    p.circle(cx, 0, r + CRT_GAP, 'F.CrtYd')
    p.ref_at = (cx, -r - 1.2)
    p.val_at = (cx, r + 1.2)
    p.write(lib)


def cap_disc(lib):
    p = FP('C_Disc_D6.0mm_W3.2mm_P5.08mm', 'Radial ceramic capacitor, body up to 6.0 x 3.2 mm, leads 5.08 mm apart. Source: placement.json note (parts_mechanical.md has no figure)',
           'C disc ceramic', model=('${KICAD10_3DMODEL_DIR}/Capacitor_THT.3dshapes/C_Disc_D6.0mm_W2.5mm_P5.00mm.step', (0.04, 0, 0), (0, 0, 0)))
    p.pad('1', 0, 0, 1.6, drill=0.8)
    p.pad('2', 5.08, 0, 1.6, drill=0.8)
    x0, x1, y0, y1 = 2.54 - 3.0, 2.54 + 3.0, -1.6, 1.6
    p.rect(x0, y0, x1, y1, 'F.Fab')
    # silk: long sides only; the short ends of the body run over the pads
    p.line(x0 - 0.1, y0 - 0.1, x1 + 0.1, y0 - 0.1, 'F.SilkS')
    p.line(x0 - 0.1, y1 + 0.1, x1 + 0.1, y1 + 0.1, 'F.SilkS')
    courtyard_rect(p, x0, y0, x1, y1)
    p.ref_at = (2.54, -2.6)
    p.val_at = (2.54, 2.6)
    p.write(lib)


def ptc(lib, name, holes, body, pad, drill, descr):
    p = FP(name, descr, 'PTC resettable fuse polyfuse radial')
    for num, x in holes:
        p.pad(num, x, 0, pad, drill=drill)
    x0, y0, x1, y1 = body
    p.rect(x0, y0, x1, y1, 'F.Fab')
    p.rect(x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1, 'F.SilkS')
    courtyard_rect(p, x0, y0, x1, y1)
    p.ref_at = ((x0 + x1) / 2, y0 - 1.2)
    p.val_at = ((x0 + x1) / 2, y1 + 1.2)
    p.write(lib)


def wurth_381(lib, n):
    """parts_mechanical.md 6c: Wurth WR-TBL 6913223100xx horizontal header, pitch 3.81, pin row 8.0 behind the open face,
    1.2 from the rear, end pin 2.5 from the body end, hole 1.4. Open face toward +y, pad 1 at the left."""
    pitch, end, front, rear = 3.81, 2.5, 8.0, 1.2
    name = 'TerminalBlock_Wuerth_6913223100%02d_1x%02d_P3.81mm_Horizontal' % (n, n)
    p = FP(name, 'Wurth WR-TBL series 322 3.81 mm horizontal pluggable header, %d pins, open (plug) face toward +y. Source: parts_mechanical.md 6c%s'
           % (n, '' if n in (3, 4) else ' (2-way drawing not read: length worked out)'),
           'terminal block pluggable header 3.81 Wurth',
           model=('${KICAD10_3DMODEL_DIR}/Connector_Phoenix_MC.3dshapes/PhoenixContact_MC_1,5_%d-G-3.81_1x%02d_P3.81mm_Horizontal.step' % (n, n), (0, 0, 0), (0, 0, 0)))
    for k in range(n):
        p.pad(str(k + 1), pitch * k, 0, 2.4, drill=1.4, shape='rect' if k == 0 else 'circle')
    x0, x1 = -end, pitch * (n - 1) + end
    p.rect(x0, -rear, x1, front, 'F.Fab')
    p.text('plug side', pitch * (n - 1) / 2, front - 1.0, 'F.Fab', 0.8, 0.12)
    # silk: rear line kept 0.25 clear of the pads, sides, and the open face drawn double
    p.line(x0 - 0.1, -1.45, x1 + 0.1, -1.45, 'F.SilkS')
    p.line(x0 - 0.1, -1.45, x0 - 0.1, front + 0.1, 'F.SilkS')
    p.line(x1 + 0.1, -1.45, x1 + 0.1, front + 0.1, 'F.SilkS')
    p.line(x0 - 0.1, front + 0.1, x1 + 0.1, front + 0.1, 'F.SilkS')
    p.line(x0 - 0.1, front - 0.5, x1 + 0.1, front - 0.5, 'F.SilkS')
    # pin-1 triangle on the rear side
    p.poly([(0, -1.6), (-0.5, -2.3), (0.5, -2.3)], 'F.SilkS', fill=True)
    g = CRT_GAP
    p.rect(x0 - g, -1.45 - g, x1 + g, front + g, 'F.CrtYd')
    p.ref_at = (pitch * (n - 1) / 2, 3.5)
    p.val_at = (pitch * (n - 1) / 2, 5.5)
    p.write(lib)


def dip_switch(lib):
    """parts_mechanical.md 6f: Wurth 418117270904, 4 poles, body 11.16 x 9.9, rows 7.62 apart, hole 0.8.
    Numbered like a DIP-8: pads 1-4 down x = 0, pads 5-8 up x = 7.62; pole n joins pad n and pad 9-n."""
    p = FP('SW_DIP_x04_Wuerth_418117270904_W7.62mm_P2.54mm',
           'Wurth WS-DITV 418117270904 4-pole DIP switch, 2.54 mm, rows 7.62 apart; pole n joins pads n and 9-n. Source: parts_mechanical.md 6f',
           'DIP switch 4 Wurth 418117270904')
    for k in range(4):
        # 0.85 mm: 0.2 over the 0.632 mm diagonal of the 0.6 x 0.2 pin (Wurth's own 0.8 leaves 0.17)
        p.pad(str(k + 1), 0, 2.54 * k, 1.6, drill=0.85, shape='rect' if k == 0 else 'circle')
        p.pad(str(8 - k), 7.62, 2.54 * k, 1.6, drill=0.85)
    cx, cy, hw, hl = 3.81, 3.81, 9.9 / 2, 11.16 / 2
    x0, y0, x1, y1 = cx - hw, cy - hl, cx + hw, cy + hl
    p.rect(x0, y0, x1, y1, 'F.Fab')
    p.rect(x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1, 'F.SilkS')
    p.poly([(-0.9, y0 - 0.25), (-0.4, y0 - 0.25), (-0.9, y0 + 0.25)], 'F.SilkS', fill=True)
    for k in range(4):
        p.rect(2.81, 2.54 * k - 0.45, 4.81, 2.54 * k + 0.45, 'F.Fab')
    courtyard_rect(p, x0, y0, x1, y1)
    p.ref_at = (cx, cy)
    p.val_at = (cx, y1 + 1.2)
    p.write(lib)


def solder_jumper(lib, n):
    """Copper-only board feature: geometry from placement.json (pads 1.0 x 1.5 at 1.27 mm). Open: no copper bridge."""
    name = 'SolderJumper-%d_P1.27mm_Open_Pad1.0x1.5mm' % n
    p = FP(name, 'Solder jumper, %d pads 1.0 x 1.5 mm at 1.27 mm, open (bridge with solder). Geometry from placement.json' % n,
           'solder jumper', attr='smd exclude_from_pos_files exclude_from_bom allow_soldermask_bridges')
    for k in range(n):
        p.pad(str(k + 1), 1.27 * k, 0, 1.0, 1.5, smd=True, shape='rect')
    x1 = 1.27 * (n - 1)
    p.rect(-0.5, -0.75, x1 + 0.5, 0.75, 'F.Fab')
    p.rect(-0.75, -0.95, x1 + 0.75, 0.95, 'F.SilkS')
    courtyard_rect(p, -0.5, -0.75, x1 + 0.5, 0.75)
    p.ref_at = (x1 / 2, -2)
    p.val_at = (x1 / 2, 2)
    p.write(lib)


# ---------------------------------------------------------------- copies of stock footprints (text edits, each checked)

def _once(text, old, new, what):
    n = text.count(old)
    if n != 1:
        raise SystemExit('make_footprints: expected one "%s" in the stock file (%s), found %d' % (old, what, n))
    return text.replace(old, new)


def _seg(a, b):
    return '(start %s)\n\t\t(end %s)' % (a, b)


def stock_copy(lib, src_lib, src_name, new_name, descr_note, edits):
    path = os.path.join(STOCK_DIR, src_lib + '.pretty', src_name + '.kicad_mod')
    t = open(path).read()
    t = _once(t, '(footprint "%s"' % src_name, '(footprint "%s"' % new_name, 'name')
    t = _once(t, '(property "Value" "%s"' % src_name, '(property "Value" "%s"' % new_name, 'value')
    i = t.index('(descr "') + len('(descr "')
    j = t.index('")', i)
    t = t[:j] + ' -- MagicMillipod copy of %s:%s, %s' % (src_lib, src_name, descr_note) + t[j:]
    for old, new, count in edits:
        n = t.count(old)
        if n != count:
            raise SystemExit('make_footprints: %s: expected %d of "%s", found %d' % (src_name, count, old, n))
        t = t.replace(old, new)
    with open(os.path.join(lib, new_name + '.kicad_mod'), 'w') as fh:
        fh.write(t)


# MKDS 2-way with pin 1 at +5.08: pads swap places, the silk triangle and its gap in the front line move to the
# other pin, and the F.Fab corner chamfer moves to the other end.
MKDS_PIN1_RIGHT = [
    ('(pad "1" thru_hole roundrect\n\t\t(at 0 0)', '(pad "1" thru_hole roundrect\n\t\t(at 5.08 0)', 1),
    ('(pad "2" thru_hole circle\n\t\t(at 5.08 0)', '(pad "2" thru_hole circle\n\t\t(at 0 0)', 1),
    (_seg('-0.3 4.72', '-2.66 4.72'), _seg('4.78 4.72', '-2.66 4.72'), 1),
    (_seg('7.74 4.72', '0.3 4.72'), _seg('7.74 4.72', '5.38 4.72'), 1),
    ('(xy 0 4.72)\n\t\t\t(xy 0.44 5.33)\n\t\t\t(xy -0.44 5.33)', '(xy 5.08 4.72)\n\t\t\t(xy 5.52 5.33)\n\t\t\t(xy 4.64 5.33)', 1),
    (_seg('-2.54 4.1', '-2.54 -5.2'), _seg('-2.54 4.6', '-2.54 -5.2'), 1),
    (_seg('7.62 -5.2', '7.62 4.6'), _seg('7.62 -5.2', '7.62 4.1'), 1),
    (_seg('7.62 4.6', '-2.04 4.6'), _seg('7.12 4.6', '-2.54 4.6'), 1),
    (_seg('-2.04 4.6', '-2.54 4.1'), _seg('7.12 4.6', '7.62 4.1'), 1),
    # J10 is ganged end to end with J2 (5.08 mm across the joint, like one 4-way block): pull this copy's silk back
    # 0.44 mm at the joint end so the two outlines do not print on top of each other
    ('7.74 ', '7.3 ', 7),
]


def build(here):
    lib = os.path.join(here, 'MagicMillipod.pretty')
    os.makedirs(lib, exist_ok=True)
    audiofx_mini(lib)
    regulator_row(lib)
    barrel_jack(lib)
    barrel_jack(lib, '694108301002', '5.5 x 2.5', '6a-2')
    cap_radial(lib, 'CP_Radial_D10.0mm_P5.08mm', 10.0, 0.5, 5.08, 1.8, 0.9,
               ('${KICAD10_3DMODEL_DIR}/Capacitor_THT.3dshapes/CP_Radial_D10.0mm_P5.00mm.step', (0.04, 0, 0), (0, 0, 0)))
    cap_radial(lib, 'CP_Radial_D6.3mm_P2.54mm', 6.3, 0.5, 2.54, 1.6, 0.9,
               ('${KICAD10_3DMODEL_DIR}/Capacitor_THT.3dshapes/CP_Radial_D6.3mm_P2.50mm.step', (0.02, 0, 0), (0, 0, 0)))
    cap_disc(lib)
    ptc(lib, 'Fuse_PTC_Radial_P5.08mm_L12.0mm_W3.0mm', [('1', 0), ('2', 5.08)], (2.54 - 6.0, -1.5, 2.54 + 6.0, 1.5), 2.0, 1.1,
        'PTC resettable fuse, in-line leads 5.08 apart, body 12.0 x 3.0 standing on edge (Bourns MF-R300: lead spacing 5.1 +/-0.7, lead 0.81, hole 1.1). Source: parts_mechanical.md 6h')
    ptc(lib, 'Fuse_PTC_Radial_P5.08mm_P10.16mm_L17.6mm_W4.0mm', [('1', 0), ('2', 5.08), ('2', 10.16)], (-3.7, -2.0, 13.9, 2.0), 2.6, 1.2,
        'PTC resettable fuse placeholder: lead 1, and two holes both numbered 2 (5.08 and 10.16 from lead 1) for either lead spacing; body allowance 17.6 x 4.0. Source: placement.json / decisions.md 2.6')
    for n in (2, 3, 4):
        wurth_381(lib, n)
    dip_switch(lib)
    solder_jumper(lib, 3)
    solder_jumper(lib, 2)
    # Holes at least 0.2 mm over the lead's DIAGONAL (a square or flat lead must clear its corners); pads grown with the
    # hole so the copper ring stays at least 0.30 mm; every pad stays where the stock footprint puts it.
    stock_copy(lib, 'Package_TO_SOT_THT', 'TO-220-3_Vertical', 'TO-220-3_Vertical_Drill1.4mm',
               'drill 1.1 -> 1.4 mm (lead 1.01 x 0.61 max, 1.18 diagonal, parts_mechanical.md 6e), pads 1.905 x 2 -> '
               '2.05 x 2.2 (ring 0.325 across, 0.4 along; 0.49 copper between pads)',
               [('(drill 1.1)', '(drill 1.4)', 3), ('(size 1.905 2)', '(size 2.05 2.2)', 3)])
    for n in (2,):     # revision B.5: the 4-way block (old J7) is gone
        src = 'TerminalBlock_Phoenix_MKDS-1,5-%d-5.08_1x0%d_P5.08mm_Horizontal' % (n, n)
        stock_copy(lib, 'TerminalBlock_Phoenix', src, src + '_Drill1.5mm',
                   'drill 1.3 -> 1.5 mm (pin 0.9 x 0.9, 1.27 diagonal, parts_mechanical.md 6b); pads 2.6 unchanged (ring 0.55)',
                   [('(drill 1.3)', '(drill 1.5)', n)])
    stock_copy(lib, 'Connector_JST', 'JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical', 'JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical_Drill1.15mm',
               'drill 0.95 -> 1.15 mm (post 0.64 square, 0.905 diagonal, parts_mechanical.md 6d), pads 1.7 x 1.95 -> 1.8 x 2.05',
               [('(drill 0.95)', '(drill 1.15)', 3), ('(size 1.7 1.95)', '(size 1.8 2.05)', 3)])
    stock_copy(lib, 'Connector_JST', 'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical', 'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical_Drill1.15mm',
               'drill 1.0 -> 1.15 mm (post 0.64 square, 0.905 diagonal, parts_mechanical.md 6d), pads 1.7 x 2 -> 1.8 x 2.05',
               [('(drill 1)', '(drill 1.15)', 2), ('(size 1.7 2)', '(size 1.8 2.05)', 2)])
    stock_copy(lib, 'Connector_PinHeader_2.54mm', 'PinHeader_1x10_P2.54mm_Vertical', 'PinHeader_1x10_P2.54mm_Vertical_Drill1.15mm',
               'drill 1.0 -> 1.15 mm (pin 0.64 square, 0.905 diagonal, parts_mechanical.md 6-L), pads 1.7 -> 1.8',
               [('(drill 1)', '(drill 1.15)', 10), ('(size 1.7 1.7)', '(size 1.8 1.8)', 10)])
    stock_copy(lib, 'Package_DIP', 'DIP-14_W7.62mm_Socket', 'DIP-14_W7.62mm_Socket_Drill1.0mm',
               'drill 0.8 -> 1.0 mm, the Assmann A 14-LC-TT socket recommended hole (parts_mechanical.md 6f)',
               [('(drill 0.8)', '(drill 1)', 14)])
    stock_copy(lib, 'TerminalBlock_Phoenix', 'TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal',
               'TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal_Pin1Right_Drill1.5mm',
               'pads 1 and 2 swapped (pin 1, its square pad and the silk triangle at +5.08 x), for J10; drill 1.3 -> 1.5 mm '
               '(pin 0.9 x 0.9, 1.27 diagonal)', MKDS_PIN1_RIGHT + [('(drill 1.3)', '(drill 1.5)', 2)])
    return lib


if __name__ == '__main__':
    build(os.path.dirname(os.path.abspath(__file__)))
