#!/usr/bin/env python3
"""
MagicMillipod carrier board, revision B.5: wiring list (netlist) and parts list.

Source of truth: design/decisions.md, section 2 ("The circuit, net by net").
Sections 7 to 12 of that file list what moved from revision B to B.1, from
B.1 to B.2, from B.2 to B.3, from B.3 to B.4 and from B.4 to B.5.
B.5 (section 12): one 12V adapter powers the board, the amplifier and the UV
light. The wire link W1 is deleted, the net UV_PSU_RAW is merged into VIN_RAW
(so F2 hangs on the 12V input), and J7 is a DC barrel jack "UV OUT".
This file is a transcription of that section, table by table and row by row in
the same order, so a person can check it against decisions.md line by line.
Nothing in here is a design decision. Every connection comes from decisions.md.
Where decisions.md leaves something out, the gap is marked with "GAP:".

Two things that are not connections come from design/parts_mechanical.md
instead: the physical order of the Pico's 40 pins, and the physical order of
the sound board's 22 pins (including which of its four ground pins is GND_1,
GND_2, GND_3 and GND_4).

Run it with:    python3 -I netlist.py [--out FOLDER] [--bom] [--nets]
By default it writes ONE file next to itself:
    netlist.json    every part, every pin, and the net each pin is on
Options:
    --out FOLDER    write into FOLDER instead (use this to compare a fresh run
                    with design/netlist.json without touching it)
    --bom           also write bom.csv, one row per distinct part type.
                    Off by default: design/bom.csv is the older B.4 planning
                    list that order/ cites line by line, and --bom in this
                    folder would replace it with a B.5 list
    --nets          list every net and its pins
If any self-check near the bottom fails it prints what is wrong, writes
nothing, and exits with an error.

Standard library only.
"""

import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARD = "MagicMillipod carrier rev B.5"

# ---------------------------------------------------------------------------
# Every net name that is allowed to appear. A name used below that is not in
# this list is a typo and stops the run. A name in this list that is never
# used means a row was left out, and also stops the run.
# ---------------------------------------------------------------------------
KNOWN_NETS = [
    # 2.1 power input and rails
    "VIN_RAW", "VIN_FUSED", "Q1_GATE", "+12V", "+5V", "+3V3", "VSYS", "LED1_A", "GND",
    # 2.2 Pico signals
    "T0_PICO", "T1_PICO", "T2_PICO", "RST_PICO",
    "DIP1", "DIP2", "DIP3", "DIP4",
    "BTN_IN", "STAFF_BTN",
    "RING1_3V3", "RING2_3V3", "RING3_3V3", "UV_3V3",
    "ACT_PICO",
    "SPARE_GP0", "SPARE_GP1", "SPARE_GP12", "SPARE_GP13", "SPARE_GP21", "SPARE_GP22",
    # 2.3 sound board and audio
    "T0_SFX", "T1_SFX", "T2_SFX", "RST_SFX", "ACT_SFX",
    "AUD_L", "AUD_R", "AUD_MIX", "AMP_IN_A", "AMP_IN_B",
    # 2.4 amplifier and speaker
    "SPK_P", "SPK_N",
    # 2.5 level shifter
    "RING1_5V", "RING2_5V", "RING3_5V", "UV_5V",
    "RING1_DATA", "RING2_DATA", "LIGHT_DATA", "UV_GATE",
    # 2.6 UV light switch (B.5: UV_PSU_RAW is gone, merged into VIN_RAW)
    "UV_PSU_P", "UV_LIGHT_P", "UV_LIGHT_N", "Q3_GATE",
    # 2.7 buttons
    "BTN_EXT", "STAFF_EXT",
]

# Nets that are MEANT to touch only one pin. There are none: every net in
# decisions.md section 2 joins at least two pins.
ALLOWED_SINGLE_PIN_NETS = []

# Parts that have their place on the board but are not fitted as built:
# J9 (decisions.md 2.7, the spare header). Up to B.4 the "ONE SUPPLY" wire link
# W1 was here too; B.5 deleted it (decisions.md section 12, row 1).
NOT_FITTED = ["J9"]

# decisions.md section 2: "All resistors are 1% metal film, 0.25 W". This goes
# on every resistor row of the parts list.
RESISTOR_TYPE = "1% metal film, 0.25 W"

# Numbers retired in decisions.md section 1, row 8. They must not come back.
RETIRED_REFS = ["R7", "R8", "R9"]

# decisions.md 2.4: the speaker nets "connect to J10 and J11 only".
SPEAKER_NETS = ["SPK_P", "SPK_N"]
SPEAKER_PARTS = ["J10", "J11"]

# ---------------------------------------------------------------------------
# Pin names each kind of part must have (exactly these, no more, no fewer).
# ---------------------------------------------------------------------------
PINS_BY_KIND = {
    "resistor": ["1", "2"],
    "capacitor": ["1", "2"],
    "fuse": ["1", "2"],
    "tactile_switch": ["1", "2"],
    "jumper2": ["1", "2"],
    "testpoint": ["1"],
    "capacitor_polarised": ["+", "-"],
    "diode": ["A", "K"],
    "zener": ["A", "K"],
    "led": ["A", "K"],
    "pmos": ["G", "D", "S"],
    "nmos": ["G", "D", "S"],
    "jumper3": ["A", "C", "B"],
    "dip_switch": ["1A", "1B", "2A", "2B", "3A", "3B", "4A", "4B"],
    "regulator": ["PG", "EN", "VIN", "GND", "VOUT"],   # U3's row of five holes, in order
    "hole": [],
}

