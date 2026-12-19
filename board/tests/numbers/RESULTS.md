# Numeric design checks: results (carrier board revision B.5)

Written by `test_numbers.py --write-results` on 2026-12-17 01:51 with Python 3.15.0. Every table and list below is the output of that run, unedited.

**These are hand calculations made repeatable. They are NOT a circuit simulation.** The real simulator (ngspice) is not installed and was not used. The file works out voltages and currents in the resistor networks exactly, compares them with datasheet limits, and does simple heat and RC arithmetic. It cannot see anything that happens in time (edges, ringing, power ramps, the real plug-in pulse). See 'What these calculations cannot show'.

Run it again with `python3 -I tests/numbers/test_numbers.py` (exit code 0 only if every pass/fail check passes, every negative control breaks its limit, and every deliberately wrong value in the sweep is caught).

- `PASS` / `FAIL`: a gated check. `THIN` after the margin means under 20 %. `THIN (part ratings)` means the small margin is fixed by the parts themselves, not by this circuit.
- `NEG-OK`: a negative control. A deliberately wrong value or the old arrangement was put through the same limit and broke it, as it must.
- `INFO`: information, not gated. `INFO-EXCEEDS` means the value is over its indicative limit: read these.
- Margin = distance from the limit as a share of the limit.
- `+tol` / `-tol` in a line: that resistor at the top or bottom of its tolerance, 1 % (decisions.md section 2).

## Summary

SUMMARY: 493 lines = 224 pass/fail checks (224 PASS, 0 FAIL; 33 pass with under 20 % margin, 12 of those fixed by part ratings) + 27 negative controls (27 broke their limit as required) + 242 information lines (36 over their indicative limit). Sweep: 99 deliberately wrong values, 99 caught; 0 pass/fail check(s) never made to fail by any of them. unittest: 21 test groups, 0 failures, 0 errors. RESULT: ALL PASS/FAIL CHECKS PASS (exit code 0).

### FAIL

None.

### Passing with a thin margin (under 20 %) that depends on this design

- 1.21 Pico pin a plain input, no pull: Pico pin [pull-up 5 V]: 3.453 V against <= 3.63 V (margin 4.9 %)
- 1.29 Pico in reset, worst corner: sound-board pin against the sound chip's own HIGH threshold: 2.699 V against >= 2.31 V (margin 16.8 %)
- 1.33 Pico 2 in reset, pull-down 36k: sound-board pin against the sound chip's own HIGH threshold: 2.641 V against >= 2.31 V (margin 14.3 %)
- 1.34 Pico 2 in reset, worst corner (3V3 -3 %, R1 +tol, pull-down 36k, 1 uA leakage each pin): sound-board pin against the sound chip's own HIGH threshold: 2.547 V against >= 2.31 V (margin 10.2 %)
- 4.26 +24 V in: fuse F1 voltage rating, supply +5 %: 25.2 V against <= 30 V (margin 16.0 %)
- 4.27 +24 V in: DC jack J1 voltage rating, supply +5 %: 25.2 V against <= 30 V (margin 16.0 %)
- 4.28 +24 V in: amplifier chip absolute maximum, supply +5 %: 25.2 V against <= 30 V (margin 16.0 %)
- 4.29 +24 V in, nominal 24.0 V: amplifier board's stated working range: 24 V against <= 24 V (margin 0.0 %)
- 5.26 UV current through the J7 DC jack UV OUT (B.5; B.4 had a 17.5 A screw terminal here): 5 A against <= 5 A (margin 0.0 %)
- 6.01 gate voltage when ON, +5V rail at its 4.8 V minimum: 4.712 V against >= 4 V (margin 17.8 %)
- 6.09 junction temperature at 5 A, 100 % duty, inside the case at 40 C: 140.8 C against <= 175 C (margin 19.5 %)
- 6.19 junction temperature, 12 V UV, 5 A, PWM just under 100 %, inside the case at 40 C: 158 C against <= 175 C (margin 9.7 %)
- 7.02 peak current when Q2 turns off (the light's 5 A) against the diode's average rating: 5 A against <= 5 A (margin 0.0 %)
- 9.17 4 ohm speaker: sustained full power (10 % distortion, 20.0 W): board + amplifier, fuse at 40 C: 2.181 A against <= 2.49 A (margin 12.4 %)
- 9.18 4 ohm speaker: sustained full power (10 % distortion, 20.0 W): board + amplifier, fuse at 50 C: 2.181 A against <= 2.31 A (margin 5.6 %)
- 9.22 original brief: 19 W continuous + capped lights, fuse at 50 C: 2.081 A against <= 2.31 A (margin 9.9 %)
- 12.22 (b) sound-board lines while a Pico 2 boots (pull-down as strong as 36k): 2.641 V against >= 2.31 V (margin 14.3 %)
- 12.38 (f) sound-board lines, pull-down 36k (Pico 2): 2.641 V against >= 2.31 V (margin 14.3 %)
- 17.01 F2 voltage rating, 24 V supply +5 % (B.5: F2 sits on the 12 V input): 25.2 V against <= 30 V (margin 16.0 %)
- 18.01 +24 V in: UV OUT jack J7 voltage rating, supply +5 % (the UV branch sees the 12 V input): 25.2 V against <= 30 V (margin 16.0 %)
- 19.12 C1 ripple current, 25 kHz, 3.85 A light at 50 % duty (the worst), amplifier plugged in; worst of C1 ESR 0.035 / 0.07 ohm, amplifier capacitor 0.8 / 1.2 mF and 0.07 / 0.15 ohm: 1.499 A against <= 1.79 A (margin 16.3 %)

### Passing with a thin margin that is fixed by part ratings

- 1.04 Pico drives HIGH: Pico pin [pull-up 3.3 V]: 3.3 V against <= 3.63 V (margin 9.1 %)
- 1.08 Pico in reset, pull-down 80k: Pico pin [pull-up 3.3 V]: 2.963 V against <= 3.63 V (margin 18.4 %)
- 1.10 Pico pin a plain input, no pull: Pico pin [pull-up 3.3 V]: 3.3 V against <= 3.63 V (margin 9.1 %)
- 1.15 Pico drives HIGH: Pico pin [pull-up 5 V]: 3.303 V against <= 3.63 V (margin 9.0 %)
- 1.17 Pico in reset, pull-down 50k: Pico pin [pull-up 5 V]: 2.921 V against <= 3.63 V (margin 19.5 %)
- 1.19 Pico in reset, pull-down 80k: Pico pin [pull-up 5 V]: 3.101 V against <= 3.63 V (margin 14.6 %)
- 11.05 VSYS from the 5 V rail, highest (rail 5.2 V, D3 drops 0.2 V): 5 V against <= 5.5 V (margin 9.1 %)
- 12.25 (c) highest VSYS (USB at 5.25 V through the Pico's own diode): 5.05 V against <= 5.5 V (margin 8.2 %)
- 13.01 5 V rail at its 5.2 V maximum against the rings' supply rating: 5.2 V against <= 5.3 V (margin 1.9 %)
- 13.02 5 V rail at its 5.2 V maximum against U4's supply range: 5.2 V against <= 5.5 V (margin 5.5 %)
- 13.03 5 V rail at its 5.2 V maximum against the sound board's supply range: 5.2 V against <= 5.5 V (margin 5.5 %)
- 13.04 5 V rail at its 4.8 V minimum against U4's supply range: 4.8 V against >= 4.5 V (margin 6.7 %)

### Information lines over their indicative limit (not gated)

- 1.40 Pico socket empty AND visitor button held: sound-board pin: 1.081 V against >= 2.31 V
- 1.45 OLD, old pull-up to 5 V, Pico pin a plain input: Pico pin: 5 V against <= 3.63 V
- 3.20 two things wrong at once: Pico 2 pull-up on by mistake AND a constant 120 uA of erratum current: 943.4 mV against <= 800 mV
- 3.24 shorted ring data line: that current against the 8 mA the output is specified for: 15.92 mA against <= 8 mA
- 4.30 +24 V in, supply +5 %: against the amplifier board's 24 V: 25.2 V against <= 24 V
- 6.20 junction temperature, 12 V UV, 5 A, PWM just under 100 %, ambient 50 C: 179.9 C against <= 175 C
- 6.21 24 V supply (survival case), 5 A, PWM, ambient 50 C: 197.2 C against <= 175 C
- 6.29 old breadboard gate against the highest threshold (at its threshold a FET passes only 250 uA): 1.65 V against >= 2 V
- 8.10 TOTAL with the cap removed and a Pico W at radio peak: 1.685 A against <= 1.5 A
- 9.26 4 ohm speaker at sustained full power + cap removed, fuse at 50 C: 2.658 A against <= 2.31 A
- 9.27 4 ohm speaker driven into hard clipping (square wave, 32 W) + capped lights, fuse at 23 C: 3.359 A against <= 3 A
- 9.31 current the fuse may pass for a long time without opening, 23 C, against the jack's rating: 6 A against <= 5 A
- 12.17 (a) the 1N5819's hot figure (10 mA maximum at 100 C and its full 40 V) against that: 10 mA against <= 2.228 mA
- 12.32 (e) sound-board lines, visitor button held: 1.081 V against >= 2.31 V
- 13.19 rough air temperature rise inside a closed 160 x 110 x 45 mm box (8 W/m2K, back face not counted): 15.14 C against <= 15 C
- 13.21 Q2 metal tab temperature at 5 A inside the case (no heatsink): 138.5 C against <= 60 C
- 13.23 Q2 gate lifted by the 12 V input's plug-in edge while U4 is unpowered: instant 24 V step (capacitive divider Crss / (Crss + Ciss)): 1.946 V against <= 1 V
- 16.04 12 V plug-in: the same peak against the fuse's 40 A figure: 84 A against <= 40 A
- 16.09 24 V plug-in: the same peak against the fuse's 40 A figure: 168 A against <= 40 A
- 16.14 24 V plug-in, what-if: a stiff supply with only the fuse and C1 in the loop (0.09 ohm): peak current: 280 A against <= 260 A
- 17.34 what the placeholder F2 (MF-R500) holds at 40 C, against a 5 A light: 4.15 A against >= 5 A
- 17.35 what the placeholder F2 (MF-R500) holds at 50 C, against a 5 A light: 3.85 A against >= 5 A
- 17.36 what a MF-R600 holds at 50 C, against a 5 A light: 4.62 A against >= 5 A
- 18.03 the same design case through the jack J1: 7.181 A against <= 5 A
- 18.15 adapter current with a 3 A UV light, 4 ohm full power: 5.181 A against <= 5 A
- 18.17 adapter current with a 5 A UV light, 4 ohm full power: 7.181 A against <= 5 A
- 18.18 adapter current with a 5 A UV light, 8 ohm normal volume: 5.344 A against <= 5 A
- 18.20 F1 and F2 hold currents together at 23 C (can flow for hours with neither fuse opening) against the J1 jack: 8 A against <= 5 A
- 18.22 F2 placeholder hold at 50 C against the largest UV current J1 allows at 8 ohm normal volume: 3.85 A against >= 4.656 A
- 18.23 F2 placeholder trip current at 23 C against the UV OUT jack's 5 A: 10 A against <= 5 A
- 19.06 Q2 junction, 3.85 A, PWM at 25 kHz just under 100 % (conduction at the 4 V row + section 6's switching bound), 50 C air, no heatsink: 319 C against <= 125 C
- 19.07 Q2 junction, 5 A, PWM at 25 kHz just under 100 % (conduction at the 4 V row + section 6's switching bound), 50 C air, no heatsink: 594 C against <= 175 C
- 19.10 section 6's switching-time bound against that budget: 4.244 us against <= 550.7 ns
- 19.16 C1 ripple current, 25 kHz, 3.85 A, 50 %, amplifier unplugged and C1 at 0.035 ohm: 1.8 A against <= 1.79 A
- 19.17 C1 ripple current, 25 kHz, 5 A light, 50 %, amplifier plugged in, worst of the same grid: 1.946 A against <= 1.79 A
- 19.27 C1 ripple current, the simulation's case (3.85 A, 25 kHz, 50 %), against the Nichicon UVR1V471MPD that the order list allowed until 2026-12-17: 993 mA against <= 650 mA

### What is pass/fail and what is information

- Pass/fail (gated): limits from a datasheet, decisions.md or the task, inside the operating envelope: 12 V supply within 5 %, 25 C room, 40 C inside the case, lights capped, cables up to 3 m. The fuse F1 is also gated at 40 C and 50 C because the task names those. 24 V and reversed supplies are gated against absolute maximum ratings.
- Information (not gated): faults, abuse, two things wrong at once, cap-removed cases, 50 C for the MOSFETs, and everything about the unknown UV light and the placeholder fuse F2.
- Revision B.5 (section 18): the J7 jack's voltage rating and J1B's rating against the 5 A design light are gated, with a negative control (F2 moved behind F1); the UV current limits, the adapter, F2 and the copper currents are information, because the UV light's current is unknown.
- Chosen with the number already known, and said so: (1) the amplifier board's 24 V limit is gated at nominal 24.0 V (0 % margin), the +5 % figure is information; (2) the inrush peak against the fuse's 40 A figure is information, because that figure is a fault rating and no pulse rating exists; (3) the ground-lift case with the brightness cap removed was pass/fail in the revision B file and is information here, like every other cap-removed case.
- Pico 2 figures (32k pull-up, 36k pull-down, constant 120 uA of erratum current) are gated wherever the design relies on a pin level, because decisions.md section 3 lists them.
- Section 19 (UV PWM at 25 kHz, added 2026-12-17), chosen with the numbers already known, and said so: Q2's junction at 25 kHz is INFORMATION here, because section 6's switching bound (maximum gate-drain charge at a 44 V swing, half V x I x t per edge) puts it far over both 125 C and 175 C, while the same bound was about 12 times the simulated switching energy at 1 kHz. The gated Q2 temperature at 25 kHz is in tests/sim (the model's measured edges). Gated here: both edges inside one period, the gate-drive power in R13, and C1's ripple current at the worst point of a 3.85 A fade with the amplifier plugged in, against a listing figure that is itself an assumption (a thin margin, shown on the line). The amplifier-unplugged and 5 A light cases are information.

## The checks, section by section

### 0. Solver self-tests (exact arithmetic against closed-form answers)

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 0.01 | divider, 10 V across 1k over 3k | 7.5 V | exact 7.5 V |  | PASS | closed form |  |
| 0.02 | three-resistor node (Millman) | 3.714 V | exact 3.714 V |  | PASS | closed form |  |
| 0.03 | unbalanced bridge, current in the middle resistor | 1.29 mA | exact 1.29 mA |  | PASS | Thevenin closed form |  |
| 0.04 | Kirchhoff current sum at bridge node X | 0 A | exact 0 A |  | PASS | must be exactly zero |  |
| 0.05 | balanced bridge, current in the middle resistor | 0 A | exact 0 A |  | PASS | closed form |  |
| 0.06 | 1 mA into 4.7k | 4.7 V | exact 4.7 V |  | PASS | closed form |  |
| 0.07 | open-ended resistor carries no current and its far end follows | 3.3 V | exact 3.3 V |  | PASS | closed form |  |
| 0.08 | a floating island is refused, not given a number | 1 x | exact 1 x |  | PASS | must raise FloatingNetwork |  |
| 0.09 | thermal iteration with flat resistance: 25 C + 10 C/W x 1 W | 35 C | exact 35 C |  | PASS | closed form |  |
| 0.10 | thermal iteration reports runaway when the loop gain is 1 or more | 1 x | exact 1 x |  | PASS | loop gain 100 x 100 x 0.1 x 0.01 = 10 |  |
| 0.11 | RC edge: time from 3 V toward 0 V to cross 1 V with a 1 ms time constant | 1.099 ms | exact 1.099 ms |  | PASS | closed form |  |
| 0.12 | RC edge that never reaches its threshold is reported as never | 1 x | exact 1 x |  | PASS | must be infinite |  |
| 0.13 | negative control: a deliberately wrong expected answer (3.3 V across 10k over 10k 'should be' 1.0 V) | 1.65 V | exact 1 V |  | NEG-OK | closed form is 1.65 V | breaks this limit, as it must. the comparison rejects a wrong answer |

### 1. Sound-board control lines T0/T1/T2/RST (R1-R4 10k to +3V3 at the Pico pin, R19-R22 1k in series)

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 1.01 | Pico drives LOW: sound-board pin [pull-up 3.3 V] | 76.95 mV | <= 800 mV | +90.4 % | PASS | TASK; RP2040 T646 VIL | Pico pin 44.72 mV |
| 1.02 | Pico drives LOW: current the Pico pin sinks [pull-up 3.3 V] | 357.8 uA | <= 4 mA | +91.1 % | PASS | RP2040 T635/T646 (default 4 mA drive) |  |
| 1.03 | Pico drives HIGH: sound-board pin [pull-up 3.3 V] | 3.3 V | >= 2 V | +65.0 % | PASS | TASK; RP2040 T646 VIH |  |
| 1.04 | Pico drives HIGH: Pico pin [pull-up 3.3 V] | 3.3 V | <= 3.63 V | +9.1 % THIN (part ratings) | PASS | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) | pin sources 0 A |
| 1.05 | Pico in reset, pull-down 50k: sound-board pin [pull-up 3.3 V] | 2.797 V | >= 2 V | +39.8 % | PASS | TASK; RP2040 T646 VIH |  |
| 1.06 | Pico in reset, pull-down 50k: Pico pin [pull-up 3.3 V] | 2.792 V | <= 3.63 V | +23.1 % | PASS | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) | the pull-down takes 55.84 uA |
| 1.07 | Pico in reset, pull-down 80k: sound-board pin [pull-up 3.3 V] | 2.966 V | >= 2 V | +48.3 % | PASS | TASK; RP2040 T646 VIH |  |
| 1.08 | Pico in reset, pull-down 80k: Pico pin [pull-up 3.3 V] | 2.963 V | <= 3.63 V | +18.4 % THIN (part ratings) | PASS | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) | the pull-down takes 37.04 uA |
| 1.09 | Pico pin a plain input, no pull: sound-board pin [pull-up 3.3 V] | 3.3 V | >= 2 V | +65.0 % | PASS | TASK; RP2040 T646 VIH |  |
| 1.10 | Pico pin a plain input, no pull: Pico pin [pull-up 3.3 V] | 3.3 V | <= 3.63 V | +9.1 % THIN (part ratings) | PASS | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) | 0 V above the 3.3 V rail; 0 A flows back into +3V3 through R1 |
| 1.11 | Pico socket empty, button released: sound-board pin [pull-up 3.3 V] | 3.2 V | >= 2 V | +60.0 % | PASS | TASK; RP2040 T646 VIH | the +3V3 net is not powered: it floats up to 3.2 V through the pull-ups (TP3 and J9 pin 1 will show it) |
| 1.12 | Pico drives LOW: sound-board pin [pull-up 5 V] | 95.84 mV | <= 800 mV | +88.0 % | PASS | TASK; RP2040 T646 VIL | Pico pin 46.8 mV |
| 1.13 | Pico drives LOW: current the Pico pin sinks [pull-up 5 V] | 374.4 uA | <= 4 mA | +90.6 % | PASS | RP2040 T635/T646 (default 4 mA drive) |  |
| 1.14 | Pico drives HIGH: sound-board pin [pull-up 5 V] | 3.32 V | >= 2 V | +66.0 % | PASS | TASK; RP2040 T646 VIH |  |
| 1.15 | Pico drives HIGH: Pico pin [pull-up 5 V] | 3.303 V | <= 3.63 V | +9.0 % THIN (part ratings) | PASS | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) | pin sinks 16.52 uA |
| 1.16 | Pico in reset, pull-down 50k: sound-board pin [pull-up 5 V] | 2.942 V | >= 2 V | +47.1 % | PASS | TASK; RP2040 T646 VIH |  |
| 1.17 | Pico in reset, pull-down 50k: Pico pin [pull-up 5 V] | 2.921 V | <= 3.63 V | +19.5 % THIN (part ratings) | PASS | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) | the pull-down takes 58.43 uA |
| 1.18 | Pico in reset, pull-down 80k: sound-board pin [pull-up 5 V] | 3.119 V | >= 2 V | +56.0 % | PASS | TASK; RP2040 T646 VIH |  |
| 1.19 | Pico in reset, pull-down 80k: Pico pin [pull-up 5 V] | 3.101 V | <= 3.63 V | +14.6 % THIN (part ratings) | PASS | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) | the pull-down takes 38.76 uA |
| 1.20 | Pico pin a plain input, no pull: sound-board pin [pull-up 5 V] | 3.468 V | >= 2 V | +73.4 % | PASS | TASK; RP2040 T646 VIH |  |
| 1.21 | Pico pin a plain input, no pull: Pico pin [pull-up 5 V] | 3.453 V | <= 3.63 V | +4.9 % THIN | PASS | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) | 153.2 mV above the 3.3 V rail; 15.32 uA flows back into +3V3 through R1 |
| 1.22 | Pico socket empty, button released: sound-board pin [pull-up 5 V] | 4.9 V | >= 2 V | +145.0 % | PASS | TASK; RP2040 T646 VIH | the +3V3 net is not powered: it floats up to 4.9 V through the pull-ups (TP3 and J9 pin 1 will show it) |
| 1.23 | Pico drives LOW: sound-board pin against the sound chip's own LOW threshold at its lowest allowed I/O rail (0.3 x 1.8 V) | 95.84 mV | <= 540 mV | +82.3 % | PASS | VS1000 3.12, 3.2 |  |
| 1.24 | Pico drives HIGH: sound-board pin against the sound chip's own HIGH threshold | 3.3 V | >= 2.31 V | +42.9 % | PASS | VS1000 3.12 (0.7 x IOVDD); IOVDD 3.3 V ASSUME |  |
| 1.25 | Pico in reset, pull-down 50k: sound-board pin against the sound chip's own HIGH threshold | 2.797 V | >= 2.31 V | +21.1 % | PASS | VS1000 3.12 (0.7 x IOVDD); IOVDD 3.3 V ASSUME |  |
| 1.26 | Pico in reset, pull-down 80k: sound-board pin against the sound chip's own HIGH threshold | 2.966 V | >= 2.31 V | +28.4 % | PASS | VS1000 3.12 (0.7 x IOVDD); IOVDD 3.3 V ASSUME |  |
| 1.27 | Pico pin a plain input: sound-board pin against the sound chip's own HIGH threshold | 3.3 V | >= 2.31 V | +42.9 % | PASS | VS1000 3.12 (0.7 x IOVDD); IOVDD 3.3 V ASSUME |  |
| 1.28 | Pico in reset, worst corner (3V3 -3 %, R1 +tol, pull-down 50k, 1 uA leakage each pin): sound-board pin | 2.699 V | >= 2 V | +35.0 % | PASS | TASK; RP2040 T646 VIH |  |
| 1.29 | Pico in reset, worst corner: sound-board pin against the sound chip's own HIGH threshold | 2.699 V | >= 2.31 V | +16.8 % THIN | PASS | VS1000 3.12 (0.7 x IOVDD); IOVDD 3.3 V ASSUME |  |
| 1.30 | Pico in reset, worst corner, if the sound chip's I/O rail were at its 3.6 V maximum: sound-board pin | 2.724 V | >= 2.52 V | +8.1 % | INFO | VS1000 3.1, 3.12 | beyond the envelope: the I/O rail is expected near 3.3 V |
| 1.31 | what-if: R1-R4 = 4.7k instead of 10k, Pico in reset, pull-down 50k: sound-board pin | 3.031 V | >= 2.31 V | +31.2 % | INFO | ASSUME (a suggestion, not the design) | the Pico would then sink 714.9 uA per line when LOW |
| 1.32 | Pico 2 in reset, pull-down 36k: sound-board pin | 2.641 V | >= 2 V | +32.0 % | PASS | TASK; RP2040 T646 VIH |  |
| 1.33 | Pico 2 in reset, pull-down 36k: sound-board pin against the sound chip's own HIGH threshold | 2.641 V | >= 2.31 V | +14.3 % THIN | PASS | VS1000 3.12 (0.7 x IOVDD); DEC s3 / PM s8 (Pico 2 pull-down 36k to 113k) |  |
| 1.34 | Pico 2 in reset, worst corner (3V3 -3 %, R1 +tol, pull-down 36k, 1 uA leakage each pin): sound-board pin against the sound chip's own HIGH threshold | 2.547 V | >= 2.31 V | +10.2 % THIN | PASS | VS1000 3.12 (0.7 x IOVDD); DEC s3 / PM s8 (Pico 2 pull-down 36k to 113k) |  |
| 1.35 | what-if: R1-R4 = 4.7k, Pico 2 in reset, same worst corner: sound-board pin | 2.841 V | >= 2.31 V | +23.0 % | INFO | ASSUME (a suggestion, not the design) |  |
| 1.36 | highest Pico pin voltage at the tolerance corner (plain input, pull-up to 5.2 V, 3V3 at +3 %) | 3.589 V | <= 3.63 V | +1.1 % | INFO | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) | the 3.3 V rail is itself at 3.40 V in this corner |
| 1.37 | plain input, pull-up to 5.2 V, tolerance corner: Pico pin above its own supply rail | 189.6 mV | <= 300 mV | +36.8 % | PASS | RP2040 T646 (VIH max = IOVDD + 0.3 V) |  |
| 1.38 | plain input, pull-up to 5.2 V, tolerance corner: Pico pin above its rail, against the absolute maximum | 189.6 mV | <= 500 mV | +62.1 % | PASS | RP2040 T643 (IOVDD + 0.5 V) |  |
| 1.39 | realistic worst case: plain input, pull-up to the sound chip's 3.6 V maximum I/O rail: Pico pin | 3.327 V | <= 3.63 V | +8.3 % | INFO | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) |  |
| 1.40 | Pico socket empty AND visitor button held: sound-board pin | 1.081 V | >= 2.31 V | -53.2 % | INFO-EXCEEDS | VS1000 3.12 (0.7 x IOVDD); IOVDD 3.3 V ASSUME | sneak path R1-R4 -> +3V3 net -> R26 -> button -> ground; +3V3 net at 847.7 mV. The level is undefined: sounds may trigger. Bench nuisance only |
| 1.41 | OLD, Pico drives LOW: sound-board pin [old pull-up to 3.3 V, sound-board pull-up 3.3 V] | 1.739 V | <= 800 mV | -117.3 % | NEG-OK | TASK; RP2040 T646 VIL | breaks this limit, as it must. the two 10k resistors form a divider, so a LOW never arrives |
| 1.42 | OLD, Pico drives LOW: sound-board pin [old pull-up to 3.3 V, sound-board pull-up 5 V] | 1.82 V | <= 800 mV | -127.5 % | NEG-OK | TASK; RP2040 T646 VIL | breaks this limit, as it must. the two 10k resistors form a divider, so a LOW never arrives |
| 1.43 | OLD, Pico drives LOW: sound-board pin [old pull-up to 5 V, sound-board pull-up 3.3 V] | 2.553 V | <= 800 mV | -219.1 % | NEG-OK | TASK; RP2040 T646 VIL | breaks this limit, as it must. the two 10k resistors form a divider, so a LOW never arrives |
| 1.44 | OLD, Pico drives LOW: sound-board pin [old pull-up to 5 V, sound-board pull-up 5 V] | 2.635 V | <= 800 mV | -229.3 % | NEG-OK | TASK; RP2040 T646 VIL | breaks this limit, as it must. the two 10k resistors form a divider, so a LOW never arrives |
| 1.45 | OLD, old pull-up to 5 V, Pico pin a plain input: Pico pin | 5 V | <= 3.63 V | -37.7 % | INFO-EXCEEDS | RP2040 T643 IOVDD max 3.63 V (stricter than DEC s3, which allows rail + 0.5 V = 3.8 V) | a second limit the old arrangement breaks, if its pull-up was on 5 V |
| 1.46 | OLD, old pull-up to 3.3 V, Pico in reset, pull-down 50k: sound-board pin | 2.866 V | >= 2 V | +43.3 % | INFO | TASK; RP2040 T646 VIH | the HIGH side of the old arrangement was fine; the LOW side was the fault |

