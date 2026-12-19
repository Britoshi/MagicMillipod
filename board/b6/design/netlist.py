#!/usr/bin/env python3
"""
MagicMillipod carrier board, revision B.6: wiring list (netlist).

The board is a shield on an ELEGOO Mega 2560 R3 (exhibit controller).

Source of truth: b6/design/decisions.md, revision 3, with its one "rev 3.1"
edit in section 13 (that edit changes a test limit, not a connection).
Every part table in that file has a "Connections" column (section 7.3 has
"Anode" and "Cathode" columns, section 9.1 a "Pins to nets" column). This file
transcribes those tables, section by section and row by row in the same order,
so a person can check it against decisions.md line by line. Nothing in here is
a design decision.

Where decisions.md is ambiguous, self-contradictory or incomplete for a
connection, the reading taken is marked with a comment starting "# READING:".

The Mega pin map (which Mega pin carries which net) is b6/design/PINS.md. The
self-checks read PINS.md and decisions.md at run time, so they check this file
against the sources, not against a copy typed in here.

The pin-key spellings (which key stands for which datasheet pin) are listed
in b6/design/PINKEYS.md. The structure and JSON schema follow B.5's
design/netlist.py and design/netlist.json:
    {"board": ..., "parts": {REF: {"kind", "value", "fitted",
                                   "label" (connectors), "pins": {KEY: NET or null}}}}

Run it with:    python3 -I netlist.py [--out FOLDER] [--nets]
By default it writes ONE file next to itself:
    netlist.json    every part, every pin, and the net each pin is on
Options:
    --out FOLDER    write into FOLDER instead (to compare a fresh run with the
                    netlist.json next to this file without touching it)
    --nets          also list every net and its pins
If any self-check fails it prints what is wrong, writes nothing, and exits
with an error.

Standard library only.
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARD = "MagicMillipod carrier rev B.6"
DECISIONS_MD = HERE / "decisions.md"
PINS_MD = HERE / "PINS.md"

# ---------------------------------------------------------------------------
# Every net name that is allowed to appear, grouped by decisions.md section.
# A name used below that is not in this list is a typo and stops the run. A
# name in this list that is never used means a row was left out, and also
# stops the run. The "power" group must match POWER_SOURCES further down.
# ---------------------------------------------------------------------------
NET_GROUPS = {
    "power": [
        "VIN_SETUP", "VIN_SETUP_F", "VIN_PROT", "V8_REG", "VIN_MEGA",
        "+5V", "+5V_SFX", "+5V_MEGA", "GND",
        "UV_IN", "UV_IN_F", "UV_12V", "PGND_UV",
        "FR_IN", "FR_IN_F", "FR_24V", "FR_OUT_P", "PGND_FR",
    ],
    # 2.1 SETUP guard
    "setup": ["VCAP_S", "OV_S", "GATE_S", "SRC_S", "DVDT_S_D", "DVDT_S"],
    # 3.1 power LED
    "rails": ["LED1_A"],
    # 4.1 UV path
    "uv": ["VCAP_UV", "OV_UV", "GATE_UV", "SRC_UV", "DVDT_UV_D", "DVDT_UV",
           "UV_SW", "UV_GATE", "UV_DRV_OUT", "LED2_A"],
    # 4.4 gate driver
    "driver": ["UV_PWM", "UV_DRV", "FRIDGE_PWM", "FR_DRV", "FR_DRV_OUT"],
    # 5.1 fridge path
    "fridge": ["VCAP_FR", "OV_FR", "GATE_FR", "SRC_FR", "DVDT_FR_D", "DVDT_FR",
               "FR_SW", "FR_GATE", "LED3_A"],
    # 7 sound board (sound-board side carries _3V3, PINS.md request 4)
    "sound": [
        "SFX_TX_3V3", "SFX_RX", "SFX_UG_3V3", "SFX_VOLUP_3V3", "SFX_VOLDN_3V3",
        "SFX_RST_3V3", "SFX_T0_3V3", "SFX_T1_3V3", "SFX_T2_3V3", "SFX_ACT_3V3",
        "SFX_RST", "SFX_UG", "SFX_VOLUP", "SFX_VOLDN", "SFX_T0", "SFX_T1", "SFX_T2",
        "SFX_TX_B", "SFX_ACT_B", "SFX_TX", "SFX_ACT",
        "SPK_P", "SPK_N",
    ],
    # 8 buttons, 8.1 rings
    "buttons": ["BTN_EXT", "BTN_IN", "STAFF_EXT", "STAFF_BTN", "VOL_UP", "VOL_DN",
                "DIP1", "DIP2", "DIP3", "DIP4"],
    "rings": ["RING1_DATA", "RING2_DATA", "RING3_DATA",
              "RING1_BUF", "RING2_BUF", "RING3_BUF",
              "RING1_OUT", "RING2_OUT", "LIGHT_DATA"],
    # 9.1 sense divider, 9.2 spare header
    "mega": ["VIN_SENSE",
             "SPARE_D16", "SPARE_D17", "SPARE_D20", "SPARE_D21",
             "SPARE_D44", "SPARE_D45", "SPARE_A2"],
}
KNOWN_NETS = [net for group in NET_GROUPS.values() for net in group]

# Nets that are MEANT to touch only one pin, each with its reason. There are
# none: every net in decisions.md joins at least two pins (each test point sits
# on a net that also has parts on it, and each J9 spare pin also lands on a
# Mega header pin).
ALLOWED_SINGLE_PIN_NETS = {}

# Every power net and the pin(s) that source it. Each net must have at least
# one of these pins on it, on a fitted part.
POWER_SOURCES = {
    "VIN_SETUP": ["J1.centre"],               # SETUP 9 V adapter, 2.1
    "VIN_SETUP_F": ["F1.2"],
    "VIN_PROT": ["Q2.D"],                     # output side of the SETUP guard
    "V8_REG": ["U11.OUT"],
    "VIN_MEGA": ["D7.K"],
    "+5V": ["U3.VOUT"],
    "+5V_SFX": ["U5.VOUT"],
    "+5V_MEGA": ["J16.5V", "J19.5V_1", "J19.5V_2"],   # the Mega's own 5 V
    "GND": ["J1.sleeve"],                     # SETUP minus, the star (3.3)
    "UV_IN": ["J2.centre"],                   # UV 12 V supply, 4.1
    "UV_IN_F": ["F2.2"],
    "UV_12V": ["Q4.D"],                       # output side of the UV guard
    "PGND_UV": ["J2.sleeve"],                 # UV supply minus
    "FR_IN": ["J3.centre"],                   # fridge 24 V supply, 5.1
    "FR_IN_F": ["F3.2"],
    "FR_24V": ["Q7.D"],                       # output side of the fridge guard
    "FR_OUT_P": ["F4.2"],
    "PGND_FR": ["J3.sleeve"],                 # fridge supply minus
}

# Nets that decisions.md says reach only certain parts. Each entry is the full
# set of parts allowed on the net (the net's own source and test point included).
EXCLUSIVE_NETS = {
    "SPK_P": {"J10", "J11"},                  # 7.5: "touch only J10 and J11"
    "SPK_N": {"J10", "J11"},
    "VIN_MEGA": {"D7", "TP2", "J16"},         # 2.1: "goes only to the Mega's VIN pin"
    "+5V_SFX": {"U5", "C8", "C9", "TP4", "U2"},   # 3.1: "feeds only the sound board's Vin pin"
    # 4.1: "UV_12V feeds only C15-C18, D4, R11 and J7" (plus Q4, its source, and TP6)
    "UV_12V": {"Q4", "C15", "C16", "C17", "C18", "D4", "R11", "J7", "TP6"},
}

# Parts that have their place on the board but are not fitted as built.
NOT_FITTED = ["J9"]        # 9.2: "J9 spare header (1x10, 2.54 mm, not fitted)"

# Refs that decisions.md lists as removed. None: section 16 says "Removed
# parts: none" and section 17 says "no ref was added, removed or reused".
REMOVED_REFS = []

# Refs that are in decisions.md but in no part table (a table with a "Ref"
# column and a Connections / Anode / Pins-to-nets column). Each is a READING.
TEXT_ONLY_REFS = {
    "U2": "section 7 heading; its pins are in the 7.2 pin table, which has no Ref column",
    "J9": "section 9.2 heading; its pins are in the 9.2 pin table, which has no Ref column",
    "TP10": "section 9.3 test-point list only (TP10 GND)",
    **{"H%d" % n: "section 9.3 hole list only" for n in range(1, 13)},
}

# The four barrel jacks whose part is still OPEN (14.1). Their value must say so.
OPEN_PARTS = ["J2", "J3"]   # rev 3.2 (main agent): J7 and J12 decided by O7 (decisions.md 14.3, 17.1)

# Net-like CAPITALS in decisions.md that are not nets (symbols and file names).
NOT_NETS = {"B6_PLAN", "CS_3091_UV", "C_OUT", "DUTY_MIN", "I_CP", "I_GATE",
            "I_INRUSH", "I_R", "T_DRV_EN", "V_OV"}

# ---------------------------------------------------------------------------
# Pin keys each kind of part must have (exactly these, no more, no fewer).
# The datasheet pin each key stands for is in PINKEYS.md.
# ---------------------------------------------------------------------------
PINS_BY_KIND = {
    "resistor": ["1", "2"],
    "capacitor": ["1", "2"],
    "capacitor_polarised": ["1", "2"],        # 1 = plus, 2 = minus
    "fuse": ["1", "2"],
    "fuse_holder": ["1", "2"],
    "net_tie": ["1", "2"],
    "jumper2": ["1", "2"],
    "tactile_switch": ["1", "2"],
    "testpoint": ["1"],
    "tvs_bidirectional": ["1", "2"],          # 1 = line side
    "diode": ["A", "K"],
    "led": ["A", "K"],
    "nmos": ["G", "D", "S"],
    "barrel_jack": ["centre", "sleeve", "switch"],
    "dip_switch": ["1A", "1B", "2A", "2B", "3A", "3B", "4A", "4B"],
    "regulator": ["VIN", "GND", "VOUT"],      # Murata OKI-78SR pins 1, 2, 3
    "hole": [],
}

# ICs: keys in pin-number order (pin 1 first).
LM74502_PINS = ["EN/UVLO", "GND", "NC", "VCAP", "VS", "GATE", "OV", "SRC"]       # SOT-23-8, 1-8
UCC27524A_PINS = ["ENA", "INA", "GND", "INB", "OUTB", "VDD", "OUTA", "ENB"]      # SOIC-8, 1-8
# 74AHCT125, DIP-14, pins 1-14. decisions.md names the four enables "OE"
# together, so they carry their pin number (the datasheet's 1OE..4OE).
AHCT125_PINS = ["OE_1", "1A", "1Y", "OE_4", "2A", "2Y", "GND",
                "3Y", "3A", "OE_10", "4Y", "4A", "OE_13", "VCC"]
# LM2937ES, TO-263: pin 1, pin 2, pin 3, then the tab.
LM2937_PINS = ["IN", "GND_2", "OUT", "GND_TAB"]

# U2, the Adafruit 2217 sound board: two 1x14 rows, in physical order
# (FACTS.md section 4; decisions.md 7.2 gives the ground positions:
# "top row pins 2, 11, 14; bottom row last pin"). Keys follow B.5's U2
# entry: upper case, triggers as T0..T10, grounds numbered GND_1..GND_4 in
# physical order.
SFX_PINS = (
    ["VIN", "GND_1", "BUS", "PB", "TX", "RX", "UG", "VOL+", "VOL-", "CS",
     "GND_2", "R", "L", "GND_3"]                                   # top row 1-14
    + ["RST"] + ["T%d" % n for n in range(11)] + ["ACT", "GND_4"]  # bottom row 1-14
)

# J13-J19, the shield's male headers into the Mega's sockets (decisions.md
# 9.1; positions from FACTS.md section 5). Keys are the Mega's own pin names,
# in physical order along each header. A name the Mega uses twice on one
# header carries its position on that header.
MEGA_HEADER_PINS = {
    "J13": ["SCL", "SDA", "AREF", "GND", "D13", "D12", "D11", "D10", "D9", "D8"],
    "J14": ["D%d" % n for n in range(7, -1, -1)],                  # D7 ... D0
    "J15": ["D%d" % n for n in range(14, 22)],                     # D14 ... D21
    "J16": ["NC", "IOREF", "RESET", "3V3", "5V", "GND_6", "GND_7", "VIN"],
    "J17": ["A%d" % n for n in range(0, 8)],
    "J18": ["A%d" % n for n in range(8, 16)],
    # 2x18: position 2k-1 on the x 93.98 column, 2k on the x 96.52 column,
    # row k counted from y 50.80. So the 5V pair is 1, 2; Dn is position
    # n - 19; the GND pair is 35, 36.
    "J19": ["5V_1", "5V_2"] + ["D%d" % n for n in range(22, 54)] + ["GND_35", "GND_36"],
}

# Expected pin keys for parts whose list is per part rather than per kind.
PINS_BY_REF = {
    "U2": SFX_PINS,
    "U4": AHCT125_PINS, "U6": AHCT125_PINS,
    "U7": UCC27524A_PINS,
    "U8": LM74502_PINS, "U9": LM74502_PINS, "U10": LM74502_PINS,
    "U11": LM2937_PINS,
    **MEGA_HEADER_PINS,
}

# How many pins each numbered connector has, read from its description.
CONNECTOR_PIN_COUNT = {"J4": 4, "J5": 3, "J6": 3, "J8": 2, "J9": 10, "J10": 2, "J11": 2}

# ---------------------------------------------------------------------------
# Small helpers, one per kind of part. Each mirrors the wording used in
# decisions.md so the calls below read like its tables.
# ---------------------------------------------------------------------------
PARTS = {}       # ref -> part, in decisions.md order
PROBLEMS = []    # filled by the helpers and by the self-checks


def add(ref, kind, value, pins, **extra):
    if ref in PARTS:
        PROBLEMS.append("%s is defined twice" % ref)
    part = {"kind": kind, "value": value, "fitted": ref not in NOT_FITTED}
    part.update(extra)
    part["pins"] = pins
    PARTS[ref] = part


def rows(ref, pairs):
    """Turn (pin, net) rows into a pin table, refusing a pin listed twice."""
    pins = {}
    for pin, net in pairs:
        if pin in pins:
            PROBLEMS.append("%s: pin %s is listed twice" % (ref, pin))
        pins[pin] = net
    return pins


def ordered(ref, pairs, order):
    """rows(), then written in the given physical order. Pins not in the
    order are kept at the end, where the pin-list check reports them."""
    table = rows(ref, pairs)
    out = {pin: table[pin] for pin in order if pin in table}
    out.update({pin: net for pin, net in table.items() if pin not in order})
    return out


def R(ref, value, a, b):
    """Resistor described as "a to b": pin 1 = a, pin 2 = b."""
    add(ref, "resistor", value, {"1": a, "2": b})


def C(ref, value, a, b):
    """Non-polarised capacitor, "a to b": pin 1 = a, pin 2 = b."""
    add(ref, "capacitor", value, {"1": a, "2": b})


def CE(ref, value, a, b):
    """Electrolytic capacitor, "a to b": pin 1 = a (plus), pin 2 = b (minus).
    In every electrolytic row of decisions.md the first net is the plus side."""
    add(ref, "capacitor_polarised", value, {"1": a, "2": b})


def FUSE(ref, value, a, b):
    add(ref, "fuse", value, {"1": a, "2": b})


def FUSE_HOLDER(ref, value, a, b):
    add(ref, "fuse_holder", value, {"1": a, "2": b})


def TVS(ref, value, line, ret):
    """Bidirectional TVS, "line to return": 1 = line side, 2 = return side."""
    add(ref, "tvs_bidirectional", value, {"1": line, "2": ret})


def DIODE(ref, value, anode, cathode):
    add(ref, "diode", value, {"A": anode, "K": cathode})


def LED(ref, value, anode, cathode, label=""):
    # rev 3.2 labels (main agent): the front-panel name goes in "label", as for connectors.
    add(ref, "led", value, {"A": anode, "K": cathode}, label=label)


def NMOS(ref, value, drain, source, gate):
    add(ref, "nmos", value, {"G": gate, "D": drain, "S": source})


def TP(ref, net):
    add(ref, "testpoint", "test point", {"1": net})


def NETTIE(ref, value, a, b):
    add(ref, "net_tie", value, {"1": a, "2": b})


def SWITCH(ref, value, a, b, label=""):
    add(ref, "tactile_switch", value, {"1": a, "2": b}, label=label)


def JUMPER2(ref, value, a, b, default):
    add(ref, "jumper2", value, {"1": a, "2": b}, default=default)


def JACK(ref, value, label, centre, sleeve, switch=None):
    add(ref, "barrel_jack", value, {"centre": centre, "sleeve": sleeve, "switch": switch},
        label=label)


def CONN(ref, value, label, nets):
    """Numbered connector: nets[0] is pin 1, nets[1] is pin 2, and so on."""
    add(ref, "connector", value, {str(i + 1): net for i, net in enumerate(nets)}, label=label)


def REGULATOR(ref, value, vin, gnd, vout):
    add(ref, "regulator", value, {"VIN": vin, "GND": gnd, "VOUT": vout})


def IC(ref, value, order, pairs):
    add(ref, "ic", value, ordered(ref, pairs, order))


def MODULE(ref, value, order, pairs):
    add(ref, "module", value, ordered(ref, pairs, order))


def MEGA_HEADER(ref, value, pairs):
    add(ref, "mega_header", value, ordered(ref, pairs, MEGA_HEADER_PINS[ref]), label=None)


def HOLE(ref, value):
    add(ref, "hole", value, {})


NTMFS = "onsemi NTMFS5C628NLT1G N-MOSFET, 60 V, DFN5 5 x 6 mm (SO-8FL)"
LM74502 = "TI LM74502DDFR ideal-diode / over-voltage controller, SOT-23-8"
SMBJ28CA = "Littelfuse SMBJ28CA TVS, bidirectional, VRWM 28 V, 600 W, SMB"
OKI = "Murata OKI-78SR-5/1.5-W36-C, 5 V 1.5 A switching regulator module (3-pin)"
AHCT125 = "TI SN74AHCT125N, DIP-14 (in a socket)"

# ===========================================================================
# 2.1 SETUP input (9 V)
# ===========================================================================
JACK("J1", "Same Sky PJ-063AH DC jack, 5.5 x 2.1 mm (2.0 mm pin), 8 A 24 V",
     "SETUP 9V", centre="VIN_SETUP", sleeve="GND", switch=None)   # "switch contact NC"
FUSE("F1", "Bourns MF-R300 resettable fuse, 30 V, hold 3.00 A", "VIN_SETUP", "VIN_SETUP_F")
TVS("D1", SMBJ28CA, "VIN_SETUP_F", "GND")
C("C1", "1 uF 50 V X7R 1206", "VIN_SETUP_F", "GND")
IC("U8", LM74502, LM74502_PINS, [
    ("EN/UVLO", "VIN_SETUP_F"),   # 1
    ("GND", "GND"),               # 2
    ("NC", None),                 # 3
    ("VCAP", "VCAP_S"),           # 4
    ("VS", "VIN_SETUP_F"),        # 5
    ("GATE", "GATE_S"),           # 6
    ("OV", "OV_S"),               # 7
    ("SRC", "SRC_S"),             # 8
])
C("C2", "0.47 uF 25 V X7R 0805 (VCAP)", "VCAP_S", "VIN_SETUP_F")
R("R1", "113k 1 % 100 ppm/K 0805", "VIN_SETUP_F", "OV_S")
R("R2", "10.0k 1 % 100 ppm/K 0805", "OV_S", "GND")
C("C3", "10 nF 50 V X7R 0805", "OV_S", "GND")
NMOS("Q1", NTMFS + " (input side: blocks over-voltage)",
     drain="VIN_SETUP_F", source="SRC_S", gate="GATE_S")
NMOS("Q2", NTMFS + " (output side: blocks reverse polarity and back-feed)",
     drain="VIN_PROT", source="SRC_S", gate="GATE_S")
DIODE("D16", "1N4148W SOD-123 (dv/dt diode)", anode="GATE_S", cathode="DVDT_S_D")
R("R37", "1k 0805", "DVDT_S_D", "DVDT_S")
C("C32", "22 nF 50 V X7R (Cdvdt)", "DVDT_S", "GND")
R("R38", "10M 0805 (bleeds C32)", "DVDT_S", "GND")
CE("C4", "100 uF 35 V electrolytic, general purpose", "VIN_PROT", "GND")
# READING: decisions.md 2.1 writes U11's pins as "1 IN = VIN_PROT; 2 and tab
# GND = GND; 3 OUT = V8_REG". The name GND is used twice (pin 2 and the tab),
# so the two get the keys GND_2 and GND_TAB, both on GND.
IC("U11", "TI LM2937ES-8.0/NOPB, 8 V 500 mA LDO, TO-263 (KTT); tab on at least 600 mm2 of copper",
   LM2937_PINS, [
       ("IN", "VIN_PROT"),        # 1
       ("GND_2", "GND"),          # 2
       ("GND_TAB", "GND"),        # tab
       ("OUT", "V8_REG"),         # 3
   ])
C("C35", "1 uF 50 V X7R 1206 (at U11's input)", "VIN_PROT", "GND")
CE("C34", "22 uF 50 V electrolytic (at U11's output)", "V8_REG", "GND")
R("R42", "1k 0.25 W (bleed)", "V8_REG", "GND")
DIODE("D7", "1N5819 Schottky, 40 V 1 A", anode="V8_REG", cathode="VIN_MEGA")
TP("TP1", "VIN_PROT")             # "TP1 = VIN_PROT, TP2 = VIN_MEGA"
TP("TP2", "VIN_MEGA")

# ===========================================================================
# 3.1 Our 5 V rails: +5V (rings) and +5V_SFX (sound board)
# ===========================================================================
# decisions.md writes the OKI pins "1 Vin, 2 GND, 3 Vout"; the keys are
# VIN, GND, VOUT as in B.5's U3.
REGULATOR("U3", OKI, vin="VIN_PROT", gnd="GND", vout="+5V")
CE("C5", "22 uF 50 V electrolytic (at U3's input)", "VIN_PROT", "GND")
CE("C6", "470 uF 16 V general-purpose electrolytic (NOT low-ESR)", "+5V", "GND")
REGULATOR("U5", OKI, vin="VIN_PROT", gnd="GND", vout="+5V_SFX")
CE("C7", "22 uF 50 V electrolytic (at U5's input)", "VIN_PROT", "GND")
CE("C8", "220 uF 16 V general-purpose electrolytic (at the sound board's Vin pin)",
   "+5V_SFX", "GND")
C("C9", "100 nF 50 V X7R (at the sound board's Vin pin)", "+5V_SFX", "GND")
LED("LED1", 'green 3 mm LED, "5V"', anode="LED1_A", cathode="GND", label="5V")
R("R5", "1k 0805", "+5V", "LED1_A")
# "TP3, TP4, TP5 | test points | +5V, +5V_SFX, +5V_MEGA": paired in order
# (section 9.3 lists the same pairs).
TP("TP3", "+5V")
TP("TP4", "+5V_SFX")
TP("TP5", "+5V_MEGA")

# ===========================================================================
# 4.1 UV path (12 V)
# ===========================================================================
# The brief keys every barrel jack centre / sleeve / switch; the GlobTek jacks
# have no switch contact ("two terminals"), so switch is null.
JACK("J2", "OPEN (bound after the UV plug photo): GlobTek JACK-C-PC-10A-RA(R) (2.0 mm pin) "
           "or JACK-L-PC-10A-RA(R) (2.5 mm pin), one shared footprint, 10 A 50 V DC",
     "UV 12V IN", centre="UV_IN", sleeve="PGND_UV")
FUSE("F2", "Littelfuse ATOF blade fuse, 32 V: 7.5 A (028707.5PXCN) or 10 A (0287010.PXCN), "
           "chosen on the bench from the reel current; sits in XF2",
     "UV_IN", "UV_IN_F")
# READING: decisions.md 4.1 gives XF2 (the fuse holder) only "holds F2", no
# nets. Its two clips are the board pads F2's blades plug into, so XF2 gets
# F2's two nets: clip 1 = UV_IN, clip 2 = UV_IN_F.
FUSE_HOLDER("XF2", "Keystone 3557-2 PCB fuse holder, ATO (20 A taken); holds F2",
            "UV_IN", "UV_IN_F")
TVS("D2", SMBJ28CA, "UV_IN_F", "PGND_UV")
C("C11", "1 uF 50 V X7R 1206", "UV_IN_F", "PGND_UV")
IC("U9", LM74502, LM74502_PINS, [
    ("EN/UVLO", "UV_IN_F"),       # 1
    ("GND", "PGND_UV"),           # 2
    ("NC", None),                 # 3
    ("VCAP", "VCAP_UV"),          # 4
    ("VS", "UV_IN_F"),            # 5
    ("GATE", "GATE_UV"),          # 6
    ("OV", "OV_UV"),              # 7
    ("SRC", "SRC_UV"),            # 8
])
C("C12", "0.47 uF 25 V X7R", "VCAP_UV", "UV_IN_F")
R("R6", "113k 1 % 100 ppm/K 0805", "UV_IN_F", "OV_UV")
R("R7", "10.0k 1 % 100 ppm/K 0805", "OV_UV", "PGND_UV")
C("C13", "10 nF 50 V", "OV_UV", "PGND_UV")
NMOS("Q3", NTMFS + " (input side); drain pad on at least 645 mm2 of UV_IN_F copper",
     drain="UV_IN_F", source="SRC_UV", gate="GATE_UV")
NMOS("Q4", NTMFS + " (output side); drain pad on at least 645 mm2 of UV_12V copper",
     drain="UV_12V", source="SRC_UV", gate="GATE_UV")
DIODE("D17", "1N4148W SOD-123 (dv/dt diode)", anode="GATE_UV", cathode="DVDT_UV_D")
R("R8", "1k 0805 (RG)", "DVDT_UV_D", "DVDT_UV")
C("C14", "220 nF 50 V X7R (Cdvdt)", "DVDT_UV", "PGND_UV")
R("R39", "10M 0805", "DVDT_UV", "PGND_UV")
# "C15, C16, C17 | ... | UV_12V to PGND_UV": one row, three parts.
for _ref in ("C15", "C16", "C17"):
    CE(_ref, "Panasonic EEU-FR1V102, 1000 uF 35 V electrolytic, 12.5 x 20 mm", "UV_12V", "PGND_UV")
C("C18", "4.7 uF 50 V X7R 1210 (in the loop between D4's cathode and Q5's source)",
  "UV_12V", "PGND_UV")
JACK("J7", "GlobTek JACK-L-PC-10A-RA(R) (2.5 mm pin; rev 3.2: O7 decided), 10 A 50 V DC; "
           "the UV lead's board end is a PP3-002BH. "
           "Sleeve is the switched minus, NOT ground",
     "UV OUT 12V", centre="UV_12V", sleeve="UV_SW")
NMOS("Q5", NTMFS + " (the UV switch, low side); drain pad on at least 645 mm2 of UV_SW copper",
     drain="UV_SW", source="PGND_UV", gate="UV_GATE")
R("R9", "10 ohm 0805 (gate resistor)", "UV_DRV_OUT", "UV_GATE")   # "UV_DRV_OUT (U7 OUTA) to UV_GATE"
R("R10", "10k 0805 (gate pull-down)", "UV_GATE", "PGND_UV")
DIODE("D4", "Vishay SB560 Schottky, 5 A 60 V (freewheel)", anode="UV_SW", cathode="UV_12V")
LED("LED2", 'violet or blue 3 mm LED, "UV PWR"', anode="LED2_A", cathode="PGND_UV", label="UV PWR")
R("R11", "4.7k 0.25 W", "UV_12V", "LED2_A")
TP("TP6", "UV_12V")               # "TP6, TP8, TP11 | UV_12V, UV_GATE, UV_SW"
TP("TP8", "UV_GATE")
TP("TP11", "UV_SW")

# ===========================================================================
# 4.4 Switch and gate driver
# ===========================================================================
IC("U7", "TI UCC27524A, SOIC-8 (D), dual 5 A non-inverting low-side gate driver",
   UCC27524A_PINS, [
       ("ENA", "V8_REG"),         # 1
       ("INA", "UV_DRV"),         # 2
       ("GND", "GND"),            # 3 (the star for NT1 and NT2)
       ("INB", "FR_DRV"),         # 4
       ("OUTB", "FR_DRV_OUT"),    # 5
       ("VDD", "V8_REG"),         # 6
       ("OUTA", "UV_DRV_OUT"),    # 7
       ("ENB", "V8_REG"),         # 8
   ])
# READING: decisions.md 4.4 gives C24 as "1 uF 25 V X7R"; the 15b parts list
# puts C24 among the 1 uF 50 V X7R 1206 parts. The part table (25 V) is
# transcribed; the connection is the same either way.
C("C24", "1 uF 25 V X7R (at U7 pin 6)", "V8_REG", "GND")
C("C25", "100 nF 50 V X7R (at U7 pin 6)", "V8_REG", "GND")
R("R17", "1k 0805", "UV_PWM", "UV_DRV")          # "UV_PWM (Mega D6) to UV_DRV"
R("R18", "10k 0805 (pull-down: UV off while the Mega is off or in reset)", "UV_DRV", "GND")
R("R19", "1k 0805", "FRIDGE_PWM", "FR_DRV")      # "FRIDGE_PWM (Mega D7) to FR_DRV"
R("R20", "10k 0805 (pull-down)", "FR_DRV", "GND")
NETTIE("NT1", "net tie at U7 pin 3, sized for 2 A (at least 1 mm of 1 oz)", "PGND_UV", "GND")
NETTIE("NT2", "net tie at U7 pin 3, sized for 2 A (at least 1 mm of 1 oz)", "PGND_FR", "GND")

# ===========================================================================
# 5.1 Fridge path (24 V, 1 A)
# ===========================================================================
JACK("J3", "OPEN (waits for the fridge adapter plug's inner size): GlobTek JACK-C-PC-10A-RA(R) "
           "(2.0 mm pin) or JACK-L-PC-10A-RA(R) (2.5 mm pin), one shared footprint, 10 A 50 V DC. "
           "Polarity to check from the adapter's label",
     "FRIDGE 24V IN", centre="FR_IN", sleeve="PGND_FR")
FUSE("F3", "Bourns MF-R185 resettable fuse, 30 V, hold 1.85 A", "FR_IN", "FR_IN_F")
TVS("D3", SMBJ28CA, "FR_IN_F", "PGND_FR")
C("C19", "1 uF 50 V X7R", "FR_IN_F", "PGND_FR")
IC("U10", LM74502, LM74502_PINS, [
    ("EN/UVLO", "FR_IN_F"),       # 1
    ("GND", "PGND_FR"),           # 2
    ("NC", None),                 # 3
    ("VCAP", "VCAP_FR"),          # 4
    ("VS", "FR_IN_F"),            # 5
    ("GATE", "GATE_FR"),          # 6
    ("OV", "OV_FR"),              # 7
    ("SRC", "SRC_FR"),            # 8
])
C("C20", "0.47 uF 25 V X7R", "VCAP_FR", "FR_IN_F")
R("R12", "255k 1 % 100 ppm/K 0805", "FR_IN_F", "OV_FR")
R("R13", "10.0k 1 % 100 ppm/K 0805", "OV_FR", "PGND_FR")
C("C21", "10 nF 50 V", "OV_FR", "PGND_FR")
NMOS("Q6", NTMFS + " (input side)", drain="FR_IN_F", source="SRC_FR", gate="GATE_FR")
NMOS("Q7", NTMFS + " (output side)", drain="FR_24V", source="SRC_FR", gate="GATE_FR")
DIODE("D18", "1N4148W SOD-123 (dv/dt diode)", anode="GATE_FR", cathode="DVDT_FR_D")
R("R40", "1k 0805", "DVDT_FR_D", "DVDT_FR")
C("C33", "33 nF 50 V X7R (Cdvdt)", "DVDT_FR", "PGND_FR")
R("R41", "10M 0805", "DVDT_FR", "PGND_FR")
CE("C22", "220 uF 50 V low-ESR electrolytic (candidate Nichicon UHE1H221MPD)", "FR_24V", "PGND_FR")
C("C23", "1 uF 50 V X7R (next to D8 and Q8)", "FR_24V", "PGND_FR")
FUSE("F4", "Bourns MF-R185 resettable fuse, 30 V (output fuse)", "FR_24V", "FR_OUT_P")
# READING: decisions.md 5.1 puts J12's centre on FR_OUT_P (after F4), but
# section 11 row 41 says "J12's centre (FR_24V)". The part table is taken:
# centre = FR_OUT_P, with F4 between it and FR_24V (5.3 explains why).
# Rev 3.2 (main agent): O7 decided (decisions.md 14.3 and 17.1), so J12 is the
# Same Sky PJ-031DH. The earlier READING about a 2-pin terminal no longer applies.
# The nets did not change.
JACK("J12", "Same Sky PJ-031DH 3.5 x 1.35 mm barrel jack (1.3 mm pin, 3.5 A 24 V DC; rev 3.2: O7 "
            "decided), for a bought 3.5 x 1.35 mm to 5.5 mm cable to the fridge strip. Centre = plus, "
            "sleeve = switched minus (NOT ground)",
     "FRIDGE OUT 24V", centre="FR_OUT_P", sleeve="FR_SW")
NMOS("Q8", NTMFS + " (the fridge switch)", drain="FR_SW", source="PGND_FR", gate="FR_GATE")
R("R14", "10 ohm 0805", "FR_DRV_OUT", "FR_GATE")    # "FR_DRV_OUT (U7 OUTB) to FR_GATE"
R("R15", "10k 0805", "FR_GATE", "PGND_FR")
DIODE("D8", "Vishay SB560 Schottky (freewheel); cathode on FR_24V, upstream of F4",
      anode="FR_SW", cathode="FR_24V")
LED("LED3", 'warm-white or yellow 3 mm LED, "FRIDGE PWR"', anode="LED3_A", cathode="PGND_FR", label="FRIDGE PWR")
R("R16", "10k 1206 0.25 W", "FR_24V", "LED3_A")
TP("TP7", "FR_24V")               # "TP7, TP9 | FR_24V, FR_GATE"
TP("TP9", "FR_GATE")

# ===========================================================================
# 7 Sound board (U2, Adafruit 2217 Audio FX + 2x2 W amp, 16 MB)
# ===========================================================================
# READING: U2 is named only in the section 7 heading; its pins are the 7.2
# "Sound board pin | Net" table. Only its two 1x14 header rows are board
# connections: its R+/R- speaker terminal block is joined to J10 by two
# wires (7.1), not through our board, so those terminals are not listed.
# The physical pin order is FACTS.md section 4; 7.2 says the grounds are
# "top row pins 2, 11, 14; bottom row last pin" (GND_1..GND_3, GND_4 here).
MODULE("U2", "Adafruit 2217 Audio FX Sound Board + 2x2 W amp, 16 MB (two 1x14 female headers, "
             "20.32 mm apart, plus four M2.5 standoffs at H5-H8)", SFX_PINS, [
    ("VIN", "+5V_SFX"),
    ("GND_1", "GND"),             # top row pin 2
    ("GND_2", "GND"),             # top row pin 11
    ("GND_3", "GND"),             # top row pin 14
    ("GND_4", "GND"),             # bottom row last pin (14)
    ("TX", "SFX_TX_3V3"),         # to U6 pin 2
    ("RX", "SFX_RX"),             # Mega D18 TX1, direct
    ("UG", "SFX_UG_3V3"),
    ("VOL+", "SFX_VOLUP_3V3"),
    ("VOL-", "SFX_VOLDN_3V3"),
    ("RST", "SFX_RST_3V3"),
    ("T0", "SFX_T0_3V3"),         # "0, 1, 2 | SFX_T0_3V3, SFX_T1_3V3, SFX_T2_3V3"
    ("T1", "SFX_T1_3V3"),
    ("T2", "SFX_T2_3V3"),
    ("ACT", "SFX_ACT_3V3"),       # to U6 pin 5
    ("BUS", None),                # "BUS, PB, CS, R, L (line outputs), 3 to 10 | NC"
    ("PB", None),
    ("CS", None),
    ("R", None),
    ("L", None),
] + [("T%d" % n, None) for n in range(3, 11)])
JUMPER2("JP1", "2-pad solder jumper, OPEN by default (if bridged, the sound board always starts in UART mode)",
        "SFX_UG_3V3", "GND", default="open")

# 7.3 "Pull low only" lines: one 1N4148 per line, anode at the sound board,
# cathode at the Mega (the cathode column writes "SFX_RST (D27)": net SFX_RST).
DIODE("D9", "1N4148", anode="SFX_RST_3V3", cathode="SFX_RST")
DIODE("D10", "1N4148", anode="SFX_UG_3V3", cathode="SFX_UG")
DIODE("D11", "1N4148", anode="SFX_VOLUP_3V3", cathode="SFX_VOLUP")
DIODE("D12", "1N4148", anode="SFX_VOLDN_3V3", cathode="SFX_VOLDN")
DIODE("D13", "1N4148", anode="SFX_T0_3V3", cathode="SFX_T0")
DIODE("D14", "1N4148", anode="SFX_T1_3V3", cathode="SFX_T1")
DIODE("D15", "1N4148", anode="SFX_T2_3V3", cathode="SFX_T2")

# 7.4 TX and ACT into the Mega: buffered (U6)
# decisions.md names pins 1, 4, 10, 13 "(all OE)"; keys OE_1, OE_4, OE_10, OE_13.
IC("U6", AHCT125 + "; VCC from the Mega's 5 V", AHCT125_PINS, [
    ("VCC", "+5V_MEGA"),          # 14
    ("GND", "GND"),               # 7
    ("OE_1", "GND"),              # 1
    ("OE_4", "GND"),              # 4
    ("OE_10", "GND"),             # 10
    ("OE_13", "GND"),             # 13
    ("1A", "SFX_TX_3V3"),         # 2
    ("1Y", "SFX_TX_B"),           # 3
    ("2A", "SFX_ACT_3V3"),        # 5
    ("2Y", "SFX_ACT_B"),          # 6
    ("3A", "GND"),                # 9
    ("4A", "GND"),                # 12
    ("3Y", None),                 # 8
    ("4Y", None),                 # 11
])
C("C27", "100 nF 50 V (at U6)", "+5V_MEGA", "GND")
R("R27", "470k 0805 (holds the input if the sound board is unplugged)", "SFX_TX_3V3", "GND")
R("R28", "470k 0805", "SFX_ACT_3V3", "GND")
R("R29", "1k 0805", "SFX_TX_B", "SFX_TX")        # "SFX_TX_B to SFX_TX (Mega D19 RX1)"
R("R30", "1k 0805", "SFX_ACT_B", "SFX_ACT")      # "SFX_ACT_B to SFX_ACT (Mega A0)"

# 7.5 Speaker. SPK_P and SPK_N touch only J10 and J11; the sound board's
# R+/R- reach J10 by two short wires.
CONN("J10", "Screw terminal 2-pin 5.08 mm (Phoenix 1715721)", "FROM AMP", [
    "SPK_P",       # 1, from the 2217's R+
    "SPK_N",       # 2, from R-
])
CONN("J11", "Pluggable terminal block 2-pin 3.81 mm (header plus plug)", "SPEAKER", [
    "SPK_P",       # 1
    "SPK_N",       # 2
])

# ===========================================================================
# 8 Buttons
# ===========================================================================
CONN("J4", "Pluggable terminal block 4-pin 3.81 mm (header plus plug), B.5 pin order", "BUTTON", [
    "+5V",         # 1
    "LIGHT_DATA",  # 2
    "GND",         # 3
    "BTN_EXT",     # 4
])
R("R31", "10k (pull-up, connector side)", "BTN_EXT", "+5V_MEGA")
R("R32", "4.7k (series)", "BTN_EXT", "BTN_IN")     # "BTN_EXT to BTN_IN (Mega D2)"
C("C28", "100 nF 50 V", "BTN_IN", "GND")
DIODE("D5", "BAT85 small-signal Schottky (clamp)", anode="BTN_IN", cathode="+5V_MEGA")
CONN("J8", "JST-XH 2-pin", "STAFF BTN", [
    "STAFF_EXT",   # 1
    "GND",         # 2
])
SWITCH("SW1", "6 mm tactile button (staff button on the board)", "STAFF_EXT", "GND")
R("R33", "10k", "STAFF_EXT", "+5V_MEGA")
R("R34", "4.7k", "STAFF_EXT", "STAFF_BTN")         # "STAFF_EXT to STAFF_BTN (Mega D3)"
C("C29", "100 nF 50 V", "STAFF_BTN", "GND")
DIODE("D6", "BAT85 small-signal Schottky (clamp)", anode="STAFF_BTN", cathode="+5V_MEGA")
SWITCH("SW3", '6 mm tactile button, "VOL+", under the lid', "VOL_UP", "GND", label="VOL+")   # Mega D25
R("R35", "10k 0805", "VOL_UP", "+5V_MEGA")
C("C30", "100 nF 50 V", "VOL_UP", "GND")
SWITCH("SW4", '6 mm tactile button, "VOL-"', "VOL_DN", "GND", label="VOL-")                   # Mega D26
R("R36", "10k 0805", "VOL_DN", "+5V_MEGA")
C("C31", "100 nF 50 V", "VOL_DN", "GND")
# "position n: DIPn (D35, D36, D37, D38) to GND". As in B.5: the A side of
# position n goes to DIPn, the B side to GND.
add("SW2", "dip_switch", "DIP switch, 4 positions", rows("SW2", [
    ("1A", "DIP1"), ("1B", "GND"),
    ("2A", "DIP2"), ("2B", "GND"),
    ("3A", "DIP3"), ("3B", "GND"),
    ("4A", "DIP4"), ("4B", "GND"),
]))

# ===========================================================================
# 8.1 Rings and the button light (ring 3)
# ===========================================================================
# READING: decisions.md 8.1 writes U4's pin 7 as "7 GND;" with no "= net".
# It is the chip's ground pin, so it is on GND (U6, the same chip, writes
# "7 GND = GND").
IC("U4", AHCT125 + "; VCC from our +5V", AHCT125_PINS, [
    ("VCC", "+5V"),               # 14
    ("GND", "GND"),               # 7
    ("OE_1", "GND"),              # 1
    ("OE_4", "GND"),              # 4
    ("OE_10", "GND"),             # 10
    ("OE_13", "GND"),             # 13
    ("1A", "RING1_DATA"),         # 2 (Mega D22)
    ("1Y", "RING1_BUF"),          # 3
    ("2A", "RING2_DATA"),         # 5 (Mega D23)
    ("2Y", "RING2_BUF"),          # 6
    ("3A", "RING3_DATA"),         # 9 (Mega D24)
    ("3Y", "RING3_BUF"),          # 8
    ("4A", "GND"),                # 12
    ("4Y", None),                 # 11
])
C("C26", "100 nF 50 V (at U4)", "+5V", "GND")
# "R21, R22, R23 | 10k pull-downs | RING1_DATA, RING2_DATA, RING3_DATA to GND":
# one row, paired in order.
R("R21", "10k 0805 (pull-down)", "RING1_DATA", "GND")
R("R22", "10k 0805 (pull-down)", "RING2_DATA", "GND")
R("R23", "10k 0805 (pull-down)", "RING3_DATA", "GND")
R("R24", "330 ohm (series resistor at the cable's source)", "RING1_BUF", "RING1_OUT")
R("R25", "330 ohm", "RING2_BUF", "RING2_OUT")
R("R26", "330 ohm", "RING3_BUF", "LIGHT_DATA")
CONN("J5", "Pluggable terminal block 3-pin 3.81 mm (header plus plug)", "RING 1 OUTSIDE", [
    "+5V",         # 1
    "RING1_OUT",   # 2
    "GND",         # 3
])
CONN("J6", "Pluggable terminal block 3-pin 3.81 mm (header plus plug)", "RING 2 INSIDE", [
    "+5V",         # 1
    "RING2_OUT",   # 2
    "GND",         # 3
])

# ===========================================================================
# 9.1 The shield's male headers into the Mega (J13-J19)
# READING: decisions.md gives these headers no labels, so "label" is null.
# ===========================================================================
MEGA_HEADER("J13", "Male header 1x10, 2.54 mm (Mega SCL ... D8)", [
    ("SCL", None),                # "SCL, SDA, AREF, D13-D8 = NC"
    ("SDA", None),
    ("AREF", None),
    ("GND", "GND"),               # "GND = GND"
] + [("D%d" % n, None) for n in range(13, 7, -1)])
MEGA_HEADER("J14", "Male header 1x8, 2.54 mm (Mega D7 ... D0)", [
    ("D7", "FRIDGE_PWM"),
    ("D6", "UV_PWM"),
    ("D3", "STAFF_BTN"),
    ("D2", "BTN_IN"),
    ("D5", None),                 # "D5, D4, D1, D0 = NC"
    ("D4", None),
    ("D1", None),
    ("D0", None),
])
MEGA_HEADER("J15", "Male header 1x8, 2.54 mm (Mega D14 ... D21)", [
    ("D16", "SPARE_D16"),
    ("D17", "SPARE_D17"),
    ("D18", "SFX_RX"),
    ("D19", "SFX_TX"),
    ("D20", "SPARE_D20"),
    ("D21", "SPARE_D21"),
    ("D14", None),                # "D14, D15 = NC"
    ("D15", None),
])
# READING: decisions.md 9.1 writes J16 as "NC, IOREF NC, RESET NC, 3V3 NC,
# 5V = +5V_MEGA, GND, GND, VIN = VIN_MEGA": the two GND pins have no
# "= net". They are the Mega's ground pins, so both are on GND (PINS.md:
# "GND (all) | GND"). The first pin is the Mega's unlabelled pin, key "NC".
MEGA_HEADER("J16", "Male header 1x8, 2.54 mm (Mega power: NC, IOREF, RESET, 3V3, 5V, GND, GND, VIN)", [
    ("NC", None),
    ("IOREF", None),
    ("RESET", None),
    ("3V3", None),
    ("5V", "+5V_MEGA"),
    ("GND_6", "GND"),
    ("GND_7", "GND"),
    ("VIN", "VIN_MEGA"),
])
# READING: decisions.md 9.1 makes A1 conditional ("A1 = VIN_SENSE (pin-map
# request 1; if refused, NC and R3/R4/C10 not fitted)"). PINS.md accepts the
# request (A1 = VIN_SENSE), so A1 is on VIN_SENSE and R3, R4, C10 are fitted.
MEGA_HEADER("J17", "Male header 1x8, 2.54 mm (Mega A0 ... A7)", [
    ("A0", "SFX_ACT"),
    ("A1", "VIN_SENSE"),
    ("A2", "SPARE_A2"),
] + [("A%d" % n, None) for n in range(3, 8)])          # "A3-A7 = NC"
MEGA_HEADER("J18", "Male header 1x8, 2.54 mm (Mega A8 ... A15; fitted only to hold the board)",
            [("A%d" % n, None) for n in range(8, 16)])  # "all NC"
# READING: the 2x18's repeated names (the 5V pair and the GND pair) carry
# their header position: 5V_1, 5V_2 (row y 50.80) and GND_35, GND_36 (row
# y 7.62), with odd positions on the x 93.98 column.
MEGA_HEADER("J19", "Male header 2x18, 2.54 mm (Mega 5V pair, D22 ... D53, GND pair)", [
    ("5V_1", "+5V_MEGA"),         # "row y 50.80 (5V pair) = +5V_MEGA"
    ("5V_2", "+5V_MEGA"),
    ("D22", "RING1_DATA"),
    ("D23", "RING2_DATA"),
    ("D24", "RING3_DATA"),
    ("D25", "VOL_UP"),
    ("D26", "VOL_DN"),
    ("D27", "SFX_RST"),
    ("D28", "SFX_UG"),
    ("D29", "SFX_VOLUP"),
    ("D30", "SFX_VOLDN"),
    ("D31", "SFX_T0"),
    ("D32", "SFX_T1"),
    ("D33", "SFX_T2"),
    ("D34", None),
    ("D35", "DIP1"),              # "D35-D38 = DIP1-DIP4"
    ("D36", "DIP2"),
    ("D37", "DIP3"),
    ("D38", "DIP4"),
    ("D44", "SPARE_D44"),
    ("D45", "SPARE_D45"),
] + [("D%d" % n, None) for n in list(range(39, 44)) + list(range(46, 54))]   # "D39-D43 and D46-D53 = NC"
  + [
    ("GND_35", "GND"),            # "row y 7.62 (GND pair) = GND"
    ("GND_36", "GND"),
])
R("R3", "100k 1 % 0805", "VIN_PROT", "VIN_SENSE")
R("R4", "22k 1 % 0805", "VIN_SENSE", "GND")
C("C10", "100 nF 50 V (holds the ADC input still)", "VIN_SENSE", "GND")

# ===========================================================================
# 9.2 J9 spare header (1x10, 2.54 mm, not fitted)
# READING: J9 is named only in the 9.2 heading ("J9 spare header"); its pins
# are the 9.2 "Pin | Net" table. decisions.md gives it no label, so null.
# ===========================================================================
CONN("J9", "Pin header 1x10, 2.54 mm (pads only, not fitted)", None, [
    "+5V_MEGA",    # 1
    "GND",         # 2
    "SPARE_D20",   # 3 (SDA)
    "SPARE_D21",   # 4 (SCL)
    "SPARE_D16",   # 5 (TX2)
    "SPARE_D17",   # 6 (RX2)
    "SPARE_D44",   # 7 (Timer5 PWM)
    "SPARE_D45",   # 8 (Timer5 PWM)
    "SPARE_A2",    # 9
    "GND",         # 10
])

# ===========================================================================
# 9.3 Test points and holes
# READING: TP10 appears only in the 9.3 list ("TP10 GND"), in no part table.
# READING: H1-H12 appear only in the 9.3 list (and the 15b cost table). They
# carry no net (as B.5's holes); decisions.md does not say any is grounded.
# ===========================================================================
TP("TP10", "GND")
for _n in range(1, 5):
    HOLE("H%d" % _n, "M3 mounting hole, board to case, near a corner")
for _n in range(5, 9):
    HOLE("H%d" % _n, "M2.5 hole, sound board (U2) standoff, on a 46.48 x 18.54 mm rectangle")
for _ref, _xy in (("H9", "(66.04, 7.62)"), ("H10", "(66.04, 35.56)"),
                  ("H11", "(90.17, 50.80)"), ("H12", "(96.52, 2.54)")):
    HOLE(_ref, "M3 hole to the Mega's hole at %s, M3 standoff" % _xy)


# ===========================================================================
# Reading the sources (decisions.md, PINS.md) for the self-checks
# ===========================================================================
REF_PREFIX = r"(?:LED|TP|NT|SW|JP|XF|[RCDQUJFH])"
REF_RE = re.compile(r"(?<![A-Za-z0-9_])(%s)(\d+)(?![A-Za-z0-9_])" % REF_PREFIX)
RANGE_RE = re.compile(r"(?<![A-Za-z0-9_])(%s)(\d+)\s*[–-]\s*(%s)?(\d+)(?![A-Za-z0-9_])"
                      % (REF_PREFIX, REF_PREFIX))


def table_cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def markdown_tables(text):
    """Yield (header cells, list of row cells) for every markdown table."""
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if (lines[i].startswith("|") and i + 1 < len(lines)
                and re.match(r"^\|\s*:?-{3,}", lines[i + 1])):
            header = table_cells(lines[i])
            body = []
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                body.append(table_cells(lines[i]))
                i += 1
            yield header, body
        else:
            i += 1


def refs_in(text):
    """Every ref written in text, with ranges such as "H1-H4" expanded."""
    found = set()
    for m in RANGE_RE.finditer(text):
        prefix, first, prefix2, last = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
        if prefix2 in (None, prefix) and first <= last:
            found.update("%s%d" % (prefix, n) for n in range(first, last + 1))
    found.update(m.group(1) + m.group(2) for m in REF_RE.finditer(text))
    return found


def decisions_table_refs(text):
    """Refs in the first column of every part table: a table whose first
    header cell is "Ref" and that has a Connections, Anode or Pins-to-nets
    column. The 14.1 and 15b tables (status, cost) do not count."""
    refs = set()
    for header, body in markdown_tables(text):
        if not header or header[0] != "Ref":
            continue
        if not any(h == "Connections" or h == "Pins to nets" or h.startswith("Anode")
                   for h in header):
            continue
        for cells in body:
            refs |= refs_in(cells[0])
    return refs


def pins_md_map(problems):
    """PINS.md, sections "Pins" and "Power pins": Mega pin name -> net (None
    for NC). Returns (map, default) where default is the net of "all other
    pins" (None = NC), or the string "MISSING" if PINS.md has no such row."""
    expected, default = {}, "MISSING"
    section = None
    for line in PINS_MD.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        if section not in ("Pins", "Power pins") or not line.startswith("|"):
            continue
        cells = table_cells(line)
        if len(cells) < 2 or cells[0] == "Mega pin" or re.match(r"^:?-+:?$", cells[0]):
            continue
        pin_cell, net_cell = cells[0], cells[1]
        if pin_cell.lower() == "all other pins":
            default = None if net_cell == "NC" else net_cell
            continue
        pins = [re.sub(r"\(.*?\)", "", p).strip() for p in pin_cell.split(",")]
        if net_cell == "NC" or net_cell.startswith("("):
            nets = [None] * len(pins)                    # NC, or the Mega's own use
        elif net_cell == "SPARE_*":
            nets = ["SPARE_" + p for p in pins]
        else:
            nets = [n.strip() for n in net_cell.split(",")]
            if len(nets) == 1:
                nets = nets * len(pins)
            elif len(nets) != len(pins):
                problems.append("PINS.md row %r: %d pins but %d nets" % (pin_cell, len(pins), len(nets)))
                continue
        for pin, net in zip(pins, nets):
            if pin in expected and expected[pin] != net:
                problems.append("PINS.md gives Mega pin %s two nets: %r and %r" % (pin, expected[pin], net))
            expected[pin] = net
    return expected, default