# How many pins each connector has, read from its description in decisions.md
# ("2-pin", "1x10", ...). Kept apart from the pin lists further down so that a
# pin dropped from, or added to, a connector is caught.
CONNECTOR_PIN_COUNT = {
    "J1": 3,    # barrel jack: centre pin, sleeve, switch contact
    "J1B": 2, "J2": 2, "J3": 3, "J4": 4, "J5": 3, "J6": 3,
    "J7": 3,    # B.5: barrel jack "UV OUT" (centre pin, sleeve, switch contact); was a 4-pin block
    "J8": 2, "J9": 10, "J10": 2, "J11": 2,
}

# U1, the Pico: the 40 pins in physical order, pin 1 first. The ground pins
# carry their physical pin number in the name. This order is the standard
# Raspberry Pi Pico pinout, as tabled in design/parts_mechanical.md section 1;
# the numbers decisions.md 2.2 gives (grounds on 3, 8, 13, 18, 23, 28, 38,
# AGND 33, 3V3 OUT 36, VSYS 39) agree with it.
PICO_PINS = [
    "GP0", "GP1", "GND_3", "GP2", "GP3", "GP4", "GP5", "GND_8", "GP6", "GP7",              # 1-10
    "GP8", "GP9", "GND_13", "GP10", "GP11", "GP12", "GP13", "GND_18", "GP14", "GP15",      # 11-20
    "GP16", "GP17", "GND_23", "GP18", "GP19", "GP20", "GP21", "GND_28", "GP22", "RUN",     # 21-30
    "GP26", "GP27", "AGND", "GP28", "ADC_VREF", "3V3", "3V3_EN", "GND_38", "VSYS", "VBUS",  # 31-40
]

# U2, the sound board: 2 rows x 11 pins = 22 pins, in physical order.
# decisions.md 2.3: "every ground pin; the Mini has four: GND_1 to GND_4".
# GAP: decisions.md does not say where each pin sits. The order below, and
# which ground pin gets which number, come from design/parts_mechanical.md
# section 2 (Adafruit board file, fab print and photo).
# Top view, USB connector at the left, each row read left to right:
#   top row:     Vin  Gnd  BUS  TX  RX  UG  CS  Gnd  R  L  Gnd
#   bottom row:  Rst  0    1    2   3   4   5   6    7  Act  G
# Ground names used here:
#   GND_1 = top row position 2 (beside Vin)     GND_2 = top row position 8
#   GND_3 = top row position 11 (beside L)      GND_4 = bottom row position 11 ("G")
SFX_PINS = (
    ["VIN", "GND_1", "BUS", "TX", "RX", "UG", "CS", "GND_2", "R", "L", "GND_3"]   # top row
    + ["RST"] + ["T%d" % n for n in range(8)] + ["ACT", "GND_4"]                  # bottom row
)

# U4, the 74AHCT125 in DIP-14.
U4_PINS = [str(n) for n in range(1, 15)]

# ---------------------------------------------------------------------------
# Small helpers, one per kind of part. Each mirrors the wording used in
# decisions.md so the calls below read like its tables.
# ---------------------------------------------------------------------------
PARTS = {}       # ref -> part, in decisions.md order
BOM_NOTE = {}    # ref -> a note for the parts list only (not in the JSON)
PROBLEMS = []    # filled by the helpers and by the self-checks


def add(ref, kind, value, pins, note="", **extra):
    if ref in PARTS:
        PROBLEMS.append("%s is defined twice" % ref)
    part = {"kind": kind, "value": value, "fitted": ref not in NOT_FITTED}
    part.update(extra)
    part["pins"] = pins
    PARTS[ref] = part
    if note:
        BOM_NOTE[ref] = note


def rows(ref, pairs):
    """Turn (pin, net) rows into a pin table, refusing a pin listed twice."""
    pins = {}
    for pin, net in pairs:
        if pin in pins:
            PROBLEMS.append("%s: pin %s is listed twice" % (ref, pin))
        pins[pin] = net
    return pins


def R(ref, value, a, b, note=""):
    """Resistor described as "a to b": pin 1 = a, pin 2 = b."""
    add(ref, "resistor", value, {"1": a, "2": b}, note)


def C(ref, value, a, b, note=""):
    """Non-polarised capacitor described as "a to b": pin 1 = a, pin 2 = b."""
    add(ref, "capacitor", value, {"1": a, "2": b}, note)


def CPOL(ref, value, plus, minus, note=""):
    add(ref, "capacitor_polarised", value, {"+": plus, "-": minus}, note)


def FUSE(ref, value, a, b, note=""):
    add(ref, "fuse", value, {"1": a, "2": b}, note)


def DIODE(ref, value, anode, cathode, note=""):
    add(ref, "diode", value, {"A": anode, "K": cathode}, note)


