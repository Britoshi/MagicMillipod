#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MagicMillipod carrier rev B.5: fault injection for the circuit simulation.

Each mutant is a deliberate build or design fault made in an IN-MEMORY copy of
design/netlist.json (the file on disk is only read, never written). run_sim.py's
checks are run on the faulty copy. A fault in the button code instead (marked
"code") replaces one of run_sim.py's show constants for that one run and puts it
back afterwards; the netlist copy is then unchanged. A mutant is CAUGHT when at least one check that
PASSES on the real netlist turns FAIL. A mutant that only produces ERRORs (the
simulator could not run) is counted separately, never as caught.

    python3 -I tests/sim/mutants.py                   run them all, print the table
    python3 -I tests/sim/mutants.py --write-results   also fill the fault-injection section of tests/sim/RESULTS.md
                                                      (only that section; the check tables there are left alone)
Exit code 0 only if every mutant is caught.
"""

import copy
import os
import sys
import time

sys.dont_write_bytecode = True          # write nothing beside the scripts (no __pycache__)
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import run_sim as rs  # noqa: E402


# ---- fault makers (each takes the netlist copy and changes it) --------------------------------------------
def remove(ref):
    def f(nl):
        nl["parts"][ref]["fitted"] = False
    return f


def value(ref, v):
    def f(nl):
        nl["parts"][ref]["value"] = v
    return f


def swap(ref, a, b):
    def f(nl):
        p = nl["parts"][ref]["pins"]
        p[a], p[b] = p[b], p[a]
    return f


def lift(ref, pin):
    """A pin not soldered (open)."""
    def f(nl):
        nl["parts"][ref]["pins"][pin] = None
    return f


def repin(ref, pin, net):
    """A pin moved to another net (a wrong track)."""
    def f(nl):
        nl["parts"][ref]["pins"][pin] = net
    return f


def merge(keep, gone):
    """Net `gone` joined to net `keep` (a solder bridge or a track that should not be there)."""
    def f(nl):
        for part in nl["parts"].values():
            for pin, net in part["pins"].items():
                if net == gone:
                    part["pins"][pin] = keep
    return f


def code(**consts):
    """A fault in the button code, not the board: run_sim.py module constants replaced for one run (put back afterwards)."""
    def f(nl):
        pass
    f.consts = consts
    return f


def w1_back(nl):
    """The B.4 arrangement: F2 fed from its own UV supply net, with the link W1 to the 12 V input not fitted."""
    nl["parts"]["W1"] = {"kind": "jumper2", "value": "wire link", "fitted": False, "pins": {"1": "VIN_RAW", "2": "UV_PSU_RAW"}}
    nl["parts"]["F2"]["pins"]["1"] = "UV_PSU_RAW"


MUTANTS = [
    ("R29 removed (the revision B.3 board)", remove("R29")),
    ("R27 fitted as 47k instead of 2.2k", value("R27", "47k")),
    ("D5 fitted backwards", swap("D5", "A", "K")),
    ("R13 fitted as 10k instead of 100 ohm", value("R13", "10k")),
    ("Q1 drain and source swapped (footprint or part mirrored)", swap("Q1", "D", "S")),
    ("R18 removed (Q2 gate pull-down)", remove("R18")),
    ("Q3 drain and source swapped", swap("Q3", "D", "S")),
    ("R26 removed (button pull-up)", remove("R26")),
    ("C4 fitted as 10 uF instead of 100 nF", value("C4", "10 uF 50V")),
    ("D1 removed (Q1 gate zener)", remove("D1")),
    ("R23 removed (Q1 gate pull-down)", remove("R23")),
    ("R1 fitted as 100k instead of 10k", value("R1", "100k")),
    ("R19 fitted as 22k instead of 1k", value("R19", "22k")),
    ("D3 fitted backwards", swap("D3", "A", "K")),
    ("R28 fitted as 10k instead of 2.2k", value("R28", "10k")),
    ("D6 removed (staff-plug clamp)", remove("D6")),
    ("Q2 drain and source swapped", swap("Q2", "D", "S")),
    ("D4 removed (UV light flyback diode)", remove("D4")),
    ("R17 removed (level-shifter input pull-down)", remove("R17")),
    ("D2 removed (Q3 gate zener)", remove("D2")),
    ("Q1 gate pin not soldered", lift("Q1", "G")),
    ("R24 fitted as 1k instead of 10k", value("R24", "1k")),
    # revision B.5: one 12 V input, UV OUT a DC jack (J7 centre = UV_LIGHT_P, sleeve = UV_LIGHT_N)
    ("B.5: J7 UV OUT sleeve wired to GND instead of Q2's drain", repin("J7", "2", "GND")),
    ("B.5: J7 UV OUT centre and sleeve swapped", swap("J7", "1", "2")),
    ("B.5: F2 fed from +12V (after F1 and Q1) instead of the 12 V input", repin("F2", "1", "+12V")),
    ("B.5: Q3 bypassed (drain bridged to source)", merge("UV_PSU_P", "UV_LIGHT_P")),
    ("B.5: W1 still present as in B.4 (F2 on its own UV input, W1 not fitted)", w1_back),
    # 2026-12-17: the UV PWM at 25 kHz. A slower gate heats Q2 at 25 kHz (checks 2.05, 2.26 to 2.28)
    ("25 kHz: R13 fitted as 270 ohm instead of 100 ohm (slower gate; circuit 2's DC checks still pass)", value("R13", "270 ohm")),
    ("25 kHz: R13 fitted as 470 ohm instead of 100 ohm (passes the old 1 kHz edge limit)", value("R13", "470 ohm")),
    # 2026-12-17: Q2 over a real show (checks 2.37 to 2.40, TN section 20). A fault in the code, not the board
    ("code: the UV held at 50 % for the whole show (Q2 switching all show, never dark)", code(UV_STUCK=0.5)),
]


def main(argv):
    with open(rs.NETLIST_PATH, encoding="utf-8") as f:
        on_disk_before = f.read()
    nl = rs.load_netlist()
    hand = rs.load_hand()
    t0 = time.time()
    base = rs.run_all(copy.deepcopy(nl), hand)
    base_status = {r["id"]: r["status"] for r in base.rows}
    n, st = rs.summary(base)
    print(f"baseline: {n} checks, {st['PASS']} PASS, {st['INFO']} INFO, {st['FAIL']} FAIL, {st['ERROR']} ERROR")
    if st["FAIL"] or st["ERROR"]:
        print("the real netlist does not pass every check: fix that first (mutants would prove nothing)")
        return 2
    rows = []
    for name, fault in MUTANTS:
        m = copy.deepcopy(nl)
        fault(m)
        consts = getattr(fault, "consts", {})
        saved = {k: getattr(rs, k) for k in consts}
        for k, v in consts.items():
            setattr(rs, k, v)
        try:
            R = rs.run_all(m, hand)
        finally:
            for k, v in saved.items():
                setattr(rs, k, v)
        newfail = [r for r in R.rows if r["status"] == "FAIL" and base_status.get(r["id"]) == "PASS"]
        errors = [r for r in R.rows if r["status"] == "ERROR"]
        caught = bool(newfail)
        rows.append((name, caught, newfail, errors))
        first = "; ".join(f"{r['id']} {rs.fmt(r['sim'], r['unit'])}" for r in newfail[:4])
        print(f"{'CAUGHT ' if caught else 'MISSED '} {name:58} {len(newfail):3} checks fail"
              + (f", {len(errors)} errors" if errors else "") + (f"  [{first}]" if first else ""))
    with open(rs.NETLIST_PATH, encoding="utf-8") as f:
        assert f.read() == on_disk_before, "netlist.json changed on disk during the run"
    k = sum(1 for r in rows if r[1])
    secs = time.time() - t0
    print(f"\n{k} of {len(rows)} faults caught; netlist.json on disk unchanged; {secs:.1f} s")
    if "--write-results" in argv:
        write(rows, k, secs)
        print(f"wrote the fault-injection section of {rs.RESULTS_PATH}")
    return 0 if k == len(rows) else 1


def write(rows, k, secs):
    out = [rs.MUT_BEGIN,
           f"Run by `python3 -I tests/sim/mutants.py --write-results` on {time.strftime('%Y-%m-%d %H:%M')} ({secs:.0f} s). "
           f"Each fault is made in an in-memory copy of `design/netlist.json`; the file is never written. A fault is CAUGHT when "
           f"a check that passes on the real netlist turns FAIL.",
           "",
           f"**{k} of {len(rows)} faults caught.** History, said plainly: the first full run caught 20 of the first 22. "
           f"'D2 removed' gave only an ERROR and 'R24 fitted as 1k' gave nothing, because no check looked at a 24 V UV supply. "
           f"Checks 1.06a-c and 2.15a-d (the 24 V gate clamps, zener current and resistor power) were added for that. "
           f"Revision B.5 added the five faults marked B.5, aimed at the new checks 2.23 to 2.25 and circuit 6. "
           f"The UV PWM's move to 25 kHz (2026-12-17) added the two marked 25 kHz, aimed at the new Q2 checks 2.26 to 2.28: "
           f"R13 at 270 ohm passes circuit 2's DC gate checks (2.01 to 2.03, 2 % bands) and its edge limit (2.05); 2.28 catches it, "
           f"and so do the USB-only gate checks 3.05 and 3.07 through their 2 % agreement bands. R13 at 470 ohm passes the old "
           f"1 kHz edge limit (10 us) but not the 25 kHz one. "
           f"Q2 over a real show (2026-12-17) added the one marked code, a fault in the button code rather than the board "
           f"(run_sim.py's UV_STUCK set for that run): the UV held at 50 % for the whole show, aimed at the new check 2.37.",
           "",
           "| fault | caught | checks that turn FAIL (first five) |",
           "|---|---|---|"]
    for name, caught, newfail, errors in rows:
        fl = "; ".join(f"{r['id']} ({rs.fmt(r['sim'], r['unit'])}: {r['why']})" for r in newfail[:5])
        more = f" and {len(newfail) - 5} more" if len(newfail) > 5 else ""
        err = f" ({len(errors)} ERROR rows as well)" if errors else ""
        out.append(f"| {name} | {'yes' if caught else 'NO'} | {rs._md(fl + more + err)} |")
    out.append(rs.MUT_END)
    block = "\n".join(out)
    if os.path.exists(rs.RESULTS_PATH):
        txt = open(rs.RESULTS_PATH, encoding="utf-8").read()
    else:
        txt = ""
    if rs.MUT_BEGIN in txt and rs.MUT_END in txt:
        txt = txt[:txt.index(rs.MUT_BEGIN)] + block + txt[txt.index(rs.MUT_END) + len(rs.MUT_END):]
    else:
        txt = txt + "\n## Fault injection (`tests/sim/mutants.py`)\n\n" + block + "\n"
    with open(rs.RESULTS_PATH, "w", encoding="utf-8") as f:
        f.write(txt)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
