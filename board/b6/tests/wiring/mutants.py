#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Proves that test_wiring.py (MagicMillipod B.6) bites.

Loads the wiring list, breaks it IN MEMORY in one deliberate way at a time
(the file on disk is never written), runs every A and B check against each
broken copy, and prints which checks caught which fault.

    python3 -I b6/tests/wiring/mutants.py               # uses b6/design/netlist.json
    NETLIST=/some/other.json python3 -I b6/tests/wiring/mutants.py
    python3 -I b6/tests/wiring/mutants.py --synthetic   # a board built from test_wiring.py's own tables
    python3 -I b6/tests/wiring/mutants.py -v            # also list every check per fault

How a fault is scored
  * The untouched netlist is run first. A check that already fails there is
    left out of the scoring, so a broken netlist cannot "catch" everything.
  * Each fault says which layer must notice it: A (table checks), B (reasoning
    checks) or both. It is MISSED if a layer that should notice stays silent,
    even when the other layer shouts.
  * Most faults also name ONE check that must be among those that notice (the
    "by" column). If that check stays silent the fault is MISSED.
  * A fault that changes nothing in the data, or cannot be applied because the
    part or pin is not there, is NOT APPLIED and counts as not caught.

The last line before the verdict is "Score: N of M mutants caught."

Exit status: 0 = every fault caught and the untouched netlist fails nothing.
             1 = a fault was MISSED or NOT APPLIED.
             2 = every fault caught, but the untouched netlist (or a self-check) fails something.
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
    spec = importlib.util.spec_from_file_location("test_wiring_b6", os.path.join(HERE, "test_wiring.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["test_wiring_b6"] = mod
    spec.loader.exec_module(mod)
    return mod


# ----------------------------------------------------------------------------
# Small editing helpers. They address parts by reference and pin key only.
# ----------------------------------------------------------------------------

def pins(d, ref):
    return d["parts"][ref]["pins"]


def setpin(d, ref, pin, net):
    if pin not in pins(d, ref):
        raise KeyError("%s has no pin %s" % (ref, pin))
    pins(d, ref)[pin] = net


def swap(d, a, b):
    """Swap the nets on two pins, each given as (ref, pin)."""
    for ref, pin in (a, b):
        if pin not in pins(d, ref):
            raise KeyError("%s has no pin %s" % (ref, pin))
    na, nb = pins(d, a[0])[a[1]], pins(d, b[0])[b[1]]
    pins(d, a[0])[a[1]], pins(d, b[0])[b[1]] = nb, na


def flip(d, ref):
    """Turn a two-terminal part round (diode A/K, capacitor 1/2)."""
    keys = ("A", "K") if "A" in pins(d, ref) else ("1", "2")
    swap(d, (ref, keys[0]), (ref, keys[1]))


def rename(d, old, new):
    """Merge net `old` into net `new` everywhere (a solder bridge, or a part shorted out)."""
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
    if ref not in d["parts"]:
        raise KeyError("no part %s" % ref)
    d["parts"][ref]["value"] = text


def add(d, ref, kind, val, pin_map, **extra):
    d["parts"][ref] = dict(kind=kind, value=val, fitted=True, label=None, pins=dict(pin_map), **extra)


def field(d, ref, name, val):
    d["parts"][ref][name] = val


# ----------------------------------------------------------------------------
# The faults: (description, layers that must notice, check that must notice, edit)
# ----------------------------------------------------------------------------

FAULTS = []


def fault(text, layers, by=None):
    """by: short name of one check ('b09') that must be among those that notice."""
    def register(fn):
        FAULTS.append((text, layers, by, fn))
        return fn
    return register


# --- two nets swapped on one part ------------------------------------------------
@fault("J4 pins 3 and 4 swapped (button pin no longer beside ground)", "AB", "b40")
def _(d): swap(d, ("J4", "3"), ("J4", "4"))


@fault("J5 pins 1 and 3 swapped (ring 1 gets +5V and GND reversed)", "AB", "b41")
def _(d): swap(d, ("J5", "1"), ("J5", "3"))


@fault("U7 INA and INB swapped (D6 would switch the fridge)", "AB", "b17")
def _(d): swap(d, ("U7", "INA"), ("U7", "INB"))


@fault("J1 centre and sleeve swapped", "AB", "b25")
def _(d): swap(d, ("J1", "centre"), ("J1", "sleeve"))


@fault("U8 OV and SRC swapped", "AB", "b05")
def _(d): swap(d, ("U8", "OV"), ("U8", "SRC"))


@fault("U6 1Y and 2Y swapped (TX and ACT crossed to the Mega)", "AB", "b31")
def _(d): swap(d, ("U6", "1Y"), ("U6", "2Y"))


# --- gate and drain swapped ------------------------------------------------------
@fault("Q5 gate and drain swapped (UV switch)", "AB", "b09")
def _(d): swap(d, ("Q5", "G"), ("Q5", "D"))


@fault("Q8 gate and drain swapped (fridge switch)", "AB", "b09")
def _(d): swap(d, ("Q8", "G"), ("Q8", "D"))


@fault("Q1 gate and drain swapped (SETUP guard input FET)", "AB", "b03")
def _(d): swap(d, ("Q1", "G"), ("Q1", "D"))


# --- a guard FET pair made same-direction -------------------------------------------
@fault("Q2 drain and source swapped (SETUP pair same-direction: no reverse block)", "AB", "b03")
def _(d): swap(d, ("Q2", "D"), ("Q2", "S"))


@fault("Q4 drain and source swapped (UV pair same-direction)", "AB", "b03")
def _(d): swap(d, ("Q4", "D"), ("Q4", "S"))


@fault("Q7 drain and source swapped (fridge pair same-direction)", "AB", "b03")
def _(d): swap(d, ("Q7", "D"), ("Q7", "S"))


# --- a pull-down moved to the wrong net -------------------------------------------
@fault("R10 (UV gate pull-down) to GND instead of PGND_UV", "AB", "b15")
def _(d): move(d, "R10", "PGND_UV", "GND")


@fault("R15 (fridge gate pull-down) to GND instead of PGND_FR", "AB", "b15")
def _(d): move(d, "R15", "PGND_FR", "GND")


@fault("R18 (UV_DRV pull-down) to +5V_MEGA: UV on while the Mega resets", "AB", "b17")
def _(d): move(d, "R18", "GND", "+5V_MEGA")


@fault("R13 (fridge OV divider bottom) to GND instead of PGND_FR", "AB", "b06")
def _(d): move(d, "R13", "PGND_FR", "GND")


@fault("R27 (TX input holder) to +5V_MEGA instead of GND", "AB", "b31")
def _(d): move(d, "R27", "GND", "+5V_MEGA")


# --- rails joined or misfed -------------------------------------------------------
@fault("+5V_MEGA joined to +5V", "AB", "b19")
def _(d): rename(d, "+5V_MEGA", "+5V")


@fault("+5V_MEGA joined to +5V_SFX", "AB", "b19")
def _(d): rename(d, "+5V_MEGA", "+5V_SFX")


@fault("U6 VCC on +5V instead of the Mega's 5V", "AB", "b31")
def _(d): setpin(d, "U6", "VCC", "+5V")


@fault("U4 VCC on +5V_MEGA (USB alone would power the rings)", "AB", "b41")
def _(d): setpin(d, "U4", "VCC", "+5V_MEGA")


@fault("U7 VDD on VIN_PROT (the revision 1 wiring)", "AB", "b16")
def _(d): setpin(d, "U7", "VDD", "VIN_PROT")


@fault("U2 VIN on +5V (sound board shares the LED rail)", "AB", "b20")
def _(d): setpin(d, "U2", "VIN", "+5V")


@fault("U11 IN on UV_12V (logic fed from the UV supply)", "AB", "b21")
def _(d): setpin(d, "U11", "IN", "UV_12V")


@fault("D7 shorted (VIN_MEGA joined to V8_REG)", "AB", "b18")
def _(d): rename(d, "VIN_MEGA", "V8_REG")


@fault("R42 (V8_REG bleed) left off", "AB", "b22")
def _(d): remove(d, "R42")


@fault("C34 (U11 output capacitor) left off", "AB", "b22")
def _(d): remove(d, "C34")


@fault("R3 (VIN_SENSE top) from UV_12V instead of VIN_PROT", "AB", "b36")
def _(d): move(d, "R3", "VIN_PROT", "UV_12V")


@fault("R4 (VIN_SENSE bottom) left off: A1 sees VIN_PROT", "AB", "b36")
def _(d): remove(d, "R4")


# --- a diode reversed --------------------------------------------------------------
@fault("D7 reversed (VIN_MEGA feed)", "AB", "b18")
def _(d): flip(d, "D7")


@fault("D5 reversed (visitor button clamp)", "AB", "b38")
def _(d): flip(d, "D5")


@fault("D13 reversed (T0 pull-low diode: Mega drives 5 V into T0)", "AB", "b29")
def _(d): flip(d, "D13")


@fault("D4 reversed (UV freewheel diode)", "AB", "b09")
def _(d): flip(d, "D4")


@fault("D8 reversed (fridge freewheel diode)", "AB", "b09")
def _(d): flip(d, "D8")


@fault("D16 reversed (SETUP dv/dt diode)", "AB", "b07")
def _(d): flip(d, "D16")


@fault("D17 reversed (UV dv/dt diode)", "AB", "b07")
def _(d): flip(d, "D17")


@fault("C15 reversed (1000 uF electrolytic on UV_12V)", "AB", "b42")
def _(d): flip(d, "C15")


# --- a fuse bypassed ------------------------------------------------------------------
@fault("F1 bypassed (VIN_SETUP joined to VIN_SETUP_F)", "AB", "b01")
def _(d): rename(d, "VIN_SETUP", "VIN_SETUP_F")


@fault("F4 bypassed (FR_OUT_P joined to FR_24V)", "AB", "b14")
def _(d): rename(d, "FR_OUT_P", "FR_24V")


@fault("0 ohm link added across F3", "AB", "b01")
def _(d): add(d, "R99", "resistor", "0R", {"1": "FR_IN", "2": "FR_IN_F"})


@fault("J12 centre on FR_24V (F4 left hanging)", "AB", "b12")
def _(d): setpin(d, "J12", "centre", "FR_24V")


@fault("D2 (UV TVS) ahead of F2, on UV_IN", "AB", "b02")
def _(d): move(d, "D2", "UV_IN_F", "UV_IN")


@fault("R1 (SETUP OV divider top) on VIN_SETUP, ahead of F1", "AB", "b01")
def _(d): move(d, "R1", "VIN_SETUP_F", "VIN_SETUP")


# --- an output jack's sleeve on GND -------------------------------------------------
@fault("J7 sleeve on GND instead of UV_SW", "AB", "b09")
def _(d): setpin(d, "J7", "sleeve", "GND")


@fault("J12 sleeve on GND instead of FR_SW", "AB", "b09")
def _(d): setpin(d, "J12", "sleeve", "GND")


@fault("J7 sleeve on PGND_UV (light always on, switch shorted)", "AB", "b09")
def _(d): setpin(d, "J7", "sleeve", "PGND_UV")


# --- D8's cathode downstream of F4 ---------------------------------------------------
@fault("D8 cathode on FR_OUT_P (downstream of F4)", "AB", "b11")
def _(d): setpin(d, "D8", "K", "FR_OUT_P")


# --- a sound board pin on a 5 V net ----------------------------------------------------
@fault("U2 T0 straight on SFX_T0 (Mega side of D13)", "AB", "b29")
def _(d): setpin(d, "U2", "T0", "SFX_T0")


@fault("U2 RST on +5V_SFX", "AB", "b29")
def _(d): setpin(d, "U2", "RST", "+5V_SFX")


@fault("SFX_TX_3V3 joined to SFX_TX (U6 bypassed, D19 straight on TX)", "AB", "b29")
def _(d): rename(d, "SFX_TX_3V3", "SFX_TX")


@fault("D9 is a BAT85 instead of a 1N4148 (leaks RST low when warm)", "AB", "b30")
def _(d): value(d, "D9", "BAT85")


@fault("JP1 closed by default (UG held low: UART mode lost)", "AB", "b30")
def _(d): field(d, "JP1", "default", "closed")


# --- a Mega header pin moved ---------------------------------------------------------
@fault("J14 D6 and D7 swapped (UV and fridge timers crossed)", "AB", "b33")
def _(d): swap(d, ("J14", "D6"), ("J14", "D7"))


@fault("J19 ring 3 data moved from D24 to D34", "AB", "b33")
def _(d): swap(d, ("J19", "D24"), ("J19", "D34"))


@fault("J16 VIN and 5V swapped", "AB", "b18")
def _(d): swap(d, ("J16", "VIN"), ("J16", "5V"))


@fault("J17 A1 moved to A3", "AB", "b33")
def _(d): swap(d, ("J17", "A1"), ("J17", "A3"))


# --- a net tie removed or misplaced -----------------------------------------------------
@fault("NT1 removed (PGND_UV floats)", "AB", "b26")
def _(d): remove(d, "NT1")


@fault("NT2 from PGND_FR to PGND_UV instead of GND", "AB", "b26")
def _(d): move(d, "NT2", "GND", "PGND_UV")


@fault("J2 sleeve on GND (UV current through the logic ground)", "AB", "b25")
def _(d): setpin(d, "J2", "sleeve", "GND")


@fault("J3 sleeve on PGND_UV (fridge and UV returns merged)", "AB", "b25")
def _(d): rename(d, "PGND_FR", "PGND_UV")


@fault("LED2 cathode on GND instead of PGND_UV (second ground join)", "AB", "b26")
def _(d): setpin(d, "LED2", "K", "GND")


@fault("Q5 source on GND", "AB", "b10")
def _(d): setpin(d, "Q5", "S", "GND")


@fault("U9 GND pin on GND instead of PGND_UV", "AB", "b05")
def _(d): setpin(d, "U9", "GND", "GND")


# --- guards: dv/dt, VCAP, OV values -------------------------------------------------------
@fault("C32 (SETUP Cdvdt) on GATE_S instead of DVDT_S", "AB", "b07")
def _(d): move(d, "C32", "DVDT_S", "GATE_S")


@fault("R38 (SETUP Cdvdt bleed) left off", "AB", "b07")
def _(d): remove(d, "R38")


@fault("C14 (UV Cdvdt) 22 nF instead of 220 nF: about 10 A first plug-in", "AB", "b08")
def _(d): value(d, "C14", "22nF 50V")


@fault("C20 (fridge VCAP) to PGND_FR instead of FR_IN_F", "AB", "b05")
def _(d): move(d, "C20", "FR_IN_F", "PGND_FR")


@fault("R1 = 100k (SETUP trips at 12.5 V, below the 12.6 V adapter clamp)", "AB", "b06")
def _(d): value(d, "R1", "100k")


@fault("R12 = 243k (fridge releases below 26.4 V)", "AB", "b06")
def _(d): value(d, "R12", "243k")


@fault("R6 = 150k (UV passes 21.6 V)", "AB", "b06")
def _(d): value(d, "R6", "150k")


# --- gate drive -------------------------------------------------------------------------
@fault("R9 shorted (UV_DRV_OUT joined to UV_GATE)", "AB", "b17")
def _(d): rename(d, "UV_DRV_OUT", "UV_GATE")


@fault("R14 from UV_DRV_OUT (both lights on channel A)", "AB", "b17")
def _(d): move(d, "R14", "FR_DRV_OUT", "UV_DRV_OUT")


@fault("R17 = 100k (INA only 0.45 V when D6 is HIGH)", "AB", "b17")
def _(d): value(d, "R17", "100k")


# --- buttons, rings, speaker, misc ----------------------------------------------------------
@fault("R32 = 470 ohm (24 V on the wire pushes 40 mA into the clamp)", "AB", "b38")
def _(d): value(d, "R32", "470")


@fault("R31 (visitor button pull-up) left off", "AB", "b38")
def _(d): remove(d, "R31")


@fault("R33 (staff pull-up) to +5V instead of +5V_MEGA", "AB", "b38")
def _(d): move(d, "R33", "+5V_MEGA", "+5V")


@fault("SW2 position 1 switches to +5V_MEGA instead of GND", "AB", "b39")
def _(d): setpin(d, "SW2", "1B", "+5V_MEGA")


@fault("U4 OE_1 on +5V (ring 1 buffer disabled)", "AB", "b41")
def _(d): setpin(d, "U4", "OE_1", "+5V")


@fault("R29 shorted (U6 1Y straight on D19)", "AB", "b31")
def _(d): rename(d, "SFX_TX_B", "SFX_TX")


@fault("R24 shorted (no source resistor on ring 1)", "AB", "b41")
def _(d): rename(d, "RING1_BUF", "RING1_OUT")


@fault("R26 to ring 1's data pin instead of LIGHT_DATA", "AB", "b41")
def _(d): move(d, "R26", "LIGHT_DATA", "RING1_OUT")


@fault("J10 pin 2 (SPK_N) on GND", "AB", "b32")
def _(d): setpin(d, "J10", "2", "GND")


@fault("C4 rated 16 V on VIN_PROT (sees up to 16.8 V)", "AB", "b42")
def _(d): value(d, "C4", "100uF 16V")


@fault("C22 rated 25 V on FR_24V (sees 26.4 V)", "AB", "b42")
def _(d): value(d, "C22", "220uF 25V")


@fault("R11 = 1k (LED2 takes 24 mA with 24 V on UV OUT)", "AB", "b44")
def _(d): value(d, "R11", "1k")


@fault("U6 OE_4 left unconnected (ACT buffer floats)", "AB", "b45")
def _(d): setpin(d, "U6", "OE_4", None)


# --- layer A only: no electrical effect the reasoning checks can see -----------------------
@fault("board name says revision B.5", "A", "a01")
def _(d): d.__setitem__("board", "MagicMillipod carrier board, revision B.5")


@fault("J9 marked fitted", "A", "a06")
def _(d): field(d, "J9", "fitted", True)


@fault("R17 = 4.7k (still drives INA HIGH, but not the documented value)", "A", "a07")
def _(d): value(d, "R17", "4.7k")


@fault("J7 label changed", "A", "a10")
def _(d): field(d, "J7", "label", "UV OUT")

@fault("R2 pins 1 and 2 turned round (same nets, wrong pin order)", "A", "a24")
def _(d): flip(d, "R2")


@fault("C1 fitted written as the text 'yes'", "A", "a02")
def _(d): field(d, "C1", "fitted", "yes")


@fault("D4 kind written as 'schottky' (not a PINKEYS.md kind)", "A", "a05")
def _(d): field(d, "D4", "kind", "schottky")


@fault("U2 pin key VOL- spelled with a Unicode minus", "A", "a11")
def _(d): pins(d, "U2").__setitem__("VOL−", pins(d, "U2").pop("VOL-"))


@fault("mounting hole H1 given a pin on GND", "A", "a13")
def _(d): field(d, "H1", "pins", {"1": "GND"})


# ----------------------------------------------------------------------------
# Running
# ----------------------------------------------------------------------------

def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            for t in flatten(item):
                yield t
        else:
            yield item


def short_name(test_id):
    parts = test_id.split(" ")[0].split(".")
    return parts[-2], parts[-1]


def run_checks(tw, data):
    """Run every layer A and B check on `data`. Returns ({(class, method): first line}, crashed, all names)."""
    tw.set_netlist(data)
    suite = unittest.defaultTestLoader.loadTestsFromModule(tw)
    tests = [t for t in flatten(suite) if re.match(r"^[AB]\d", type(t).__name__)]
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
    if "--synthetic" in argv:
        original = tw.synthetic_netlist()
        print("Netlist under test: a board built from test_wiring.py's own tables (--synthetic)")
    else:
        path = tw.netlist_path()
        if not os.path.isfile(path):
            sys.stderr.write("\nNETLIST FILE MISSING: %s\nNothing was checked.\n\n" % path)
            return 1
        original = tw.raw_netlist()
        print("Netlist under test: %s" % path)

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
    print("Checks: %d in layer A, %d in layer B." % (
        len([n for n in all_names if n[0].startswith("A")]),
        len([n for n in all_names if n[0].startswith("B")])))
    if base_failed:
        print("\nWARNING: the UNTOUCHED netlist already fails %d check(s). They are left out of the scoring:"
              % len(base_failed))
        for name in sorted(base_failed):
            print("   %s.%s  --  %s" % (name[0], name[1], base_failed[name]))
    else:
        print("The untouched netlist passes every check.")

    rows, problems, crashes, triggered = [], 0, set(), set()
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
        named = by is None or any(n[1].startswith("test_%s_" % by) for n in caught)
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
    print("\n%3s  %-*s  %-6s %-4s %3s %3s  %-18s %s" % ("#", width, "fault", "expect", "by", "A", "B", "verdict",
                                                       "caught by (first two of each layer)"))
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
    print("\nLayer B checks that no fault set off (unproven): %s" % (", ".join(m for _, m in quiet_b) or "none"))
    print("Layer A checks that no fault set off (unproven): %s" % (", ".join(m for _, m in quiet_a) or "none"))
    if crashes:
        print("NOTE: these checks crashed instead of failing cleanly on some fault: %s"
              % ", ".join("%s.%s" % n for n in sorted(crashes)))
    print("\nScore: %d of %d mutants caught." % (len(rows) - problems, len(rows)))
    if problems:
        print("RESULT: FAIL - at least one deliberate fault slipped through.")
        if base_failed:
            print("(The untouched netlist is not clean, so a MISSED verdict may only mean that the check\n"
                  " which would have caught the fault was already failing.)")
        return 1
    if base_failed or self_bad:
        print("RESULT: every fault caught, but the untouched netlist or a self-check fails something (above).")
        return 2
    print("RESULT: PASS - every deliberate fault was caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