def ZENER(ref, value, anode, cathode, note=""):
    add(ref, "zener", value, {"A": anode, "K": cathode}, note)


def LED(ref, value, anode, cathode, note=""):
    add(ref, "led", value, {"A": anode, "K": cathode}, note)


def PMOS(ref, value, drain, source, gate, note=""):
    add(ref, "pmos", value, {"G": gate, "D": drain, "S": source}, note)


def NMOS(ref, value, drain, source, gate, note=""):
    add(ref, "nmos", value, {"G": gate, "D": drain, "S": source}, note)


def TP(ref, net, note=""):
    add(ref, "testpoint", "test point", {"1": net}, note)


def SWITCH(ref, value, a, b, note=""):
    add(ref, "tactile_switch", value, {"1": a, "2": b}, note)


def JUMPER2(ref, value, a, b, default, note=""):
    """2-pad solder jumper, or 2-hole wire link, "a to b": 1 = a, 2 = b."""
    add(ref, "jumper2", value, {"1": a, "2": b}, note, default=default)


def JUMPER3(ref, value, common, side_a, side_b, default, note=""):
    """3-pad solder jumper. default says which side is bridged to common."""
    add(ref, "jumper3", value, {"A": side_a, "C": common, "B": side_b}, note, default=default)


def CONN(ref, value, label, nets, note=""):
    """Connector: nets[0] is pin 1, nets[1] is pin 2, and so on."""
    pins = {str(i + 1): net for i, net in enumerate(nets)}
    add(ref, "connector", value, pins, note, label=label)


def HOLE(ref, value, note=""):
    add(ref, "hole", value, {}, note)


# ===========================================================================
# 2.1 Power input and rails
# ===========================================================================

CONN("J1", "DC barrel jack 5.5 x 2.1 mm, centre positive", "12V IN", [
    "VIN_RAW",   # 1 = centre pin
    "GND",       # 2 = sleeve
    None,        # 3 = switch contact, not connected
], note="switch contact not used")
CONN("J1B", "Screw terminal 2-pin 5.08 mm", "12V IN", [
    "VIN_RAW",   # 1
    "GND",       # 2
], note="J1B is in parallel with J1")
FUSE("F1", "Resettable PTC fuse, 3 A hold, rated 30V or more", "VIN_RAW", "VIN_FUSED",
     note="decisions.md section 3 names the Bourns MF-R300 (30 V)")
PMOS("Q1", "IRF4905 P-MOSFET", drain="VIN_FUSED", source="+12V", gate="Q1_GATE",
     note="Q1 is the reverse-polarity guard on the 12V input")
R("R23", "10k", "Q1_GATE", "GND")
ZENER("D1", "12V zener, 0.5 W", cathode="+12V", anode="Q1_GATE")
CPOL("C1", "470 uF 35V electrolytic", plus="+12V", minus="GND")
CONN("J2", "Screw terminal 2-pin 5.08 mm", "AMP PWR", [
    "+12V",      # 1
    "GND",       # 2
])
# U3 sits on a row of five holes: PG, EN, VIN, GND, VOUT. PG and EN are not
# connected.
add("U3", "regulator",
    "5V switching regulator: Murata OKI-78SR-5/1.5-W36-C (3-pin) or Pololu D24V22F5 (5-pin)",
    rows("U3", [
        ("PG", None),
        ("EN", None),
        ("VIN", "+12V"),
        ("GND", "GND"),
        ("VOUT", "+5V"),
    ]),
    note="buy ONE of the two. The board has a row of five holes PG, EN, VIN, GND, "
         "VOUT: the Murata goes in the VIN, GND, VOUT holes, the Pololu in all "
         "five. PG and EN are not connected")
CPOL("C5", "22 uF 50V electrolytic", plus="+12V", minus="GND",
     note="C5 sits right at U3's input")
CPOL("C2", "470 uF 16V general-purpose electrolytic", plus="+5V", minus="GND",
     note="NOT a low-ESR or polymer type (decisions.md 2.1)")
DIODE("D3", "1N5819 Schottky", anode="+5V", cathode="VSYS")
R("R29", "470 ohm", "+5V", "GND",
  note="R29 is a bleeder: it keeps the 5V rail near 0 V when only the Pico's "
       "USB is powering things")
LED("LED1", "green LED", anode="LED1_A", cathode="GND")
R("R25", "1k", "+5V", "LED1_A")
TP("TP1", "+12V")
TP("TP2", "+5V")
TP("TP3", "+3V3")
TP("TP4", "GND", note="TP1 = +12V, TP2 = +5V, TP3 = +3V3, TP4 = GND; "
                      "style (bare pad or wire loop) not given")

