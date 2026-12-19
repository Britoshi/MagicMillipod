# Numeric design checks: results (carrier board revision B.6, decisions.md revision 3, with the 3.1 and 3.2 edits)

Written by `test_numbers.py --write-results` on 2026-12-17 21:40 with Python 3.15.0. Every table and list below is the output of that run, unedited.

**An independent second calculation.** Each figure decisions.md prints is worked out again from FACTS.md and the datasheet copies in b6/design/sources/, with formulas written for this file (the circuit helper's scripts in sources/b6calc*/ were not opened), and compared with the printed figure. It is not a circuit simulation.

Run it again with `python3 -I b6/tests/numbers/test_numbers.py` (exit code 0 only if every gated line passes and every planted fault is caught).

- `PASS` / `FAIL`: gated. My value against the document's figure within the band, or a claim the document makes ("X < Y") tested with my value. Lines that repeat a figure (sections 6, 11, 13 of decisions.md) also FAIL if the repeat differs from the section it cites.
- `INFO`: not gated: the figure rests on something neither the facts nor the document state.
- Band = max(the line's stated band, one unit in the last digit decisions.md printed). Stated bands: 1 % arithmetic; +/-0.01 V margins; 2 % table interpolation; 3 % IPC-2221; 5 % ripple harmonic sum; 10 % gate charge; 20 % where the document says 'about'; +/-1 C arithmetic temperatures, +/-2 C through k(Tj), +/-10 C where k(Tj) is extrapolated above 125 C; +/-5 ns minimum-duty table; +/-0.1 V Crss coupling. Exact for quoted datasheet figures (section 19).
- `(pick)` after a quantity: it rests on a decisions.md [pick] or 'not stated' figure, used as the document states it. `QUOTED` in the source: a datasheet figure decisions.md quotes from a sheet that is not in sources/.
- The document figure's key (in brackets) is the name in the script's DOC table; decisions.md line numbers are in the Source column.

## Summary

SUMMARY: 770 lines = 741 gated checks (741 PASS, 0 FAIL) + 29 information lines. Planted faults: 13 altered figures, 13 caught. RESULT: ALL GATED CHECKS PASS (exit code 0).

### FAIL

None.

### Planted faults

Each run alters one figure in an in-memory copy of the document's figures and repeats every check. Caught = at least one line that passes in the real run then FAILS.

| # | Altered figure | Key | Caught | Lines that then fail |
|---|---|---|---|---|
| P01 | 2.2 SETUP trip min written 0.3 V high (13.98 -> 14.28 V) | s22_trip_min | yes | 1.05, 18.01 |
| P02 | 4.5 Q5 Tj at 13.5 A in 60 C air written 10 C low (107 -> 97 C) | s45_q5_t135_60 | yes | 10.56, 10.73, 10.76, 18.42 |
| P03 | R1 fitted as 100k instead of 113k (part value swapped) | R1 | yes | 1.02, 1.03, 1.04, 1.05, 1.06, 1.07, 1.08, 1.09, 1.10, 1.11, 1.12, 1.13 and 10 more |
| P04 | 5.2 fridge release min written 0.3 V low (27.45 -> 27.15 V) | s52_rel_min | yes | 3.07, 16.14, 18.12 |
| P05 | C32 (SETUP Cdvdt) fitted as 33 nF instead of 22 nF | C32 | yes | 4.03, 4.04, 4.06, 4.07, 4.08, 4.38, 18.13, 18.16 |
| P06 | 4.7 C15-C17 share at 13.5 A written 78 % instead of 88 % | s47_pct_135 | yes | 12.49, 18.55 |
| P07 | 2.3 VIN_PROT written 8.47 V instead of 8.27 V | s23_vin_prot | yes | 5.05, 7.06, 7.07, 7.11, 7.13, 7.14, 7.15, 15.55, 16.01, 18.21 |
| P08 | 4.3 copper width for 13.5 A, two layers, 10 C rise written 3.2 mm | s43_w10_135_2 | yes | 9.06, 9.10 |
| P09 | 6 Timer4 TOP written 799 instead of 639 | TOP | yes | 13.01, 13.02, 13.08, 13.09, 13.11, 13.16 |
| P10 | R28 fitted as 220k instead of 470k (part value swapped) | R28 | yes | 15.24, 15.25, 15.28 |
| P11 | 3.2 VIN_PROT total written 1.680 A instead of 1.780 A | s32_total | yes | 7.13, 18.57 |
| P12 | 13 limit row: Q5 estimate at 13.5 A written 117 C instead of 107 C | s13_q5_135 | yes | 18.42 |
| P13 | 4.7 D4 Tj at 13.5 A in 60 C air written 68 C (the 50 C figure) instead of 78 C | s47_t60_135 | yes | 12.21, 18.48 |

## The checks, section by section

### 1. SETUP over-voltage cut-off window (decisions.md 2.2): R1/R2, LM74502 OV pin

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 1.01 | resistor spread: tolerance + tempco x 35 K (pick) | 1.35 % | 1.35 % [s22_spread] (+/-1 % (+/-0.0135 %)) | +0.00 % (+0 %) | PASS | DEC L114 |  |
| 1.02 | k = 1 + R1/R2, nominal | 12.3 x | 12.3 x [s22_knom] (+/-1 % (+/-0.123 x)) | +0.00 % (+0 x) | PASS | DEC L114 |  |
| 1.03 | k lowest (R1 low, R2 high) | 12 x | 12 x [s22_kmin] (+/-1 % (+/-0.12 x)) | -0.00 % (-3.601e-05 x) | PASS | DEC L114 |  |
| 1.04 | k highest | 12.61 x | 12.61 x [s22_kmax] (+/-1 % (+/-0.1261 x)) | +0.00 % (+0.0002752 x) | PASS | DEC L114 |  |
| 1.05 | trip (rising), min: 1.165 V x k min + 12 nA x R1 min | 13.98 V | 13.98 V [s22_trip_min] (+/-1 % (+/-139.8 mV)) | +0.00 % (+130.7 uV) | PASS | LM74502 6.5; DEC L110-119 |  |
| 1.06 | trip, typ: 1.25 V x k + 50 nA x R1 | 15.38 V | 15.38 V [s22_trip_typ] (+/-1 % (+/-153.8 mV)) | +0.00 % (+650 uV) | PASS | LM74502 6.5; DEC L110-119 |  |
| 1.07 | trip, max: 1.333 V x k max + 110 nA x R1 max | 16.82 V | 16.82 V [s22_trip_max] (+/-1 % (+/-168.2 mV)) | +0.00 % (+761.7 uV) | PASS | LM74502 6.5; DEC L110-119 |  |
| 1.08 | release (falling), min | 12.76 V | 12.75 V [s22_rel_min] (+/-1 % (+/-127.5 mV)) | +0.05 % (+6.236 mV) | PASS | LM74502 6.5; DEC L110-119 |  |
| 1.09 | release, typ | 14.06 V | 14.06 V [s22_rel_typ] (+/-1 % (+/-140.6 mV)) | +0.03 % (+4.55 mV) | PASS | LM74502 6.5; DEC L110-119 |  |
| 1.10 | release, max | 15.42 V | 15.42 V [s22_rel_max] (+/-1 % (+/-154.2 mV)) | +0.01 % (+1.132 mV) | PASS | LM74502 6.5; DEC L110-119 |  |
| 1.11 | C3 filter: R1 // R2 | 9.187 kohm | 9.19 kohm [s22_rpar] (+/-1 % (+/-91.9 ohm)) | -0.03 % (-3.008 ohm) | PASS | DEC L120 |  |
| 1.12 | C3 filter time constant | 91.87 us | 92 us [s22_tau] (+/-1 % (+/-1 us)) | -0.14 % (-130.1 ns) | PASS | DEC L120 |  |
| 1.13 | margin: lowest trip - 9 V adapter maximum 9.45 V | 4.53 V | 4.53 V [s22_m945] (+/-10 mV) | +0.00 % (+130.7 uV) | PASS | DEC L127; GST18A +/-5 % |  |
| 1.14 | 9 V adapter's own OV clamp 12.6 V is below the lowest trip | 12.6 V | claim: < 13.98 V |  | PASS | DEC L128; GST18A 140 % |  |
| 1.15 | 9 V adapter's 12.6 V clamp is below the lowest release (switches back on) | 12.6 V | claim: < 12.76 V |  | PASS | DEC L128 |  |
| 1.16 | margin: 21.6 V (24 V supply -10 %) - highest trip (pick) | 4.779 V | 4.78 V [s22_m216] (+/-10 mV) | -0.02 % (-761.7 uV) | PASS | DEC L130 |  |
| 1.17 | D1 SMBJ28CA does not conduct at 26.4 V (VBR min 31.1 V, quoted) | 26.4 V | claim: < 31.1 V |  | PASS | DEC L130; QUOTED |  |
| 1.18 | margin: lowest trip - 12.24 V (PN 3091 +2 %) | 1.74 V | 1.74 V [s22_m1224] (+/-10 mV) | +0.01 % (+130.7 uV) | PASS | DEC L132; PN3091 |  |
| 1.19 | margin: lowest release - 12.24 V | 516.2 mV | 510 mV [s22_relm1224] (+/-10 mV) | +1.22 % (+6.236 mV) | PASS | DEC L133 |  |
| 1.20 | VIN_SENSE at the highest trip: 16.82 V x R4/(R3+R4) | 3.033 V | 3.03 V [s22_vsense] (+/-1 % (+/-30.3 mV)) | +0.10 % (+3.115 mV) | PASS | DEC L138 |  |
| 1.21 | U11 loss at 16.82 V in, 0.2 A Mega ceiling (Vout 7.6 V, ground 20 mA) | 2.304 W | 2.3 W [s22_u11_p] (+/-1 % (+/-100 mW)) | +0.17 % (+3.948 mW) | PASS | DEC L140; LM2937 QUOTED |  |
| 1.22 | U8 start: 75 us + C2 x 6.5 V / 600 uA | 5.167 ms | 5 ms [s22_tdrv_lo] (+/-1 % (+/-1 ms)) | +3.33 % (+166.7 us) | PASS | LM74502 Eq. 1; DEC L141 |  |
| 1.23 | U8 start: 75 us + C2 x 6.5 V / 162 uA | 18.93 ms | 19 ms [s22_tdrv_hi] (+/-1 % (+/-1 ms)) | -0.35 % (-66.98 us) | PASS | LM74502 Eq. 1; DEC L141 |  |
| 1.24 | why not 100k: release min with R1 = 100k at 1 % | 11.41 V | 11.41 V [s22_a100_rel] (+/-1 % (+/-114.1 mV)) | +0.01 % (+996.8 uV) | PASS | DEC L143 |  |
| 1.25 | why not 100k: trip min with R1 = 100k at 1 % | 12.51 V | 12.5 V [s22_a100_trip] (+/-1 % (+/-125 mV)) | +0.05 % (+5.824 mV) | PASS | DEC L143 |  |
| 1.26 | 0.1 % parts (25 ppm/K taken): trip min | 14.28 V | 14.28 V [s22_a01_trip_lo] |  | INFO | DEC L143 | tempco of the 0.1 % parts not stated; 25 ppm/K taken here, and it reproduces the figure |
| 1.27 | 0.1 % parts (25 ppm/K taken): trip max | 16.46 V | 16.46 V [s22_a01_trip_hi] |  | INFO | DEC L143 | tempco of the 0.1 % parts not stated; 25 ppm/K taken here, and it reproduces the figure |
| 1.28 | 0.1 % parts (25 ppm/K taken): release min | 13.03 V | 13.03 V [s22_a01_rel] |  | INFO | DEC L143 | tempco of the 0.1 % parts not stated; 25 ppm/K taken here, and it reproduces the figure |
| 1.29 | rev 1 (100k/10k, 0.1 %, 25 ppm/K taken): trip min | 12.77 V | 12.77 V [s22_r1_trip_lo] |  | INFO | DEC L122 | tempco of the 0.1 % parts not stated; 25 ppm/K taken here, and it reproduces the figure |
| 1.30 | rev 1: trip max | 14.72 V | 14.72 V [s22_r1_trip_hi] |  | INFO | DEC L122 | tempco of the 0.1 % parts not stated; 25 ppm/K taken here, and it reproduces the figure |
| 1.31 | rev 1: release min | 11.65 V | 11.65 V [s22_r1_rel] |  | INFO | DEC L122 | tempco of the 0.1 % parts not stated; 25 ppm/K taken here, and it reproduces the figure |

- OV pin leakage is taken as flowing into the pin (it raises the input voltage needed to trip); the minimum trip uses the 12 nA minimum.

### 2. UV over-voltage cut-off window, load dump, hot plug (decisions.md 4.2): R6/R7

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 2.01 | trip min | 13.98 V | 13.98 V [s42_trip_min] (+/-1 % (+/-139.8 mV)) | +0.00 % (+130.7 uV) | PASS | LM74502 6.5; DEC L342-343 |  |
| 2.02 | trip typ | 15.38 V | 15.38 V [s42_trip_typ] (+/-1 % (+/-153.8 mV)) | +0.00 % (+650 uV) | PASS | LM74502 6.5; DEC L342-343 |  |
| 2.03 | trip max | 16.82 V | 16.82 V [s42_trip_max] (+/-1 % (+/-168.2 mV)) | +0.00 % (+761.7 uV) | PASS | LM74502 6.5; DEC L342-343 |  |
| 2.04 | release min | 12.76 V | 12.75 V [s42_rel_min] (+/-1 % (+/-127.5 mV)) | +0.05 % (+6.236 mV) | PASS | LM74502 6.5; DEC L342-343 |  |
| 2.05 | release typ | 14.06 V | 14.06 V [s42_rel_typ] (+/-1 % (+/-140.6 mV)) | +0.03 % (+4.55 mV) | PASS | LM74502 6.5; DEC L342-343 |  |
| 2.06 | release max | 15.42 V | 15.42 V [s42_rel_max] (+/-1 % (+/-154.2 mV)) | +0.01 % (+1.132 mV) | PASS | LM74502 6.5; DEC L342-343 |  |
| 2.07 | leakage term at trip max: 110 nA x R6 | 12.43 mV | 12 mV [s42_leak] (+/-1 % (+/-1 mV)) | +3.58 % (+430 uV) | PASS | DEC L342 |  |
| 2.08 | margin: lowest trip - 12.24 V | 1.74 V | 1.74 V [s42_m1224] (+/-10 mV) | +0.01 % (+130.7 uV) | PASS | DEC L348 |  |
| 2.09 | load dump energy: 1/2 x 1 uH x 8 A^2 (pick) | 32 uJ | 32 uJ [s42_ld_e] (+/-1 % (+/-1 uJ)) | +0.00 % (+0 J) | PASS | DEC L348 |  |
| 2.10 | load dump rise sqrt(2E/C) into 3000 uF (as the document models it) | 146.1 mV | 150 mV [s42_ld_dv] (+/-1 % (+/-10 mV)) | -2.63 % (-3.941 mV) | PASS | DEC L348 |  |
| 2.11 | trip margin left after the load dump | 1.594 V | 1.59 V [s42_ld_left] (+/-10 mV) | +0.26 % (+4.071 mV) | PASS | DEC L348 |  |
| 2.12 | margin: lowest release - 12.24 V | 516.2 mV | 510 mV [s42_relm] (+/-10 mV) | +1.22 % (+6.236 mV) | PASS | DEC L349 |  |
| 2.13 | margin: 21.6 V - highest trip | 4.779 V | 4.78 V [s42_m216] (+/-10 mV) | -0.02 % (-761.7 uV) | PASS | DEC L351 |  |
| 2.14 | with 115k: release min | 12.96 V | 12.96 V [s42_a115_rel] (+/-1 % (+/-129.6 mV)) | +0.02 % (+3.196 mV) | PASS | DEC L350 |  |
| 2.15 | with 115k: trip max | 17.09 V | 17.09 V [s42_a115_trip] (+/-1 % (+/-170.9 mV)) | +0.03 % (+4.881 mV) | PASS | DEC L350 |  |
| 2.16 | 0.1 % parts (25 ppm/K taken): slow-ramp peak = trip max | 16.46 V | 16.46 V [s42_a01_trip] |  | INFO | DEC L353 | tempco of 0.1 % parts not stated |
| 2.17 | U9 start: 75 us + C12 x 6.5 V / 600 uA | 5.167 ms | 5.2 ms [s42_tdrv_lo] (+/-1 % (+/-100 us)) | -0.64 % (-33.33 us) | PASS | LM74502 Eq. 1; DEC L354 |  |
| 2.18 | U9 start: 75 us + C12 x 6.5 V / 162 uA | 18.93 ms | 19 ms [s42_tdrv_hi] (+/-1 % (+/-1 ms)) | -0.35 % (-66.98 us) | PASS | LM74502 Eq. 1; DEC L354 |  |
| 2.19 | hot-plug ring peak, at most 2 x 12.24 V | 24.48 V | 24.5 V [s42_hot_pk] (+/-1 % (+/-245 mV)) | -0.08 % (-20 mV) | PASS | DEC L356 |  |
| 2.20 | hot-plug peak below D2's VBR min 31.1 V | 24.48 V | claim: < 31.1 V |  | PASS | DEC L356; QUOTED |  |
| 2.21 | cable ring frequency 1/(2 pi sqrt(1 uH x C11)) (pick) | 159.2 kHz | 159 kHz [s42_fring] (+/-1 % (+/-1.59 kHz)) | +0.10 % (+154.9 Hz) | PASS | DEC L358 |  |
| 2.22 | C13 filter time constant (R6 // R7) x C13 | 91.87 us | 92 us [s42_tau13] (+/-1 % (+/-1 us)) | -0.14 % (-130.1 ns) | PASS | DEC L358 |  |

- The load-dump line reproduces the document's own model (the 32 uJ charging 3 mF from 0 V). Charging capacitors already at 12.24 V gives only E/(C V) = 0.9 mV: the document's 0.15 V is a safe over-estimate.

### 3. FRIDGE over-voltage cut-off window (decisions.md 5.2): R12/R13

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 3.01 | k nominal 1 + R12/R13 | 26.5 x | 26.5 x [s52_knom] (+/-1 % (+/-0.265 x)) | +0.00 % (+0 x) | PASS | LM74502 6.5; DEC L665-666 |  |
| 3.02 | k lowest | 25.82 x | 25.82 x [s52_kmin] (+/-1 % (+/-0.2582 x)) | -0.00 % (-0.0003291 x) | PASS | LM74502 6.5; DEC L665-666 |  |
| 3.03 | k highest | 27.2 x | 27.2 x [s52_kmax] (+/-1 % (+/-0.272 x)) | -0.00 % (-7.805e-05 x) | PASS | LM74502 6.5; DEC L665-666 |  |
| 3.04 | trip min | 30.08 V | 30.08 V [s52_trip_min] (+/-1 % (+/-300.8 mV)) | +0.01 % (+4.1 mV) | PASS | LM74502 6.5; DEC L665-666 |  |
| 3.05 | trip typ | 33.14 V | 33.12 V [s52_trip_typ] (+/-1 % (+/-331.2 mV)) | +0.05 % (+17.75 mV) | PASS | LM74502 6.5; DEC L665-666 |  |
| 3.06 | trip max | 36.28 V | 36.28 V [s52_trip_max] (+/-1 % (+/-362.8 mV)) | +0.01 % (+3.259 mV) | PASS | LM74502 6.5; DEC L665-666 |  |
| 3.07 | release min | 27.45 V | 27.45 V [s52_rel_min] (+/-1 % (+/-274.5 mV)) | +0.00 % (+391.9 uV) | PASS | LM74502 6.5; DEC L665-666 |  |
| 3.08 | release typ | 30.3 V | 30.29 V [s52_rel_typ] (+/-1 % (+/-302.9 mV)) | +0.04 % (+12.25 mV) | PASS | LM74502 6.5; DEC L665-666 |  |
| 3.09 | release max | 33.26 V | 33.26 V [s52_rel_max] (+/-1 % (+/-332.6 mV)) | +0.01 % (+4.289 mV) | PASS | LM74502 6.5; DEC L665-666 |  |
| 3.10 | margin: lowest trip - 26.4 V (24 V +10 %) (pick) | 3.684 V | 3.68 V [s52_m264] (+/-10 mV) | +0.11 % (+4.1 mV) | PASS | DEC L668 |  |
| 3.11 | margin: lowest release - 26.4 V | 1.05 V | 1.05 V [s52_relm] (+/-10 mV) | +0.04 % (+391.9 uV) | PASS | DEC L669 |  |
| 3.12 | with 243k at 1 %: release min | 26.21 V | 26.21 V [s52_a243_rel] (+/-1 % (+/-262.1 mV)) | -0.01 % (-1.368 mV) | PASS | DEC L667 |  |
| 3.13 | LM74502's own spread: trip max / release min = 1.333 / 1.063 | 1.254 x | 1.254 x [s52_ratio] (+/-1 % (+/-0.01254 x)) | -0.00 % (-1.881e-06 x) | PASS | DEC L672 |  |
| 3.14 | release held at 26.4 V forces trip max >= 26.4 x that ratio | 33.11 V | 33.1 V [s52_trip_floor] (+/-1 % (+/-331 mV)) | +0.02 % (+5.55 mV) | PASS | DEC L672 |  |
| 3.15 | so the trip max is above D3's VBR min 31.1 V (why 0.1 % cannot help) | 33.11 V | claim: > 31.1 V |  | PASS | DEC L672; QUOTED |  |
| 3.16 | 0.1 % parts (25 ppm/K taken): trip max | 35.48 V | 35.48 V [s52_a01_max] |  | INFO | DEC L673 | tempco of 0.1 % parts not stated |
| 3.17 | rev 1 (243k, 0.1 %, 25 ppm/K taken): trip min | 29.37 V | 29.37 V [s52_r1_trip_lo] |  | INFO | DEC L667 |  |
| 3.18 | rev 1: trip max | 33.87 V | 33.87 V [s52_r1_trip_hi] |  | INFO | DEC L667 |  |
| 3.19 | rev 1: release min | 26.8 V | 26.8 V [s52_r1_rel] |  | INFO | DEC L667 |  |

### 4. Inrush at first plug-in, ramp time, dv/dt bleed (decisions.md 2.1, 4.2, 4.4, 5.1, 13)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 4.01 | SETUP C_OUT = C4 + C5 + C7 + C34 + C35 + Mega 47 uF (pick) | 214 uF | 214 uF [s21_cout] (+/-1 % (+/-2.14 uF)) | +0.00 % (+0 F) | PASS | DEC L102 |  |
| 4.02 | SETUP Cdvdt for 0.5 A: 60 uA x 190 uF / 0.5 A (Eq. 2) | 22.8 nF | 23 nF [s21_cdvdt] (+/-1 % (+/-1 nF)) | -0.87 % (-200 pF) | PASS | LM74502 Eq. 2; DEC L103 |  |
| 4.03 | SETUP inrush typ: I_GATE 60 uA x C_OUT / C32 | 583.6 mA | 580 mA [s21_inr_typ] (+/-1 % (+/-10 mA)) | +0.63 % (+3.636 mA) | PASS | LM74502 Eq. 2; DEC L104 |  |
| 4.04 | SETUP inrush max: I_GATE 77 uA | 749 mA | 750 mA [s21_inr_max] (+/-1 % (+/-10 mA)) | -0.13 % (-1 mA) | PASS | DEC L104 |  |
| 4.05 | SETUP inrush at I_GATE min 40 uA | 389.1 mA | - |  | INFO | LM74502 6.5 |  |
| 4.06 | SETUP ramp at 9.45 V: V x C32 / 60 uA | 3.465 ms | 3.5 ms [s21_ramp945] (+/-1 % (+/-100 us)) | -1.00 % (-35 us) | PASS | DEC L104 |  |
| 4.07 | SETUP ramp at 12.24 V | 4.488 ms | 4.5 ms [s21_ramp1224] (+/-1 % (+/-100 us)) | -0.27 % (-12 us) | PASS | DEC L104 |  |
| 4.08 | C32 bleed R38 x C32 | 220 ms | 220 ms [s21_tau38] (+/-1 % (+/-10 ms)) | +0.00 % (+0 s) | PASS | DEC L100 |  |
| 4.09 | VCAP rule: 10 x two NTMFS gates (Ciss 3.6 nF, quoted) | 72 nF | 72 nF [s21_vcap_need] (+/-1 % (+/-1 nF)) | +0.00 % (+0 F) | PASS | LM74502 9.2.2.4; DEC L106 |  |
| 4.10 | C2 0.47 uF meets the VCAP rule | 470 nF | claim: >= 72 nF |  | PASS | DEC L106 |  |
| 4.11 | Q1 energy on a plug-in: 1/2 x C_OUT x 12.24^2 | 16.03 mJ | 16 mJ [s44_e_q1] (+/-1 % (+/-1 mJ)) | +0.19 % (+30.48 uJ) | PASS | DEC L493 |  |
| 4.12 | UV C14 for 0.82 A: 60 uA x 3000 uF / 0.82 A | 219.5 nF | 220 nF [s42_c14] (+/-1 % (+/-2.2 nF)) | -0.22 % (-487.8 pF) | PASS | DEC L360 |  |
| 4.13 | UV inrush typ | 818.2 mA | 820 mA [s42_inr_typ] (+/-1 % (+/-10 mA)) | -0.22 % (-1.818 mA) | PASS | DEC L361 |  |
| 4.14 | UV inrush max (77 uA) | 1.05 A | 1.05 A [s42_inr_max] (+/-1 % (+/-10.5 mA)) | +0.00 % (+0 A) | PASS | DEC L364 |  |
| 4.15 | UV ramp 12.24 V x C14 / 60 uA | 44.88 ms | 45 ms [s42_ramp] (+/-1 % (+/-1 ms)) | -0.27 % (-120 us) | PASS | DEC L361 |  |
| 4.16 | UV charging energy 1/2 x 3 mF x 12.24^2 (Q3) | 224.7 mJ | 220 mJ [s42_e] (+/-1 % (+/-10 mJ)) | +2.15 % (+4.726 mJ) | PASS | DEC L362 |  |
| 4.17 | Q3 average over the ramp | 5.007 W | 5 W [s42_pavg] (+/-1 % (+/-1 W)) | +0.15 % (+7.273 mW) | PASS | DEC L362 |  |
| 4.18 | Q3 peak at the start of the ramp: 12.24 V x inrush typ | 10.01 W | 10 W [s42_ppk] (+/-1 % (+/-1 W)) | +0.15 % (+14.55 mW) | PASS | DEC L363 |  |
| 4.19 | Q3 peak at I_GATE 77 uA | 12.85 W | 12.9 W [s42_ppk77] (+/-1 % (+/-129 mW)) | -0.37 % (-48 mW) | PASS | DEC L363 |  |
| 4.20 | Q3 DC limit at Tc 25 C: (175 - 25) / RthJC 1.3 (quoted) | 115.4 W | 115 W [s42_pdc] (+/-1 % (+/-1.15 W)) | +0.33 % (+384.6 mW) | PASS | DEC L363; QUOTED |  |
| 4.21 | Q3 rise over case: peak x ZthJC(45 ms) 1.1 C/W (quoted) | 11.02 C | 11 C [s42_dtj] (+/-1 C) | +0.15 % (+0.016 C) | PASS | DEC L363; QUOTED |  |
| 4.22 | UV dv/dt bleed R39 x C14 | 2.2 s | 2.2 s [s13_rc_uv] (+/-1 % (+/-100 ms)) | +0.00 % (+0 s) | PASS | DEC L1193 |  |
| 4.23 | re-plug window: about 3 x R39 C14 | 6.6 s | 7 s [s42_replug_win] (+/-20 % (+/-1.4 s)) | -5.71 % (-400 ms) | PASS | DEC L365 |  |
| 4.24 | bound: all 0.22 J in Q3 within 250 us | 898.9 W | 899 W [s42_bound] (+/-1 % (+/-8.99 W)) | -0.01 % (-94.4 mW) | PASS | DEC L370 |  |
| 4.25 | Fig. 11 500 us line: 66 A x 13 V (quoted reading) | 858 W | 860 W [s42_fig11] (+/-20 % (+/-172 W)) | -0.23 % (-2 W) | PASS | DEC L368; QUOTED |  |
| 4.26 | F2 I2t on a UV re-plug: V^2 C / (2 R), R = 2 x 42 mOhm (pick) | 2.675 A2s | 2.7 A2s [s13_i2t] (+/-1 % (+/-0.1 A2s)) | -0.91 % (-0.02469 A2s) | PASS | DEC L1193 |  |
| 4.27 | that I2t is under the 7.5 A part's 60 A2s | 2.675 A2s | claim: < 60 A2s |  | PASS | ATO; DEC L1193 |  |
| 4.28 | FRIDGE C_OUT = C22 + C23 | 221 uF | 221 uF [s51_cout] (+/-1 % (+/-2.21 uF)) | +0.00 % (+0 F) | PASS | DEC L649 |  |
| 4.29 | FRIDGE inrush typ 60 uA x C_OUT / C33 | 401.8 mA | 400 mA [s51_inr_typ] (+/-1 % (+/-10 mA)) | +0.45 % (+1.818 mA) | PASS | DEC L649 |  |
| 4.30 | FRIDGE inrush max (77 uA) | 515.7 mA | 520 mA [s51_inr_max] (+/-1 % (+/-10 mA)) | -0.83 % (-4.333 mA) | PASS | DEC L649 |  |
| 4.31 | FRIDGE ramp 26.4 V x C33 / 60 uA (5.1 says 15 ms) | 14.52 ms | 15 ms [s51_ramp] (+/-1 % (+/-1 ms)) | -3.20 % (-480 us) | PASS | DEC L649 |  |
| 4.32 | FRIDGE ramp (4.4 says 14.5 ms) | 14.52 ms | 14.5 ms [s44_ramp_fr] (+/-1 % (+/-145 us)) | +0.14 % (+20 us) | PASS | DEC L493 |  |
| 4.33 | Q6 energy 1/2 x 221 uF x 26.4^2 | 77.01 mJ | 77 mJ [s44_e_q6] (+/-1 % (+/-1 mJ)) | +0.02 % (+14.08 uJ) | PASS | DEC L493 |  |
| 4.34 | Q6 average over the ramp | 5.304 W | 5.3 W [s44_pavg_q6] (+/-1 % (+/-100 mW)) | +0.08 % (+4 mW) | PASS | DEC L493 |  |
| 4.35 | Fig. 11 10 ms line: about 9 A x 13 V (quoted reading) | 117 W | 120 W [s44_fig11_10ms] (+/-20 % (+/-24 W)) | -2.50 % (-3 W) | PASS | DEC L493; QUOTED |  |
| 4.36 | re-plug: 77 mJ in 100 us | 770.1 W | 770 W [s44_770] (+/-20 % (+/-154 W)) | +0.02 % (+140.8 mW) | PASS | DEC L494 |  |
| 4.37 | FRIDGE dv/dt bleed R41 x C33 | 330 ms | 330 ms [s13_rc_fr] (+/-1 % (+/-10 ms)) | +0.00 % (+0 s) | PASS | DEC L1193 |  |
| 4.38 | SETUP dv/dt bleed (13 restates 0.22 s) | 220 ms | 220 ms [s13_rc_setup] (+/-1 % (+/-10 ms)) | +0.00 % (+0 s) | PASS | DEC L1193 |  |
| 4.39 | Q3 re-plug rise over case, 89 mJ in 0.45 ms x ZthJC 0.17 C/W (quoted) | 33.62 C | 34 C [s42_dtj_replug] |  | INFO | DEC L369; QUOTED | the 40-89 mJ re-plug figures themselves come from a transient model this file does not rebuild |

### 5. SETUP feed: VIN_PROT, VIN_MEGA, U11 heat, the Mega's regulator (decisions.md 2.3)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 5.01 | adapter cable drop 0.04 ohm x 1.78 A (pick) | 71.2 mV | 70 mV [s23_d_cable] (+/-1 % (+/-10 mV)) | +1.71 % (+1.2 mV) | PASS | DEC L154 |  |
| 5.02 | J1 contact drop 30 mOhm x 1.78 A | 53.4 mV | 50 mV [s23_d_j1] (+/-1 % (+/-10 mV)) | +6.80 % (+3.4 mV) | PASS | DEC L155; QUOTED |  |
| 5.03 | F1 drop R1max 0.08 ohm x 1.78 A | 142.4 mV | 140 mV [s23_d_f1] (+/-1 % (+/-10 mV)) | +1.71 % (+2.4 mV) | PASS | MFR; DEC L156 |  |
| 5.04 | Q1 + Q2 drop 2 x 2.4 mOhm x 1.2 x 1.78 A (pick) | 10.25 mV | 10 mV [s23_d_fets] (+/-1 % (+/-10 mV)) | +2.53 % (+252.8 uV) | PASS | DEC L157 |  |
| 5.05 | VIN_PROT, solved with the load budget at the same voltage | 8.273 V | 8.27 V [s23_vin_prot] (+/-1 % (+/-82.7 mV)) | +0.03 % (+2.793 mV) | PASS | DEC L158 |  |
| 5.06 | current drawn at that VIN_PROT | 1.78 A | 1.78 A [I_SETUP] |  | INFO | this file |  |
| 5.07 | margin over the OKI's 7 V minimum | 1.273 V | 1.27 V [s23_m7] (+/-10 mV) | +0.22 % (+2.793 mV) | PASS | OKI; DEC L160 |  |
| 5.08 | U11 dropout at 0.2 A, straight line between 0.25 V @ 50 mA and 1.0 V @ 500 mA (pick) | 500 mV | 500 mV [s23_drop02] (+/-1 % (+/-10 mV)) | +0.00 % (+0 V) | PASS | DEC L163; LM2937 QUOTED |  |
| 5.09 | D7 1N5819 VF at 0.2 A, log line between 0.34 V @ 0.1 A and 0.60 V @ 1 A | 418.3 mV | 420 mV [s23_d7_02] (+/-2 % (+/-10 mV)) | -0.41 % (-1.732 mV) | PASS | 1N5819; DEC L164 |  |
| 5.10 | VIN_MEGA (a) U11 regulating: 7.6 V - D7 | 7.182 V | 7.18 V [s23_a] (+/-1 % (+/-71.8 mV)) | +0.02 % (+1.732 mV) | PASS | DEC L165 |  |
| 5.11 | VIN_MEGA (b) U11 in dropout: VIN_PROT - dropout - D7 | 7.355 V | 7.36 V [s23_b] (+/-1 % (+/-73.6 mV)) | -0.07 % (-5.475 mV) | PASS | DEC L166 |  |
| 5.12 | (b) above (a), so U11 still regulates | 7.355 V | claim: > 7.182 V |  | PASS | DEC L166 |  |
| 5.13 | VIN_MEGA min - 7.0 V | 181.7 mV | 180 mV [s23_ma] (+/-10 mV) | +0.96 % (+1.732 mV) | PASS | DEC L166; FACTS s5 |  |
| 5.14 | VIN_MEGA min - 6.6 V USB switch-over | 581.7 mV | 580 mV [s23_musb] (+/-10 mV) | +0.30 % (+1.732 mV) | PASS | DEC L166; FACTS s5 |  |
| 5.15 | dropout U11 may have at 0.2 A and still regulate: VIN_PROT - 7.6 V | 672.8 mV | 670 mV [s23_droplim] (+/-10 mV) | +0.42 % (+2.793 mV) | PASS | DEC L167 |  |
| 5.16 | VIN_MEGA if the 1.0 V full-load dropout applied at 0.2 A | 6.855 V | 6.85 V [s23_full] (+/-1 % (+/-68.5 mV)) | +0.07 % (+4.525 mV) | PASS | DEC L167 |  |
| 5.17 | U11 dropout bound at 0.1 A (same line) | 333.3 mV | 330 mV [s23_drop01] (+/-1 % (+/-10 mV)) | +1.01 % (+3.333 mV) | PASS | DEC L167 |  |
| 5.18 | VIN_MEGA max: 8.4 V - 0.2 V (D7 at light load, not stated) (pick) | 8.2 V | 8.2 V [s23_vmega_max] (+/-1 % (+/-100 mV)) | +0.00 % (+0 V) | PASS | DEC L170 |  |
| 5.19 | Mega LD1117 rise at 8.2 V and 0.1 A: (VIN - 5) I x 110 C/W | 35.2 C | 35 C [s23_mr_rise01] (+/-1 C) | +0.57 % (+0.2 C) | PASS | LD1117; DEC L173-174 |  |
| 5.20 | Mega LD1117 at 0.1 A in 50 C air | 85.2 C | 85 C [s23_mr50] (+/-1 C) | +0.24 % (+0.2 C) | PASS | DEC L173-174 |  |
| 5.21 | Mega LD1117 at 0.1 A in 60 C air | 95.2 C | 95 C [s23_mr60] (+/-1 C) | +0.21 % (+0.2 C) | PASS | DEC L173-174 |  |
| 5.22 | Mega LD1117 rise at 8.2 V and 0.2 A: (VIN - 5) I x 110 C/W | 70.4 C | 70 C [s23_mr_rise02] (+/-1 C) | +0.57 % (+0.4 C) | PASS | LD1117; DEC L173-174 |  |
| 5.23 | Mega LD1117 at 0.2 A in 50 C air | 120.4 C | 120 C [s23_mr50_02] (+/-1 C) | +0.33 % (+0.4 C) | PASS | DEC L173-174 |  |
| 5.24 | Mega LD1117 at 0.2 A in 60 C air | 130.4 C | 130 C [s23_mr60_02] (+/-1 C) | +0.31 % (+0.4 C) | PASS | DEC L173-174 |  |
| 5.25 | U11 output: Mega 0.2 A + U7 5 mA + R42 at 8.4 V | 213.4 mA | 214 mA [s23_iout] (+/-1 % (+/-2.14 mA)) | -0.28 % (-600 uA) | PASS | DEC L177 |  |
| 5.26 | U11 loss, 9.45 V in, 0.2 A, ground 30 mA: (Vin - 7.6 V) Iout + Vin Ignd (pick) | 678.3 mW | 680 mW [s23_p945] (+/-1 % (+/-10 mW)) | -0.25 % (-1.71 mW) | PASS | DEC L179-184 |  |
| 5.27 | U11 Tj, 9.45 V in, 0.2 A, ground 30 mA, 50 C air, 50 C/W (pick) | 83.91 C | 84 C [s23_t945_50] (+/-1 C) | -0.10 % (-0.0855 C) | PASS | DEC L179-184 |  |
| 5.28 | U11 Tj, 9.45 V in, 0.2 A, ground 30 mA, 60 C air (pick) | 93.91 C | 94 C [s23_t945_60] (+/-1 C) | -0.09 % (-0.0855 C) | PASS | DEC L179-184 |  |
| 5.29 | U11 loss, 12.24 V in, 0.2 A, ground 20 mA: (Vin - 7.6 V) Iout + Vin Ignd (pick) | 1.235 W | 1.24 W [s23_p1224] (+/-1 % (+/-12.4 mW)) | -0.41 % (-5.024 mW) | PASS | DEC L179-184 |  |
| 5.30 | U11 Tj, 12.24 V in, 0.2 A, ground 20 mA, 50 C air, 50 C/W (pick) | 111.7 C | 112 C [s23_t1224_50] (+/-1 C) | -0.22 % (-0.2512 C) | PASS | DEC L179-184 |  |
| 5.31 | U11 Tj, 12.24 V in, 0.2 A, ground 20 mA, 60 C air (pick) | 121.7 C | 122 C [s23_t1224_60] (+/-1 C) | -0.21 % (-0.2512 C) | PASS | DEC L179-184 |  |
| 5.32 | U11 loss, 12.24 V in, 0.1 A, ground 20 mA: (Vin - 7.6 V) Iout + Vin Ignd (pick) | 771 mW | 770 mW [s23_p1224b] (+/-1 % (+/-10 mW)) | +0.13 % (+976 uW) | PASS | DEC L179-184 |  |
| 5.33 | U11 Tj, 12.24 V in, 0.1 A, ground 20 mA, 50 C air, 50 C/W (pick) | 88.55 C | 89 C [s23_t1224b_50] (+/-1 C) | -0.51 % (-0.4512 C) | PASS | DEC L179-184 |  |
| 5.34 | U11 Tj, 12.24 V in, 0.1 A, ground 20 mA, 60 C air (pick) | 98.55 C | 99 C [s23_t1224b_60] (+/-1 C) | -0.46 % (-0.4512 C) | PASS | DEC L179-184 |  |
| 5.35 | U11 loss, 16.82 V in, 0.1 A, ground 20 mA: (Vin - 7.6 V) Iout + Vin Ignd (pick) | 1.382 W | 1.39 W [s23_p1682] (+/-1 % (+/-13.9 mW)) | -0.58 % (-8.052 mW) | PASS | DEC L179-184 |  |
| 5.36 | U11 Tj, 16.82 V in, 0.1 A, ground 20 mA, 50 C air, 50 C/W (pick) | 119.1 C | 119 C [s23_t1682_50] (+/-1 C) | +0.08 % (+0.0974 C) | PASS | DEC L179-184 |  |
| 5.37 | U11 Tj, 16.82 V in, 0.1 A, ground 20 mA, 60 C air (pick) | 129.1 C | 129 C [s23_t1682_60] (+/-1 C) | +0.08 % (+0.0974 C) | PASS | DEC L179-184 |  |
| 5.38 | 2.2 repeats: U11 at 12.24 V in 50 C air | 111.7 C | 112 C [s22_u11_50] (+/-1 C) | -0.22 % (-0.2512 C) | PASS | DEC L134 | cited figure 112 C [s23_t1224_50]: same |
| 5.39 | backup LM2940: dropout at 0.2 A, straight line 0.2 V @ 0.1 A to 1 V @ 1 A | 288.9 mV | 290 mV [s23_lm40_drop] (+/-1 % (+/-10 mV)) | -0.38 % (-1.111 mV) | PASS | DEC L199; LM2940 QUOTED |  |
| 5.40 | backup LM2940: VIN_MEGA in dropout | 7.566 V | 7.56 V [s23_lm40_vmega] (+/-1 % (+/-75.6 mV)) | +0.07 % (+5.636 mV) | PASS | DEC L199 |  |
| 5.41 | backup LM2940 loss at 12.24 V, 0.214 A, ground 30 mA, Vout at its 7.6 V minimum (as the main table) | 1.357 W | 1.36 W [s23_lm40_p] (+/-1 % (+/-13.6 mW)) | -0.19 % (-2.624 mW) | PASS | DEC L201 | the document computes this row with Vout = 8 V, the main table with 7.6 V |
| 5.42 | backup LM2940 Tj in 60 C air, 50 C/W | 127.9 C | 128 C [s23_lm40_tj] (+/-1 C) | -0.10 % (-0.1312 C) | PASS | DEC L201 |  |
| 5.43 | backup LM2940 loss with Vout = 8.0 V (the document's own choice for this row) | 1.272 W | - |  | INFO | DEC L201 |  |

### 6. Reverse plug and back-feed: D7 leakage, R42, V8_REG (decisions.md 2.4)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 6.01 | D7 reverse leakage at 60 C, log line between 1 mA @ 25 C and 10 mA @ 100 C | 2.929 mA | 2.9 mA [s24_leak60] (+/-2 % (+/-100 uA)) | +0.99 % (+28.64 uA) | PASS | 1N5819; DEC L213 |  |
| 6.02 | V8_REG = leakage x R42 | 2.929 V | 2.9 V [s24_v8] (+/-2 % (+/-100 mV)) | +0.99 % (+28.64 mV) | PASS | DEC L214 |  |
| 6.03 | V8_REG under U7's lowest start threshold 3.7 V | 2.929 V | claim: < 3.7 V |  | PASS | UCC27524A 5.5; DEC L214 |  |
| 6.04 | V8_REG with R42 at +1 % still under 3.7 V | 2.958 V | claim: < 3.7 V |  | PASS | UCC27524A 5.5 |  |
| 6.05 | D7 reverse with SETUP on: 23.3 V - 7.6 V | 15.7 V | 15.7 V [s24_rev_on] (+/-1 % (+/-157 mV)) | +0.00 % (+0 V) | PASS | DEC L212 |  |
| 6.06 | D7 reverse with SETUP off, 23.3 V, under its 40 V rating | 23.3 V | claim: < 40 V |  | PASS | 1N5819 |  |
| 6.07 | R42 current at 8.4 V | 8.4 mA | 8.4 mA [s21_r42_i] (+/-1 % (+/-100 uA)) | +0.00 % (+0 A) | PASS | DEC L85 |  |
| 6.08 | R42 power at 8.4 V | 70.56 mW | 71 mW [s21_r42_p] (+/-1 % (+/-1 mW)) | -0.62 % (-440 uW) | PASS | DEC L85 |  |
| 6.09 | reversed SETUP: U8 reverse leakage, maximum | 150 uA | 150 uA [s11_r2_leak] (+/-1 % (+/-1.5 uA)) | +0.00 % (+0 A) | PASS | LM74502 6.5; DEC L1107 |  |

### 7. 5 V rails and the VIN_PROT budget (decisions.md 3.1, 3.2, 3.4, 4.4)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 7.01 | rings: 21 WS2812B x 60 mA | 1.26 A | 1.26 A [s32_rings] (+/-1 % (+/-12.6 mA)) | +0.00 % (+0 A) | PASS | DEC L242 |  |
| 7.02 | U3 output | 1.263 A | 1.263 A [s32_u3] (+/-1 % (+/-12.63 mA)) | +0.00 % (+0 A) | PASS | DEC L244 |  |
| 7.03 | U3 share of 1.5 A | 84.2 % | 84 % [s32_u3pct] (+/-1 % (+/-1 %)) | +0.24 % (+0.2 %) | PASS | DEC L244 |  |
| 7.04 | U5 share of 1.5 A | 66.67 % | 67 % [s32_u5pct] (+/-1 % (+/-1 %)) | -0.50 % (-0.3333 %) | PASS | DEC L246 |  |
| 7.05 | sound board at 1.35 W into 8 ohm: 1.35 / 0.85 (pick) | 1.588 W | 1.6 W [s32_sfx_w] (+/-1 % (+/-100 mW)) | -0.74 % (-11.76 mW) | PASS | DEC L245 |  |
| 7.06 | U3 input current: 1.263 A x 5 V / (0.89 x 8.27 V) | 858 mA | 858 mA [s32_in_u3] (+/-1 % (+/-8.58 mA)) | -0.00 % (-18.67 uA) | PASS | DEC L252 |  |
| 7.07 | U5 input current | 679.3 mA | 679 mA [s32_in_u5] (+/-1 % (+/-6.79 mA)) | +0.05 % (+320.1 uA) | PASS | DEC L253 |  |
| 7.08 | U7 in that budget: 1 mA + (92 + 42) nC x 25 kHz | 4.345 mA | 4 mA [s32_u7] (+/-1 % (+/-1 mA)) | +8.64 % (+345.5 uA) | PASS | DEC L254 |  |
| 7.09 | U11 input: Mega 0.2 + U7 + R42 + ground 30 mA | 242.7 mA | 243 mA [s32_in_u11] (+/-1 % (+/-2.43 mA)) | -0.10 % (-254.5 uA) | PASS | DEC L254 |  |
| 7.10 | U8's OV divider at 9 V: 9 / (R1 + R2) | 73.17 uA | 73 uA [s32_ov_div] (+/-1 % (+/-1 uA)) | +0.23 % (+170.7 nA) | PASS | DEC L255 |  |
| 7.11 | VIN_SENSE divider at 8.27 V | 67.79 uA | 68 uA [s32_sense] (+/-1 % (+/-1 uA)) | -0.31 % (-213.1 nA) | PASS | DEC L255 |  |
| 7.12 | U8 IQ + both dividers | 186 uA | 200 uA [s32_misc] (+/-1 % (+/-100 uA)) | -7.02 % (-14.04 uA) | PASS | DEC L255 |  |
| 7.13 | total from VIN_PROT | 1.78 A | 1.78 A [s32_total] (+/-1 % (+/-17.8 mA)) | +0.01 % (+232.9 uA) | PASS | DEC L256 |  |
| 7.14 | against the adapter's 2.0 A | 89.01 % | 89 % [s32_adapt_pct] (+/-1 % (+/-1 %)) | +0.01 % (+0.01164 %) | PASS | DEC L258 |  |
| 7.15 | against F1's hold at 60 C (MF-R300 2.04 A) | 87.27 % | 87 % [s32_f1_pct] (+/-1 % (+/-1 %)) | +0.31 % (+0.2663 %) | PASS | MFR; DEC L259 |  |
| 7.16 | typical total (0.22 A rings, 0.4 A sound, 0.1 A Mega) | 521.2 mA | 500 mA [s32_typ] (+/-20 % (+/-100 mA)) | +4.24 % (+21.18 mA) | PASS | DEC L260 |  |
| 7.17 | its U3 term | 149.5 mA | 140 mA [s32_typ_u3] |  | INFO | DEC L260 | the document writes 0.14 |
| 7.18 | adapter overload low end 110 % x 2 A | 2.2 A | 2.2 A [s32_ovl_lo] (+/-1 % (+/-100 mA)) | +0.00 % (+0 A) | PASS | GST18A; DEC L265 |  |
| 7.19 | adapter overload high end 150 % x 2 A | 3 A | 3 A [s32_ovl_hi] (+/-1 % (+/-100 mA)) | +0.00 % (+0 A) | PASS | GST18A; DEC L265 |  |
| 7.20 | one regulator for both: 1.263 + 1.0 A | 2.263 A | 2.26 A [s32_onereg] (+/-1 % (+/-22.6 mA)) | +0.13 % (+3 mA) | PASS | DEC L267 |  |
| 7.21 | +5V_SFX after a 1 A spike: 4.8 V - 0.2 V | 4.6 V | 4.6 V [s32_dip] (+/-1 % (+/-100 mV)) | +0.00 % (+0 V) | PASS | DEC L271; OKI load step (QUOTED) |  |
| 7.22 | LED1 current (5 - 2.0) / R5 | 3 mA | 3 mA [s31_r5_i] (+/-1 % (+/-1 mA)) | +0.00 % (+0 A) | PASS | DEC L233 |  |
| 7.23 | NTMFS Qg at 8 V, straight line 24 nC @ 4.5 V to 52 nC @ 10 V (quoted) | 41.82 nC | 42 nC [s44_qg8] (+/-1 % (+/-1 nC)) | -0.43 % (-181.8 pC) | PASS | DEC L435; QUOTED |  |
| 7.24 | U7 supply, rev 3: 1 mA + (42 + 42) nC x 25 kHz | 3.091 mA | 3.1 mA [s44_u7_r3] (+/-1 % (+/-100 uA)) | -0.29 % (-9.091 uA) | PASS | DEC L435 |  |
| 7.25 | U7 supply, rev 2: 1 mA + (92 + 42) nC x 25 kHz | 4.345 mA | 4.3 mA [s44_u7_r2] (+/-1 % (+/-100 uA)) | +1.06 % (+45.45 uA) | PASS | DEC L435 |  |
| 7.26 | both under the 5 mA bound kept in U11's load | 4.345 mA | claim: <= 5 mA |  | PASS | DEC L435 |  |
| 7.27 | +5V_MEGA: U6 ICC (0.04 mA taken) + 2 x delta ICC 1.5 mA | 3.04 mA | 3 mA [s34_u6] (+/-1 % (+/-100 uA)) | +1.33 % (+40 uA) | PASS | AHCT125; DEC L292 |  |
| 7.28 | +5V_MEGA: four 10k pull-ups pressed | 2 mA | 2 mA [s34_pu] (+/-1 % (+/-100 uA)) | +0.00 % (+0 A) | PASS | DEC L293 |  |
| 7.29 | R17 + R18 at 5 V | 454.5 uA | 450 uA [s34_pd_pair] (+/-1 % (+/-10 uA)) | +1.01 % (+4.545 uA) | PASS | DEC L294 |  |
| 7.30 | +5V_MEGA: pull-downs R21-R23 + two R17/R18-type pairs | 2.409 mA | 2.4 mA [s34_pd] (+/-1 % (+/-100 uA)) | +0.38 % (+9.091 uA) | PASS | DEC L294 |  |
| 7.31 | +5V_MEGA total | 7.449 mA | 7.4 mA [s34_total] (+/-1 % (+/-100 uA)) | +0.66 % (+49.09 uA) | PASS | DEC L295 |  |

- U6 ICC from the sheet is at most 20 uA (2 x 20 uA = 40 uA for the pair of figures); the document's 0.04 mA is above it, which is safe.

### 8. Fuses, let-through bands, connector heat (decisions.md 4.3, 4.5, 5.2, 5.3)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 8.01 | ATOF 7.5 A allowed load at 50 C: straight line in Littelfuse's table (quoted) (pick) | 6.333 A | 6.33 A [s43_d75_50] (+/-2 % (+/-126.6 mA)) | +0.05 % (+3.333 mA) | PASS | DEC L383-384; ATOF QUOTED |  |
| 8.02 | ATOF 7.5 A allowed load at 60 C: straight line in Littelfuse's table (quoted) (pick) | 6.111 A | 6.11 A [s43_d75_60] (+/-2 % (+/-122.2 mA)) | +0.02 % (+1.111 mA) | PASS | DEC L383-384; ATOF QUOTED |  |
| 8.03 | ATOF 10 A allowed load at 50 C: straight line in Littelfuse's table (quoted) (pick) | 8.667 A | 8.67 A [s43_d10_50] (+/-2 % (+/-173.4 mA)) | -0.04 % (-3.333 mA) | PASS | DEC L383-384; ATOF QUOTED |  |
| 8.04 | ATOF 10 A allowed load at 60 C: straight line in Littelfuse's table (quoted) (pick) | 8.222 A | 8.22 A [s43_d10_60] (+/-2 % (+/-164.4 mA)) | +0.03 % (+2.222 mA) | PASS | DEC L383-384; ATOF QUOTED |  |
| 8.05 | 7.5 A part holds the 6.0 A reel at 60 C | 6 A | claim: <= 6.111 A |  | PASS | DEC L387 |  |
| 8.06 | F2 7.5 A drop at 6 A: 10.91 mOhm x 36 | 392.8 mW | 390 mW [s43_drop75_6] (+/-1 % (+/-10 mW)) | +0.71 % (+2.76 mW) | PASS | ATO; DEC L390 |  |
| 8.07 | F2 10 A drop at 6 A: 7.70 mOhm x 36 | 277.2 mW | 280 mW [s43_drop10_6] (+/-1 % (+/-10 mW)) | -1.00 % (-2.8 mW) | PASS | ATO; DEC L390 |  |
| 8.08 | F2 10 A drop at 13.5 A | 1.403 W | 1.4 W [s43_drop10_135] (+/-1 % (+/-14 mW)) | +0.24 % (+3.325 mW) | PASS | ATO; DEC L390 |  |
| 8.09 | F2 7.5 A at 8 A | 698.2 mW | 700 mW [s45_f2_8_75] (+/-1 % (+/-10 mW)) | -0.25 % (-1.76 mW) | PASS | ATO; DEC L556 |  |
| 8.10 | F2 10 A at 8 A | 492.8 mW | 490 mW [s45_f2_8_10] (+/-1 % (+/-10 mW)) | +0.57 % (+2.8 mW) | PASS | ATO; DEC L556 |  |
| 8.11 | 7.5 A part: 110 % (holds at least 100 h) | 8.25 A | 8.25 A [s43_75_hold] (+/-1 % (+/-82.5 mA)) | +0.00 % (+0 A) | PASS | ATO; DEC L393 |  |
| 8.12 | 7.5 A part: 135 % | 10.12 A | 10.1 A [s43_75_135] (+/-1 % (+/-101 mA)) | +0.25 % (+25 mA) | PASS | ATO; DEC L393 |  |
| 8.13 | 7.5 A part: 160 % | 12 A | 12 A [s43_75_160] (+/-1 % (+/-1 A)) | +0.00 % (+0 A) | PASS | DEC L393; ATOF QUOTED |  |
| 8.14 | 13.5 A as a share of 7.5 A | 180 % | 180 % [s43_75_pct135] (+/-1 % (+/-1.8 %)) | +0.00 % (+0 %) | PASS | DEC L393 |  |
| 8.15 | 10 A part: 110 % | 11 A | 11 A [s43_10_hold] (+/-1 % (+/-1 A)) | +0.00 % (+0 A) | PASS | ATO; DEC L394 |  |
| 8.16 | 13.5 A as a share of 10 A | 135 % | 135 % [s43_10_pct] (+/-1 % (+/-1.35 %)) | +0.00 % (+0 %) | PASS | DEC L394 |  |
| 8.17 | 10 A part: 160 % | 16 A | 16 A [s43_10_160] (+/-1 % (+/-1 A)) | +0.00 % (+0 A) | PASS | DEC L394 |  |
| 8.18 | J2/J7 at 10.1 A: share of their 10 A | 101 % | 101 % [s43_jk_75_pct] (+/-1 % (+/-1.01 %)) | +0.00 % (+0 %) | PASS | DEC L400 |  |
| 8.19 | J2/J7 contact heat at 10.1 A, 30 mOhm | 3.06 W | 3.1 W [s43_jk_75_w] (+/-1 % (+/-100 mW)) | -1.28 % (-39.7 mW) | PASS | DEC L400; GlobTek QUOTED |  |
| 8.20 | J2/J7 at 13.5 A: share of 10 A | 135 % | 135 % [s43_jk_10_pct] (+/-1 % (+/-1.35 %)) | +0.00 % (+0 %) | PASS | DEC L400 |  |
| 8.21 | J2/J7 contact heat at 13.5 A | 5.467 W | 5.5 W [s43_jk_10_w] (+/-1 % (+/-100 mW)) | -0.59 % (-32.5 mW) | PASS | DEC L400 |  |
| 8.22 | 8 A plugs at 10.1 A: share | 126.2 % | 126 % [s43_pl_75_pct] (+/-1 % (+/-1.26 %)) | +0.20 % (+0.25 %) | PASS | DEC L401 |  |
| 8.23 | 8 A plugs at 10.1 A: heat | 3.06 W | 3.1 W [s43_pl_75_w] (+/-1 % (+/-100 mW)) | -1.28 % (-39.7 mW) | PASS | DEC L401 |  |
| 8.24 | 8 A plugs at 13.5 A: share | 168.8 % | 169 % [s43_pl_10_pct] (+/-1 % (+/-1.69 %)) | -0.15 % (-0.25 %) | PASS | DEC L401 |  |
| 8.25 | 8 A plugs at 13.5 A: heat | 5.467 W | 5.5 W [s43_pl_10_w] (+/-1 % (+/-100 mW)) | -0.59 % (-32.5 mW) | PASS | DEC L401 |  |
| 8.26 | J2 contacts at 8 A | 1.92 W | 1.9 W [s45_j2_8] (+/-1 % (+/-100 mW)) | +1.05 % (+20 mW) | PASS | DEC L554 |  |
| 8.27 | J7 contacts at 8 A | 1.92 W | 1.9 W [s45_j7_8] (+/-1 % (+/-100 mW)) | +1.05 % (+20 mW) | PASS | DEC L555 |  |
| 8.28 | F1 trip time at 13.5 A, scaled as I2t from 10.8 s at 15 A | 13.33 s | 13 s [s44_f1_t] (+/-1 % (+/-1 s)) | +2.56 % (+333.3 ms) | PASS | MFR; DEC L488 |  |
| 8.29 | F4 trip time at 13.5 A, scaled from 8.7 s at 9.25 A | 4.084 s | 4.1 s [s53_f4_t] (+/-1 % (+/-100 ms)) | -0.38 % (-15.53 ms) | PASS | MFR; DEC L685 |  |
| 8.30 | D8 at 13.5 A, VF taken as 1.0 V (pick) | 13.5 W | 13 W [s53_d8_w] (+/-1 % (+/-1 W)) | +3.85 % (+500 mW) | PASS | DEC L685 |  |
| 8.31 | F3 at 1 A: 1 A^2 x R1max 0.11 ohm | 110 mW | 110 mW [s52_f3] (+/-1 % (+/-10 mW)) | +0.00 % (+0 W) | PASS | MFR; DEC L679 |  |
| 8.32 | F4 at 1 A | 110 mW | 100 mW [s53_f4_w] (+/-1 % (+/-100 mW)) | +10.00 % (+10 mW) | PASS | MFR; DEC L687 |  |
| 8.33 | F3/F4 hold 1 A at 60 C (MF-R185 1.26 A) | 1 A | claim: < 1.26 A |  | PASS | MFR; DEC L687 |  |
| 8.34 | JACK-C centre pin at 6.0 A in 50 C air, rise at 10 A / 55 C scaled by I^2 (pick) | 72.1 C | 72 C [s45_pin_c] (+/-1 C) | +0.14 % (+0.104 C) | PASS | DEC L567; GlobTek QUOTED |  |
| 8.35 | JACK-L centre pin at 6.0 A in 50 C air, rise at 10 A / 55 C scaled by I^2 (pick) | 78.01 C | 78 C [s45_pin_l] (+/-1 C) | +0.01 % (+0.008 C) | PASS | DEC L567; GlobTek QUOTED |  |
| 8.36 | UV section heat at 8 A: J2 + J7 + F2 (7.5 A) + FETs + D4 | 5.458 W | 5.4 W [s45_uv_total8] (+/-1 % (+/-100 mW)) | +1.08 % (+58.24 mW) | PASS | DEC L559 |  |
| 8.37 | UV section heat at 13.5 A (10 A fuse): two pairs + F2 + 2.1 W FETs + 0.73 W D4 | 15.17 W | 15 W [s45_uv_total135] (+/-1 % (+/-1 W)) | +1.12 % (+168.3 mW) | PASS | DEC L561 |  |

### 9. Copper widths, IPC-2221 outer layer, 1 oz (decisions.md 4.3, 4.4, 5.2, 11)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 9.01 | width for 10.1 A, one layer, 20 C rise (pick) | 4.789 mm | 4.8 mm [s43_w20_101] (+/-3 % (+/-0.144 mm)) | -0.23 % (-0.01103 mm) | PASS | IPC2221; DEC L408-410, L425, L680 |  |
| 9.02 | width for 13.5 A, one layer, 20 C rise (pick) | 7.146 mm | 7.1 mm [s43_w20_135] (+/-3 % (+/-0.213 mm)) | +0.65 % (+0.04583 mm) | PASS | IPC2221; DEC L408-410, L425, L680 |  |
| 9.03 | width for 10.1 A over two layers, 20 C rise, each layer (pick) | 1.841 mm | 1.8 mm [s43_w20_101_2] (+/-3 % (+/-0.1 mm)) | +2.27 % (+0.04089 mm) | PASS | IPC2221; DEC L408-410, L425, L680 |  |
| 9.04 | width for 13.5 A over two layers, 20 C rise, each layer (pick) | 2.747 mm | 2.7 mm [s43_w20_135_2] (+/-3 % (+/-0.1 mm)) | +1.74 % (+0.04687 mm) | PASS | IPC2221; DEC L408-410, L425, L680 |  |
| 9.05 | width for 10.1 A over two layers, 10 C rise, each layer (pick) | 2.804 mm | 2.8 mm [s43_w10_101_2] (+/-3 % (+/-0.1 mm)) | +0.13 % (+0.003642 mm) | PASS | IPC2221; DEC L408-410, L425, L680 |  |
| 9.06 | width for 13.5 A over two layers, 10 C rise, each layer (pick) | 4.183 mm | 4.2 mm [s43_w10_135_2] (+/-3 % (+/-0.126 mm)) | -0.39 % (-0.01657 mm) | PASS | IPC2221; DEC L408-410, L425, L680 |  |
| 9.07 | width for NT1/NT2: 2 A, 10 C rise (pick) | 0.7814 mm | 0.78 mm [s44_nt] (+/-3 % (+/-0.0234 mm)) | +0.18 % (+0.001411 mm) | PASS | IPC2221; DEC L408-410, L425, L680 |  |
| 9.08 | width for fridge: 2.5 A, 20 C rise (pick) | 0.698 mm | 0.7 mm [s52_cu] (+/-3 % (+/-0.021 mm)) | -0.29 % (-0.002002 mm) | PASS | IPC2221; DEC L408-410, L425, L680 |  |
| 9.09 | 6 mm on both layers at a 10 C rise carries | 17.53 A | 17.5 A [s43_6mm] (+/-3 % (+/-525 mA)) | +0.19 % (+34.05 mA) | PASS | IPC2221; DEC L410 |  |
| 9.10 | 13 repeats: UV copper at least 4.2 mm each layer | 4.183 mm | 4.2 mm [s13_cu_w] (+/-3 % (+/-0.126 mm)) | -0.39 % (-0.01657 mm) | PASS | DEC L1214 | cited figure 4.2 mm [s43_w10_135_2]: same |
| 9.11 | the 4.2 mm fills hold the 20 C rise that 13 sets (they are sized for 10 C) | 2.747 mm | claim: <= 4.2 mm |  | PASS | DEC L1214 |  |

- 1 oz is taken as 1.378 mil (35 um). With 1.4 mil every width is 1.6 % smaller.

### 10. Q3, Q4, Q5 losses and junction temperatures, 645 mm2 drain copper (decisions.md 4.4, 4.5, 4.6)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 10.01 | Q5 Rds at 7.6 V drive: 2.4 mOhm x 1.1 (quoted Fig. 3) | 2.64 mohm | 2.64 mohm [s44_rds_q5] (+/-1 % (+/-26.4 uohm)) | +0.00 % (+0 ohm) | PASS | DEC L436; QUOTED |  |
| 10.02 | switching charge Qgd + (Qgs - Qg(th)) | 10.5 nC | 10.5 nC [s44_qsw] (+/-1 % (+/-105 pC)) | +0.00 % (+0 C) | PASS | DEC L490, L520; QUOTED |  |
| 10.03 | Q5 turn-on gate current (7.6 - 2.8) / (7.5 + 10 + 2) (pick) | 246.2 mA | 250 mA [s45_ig_on] (+/-1 % (+/-10 mA)) | -1.54 % (-3.846 mA) | PASS | UCC27524A ROH; DEC L522 |  |
| 10.04 | Q5 turn-on time (pick) | 42.66 ns | 43 ns [s45_ton] (+/-1 % (+/-1 ns)) | -0.80 % (-343.7 ps) | PASS | DEC L522 |  |
| 10.05 | Q5 turn-on time at VDD 8.4 V (pick) | 36.56 ns | 37 ns [s45_ton84] (+/-1 % (+/-1 ns)) | -1.18 % (-437.5 ps) | PASS | DEC L522 |  |
| 10.06 | Q5 turn-off gate current 2.0 / (1 + 10 + 2) (pick) | 153.8 mA | 150 mA [s45_ig_off] (+/-1 % (+/-10 mA)) | +2.56 % (+3.846 mA) | PASS | UCC27524A ROL; DEC L522 |  |
| 10.07 | Q5 turn-off time (pick) | 68.25 ns | 68 ns [s45_toff] (+/-1 % (+/-1 ns)) | +0.37 % (+250 ps) | PASS | DEC L522 |  |
| 10.08 | switched voltage 12.24 V + 0.6 V (D4) (pick) | 12.84 V | 12.84 V [s45_vsw] (+/-1 % (+/-128.4 mV)) | +0.00 % (+0 V) | PASS | DEC L519 |  |
| 10.09 | 1kHz: TOP at 16 MHz, prescaler 1 | 1.6e+04 counts | 1.6e+04 counts [s45_top_1k] (+/-1 % (+/-160 counts)) | +0.00 % (+0 counts) | PASS | FACTS s5; DEC L530-533 |  |
| 10.10 | 1kHz: steps | 1.6e+04 counts | 1.6e+04 counts [s45_st_1k] (+/-1 % (+/-160 counts)) | +0.00 % (+0 counts) | PASS | DEC L530-533 |  |
| 10.11 | Q5 at 8 A, 1kHz: switching loss incl. Coss (2.5 nF taken) (pick) | 5.902 mW | 6 mW [s45_sw_1k] (+/-1 % (+/-1 mW)) | -1.63 % (-97.77 uW) | PASS | DEC L530-533 |  |
| 10.12 | Q5 at 8 A, 1kHz: conduction loss at its 50 C-air Tj | 194.7 mW | 195 mW [s45_cd_1k] (+/-1 % (+/-1.95 mW)) | -0.17 % (-333.1 uW) | PASS | DEC L530-533; k(Tj) QUOTED |  |
| 10.13 | Q5 at 8 A, 1kHz: Tj in 50 C air (50 C/W) (pick) | 60.03 C | 60 C [s45_t50_1k] (+/-2 C) | +0.05 % (+0.02846 C) | PASS | DEC L530-533 |  |
| 10.14 | Q5 at 8 A, 1kHz: Tj in 60 C air (pick) | 70.49 C | 70.5 C [s45_t60_1k] (+/-2 C) | -0.02 % (-0.01206 C) | PASS | DEC L530-533 |  |
| 10.15 | 1kHz: gate-drive power Qg(8.4 V) x 8.4 V x f | 368.4 uW | 400 uW [s45_gd_1k] (+/-10 % (+/-100 uW)) | -7.91 % (-31.62 uW) | PASS | DEC L530-533; QUOTED |  |
| 10.16 | 2kHz: TOP at 16 MHz, prescaler 1 | 7999 counts | 7999 counts [s45_top_2k] (+/-1 % (+/-79.99 counts)) | +0.00 % (+0 counts) | PASS | FACTS s5; DEC L530-533 |  |
| 10.17 | 2kHz: steps | 8000 counts | 8000 counts [s45_st_2k] (+/-1 % (+/-80 counts)) | +0.00 % (+0 counts) | PASS | DEC L530-533 |  |
| 10.18 | Q5 at 8 A, 2kHz: switching loss incl. Coss (2.5 nF taken) (pick) | 11.8 mW | 12 mW [s45_sw_2k] (+/-1 % (+/-1 mW)) | -1.63 % (-195.5 uW) | PASS | DEC L530-533 |  |
| 10.19 | Q5 at 8 A, 2kHz: conduction loss at its 50 C-air Tj | 194.9 mW | 195 mW [s45_cd_2k] (+/-1 % (+/-1.95 mW)) | -0.03 % (-61.88 uW) | PASS | DEC L530-533; k(Tj) QUOTED |  |
| 10.20 | Q5 at 8 A, 2kHz: Tj in 50 C air (50 C/W) (pick) | 60.34 C | 60.3 C [s45_t50_2k] (+/-2 C) | +0.06 % (+0.03713 C) | PASS | DEC L530-533 |  |
| 10.21 | Q5 at 8 A, 2kHz: Tj in 60 C air (pick) | 70.8 C | 70.8 C [s45_t60_2k] (+/-2 C) | -0.00 % (-0.003391 C) | PASS | DEC L530-533 |  |
| 10.22 | 2kHz: gate-drive power Qg(8.4 V) x 8.4 V x f | 736.8 uW | 700 uW [s45_gd_2k] (+/-10 % (+/-100 uW)) | +5.25 % (+36.76 uW) | PASS | DEC L530-533; QUOTED |  |
| 10.23 | 4kHz: TOP at 16 MHz, prescaler 1 | 3999 counts | 3999 counts [s45_top_4k] (+/-1 % (+/-39.99 counts)) | +0.00 % (+0 counts) | PASS | FACTS s5; DEC L530-533 |  |
| 10.24 | 4kHz: steps | 4000 counts | 4000 counts [s45_st_4k] (+/-1 % (+/-40 counts)) | +0.00 % (+0 counts) | PASS | DEC L530-533 |  |
| 10.25 | Q5 at 8 A, 4kHz: switching loss incl. Coss (2.5 nF taken) (pick) | 23.61 mW | 24 mW [s45_sw_4k] (+/-1 % (+/-1 mW)) | -1.63 % (-391.1 uW) | PASS | DEC L530-533 |  |
| 10.26 | Q5 at 8 A, 4kHz: conduction loss at its 50 C-air Tj | 195.5 mW | 195 mW [s45_cd_4k] (+/-1 % (+/-1.95 mW)) | +0.25 % (+480.5 uW) | PASS | DEC L530-533; k(Tj) QUOTED |  |
| 10.27 | Q5 at 8 A, 4kHz: Tj in 50 C air (50 C/W) (pick) | 60.95 C | 61 C [s45_t50_4k] (+/-2 C) | -0.07 % (-0.04553 C) | PASS | DEC L530-533 |  |
| 10.28 | Q5 at 8 A, 4kHz: Tj in 60 C air (pick) | 71.41 C | 71.4 C [s45_t60_4k] (+/-2 C) | +0.02 % (+0.01395 C) | PASS | DEC L530-533 |  |
| 10.29 | 4kHz: gate-drive power Qg(8.4 V) x 8.4 V x f | 1.474 mW | 1.4 mW [s45_gd_4k] (+/-10 % (+/-140 uW)) | +5.25 % (+73.51 uW) | PASS | DEC L530-533; QUOTED |  |
| 10.30 | 25kHz: TOP at 16 MHz, prescaler 1 | 639 counts | 639 counts [s45_top_25k] (+/-1 % (+/-6.39 counts)) | +0.00 % (+0 counts) | PASS | FACTS s5; DEC L530-533 |  |
| 10.31 | 25kHz: steps | 640 counts | 640 counts [s45_st_25k] (+/-1 % (+/-6.4 counts)) | +0.00 % (+0 counts) | PASS | DEC L530-533 |  |
| 10.32 | Q5 at 8 A, 25kHz: switching loss incl. Coss (2.5 nF taken) (pick) | 147.6 mW | 148 mW [s45_sw_25k] (+/-1 % (+/-1.48 mW)) | -0.30 % (-444.3 uW) | PASS | DEC L530-533 |  |
| 10.33 | Q5 at 8 A, 25kHz: conduction loss at its 50 C-air Tj | 201.2 mW | 201 mW [s45_cd_25k] (+/-1 % (+/-2.01 mW)) | +0.09 % (+175.6 uW) | PASS | DEC L530-533; k(Tj) QUOTED |  |
| 10.34 | Q5 at 8 A, 25kHz: Tj in 50 C air (50 C/W) (pick) | 67.44 C | 67.4 C [s45_t50_25k] (+/-2 C) | +0.05 % (+0.03657 C) | PASS | DEC L530-533 |  |
| 10.35 | Q5 at 8 A, 25kHz: Tj in 60 C air (pick) | 77.92 C | 77.9 C [s45_t60_25k] (+/-2 C) | +0.02 % (+0.01666 C) | PASS | DEC L530-533 |  |
| 10.36 | 25kHz: gate-drive power Qg(8.4 V) x 8.4 V x f | 9.209 mW | 8.8 mW [s45_gd_25k] (+/-10 % (+/-880 uW)) | +4.65 % (+409.5 uW) | PASS | DEC L530-533; QUOTED |  |
| 10.37 | Q3/Q4 at 8 A DC: loss (50 C air) | 176 mW | 180 mW [s45_q34_p8] (+/-1 % (+/-10 mW)) | -2.23 % (-4.012 mW) | PASS | DEC L541-543; k(Tj) QUOTED |  |
| 10.38 | Q3/Q4 at 8 A: Tj in 50 C air (pick) | 58.8 C | 59 C [s45_q34_t8_50] (+/-2 C) | -0.34 % (-0.2006 C) | PASS | DEC L541-543 |  |
| 10.39 | Q3/Q4 at 8 A: Tj in 60 C air (pick) | 69.22 C | 69 C [s45_q34_t8_60] (+/-2 C) | +0.31 % (+0.2154 C) | PASS | DEC L541-543 |  |
| 10.40 | Q5 at 8 A, 25 kHz: loss (50 C air) | 348.7 mW | 350 mW [s45_q5_p8] (+/-1 % (+/-10 mW)) | -0.36 % (-1.269 mW) | PASS | DEC L541-543 |  |
| 10.41 | Q5 at 8 A: conduction part | 201.2 mW | 200 mW [s45_q5_p8c] (+/-1 % (+/-10 mW)) | +0.59 % (+1.176 mW) | PASS | DEC L541 |  |
| 10.42 | Q5 at 8 A: switching part | 147.6 mW | 150 mW [s45_q5_p8s] (+/-1 % (+/-10 mW)) | -1.63 % (-2.444 mW) | PASS | DEC L541 |  |
| 10.43 | Q5 at 8 A: Tj in 50 C air (pick) | 67.44 C | 67 C [s45_q5_t8_50] (+/-2 C) | +0.65 % (+0.4366 C) | PASS | DEC L541-543 |  |
| 10.44 | Q5 at 8 A: Tj in 60 C air (pick) | 77.92 C | 78 C [s45_q5_t8_60] (+/-2 C) | -0.11 % (-0.08334 C) | PASS | DEC L541-543 |  |
| 10.45 | Q3/Q4 at 10.1 A DC: loss (50 C air) | 287.6 mW | 290 mW [s45_q34_p101] (+/-1 % (+/-10 mW)) | -0.82 % (-2.386 mW) | PASS | DEC L541-543; k(Tj) QUOTED |  |
| 10.46 | Q3/Q4 at 10.1 A: Tj in 50 C air (pick) | 64.38 C | 64 C [s45_q34_t101_50] (+/-2 C) | +0.59 % (+0.3807 C) | PASS | DEC L541-543 |  |
| 10.47 | Q3/Q4 at 10.1 A: Tj in 60 C air (pick) | 75.06 C | 75 C [s45_q34_t101_60] (+/-2 C) | +0.08 % (+0.06117 C) | PASS | DEC L541-543 |  |
| 10.48 | Q5 at 10.1 A, 25 kHz: loss (50 C air) | 517.6 mW | 520 mW [s45_q5_p101] (+/-1 % (+/-10 mW)) | -0.46 % (-2.394 mW) | PASS | DEC L541-543 |  |
| 10.49 | Q5 at 10.1 A: Tj in 50 C air (pick) | 75.88 C | 76 C [s45_q5_t101_50] (+/-2 C) | -0.16 % (-0.1197 C) | PASS | DEC L541-543 |  |
| 10.50 | Q5 at 10.1 A: Tj in 60 C air (pick) | 86.76 C | 87 C [s45_q5_t101_60] (+/-2 C) | -0.28 % (-0.2408 C) | PASS | DEC L541-543 |  |
| 10.51 | Q3/Q4 at 13.5 A DC: loss (50 C air) | 543.7 mW | 540 mW [s45_q34_p135] (+/-1 % (+/-10 mW)) | +0.69 % (+3.742 mW) | PASS | DEC L541-543; k(Tj) QUOTED |  |
| 10.52 | Q3/Q4 at 13.5 A: Tj in 50 C air (pick) | 77.19 C | 77 C [s45_q34_t135_50] (+/-2 C) | +0.24 % (+0.1871 C) | PASS | DEC L541-543 |  |
| 10.53 | Q3/Q4 at 13.5 A: Tj in 60 C air (pick) | 88.7 C | 89 C [s45_q34_t135_60] (+/-2 C) | -0.34 % (-0.3025 C) | PASS | DEC L541-543 |  |
| 10.54 | Q5 at 13.5 A, 25 kHz: loss (50 C air) | 894.2 mW | 890 mW [s45_q5_p135] (+/-1 % (+/-10 mW)) | +0.47 % (+4.153 mW) | PASS | DEC L541-543 |  |
| 10.55 | Q5 at 13.5 A: Tj in 50 C air (pick) | 94.71 C | 95 C [s45_q5_t135_50] (+/-2 C) | -0.31 % (-0.2923 C) | PASS | DEC L541-543 |  |
| 10.56 | Q5 at 13.5 A: Tj in 60 C air (pick) | 106.5 C | 107 C [s45_q5_t135_60] (+/-2 C) | -0.43 % (-0.4583 C) | PASS | DEC L541-543 |  |
| 10.57 | Q3/Q4 loss at Tj 125 C, 13.5 A | 678 mW | 680 mW [s45_q34_p125] (+/-1 % (+/-10 mW)) | -0.30 % (-2.03 mW) | PASS | DEC L509 |  |
| 10.58 | RthJA Q3/Q4 may have for Tj 125 C in 60 C air | 95.87 C/W | 96 C/W [s45_r34] (+/-1 % (+/-1 C/W)) | -0.13 % (-0.1256 C/W) | PASS | DEC L509 |  |
| 10.59 | Q5 loss at Tj 125 C, 13.5 A, 25 kHz | 991.2 mW | 990 mW [s45_q5_p125] (+/-1 % (+/-10 mW)) | +0.12 % (+1.225 mW) | PASS | DEC L509 |  |
| 10.60 | RthJA Q5 may have | 65.58 C/W | 66 C/W [s45_r5] (+/-1 % (+/-1 C/W)) | -0.64 % (-0.4246 C/W) | PASS | DEC L509 |  |
| 10.61 | same, Q3/Q4 with a 10 C local rise | 81.12 C/W | 81 C/W [s45_r34_10] (+/-1 % (+/-1 C/W)) | +0.15 % (+0.1245 C/W) | PASS | DEC L509 |  |
| 10.62 | same, Q5 with a 10 C local rise | 55.49 C/W | 55 C/W [s45_r5_10] (+/-1 % (+/-1 C/W)) | +0.89 % (+0.4869 C/W) | PASS | DEC L509 |  |
| 10.63 | top copper for three FETs: 3 x 645 mm2 | 1935 mm | 1935 mm [s45_pad_total] (+/-1 % (+/-19.35 mm)) | +0.00 % (+0 mm) | PASS | DEC L513 |  |
| 10.64 | Q5 on the minimum pad (164.6 C/W, quoted), 10.1 A, 60 C air; k(Tj) extrapolated above 125 C | 173.9 C | 179 C [s45_minpad] (+/-10 C) | -2.86 % (-5.116 C) | PASS | DEC L514; QUOTED |  |
| 10.65 | UV_SW copper to the bottom layer: eps0 x 4.5 x 645 mm2 / 1.6 mm (pick) | 16.06 pF | 16 pF [s45_csw] (+/-10 % (+/-1.6 pF)) | +0.39 % (+61.71 fF) | PASS | DEC L515 | FR-4 er 4.5 taken; 4.3-4.7 moves it 4 % |
| 10.66 | three FETs together at 13.5 A (60 C air) | 2.079 W | 2.08 W [s45_sum] (+/-1 % (+/-20.8 mW)) | -0.06 % (-1.266 mW) | PASS | DEC L546 |  |
| 10.67 | Q3/Q4 at 13.5 A with a 10 C local rise (70 C) (pick) | 100.2 C | 100 C [s45_loc_q34] (+/-2 C) | +0.21 % (+0.2122 C) | PASS | DEC L546 |  |
| 10.68 | Q5 at 13.5 A with a 10 C local rise (pick) | 118.5 C | 118 C [s45_loc_q5] (+/-2 C) | +0.42 % (+0.4975 C) | PASS | DEC L546 |  |
| 10.69 | Q5 at 13.5 A on onsemi's 40 C/W (2 oz, quoted) | 95.9 C | 96 C [s45_2oz] (+/-2 C) | -0.10 % (-0.09569 C) | PASS | DEC L547; QUOTED |  |
| 10.70 | U7: two gate drives + 1 mA x 8.4 V | 26.82 mW | 30 mW [s45_u7_w] (+/-10 % (+/-10 mW)) | -10.60 % (-3.181 mW) | PASS | DEC L548 |  |
| 10.71 | U7 rise at 126 C/W | 3.39 C | 3 C [s45_u7_dt] (+/-1 C) | +13.00 % (+0.3899 C) | PASS | UCC27524A 5.4; DEC L548 |  |
| 10.72 | 4.4 table repeats: Q3/Q4 at 13.5 A, 60 C | 88.7 C | 89 C [s44_q34_135_60] (+/-2 C) | -0.34 % (-0.3025 C) | PASS | DEC L452 | cited figure 89 C [s45_q34_t135_60]: same |
| 10.73 | 4.4 table repeats: Q5 at 13.5 A, 60 C | 106.5 C | 107 C [s44_q5_135_60] (+/-2 C) | -0.43 % (-0.4583 C) | PASS | DEC L453 | cited figure 107 C [s45_q5_t135_60]: same |
| 10.74 | 4.4 table repeats: Q5 with the 10 C local rise | 118.5 C | 118 C [s44_q5_loc] (+/-2 C) | +0.42 % (+0.4975 C) | PASS | DEC L453 | cited figure 118 C [s45_loc_q5]: same |
| 10.75 | 4.4 repeats: Q5 on 2 oz | 95.9 C | 96 C [s44_q5_2oz] (+/-2 C) | -0.10 % (-0.09569 C) | PASS | DEC L456 | cited figure 96 C [s45_2oz]: same |
| 10.76 | 4.6 repeats: every FET at 13.5 A, 60 C | 106.5 C | 107 C [s46_135] (+/-2 C) | -0.43 % (-0.4583 C) | PASS | DEC L578 | cited figure 107 C [s45_q5_t135_60]: same |
| 10.77 | 4.6 repeats: with the 10 C local rise | 118.5 C | 118 C [s46_135_loc] (+/-2 C) | +0.42 % (+0.4975 C) | PASS | DEC L578 | cited figure 118 C [s45_loc_q5]: same |
| 10.78 | 4.6 repeats: at 10.1 A | 86.76 C | 87 C [s46_101] (+/-2 C) | -0.28 % (-0.2408 C) | PASS | DEC L579 | cited figure 87 C [s45_q5_t101_60]: same |
| 10.79 | 4.6 repeats: at 8 A | 77.92 C | 78 C [s46_8] (+/-2 C) | -0.11 % (-0.08334 C) | PASS | DEC L580 | cited figure 78 C [s45_q5_t8_60]: same |

- k(Tj) is a straight line through the document's Fig. 5 readings (1.10 / 1.23 / 1.38 / 1.55 at 50 / 75 / 100 / 125 C, 1.00 at 25 C), extended beyond 125 C with the last slope.
- Gate-drive power is taken at the 8.4 V end (Qg 43.9 nC from the stated straight line); the document's 8.8 mW is 42 nC x 8.4 V x 25 kHz.

### 11. Q1, Q2, Q6, Q7, Q8: guards and the fridge switch (decisions.md 4.4, 5.2)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 11.01 | Q1/Q2 at 3.0 A (adapter overload): loss | 25.24 mW | 25 mW [s44_q12_w] (+/-1 % (+/-1 mW)) | +0.95 % (+237.5 uW) | PASS | DEC L484 |  |
| 11.02 | Q1/Q2 at 3.0 A: Tj, 125 C/W, 60 C air (pick) | 63.15 C | 63 C [s44_q12_t] (+/-2 C) | +0.25 % (+0.1547 C) | PASS | DEC L484 |  |
| 11.03 | Q6/Q7 at 1.5 A: loss | 6.243 mW | 6 mW [s44_q67_w] (+/-1 % (+/-1 mW)) | +4.05 % (+242.7 uW) | PASS | DEC L485 |  |
| 11.04 | Q6/Q7 at 1.5 A: Tj (pick) | 60.78 C | 61 C [s44_q67_t] (+/-2 C) | -0.36 % (-0.2197 C) | PASS | DEC L485 |  |
| 11.05 | Q8 turn-on gate current (7.6 - 2.4) / 19.5 ohm (pick) | 266.7 mA | 270 mA [s44_q8_ion] (+/-1 % (+/-10 mA)) | -1.23 % (-3.333 mA) | PASS | DEC L490 |  |
| 11.06 | Q8 turn-on time (pick) | 39.38 ns | 39 ns [s44_q8_ton] (+/-1 % (+/-1 ns)) | +0.96 % (+375 ps) | PASS | DEC L490 |  |
| 11.07 | Q8 turn-off gate current 2.4 / 13 ohm (pick) | 184.6 mA | 180 mA [s44_q8_ioff] (+/-1 % (+/-10 mA)) | +2.56 % (+4.615 mA) | PASS | DEC L490 |  |
| 11.08 | Q8 turn-off time (pick) | 56.88 ns | 57 ns [s44_q8_toff] (+/-1 % (+/-1 ns)) | -0.22 % (-125 ps) | PASS | DEC L490 |  |
| 11.09 | Q8 at 1.5 A, 25 kHz, 26.4 V + D8: switching (pick) | 48.56 mW | 49 mW [s44_q8_sw] (+/-1 % (+/-1 mW)) | -0.89 % (-435.9 uW) | PASS | DEC L486 |  |
| 11.10 | Q8 Coss loss with Coss 1.7 nF at 25 V (quoted): 1/2 C V^2 f | 15.39 mW | 18 mW [s44_q8_coss] |  | INFO | DEC L464; QUOTED | the document's 18 mW needs about 2.0 nF; the energy-equivalent Coss at 27 V is not stated anywhere |
| 11.11 | Q8 at 1.5 A: conduction (7.6 V drive) | 7.127 mW | 7 mW [s44_q8_cond] (+/-1 % (+/-1 mW)) | +1.82 % (+127.4 uW) | PASS | DEC L486 |  |
| 11.12 | Q8 at 1.5 A: total, with the document's 18 mW Coss term | 73.69 mW | 73 mW [s44_q8_tot] (+/-1 % (+/-1 mW)) | +0.95 % (+691.5 uW) | PASS | DEC L486 |  |
| 11.13 | Q8 at 1.5 A: Tj, 125 C/W, 60 C air (pick) | 69.21 C | 69 C [s44_q8_t] (+/-2 C) | +0.31 % (+0.2114 C) | PASS | DEC L486 |  |
| 11.14 | Q1/Q2 double fault at 6 A: loss | 105.5 mW | 105 mW [s44_df6_w] (+/-1 % (+/-1.05 mW)) | +0.43 % (+455.2 uW) | PASS | DEC L487 |  |
| 11.15 | Q1/Q2 double fault at 6 A: Tj (pick) | 73.18 C | 73 C [s44_df6_t] (+/-2 C) | +0.25 % (+0.1819 C) | PASS | DEC L487 |  |
| 11.16 | NTMFS4C08N minimum pad (164.6 C/W) instead of 125: largest extra Tj over the table's cases (13.5 A excepted) | 4.543 C | 4 C [s44_4c08_add] (+/-1 C) | +13.57 % (+0.543 C) | PASS | DEC L468; QUOTED | first written for Q8 alone (2.9 C, a FAIL); corrected to the largest over the table's cases, as L468 says: the 6 A double fault |
| 11.17 | on that pad every one of those cases stays under 80 C | 77.72 C | claim: < 80 C |  | PASS | DEC L468 |  |
| 11.18 | Q1/Q2 at 13.5 A until F1 trips: loss; k(Tj) extrapolated above 125 C | 771.5 mW | 830 mW [s44_df135_w] (+/-10 % (+/-83 mW)) | -7.05 % (-58.54 mW) | PASS | DEC L488 | 10 % band: k(Tj) above 125 C is not stated |
| 11.19 | Q1/Q2 at 13.5 A: Tj if it lasted | 156.4 C | 164 C [s44_df135_t] (+/-10 C) | -4.61 % (-7.567 C) | PASS | DEC L488 |  |
| 11.20 | Q6/Q7 at 1 A: 1 A^2 x 2.4 mOhm x 1.1 | 2.64 mW | 2.6 mW [s52_q67] (+/-1 % (+/-100 uW)) | +1.54 % (+40 uW) | PASS | DEC L676 |  |
| 11.21 | Q8 at 1 A: 1 A^2 x 2.64 mOhm x 1.1 | 2.904 mW | 2.9 mW [s52_q8c] (+/-1 % (+/-100 uW)) | +0.14 % (+4 uW) | PASS | DEC L676 |  |
| 11.22 | Q8 at 1 A: switched voltage 26.4 V + D8 | 26.89 V | 27 V [s52_vsw] (+/-1 % (+/-1 V)) | -0.41 % (-110 mV) | PASS | DEC L677 |  |
| 11.23 | Q8 at 1 A: switching | 32.35 mW | 32 mW [s52_q8sw] (+/-1 % (+/-1 mW)) | +1.10 % (+352 uW) | PASS | DEC L677 |  |
| 11.24 | Q8 at 1 A: total with the 18 mW Coss term | 53.26 mW | 53 mW [s52_q8tot] (+/-1 % (+/-1 mW)) | +0.48 % (+256 uW) | PASS | DEC L677 |  |
| 11.25 | Q8 at 1 A: Tj in 50 C air, 125 C/W | 56.66 C | 57 C [s52_t50] (+/-1 C) | -0.60 % (-0.343 C) | PASS | DEC L677 |  |
| 11.26 | Q8 at 1 A: Tj in 60 C air | 66.66 C | 67 C [s52_t60] (+/-1 C) | -0.51 % (-0.343 C) | PASS | DEC L677 |  |
| 11.27 | D8 at 1 A (2 uH lead, freewheel triangle): under 50 mW (pick) | 464 uW | claim: < 50 mW |  | PASS | DEC L678 |  |

### 12. D4 freewheel, bulk capacitors C15-C17, UV_12V ripple, Q5 overshoot (decisions.md 4.7, 6)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 12.01 | SB560 VF line 0.45 + 0.04 I passes through its 0.65 V max at 5 A | 650 mV | claim: <= 650 mV |  | PASS | SB560; DEC L586 |  |
| 12.02 | D4 at 6 A: decay L I / 12.6 V (pick) | 2.381 us | 2.4 us [s47_dec_6] (+/-1 % (+/-100 ns)) | -0.79 % (-19.05 ns) | PASS | DEC L590-593 |  |
| 12.03 | D4 at 6 A: average current at 25 kHz | 178.6 mA | 180 mA [s47_avg_6] (+/-1 % (+/-10 mA)) | -0.79 % (-1.429 mA) | PASS | DEC L590-593 |  |
| 12.04 | D4 at 6 A: loss, VF(i) x i over the decaying triangle | 108.9 mW | 110 mW [s47_loss_6] (+/-1 % (+/-10 mW)) | -0.97 % (-1.071 mW) | PASS | DEC L590-593 |  |
| 12.05 | D4 at 6 A: Tj in 50 C air (25 C/W) | 52.72 C | 53 C [s47_t50_6] (+/-1 C) | -0.52 % (-0.2768 C) | PASS | SB560; DEC L590-593 |  |
| 12.06 | D4 at 6 A: Tj in 60 C air | 62.72 C | 63 C [s47_t60_6] (+/-1 C) | -0.44 % (-0.2768 C) | PASS | DEC L590-593 |  |
| 12.07 | D4 at 8 A: decay L I / 12.6 V (pick) | 3.175 us | 3.2 us [s47_dec_8] (+/-1 % (+/-100 ns)) | -0.79 % (-25.4 ns) | PASS | DEC L590-593 |  |
| 12.08 | D4 at 8 A: average current at 25 kHz | 317.5 mA | 320 mA [s47_avg_8] (+/-1 % (+/-10 mA)) | -0.79 % (-2.54 mA) | PASS | DEC L590-593 |  |
| 12.09 | D4 at 8 A: loss, VF(i) x i over the decaying triangle | 210.6 mW | 210 mW [s47_loss_8] (+/-1 % (+/-10 mW)) | +0.28 % (+582 uW) | PASS | DEC L590-593 |  |
| 12.10 | D4 at 8 A: Tj in 50 C air (25 C/W) | 55.26 C | 55 C [s47_t50_8] (+/-1 C) | +0.48 % (+0.2646 C) | PASS | SB560; DEC L590-593 |  |
| 12.11 | D4 at 8 A: Tj in 60 C air | 65.26 C | 65 C [s47_t60_8] (+/-1 C) | +0.41 % (+0.2646 C) | PASS | DEC L590-593 |  |
| 12.12 | D4 at 10.1 A: decay L I / 12.6 V (pick) | 4.008 us | 4 us [s47_dec_101] (+/-1 % (+/-100 ns)) | +0.20 % (+7.937 ns) | PASS | DEC L590-593 |  |
| 12.13 | D4 at 10.1 A: average current at 25 kHz | 506 mA | 510 mA [s47_avg_101] (+/-1 % (+/-10 mA)) | -0.78 % (-3.998 mA) | PASS | DEC L590-593 |  |
| 12.14 | D4 at 10.1 A: loss, VF(i) x i over the decaying triangle | 364 mW | 360 mW [s47_loss_101] (+/-1 % (+/-10 mW)) | +1.11 % (+3.984 mW) | PASS | DEC L590-593 |  |
| 12.15 | D4 at 10.1 A: Tj in 50 C air (25 C/W) | 59.1 C | 59 C [s47_t50_101] (+/-1 C) | +0.17 % (+0.0996 C) | PASS | SB560; DEC L590-593 |  |
| 12.16 | D4 at 10.1 A: Tj in 60 C air | 69.1 C | 69 C [s47_t60_101] (+/-1 C) | +0.14 % (+0.0996 C) | PASS | DEC L590-593 |  |
| 12.17 | D4 at 13.5 A: decay L I / 12.6 V (pick) | 5.357 us | 5.4 us [s47_dec_135] (+/-1 % (+/-100 ns)) | -0.79 % (-42.86 ns) | PASS | DEC L590-593 |  |
| 12.18 | D4 at 13.5 A: average current at 25 kHz | 904 mA | 900 mA [s47_avg_135] (+/-1 % (+/-10 mA)) | +0.45 % (+4.018 mA) | PASS | DEC L590-593 |  |
| 12.19 | D4 at 13.5 A: loss, VF(i) x i over the decaying triangle | 732.3 mW | 730 mW [s47_loss_135] (+/-1 % (+/-10 mW)) | +0.31 % (+2.254 mW) | PASS | DEC L590-593 |  |
| 12.20 | D4 at 13.5 A: Tj in 50 C air (25 C/W) | 68.31 C | 68 C [s47_t50_135] (+/-1 C) | +0.45 % (+0.3064 C) | PASS | SB560; DEC L590-593 |  |
| 12.21 | D4 at 13.5 A: Tj in 60 C air | 78.31 C | 78 C [s47_t60_135] (+/-1 C) | +0.39 % (+0.3064 C) | PASS | DEC L590-593 |  |
| 12.22 | D4 at 8 A, 1 kHz: average current | 12.7 mA | 13 mA [s47_r2_avg1k] (+/-1 % (+/-1 mA)) | -2.32 % (-301.6 uA) | PASS | DEC L595 |  |
| 12.23 | D4 at 8 A, 1 kHz: loss (rev 3 VF line) | 8.423 mW | 8 mW [s47_r2_w1k] (+/-1 % (+/-1 mW)) | +5.29 % (+423.3 uW) | PASS | DEC L595 | the document keeps rev 2's figure |
| 12.24 | D4 at 8 A, 4 kHz: average current | 50.79 mA | 51 mA [s47_r2_avg4k] (+/-1 % (+/-1 mA)) | -0.40 % (-206.3 uA) | PASS | DEC L595 |  |
| 12.25 | D4 at 8 A, 4 kHz: loss (rev 3 VF line) | 33.69 mW | 34 mW [s47_r2_w4k] (+/-1 % (+/-1 mW)) | -0.90 % (-306.9 uW) | PASS | DEC L595 | the document keeps rev 2's figure: 51 mA x a flat 0.6 V = 31 mW (and 13 mA x 0.6 V = 8 mW at 1 kHz) |
| 12.26 | PWM ripple current at D = 0.5, 8 A: I sqrt(D(1-D)) | 4 A | 4 A [s47_rms8] (+/-1 % (+/-100 mA)) | +0.00 % (+0 A) | PASS | DEC L598 |  |
| 12.27 | cable / bulk resonance 1/(2 pi sqrt(1 uH x 3 mF)) (pick) | 2.906 kHz | 2.9 kHz [s47_fres] (+/-1 % (+/-100 Hz)) | +0.20 % (+5.758 Hz) | PASS | DEC L598 |  |
| 12.28 | 8 A, D = 0.5, 1kHz: ripple in the bulk capacitors (harmonic sum) (pick) | 2.852 A | 2.85 A [s47_b1k] (+/-5 % (+/-142.5 mA)) | +0.08 % (+2.417 mA) | PASS | DEC L602-605 |  |
| 12.29 | 8 A, D = 0.5, 1kHz: ripple in the supply cable (pick) | 2.914 A | 2.91 A [s47_c1k] (+/-5 % (+/-145.5 mA)) | +0.12 % (+3.522 mA) | PASS | DEC L602-605 |  |
| 12.30 | 8 A, D = 0.5, 2kHz: ripple in the bulk capacitors (harmonic sum) (pick) | 3.611 A | 3.61 A [s47_b2k] (+/-5 % (+/-180.5 mA)) | +0.04 % (+1.288 mA) | PASS | DEC L602-605 |  |
| 12.31 | 8 A, D = 0.5, 2kHz: ripple in the supply cable (pick) | 1.975 A | 1.97 A [s47_c2k] (+/-5 % (+/-98.5 mA)) | +0.24 % (+4.697 mA) | PASS | DEC L602-605 |  |
| 12.32 | 8 A, D = 0.5, 4kHz: ripple in the bulk capacitors (harmonic sum) (pick) | 3.97 A | 3.96 A [s47_b4k] (+/-5 % (+/-198 mA)) | +0.26 % (+10.34 mA) | PASS | DEC L602-605 |  |
| 12.33 | 8 A, D = 0.5, 4kHz: ripple in the supply cable (pick) | 1.066 A | 1.06 A [s47_c4k] (+/-5 % (+/-53 mA)) | +0.59 % (+6.211 mA) | PASS | DEC L602-605 |  |
| 12.34 | 8 A, D = 0.5, 25kHz: ripple in the bulk capacitors (harmonic sum) (pick) | 4.007 A | 3.99 A [s47_b25k] (+/-5 % (+/-199.5 mA)) | +0.44 % (+17.44 mA) | PASS | DEC L602-605 |  |
| 12.35 | 8 A, D = 0.5, 25kHz: ripple in the supply cable (pick) | 142.3 mA | 140 mA [s47_c25k] (+/-5 % (+/-10 mA)) | +1.62 % (+2.268 mA) | PASS | DEC L602-605 |  |
| 12.36 | 25 kHz: per capacitor | 1.336 A | 1.33 A [s47_b25k_cap] (+/-5 % (+/-66.5 mA)) | +0.44 % (+5.812 mA) | PASS | DEC L605 |  |
| 12.37 | C15-C17 rating at 25 kHz: 2.6 A x 0.98 (quoted) | 2.548 A | 2.55 A [s47_rating] (+/-1 % (+/-25.5 mA)) | -0.08 % (-2 mA) | PASS | DEC L607; Panasonic FR QUOTED |  |
| 12.38 | 6 A at D = 0.5: total ripple | 3 A | 3 A [s47_tot_6] (+/-1 % (+/-30 mA)) | +0.00 % (+0 A) | PASS | DEC L611-614 |  |
| 12.39 | 6 A: per capacitor | 1 A | 1 A [s47_cap_6] (+/-1 % (+/-10 mA)) | +0.00 % (+0 A) | PASS | DEC L611-614 |  |
| 12.40 | 6 A: share of the 2.55 A rating | 39.25 % | 39 % [s47_pct_6] (+/-1 % (+/-1 %)) | +0.63 % (+0.2465 %) | PASS | DEC L611-614 |  |
| 12.41 | 8 A at D = 0.5: total ripple | 4 A | 4 A [s47_tot_8] (+/-1 % (+/-40 mA)) | +0.00 % (+0 A) | PASS | DEC L611-614 |  |
| 12.42 | 8 A: per capacitor | 1.333 A | 1.33 A [s47_cap_8] (+/-1 % (+/-13.3 mA)) | +0.25 % (+3.333 mA) | PASS | DEC L611-614 |  |
| 12.43 | 8 A: share of the 2.55 A rating | 52.33 % | 52 % [s47_pct_8] (+/-1 % (+/-1 %)) | +0.63 % (+0.3286 %) | PASS | DEC L611-614 |  |
| 12.44 | 10.1 A at D = 0.5: total ripple | 5.05 A | 5.05 A [s47_tot_101] (+/-1 % (+/-50.5 mA)) | +0.00 % (+0 A) | PASS | DEC L611-614 |  |
| 12.45 | 10.1 A: per capacitor | 1.683 A | 1.68 A [s47_cap_101] (+/-1 % (+/-16.8 mA)) | +0.20 % (+3.333 mA) | PASS | DEC L611-614 |  |
| 12.46 | 10.1 A: share of the 2.55 A rating | 66.06 % | 66 % [s47_pct_101] (+/-1 % (+/-1 %)) | +0.10 % (+0.06489 %) | PASS | DEC L611-614 |  |
| 12.47 | 13.5 A at D = 0.5: total ripple | 6.75 A | 6.75 A [s47_tot_135] (+/-1 % (+/-67.5 mA)) | +0.00 % (+0 A) | PASS | DEC L611-614 |  |
| 12.48 | 13.5 A: per capacitor | 2.25 A | 2.25 A [s47_cap_135] (+/-1 % (+/-22.5 mA)) | +0.00 % (+0 A) | PASS | DEC L611-614 |  |
| 12.49 | 13.5 A: share of the 2.55 A rating | 88.3 % | 88 % [s47_pct_135] (+/-1 % (+/-1 %)) | +0.35 % (+0.3046 %) | PASS | DEC L611-614 |  |
| 12.50 | UV_12V ripple, capacitive: 8 A x 0.25 / (25 kHz x 3 mF) | 26.67 mV | 27 mV [s47_rc] (+/-1 % (+/-1 mV)) | -1.23 % (-333.3 uV) | PASS | DEC L619 |  |
| 12.51 | UV_12V ripple, ESR: 8 A x 6 mOhm (pick) | 48 mV | 48 mV [s47_esr] (+/-1 % (+/-1 mV)) | +0.00 % (+0 V) | PASS | DEC L620 |  |
| 12.52 | Q5 current fall: gate current 2.8 V / 13 ohm (pick) | 215.4 mA | 220 mA [s47_ig] (+/-1 % (+/-10 mA)) | -2.10 % (-4.615 mA) | PASS | DEC L624 |  |
| 12.53 | Q5 current fall time (Qgs - Qg(th)) / that current | 27.86 ns | 28 ns [s47_tfall] (+/-1 % (+/-1 ns)) | -0.51 % (-142.9 ps) | PASS | DEC L624 |  |
| 12.54 | spike 5 nH x 8 A / fall time (pick) | 1.436 V | 1.4 V [s47_spk8] (+/-1 % (+/-100 mV)) | +2.56 % (+35.9 mV) | PASS | DEC L621 |  |
| 12.55 | spike at 13.5 A (pick) | 2.423 V | 2.4 V [s47_spk135] (+/-1 % (+/-100 mV)) | +0.96 % (+23.08 mV) | PASS | DEC L621 |  |
| 12.56 | Q5 drain peak at 8 A: 12.24 + VF(D4) + 20 nH x I / t_fall (pick) | 18.75 V | 18.8 V [s47_os8] (+/-1 % (+/-188 mV)) | -0.25 % (-46.41 mV) | PASS | DEC L625 |  |
| 12.57 | Q5 drain peak at 10.1 A: 12.24 + VF(D4) + 20 nH x I / t_fall (pick) | 20.35 V | 20.3 V [s47_os101] (+/-1 % (+/-203 mV)) | +0.22 % (+45.28 mV) | PASS | DEC L625 |  |
| 12.58 | Q5 drain peak at 13.5 A: 12.24 + VF(D4) + 20 nH x I / t_fall (pick) | 22.92 V | 22.9 V [s47_os135] (+/-1 % (+/-229 mV)) | +0.10 % (+22.31 mV) | PASS | DEC L625 |  |
| 12.59 | Q5 drain peak at 13.5 A under 40 V | 22.92 V | claim: < 40 V |  | PASS | DEC L625 |  |
| 12.60 | 4.3 repeats: cable ripple at 8 A, 25 kHz | 142.3 mA | 140 mA [s43_cable_rms] (+/-5 % (+/-10 mA)) | +1.62 % (+2.268 mA) | PASS | DEC L389 | cited figure 140 mA [s47_c25k]: same |

- Ripple split: odd harmonics of the 8 A square current (4001 terms), divided between 1 uH + 42 mOhm (cable) and 3 mF + 6 mOhm (bulk), the document's model.

### 13. Dimming frequency and the coarse bottom of the fade (decisions.md 6, 6.1 text)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 13.01 | PWM frequency 16 MHz / (TOP + 1) | 25 kHz | 25 kHz [s6_f] (+/-1 % (+/-250 Hz)) | +0.00 % (+0 Hz) | PASS | FACTS s5; DEC L770 |  |
| 13.02 | steps TOP + 1 | 640 counts | 640 counts [s6_steps] (+/-1 % (+/-6.4 counts)) | +0.00 % (+0 counts) | PASS | DEC L770 |  |
| 13.03 | one count = 1 / 16 MHz | 62.5 ns | 62.5 ns [s6_count] (+/-1 % (+/-625 ps)) | +0.00 % (+0 s) | PASS | DEC L788 |  |
| 13.04 | camera flicker in 1/60 s, 1/(f t), 1kHz | 6 % | 6 % [s6_cam_1k] (+/-1 % (+/-1 %)) | +0.00 % (+0 %) | PASS | DEC L779 |  |
| 13.05 | first fade step 1/steps, 1kHz | 0.00625 % | 0.006 % [s6_step_1k] (+/-1 % (+/-0.001 %)) | +4.17 % (+0.00025 %) | PASS | DEC L781 |  |
| 13.06 | camera flicker in 1/60 s, 1/(f t), 4kHz | 1.5 % | 1.5 % [s6_cam_4k] (+/-1 % (+/-0.1 %)) | +0.00 % (+0 %) | PASS | DEC L779 |  |
| 13.07 | first fade step 1/steps, 4kHz | 0.025 % | 0.025 % [s6_step_4k] (+/-1 % (+/-0.001 %)) | +0.00 % (+0 %) | PASS | DEC L781 |  |
| 13.08 | camera flicker in 1/60 s, 1/(f t), 25kHz | 0.24 % | 0.24 % [s6_cam_25k] (+/-1 % (+/-0.01 %)) | +0.00 % (+0 %) | PASS | DEC L779 |  |
| 13.09 | first fade step 1/steps, 25kHz | 0.1562 % | 0.156 % [s6_step_25k] (+/-1 % (+/-0.00156 %)) | +0.16 % (+0.00025 %) | PASS | DEC L781 |  |
| 13.10 | DUTY_MIN 2 counts: time | 125 ns | 125 ns [s61_dmin_t] (+/-1 % (+/-1.25 ns)) | +0.00 % (+0 s) | PASS | DEC L832 |  |
| 13.11 | DUTY_MIN 2 counts: share | 0.3125 % | 0.31 % [s61_dmin_pct] (+/-1 % (+/-0.01 %)) | +0.81 % (+0.0025 %) | PASS | DEC L832 |  |
| 13.12 | UV lead: 8 A needs L I / V with 12.24 V across 5 uH (pick) | 3.268 us | 3.3 us [s61_lead8] (+/-1 % (+/-100 ns)) | -0.97 % (-32.03 ns) | PASS | DEC L827 |  |
| 13.13 | that many counts | 52.29 counts | 52 counts [s61_cnt8] (+/-1 % (+/-1 counts)) | +0.55 % (+0.2876 counts) | PASS | DEC L827 |  |
| 13.14 | 6 A needs | 2.451 us | 2.5 us [s61_lead6] (+/-1 % (+/-100 ns)) | -1.96 % (-49.02 ns) | PASS | DEC L827 |  |
| 13.15 | that many counts | 39.22 counts | 39 counts [s61_cnt6] (+/-1 % (+/-1 counts)) | +0.55 % (+0.2157 counts) | PASS | DEC L827 |  |
| 13.16 | 50 counts as a share of 640 | 7.812 % | 8 % [s61_pct50] (+/-1 % (+/-1 %)) | -2.34 % (-0.1875 %) | PASS | DEC L827 |  |
| 13.17 | fridge lead 2 uH: 1 A builds in (pick) | 75.76 ns | 76 ns [s61_fr] (+/-1 % (+/-1 ns)) | -0.32 % (-242.4 ps) | PASS | DEC L828 |  |
| 13.18 | strip current after a 2-count pulse: 12.24 V x 125 ns / 5 uH | 306 mA | 300 mA [s61_i2] (+/-1 % (+/-100 mA)) | +2.00 % (+6 mA) | PASS | DEC L839 |  |
| 13.19 | Q5 switching at 25 kHz minus at 1 kHz, 8 A | 141.7 mW | 150 mW [s6_q5_more] (+/-1 % (+/-10 mW)) | -5.56 % (-8.347 mW) | PASS | DEC L784 |  |
| 13.20 | D4 at 25 kHz minus at 1 kHz, 8 A | 202.2 mW | 200 mW [s6_d4_more] (+/-1 % (+/-100 mW)) | +1.08 % (+2.159 mW) | PASS | DEC L784 |  |
| 13.21 | Q5 Tj rise from 1 kHz to 25 kHz is at most 8 C | 7.408 C | claim: <= 8 C |  | PASS | DEC L784 |  |
| 13.22 | 6 table repeats: Q5 at 8 A, 1 kHz, 50 C | 60.03 C | 60 C [s6_q5_1k] (+/-2 C) | +0.05 % (+0.02846 C) | PASS | DEC L774 | cited figure 60 C [s45_t50_1k]: same |
| 13.23 | 6 table repeats: Q5 at 8 A, 4 kHz | 60.95 C | 61 C [s6_q5_4k] (+/-2 C) | -0.07 % (-0.04553 C) | PASS | DEC L774 | cited figure 61 C [s45_t50_4k]: same |
| 13.24 | 6 table repeats: Q5 at 8 A, 25 kHz | 67.44 C | 67.4 C [s6_q5_25k] (+/-2 C) | +0.05 % (+0.03657 C) | PASS | DEC L774 | cited figure 67.4 C [s45_t50_25k]: same |
| 13.25 | 6 table repeats: D4 average, 1 kHz | 12.7 mA | 13 mA [s6_d4_1k] (+/-1 % (+/-1 mA)) | -2.32 % (-301.6 uA) | PASS | DEC L775 | cited figure 13 mA [s47_r2_avg1k]: same |
| 13.26 | 6 table repeats: D4 average, 4 kHz | 50.79 mA | 51 mA [s6_d4_4k] (+/-1 % (+/-1 mA)) | -0.40 % (-206.3 uA) | PASS | DEC L775 | cited figure 51 mA [s47_r2_avg4k]: same |
| 13.27 | 6 table repeats: D4 average, 25 kHz | 317.5 mA | 320 mA [s6_d4_25k] (+/-1 % (+/-10 mA)) | -0.79 % (-2.54 mA) | PASS | DEC L775 | cited figure 320 mA [s47_avg_8]: same |
| 13.28 | 6 table repeats: cable ripple, 1kHz | 2.914 A | 2.91 A [s6_cab_1k] (+/-5 % (+/-145.5 mA)) | +0.12 % (+3.522 mA) | PASS | DEC L777 | cited figure 2.91 A [s47_c1k]: same |
| 13.29 | 6 table repeats: bulk ripple, 1kHz | 2.852 A | 2.85 A [s6_blk_1k] (+/-5 % (+/-142.5 mA)) | +0.08 % (+2.417 mA) | PASS | DEC L778 | cited figure 2.85 A [s47_b1k]: same |
| 13.30 | 6 table repeats: cable ripple, 4kHz | 1.066 A | 1.06 A [s6_cab_4k] (+/-5 % (+/-53 mA)) | +0.59 % (+6.211 mA) | PASS | DEC L777 | cited figure 1.06 A [s47_c4k]: same |
| 13.31 | 6 table repeats: bulk ripple, 4kHz | 3.97 A | 3.96 A [s6_blk_4k] (+/-5 % (+/-198 mA)) | +0.26 % (+10.34 mA) | PASS | DEC L778 | cited figure 3.96 A [s47_b4k]: same |
| 13.32 | 6 table repeats: cable ripple, 25kHz | 142.3 mA | 140 mA [s6_cab_25k] (+/-5 % (+/-10 mA)) | +1.62 % (+2.268 mA) | PASS | DEC L777 | cited figure 140 mA [s47_c25k]: same |
| 13.33 | 6 table repeats: bulk ripple, 25kHz | 4.007 A | 3.99 A [s6_blk_25k] (+/-5 % (+/-199.5 mA)) | +0.44 % (+17.44 mA) | PASS | DEC L778 | cited figure 3.99 A [s47_b25k]: same |
| 13.34 | 6 table repeats: bulk share at 8 A | 52.33 % | 52 % [s6_blk_pct] (+/-1 % (+/-1 %)) | +0.63 % (+0.3286 %) | PASS | DEC L778 | cited figure 52 % [s47_pct_8]: same |

### 14. Minimum-duty table: time each FET is fully on for an n-count gate pulse (decisions.md 6.1)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 14.01 | n = 1, Q5 (NTMFS, 8 A), VDD 7.6 V, plateau 2.8 V (pick) | 16.97 ns | 17 ns [s61_q5_76_lo_1] (+/-5 ns) | -0.17 % (-28.92 ps) | PASS | DEC L812-821 |  |
| 14.02 | n = 1, Q5, VDD 7.6 V, plateau 2.6 V (pick) | 25.66 ns | 26 ns [s61_q5_76_hi_1] (+/-5 ns) | -1.29 % (-335.7 ps) | PASS | DEC L812-821 |  |
| 14.03 | n = 1, Q5 (NTMFS, 8 A), VDD 8.4 V, plateau 2.8 V (pick) | 31.75 ns | 32 ns [s61_q5_84_lo_1] (+/-5 ns) | -0.79 % (-251.5 ps) | PASS | DEC L812-821 |  |
| 14.04 | n = 1, Q5, VDD 8.4 V, plateau 2.6 V (pick) | 39.75 ns | 40 ns [s61_q5_84_hi_1] (+/-5 ns) | -0.63 % (-253.5 ps) | PASS | DEC L812-821 |  |
| 14.05 | n = 2, Q5 (NTMFS, 8 A), VDD 7.6 V, plateau 2.8 V (pick) | 112.5 ns | 112 ns [s61_q5_76_lo_2] (+/-5 ns) | +0.42 % (+470.1 ps) | PASS | DEC L812-821 |  |
| 14.06 | n = 2, Q5, VDD 7.6 V, plateau 2.6 V (pick) | 121.2 ns | 121 ns [s61_q5_76_hi_2] (+/-5 ns) | +0.21 % (+249.1 ps) | PASS | DEC L812-821 |  |
| 14.07 | n = 2, Q5 (NTMFS, 8 A), VDD 8.4 V, plateau 2.8 V (pick) | 126.4 ns | 126 ns [s61_q5_84_lo_2] (+/-5 ns) | +0.28 % (+354.3 ps) | PASS | DEC L812-821 |  |
| 14.08 | n = 2, Q5, VDD 8.4 V, plateau 2.6 V (pick) | 134.5 ns | 134 ns [s61_q5_84_hi_2] (+/-5 ns) | +0.36 % (+476.1 ps) | PASS | DEC L812-821 |  |
| 14.09 | n = 3, Q5 (NTMFS, 8 A), VDD 7.6 V, plateau 2.8 V (pick) | 187.5 ns | 187 ns [s61_q5_76_lo_3] (+/-5 ns) | +0.29 % (+541.8 ps) | PASS | DEC L812-821 |  |
| 14.10 | n = 3, Q5, VDD 7.6 V, plateau 2.6 V (pick) | 196.3 ns | 196 ns [s61_q5_76_hi_3] (+/-5 ns) | +0.18 % (+343.7 ps) | PASS | DEC L812-821 |  |
| 14.11 | n = 3, Q5 (NTMFS, 8 A), VDD 8.4 V, plateau 2.8 V (pick) | 201.2 ns | 201 ns [s61_q5_84_lo_3] (+/-5 ns) | +0.09 % (+184.9 ps) | PASS | DEC L812-821 |  |
| 14.12 | n = 3, Q5, VDD 8.4 V, plateau 2.6 V (pick) | 209.3 ns | 209 ns [s61_q5_84_hi_3] (+/-5 ns) | +0.16 % (+340.3 ps) | PASS | DEC L812-821 |  |
| 14.13 | n = 4, Q5 (NTMFS, 8 A), VDD 7.6 V, plateau 2.8 V (pick) | 255.9 ns | 256 ns [s61_q5_76_lo_4] (+/-5 ns) | -0.05 % (-122.5 ps) | PASS | DEC L812-821 |  |
| 14.14 | n = 4, Q5, VDD 7.6 V, plateau 2.6 V (pick) | 264.7 ns | 265 ns [s61_q5_76_hi_4] (+/-5 ns) | -0.12 % (-311.4 ps) | PASS | DEC L812-821 |  |
| 14.15 | n = 4, Q5 (NTMFS, 8 A), VDD 8.4 V, plateau 2.8 V (pick) | 269.4 ns | 269 ns [s61_q5_84_lo_4] (+/-5 ns) | +0.16 % (+423 ps) | PASS | DEC L812-821 |  |
| 14.16 | n = 4, Q5, VDD 8.4 V, plateau 2.6 V (pick) | 277.6 ns | 277 ns [s61_q5_84_hi_4] (+/-5 ns) | +0.21 % (+592.1 ps) | PASS | DEC L812-821 |  |
| 14.17 | n = 5, Q5 (NTMFS, 8 A), VDD 7.6 V, plateau 2.8 V (pick) | 321.3 ns | 321 ns [s61_q5_76_lo_5] (+/-5 ns) | +0.09 % (+288.7 ps) | PASS | DEC L812-821 |  |
| 14.18 | n = 5, Q5, VDD 7.6 V, plateau 2.6 V (pick) | 330.1 ns | 330 ns [s61_q5_76_hi_5] (+/-5 ns) | +0.03 % (+104.1 ps) | PASS | DEC L812-821 |  |
| 14.19 | n = 5, Q5 (NTMFS, 8 A), VDD 8.4 V, plateau 2.8 V (pick) | 334.8 ns | 335 ns [s61_q5_84_lo_5] (+/-5 ns) | -0.06 % (-211.3 ps) | PASS | DEC L812-821 |  |
| 14.20 | n = 5, Q5, VDD 8.4 V, plateau 2.6 V (pick) | 343 ns | 343 ns [s61_q5_84_hi_5] (+/-5 ns) | -0.01 % (-35.93 ps) | PASS | DEC L812-821 |  |
| 14.21 | n = 6, Q5 (NTMFS, 8 A), VDD 7.6 V, plateau 2.8 V (pick) | 385.3 ns | 385 ns [s61_q5_76_lo_6] (+/-5 ns) | +0.08 % (+289 ps) | PASS | DEC L812-821 |  |
| 14.22 | n = 6, Q5, VDD 7.6 V, plateau 2.6 V (pick) | 394.1 ns | 394 ns [s61_q5_76_hi_6] (+/-5 ns) | +0.03 % (+106.7 ps) | PASS | DEC L812-821 |  |
| 14.23 | n = 6, Q5 (NTMFS, 8 A), VDD 8.4 V, plateau 2.8 V (pick) | 398.8 ns | 399 ns [s61_q5_84_lo_6] (+/-5 ns) | -0.06 % (-233.7 ps) | PASS | DEC L812-821 |  |
| 14.24 | n = 6, Q5, VDD 8.4 V, plateau 2.6 V (pick) | 406.9 ns | 407 ns [s61_q5_84_hi_6] (+/-5 ns) | -0.01 % (-55.09 ps) | PASS | DEC L812-821 |  |
| 14.25 | n = 7, Q5 (NTMFS, 8 A), VDD 7.6 V, plateau 2.8 V (pick) | 448.6 ns | 448 ns [s61_q5_76_lo_7] (+/-5 ns) | +0.13 % (+574.8 ps) | PASS | DEC L812-821 |  |
| 14.26 | n = 7, Q5, VDD 7.6 V, plateau 2.6 V (pick) | 457.4 ns | 457 ns [s61_q5_76_hi_7] (+/-5 ns) | +0.09 % (+393.5 ps) | PASS | DEC L812-821 |  |
| 14.27 | n = 7, Q5 (NTMFS, 8 A), VDD 8.4 V, plateau 2.8 V (pick) | 462 ns | 462 ns [s61_q5_84_lo_7] (+/-5 ns) | +0.01 % (+40.36 ps) | PASS | DEC L812-821 |  |
| 14.28 | n = 7, Q5, VDD 8.4 V, plateau 2.6 V (pick) | 470.2 ns | 470 ns [s61_q5_84_hi_7] (+/-5 ns) | +0.05 % (+220.6 ps) | PASS | DEC L812-821 |  |
| 14.29 | n = 8, Q5 (NTMFS, 8 A), VDD 7.6 V, plateau 2.8 V (pick) | 511.5 ns | 511 ns [s61_q5_76_lo_8] (+/-5 ns) | +0.10 % (+489.7 ps) | PASS | DEC L812-821 |  |
| 14.30 | n = 8, Q5, VDD 7.6 V, plateau 2.6 V (pick) | 520.3 ns | 520 ns [s61_q5_76_hi_8] (+/-5 ns) | +0.06 % (+309 ps) | PASS | DEC L812-821 |  |
| 14.31 | n = 8, Q5 (NTMFS, 8 A), VDD 8.4 V, plateau 2.8 V (pick) | 524.9 ns | 525 ns [s61_q5_84_lo_8] (+/-5 ns) | -0.01 % (-50.88 ps) | PASS | DEC L812-821 |  |
| 14.32 | n = 8, Q5, VDD 8.4 V, plateau 2.6 V (pick) | 533.1 ns | 533 ns [s61_q5_84_hi_8] (+/-5 ns) | +0.02 % (+130.2 ps) | PASS | DEC L812-821 |  |
| 14.33 | n = 9, Q5 (NTMFS, 8 A), VDD 7.6 V, plateau 2.8 V (pick) | 574.2 ns | 574 ns [s61_q5_76_lo_9] (+/-5 ns) | +0.04 % (+209.7 ps) | PASS | DEC L812-821 |  |
| 14.34 | n = 9, Q5, VDD 7.6 V, plateau 2.6 V (pick) | 583 ns | 583 ns [s61_q5_76_hi_9] (+/-5 ns) | +0.01 % (+29.29 ps) | PASS | DEC L812-821 |  |
| 14.35 | n = 9, Q5 (NTMFS, 8 A), VDD 8.4 V, plateau 2.8 V (pick) | 587.7 ns | 587 ns [s61_q5_84_lo_9] (+/-5 ns) | +0.11 % (+665.9 ps) | PASS | DEC L812-821 |  |
| 14.36 | n = 9, Q5, VDD 8.4 V, plateau 2.6 V (pick) | 595.8 ns | 596 ns [s61_q5_84_hi_9] (+/-5 ns) | -0.03 % (-152.6 ps) | PASS | DEC L812-821 |  |
| 14.37 | n = 10, Q5 (NTMFS, 8 A), VDD 7.6 V, plateau 2.8 V (pick) | 636.8 ns | 637 ns [s61_q5_76_lo_10] (+/-5 ns) | -0.03 % (-173.4 ps) | PASS | DEC L812-821 |  |
| 14.38 | n = 10, Q5, VDD 7.6 V, plateau 2.6 V (pick) | 645.6 ns | 645 ns [s61_q5_76_hi_10] (+/-5 ns) | +0.10 % (+646.4 ps) | PASS | DEC L812-821 |  |
| 14.39 | n = 10, Q5 (NTMFS, 8 A), VDD 8.4 V, plateau 2.8 V (pick) | 650.3 ns | 650 ns [s61_q5_84_lo_10] (+/-5 ns) | +0.04 % (+281.1 ps) | PASS | DEC L812-821 |  |
| 14.40 | n = 10, Q5, VDD 8.4 V, plateau 2.6 V (pick) | 658.5 ns | 658 ns [s61_q5_84_hi_10] (+/-5 ns) | +0.07 % (+462.9 ps) | PASS | DEC L812-821 |  |
| 14.41 | n = 1, Q8 (NTMFS), VDD 7.6 V, plateau 2.4 V (the 4.4 pick for Q8) (pick) | 34.55 ns | 49 ns [s61_q8_76_1] |  | INFO | DEC L812-821 | Q8's plateau is not stated; 6.1 leaves these figures to the simulation (rev 3.3) |
| 14.42 | n = 1, Q8 (NTMFS), VDD 8.4 V, plateau 2.4 V (the 4.4 pick for Q8) (pick) | 48 ns | 61 ns [s61_q8_84_1] |  | INFO | DEC L812-821 | Q8's plateau is not stated; 6.1 leaves these figures to the simulation (rev 3.3) |
| 14.43 | n = 2, Q8 (NTMFS), VDD 7.6 V, plateau 2.4 V (the 4.4 pick for Q8) (pick) | 130.2 ns | 141 ns [s61_q8_76_2] |  | INFO | DEC L812-821 | Q8's plateau is not stated; 6.1 leaves these figures to the simulation (rev 3.3) |
| 14.44 | n = 2, Q8 (NTMFS), VDD 8.4 V, plateau 2.4 V (the 4.4 pick for Q8) (pick) | 142.9 ns | 152 ns [s61_q8_84_2] |  | INFO | DEC L812-821 | Q8's plateau is not stated; 6.1 leaves these figures to the simulation (rev 3.3) |
| 14.45 | n = 3, Q8 (NTMFS), VDD 7.6 V, plateau 2.4 V (the 4.4 pick for Q8) (pick) | 205.4 ns | 214 ns [s61_q8_76_3] |  | INFO | DEC L812-821 | Q8's plateau is not stated; 6.1 leaves these figures to the simulation (rev 3.3) |
| 14.46 | n = 3, Q8 (NTMFS), VDD 8.4 V, plateau 2.4 V (the 4.4 pick for Q8) (pick) | 217.8 ns | 226 ns [s61_q8_84_3] |  | INFO | DEC L812-821 | Q8's plateau is not stated; 6.1 leaves these figures to the simulation (rev 3.3) |
| 14.47 | n = 10, Q8 (NTMFS), VDD 7.6 V, plateau 2.4 V (the 4.4 pick for Q8) (pick) | 654.7 ns | 663 ns [s61_q8_76_10] |  | INFO | DEC L812-821 | Q8's plateau is not stated; 6.1 leaves these figures to the simulation (rev 3.3) |
| 14.48 | n = 10, Q8 (NTMFS), VDD 8.4 V, plateau 2.4 V (the 4.4 pick for Q8) (pick) | 666.9 ns | 674 ns [s61_q8_84_10] |  | INFO | DEC L812-821 | Q8's plateau is not stated; 6.1 leaves these figures to the simulation (rev 3.3) |
| 14.49 | Q8 is fully on at DUTY_MIN's neighbour, 1 count, VDD 7.6 V (6.1: fully on from 1 count) | 34.55 ns | claim: > 0 s |  | PASS | DEC 6.1 |  |
| 14.50 | Q8 is fully on at DUTY_MIN's neighbour, 1 count, VDD 8.4 V (6.1: fully on from 1 count) | 48 ns | claim: > 0 s |  | PASS | DEC 6.1 |  |

- Model: gate charged through ROH 7.5 + 10 + 2 ohm and discharged through ROL 1 + 10 + 2 ohm; charge to the plateau 12 nC x Vp / 3.0 V; plateau 4.5 nC; above it the 24-52 nC straight line (5.09 nF). Fully-on time = time past the end of the plateau, plus the fall back to it after the pulse. U7's delay cancels.
- Q8's gate-charge curve for this table is not stated in rev 3 (it is rev 2's calc2 section J); the plateau used here is the 2.4 V that section 4.4 picks for Q8.

### 15. Sound-board lines, U6, buttons, ring data, small resistors (decisions.md 4.1, 4.4, 5.1, 7.2-7.4, 8, 8.1, 9.1)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 15.01 | pull-low diode reverse when the Mega drives HIGH: 5 - 3.3 V | 1.7 V | 1.7 V [s73_rev] (+/-1 % (+/-100 mV)) | +0.00 % (+0 V) | PASS | DEC L885 |  |
| 15.02 | leakage that keeps the pin at 3.6 V or less: (3.6 - 3.3) / 100k | 3 uA | 3 uA [s73_ir] (+/-1 % (+/-1 uA)) | +0.00 % (+0 A) | PASS | VS1000; DEC L887 |  |
| 15.03 | 1N4148 leakage doubles every ... C (25 nA @ 25 C to 50 uA @ 150 C) | 11.4 C | 11.4 C [s73_dbl] (+/-1 % (+/-0.114 C)) | -0.01 % (-0.0009065 C) | PASS | 1N4148; DEC L888 |  |
| 15.04 | 1N4148 leakage at 60 C | 210 nA | 210 nA [s73_l60] (+/-2 % (+/-10 nA)) | +0.00 % (+4.406 pA) | PASS | 1N4148; DEC L888 |  |
| 15.05 | 1N4148 leakage at 85 C | 960.4 nA | 960 nA [s73_l85] (+/-2 % (+/-19.2 nA)) | +0.04 % (+360.8 pA) | PASS | 1N4148; DEC L888 |  |
| 15.06 | pin rise 0.96 uA x 100k | 96.04 mV | 100 mV [s73_dv] (+/-1 % (+/-100 mV)) | -3.96 % (-3.964 mV) | PASS | DEC L889 |  |
| 15.07 | pin at most 3.3 V + that | 3.396 V | 3.4 V [s73_pin] (+/-1 % (+/-100 mV)) | -0.12 % (-3.964 mV) | PASS | DEC L889 |  |
| 15.08 | margin on the leakage: 3 uA / 0.96 uA | 3.124 x | 3 x [s73_x] (+/-1 % (+/-1 x)) | +4.13 % (+0.1238 x) | PASS | DEC L889 |  |
| 15.09 | Mega LOW: diode current 3.3 V / 100k | 33 uA | 33 uA [s73_i_low] (+/-1 % (+/-1 uA)) | +0.00 % (+0 A) | PASS | DEC L893 |  |
| 15.10 | 1N4148 VF at 33 uA, 25 C: 0.43 V @ 28 uA (Fig. 2, quoted) + 2 x 26 mV x ln(33/28) (pick) | 438.4 mV | 440 mV [s73_vf25] (+/-2 % (+/-10 mV)) | -0.35 % (-1.555 mV) | PASS | DEC L895 |  |
| 15.11 | at 0 C, -2 mV/C (pick) | 490 mV | 490 mV [s73_vf0] (+/-1 % (+/-10 mV)) | +0.00 % (+0 V) | PASS | DEC L895 |  |
| 15.12 | LOW at the sound board: + 0.15 V for the unstated maximum (pick) | 640 mV | 640 mV [s73_vlow] (+/-1 % (+/-10 mV)) | +0.00 % (+0 V) | PASS | DEC L895 |  |
| 15.13 | VS1000 VIL 0.3 x 3.3 V | 990 mV | 990 mV [s73_vil] (+/-1 % (+/-10 mV)) | +0.00 % (+0 V) | PASS | VS1000; DEC L896 |  |
| 15.14 | margin | 350 mV | 350 mV [s73_m] (+/-10 mV) | +0.00 % (+0 V) | PASS | DEC L896 |  |
| 15.15 | RX LOW at the VS1000 through the board's own 1N4148 | 440 mV | 450 mV [s72_rx_low] (+/-20 % (+/-90 mV)) | -2.22 % (-10 mV) | PASS | DEC L859 |  |
| 15.16 | VS1000 VOH 0.7 x 3.3 V at -1 mA | 2.31 V | 2.31 V [s74_voh] (+/-1 % (+/-23.1 mV)) | +0.00 % (+0 V) | PASS | VS1000; DEC L914 |  |
| 15.17 | Mega VIH 0.6 x 5 V | 3 V | 3 V [s74_vih_mega] (+/-1 % (+/-100 mV)) | +0.00 % (+0 V) | PASS | M2560; DEC L914 |  |
| 15.18 | VS1000 VOH (2.31 V) clears U6's VIH 2.0 V | 2.31 V | claim: >= 2 V |  | PASS | AHCT125; DEC L915 |  |
| 15.19 | U6 VOH at -8 mA, VCC 4.5 V (3.8 V) clears the Mega's VIH at VCC 4.5 V | 3.8 V | claim: >= 2.7 V |  | PASS | AHCT125; M2560 |  |
| 15.20 | U6 VOH at -50 uA, VCC 4.5 V (4.4 V) clears the Mega's VIH at VCC 5.5 V (U6 and the Mega share +5V_MEGA) | 4.4 V | claim: >= 3.3 V |  | PASS | AHCT125; M2560 |  |
| 15.21 | load on the VS1000 TX: 3.3 V / 470k | 7.021 uA | 7 uA [s74_load] (+/-1 % (+/-1 uA)) | +0.30 % (+21.28 nA) | PASS | DEC L915 |  |
| 15.22 | a wrong OUTPUT on D19/A0 into the buffer: 5 V / 1k | 5 mA | 5 mA [s74_i_r29] (+/-1 % (+/-1 mA)) | +0.00 % (+0 A) | PASS | DEC L916 |  |
| 15.23 | that is under the 40 mA pin limit | 5 mA | claim: < 40 mA |  | PASS | M2560 |  |
| 15.24 | undriven ACT: 3.3 x 470k / (470k + 100k) | 2.721 V | 2.72 V [s74_act] (+/-1 % (+/-27.2 mV)) | +0.04 % (+1.053 mV) | PASS | DEC L920 |  |
| 15.25 | above VIH by | 721.1 mV | 720 mV [s74_act_m] (+/-10 mV) | +0.15 % (+1.053 mV) | PASS | DEC L920 |  |
| 15.26 | with 220k | 2.269 V | 2.27 V [s74_a220] (+/-1 % (+/-22.7 mV)) | -0.06 % (-1.25 mV) | PASS | DEC L921 |  |
| 15.27 | above VIH by | 268.7 mV | 270 mV [s74_a220_m] (+/-10 mV) | -0.46 % (-1.25 mV) | PASS | DEC L921 |  |
| 15.28 | sound board unplugged: 1 uA x 470k | 470 mV | 470 mV [s74_unpl] (+/-1 % (+/-10 mV)) | +0.00 % (+0 V) | PASS | AHCT125; DEC L923 |  |
| 15.29 | with 1M | 1 V | 1 V [s74_unpl1m] (+/-1 % (+/-1 V)) | +0.00 % (+0 V) | PASS | DEC L923 |  |
| 15.30 | load on the VS1000 TX (7.4 repeats) | 7.021 uA | 7 uA [s74_load2] (+/-1 % (+/-1 uA)) | +0.30 % (+21.28 nA) | PASS | DEC L925 |  |
| 15.31 | pressed: 4.7k x 20 uA (warm BAT85, assumed) (pick) | 94 mV | 90 mV [s8_low] (+/-1 % (+/-10 mV)) | +4.44 % (+4 mV) | PASS | DEC L965 |  |
| 15.32 | Mega VIL 0.3 x 5 V | 1.5 V | 1.5 V [s8_vil] (+/-1 % (+/-100 mV)) | +0.00 % (+0 V) | PASS | M2560; DEC L965 |  |
| 15.33 | filter 4.7k x 100 nF | 470 us | 470 us [s8_filt] (+/-1 % (+/-10 us)) | +0.00 % (+0 s) | PASS | DEC L966 |  |
| 15.34 | BAT85 VF at that current, log line 0.32 V @ 1 mA to 0.40 V @ 10 mA | 367.9 mV | 360 mV [s8_vf] (+/-20 mV) | +2.19 % (+7.868 mV) | PASS | BAT85; DEC L968 | +/-0.02 V: the document does not say how it read 0.36 V between the two points |
| 15.35 | 24 V on BTN_EXT: R32 current (24 - 5 - VF) / 4.7k | 3.964 mA | 4 mA [s8_i32] (+/-1 % (+/-100 uA)) | -0.89 % (-35.72 uA) | PASS | DEC L968 |  |
| 15.36 | pin under VCC + 0.4 V (13) with that current | 367.9 mV | claim: < 400 mV |  | PASS | DEC L1202 |  |
| 15.37 | pin under VCC + 0.5 V (ATmega absolute maximum) | 367.9 mV | claim: < 500 mV |  | PASS | M2560 |  |
| 15.38 | R31 current (24 - 5) / 10k | 1.9 mA | 1.9 mA [s8_i31] (+/-1 % (+/-100 uA)) | +0.00 % (+0 A) | PASS | DEC L969 |  |
| 15.39 | total into +5V_MEGA | 5.864 mA | 5.9 mA [s8_itot] (+/-1 % (+/-100 uA)) | -0.61 % (-35.72 uA) | PASS | DEC L969 |  |
| 15.40 | R31 power | 36.1 mW | 36 mW [s8_p31] (+/-1 % (+/-1 mW)) | +0.28 % (+100 uW) | PASS | DEC L970 |  |
| 15.41 | R32 power | 73.86 mW | 74 mW [s8_p32] (+/-1 % (+/-1 mW)) | -0.19 % (-136.9 uW) | PASS | DEC L970 |  |
| 15.42 | 12 V on the wire: R32 current | 1.419 mA | 1.4 mA [s8_i12] (+/-1 % (+/-100 uA)) | +1.34 % (+18.79 uA) | PASS | DEC L971 |  |
| 15.43 | WS2812B VIH at 5.2 V: 0.7 x 5.2 | 3.64 V | 3.64 V [s81_vih] (+/-1 % (+/-36.4 mV)) | +0.00 % (+0 V) | PASS | WS2812B; DEC L992 |  |
| 15.44 | U4 VOH 3.8 V min (VCC 4.5 V, -8 mA) clears VIH at VDD 4.8 V (0.7 x 4.8 = 3.36 V) | 3.8 V | claim: >= 3.36 V |  | PASS | AHCT125; WS2812B |  |
| 15.45 | ring data edge 330 ohm x 215 pF (pick) | 70.95 ns | 71 ns [s81_tau] (+/-1 % (+/-1 ns)) | -0.07 % (-50 ps) | PASS | DEC L993 |  |
| 15.46 | UV PWM HIGH at INA: 5 x 10k / 11k | 4.545 V | 4.55 V [s44_ina] (+/-1 % (+/-45.5 mV)) | -0.10 % (-4.545 mV) | PASS | DEC L428 |  |
| 15.47 | INA above UCC27524A VIN_H max 2.3 V | 4.545 V | claim: > 2.3 V |  | PASS | UCC27524A 5.5 |  |
| 15.48 | V8_REG's 7.6 V minimum clears U7's 4.65 V UVLO max by | 2.95 V | 2.9 V [s44_uvlo_clear] (+/-100 mV) | +1.72 % (+50 mV) | PASS | UCC27524A; DEC L431 |  |
| 15.49 | R11 (LED2) at 12.24 V: (12.24 - 2) / 4.7k (pick) | 2.179 mA | 2.2 mA [s41_r11_i] (+/-1 % (+/-100 uA)) | -0.97 % (-21.28 uA) | PASS | DEC L331 |  |
| 15.50 | R11 power at 12.24 V | 22.31 mW | 22 mW [s41_r11_p] (+/-1 % (+/-1 mW)) | +1.41 % (+310.1 uW) | PASS | DEC L331 |  |
| 15.51 | R11 with 24 V into UV OUT: current | 4.681 mA | 4.7 mA [s41_r11_i24] (+/-1 % (+/-100 uA)) | -0.41 % (-19.15 uA) | PASS | DEC L331 |  |
| 15.52 | R11 with 24 V into UV OUT: power | 103 mW | 103 mW [s41_r11_p24] (+/-1 % (+/-1.03 mW)) | -0.02 % (-21.28 uW) | PASS | DEC L331 |  |
| 15.53 | R16 (LED3) at 26.4 V: current | 2.44 mA | 2.4 mA [s51_r16_i] (+/-1 % (+/-100 uA)) | +1.67 % (+40 uA) | PASS | DEC L660 |  |
| 15.54 | R16 power | 59.54 mW | 60 mW [s51_r16_p] (+/-1 % (+/-1 mW)) | -0.77 % (-464 uW) | PASS | DEC L660 |  |
| 15.55 | VIN_SENSE at VIN_PROT 8.27 V | 1.491 V | 1.49 V [s91_vs9_lo] (+/-1 % (+/-14.9 mV)) | +0.09 % (+1.311 mV) | PASS | DEC L1019 |  |
| 15.56 | VIN_SENSE at 9.45 V | 1.704 V | 1.7 V [s91_vs9_hi] (+/-1 % (+/-17 mV)) | +0.24 % (+4.098 mV) | PASS | DEC L1019 |  |
| 15.57 | VIN_SENSE at 12.24 V | 2.207 V | 2.21 V [s91_vs12] (+/-1 % (+/-22.1 mV)) | -0.13 % (-2.787 mV) | PASS | DEC L1020 |  |
| 15.58 | VIN_SENSE at 16.82 V | 3.033 V | 3.03 V [s91_vs_max] (+/-1 % (+/-30.3 mV)) | +0.10 % (+3.115 mV) | PASS | DEC L1021 |  |
| 15.59 | a Mega pin driving Q5's gate through 10 ohm: 5 V / 10 ohm (pin resistance not stated) | 500 mA | - |  | INFO | DEC L438 | the document says 'up to 50 mA'; with only the 10 ohm the bound is 0.5 A. Either way over the 40 mA pin limit, so the conclusion stands |

### 16. Mis-plug matrix: every calculated figure in the Number column (decisions.md 11)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 16.01 | row 1: VIN_PROT | 8.27 V | 8.27 V [s11_r1_vp] (+/-1 % (+/-82.7 mV)) | +0.00 % (+0 V) | PASS | DEC L1106 | cited figure 8.27 V [s23_vin_prot]: same |
| 16.02 | row 1: VIN_MEGA min | 7.182 V | 7.18 V [s11_r1_vm] (+/-1 % (+/-71.8 mV)) | +0.02 % (+1.732 mV) | PASS | DEC L1106 | cited figure 7.18 V [s23_a]: same |
| 16.03 | row 3: U11 loss at 12.24 V, 0.2 A | 1.235 W | 1.24 W [s11_r3_p] (+/-1 % (+/-12.4 mW)) | -0.41 % (-5.024 mW) | PASS | DEC L1108 | cited figure 1.24 W [s23_p1224]: same |
| 16.04 | row 3: U11 Tj 50 C air | 111.7 C | 112 C [s11_r3_t50] (+/-1 C) | -0.22 % (-0.2512 C) | PASS | DEC L1108 | cited figure 112 C [s23_t1224_50]: same |
| 16.05 | row 3: U11 Tj 60 C air | 121.7 C | 122 C [s11_r3_t60] (+/-1 C) | -0.21 % (-0.2512 C) | PASS | DEC L1108 | cited figure 122 C [s23_t1224_60]: same |
| 16.06 | row 3: at 0.1 A, 50 C | 88.55 C | 89 C [s11_r3_t50b] (+/-1 C) | -0.51 % (-0.4512 C) | PASS | DEC L1108 | cited figure 89 C [s23_t1224b_50]: same |
| 16.07 | row 3: at 0.1 A, 60 C | 98.55 C | 99 C [s11_r3_t60b] (+/-1 C) | -0.46 % (-0.4512 C) | PASS | DEC L1108 | cited figure 99 C [s23_t1224b_60]: same |
| 16.08 | row 3: Mega regulator 50 C air, 0.1 A | 85.2 C | 85 C [s11_r3_mr] (+/-1 C) | +0.24 % (+0.2 C) | PASS | DEC L1108 | cited figure 85 C [s23_mr50]: same |
| 16.09 | row 5: margin to 21.6 V | 4.779 V | 4.78 V [s11_r5] (+/-10 mV) | -0.02 % (-761.7 uV) | PASS | DEC L1110 | cited figure 4.78 V [s22_m216]: same |
| 16.10 | row 6: VS at -26.4 V within the -65 V rating | -26.4 V | claim: > -65 V |  | PASS | LM74502; DEC L1111 |  |
| 16.11 | row 9: 9 V on the UV strip, at most the adapter maximum | 9.45 V | 9.45 V [s11_r9] (+/-1 % (+/-94.5 mV)) | +0.00 % (+0 V) | PASS | GST18A; DEC L1114 |  |
| 16.12 | row 11: margin to 21.6 V | 4.779 V | 4.78 V [s11_r11] (+/-10 mV) | -0.02 % (-761.7 uV) | PASS | DEC L1116 | cited figure 4.78 V [s42_m216]: same |
| 16.13 | row 13: fridge trip min | 30.08 V | 30.08 V [s11_r13_trip] (+/-1 % (+/-300.8 mV)) | +0.01 % (+4.1 mV) | PASS | DEC L1118 | cited figure 30.08 V [s52_trip_min]: same |
| 16.14 | row 13: fridge release min | 27.45 V | 27.45 V [s11_r13_rel] (+/-1 % (+/-274.5 mV)) | +0.00 % (+391.9 uV) | PASS | DEC L1118 | cited figure 27.45 V [s52_rel_min]: same |
| 16.15 | row 16: F3 trips at | 3.7 A | 3.7 A [s11_r16_trip] (+/-1 % (+/-100 mA)) | +0.00 % (+0 A) | PASS | MFR; DEC L1121 |  |
| 16.16 | row 18: S12 charges C15-C17 through Q5's body diode, 12.24 V - 0.7 V (pick) | 11.54 V | 11.5 V [s11_r18_v12] (+/-300 mV) | +0.35 % (+40 mV) | PASS | DEC L1123 | +/-0.3 V: body-diode drop not stated |
| 16.17 | row 18: S9, 9.45 V - 0.7 V (pick) | 8.75 V | 8.8 V [s11_r18_v9] (+/-300 mV) | -0.57 % (-50 mV) | PASS | DEC L1123 |  |
| 16.18 | row 18: S9 reversed hiccups at up to 3 A through D4: 3 A x VF(3 A) | 1.71 W | 2 W [s11_r18_d4_s9] (+/-20 % (+/-1 W)) | -14.50 % (-290 mW) | PASS | DEC L1123 |  |
| 16.19 | row 18: S12 reversed, 13.5 A through D4 (VF line extended) | 13.37 W | 13 W [s11_r18_d4_s12] (+/-1 % (+/-1 W)) | +2.81 % (+365 mW) | PASS | DEC L1123 |  |
| 16.20 | row 19: C15-C17 charged by S24 through Q5's body diode, 24 V - 0.7 V (pick) | 23.3 V | 23.3 V [s11_r19_v] (+/-1 % (+/-233 mV)) | +0.00 % (+0 V) | PASS | DEC L1124 |  |
| 16.21 | row 19: at the assumed 26.4 V (pick) | 25.7 V | 25.7 V [s11_r19_vmax] (+/-1 % (+/-257 mV)) | +0.00 % (+0 V) | PASS | DEC L1124 |  |
| 16.22 | row 19: under the capacitors' 35 V | 25.7 V | claim: < 35 V |  | PASS | DEC L1124 |  |
| 16.23 | row 19: R11 at the row's own 25.7 V: (25.7 - 2)^2 / 4.7k | 119.5 mW | 120 mW [s11_r19_r11] (+/-1 % (+/-1.2 mW)) | -0.41 % (-491.5 uW) | PASS | DEC L1124 |  |
| 16.24 | row 19: R11 under 0.25 W at 25.7 V | 119.5 mW | claim: < 250 mW |  | PASS | DEC L29 |  |
| 16.25 | row 20: S24's 1.5 A x 0.5 V | 750 mW | 750 mW [s11_r20_w] (+/-1 % (+/-10 mW)) | +0.00 % (+0 W) | PASS | DEC L1125 |  |
| 16.26 | row 21: C22 charge 1/2 x 220 uF x 26.4^2 | 76.67 mJ | 77 mJ [s11_r21_e] (+/-1 % (+/-1 mJ)) | -0.43 % (-334.4 uJ) | PASS | DEC L1126 |  |
| 16.27 | row 22: 1.5 A x 0.5 V | 750 mW | 750 mW [s11_r22_w] (+/-1 % (+/-10 mW)) | +0.00 % (+0 W) | PASS | DEC L1127 |  |
| 16.28 | row 23: S12 charges C22 through F4 and Q8's body diode, 12.24 V - 0.7 V (pick) | 11.54 V | 11.3 V [s11_r23_v] (+/-300 mV) | +2.12 % (+240 mV) | PASS | DEC L1128 |  |
| 16.29 | row 24: F4 trips within | 4.084 s | 4.1 s [s11_r24_t] (+/-1 % (+/-100 ms)) | -0.38 % (-15.53 ms) | PASS | DEC L1129 | cited figure 4.1 s [s53_f4_t]: same |
| 16.30 | row 24: D8 heat at 13.5 A, VF 1.0 V | 13.5 W | 13 W [s11_r24_w] (+/-1 % (+/-1 W)) | +3.85 % (+500 mW) | PASS | DEC L1129 | cited figure 13 W [s53_d8_w]: same |
| 16.31 | row 25: S9 reversed on bare wires: 3 A x VF(3 A) at most 2 W | 1.71 W | claim: <= 2 W |  | PASS | DEC L1130 |  |
| 16.32 | row 26: V8_REG at 60 C | 2.929 V | 2.9 V [s11_r26_v8] (+/-2 % (+/-100 mV)) | +0.99 % (+28.64 mV) | PASS | DEC L1131 | cited figure 2.9 V [s24_v8]: same |
| 16.33 | row 27: Mega regulator rise (11.3 - 5) x 0.1 x 110 | 69.3 C | 69 C [s11_r27_rise] (+/-1 C) | +0.43 % (+0.3 C) | PASS | LD1117; DEC L1132 |  |
| 16.34 | row 28: D7 reverse with SETUP on | 15.7 V | 15.7 V [s11_r28_on] (+/-1 % (+/-157 mV)) | +0.00 % (+0 V) | PASS | DEC L1133 | cited figure 15.7 V [s24_rev_on]: same |
| 16.35 | row 31: board return current from 12 V (5 V loads + U11 input) | 1.302 A | 1.4 A [s11_r31_i] (+/-20 % (+/-280 mA)) | -6.97 % (-97.54 mA) | PASS | DEC L1159 |  |
| 16.36 | row 31: NT1 width for 2 A, 10 C rise | 0.7814 mm | 0.78 mm [s11_r31_w] (+/-3 % (+/-0.0234 mm)) | +0.18 % (+0.001411 mm) | PASS | DEC L1160 | cited figure 0.78 mm [s44_nt]: same |
| 16.37 | row 41: charge-sharing loss C22 -> C15-C17 at 24 V: 1/2 Cs V^2 (pick) | 59.29 mJ | 59 mJ [s11_r41_loss] (+/-20 % (+/-11.8 mJ)) | +0.49 % (+287.3 uJ) | PASS | DEC L1145 |  |
| 16.38 | row 41: the same at the row's own 26.4 V | 71.74 mJ | 59 mJ [s11_r41_loss] |  | INFO | DEC L1145 | the 59 mJ is the 24 V figure |
| 16.39 | row 41: S24 then charges both to 26.4 V at 1.5 A (pick) | 52.88 ms | 50 ms [s11_r41_t] (+/-20 % (+/-10 ms)) | +5.77 % (+2.883 ms) | PASS | DEC L1145 |  |
| 16.40 | row 41: stored at most 1/2 x 3.22 mF x 26.4^2 | 1.122 J | 1.1 J [s11_r41_e] (+/-1 % (+/-100 mJ)) | +2.01 % (+22.11 mJ) | PASS | DEC L1145 |  |
| 16.41 | row 41: C15-C18 + C22 + C23 | 3.226 mF | 3.22 mF [s11_r41_c] (+/-1 % (+/-32.2 uF)) | +0.18 % (+5.7 uF) | PASS | DEC L1145 |  |
| 16.42 | two supplies: S12 sees at most the UV trip window, low end | 13.98 V | 14 V [s11_two_lo] (+/-1 % (+/-140 mV)) | -0.14 % (-19.87 mV) | PASS | DEC L1155 | cited figure 13.98 V [s42_trip_min]: same |
| 16.43 | two supplies: high end | 16.82 V | 16.8 V [s11_two_hi] (+/-1 % (+/-168 mV)) | +0.12 % (+20.76 mV) | PASS | DEC L1155 | cited figure 16.82 V [s42_trip_max]: same |

### 17. Drain-to-gate coupling at plug-in, U7 unpowered (decisions.md 4.4, 12)

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 17.01 | Crss(V) fit: c0 / (1 + V/Vj)^m, exponent m | 1.821 x | - |  | INFO | this file; DEC L464, L498 | Vj = 6.46 V; passes 500 pF @ 0 V, 28 pF @ 25 V, 2.9 nC @ 26.4 V |
| 17.02 | Q8: FR_24V to 26.4 V with a 1 us time constant, peak VGS (pick) | 738.4 mV | 710 mV [s44_vgs_1us] (+/-100 mV) | +4.01 % (+28.45 mV) | PASS | DEC L499 |  |
| 17.03 | Q8: 44 us (cable-limited re-plug) (pick) | 397.7 mV | 370 mV [s44_vgs_44us] (+/-100 mV) | +7.47 % (+27.66 mV) | PASS | DEC L499 |  |
| 17.04 | Q8: first-plug-in ramp (I_GATE / C33) | 8.398 mV | 9 mV [s44_vgs_first] (+/-1 mV) | -6.69 % (-602.2 uV) | PASS | DEC L499 | band = the printed digit only: a +/-0.1 V band could not fail on a 9 mV figure |
| 17.05 | Q8 with R15 = 4.7k, 1 us | 700.5 mV | 680 mV [s44_vgs_47k] (+/-100 mV) | +3.02 % (+20.52 mV) | PASS | DEC L501 |  |
| 17.06 | Q8 1 us peak cannot exceed Q/Cgs = 2.9 nC / 3.6 nF | 738.4 mV | claim: <= 805.6 mV |  | PASS | charge bound |  |
| 17.07 | VGS(th) min at 60 C: 1.2 V - 5 mV/C x 35 C | 1.025 V | 1 V [s44_vth60] (+/-5 % (+/-100 mV)) | +2.50 % (+25 mV) | PASS | DEC L500; QUOTED |  |
| 17.08 | Q8 margin to it, 1 us case | 286.6 mV | 300 mV [s44_cpl_margin] (+/-100 mV) | -4.48 % (-13.45 mV) | PASS | DEC L500 |  |
| 17.09 | UV first-plug-in slope I_GATE / C14 | 272.7 V/s | 270 V/s [s12_uv_slope] (+/-1 % (+/-10 V/s)) | +1.01 % (+2.727 V/s) | PASS | DEC L1169 |  |
| 17.10 | Q5 re-plug edge 84 mOhm x 3 mF (pick) | 252 us | 250 us [s12_replug_tau] (+/-1 % (+/-10 us)) | +0.80 % (+2 us) | PASS | DEC L1169 |  |
| 17.11 | Q5: first-plug-in ramp | 1.34 mV | 10 mV [s12_q5_first] (+/-10 mV) | -86.60 % (-8.66 mV) | PASS | DEC L1169 | band = the printed digit only; the document's 0.01 V is an upper figure, this model gives about 1.3 mV |
| 17.12 | Q5: 0.25 ms re-plug edge (pick) | 113.9 mV | 110 mV [s12_q5_replug] (+/-100 mV) | +3.51 % (+3.858 mV) | PASS | DEC L1169 |  |
| 17.13 | Q5: 44 us edge (pick) | 272.6 mV | 260 mV [s12_q5_44] (+/-100 mV) | +4.86 % (+12.64 mV) | PASS | DEC L1169 |  |
| 17.14 | Q5: 1 us edge (pick) | 571.2 mV | 540 mV [s12_q5_1us] (+/-100 mV) | +5.78 % (+31.19 mV) | PASS | DEC L1169 |  |
| 17.15 | Q5: S24 in J7 (23.3 V), 1 us (pick) | 714 mV | 690 mV [s12_q5_s24] (+/-100 mV) | +3.48 % (+24.01 mV) | PASS | DEC L1169 |  |
| 17.16 | Q5 S24 case cannot exceed Q(23.3 V)/Cgs | 714 mV | claim: <= 781.2 mV |  | PASS | charge bound |  |
| 17.17 | Q5 margin to 1.0 V at 60 C, worst case | 311 mV | 310 mV [s12_margin] (+/-100 mV) | +0.32 % (+993.9 uV) | PASS | DEC L1169 |  |

- Gate node: (Cgs + Crss) dVg/dt = Crss dVd/dt - Vg/R, with Cgs 3.6 nF (as the document takes it) and Crss(V) fitted to the three read-offs the document quotes (Fig. 7 is not in sources/).

### 18. Section 13 limit rows: each estimate against my value and against the section it cites

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 18.01 | SETUP trip min | 13.98 V | 13.98 V [s13_setup_trip_lo] (+/-1 % (+/-139.8 mV)) | +0.00 % (+130.7 uV) | PASS | DEC L1188 | cited figure 13.98 V [s22_trip_min]: same |
| 18.02 | SETUP trip max | 16.82 V | 16.82 V [s13_setup_trip_hi] (+/-1 % (+/-168.2 mV)) | +0.00 % (+761.7 uV) | PASS | DEC L1188 | cited figure 16.82 V [s22_trip_max]: same |
| 18.03 | SETUP release min | 12.76 V | 12.75 V [s13_setup_rel] (+/-1 % (+/-127.5 mV)) | +0.05 % (+6.236 mV) | PASS | DEC L1188 | cited figure 12.75 V [s22_rel_min]: same |
| 18.04 | UV trip min | 13.98 V | 13.98 V [s13_uv_trip_lo] (+/-1 % (+/-139.8 mV)) | +0.00 % (+130.7 uV) | PASS | DEC L1189 | cited figure 13.98 V [s42_trip_min]: same |
| 18.05 | UV trip max | 16.82 V | 16.82 V [s13_uv_trip_hi] (+/-1 % (+/-168.2 mV)) | +0.00 % (+761.7 uV) | PASS | DEC L1189 | cited figure 16.82 V [s42_trip_max]: same |
| 18.06 | UV release min | 12.76 V | 12.75 V [s13_uv_rel] (+/-1 % (+/-127.5 mV)) | +0.05 % (+6.236 mV) | PASS | DEC L1189 | cited figure 12.75 V [s42_rel_min]: same |
| 18.07 | UV load dump | 146.1 mV | 150 mV [s13_uv_ld] (+/-1 % (+/-10 mV)) | -2.63 % (-3.941 mV) | PASS | DEC L1189 | cited figure 150 mV [s42_ld_dv]: same |
| 18.08 | rev 3.1: UV_12V fed through J2 stays under 16.9 V (it can reach the trip max) | 16.82 V | claim: <= 16.9 V |  | PASS | DEC L1189 |  |
| 18.09 | rev 3.1: rows 19 and 41, up to 26.4 V on C15-C17, under their 35 V | 26.4 V | claim: < 35 V |  | PASS | DEC L1189 |  |
| 18.10 | FRIDGE trip min | 30.08 V | 30.08 V [s13_fr_trip_lo] (+/-1 % (+/-300.8 mV)) | +0.01 % (+4.1 mV) | PASS | DEC L1190 | cited figure 30.08 V [s52_trip_min]: same |
| 18.11 | FRIDGE trip max | 36.28 V | 36.28 V [s13_fr_trip_hi] (+/-1 % (+/-362.8 mV)) | +0.01 % (+3.259 mV) | PASS | DEC L1190 | cited figure 36.28 V [s52_trip_max]: same |
| 18.12 | FRIDGE release min | 27.45 V | 27.45 V [s13_fr_rel] (+/-1 % (+/-274.5 mV)) | +0.00 % (+391.9 uV) | PASS | DEC L1190 | cited figure 27.45 V [s52_rel_min]: same |
| 18.13 | inrush SETUP at I_GATE max | 749 mA | 750 mA [s13_inr_setup] (+/-1 % (+/-10 mA)) | -0.13 % (-1 mA) | PASS | DEC L1193 | cited figure 750 mA [s21_inr_max]: same |
| 18.14 | inrush UV at I_GATE max | 1.05 A | 1.05 A [s13_inr_uv] (+/-1 % (+/-10.5 mA)) | +0.00 % (+0 A) | PASS | DEC L1193 | cited figure 1.05 A [s42_inr_max]: same |
| 18.15 | inrush FRIDGE at I_GATE max | 515.7 mA | 520 mA [s13_inr_fr] (+/-1 % (+/-10 mA)) | -0.83 % (-4.333 mA) | PASS | DEC L1193 | cited figure 520 mA [s51_inr_max]: same |
| 18.16 | R x C SETUP | 220 ms | 220 ms [s13_rc_setup] (+/-1 % (+/-10 ms)) | +0.00 % (+0 s) | PASS | DEC L1193 | cited figure 220 ms [s21_tau38]: same |
| 18.17 | energy Q1 | 16.03 mJ | 16 mJ [s13_e_q1] (+/-1 % (+/-1 mJ)) | +0.19 % (+30.48 uJ) | PASS | DEC L1193 | cited figure 16 mJ [s44_e_q1]: same |
| 18.18 | energy Q6 | 77.01 mJ | 77 mJ [s13_e_q6] (+/-1 % (+/-1 mJ)) | +0.02 % (+14.08 uJ) | PASS | DEC L1193 | cited figure 77 mJ [s44_e_q6]: same |
| 18.19 | energy Q3 | 224.7 mJ | 220 mJ [s13_e_q3] (+/-1 % (+/-10 mJ)) | +2.15 % (+4.726 mJ) | PASS | DEC L1193 | cited figure 220 mJ [s42_e]: same |
| 18.20 | F2 re-plug cable 2 x 42 mOhm | 84 mohm | 84 mohm [R_REPLUG] (+/-1 % (+/-1 mohm)) | +0.00 % (+0 ohm) | PASS | DEC L1193 |  |
| 18.21 | VIN_PROT | 8.27 V | 8.27 V [s13_vin_prot] (+/-1 % (+/-82.7 mV)) | +0.00 % (+0 V) | PASS | DEC L1195 | cited figure 8.27 V [s23_vin_prot]: same |
| 18.22 | U11 output current | 213.4 mA | 214 mA [s13_u11_iout] (+/-1 % (+/-2.14 mA)) | -0.28 % (-600 uA) | PASS | DEC L1196 | cited figure 214 mA [s23_iout]: same |
| 18.23 | U11 Tj at 12.24 V, 0.214 A, 60 C air | 121.7 C | 122 C [s13_u11_tj] (+/-1 C) | -0.21 % (-0.2512 C) | PASS | DEC L1196 | cited figure 122 C [s23_t1224_60]: same |
| 18.24 | V8_REG with SETUP off, 60 C | 2.929 V | 2.9 V [s13_v8] (+/-2 % (+/-100 mV)) | +0.99 % (+28.64 mV) | PASS | DEC L1197 | cited figure 2.9 V [s24_v8]: same |
| 18.25 | VIN_MEGA low end | 7.182 V | 7.18 V [s13_vm_lo] (+/-1 % (+/-71.8 mV)) | +0.02 % (+1.732 mV) | PASS | DEC L1198 | cited figure 7.18 V [s23_a]: same |
| 18.26 | VIN_MEGA high end | 8.2 V | 8.2 V [s13_vm_hi] (+/-1 % (+/-100 mV)) | +0.00 % (+0 V) | PASS | DEC L1198 | cited figure 8.2 V [s23_vmega_max]: same |
| 18.27 | +5V worst | 1.263 A | 1.263 A [s13_5v] (+/-1 % (+/-12.63 mA)) | +0.00 % (+0 A) | PASS | DEC L1199 | cited figure 1.263 A [s32_u3]: same |
| 18.28 | +5V_SFX worst | 1 A | 1 A [s13_5vsfx] (+/-1 % (+/-100 mA)) | +0.00 % (+0 A) | PASS | DEC L1199 |  |
| 18.29 | +5V_MEGA worst | 7.449 mA | 7.4 mA [s13_5vmega] (+/-1 % (+/-100 uA)) | +0.66 % (+49.09 uA) | PASS | DEC L1200 | cited figure 7.4 mA [s34_total]: same |
| 18.30 | button clamp current with 24 V under 5 mA | 3.964 mA | claim: <= 5 mA |  | PASS | DEC L1202 |  |
| 18.31 | sound-board pin limit IOVDD + 0.3 V | 3.6 V | 3.6 V [s13_sfx_vmax] (+/-1 % (+/-100 mV)) | +0.00 % (+0 V) | PASS | VS1000; DEC L1203 | the document's 3.6 V is 3.3 V + 0.3 V; the sheet's IOVDD max is also 3.6 V |
| 18.32 | sound-board LOW limit 0.3 x 3.3 V | 990 mV | 990 mV [s13_sfx_low] (+/-1 % (+/-10 mV)) | +0.00 % (+0 V) | PASS | DEC L1203 | cited figure 990 mV [s73_vil]: same |
| 18.33 | 1N4148 leakage limit (3 uA) | 3 uA | 3 uA [s13_sfx_leak] (+/-1 % (+/-1 uA)) | +0.00 % (+0 A) | PASS | DEC L1203 | cited figure 3 uA [s73_ir]: same |
| 18.34 | VS1000 VOH | 2.31 V | 2.31 V [s13_vs_voh] (+/-1 % (+/-23.1 mV)) | +0.00 % (+0 V) | PASS | DEC L1204 | cited figure 2.31 V [s74_voh]: same |
| 18.35 | U6 VIH | 2 V | 2 V [s13_vs_vih] (+/-1 % (+/-100 mV)) | +0.00 % (+0 V) | PASS | AHCT125; DEC L1204 |  |
| 18.36 | Q5 VDS peak at 13.5 A | 22.92 V | 22.9 V [s13_q5_vds] (+/-1 % (+/-229 mV)) | +0.10 % (+22.31 mV) | PASS | DEC L1207 | cited figure 22.9 V [s47_os135]: same |
| 18.37 | Q3/Q4 Tj at 8 A, 60 C air | 69.22 C | 69 C [s13_q34_8] (+/-2 C) | +0.31 % (+0.2154 C) | PASS | DEC L1207 | cited figure 69 C [s45_q34_t8_60]: same |
| 18.38 | Q5 Tj at 8 A, 60 C air | 77.92 C | 78 C [s13_q5_8] (+/-2 C) | -0.11 % (-0.08334 C) | PASS | DEC L1207 | cited figure 78 C [s45_q5_t8_60]: same |
| 18.39 | Q3/Q4 Tj at 10.1 A, 60 C air | 75.06 C | 75 C [s13_q34_101] (+/-2 C) | +0.08 % (+0.06117 C) | PASS | DEC L1207 | cited figure 75 C [s45_q34_t101_60]: same |
| 18.40 | Q5 Tj at 10.1 A, 60 C air | 86.76 C | 87 C [s13_q5_101] (+/-2 C) | -0.28 % (-0.2408 C) | PASS | DEC L1207 | cited figure 87 C [s45_q5_t101_60]: same |
| 18.41 | Q3/Q4 Tj at 13.5 A, 60 C air | 88.7 C | 89 C [s13_q34_135] (+/-2 C) | -0.34 % (-0.3025 C) | PASS | DEC L1207 | cited figure 89 C [s45_q34_t135_60]: same |
| 18.42 | Q5 Tj at 13.5 A, 60 C air | 106.5 C | 107 C [s13_q5_135] (+/-2 C) | -0.43 % (-0.4583 C) | PASS | DEC L1207 | cited figure 107 C [s45_q5_t135_60]: same |
| 18.43 | Q5 VGS from drain coupling, worst | 714 mV | 690 mV [s13_q5_vgs] (+/-100 mV) | +3.48 % (+24.01 mV) | PASS | DEC L1207 | cited figure 690 mV [s12_q5_s24]: same |
| 18.44 | Q8 VGS from drain coupling, worst | 738.4 mV | 710 mV [s13_q8_vgs] (+/-100 mV) | +4.01 % (+28.45 mV) | PASS | DEC L1208 | cited figure 710 mV [s44_vgs_1us]: same |
| 18.45 | small FETs: lowest estimate (Q6/Q7 at 1.5 A) | 60.78 C | 61 C [s13_small_lo] (+/-2 C) | -0.36 % (-0.2197 C) | PASS | DEC L1208 | cited figure 61 C [s44_q67_t]: same |
| 18.46 | small FETs: highest estimate (Q8 at 1.5 A) | 69.21 C | 69 C [s13_small_hi] (+/-2 C) | +0.31 % (+0.2114 C) | PASS | DEC L1208 | cited figure 69 C [s44_q8_t]: same |
| 18.47 | small FETs: extra on the 164.6 C/W pad | 4.543 C | 4 C [s13_small_add] (+/-1 C) | +13.57 % (+0.543 C) | PASS | DEC L1208 | cited figure 4 C [s44_4c08_add]: same |
| 18.48 | D4 Tj at 13.5 A, 60 C | 78.31 C | 78 C [s13_d4] (+/-1 C) | +0.39 % (+0.3064 C) | PASS | DEC L1209 | cited figure 78 C [s47_t60_135]: same |
| 18.49 | C15-C17 rating per capacitor | 2.548 A | 2.55 A [s13_c_rating] (+/-1 % (+/-25.5 mA)) | -0.08 % (-2 mA) | PASS | DEC L1210 | cited figure 2.55 A [s47_rating]: same |
| 18.50 | C15-C17 total ripple at 8 A | 4 A | 4 A [s13_c_8_rms] (+/-1 % (+/-100 mA)) | +0.00 % (+0 A) | PASS | DEC L1210 | cited figure 4 A [s47_tot_8]: same |
| 18.51 | share at 8 A | 52.33 % | 52 % [s13_c_8] (+/-1 % (+/-1 %)) | +0.63 % (+0.3286 %) | PASS | DEC L1210 | cited figure 52 % [s47_pct_8]: same |
| 18.52 | share at 8 A under the 80 % limit | 52.33 % | claim: <= 80 % |  | PASS | DEC L1210 |  |
| 18.53 | share at 10.1 A | 66.06 % | 66 % [s13_c_101] (+/-1 % (+/-1 %)) | +0.10 % (+0.06489 %) | PASS | DEC L1210 | cited figure 66 % [s47_pct_101]: same |
| 18.54 | total ripple at 13.5 A | 6.75 A | 6.75 A [s13_c_135_rms] (+/-1 % (+/-67.5 mA)) | +0.00 % (+0 A) | PASS | DEC L1210 | cited figure 6.75 A [s47_tot_135]: same |
| 18.55 | share at 13.5 A | 88.3 % | 88 % [s13_c_135] (+/-1 % (+/-1 %)) | +0.35 % (+0.3046 %) | PASS | DEC L1210 | cited figure 88 % [s47_pct_135]: same |
| 18.56 | C22 ripple at 1 A, 25 kHz (the fridge cable and C22's ESR are not stated: not rebuilt) | 500 mA | 410 mA [s13_c22] |  | INFO | DEC L651, L1211 | 0.5 A is the whole ripple current; the document's 0.41 A is C22's share in a model it does not state |
| 18.57 | F1 worst steady load | 1.78 A | 1.78 A [s13_f1] (+/-1 % (+/-17.8 mA)) | +0.00 % (+0 A) | PASS | DEC L1212 | cited figure 1.78 A [s32_total]: same |
| 18.58 | F1 hold at 60 C | 2.04 A | 2.04 A [s13_f1_hold] (+/-1 % (+/-20.4 mA)) | +0.00 % (+0 A) | PASS | MFR; DEC L1212 |  |
| 18.59 | F2 7.5 A at 60 C | 6.111 A | 6.11 A [s13_f2_75] (+/-2 % (+/-122.2 mA)) | +0.02 % (+1.111 mA) | PASS | DEC L1212 | cited figure 6.11 A [s43_d75_60]: same |
| 18.60 | F2 10 A at 60 C | 8.222 A | 8.22 A [s13_f2_10] (+/-2 % (+/-164.4 mA)) | +0.03 % (+2.222 mA) | PASS | DEC L1212 | cited figure 8.22 A [s43_d10_60]: same |
| 18.61 | F3/F4 hold at 60 C | 1.26 A | 1.26 A [s13_f34] (+/-1 % (+/-12.6 mA)) | +0.00 % (+0 A) | PASS | MFR; DEC L1212 |  |
| 18.62 | F2 7.5 A holds | 8.25 A | 8.25 A [s13_f2_75_hold] (+/-1 % (+/-82.5 mA)) | +0.00 % (+0 A) | PASS | DEC L1213 | cited figure 8.25 A [s43_75_hold]: same |
| 18.63 | F2 7.5 A opens (135 %) | 10.12 A | 10.1 A [s13_f2_75_open] (+/-1 % (+/-101 mA)) | +0.25 % (+25 mA) | PASS | DEC L1213 | cited figure 10.1 A [s43_75_135]: same |
| 18.64 | F2 10 A holds | 11 A | 11 A [s13_f2_10_hold] (+/-1 % (+/-1 A)) | +0.00 % (+0 A) | PASS | DEC L1213 | cited figure 11 A [s43_10_hold]: same |
| 18.65 | F2 10 A opens 13.5 A (135 %) | 13.5 A | 13.5 A [s13_f2_10_open] (+/-1 % (+/-135 mA)) | +0.00 % (+0 A) | PASS | DEC L1213 |  |
| 18.66 | F2 10 A, 160 % | 16 A | 16 A [s13_f2_10_160] (+/-1 % (+/-1 A)) | +0.00 % (+0 A) | PASS | DEC L1213 | cited figure 16 A [s43_10_160]: same |
| 18.67 | UV copper rise the 4.2 mm fills are sized for | 10 C | 10 C [s13_cu_rise] (+/-1 C) | +0.00 % (+0 C) | PASS | DEC L1214 |  |
| 18.68 | jacks over rating, 7.5 A fuse, up to | 10.12 A | 10.1 A [s13_jk_75] (+/-1 % (+/-101 mA)) | +0.25 % (+25 mA) | PASS | DEC L1215 | cited figure 10.1 A [s43_75_135]: same |
| 18.69 | jacks over rating, 10 A fuse, up to | 13.5 A | 13.5 A [s13_jk_10] (+/-1 % (+/-135 mA)) | +0.00 % (+0 A) | PASS | DEC L1215 |  |
| 18.70 | TOP for 25 kHz | 639 counts | 639 counts [s13_top] (+/-1 % (+/-6.39 counts)) | +0.00 % (+0 counts) | PASS | DEC L1217 | cited figure 639 counts [s45_top_25k]: same |
| 18.71 | DUTY_MIN time | 125 ns | 125 ns [s13_dmin_t] (+/-1 % (+/-1.25 ns)) | +0.00 % (+0 s) | PASS | DEC L1218 | cited figure 125 ns [s61_dmin_t]: same |

### 19. Datasheet figures as decisions.md quotes them, against the copies in sources/

| Check | Quantity | My value | Document (band) | Deviation | Result | Source | Note |
|---|---|---|---|---|---|---|---|
| 19.01 | LM74502 V(OVR) lo | 1.165 V | 1.165 V [q_ovr_lo] (+/-1 mV) | +0.00 % (+0 V) | PASS | LM74502 6.5 |  |
| 19.02 | LM74502 V(OVR) ty | 1.25 V | 1.25 V [q_ovr_ty] (+/-10 mV) | +0.00 % (+0 V) | PASS | LM74502 6.5 |  |
| 19.03 | LM74502 V(OVR) hi | 1.333 V | 1.333 V [q_ovr_hi] (+/-1 mV) | +0.00 % (+0 V) | PASS | LM74502 6.5 |  |
| 19.04 | LM74502 V(OVF) lo | 1.063 V | 1.063 V [q_ovf_lo] (+/-1 mV) | +0.00 % (+0 V) | PASS | LM74502 6.5 |  |
| 19.05 | LM74502 V(OVF) ty | 1.143 V | 1.143 V [q_ovf_ty] (+/-1 mV) | +0.00 % (+0 V) | PASS | LM74502 6.5 |  |
| 19.06 | LM74502 V(OVF) hi | 1.222 V | 1.222 V [q_ovf_hi] (+/-1 mV) | +0.00 % (+0 V) | PASS | LM74502 6.5 |  |
| 19.07 | LM74502 I(OV) max | 110 nA | 110 nA [q_iov] (+/-1 nA) | +0.00 % (+0 A) | PASS | LM74502 6.5 |  |
| 19.08 | LM74502 I(GATE) lo | 40 uA | 40 uA [q_ig_lo] (+/-1 uA) | +0.00 % (+0 A) | PASS | LM74502 6.5 |  |
| 19.09 | LM74502 I(GATE) ty | 60 uA | 60 uA [q_ig_ty] (+/-1 uA) | +0.00 % (+0 A) | PASS | LM74502 6.5 |  |
| 19.10 | LM74502 I(GATE) hi | 77 uA | 77 uA [q_ig_hi] (+/-1 uA) | +0.00 % (+0 A) | PASS | LM74502 6.5 |  |
| 19.11 | LM74502 charge pump current min | 162 uA | 162 uA [q_icp_lo] (+/-1 uA) | +0.00 % (+0 A) | PASS | LM74502 6.5 |  |
| 19.12 | LM74502 charge pump current max | 600 uA | 600 uA [q_icp_hi] (+/-1 uA) | +0.00 % (+0 A) | PASS | LM74502 6.5 |  |
| 19.13 | LM74502 reverse leakage typ | 100 uA | 100 uA [q_irev_lo] (+/-1 uA) | +0.00 % (+0 A) | PASS | LM74502 6.5 |  |
| 19.14 | LM74502 reverse leakage max | 150 uA | 150 uA [q_irev_hi] (+/-1 uA) | +0.00 % (+0 A) | PASS | LM74502 6.5 |  |
| 19.15 | LM74502 IQ typ | 45 uA | 45 uA [q_iq] (+/-1 uA) | +0.00 % (+0 A) | PASS | LM74502 6.5 |  |
| 19.16 | LM74502 charge pump turn-off max | 13.9 V | 13.9 V [q_cp_off] (+/-100 mV) | +0.00 % (+0 V) | PASS | LM74502 6.5 |  |
| 19.17 | LM74502 charge pump turn-on min | 10.3 V | 10.3 V [q_cp_on] (+/-100 mV) | +0.00 % (+0 V) | PASS | LM74502 6.5 |  |
| 19.18 | UCC27524A ROH max (D) | 7.5 ohm | 7.5 ohm [q_roh] (+/-100 mohm) | +0.00 % (+0 ohm) | PASS | UCC27524A 5.5 |  |
| 19.19 | UCC27524A ROL max (D) | 1 ohm | 1 ohm [q_rol] (+/-1 ohm) | +0.00 % (+0 ohm) | PASS | UCC27524A 5.5 |  |
| 19.20 | UCC27524A VON min | 3.7 V | 3.7 V [q_von_lo] (+/-100 mV) | +0.00 % (+0 V) | PASS | UCC27524A 5.5 |  |
| 19.21 | UCC27524A VON max | 4.65 V | 4.65 V [q_von_hi] (+/-10 mV) | +0.00 % (+0 V) | PASS | UCC27524A 5.5 |  |
| 19.22 | UCC27524A propagation delay max | 27 ns | 27 ns [q_td] (+/-1 ns) | +0.00 % (+0 s) | PASS | UCC27524A 5.6 |  |
| 19.23 | UCC27524A VIN_H max (D) | 2.3 V | 2.3 V [q_vinh] (+/-100 mV) | +0.00 % (+0 V) | PASS | UCC27524A 5.5 |  |
| 19.24 | UCC27524A VIN_L min (D) | 1 V | 1 V [q_vinl] (+/-100 mV) | +0.00 % (+0 V) | PASS | UCC27524A 5.5 |  |
| 19.25 | UCC27524A RthJA (D) | 126.4 C/W | 126 C/W [q_ucc_rth] (+/-1 C/W) | +0.32 % (+0.4 C/W) | PASS | UCC27524A 5.4 |  |
| 19.26 | AHCT125 VIH | 2 V | 2 V [q_ahct_vih] (+/-100 mV) | +0.00 % (+0 V) | PASS | AHCT125 |  |
| 19.27 | AHCT125 VOH at -8 mA | 3.8 V | 3.8 V [q_ahct_voh] (+/-100 mV) | +0.00 % (+0 V) | PASS | AHCT125 |  |
| 19.28 | AHCT125 II | 1 uA | 1 uA [q_ahct_ii] (+/-1 uA) | +0.00 % (+0 A) | PASS | AHCT125 |  |
| 19.29 | AHCT125 delta ICC | 1.5 mA | 1.5 mA [q_ahct_dicc] (+/-100 uA) | +0.00 % (+0 A) | PASS | AHCT125 |  |
| 19.30 | 1N5819 VF at 0.1 A | 340 mV | 340 mV [q_5819_vf01] (+/-10 mV) | +0.00 % (+0 V) | PASS | 1N5819 |  |
| 19.31 | 1N5819 VF at 1 A | 600 mV | 600 mV [q_5819_vf1] (+/-10 mV) | +0.00 % (+0 V) | PASS | 1N5819 |  |
| 19.32 | 1N5819 IR at 25 C | 1 mA | 1 mA [q_5819_ir25] (+/-1 mA) | +0.00 % (+0 A) | PASS | 1N5819 |  |
| 19.33 | 1N5819 IR at 100 C | 10 mA | 10 mA [q_5819_ir100] (+/-1 mA) | +0.00 % (+0 A) | PASS | 1N5819 |  |
| 19.34 | 1N4148 IR at 25 C | 25 nA | 25 nA [q_4148_ir25] (+/-1 nA) | +0.00 % (+0 A) | PASS | 1N4148 |  |
| 19.35 | 1N4148 IR at 150 C | 50 uA | 50 uA [q_4148_ir150] (+/-1 uA) | +0.00 % (+0 A) | PASS | 1N4148 |  |
| 19.36 | BAT85 VF at 1 mA | 320 mV | 320 mV [q_bat_vf1] (+/-10 mV) | +0.00 % (+0 V) | PASS | BAT85 |  |
| 19.37 | BAT85 VF at 10 mA | 400 mV | 400 mV [q_bat_vf10] (+/-10 mV) | +0.00 % (+0 V) | PASS | BAT85 |  |
| 19.38 | BAT85 IR at 25 V | 2 uA | 2 uA [q_bat_ir] (+/-1 uA) | +0.00 % (+0 A) | PASS | BAT85 |  |
| 19.39 | SB560 VF at 5 A | 650 mV | 650 mV [q_sb_vf] (+/-10 mV) | +0.00 % (+0 V) | PASS | SB560 |  |
| 19.40 | SB560 IFSM | 220 A | 220 A [q_sb_ifsm] (+/-1 A) | +0.00 % (+0 A) | PASS | SB560 |  |
| 19.41 | SB560 RthJA | 25 C/W | 25 C/W [q_sb_rth] (+/-1 C/W) | +0.00 % (+0 C/W) | PASS | SB560 |  |
| 19.42 | MF-R300 hold23 | 3 | 3 [q_f1_h23] (+/-0.01) | +0.00 % (+0) | PASS | MFR |  |
| 19.43 | MF-R300 hold50 | 2.31 | 2.31 [q_f1_h50] (+/-0.01) | +0.00 % (+0) | PASS | MFR |  |
| 19.44 | MF-R300 hold60 | 2.04 | 2.04 [q_f1_h60] (+/-0.01) | +0.00 % (+0) | PASS | MFR |  |
| 19.45 | MF-R300 trip | 6 | 6 [q_f1_trip] (+/-0.1) | +0.00 % (+0) | PASS | MFR |  |
| 19.46 | MF-R300 r1max | 0.08 | 0.08 [q_f1_r] (+/-0.01) | +0.00 % (+0) | PASS | MFR |  |
| 19.47 | MF-R300 t_t | 10.8 | 10.8 [q_f1_t] (+/-0.1) | +0.00 % (+0) | PASS | MFR |  |
| 19.48 | MF-R300 i_t | 15 | 15 [q_f1_it] (+/-1) | +0.00 % (+0) | PASS | MFR |  |
| 19.49 | MF-R185 hold23 | 1.85 | 1.85 [q_f3_h23] (+/-0.01) | +0.00 % (+0) | PASS | MFR |  |
| 19.50 | MF-R185 hold50 | 1.42 | 1.42 [q_f3_h50] (+/-0.01) | +0.00 % (+0) | PASS | MFR |  |
| 19.51 | MF-R185 hold60 | 1.26 | 1.26 [q_f3_h60] (+/-0.01) | +0.00 % (+0) | PASS | MFR |  |
| 19.52 | MF-R185 trip | 3.7 | 3.7 [q_f3_trip] (+/-0.01) | +0.00 % (+0) | PASS | MFR |  |
| 19.53 | MF-R185 t_t | 8.7 | 8.7 [q_f3_t] (+/-0.1) | +0.00 % (+0) | PASS | MFR |  |
| 19.54 | MF-R185 i_t | 9.25 | 9.25 [q_f3_it] (+/-0.01) | +0.00 % (+0) | PASS | MFR |  |
| 19.55 | MF-R185 r1max | 0.11 | 0.11 [q_f3_r] (+/-0.01) | +0.00 % (+0) | PASS | MFR |  |
| 19.56 | OKI input minimum | 7 V | 7 V [q_oki_vin] (+/-1 V) | +0.00 % (+0 V) | PASS | OKI |  |
| 19.57 | OKI output min | 4.8 V | 4.8 V [q_oki_vlo] (+/-100 mV) | +0.00 % (+0 V) | PASS | OKI |  |
| 19.58 | OKI output max | 5.2 V | 5.2 V [q_oki_vhi] (+/-100 mV) | +0.00 % (+0 V) | PASS | OKI |  |
| 19.59 | OKI current limit inception min | 2.5 A | 2.5 A [q_oki_ilim] (+/-100 mA) | +0.00 % (+0 A) | PASS | OKI |  |
| 19.60 | OKI maximum capacitive load (ESR >= 0.01 ohm) | 3.3 mF | 3.3 mF [q_oki_cmax] (+/-1 uF) | +0.00 % (+0 F) | PASS | OKI |  |
| 19.61 | OKI efficiency at Vin nominal | 89 % | 89 % [q_oki_eff] (+/-1 %) | +0.00 % (+0 %) | PASS | OKI |  |
| 19.62 | GST18A09 tolerance | 5 % | 5 % [q_gst_tol] (+/-1 %) | +0.00 % (+0 %) | PASS | GST18A |  |
| 19.63 | GST18A09 ripple | 80 mV | 80 mV [q_gst_rip] (+/-1 mV) | +0.00 % (+0 V) | PASS | GST18A |  |
| 19.64 | GST18A over-voltage clamp, high end | 140 % | 140 % [q_gst_ovp_hi] (+/-1 %) | +0.00 % (+0 %) | PASS | GST18A |  |
| 19.65 | GST18A overload, high end | 150 % | 150 % [q_gst_ovl_hi] (+/-1 %) | +0.00 % (+0 %) | PASS | GST18A |  |
| 19.66 | PN 3091 tolerance | 2 % | 2 % [q_pn_tol] (+/-1 %) | +0.00 % (+0 %) | PASS | PN3091 |  |
| 19.67 | PN 3091 over-current shut-off | 13.5 A | 13.5 A [q_pn_ocp] (+/-100 mA) | +0.00 % (+0 A) | PASS | PN3091 |  |
| 19.68 | LD1117 SOT-223 RthJA | 110 C/W | 110 C/W [q_ld_rth] (+/-1 C/W) | +0.00 % (+0 C/W) | PASS | LD1117 |  |
| 19.69 | ATmega2560 VIL (x VCC) | 0.3 x | 0.3 x [q_avr_vil] (+/-0.1 x) | +0.00 % (+0 x) | PASS | M2560 |  |
| 19.70 | ATmega2560 VIH (x VCC) | 0.6 x | 0.6 x [q_avr_vih] (+/-0.1 x) | +0.00 % (+0 x) | PASS | M2560 |  |
| 19.71 | ATmega2560 VOL at 20 mA | 900 mV | 900 mV [q_avr_vol] (+/-100 mV) | +0.00 % (+0 V) | PASS | M2560 |  |
| 19.72 | ATmega2560 DC current per pin | 40 mA | 40 mA [q_avr_ipin] (+/-1 mA) | +0.00 % (+0 A) | PASS | M2560 |  |
| 19.73 | VS1000 VOH (x IOVDD) | 0.7 x | 0.7 x [q_vs_voh] (+/-0.1 x) | +0.00 % (+0 x) | PASS | VS1000 |  |
| 19.74 | VS1000 VIL (x IOVDD) | 0.3 x | 0.3 x [q_vs_vil] (+/-0.1 x) | +0.00 % (+0 x) | PASS | VS1000 |  |
| 19.75 | VS1000 IOVDD max | 3.6 V | 3.6 V [q_vs_iovdd] (+/-100 mV) | +0.00 % (+0 V) | PASS | VS1000 |  |
| 19.76 | WS2812B VDD max | 5.3 V | 5.3 V [q_ws_vdd] (+/-100 mV) | +0.00 % (+0 V) | PASS | WS2812B |  |
| 19.77 | WS2812B VIH (x VDD) | 0.7 x | 0.7 x [q_ws_vih] (+/-0.1 x) | +0.00 % (+0 x) | PASS | WS2812B |  |
| 19.78 | ATO 7.5 A cold resistance | 10.91 mohm | 10.91 mohm [q_ato_r75] (+/-10 uohm) | +0.00 % (+0 ohm) | PASS | ATO |  |
| 19.79 | ATO 7.5 A I2t | 60 A2s | 60 A2s [q_ato_i2t75] (+/-1 A2s) | +0.00 % (+0 A2s) | PASS | ATO |  |
| 19.80 | ATO 10 A cold resistance | 7.7 mohm | 7.7 mohm [q_ato_r10] (+/-10 uohm) | +0.00 % (+0 ohm) | PASS | ATO |  |
| 19.81 | ATO 10 A I2t | 115 A2s | 115 A2s [q_ato_i2t10] (+/-1 A2s) | +0.00 % (+0 A2s) | PASS | ATO |  |
| 19.82 | ATO 135 %: min opening time | 750 ms | 750 ms [q_ato_135_lo] (+/-10 ms) | +0.00 % (+0 s) | PASS | ATO |  |
| 19.83 | ATO 135 %: max | 600 s | 600 s [q_ato_135_hi] (+/-1 s) | +0.00 % (+0 s) | PASS | ATO |  |
| 19.84 | ATO 200 %: min | 150 ms | 150 ms [q_ato_200_lo] (+/-10 ms) | +0.00 % (+0 s) | PASS | ATO |  |
| 19.85 | ATO 200 %: max | 5 s | 5 s [q_ato_200_hi] (+/-1 s) | +0.00 % (+0 s) | PASS | ATO |  |
| 19.86 | ATO 350 %: min | 80 ms | 80 ms [q_ato_350_lo] (+/-10 ms) | +0.00 % (+0 s) | PASS | ATO |  |
| 19.87 | ATO 350 %: max | 500 ms | 500 ms [q_ato_350_hi] (+/-100 ms) | +0.00 % (+0 s) | PASS | ATO |  |
| 19.88 | ATO 110 %: carries at least | 360 ks | 360 ks [q_ato_110] (+/-3.6 ks) | +0.00 % (+0 s) | PASS | ATO |  |

- Not checkable here (sheet not in sources/): NTMFS5C628NL, NTMFS4C08N, LM2937, LM2940, ATOF 287 derating table and its 160 % row, SMBJ28CA, Panasonic FR, GlobTek jacks and thermal note, Same Sky jacks and plugs (PDFs in dl1/ not parsed), Keystone 3557-2, Nichicon UHE.

## Assumptions made here (not stated by the facts or the document)

1. The over-voltage pin's leakage (12/50/110 nA) is taken as flowing into the pin, so it raises the input voltage at which the pin trips; the minimum trip and release use the 12 nA minimum (the document uses none there; the effect is 1.3 mV).
2. Rds(on) against temperature: straight lines through the document's Fig. 5 readings, extended above 125 C with the 100-125 C slope (not stated anywhere). The 13.5 A double fault and the minimum-pad case depend on that extension, so those lines carry a +/-10 C band.
3. U11 dissipation is (Vin - 7.6 V) x Iout + Vin x Iground in every row (7.6 V is the lowest output, the worst case), with Iout = Mega + 5 mA (U7 bound) + R42 at 8.4 V.
4. Gate charge between 4.5 V and 10 V is the straight line through 24 nC and 52 nC that the document states; the gate-drive power is taken at 8.4 V.
5. The minimum-duty model charges the gate in three stages (4 nF to the plateau, 4.5 nC on it, 5.09 nF above it). Q8 uses the 2.4 V plateau that section 4.4 picks for Q8; Q5 the 2.6-2.8 V of section 6.1.
6. Crss(V) is a power law c0/(1+V/Vj)^m fitted to the three figures the document quotes (500 pF at 0 V, 28 pF at 25 V, 2.9 nC from 0 to 26.4 V). Fig. 7 itself is not in sources/.
7. The 25 kHz ripple split uses the document's own model (cable 1 uH and 42 mOhm, bulk 3 mF and 6 mOhm) with 4001 harmonics of the 8 A square current.
8. Body-diode drop for the 'about' figures of section 11 rows 18, 19 and 23 is 0.7 V (the document's 23.3 V = 24 V - 0.7 V); not stated anywhere.
9. IPC-2221: 1 oz copper = 1.378 mil.
10. 1N4148 VF at 33 uA: 0.43 V at 28 uA (Fig. 2, as the document reads it) plus an ideality of 2 times 25.7 mV per e-fold of current.
11. BAT85 VF between its 1 mA and 10 mA maximums: straight line in log(current).
12. Section 11 row 41's 59 mJ is checked at the nominal 24 V (it reproduces only there); the row's own 26.4 V figure is shown as information.

## What this file could not check

- Datasheets not in sources/ (decisions.md quotes them; nothing here confirms the quotes): NTMFS5C628NL (Rds(on), Fig. 3, 5, 7, 11, 13, gate charge, capacitances), NTMFS4C08N, LM2937 and LM2940, the Littelfuse ATOF 287 derating table and its 160 % row, SMBJ28CA, Panasonic FR, GlobTek jacks and their thermal note, Keystone 3557-2, Nichicon UHE1H221MPD. The Same Sky PDFs in dl1/ were not parsed (no PDF tools in the standard library).
- Q3's re-plug energy (40-89 mJ, 164-204 W, 0.24-0.45 ms) comes from a transient model of the source, cable, gate and a square-law FET that this file does not rebuild.
- C22's 0.41 A share of the fridge ripple: the fridge cable and C22's ESR are not stated, so the split cannot be rebuilt.
- Q8's Coss loss (18 mW): the energy-equivalent Coss at 27 V is not stated; the totals that include it use the document's 18 mW.
- The ring cap's 0.22 A typical (section 3.2) comes from B.5's code, not read here. Cost and stock figures (section 15b) are not numbers to recompute.
- The rev 1 and rev 2 history figures for the CSD18536KCS/CSD18532KCS (sections 4.4, 6.1 middle column) are history and were not rechecked.
- Anything in time beyond the two small models: real switching edges, ringing, plug-in transients, the supplies' own behaviour, the reel's real current, real copper temperatures. The simulation step and the bench decide those.

## Where the figures come from

- **DEC**: b6/design/decisions.md revision 3 with the rev 3.1 edit in section 13; 'L123' = its line number in that 1722-line text. Revision 3.2 (2026-12-17, 'no circuit change': O7 decided, wording) was added while this file was written and moved later lines down by up to 17; every document figure used here was confirmed to be still printed in the 1739-line text
- **FACTS**: b6/design/FACTS.md
- **LM74502**: TI LM74502 SNOSDE5A, sections 6.5, 6.6, 8.3.2 (Eq. 1), 8.3.3 (Eq. 2), 9.2.2.4: sources/b6ds/lm74502/lm74502.txt, read
- **UCC27524A**: TI UCC27524A SLUSBP4C, sections 5.4, 5.5 (D package rows), 5.6: sources/b6ds/ucc27524a/ucc27524a.txt, read
- **AHCT125**: TI SN74AHCT125 SCLS264R, recommended conditions and electrical table: sources/b6ds/sn74ahct125/sn74ahct125.txt, read
- **1N5819**: onsemi 1N5817-19, electrical table: sources/ds/1n5819.txt, read
- **1N4148**: Vishay 1N4148 81857, electrical table: sources/b6ds/d1n4148/v.txt, read
- **BAT85**: Vishay BAT85S, electrical table: sources/ds/bat85.txt, read
- **SB560**: Vishay SB520-SB560 88721, ratings and thermal table: sources/ds/sb560.txt, read
- **MFR**: Bourns MF-R, electrical table and thermal derating table, rows MF-R185 and MF-R300: sources/ds/mfr.txt, read
- **OKI**: Murata OKI-78SR, 5 V model rows: sources/ds/oki.txt, read
- **GST18A**: Mean Well GST18A, GST18A09 column: sources/b6ds/gst18a/g.txt, read
- **PN3091**: Waveform PN 3091 supply sheet: sources/b6ds/wf3091/cs3091.txt, read
- **LD1117**: ST LD1117 DocID2572 Rev 38, Table 2: sources/megaresearch/ld1117.txt, read
- **M2560**: Microchip ATmega2560 datasheet, section 31 DC characteristics and absolute maximums: sources/megaresearch/m2560.txt, read
- **VS1000**: VLSI VS1000 datasheet, digital characteristics table: sources/ds/vs1000.txt, read
- **WS2812B**: Worldsemi WS2812B: sources/ds/ws2812b.txt, read
- **ATO**: Littelfuse ATO 32 V blade fuse sheet (2006, 257 series): sources/b6ds/ato/ato.txt, read. NOT the ATOF 287 sheet (absent)
- **IPC2221**: IPC-2221 external-layer conductor formula I = 0.048 dT^0.44 A^0.725 (A in mil2), as decisions.md L407 states it
- **QUOTED**: a datasheet figure quoted by decisions.md whose datasheet is not in sources/ (could not be confirmed here)
