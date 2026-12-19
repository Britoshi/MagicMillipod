#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Proves that test_wiring.py bites.

Loads the wiring list, breaks it IN MEMORY in one deliberate way at a time
(the file on disk is never written), runs every check against each broken copy,
and prints which checks caught which fault.

    python3 -I tests/wiring/mutants.py            # uses design/netlist.json
    NETLIST=/some/other.json python3 -I tests/wiring/mutants.py
    python3 -I tests/wiring/mutants.py -v         # also list every check per fault

How a fault is scored
  * The untouched netlist is run first. A check that already fails there is
    left out of the scoring, so a broken netlist cannot "catch" everything.
  * Each fault says which layer is supposed to notice it: A (table checks),
    B (reasoning checks), or both. It is MISSED if a layer that should notice
    stays silent, even when the other layer shouts.
  * Some faults also name ONE check that must be among those that notice
    (the "by" column). If that check stays silent the fault is MISSED.
  * A fault that changes nothing in the data is NOT APPLIED, which also counts
    as a failure of this script.

Known design findings: test_wiring.py lists, in KNOWN_DESIGN_FINDINGS, checks
that fail because of the design in decisions.md itself and not because of a
slip in the wiring list. Those are reported, left out of the scoring, and do
not make this script fail. Any OTHER failure of the untouched netlist does.

Exit status: 0 = every fault caught; the untouched netlist fails nothing but known design findings.
             1 = a fault was MISSED or NOT APPLIED.
             2 = every fault caught, but the untouched netlist (or a self-check) fails something else.