# ===========================================================================
# 2.2 Pico (U1, in two 1x20 female headers)
# Rows are in the order of the table in decisions.md.
# ===========================================================================
U1_ROWS = [
    ("VSYS", "VSYS"),             # pin 39, to D3 cathode
    ("3V3", "+3V3"),              # pin 36, "3V3 OUT"
    ("GND_3", "GND"),             # all GND pins (3, 8, 13, 18, 23, 28, 38) ...
    ("GND_8", "GND"),
    ("GND_13", "GND"),
    ("GND_18", "GND"),
    ("GND_23", "GND"),
    ("GND_28", "GND"),
    ("GND_38", "GND"),
    ("AGND", "GND"),              # ... and AGND (33)
    ("GP2", "T1_PICO"),           # sound trigger 1
    ("GP3", "T2_PICO"),           # sound trigger 2
    ("GP4", "T0_PICO"),           # sound trigger 0
    ("GP5", "RST_PICO"),          # sound board reset
    ("GP6", "DIP1"),              # SW2
    ("GP7", "DIP2"),
    ("GP8", "DIP3"),
    ("GP9", "DIP4"),
    ("GP14", "BTN_IN"),           # visitor button (new)
    ("GP15", "STAFF_BTN"),        # SW1 and J8
    ("GP16", "RING3_3V3"),        # buffer channel 3 (the light by the button)
    ("GP17", "UV_3V3"),           # buffer channel 4 (UV gate)
    ("GP18", "RING1_3V3"),        # buffer channel 1
    ("GP19", "RING2_3V3"),        # buffer channel 2
    ("GP20", "ACT_PICO"),         # JP2
    ("GP0", "SPARE_GP0"),         # J9
    ("GP1", "SPARE_GP1"),
    ("GP12", "SPARE_GP12"),
    ("GP13", "SPARE_GP13"),
    ("GP21", "SPARE_GP21"),
    ("GP22", "SPARE_GP22"),
    ("GP10", None),               # NC from here down
    ("GP11", None),
    ("GP26", None),
    ("GP27", None),
    ("GP28", None),
    ("RUN", None),
    ("3V3_EN", None),
    ("ADC_VREF", None),
    ("VBUS", None),
]
_u1 = rows("U1", U1_ROWS)
# Written to the JSON in physical pin order (pin 1 first).
add("U1", "module", "Raspberry Pi Pico",
    {pin: _u1[pin] for pin in PICO_PINS if pin in _u1}
    | {pin: net for pin, net in _u1.items() if pin not in PICO_PINS},
    note="plug-in module in two 1x20 female headers; which Pico model goes in "
         "the final units is still open (decisions.md section 6)")

# ===========================================================================
# 2.3 Sound board (U2, Adafruit Audio FX Mini 16MB, in female headers)
# ===========================================================================
U2_ROWS = [
    ("VIN", "+5V"),
    ("GND_1", "GND"),             # "every ground pin; the Mini has four:
    ("GND_2", "GND"),             #  GND_1 to GND_4"
    ("GND_3", "GND"),
    ("GND_4", "GND"),
    ("T0", "T0_SFX"),             # trigger 0
    ("T1", "T1_SFX"),             # trigger 1
    ("T2", "T2_SFX"),             # trigger 2
    ("RST", "RST_SFX"),
    ("ACT", "ACT_SFX"),
    ("L", "AUD_L"),
    ("R", "AUD_R"),
    ("UG", None),                 # NC from here down
    ("T3", None),                 # "triggers 3 and up"
    ("T4", None),
    ("T5", None),
    ("T6", None),
    ("T7", None),
    ("TX", None),
    ("RX", None),
    ("CS", None),
    ("BUS", None),
]
_u2 = rows("U2", U2_ROWS)
# Written to the JSON in physical pin order (top row, then bottom row).
add("U2", "module", "Adafruit Audio FX Mini Sound Board 16MB",
    {pin: _u2[pin] for pin in SFX_PINS if pin in _u2}
    | {pin: net for pin, net in _u2.items() if pin not in SFX_PINS},
    note="plug-in module in two 1x11 female headers")

R("R1", "10k", "T0_PICO", "+3V3")
R("R2", "10k", "T1_PICO", "+3V3")
R("R3", "10k", "T2_PICO", "+3V3")
R("R4", "10k", "RST_PICO", "+3V3")
R("R19", "1k", "T0_PICO", "T0_SFX")
R("R20", "1k", "T1_PICO", "T1_SFX")
R("R21", "1k", "T2_PICO", "T2_SFX")
R("R22", "1k", "RST_PICO", "RST_SFX")
JUMPER2("JP2", "2-pad solder jumper", "ACT_SFX", "ACT_PICO", default="open")
R("R5", "1k", "AUD_L", "AUD_MIX")
R("R6", "1k", "AUD_R", "AUD_MIX")
# "default bridged to the MIX side": the MIX side is side B on both.
JUMPER3("JP1", "3-pad solder jumper", common="AMP_IN_A", side_a="AUD_L", side_b="AUD_MIX", default="B")
JUMPER3("JP3", "3-pad solder jumper", common="AMP_IN_B", side_a="AUD_R", side_b="AUD_MIX", default="B")
CONN("J3", "JST-XH 3-pin", "AMP IN", [
    "AMP_IN_A",  # 1
    "GND",       # 2
    "AMP_IN_B",  # 3
])

