"""What the makers' drawings say: pad and hole positions, lead sizes, bodies and heights, typed in by hand.

This file is the reference that check_footprints.py holds every KiCad footprint and pinmap.json against.
make_footprints.py does NOT read it, on purpose: a slip in the generator must show up as a difference from this table.
Sources are short names here; the full file, page or link is in design/parts_mechanical.md, same section number.

Frame of every entry: top view (component side), millimetres, x right, y DOWN.
Keys are the pin keys of design/PINKEYS.md. One key may own several holes (jack lugs, fuse clips).

hole entries: (key, x, y, drawn, lead)
    drawn = the maker's hole: d (round) or (along x, along y) (slot); None if the maker gives none
    lead  = largest lead section: d (round) or (a, b) (flat or square), in hole axes for a slot; None if not on the drawing
smd entries:  (key, x, y, w, h) = the maker's own land pattern
body  = (x0, y0, x1, y1) at the largest tolerance;  h = largest height above the board;  below = lead length under the body
"""

R2 = 2.54


def row(keys, x0, y0, dx, dy, drawn, lead):
    return [(k, x0 + i * dx, y0 + i * dy, drawn, lead) for i, k in enumerate(keys)]


def two(k1, k2, pitch, drawn, lead):
    return [(k1, 0, 0, drawn, lead), (k2, pitch, 0, drawn, lead)]


