"""Pad-function tables for the MagicMillipod B.6 board checker.

Written from the makers' datasheets, NOT from b6/kicad/ (independence rule).  Nothing here may be copied from the
board builder's pinmap.  Standard library only.

Frame of every pattern: the part seen from ABOVE (component side), millimetres, x right, y DOWN, like the board.
Jacks: the opening faces +y (down the page); the front face of the body is y = 0, so depth d into the board is y = -d.

A pattern is {"pads": [pad, ...], "src": where it was read, "tol": mm, "sym": True if the hole pattern looks the same
after half a turn (then only the pad numbers can tell pin 1)}.
pad = (datasheet terminal, function, x, y, hole or None, required)   hole = (size along x, size along y) in mm.
"areas" = big SMD pads found by overlap, not by centre: (terminal, function, x0, y0, x1, y1).
"""
S = "b6/design/sources/"

# ---------------------------------------------------------------------------------------------------------- jacks
PJ063AH = {
    "src": S + "dl1/pj063ah.pdf p2 (Same Sky PJ-063AH, recommended PCB layout, top view)", "tol": 0.3, "depth": 14.0, "half": 5.0,
    "pads": [("1", "centre", 0.0, -12.0, (3.0, 1.0), True),
             ("2", "sleeve", 0.0, -6.0, (2.3, 1.0), True),
             ("MS", "shield", -4.5, -5.0, (1.0, 2.5), True),
             ("MS", "shield", 4.5, -5.0, (1.0, 2.5), True)],
    "shield_note": "the PJ-063AH drawing does not say whether the two MS lugs are joined to the sleeve",
}
GLOBTEK = {   # JACK-C and JACK-L: the two drawings carry the same PCB layout and the same terminal numbers
    "src": "GlobTek JACK-L-PC-10A-RA(R) drawing p1, https://www.globtek.com/pdf/manual-datasheets/JACK-L-PC-10A-RA(R).pdf; "
           + S + "b6ds2/globtek_c.pdf p2 (JACK-C: same layout, top view)", "tol": 0.3, "depth": 13.0, "half": 5.0,
    "pads": [("1", "centre", 0.0, -12.0, (1.4, 1.4), True),
             ("2", "sleeve", 0.0, -6.0, (3.0, 0.8), True),
             ("case", "shield", -4.75, -5.5, (0.8, 2.0), True),
             ("case", "shield", 4.75, -5.5, (0.8, 2.0), True),
             ("case", "shield", -4.75, -10.2, (0.8, 2.0), True),
             ("case", "shield", 4.75, -10.2, (0.8, 2.0), True)],
    "shield_note": "GlobTek's drawing lists the metal case as its own part and does not say it is joined to terminal 2",
}
PJ031DH = {
    "src": S + "b6ds2/pj-031dh.pdf p2 (Same Sky PJ-031DH, PCB layout top view; 3 is closed to 2 with no plug in)", "tol": 0.3,
    "depth": 11.4, "half": 4.0,
    "pads": [("1", "centre", 0.0, -10.9, (1.5, 1.0), True),
             ("2", "sleeve", 0.0, -6.0, (1.5, 1.0), True),
             ("3", "switch", 2.8, -8.3, (1.0, 1.5), True)],
}
JACKS = {"J1": PJ063AH, "J2": GLOBTEK, "J3": GLOBTEK, "J7": GLOBTEK, "J12": PJ031DH}

# ------------------------------------------------------------------------------------------------- semiconductors
DFN5 = {
    "src": S + "b6ds2/ntmfs5c628nl.pdf p1 (pin connections) and p7 (case 488AA, style 1, soldering footprint)", "tol": 0.45,
    "pads": [("1", "S", -1.905, 3.73, None, True), ("2", "S", -0.635, 3.73, None, True),
             ("3", "S", 0.635, 3.73, None, True), ("4", "G", 1.905, 3.73, None, True)],
    "areas": [("5", "D", -2.28, -2.265, 2.28, 2.265)],
}
FETS = ["Q%d" % i for i in range(1, 9)]
KTT = {   # tab at the right, pin 1 at the top
    "src": S + "b6ds2/lm2937.pdf p3 (pin functions: 1 IN, 2 GND, 3 OUT, tab GND) and p30 (KTT land pattern)", "tol": 0.6,
    "pads": [("1", "IN", 0.0, -2.54, None, True), ("2", "GND_2", 0.0, 0.0, None, True), ("3", "OUT", 0.0, 2.54, None, True)],
    "areas": [("TAB", "GND_TAB", 7.18, -4.16, 14.17, 4.16)],
}