# ===========================================================================
# 2.4 Amplifier and speaker
# The amplifier itself (Parts Express 320-699) is a separate ready-made board
# on four standoffs. It is not a soldered part, so it is not in the netlist;
# it is a note line in the parts list. It meets the carrier only at J2, J3
# and J10.
# ===========================================================================
CONN("J10", "Screw terminal 2-pin 5.08 mm", "FROM AMP", [
    "SPK_P",     # 1
    "SPK_N",     # 2
])
CONN("J11", "Pluggable terminal block 2-pin 3.81 mm", "SPEAKER", [
    "SPK_P",     # 1
    "SPK_N",     # 2
], note="board header plus its matching plug")

# ===========================================================================
# 2.5 Level shifter (U4, 74AHCT125, DIP-14 in a socket)
# Rows are in the order of the table in decisions.md.
# ===========================================================================
U4_ROWS = [
    ("14", "+5V"),                # VCC
    ("7", "GND"),                 # GND
    ("1", "GND"),                 # the four output enables
    ("4", "GND"),
    ("10", "GND"),
    ("13", "GND"),
    ("2", "RING1_3V3"),           # 1A
    ("3", "RING1_5V"),            # 1Y
    ("5", "RING2_3V3"),           # 2A
    ("6", "RING2_5V"),            # 2Y
    ("9", "RING3_3V3"),           # 3A
    ("8", "RING3_5V"),            # 3Y
    ("12", "UV_3V3"),             # 4A
    ("11", "UV_5V"),              # 4Y
]
_u4 = rows("U4", U4_ROWS)
# Written to the JSON in pin-number order.
add("U4", "ic", "74AHCT125, DIP-14",
    {pin: _u4[pin] for pin in U4_PINS if pin in _u4}
    | {pin: net for pin, net in _u4.items() if pin not in U4_PINS},
    note="in a DIP-14 socket")

R("R14", "4.7k", "RING1_3V3", "GND")
R("R15", "4.7k", "RING2_3V3", "GND")
R("R16", "4.7k", "RING3_3V3", "GND")
R("R17", "4.7k", "UV_3V3", "GND")
R("R10", "330 ohm", "RING1_5V", "RING1_DATA")
R("R11", "330 ohm", "RING2_5V", "RING2_DATA")
R("R12", "330 ohm", "RING3_5V", "LIGHT_DATA")
R("R13", "100 ohm", "UV_5V", "UV_GATE")
C("C3", "100 nF 50V", "+5V", "GND", note="ceramic; C3 sits at U4")

# ===========================================================================
# 2.6 UV light switch
# B.5 (decisions.md section 12): one 12V adapter powers everything. The UV
# branch leaves the 12V input (VIN_RAW) ahead of F1 and Q1, through its own
# fuse F2 and its own reverse guard Q3, to the DC jack J7 "UV OUT". Up to B.4,
# J7 was a 4-pin screw terminal "UV LIGHT" (1 = UV_PSU_RAW, 2 = GND,
# 3 = UV_LIGHT_P, 4 = UV_LIGHT_N) and the unfitted wire link W1 "ONE SUPPLY"
# joined VIN_RAW to UV_PSU_RAW. Both are gone; UV_PSU_RAW is merged into VIN_RAW.
# ===========================================================================
# J7 is the 5.5 x 2.5 mm version of J1's jack, Wurth 694108301002 (decisions.md
# 2.6 and section 12): the 12V adapter's 5.5 x 2.1 mm plug has a 2.1 mm hole and
# cannot go over J7's 2.5 mm centre pin, so the supply cannot be pushed into
# UV OUT by mistake. Same body and hole pattern as J1 (parts_mechanical.md 6a-2).
CONN("J7", "DC barrel jack 5.5 x 2.5 mm, centre positive (Wurth 694108301002)", "UV OUT", [
    "UV_LIGHT_P",  # 1 = centre pin (lamp plus)
    "UV_LIGHT_N",  # 2 = sleeve: the SWITCHED minus (Q2's drain), NOT ground
    None,          # 3 = switch contact, not connected
], note="J7's sleeve is the switched minus (Q2's drain), not ground")
FUSE("F2", "Resettable PTC fuse, 5 A hold (placeholder), rated 30V or more",
     "VIN_RAW", "UV_PSU_P",
     note="placeholder Bourns MF-R500 (5 A hold; about 3.9 A in a warm case); "
          "a 5 A light needs MF-R700; choose once the UV light's current is "
          "known; F2 sits on the 12V input (VIN_RAW), ahead of F1, so the UV "
          "current never flows through F1 (decisions.md section 12)")
PMOS("Q3", "IRF4905 P-MOSFET", drain="UV_PSU_P", source="UV_LIGHT_P", gate="Q3_GATE",
     note="Q3 is the reverse guard for the UV branch")
R("R24", "10k", "Q3_GATE", "GND")
ZENER("D2", "12V zener, 0.5 W", cathode="UV_LIGHT_P", anode="Q3_GATE")
NMOS("Q2", "IRLZ44N N-MOSFET", drain="UV_LIGHT_N", source="GND", gate="UV_GATE",
     note="the UV light switch")
R("R18", "10k", "UV_GATE", "GND")
DIODE("D4", "SB560 Schottky", cathode="UV_LIGHT_P", anode="UV_LIGHT_N")

