#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MagicMillipod carrier rev B.6: fault injection for the circuit simulation (after B.5's tests/sim/mutants.py).

Each mutant is a deliberate build or design fault made in an IN-MEMORY copy of design/netlist.json (the file on disk is
only read, never written). run_sim.py's checks are run on the faulty copy. A fault in the code instead (marked "code")
replaces one of run_sim.py's constants for that one run. A mutant is CAUGHT when at least one check that PASSES on the
real netlist turns FAIL. A mutant that only produces ERRORs (the simulator could not run) is counted separately, never
as caught.

To keep the run to tens of minutes, each mutant is run on the circuits that contain the part it changes (named in the
table, column "circuits run"), and every (mutant, circuit) pair runs in its own process, in parallel. The baseline is
the same circuits on the real netlist, run the same way.

    python3 -I b6/tests/sim/mutants.py                   run them all, print the table
    python3 -I b6/tests/sim/mutants.py --write-results   also fill the fault-injection section of b6/tests/sim/RESULTS.md
                                                         (only that section; the check tables there are left alone)
Exit code 0 only if every mutant is caught.
"""

import copy
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True          # write nothing beside the scripts (no __pycache__)
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import run_sim as rs  # noqa: E402


# ---- fault makers (each takes the netlist copy and changes it) ---------------------------------------------------------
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


def merge(keep, gone):
    """Net `gone` joined to net `keep` (a solder bridge, or a track that should not be there)."""
    def f(nl):
        for part in nl["parts"].values():
            for pin, net in part["pins"].items():
                if net == gone:
                    part["pins"][pin] = keep
    return f


def code(**consts):
    """A fault in the code, not the board: run_sim.py module constants replaced for one run."""
    def f(nl):
        pass
    f.consts = consts
    return f


MUTANTS = [
    # (name, fault, circuits run)
    ("D8 removed (the fridge freewheel diode)", remove("D8"), "5,9"),
    ("Q5 gate and drain swapped", swap("Q5", "G", "D"), "4,7"),
    ("R10 removed (Q5's gate pull-down)", remove("R10"), "4,7"),
    ("C32 fitted as 100 nF instead of 22 nF (SETUP dv/dt)", value("C32", "100 nF 50 V X7R (Cdvdt)"), "1"),
    ("R6 fitted as 100k instead of 113k (UV over-voltage divider)", value("R6", "100k 1 % 100 ppm/K 0805"), "2"),
    ("NT1 shorted: PGND_UV joined to GND elsewhere", merge("GND", "PGND_UV"), "7,9"),
    ("D7 fitted backwards", swap("D7", "A", "K"), "8"),
    ("R42 missing (V8_REG bleed)", remove("R42"), "9"),
    ("code: DUTY_MIN set to 1", code(DUTY_MIN=1), "6"),
    ("R15 removed (Q8's gate pull-down)", remove("R15"), "5,7"),
    ("D4 fitted backwards", swap("D4", "A", "K"), "4"),
    ("C33 fitted as 10 nF instead of 33 nF (FRIDGE dv/dt)", value("C33", "10 nF 50 V X7R (Cdvdt)"), "3"),
    ("R11 fitted as 470 ohm instead of 4.7k (LED2)", value("R11", "470 0.25 W"), "9"),
    ("Q2 drain and source swapped", swap("Q2", "D", "S"), "1"),
    ("D7 bypassed (V8_REG bridged to VIN_MEGA)", merge("V8_REG", "VIN_MEGA"), "8,9"),
    ("D16 removed (SETUP dv/dt diode)", remove("D16"), "1"),
    ("Q8 gate and drain swapped", swap("Q8", "G", "D"), "5"),
    ("R42 fitted as 10k instead of 1k", value("R42", "10k 0.25 W (bleed)"), "9"),
]


def worker(arg):
    """One (mutant or 'base', circuit) pair, in its own process. Prints the rows as JSON on the last line."""
    who, circ = arg.split(":")
    nl = rs.load_netlist()
    consts = {}
    if who != "base":
        name, fault, _ = MUTANTS[int(who)]
        fault(nl)
        consts = getattr(fault, "consts", {})
    for k, v in consts.items():
        setattr(rs, k, v)
    try:
        R = rs.run_all(nl, only=[circ])
    except Exception as e:                       # a fault can break a circuit outright: that is an ERROR, never caught
        print("MUTJSON " + json.dumps([{"id": f"{circ}.CRASH", "status": "ERROR", "sim": None, "unit": "", "why": repr(e)[:300]}]))
        return 0
    print("MUTJSON " + json.dumps([{"id": r["id"], "status": r["status"], "sim": r["sim"], "unit": r["unit"], "why": r["why"]} for r in R.rows]))
    return 0


def launch(arg):
    p = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), f"--worker={arg}"], capture_output=True, text=True)
    lines = [l[8:] for l in p.stdout.splitlines() if l.startswith("MUTJSON ")]
    if not lines:
        return arg, [{"id": f"{arg}.CRASH", "status": "ERROR", "sim": None, "unit": "", "why": (p.stderr or "no output")[-300:]}]
    return arg, json.loads(lines[-1])


def main(argv):
    w = next((a.split("=", 1)[1] for a in argv if a.startswith("--worker=")), None)
    if w:
        return worker(w)
    with open(rs.NETLIST_PATH, encoding="utf-8") as f:
        on_disk_before = f.read()
    t0 = time.time()
    circs = sorted({c for _, _, cs in MUTANTS for c in cs.split(",")})
    jobs = [f"base:{c}" for c in circs] + [f"{k}:{c}" for k, (_, _, cs) in enumerate(MUTANTS) for c in cs.split(",")]
    n_work = max(1, min(len(jobs), (os.cpu_count() or 4) - 2))
    print(f"{len(jobs)} runs (baseline circuits {','.join(circs)} and {len(MUTANTS)} mutants) on {n_work} processes")
    with ThreadPoolExecutor(n_work) as ex:
        res = dict(ex.map(launch, jobs))
    base = {}
    for c in circs:
        for r in res[f"base:{c}"]:
            base[r["id"]] = r["status"]
    nb = {s: sum(1 for v in base.values() if v == s) for s in ("PASS", "INFO", "FAIL", "ERROR")}
    print(f"baseline: {len(base)} checks, {nb['PASS']} PASS, {nb['INFO']} INFO, {nb['FAIL']} FAIL, {nb['ERROR']} ERROR")
    base_bad = sorted(k for k, v in base.items() if v in ("FAIL", "ERROR"))
    if base_bad:
        # A check that already FAILS (or cannot run) on the real netlist can never count as a catch; the others still can.
        print(f"baseline FAIL/ERROR rows (never counted as catches): {', '.join(base_bad)}")
    if nb["PASS"] == 0:
        print("no check passes on the real netlist: mutants would prove nothing")
        return 2
    rows = []
    for k, (name, _, cs) in enumerate(MUTANTS):
        allr = [r for c in cs.split(",") for r in res[f"{k}:{c}"]]
        newfail = [r for r in allr if r["status"] == "FAIL" and base.get(r["id"]) == "PASS"]
        errors = [r for r in allr if r["status"] == "ERROR"]
        rows.append((name, cs, bool(newfail), newfail, errors))
        first = "; ".join(f"{r['id']} {rs.fmt(r['sim'], r['unit'])}" for r in newfail[:4])
        print(f"{'CAUGHT ' if newfail else 'MISSED '} {name:60} [{cs}] {len(newfail):3} checks fail"
              + (f", {len(errors)} errors" if errors else "") + (f"  [{first}]" if first else ""))
    with open(rs.NETLIST_PATH, encoding="utf-8") as f:
        assert f.read() == on_disk_before, "netlist.json changed on disk during the run"
    k = sum(1 for r in rows if r[2])
    secs = time.time() - t0
    print(f"\n{k} of {len(rows)} faults caught; netlist.json on disk unchanged; {secs:.1f} s")
    if "--write-results" in argv:
        write(rows, k, secs, base_bad)
        print(f"wrote the fault-injection section of {rs.RESULTS_PATH}")
    return 0 if k == len(rows) else 1


def write(rows, k, secs, base_bad=()):
    out = [rs.MUT_BEGIN,
           "## Fault injection (mutants.py)",
           "",
           f"Run by `python3 -I b6/tests/sim/mutants.py --write-results` on {time.strftime('%Y-%m-%d %H:%M')} ({secs:.0f} s). "
           "Each fault is made in an in-memory copy of `design/netlist.json`; the file is never written, and its text is "
           "compared before and after the run. A fault is CAUGHT when a check that passes on the real netlist turns FAIL. "
           "Each fault is run on the circuits that contain the part it changes (column 'circuits run'); the baseline is "
           "those circuits on the real netlist.",
           "",
           f"**{k} of {len(rows)} faults caught.**" + (f" Checks that FAIL or cannot run on the real netlist ({', '.join(base_bad)}) "
           "are never counted as catches." if base_bad else ""),
           "",
           "| fault | circuits run | caught | checks that turn FAIL (first five) |",
           "|---|---|---|---|"]
    for name, cs, caught, newfail, errors in rows:
        fl = "; ".join(f"{r['id']} ({rs.fmt(r['sim'], r['unit'])}: {r['why']})" for r in newfail[:5])
        more = f" and {len(newfail) - 5} more" if len(newfail) > 5 else ""
        err = f" ({len(errors)} ERROR rows as well)" if errors else ""
        out.append(f"| {name} | {cs} | {'yes' if caught else 'NO'} | {rs._md(fl + more + err)} |")
    out.append(rs.MUT_END)
    block = "\n".join(out)
    txt = open(rs.RESULTS_PATH, encoding="utf-8").read() if os.path.exists(rs.RESULTS_PATH) else ""
    if rs.MUT_BEGIN in txt and rs.MUT_END in txt:
        a = txt.index(rs.MUT_BEGIN)
        b = txt.index(rs.MUT_END) + len(rs.MUT_END)
        txt = txt[:a] + block + txt[b:]
    else:
        txt = txt.rstrip() + "\n\n" + block + "\n"
    with open(rs.RESULTS_PATH, "w", encoding="utf-8") as f:
        f.write(txt)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