"""
import copy
import importlib.util
import os
import re
import sys
import unittest

sys.dont_write_bytecode = True   # leave no __pycache__ folder beside the checks

HERE = os.path.dirname(os.path.abspath(__file__))


def load_checks():
    # python3 -I leaves this folder off sys.path, so load the file by its path.
    spec = importlib.util.spec_from_file_location("test_wiring", os.path.join(HERE, "test_wiring.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["test_wiring"] = mod
    spec.loader.exec_module(mod)
    return mod


# ----------------------------------------------------------------------------
# Small editing helpers. They address parts only by reference and by the pin
# naming convention, never by anything specific to one netlist file.
# ----------------------------------------------------------------------------

def pins(d, ref):
    return d["parts"][ref]["pins"]


def setpin(d, ref, pin, net):
    if pin not in pins(d, ref):
        raise KeyError("%s has no pin %s" % (ref, pin))
    pins(d, ref)[pin] = net


def swap(d, a, b):
    """Swap the nets on two pins, each given as (ref, pin)."""
    na, nb = pins(d, a[0])[a[1]], pins(d, b[0])[b[1]]
    pins(d, a[0])[a[1]], pins(d, b[0])[b[1]] = nb, na


def rename(d, old, new):
    """Merge net `old` into net `new` everywhere (a solder bridge between two nets)."""
    hit = 0
    for part in d["parts"].values():
        for pin, net in (part.get("pins") or {}).items():
            if net == old:
                part["pins"][pin] = new
                hit += 1
    if not hit:
        raise KeyError("no pin is on net %s" % old)


def move(d, ref, old, new):
    """Move whichever pin of a part is on net `old` to net `new`."""
    for pin, net in pins(d, ref).items():
        if net == old:
            pins(d, ref)[pin] = new
            return
    raise KeyError("%s has no pin on %s" % (ref, old))


def remove(d, ref):
    del d["parts"][ref]


def value(d, ref, text):
    d["parts"][ref]["value"] = text


def add(d, ref, kind, val, pin_map, **extra):
    d["parts"][ref] = dict(kind=kind, value=val, fitted=True, pins=dict(pin_map), **extra)


def field(d, ref, name, val):
    d["parts"][ref][name] = val


# ----------------------------------------------------------------------------
# The faults. (description, layers that must notice, function editing the dict)
# ----------------------------------------------------------------------------

FAULTS = []


def fault(text, layers, by=None):
    """by: short name of one check ('b45') that must be among those that notice."""
    def register(fn):
        FAULTS.append((text, layers, by, fn))
        return fn
    return register


# --- connectors ---------------------------------------------------------------
@fault("J5 pins 1 and 3 swapped (ring 1 gets +5V and GND reversed)", "AB")
def _(d): swap(d, ("J5", "1"), ("J5", "3"))


@fault("J4 pins 2 and 4 swapped (button wire and light data crossed)", "AB")
def _(d): swap(d, ("J4", "2"), ("J4", "4"))


@fault("J4 pins 3 and 4 swapped (button pin and its ground crossed)", "AB")
def _(d): swap(d, ("J4", "3"), ("J4", "4"))


@fault("J4 back to the revision B pin order (+5V, GND, BTN_EXT, LIGHT_DATA): 5 V beside the button pin", "AB", by="b40")
def _(d):
    old = dict(pins(d, "J4"))
    setpin(d, "J4", "2", old["3"])
    setpin(d, "J4", "3", old["4"])
    setpin(d, "J4", "4", old["2"])


@fault("J4 pins 2 and 3 swapped (light data, not ground, lands beside the button pin)", "AB", by="b40")
def _(d): swap(d, ("J4", "2"), ("J4", "3"))


@fault("J1 label changed from '12V IN' to 'DC IN'", "A")
def _(d): field(d, "J1", "label", "DC IN")


@fault("J7 UV OUT centre and sleeve swapped (UV lamp plus and minus crossed)", "AB", by="b32")
def _(d): swap(d, ("J7", "1"), ("J7", "2"))


@fault("J7 UV OUT sleeve wired to GND (lamp on full, cannot be dimmed)", "AB", by="b35")
def _(d): setpin(d, "J7", "2", "GND")


@fault("J7 UV OUT switch contact (pin 3) wired to GND", "AB", by="b35")
def _(d): setpin(d, "J7", "3", "GND")


@fault("J7 UV OUT switch contact (pin 3) wired to the lamp plus", "AB", by="b39")
def _(d): setpin(d, "J7", "3", pins(d, "J7")["1"])


@fault("J1 centre and sleeve swapped (jack wired centre-negative)", "AB")
def _(d): swap(d, ("J1", "1"), ("J1", "2"))


@fault("J5 and J6 data pins crossed (ring 1 and ring 2 swapped)", "AB")
def _(d): swap(d, ("J5", "2"), ("J6", "2"))


@fault("J9 pins 1 and 2 swapped (+3V3 and +5V on the spare header)", "AB")
def _(d): swap(d, ("J9", "1"), ("J9", "2"))


@fault("J3 pin 2 (audio ground) left unconnected", "AB")
def _(d): setpin(d, "J3", "2", None)


@fault("J6 label changed to 'RING 2 FRONT'", "A")
def _(d): field(d, "J6", "label", "RING 2 FRONT")


# --- resistors: missing, wrong value, wrong place ------------------------------
@fault("pull-up R1 dropped (sound trigger 0 floats at reset)", "AB")
def _(d): remove(d, "R1")


@fault("pull-up R26 dropped (visitor button input floats)", "AB")
def _(d): remove(d, "R26")


@fault("R19 value 1k -> 10k (series resistor to sound trigger 0)", "AB")
def _(d): value(d, "R19", "10k")


@fault("R2 value 10k -> 100k (trigger 1 pull-up loses to the Pico's reset pull-down)", "AB")
def _(d): value(d, "R2", "100k")


@fault("R23 value 10k -> 100 ohm (Q1 gate resistor: zener D1 cooks at 24 V)", "AB")
def _(d): value(d, "R23", "100 ohm")


@fault("R13 value 100 ohm -> 10k (UV gate only reaches 2.5 V)", "AB")
def _(d): value(d, "R13", "10k")


@fault("R27 back to 4.7k, the B.1 value (pressed, a Pico 2 input can sit at 1.14 V)", "AB", by="b45")
def _(d): value(d, "R27", "4.7k")


@fault("R27 back to 1k with pull-up R26 on the Pico side (the revision B button network)", "AB", by="b15")
def _(d):
    value(d, "R27", "1k")
    move(d, "R26", pins(d, "J4")["4"], pins(d, "U1")["GP14"])


@fault("R27 value 2.2k -> 220 ohm (12 V on the button pin pushes 40 mA through the clamp)", "AB", by="b42")
def _(d): value(d, "R27", "220 ohm")


@fault("R26 value 10k -> 470 ohm (12 V on the button pin pours 20 mA into +3V3)", "AB", by="b42")
def _(d): value(d, "R26", "470 ohm")


@fault("pull-up R26 moved from +3V3 to +5V (the clamp diode then conducts all the time)", "AB", by="b41")
def _(d): move(d, "R26", "+3V3", "+5V")


@fault("R28 back to 1k without D6 (the revision B.2 staff plug: 12 V there reaches GP15)", "AB", by="b43")
def _(d):
    value(d, "R28", "1k")
    remove(d, "D6")


@fault("R17 back to 10k (120 uA x 10k = 1.2 V on the UV switch's control line)", "AB", by="b49")
def _(d): value(d, "R17", "10k")


@fault("R15 value 4.7k -> 6.8k (under 8.2k, but 120 uA x 6.8k = 0.82 V is not a LOW)", "AB", by="b49")
def _(d): value(d, "R15", "6.8k")


@fault("R16 value 4.7k -> 2.2k (the Pico sources 1.5 mA driving ring 3's line HIGH)", "AB", by="b49")
def _(d): value(d, "R16", "2.2k")


@fault("R28 raised to 10k (staff plug: a pressed button reads 2.4 V on a Pico 2)", "AB", by="b45")
def _(d): value(d, "R28", "10k")


@fault("R28 shorted: a 0 ohm link in its place (GP15 leaves the board bare again)", "AB", by="b10")
def _(d): value(d, "R28", "0R")


@fault("J8 pin 1 wired straight to GP15, around R28", "AB", by="b10")
def _(d): setpin(d, "J8", "1", pins(d, "U1")["GP15"])


@fault("22k pull-down R32 added on DIP1 (too weak to hold a Pico 2 input low)", "AB", by="b49")
def _(d): add(d, "R32", "resistor", "22k", {"1": pins(d, "U1")["GP6"], "2": "GND"})


# --- revision B.4: the bleeder R29 from the 5V rail to ground ---------------------
@fault("R29 left out (nothing holds the dead 5V rail down when only USB powers the Pico)", "AB", by="b50")
def _(d): remove(d, "R29")


@fault("R29 value 470 ohm -> 10k (1 mA of leakage lifts the dead 5V rail well past 0.5 V)", "AB", by="b50")
def _(d): value(d, "R29", "10k")


@fault("R29 wired from +5V to +3V3 instead of ground (feeds the dead rail, drains nothing)", "AB", by="b50")
def _(d): move(d, "R29", "GND", "+3V3")


@fault("R29 value 470 ohm -> 680 ohm (under 1k, but 1 mA x 680 ohm = 0.69 V on the dead rail)", "AB", by="b50")
def _(d): value(d, "R29", "680 ohm")


@fault("R29 wired from +5V to LED1's anode instead of ground (only path to ground is through the LED)",
       "AB", by="b50")
def _(d): move(d, "R29", "GND", pins(d, "LED1")["A"])


@fault("R29 value 470 ohm -> 220 ohm (takes 24 mA from the 5V rail all the time)", "AB", by="b51")
def _(d): value(d, "R29", "220 ohm")


@fault("R25 value 1k -> 10 ohm (LED1 overdriven)", "AB")
def _(d): value(d, "R25", "10 ohm")


@fault("R10 value 330 -> 47 ohm (shorted ring cable overloads U4)", "AB")
def _(d): value(d, "R10", "47 ohm")


@fault("R1 pull-up moved from +3V3 to +5V (5 V on a Pico pin)", "AB")
def _(d): move(d, "R1", "+3V3", "+5V")


@fault("R18 dropped (UV switch gate floats when U4 is out of its socket)", "AB")
def _(d): remove(d, "R18")


@fault("R24 dropped (UV guard Q3 gate floats)", "AB")
def _(d): remove(d, "R24")


@fault("R14 dropped (level shifter input 1 has no pull-down)", "AB")
def _(d): remove(d, "R14")


@fault("R17 pull-down moved to +3V3 (UV light on while the Pico boots)", "AB")
def _(d): move(d, "R17", "GND", "+3V3")


@fault("R5 bridged (left audio output tied straight to the mix node)", "AB")
def _(d): rename(d, "AUD_MIX", "AUD_L")


# --- level shifter -------------------------------------------------------------
@fault("U4 output 1 wired straight to J5 pin 2, around R10", "AB")
def _(d): setpin(d, "J5", "2", pins(d, "U4")["3"])


@fault("U4 pin 10 (output enable 3) tied to +5V", "AB")
def _(d): setpin(d, "U4", "10", "+5V")


@fault("U4 pin 13 (output enable 4) left unconnected", "AB")
def _(d): setpin(d, "U4", "13", None)


@fault("U4 pins 8 and 9 swapped (buffer 3 output drives the Pico)", "AB")
def _(d): swap(d, ("U4", "8"), ("U4", "9"))


@fault("U4 fed from +3V3 instead of +5V", "AB")
def _(d): setpin(d, "U4", "14", "+3V3")


@fault("U4 part changed to 74AHC125 (needs 3.5 V for HIGH)", "AB")
def _(d): value(d, "U4", "74AHC125 DIP-14")


@fault("C3 dropped (no decoupling capacitor at U4)", "AB")
def _(d): remove(d, "C3")


# --- Pico pins -----------------------------------------------------------------
@fault("visitor button moved to GP13 (GP13 and GP14 swapped)", "AB")
def _(d): swap(d, ("U1", "GP13"), ("U1", "GP14"))


@fault("GP2 and GP4 swapped (sound triggers 0 and 1 crossed)", "AB")
def _(d): swap(d, ("U1", "GP2"), ("U1", "GP4"))


@fault("GP16 and GP18 swapped (button light and ring 1 crossed)", "AB")
def _(d): swap(d, ("U1", "GP16"), ("U1", "GP18"))


@fault("VBUS tied to +5V (board back-feeds the USB port)", "AB")
def _(d): setpin(d, "U1", "VBUS", "+5V")


@fault("RUN tied to GND (Pico held in reset)", "AB")
def _(d): setpin(d, "U1", "RUN", "GND")


@fault("Pico GND pin 23 left unconnected", "AB")
def _(d): setpin(d, "U1", "GND_23", None)


@fault("GP10 (must be NC) wired to the staff button net", "AB")
def _(d): setpin(d, "U1", "GP10", pins(d, "U1")["GP15"])


@fault("J4 pin 4 wired straight to GP14, around R27", "AB")
def _(d): setpin(d, "J4", "4", pins(d, "U1")["GP14"])


@fault("D5 reversed (anode on +3V3, cathode on GP14: the button can never pull the pin low)", "AB", by="b41")
def _(d): swap(d, ("D5", "A"), ("D5", "K"))


@fault("D5 cathode on +5V instead of +3V3 (clamps at 5.4 V, far too late)", "AB", by="b41")
def _(d): setpin(d, "D5", "K", "+5V")


@fault("D5 changed to a 1N5819 (leaks enough when warm to hold the pin high)", "AB", by="b45")
def _(d): value(d, "D5", "1N5819")


@fault("D5 left out (nothing clamps GP14)", "AB", by="b42")
def _(d): remove(d, "D5")


@fault("D6 left out (nothing clamps GP15)", "AB", by="b43")
def _(d): remove(d, "D6")


@fault("D6 reversed (anode on +3V3, cathode on GP15: pressing the staff button shorts +3V3 through it)", "AB", by="b41")
def _(d): swap(d, ("D6", "A"), ("D6", "K"))


@fault("D6 moved to the plug side of R28 (it clamps the cable, not the Pico pin)", "AB", by="b43")
def _(d): setpin(d, "D6", "A", pins(d, "J8")["1"])


@fault("D6 changed to a 1N5819 (leaks enough when warm to hold GP15 high)", "AB", by="b45")
def _(d): value(d, "D6", "1N5819")


@fault("SW1 moved to the plug side of R28 (staff button reaches GP15 only through 2.2k)", "AB", by="b45")
def _(d): move(d, "SW1", pins(d, "U1")["GP15"], pins(d, "J8")["1"])


@fault("C4 value 100 nF -> 100 uF (button takes a second to register)", "AB")
def _(d): value(d, "C4", "100 uF")


@fault("C4 moved to the cable side of R27", "AB")
def _(d): move(d, "C4", pins(d, "U1")["GP14"], pins(d, "J4")["4"])


@fault("C4 rating left out of its value text ('100 nF' without 50V)", "A")
def _(d): value(d, "C4", "100 nF")


@fault("SW1 wired between the staff input and +3V3 instead of GND", "AB")
def _(d): move(d, "SW1", "GND", "+3V3")


@fault("DIP switch position 3 common side on +3V3 instead of GND", "AB")
def _(d): setpin(d, "SW2", "3B", "+3V3")


# --- sound board ---------------------------------------------------------------
@fault("JP2 default changed to closed (ACT line joined by default)", "AB")
def _(d): field(d, "JP2", "default", "closed")


@fault("JP1 default changed to the A (direct) side", "AB")
def _(d): field(d, "JP1", "default", "A")


@fault("sound board fed from +12V instead of +5V", "AB")
def _(d): setpin(d, "U2", "VIN", "+12V")


@fault("unused sound trigger T3 tied to GND (a sound loops forever)", "A")
def _(d): setpin(d, "U2", "T3", "GND")


@fault("sound board ground pin GND_4 left unconnected", "AB")
def _(d): setpin(d, "U2", "GND_4", None)


# --- speaker -------------------------------------------------------------------
@fault("SPK_N joined to GND (bridged amplifier output shorted)", "AB")
def _(d): rename(d, "SPK_N", "GND")


@fault("J11 pins 1 and 2 swapped (speaker polarity flipped)", "AB")
def _(d): swap(d, ("J11", "1"), ("J11", "2"))


# --- power input, reverse protection ---------------------------------------------
@fault("Q1 drain and source swapped (reverse guard in backwards)", "AB")
def _(d): swap(d, ("Q1", "D"), ("Q1", "S"))


@fault("Q1 bridged drain to source (no reverse guard on the main input)", "AB")
def _(d): rename(d, "VIN_FUSED", "+12V")


@fault("Q3 drain and source swapped (UV reverse guard in backwards)", "AB")
def _(d): swap(d, ("Q3", "D"), ("Q3", "S"))


@fault("Q3 bypassed: drain bridged to source (no reverse guard on the UV branch)", "AB", by="b22")
def _(d): rename(d, "UV_LIGHT_P", "UV_PSU_P")


@fault("Q2 gate and drain swapped", "AB")
def _(d): swap(d, ("Q2", "G"), ("Q2", "D"))


@fault("Q3 fed from the +12V rail instead of from its own fuse F2", "AB", by="b47")
def _(d): setpin(d, "Q3", "D", "+12V")


@fault("F2 fed from the +12V rail instead of the 12 V input (UV current through F1 and Q1)", "AB", by="b30")
def _(d): move(d, "F2", "VIN_RAW", "+12V")


@fault("F2 placed after Q3 (fuse between the guard and the lamp, not ahead of the guard)", "AB", by="b30")
def _(d):
    raw = pins(d, "J1")["1"]
    behind = pins(d, "Q3")["D"]
    lamp = pins(d, "Q3")["S"]
    setpin(d, "Q3", "D", raw)
    setpin(d, "Q3", "S", behind)
    move(d, "F2", raw, lamp)


@fault("F2 bridged (UV_PSU_P joined to VIN_RAW: the UV branch is not fused)", "AB", by="b30")
def _(d): rename(d, "UV_PSU_P", "VIN_RAW")


@fault("J7 UV OUT centre wired straight to the 12 V input (ahead of F2 and Q3)", "AB", by="b30")
def _(d): setpin(d, "J7", "1", pins(d, "J1")["1"])


@fault("J7 UV OUT centre wired to Q3's drain (past the fuse, ahead of the guard)", "AB", by="b25")
def _(d): setpin(d, "J7", "1", pins(d, "Q3")["D"])


@fault("fuse F2 missing from the list", "AB")
def _(d): remove(d, "F2")


# --- revision B.5: W1 gone, no UV supply input -------------------------------
@fault("W1 still present as in B.4 (unfitted ONE SUPPLY link from VIN_RAW to a UV_PSU_RAW net)", "AB", by="b46")
def _(d):
    add(d, "W1", "jumper2", 'Wire link "ONE SUPPLY"', {"1": "VIN_RAW", "2": "UV_PSU_RAW"}, default="open")
    field(d, "W1", "fitted", False)
    setpin(d, "F2", "1" if pins(d, "F2")["1"] == "VIN_RAW" else "2", "UV_PSU_RAW")


@fault("W1 still present, fitted closed from VIN_RAW to the lamp plus (bypassing F2 and Q3)", "AB", by="b22")
def _(d): add(d, "W1", "jumper2", 'Wire link "ONE SUPPLY"', {"1": "VIN_RAW", "2": pins(d, "J7")["1"]}, default="closed")


@fault("a UV supply input J12 added on the UV branch (between F2 and Q3)", "AB", by="b46")
def _(d): add(d, "J12", "connector", "Screw terminal 2-pin 5.08 mm", {"1": pins(d, "Q3")["D"], "2": "GND"}, label="UV IN")


@fault("a second supply input J12 added on the lamp plus beside UV OUT", "AB", by="b46")
def _(d): add(d, "J12", "connector", "Screw terminal 2-pin 5.08 mm", {"1": pins(d, "J7")["1"], "2": "GND"}, label="UV IN")


@fault("U3 EN tied to ground (a Pololu regulator in that row is switched off)", "AB", by="b44")
def _(d): setpin(d, "U3", "EN", "GND")


@fault("U3 PG tied to +5V", "AB", by="b44")
def _(d): setpin(d, "U3", "PG", "+5V")


@fault("C5 left out (no capacitor at the regulator's input)", "AB", by="b29")
def _(d): remove(d, "C5")


@fault("C5 reversed (electrolytic in backwards at the regulator's input)", "AB")
def _(d): swap(d, ("C5", "+"), ("C5", "-"))


@fault("C2 back to the revision B part, 1000 uF 10V", "A")
def _(d): value(d, "C2", "1000 uF 10V")


@fault("C2 value 470 uF -> 4700 uF (more than the regulator will start into)", "AB", by="b29")
def _(d): value(d, "C2", "4700 uF 16V")


@fault("D1 (Q1 gate zener) reversed", "AB")
def _(d): swap(d, ("D1", "A"), ("D1", "K"))


@fault("D2 value 12V -> 24V zener (gate limit of Q3 exceeded at 24 V)", "AB")
def _(d): value(d, "D2", "24V zener 0.5W")


@fault("D3 reversed (Pico gets no power; USB would back-feed nothing)", "AB")
def _(d): swap(d, ("D3", "A"), ("D3", "K"))


@fault("D3 bridged (VSYS tied straight to +5V: USB back-feeds the 5 V rail)", "AB")
def _(d): rename(d, "VSYS", "+5V")


@fault("D4 (UV flyback diode) reversed", "AB")
def _(d): swap(d, ("D4", "A"), ("D4", "K"))


@fault("C1 reversed (electrolytic in backwards on +12V)", "AB")
def _(d): swap(d, ("C1", "+"), ("C1", "-"))


@fault("C1 rating 35V -> 16V (bursts on a 24 V supply)", "AB")
def _(d): value(d, "C1", "470 uF 16V")


@fault("C2 moved from +5V to +3V3", "AB")
def _(d): setpin(d, "C2", "+", "+3V3")


@fault("LED1 reversed", "AB")
def _(d): swap(d, ("LED1", "A"), ("LED1", "K"))


@fault("F1 bridged (VIN_FUSED joined to VIN_RAW: nothing is fused)", "AB")
def _(d): rename(d, "VIN_FUSED", "VIN_RAW")


@fault("amplifier power J2 taken from before the fuse and guard (VIN_RAW)", "AB")
def _(d): setpin(d, "J2", "1", "VIN_RAW")


@fault("protection diode added straight across the main input (cathode VIN_RAW, anode GND)", "AB")
def _(d): add(d, "D9", "diode", "1N5408", {"A": "GND", "K": "VIN_RAW"})


@fault("TP3 moved from +3V3 to +5V", "AB")
def _(d): setpin(d, "TP3", "1", "+5V")


@fault("D1 value 12V -> 5.1V zener (Q1 never fully on, runs hot)", "AB")
def _(d): value(d, "D1", "5.1V zener 0.5W")


@fault("Q2 drain and source swapped (body diode keeps the UV lamp on)", "AB")
def _(d): swap(d, ("Q2", "D"), ("Q2", "S"))


@fault("UV lamp minus net joined to GND (Q2 bridged: lamp always on)", "AB")
def _(d): rename(d, pins(d, "J7")["2"], "GND")


@fault("0-ohm link R30 added between +3V3 and +5V", "AB")
def _(d): add(d, "R30", "resistor", "0R", {"1": "+3V3", "2": "+5V"})


@fault("extra 10k pull-down R31 added on the sound board reset line (fights pull-up R4)", "AB")
def _(d): add(d, "R31", "resistor", "10k", {"1": pins(d, "U1")["GP5"], "2": "GND"})


@fault("SW1 wired across +3V3 and GND (pressing the staff button shorts the Pico's supply)", "AB")
def _(d):
    setpin(d, "SW1", "1", "+3V3")
    setpin(d, "SW1", "2", "GND")


# --- leftovers of the removed distance sensor -----------------------------------
@fault("retired sensor divider R8 is back (SPARE_GP13 to GND, 20k)", "A")
def _(d): add(d, "R8", "resistor", "20k", {"1": pins(d, "U1")["GP13"], "2": "GND"})


@fault("HC-SR04 sensor header J12 is back on GP12/GP13", "AB")
def _(d): add(d, "J12", "connector", "HC-SR04 header 1x4",
              {"1": "+5V", "2": pins(d, "U1")["GP12"], "3": pins(d, "U1")["GP13"], "4": "GND"},
              label="SENSOR")


@fault("stray wire: a net with one pin (R12 far end renamed LIGHT_DATA2)", "AB")
def _(d): move(d, "R12", pins(d, "J4")["2"], "LIGHT_DATA2")


# --- bookkeeping and whole parts gone -------------------------------------------
@fault('"board" name removed from the file', "A")
def _(d): del d["board"]


@fault('"board" name left at "MagicMillipod carrier rev B.4"', "A")
def _(d): d["board"] = "MagicMillipod carrier rev B.4"


@fault("R6 'fitted' written as the text \"yes\" instead of true", "A")
def _(d): field(d, "R6", "fitted", "yes")


@fault("R20 marked not fitted (series resistor to trigger 1 left off the board)", "AB")
def _(d): field(d, "R20", "fitted", False)


@fault("J9 marked fitted", "AB")
def _(d): field(d, "J9", "fitted", True)


@fault("C1 kind changed to plain 'capacitor' (polarity information lost)", "AB")
def _(d): field(d, "C1", "kind", "capacitor")


@fault("R5 pins named 'A' and 'B' instead of '1' and '2'", "AB")
def _(d):
    old = pins(d, "R5")
    d["parts"]["R5"]["pins"] = {"A": old["1"], "B": old["2"]}


@fault("mounting hole H8 given a pin on GND", "A")
def _(d): d["parts"]["H8"]["pins"] = {"1": "GND"}


@fault("mounting hole H3 missing", "A")
def _(d): remove(d, "H3")


@fault("level shifter U4 missing from the list", "AB")
def _(d): remove(d, "U4")


@fault("UV switch Q2 missing from the list", "AB")
def _(d): remove(d, "Q2")


@fault("regulator U3 missing from the list", "AB")
def _(d): remove(d, "U3")


@fault("UV connector J7 missing from the list", "AB")
def _(d): remove(d, "J7")


@fault("Pico U1 missing from the list", "AB")
def _(d): remove(d, "U1")


@fault("sound board U2 missing from the list", "AB")
def _(d): remove(d, "U2")


@fault("fuse F1 missing from the list", "AB")
def _(d): remove(d, "F1")


@fault("zener D2 missing from the list", "AB")
def _(d): remove(d, "D2")


# ----------------------------------------------------------------------------

def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            for t in flatten(item):
                yield t
        else:
            yield item


def short_name(test_id):
    cls, method = test_id.split(".")[-2:]
    return cls, method


def run_checks(tw, data):
    """Run every netlist check against `data`. Returns (failed, crashed, all_names)."""
    tw.set_netlist(data)
    suite = unittest.defaultTestLoader.loadTestsFromModule(tw)
    tests = [t for t in flatten(suite) if re.match(r"^[AB]\d*_", type(t).__name__)]
    result = unittest.TestResult()
    unittest.TestSuite(tests).run(result)
    failed, crashed = {}, set()
    for bucket, is_crash in ((result.failures, False), (result.errors, True)):
        for test, trace in bucket:
            name = short_name(getattr(test, "test_case", test).id())
            failed.setdefault(name, trace.strip().splitlines()[-1][:200])
            if is_crash:
                crashed.add(name)
    tw.set_netlist(None)
    return failed, crashed, sorted(set(short_name(t.id()) for t in tests))


def main(argv):
    verbose = "-v" in argv
    tw = load_checks()
    path = tw.netlist_path()
    if not os.path.isfile(path):
        sys.stderr.write("\nNETLIST FILE MISSING: %s\nNothing was checked.\n\n" % path)
        return 1
    original = tw.raw_netlist()
    print("Netlist under test: %s" % path)

    # The checks' own self-checks first: they need no netlist.
    suite = unittest.defaultTestLoader.loadTestsFromModule(tw)
    selfchecks = [t for t in flatten(suite) if type(t).__name__.startswith("S_")]
    self_result = unittest.TestResult()
    unittest.TestSuite(selfchecks).run(self_result)
    self_bad = self_result.failures + self_result.errors
    print("Self-checks of test_wiring.py: %d run, %d failed." % (len(selfchecks), len(self_bad)))
    for test, trace in self_bad:
        print("   %s  --  %s" % (test.id().split(".")[-1], trace.strip().splitlines()[-1][:200]))

    base_failed, base_crashed, all_names = run_checks(tw, copy.deepcopy(original))
    usable = [n for n in all_names if n not in base_failed]
    known = set(getattr(tw, "KNOWN_DESIGN_FINDINGS", ()))
    base_known = sorted(n for n in base_failed if n[1] in known)
    base_other = sorted(n for n in base_failed if n[1] not in known)
    print("Checks: %d in layer A, %d in layer B." % (
        len([n for n in all_names if n[0].startswith("A")]),
        len([n for n in all_names if n[0].startswith("B")])))
    if base_known:
        print("\nKNOWN DESIGN FINDING(S): the untouched netlist fails %d check(s) that test_wiring.py declares as "
              "faults of the design itself.\nThey are left out of the scoring:" % len(base_known))
        for name in base_known:
            print("   %s.%s  --  %s" % (name[0], name[1], base_failed[name]))
    for method in sorted(known - set(n[1] for n in base_failed)):
        print("\nNOTE: %s is declared a known design finding but PASSES here. Take it off "
              "KNOWN_DESIGN_FINDINGS in test_wiring.py." % method)
    if base_other:
        print("\nWARNING: the UNTOUCHED netlist already fails %d other check(s). They are left out of the scoring:" % len(base_other))
        for name in base_other:
            print("   %s.%s  --  %s" % (name[0], name[1], base_failed[name]))
    elif not base_known:
        print("The untouched netlist passes every check.")
    else:
        print("The untouched netlist passes every other check.")

    rows, problems, crashes = [], 0, set()
    triggered = set()
    for index, (text, layers, by, fn) in enumerate(FAULTS, 1):
        data = copy.deepcopy(original)
        try:
            fn(data)
            applied = data != original
            note = "" if applied else "the edit changed nothing"
        except Exception as exc:      # the netlist lacks the part or pin this fault needs
            applied, note = False, "%s: %s" % (type(exc).__name__, exc)
        if not applied:
            rows.append((index, text, layers, by, None, None, "NOT APPLIED", note))
            problems += 1
            continue
        failed, crashed, _ = run_checks(tw, data)
        caught = sorted(n for n in failed if n in usable)
        crashes |= set(n for n in crashed if n in usable)
        a = [n for n in caught if n[0].startswith("A")]
        b = [n for n in caught if n[0].startswith("B")]
        triggered.update(caught)
        ok = (("A" not in layers) or a) and (("B" not in layers) or b)
        named = by is None or any(("_%s_" % by) in n[1] for n in caught)
        if not caught:
            verdict = "MISSED"
        elif not ok:
            verdict = "MISSED by layer " + ("A" if "A" in layers and not a else "B")
        elif not named:
            verdict = "MISSED by " + by
        else:
            verdict = "caught"
        if verdict != "caught":
            problems += 1
        rows.append((index, text, layers, by, a, b, verdict, failed))

    width = max(len(r[1]) for r in rows)
    print("\n%3s  %-*s  %-6s %-4s %3s %3s  %-18s %s" % ("#", width, "fault", "expect", "by", "A", "B", "verdict", "caught by (first two of each layer)"))
    print("-" * (width + 95))
    for index, text, layers, by, a, b, verdict, detail in rows:
        if a is None:
            print("%3d  %-*s  %-6s %-4s %3s %3s  %-18s %s" % (index, width, text, layers, by or "", "-", "-", verdict, detail))
            continue
        names = [m for _, m in a[:2]] + [m for _, m in b[:2]]
        print("%3d  %-*s  %-6s %-4s %3d %3d  %-18s %s" % (index, width, text, layers, by or "", len(a), len(b), verdict,
                                                        ", ".join(n.replace("test_", "") for n in names) or "-"))
        if verbose:
            for name in a + b:
                print("       %s.%s  --  %s" % (name[0], name[1], detail[name]))

    quiet_b = [n for n in usable if n[0].startswith("B") and n not in triggered]
    quiet_a = [n for n in usable if n[0].startswith("A") and n not in triggered]
    print("\n%d faults: %d caught, %d MISSED or NOT APPLIED." % (len(rows), len(rows) - problems, problems))
    print("Layer B checks that no fault set off (unproven): %s"
          % (", ".join(m for _, m in quiet_b) or "none"))
    print("Layer A checks that no fault set off (unproven): %s"
          % (", ".join(m for _, m in quiet_a) or "none"))
    if crashes:
        print("NOTE: these checks crashed instead of failing cleanly on some fault: %s"
              % ", ".join("%s.%s" % n for n in sorted(crashes)))
    if problems:
        print("\nRESULT: FAIL - at least one deliberate fault slipped through.")
        if base_other:
            print("(The untouched netlist is not clean, so a MISSED verdict may only mean that the check\n"
                  " which would have caught the fault was already failing. Fix those first, then rerun.)")
        return 1
    if base_other or self_bad:
        print("\nRESULT: every fault caught, but fix the untouched netlist's own failures above first.")
        return 2
    if base_known:
        print("\nRESULT: PASS - every deliberate fault was caught. %d known design finding(s) above still stand."
              % len(base_known))
        return 0
    print("\nRESULT: PASS - every deliberate fault was caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