# ===========================================================================
# 2.7 Buttons, switch, lights and spare header
# ===========================================================================
CONN("J4", "Pluggable terminal block 4-pin 3.81 mm", "BUTTON", [
    "+5V",         # 1
    "LIGHT_DATA",  # 2
    "GND",         # 3
    "BTN_EXT",     # 4
], note="board header plus its matching plug")
R("R26", "10k", "BTN_EXT", "+3V3")
R("R27", "2.2k", "BTN_EXT", "BTN_IN")
C("C4", "100 nF 50V", "BTN_IN", "GND", note="C4 is on the visitor button input")
DIODE("D5", "BAT85", anode="BTN_IN", cathode="+3V3",
      note="BAT85 only: a power Schottky such as 1N5819 must not be substituted; "
           "D5 clamps the visitor button input (GP14) to the 3.3V rail")
CONN("J5", "Pluggable terminal block 3-pin 3.81 mm", "RING 1 FRONT", [
    "+5V",         # 1
    "RING1_DATA",  # 2
    "GND",         # 3
], note="board header plus its matching plug")
CONN("J6", "Pluggable terminal block 3-pin 3.81 mm", "RING 2 BACK", [
    "+5V",         # 1
    "RING2_DATA",  # 2
    "GND",         # 3
])
SWITCH("SW1", "6 mm tactile button", "STAFF_BTN", "GND", note="staff button")
CONN("J8", "JST-XH 2-pin", "STAFF BTN", [
    "STAFF_EXT",   # 1
    "GND",         # 2
])
R("R28", "2.2k", "STAFF_EXT", "STAFF_BTN")
DIODE("D6", "BAT85", anode="STAFF_BTN", cathode="+3V3",
      note="D6 does the same job as D5 for the staff button input (GP15)")
# "position n: DIPn to GND"; the A side goes to DIPn, the B side to GND.
add("SW2", "dip_switch", "DIP switch, 4 positions", rows("SW2", [
    ("1A", "DIP1"), ("1B", "GND"),
    ("2A", "DIP2"), ("2B", "GND"),
    ("3A", "DIP3"), ("3B", "GND"),
    ("4A", "DIP4"), ("4B", "GND"),
]))
CONN("J9", "Pin header 1x10", "SPARE", [
    "+3V3",        # 1
    "+5V",         # 2
    "GND",         # 3
    "SPARE_GP0",   # 4
    "SPARE_GP1",   # 5
    "SPARE_GP12",  # 6
    "SPARE_GP13",  # 7
    "SPARE_GP21",  # 8
    "SPARE_GP22",  # 9
    "GND",         # 10
], note="pads only, do not buy or solder")

# ===========================================================================
# 2.8 Mounting holes
# ===========================================================================
for _ref in ("H1", "H2", "H3", "H4"):
    HOLE(_ref, "M3 mounting hole, 3.2 mm, board to case")
BOM_NOTE["H1"] = "drilled holes, not a purchased part; one near each corner"
for _ref in ("H5", "H6", "H7", "H8"):
    HOLE(_ref, "M2.5 mounting hole, 2.7 mm, amplifier standoff")
BOM_NOTE["H5"] = ("drilled holes, not a purchased part; a 76.2 x 43.94 mm rectangle "
                  "from the Parts Express 320-699 drawing. The amp's own holes are "
                  "drawn as 2.79 mm, so M3 is not confirmed to fit")

# ===========================================================================
# Parts list lines for things that are not in the netlist: sockets, headers,
# the amplifier board and the hardware that holds it. (Refs, Qty, Kind, Value,
# Notes.) Refs is empty because none of these has a reference on the board.
# ===========================================================================
EXTRA_BOM_ROWS = [
    ("", 2, "socket", "Female header 1x20, 2.54 mm",
     "for the Pico U1, one per side"),
    ("", 1, "socket", "DIP-14 IC socket",
     "for U4 (74AHCT125)"),
    ("", 2, "socket", "Female header 1x11, 2.54 mm",
     "for the sound board U2, one per row; 2 rows x 11 pins is from "
     "design/parts_mechanical.md section 2, decisions.md does not give it"),
    ("", 1, "socket", "Female header 1x5, 2.54 mm",
     "for the regulator U3, one position per hole (PG, EN, VIN, GND, VOUT): the "
     "Pololu uses all five, the Murata the VIN, GND, VOUT three"),
    ("", 1, "amplifier board", "Parts Express 320-699 (TPA3116D2 2x50W with volume knob)",
     "NOT A SOLDERED PART. A ready-made board bolted to the carrier on four "
     "standoffs at H5 to H8. It connects by three short jumpers only: J2 (AMP PWR) "
     "to its power terminal (the middle pair of its six screws: PWR+, PWR-); "
     "J3 (AMP IN) to its 3-pin line-in connector (L+, G, R+) with the 3-pin cable "
     "that comes with the amp; its RIGHT speaker output (the top pair of its six "
     "screws: R-, R+) to J10 (FROM AMP)"),
    ("", 4, "standoff", "M2.5 standoff for the amplifier board",
     "one per hole H5 to H8 (2.7 mm holes). decisions.md does not give the "
     "height: it must clear the parts (up to 3 mm) allowed under the amplifier"),
    ("", 8, "screw", "M2.5 screw for the amplifier standoffs",
     "two per standoff (one from under the carrier, one through the amplifier), "
     "assuming female-female standoffs; with male-female standoffs use 4 screws "
     "and 4 nuts instead. decisions.md does not give the length"),
]


