#!/usr/bin/env python3
"""MagicMillipod carrier board, revision B.5: PART PLACEMENT (mechanical layout, no routing).

Run (Python 3 standard library only):

    python3 -I design/placement.py           writes placement.json and placement.svg
    python3 -I design/placement.py --png     also renders placement.png (macOS qlmanage)

What this file is
-----------------
1. A small footprint library. Every number in a footprint is taken from
   design/parts_mechanical.md (the section is named in each footprint's "source").
   Where that file has no figure, or marks it NOT CONFIRMED, the footprint uses a
   conservative value and says so ("confirmed": false plus a note).
2. The placement table: where each footprint's origin sits on the board and how it is turned.
3. Writers for placement.json (the data the case and the board are built from) and
   placement.svg (the drawing, with a ratsnest taken from design/netlist.json).

Coordinates
-----------
Millimetres. Origin = the board's top-left corner seen from the component (top) side.
x runs to the right (0 to 150), y runs DOWN (0 to 100).
Rotation is in degrees, counter-clockwise positive as seen on screen. Only 0, 90, 180
and 270 are used. A footprint's local frame has the same handedness as the board
(x right, y down); "rot0" in each footprint says what rotation 0 looks like.

    board_x = origin_x + lx*cos(r) + ly*sin(r)
    board_y = origin_y - lx*sin(r) + ly*cos(r)

Heights are measured upward from the board's TOP surface.

"confirmed" on a part is strict: it is true only if the pin positions, the body outline
AND the height all come from design/parts_mechanical.md without a NOT CONFIRMED mark
(or the part is a plain copper feature of the board). "confirmed_detail" says which of
the three is the unconfirmed one, and "note" says what to check.
"""

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NETLIST_PATH = os.path.join(HERE, "netlist.json")
JSON_PATH = os.path.join(HERE, "placement.json")
SVG_PATH = os.path.join(HERE, "placement.svg")
PNG_PATH = os.path.join(HERE, "placement.png")

REVISION = "B.5"
GRID = 0.635            # 25 mil
MODULE_GRID = 2.54      # module sockets
MODULE_GRID_ORIGIN = (0.635, 0.0)

BOARD_W = 150.0
BOARD_H = 100.0
BOARD_T = 1.6
BOARD_R = 2.0

PM = "parts_mechanical.md section "


def r4(v):
    v = round(float(v), 4)
    return 0.0 if v == 0 else v


# --------------------------------------------------------------------------------------
# geometry
# --------------------------------------------------------------------------------------

def xf(lx, ly, ox, oy, rot):
    """Local footprint point -> board point (see the module docstring)."""
    rot %= 360
    if rot == 0:
        dx, dy = lx, ly
    elif rot == 90:
        dx, dy = ly, -lx
    elif rot == 180:
        dx, dy = -lx, -ly
    elif rot == 270:
        dx, dy = -ly, lx
    else:
        raise ValueError("only 0, 90, 180, 270 are used: %r" % rot)
    return ox + dx, oy + dy


def xf_size(w, h, rot):
    return (h, w) if rot % 180 == 90 else (w, h)


def xf_dir(dx, dy, rot):
    x, y = xf(dx, dy, 0.0, 0.0, rot)
    return x, y


def dir_name(dx, dy):
    if abs(dx) > abs(dy):
        return "E" if dx > 0 else "W"
    return "S" if dy > 0 else "N"