def mega_pin_name(key):
    """Header pin key -> the Mega's pin name (GND_6 -> GND, 5V_1 -> 5V)."""
    return re.sub(r"_\d+$", "", key)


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
    kind = part["kind"]
    if ref in PINS_BY_REF:
        return PINS_BY_REF[ref]
    if kind in PINS_BY_KIND:
        return PINS_BY_KIND[kind]
    if kind == "connector" and ref in CONNECTOR_PIN_COUNT:
        return [str(n) for n in range(1, CONNECTOR_PIN_COUNT[ref] + 1)]
    return None


def self_check():
    problems = PROBLEMS  # anything the helpers already found
    nets = pins_on_nets(PARTS)

    # 1. Every part has exactly the pin keys of its kind (or of its own list).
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
        if len(set(want)) != len(want):
            problems.append("%s: its expected pin list names a pin twice" % ref)

    # 2. No pin appears twice. Within a part, rows() refuses a repeated pin
    #    (PROBLEMS above). Across the Mega headers J13-J19, every Mega pin
    #    name other than GND and 5V appears once, and D0-D53 and A0-A15 are
    #    all there.
    seen = {}
    for ref in MEGA_HEADER_PINS:
        for key in PARTS[ref]["pins"]:
            name = mega_pin_name(key)
            if name in ("GND", "5V"):
                continue
            if name in seen:
                problems.append("Mega pin %s is on both %s and %s" % (name, seen[name], ref))
            seen[name] = ref
    for name in ["D%d" % n for n in range(54)] + ["A%d" % n for n in range(16)]:
        if name not in seen:
            problems.append("Mega pin %s is on none of J13-J19" % name)

    # 3. Net names: none outside KNOWN_NETS (typos), every known net used, and
    #    the net names agree with decisions.md (and PINS.md) both ways.
    if len(set(KNOWN_NETS)) != len(KNOWN_NETS):
        problems.append("KNOWN_NETS lists a name twice")
    for ref, part in PARTS.items():
        for pin, net in part["pins"].items():
            if net is not None and (not isinstance(net, str) or net not in KNOWN_NETS):
                problems.append("%s pin %s is on %r, which is not a known net" % (ref, pin, net))
    for net in KNOWN_NETS:
        if net not in nets:
            problems.append("net %s is declared but no pin is on it" % net)
    decisions = DECISIONS_MD.read_text(encoding="utf-8")
    pins_text = PINS_MD.read_text(encoding="utf-8")
    for net in KNOWN_NETS:
        word = re.compile(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(net))
        if not (word.search(decisions) or word.search(pins_text)):
            problems.append("net %s is named in neither decisions.md nor PINS.md" % net)
    doc_tokens = set(re.findall(r"(?<![A-Za-z0-9_])\+?[A-Z][A-Z0-9]*_[A-Z0-9_]*[A-Z0-9](?![A-Za-z0-9_])",
                                decisions))
    for token in sorted(doc_tokens - set(KNOWN_NETS) - NOT_NETS):
        problems.append("decisions.md names %s, which is neither a known net nor in NOT_NETS" % token)

    # 4. Every net has at least two pins, unless it is on the allowed list.
    single = sorted(net for net, where in nets.items() if len(where) < 2)
    for net in single:
        if net not in ALLOWED_SINGLE_PIN_NETS:
            problems.append("net %s touches only one pin (%s)" % (net, nets[net][0]))
    for net, reason in ALLOWED_SINGLE_PIN_NETS.items():
        if not reason:
            problems.append("single-pin net %s needs a reason" % net)
        if net not in single:
            problems.append("net %s is on the single-pin list but is not a single-pin net" % net)

    # 5. Refs against decisions.md: every ref in its part tables is here; every
    #    ref here is in a part table or on the text-only list, and those are
    #    really written in decisions.md; no removed ref is used.
    table_refs = decisions_table_refs(decisions)
    all_doc_refs = refs_in(decisions)
    for ref in sorted(table_refs - set(PARTS)):
        problems.append("%s is in a decisions.md part table but not in the netlist" % ref)
    for ref in sorted(set(PARTS) - table_refs):
        if ref not in TEXT_ONLY_REFS:
            problems.append("%s is in the netlist but in no decisions.md part table" % ref)
    for ref in sorted(TEXT_ONLY_REFS):
        if ref in table_refs:
            problems.append("%s is on the text-only list but is in a part table" % ref)
        if ref not in all_doc_refs:
            problems.append("%s is on the text-only list but decisions.md never names it" % ref)
        if ref not in PARTS:
            problems.append("%s is on the text-only list but not in the netlist" % ref)
    for ref in REMOVED_REFS:
        if ref in PARTS:
            problems.append("%s is listed as removed in decisions.md and must not be used" % ref)

    # 6. Every power net has a fitted part pin that sources it.
    if sorted(POWER_SOURCES) != sorted(NET_GROUPS["power"]):
        problems.append("POWER_SOURCES and the power net group differ: %s" % sorted(
            set(POWER_SOURCES) ^ set(NET_GROUPS["power"])))
    for net, sources in POWER_SOURCES.items():
        ok = []
        for where in sources:
            ref, pin = where.split(".", 1)
            part = PARTS.get(ref)
            if part is None or pin not in part["pins"]:
                problems.append("power source %s for %s does not exist" % (where, net))
            elif part["pins"][pin] != net:
                problems.append("power source %s is on %r, not on %s" % (where, part["pins"][pin], net))
            elif part["fitted"]:
                ok.append(where)
        if not ok:
            problems.append("power net %s has no fitted part sourcing it" % net)
    for net in nets:
        looks_power = (net.startswith("+") or net == "GND" or net.startswith("PGND")
                       or (net.startswith("VIN_") and net != "VIN_SENSE"))
        if looks_power and net not in POWER_SOURCES:
            problems.append("net %s looks like a power net but has no source listed" % net)

    # 7. The Mega header pins match PINS.md pin for pin.
    expected, default = pins_md_map(problems)
    if default == "MISSING":
        problems.append('PINS.md has no "all other pins" row')
    names_on_headers = set()
    for ref in MEGA_HEADER_PINS:
        for key, net in PARTS[ref]["pins"].items():
            name = mega_pin_name(key)
            names_on_headers.add(name)
            want = expected.get(name, default)
            if want == "MISSING":
                problems.append("%s pin %s (Mega %s) is not in PINS.md" % (ref, key, name))
            elif net != want:
                problems.append("%s pin %s (Mega %s) is on %r, PINS.md says %r" % (ref, key, name, net, want))
    for name in sorted(set(expected) - names_on_headers):
        problems.append("PINS.md names Mega pin %s, which is on none of J13-J19" % name)

    # 8. Nets that decisions.md says reach only certain parts.
    for net, allowed in EXCLUSIVE_NETS.items():
        for where in nets.get(net, []):
            if where.split(".")[0] not in allowed:
                problems.append("%s must reach only %s, but is on %s" % (net, ", ".join(sorted(allowed)), where))

    # 9. Connectors carry a label key (a string where decisions.md gives one);
    #    the five barrel jacks all have one; the OPEN parts say OPEN.
    for ref, part in PARTS.items():
        if part["kind"] in ("connector", "barrel_jack", "mega_header") and "label" not in part:
            problems.append("%s: a connector needs a label key" % ref)
        if part["kind"] == "barrel_jack" and not part.get("label"):
            problems.append("%s: decisions.md gives every power jack a label" % ref)
        if part["kind"] == "barrel_jack" and part["pins"]["switch"] is not None:
            problems.append("%s: the switch contact is not connected in B.6" % ref)
    for ref in OPEN_PARTS:
        if "OPEN" not in PARTS[ref]["value"]:
            problems.append("%s: its part is still OPEN (14.1); the value must say so" % ref)

    # 10. Capacitors carry a voltage rating; an electrolytic's pin 2 (minus)
    #     is on a ground net.
    for ref, part in PARTS.items():
        if part["kind"] in ("capacitor", "capacitor_polarised"):
            if not re.search(r"\d+ ?V\b", part["value"]):
                problems.append("%s: value %r has no voltage rating" % (ref, part["value"]))
        if part["kind"] == "capacitor_polarised" and part["pins"]["2"] not in ("GND", "PGND_UV", "PGND_FR"):
            problems.append("%s: an electrolytic's minus (pin 2) should be on a ground net, is on %r"
                            % (ref, part["pins"]["2"]))

    # 11. Diode types: D5, D6 are BAT85 (8); the pull-low and dv/dt diodes are
    #     1N4148 (7.3 rejects a BAT85 there for its warm leakage).
    for ref in ("D5", "D6"):
        if "BAT85" not in PARTS[ref]["value"]:
            problems.append("%s must be a BAT85 (decisions.md 8)" % ref)
    for n in range(9, 19):
        if "1N4148" not in PARTS["D%d" % n]["value"]:
            problems.append("D%d must be a 1N4148 (decisions.md 7.3, 2.1, 4.1, 5.1)" % n)

    # 12. Only J9 is not fitted; JP1 is open as built.
    unfitted = sorted(ref for ref, part in PARTS.items() if not part["fitted"])
    if unfitted != sorted(NOT_FITTED):
        problems.append("not-fitted parts should be %s, found %s" % (sorted(NOT_FITTED), unfitted))
    if PARTS["JP1"].get("default") != "open":
        problems.append("JP1 is OPEN by default (decisions.md 7.2)")

    if problems:
        print("SELF-CHECK FAILED, nothing was written:", file=sys.stderr)
        for line in problems:
            print("  - " + line, file=sys.stderr)
        sys.exit(1)
    return nets, single, table_refs