# ===========================================================================
# Self-checks. They run every time. Any failure stops the run before a file
# is written.
# ===========================================================================
def pins_on_nets(parts):
    """net name -> list of "REF.pin" strings, in board order."""
    nets = {}
    for ref, part in parts.items():
        for pin, net in part["pins"].items():
            if net is not None:
                nets.setdefault(net, []).append("%s.%s" % (ref, pin))
    return nets


def expected_pins(ref, part):
    """The exact pin names this part must have, or None if it cannot be told."""
    kind = part["kind"]
    if kind in PINS_BY_KIND:
        return PINS_BY_KIND[kind]
    if kind == "connector":
        if ref not in CONNECTOR_PIN_COUNT:
            return None
        return [str(n) for n in range(1, CONNECTOR_PIN_COUNT[ref] + 1)]
    if kind == "module" and ref == "U1":
        return PICO_PINS
    if kind == "module" and ref == "U2":
        return SFX_PINS
    if kind == "ic" and ref == "U4":
        return U4_PINS
    return None


def self_check():
    problems = PROBLEMS  # anything the helpers already found

    # A. Every part has every pin of its kind, and no pin it should not have.
    for ref, part in PARTS.items():
        want = expected_pins(ref, part)
        if want is None:
            problems.append("%s: no pin list is known for kind %r" % (ref, part["kind"]))
            continue
        have = list(part["pins"])
        missing = [p for p in want if p not in have]
        extra = [p for p in have if p not in want]
        if missing:
            problems.append("%s (%s) is missing pin(s): %s" % (ref, part["kind"], ", ".join(missing)))
        if extra:
            problems.append("%s (%s) has unexpected pin(s): %s" % (ref, part["kind"], ", ".join(extra)))

    # B. The Pico has 40 pins.
    if len(PICO_PINS) != 40 or len(set(PICO_PINS)) != 40:
        problems.append("the Pico pin list must hold 40 different names, it holds %d" % len(set(PICO_PINS)))
    if len(PARTS["U1"]["pins"]) != 40:
        problems.append("U1 (the Pico) must have 40 pins, it has %d" % len(PARTS["U1"]["pins"]))
    #    The sound board has 2 rows x 11 = 22 pins, every ground pin on GND.
    if len(set(SFX_PINS)) != 22 or len(PARTS["U2"]["pins"]) != 22:
        problems.append("U2 (the sound board) must have 22 pins, it has %d" % len(PARTS["U2"]["pins"]))
    for pin, net in PARTS["U2"]["pins"].items():
        if pin.startswith("GND") and net != "GND":
            problems.append("U2 pin %s must be on GND, it is on %r" % (pin, net))

    # C. No net name that is not in KNOWN_NETS (catches typos).
    if len(set(KNOWN_NETS)) != len(KNOWN_NETS):
        problems.append("KNOWN_NETS lists a name twice")
    for ref, part in PARTS.items():
        for pin, net in part["pins"].items():
            if net is None:
                continue
            if not isinstance(net, str) or net not in KNOWN_NETS:
                problems.append("%s pin %s is on %r, which is not a known net" % (ref, pin, net))

    # D. Every known net is used (catches a row that was left out).
    nets = pins_on_nets(PARTS)
    for net in KNOWN_NETS:
        if net not in nets:
            problems.append("net %s is declared but no pin is on it" % net)

    # E. Every net has at least two pins, unless it is on the allowed list.
    single = sorted(net for net, pins in nets.items() if len(pins) < 2)
    for net in single:
        if net not in ALLOWED_SINGLE_PIN_NETS:
            problems.append("net %s touches only one pin (%s)" % (net, nets[net][0]))
    for net in ALLOWED_SINGLE_PIN_NETS:
        if net not in single:
            problems.append("net %s is on the single-pin list but is not a single-pin net" % net)

    # F. Only J9 is not fitted (B.5 deleted W1), and an unfitted link is open.
    unfitted = [ref for ref, part in PARTS.items() if not part["fitted"]]
    if sorted(unfitted) != sorted(NOT_FITTED):
        problems.append("not-fitted parts should be %s, found %s" % (sorted(NOT_FITTED), sorted(unfitted)))
    for ref in unfitted:
        if PARTS[ref]["kind"] == "jumper2" and PARTS[ref].get("default") != "open":
            problems.append("%s is not fitted, so its default must be open" % ref)

    # G. Retired part numbers stay retired.
    for ref in RETIRED_REFS:
        if ref in PARTS:
            problems.append("%s was retired in decisions.md section 1 and must not be used" % ref)

    # H. The speaker nets touch J10 and J11 only.
    for net in SPEAKER_NETS:
        for where in nets.get(net, []):
            if where.split(".")[0] not in SPEAKER_PARTS:
                problems.append("%s must touch only J10 and J11, but is on %s" % (net, where))

    # I. Connectors carry a label, jumpers say how they are built.
    for ref, part in PARTS.items():
        kind = part["kind"]
        if kind == "connector" and not (isinstance(part.get("label"), str) and part["label"]):
            problems.append("%s: a connector needs a label (decisions.md gives one for each)" % ref)
        if kind == "jumper2" and part.get("default") not in ("open", "closed"):
            problems.append("%s: default must be open or closed" % ref)
        if kind == "jumper3" and part.get("default") not in ("A", "B", "open"):
            problems.append("%s: default must be A, B or open" % ref)

    # J. Every capacitor carries its voltage rating in its value text.
    for ref, part in PARTS.items():
        if (part["kind"] in ("capacitor", "capacitor_polarised")
                and not re.search(r"\d+ ?V\b", part["value"])):
            problems.append("%s: value %r has no voltage rating" % (ref, part["value"]))

    # K. D5 and D6 must stay low-leakage small-signal Schottkys (decisions.md 2.7
    #    and section 7 row 2): never the 1N5819 used for D3.
    for ref in ("D5", "D6"):
        if "1N5819" in PARTS[ref]["value"]:
            problems.append("%s must not be a 1N5819 (decisions.md 2.7: BAT85, chosen for low leakage)" % ref)

    if problems:
        print("SELF-CHECK FAILED, nothing was written:", file=sys.stderr)
        for line in problems:
            print("  - " + line, file=sys.stderr)
        sys.exit(1)

    return nets, single