def RECT(x0, y0, x1, y1):
    return ("rect", min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def CIRC(cx, cy, r):
    return ("circle", cx, cy, r)


def xf_shape(shape, ox, oy, rot):
    if shape[0] == "rect":
        ax, ay = xf(shape[1], shape[2], ox, oy, rot)
        bx, by = xf(shape[3], shape[4], ox, oy, rot)
        return {"type": "rect", "x0": r4(min(ax, bx)), "y0": r4(min(ay, by)),
                "x1": r4(max(ax, bx)), "y1": r4(max(ay, by))}
    cx, cy = xf(shape[1], shape[2], ox, oy, rot)
    return {"type": "circle", "cx": r4(cx), "cy": r4(cy), "r": r4(shape[3])}


def shape_outline(s):
    if s["type"] == "rect":
        return [[s["x0"], s["y0"]], [s["x1"], s["y0"]], [s["x1"], s["y1"]], [s["x0"], s["y1"]]]
    n = 24
    return [[r4(s["cx"] + s["r"] * math.cos(2 * math.pi * i / n)),
             r4(s["cy"] + s["r"] * math.sin(2 * math.pi * i / n))] for i in range(n)]


# --------------------------------------------------------------------------------------
# footprints
# --------------------------------------------------------------------------------------

def PIN(name, x, y, drill, pad, size=None, slot=None, pin1=False, number=None):
    return {"name": str(name), "x": x, "y": y, "drill": drill, "pad": pad,
            "size": size, "slot": slot, "pin1": pin1, "number": number}


def FP(family, rot0, origin_is, body, height, pins, source, conf, note="", **extra):
    return {"family": family, "rot0": rot0, "origin_is": origin_is, "body": body,
            "height": height, "pins": pins, "source": source, "conf": conf,
            "note": note, "extra": extra}


def CONF(pins=True, outline=True, height=True):
    return {"pins": pins, "outline": outline, "height": height}


PICO_NAMES = {
    1: "GP0", 2: "GP1", 3: "GND_3", 4: "GP2", 5: "GP3", 6: "GP4", 7: "GP5", 8: "GND_8",
    9: "GP6", 10: "GP7", 11: "GP8", 12: "GP9", 13: "GND_13", 14: "GP10", 15: "GP11",
    16: "GP12", 17: "GP13", 18: "GND_18", 19: "GP14", 20: "GP15",
    21: "GP16", 22: "GP17", 23: "GND_23", 24: "GP18", 25: "GP19", 26: "GP20", 27: "GP21",
    28: "GND_28", 29: "GP22", 30: "RUN", 31: "GP26", 32: "GP27", 33: "AGND", 34: "GP28",
    35: "ADC_VREF", 36: "3V3", 37: "3V3_EN", 38: "GND_38", 39: "VSYS", 40: "VBUS",
}


def fp_pico():
    """Raspberry Pi Pico / Pico 2 in two 1x20 socket strips (parts_mechanical.md 1 and 6-L)."""
    pins = []
    for n in range(1, 21):                       # left column, top to bottom
        pins.append(PIN(PICO_NAMES[n], 0.0, 2.54 * (n - 1), 1.0, 1.7, pin1=(n == 1), number=n))
    for m in range(21, 41):                      # right column, pin 40 at the top
        pins.append(PIN(PICO_NAMES[m], 17.78, 2.54 * (40 - m), 1.0, 1.7, number=m))
    # Pico PCB: 21 x 51, pin rows 1.61 in from the long edges, pin 1 1.37 from the USB edge.
    # The 20-way socket strip is 51.3 long (0.15 longer than the Pico at each end).
    body = RECT(-1.61, -1.52, 19.39, 49.78)
    return FP(
        "pico", "USB connector at the top (north), pin 1 (GP0) at the top-left, exactly as on the "
        "Pico datasheet drawing. Placed at rotation 90, which points the USB connector west.",
        "pin 1 (GP0)", body, 16.0, pins, PM + "1 and 6-L",
        CONF(height=False),
        "Pin positions and outline are from the Raspberry Pi drawing. HEIGHT is an estimate: the "
        "Pico's top surface is 12.04 mm up (8.5 socket + 2.54 pin-strip body + 1.0 board, derived); "
        "the tallest part on it is not on any drawing, 16 mm is allowed. Measure the plugged-in "
        "height, and the height of the USB connector's centre above the carrier.",
        usb={"centre": (8.89, -2.67), "dir": (0.0, -1.0), "width": 8.0, "pcb_edge": -1.37,
             "overhang_nominal": 1.3, "overhang_range": (1.3, 1.3),
             "pcb_top_z": 12.04, "centre_z": 13.44},
        module_pcb=RECT(-1.61, -1.37, 19.39, 49.63), underside_clearance=11.04)


def fp_audiofx():
    """Adafruit Audio FX Mini 16MB (product 2341) in two 1x11 socket strips (section 2)."""
    top = ["VIN", "GND_1", "BUS", "TX", "RX", "UG", "CS", "GND_2", "R", "L", "GND_3"]
    bot = ["RST", "T0", "T1", "T2", "T3", "T4", "T5", "T6", "T7", "ACT", "GND_4"]
    pins = []
    for i, n in enumerate(top):
        pins.append(PIN(n, 2.54 * i, 0.0, 1.0, 1.7, pin1=(i == 0), number="top %d" % (i + 1)))
    for i, n in enumerate(bot):
        pins.append(PIN(n, 2.54 * i, 20.32, 1.0, 1.7, number="bottom %d" % (i + 1)))
    # Board 38.1 x 22.86; rows 1.27 in from the long edges; first pin 7.239 from the USB edge.
    body = RECT(-7.239, -1.27, 30.861, 21.59)
    return FP(
        "audiofx_mini", "micro-USB connector at the left (west); the row Vin, Gnd, BUS, TX, RX, UG, "
        "CS, Gnd, R, L, Gnd along the top (north); the row Rst, 0..7, Act, G along the bottom.",
        "top-row position 1 (Vin)", body, 16.0, pins, PM + "2",
        CONF(height=False),
        "Pin order and outline are from Adafruit's board file, fab print and photo. NOT CONFIRMED: "
        "the board's thickness (1.6 assumed), so its height in the sockets (16 mm allowed), and how "
        "far the USB connector sticks out past the board edge (0 to 0.5 mm; 0.25 used). Measure the "
        "USB overhang and the height of the USB connector's centre above the carrier.",
        usb={"centre": (-7.239 - 0.25, 10.16), "dir": (-1.0, 0.0), "width": 8.0, "pcb_edge": -7.239,
             "overhang_nominal": 0.25, "overhang_range": (0.0, 0.5),
             "pcb_top_z": 12.64, "centre_z": 13.74},
        module_pcb=RECT(-7.239, -1.27, 30.861, 21.59), underside_clearance=11.04)


def fp_u3():
    """Five holes that take the Murata OKI-78SR (3 pins) or the Pololu D24V22F5 (5 pins)."""
    names = ["PG", "EN", "VIN", "GND", "VOUT"]
    pins = [PIN(n, 2.54 * i, 0.0, 1.1, 1.8, pin1=(i == 0)) for i, n in enumerate(names)]
    # Murata keep-out: 10.9 wide centred on GND, 3.7 on the front (near) side, 5.6 behind.
    # Pololu lying flat on straight pins: 1.27 left of PG to 16.51 right of it, 1.27 on the
    # near side to 16.51 on the far side. The outline is the box round both.
    body = RECT(-1.27, -16.51, 16.51, 3.7)
    return FP(
        "regulator_row", "the five holes in a row reading PG, EN, VIN, GND, VOUT from left to "
        "right; the Murata's front (label and inductor) faces the bottom of the page (south); the "
        "Pololu, lying flat with its parts up, reaches up the page (north).",
        "the PG hole", body, 25.0, pins, PM + "3 and 4", CONF(),
        "Outline is the box round BOTH regulators (Murata 10.9 x 9.3 keep-out, Pololu 17.8 x 17.8 "
        "flat). Height 25.0 is the worst case, the Murata (16.5) in an 8.5 mm socket strip; the "
        "Pololu flat on pins is about 9.6.",
        murata_body=RECT(7.62 - 5.45, -5.6, 7.62 + 5.45, 3.7),
        pololu_body=RECT(-1.27, -16.51, 16.51, 1.27))


def fp_screw_terminal(n, pin1_left=True):
    """Phoenix MKDS 1,5/n-5,08 (section 6b). Row 4.6 mm behind the wire-entry face."""
    pins = []
    for i in range(n):
        name = (i + 1) if pin1_left else (n - i)
        pins.append(PIN(name, 5.08 * i, 0.0, 1.3, 2.5, pin1=(name == 1)))
    # Body depth 9.8: 4.6 to the wire-entry face, 5.2 to the back. Which face the 4.6 is
    # measured from is read off the drawing's shapes, not a label, so the outline allows
    # 5.2 on BOTH sides.
    body = RECT(-2.54, -5.2, 5.08 * (n - 1) + 2.54, 5.2)
    conf = CONF() if n == 2 else CONF(outline=False)
    note = ("Outline allows 5.2 mm on both sides of the pin row (the drawing does not label which "
            "face the 4.6 mm is measured from); the wire-entry face is taken as 4.6 mm from the row.")
    if n != 2:
        note += (" The %d-way block's width (%.2f) is worked out from the 2-way drawing's formula, "
                 "its own datasheet was not read: check the part." % (n, 5.08 * n))
    return FP(
        "screw_terminal_5.08",
        "wire-entry face toward the bottom of the page (south), screws on top, "
        + ("pin 1 at the left." if pin1_left else
           "pin 1 at the RIGHT (numbering reversed on purpose, see the part's note)."),
        "the left-hand pin", body, 13.8, pins, PM + "6b", conf, note,
        entry={"dir": (0.0, 1.0), "face": 4.6, "face_worst": 5.2,
               "x0": -2.54, "x1": 5.08 * (n - 1) + 2.54, "z": (2.3, 5.1)})


def fp_pluggable(n):
    """Wurth WR-TBL 3.81 mm horizontal header, series 322 (section 6c)."""
    pins = [PIN(i + 1, 3.81 * i, 0.0, 1.4, 2.4, pin1=(i == 0)) for i in range(n)]
    body = RECT(-2.5, -1.2, 3.81 * (n - 1) + 2.5, 8.0)
    conf = CONF() if n in (3, 4) else CONF(outline=False)
    note = ("Header only. The mating plug sticks out 9.0 mm past the open face and is taken as "
            "12.5 mm tall (estimate) and %.2f mm wide." % (3.81 * n))
    if n not in (3, 4):
        note += (" Only the 3-way and 4-way headers were read; this %d-way body length (%.2f) is "
                 "derived as first-to-last pin plus 2 x 2.5: check the part." % (n, 3.81 * (n - 1) + 5.0))
    return FP(
        "pluggable_3.81", "open (mating) face toward the bottom of the page (south), pin 1 at the left.",
        "pin 1", body, 7.2, pins, PM + "6c", conf, note,
        mating={"dir": (0.0, 1.0), "face": 8.0, "x0": -2.5, "x1": 3.81 * (n - 1) + 2.5,
                "plug_width": 3.81 * n, "plug_top_z": 12.5, "plug_protrusion": 9.0})


def fp_xh(n):
    """JST B2B-XH-A / B3B-XH-A top-entry header, 2.50 mm pitch (section 6d)."""
    pins = [PIN(i + 1, -2.5 * i, 0.0, 1.0, 1.7, pin1=(i == 0)) for i in range(n)]
    # Body 5.75 deep: 2.35 on the slotted side, 3.4 on the other. Which side is the slotted
    # one is derived, not labelled, so the outline allows 3.4 on both sides.
    body = RECT(-2.5 * (n - 1) - 2.45, -3.4, 2.45, 3.4)
    return FP(
        "jst_xh_2.50", "the slotted face (the one with the JST lettering) toward the bottom of the "
        "page (south); No. 1 circuit is the right-hand (east) pin.",
        "pin 1 (No. 1 circuit)", body, 7.0, pins, PM + "6d", CONF(outline=False),
        "Pitch, length and pin 1 are from the JST catalogue. Which long face sits 2.35 mm from the "
        "pin row is derived, not labelled, so the outline is drawn 3.4 mm on both sides. Check on a "
        "real header which way round the slotted face goes. 9.8 mm tall with its plug in.",
        mated_height=9.8, slot={"dir": (0.0, 1.0)})


def fp_barrel(part="694106301002", centre_pin=2.0):
    """Wurth right-angle DC jack, 5.5 mm sleeve: 694106301002 (2.0 mm pin, J1) or 694108301002
    (2.5 mm pin, J7). Section 6a and 6a-2: the two share every body and hole dimension."""
    pins = [
        PIN(1, 0.0, -13.5, 0.7, 4.2, size=(4.2, 1.7), slot=(3.2, 0.7), pin1=True),
        PIN(2, 0.0, -7.7, 0.7, 3.8, size=(3.8, 1.7), slot=(2.8, 0.7)),
        PIN(3, 4.8, -10.55, 0.7, 3.8, size=(1.7, 3.8), slot=(0.7, 2.8)),
    ]
    # Body 9 wide x 14.5 deep; "allow 5.5 mm each side"; terminal 3's pad reaches 5.65.
    body = RECT(-5.5, -14.5, 5.65, 0.0)
    section = "6a" if part == "694106301002" else "6a-2"
    return FP(
        "barrel_jack", "plug-entry face toward the bottom of the page (south), on the line y = 0; "
        "terminal 3 (the switch contact) on the right.",
        "the centre of the plug-entry face", body, 11.0, pins, PM + section, CONF(pins=False),
        "Footprint is the Wurth %s (5.5 x %.1f mm, three plated slots). NOT CONFIRMED: that terminal 2 is "
        "the sleeve (it rests on the datasheet's circuit diagram): check with a meter that pin 2 "
        "reaches the plug's outer sleeve with a plug IN. The CUI PJ-102AH was not read and may not fit. "
        "Placed with its front face flush with the board edge (overhang is not on the drawing)."
        % (part, centre_pin),
        mating={"dir": (0.0, 1.0), "face": 0.0, "x0": -4.5, "x1": 4.5, "axis_z": 6.4,
                "plug_diameter": 11.0, "centre_pin": centre_pin, "part": "Wurth " + part})


def fp_to220():
    """TO-220 standing upright: IRF4905 and IRLZ44N (section 6e)."""
    pins = [PIN("G", 0.0, 0.0, 1.3, 2.8, size=(1.9, 2.8), pin1=True),
            PIN("D", 2.54, 0.0, 1.3, 2.8, size=(1.9, 2.8)),
            PIN("S", 5.08, 0.0, 1.3, 2.8, size=(1.9, 2.8))]
    # 10.7 wide centred on the drain; lead row 2.0 to 2.9 from the tab's back face; 4.9 deep.
    body = RECT(2.54 - 5.35, -2.9, 2.54 + 5.35, 2.8)
    return FP(
        "to220_upright", "printed plastic face toward the bottom of the page (south), metal tab "
        "at the back (north); pins read G, D, S from left to right.",
        "the gate pin", body, 21.0, pins, PM + "6e", CONF(height=False),
        "Pin order and outline from the Infineon datasheets. Height depends on how far the leads are "
        "pushed in (17.8 to 20.6 derived); 21 allowed. The tab is the DRAIN.",
        tab={"x0": 2.54 - 5.35, "x1": 2.54 + 5.35, "y": -2.9, "dir": (0.0, -1.0)})


def fp_dip14():
    """DIP-14 socket (Assmann A 14-LC-TT) with a 74AHCT125 in it (sections 6f, 6j)."""
    pins = []
    for i in range(1, 8):
        pins.append(PIN(i, 0.0, 2.54 * (i - 1), 1.0, 1.6, pin1=(i == 1)))
    for i in range(8, 15):
        pins.append(PIN(i, 7.62, 2.54 * (14 - i), 1.0, 1.6))
    # Socket 17.78 x 10.16; the chip may overhang each end by 0.95.
    body = RECT(-1.27, -1.27 - 0.955, 8.89, 16.51 + 0.955)
    return FP(
        "dip14_socket", "notch (pin-1 end) at the top (north); pins 1 to 7 down the left side, "
        "pins 8 to 14 up the right side.",
        "pin 1", body, 10.2, pins, PM + "6f and 6j", CONF(height=False),
        "Socket outline plus 0.95 mm at each end for the longest chip body. Height 10.2 is a derived "
        "upper bound (socket 5.10 + chip 5.08).")


def fp_tact():
    """Omron B3F-1000 6 x 6 mm tactile switch (section 6f)."""
    pins = [PIN(1, 0.0, 0.0, 1.0, 1.8, pin1=True), PIN(1, 6.5, 0.0, 1.0, 1.8),
            PIN(2, 0.0, 4.5, 1.0, 1.8), PIN(2, 6.5, 4.5, 1.0, 1.8)]
    body = RECT(-0.9, -0.75, 7.4, 5.25)
    return FP(
        "tact_6x6", "the two holes named 1 along the top (north), 6.5 mm apart; the two holes "
        "named 2 along the bottom, 4.5 mm below. Holes with the same name are joined inside the "
        "switch; pressing joins 1 to 2.",
        "the top-left hole", body, 4.5, pins, PM + "6f", CONF(),
        "Four holes on a 6.5 x 4.5 rectangle; the netlist's two pin names each get two holes.")


def fp_dipsw4():
    """Wurth 418117270904 4-position DIP switch (section 6f)."""
    pins = []
    for i in range(4):
        pins.append(PIN("%dA" % (i + 1), 2.54 * i, 0.0, 0.8, 1.5, pin1=(i == 0)))
    for i in range(4):
        pins.append(PIN("%dB" % (i + 1), 2.54 * i, -7.62, 0.8, 1.5))
    body = RECT(3.81 - 5.58, -3.81 - 4.95, 3.81 + 5.58, -3.81 + 4.95)
    return FP(
        "dip_switch_4", "positions 1 to 4 from left to right; row A (to the Pico) along the bottom "
        "(south), row B (to ground) along the top. Each position joins the A and B holes opposite "
        "each other.",
        "hole 1A", body, 7.0, pins, PM + "6f", CONF(),
        "Same hole pattern as a DIP-8 chip. Fit it with the ON marking toward row B.")


def fp_cap_radial(dia, pitch, height, drill, pad, source, conf, note):
    pins = [PIN("+", 0.0, 0.0, drill, pad, pin1=True), PIN("-", pitch, 0.0, drill, pad)]
    return FP("cap_radial", "the + lead at the origin, the - lead to the right (east).",
              "the + lead", CIRC(pitch / 2.0, 0.0, dia / 2.0), height, pins, source, conf, note)


def fp_c1():
    return fp_cap_radial(10.5, 5.08, 17.5, 0.9, 1.8, PM + "6g", CONF(),
                         "470 uF 35 V, 10 x 16 can with tolerance (10.5 x 17.5); leads 5.0 +/-0.5, holes at 5.08.")


def fp_c2():
    return fp_cap_radial(10.5, 5.08, 17.5, 0.9, 1.8,
                         "not in parts_mechanical.md (470 uF 16 V is not in its table); size assumed",
                         CONF(False, False, False),
                         "470 uF 16 V general-purpose: no size in parts_mechanical.md. Drawn as the largest "
                         "likely can (10 x 16 with tolerance, leads 5.0). An 8 mm can with 3.5 mm leads also "
                         "fits with the leads spread. Check the chosen part: diameter up to 10.5, lead spacing.")


def fp_c5():
    return fp_cap_radial(6.8, 2.54, 12.5, 0.9, 1.6,
                         "not in parts_mechanical.md (22 uF 50 V); size assumed",
                         CONF(False, False, False),
                         "22 uF 50 V: no size in parts_mechanical.md. Drawn as a 6.3 x 11 can with tolerance "
                         "(6.8 x 12.5), holes 2.54 apart (takes 2.0 or 2.5 mm leads). Check the chosen part.")


def fp_ptc_f1():
    """Bourns MF-R300 (section 6h): 12.0 wide, 3.0 thick, leads 5.1 +/-0.7."""
    pins = [PIN(1, 0.0, 0.0, 1.0, 2.0, pin1=True), PIN(2, 5.08, 0.0, 1.0, 2.0)]
    return FP("ptc_fuse", "the two leads on a horizontal line, lead 1 at the left; the disc stands on edge.",
              "lead 1", RECT(2.54 - 6.0, -1.5, 2.54 + 6.0, 1.5), 21.0, pins, PM + "6h",
              CONF(height=False),
              "Body and lead spacing from the Bourns drawing. Height: 18.3 body maximum plus 2.7 allowed "
              "for the kinked leads (the stand-off is not on the drawing).")


def fp_ptc_f2():
    """UV-supply fuse, 5 A hold placeholder: size not in parts_mechanical.md."""
    pins = [PIN(1, 0.0, 0.0, 1.2, 2.6, pin1=True), PIN(2, 5.08, 0.0, 1.2, 2.6),
            PIN(2, 10.16, 0.0, 1.2, 2.6)]
    return FP("ptc_fuse", "lead 1 at the left; TWO holes named 2, at 5.08 and at 10.16 mm to the "
              "right of it, joined in copper: use whichever suits the fuse's lead spacing.",
              "lead 1", RECT(-3.7, -2.0, 13.9, 2.0), 26.0, pins,
              "not in parts_mechanical.md (only the 3 A MF-R300 is); size assumed",
              CONF(False, False, False),
              "The 5 A fuse is a placeholder and has no drawing in parts_mechanical.md. Holes are given at "
              "5.08 and 10.16 mm from lead 1 so either a 5.1 mm or a 10.2 mm lead spacing fits; outline "
              "17.6 x 4.0 and height 26 are allowances for a larger disc. Check the chosen fuse, or fit a wire link.")


def fp_axial(family, spacing, body_len, body_dia, drill, pad, names, source, conf, note, rot0):
    pins = [PIN(names[0], 0.0, 0.0, drill, pad, pin1=True), PIN(names[1], spacing, 0.0, drill, pad)]
    half = max(body_dia, pad) / 2.0
    body = RECT(-pad / 2.0, -half, spacing + pad / 2.0, half)
    return FP(family, rot0, "the first lead", body, body_dia, pins, source, conf, note,
              body_len=body_len, body_dia=body_dia)


def fp_res():
    return fp_axial("resistor_axial", 10.16, 6.8, 2.5, 0.8, 1.8, ("1", "2"),
                    "placement brief: resistors lie flat on 10.16 mm pads; body size is not in "
                    "parts_mechanical.md", CONF(True, False, False),
                    "Standard 1/4 W axial resistor assumed (body up to 6.8 x 2.5 mm). Nothing to measure.",
                    "lying flat, lead 1 at the left, lead 2 10.16 mm to the right.")


def fp_do41():
    return fp_axial("diode_do41", 10.16, 5.2, 2.7, 1.1, 2.0, ("A", "K"), PM + "6i", CONF(),
                    "1N5819 in DO-41: body up to 5.2 x 2.7, leads up to 0.86. The band is the cathode (K).",
                    "lying flat, anode (A) at the left, cathode (K, banded end) 10.16 mm to the right.")


def fp_do201():
    return fp_axial("diode_do201ad", 15.24, 9.5, 5.3, 1.6, 2.6, ("A", "K"), PM + "6i", CONF(),
                    "SB560 in DO-201AD: body up to 9.5 x 5.3, leads up to 1.32. The band is the cathode (K).",
                    "lying flat, anode (A) at the left, cathode (K, banded end) 15.24 mm to the right.")


def fp_do35_zener():
    return fp_axial("diode_do35", 7.62, 3.9, 1.7, 0.8, 1.6, ("A", "K"), PM + "6i", CONF(),
                    "BZX55C12 in DO-35: body up to 3.9 x 1.7, leads up to 0.6. The band is the cathode (K).",
                    "lying flat, anode (A) at the left, cathode (K, banded end) 7.62 mm to the right.")


def fp_do35_bat85():
    return fp_axial("diode_do35", 7.62, 3.9, 1.7, 0.8, 1.6, ("A", "K"), PM + "6m", CONF(),
                    "BAT85 (Vishay BAT85S) in DO-35 glass: body up to 3.9 x 1.7, leads up to 0.6; same "
                    "footprint as the DO-35 zeners. The band is the cathode (K). NOT a DO-41 part.",
                    "lying flat, anode (A) at the left, cathode (K, banded end) 7.62 mm to the right.")


def fp_mlcc():
    pins = [PIN(1, 0.0, 0.0, 0.8, 1.6, pin1=True), PIN(2, 5.08, 0.0, 0.8, 1.6)]
    return FP("cap_ceramic", "lead 1 at the left, lead 2 5.08 mm to the right.", "lead 1",
              RECT(-0.8, -1.6, 5.88, 1.6), 6.0, pins,
              "not in parts_mechanical.md (100 nF 50 V ceramic); size assumed", CONF(False, False, False),
              "Radial ceramic disc/MLCC assumed: 5.08 mm leads, body up to 6.0 x 3.2, 6 mm tall. "
              "A 2.54 mm part fits with its leads spread. Nothing critical to measure.")


def fp_led():
    pins = [PIN("A", 0.0, 0.0, 0.9, 1.6, pin1=True), PIN("K", 2.54, 0.0, 0.9, 1.6)]
    return FP("led_5mm", "anode (A, the long lead) at the left, cathode (K, the flat side) 2.54 mm "
              "to the right.", "the anode", CIRC(1.27, 0.0, 2.95), 9.0, pins,
              "not in parts_mechanical.md (green LED); size assumed", CONF(False, False, False),
              "5 mm round LED assumed (5.9 mm flange, 2.54 mm leads, about 9 mm tall). A 3 mm LED also fits.")


def fp_tp():
    pins = [PIN(1, 0.0, 0.0, 1.0, 2.0, pin1=True)]
    return FP("test_point", "one plated hole; rotation has no effect.", "the hole", CIRC(0.0, 0.0, 1.0),
              6.0, pins, "board feature (plated hole for a probe or a wire loop); not a purchased part; "
              "decisions.md 2.1", CONF(),
              "1.0 mm hole, 2.0 mm pad. Height 6 allows for a wire loop; a bare hole is flat.")


def fp_jp3():
    pins = [PIN("A", 0.0, 0.0, 0.0, 1.5, size=(1.0, 1.5), pin1=True),
            PIN("C", 1.27, 0.0, 0.0, 1.5, size=(1.0, 1.5)),
            PIN("B", 2.54, 0.0, 0.0, 1.5, size=(1.0, 1.5))]
    return FP("solder_jumper_3", "three copper pads in a row: A at the left, C (common) in the "
              "middle, B at the right.", "pad A", RECT(-0.5, -0.75, 3.04, 0.75), 0.0, pins,
              "board feature (copper pads on the top side, no holes); decisions.md 2.3", CONF(),
              "Pads 1.0 x 1.5 mm at 1.27 mm pitch. As built: C bridged to B with solder.")


def fp_jp2():
    pins = [PIN(1, 0.0, 0.0, 0.0, 1.5, size=(1.0, 1.5), pin1=True),
            PIN(2, 1.27, 0.0, 0.0, 1.5, size=(1.0, 1.5))]
    return FP("solder_jumper_2", "two copper pads: 1 at the left, 2 at the right.", "pad 1",
              RECT(-0.5, -0.75, 1.77, 0.75), 0.0, pins,
              "board feature (copper pads on the top side, no holes); decisions.md 2.3", CONF(),
              "Pads 1.0 x 1.5 mm at 1.27 mm pitch. As built: open.")


def fp_header(n):
    """1 x n pin header, 2.54 mm (section 6-L pin strip). Pads only when not fitted."""
    pins = [PIN(i + 1, 2.54 * i, 0.0, 1.0, 1.7, pin1=(i == 0)) for i in range(n)]
    return FP("pin_header_2.54", "pin 1 at the left, the row running to the right (east).", "pin 1",
              RECT(-1.27, -1.27, 2.54 * (n - 1) + 1.27, 1.27), 0.0, pins, PM + "6-L", CONF(),
              "NOT fitted: holes only, height 0. A pin strip, if ever fitted, is 8.54 mm tall "
              "(2.54 body + 6.0 pin).", height_if_fitted=8.54)


# --------------------------------------------------------------------------------------
# the placement
# --------------------------------------------------------------------------------------

AMP = {
    # Parts Express 320-699, turned 180 degrees from its drawing: inputs EAST, terminals WEST.
    "length": 84.07, "width": 50.8,
    "hole_dx": 76.2, "hole_dy": 43.94, "hole_dia": 2.7,
    "x_holes_w": 67.945,           # H5/H7 x (107 x 0.635); moved 1.27 mm west after the case fit test
    "y_holes_n": 11.43,            # H5/H6 y (18 x 0.635)
    "standoff": 8.0,
    "overall_height": 24.13,       # product page, 0.95 in
    "pcb_thickness_assumed": 1.6,
}


# Pairs of parts that are mounted edge to edge as ONE part, so their KiCad courtyards overlap on
# purpose. tests/placement/test_placement.py allows a courtyard overlap only for a pair listed here
# (and only J2/J10 at all).
GANGED = [
    {"refs": ["J10", "J2"],
     "reason": "two 2-way 5.08 mm screw-terminal blocks of one series, mounted edge to edge as one "
               "4-way row (the 5.08 mm pitch runs on across the joint); each footprint's courtyard "
               "reaches 0.5 mm past its own end, so the two overlap by 1.00 mm at the joint",
     "courtyards_overlap_by": 1.0},
]


def amp_geometry(a=None):
    a = a or AMP
    mx = (a["length"] - a["hole_dx"]) / 2.0     # 3.935 (holes assumed centred)
    my = (a["width"] - a["hole_dy"]) / 2.0      # 3.43
    x0 = a["x_holes_w"] - mx
    y0 = a["y_holes_n"] - my
    x1 = x0 + a["length"]
    y1 = y0 + a["width"]
    holes = {
        "H5": (a["x_holes_w"], a["y_holes_n"]),
        "H6": (a["x_holes_w"] + a["hole_dx"], a["y_holes_n"]),
        "H7": (a["x_holes_w"], a["y_holes_n"] + a["hole_dy"]),
        "H8": (a["x_holes_w"] + a["hole_dx"], a["y_holes_n"] + a["hole_dy"]),
    }
    return x0, y0, x1, y1, holes


def placements():
    """ref, what, footprint, origin x, origin y, rotation, extra fields."""
    P = []

    def add(ref, what, f, x, y, rot, **kw):
        P.append((ref, what, f, x, y, rot, kw))

    # ---- modules, west edge -----------------------------------------------------------
    add("U2", "Adafruit Audio FX Mini 16MB sound board in two 1x11 sockets", fp_audiofx(),
        8.255, 10.16, 0, edge="W", label="SOUND USB", grid_pin="VIN")
    add("U1", "Raspberry Pi Pico in two 1x20 sockets", fp_pico(),
        3.175, 66.04, 90, edge="W", label="PICO USB", grid_pin="GP0")

    # ---- audio out, just east of the sound board ---------------------------------------
    add("R5", "1k mix resistor, left", fp_res(), 41.91, 6.35, 0)
    add("R6", "1k mix resistor, right", fp_res(), 41.91, 9.525, 0)
    add("JP3", "3-pad solder jumper, amp input B: stereo or mix", fp_jp3(), 43.18, 13.335, 0)
    add("JP1", "3-pad solder jumper, amp input A: stereo or mix", fp_jp3(), 49.53, 13.335, 0)
    add("J3", "JST-XH 3-pin, AMP IN", fp_xh(3), 50.76, 19.685, 0, label="AMP IN", grid_pin="2")
    add("J2", "screw terminal 2-pin 5.08, AMP PWR", fp_screw_terminal(2), 46.355, 31.75, 90,
        label="AMP PWR", ganged_with="J10",
        part_note="Pin 2 (GND) is the north screw, facing the amplifier's PWR- screw; pin 1 (+12V) faces PWR+.")
    add("J10", "screw terminal 2-pin 5.08, FROM AMP", fp_screw_terminal(2, pin1_left=False),
        46.355, 41.91, 90, label="FROM AMP", ganged_with="J2",
        part_note="Numbered the other way round from J2 on purpose: pin 1 (SPK_P) is the north screw, "
                  "facing the amplifier's R+ screw, and pin 2 (SPK_N) faces R-, so the two jumper wires "
                  "do not cross. A screw terminal has no pin-1 mark of its own.")
    add("JP2", "2-pad solder jumper, sound board ACT to GP20 (open)", fp_jp2(), 41.275, 20.955, 270,
        part_note="Stands in the pocket east of the sound board and north of J2: pad 1 (from the sound "
                  "board's ACT pin) north, pad 2 (to GP20) south.")

    # ---- between the sound board and the Pico ------------------------------------------
    add("D3", "1N5819, +5V to the Pico's VSYS", fp_do41(), 2.54, 33.655, 270)
    add("R22", "1k series, reset", fp_res(), 5.715, 44.45, 90)
    add("R19", "1k series, trigger 0", fp_res(), 8.89, 44.45, 90)
    add("R20", "1k series, trigger 1", fp_res(), 12.065, 44.45, 90)
    add("R21", "1k series, trigger 2", fp_res(), 15.24, 44.45, 90)
    add("R4", "10k pull-up, reset", fp_res(), 18.415, 44.45, 90)
    add("R1", "10k pull-up, trigger 0", fp_res(), 21.59, 44.45, 90)
    add("R2", "10k pull-up, trigger 1", fp_res(), 24.765, 44.45, 90)
    add("R3", "10k pull-up, trigger 2", fp_res(), 27.94, 44.45, 90)
    add("SW2", "DIP switch, 4 positions", fp_dipsw4(), 31.115, 35.56, 270,
        part_note="Turned a quarter turn clockwise from rotation 0: row A (to the Pico) is the WEST column, "
                  "row B (to ground) the EAST column, position 1 at the north end, and the ON marking "
                  "points east, toward J2/J10. Turned so that J2/J10 fit 1.27 mm further west.")

    # ---- staff button, east of the Pico ------------------------------------------------
    add("J8", "JST-XH 2-pin, STAFF BTN", fp_xh(2), 57.15, 54.57, 270, label="STAFF BTN", grid_pin="2",
        part_note="Turned half a turn in its own two holes (slotted face WEST, pin 1 at the SOUTH end), so "
                  "that the deep side of the header, and with it the footprint's courtyard, lies away "
                  "from the Pico.")
    add("R28", "2.2k series, staff-button plug", fp_res(), 62.865, 48.26, 270)
    add("D6", "BAT85 clamp, GP15 to 3V3", fp_do35_bat85(), 62.865, 60.96, 180)
    add("SW1", "6 mm tactile button (staff)", fp_tact(), 55.88, 64.135, 0)

    # ---- spare header, south of the Pico -----------------------------------------------
    add("J9", "pin header 1x10 SPARE (holes only, not fitted)", fp_header(10), 20.955, 71.12, 0,
        label="SPARE", fitted=False)

    # ---- 12 V input block, south-west --------------------------------------------------
    add("J1", "DC barrel jack 5.5 x 2.1, 12V IN", fp_barrel(), 0.0, 74.93, 270, edge="W",
        label="12V IN", off_grid="front face flush with the board edge; the slot positions are the maker's")
    add("F1", "resettable fuse 3 A (Bourns MF-R300)", fp_ptc_f1(), 17.145, 73.025, 270)
    add("Q1", "IRF4905 reverse-polarity guard, upright", fp_to220(), 27.305, 76.2, 180)
    add("D1", "12V zener across Q1's gate", fp_do35_zener(), 31.75, 74.295, 0)
    add("R23", "10k, Q1 gate to ground", fp_res(), 31.75, 77.47, 0)
    add("C1", "470 uF 35V, 12V rail", fp_c1(), 46.355, 77.47, 0)
    add("C5", "22 uF 50V at the regulator's input", fp_c5(), 14.605, 85.09, 180)
    add("U3", "5V regulator on five holes (Murata OKI-78SR or Pololu D24V22F5)", fp_u3(),
        24.13, 81.915, 270)
    add("J1B", "screw terminal 2-pin 5.08, 12V IN (alternative to J1)", fp_screw_terminal(2),
        11.43, 94.615, 0, edge="S", label="12V IN")
    add("C2", "470 uF 16V, 5V rail", fp_c2(), 46.99, 90.17, 270)
    add("R29", "470 ohm, 5V rail to ground (keeps a dead 5V rail low)", fp_res(), 42.545, 85.09, 0)
    add("TP1", "test point +12V", fp_tp(), 5.08, 88.9, 0, label="12V")
    add("TP2", "test point +5V", fp_tp(), 6.985, 85.09, 0, label="5V")
    add("TP4", "test point GND", fp_tp(), 3.175, 85.09, 0, label="GND")

    # ---- UV light switch, south centre --------------------------------------------------
    add("J7", "DC barrel jack 5.5 x 2.5 (Wurth 694108301002), UV OUT", fp_barrel("694108301002", 2.5),
        69.85, 100.0, 0, edge="S", label="UV OUT",
        off_grid="front face flush with the board edge; the slot positions are the maker's",
        part_note="UV OUT: centre pin = UV_LIGHT_P (switched-on +12V), sleeve = UV_LIGHT_N (the switched "
                  "minus from Q2, NOT ground). The 2.5 mm centre pin means the 12 V adapter's 2.1 mm plug "
                  "cannot be pushed into UV OUT by mistake.")
    add("F2", "resettable fuse, UV supply (5 A placeholder)", fp_ptc_f2(), 57.785, 95.25, 90,
        part_note="Stands north-south in the column W1 used to have (revision B.5): lead 1 (from VIN_RAW) at "
                  "the south end, where the 12V strip along the south edge arrives; the two holes named 2 "
                  "north of it, toward Q3.")
    add("Q3", "IRF4905 reverse guard for the UV supply, upright", fp_to220(), 63.5, 80.645, 0)
    add("D2", "12V zener across Q3's gate", fp_do35_zener(), 63.5, 75.565, 0)
    add("R24", "10k, Q3 gate to ground", fp_res(), 62.865, 72.39, 0)
    add("D4", "SB560 across the UV light", fp_do201(), 78.74, 86.36, 90)
    add("Q2", "IRLZ44N UV switch, upright, room for a clip-on heatsink", fp_to220(),
        85.725, 79.375, 0, heatsink_clear=8.0,
        part_note="Stays cool up to about 3 A of UV light; above that it needs a clip-on heatsink (its tab "
                  "reaches about 160 C at 5 A), so the 8 mm behind the tab is kept empty. Keep it 10 mm or "
                  "more from any case wall. The heatsink's own height is not known: allow 30 mm.")
    add("R18", "10k, Q2 gate to ground", fp_res(), 84.455, 84.455, 0)
    add("R13", "100 ohm, Q2 gate", fp_res(), 94.615, 87.63, 180)

    # ---- south-edge plugs ----------------------------------------------------------------
    add("J11", "pluggable terminal 2-pin 3.81, SPEAKER", fp_pluggable(2), 83.82, 91.44, 0,
        edge="S", label="SPEAKER")
    add("J4", "pluggable terminal 4-pin 3.81, BUTTON", fp_pluggable(4), 95.885, 91.44, 0,
        edge="S", label="BUTTON")
    add("J5", "pluggable terminal 3-pin 3.81, RING 1 FRONT", fp_pluggable(3), 115.57, 91.44, 0,
        edge="S", label="RING 1 FRONT")
    add("J6", "pluggable terminal 3-pin 3.81, RING 2 BACK", fp_pluggable(3), 131.445, 91.44, 0,
        edge="S", label="RING 2 BACK")

    # ---- visitor button network, above J4 -------------------------------------------------
    add("R12", "330 ohm, ring 3 data to J4", fp_res(), 99.695, 77.47, 270)
    add("R27", "2.2k, button pin to GP14", fp_res(), 104.14, 87.63, 90)
    add("R26", "10k pull-up on the button pin", fp_res(), 107.315, 87.63, 90)
    add("D5", "BAT85 clamp, GP14 to 3V3", fp_do35_bat85(), 102.87, 73.66, 0)
    add("C4", "100 nF on GP14", fp_mlcc(), 100.33, 69.85, 0)
    add("TP3", "test point +3V3", fp_tp(), 111.125, 80.01, 0, label="3V3")

    # ---- level shifter, south-east ---------------------------------------------------------
    add("R17", "4.7k pull-down, UV control", fp_res(), 106.68, 61.595, 180)
    add("R16", "4.7k pull-down, ring 3", fp_res(), 106.68, 64.77, 180)
    add("C3", "100 nF at U4", fp_mlcc(), 109.855, 62.865, 270)
    add("U4", "74AHCT125 in a DIP-14 socket", fp_dip14(), 114.3, 70.485, 90)
    add("R14", "4.7k pull-down, ring 1", fp_res(), 116.205, 73.66, 270)
    add("R10", "330 ohm, ring 1 data to J5", fp_res(), 119.38, 73.66, 270)
    add("R15", "4.7k pull-down, ring 2", fp_res(), 123.825, 73.66, 270)
    add("R11", "330 ohm, ring 2 data to J6", fp_res(), 127.0, 73.66, 270)
    add("LED1", "green power LED", fp_led(), 137.795, 66.04, 0)
    add("R25", "1k for LED1", fp_res(), 144.145, 72.39, 90)
    return P


HOLES = [
    ("H1", 4.0, 4.0, 3.2, 7.0, "board to case, M3"),
    ("H2", 146.0, 4.0, 3.2, 7.0, "board to case, M3"),
    ("H3", 4.0, 96.0, 3.2, 7.0, "board to case, M3"),
    ("H4", 146.0, 96.0, 3.2, 7.0, "board to case, M3"),
]

CHOICES = [
    "Amplifier set 8 mm in from the north edge (its outline is y 8.0 to 58.8) so that H2 keeps a real "
    "corner position (146, 4) with screwdriver access; no board-to-case hole had to leave its corner.",
    "Amplifier's east edge is 1.92 mm inside the board's east edge (moved 1.27 mm west after the case fit "
    "test, so that with the 1 mm tolerance on its outline it still cannot reach the case's east wall); its "
    "H5/H6/H7/H8 x positions are on the 0.635 grid.",
    "Standoffs 8 mm (M2.5): a stock length, leaves 5 mm of air between the amplifier's solder side and the "
    "carrier for cooling and for the audio cable to pass under, and nothing on the carrier stands under it anyway (only the edge of flat R28 reaches it).",
    "Sound board north, Pico south of it, both USB connectors on the west edge. The sound board's audio pins "
    "then sit at its east end, next to J3 and J2.",
    "Module sockets are on a 2.54 mm grid that starts at x = 0.635 (not 0): the USB-face rule fixes x. "
    "Pico pin 1 is at x = 3.175, which puts its USB face 0.5 mm inside the edge.",
    "J2 and J10 form one 4-way row 13.1 mm west of the amplifier's terminals, 4.1 mm north of being exactly "
    "opposite them (the Pico's end is in the way further south). J10 is numbered the other way round from J2 "
    "so the wires to R+ and R- do not cross. They moved 1.27 mm west with the amplifier, which keeps the wire "
    "room at 12.45 mm even if the wire-entry face is the far one (5.2 mm from the pin row).",
    "To make that room, SW2 is turned a quarter turn (row A west, row B east, position 1 north, ON toward "
    "the east). JP2 stands in the pocket east of the sound board, north of J2 (between the sound board "
    "and the Pico there is no room for its courtyard).",
    "U2's ground pin for the amp-ground point is GND_4 (bottom row, east end): 13.3 mm from J2 pin 2 and "
    "18.2 mm from J3 pin 2. The ground pin beside the L pin (GND_3) is 20.8 and 17.4 mm away.",
    "J1B is on the SOUTH edge at the south-west corner (not on the west edge, which is full), 9 mm from J1; "
    "its case opening is listed as optional.",
    "U3's outline is the box round both regulators (Pololu lying flat); with the Murata fitted the part of "
    "it east of x = 29.7 stays empty.",
    "J9 (spare header, not fitted) sits directly south of the Pico; Q1 is turned so its live tab faces away from J9.",
    "Revision B.5 (one 12 V supply for everything): W1 is gone. J7 is now a DC barrel jack (UV OUT, Wurth "
    "694108301002, 5.5 x 2.5 mm) on the south edge, face flush with the edge like J1, its plug axis at x = 69.85 "
    "(the old 4-pin terminal's centre was 67.95). To make room F2 moved from (61.595, 86.36) lying east-west to "
    "(57.785, 95.25) standing north-south in W1's old column, lead 1 south; it is the only part that moved. "
    "The 12V-input side reaches F2's lead 1 by a strip along the south edge from J1B.",
    "R29 lies flat between C1 and C2, its +5V lead 6.8 mm from C2's + lead.",
    "Screw terminals: wire-entry face taken as 4.6 mm from the pin row, outline drawn 5.2 mm both sides. "
    "On the south edge their pin row is at y = 94.615 so the face is inside the edge either way.",
    "Resistor pitch side by side is 3.175 mm (2.54 would leave less than 0.5 mm between bodies).",
    "D1, D2, D5 and D6 (all DO-35) are on 7.62 mm pads, D4 on 15.24 mm, as parts_mechanical.md says.",
    "F2 has two alternative holes for its second lead (5.08 and 10.16 mm) because the 5 A fuse is not chosen yet.",
    "Test points in the south-west corner: TP4 (GND) and TP2 (5V) side by side, TP1 (12V) below and between "
    "them; TP3 (3V3) beside R26.",
    "C5 sits 3.2 mm further west than before, 9.7 mm from the regulator's VIN pin (it was 6.6): with F1 clear "
    "of the Pico's courtyard there is no room for C5's courtyard between F1 and J1B.",
    "Nothing is placed under the amplifier, except that the flat resistor R28 (2.5 mm tall, 5 mm allowed) "
    "reaches 0.1 mm under its west edge in plan.",
    "Staff button: J8 stands beside the Pico's east end (slotted face west, pin 1 south, so its deep side "
    "is away from the Pico), 3.5 mm clear of the amplifier's west edge; the flat "
    "resistor R28 is the part next to the amplifier (its outline ends 0.1 mm under the amplifier's west edge); "
    "D6 lies between R28 and SW1.",
    "Parts taller than the amplifier's underside (8 mm) are kept at least 2.5 mm from its outline in plan "
    "(U4 2.8 mm, LED1 4.3 mm), because the outline's position relative to its holes is an assumption.",
    "Courtyards: every footprint's courtyard from the KiCad board (design/courtyards.json) is at least "
    "0.05 mm from every other; the one overlap is J2/J10, a ganged row, declared under 'ganged'. To get "
    "there these moved, 0.635 or 1.27 mm unless said: D3 north; R22, R19, R20, R21, R4, R1, R2, R3 west; "
    "SW2 north-west; J2, J10 and J3 north 1.27; JP2 to a new place; J8 turned round in its own holes; SW1 "
    "south-east; J9 south 1.27 and west; Q1 south 1.27; F1 south; C5 west 3.175; TP1 to a new place; "
    "Q2, R18 and R13 north. No edge connector, module, mounting hole or the amplifier moved.",
    "Case openings are sized for the plug at the nominal position. The case should widen each one by its "
    "tolerance_along_edge at both ends and by tolerance_z at top and bottom ('tolerance' is the larger of the two).",
]


def _edge_info(part_shape, feat, ox, oy, rot, kind):
    """Board-frame description of a mating / wire-entry face."""
    d = xf_dir(feat["dir"][0], feat["dir"][1], rot)
    side = dir_name(*d)
    out = {"side": side}
    if kind == "entry":
        lx0, lx1 = feat["x0"], feat["x1"]
        ax, ay = xf(lx0, feat["face"], ox, oy, rot)
        bx, by = xf(lx1, feat["face"], ox, oy, rot)
        wx, wy = xf(lx0, feat["face_worst"], ox, oy, rot)
        out["face"] = [[r4(ax), r4(ay)], [r4(bx), r4(by)]]
        out["face_coord"] = r4(ay if side in "NS" else ax)
        out["face_coord_worst"] = r4(wy if side in "NS" else wx)
        out["wire_z"] = list(feat["z"])
    else:
        lx0, lx1 = feat["x0"], feat["x1"]
        ax, ay = xf(lx0, feat["face"], ox, oy, rot)
        bx, by = xf(lx1, feat["face"], ox, oy, rot)
        out["face"] = [[r4(ax), r4(ay)], [r4(bx), r4(by)]]
        out["face_coord"] = r4(ay if side in "NS" else ax)
        for k in ("plug_width", "plug_top_z", "plug_protrusion", "axis_z", "plug_diameter", "centre_pin", "part"):
            if k in feat:
                out[k] = feat[k]
    return out


def build(table=None, holes=None, amp=None):
    """Return the whole placement as a plain dict (what goes into placement.json).

    table, holes and amp default to placements(), HOLES and AMP. tests/placement/mutants.py
    passes changed copies to see whether the checks notice."""
    parts = []
    keepouts = []
    for ref, what, f, ox, oy, rot, kw in (placements() if table is None else table):
        shape = xf_shape(f["body"], ox, oy, rot)
        pins = []
        for p in f["pins"]:
            x, y = xf(p["x"], p["y"], ox, oy, rot)
            q = {"name": p["name"], "x": r4(x), "y": r4(y), "drill": p["drill"], "pad": p["pad"]}
            if p["size"]:
                w, h = xf_size(p["size"][0], p["size"][1], rot)
                q["pad_shape"] = "rect"
                q["pad_size"] = [w, h]
            if p["slot"]:
                w, h = xf_size(p["slot"][0], p["slot"][1], rot)
                q["slot"] = [w, h]
            if p["pin1"]:
                q["pin1"] = True
            if p["number"] is not None:
                q["number"] = p["number"]
            pins.append(q)
        conf = f["conf"]
        d = {
            "ref": ref, "what": what, "family": f["family"],
            "x": r4(ox), "y": r4(oy), "rotation": rot,
            "origin_is": f["origin_is"], "rotation_0_means": f["rot0"],
            "outline": shape_outline(shape), "shape": shape,
            "height": f["height"],
            "confirmed": bool(conf["pins"] and conf["outline"] and conf["height"]),
            "confirmed_detail": dict(conf),
            "source": f["source"], "note": f["note"],
            "fitted": kw.get("fitted", True),
            "overhang": 0.0,
            "pins": pins,
        }
        if "part_note" in kw:
            d["note"] = (d["note"] + " " + kw["part_note"]).strip()
        for k in ("label", "edge", "ganged_with", "off_grid", "grid_pin"):
            if k in kw:
                d[k] = kw[k]
        ex = f["extra"]
        if "height_if_fitted" in ex:
            d["height_if_fitted"] = ex["height_if_fitted"]
        if "mated_height" in ex:
            d["mated_height"] = ex["mated_height"]
        if "slot" in ex:
            d["slotted_face"] = dir_name(*xf_dir(ex["slot"]["dir"][0], ex["slot"]["dir"][1], rot))
        if "usb" in ex:
            u = ex["usb"]
            dx, dy = xf_dir(u["dir"][0], u["dir"][1], rot)
            side = dir_name(dx, dy)
            cx, cy = xf(u["centre"][0], u["centre"][1], ox, oy, rot)
            m = xf_shape(ex["module_pcb"], ox, oy, rot)
            face = cx if side in "EW" else cy
            if side == "W":
                inside = face
                pcb_edge = m["x0"]
            elif side == "E":
                inside = BOARD_W - face
                pcb_edge = m["x1"]
            elif side == "N":
                inside = face
                pcb_edge = m["y0"]
            else:
                inside = BOARD_H - face
                pcb_edge = m["y1"]
            lo, hi = u["overhang_range"]
            d["usb"] = {
                "edge": side,
                "centre_along_edge": r4(cy if side in "EW" else cx),
                "width": u["width"],
                "face_coord": r4(face),
                "inside_board_edge": r4(inside),
                "inside_board_edge_range": [r4(inside - (hi - u["overhang_nominal"])),
                                            r4(inside + (u["overhang_nominal"] - lo))],
                "module_pcb_edge_coord": r4(pcb_edge),
                "overhang_past_module_pcb": u["overhang_nominal"],
                "module_pcb_top_z": u["pcb_top_z"],
                "connector_centre_z": u["centre_z"],
            }
            d["module_pcb"] = m
            d["underside_clearance"] = ex["underside_clearance"]
        if "entry" in ex:
            d["wire_entry"] = _edge_info(shape, ex["entry"], ox, oy, rot, "entry")
            if "edge" not in kw:
                # a terminal inside the board: keep the space in front of its wire holes low
                e = d["wire_entry"]
                (ax, ay), (bx, by) = e["face"]
                depth = 10.0
                dx, dy = xf_dir(0.0, 1.0, rot)
                rx0, rx1 = sorted([ax, bx, ax + dx * depth, bx + dx * depth])[0::3]
                ry0, ry1 = sorted([ay, by, ay + dy * depth, by + dy * depth])[0::3]
                keepouts.append({"owner": ref, "purpose": "room to bring wires into the screw terminal",
                                 "rect": [r4(rx0), r4(ry0), r4(rx1), r4(ry1)], "max_height": 3.0})
        if "mating" in ex:
            d["mating"] = _edge_info(shape, ex["mating"], ox, oy, rot, "mating")
        if "tab" in ex:
            t = ex["tab"]
            ax, ay = xf(t["x0"], t["y"], ox, oy, rot)
            bx, by = xf(t["x1"], t["y"], ox, oy, rot)
            dx, dy = xf_dir(t["dir"][0], t["dir"][1], rot)
            d["tab"] = {"side": dir_name(dx, dy), "face": [[r4(ax), r4(ay)], [r4(bx), r4(by)]],
                        "net_is": "drain"}
            if "heatsink_clear" in kw:
                c = kw["heatsink_clear"]
                xs = sorted([ax, bx, ax + dx * c, bx + dx * c])
                ys = sorted([ay, by, ay + dy * c, by + dy * c])
                keepouts.append({"owner": ref, "purpose": "clip-on heatsink behind the tab",
                                 "rect": [r4(xs[0]), r4(ys[0]), r4(xs[3]), r4(ys[3])], "max_height": 0.0,
                                 "heatsink_height_allow": 30.0, "heatsink_height_confirmed": False,
                                 "min_distance_to_case_wall": 10.0})
                d["heatsink_clear"] = c
        if "murata_body" in ex:
            d["murata_body"] = xf_shape(ex["murata_body"], ox, oy, rot)
            d["pololu_body"] = xf_shape(ex["pololu_body"], ox, oy, rot)
        parts.append(d)

    # ---- holes -------------------------------------------------------------------------
    a = amp or AMP
    ax0, ay0, ax1, ay1, aholes = amp_geometry(a)
    hole_list = holes if holes is not None else HOLES
    holes = []
    for ref, x, y, dia, clear, purpose in hole_list:
        holes.append({"ref": ref, "x": x, "y": y, "diameter": dia, "purpose": purpose,
                      "clear_diameter": clear, "plated": False})
    for ref in ("H5", "H6", "H7", "H8"):
        x, y = aholes[ref]
        holes.append({"ref": ref, "x": r4(x), "y": r4(y), "diameter": a["hole_dia"],
                      "purpose": "amplifier standoff, M2.5", "clear_diameter": 6.0, "plated": False})

    # ---- amplifier ---------------------------------------------------------------------
    top = a["standoff"] + a["overall_height"]
    # The drawing's distances are from ITS top edge with inputs left. Turned 180 degrees,
    # that edge is our SOUTH edge, so y = y_south - distance.
    def from_drawing_top(dist):
        return r4(ay1 - dist)
    shaft_axis_above_amp_pcb = 8.5          # unknown: 4 to 13 covers 9 mm and 16 mm pots
    shaft_z = a["standoff"] + a["pcb_thickness_assumed"] + shaft_axis_above_amp_pcb
    amplifier = {
        "what": "Parts Express 320-699 (TPA3116D2 2x50W with volume control), a ready-made board",
        "source": PM + "5",
        "rotation_note": "turned 180 degrees from its drawing: input edge (line-in, 3.5 mm jack, volume) "
                         "faces EAST, the six screw terminals face WEST",
        "outline": [[r4(ax0), r4(ay0)], [r4(ax1), r4(ay0)], [r4(ax1), r4(ay1)], [r4(ax0), r4(ay1)]],
        "shape": {"type": "rect", "x0": r4(ax0), "y0": r4(ay0), "x1": r4(ax1), "y1": r4(ay1)},
        "standoff_height": a["standoff"],
        "standoff_thread": "M2.5",
        "standoff_reason": "8 mm is a stock M2.5 standoff length; it leaves 5 mm of air under the amplifier's "
                           "solder joints for cooling and for a cable to pass, and allows parts up to 5 mm "
                           "under it (only the flat resistor R28, 2.5 mm tall, reaches 0.1 mm under "
                           "its west edge).",
        "max_part_height_under": a["standoff"] - 3.0,
        "pcb_thickness_assumed": a["pcb_thickness_assumed"],
        "overall_height_from_page": a["overall_height"],
        "top_height": r4(top),
        "top_height_note": "standoff + 24.13 (the product page's overall height, taken as measured from "
                           "the underside of the amplifier's board: an upper bound)",
        "holes": ["H5", "H6", "H7", "H8"],
        "hole_positions_note": "76.2 x 43.94 rectangle from the drawing; assumed centred on the 84.07 x 50.8 board",
        "outline_tolerance": 1.0,
        "outline_tolerance_note": "H5-H8 fix where the amplifier sits. Its outline is drawn as if the holes were "
                                  "centred in it; if they are not, the outline moves by up to about 1 mm. Keep 1 mm "
                                  "clear round the outline between 8 mm and the top height: it is %.2f mm inside "
                                  "the board's east edge (so it stays inside the board even with the tolerance) "
                                  "and 0.5 mm outside H2's 7 mm screwdriver column." % (BOARD_W - ax1),
        "terminals_face": a.get("terminals_face", "W"),
        "inputs_face": a.get("inputs_face", "E"),
        "terminal_edge_x": r4(ax0),
        "input_edge_x": r4(ax1),
        "east_edge_inside_board_by": r4(BOARD_W - ax1),
        "terminals": [
            {"name": "L+", "y": from_drawing_top(38.2)}, {"name": "L-", "y": from_drawing_top(33.1)},
            {"name": "PWR-", "y": from_drawing_top(28.0)}, {"name": "PWR+", "y": from_drawing_top(22.8)},
            {"name": "R+", "y": from_drawing_top(17.6)}, {"name": "R-", "y": from_drawing_top(12.5)},
        ],
        "terminals_note": "screw positions scaled from the drawing, about +/-1 mm; listed north to south",
        "line_in": {"x0": r4(ax1 - 6.7), "x1": r4(ax1 - 0.7), "y": from_drawing_top(25.4),
                    "pins_north_to_south": ["R+", "G", "L+"],
                    "note": "top-entry JST-XH 3-pin; J3 reaches it with the amplifier's own 30 cm cable"},
        "jack_3p5": {"edge": "E", "y": from_drawing_top(13.0), "width_along_edge": 12.0,
                     "note": "front face about flush with the amplifier's east edge; not used, no opening"},
        "shaft": {
            "edge": "E", "y": from_drawing_top(39.0), "z_above_board_top": r4(shaft_z),
            "diameter": 6.0, "protrusion": 14.0, "confirmed": False,
            "tolerance_y": 1.5, "tolerance_z": 5.0,
            "note": "y is scaled from the drawing (about +/-1 mm, plus the centred-holes assumption). "
                    "z is a guess: standoff 8 + board 1.6 (assumed) + shaft axis 8.5 above the amplifier's "
                    "board (pots run from about 4 to 13). Shaft 14 x 6 mm is from the product page; where "
                    "it starts relative to the board edge is not known. MEASURE on the real amplifier: "
                    "shaft centre from the board's long edge, shaft centre above the board, bushing diameter "
                    "and length, shaft tip to board edge."},
        "confirmed": False,
        "not_confirmed": [
            "mounting hole positions from the corners (assumed centred) and whether M3 passes (M2.5 used)",
            "every connector position along its edges (scaled, about +/-1 mm)",
            "volume shaft height, start and bushing size",
            "which part is tallest and the true top height",
            "the amplifier board's thickness",
        ],
    }

    # ---- case openings -----------------------------------------------------------------
    by = {p["ref"]: p for p in parts}
    openings = []

    def pin_mid(ref, axis):
        v = [q[axis] for q in by[ref]["pins"]]
        return r4((min(v) + max(v)) / 2.0)

    def plug_opening(ref):
        p = by[ref]
        n = len(p["pins"])
        body_len = 3.81 * (n - 1) + 5.0
        openings.append({
            "ref": ref, "label": p["label"], "edge": "S", "centre_along_edge": pin_mid(ref, "x"),
            "width": r4(body_len + 0.6), "z_bottom": 0.0, "z_top": 12.5,
            "confirmed": False, "tolerance": 0.5,
            "tolerance_along_edge": 0.3 if p["confirmed"] else 0.5, "tolerance_z": 0.5,
            "plug_allowed": "Wurth 691361300%03d-style plug, %.2f wide x 11.1 tall, standing 9.0 mm out "
                            "from the header" % (n, 3.81 * n),
            "note": "Wide enough for the header body (%.2f) plus 0.3 mm each side; the plug (%.2f) is "
                    "narrower. z_top 12.5 is the allowance for the plug's top (11.6 estimated). Position "
                    "along the edge is from the header drawing; not confirmed because the plug's height is "
                    "an estimate%s." % (body_len, 3.81 * n,
                                       "" if p["confirmed"] else " and this header's length is worked out, not read")})

    j1 = by["J1"]
    openings.append({
        "ref": "J1", "label": j1["label"], "edge": "W", "centre_along_edge": j1["y"],
        "width": 12.0, "z_bottom": 0.4, "z_top": 12.4, "confirmed": j1["confirmed"], "tolerance": 0.5,
        "tolerance_along_edge": 0.3, "tolerance_z": 0.5,
        "plug_allowed": "5.5 x 2.1 mm barrel plug with a body up to 11 mm across",
        "note": "Round is fine: 12 mm across, centred 6.4 mm above the board top (the plug's axis, "
                "+/-0.3 on the Wurth drawing). The jack's face is flush with the board edge, so the "
                "plug's body must enter the wall. Not confirmed only because another maker's jack "
                "(CUI PJ-102AH) was not read: with the Wurth part the position is from its drawing."})
    for ref in ("U2", "U1"):
        p = by[ref]
        u = p["usb"]
        zc = u["connector_centre_z"]
        tol = 1.0 if ref == "U2" else 0.6
        openings.append({
            "ref": ref + "-USB", "part": ref, "label": p["label"], "edge": "W",
            "centre_along_edge": u["centre_along_edge"],
            "width": 12.0, "z_bottom": r4(zc - 4.75), "z_top": r4(zc + 4.75),
            "confirmed": False, "tolerance": tol, "tolerance_along_edge": 0.5, "tolerance_z": tol,
            "plug_allowed": "micro-USB plug with a moulded body up to 11 x 8.5 mm",
            "note": ("Position along the edge is from the maker's drawing (connector centred on the module). "
                     "Height is an estimate: module board top at %.2f mm, connector centre taken 1.4 mm (Pico) "
                     "or 1.1 mm (sound board) above it. " % u["module_pcb_top_z"])
                    + ("The sound board's thickness (1.0 to 1.6) and USB overhang are not confirmed."
                       if ref == "U2" else "The Pico's USB connector height is not on a drawing.")})
    openings.append({
        "ref": "J1B", "label": by["J1B"]["label"], "edge": "S", "centre_along_edge": pin_mid("J1B", "x"),
        "width": 10.8, "z_bottom": 1.0, "z_top": 7.0, "confirmed": False, "tolerance": 1.0,
        "tolerance_along_edge": 0.3, "tolerance_z": 1.0,
        "optional": True,
        "plug_allowed": "two bare wires up to 2.5 mm2",
        "note": "OPTIONAL: cut it only if the supply is wired to the screw terminal instead of the jack. "
                "Wire holes are about 2.3 to 5.1 mm above the board (estimate). Screws are on top: reach "
                "them with the lid off."})
    j7 = by["J7"]
    openings.append({
        "ref": "J7", "label": j7["label"], "edge": "S", "centre_along_edge": j7["x"],
        "width": 12.0, "z_bottom": 0.4, "z_top": 12.4, "confirmed": j7["confirmed"], "tolerance": 0.5,
        "tolerance_along_edge": 0.3, "tolerance_z": 0.5,
        "plug_allowed": "5.5 x 2.5 mm barrel plug with a body up to 11 mm across (the UV light's lead)",
        "note": "Same jack body as J1 (Wurth 694108301002 is the 2.5 mm-pin version of J1's 694106301002, "
                "identical outside): round is fine, 12 mm across, centred 6.4 mm above the board top "
                "(+/-0.3 on the drawing). The jack's face is flush with the board edge, so the plug's body "
                "must enter the wall. Not confirmed only because the sleeve-terminal assignment is read "
                "off the datasheet's circuit diagram; the position is from the Wurth drawing."})
    for ref in ("J11", "J4", "J5", "J6"):
        plug_opening(ref)
    sh = amplifier["shaft"]
    openings.append({
        "ref": "VOL", "part": "amplifier", "label": "VOLUME", "edge": "E",
        "centre_along_edge": sh["y"], "width": 8.0,
        "z_bottom": r4(sh["z_above_board_top"] - 4.0), "z_top": r4(sh["z_above_board_top"] + 4.0),
        "confirmed": False, "tolerance": 5.0, "tolerance_along_edge": 1.5, "tolerance_z": 5.0,
        "plug_allowed": "6 mm shaft with a threaded bushing up to 7 mm",
        "note": "An 8 mm hole at a GUESSED height. Until the amplifier is measured make it a slot: "
                "widen by 1.5 mm each way along the edge and 5 mm up and down. See amplifier.shaft."})

    # ---- labels (board text) -----------------------------------------------------------
    labels = []
    for p in parts:
        if "label" in p:
            labels.append({"ref": p["ref"], "text": p["label"]})
    # UV OUT takes a 5.5 x 2.5 mm plug only (the 12 V adapter's 5.5 x 2.1 plug cannot enter): say so on the board
    labels.append({"ref": "J7", "text": "5.5x2.5", "extra": True})
    labels.append({"ref": "VOL", "text": "VOLUME"})

    # ---- edge map ------------------------------------------------------------------------
    edges = {
        "W": [{"ref": "U2-USB", "label": "SOUND USB", "at": by["U2"]["usb"]["centre_along_edge"]},
              {"ref": "U1-USB", "label": "PICO USB", "at": by["U1"]["usb"]["centre_along_edge"]},
              {"ref": "J1", "label": "12V IN", "at": by["J1"]["y"]}],
        "S": [{"ref": r, "label": by[r]["label"], "at": by[r]["x"] if r == "J7" else pin_mid(r, "x")}
              for r in ("J1B", "J7", "J11", "J4", "J5", "J6")],
        "E": [{"ref": "VOL", "label": "VOLUME", "at": sh["y"]}],
        "N": [],
    }

    unconfirmed = []
    for p in parts:
        if not p["confirmed"]:
            unconfirmed.append({"ref": p["ref"], "detail": p["confirmed_detail"], "note": p["note"]})

    return {
        "revision": REVISION,
        "generated_by": "design/placement.py",
        "units": "mm",
        "origin": "top-left, x right, y down, top view",
        "rotation": "degrees, counter-clockwise positive as seen on screen",
        "heights": "measured upward from the board's top surface",
        "confirmed_means": "true only if pin positions, outline AND height all come from "
                           "parts_mechanical.md with no NOT CONFIRMED mark (or the part is a copper "
                           "feature of the board); confirmed_detail says which one is not",
        "board": {"width": BOARD_W, "height": BOARD_H, "thickness": BOARD_T, "corner_radius": BOARD_R},
        "grid": {"pitch": GRID, "module_pitch": MODULE_GRID,
                 "module_origin": list(MODULE_GRID_ORIGIN),
                 "note": "module socket pins sit at x = 0.635 + n x 2.54, y = n x 2.54"},
        "holes": holes,
        "parts": parts,
        "amplifier": amplifier,
        "case_openings": openings,
        "keepouts": keepouts,
        "ganged": [dict(g) for g in GANGED],
        "courtyards": {"file": "design/courtyards.json", "made_by": "design/courtyards.py",
                       "min_gap": 0.05,
                       "note": "each footprint's courtyard as KiCad has it, in the part's own frame; "
                               "no two may overlap or come closer than min_gap, except the pairs under "
                               "'ganged'"},
        "labels": labels,
        "edges": edges,
        "choices": CHOICES,
        "unconfirmed": unconfirmed,
    }


# --------------------------------------------------------------------------------------
# netlist and ratsnest
# --------------------------------------------------------------------------------------

def load_netlist(path=NETLIST_PATH):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def ratsnest(P, N):
    """Minimum spanning tree per net over pad centres. Returns [(net, length, a, b)] where
    a and b are (ref, pin, x, y). Pads of one part that share a name count as already joined."""
    if not N:
        return []
    pos = {}
    for p in P["parts"]:
        for q in p["pins"]:
            pos.setdefault((p["ref"], q["name"]), []).append((q["x"], q["y"]))
    nets = {}
    for ref, part in N.get("parts", {}).items():
        for pin, net in (part.get("pins") or {}).items():
            if net is None:
                continue
            for xy in pos.get((ref, pin), []):
                nets.setdefault(net, []).append((ref, pin, xy[0], xy[1]))
    edges = []
    for net in sorted(nets):
        pts = nets[net]
        if len(pts) < 2:
            continue
        done = [0]
        left = list(range(1, len(pts)))
        while left:
            best = None
            for i in done:
                for j in left:
                    a, b = pts[i], pts[j]
                    d = 0.0 if (a[0] == b[0] and a[1] == b[1]) else math.hypot(a[2] - b[2], a[3] - b[3])
                    if best is None or d < best[0]:
                        best = (d, i, j)
            d, i, j = best
            left.remove(j)
            done.append(j)
            if d > 0:
                edges.append((net, d, pts[i], pts[j]))
    return edges


# --------------------------------------------------------------------------------------
# drawing
# --------------------------------------------------------------------------------------

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


FAMILY_FILL = {
    "pico": "#d9f0d3", "audiofx_mini": "#d9f0d3", "regulator_row": "#e3d9f2",
    "screw_terminal_5.08": "#ffd9a8", "pluggable_3.81": "#ffd9a8", "jst_xh_2.50": "#ffe9c2",
    "barrel_jack": "#ffd9a8", "pin_header_2.54": "#f2f2f2", "to220_upright": "#c9c9d6",
    "dip14_socket": "#e3d9f2", "tact_6x6": "#f5d0d0", "dip_switch_4": "#f5d0d0",
    "cap_radial": "#cfe3f7", "cap_ceramic": "#f7e7b5", "ptc_fuse": "#f7e7b5",
    "resistor_axial": "#eadfc8", "diode_do41": "#d8d8d8", "diode_do201ad": "#d8d8d8",
    "diode_do35": "#f3c9b8", "led_5mm": "#c8efc0", "test_point": "#ffffff",
    "solder_jumper_3": "#ffffff", "solder_jumper_2": "#ffffff", "wire_link": "#ffffff",
}
NET_COLOUR = {"GND": "#8a8a8a", "+12V": "#d62728", "+5V": "#ff7f0e", "+3V3": "#b8a000",
              "VIN_RAW": "#d62728", "VIN_FUSED": "#d62728"}
SIGNAL_COLOUR = "#1f77b4"
UV_COLOUR = "#9467bd"


def make_svg(P, N):
    MX0, MY0 = 26.0, 21.0                 # board origin on the canvas
    CW = CH = 208.0                       # square canvas: the PNG renderer makes square thumbnails
    o = []
    A = o.append
    A('<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %g %g" '
      'font-family="Helvetica, Arial, sans-serif">' % (CW, CH, CW, CH))
    A('<rect x="0" y="0" width="%g" height="%g" fill="#ffffff"/>' % (CW, CH))
    A('<defs><pattern id="hatch" width="1.6" height="1.6" patternUnits="userSpaceOnUse" '
      'patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="1.6" stroke="#cc3333" '
      'stroke-width="0.25"/></pattern></defs>')
    A('<text x="%g" y="7" font-size="4.2" font-weight="bold">MagicMillipod carrier board rev %s: part '
      'placement, top view</text>' % (MX0, esc(P["revision"])))
    A('<text x="%g" y="11.6" font-size="2.6" fill="#444">Board 150 x 100 mm, 1.6 mm thick, corner radius 2 mm. '
      'Origin top-left, x right, y down. Grid 0.635 mm. No routing: thin lines are the ratsnest.</text>' % MX0)
    A('<g transform="translate(%g %g)">' % (MX0, MY0))

    def T(x, y, s, size=1.4, anchor="middle", fill="#000", rot=0, weight="normal", opacity=1.0):
        tr = ' transform="rotate(%g %g %g)"' % (rot, x, y) if rot else ""
        op = ' fill-opacity="%g"' % opacity if opacity != 1.0 else ""
        A('<text x="%.3f" y="%.3f" font-size="%g" text-anchor="%s" fill="%s" font-weight="%s"%s%s>%s</text>'
          % (x, y, size, anchor, fill, weight, tr, op, esc(s)))

    b = P["board"]
    A('<rect x="0" y="0" width="%g" height="%g" rx="%g" ry="%g" fill="#f4f8f1" stroke="#1d5c2b" '
      'stroke-width="0.45"/>' % (b["width"], b["height"], b["corner_radius"], b["corner_radius"]))
    # axis ticks every 10 mm
    for x in range(0, 151, 10):
        A('<line x1="%d" y1="-1.2" x2="%d" y2="0" stroke="#666" stroke-width="0.15"/>' % (x, x))
        T(x, -1.8, str(x), 1.5, fill="#666")
    for y in range(0, 101, 10):
        A('<line x1="150" y1="%d" x2="151.2" y2="%d" stroke="#666" stroke-width="0.15"/>' % (y, y))
    for y in range(0, 101, 10):
        if y not in (20, 30):
            T(152.0, y + 0.5, str(y), 1.5, anchor="start", fill="#666")

    # keep-outs
    for k in P["keepouts"]:
        x0, y0, x1, y1 = k["rect"]
        A('<rect x="%g" y="%g" width="%g" height="%g" fill="url(#hatch)" stroke="#cc3333" '
          'stroke-width="0.12" stroke-dasharray="0.8 0.5"/>' % (x0, y0, x1 - x0, y1 - y0))

    # amplifier (dashed)
    am = P["amplifier"]
    s = am["shape"]
    A('<rect x="%g" y="%g" width="%g" height="%g" fill="#b33" fill-opacity="0.045" stroke="#aa2222" '
      'stroke-width="0.4" stroke-dasharray="2.2 1.2"/>' % (s["x0"], s["y0"], s["x1"] - s["x0"], s["y1"] - s["y0"]))
    tx = s["x0"] + 36.0
    T(tx, s["y0"] + 9.0, "AMPLIFIER (Parts Express 320-699)", 2.8, fill="#aa2222", weight="bold")
    for i, line in enumerate([
            "84.07 x 50.8 mm, lying flat above the board",
            "on four M2.5 standoffs %g mm high (H5 to H8)" % am["standoff_height"],
            "underside %g mm up, top %.1f mm up" % (am["standoff_height"], am["top_height"]),
            "nothing under it except the edge of flat R28",
            "terminals face WEST; inputs and volume face EAST"]):
        T(tx, s["y0"] + 13.0 + 3.0 * i, line, 1.9, fill="#aa2222")
    for t in am["terminals"]:
        A('<rect x="%g" y="%g" width="7.5" height="4.6" fill="none" stroke="#aa2222" stroke-width="0.18" '
          'stroke-dasharray="0.8 0.5"/>' % (s["x0"], t["y"] - 2.3))
        T(s["x0"] + 3.75, t["y"] + 0.6, t["name"], 1.6, fill="#aa2222")
    li = am["line_in"]
    A('<rect x="%g" y="%g" width="%g" height="9.9" fill="none" stroke="#aa2222" stroke-width="0.18" '
      'stroke-dasharray="0.8 0.5"/>' % (li["x0"], li["y"] - 4.95, li["x1"] - li["x0"]))
    T(li["x0"] - 0.8, li["y"] + 0.6, "amp line-in (3-pin)", 1.7, anchor="end", fill="#aa2222")
    jk = am["jack_3p5"]
    A('<rect x="%g" y="%g" width="11" height="%g" fill="none" stroke="#aa2222" stroke-width="0.18" '
      'stroke-dasharray="0.8 0.5"/>' % (s["x1"] - 11, jk["y"] - 6, 12))
    T(s["x1"] - 12, jk["y"] + 0.6, "3.5 mm jack (unused)", 1.7, anchor="end", fill="#aa2222")
    sh = am["shaft"]
    A('<rect x="%g" y="%g" width="12" height="12" fill="none" stroke="#aa2222" stroke-width="0.18" '
      'stroke-dasharray="0.8 0.5"/>' % (s["x1"] - 12, sh["y"] - 6))
    A('<rect x="%g" y="%g" width="%g" height="%g" fill="#aa2222" fill-opacity="0.35" stroke="#aa2222" '
      'stroke-width="0.18"/>' % (s["x1"], sh["y"] - 3, sh["protrusion"], 6))
    T(s["x1"] - 13, sh["y"] + 0.6, "volume pot", 1.7, anchor="end", fill="#aa2222")

    # ratsnest
    edges = ratsnest(P, N)
    for net, d, a_, b_ in edges:
        if net == "GND":
            col, w, op, dash = NET_COLOUR["GND"], 0.1, 0.55, ' stroke-dasharray="0.6 0.5"'
        elif net in NET_COLOUR:
            col, w, op, dash = NET_COLOUR[net], 0.16, 0.75, ""
        elif net.startswith("UV_") or net == "Q3_GATE":
            col, w, op, dash = UV_COLOUR, 0.14, 0.8, ""
        else:
            col, w, op, dash = SIGNAL_COLOUR, 0.12, 0.8, ""
        A('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="%g" stroke-opacity="%g"%s/>'
          % (a_[2], a_[3], b_[2], b_[3], col, w, op, dash))

    # holes
    for h in P["holes"]:
        A('<circle cx="%g" cy="%g" r="%g" fill="none" stroke="#555" stroke-width="0.12" '
          'stroke-dasharray="0.7 0.5"/>' % (h["x"], h["y"], h["clear_diameter"] / 2.0))
        A('<circle cx="%g" cy="%g" r="%g" fill="#ffffff" stroke="#000" stroke-width="0.3"/>'
          % (h["x"], h["y"], h["diameter"] / 2.0))
        A('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="#000" stroke-width="0.12"/>'
          % (h["x"] - 1.1, h["y"], h["x"] + 1.1, h["y"]))
        A('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="#000" stroke-width="0.12"/>'
          % (h["x"], h["y"] - 1.1, h["x"], h["y"] + 1.1))
        west = h["x"] < 75
        if h["ref"] in ("H5", "H7"):
            T(h["x"], h["y"] + (5.0 if h["ref"] == "H5" else -3.6), h["ref"] + " M2.5", 1.6, fill="#333")
        elif h["ref"] in ("H6", "H8"):
            T(h["x"] - 3.6, h["y"] + 0.6, h["ref"] + " M2.5", 1.6, anchor="end", fill="#333")
        elif h["y"] < 50:
            T(h["x"] + (5.8 if west else -5.8), h["y"] + 0.6, h["ref"], 1.8,
              anchor=("start" if west else "end"), fill="#000", weight="bold")
        else:
            T(h["x"], h["y"] - 4.3, h["ref"], 1.8, fill="#000", weight="bold")

    # parts
    label_side = {"TP1": "E", "TP2": "N", "TP4": "N", "TP3": "N", "JP1": "N", "JP3": "N", "JP2": "N",
                  "D1": "E", "D2": "E", "D5": "N", "D6": "E", "LED1": "N", "Q1": "IN", "Q2": "E", "Q3": "W"}
    for p in P["parts"]:
        s = p["shape"]
        fill = FAMILY_FILL.get(p["family"], "#eeeeee")
        dash = ' stroke-dasharray="0.9 0.6"' if not p.get("fitted", True) else ""
        stroke = "#333"
        if s["type"] == "rect":
            A('<rect x="%g" y="%g" width="%g" height="%g" fill="%s" fill-opacity="0.85" stroke="%s" '
              'stroke-width="0.18"%s/>' % (s["x0"], s["y0"], s["x1"] - s["x0"], s["y1"] - s["y0"], fill, stroke, dash))
            cx, cy = (s["x0"] + s["x1"]) / 2, (s["y0"] + s["y1"]) / 2
            w, h = s["x1"] - s["x0"], s["y1"] - s["y0"]
        else:
            A('<circle cx="%g" cy="%g" r="%g" fill="%s" fill-opacity="0.85" stroke="%s" stroke-width="0.18"%s/>'
              % (s["cx"], s["cy"], s["r"], fill, stroke, dash))
            cx, cy = s["cx"], s["cy"]
            w = h = 2 * s["r"]
        if "murata_body" in p:
            m = p["murata_body"]
            A('<rect x="%g" y="%g" width="%g" height="%g" fill="#b9a3dd" fill-opacity="0.6" stroke="#553388" '
              'stroke-width="0.15"/>' % (m["x0"], m["y0"], m["x1"] - m["x0"], m["y1"] - m["y0"]))
            T((m["x0"] + m["x1"]) / 2, m["y1"] - 0.6, "Murata", 1.2, fill="#553388")
            T(s["x1"] - 5.4, (s["y0"] + s["y1"]) / 2 + 3.0, "Pololu", 1.3, fill="#553388")
            T(s["x1"] - 5.4, (s["y0"] + s["y1"]) / 2 + 4.8, "(if fitted)", 1.3, fill="#553388")
        if "tab" in p:
            (ax, ay), (bx, by) = p["tab"]["face"]
            A('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="#000" stroke-width="0.55"/>' % (ax, ay, bx, by))
        for key in ("wire_entry", "mating"):
            if key in p:
                (ax, ay), (bx, by) = p[key]["face"]
                A('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="#c05a00" stroke-width="0.4"/>' % (ax, ay, bx, by))
        if "usb" in p:
            u = p["usb"]
            m = p["module_pcb"]
            if u["edge"] == "W":
                A('<rect x="%g" y="%g" width="%g" height="%g" fill="#888" stroke="#000" stroke-width="0.15"/>'
                  % (u["face_coord"], u["centre_along_edge"] - u["width"] / 2.0, 5.6, u["width"]))
                T(u["face_coord"] + 2.8, u["centre_along_edge"] + 0.5, "USB", 1.4, fill="#fff", rot=-90)
        # pads
        for q in p["pins"]:
            if "pad_size" in q:
                pw, ph = q["pad_size"]
                A('<rect x="%g" y="%g" width="%g" height="%g" rx="0.3" fill="#c9a227" stroke="#5c4500" '
                  'stroke-width="0.08"/>' % (q["x"] - pw / 2, q["y"] - ph / 2, pw, ph))
            elif q.get("pin1"):
                r = q["pad"] / 2.0
                A('<rect x="%g" y="%g" width="%g" height="%g" fill="#c9a227" stroke="#000" stroke-width="0.14"/>'
                  % (q["x"] - r, q["y"] - r, 2 * r, 2 * r))
            else:
                A('<circle cx="%g" cy="%g" r="%g" fill="#c9a227" stroke="#5c4500" stroke-width="0.08"/>'
                  % (q["x"], q["y"], q["pad"] / 2.0))
            if "slot" in q:
                sw, sh_ = q["slot"]
                A('<rect x="%g" y="%g" width="%g" height="%g" fill="#222"/>'
                  % (q["x"] - sw / 2, q["y"] - sh_ / 2, sw, sh_))
            elif q["drill"] > 0:
                A('<circle cx="%g" cy="%g" r="%g" fill="#222"/>' % (q["x"], q["y"], q["drill"] / 2.0))
            if q.get("pin1") and "pad_size" in q:
                pw, ph = q["pad_size"]
                A('<rect x="%g" y="%g" width="%g" height="%g" rx="0.4" fill="none" stroke="#d00000" '
                  'stroke-width="0.16"/>' % (q["x"] - pw / 2 - 0.25, q["y"] - ph / 2 - 0.25, pw + 0.5, ph + 0.5))
            elif q.get("pin1"):
                A('<circle cx="%g" cy="%g" r="%g" fill="none" stroke="#d00000" stroke-width="0.16"/>'
                  % (q["x"], q["y"], max(q["pad"], 1.0) / 2.0 + 0.22))
        # pin names on the modules and ICs
        fam = p["family"]
        if fam in ("pico", "audiofx_mini"):
            ys = sorted(set(q["y"] for q in p["pins"]))
            for q in p["pins"]:
                inward = 1.2 if q["y"] == ys[0] else -1.2
                T(q["x"] + 0.38, q["y"] + inward, q["name"], 1.02, anchor=("end" if inward > 0 else "start"),
                  rot=-90, fill="#123")
            T(cx, cy - 0.8, p["ref"] + "  " + ("PICO" if fam == "pico" else "SOUND BOARD"), 3.0,
              weight="bold")
            T(cx, cy + 2.4, "in sockets; top about %g mm up" % p["height"], 1.6, fill="#333")
        elif fam == "regulator_row":
            for q in p["pins"]:
                T(q["x"] + 1.3, q["y"] + 0.4, q["name"], 0.95, anchor="start", fill="#123")
            T(s["x1"] - 5.4, (s["y0"] + s["y1"]) / 2 - 1.0, p["ref"], 2.4, weight="bold")
        elif fam == "dip14_socket":
            T(cx, cy + 0.9, p["ref"], 2.4, weight="bold")
            ys = sorted(set(q["y"] for q in p["pins"]))
            for q in p["pins"]:
                T(q["x"], q["y"] + (2.0 if q["y"] == ys[0] else -1.3), q["name"], 0.95, fill="#123")
        else:
            ref = p["ref"]
            side = label_side.get(ref)
            bx0, by0, bx1, by1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
            big = fam == "to220_upright"
            if side == "N":
                T(cx, by0 - 0.45, ref, 1.25)
            elif side == "S":
                T(cx, by1 + 1.6, ref, 1.6, weight="bold")
            elif side == "IN":                       # no room beside it: inside the body, at its west end
                T(bx0 + 1.45, cy, ref, 1.5, rot=-90, weight="bold")
            elif side == "E":
                T(bx1 + 0.5, cy + 0.5, ref, 1.6 if big else 1.25, anchor="start",
                  weight="bold" if big else "normal")
            elif side == "W":
                T(bx0 - 0.5, cy + 0.5, ref, 1.6 if big else 1.25, anchor="end",
                  weight="bold" if big else "normal")
            elif fam == "ptc_fuse" and len(p["pins"]) == 3:
                T((p["pins"][0]["x"] + p["pins"][1]["x"]) / 2, cy + 0.5, ref, 1.35)
            elif fam in ("resistor_axial", "diode_do41", "diode_do201ad", "cap_ceramic", "ptc_fuse", "wire_link"):
                if w >= h:
                    T(cx, cy + 0.5, ref, 1.35)
                else:
                    T(cx + 0.5, cy, ref, 1.35, rot=-90)
            elif fam == "cap_radial" and w < 8:
                T(cx, cy - 1.5, ref, 1.3, weight="bold")
            elif fam == "barrel_jack":
                T(bx0 + 3.4, cy + 0.6, ref, 1.7, weight="bold")
            elif fam == "screw_terminal_5.08":
                T(cx, cy + (3.9 if p.get("edge") == "S" else 0.6), ref, 1.7, weight="bold")
            elif fam == "pluggable_3.81":
                T(cx, by1 - 2.6, ref, 1.7, weight="bold")
            elif fam == "jst_xh_2.50":
                if w >= h:
                    T(cx, cy + 2.95, ref, 1.5, weight="bold")
                else:
                    T(cx + 2.6, cy, ref, 1.5, rot=-90, weight="bold")
            elif fam == "pin_header_2.54":
                pass                                   # labelled beside it, below
            elif fam in ("tact_6x6", "dip_switch_4"):
                T(cx, cy + 0.6, ref, 1.7, weight="bold")
            else:
                T(cx, cy + 0.55, ref, 1.5, weight="bold")
            # pin numbers on connectors
            if fam in ("screw_terminal_5.08", "pluggable_3.81", "jst_xh_2.50", "barrel_jack"):
                for q in p["pins"]:
                    if fam == "barrel_jack":
                        pw, ph = q.get("pad_size", (q["pad"], q["pad"]))
                        T(q["x"] - pw / 2 - 0.35, q["y"] - ph / 2 + 0.3, q["name"], 1.0, anchor="end", fill="#123")
                    elif w >= h and not (fam == "screw_terminal_5.08" and "edge" not in p):
                        T(q["x"], q["y"] - (1.75 if fam != "jst_xh_2.50" else 1.3), q["name"], 1.05, fill="#123")
                    else:
                        T(q["x"] - (1.75 if fam != "jst_xh_2.50" else 1.3), q["y"] + 0.4, q["name"], 1.05,
                          anchor="end", fill="#123")
        # test-point net labels
        if fam == "test_point" and "label" in p:
            if p["ref"] == "TP3":
                T(cx, cy + 2.6, p["label"], 1.1, fill="#444")
            elif label_side.get(p["ref"]) == "E":     # reference at the east, so the net name goes west
                T(cx - 1.5, cy + 0.4, p["label"], 1.1, anchor="end", fill="#444")
            else:
                T(cx, cy + 2.55, p["label"], 1.1, fill="#444")

    # inner labels for the board's own connectors (printed text)
    by = {p["ref"]: p for p in P["parts"]}

    def inner(ref, dx, dy, text, size=1.5, anchor="middle", rot=0):
        s_ = by[ref]["shape"]
        T((s_["x0"] + s_["x1"]) / 2 + dx, (s_["y0"] + s_["y1"]) / 2 + dy, text, size, anchor=anchor,
          rot=rot, fill="#7a3b00", weight="bold")

    inner("J2", 12.2, 0.5, "AMP PWR", 1.6, "middle")
    inner("J10", 12.2, 0.5, "FROM AMP", 1.6, "middle")
    inner("J3", 5.7, 0.55, "AMP IN", 1.5, "start")
    inner("J8", 0, -4.3, "STAFF BTN", 1.2)
    j9 = by["J9"]["shape"]
    T(j9["x1"] + 0.6, (j9["y0"] + j9["y1"]) / 2 - 0.55, "J9 SPARE", 1.2, anchor="start", fill="#7a3b00", weight="bold")
    T(j9["x1"] + 0.6, (j9["y0"] + j9["y1"]) / 2 + 0.7, "(holes only)", 1.0, anchor="start", fill="#7a3b00")

    # case openings along the edges, with the labels printed on the board / pressed in the case
    for op in P["case_openings"]:
        c, wdt = op["centre_along_edge"], op["width"]
        col = "#0a58ca" if not op.get("optional") else "#7aa7e8"
        if op["edge"] == "W":
            A('<rect x="-2.4" y="%g" width="2.0" height="%g" fill="%s"/>' % (c - wdt / 2, wdt, col))
            T(-3.6, c + 0.9, op["label"], 2.5, anchor="end", weight="bold", fill="#0a3d91")
            T(-3.6, c + 3.6, "y %.2f  w %g" % (c, wdt), 1.5, anchor="end", fill="#345")
            T(-3.6, c + 5.6, "z %g to %g" % (op["z_bottom"], op["z_top"]), 1.5, anchor="end", fill="#345")
        elif op["edge"] == "E":
            A('<rect x="150.4" y="%g" width="2.0" height="%g" fill="%s"/>' % (c - wdt / 2, wdt, col))
            T(165.2, c - 4.6, op["label"], 2.5, anchor="middle", weight="bold", fill="#0a3d91")
            T(153.2, c + 7.2, "y %.2f  w %g" % (c, wdt), 1.5, anchor="start", fill="#345")
            T(153.2, c + 9.2, "z %g to %g" % (op["z_bottom"], op["z_top"]), 1.5, anchor="start", fill="#345")
            T(153.2, c + 11.2, "GUESS: measure the amp", 1.5, anchor="start", fill="#a00")
        elif op["edge"] == "S":
            A('<rect x="%g" y="100.4" width="%g" height="2.0" fill="%s"/>' % (c - wdt / 2, wdt, col))
            words = op["label"].split(" ")
            if op.get("optional"):
                lines = [op["label"], "(J1B, optional)"]
            elif len(op["label"]) > 9 and len(words) > 2:
                lines = [" ".join(words[:2]), " ".join(words[2:])]
            else:
                lines = [op["label"]]
            for i, line in enumerate(lines):
                T(c, 105.6 + 2.7 * i, line, 1.8 if op.get("optional") else 2.3, weight="bold", fill="#0a3d91")
            T(c, 111.4, "x %.2f  w %g" % (c, wdt), 1.5, fill="#345")
            T(c, 113.4, "z %g to %g" % (op["z_bottom"], op["z_top"]), 1.5, fill="#345")
            if op.get("extra_text"):
                T(c, 116.3, op["extra_text"], 1.5, fill="#a00", weight="bold")
    T(75, -5.2, "NORTH edge: nothing that needs a cable", 2.0, fill="#666")
    A('</g>')

    # ---- legend ------------------------------------------------------------------------
    lx, ly = MX0, MY0 + 100 + 20.5
    A('<g transform="translate(%g %g)">' % (lx, ly))
    A('<rect x="-22" y="-2.5" width="198" height="67" fill="#fafafa" stroke="#999" stroke-width="0.2"/>')

    def L(x, y, s, size=2.1, weight="normal", fill="#000"):
        A('<text x="%g" y="%g" font-size="%g" font-weight="%s" fill="%s">%s</text>' % (x, y, size, weight, fill, esc(s)))

    L(-20, 2.5, "LEGEND", 2.6, "bold")
    A('<line x1="-20" y1="7" x2="0" y2="7" stroke="#000" stroke-width="0.4"/>')
    for i in (0, 10, 20):
        A('<line x1="%g" y1="6" x2="%g" y2="8" stroke="#000" stroke-width="0.3"/>' % (-20 + i, -20 + i))
    L(2, 7.8, "20 mm (board is 150 x 100 mm)", 2.0)
    yy = 12.5
    A('<rect x="-20" y="%g" width="5" height="3" fill="#eadfc8" stroke="#333" stroke-width="0.18"/>' % (yy - 2.3))
    L(-13, yy, "part body, seen from above, with its reference", 2.0)
    yy += 4.6
    A('<rect x="-19" y="%g" width="1.8" height="1.8" fill="#c9a227" stroke="#000" stroke-width="0.14"/>' % (yy - 1.6))
    A('<circle cx="-18.1" cy="%g" r="1.15" fill="none" stroke="#d00000" stroke-width="0.16"/>' % (yy - 0.7))
    L(-13, yy, "pin 1 (square pad, red ring); other pads round", 2.0)
    yy += 4.6
    A('<rect x="-20" y="%g" width="5" height="3" fill="none" stroke="#aa2222" stroke-width="0.4" '
      'stroke-dasharray="1.6 0.9"/>' % (yy - 2.3))
    L(-13, yy, "amplifier outline and its parts (above the board, dashed)", 2.0)
    yy += 4.6
    A('<circle cx="-17.5" cy="%g" r="1.6" fill="none" stroke="#555" stroke-width="0.12" stroke-dasharray="0.7 0.5"/>' % (yy - 0.8))
    A('<circle cx="-17.5" cy="%g" r="0.8" fill="#fff" stroke="#000" stroke-width="0.3"/>' % (yy - 0.8))
    L(-13, yy, "mounting hole and its clear area (H1-H4 M3: 7 mm; H5-H8 M2.5: 6 mm)", 2.0)
    yy += 4.6
    A('<rect x="-20" y="%g" width="5" height="3" fill="url(#hatch)" stroke="#cc3333" stroke-width="0.12" '
      'stroke-dasharray="0.8 0.5"/>' % (yy - 2.3))
    L(-13, yy, "keep clear: Q2 heatsink (8 mm), wire room at J2 / J10", 2.0)
    yy += 4.6
    A('<rect x="-20" y="%g" width="5" height="1.6" fill="#0a58ca"/>' % (yy - 1.6))
    L(-13, yy, "case opening (width along the edge; z from the board top)", 2.0)
    yy += 4.6
    A('<line x1="-20" y1="%g" x2="-15" y2="%g" stroke="#c05a00" stroke-width="0.5"/>' % (yy - 0.8, yy - 0.8))
    L(-13, yy, "connector face where the wire or plug goes in", 2.0)
    yy += 4.6
    A('<line x1="-20" y1="%g" x2="-15" y2="%g" stroke="#000" stroke-width="0.6"/>' % (yy - 0.8, yy - 0.8))
    L(-13, yy, "metal tab side of a TO-220 (the tab is the drain)", 2.0)
    yy += 4.6
    A('<rect x="-20" y="%g" width="5" height="3" fill="#f2f2f2" stroke="#333" stroke-width="0.18" '
      'stroke-dasharray="0.9 0.6"/>' % (yy - 2.3))
    L(-13, yy, "holes only, part not fitted (J9)", 2.0)

    x2 = 62
    L(x2, 2.5, "RATSNEST (straight lines pin to pin, from netlist.json)", 2.3, "bold")
    rows = [("#d62728", "", "12V: VIN_RAW, VIN_FUSED, +12V"), ("#ff7f0e", "", "+5V"), ("#b8a000", "", "+3V3"),
            ("#9467bd", "", "UV light nets"), ("#1f77b4", "", "signals, audio, speaker"),
            ("#8a8a8a", ' stroke-dasharray="0.6 0.5"', "GND (will be a copper fill)")]
    for i, (col, dash, txt) in enumerate(rows):
        yy = 7.0 + i * 3.6
        A('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="0.4"%s/>' % (x2, yy - 0.7, x2 + 6, yy - 0.7, col, dash))
        L(x2 + 8, yy, txt, 2.0)
    tot = sum(e[1] for e in edges)
    L(x2, 30.5, "%d connections, %.0f mm in total (%.0f mm without GND)"
      % (len(edges), tot, sum(e[1] for e in edges if e[0] != "GND")), 2.0)
    L(x2, 35.5, "EDGES", 2.3, "bold")
    L(x2, 39.4, "West, north to south: SOUND USB, PICO USB, 12V IN (J1)", 2.0)
    L(x2, 43.0, "South, west to east: 12V IN (J1B, optional), UV OUT (jack), SPEAKER,", 2.0)
    L(x2, 46.2, "    BUTTON, RING 1 FRONT, RING 2 BACK", 2.0)
    L(x2, 49.8, "East: VOLUME shaft.   North: nothing.", 2.0)
    L(x2, 55.0, "HEIGHTS above the board top (mm)", 2.3, "bold")
    L(x2, 58.8, "amplifier top %.1f, U3 25 (worst case), TO-220s 21, F2 26 (allowance), F1 21,"
      % am["top_height"], 2.0)
    L(x2, 62.0, "C1/C2 17.5, modules 16, screw terminals 13.8, plugs in J4-J6/J11 12.5, jacks 11", 2.0)
    A('</g>')
    A('</svg>')
    return "\n".join(o) + "\n"


# --------------------------------------------------------------------------------------
# output
# --------------------------------------------------------------------------------------

def to_json(P):
    return json.dumps(P, indent=1, ensure_ascii=True) + "\n"


def write_if_changed(path, text):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            if fh.read() == text:
                return "unchanged"
    except OSError:
        pass
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return "wrote"


def render_png(svg_path=SVG_PATH, png_path=PNG_PATH, size=2400):
    """SVG -> PNG with macOS Quick Look (already on the machine). The canvas is square, so the
    square thumbnail needs no cropping."""
    import shutil
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        try:
            subprocess.run(["/usr/bin/qlmanage", "-t", "-s", str(size), "-o", td, svg_path],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise SystemExit("qlmanage could not render the SVG: %s" % exc)
        out = os.path.join(td, os.path.basename(svg_path) + ".png")
        if not os.path.exists(out):
            raise SystemExit("qlmanage produced no PNG")
        shutil.copyfile(out, png_path)
    return png_path


def main(argv):
    P = build()
    N = load_netlist()
    j = write_if_changed(JSON_PATH, to_json(P))
    v = write_if_changed(SVG_PATH, make_svg(P, N))
    print("%s %s (%d parts, %d holes)" % (j, JSON_PATH, len(P["parts"]), len(P["holes"])))
    print("%s %s%s" % (v, SVG_PATH, "" if N else "  (netlist.json not readable: no ratsnest)"))
    if "--png" in argv:
        print("wrote %s" % render_png())
    elif v == "wrote":
        print("the drawing changed: run again with --png to refresh placement.png")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
