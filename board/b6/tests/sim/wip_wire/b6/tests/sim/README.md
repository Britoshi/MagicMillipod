# b6/tests/sim: circuit simulation of the MagicMillipod carrier, rev B.6

What it is: every circuit the B.6 board depends on, built from `b6/design/netlist.json` by net name and part value and
run in ngspice, with each result checked against a limit from `b6/design/decisions.md` (rev 3.4, sections 6, 11, 12, 13,
17) and, where one exists, against the hand calculation in `b6/tests/numbers/RESULTS.md` (by its line number, never
renumbered). It follows B.5's `tests/sim`.

## Run it

```
python3 -I b6/tests/sim/run_sim.py                    # all circuits, about 7 minutes; exit 0 only with no FAIL and no ERROR
python3 -I b6/tests/sim/run_sim.py --only=4,9         # some circuits
python3 -I b6/tests/sim/run_sim.py --notes            # also print each check's note (circuit 9 lists what each run stressed)
python3 -I b6/tests/sim/run_sim.py --write-results    # also write RESULTS.md (keeps its fault-injection section)
python3 -I b6/tests/sim/mutants.py --write-results    # plant the faults (about 5 minutes, in parallel), fill RESULTS.md's fault-injection section
```

Needs only Python 3 and KiCad (it loads `libngspice.0.dylib` from inside KiCad.app through ctypes). It writes nothing but
`RESULTS.md`, and only when asked. The netlist is read, never written; `mutants.py` changes an in-memory copy and checks
the file is unchanged afterwards.

## Files

| file | what |
|---|---|
| `run_sim.py` | the netlist-to-SPICE builder, the outside world (supplies, strips, the Mega, leads), the checks, the report |
| `models.lib` | hand-written device models from datasheet figures only (no vendor SPICE); each is checked against its own datasheet in circuit 0 (M.xx) |
| `mutants.py` | fault injection: 18 planted faults, each run on the circuits that hold the part, in parallel; each must turn a check that passes on the real netlist into a FAIL (a check that already fails there, or a run that cannot be simulated, never counts as a catch) |
| `RESULTS.md` | the last full run: counts, every FAIL and every finding, the DUTY_MIN and speaker-coupling figures, assumptions, what changed after a first run, what could not be simulated, and one table per circuit |

## Circuits

| # | what |
|---|---|
| 0 | device models against their datasheets |
| 1-3 | the SETUP, UV and FRIDGE inputs (LM74502 + back-to-back FETs): over-voltage trip and release at the corners, inrush, re-plug energy against the SOA, F2's I2t |
| 4 | the UV switch Q5 with D4 at 8, 10.1 and 13.5 A, 50 and 60 C air, over the duty range at 25 kHz: losses and Tj of Q3, Q4, Q5, D4; C15-C17 ripple; drain overshoot with leads to 5 uH; OV_UV ringing |
| 5 | the fridge switch Q8 at 1-1.5 A: the same set |
| 6 | DUTY_MIN = 2: fully-on times for 1-10 counts at VDD 7.6 and 8.4 V over threshold corners; cycle-to-cycle; light against count |
| 7 | partial power (DEC 12) and coupling into the speaker band (NT1, +5V_SFX while the UV fades, magnetic pick-up) |
| 8 | DC: sound-board lines, U6, the button and staff clamps at 24 V, U11's heat, VIN_PROT / VIN_MEGA over the SETUP range, Q1/Q2 |
| 9 | every mis-plug row 1-41 of DEC 11 and two supplies at once, each run scanned against every rating it reaches |

## Reading a result

PASS: inside its limit and its agreement band. FAIL: outside either. INFO: shown, not gated (a finding, an impossible
row, or a figure with no limit). ERROR: the simulation could not run; never counted as a pass. Bands were fixed before
each check's first run; anything changed afterwards is listed in RESULTS.md under "Changed after a first run".