def dual(n, pitch, cols):
    """Numbering of every dual-row IC: 1..n/2 down the left side, then up the right side (top view)."""
    h = n // 2
    y0 = -(h - 1) * pitch / 2
    return [(str(i + 1), -cols / 2, y0 + i * pitch) for i in range(h)] + \
           [(str(n - i), cols / 2, y0 + i * pitch) for i in range(h)]


def ic(n, pitch, cols, fns, src, tol, hole=None):
    return {"src": src, "tol": tol, "sym": True,
            "pads": [(num, fns[int(num) - 1], x, y, hole, True) for num, x, y in dual(n, pitch, cols)]}


LM74502 = ic(8, 0.65, 2.6, ["EN/UVLO", "GND", "NC", "VCAP", "VS", "GATE", "OV", "SRC"],
             S + "b6ds/lm74502/lm74502.pdf p3 (DDF pin functions) and p28 (DDF land pattern)", 0.2)
UCC27524 = ic(8, 1.27, 5.4, ["ENA", "INA", "GND", "INB", "OUTB", "VDD", "OUTA", "ENB"],
              S + "b6ds/ucc27524a/ucc27524a.pdf p3 (D pin functions) and p43 (D land pattern)", 0.35)
AHCT125 = ic(14, 2.54, 7.62, ["OE_1", "1A", "1Y", "OE_4", "2A", "2Y", "GND", "3Y", "3A", "OE_10", "4Y", "4A", "OE_13", "VCC"],
             S + "b6ds/sn74ahct125/sn74ahct125.pdf p3-4 (N package pin functions)", 0.15)
ICS = {"U8": LM74502, "U9": LM74502, "U10": LM74502, "U7": UCC27524, "U4": AHCT125, "U6": AHCT125}

# vertical OKI-78SR: front (inductor and label side) toward +y; pin row 3.7 from the front, 5.6 from the back
OKI = {"src": S + "ds/oki.txt p15-17 (OKI-78SR vertical: 1 Vin, 2 GND, 3 Vout, pitch 2.54, outline 10.9 x 9.3)", "tol": 0.15, "sym": True,
       "pads": [("1", "VIN", -2.54, 0.0, None, True), ("2", "GND", 0.0, 0.0, None, True), ("3", "VOUT", 2.54, 0.0, None, True)],
       "front": 3.7, "back": 5.6}

# ------------------------------------------------------------------------------------------------ fuse holder, switches
XF2 = {"src": "Keystone catalogue K75 p47, cat. no. 3557-2, Mounting Detail "
              "(https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/8438/Standard-Automotive-Blade-Fuse-Clips-Holders-Datasheet.pdf): "
              "four 1.6 mm holes, each clip's two tails 3.4 apart, the two clips 13.5 apart", "tol": 0.2,
       "pads": [("a", "clip1", -6.75, -1.7, (1.6, 1.6), True), ("a", "clip1", -6.75, 1.7, (1.6, 1.6), True),
                ("b", "clip2", 6.75, -1.7, (1.6, 1.6), True), ("b", "clip2", 6.75, 1.7, (1.6, 1.6), True)]}
B3F = {"src": "Omron B3F p4 (B3F-1000, top view, https://omronfs.omron.com/en_US/ecb/products/pdf/en-b3f.pdf): the two holes 6.5 mm "
              "apart are one contact (4-3 and 2-1), the switch closes across the 4.5 mm", "tol": 0.15,
       "pads": [("a", "side1", -3.25, -2.25, None, True), ("a", "side1", 3.25, -2.25, None, True),
                ("b", "side2", -3.25, 2.25, None, True), ("b", "side2", 3.25, 2.25, None, True)]}