- The sound board's 100k pull-up is run to 3.3 V and to 5 V, as the brief asks. parts_mechanical.md says the schematic
- shows it on the chip's own I/O rail (1.8 to 3.6 V), so the 5 V rows are a deliberately pessimistic bracket.
- Negative control: OLD arrangement = 10k in series, plus a 10k pull-up on the sound-board side of it.
- The brief does not say which rail that old pull-up went to, so both are run (assumption).
- **=>** revision B at nominal values: every LOW is 95.84 mV or less, every HIGH is 2.797 V or more, no Pico pin goes above 3.453 V, and a pin sinks 374.4 uA at most.
- **=>** while the Pico is in reset the lines sit at 2.70 V in the worst corner: 17 % above the sound chip's own 2.31 V threshold. Enough, but not generous.
- **=>** a Pico 2 pulls down harder (as low as 36k): 2.55 V in the same corner, only 10 % above that threshold. With R1-R4 at 4.7k it would be 2.84 V.
- **=>** old arrangement: a commanded LOW stays at 1.74 V or more, above the 0.8 V limit, with either pull-up rail.
- **=>** firmware: pull these lines LOW or release them (make the pin an input). Adafruit says the triggers are for switches to ground, not driven levels.

### 2. Visitor button GP14 (R26 10k BTN_EXT to +3V3, R27 2.2k BTN_EXT to GP14, C4 100 nF, D5 BAT85 GP14 to +3V3)

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 2.01 | released: level at GP14 (1 uA leakage) | 3.288 V | >= 2 V | +64.4 % | PASS | RP2040 T646 and RP2350 (PM s8): VIH 2.0 V |  |
| 2.02 | pressed, original Pico, perfect contact, no internal pull-up, 21 uA leakage: level at GP14 | 46.2 mV | <= 800 mV | +94.2 % | PASS | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V |  |
| 2.03 | pressed, original Pico, 100 ohm of cable and contact, internal pull-up 50k, worst corner: level at GP14 | 229.8 mV | <= 800 mV | +71.3 % | PASS | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V |  |
| 2.04 | pressed, Pico 2 pessimistic model, perfect contact, nominal parts: level at GP14 | 500.5 mV | <= 800 mV | +37.4 % | PASS | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V |  |
| 2.05 | pressed, Pico 2 pessimistic model, 100 ohm of cable and contact: level at GP14 | 552 mV | <= 800 mV | +31.0 % | PASS | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V | current through the contact 550.4 uA |
| 2.06 | pressed, Pico 2 pessimistic model, 100 ohm, worst corner (3V3 +3 %, R26 -tol, R27 +tol): level at GP14 | 564.5 mV | <= 800 mV | +29.4 % | PASS | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V |  |
| 2.07 | pressed, Pico 2 REALISTIC settled level (no erratum current below 0.8 V, pull-up 32k, 2 uA, 100 ohm, worst corner) | 265.9 mV | <= 800 mV | +66.8 % | INFO | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V | the pessimistic level is under 0.8 V, so the pin cannot hang in the 0.8 to 2.0 V band: it falls through it and settles here |
| 2.08 | resistance that makes this LOW (R27 +tol plus 100 ohm) against the Pico 2 erratum's 8.2k rule | 2.322 kohm | <= 8.2 kohm | +71.7 % | PASS | DEC s3 / PM s8 (8.2k or less) |  |
| 2.09 | erratum current at which the worst-corner pressed level would reach 0.8 V | 228.8 uA | >= 120 uA | +90.7 % | INFO | derived | the datasheet's 120 uA is a typical figure, not a maximum: this is the room above it |
| 2.10 | largest cable + contact resistance that still reads LOW in the pessimistic model (nominal parts) | 620.3 ohm |  |  | INFO | derived |  |
| 2.11 | steady current through the pressed button contact | 426.5 uA |  |  | INFO | derived | a small 'wetting' current: prefer a button with gold-plated or sealed contacts |
| 2.12 | negative control: R27 = 4.7k (revision B.1), Pico 2 pessimistic model, 100 ohm: level at GP14 | 1.043 V | <= 800 mV | -30.4 % | NEG-OK | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V | breaks this limit, as it must. why B.2 went to 2.2k |
| 2.13 | time constant on press (C4 +20 % through R27 + 100 ohm) | 278.5 us |  |  | INFO | DEC 2.7 values |  |
| 2.14 | time constant on release (C4 +20 % through R26 + R27) | 1.479 ms |  |  | INFO | DEC 2.7 values |  |
| 2.15 | time from contact closing to GP14 below 0.8 V (heading for the pessimistic level) | 693 us | <= 40 ms | +98.3 % | PASS | TASK (firmware debounce 40 ms; the code was not read) |  |
| 2.16 | time from contact opening to GP14 above 2.0 V | 1.45 ms | <= 40 ms | +96.4 % | PASS | TASK (firmware debounce 40 ms; the code was not read) |  |
| 2.17 | negative control: C4 fitted as 10 uF instead of 100 nF: time from contact closing to GP14 below 0.8 V | 69.3 ms | <= 40 ms | -73.2 % | NEG-OK | TASK (firmware debounce 40 ms; the code was not read) | breaks this limit, as it must |
| 2.18 | 5 V (rail at 5.2 V) on J4 pin 4: GP14 above the 3.3 V rail (BAT85 maximum drop at the next table current) | 320 mV | <= 500 mV | +36.0 % | PASS | DEC s3 (pin max = 3.3 V rail + 0.5 V); BAT85 VF max table | D5 carries 917.8 uA at most |
| 2.19 | 5 V (rail at 5.2 V) on J4 pin 4: current pushed into the 3.3 V rail (through D5 and R26) | 1.12 mA | <= 15 mA | +92.5 % | PASS | TASK / ASSUME (the Pico itself draws 15 mA or more) | if the Pico drew less than this, the rail would be lifted |
| 2.20 | 5 V (rail at 5.2 V) on J4 pin 4: heat in R27 | 1.835 mW | <= 250 mW | +99.3 % | PASS | DEC s2 (0.25 W resistors) |  |
| 2.21 | 12 V (supply +5 %) on J4 pin 4: GP14 above the 3.3 V rail (BAT85 maximum drop at the next table current) | 400 mV | <= 500 mV | +20.0 % | PASS | DEC s3 (pin max = 3.3 V rail + 0.5 V); BAT85 VF max table | D5 carries 4.315 mA at most |
| 2.22 | 12 V (supply +5 %) on J4 pin 4: current pushed into the 3.3 V rail (through D5 and R26) | 5.265 mA | <= 15 mA | +64.9 % | PASS | TASK / ASSUME (the Pico itself draws 15 mA or more) | if the Pico drew less than this, the rail would be lifted |
| 2.23 | 12 V (supply +5 %) on J4 pin 4: heat in R27 | 40.56 mW | <= 250 mW | +83.8 % | PASS | DEC s2 (0.25 W resistors) |  |
| 2.24 | 12 V on J4 pin 4: D5 current against its rating | 4.315 mA | <= 200 mA | +97.8 % | PASS | BAT85 abs max IF 200 mA |  |
| 2.25 | 24 V (+5 %) on J4 pin 4: GP14 above the 3.3 V rail | 500 mV | <= 500 mV | +0.0 % | INFO | DEC s3 (pin max = 3.3 V rail + 0.5 V); BAT85 VF max table | no margin left: the current is past the table's 10 mA row |
| 2.26 | 24 V (+5 %) on J4 pin 4: current pushed into the 3.3 V rail | 12.32 mA | <= 15 mA | +17.8 % | INFO | TASK / ASSUME (15 mA) |  |
| 2.27 | 24 V (+5 %) on J4 pin 4: heat in R27 | 222.2 mW | <= 250 mW | +11.1 % | INFO | DEC s2 (0.25 W resistors) |  |
| 2.28 | negative control: D5 left out, 5 V on J4 pin 4: GP14 above the 3.3 V rail | 1.999 V | <= 500 mV | -299.8 % | NEG-OK | DEC s3 (pin max = 3.3 V rail + 0.5 V); BAT85 VF max table | breaks this limit, as it must. this is the fault D5 is there for |

- Pessimistic Pico 2 model: internal pull-up at its strongest (32k), a constant 120 uA of erratum current (RP2350-E9) and 20 uA of D5 leakage, all into GP14.
- In reality the erratum current flows only between 0.8 and 2.0 V, so the 'realistic' lines leave it out and use D5's 2 uA datasheet maximum.
- Note: both are far shorter than the debounce time, so C4 filters interference without eating into it. Contact bounce is the code's job.
- Wrong voltage on the button wire with the Pico powered. D5 passes it to the 3.3 V rail; the pin sits one BAT85 drop above the rail.
- Note: on the B.3 plug the button wire (pin 4) sits next to ground (pin 3), not next to +5V (pin 1): a slipped wire now reads as a pressed button.
- Note: with the Pico UNPOWERED the same fault feeds the dead 3.3 V rail through D5 and R26 (at most the currents above). How far the rail rises is in no datasheet: not computed.
- **=>** released reads HIGH and pressed reads LOW with at least 29 % margin, even on a Pico 2 with the erratum, 100 ohm in the cable and worst-case parts (0.56 V pessimistic, 0.27 V realistic, limit 0.8 V).
- **=>** 5 V or 12 V on the button wire: GP14 stays 0.32 V / 0.40 V above the rail (limit 0.5 V), 5.265 mA at most goes into the 3.3 V rail, R27 stays cool.
- **=>** 24 V there is at the edge: 0.50 V above the rail and 222.2 mW in R27. Not a designed-for case.

### 3. Level shifter U4 74AHCT125 (R14-R17 4.7k pull-downs on the inputs, R10-R12 330 ohm on the ring outputs)

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 3.01 | input HIGH from the Pico, datasheet-minimum output voltage | 2.62 V | >= 2 V | +31.0 % | PASS | AHCT125 5.2 VIH; RP2040 T646 VOH |  |
| 3.02 | input HIGH from the Pico, solved with the 4.7k pull-down as load (3V3 -3 %, R -tol) | 3.088 V | >= 2 V | +54.4 % | PASS | AHCT125 5.2 VIH |  |
| 3.03 | current one Pico pin sources when HIGH into its pull-down (3V3 +3 %, R -tol, pin resistance ignored) | 730.5 uA | <= 1 mA | +27.0 % | PASS | TASK (under 1 mA) | all four together 2.922 mA |
| 3.04 | negative control: 3.3k pull-downs instead of 4.7k: current one Pico pin sources when HIGH | 1.04 mA | <= 1 mA | -4.0 % | NEG-OK | TASK (under 1 mA) | breaks this limit, as it must. a deliberately wrong value: much lower than 4.7k costs pin current |
| 3.05 | output HIGH at the ring's data input, rail 4.8 V | 4.7 V | >= 3.36 V | +39.9 % | PASS | WS2812B VIH 0.7 x VDD; AHCT125 5.4 VOH |  |
| 3.06 | output HIGH at the ring's data input, rail 5 V | 4.9 V | >= 3.5 V | +40.0 % | PASS | WS2812B VIH 0.7 x VDD; AHCT125 5.4 VOH |  |
| 3.07 | output HIGH at the ring's data input, rail 5.2 V | 5.1 V | >= 3.64 V | +40.1 % | PASS | WS2812B VIH 0.7 x VDD; AHCT125 5.4 VOH |  |
| 3.08 | output LOW at the ring's data input | 100.3 mV | <= 1.44 V | +93.0 % | PASS | WS2812B VIL 0.3 x VDD; AHCT125 5.4 VOL |  |
| 3.09 | negative control: 3.3 V Pico pin wired straight to a ring (no level shifter) | 3.3 V | >= 3.5 V | -5.7 % | NEG-OK | WS2812B VIH 0.7 x VDD | breaks this limit, as it must. this is why U4 is there |
| 3.10 | input level during Pico reset (4.7k and the weakest internal pull-down together, 2 uA total leakage) | 9.111 mV | <= 800 mV | +98.9 % | PASS | AHCT125 5.2 VIL |  |
| 3.11 | input level with the Pico socket empty (4.7k and 1 uA leakage) | 4.747 mV | <= 800 mV | +99.4 % | PASS | AHCT125 5.2 VIL |  |
| 3.12 | Pico 2 pessimistic model: 120 uA of erratum current (+1 uA) through 4.7k +tol: level at the level shifter's input | 574.4 mV | <= 800 mV | +28.2 % | PASS | AHCT125 5.2 VIL 0.8 V; DEC s3 / PM s8 (120 uA) | this is what keeps the UV switch and the ring data OFF |
| 3.13 | pull-down value (+tol) against the erratum's 8.2k rule | 4.747 kohm | <= 8.2 kohm | +42.1 % | PASS | DEC s3 / PM s8 (8.2k or less) |  |
| 3.14 | erratum current at which the input would reach 0.8 V | 167.5 uA | >= 120 uA | +39.6 % | INFO | derived | the datasheet's 120 uA is a typical figure, not a maximum: this is the room above it |
| 3.15 | negative control: R14-R17 = 10k (revision B.2), same 120 uA: level at the level shifter's input | 1.222 V | <= 800 mV | -52.8 % | NEG-OK | AHCT125 5.2 VIL 0.8 V | breaks this limit, as it must. why B.3 went to 4.7k |
| 3.16 | realistic: current the 4.7k pull-down sinks at 1.3 V, where a typical chip's erratum current peaks at about 115 uA | 273.9 uA | >= 115 uA | +138.1 % | INFO | PM s8 (curve reading) | more than the pin can source, so the level cannot stay there |
| 3.17 | realistic settled level (no erratum current below 0.8 V; 2 uA leakage) | 9.494 mV | <= 800 mV | +98.8 % | INFO | AHCT125 5.2 VIL |  |
| 3.18 | input level if firmware wrongly turned on the original Pico's internal pull-up (50k, worst corner) | 303.4 mV | <= 800 mV | +62.1 % | PASS | AHCT125 5.2 VIL |  |
| 3.19 | input level if firmware wrongly turned on a Pico 2's internal pull-up (32k, worst corner) | 447.4 mV | <= 800 mV | +44.1 % | PASS | AHCT125 5.2 VIL; DEC s3 (32k) |  |
| 3.20 | two things wrong at once: Pico 2 pull-up on by mistake AND a constant 120 uA of erratum current | 943.4 mV | <= 800 mV | -17.9 % | INFO-EXCEEDS | AHCT125 5.2 VIL | needs a firmware error on an A2 chip; the realistic erratum current is zero at this level |
| 3.21 | for comparison: the internal pull-down alone (113k, 2 uA), if R14-R17 were left out | 226 mV | <= 800 mV | +71.8 % | INFO | AHCT125 5.2 VIL | the internal pull-down exists only while the Pico is powered and, on an A2 Pico 2, cannot beat the erratum current |
| 3.22 | current in one 330 ohm resistor with that ring's data line shorted to ground | 15.92 mA | <= 25 mA | +36.3 % | PASS | AHCT125 5.1 (continuous output current) | upper bound: output resistance taken as zero |
| 3.23 | power in that 330 ohm resistor | 82.77 mW | <= 250 mW | +66.9 % | PASS | DEC s2 (0.25 W resistors) |  |
| 3.24 | shorted ring data line: that current against the 8 mA the output is specified for | 15.92 mA | <= 8 mA | -99.0 % | INFO-EXCEEDS | AHCT125 5.2 IOH | over the specified drive, under the absolute maximum: the output sags but is not damaged |

- Pico 2 erratum RP2350-E9 (A2 chips): a pin left as an input can source about 120 uA while it is between 0.8 and 2.0 V. Pessimistic model: 120 uA all the time.
- **=>** 3.3 V in is read as HIGH with 31 % margin on datasheet minimums; the output clears the ring's threshold by 40 % or more. Straight 3.3 V drive would not.
- **=>** with 4.7k the inputs stay LOW even against a constant 120 uA from a Pico 2: 0.57 V against 0.8 V (28 % margin). With 10k it would be 1.22 V.
- **=>** a Pico pin driving HIGH sources 730.5 uA into its pull-down, under the 1 mA asked for; a shorted data line draws 15.92 mA, inside the 25 mA rating.