# ===========================================================================
# Output
# ===========================================================================
def natural(ref):
    """Sort key so that R2 comes before R10."""
    m = re.match(r"([A-Za-z]+)(\d+)(.*)", ref)
    return (m.group(1), int(m.group(2)), m.group(3)) if m else (ref, 0, "")


def bom_rows():
    groups = {}  # (kind, value, fitted) -> refs, in order of first appearance
    for ref, part in PARTS.items():
        groups.setdefault((part["kind"], part["value"], part["fitted"]), []).append(ref)

    out = []
    for (kind, value, fitted), refs in groups.items():
        refs = sorted(refs, key=natural)
        notes = []
        if not fitted:
            notes.append("NOT FITTED as built")
        if kind == "connector":
            notes.append("labels: " + ", ".join(
                '%s "%s"' % (r, PARTS[r]["label"]) if PARTS[r]["label"]
                else "%s (no label given in decisions.md)" % r
                for r in refs))
        if kind == "resistor":
            notes.append(RESISTOR_TYPE)
        if kind in ("jumper2", "jumper3"):
            pads = "copper pads on the board, not a purchased part; " if "solder jumper" in value else ""
            notes.append(pads + "as built: " + ", ".join(
                "%s %s" % (r, {"open": "open", "closed": "closed"}.get(
                    PARTS[r]["default"], "bridged to side " + PARTS[r]["default"]))
                for r in refs))
        for r in refs:
            if r in BOM_NOTE and BOM_NOTE[r] not in notes:
                notes.append(BOM_NOTE[r])
        out.append((", ".join(refs), len(refs), kind, value, "; ".join(notes)))
    return out + EXTRA_BOM_ROWS


def parse_args(argv):
    """--out FOLDER, --bom and --nets. Anything else stops the run."""
    out, bom, list_nets = HERE, False, False
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--out" and i + 1 < len(argv):
            out = Path(argv[i + 1]).resolve()
            i += 2
            continue
        if arg.startswith("--out="):
            out = Path(arg[len("--out="):]).resolve()
        elif arg == "--bom":
            bom = True
        elif arg == "--nets":
            list_nets = True
        else:
            print("unknown argument %r; use --out FOLDER, --bom, --nets" % arg, file=sys.stderr)
            sys.exit(2)
        i += 1
    if not out.is_dir():
        print("--out: %s is not a folder" % out, file=sys.stderr)
        sys.exit(2)
    return out, bom, list_nets


def main():
    out, write_bom, list_nets = parse_args(sys.argv[1:])
    nets, single = self_check()

    netlist = {"board": BOARD, "parts": PARTS}
    with open(out / "netlist.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(netlist, f, indent=2)
        f.write("\n")
    written = ["netlist.json"]

    if write_bom:
        with open(out / "bom.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["Refs", "Qty", "Kind", "Value", "Notes"])
            w.writerows(bom_rows())
        written.append("bom.csv")

    fitted_parts = {ref: part for ref, part in PARTS.items() if part["fitted"]}
    fitted_nets = pins_on_nets(fitted_parts)
    lean = sorted(net for net in nets if len(fitted_nets.get(net, [])) < 2)

    print("%s" % BOARD)
    print("parts: %d (%d fitted, not fitted: %s)" % (
        len(PARTS), len(fitted_parts), ", ".join(NOT_FITTED) or "none"))
    print("nets:  %d" % len(nets))
    print("single-pin nets (%d): %s" % (len(single), ", ".join(single) or "none"))
    print("nets with fewer than two pins once not-fitted parts are left out (%d): %s" % (
        len(lean), ", ".join(lean) or "none"))
    print("self-checks passed; wrote %s in %s" % (" and ".join(written), out))

    if list_nets:
        print()
        for net in KNOWN_NETS:
            print("%-12s %s" % (net, "  ".join(nets[net])))


if __name__ == "__main__":
    main()