SWITCHES = ["SW1", "SW3", "SW4"]
DIPSW = ic(8, 2.54, 7.62, ["1A", "2A", "3A", "4A", "4B", "3B", "2B", "1B"],
           "Wuerth 418117270904 p1 (https://www.we-online.com/components/products/datasheet/418117270904.pdf): each pole joins the "
           "two pins facing each other; the pins carry no numbers there, ours run as on any DIP", 0.15)

# ---------------------------------------------------------------------------------------------- sound board (U2)
# Top view, USB at the left, outline 50.8 x 22.86 with its corner at (0, 0).
U2_SRC = ("Adafruit 2217 board file (EAGLE) and fab print: header rows at y 1.27 and 21.59, x = 7.62 + 2.54 k; holes 2.5 mm at "
          "(2.16, 2.16), (48.64, 2.16), (2.16, 20.70), (48.64, 20.70); agrees with b6/design/FACTS.md section 4")
U2_TOP = ["VIN", "GND_1", "BUS", "PB", "TX", "RX", "UG", "VOL+", "VOL-", "CS", "GND_2", "R", "L", "GND_3"]
U2_BOTTOM = ["RST", "T0", "T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "ACT", "GND_4"]
U2 = {"src": U2_SRC, "tol": 0.15, "size": (50.8, 22.86), "hole_tol": 0.2,
      "pads": [(n, n, 7.62 + 2.54 * k, 1.27, None, True) for k, n in enumerate(U2_TOP)]
      + [(n, n, 7.62 + 2.54 * k, 21.59, None, True) for k, n in enumerate(U2_BOTTOM)],
      "holes": [(2.16, 2.16), (48.64, 2.16), (2.16, 20.70), (48.64, 20.70)]}
U2_HOLES = ["H5", "H6", "H7", "H8"]

# ------------------------------------------------------------------------------------------------- rows of connectors
# ref: (pins, pitch, source).  Which hole is pin 1 is our own choice in decisions.md; Wuerth and JST number theirs too, see WUERTH_1.
ROWS = {
    "J4": (4, 3.81, "Wuerth WR-TBL 322 p1 (3-pin sheet https://www.we-online.com/components/products/datasheet/691322310003.pdf; the 4-pin sheet was not read)"),
    "J5": (3, 3.81, "Wuerth 691322310003 p1 (https://www.we-online.com/components/products/datasheet/691322310003.pdf)"),
    "J6": (3, 3.81, "Wuerth 691322310003 p1 (https://www.we-online.com/components/products/datasheet/691322310003.pdf)"),
    "J11": (2, 3.81, "Wuerth 691322310002 p1 (https://www.we-online.com/components/products/datasheet/691322310002.pdf)"),
    "J10": (2, 5.08, "Phoenix 1715721: the maker's page refused access; pitch and poles from B.5 design/parts_mechanical.md 6b and KiCad's MKDS-1,5-2-5.08 footprint"),
    "J8": (2, 2.50, "JST XH p2 (https://www.jst-mfg.com/product/pdf/eng/eXH.pdf)"),
    "J9": (10, 2.54, "b6/design/decisions.md 9.2 (1x10, 2.54 mm)"),
}
WUERTH_1 = ("J4", "J5", "J6")      # on Wuerth's PCB layout hole 1 is at the LEFT with the opening toward the reader

# --------------------------------------------------------------------------------------------------- two-pad parts
# The band, the flat of an LED and the stripe of an electrolytic, with where each datasheet says what they mean.
DIODE_SRC = {"SB560": S + "ds/sb560.txt (colour band denotes the cathode)", "1N5819": S + "ds/1n5819.txt (polarity band is the cathode)",
             "BAT85": S + "ds/bat85.txt (band is the cathode)", "1N4148": S + "b6ds2/d1n4148/v.pdf (band is the cathode)",
             "LED": "no LED datasheet in b6/design/sources: the usual flat / short lead = cathode is taken"}
CATHODE_NAMES = {"1", "K", "C", "CATHODE"}
ANODE_NAMES = {"2", "A", "ANODE"}
PLUS_NAMES = {"1", "+", "P", "POS"}
MINUS_NAMES = {"2", "-", "N", "NEG"}
MFR_SPACING = (4.4, 5.8, S + "ds/mfr.txt (Bourns MF-R185 and MF-R300: lead spacing 5.1 +/- 0.7)")
RADIAL_FUSES = ["F1", "F3", "F4"]

# ----------------------------------------------------------------------------------------------------- Mega headers
# KiCad template pin function -> our netlist key, per header reference in OUR netlist.
TEMPLATE = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/template/Arduino_Mega/Arduino_Mega.kicad_pcb"
HEADERS = ["J13", "J14", "J15", "J16", "J17", "J18", "J19"]


def mega_pins():
    """(header, key, mega x, mega y) for all 86 pins, y UP from the Mega's lower-left corner.

    Numbers from b6/design/FACTS.md section 5; check_board.py compares every one with KiCad's own template at run time."""
    out = []
    for k, n in enumerate(["SCL", "SDA", "AREF", "GND", "D13", "D12", "D11", "D10", "D9", "D8"]):
        out.append(("J13", n, 18.796 + 2.54 * k, 50.80))
    for k in range(8):
        out.append(("J14", "D%d" % (7 - k), 45.72 + 2.54 * k, 50.80))
        out.append(("J15", "D%d" % (14 + k), 68.58 + 2.54 * k, 50.80))
        out.append(("J17", "A%d" % k, 50.80 + 2.54 * k, 2.54))
        out.append(("J18", "A%d" % (8 + k), 73.66 + 2.54 * k, 2.54))
    for k, n in enumerate(["NC", "IOREF", "RESET", "3V3", "5V", "GND_6", "GND_7", "VIN"]):
        out.append(("J16", n, 27.94 + 2.54 * k, 2.54))
    out += [("J19", "5V_1", 93.98, 50.80), ("J19", "5V_2", 96.52, 50.80)]
    for n in range(22, 54):
        out.append(("J19", "D%d" % n, 93.98 if n % 2 == 0 else 96.52, 50.80 - 2.54 * (1 + (n - 22) // 2)))
    out += [("J19", "GND_35", 93.98, 7.62), ("J19", "GND_36", 96.52, 7.62)]
    return out


LEFT_EDGE = 12.5                 # decisions.md 10 [pick] and STEP2_BRIEF "The board frame"
MEGA_HOLES = {"H9": (66.04, 7.62), "H10": (66.04, 35.56), "H11": (90.17, 50.80), "H12": (96.52, 2.54)}   # decisions.md 9.3
ICSP_RECT = (62.36, 24.13, 67.44, 31.75)      # the one ICSP outline KiCad's template draws (User.Drawings), Mega x0, y0, x1, y1

# ------------------------------------------------------------------------------------------------ assembly classes
# decisions.md 15b: the board maker reflows these; every other electrical part is through-hole (hand-soldered by the owner)
SMD = set("U7 U8 U9 U10 U11 Q1 Q2 Q3 Q4 Q5 Q6 Q7 Q8 D1 D2 D3 C1 C2 C3 C9 C10 C11 C12 C13 C14 C18 C19 C20 C21 C23 C24 C25 C26 "
          "C27 C28 C29 C30 C31 C32 C33 C35 R1 R2 R6 R7 R12 R13 D16 D17 D18 R16 "
          # rev 3.5: 26 more resistors are 0805 (R11 R24-R26 R31-R34 R42 stay axial; D16-D18 SOD-123 and R16 1206 since decisions 17.5)
          "R3 R4 R5 R8 R9 R10 R14 R15 R17 R18 R19 R20 R21 R22 R23 R27 R28 R29 R30 R35 R36 R37 R38 R39 R40 R41".split())
EITHER = set(["JP1", "NT1", "NT2", "F2"] + ["TP%d" % i for i in range(1, 12)])     # no class stated for these