### 4. Main input guard Q1 IRF4905 with D1 (12 V zener) and R23 10k, at +12, +24, -12, -24 V

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 4.01 | +12 V in: gate-source voltage, largest magnitude | 12.6 V | <= 20 V | +37.0 % | PASS | IRF4905 abs max VGS +/-20 V | supply +5 % |
| 4.02 | +12 V in: gate drive, strict datasheet bound, against the highest threshold (is the FET ON?) | 9.1 V | >= 4 V | +127.5 % | PASS | IRF4905 VGS(th) max 4 V; BZX55 does not conduct below 9.1 V | ON |
| 4.03 | +12 V in: expected gate drive against the 10 V at which on-resistance is specified | 11 V | >= 10 V | +10.0 % | INFO | IRF4905 RDS(on) test condition; zener knee ASSUME |  |
| 4.04 | +12 V in: D1 current | 121.2 uA |  |  | INFO | derived (zener at 11.4 V, supply +5 %, R23 -tol) |  |
| 4.05 | +12 V in: D1 power | 1.382 mW | <= 500 mW | +99.7 % | PASS | BZX55 Ptot 0.5 W |  |
| 4.06 | +12 V in: R23 power | 1.237 mW | <= 250 mW | +99.5 % | PASS | DEC s2 (0.25 W resistors) |  |
| 4.07 | +24 V in: gate-source voltage, largest magnitude | 12.7 V | <= 20 V | +36.5 % | PASS | IRF4905 abs max VGS +/-20 V | clamped by D1 |
| 4.08 | +24 V in: gate drive, strict datasheet bound, against the highest threshold (is the FET ON?) | 9.1 V | >= 4 V | +127.5 % | PASS | IRF4905 VGS(th) max 4 V; BZX55 does not conduct below 9.1 V | ON |
| 4.09 | +24 V in: expected gate drive against the 10 V at which on-resistance is specified | 11 V | >= 10 V | +10.0 % | INFO | IRF4905 RDS(on) test condition; zener knee ASSUME |  |
| 4.10 | +24 V in: D1 current | 1.394 mA |  |  | INFO | derived (zener at 11.4 V, supply +5 %, R23 -tol) |  |
| 4.11 | +24 V in: D1 power | 16.04 mW | <= 500 mW | +96.8 % | PASS | BZX55 Ptot 0.5 W |  |
| 4.12 | +24 V in: R23 power | 26.18 mW | <= 250 mW | +89.5 % | PASS | DEC s2 (0.25 W resistors) |  |
| 4.13 | +12 V or +24 V in: voltage drop across Q1 at 3 A (warmed up, 25 C room) | 63.65 mV |  |  | INFO | IRF4905 RDS(on) 0.02 ohm, Fig. 4 |  |
| 4.14 | +12 V or +24 V in: dissipation in Q1 at 3 A | 191 mW |  |  | INFO | IRF4905 RDS(on) 0.02 ohm, Fig. 4 |  |
| 4.15 | +12 V or +24 V in: Q1 junction temperature at 3 A, free air, 25 C | 36.84 C | <= 175 C | +78.9 % | PASS | IRF4905 TJ max, RthJA 62 C/W |  |
| 4.16 | +12 V or +24 V in: Q1 junction temperature at 3 A, inside the case at 40 C | 52.75 C | <= 175 C | +69.9 % | PASS | IRF4905 TJ max; 40 C ASSUME |  |
| 4.17 | -12 V in (reversed): gate drive toward ON against the lowest threshold (is the FET OFF?) | 0 V | <= 2 V | +100.0 % | PASS | IRF4905 VGS(th) min 2 V | OFF |
| 4.18 | -12 V in (reversed): gate-source voltage, largest magnitude (the zener's forward drop) | 1.5 V | <= 20 V | +92.5 % | PASS | IRF4905 abs max VGS +/-20 V |  |
| 4.19 | -12 V in (reversed): drain-source voltage the FET blocks (supply +5 %) | 12.6 V | <= 55 V | +77.1 % | PASS | IRF4905 V(BR)DSS 55 V |  |
| 4.20 | -24 V in (reversed): gate drive toward ON against the lowest threshold (is the FET OFF?) | 0 V | <= 2 V | +100.0 % | PASS | IRF4905 VGS(th) min 2 V | OFF |
| 4.21 | -24 V in (reversed): gate-source voltage, largest magnitude (the zener's forward drop) | 1.5 V | <= 20 V | +92.5 % | PASS | IRF4905 abs max VGS +/-20 V |  |
| 4.22 | -24 V in (reversed): drain-source voltage the FET blocks (supply +5 %) | 25.2 V | <= 55 V | +54.2 % | PASS | IRF4905 V(BR)DSS 55 V |  |
| 4.23 | reversed input: leakage through the blocking FET | 25 uA |  |  | INFO | IRF4905 IDSS at 55 V, 25 C (250 uA at 150 C) |  |
| 4.24 | +24 V in: C1 (470 uF) voltage rating, supply +5 % | 25.2 V | <= 35 V | +28.0 % | PASS | DEC 2.1 (35 V capacitor) |  |
| 4.25 | +24 V in: regulator U3 input, supply +5 % | 25.2 V | <= 36 V | +30.0 % | PASS | OKI p7 (36 V max) |  |
| 4.26 | +24 V in: fuse F1 voltage rating, supply +5 % | 25.2 V | <= 30 V | +16.0 % THIN | PASS | MFR MF-R300 Vmax 30 V |  |
| 4.27 | +24 V in: DC jack J1 voltage rating, supply +5 % | 25.2 V | <= 30 V | +16.0 % THIN | PASS | PM 6a (Wurth jack 30 V DC) |  |
| 4.28 | +24 V in: amplifier chip absolute maximum, supply +5 % | 25.2 V | <= 30 V | +16.0 % THIN | PASS | TPA3116 abs max 30 V (recommended max 26 V) |  |
| 4.29 | +24 V in, nominal 24.0 V: amplifier board's stated working range | 24 V | <= 24 V | +0.0 % THIN | PASS | DEC s3 / PM s5 (5 to 24 V) | ZERO margin. Gated at the nominal voltage because the figure is a working range; see the next line |
| 4.30 | +24 V in, supply +5 %: against the amplifier board's 24 V | 25.2 V | <= 24 V | -5.0 % | INFO-EXCEEDS | DEC s3 / PM s5 | over the board's stated range; the chip allows 26 V recommended, 30 V absolute; the board's own capacitor ratings are unknown |
| 4.31 | without D1, +12 V in: gate-source voltage | 12.6 V | <= 20 V | +37.0 % | INFO | IRF4905 abs max VGS +/-20 V | 12 V alone would have been fine |
| 4.32 | negative control: D1 removed, +24 V in: gate-source voltage | 25.2 V | <= 20 V | -26.0 % | NEG-OK | IRF4905 abs max VGS +/-20 V | breaks this limit, as it must |

- Note: reversed input: the rail and the gate both stay at 0 V, so D1 and R23 carry no current and dissipate nothing.
- **=>** +12 V and +24 V: Q1 is ON, gate held to 12.7 V or less by D1, 191 mW at 3 A, junction 37 C in free air and 53 C inside the case.
- **=>** -12 V and -24 V: Q1 is OFF and blocks 25.2 V at most against its 55 V rating; nothing downstream sees the reversed supply.
- **=>** without D1 the gate would see 25.2 V at 24 V in, over the 20 V rating: D1 is doing real work.
- **=>** 24 V is exactly the amplifier board's stated limit: no margin there. 'Survives 24 V' rests on the chip's 26 V / 30 V ratings and on capacitors nobody has checked.

### 5. UV branch guard Q3 (B.5: on the 12 V input) IRF4905 with D2 (12 V zener) and R24 10k, at +12, +24, -12, -24 V

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 5.01 | +12 V in: gate-source voltage, largest magnitude | 12.6 V | <= 20 V | +37.0 % | PASS | IRF4905 abs max VGS +/-20 V | supply +5 % |
| 5.02 | +12 V in: gate drive, strict datasheet bound, against the highest threshold (is the FET ON?) | 9.1 V | >= 4 V | +127.5 % | PASS | IRF4905 VGS(th) max 4 V; BZX55 does not conduct below 9.1 V | ON |
| 5.03 | +12 V in: expected gate drive against the 10 V at which on-resistance is specified | 11 V | >= 10 V | +10.0 % | INFO | IRF4905 RDS(on) test condition; zener knee ASSUME |  |
| 5.04 | +12 V in: D2 current | 121.2 uA |  |  | INFO | derived (zener at 11.4 V, supply +5 %, R24 -tol) |  |
| 5.05 | +12 V in: D2 power | 1.382 mW | <= 500 mW | +99.7 % | PASS | BZX55 Ptot 0.5 W |  |
| 5.06 | +12 V in: R24 power | 1.237 mW | <= 250 mW | +99.5 % | PASS | DEC s2 (0.25 W resistors) |  |
| 5.07 | +24 V in: gate-source voltage, largest magnitude | 12.7 V | <= 20 V | +36.5 % | PASS | IRF4905 abs max VGS +/-20 V | clamped by D2 |
| 5.08 | +24 V in: gate drive, strict datasheet bound, against the highest threshold (is the FET ON?) | 9.1 V | >= 4 V | +127.5 % | PASS | IRF4905 VGS(th) max 4 V; BZX55 does not conduct below 9.1 V | ON |
| 5.09 | +24 V in: expected gate drive against the 10 V at which on-resistance is specified | 11 V | >= 10 V | +10.0 % | INFO | IRF4905 RDS(on) test condition; zener knee ASSUME |  |
| 5.10 | +24 V in: D2 current | 1.394 mA |  |  | INFO | derived (zener at 11.4 V, supply +5 %, R24 -tol) |  |
| 5.11 | +24 V in: D2 power | 16.04 mW | <= 500 mW | +96.8 % | PASS | BZX55 Ptot 0.5 W |  |
| 5.12 | +24 V in: R24 power | 26.18 mW | <= 250 mW | +89.5 % | PASS | DEC s2 (0.25 W resistors) |  |
| 5.13 | +12 V or +24 V in: voltage drop across Q3 at 5 A (warmed up, 25 C room) | 119 mV |  |  | INFO | IRF4905 RDS(on) 0.02 ohm, Fig. 4 |  |
| 5.14 | +12 V or +24 V in: dissipation in Q3 at 5 A | 595.2 mW |  |  | INFO | IRF4905 RDS(on) 0.02 ohm, Fig. 4 |  |
| 5.15 | +12 V or +24 V in: Q3 junction temperature at 5 A, free air, 25 C | 61.9 C | <= 175 C | +64.6 % | PASS | IRF4905 TJ max, RthJA 62 C/W |  |
| 5.16 | +12 V or +24 V in: Q3 junction temperature at 5 A, inside the case at 40 C | 79.99 C | <= 175 C | +54.3 % | PASS | IRF4905 TJ max; 40 C ASSUME |  |
| 5.17 | -12 V in (reversed): gate drive toward ON against the lowest threshold (is the FET OFF?) | 0 V | <= 2 V | +100.0 % | PASS | IRF4905 VGS(th) min 2 V | OFF |
| 5.18 | -12 V in (reversed): gate-source voltage, largest magnitude (the zener's forward drop) | 1.5 V | <= 20 V | +92.5 % | PASS | IRF4905 abs max VGS +/-20 V |  |
| 5.19 | -12 V in (reversed): drain-source voltage the FET blocks (supply +5 %) | 12.6 V | <= 55 V | +77.1 % | PASS | IRF4905 V(BR)DSS 55 V |  |
| 5.20 | -24 V in (reversed): gate drive toward ON against the lowest threshold (is the FET OFF?) | 0 V | <= 2 V | +100.0 % | PASS | IRF4905 VGS(th) min 2 V | OFF |
| 5.21 | -24 V in (reversed): gate-source voltage, largest magnitude (the zener's forward drop) | 1.5 V | <= 20 V | +92.5 % | PASS | IRF4905 abs max VGS +/-20 V |  |
| 5.22 | -24 V in (reversed): drain-source voltage the FET blocks (supply +5 %) | 25.2 V | <= 55 V | +54.2 % | PASS | IRF4905 V(BR)DSS 55 V |  |
| 5.23 | reversed input: leakage through the blocking FET | 25 uA |  |  | INFO | IRF4905 IDSS at 55 V, 25 C (250 uA at 150 C) |  |
| 5.24 | +24 V supply: Q2 drain-source voltage when off, supply +5 % | 25.2 V | <= 55 V | +54.2 % | PASS | IRLZ44N V(BR)DSS 55 V |  |
| 5.25 | +24 V supply: D4 reverse voltage when Q2 is on, supply +5 % | 25.2 V | <= 60 V | +58.0 % | PASS | DEC s3 (SB560 60 V) |  |
| 5.26 | UV current through the J7 DC jack UV OUT (B.5; B.4 had a 17.5 A screw terminal here) | 5 A | <= 5 A | +0.0 % THIN | PASS | PM 6a-2 (Wurth 694108301002 jack 5 A, J1's jack with a 2.5 mm pin); DEC s3 (5 A) | ZERO margin: a light over 5 A needs a different socket |
| 5.27 | without D2, +12 V in: gate-source voltage | 12.6 V | <= 20 V | +37.0 % | INFO | IRF4905 abs max VGS +/-20 V | 12 V alone would have been fine |
| 5.28 | negative control: D2 removed, +24 V in: gate-source voltage | 25.2 V | <= 20 V | -26.0 % | NEG-OK | IRF4905 abs max VGS +/-20 V | breaks this limit, as it must |

- Note: reversed input: the rail and the gate both stay at 0 V, so D2 and R24 carry no current and dissipate nothing.
- Note: B.5: the UV branch is fed from the 12 V input (J1, J1B) through fuse F2 before Q3, ahead of F1 and Q1. The +12/+24/-12/-24 V cases above are that input: sections 17 and 18.
- **=>** same behaviour as Q1. At 5 A Q3 dissipates 595.2 mW and reaches 62 C in free air, 80 C at 40 C inside the case.
- **=>** without D2 the gate would see 25.2 V on a 24 V supply, over the 20 V rating.

### 6. UV switch Q2 IRLZ44N (gate from U4 through R13 100 ohm, R18 10k to ground), 5 A, 1 kHz PWM (the code's rate until 2026-12-17; 25 kHz: section 19)

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 6.01 | gate voltage when ON, +5V rail at its 4.8 V minimum | 4.712 V | >= 4 V | +17.8 % THIN | PASS | IRLZ44N: lowest VGS with a guaranteed RDS(on) | U4 output resistance 87.5 ohm, from its VOH row |
| 6.02 | gate voltage when ON, +5V rail at 5.0 V | 4.908 V |  |  | INFO | derived |  |
| 6.03 | gate voltage when ON, +5V rail at its 5.2 V maximum | 5.149 V | <= 16 V | +67.8 % | PASS | IRLZ44N abs max VGS +/-16 V |  |
| 6.04 | on-resistance used for pass/fail (the 4 V row, because the gate can be just under 5 V) | 35 mohm |  |  | INFO | IRLZ44N static table |  |
| 6.05 | on-resistance by straight-line interpolation at the minimum gate voltage | 27.88 mohm |  |  | INFO | ASSUME (interpolation) |  |
| 6.06 | dissipation at 5 A, 100 % duty, free air 25 C (resistance risen with temperature) | 1.405 W |  |  | INFO | IRLZ44N RDS(on), Fig. 4 |  |
| 6.07 | temperature rise at 5 A, 100 % duty, free air | 87.14 C |  |  | INFO | IRLZ44N RthJA 62 C/W |  |
| 6.08 | junction temperature at 5 A, 100 % duty, free air 25 C | 112.1 C | <= 175 C | +35.9 % | PASS | IRLZ44N TJ max 175 C |  |
| 6.09 | junction temperature at 5 A, 100 % duty, inside the case at 40 C | 140.8 C | <= 175 C | +19.5 % THIN | PASS | IRLZ44N TJ max; 40 C ASSUME | 1.626 W |
| 6.10 | junction temperature at 5 A, 100 % duty, ambient 50 C | 162.7 C | <= 175 C | +7.1 % | INFO | IRLZ44N TJ max |  |
| 6.11 | thermal feedback factor at 5 A (must stay under 1 or the part runs away) | 0.5425 x | <= 1 x | +45.7 % | INFO | derived from the Fig. 4 slope |  |
| 6.12 | gate drive current during turn-on (plateau 2.6 V, ASSUME) | 11.73 mA |  |  | INFO | derived: (4.8 V - 2.6 V) / (R13 + 87.5 ohm) |  |
| 6.13 | gate drive current during turn-off | 16.77 mA |  |  | INFO | derived: 2.6 V / (R13 + 55 ohm) |  |
| 6.14 | switching time, turn-on | 2.497 us |  |  | INFO | IRLZ44N Qgd 25 nC + half of Qgs 8.6 nC | turn-off 1.747 us |
| 6.15 | switching loss at 1 kHz, 5 A, 12 V supply (upper bound: half V x I x t per edge) | 127.3 mW |  |  | INFO | derived |  |
| 6.16 | switching loss at 1 kHz, 5 A, 24 V supply (upper bound: half V x I x t per edge) | 254.6 mW |  |  | INFO | derived |  |
| 6.17 | gate-drive power at 1 kHz | 240 uW |  |  | INFO | IRLZ44N Qg 48 nC |  |
| 6.18 | junction temperature, 12 V UV, 5 A, PWM just under 100 % (full conduction plus switching loss), free air 25 C | 127.2 C | <= 175 C | +27.3 % | PASS | IRLZ44N TJ max |  |
| 6.19 | junction temperature, 12 V UV, 5 A, PWM just under 100 %, inside the case at 40 C | 158 C | <= 175 C | +9.7 % THIN | PASS | IRLZ44N TJ max; 40 C ASSUME |  |
| 6.20 | junction temperature, 12 V UV, 5 A, PWM just under 100 %, ambient 50 C | 179.9 C | <= 175 C | -2.8 % | INFO-EXCEEDS | IRLZ44N TJ max |  |
| 6.21 | 24 V supply (survival case), 5 A, PWM, ambient 50 C | 197.2 C | <= 175 C | -12.7 % | INFO-EXCEEDS | IRLZ44N TJ max |  |
| 6.22 | for comparison: 4 A, 12 V, PWM, ambient 50 C | 112.1 C | <= 175 C | +36.0 % | INFO | IRLZ44N TJ max |  |
| 6.23 | for comparison: 3 A, 12 V, PWM, ambient 50 C | 81.5 C | <= 175 C | +53.4 % | INFO | IRLZ44N TJ max |  |
| 6.24 | for comparison: 2 A, 12 V, PWM, ambient 50 C | 63.99 C | <= 175 C | +63.4 % | INFO | IRLZ44N TJ max |  |
| 6.25 | what-if: a small 20 C/W clip-on heatsink, 5 A, 12 V, PWM, ambient 50 C | 78.67 C | <= 175 C | +55.0 % | INFO | IRLZ44N RthJC 1.4, RthCS 0.5; heatsink ASSUME |  |
| 6.26 | gate level while the Pico is in reset (U4 input LOW, output LOW) | 100 mV | <= 1 V | +90.0 % | PASS | IRLZ44N VGS(th) min 1 V; AHCT125 VOL |  |
| 6.27 | gate level with U4 unpowered or out of its socket (R18 and gate leakage only) | 1 mV | <= 1 V | +99.9 % | PASS | IRLZ44N VGS(th) min, IGSS |  |
| 6.28 | negative control: old breadboard gate (3.3 V through 10k with 10k to ground) | 1.65 V | >= 4 V | -58.8 % | NEG-OK | IRLZ44N: lowest VGS with a guaranteed RDS(on) | breaks this limit, as it must |
| 6.29 | old breadboard gate against the highest threshold (at its threshold a FET passes only 250 uA) | 1.65 V | >= 2 V | -17.5 % | INFO-EXCEEDS | IRLZ44N VGS(th) max 2 V |  |

- Note: since 2026-12-17 the code runs the UV PWM at 25 kHz, not 1 kHz. The 1 kHz lines above are kept for the record; the switching times (6.14) do not depend on the frequency. Everything that grows with the frequency is worked out again in section 19.
- **=>** the gate gets 4.71 to 5.15 V. That can be under the datasheet's 5 V row, so the 0.035 ohm (4 V) figure is used: 1.405 W at 5 A.
- **=>** Q2 passes at 5 A but runs HOT with no heatsink: 112 C in 25 C free air, 141 C at 40 C inside the case (158 C with PWM switching loss on top).
- **=>** at 50 C ambient it reaches 180 C with PWM, over its 175 C limit. A 3 A light would give 82 C; a small clip-on heatsink at 5 A gives 79 C.
- **=>** the real UV light current is still unknown (decisions.md section 6). Above about 3 A, fit a heatsink on Q2.
- **=>** old breadboard drive: 1.65 V at the gate, below the 2 V worst-case threshold: the FET may not turn on at all.

### 7. Clamp diode D4 SB560 across the UV light

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 7.01 | reverse voltage when Q2 is on, 24 V supply +5 % | 25.2 V | <= 60 V | +58.0 % | PASS | SB560 VRRM 60 V |  |
| 7.02 | peak current when Q2 turns off (the light's 5 A) against the diode's average rating | 5 A | <= 5 A | +0.0 % THIN | PASS | SB560 IF(AV) 5.0 A; DEC s3 (5 A light) | ZERO margin as a peak; the diode only conducts between PWM pulses, see the next lines |
| 7.03 | the same 5 A peak against the diode's surge rating | 5 A | <= 220 A | +97.7 % | PASS | SB560 IFSM 220 A |  |
| 7.04 | average diode current if the light were fully inductive at 50 % duty | 2.5 A | <= 5 A | +50.0 % | INFO | derived: (1 - duty) x 5 A |  |
| 7.05 | diode dissipation in that case | 1.625 W |  |  | INFO | SB560 VF max 0.65 V at 5 A |  |
| 7.06 | diode junction temperature in that case, 40 C inside the case | 80.62 C | <= 150 C | +46.2 % | INFO | SB560 TJ max 150 C, RthJA 25 C/W typical; 40 C ASSUME |  |
| 7.07 | average diode current for an LED light with 5 uH of wiring (energy per pulse / 0.65 V x 1 kHz) | 96.15 mA | <= 5 A | +98.1 % | INFO | ASSUME (5 uH of cable) |  |
| 7.08 | heat from reverse leakage while Q2 is on, upper bound (25 mA at 60 V and 100 C, taken at 25.2 V) | 630 mW |  |  | INFO | SB560 IR max at 100 C | at 25 C the figure is 0.5 mA: 13 mW |
| 7.09 | negative control: a 1N5819 (1 A) fitted in D4's place: 5 A peak against its average rating | 5 A | <= 1 A | -400.0 % | NEG-OK | 1N5819 IF(AV) 1 A | breaks this limit, as it must. a deliberately wrong part |

- Note: at 100 % duty the diode carries no forward current at all.
- **=>** 60 V rating against 25.2 V. The 5 A peak equals the diode's 5 A average rating, but a UV LED light is nearly resistive, so the real average is about 96.15 mA.

### 8. 5 V budget against the 1.5 A regulator (Murata OKI-78SR-5/1.5)

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 8.01 | lights, brightness cap in place | 220 mA |  |  | INFO | DEC s3 |  |
| 8.02 | Pico (through D3) | 100 mA |  |  | INFO | ASSUME |  |
| 8.03 | sound board | 100 mA |  |  | INFO | ASSUME (VS1000 3.11 sums to 80 mA max) |  |
| 8.04 | level shifter U4 (4 inputs at 3.3 V, gate divider, data bursts) | 10.47 mA |  |  | INFO | AHCT125 5.4 delta-ICC 1.5 mA per input; derived |  |
| 8.05 | LED1 | 3.434 mA |  |  | INFO | derived (LED 1.8 V, rail 5.2 V, R25 -tol) |  |
| 8.06 | R29, the bleeder added in revision B.4 (5.2 V across 470 ohm -tol) | 11.18 mA |  |  | INFO | DEC 2.1 (R29 470 ohm) |  |
| 8.07 | R29 dissipation with the rail at its 5.2 V maximum | 58.11 mW | <= 250 mW | +76.8 % | PASS | DEC s2 (0.25 W resistors) |  |
| 8.08 | TOTAL with the brightness cap | 445.1 mA | <= 1.5 A | +70.3 % | PASS | OKI p7 (1.5 A) |  |
| 8.09 | TOTAL with the cap removed (information, as the brief asks) | 1.485 A | <= 1.5 A | +1.0 % | INFO | OKI p7 (1.5 A) |  |
| 8.10 | TOTAL with the cap removed and a Pico W at radio peak | 1.685 A | <= 1.5 A | -12.3 % | INFO-EXCEEDS | OKI p7 (1.5 A); Pico W ASSUME |  |
| 8.11 | regulator's own heat at the capped load | 392.7 mW |  |  | INFO | ASSUME (85 % at light load) |  |
| 8.12 | negative control: a 1 A regulator (7805 class) in U3's place: TOTAL with the cap removed | 1.485 A | <= 1 A | -48.5 % | NEG-OK | ASSUME (a deliberately wrong part) | breaks this limit, as it must |

- Note: the regulator limits its output at 2.5 A or more and survives a continuous short (OKI p8). So with the cap removed it does NOT cut out:
- Note: it carries on at or just over its 1.5 A rating and runs hotter; the datasheet gives no shutdown temperature.
- **=>** capped: 445.1 mA of 1.5 A, 70 % spare. Cap removed: 1.485 A, inside the rating with almost nothing spare, and 1.685 A (over it) with a Pico W.
- **=>** keep the brightness cap in the code. If it ever goes, fit the 2.5 A Pololu alternative named in parts_mechanical.md.

### 9. 12 V budget against fuse F1 (Bourns MF-R300: holds 3.00 A at 23 C, 2.49 A at 40 C, 2.31 A at 50 C)

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 9.01 | regulator input current, lights capped (85 % efficient, ASSUME) | 218.2 mA |  |  | INFO | derived; OKI |  |
| 9.02 | waiting for a visitor: amplifier idle (chip figure) + regulator input | 253.2 mA |  |  | INFO | TPA3116 ICC 35 mA max; derived |  |
| 9.03 | PC105-8, 8 ohm: speech or music at normal volume (1/8 of the unclipped power, 1.06 W): amplifier input current (70 % efficient, ASSUME) | 126.2 mA |  |  | INFO | TPA3116 eq. 2; derived |  |
| 9.04 | PC105-8, 8 ohm: speech or music at normal volume (1/8 of the unclipped power, 1.06 W): board + amplifier, fuse at 23 C | 344.4 mA | <= 3 A | +88.5 % | PASS | MFR derating table, 23 C column |  |
| 9.05 | PC105-8, 8 ohm: speech or music at normal volume (1/8 of the unclipped power, 1.06 W): board + amplifier, fuse at 40 C | 344.4 mA | <= 2.49 A | +86.2 % | PASS | MFR derating table, 40 C column |  |
| 9.06 | PC105-8, 8 ohm: speech or music at normal volume (1/8 of the unclipped power, 1.06 W): board + amplifier, fuse at 50 C | 344.4 mA | <= 2.31 A | +85.1 % | PASS | MFR derating table, 50 C column |  |
| 9.07 | PC105-8, 8 ohm: sustained full power (10 % distortion, 10.6 W): amplifier input current (85 % efficient, ASSUME) | 1.04 A |  |  | INFO | TPA3116 eq. 2; derived |  |
| 9.08 | PC105-8, 8 ohm: sustained full power (10 % distortion, 10.6 W): board + amplifier, fuse at 23 C | 1.258 A | <= 3 A | +58.1 % | PASS | MFR derating table, 23 C column |  |
| 9.09 | PC105-8, 8 ohm: sustained full power (10 % distortion, 10.6 W): board + amplifier, fuse at 40 C | 1.258 A | <= 2.49 A | +49.5 % | PASS | MFR derating table, 40 C column |  |
| 9.10 | PC105-8, 8 ohm: sustained full power (10 % distortion, 10.6 W): board + amplifier, fuse at 50 C | 1.258 A | <= 2.31 A | +45.5 % | PASS | MFR derating table, 50 C column |  |
| 9.11 | 4 ohm speaker: speech or music at normal volume (1/8 of the unclipped power, 2.00 W): amplifier input current (70 % efficient, ASSUME) | 238.4 mA |  |  | INFO | TPA3116 eq. 2; derived |  |
| 9.12 | 4 ohm speaker: speech or music at normal volume (1/8 of the unclipped power, 2.00 W): board + amplifier, fuse at 23 C | 456.6 mA | <= 3 A | +84.8 % | PASS | MFR derating table, 23 C column |  |
| 9.13 | 4 ohm speaker: speech or music at normal volume (1/8 of the unclipped power, 2.00 W): board + amplifier, fuse at 40 C | 456.6 mA | <= 2.49 A | +81.7 % | PASS | MFR derating table, 40 C column |  |
| 9.14 | 4 ohm speaker: speech or music at normal volume (1/8 of the unclipped power, 2.00 W): board + amplifier, fuse at 50 C | 456.6 mA | <= 2.31 A | +80.2 % | PASS | MFR derating table, 50 C column |  |
| 9.15 | 4 ohm speaker: sustained full power (10 % distortion, 20.0 W): amplifier input current (85 % efficient, ASSUME) | 1.963 A |  |  | INFO | TPA3116 eq. 2; derived |  |
| 9.16 | 4 ohm speaker: sustained full power (10 % distortion, 20.0 W): board + amplifier, fuse at 23 C | 2.181 A | <= 3 A | +27.3 % | PASS | MFR derating table, 23 C column |  |
| 9.17 | 4 ohm speaker: sustained full power (10 % distortion, 20.0 W): board + amplifier, fuse at 40 C | 2.181 A | <= 2.49 A | +12.4 % THIN | PASS | MFR derating table, 40 C column |  |
| 9.18 | 4 ohm speaker: sustained full power (10 % distortion, 20.0 W): board + amplifier, fuse at 50 C | 2.181 A | <= 2.31 A | +5.6 % THIN | PASS | MFR derating table, 50 C column |  |
| 9.19 | original brief: speech 3 W average + capped lights, fuse at 50 C | 575.3 mA | <= 2.31 A | +75.1 % | PASS | MFR derating table, 50 C column |  |
| 9.20 | original brief: 15 W continuous + capped lights, fuse at 50 C | 1.689 A | <= 2.31 A | +26.9 % | PASS | MFR derating table, 50 C column |  |
| 9.21 | original brief: 19 W continuous + capped lights, fuse at 23 C | 2.081 A | <= 3 A | +30.6 % | PASS | MFR derating table, 23 C column |  |
| 9.22 | original brief: 19 W continuous + capped lights, fuse at 50 C | 2.081 A | <= 2.31 A | +9.9 % THIN | PASS | MFR derating table, 50 C column |  |
| 9.23 | largest sustained audio power the fuse holds at 50 C (capped lights) | 21.34 W |  |  | INFO | derived |  |
| 9.24 | regulator input current, cap removed | 695.3 mA |  |  | INFO | derived; OKI p7 gives 0.69 A typ at full load |  |
| 9.25 | 4 ohm speaker at sustained full power + cap removed, fuse at 23 C | 2.658 A | <= 3 A | +11.4 % | INFO | MFR derating table, 23 C column |  |
| 9.26 | 4 ohm speaker at sustained full power + cap removed, fuse at 50 C | 2.658 A | <= 2.31 A | -15.1 % | INFO-EXCEEDS | MFR derating table, 50 C column |  |
| 9.27 | 4 ohm speaker driven into hard clipping (square wave, 32 W) + capped lights, fuse at 23 C | 3.359 A | <= 3 A | -12.0 % | INFO-EXCEEDS | MFR derating table, 23 C column | abuse case: the fuse may open after a while, which is its job |
| 9.28 | voltage lost in the fuse at 4 ohm full power (0.08 ohm maximum) | 174.5 mV |  |  | INFO | MFR R1max |  |
| 9.29 | heat in the fuse at 4 ohm full power | 380.7 mW |  |  | INFO | MFR R1max |  |
| 9.30 | largest steady load (4 ohm full power + cap removed) through the DC jack J1 | 2.658 A | <= 5 A | +46.8 % | PASS | PM 6a (Wurth jack 5 A) |  |
| 9.31 | current the fuse may pass for a long time without opening, 23 C, against the jack's rating | 6 A | <= 5 A | -20.0 % | INFO-EXCEEDS | MFR Itrip; PM 6a (5 A) | fault case: between 3 A and 6 A the fuse may or may not open. B.5: J1 also carries the UV branch (F2), so only the adapter's own limit protects J1 (section 18) |
| 9.32 | negative control: the fuse's 85 C hold current (1.56 A) used by mistake for the 4 ohm full-power case | 2.181 A | <= 1.56 A | -39.8 % | NEG-OK | MFR derating table, 85 C column | breaks this limit, as it must. a deliberately wrong figure |

- Pass/fail cases: every case with the brightness cap in place. Cap-removed and hard-clipping cases are information.
- Amplifier power from the TPA3116 datasheet's equation 2 at 12 V with 0.12 ohm per output transistor; 10 % distortion = 1.25 x the unclipped power.
- B.5: the UV light is fed from the same 12 V input but through its own fuse F2, ahead of F1, so its current does NOT pass F1. These figures are F1's load; the input's total is in section 18.
- **=>** normal volume draws 344.4 mA (8 ohm) or 456.6 mA (4 ohm): under a fifth of what the fuse holds even at 50 C.
- **=>** sustained full power: 1.258 A with the 8 ohm PC105-8 (46 % under the 50 C hold current); 2.181 A with a 4 ohm speaker, only 6 % under it at 50 C and 12 % at 40 C.
- **=>** so the 8 ohm speaker cannot trip F1 with music; a 4 ohm speaker held at full power in a hot box is close to it, and with the brightness cap removed it is over.

### 10. Mono mix R5/R6 1k (plus the sound board's own 470 ohm per output) into the amplifier input

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 10.01 | level loss, same signal on both channels, into 60k (20 dB gain) | 0.1058 dB | <= 3 dB | +96.5 % | PASS | ASSUME (3 dB: easily made up with the volume knob); TPA3116 input-impedance table |  |
| 10.02 | level loss when the sound is on one channel only, into 60k (20 dB gain) | 6.126 dB |  |  | INFO | derived |  |
| 10.03 | level loss, same signal on both channels, into 9k (36 dB gain) | 0.6819 dB | <= 3 dB | +77.3 % | PASS | ASSUME (3 dB: easily made up with the volume knob); TPA3116 input-impedance table |  |
| 10.04 | level loss when the sound is on one channel only, into 9k (36 dB gain) | 6.702 dB |  |  | INFO | derived |  |
| 10.05 | level loss, same signal on both channels, into 30k: both amplifier inputs on the mix node, 60k each (JP1 and JP3 both default to MIX) | 0.2102 dB | <= 3 dB | +93.0 % | PASS | ASSUME (3 dB: easily made up with the volume knob); TPA3116 input-impedance table |  |
| 10.06 | level loss when the sound is on one channel only, into 30k: both amplifier inputs on the mix node, 60k each (JP1 and JP3 both default to MIX) | 6.231 dB |  |  | INFO | derived |  |
| 10.07 | level loss, same signal on both channels, into 4.5k: both amplifier inputs on the mix node, 9k each | 1.314 dB | <= 3 dB | +56.2 % | PASS | ASSUME (3 dB: easily made up with the volume knob); TPA3116 input-impedance table |  |
| 10.08 | level loss when the sound is on one channel only, into 4.5k: both amplifier inputs on the mix node, 9k each | 7.335 dB |  |  | INFO | derived |  |
| 10.09 | worst current one sound-board output must drive (left = minus right, full scale 0.6 V rms) | 408.2 uA |  |  | INFO | VS1000 3.3 full scale; derived |  |
| 10.10 | current one output drives with the same signal on both channels, into 4.5k | 57.31 uA |  |  | INFO | derived |  |
| 10.11 | lightest load one sound-board output ever sees (left = minus right) | 1.47 kohm | >= 30 ohm | +4800.0 % | PASS | VS1000 3.3 (30 ohm load); ADA ('headphones of about 30 ohms') |  |
| 10.12 | negative control: R5 and R6 fitted as 47k instead of 1k: level loss into 9k | 11.22 dB | <= 3 dB | -273.8 % | NEG-OK | ASSUME (3 dB) | breaks this limit, as it must. a deliberately wrong part value |
| 10.13 | bass roll-off corner from the sound board's 10 uF output capacitors into 4.5k | 1.52 Hz |  |  | INFO | PM s2 (10 uF); derived |  |

- **=>** a mono file on both channels loses 0.1 to 1.3 dB; a sound on one channel only arrives 6.1 to 7.3 dB down, which is what a passive mono mix does.
- **=>** the sound board drives 408.2 uA at most into 1.47 kohm or more: trivial for an output meant for 30 ohm headphones.

### 11. LED1 through R25 1k; D3 1N5819 from +5V to VSYS

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 11.01 | LED1 current, highest (LED 1.8 V, rail 5.2 V, R25 -tol) | 3.434 mA | <= 20 mA | +82.8 % | PASS | ASSUME (20 mA LED) |  |
| 11.02 | LED1 current, lowest (LED 3.4 V, rail 4.8 V, R25 +tol) | 1.386 mA | >= 1 mA | +38.6 % | PASS | ASSUME (1 mA still visible) |  |
| 11.03 | R25 power | 11.68 mW | <= 250 mW | +95.3 % | PASS | DEC s2 (0.25 W resistors) |  |
| 11.04 | VSYS from the 5 V rail, lowest (rail 4.8 V, D3 drops 0.34 V at 0.1 A) | 4.46 V | >= 1.8 V | +147.8 % | PASS | PM s1 (VSYS 1.8 to 5.5 V); 1N5819 table |  |
| 11.05 | VSYS from the 5 V rail, highest (rail 5.2 V, D3 drops 0.2 V) | 5 V | <= 5.5 V | +9.1 % THIN (part ratings) | PASS | PM s1 (VSYS 1.8 to 5.5 V); D3 drop ASSUME |  |
| 11.06 | D3 current (Pico W at radio peak) against its rating | 300 mA | <= 1 A | +70.0 % | PASS | 1N5819 ratings (1 A); Pico W ASSUME |  |
| 11.07 | D3 reverse voltage with USB only (VSYS up, +5V rail at 0 V) | 5.25 V | <= 40 V | +86.9 % | PASS | 1N5819 ratings (40 V); USB 5.25 V ASSUME |  |
| 11.08 | most current USB can push backwards through D3 into the 5 V rail, 25 C, datasheet maximum | 1 mA |  |  | INFO | 1N5819 table (at 40 V; less at 5 V) |  |
| 11.09 | typical current USB pushes backwards through D3 at 5 V and 25 C | 40 uA |  |  | INFO | 1N5819 Fig. 9 reading (ASSUME) |  |
| 11.10 | that maximum as a share of what the 5 V rail needs | 0.2247 % |  |  | INFO | derived |  |

- Proof by reasoning that USB cannot power the 5 V rail: VSYS touches the 5 V rail only through D3 (decisions.md 2.1 and 2.2: VBUS is
- not connected, VSYS goes to D3's cathode only). With USB only, D3's cathode (about 4.7 V) is above its anode (0 V), so D3 is reverse
- biased and passes only leakage: 1 mA at most at 25 C, against the 445.1 mA the rail needs. In the other direction the Pico's own
- diode between VBUS and VSYS (Pico datasheet, from memory) keeps the board's 5 V out of the USB cable. Section 12(a) shows what that leakage can still do.
- **=>** LED1 runs at 1.386 mA to 3.434 mA. VSYS sits at 4.46 to 5.00 V, inside the Pico's 1.8 to 5.5 V range. USB cannot power the 5 V rail.

### 12. Power-up states (a) to (f): gates, level-shifter inputs, sound-board lines, back-feeding, can the UV light turn on

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 12.01 | (a) Q1 gate-source voltage (gate 0 V through R23, source 0 V), toward ON | 0 V | <= 2 V | +100.0 % | PASS | IRF4905 VGS(th) min | OFF, with nothing to switch |
| 12.02 | (a) level-shifter inputs, driven to 3.3 V by the Pico while U4 has no supply | 3.399 V | <= 5.5 V | +38.2 % | PASS | AHCT125 5.2 (VI up to 5.5 V whatever VCC is); 5.1 lists no clamp to VCC | the inputs take 1 uA at most with VCC = 0 V (5.4), so U4 is not back-powered through them |
| 12.03 | (a) current into ONE unpowered sound-board pin if the Pico drives it HIGH (through 1k only) | 3.433 mA |  |  | INFO | derived, with the pin's clamp taken as 0 V |  |
| 12.04 | (a) the four lines together, Pico driving all HIGH, against the sound chip's limit | 13.73 mA | <= 200 mA | +93.1 % | PASS | VS1000 3.1 (total injected current 200 mA, latch-up limit) |  |
| 12.05 | (a) the four lines together, Pico driving all HIGH, against what the Pico may source in total | 13.73 mA | <= 50 mA | +72.5 % | PASS | RP2040 T646 (50 mA total) |  |
| 12.06 | (a) current into one sound-board pin if the Pico pin is an input (through R1 + 1k) | 312.1 uA |  |  | INFO | derived | four lines 1.248 mA |
| 12.07 | (a) Q2 gate with the UV command LOW or the Pico pin not driving | 1 mV | <= 1 V | +99.9 % | PASS | IRLZ44N VGS(th) min, IGSS | reasoning: with its input LOW the buffer's output is LOW or off at any supply voltage, and R18 holds the gate at 0 V |
| 12.08 | (a) dead +5V rail, nothing commanded, D3 leakage at its 1 mA datasheet maximum: against LED1's turn-on knee | 474.7 mV | <= 1.7 V | +72.1 % | INFO | 1N5819 table (1 mA at 25 C); LED1 knee 1.7 V ASSUME | LED1 stays dark on USB alone, so a lit LED1 now does mean the 5 V rail is up |
| 12.09 | (a) for the record, revision B.3 (no R29): the same rail at a typical 40 uA | 1.74 V |  |  | INFO | LED1 knee 1.7 V ASSUME | just over LED1's knee: this is where it could glow faintly on USB alone |
| 12.10 | (a) dead +5V rail with UV commanded, D3 leakage typical 40 uA at 25 C | 18.14 mV | <= 500 mV | +96.4 % | INFO | DEC s10 ('the rail stays under 0.5 V') |  |
| 12.11 | (a) Q2 gate if firmware commands UV ON while the +5V rail is fed only by D3 leakage (typical 40 uA at 25 C) | 17.96 mV | <= 1 V | +98.2 % | PASS | IRLZ44N VGS(th) min 1 V; 1N5819 Fig. 9 reading (ASSUME); DEC 2.1 (R29 470 ohm) | upper bound: U4's output taken as equal to its supply |
| 12.12 | (a) dead +5V rail with UV commanded, D3 leakage typical 0.6 mA at 75 C | 272 mV | <= 500 mV | +45.6 % | INFO | DEC s10 ('the rail stays under 0.5 V') |  |
| 12.13 | (a) Q2 gate if firmware commands UV ON while the +5V rail is fed only by D3 leakage (typical 0.6 mA at 75 C) | 269.3 mV | <= 1 V | +73.1 % | PASS | IRLZ44N VGS(th) min 1 V; 1N5819 Fig. 9 reading (ASSUME); DEC 2.1 (R29 470 ohm) | upper bound: U4's output taken as equal to its supply |
| 12.14 | (a) dead +5V rail with UV commanded, D3 leakage datasheet maximum 1 mA at 25 C | 453.4 mV | <= 500 mV | +9.3 % | INFO | DEC s10 ('the rail stays under 0.5 V') |  |
| 12.15 | (a) Q2 gate if firmware commands UV ON while the +5V rail is fed only by D3 leakage (datasheet maximum 1 mA at 25 C) | 448.9 mV | <= 1 V | +55.1 % | PASS | IRLZ44N VGS(th) min 1 V; 1N5819 table (1 mA max at 25 C and 40 V); DEC 2.1 (R29 470 ohm) | upper bound: U4's output taken as equal to its supply |
| 12.16 | (a) D3 leakage at which the Q2 gate would reach 1 V | 2.228 mA | >= 1 mA | +122.8 % | INFO | derived; 1N5819 table (1 mA maximum at 25 C) |  |
| 12.17 | (a) the 1N5819's hot figure (10 mA maximum at 100 C and its full 40 V) against that | 10 mA | <= 2.228 mA | -348.9 % | INFO-EXCEEDS | 1N5819 table (TL = 100 C, rated voltage) | not this situation: D3 sees 5 V here, not 40 V, and the board is idle and cool. But the bleeder does not cover a hot diode on the datasheet's worst figure |
| 12.18 | negative control: no R29 (revision B.3), D3 leakage 1 mA: Q2 gate | 2.432 V | <= 1 V | -143.2 % | NEG-OK | IRLZ44N VGS(th) min 1 V; 1N5819 table (1 mA max at 25 C and 40 V); DEC 2.1 (R29 470 ohm) | breaks this limit, as it must. the case that led to revision B.4 |
| 12.19 | negative control: R29 fitted as 10k, D3 leakage 1 mA: Q2 gate | 2.23 V | <= 1 V | -123.0 % | NEG-OK | IRLZ44N VGS(th) min 1 V; 1N5819 table (1 mA max at 25 C and 40 V); DEC 2.1 (R29 470 ohm) | breaks this limit, as it must. a deliberately wrong value |
| 12.20 | (b) Q1 gate drive against its highest threshold | 9.1 V | >= 4 V | +127.5 % | PASS | IRF4905 VGS(th) max; BZX55 does not conduct below 9.1 V | ON |
| 12.21 | (b) sound-board lines while the Pico boots (pull-down 50k) | 2.797 V | >= 2.31 V | +21.1 % | PASS | VS1000 3.12 (0.7 x IOVDD) | HIGH: no sound is triggered, reset is not asserted |
| 12.22 | (b) sound-board lines while a Pico 2 boots (pull-down as strong as 36k) | 2.641 V | >= 2.31 V | +14.3 % THIN | PASS | VS1000 3.12 (0.7 x IOVDD); DEC s3 / PM s8 | HIGH |
| 12.23 | (b) level-shifter inputs while the Pico boots | 9.111 mV | <= 800 mV | +98.9 % | PASS | AHCT125 5.2 VIL | LOW: ring data lines idle LOW |
| 12.24 | (b) Q2 gate while the Pico boots | 100 mV | <= 1 V | +90.0 % | PASS | IRLZ44N VGS(th) min; AHCT125 VOL | UV off |
| 12.25 | (c) highest VSYS (USB at 5.25 V through the Pico's own diode) | 5.05 V | <= 5.5 V | +8.2 % THIN (part ratings) | PASS | PM s1 (VSYS max 5.5 V); USB and diode ASSUME |  |
| 12.26 | (c) reverse voltage across D3 if USB wins (VSYS 5.05 V, rail 4.8 V) | 250 mV | <= 40 V | +99.4 % | PASS | 1N5819 ratings | D3 blocks: USB does not feed the rail |
| 12.27 | (d) Q3 gate-source voltage with a 12 V supply on the 12 V input | 12.6 V | <= 20 V | +37.0 % | PASS | IRF4905 abs max VGS | Q3 ON: UV_LIGHT_P is live |
| 12.28 | (d) Q3 gate-source voltage with a 24 V supply on the 12 V input | 12.7 V | <= 20 V | +36.5 % | PASS | IRF4905 abs max VGS | Q3 ON: UV_LIGHT_P is live |
| 12.29 | (d) Q2 gate (R18 to ground, gate leakage only) | 1 mV | <= 1 V | +99.9 % | PASS | IRLZ44N VGS(th) min, IGSS | Q2 OFF |
| 12.30 | (d) current through the UV light with Q2 off | 25 uA |  |  | INFO | IRLZ44N IDSS at 55 V, 25 C (250 uA at 150 C) | far too little to light it |
| 12.31 | (e) sound-board lines, visitor button released | 3.2 V | >= 2.31 V | +38.5 % | PASS | VS1000 3.12 (0.7 x IOVDD) | HIGH, held by the sound board's own pull-ups |
| 12.32 | (e) sound-board lines, visitor button held | 1.081 V | >= 2.31 V | -53.2 % | INFO-EXCEEDS | VS1000 3.12 (0.7 x IOVDD) | undefined level: see section 1 |
| 12.33 | (e) level-shifter inputs (R14-R17 and 1 uA leakage) | 4.747 mV | <= 800 mV | +99.4 % | PASS | AHCT125 5.2 VIL | LOW |
| 12.34 | (e) Q2 gate | 100 mV | <= 1 V | +90.0 % | PASS | IRLZ44N VGS(th) min; AHCT125 VOL | UV off |
| 12.35 | (e) voltage that appears on the unpowered +3V3 net, TP3 and J9 pin 1 | 3.2 V |  |  | INFO | derived | fed through 100k + 11k per line: harmless, but a meter on TP3 will not read 0 V |
| 12.36 | (f) sound-board lines, pull-down 50k | 2.797 V | >= 2.31 V | +21.1 % | PASS | VS1000 3.12 (0.7 x IOVDD) | HIGH; Pico pin 2.792 V |
| 12.37 | (f) sound-board lines, pull-down 80k | 2.966 V | >= 2.31 V | +28.4 % | PASS | VS1000 3.12 (0.7 x IOVDD) | HIGH; Pico pin 2.963 V |
| 12.38 | (f) sound-board lines, pull-down 36k (Pico 2) | 2.641 V | >= 2.31 V | +14.3 % THIN | PASS | VS1000 3.12 (0.7 x IOVDD) | HIGH; Pico pin 2.634 V |
| 12.39 | (f) level-shifter inputs | 9.111 mV | <= 800 mV | +98.9 % | PASS | AHCT125 5.2 VIL | LOW |
| 12.40 | (f) Q2 gate | 100 mV | <= 1 V | +90.0 % | PASS | IRLZ44N VGS(th) min; AHCT125 VOL | UV off |
| 12.41 | (f) visitor-button pin GP14 (R26 + R27 up against the 50k pull-down) | 2.653 V |  |  | INFO | derived | not read while in reset |

- Note: Q3's gate depends only on the 12 V input (B.5: the UV branch's only supply), never on the logic: input absent = 0 V and off; present = ON with the gate clamped (section 5).
- (a) USB only, 12 V absent. The Pico runs from USB and +3V3 is up; the +12V and +5V rails are dead; sound board, U4 and rings are unpowered.
- Note: (a) sound-board lines: the Pico side follows the firmware; the sound-board side is held near its dead supply by the chip's input protection. No datasheet gives that level.
- Note: (a) that current cannot reach the +5V rail: the sound board has a Schottky diode in series with its Vin (parts_mechanical.md section 2).
- (a) Back-feed through D3 with the bleeder R29 (470 ohm from +5V to ground, revision B.4). Upper-bound model: all of D3's leakage flows into the dead rail;
-     the loads counted are R29 (+tol) and, when UV is commanded, R13 + R18 with U4's output taken as equal to its supply.
- **=>** (a) nothing turns on by itself: Q1 off, Q2's gate at 0 V, level shifter not back-powered, sound-board pins fed 3.433 mA each at most
- **=>**     (312.1 uA if the firmware leaves the trigger pins as inputs when idle, which is the better habit).
- **=>** (a) with R29, code that asks for UV on USB power alone cannot half-drive Q2: the dead rail reaches 453.4 mV and the gate 448.9 mV at D3's 1 mA maximum (limit 1 V); 17.96 mV at a typical 40 uA.
- **=>**     Without R29 the gate bound was 2.43 V. The gate would reach 1 V at 2.228 mA of leakage. LED1 no longer glows on USB alone.
- (b) 12 V only (normal). Q1 on, +5V up, Pico fed through D3. Until the code starts, every GPIO is an input with a 50k-80k pull-down.
- Note: (b) Pico 2 with the A2 chip: its erratum current does not flow straight after reset (PM s8), and if a pin is later left as an input
- Note:     R14-R17 (4.7k) still hold it LOW: gated in section 3.
- Note: (b) no unpowered part is driven from a powered one: every part on the board is powered in this state.
- **=>** (b) clean start: no false sound trigger, ring data LOW, UV off until the code turns it on.
- (c) USB and 12 V together. VSYS takes whichever source is higher after its diode.
- Note: (c) no current flows from the board into the USB cable: VBUS is not connected on the carrier, and the Pico's own diode blocks VSYS to VBUS (from memory).
- **=>** (c) every gate and line is as in (b). The two supplies do not fight: each is behind its own diode.
- (d) B.5: 12 V just plugged in, before the regulator has started, no USB. The UV branch is live at once through F2 and Q3; U4, the Pico and the
-     sound board have no supply yet, so level-shifter inputs and sound-board lines are at 0 V. (B.4's case (d) was a separate UV supply on with 12 V
-     absent. B.5 has no separate UV supply, so that case cannot happen; this is the state that replaces it, with the same figures.)
- Note: (d) Q1 gate: ON as in (b), but nothing behind the regulator is powered yet.
- Note: (d) no unpowered part is driven from the UV branch: the UV nets reach no logic part; apart from F2 on the 12 V input they share only ground (decisions.md 2.6).
- **=>** (d) the UV light cannot turn on: only U4 can raise Q2's gate, and U4 has no supply until the regulator starts. The plug-in edge itself is in section 13.
- (e) Pico socket empty, 12 V present. +5V up; the +3V3 net has no source and floats.
- Note: (e) Q1 gate: as in (b), ON (12 V present); Q3 is ON as well (B.5: it hangs on the same 12 V input).
- **=>** (e) safe and quiet: ring data LOW, UV off, no sound, unless someone holds the visitor button (then the sound board may play).
- (f) Pico held in reset, 12 V present. +3V3 stays up; every GPIO is an input with a pull-down: 50k-80k (RP2040 Table 636), 36k-113k on a Pico 2.
- Note: (f) Q1 gate: as in (b), ON (12 V present); Q3 is ON as well (B.5: it hangs on the same 12 V input).
- Note: (f) no unpowered part is driven from a powered one: everything is powered.
- **=>** (f) a reset in the middle of a show turns the UV off, leaves the ring data LOW (the rings keep their last colours) and triggers no sound.

### 13. Further checks

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 13.01 | 5 V rail at its 5.2 V maximum against the rings' supply rating | 5.2 V | <= 5.3 V | +1.9 % THIN (part ratings) | PASS | WS2812B abs max (3.5 to 5.3 V); OKI p8 |  |
| 13.02 | 5 V rail at its 5.2 V maximum against U4's supply range | 5.2 V | <= 5.5 V | +5.5 % THIN (part ratings) | PASS | AHCT125 5.2 (4.5 to 5.5 V) |  |
| 13.03 | 5 V rail at its 5.2 V maximum against the sound board's supply range | 5.2 V | <= 5.5 V | +5.5 % THIN (part ratings) | PASS | ADA (3 to 5.5 V) |  |
| 13.04 | 5 V rail at its 4.8 V minimum against U4's supply range | 4.8 V | >= 4.5 V | +6.7 % THIN (part ratings) | PASS | AHCT125 5.2 |  |
| 13.05 | 12 V supply -5 %, after the fuse and Q1 at 3 A, against the regulator's minimum input | 11.09 V | >= 7 V | +58.4 % | PASS | OKI p7 (7 V min) |  |
| 13.06 | load on the Pico's 3V3 pin (R1-R4 with all four lines LOW, plus R26 with the button pressed) | 1.717 mA | <= 300 mA | +99.4 % | PASS | PM s1 (under 300 mA) |  |
| 13.07 | all Pico pins together (four lines LOW, four level-shifter inputs HIGH into 4.7k) | 4.419 mA | <= 50 mA | +91.2 % | PASS | RP2040 T646 (50 mA total; a Pico 2 allows 100 mA) |  |
| 13.08 | J4 pins 1 and 2 shorted (+5V to ring-3 data) while the data is LOW: current into U4's output | 15.92 mA | <= 25 mA | +36.3 % | INFO | AHCT125 5.1 (continuous output current 25 mA) | the same size as the shorted-to-ground case in section 3 |
| 13.09 | pressed button with ring 3's return current lifting the shared ground wire (capped lights, 36.67 mV): original Pico | 257.2 mV | <= 800 mV | +67.9 % | PASS | RP2040 T646 / RP2350 VIL 0.8 V; cable 0.5 ohm ASSUME |  |
| 13.10 | pressed button with ring 3's return current lifting the shared ground wire (capped lights, 36.67 mV): Pico 2 pessimistic model | 585.8 mV | <= 800 mV | +26.8 % | PASS | RP2040 T646 / RP2350 VIL 0.8 V; cable 0.5 ohm ASSUME |  |
| 13.11 | pressed button with ring 3's return current lifting the shared ground wire (cap removed, 210 mV): original Pico | 421.2 mV | <= 800 mV | +47.3 % | INFO | RP2040 T646 / RP2350 VIL 0.8 V; cable 0.5 ohm ASSUME |  |
| 13.12 | pressed button with ring 3's return current lifting the shared ground wire (cap removed, 210 mV): Pico 2 pessimistic model | 745.9 mV | <= 800 mV | +6.8 % | INFO | RP2040 T646 / RP2350 VIL 0.8 V; cable 0.5 ohm ASSUME | information, like every cap-removed case (this line was pass/fail in the revision B file, on the original Pico's figures) |
| 13.13 | pressed button with ring 3's return current lifting the shared ground wire (cap removed, 210 mV): Pico 2 realistic settled level | 450 mV | <= 800 mV | +43.8 % | INFO | RP2040 T646 / RP2350 VIL 0.8 V; cable 0.5 ohm ASSUME |  |
| 13.14 | ring data: time for a rising edge to reach the ring's HIGH threshold through U4's output, 330 ohm and 3 m of cable | 166.1 ns | <= 250 ns | +33.6 % | PASS | WS2812B timing (shortest pulse 0.4 us - 150 ns); cable ASSUME | single RC estimate, no reflections; U4's output taken as 87.5 ohm |
| 13.15 | largest cable capacitance on a ring data line by that estimate | 459.2 pF |  |  | INFO | derived | about 4.6 m at 100 pF/m |
| 13.16 | U4 supply current with all three ring data lines shorted to ground at once | 48.27 mA | <= 50 mA | +3.5 % | INFO | AHCT125 5.1 (50 mA through VCC or GND) | triple fault; one short alone is the gated check in section 3 |
| 13.17 | speaker current (20 W into 4 ohm) through the 3.81 mm pluggable terminal J11 | 2.237 A | <= 10 A | +77.6 % | PASS | PM 6c (Wurth 10 A); TPA3116 eq. 2 |  |
| 13.18 | heat made inside the case in a show (speech 3 W, capped lights, UV at 5 A continuous) | 5.074 W |  |  | INFO | derived | amplifier 1.29, regulator 0.39, Pico + sound + U4 + LED + R29 1.13, Q2 1.63, Q3 0.64 W |
| 13.19 | rough air temperature rise inside a closed 160 x 110 x 45 mm box (8 W/m2K, back face not counted) | 15.14 C | <= 15 C | -0.9 % | INFO-EXCEEDS | ASSUME (rule of thumb, easily 50 % out) | this is where the 40 C inside-case figure comes from; the planned vent slots help |
| 13.20 | rough air temperature rise inside the closed box with a UV light of 2 A instead of 5 A | 9.112 C |  |  | INFO | ASSUME (rule of thumb) |  |
| 13.21 | Q2 metal tab temperature at 5 A inside the case (no heatsink) | 138.5 C | <= 60 C | -130.9 % | INFO-EXCEEDS | IRLZ44N RthJC 1.4 C/W; PLA softening ASSUME | keep printed plastic clear of Q2 and Q3, or print in PETG or ABS, or fit a heatsink |
| 13.22 | Q2 gate lifted by the 12 V input's plug-in edge while U4 is unpowered: 24 V rising in 1 ms | 36 mV | <= 1 V | +96.4 % | INFO | IRLZ44N Crss 150 pF; 1 ms edge ASSUME |  |
| 13.23 | Q2 gate lifted by the 12 V input's plug-in edge while U4 is unpowered: instant 24 V step (capacitive divider Crss / (Crss + Ciss)) | 1.946 V | <= 1 V | -94.6 % | INFO-EXCEEDS | IRLZ44N Crss, Ciss (typical at 25 V) | a very fast hot-plug could blink the light for about 18.5 us: harmless, and not shown by calculation |
| 13.24 | copper track width needed, 1 oz outer layer, 10 C rise: UV path (F2, Q3, J7, Q2, D4), 5 A | 2.765 mm |  |  | INFO | ASSUME (IPC-2221 formula from memory) | a requirement for the board layout; the layout itself is not checked here |
| 13.25 | copper track width needed, 1 oz outer layer, 10 C rise: F1 branch (F1, Q1, +12V) up to F1's hold current, 3 A; B.5: the input copper ahead of F1 and F2 is in section 18 | 1.367 mm |  |  | INFO | ASSUME (IPC-2221 formula from memory) | a requirement for the board layout; the layout itself is not checked here |
| 13.26 | copper track width needed, 1 oz outer layer, 10 C rise: speaker, 2.24 A rms | 0.9122 mm |  |  | INFO | ASSUME (IPC-2221 formula from memory) | a requirement for the board layout; the layout itself is not checked here |

- Note: J4 pins 2 and 3 shorted (data to ground): the gated case in section 3. Pins 3 and 4 shorted (ground to button wire): reads as a pressed button, nothing is stressed.
- Note: J4 pins 1 and 3 shorted (+5V to ground): the regulator limits at 2.5 A or more and survives (OKI p8). The 5 V cable outputs have no fuse of their own.
- **=>** the 5 V parts all sit inside their supply ranges at 5.2 V; the rings' own limit is 5.3 V, which is normal for these LEDs but leaves 2 %.
- **=>** the shared ground wire in the button cable: with the lights capped a pressed button reads 0.59 V at worst (pessimistic Pico 2). With the cap removed the pessimistic figure is 0.75 V against 0.8 V; the realistic one is 0.45 V.
- **=>** ring data cables work to about 4.6 m by this estimate; 3 m is assumed.
- **=>** at 5 A of UV current Q2 and Q3 add 2.3 W inside the box and Q2's tab reaches about 139 C, far above what PLA can stand nearby.

### 14. Staff button GP15 (plug J8 through R28 2.2k, D6 BAT85 GP15 to +3V3; SW1 direct) and DIP switches SW2 (GP6 to GP9, direct)

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 14.01 | open (button released, switch off): level with the weakest internal pull-up (Pico 2, 86k) and 1 uA of leakage | 3.115 V | >= 2 V | +55.7 % | PASS | RP2040 T646 and RP2350 (PM s8): VIH 2.0 V |  |
| 14.02 | J8 button pressed, original Pico (pull-up 50k, 21 uA, R28 +tol plus 100 ohm): level at GP15 | 197.4 mV | <= 800 mV | +75.3 % | PASS | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V |  |
| 14.03 | J8 button pressed, Pico 2 pessimistic model (pull-up 32k, 120 uA + 20 uA, R28 +tol plus 100 ohm): level at GP15 | 533 mV | <= 800 mV | +33.4 % | PASS | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V |  |
| 14.04 | J8 button pressed, Pico 2 REALISTIC settled level (no erratum current below 0.8 V, 2 uA) | 234.3 mV | <= 800 mV | +70.7 % | INFO | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V |  |
| 14.05 | resistance that makes this LOW (R28 +tol plus 100 ohm) against the Pico 2 erratum's 8.2k rule | 2.322 kohm | <= 8.2 kohm | +71.7 % | PASS | DEC s3 / PM s8 (8.2k or less) |  |
| 14.06 | SW1 pressed or a DIP switch on (straight to ground, 100 ohm allowed for the contact), Pico 2 pessimistic model: level | 24.55 mV | <= 800 mV | +96.9 % | PASS | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V |  |
| 14.07 | negative control: R28 = 10k, Pico 2 pessimistic model: level at GP15 | 1.904 V | <= 800 mV | -138.1 % | NEG-OK | RP2040 T646 and RP2350 (PM s8): VIL 0.8 V | breaks this limit, as it must. a deliberately wrong value |
| 14.08 | 5 V (rail at 5.2 V) on J8 pin 1: GP15 above the 3.3 V rail (BAT85 maximum drop at the next table current) | 320 mV | <= 500 mV | +36.0 % | PASS | DEC s3 (pin max = 3.3 V rail + 0.5 V); BAT85 VF max table |  |
| 14.09 | 5 V (rail at 5.2 V) on J8 pin 1: current pushed into the 3.3 V rail through D6 | 917.8 uA | <= 15 mA | +93.9 % | PASS | TASK / ASSUME (the Pico itself draws 15 mA or more) |  |
| 14.10 | 5 V (rail at 5.2 V) on J8 pin 1: heat in R28 | 1.835 mW | <= 250 mW | +99.3 % | PASS | DEC s2 (0.25 W resistors) |  |
| 14.11 | 12 V (supply +5 %) on J8 pin 1: GP15 above the 3.3 V rail (BAT85 maximum drop at the next table current) | 400 mV | <= 500 mV | +20.0 % | PASS | DEC s3 (pin max = 3.3 V rail + 0.5 V); BAT85 VF max table |  |
| 14.12 | 12 V (supply +5 %) on J8 pin 1: current pushed into the 3.3 V rail through D6 | 4.315 mA | <= 15 mA | +71.2 % | PASS | TASK / ASSUME (the Pico itself draws 15 mA or more) |  |
| 14.13 | 12 V (supply +5 %) on J8 pin 1: heat in R28 | 40.56 mW | <= 250 mW | +83.8 % | PASS | DEC s2 (0.25 W resistors) |  |
| 14.14 | 24 V (+5 %) on J8 pin 1: GP15 above the 3.3 V rail | 500 mV | <= 500 mV | +0.0 % | INFO | DEC s3 (pin max = 3.3 V rail + 0.5 V); BAT85 VF max table | no margin left |
| 14.15 | 24 V (+5 %) on J8 pin 1: heat in R28 | 222.2 mW | <= 250 mW | +11.1 % | INFO | DEC s2 (0.25 W resistors) |  |
| 14.16 | negative control: D6 left out, 5 V on J8 pin 1: GP15 above the 3.3 V rail | 1.999 V | <= 500 mV | -299.8 % | NEG-OK | DEC s3 (pin max = 3.3 V rail + 0.5 V); BAT85 VF max table | breaks this limit, as it must |
| 14.17 | for the record, revision B.2 (R28 1k, no D6): current the pin itself had to absorb with 12 V on the plug | 8.989 mA |  |  | INFO | derived | the reason for the B.3 change |

- None of these inputs has an external pull-up or a capacitor (DEC 2.7): the code must turn the internal pull-ups on and do all the debouncing.
- Wrong voltage on the staff-button plug with the Pico powered: the same clamp as the visitor button, without R26.
- Note: SW1 and the DIP switches are on the board and reach no connector, so no wrong voltage can get to them from outside.
- **=>** the staff plug is now the same protected input as the visitor button: pressed reads 0.53 V at worst (limit 0.8 V), and 5 V or 12 V on the plug leaves GP15 0.32 / 0.40 V above the rail (limit 0.5 V).

### 15. Capacitors on regulator U3: C2 470 uF 16 V general purpose on the output, C5 22 uF 50 V at the input

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 15.01 | C2's lowest expected ESR against the 0.01 ohm boundary (which limit applies?) | 100 mohm | >= 10 mohm | +900.0 % | PASS | OKI p8; C2's ESR is an ASSUMPTION (general-purpose electrolytic, no part number) | 0.01 ohm or more: the 3300 uF limit applies |
| 15.02 | C2's ESR estimated another way, from a typical loss factor at 120 Hz | 451.5 mohm | >= 10 mohm | +4415.0 % | INFO | ASSUME (tan delta 0.16) |  |
| 15.03 | other capacitance on the 5 V rail (21 ring capacitors of 100 nF, sound board 22 uF, Pico 47 uF behind D3, C3) | 71.2 uF |  |  | INFO | ASSUME (decisions.md lists no ring capacitor on the board; these are typical values) |  |
| 15.04 | TOTAL capacitance on the regulator output (C2 +20 % and everything else) | 635.2 uF | <= 3300 uF | +80.8 % | PASS | OKI p8 (3300 uF at ESR 0.01 ohm or more) |  |
| 15.05 | low-ESR part of that total (everything except C2, all counted as low-ESR to be on the safe side) | 71.2 uF | <= 300 uF | +76.3 % | PASS | OKI p8 (300 uF for low ESR) |  |
| 15.06 | negative control: C2 fitted as a 470 uF low-ESR (polymer) capacitor: low-ESR capacitance on the output | 635.2 uF | <= 300 uF | -111.7 % | NEG-OK | OKI p8 (300 uF for low ESR) | breaks this limit, as it must. why decisions.md says NOT low-ESR |
| 15.07 | for comparison: revision B's 1000 uF (+20 %) plus the rest | 1271 uF | <= 3300 uF | +61.5 % | INFO | OKI p8 |  |
| 15.08 | C2 voltage rating against the 5 V rail at its maximum | 5.2 V | <= 16 V | +67.5 % | PASS | DEC 2.1 (16 V capacitor) |  |
| 15.09 | C5 (-20 %) against the smallest input capacitor the maker recommends | 17.6 uF | >= 10 uF | +76.0 % | PASS | PM s4 (10 to 22 uF) |  |
| 15.10 | C5 voltage rating, 24 V supply +5 % | 25.2 V | <= 50 V | +49.6 % | PASS | DEC 2.1 (50 V capacitor) |  |
| 15.11 | time for the regulator to charge all of it to 5 V at its current limit | 1.27 ms |  |  | INFO | OKI p8 (limit 2.5 A or more); derived |  |

- The Murata datasheet allows 3300 uF on the output when the capacitor's ESR is 0.01 ohm or more, but only 300 uF of low-ESR capacitance (0.001 to 0.01 ohm).
- **=>** C2 is in the 'ESR 0.01 ohm or more' class, so the 3300 uF limit applies: 635 uF in total, 81 % under it. The low-ESR part is 71 uF of an allowed 300 uF. A low-ESR 470 uF part in C2's place would break the 300 uF limit.

### 16. Plug-in inrush through F1 and Q1 into C1 (470 uF), C5 (22 uF) and the amplifier's own capacitors

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 16.01 | capacitance charged at plug-in (C1 + C5 + amplifier, +20 %) | 1790 uF |  |  | INFO | DEC 2.1; amplifier ASSUME |  |
| 16.02 | duration (time constant R x C) | 268.6 us |  |  | INFO | derived |  |
| 16.03 | 12 V plug-in: peak current against Q1's pulsed rating (channel or body diode) | 84 A | <= 260 A | +67.7 % | PASS | IRF4905 IDM / ISM 260 A; loop resistance ASSUME |  |
| 16.04 | 12 V plug-in: the same peak against the fuse's 40 A figure | 84 A | <= 40 A | -110.0 % | INFO-EXCEEDS | MFR Imax 40 A (a tripped-fault rating; no pulse rating is published) | see the note below |
| 16.05 | 12 V plug-in: I2t of the pulse | 0.9475 A2s |  |  | INFO | derived: V x V x C / 2R |  |
| 16.06 | 12 V plug-in: energy left in the fuse (0.05 ohm) | 47.37 mJ |  |  | INFO | MFR Rmax | for scale: the fuse's own trip test is 15 A for up to 10.8 s, about 122 J |
| 16.07 | 12 V plug-in: energy left in Q1 if its body diode carried the whole charge (1.6 V x C x V) | 36.09 mJ | <= 930 mJ | +96.1 % | INFO | IRF4905 VSD 1.6 V max | yardstick only: the single-pulse avalanche rating |
| 16.08 | 24 V plug-in: peak current against Q1's pulsed rating (channel or body diode) | 168 A | <= 260 A | +35.4 % | PASS | IRF4905 IDM / ISM 260 A; loop resistance ASSUME |  |
| 16.09 | 24 V plug-in: the same peak against the fuse's 40 A figure | 168 A | <= 40 A | -320.0 % | INFO-EXCEEDS | MFR Imax 40 A (a tripped-fault rating; no pulse rating is published) | see the note below |
| 16.10 | 24 V plug-in: I2t of the pulse | 3.79 A2s |  |  | INFO | derived: V x V x C / 2R |  |
| 16.11 | 24 V plug-in: energy left in the fuse (0.05 ohm) | 189.5 mJ |  |  | INFO | MFR Rmax | for scale: the fuse's own trip test is 15 A for up to 10.8 s, about 122 J |
| 16.12 | 24 V plug-in: energy left in Q1 if its body diode carried the whole charge (1.6 V x C x V) | 72.19 mJ | <= 930 mJ | +92.2 % | INFO | IRF4905 VSD 1.6 V max | yardstick only: the single-pulse avalanche rating |
| 16.13 | loop resistance below which the 24 V peak would pass Q1's 260 A pulse rating | 96.92 mohm | <= 150 mohm | +35.4 % | INFO | derived | the 24 V pass above holds only while the loop has more than this; 0.15 ohm is assumed |
| 16.14 | 24 V plug-in, what-if: a stiff supply with only the fuse and C1 in the loop (0.09 ohm): peak current | 280 A | <= 260 A | -7.7 % | INFO-EXCEEDS | IRF4905 IDM 260 A; ASSUME | a 24 V bench supply on short thick leads; an ordinary adapter and its cable add more resistance than this |
| 16.15 | 24 V plug-in: highest voltage on the 12 V rail with cable ringing (0.15 ohm, 3 uH) | 25.2 V | <= 30 V | +16.0 % | INFO | TPA3116 abs max 30 V; ASSUME |  |
| 16.16 | 24 V plug-in, what-if: 0.09 ohm, amplifier connected: highest voltage with ringing | 25.2 V | <= 30 V | +16.0 % | INFO | TPA3116 abs max 30 V; ASSUME |  |
| 16.17 | 24 V plug-in, what-if: 0.09 ohm, amplifier unplugged (C1 and C5 only, -20 %): highest voltage with ringing | 29.01 V | <= 35 V | +17.1 % | INFO | C1 35 V (regulator 36 V); ASSUME | ringing is the least certain figure here: it needs C1's real resistance |
| 16.18 | Q1 gate time constant (R23 x Ciss): how soon the channel takes over from the body diode | 34 us |  |  | INFO | IRF4905 Ciss 3400 pF typ |  |
| 16.19 | energy stored in C1 at 24 V (returned through Q1 if the plug is reversed while C1 is still charged) | 135.4 mJ |  |  | INFO | derived | Q1 is still ON at that instant; the pulse depends on cable and capacitor resistance: not shown by calculation |
| 16.20 | negative control: only 0.02 ohm in the loop at 24 V (the fuse's minimum resistance and nothing else): peak current | 1.26 kA | <= 260 A | -384.6 % | NEG-OK | IRF4905 IDM 260 A | breaks this limit, as it must. a deliberately wrong value |

- AN ESTIMATE, not a waveform: peak = supply voltage / loop resistance; duration = R x C. ASSUMED: at least 0.15 ohm in the loop
- (supply output and cable about 0.05, jack 0.01, fuse 0.02 minimum, C1's own resistance about 0.07), 3 uH of cable, 1000 uF on the amplifier board.
- The supply's own current limit is ignored; a real adapter usually limits the peak well below these figures.
- Note: the fuse's 40 A figure is the largest FAULT current it is rated to cut off once tripped. A polymer fuse reacts to heat over seconds; a quarter-millisecond pulse that
- Note: leaves a fraction of a joule in it is a different thing, but the datasheet gives no pulse rating, so this is reported and not passed.
- Note: B.5: the UV branch adds no capacitor of its own, and Q2 is off at plug-in, so the UV light's own input is not charged through J1 until the code turns it on.
- **=>** with 0.15 ohm in the loop the peak is 84 A at 12 V and 168 A at 24 V for about 268.6 us: inside Q1's 260 A pulse rating, over the fuse's 40 A figure (no pulse rating exists to judge that by).
- **=>** this rests on the assumed loop resistance: under 0.097 ohm the 24 V peak would pass Q1's rating. Only a scope on the first unit, or a simulation, shows the real pulse.

### 17. UV path at 1, 2, 3 and 5 A: heat in Q3, Q2, D4 and F2

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 17.01 | F2 voltage rating, 24 V supply +5 % (B.5: F2 sits on the 12 V input) | 25.2 V | <= 30 V | +16.0 % THIN | PASS | MFR MF-R500 Vmax 30 V; DEC 2.6 ('rated 30V or more') |  |
| 17.02 | negative control: a 16 V fuse in F2's place, 24 V supply +5 % | 25.2 V | <= 16 V | -57.5 % | NEG-OK | ASSUME (a deliberately wrong part) | breaks this limit, as it must |
| 17.03 | 1 A: heat in Q3 | 22.72 mW |  |  | INFO | IRF4905 RDS(on) 0.02 ohm, Fig. 4 |  |
| 17.04 | 1 A: Q3 junction temperature | 51.41 C | <= 175 C | +70.6 % | INFO | IRF4905 TJ max 175 C, RthJA 62 C/W |  |
| 17.05 | 1 A: heat in Q2 | 41.06 mW |  |  | INFO | IRLZ44N RDS(on) 0.035 ohm (4 V row), Fig. 4 |  |
| 17.06 | 1 A: Q2 junction temperature | 52.55 C | <= 175 C | +70.0 % | INFO | IRLZ44N TJ max 175 C, RthJA 62 C/W | metal tab about 52 C |
| 17.07 | 1 A: heat in D4 (zero at 100 % duty; shown: a fully inductive light dimmed to 50 %, the worst case for D4) | 325 mW |  |  | INFO | SB560 VF max 0.65 V |  |
| 17.08 | 1 A: heat in F2 (0.05 ohm maximum) | 50 mW |  |  | INFO | MFR MF-R500 R1max |  |
| 17.09 | 2 A: heat in Q3 | 92.65 mW |  |  | INFO | IRF4905 RDS(on) 0.02 ohm, Fig. 4 |  |
| 17.10 | 2 A: Q3 junction temperature | 55.74 C | <= 175 C | +68.1 % | INFO | IRF4905 TJ max 175 C, RthJA 62 C/W |  |
| 17.11 | 2 A: heat in Q2 | 171.4 mW |  |  | INFO | IRLZ44N RDS(on) 0.035 ohm (4 V row), Fig. 4 |  |
| 17.12 | 2 A: Q2 junction temperature | 60.63 C | <= 175 C | +65.4 % | INFO | IRLZ44N TJ max 175 C, RthJA 62 C/W | metal tab about 60 C |
| 17.13 | 2 A: heat in D4 (zero at 100 % duty; shown: a fully inductive light dimmed to 50 %, the worst case for D4) | 650 mW |  |  | INFO | SB560 VF max 0.65 V |  |
| 17.14 | 2 A: heat in F2 (0.05 ohm maximum) | 200 mW |  |  | INFO | MFR MF-R500 R1max |  |
| 17.15 | 3 A: heat in Q3 | 215.7 mW |  |  | INFO | IRF4905 RDS(on) 0.02 ohm, Fig. 4 |  |
| 17.16 | 3 A: Q3 junction temperature | 63.38 C | <= 175 C | +63.8 % | INFO | IRF4905 TJ max 175 C, RthJA 62 C/W |  |
| 17.17 | 3 A: heat in Q2 | 419.6 mW |  |  | INFO | IRLZ44N RDS(on) 0.035 ohm (4 V row), Fig. 4 |  |
| 17.18 | 3 A: Q2 junction temperature | 76.02 C | <= 175 C | +56.6 % | INFO | IRLZ44N TJ max 175 C, RthJA 62 C/W | metal tab about 75 C |
| 17.19 | 3 A: heat in D4 (zero at 100 % duty; shown: a fully inductive light dimmed to 50 %, the worst case for D4) | 975 mW |  |  | INFO | SB560 VF max 0.65 V |  |
| 17.20 | 3 A: heat in F2 (0.05 ohm maximum) | 450 mW |  |  | INFO | MFR MF-R500 R1max |  |
| 17.21 | 5 A: heat in Q3 | 678.1 mW |  |  | INFO | IRF4905 RDS(on) 0.02 ohm, Fig. 4 |  |
| 17.22 | 5 A: Q3 junction temperature | 92.04 C | <= 175 C | +47.4 % | INFO | IRF4905 TJ max 175 C, RthJA 62 C/W |  |
| 17.23 | 5 A: heat in Q2 | 1.817 W |  |  | INFO | IRLZ44N RDS(on) 0.035 ohm (4 V row), Fig. 4 |  |
| 17.24 | 5 A: Q2 junction temperature | 162.7 C | <= 175 C | +7.1 % | INFO | IRLZ44N TJ max 175 C, RthJA 62 C/W | metal tab about 160 C |
| 17.25 | 5 A: heat in D4 (zero at 100 % duty; shown: a fully inductive light dimmed to 50 %, the worst case for D4) | 1.625 W |  |  | INFO | SB560 VF max 0.65 V |  |
| 17.26 | 5 A: heat in F2 (0.05 ohm maximum) | 1.25 W |  |  | INFO | MFR MF-R500 R1max |  |
| 17.27 | largest UV current Q2 carries without a heatsink at 50 C: junction at its 175 C limit | 5.117 A |  |  | INFO | IRLZ44N TJ max; derived |  |
| 17.28 | largest UV current Q2 carries without a heatsink at 50 C: junction held to 125 C | 4.484 A |  |  | INFO | ASSUME (125 C design target) |  |
| 17.29 | largest UV current Q3 carries without a heatsink at 50 C: junction at its 175 C limit | 7.442 A |  |  | INFO | IRF4905 TJ max; derived |  |
| 17.30 | largest UV current Q3 carries without a heatsink at 50 C: junction held to 125 C | 6.272 A |  |  | INFO | ASSUME (125 C design target) |  |
| 17.31 | largest AVERAGE current D4 carries at 50 C (its 5 A rating; heat alone would allow more) | 5 A |  |  | INFO | SB560 IF(AV) 5.0 A, TJ max 150 C, RthJA 25 C/W | heat alone: 6.2 A. D4's average current is at most the light's current x (1 - duty) |
| 17.32 | largest UV current that keeps Q2's bare metal tab under 60 C in 50 C air (for PLA nearby) | 1.965 A |  |  | INFO | ASSUME (PLA softens at about 60 C) |  |
| 17.33 | what the placeholder F2 (MF-R500) holds at 23 C, against a 5 A light | 5 A | >= 5 A | +0.0 % | INFO | MFR derating table, MF-R500, 23 C |  |
| 17.34 | what the placeholder F2 (MF-R500) holds at 40 C, against a 5 A light | 4.15 A | >= 5 A | -17.0 % | INFO-EXCEEDS | MFR derating table, MF-R500, 40 C |  |
| 17.35 | what the placeholder F2 (MF-R500) holds at 50 C, against a 5 A light | 3.85 A | >= 5 A | -23.0 % | INFO-EXCEEDS | MFR derating table, MF-R500, 50 C |  |
| 17.36 | what a MF-R600 holds at 50 C, against a 5 A light | 4.62 A | >= 5 A | -7.6 % | INFO-EXCEEDS | MFR derating table, 50 C |  |
| 17.37 | what a MF-R700 holds at 50 C, against a 5 A light | 5.39 A | >= 5 A | +7.8 % | INFO | MFR derating table, 50 C |  |

- The UV light's current is not known (decisions.md section 6) and F2 is a placeholder (taken as a Bourns MF-R500). So nearly all of this section is
- information: 100 % duty, 50 C air inside the case, no heatsinks. The 5 A design case at 40 C is pass/fail in sections 5 to 7.
- Up to B.4 this section also covered the link W1 (one supply for everything). B.5 deleted W1: the UV branch always hangs on the 12 V input. The input budget that replaced those lines is section 18.
- **=>** without heatsinks at 50 C: Q2 is the limit at 5.1 A (junction 175 C) or 4.5 A (125 C); Q3 7.4 A / 6.3 A; D4 is not a limit.
- **=>** at 5 A Q2 makes 1.817 W and sits at 163 C in 50 C air. Up to 3 A nothing needs a heatsink.
- **=>** the placeholder F2 holds only 4.15 A at 40 C and 3.85 A at 50 C: a 5 A light needs the 7 A part (MF-R700, 5.39 A at 50 C).

### 18. Revision B.5: one 12 V input for board, amplifier and UV light; UV current limits, adapter size, F2, VIN_RAW currents

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 18.01 | +24 V in: UV OUT jack J7 voltage rating, supply +5 % (the UV branch sees the 12 V input) | 25.2 V | <= 30 V | +16.0 % THIN | PASS | PM 6a (Wurth jack 30 V DC) |  |
| 18.02 | design case through J1B: 4 ohm full power + capped lights + a 5 A UV light | 7.181 A | <= 17.5 A | +59.0 % | PASS | PM 6b (Phoenix MKDS 1,5: 17.5 A); DEC s3 (5 A light) |  |
| 18.03 | the same design case through the jack J1 | 7.181 A | <= 5 A | -43.6 % | INFO-EXCEEDS | PM 6a (Wurth jack 5 A) | over: with a light this big use J1B, as decisions.md 2.6 says |
| 18.04 | negative control: F2 fed from +12V (after F1) instead of the input: F1 would carry 4 ohm full power + a 1 A light, fuse at 50 C | 3.181 A | <= 2.31 A | -37.7 % | NEG-OK | MFR derating table, MF-R300, 50 C | breaks this limit, as it must. why F2 sits on VIN_RAW, ahead of F1 |
| 18.05 | J1 jack: largest UV current the connector allows, 4 ohm speaker, sustained full power (rating less board and amplifier) | 2.819 A |  |  | INFO | PM 6a (5 A) |  |
| 18.06 | J1 jack: largest UV current the connector allows, 8 ohm speaker, sustained full power (rating less board and amplifier) | 3.742 A |  |  | INFO | PM 6a (5 A) |  |
| 18.07 | J1 jack: largest UV current the connector allows, 8 ohm speaker, normal volume (rating less board and amplifier) | 4.656 A |  |  | INFO | PM 6a (5 A) |  |
| 18.08 | J1B screw terminal: largest UV current the connector allows, 4 ohm speaker, sustained full power (rating less board and amplifier) | 15.32 A |  |  | INFO | PM 6b (17.5 A) |  |
| 18.09 | J1B screw terminal: largest UV current the connector allows, 8 ohm speaker, sustained full power (rating less board and amplifier) | 16.24 A |  |  | INFO | PM 6b (17.5 A) |  |
| 18.10 | J1B screw terminal: largest UV current the connector allows, 8 ohm speaker, normal volume (rating less board and amplifier) | 17.16 A |  |  | INFO | PM 6b (17.5 A) |  |
| 18.11 | adapter current with a 1 A UV light, 4 ohm full power | 3.181 A | <= 5 A | +36.4 % | INFO | TASK: 5 A adapter |  |
| 18.12 | adapter current with a 1 A UV light, 8 ohm normal volume | 1.344 A | <= 5 A | +73.1 % | INFO | TASK: 5 A adapter |  |
| 18.13 | adapter current with a 2 A UV light, 4 ohm full power | 4.181 A | <= 5 A | +16.4 % | INFO | TASK: 5 A adapter |  |
| 18.14 | adapter current with a 2 A UV light, 8 ohm normal volume | 2.344 A | <= 5 A | +53.1 % | INFO | TASK: 5 A adapter |  |
| 18.15 | adapter current with a 3 A UV light, 4 ohm full power | 5.181 A | <= 5 A | -3.6 % | INFO-EXCEEDS | TASK: 5 A adapter |  |
| 18.16 | adapter current with a 3 A UV light, 8 ohm normal volume | 3.344 A | <= 5 A | +33.1 % | INFO | TASK: 5 A adapter |  |
| 18.17 | adapter current with a 5 A UV light, 4 ohm full power | 7.181 A | <= 5 A | -43.6 % | INFO-EXCEEDS | TASK: 5 A adapter |  |
| 18.18 | adapter current with a 5 A UV light, 8 ohm normal volume | 5.344 A | <= 5 A | -6.9 % | INFO-EXCEEDS | TASK: 5 A adapter |  |
| 18.19 | adapter power for that figure at 12 V | 60 W |  |  | INFO | TASK (B.5) | consistent: 5 A x 12 V = 60 W |
| 18.20 | F1 and F2 hold currents together at 23 C (can flow for hours with neither fuse opening) against the J1 jack | 8 A | <= 5 A | -60.0 % | INFO-EXCEEDS | MFR derating table (MF-R300 3 A, MF-R500 5 A); PM 6a (5 A) | no fuse protects J1 itself in B.5: only the adapter's own current limit does |
| 18.21 | F1 and F2 trip currents together at 23 C (the most that can flow before either fuse must open) against J1B | 16 A | <= 17.5 A | +8.6 % | INFO | MFR Itrip (MF-R300 6 A, MF-R500 10 A); PM 6b (17.5 A) |  |
| 18.22 | F2 placeholder hold at 50 C against the largest UV current J1 allows at 8 ohm normal volume | 3.85 A | >= 4.656 A | -17.3 % | INFO-EXCEEDS | MFR derating table, MF-R500, 50 C |  |
| 18.23 | F2 placeholder trip current at 23 C against the UV OUT jack's 5 A | 10 A | <= 5 A | -100.0 % | INFO-EXCEEDS | MFR Itrip; PM 6a (5 A) | a PTC does not protect a 5 A jack against a 5 to 10 A overload; the light is the load, the adapter's limit is the backstop |
| 18.24 | VIN_RAW copper, 1: current for sizing (fuse hold, 23 C) | 8 A |  |  | INFO | MFR derating table; DEC 12 | normal use at worst 7.18 A; before a fuse must open 16.00 A |
| 18.25 | VIN_RAW copper, 2: current for sizing (fuse hold, 23 C) | 3 A |  |  | INFO | MFR derating table; DEC 12 | normal use at worst 2.18 A; before a fuse must open 6.00 A |
| 18.26 | VIN_RAW copper, 3: current for sizing (fuse hold, 23 C) | 5 A |  |  | INFO | MFR derating table; DEC 12 | normal use at worst 5.00 A; before a fuse must open 10.00 A |
| 18.27 | VIN_RAW copper, 4: current for sizing (fuse hold, 23 C) | 5 A |  |  | INFO | MFR derating table; DEC 12 | normal use at worst 5.00 A; before a fuse must open 10.00 A |

- B.5: the UV branch leaves the 12 V input (VIN_RAW) ahead of F1 and Q1 and runs through its own F2 and Q3 to UV OUT (J7, a 5 A DC jack: Wurth 694108301002, 5.5 x 2.5 mm, J1's body and holes with a 2.5 mm pin, so the 12 V adapter's 2.1 mm plug cannot enter).
- So the input connector (J1 jack 5 A, or J1B screw terminal 17.5 A), the adapter and the input copper carry board + amplifier + UV light. F1 still carries only
- the board and the amplifier (section 9). The UV light's current is unknown (decisions.md section 6): nearly all of this section is information.
- Largest UV current: the input connector's rating less the board and amplifier, and then the UV path's own limits (J7's 5 A, the F2 placeholder,
- Q2 and Q3 with no heatsink at 50 C held to the 125 C design junction, section 17). D4 is not a limit (section 17).
- With a heatsink on Q2 and the MF-R700 in F2 (5.39 A at 50 C), the UV path's limit becomes J7's 5 A.
- Adapter. The figure under review is '12 V, at least 5 A / 60 W' (TODO.md). It must supply board + amplifier + UV light:
- F2 placeholder (MF-R500). B.5 does not change the current F2 carries (the UV light's alone) or the voltage it sees (the 12 V input; 30 V rating, gated in 17).
- Through J1 alone row 1 stops at the jack's 5 A; its normal figure needs J1B. Size each row for at least the hold figure; the trip figure is what a
- large adapter can push before a fuse must open. Widths use the IPC-2221 formula from memory (ASSUMPTION), outer layer; inner or plane copper needs more.
- **=>** through the J1 jack the largest UV light is 2.82 A with a 4 ohm speaker at full power, 3.74 A with the 8 ohm at full power and 3.85 A at normal volume (set by F2 placeholder MF-R500 hold at 50 C). Through J1B the input is never the limit: the UV path is (F2 placeholder, then Q2 without a heatsink, then J7's 5 A).
- **=>** adapter: '12 V, at least 5 A / 60 W' is right as the size for J1 (5 A x 12 V = 60 W), but 'at least' must not mean more on J1: F1 and F2 together hold 8 A for hours and no fuse protects the 5 A jack. On J1 use an adapter rated 5 A; a bigger one only with J1B.
- **=>** F2: the MF-R500 placeholder is still a sound placeholder for a light up to 3.85 A in a 50 C case; for a 5 A light the MF-R700 as before. B.5 does not move F2's sizing; it only means F2's fault current now comes through J1 and the adapter.
- **=>** copper: the input copper (row 1) carries 8 A long term (16 A before a fuse must open); the UV branch 5 A (10 A).

#### UV current limits (B.5: everything from one 12 V input)

| Input connector | Speaker and volume (lights capped) | Board + amplifier (A) | Connector allows for UV (A) | Largest UV current (A) | Set by | Next limits above it |
|---|---|---|---|---|---|---|
| J1 jack | 4 ohm speaker, sustained full power | 2.18 | 2.82 | 2.82 | the input connector J1 jack | F2 placeholder MF-R500 hold at 50 C 3.85 A; Q2 with no heatsink, 50 C air, junction 125 C 4.48 A |
| J1 jack | 8 ohm speaker, sustained full power | 1.26 | 3.74 | 3.74 | the input connector J1 jack | F2 placeholder MF-R500 hold at 50 C 3.85 A; Q2 with no heatsink, 50 C air, junction 125 C 4.48 A |
| J1 jack | 8 ohm speaker, normal volume | 0.34 | 4.66 | 3.85 | F2 placeholder MF-R500 hold at 50 C | Q2 with no heatsink, 50 C air, junction 125 C 4.48 A; the input connector J1 jack 4.66 A |
| J1B screw terminal | 4 ohm speaker, sustained full power | 2.18 | 15.32 | 3.85 | F2 placeholder MF-R500 hold at 50 C | Q2 with no heatsink, 50 C air, junction 125 C 4.48 A; J7 UV OUT jack rating 5.00 A |
| J1B screw terminal | 8 ohm speaker, sustained full power | 1.26 | 16.24 | 3.85 | F2 placeholder MF-R500 hold at 50 C | Q2 with no heatsink, 50 C air, junction 125 C 4.48 A; J7 UV OUT jack rating 5.00 A |
| J1B screw terminal | 8 ohm speaker, normal volume | 0.34 | 17.16 | 3.85 | F2 placeholder MF-R500 hold at 50 C | Q2 with no heatsink, 50 C air, junction 125 C 4.48 A; J7 UV OUT jack rating 5.00 A |

#### VIN_RAW currents for copper sizing

| Segment | Normal use, worst (A): 4 ohm full power, capped lights, 5 A UV light | Long term, no fuse opens: hold at 23 C (A) | Fault ceiling: trip at 23 C (A) | Track width for the hold figure, 1 oz outer, 10 C rise (mm) | Plug in the wrong socket (figures from tests/sim circuit 6, B.5 run) |
|---|---|---|---|---|---|
| 1. 12 V input: J1 pin 1 / J1B pin 1 to the F1/F2 split (VIN_RAW), and its ground return to J1/J1B pin 2 | 7.18 | 8.00 | 16.00 | 5.29 | (a) adapter in UV OUT: none; (b) plus the light in 12V IN: the light's 3 to 5 A, backwards from the split out to J1 |
| 2. F1 branch: the split to F1 pin 1 (VIN_RAW), then F1, Q1, +12V | 2.18 | 3.00 | 6.00 | 1.37 | (a), (b): the board's own 0.26 to 2.19 A, fed backwards through F2 into the split |
| 3. UV branch out: the split to F2 pin 1 (VIN_RAW), F2, Q3 (UV_PSU_P, UV_LIGHT_P) to J7 centre | 5.00 | 5.00 | 10.00 | 2.77 | (a): up to 2.19 A backwards; (b): up to 6.58 A backwards (5 A light, full power: over the hold, under the trip); (e): J7 centre to D4 carries the reversed adapter's own limit, 5.5 to 7.5 A for a 5 A adapter |
| 4. UV branch back: J7 sleeve to Q2 drain (UV_LIGHT_N), Q2 source to ground | 5.00 | 5.00 | 10.00 | 2.77 | (a), (b): as row 3, through Q2's body diode; (e): J7 sleeve to D4 as row 3 |

### 19. UV PWM at 25 kHz (the code since 2026-12-17): Q2 switching heat, C1 and C5 ripple current, D4, gate drive

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 19.01 | Q2 switching time, turn-on + turn-off (section 6's upper bound), against one PWM period at 25 kHz | 4.244 us | <= 40 us | +89.4 % | PASS | derived (6.14); TASK: 25 kHz | Q2 finishes both edges in every period, even at the hand's bound |
| 19.02 | one duty step at 25 kHz (one count of the code's 255) | 156.9 ns |  |  | INFO | derived | 3.92 us at 1 kHz. Shorter than Q2's edges: tests/sim measures what that does to the bottom and top of the fade |
| 19.03 | switching loss at 25 kHz, 3.85 A, 12 V supply (upper bound: half V x I x t per edge, section 6's method) | 2.451 W |  |  | INFO | derived (method of 6.15) | 98 mW at 1 kHz |
| 19.04 | switching loss at 25 kHz, 5 A, 12 V supply (upper bound: half V x I x t per edge, section 6's method) | 3.183 W |  |  | INFO | derived (method of 6.15) | 127 mW at 1 kHz |
| 19.05 | for comparison, at 1 kHz: Q2 junction, 3.85 A, PWM just under 100 %, 50 C air, no heatsink | 106 C | <= 125 C | +15.2 % | INFO | ASSUME (125 C design target) |  |
| 19.06 | Q2 junction, 3.85 A, PWM at 25 kHz just under 100 % (conduction at the 4 V row + section 6's switching bound), 50 C air, no heatsink | 319 C | <= 125 C | -155.2 % | INFO-EXCEEDS | ASSUME (125 C design target) | 4.34 W in total; the hand bound, not an expected value |
| 19.07 | Q2 junction, 5 A, PWM at 25 kHz just under 100 % (conduction at the 4 V row + section 6's switching bound), 50 C air, no heatsink | 594 C | <= 175 C | -239.4 % | INFO-EXCEEDS | IRLZ44N TJ max 175 C | 8.77 W in total; the hand bound, not an expected value |
| 19.08 | switching loss Q2 can take at 25 kHz, 3.85 A, 50 C air, before its junction reaches 125 C | 318 mW |  |  | INFO | derived: (125 - 50) / 62 C/W less conduction at 125 C (4 V row) | conduction then 0.89 W |
| 19.09 | the same budget as a switching time (turn-on + turn-off, half V x I x t per edge) | 550.7 ns |  |  | INFO | derived |  |
| 19.10 | section 6's switching-time bound against that budget | 4.244 us | <= 550.7 ns | -670.7 % | INFO-EXCEEDS | derived (6.14) | 7.7 times the budget: the hand method cannot show Q2 cool enough at 25 kHz |
| 19.11 | the same budget as switching energy per period (E_on + E_off), 3.85 A | 12.72 uJ |  |  | INFO | derived | tests/sim measures E_on + E_off on the model (check 2.26) |
| 19.12 | C1 ripple current, 25 kHz, 3.85 A light at 50 % duty (the worst), amplifier plugged in; worst of C1 ESR 0.035 / 0.07 ohm, amplifier capacitor 0.8 / 1.2 mF and 0.07 / 0.15 ohm | 1.499 A | <= 1.79 A | +16.3 % THIN | PASS | ASSUME (Panasonic FR listing 1.79 A, conditions not confirmed) | hand harmonic sum, 401 harmonics |
| 19.13 | C1 ripple current, the simulation's case (C1 0.07 ohm, amplifier 1.2 mF / 0.07 ohm), 25 kHz, 3.85 A, 50 % | 993 mA | <= 1.79 A | +44.5 % | INFO | ASSUME | tests/sim compares its transient against this line |
| 19.14 | C1 ripple current, the same case at 1 kHz (for comparison) | 364.1 mA | <= 1.79 A | +79.7 % | INFO | ASSUME |  |
| 19.15 | C1 ripple current, 25 kHz, 3.85 A, 50 %, AMPLIFIER UNPLUGGED (C1 0.07 ohm) | 1.688 A | <= 1.79 A | +5.7 % | INFO | ASSUME | the amplifier's capacitor no longer takes its share |
| 19.16 | C1 ripple current, 25 kHz, 3.85 A, 50 %, amplifier unplugged and C1 at 0.035 ohm | 1.8 A | <= 1.79 A | -0.6 % | INFO-EXCEEDS | ASSUME |  |
| 19.17 | C1 ripple current, 25 kHz, 5 A light, 50 %, amplifier plugged in, worst of the same grid | 1.946 A | <= 1.79 A | -8.7 % | INFO-EXCEEDS | ASSUME |  |
| 19.18 | C1 ripple current averaged (rms) over a whole fade, duty 0 to 100 %, 3.85 A, worst of the grid | 1.237 A | <= 1.79 A | +30.9 % | INFO | derived | a fade lasts 10 s; there are two per show of about 183 s (UV_AUDIO_NOISE.md section 5), at 0 % and 100 % there is no ripple |
| 19.19 | C5 (22 uF, 0.5 ohm ASSUMED) ripple current, 25 kHz, 3.85 A, 50 %, amplifier plugged in, worst of the grid | 155.8 mA |  |  | INFO | ASSUME | 0.213 A with the amplifier unplugged; 0.126 A in the simulation's case. C5's part is not chosen, so it has no rating here |
| 19.20 | the amplifier's own capacitor, ripple current, 25 kHz, 3.85 A, 50 % (simulation's case) | 783 mA |  |  | INFO | ASSUME | 0.535 A at 1 kHz; that capacitor's rating is not known |
| 19.21 | D4 average current, 3.85 A LED light with 5 uH of wiring, 25 kHz (energy per pulse / 0.65 V x f, upper bound) | 1.425 A | <= 5 A | +71.5 % | INFO | ASSUME (5 uH of cable) | 57 mA at 1 kHz (section 7) |
| 19.22 | D4 junction, the same, all the stored energy taken in D4 (upper bound), 50 C air | 73.16 C | <= 150 C | +51.2 % | INFO | SB560 TJ max 150 C, RthJA 25 C/W typical | 0.93 W |
| 19.23 | D4 average current, 5 A LED light with 5 uH of wiring, 25 kHz (energy per pulse / 0.65 V x f, upper bound) | 2.404 A | <= 5 A | +51.9 % | INFO | ASSUME (5 uH of cable) | 96 mA at 1 kHz (section 7) |
| 19.24 | D4 junction, the same, all the stored energy taken in D4 (upper bound), 50 C air | 89.06 C | <= 150 C | +40.6 % | INFO | SB560 TJ max 150 C, RthJA 25 C/W typical | 1.56 W |
| 19.25 | Q2 gate-drive power at 25 kHz (Qg x V x f; upper bound: all of it in R13) | 6.24 mW | <= 250 mW | +97.5 % | PASS | IRLZ44N Qg 48 nC; DEC s2 (0.25 W resistors) |  |
| 19.26 | U4 output current charging and emptying Q2's gate, average | 2.4 mA | <= 8 mA | +70.0 % | INFO | IRLZ44N Qg 48 nC |  |
| 19.27 | C1 ripple current, the simulation's case (3.85 A, 25 kHz, 50 %), against the Nichicon UVR1V471MPD that the order list allowed until 2026-12-17 | 993 mA | <= 650 mA | -52.8 % | INFO-EXCEEDS | Nichicon UVR1V471MPD 650 mA (RS / Future listing, conditions not stated) | worst case with the amplifier plugged in 1.499 A. Even a high-frequency factor of 1.5 on 650 mA does not reach that: removed from the order list, order the Panasonic FR |

- Since B.5 the UV light shares the 12 V adapter with the amplifier. At 1 kHz its switched current was heard in the speaker (tests/sim/UV_AUDIO_NOISE.md), so the code now runs the PWM at 25 kHz, above hearing. Everything that grows with the frequency is worked out again here: Q2's switching loss, the ripple current in C1 and C5, D4's freewheel current, the gate drive.
- Cases: the largest UV light the board allows, 3.85 A (section 18), and the 5 A design light, 50 C air, no heatsink. Sections 6 and 7 keep their 1 kHz figures for the record.
- Note: the hand bound uses the datasheet's MAXIMUM gate-drain charge, 25 nC, measured with a 44 V swing; here the swing is 12 V. At 1 kHz the bound was harmless (about 12 times the switching energy tests/sim measures, check 2.07); at 25 kHz it is not.
- C2 sits on +5V behind the regulator, so the UV ripple reaches it only through the regulator: it is not counted here.
- **=>** Q2: section 6's hand bound gives 2.451 W of switching loss and 319 C at 3.85 A (594 C at 5 A). That bound cannot clear 25 kHz: Q2 can take only 318 mW of switching at 50 C air before 125 C, which means both edges within 550.7 ns together (12.72 uJ per period), and the bound is 4.244 us. The simulation measures the edges on the model and gates Q2's temperature at 25 kHz (tests/sim 2.26 to 2.28); only that model and a thermometer on the first unit clear Q2 at 25 kHz. NOT CONFIRMED by hand.
- **=>** C1: 1.499 A rms at the worst point of a 3.85 A fade with the amplifier plugged in, against 1.79 A for the Panasonic FR (a listing figure, conditions not confirmed). The Nichicon UVR the order list allowed until 2026-12-17 is listed at 650 mA: not enough at 25 kHz, so C1 must be the FR (the order list now names only the FR). With the amplifier unplugged it reaches 1.8 A, but only for moments of each 10 s fade.
- **=>** D4 with 5 uH of wiring: up to 2.4 A average and 89 C at 5 A (upper bounds), inside its 5 A and 150 C. Gate drive 6.24 mW: nothing.

### 20. Q2 over back-to-back shows at 25 kHz: junction temperature with the code's real UV profile, 3.85 A light, 50 C air, no heatsink

| Check | Quantity | Value | Limit | Margin | Result | Source of the figure | Note |
|---|---|---|---|---|---|---|---|
| 20.01 | shortest repeat: one show cycle when a visitor presses the moment ring 3 lights | 184 s |  |  | INFO | firmware state files (named at the constants) | introduction 52 s dark + presentation 121 s + exit 10 s + idle 1.01 s (sound-board reset) |
| 20.02 | time per show that Q2 switches (0 < duty < 255: the ramp and the fade) | 20 s |  |  | INFO | derived from the code's UV profile | full on (no switching) 70 s; dark 94 s |
| 20.03 | thermal capacity of Q2: the copper tab alone at the datasheet's smallest outline (DELIBERATELY LOW) | 488.3 mJ/K |  |  | INFO | PM 6e outline (E 9.65, D 14.22, A1 1.14 mm, hole 4.08 mm); copper 3.45 J/(cm3 K) ASSUME | no source in the project files gives a capacity. Left out: the plastic body, the leads, the die, the board copper (a whole TO-220 of about 2 g is about 1 J/K, from memory) |
| 20.04 | time constant, tab to air: (RthJA - RthJC) x that capacity | 29.59 s |  |  | INFO | IRLZ44N RthJA 62, RthJC 1.4 C/W | 14.8 s at half the capacity |
| 20.05 | (a) Q2 peak junction over back-to-back shows, section 6's hand switching bound | 136.9 C | <= 175 C | +21.8 % | PASS | IRLZ44N TJ max 175 C; TASK (gate) | switching 2.451 W while 0 < duty < 255; peak in the fade, 90.0 s into the presentation; first show 136.6 C, settled after 3 shows; heat averaged over a show 0.61 W |
| 20.06 | (a) the same with half the thermal capacity | 162.9 C | <= 175 C | +6.9 % | INFO | IRLZ44N TJ max 175 C | 0.244 J/K; peak in the fade, 90.0 s into the presentation |
| 20.07 | (b) Q2 peak junction over back-to-back shows, the simulation's switching loss | 93.04 C | <= 125 C | +25.6 % | PASS | ASSUME (125 C design target); switching: tests/sim 2.26 | switching 217.8 mW while 0 < duty < 255; peak in the fade, 82.9 s into the presentation; first show 92.9 C, settled after 3 shows; heat averaged over a show 0.33 W |
| 20.08 | (b) the same with half the thermal capacity | 98.26 C | <= 125 C | +21.4 % | INFO | ASSUME (125 C design target) | 0.244 J/K; peak in the fade, 82.4 s into the presentation |
| 20.09 | planted fault: the UV held at 50 % for the whole show, method (a) | 249.1 C | <= 175 C | -42.3 % | NEG-OK | IRLZ44N TJ max 175 C | breaks this limit, as it must. switching all show, no dark time: the check must see it |
| 20.10 | staff skip every dark part (a): cycle = presentation to the end of its fade + 5 s dark | 161.5 C | <= 175 C | +7.7 % | INFO | IRLZ44N TJ max 175 C; staff gap ASSUME | 186.4 C at half the capacity; not a visitor's show |
| 20.11 | staff skip every dark part (b): cycle = presentation to the end of its fade + 5 s dark | 96.75 C | <= 125 C | +22.6 % | INFO | ASSUME (125 C design target); staff gap ASSUME | 98.6 C at half the capacity; not a visitor's show |

- Section 19's Q2 temperatures at 25 kHz are steady states at a fixed duty just under 100 %: full conduction plus switching for ever. The code does not do that (firmware_button/MagicMillipod, read 2026-12-17): only the presentation lights the UV; its brightness rises 0.1 per second from 0 to full (10 s), holds full until 80 s, falls 0.1 per second to 0 (10 s) and stays dark for the rest of the presentation; every other state sets it to 0. At full (duty 255) the pin is held high and Q2 does not switch: conduction only.
- Shortest repeat: the states follow each other by their own timers (introduction 52 s, presentation 121 s, exit 10 s), then Idle blocks for its 1.01 s sound-board reset, lights ring 3, and a visitor's press starts the next show at once. The staff button can skip states (StateMachine::AdvanceToNextState, a long press for ResetToIdle); that is not the visitor's show, so it is excluded from the gated rows and shown as information (20.10, 20.11).
- Heat model: one thermal capacity on Q2's tab, (RthJA - RthJC) = 60.6 C/W from the tab to the 50 C air, the junction RthJC = 1.4 C/W above the tab with no capacity of its own (it follows the heat at once). Conduction: duty x I^2 x the 4 V-row RDS(on), risen with the junction (Fig. 4), as sections 6, 17 and 19. Switching: the same loss in every period while 0 < duty < 255, (a) section 6's hand bound (19.03), (b) the simulation's (tests/sim 2.26). Back-to-back shows from a tab at 50 C until the peak settles (0.01 C), stepped in 0.1 s.
- Pass/fail here, at the task's limits: the peak junction temperature over back-to-back shows under 175 C with section 6's hand switching bound (a), and under the 125 C design target with the simulation's switching loss (b), both with the deliberately low thermal capacity. Half that capacity, the first show from cold and the staff-skip case are information. The planted fault (the UV held at 50 % for the whole show) is a negative control here and an entry in the sweep.
- **=>** (a) with section 6's hand switching bound (2.451 W) Q2 peaks at 136.9 C over back-to-back shows, UNDER 175 C (162.9 C at half the capacity); the peak is in the fade, 90.0 s into the presentation. The 319 C of 19.06 is a fixed duty held for ever; the show switches Q2 only 20 s in every 184 s and the tab's capacity carries it through the fades.
- **=>** (b) with the simulation's switching loss (217.8 mW) the peak is 93.0 C, against the 125 C target (98.3 C at half the capacity), in the fade, 82.9 s into the presentation.
- **=>** the capacity is deliberately low (copper tab only, 0.49 J/K) and nothing in the project files confirms it: a smaller real capacity raises the (a) peak (half gives 162.9 C). Staff skipping every dark part gives 161.5 C by (a) (186.4 C at half the capacity): information, not a visitor's show. Staff cutting every show inside its ramp would keep Q2 switching most of the time; that is not covered.
- **=>** if (a) ever goes over 175 C (a longer fade, a light over 3.85 A, a lower measured capacity), the fix is a clip-on TO-220 heatsink no taller than 25 mm (case/README.md: the lid's top is 34.63 mm above the board). Q2's tab is its drain: the heatsink must touch nothing else. A thermometer on Q2's tab through a show settles it.

## Sweep of deliberately wrong values

Every check was run again with one or two constants replaced by a wrong value. A wrong value is caught when at least one check that passes in the real run then fails.

| # | Deliberately wrong value | Constants changed | Caught | Checks that then fail |
|---|---|---|---|---|
| M01 | R1-R4 fitted as 100k instead of 10k | R_TRIG_PU | yes | 1.05, 1.21, 1.25, 1.26, 1.28, 1.29, 1.32, 1.33, 1.34, 1.37, 1.38, 12.21 and 4 more |
| M02 | R19-R22 fitted as 22k instead of 1k | R_TRIG_SER | yes | 1.12, 1.23 |
| M03 | a Pico pin that sinks through 5 kohm instead of 125 ohm | RP_ROUT_LOW | yes | 1.01, 1.12, 1.23 |
| M04 | sound board pull-ups 2.2k instead of 100k | SFX_RPU | yes | 1.01, 1.12, 1.17, 1.19, 1.21, 1.23, 1.37, 1.38 |
| M05 | sound board I/O rail 5.0 V instead of 3.3 V | SFX_IOVDD | yes | 1.24, 1.25, 1.26, 1.27, 1.29, 1.33, 1.34, 12.21, 12.22, 12.36, 12.37, 12.38 |
| M06 | Pico 3.3 V rail at 2.5 V | V33 | yes | 1.25, 1.29, 1.33, 1.34, 12.21, 12.22, 12.36, 12.38 |
| M07 | Pico 3.3 V rail at 4.5 V | V33 | yes | 1.04, 1.06, 1.08, 1.10, 1.15, 1.17, 1.19, 1.21 |
| M08 | Pico 3.3 V rail at 1.2 V | V33 | yes | 1.03, 1.05, 1.07, 1.09, 1.14, 1.16, 1.18, 1.20, 1.24, 1.25, 1.26, 1.27 and 15 more |
| M09 | a Pico pin rated to sink 10 uA | RP_DRIVE | yes | 1.02, 1.13 |
| M10 | 50 uA of leakage on every floating sound-board line | LINE_LEAK | yes | 1.11, 1.22, 12.31 |
| M11 | original Pico internal pulls 10k instead of 50k | RP_RPULL_MIN | yes | 1.05, 1.16, 1.25, 1.28, 1.29, 3.18, 12.21, 12.36 |
| M12 | Pico 2 reset pull-down 10k instead of 36k | P2_RPD_MIN | yes | 1.32, 1.33, 1.34, 12.22, 12.38 |
| M13 | R26 fitted as 470 ohm instead of 10k | R26 | yes | 2.05, 2.06, 2.15, 2.22, 13.10 |
| M14 | R27 fitted as 10k instead of 2.2k | R27 | yes | 2.04, 2.05, 2.06, 2.08, 2.15, 13.10 |
| M15 | C4 fitted as 10 uF instead of 100 nF | C4 | yes | 2.15, 2.16 |
| M16 | R29 left out (revision B.3) | R29 | yes | 12.13, 12.15 |
| M17 | R29 fitted as 10k instead of 470 ohm | R29 | yes | 12.13, 12.15 |
| M18 | R29 fitted as 47 ohm instead of 470 ohm | R29 | yes | 8.07 |
| M19 | D3 leaking 4 mA where 40 uA is typical | D3_IR_TYP_25 | yes | 12.11 |
| M20 | D5 left out | D5_FITTED | yes | 2.18, 2.21 |
| M21 | D6 left out | D6_FITTED | yes | 14.08, 14.11 |
| M22 | a clamp diode that drops 0.6 V at any current | D5_VF | yes | 2.18, 2.21, 14.08, 14.11 |
| M23 | a Pico that draws only 0.5 mA from its 3.3 V rail | PICO_I33_MIN | yes | 2.19, 2.22, 14.09, 14.12 |
| M24 | a clamp diode rated 1 mA | D5_IF | yes | 2.24 |
| M25 | resistors rated 0.001 W instead of 0.25 W | R_WATT | yes | 2.20, 2.23, 3.23, 4.06, 4.12, 5.06, 5.12, 8.07, 11.03, 14.10, 14.13, 19.25 |
| M26 | debounce time 1 ms instead of 40 ms | DEBOUNCE | yes | 2.16 |
| M27 | button cable and contact 1 kohm instead of 100 ohm | BUTTON_R | yes | 2.05, 2.06, 2.15, 13.10 |
| M28 | R28 fitted as 10k instead of 2.2k | R28 | yes | 14.03, 14.05 |
| M29 | Pico 2 erratum current 500 uA instead of 120 uA | P2_E9_LEAK | yes | 2.04, 2.05, 2.06, 2.15, 3.12, 13.10, 14.03 |
| M30 | Pico 2 internal pull-up 4.7k instead of 32k | P2_RPU_MIN | yes | 2.04, 2.05, 2.06, 2.15, 3.19, 13.10, 14.03 |
| M31 | Pico 2 weakest pull-up 2 Mohm instead of 86k | P2_RPU_MAX | yes | 14.01 |
| M32 | R14-R17 fitted as 10k (revision B.2) | R_U4_PD | yes | 3.12, 3.13, 3.19 |
| M33 | R14-R17 fitted as 1k | R_U4_PD | yes | 3.03 |
| M34 | R14-R17 fitted as 1 Mohm | R_U4_PD | yes | 3.11, 3.12, 3.13, 3.18, 3.19, 12.33 |
| M35 | R10-R12 fitted as 10 ohm instead of 330 ohm | R_RING | yes | 3.22, 3.23 |
| M36 | a Pico pin that only reaches 1.5 V when HIGH | RP_ROUT_HIGH, RP_VOH_MIN | yes | 3.01, 3.02 |
| M37 | level shifter output 2 V short of its rail when HIGH | U4_VOH_DROP_50UA | yes | 3.05, 3.06, 3.07, 13.14 |
| M38 | level shifter output 2 V above ground when LOW | U4_VOL_50UA | yes | 3.08, 6.26, 12.24, 12.34, 12.40 |
| M39 | level shifter output resistance 2 kohm | U4_ROUT_HIGH | yes | 6.01, 6.18, 6.19, 13.14, 20.05 |
| M40 | level shifter output rated 5 mA instead of 25 mA | U4_IO_ABS | yes | 3.22 |
| M41 | P-MOSFET gate rated 10 V instead of 20 V | PF_VGS | yes | 4.01, 4.07, 5.01, 5.07, 12.27, 12.28 |
| M42 | zeners D1/D2 of 25 V instead of 12 V | ZENER_VZ_MAX, ZENER_VZ_MIN | yes | 4.07, 5.07, 12.28 |
| M43 | zeners that already conduct at 3 V | ZENER_KNEE_MIN | yes | 4.02, 4.08, 5.02, 5.08, 12.20 |
| M44 | zeners rated 0.001 W instead of 0.5 W | ZENER_P | yes | 4.05, 4.11, 5.05, 5.11 |
| M45 | zener forward drop 25 V | ZENER_VF_MAX | yes | 4.18, 4.21, 5.18, 5.21 |
| M46 | P-MOSFETs with 0.2 ohm instead of 0.02 ohm | PF_RDS | yes | 4.15, 4.16, 5.15, 5.16 |
| M47 | P-MOSFETs rated 10 V instead of 55 V | PF_VDS | yes | 4.19, 4.22, 5.19, 5.22 |
| M48 | a P-MOSFET that is already on at 0 V of drive | PF_VTH_MIN | yes | 4.17, 4.20, 5.17, 5.20, 12.01 |
| M49 | P-MOSFET pulse rating 50 A instead of 260 A | PF_IDM | yes | 16.03, 16.08 |
| M50 | C1 rated 16 V instead of 35 V | C1_V | yes | 4.24 |
| M51 | regulator rated 20 V in instead of 36 V | REG_VIN_MAX | yes | 4.25 |
| M52 | fuse F1 rated 16 V instead of 30 V | FUSE_VMAX | yes | 4.26 |
| M53 | DC jack rated 12 V and 1 A | JACK_I, JACK_V | yes | 4.27, 5.26, 9.30, 18.01 |
| M54 | amplifier chip and board rated 20 V | AMP_BOARD_VMAX, AMP_CHIP_VABS | yes | 4.28, 4.29 |
| M55 | N-MOSFET Q2 rated 20 V, gate rated 5 V | NF_VDS, NF_VGS | yes | 5.24, 6.03 |
| M56 | Q2 with 0.1 ohm instead of 0.035 ohm | NF_RDS_4V | yes | 6.08, 6.09, 6.18, 6.19, 20.05, 20.07 |
| M57 | Q2 threshold as low as 0.05 V | NF_VTH_MIN | yes | 6.26, 12.13, 12.15, 12.24, 12.34, 12.40 |
| M58 | Q2 gate leakage 1 mA | NF_IGSS | yes | 6.26, 6.27, 12.07, 12.24, 12.29, 12.34, 12.40 |
| M59 | air inside the case at 60 C instead of 40 C | T_CASE | yes | 6.09, 6.19 |
| M60 | room at 90 C | T_ROOM | yes | 6.08, 6.18 |
| M61 | D4 rated 20 V, 3 A, 2 A surge | SB560_IF, SB560_IFSM, SB560_VRRM | yes | 5.25, 7.01, 7.02, 7.03 |
| M62 | screw terminals rated 3 A, pluggable terminals 1 A | TERM381_I, TERM508_I | yes | 13.17, 18.02 |
| M63 | lights drawing 2 A with the cap in place | LIGHTS_CAPPED | yes | 8.08, 9.16, 9.17, 9.18, 9.20, 9.22, 13.10 |
| M64 | a regulator rated 0.3 A | REG_IOUT | yes | 8.08 |
| M65 | fuse F1 holding only 0.3 A | FUSE_IHOLD | yes | 9.04, 9.05, 9.06, 9.08, 9.09, 9.10, 9.12, 9.13, 9.14, 9.16, 9.17, 9.18 and 4 more |
| M66 | amplifier output transistors with no resistance, supply 15 V | AMP_RDS, V12 | yes | 9.17, 9.18 |
| M67 | supplies 30 % high | SUPPLY_TOL | yes | 4.26, 4.27, 4.28, 17.01, 18.01 |
| M68 | supply 40 % low | V12 | yes | 9.20, 9.21, 9.22, 13.05 |
| M69 | R5/R6 fitted as 100k instead of 1k | R_MIX | yes | 10.01, 10.03, 10.05, 10.07 |
| M70 | sound board that needs a 5 kohm load or more | SFX_LOAD_MIN | yes | 10.11 |
| M71 | R25 fitted as 47 ohm instead of 1k | R_LED1 | yes | 11.01 |
| M72 | R25 fitted as 100k instead of 1k | R_LED1 | yes | 11.02 |
| M73 | D3 dropping 4 V | D3_VF_0A1 | yes | 11.04 |
| M74 | Pico VSYS limited to 4.5 V | PICO_VSYS_MAX | yes | 11.05, 12.25 |
| M75 | D3 rated 0.1 V and 10 mA | D3_IF, D3_VRRM | yes | 11.06, 11.07, 12.26 |
| M76 | level shifter inputs rated 3.0 V | U4_VI_REC_MAX | yes | 12.02 |
| M77 | 5 V rail at 6 V | V5_MAX | yes | 11.05, 13.01, 13.02, 13.03 |
| M78 | 5 V rail sagging to 4.0 V | V5_MIN | yes | 6.01, 11.02, 13.04 |
| M79 | regulator needing 12 V in | REG_VIN_MIN | yes | 13.05 |
| M80 | Pico 3V3 pin good for 1 mA, all pins together 1 mA | PICO_3V3_LOAD_MAX, RP_ITOTAL | yes | 12.05, 13.06, 13.07 |
| M81 | 5 ohm in the button cable's ground wire | CABLE_GND_R | yes | 13.10 |
| M82 | ring cable of 1000 pF per metre | CABLE_PF_PER_M | yes | 13.14 |
| M83 | C2 with 0.005 ohm ESR (a polymer part) | C2_ESR_LOW | yes | 15.01, 15.04, 15.05 |
| M84 | C2 fitted as 4700 uF 4 V | C2_F, C2_V | yes | 15.04, 15.08 |
| M85 | 470 uF of low-ESR capacitance on the Pico | PICO_CAP | yes | 15.05 |
| M86 | C5 fitted as 4.7 uF 16 V | C5_F, C5_V | yes | 15.09, 15.10 |
| M87 | only 0.02 ohm in the plug-in loop | INRUSH_R | yes | 16.03, 16.08 |
| M88 | fuse F2 rated 16 V | F2_VMAX | yes | 17.01 |
| M89 | LED1 rated 2 mA, needing 5 mA to be seen | LED1_IMAX, LED1_IMIN | yes | 11.01, 11.02 |
| M90 | sound chip that latches up at 1 uA of injected current | SFX_INJ_TOTAL | yes | 12.04 |
| M91 | WS2812B needing 0.95 x VDD for a HIGH and 0.01 x VDD for a LOW | WS_VIH_FRAC, WS_VIL_FRAC | yes | 3.08, 13.14 |
| M92 | level shifter thresholds VIH 3.0 V, VIL 0.0005 V | U4_VIH, U4_VIL | yes | 3.01, 3.10, 3.11, 3.12, 3.18, 3.19, 12.23, 12.33, 12.39 |
| M93 | Pico thresholds VIH 3.29 V, VIL 0.01 V | RP_VIH, RP_VIL | yes | 2.01, 2.02, 2.03, 2.04, 2.05, 2.06, 2.15, 2.16, 13.09, 13.10, 14.01, 14.02 and 2 more |
| M94 | USB at 6 V | USB_VBUS_MAX | yes | 12.25 |
| M95 | B.5: J1B screw terminal rated 5 A | TERM508_I | yes | 18.02 |
| M96 | B.5: DC jacks J1 and J7 rated 20 V | JACK_V | yes | 4.27, 18.01 |
| M97 | UV PWM at 1 MHz (Q2's edges no longer fit in a period) | UV_PWM_F | yes | 19.01, 20.05 |
| M98 | C1 rated for 0.5 A of ripple current (a small general-purpose part) | C1_RIPPLE | yes | 19.12 |
| M99 | planted fault in the code: the UV held at 50 % for the whole show (section 20) | UV_STUCK | yes | 20.05 |

### Pass/fail checks that no wrong value in the sweep made fail

None: every pass/fail check outside the solver's self-tests was made to fail at least once.

## Resistor tolerance: 1 % against 5 %

decisions.md section 2 now says 1 % resistors, and every corner above uses 1 %. Every check was also run with the 5 % used up to revision B.3. Thin margins: 33 at 1 %, 33 at 5 %. Checks that change between PASS and FAIL: 0.

| Check | Quantity | Margin at 1 % | Margin at 5 % | Thin |
|---|---|---|---|---|
| 1.29 | Pico in reset, worst corner: sound-board pin against the sound chip's own HIGH threshold | +16.8 % | +16.2 % | at both |
| 1.34 | Pico 2 in reset, worst corner (3V3 -3 %, R1 +tol, pull-down 36k, 1 uA leakage each pin): sound-board pin against the sound chip's own HIGH threshold | +10.2 % | +9.5 % | at both |

Thin margins not in this table do not depend on resistor tolerance.

## Assumptions (not confirmed from a datasheet)

1. Resistors are 1 % and 0.25 W (decisions.md section 2; this is a figure from the design notes, not checked against the bill of materials, which was deliberately not read). The 5 % used up to revision B.3 is compared at the end of the run.
2. The Pico's 3.3 V rail is within 3 % of 3.3 V. Wall supplies are within 5 % of their nominal 12 V or 24 V.
3. Pico pins on the sound-board lines are held to 3.63 V (the RP2040's highest supply voltage), a stricter figure than decisions.md's rail + 0.5 V = 3.8 V; a Pico 2 pin allows 5.5 V.
4. RP2040 pins are left at the default 4 mA drive setting. Their output resistance (125 ohm low, 170 ohm high) is derived from the datasheet's VOL and VOH limits, not stated by it.
5. Which Pico is fitted is not decided. RP2040 figures were read from its datasheet. Every Pico 2 (RP2350) figure (pull-up 32k to 86k, pull-down 36k to 113k, 5.5 V tolerant pins, erratum RP2350-E9) is taken from parts_mechanical.md section 8, which another helper read from the datasheet; that datasheet was not opened here.
6. Pico 2 erratum current: 'about 120 uA' is the datasheet's typical figure, not a maximum. The pessimistic model takes it as a constant 120 uA at any pin voltage. The room above it is printed as an information line in section 2 (visitor button) and section 3 (level-shifter inputs, which include the UV switch line).
7. The curve reading for a typical chip (peak about 115 uA near 1.3 V, nothing below about 1.2 V) is from parts_mechanical.md section 8.
8. BAT85 (D5, D6) leakage is budgeted at 20 uA, the task's figure. The datasheet's only maximum is 2 uA at 25 V and 25 C; parts_mechanical.md extrapolates about 9 uA for 3 V at 60 C.
9. The Pico itself draws at least 15 mA from its 3.3 V rail (the task's figure), so that the few milliamps a wrong voltage pushes into that rail are used up and do not lift it.
10. The firmware debounces for 40 ms (the task's figure; the code was not read).
11. A Pico pin driving HIGH should source under 1 mA: the limit is the task's, not a datasheet's.
12. Pico current 0.10 A (0.30 A peak for a Pico W); sound board 0.10 A. The Pico datasheet could not be fetched (too large for the tool), so these are from memory or from parts_mechanical.md.
13. The Pico has its own diode between VBUS and VSYS (from memory). USB VBUS is at most 5.25 V (from memory).
14. The sound board's logic thresholds are the VS1000 chip's (0.7 and 0.3 of its I/O rail), and that rail is about 3.3 V. That the Mini uses this chip follows from the pin names on its schematic, and the 3.3 V from the guide calling TX '3.3 V logic'; neither is a direct statement. Its 100k pull-ups are taken as 5 % parts.
15. The old trigger arrangement's 10k pull-up rail is not known (3.3 V or 5 V): both were run, and both fail the same way.
16. D1 and D2 are BZX55C12 0.5 W zeners (decisions.md says only '12V zener, 0.5 W'; parts_mechanical.md names the BZX55C12). Their voltage at tens of microamps is taken as 11.0 V or more; the datasheet only guarantees no conduction below 9.1 V.
17. F1 is a Bourns MF-R300. Its 23 C column is used where the brief says 25 C.
18. F2 is taken as a Bourns MF-R500. decisions.md names no part: '5 A hold as the placeholder'.
19. MOSFET on-resistance against temperature is read off the datasheets' typical curves by eye (about +/-0.05) and applied to the maximum 25 C figure.
20. IRLZ44N on-resistance between its 4 V and 5 V rows: the 4 V figure (0.035 ohm) is used because the gate gets 4.7 to 5.2 V; the interpolated value is information only.
21. MOSFET temperatures use the datasheet's 62 C/W free-air figure for a bare TO-220. Inside a small closed box the real figure can be worse. 125 C is used as a comfortable design target next to the 175 C limit.
22. Q2 switching loss: gate plateau 2.6 V at 5 A (read off Fig. 3), drive current from U4's output-resistance rows, loss of half V x I x t per edge (an upper bound).
23. Air inside the closed case is 40 C (25 C room plus about 15 C), from a rule of thumb: 8 W/m2K over a 160 x 110 x 45 mm box with the back face not counted. The case dimensions are a guess from the 150 x 100 mm board. 50 C is used for the fuse and for section 17 because the task names it; elsewhere it is information.
24. Amplifier: output power from the TPA3116 datasheet's equation 2 with its typical 0.12 ohm per output transistor at 25 C; efficiency 85 % at full power and 70 % at a few watts; one channel in use; the 320-699 board is assumed to behave like the bare chip. Idle current is the chip's figure, not the board's.
25. 'Normal volume' for speech or music is taken as one eighth of the unclipped power (the usual test level for music, from memory). 'Sustained full power' is the 10 % distortion power, held continuously.
26. The PC105-8 is 8 ohm (the task's statement); the 4 ohm case stands for the back-ordered PC105-4 or any other 4 ohm speaker.
27. Regulator efficiency 85 % at light load (the datasheet tabulates only full load: 89 % minimum).
28. C2's ESR is 0.1 ohm or more. decisions.md says 'general-purpose, NOT low-ESR' and fixes no part number; the task says 'tenths of an ohm'. Electrolytic capacitors are within 20 %.
29. Other capacitance on the 5 V rail: 100 nF beside each of the 21 ring LEDs, 22 uF on the sound board, 47 uF on the Pico behind D3, C3 100 nF. None is in decisions.md; all are typical values from memory, and all are counted as low-ESR to be on the safe side.
30. Plug-in inrush: at least 0.15 ohm in the loop (supply and cable 0.05, jack 0.01, fuse 0.02, C1's own resistance 0.07), 3 uH of cable inductance, 1000 uF of capacitors on the amplifier board (documented nowhere that was read). The supply's own current limit is ignored.
31. LED1 is a green LED with 1.8 to 3.4 V forward voltage, 20 mA maximum, visible at 1 mA, passing almost nothing below about 1.7 V.
32. SB560 thermal resistance 25 C/W is the datasheet's typical figure for 9.5 mm leads on a board.
33. The WS2812B datasheet was read from Adafruit's hosted copy of the maker's PDF.
34. 1N5819 typical leakage: 40 uA at 5 V and 25 C, 0.6 mA at 75 C, read off Fig. 9. Its lowest forward drop is taken as 0.2 V.
35. With the Pico socket empty, each sound-board line leaks 1 uA to ground (chip input and board); from memory, in no datasheet read here.
36. Cables: up to 3 m, 100 pF per metre, 0.5 ohm in the ground wire; a button and its cable add up to 100 ohm (the brief's figure). Ring 3 takes one third of the lights' current.
37. C4 is within 20 %. A mono-mix loss of up to 3 dB is acceptable.
38. Amplifier input resistance is the TPA3116D2's own (9k to 60k per input, by gain setting). The board's volume pot sits in front of the chip and its value is unknown, so the real figure may be lower.
39. Connector ratings are those of the parts read in parts_mechanical.md (Wurth DC jack 5 A 30 V, Phoenix 5.08 mm 17.5 A, Wurth 3.81 mm 10 A). Unbranded equivalents may be rated lower.
40. Track widths use the IPC-2221 outer-layer formula from memory, 1 oz copper, 10 C rise.
41. B.5 adapter: '12 V, at least 5 A / 60 W' is the figure from TODO.md under review, not a chosen part. A real adapter's own current limit (often 110 to 150 % of its rating) is not known.
42. B.5 copper table: normal use takes the 4 ohm full-power case with capped lights plus a 5 A UV light (J7's rating, revision A's 'under 5 A'); the long-term and fault figures are the fuses' 23 C hold and trip currents.
43. PLA softens at about 55 to 60 C (from memory).
44. Section 19 (UV PWM at 25 kHz): C1's ripple-current rating is 1.79 A, the Panasonic EEUFR1V471 as listed by element14 and RS (conditions not confirmed; FR ratings are usually given at 100 kHz and 105 C). The Nichicon UVR1V471MPD that order/parts_to_buy.csv allowed until 2026-12-17 is listed at 650 mA by RS and Future Electronics (conditions not stated): too little at 25 kHz (19.27), so it was removed from the order list. C5's part is not chosen, so it has no rating.
45. Section 19 ripple: the adapter lead is 0.06 ohm and 3 uH (section 16's figures); F1 and Q1 at their lowest, 0.02 + 0.02 ohm; C1's own resistance 0.07 ohm or, for a low-impedance part, 0.035 ohm; C5 22 uF with 0.5 ohm; the amplifier's own capacitor 0.8 to 1.2 mF with 0.07 to 0.15 ohm behind a 0.02 ohm jumper (none of these is documented for the real parts; the simulation uses the same figures).
46. Section 19 D4: 5 uH of light wiring (as section 7), all its stored energy taken in D4 at every turn-off (an upper bound).
47. Section 20 (Q2 over a real show): Q2's thermal capacity is NOT from any source in the project files. It is the copper tab alone at the IRLZ44N outline's smallest dimensions (parts_mechanical.md 6e: 9.65 x 14.22 mm less the 4.08 mm hole, 1.14 mm thick) times copper's 3.45 J/(cm3 K) (8.96 g/cm3 x 0.385 J/(g K), from memory): 0.49 J/K, deliberately low because the plastic body, the leads, the die and the board copper are left out (a whole TO-220 of about 2 g is about 1 J/K, from memory). Half of it is run as well.
48. Section 20: one capacity on the tab, (RthJA - RthJC) from the tab to the air and RthJC above it with no capacity of its own (the datasheet's free-air and junction-to-case maxima, 62 and 1.4 C/W); 50 C air; the 3.85 A light as a fixed current; the same switching loss in every PWM period while 0 < duty < 255, also at the very bottom and top of the fades where the edges do not complete (an over-estimate there); (b) uses the switching loss the simulation measured at 3.85 A with Q2 at 99 C (tests/sim 2.26), copied as a constant.
49. Section 20: the show's timing and UV profile are the button code's (state files in firmware_button/MagicMillipod, read 2026-12-17). The shortest repeat is a visitor pressing the moment ring 3 lights, 1.01 s after Idle starts; each state taken at its own DURATION (the code checks every 0.25 s, which can only lengthen it). Staff skipping the dark parts is information, with 5 s of dark between shows (an assumption: 3 or 4 presses and the code's 1.01 s resets).

## What these calculations cannot show

- Anything that depends on time beyond one RC time constant: switching edges, ringing, overshoot on the UV output, Q2's real gate waveform, class-D amplifier and 500 kHz regulator ripple on the rails, radio interference.
- The real plug-in pulse. Section 16 is peak = V / R with an assumed resistance; the supply's behaviour, the capacitors' real resistance and the cable decide the true figure.
- Power-up and power-down ramps: what U4's outputs do while its supply is between 0 and 4.5 V, how the sound board behaves in a brown-out, how long the Pico takes to boot, and the moment 12 V is pulled while the UV light is on.
- Back-powered parts: how the unpowered sound chip behaves when fed through its pins in USB-only mode, and D3's real leakage at 5 V when warm (the datasheet gives a maximum only at 40 V, and a typical curve). With R29 the bound in 12(a) is under 0.5 V at the 25 C maximum; a meter on TP2 with USB only confirms it.
- A wrong voltage on a button wire while the Pico is UNPOWERED: D5 or D6 then feeds the dead 3.3 V rail, and how far it rises is in no datasheet.
- Whether a bought Pico 2 carries the A2 chip, and that chip's real erratum current (the datasheet figure is typical, not a maximum).
- Real part spread beyond the tolerances listed, ageing, and counterfeit parts (IRF and IRLZ MOSFETs from marketplace sellers are often not genuine and can have several times the on-resistance).
- Real temperatures: the junction figures use the datasheet's free-air thermal resistance and a rule-of-thumb box model; section 20's show-by-show figure adds one thermal capacity that no project file confirms. Only a thermometer on the finished unit (Q2's tab through a show) settles Q2.
- The fuses in a real fault: whether the supply can deliver the current needed to open them, and how fast.
- Audio quality: hum from shared grounds, the start-up pop, hiss, the exact loudness; and how loud 'normal volume' really is in the exhibit.
- Signal quality on long ring cables (reflections, crosstalk from speaker or UV wires in the same bundle) and static discharge into the button and ring cables.
- The UV light itself: its voltage, current and whether it is inductive are still unknown (decisions.md section 6).
- Firmware behaviour: pin drive strengths, internal pull-ups, debounce, trigger pulse length, and whether trigger pins are driven HIGH or released.
- Wiring and layout errors: these checks take decisions.md section 2 as the circuit. Whether the netlist and the board match it is the wiring tests' job. The bill of materials was not read, so a part value that differs from decisions.md would not be caught here.
- A circuit simulation (ngspice) and a bench test would add all of the above. Neither was done here.

## Where the limits come from

- **RP2040**: RP2040 datasheet, Tables 635 (pin types), 636 (reset state), 643 (absolute maximum), 646 (IO characteristics), read. https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf
- **IRLZ44N**: Infineon IRLZ44NPbF datasheet rev 2.1, tables Absolute Maximum Ratings / Thermal Resistance / Static / Dynamic, Fig. 3 and 4, read. https://www.infineon.com/dgdl/irlz44npbf.pdf?fileId=5546d462533600a40153567217c32725
- **IRF4905**: Infineon IRF4905PbF datasheet rev 2.2, same tables plus the source-drain (body diode) table, Fig. 4, read. https://www.infineon.com/dgdl/irf4905pbf.pdf?fileId=5546d462533600a4015355e32165197c
- **AHCT125**: TI SN74AHCT125 datasheet SCLS264R, sections 5.1, 5.2, 5.4 and Table 4-1, read. https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf
- **MFR**: Bourns MF-R series datasheet, 'Electrical Characteristics' table, 'Test Procedures' and 'Thermal Derating Table - Ihold / Itrip (Amps)', rows MF-R300, MF-R500, MF-R600, MF-R700, read. https://www.bourns.com/docs/Product-Datasheets/mfr.pdf
- **SB560**: Vishay SB520 to SB560 datasheet, document 88721, ratings, electrical and thermal tables, read. https://www.vishay.com/docs/88721/sb520.pdf
- **BAT85**: Vishay BAT85S datasheet, document 85513 rev 2.2, absolute maximum and electrical tables, read (also in PM 6m). https://www.vishay.com/docs/85513/bat85s.pdf
- **RP2350**: RP2350 datasheet Tables 1433 and 1436 and erratum RP2350-E9, as recorded in design/parts_mechanical.md section 8 by another helper. NOT opened while this file was written (the official PDF is over the fetch tool's size limit).
- **OKI**: Murata OKI-78SR series datasheet MDC_OKI-78SR-W36.C05, pages 2, 7, 8 (5 V model), read. https://www.murata.com/-/media/webrenewal/products/power/datasheet/oki-78sr.ashx?la=en&cvid=20200224052008000000
- **1N5819**: onsemi 1N5817/18/19 datasheet, 'Electrical Characteristics' table and Fig. 7, 9, read. https://www.onsemi.com/pdf/datasheet/1n5817-d.pdf
- **TPA3116**: TI TPA3116D2 datasheet SLOS708G, absolute maximum / recommended conditions, ICC, rDS(on), gain and input-impedance table, equation 2 (output power), read. https://www.ti.com/lit/ds/symlink/tpa3116d2.pdf
- **WS2812B**: Worldsemi WS2812B datasheet (copy hosted by Adafruit), absolute maximum, electrical and timing tables, read. https://cdn-shop.adafruit.com/datasheets/WS2812B.pdf
- **VS1000**: VLSI VS1000 datasheet v1.52, sections 3.1, 3.2, 3.3, 3.11, 3.12, read. https://www.vlsi.fi/fileadmin/datasheets/vs1000.pdf
- **BZX55**: Vishay BZX55 series datasheet, BZX55C12 row, read. https://www.vishay.com/docs/85604/bzx55.pdf
- **ADA**: Adafruit Audio FX guide, pinouts page, read. https://learn.adafruit.com/adafruit-audio-fx-sound-board/pinouts
- **PM**: design/parts_mechanical.md: figures another helper read from datasheets and from the Adafruit Mini schematic (section numbers given at each use)
- **DEC**: design/decisions.md revision B.5, sections 2, 3, 7 to 10 and 12
- **TASK**: limit or case given in the task brief for this file, or in its B.2, B.3, B.4 and B.5 updates
- **ASSUME**: assumption: not confirmed from a datasheet (listed in RESULTS.md)