U2_TOP = ['VIN', 'GND_1', 'BUS', 'PB', 'TX', 'RX', 'UG', 'VOL+', 'VOL-', 'CS', 'GND_2', 'R', 'L', 'GND_3']
U2_BOT = ['RST', 'T0', 'T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'T8', 'T9', 'T10', 'ACT', 'GND_4']

AHCT_LEFT = ['OE_1', '1A', '1Y', 'OE_4', '2A', '2Y', 'GND']            # pins 1-7, top to bottom
AHCT_RIGHT = ['VCC', 'OE_13', '4A', '4Y', 'OE_10', '3A', '3Y']         # pins 14-8, top to bottom

PARTS = {
    # ---------------------------------------------------------------- jacks: origin = plug-face centre, face toward +y
    'globtek': dict(
        sec='1', refs=['J2', 'J7', 'J3'], src='JACK-C Rev E p. 2 = JACK-L Rev E1 p. 3, "recommended P.C.B. layout (top view)"',
        holes=[('centre', 0, -12.0, 1.4, None), ('sleeve', 0, -6.0, (3.0, 0.8), None),
               ('sleeve', -4.75, -5.5, (0.8, 2.0), None), ('sleeve', 4.75, -5.5, (0.8, 2.0), None),
               ('sleeve', -4.75, -10.2, (0.8, 2.0), None), ('sleeve', 4.75, -10.2, (0.8, 2.0), None)],
        peg=[(0, -2.75, 1.6)], no_pad=['switch'], body=(-5.0, -13.0, 5.0, 0), h=10.0, below=2.2),
    'pj063ah': dict(
        sec='2', refs=['J1'], src='PJ-063AH 09/30/2025 p. 2, "recommended PCB layout (top view)"',
        holes=[('centre', 0, -12.0, (3.0, 1.0), (2.6, 0.4)), ('sleeve', 0, -6.0, (2.3, 1.0), (1.9, 0.25)),
               ('sleeve', -4.5, -5.0, (1.0, 2.5), (0.4, 2.1)), ('sleeve', 4.5, -5.0, (1.0, 2.5), (0.4, 2.1))],
        peg=[(0, -3.0, 1.6)], no_pad=['switch'], body=(-5.0, -13.0, 5.0, 0), h=9.0, below=3.2),
    'pj031dh': dict(
        sec='3', refs=['J12'], src='PJ-031DH 09/12/2024 p. 2, "recommended PCB layout (top view)"',
        holes=[('centre', 0, -10.9, (1.5, 1.0), (1.1, 0.4)), ('sleeve', 0, -6.0, (1.5, 1.0), (1.1, 0.2)),
               ('switch', 2.8, -8.3, (1.0, 1.5), (0.4, 1.1))],
        peg=[], no_pad=[], body=(-2.6, -11.4, 2.6, 0), h=7.6, below=3.3),
    # ---------------------------------------------------------------- MOSFET, ICs
    'ntmfs5c628': dict(
        sec='4', refs=['Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8'],
        src='NTMFS5C628NL p. 7, case 488AA issue N, "soldering footprint" (pin 1 at the top left)',
        # lead pads 0.750 x 1.000 at 1.270; 0.965 gap to the tab; tab 4.530 deep x 4.560 wide (5.550 over the side ears)
        smd=[('S', 0, 0, 1.000, 0.750), ('S', 0, 1.27, 1.000, 0.750), ('S', 0, 2.54, 1.000, 0.750), ('G', 0, 3.81, 1.000, 0.750),
             ('D', 0.5 + 0.965 + 4.530 / 2, 1.905, 4.530, 4.560 + 2 * 0.495)],
        solid=['D', 'S'], body=(3.06 - 0.31 - 3.15, 1.905 - 2.65, 3.06 - 0.31 + 3.15, 1.905 + 2.65), h=1.10, below=0),
    'lm74502': dict(
        sec='5', refs=['U8', 'U9', 'U10'], src='LM74502 p. 3 (pins), p. 28 DDF0008A 4222047/E land pattern',
        smd=[(k, -1.3, -0.975 + 0.65 * i, 1.05, 0.45) for i, k in enumerate(['EN/UVLO', 'GND', 'NC', 'VCAP'])]
        + [(k, 1.3, -0.975 + 0.65 * i, 1.05, 0.45) for i, k in enumerate(['SRC', 'OV', 'GATE', 'VS'])],
        body=(-1.475, -1.475, 1.475, 1.475), h=1.1, below=0),
    'ucc27524a': dict(
        sec='6', refs=['U7'], src='UCC27524A p. 3 (pins), p. 43 D0008A 4214825/C land pattern',
        smd=[(k, -2.7, -1.905 + 1.27 * i, 1.55, 0.6) for i, k in enumerate(['ENA', 'INA', 'GND', 'INB'])]
        + [(k, 2.7, -1.905 + 1.27 * i, 1.55, 0.6) for i, k in enumerate(['ENB', 'OUTA', 'VDD', 'OUTB'])],
        body=(-3.095, -2.5, 3.095, 2.5), h=1.75, below=0),
    'lm2937': dict(
        sec='7', refs=['U11'], src='LM2937 p. 3 (pins), p. 30 KTT0003B 4215105/C land pattern (lead-pad centre to tab edge 14.17)',
        smd=[('IN', 0, -2.54, 2.16, 1.07), ('GND_2', 0, 0, 2.16, 1.07), ('OUT', 0, 2.54, 2.16, 1.07),
             ('GND_TAB', 14.17 - 6.99 / 2, 0, 6.99, 10.8)],
        solid=['GND_TAB'], body=(-0.6, -5.205, 13.75, 5.205), h=4.83, below=0),
    'ahct125': dict(
        sec='8', refs=['U4', 'U6'], src='SN74AHCT125 p. 3 (pins); Assmann A 14-LC-TT socket, ASS 0810 CO rev 04 (hole 1.0)',
        holes=row(AHCT_LEFT, 0, 0, 0, R2, 1.0, (0.61, 0.43)) + row(AHCT_RIGHT, 7.62, 0, 0, R2, 1.0, (0.61, 0.43)),
        body=(3.81 - 5.18, 7.62 - 9.85, 3.81 + 5.18, 7.62 + 9.85), h=10.3, below=3.45),
    'oki78sr': dict(
        sec='9', refs=['U3', 'U5'], src='Murata OKI-78SR C05 p. 15, 17 (front, with the label, toward +y)',
        holes=row(['VIN', 'GND', 'VOUT'], 0, 0, R2, 0, 1.0, 0.81), body=(2.54 - 5.2, -5.34, 2.54 + 5.2, 3.3), h=16.5, below=3.3),
    # ---------------------------------------------------------------- fuses
    'keystone3557': dict(
        sec='10', refs=['XF2'], src='Keystone catalogue p. 41, cat. no. 3557-2 "mounting detail": 13.5 x 3.4, dia 1.6',
        holes=[('1', 0, 0, 1.6, (1.57, 0.41)), ('1', 0, 3.4, 1.6, (1.57, 0.41)),
               ('2', 13.5, 0, 1.6, (1.57, 0.41)), ('2', 13.5, 3.4, 1.6, (1.57, 0.41))],
        body=(6.75 - 9.9, 1.7 - 3.4, 6.75 + 9.9, 1.7 + 3.4), h=20.0, below=2.8),
    'mfr300': dict(sec='11', refs=['F1'], src='Bourns MF-R p. 2: C 5.1, A 12.0, B 18.3, E 3.0, lead 0.81',
                   holes=two('1', '2', 5.1, None, 0.81), body=(2.55 - 6, -1.5, 2.55 + 6, 1.5), h=18.3 + 1.0, below=7.6),
    'mfr185': dict(sec='11', refs=['F3', 'F4'], src='Bourns MF-R p. 2: C 5.1, A 12.0, B 18.4, E 3.0, lead 0.51',
                   holes=two('1', '2', 5.1, None, 0.51), body=(2.55 - 6, -1.5, 2.55 + 6, 1.5), h=18.4 + 1.0, below=7.6),
    # ---------------------------------------------------------------- diodes and LEDs: cathode first
    'smbj': dict(sec='12', refs=['D1', 'D2', 'D3'], src='Littelfuse SMBJ p. 5: I >= 2.26, J and L >= 2.16, K <= 2.74',
                 land_min=dict(keys=('1', '2'), length=2.16, width=2.26, gap_max=2.74, over_leads=5.59),
                 body=(-2.795, -1.97, 2.795, 1.97), h=2.61, below=0),
    'sb560': dict(sec='13', refs=['D4', 'D8'], src='Vishay 88721 p. 3, DO-201AD (pitch is ours)',
                  holes=two('K', 'A', 15.24, None, 1.32), body=(7.62 - 4.75, -2.65, 7.62 + 4.75, 2.65), h=5.5, below=25.4),
    '1n5819': dict(sec='13', refs=['D7'], src='Vishay 88525, DO-41 (pitch is ours)',
                   holes=two('K', 'A', 10.16, None, 0.86), body=(5.08 - 2.6, -1.35, 5.08 + 2.6, 1.35), h=2.9, below=25.4),
    'do35': dict(sec='13', refs=['D5', 'D6'] + ['D%d' % i for i in range(9, 16)], src='BAT85S: Vishay 85513 p. 2; 1N4148: Vishay 81857 p. 3 (DO-35, pitch is ours)',
                 holes=two('K', 'A', 7.62, None, 0.6), body=(3.81 - 1.95, -0.88, 3.81 + 1.95, 0.88), h=1.9, below=26),
    'sod123': dict(sec='13', refs=['D16', 'D17', 'D18'], src='1N4148W SOD-123: body 2.7 x 1.6, overall 3.55 (standard SOD-123; KiCad D_SOD-123 lands)',
                   land_min=dict(keys=('K', 'A'), length=0.9, width=1.2, gap_max=2.45, over_leads=3.55),
                   body=(-1.35, -0.8, 1.35, 0.8), h=1.35, below=0),
    'led3': dict(sec='14', refs=['LED1', 'LED2', 'LED3'], src='Everlight 204-10SURD/S530-A3-L p. 4: 2.54, 0.5 square, flange 4.0',
                 holes=two('K', 'A', 2.54, None, (0.5, 0.5)), body=(1.27 - 1.7, -2.15, 1.27 + 2.15, 2.15), h=5.5, below=25.4),
    # ---------------------------------------------------------------- resistors and capacitors
    'r_axial': dict(sec='15', refs=['R11', 'R24', 'R25', 'R26', 'R31', 'R32', 'R33', 'R34', 'R42'], src='Yageo MFR-25: L 6.3 +/-0.5, D 2.4 +/-0.2, lead 0.55 +/-0.05 (pitch is ours)',
                    holes=two('1', '2', 10.16, None, 0.60), body=(5.08 - 3.4, -1.3, 5.08 + 3.4, 1.3), h=2.8, below=28),
    'cap5': dict(sec='16', refs=['C5', 'C7', 'C34'], src='Rubycon YXJ 5 x 11: F 2.0, lead 0.5',
                 holes=two('1', '2', 2.0, None, 0.5), body=(1 - 2.75, -2.75, 1 + 2.75, 2.75), h=12.5, below=15),
    'cap6': dict(sec='16', refs=['C4', 'C8'], src='Rubycon YXJ 6.3 x 11: F 2.5, lead 0.5',
                 holes=two('1', '2', 2.5, None, 0.5), body=(1.25 - 3.4, -3.4, 1.25 + 3.4, 3.4), h=12.5, below=15),
    'cap8': dict(sec='16', refs=['C6'], src='Rubycon YXJ 8 x 11.5: F 3.5, lead 0.6',
                 holes=two('1', '2', 3.5, None, 0.6), body=(1.75 - 4.25, -4.25, 1.75 + 4.25, 4.25), h=13.0, below=15),
    'cap125': dict(sec='16', refs=['C15', 'C16', 'C17'], src='Panasonic FR p. 1, EEUFR1V102 12.5 x 20: F 5.0, lead 0.6 +/-0.05',
                   holes=two('1', '2', 5.0, None, 0.65), body=(2.5 - 6.5, -6.5, 2.5 + 6.5, 6.5), h=22.0, below=14),
    'cap10': dict(sec='16', refs=['C22'], src='Nichicon UHE p. 1, UHE1H221MPD 10 x 16: P 5.0, lead 0.6',
                  holes=two('1', '2', 5.0, None, 0.6), body=(2.5 - 5.25, -5.25, 2.5 + 5.25, 5.25), h=17.5, below=15),
    # ---------------------------------------------------------------- switches
    'b3f': dict(sec='17', refs=['SW1', 'SW3', 'SW4'], src='Omron B3F-1000: 6.5 x 4.5, hole 1.0, the pair 6.5 apart is joined',
                holes=[('1', 0, 0, 1.0, (0.7, 0.3)), ('1', 6.5, 0, 1.0, (0.7, 0.3)), ('2', 0, 4.5, 1.0, (0.7, 0.3)), ('2', 6.5, 4.5, 1.0, (0.7, 0.3))],
                body=(0.15, -0.85, 6.35, 5.35), h=4.5, below=3.5),
    'dip4': dict(sec='18', refs=['SW2'], src='Wurth 418117270904: rows 7.62, pitch 2.54, hole 0.8; each pole joins opposite pins',
                 holes=row(['1A', '2A', '3A', '4A'], 0, 0, 0, R2, 0.8, (0.6, 0.2)) + row(['1B', '2B', '3B', '4B'], 7.62, 0, 0, R2, 0.8, (0.6, 0.2)),
                 body=(3.81 - 5.0, 3.81 - 5.68, 3.81 + 5.0, 3.81 + 5.68), h=6.95, below=3.9),
    # ---------------------------------------------------------------- connectors
    'wuerth4': dict(sec='19', refs=['J4'], src='Wurth 691322310004 (open face toward +y, pin 1 left)',
                    holes=row('1234', 0, 0, 3.81, 0, 1.4, (0.8, 0.8)), body=(-2.6, -1.2, 11.43 + 2.6, 8.3), h=12.5, below=3.8),
    'wuerth3': dict(sec='19', refs=['J5', 'J6'], src='Wurth 691322310003 (open face toward +y, pin 1 left)',
                    holes=row('123', 0, 0, 3.81, 0, 1.4, (0.8, 0.8)), body=(-2.6, -1.2, 7.62 + 2.6, 8.3), h=12.5, below=3.8),
    'wuerth2': dict(sec='19', refs=['J11'], src='length worked out from the 3- and 4-way sheets; 2-way sheet NOT READ',
                    holes=row('12', 0, 0, 3.81, 0, 1.4, (0.8, 0.8)), body=(-2.6, -1.2, 3.81 + 2.6, 8.3), h=12.5, below=3.8),
    'phoenix2': dict(sec='20', refs=['J10'], src='Phoenix 1715721 p. 6 (wire entry toward +y)',
                     holes=row('12', 0, 0, 5.08, 0, 1.3, (0.9, 0.9)), body=(-2.54, -5.2, 7.62, 4.6), h=13.8, below=3.5),
    'jstxh2': dict(sec='21', refs=['J8'], src='JST eXH: pitch 2.50, hole 1.0, slotted face toward -y, No. 1 at the left seen so',
                   holes=row('12', 0, 0, 2.5, 0, 1.0, (0.64, 0.64)), body=(-2.45, -2.35, 4.95, 3.4), h=9.8, below=3.4),
    'hdr10': dict(sec='22', refs=['J9'], src='2.54 mm header, pads only (not fitted)',
                  holes=[(str(i + 1), 0, R2 * i, 1.02, (0.64, 0.64)) for i in range(10)], body=(-1.27, -1.27, 1.27, 24.13), h=8.6, below=3.0),
    'ada2217': dict(sec='23', refs=['U2'], src="Adafruit's board file 'EZ-SFX with Amp.brd', y negated (USB toward -x, VIN = origin)",
                    holes=row(U2_TOP, 0, 0, R2, 0, None, (0.64, 0.64)) + row(U2_BOT, 0, 20.32, R2, 0, None, (0.64, 0.64)),
                    body=(-7.62 - 0.25, -1.27, 43.18, 21.59), h=25.0, below=3.4),
    # net ties, jumper, test points: our own copper, only the order of the pads matters
    'nettie': dict(sec='24', refs=['NT1', 'NT2'], src='our own copper: bridge >= 1 mm wide', keys=['1', '2'], h=0, below=0),
    'jumper': dict(sec='24', refs=['JP1'], src='our own copper, open', keys=['1', '2'], h=0, below=0),
    'tp': dict(sec='24', refs=['TP%d' % i for i in range(1, 12)], src='our own copper', keys=['1'], h=0, below=0),
    # chips: KiCad's IPC-7351 pattern on the standard body; no maker's land pattern read
    'c0805': dict(sec='15', refs=['C2', 'C3', 'C9', 'C10', 'C12', 'C13', 'C14', 'C20', 'C21'] + ['C%d' % i for i in range(25, 34)],
                  src='standard 0805 body 2.0 x 1.25', chip=(2.0, 1.25), keys=['1', '2'], h=1.45, below=0),
    'c1206': dict(sec='15', refs=['C1', 'C11', 'C19', 'C23', 'C24', 'C35'], src='standard 1206 body 3.2 x 1.6', chip=(3.2, 1.6), keys=['1', '2'], h=1.8, below=0),
    'c1210': dict(sec='15', refs=['C18'], src='standard 1210 body 3.2 x 2.5', chip=(3.2, 2.5), keys=['1', '2'], h=2.7, below=0),
    'r1206': dict(sec='15', refs=['R16'], src='standard 1206 body 3.2 x 1.6', chip=(3.2, 1.6), keys=['1', '2'], h=0.6, below=0),
    'r0805': dict(sec='15', refs=['R%d' % i for i in (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13, 14, 15, 17, 18, 19, 20, 21, 22, 23, 27, 28, 29, 30, 35, 36, 37, 38, 39, 40, 41)], src='standard 0805 body 2.0 x 1.25', chip=(2.0, 1.25), keys=['1', '2'], h=0.6, below=0),
}

# The Mega's headers: (ref, first pin (x, y) in Mega coordinates, y UP, step, names in physical order). FACTS.md section 5, PINKEYS.md.
MEGA = {
    'J13': ((18.80, 50.80), ['SCL', 'SDA', 'AREF', 'GND', 'D13', 'D12', 'D11', 'D10', 'D9', 'D8']),
    'J14': ((45.72, 50.80), ['D7', 'D6', 'D5', 'D4', 'D3', 'D2', 'D1', 'D0']),
    'J15': ((68.58, 50.80), ['D14', 'D15', 'D16', 'D17', 'D18', 'D19', 'D20', 'D21']),
    'J16': ((27.94, 2.54), ['NC', 'IOREF', 'RESET', '3V3', '5V', 'GND_6', 'GND_7', 'VIN']),
    'J17': ((50.80, 2.54), ['A%d' % i for i in range(0, 8)]),
    'J18': ((73.66, 2.54), ['A%d' % i for i in range(8, 16)]),
    'J19': ((93.98, 50.80), ['5V_1', '5V_2'] + ['D%d' % i for i in range(22, 54)] + ['GND_35', 'GND_36']),
}
MEGA_HOLES = {'H9': (66.04, 7.62), 'H10': (66.04, 35.56), 'H11': (90.17, 50.80), 'H12': (96.52, 2.54)}
MEGA_PIN = (0.64, 0.64)          # header pin, square
MEGA_HEADER = dict(sec='22', h=1.4, below=8.54)      # solder tail above our board (3.0 - 1.6); plastic 2.54 + pin 6.0 under it

# H5-H8 from U2's VIN pad, y down (Adafruit's board file)
U2_HOLES = {'H5': (-5.461, 0.889), 'H6': (41.021, 0.889), 'H7': (-5.461, 19.431), 'H8': (41.021, 19.431)}


def mega_xy(ref):
    """[(key, x, y)] in Mega coordinates, y up."""
    (x0, y0), names = MEGA[ref]
    if ref == 'J19':
        return [(n, x0 + R2 * (i % 2), y0 - R2 * (i // 2)) for i, n in enumerate(names)]
    return [(n, x0 + R2 * i, y0) for i, n in enumerate(names)]