# ===========================================================================
# Output
# ===========================================================================
def parse_args(argv):
    """--out FOLDER and --nets. Anything else stops the run."""
    out, list_nets = HERE, False
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--out" and i + 1 < len(argv):
            out = Path(argv[i + 1]).resolve()
            i += 2
            continue
        if arg.startswith("--out="):
            out = Path(arg[len("--out="):]).resolve()
        elif arg == "--nets":
            list_nets = True
        else:
            print("unknown argument %r; use --out FOLDER, --nets" % arg, file=sys.stderr)
            sys.exit(2)
        i += 1
    if not out.is_dir():
        print("--out: %s is not a folder" % out, file=sys.stderr)
        sys.exit(2)
    return out, list_nets


def main():
    out, list_nets = parse_args(sys.argv[1:])
    nets, single, table_refs = self_check()

    netlist = {"board": BOARD, "parts": PARTS}
    with open(out / "netlist.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(netlist, f, indent=2)
        f.write("\n")

    fitted_parts = {ref: part for ref, part in PARTS.items() if part["fitted"]}
    fitted_nets = pins_on_nets(fitted_parts)
    lean = sorted(net for net in nets if len(fitted_nets.get(net, [])) < 2)
    keys = sum(len(part["pins"]) for part in PARTS.values())
    connected = sum(1 for part in PARTS.values() for net in part["pins"].values() if net is not None)

    print(BOARD)
    print("parts: %d (%d fitted; not fitted: %s; %d from part tables, %d from text only)" % (
        len(PARTS), len(fitted_parts), ", ".join(NOT_FITTED) or "none",
        len(table_refs), len(set(PARTS) - table_refs)))
    print("nets:  %d (%d power)" % (len(nets), len(POWER_SOURCES)))
    print("pins:  %d keys, %d on a net, %d not connected (null)" % (keys, connected, keys - connected))
    print("single-pin nets (%d): %s" % (len(single), ", ".join(single) or "none"))
    print("nets with fewer than two pins once not-fitted parts are left out (%d): %s" % (
        len(lean), ", ".join(lean) or "none"))
    print("self-checks passed (pin lists, no pin twice, net names both ways, two pins per net, "
          "refs against decisions.md, power sources, Mega headers against PINS.md, "
          "exclusive nets, labels and OPEN values, capacitor ratings, diode types, fitted parts)")
    print("wrote netlist.json in %s" % out)

    if list_nets:
        print()
        for net in KNOWN_NETS:
            print("%-14s %s" % (net, "  ".join(nets[net])))


if __name__ == "__main__":
    main()
