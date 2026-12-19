# B.6 numeric checks: an independent second calculation

`test_numbers.py` works out again every calculated figure in `b6/design/decisions.md` (revision 3, with the 3.1 scoping edit in section 13; the 3.2 edit says "no circuit change" and changes none of the figures used). It uses only the facts in `b6/design/FACTS.md` and the datasheet copies in `b6/design/sources/`, with formulas written for this file. Then it compares each result with the figure the document prints. The circuit helper's own scripts (`sources/b6calc*/`) were not opened.

It is not a circuit simulation.

Run (Python 3 standard library only):

    python3 -I b6/tests/numbers/test_numbers.py                  # print every line, run the planted faults
    python3 -I b6/tests/numbers/test_numbers.py --write-results  # also write RESULTS.md (written even when lines fail)
    python3 -I b6/tests/numbers/test_numbers.py --no-planted     # skip the planted-fault run

Exit code 0 only if every gated line passes and every planted fault is caught.

## Output

- **Line format.** Each line is numbered `N.nn` and grouped in 19 sections. It shows the quantity, my value, the document's figure (with its key in the script's `DOC` table), the band, the deviation, the source and PASS, FAIL or INFO.
- **RESULTS.md** keeps B.5's 8-column table: check number in column 1, value in column 3 and result in column 6, so a later simulation helper can read it by number as `tests/sim/run_sim.py` did.
- **Stable numbering.** New lines go at the end of their section.

## The band rule (fixed before anything was compared)

band = max(the line's stated band, one unit in the last digit the document printed).

| Stated band | Used for |
|---|---|
| 1 % | arithmetic |
| ±0.01 V | voltage margins |
| 2 % | table and log-scale interpolation |
| 3 % | IPC-2221 widths (1 oz = 1.378 mil) |
| 5 % | the ripple harmonic sum |
| 10 % | gate charge |
| 20 % | figures the document calls "about" |
| ±1 °C | temperatures from arithmetic |
| ±2 °C | temperatures through k(Tj) |
| ±10 °C | where k(Tj) is extrapolated above 125 °C |
| ±5 ns | the minimum-duty table |
| ±0.1 V | Crss coupling |
| exact | datasheet figures the document quotes (section 19) |

`(pick)` marks a line resting on a decisions.md [pick] or "not stated" figure, used as stated. `QUOTED` marks a datasheet figure whose datasheet is not in `sources/`.

## Covered

| Section | What it checks |
|---|---|
| 1–3 | The three over-voltage windows (trip and release, min/typ/max): resistor tolerance plus tempco, OV leakage, margins against 9.45, 12.24, 12.6, 21.6 and 26.4 V, and the rejected alternatives. |
| 4 | Inrush at first plug-in (Eq. 2, I_GATE 40/60/77 µA), ramp times, ½CV² energies, bleed time constants, T_DRV_EN, and F2's re-plug I²t. |
| 5–7 | VIN_PROT (solved together with the load budget), VIN_MEGA min and max, U11's heat table, the Mega regulator, the LM2940 backup, D7 leakage into R42 and V8_REG, and the +5V, +5V_SFX, +5V_MEGA and VIN_PROT budgets. |
| 8–9 | Fuse derating, the ATO let-through bands, fuse and jack heat, F1/F4 trip-time scaling, and the IPC-2221 widths. |
| 10–11 | Q3, Q4 and Q5 losses and Tj at 8/10.1/13.5 A in 50 and 60 °C air, with switching and Coss at 1–25 kHz; the small FETs; Q8 switching; and the minimum-pad and 2 oz cases. |
| 12–14 | D4 freewheel loss, the bulk-capacitor ripple split (harmonic sum), UV_12V ripple and spikes, Q5 overshoot, PWM frequency and steps, the lead build-up times, and the minimum-duty table (three-stage gate-charge model): every Q5 cell, and Q8 at n = 1, 2, 3 and 10. |
| 15 | Sound-board line levels and diode leakage, U6 VOH against VIH, the 24 V button clamp, ring data levels, LED resistors and VIN_SENSE. |
| 16 | Every calculated figure in the mis-plug matrix (section 11). |
| 17 | Drain-to-gate coupling: Crss(V) fitted to the three quoted read-offs, plus a time-stepped gate node. |
| 18 | Every section 13 limit row: against my value and against the section it cites. |
| 19 | Every quoted datasheet figure that has a copy in `sources/`. |

**Counting.** The 747 gated lines are not all independent recomputations. About 90 are exact checks of quoted datasheet figures (section 19), many repeat a figure that sections 6, 11 and 13 restate, and a few have the document's own figure or a constant as "mine" (they test that a restated figure matches the section it cites).

**Planted faults.** 13 figures are altered one at a time in memory: trip points, temperatures, part values (R1, R28, C32), the copper width, TOP, the budget total and a section 13 estimate. Each must make a line that passes in the real run FAIL.

## Not covered, or not confirmable here

- **Datasheets not in `sources/`.** The NTMFS5C628NL and NTMFS4C08N figures, LM2937/LM2940, the ATOF 287 derating table and its 160 % row, SMBJ28CA, Panasonic FR, the GlobTek jacks and Nichicon UHE are used as the document quotes them; nothing here confirms those quotes. The Same Sky PDFs were not parsed.
- **Not rebuilt.** Q3's 40–89 mJ re-plug transient, C22's 0.41 A ripple share (fridge cable and ESR not stated), Q8's 18 mW Coss term (Coss at 27 V not stated), the ring cap's 0.22 A typical and the cost figures.
- **Out of scope.** Anything in time beyond the two small models: real edges, ringing, plug-in transients, supply behaviour, real copper temperatures. The simulation step and the bench decide those.

RESULTS.md lists every assumption made here and every FAIL.
