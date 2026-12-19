# MagicMillipod carrier rev B.6: circuit simulation results

Written by `python3 -I b6/tests/sim/run_sim.py --write-results` on 2026-12-18 02:31, from the unmodified `b6/design/netlist.json` and `b6/tests/sim/models.lib`. Simulator: ngspice-45.2 shared library (the library inside KiCad), 874 simulations in 288 s.

**489 checks: 369 PASS, 120 INFO (shown, not gated), 0 FAIL, 0 ERROR.** `run_sim.py` exits 0 only when there is no FAIL and no ERROR.

## FAIL and ERROR rows

None.

## Not shown harmless (INFO rows over a limit)

* **1.13**: first plug-in with U3 and U5 starting at once into C6 / C8 at their 2.5 A current-limit inception (DS typical; no soft start is stated): highest current into VIN_PROT: 3.013 A (limit <= 1 A). _over 1 A for 895 us; ideal 12.24 V source (no supply limit); VIN_PROT lowest once past 7 V: 7.009 V (the modules' 7 V minimum: the model's turn-on edge holds it there). Bench check: S9 on its lowest mains, scope VIN_PROT, +5V and +5V_SFX at plug-in; 9.01d/e run it from S9 held at 2.2 A with no adapter capacitor_
* **1.13b**: first plug-in with U3 and U5 starting at once into C6 / C8 at their 5 A current-limit inception (DS maximum; no soft start is stated): highest current into VIN_PROT: 4.944 A (limit <= 1 A). _over 1 A for 610 us; ideal 12.24 V source (no supply limit); VIN_PROT lowest once past 7 V: 7.006 V (the modules' 7 V minimum: the model's turn-on edge holds it there). Bench check: S9 on its lowest mains, scope VIN_PROT, +5V and +5V_SFX at plug-in; 9.01d/e run it from S9 held at 2.2 A with no adapter capacitor_
* **6.46**: Q8, 1 count: fully-on time spread over VDD and threshold (max / min): 2.048 x (limit <= 2 x). _43.62 ns to 89.34 ns_
* **7.49**: the same, NT1 1 nH: Q5's VGS against the PGND_UV net (its source pad), the highest once it has fallen under 0.5 V: 1.615 V (limit <= 1 V). _a bump of about 15 ns at the turn-off edge: the voltage across the 10 nH of switching loop in Q5's source (ASSUMED), not seen at the die; the drain current stays within 8.121 A through it, and with no loop inductance there is no bump_
* **7.52**: the same, NT1 10 nH: Q5's VGS against the PGND_UV net (its source pad), the highest once it has fallen under 0.5 V: 1.629 V (limit <= 1 V). _a bump of about 15 ns at the turn-off edge: the voltage across the 10 nH of switching loop in Q5's source (ASSUMED), not seen at the die; the drain current stays within 8.062 A through it, and with no loop inductance there is no bump_
* **9.01d**: row 1 power-up (S9 8.55 V, 2.2 A, no adapter capacitor, OKIs at 5 A): VIN_PROT lowest from its first 7 V until +5V and +5V_SFX are up: 6.95 V (limit >= 7 V). _S9 at 2.2 A at most; U11's output (V8_REG) is still rising (dropout) through it; S9's real overload response (hiccup, its timing) is not stated: bench check_
* **9.18h**: row 18: S12 reversed in J7 (D4 across it): ratings broken (DEC 11: not shown harmless (S12 drives up to 13.5 A through D4)): 1 (limit <= 0). _D4 13.51 A average over its 5 A; S12 at its 13.5 A limit (13.51 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_
* **9.24a**: row 24: S12 reversed on J12 (impossible plug; bare wires): ratings broken (impossible in both designs): 1 (limit <= 0). _D8 13.51 A average over its 5 A; F4 at 13.51 A, over its 1.85 A hold (it trips: protection acting); S12 at its 13.5 A limit (13.51 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_
* **9.28b**: row 28: the Mega's VIN (its regulator is rated 15 V: destroyed; owner accepts 'covered by the case'): 25.6 V (limit <= 15 V)

## DUTY_MIN = 2 (DEC 6.1 / 13)

* Light rises with every count from DUTY_MIN up: UV 1.029 x (smallest count-to-count ratio, PASS), fridge 1.017 x (PASS), against 1.001.
* The DUTY_MIN pulse is the same every cycle: fully-on time changes by 0.0002896 x (Q5) and 1.774e-05 x (Q8) from cycle to cycle, the light by 0.0002411 x and 9.208e-06 x, against 1 % (PASS, PASS).
* Spread over VDD 7.6-8.4 V and the threshold corners at DUTY_MIN: Q5 1.317 x, Q8 1.344 x (<= 2x, PASS, PASS). At 1 count: Q5 1.855 x, Q8 2.048 x (information; Q8 over 2x).
* Q8's fully-on time (typical threshold, 25 C), VDD 7.6 / 8.4 V:

| counts | Q8 7.6 V | Q8 8.4 V | hand (14.41-14.48) | Q5 7.6 V | Q5 8.4 V |
|---|---|---|---|---|---|
| 1 | 58.14 ns | 70.28 ns | 34.55 ns / 48 ns | 66.34 ns | 74.4 ns |
| 2 | 142.6 ns | 154.4 ns | 130.2 ns / 142.9 ns | 149.7 ns | 157.7 ns |
| 3 | 212.2 ns | 223.9 ns | 205.4 ns / 217.8 ns | 219 ns | 226.9 ns |
| 4 | 277.5 ns | 289.1 ns |  | 284.1 ns | 291.9 ns |
| 5 | 341.1 ns | 352.8 ns |  | 347.6 ns | 355.5 ns |
| 6 | 404.1 ns | 415.8 ns |  | 410.6 ns | 418.4 ns |
| 7 | 466.9 ns | 478.5 ns |  | 473.2 ns | 481.1 ns |
| 8 | 529.5 ns | 541.1 ns |  | 535.8 ns | 543.7 ns |
| 9 | 592.1 ns | 603.7 ns |  | 598.4 ns | 606.2 ns |
| 10 | 654.6 ns | 666.2 ns | 654.7 ns / 666.9 ns | 660.9 ns | 668.7 ns |

* Q8 at 1 count, slowest threshold corner: 43.62 ns / 51.56 ns (fully on from 1 count). DEC 6.1 gives Q8 49 / 61 ns at 1 count and 141 / 152 ns at 2; the hand lines 14.41-14.44 give 34.6 / 48 and 130 / 143 ns. The simulation sits with DEC 6.1 at 2 counts and above both at 1 count; from 3 counts on it agrees with the hand lines.
* Verdict: DUTY_MIN = 2 holds on every gated check above. DUTY_MIN = 1 would not: Q8's spread at 1 count is 2.048 x against the 2x rule. That is the only check that catches mutants.py's 'DUTY_MIN set to 1' fault, by a margin of a few per cent.

## Coupling into the speaker band (circuit 7)

* 7.40: UV fading (8 A strip, 25 kHz, duty stepped every 1 ms): voltage across NT1 (PGND_UV - GND), peak: **606.1 mV**
* 7.41: the same: NT1 voltage in the speaker band (1-20 kHz harmonics of the 1 ms tick), rms: **18.44 nV**
* 7.42: the same: VIN_PROT ripple, peak to peak: **10.03 mV**
* 7.43: the same: +5V_SFX ripple, peak to peak (U5 follows VIN_PROT by its DS line regulation only, ASSUMED at every frequency): **3.075 uV**
* 7.44: the same: +5V_SFX in the speaker band (1-20 kHz), rms: **520.5 nV**
* 7.45: magnetic pick-up, UV lead next to the speaker pair for 0.5 m (M = 44.63 nH, ASSUMED geometry), 8 A at 1 kHz PWM, D = 0.5: emf in the speaker band (harmonics up to 20 kHz), rms: **3.456 mV**
* 7.46: magnetic pick-up, UV lead next to the speaker pair for 0.5 m (M = 44.63 nH, ASSUMED geometry), 8 A at 4 kHz PWM, D = 0.5: emf in the speaker band (harmonics up to 20 kHz), rms: **7.582 mV**
* 7.47: magnetic pick-up, UV lead next to the speaker pair for 0.5 m (M = 44.63 nH, ASSUMED geometry), 8 A at 25 kHz PWM, D = 0.5: emf in the speaker band (harmonics up to 20 kHz), rms (none of its harmonics falls in the band): **0 V**

Read 7.41 and 7.44 as 'under the solver's resolution', not as figures: they sit far below its voltage tolerance (10 uV absolute, plus 0.1 % of the node), and they moved by a factor of 2-5 between runs that changed nothing near them. The conducted coupling is below about 10 uV; the magnetic pick-up (7.45, 7.46, ASSUMED geometry) is the larger path. All of it assumes isolated adapters (no path to mains earth).

## Assumptions (ASSUMED: not stated by any source)

* Supplies (S9 9.45 V / 3 A, S9 minimum 8.55 V, S12 12.24 V / 13.5 A, S24 26.4 V / 1.5 A): an ideal source behind a smooth current limit (tanh, 0.05 ohm), a 470 uF output capacitor (0.05 ohm ESR) and 1 uH of cable; a live plug-in closes the contact over about 1 us (ASSUMED). Rows 5 and 11's slow ramps are also gated with 10 and 47 uF (9.05f-i, 9.11f-i) and row 23's second case shown with both (9.23e/f). With no capacitor at all the solver cannot finish row 5's slow ramp (time step too small at VIN_SETUP_F, U8's VS node, at U8's trip, where the first run showed 60-100 V spikes; not reproduced here). It is clean with as little as 100 nF, and by hand the cable's kick into C1 is 0.5 A x sqrt(1 uH / 1 uF), about 0.5 V: the spikes are inferred to have been the solver's, not physical. Their behaviour at the limit (hiccup, latch, fold-back) is not stated, so the limit is held steady, and the model can also SINK current; a real adapter may not (rows 20, 23, two supplies). Two supplies are also run with an S12 that cannot sink (S12ns, 9.TN): its own load (feedback divider, dummy load) is ASSUMED 1 kohm and sets how soon U9 turns back on. 9.01d/e hold S9 at 8.55 V and 2.2 A (S9min2, the bottom of DEC 11's 2.2-3 A hiccup range, held steady) with no output capacitor.
* LED strips: one lumped diode (n = 2 per LED; UV 3 LEDs at 9.6 V knee, fridge 6 LEDs at 19.2 V knee) plus a resistor set so the strip draws its full current (UV 8 A, fridge 1.5 A) at the supply less the path drop; 100k leakage. The strip is off the board, so its curve stays at 25 C. Leads: UV 5 uH, fridge 2 uH (DEC 4.7 / 6.1, not stated); 0.5 uH for the runs compared with the hand calculation (a 5 uH lead never lets an 8 A strip reach its current inside a 40 us period at 25 kHz; DEC 6.1 says so).
* The Mega: its 5 V rail is an ideal source (or 0 V when off), its VIN pin a 0.1 or 0.2 A load with 47 uF (DEC 2.1 pick), each output pin 25 ohm to 0 or 5 V, each input 100 Mohm. Its own DC jack feeds VIN through M7, modelled as a 1N4007-class diode (0.94 V at 1 A, ASSUMED). Its regulator is not modelled; rows 3 and 27 work out its temperature from VIN_MEGA as the hand does.
* OKI-78SR-5 (U3, U5): an averaged buck at 89 % efficiency with the DS line regulation (+/-0.25 % over 7-36 V) applied at every frequency (the DS gives no line rejection against frequency). So the +5V_SFX ripple in 7.43/7.44 is a line-regulation estimate, not a measured rejection.
* Magnetic pick-up (7.45-7.47): two parallel wire pairs, 0.5 m side by side, 3 mm apart, 4 mm loop width: M = 2e-7 x 0.5 x ln(1 + (3/4)^2) = 44.6 nH. The voltage is M x dI/dt of the UV lead's current at 1, 4 and 25 kHz from the simulated current, against the speaker's 1.35 W into 8 ohm (3.3 V rms). The real cable layout is not known.
* Wires between sockets in rows 31, 38 and 41 (the UV lead or the kit lead in the wrong socket): 20 mOhm a wire.
* Electrolytic capacitors: no reverse rating is stated; a reverse voltage past -1 V is counted as a broken rating.
* Thermal: junction temperature = air + RthJA x loss, with the loss at the hot junction worked out in Python (two passes), not a thermal network in SPICE. Long heating is taken as steady state.
* The light rings' data inputs (J5, J6, LIGHT_DATA) are 1 Mohm to ground in every whole-board run: the outputs of U4 had nothing else on them, and one planted fault (D7 bypassed) made the solver's matrix singular there. On the real netlist it changes nothing: without it the runs solve and the lines read 0 V with the Mega's pins high-impedance (in reset), held low by R21-R23 through U4, which is powered from +5V as the rings are.
* The adapters' outputs are isolated: no path to mains earth (Y-capacitor leakage is not modelled), so the UV supply's current returns through J2's sleeve, not through NT1.
* Speaker run (7.40-7.47) at 25 C: from a cold start at 60 C the solver fails as VIN_SETUP passes 3 V (U8 starting); the coupling has no temperature dependence in these models.

## Changed after a first run, said plainly

* Strip model temperature: the first circuit 4 runs let the strip diode follow .temp, so at 60 C air the strip drew 5.24 A instead of 8 A. The strip is off the board; it is now held at 25 C (temp=25 on the diode).
* Solver: the first PWM runs could not take their first time step with SPICE's 1 pA abstol beside 3 mF; OPTS_POWER (abstol 10 uA, vntol 10 uV) and the retry ladder were added. Every retry is logged below. No limit or band changed for this.
* LM74502 operating point: a first operating point landed on a non-physical state (charge pump down, input FET half on); a starting guess (nodeset) and a check that the controller is on were added. The first circuit 4 run's one FAIL (4.17) was this artefact.
* Comparison bands, circuits 4 and 5: the Q5, Q8 and D4 temperatures were first compared with 'two'-sided bands; the hand lines are picks that can only over-estimate, so they became one-sided (rise_upper), D4's an upper bound, and the hand comparisons were moved to the 0.5 uH lead runs (the 5 uH runs keep their limits but are not compared: see the strip assumption).
* Circuit 6: 'fully on' was first read as VDS <= 1 V, which is inflated at low current; it was changed to DEC 6.1's gate-based definition (gate past the plateau, VDS <= 0.2 V) before the first full circuit 6 run.
* Circuit 7: 7.27 first drove two Mega INPUT pins (A0, D19) high, so A0 fed U6's low output through R30 (4.63 mA, FAIL): a test error, the pins were taken out. The partial-power states were first operating points, which landed on a non-physical state (S12 at its limit, VIN_PROT 8 V); they are now power-up transients. 7.32b was added to show the SETUP-on state is a live board; its first run read 11.07 V at 15 ms (still ramping) and the run was lengthened to 30 ms. The lights in 7.39 are switched on at 25 ms, once the board is up.
* OKI-78SR-5 model: line regulation (kline, DS +/-0.25 %) was added so +5V_SFX can follow VIN_PROT at all (7.43/7.44); its self-check M.54L failed on its first run (2.0 % instead of 0.25 %) because the model's turn-on edge at 7 V was 0.25 V wide and still held the output low at 7.5 V (the edge scaled the set point). The edge now gates the output current only (a sharper edge, tried first, stalled the solver at start-up); every circuit was run again after it.
* MOSFET threshold corners for circuit 6: a low-threshold card (VGS(th) 1.2 V, the DS minimum, M.10L) was added next to the high-threshold one before circuit 6's first full run.
* Circuit 7 speaker run: the first runs put S12 in both J1 and J2; there is one S12 per unit, so J1 now holds S9.
* LM74502 model (circuit 1, during development): the charge-pump enable (Bcp) was given a 0.05 V width and a -0.15 V offset after the first circuit 1 run, which read 889 mA of SETUP inrush (1.10) from the pump starting early; it now reads 602 mA against the hand's 584 mA.
* Power-up helper settle() (circuits 7, 8): a power-up the solver cannot get through is retried with another supply ramp and step limit (logged below), added when circuit 8's rails first failed to start after the OKI model change.
* mutants.py's score over its runs: 15 of 18 on the first run, 17 on the second, 18 on the third. Between them: a part a fault removes (D8) or puts with every pin on GND (NT1) is read as 0 A / 0 W instead of stopping its run; the PWM runs of circuits 4 and 5 run without their freewheel diode when a fault removes it (so D8 removed is now caught by Q8's drain overshoot, 5.09/5.10, about 60 V against 40 V, and not only by 9.22b reading 0 W); D8 removed was also given circuit 9; the light rings' inputs got their keeper (D7 bypassed could not run before); and checks that multiply by a part's value now read it from the netlist (R11, R31, R32, C22), so a wrong value reaches the arithmetic.
* mutants.py departs from B.5 in one rule: B.5 refused to run when the baseline had any FAIL; here a check that FAILS on the real netlist (9.02b until the second review below) is simply never counted as a catch, and the others still count.
* Circuit 7 speaker band: the first run's DFT did not take the mean off, so +5V_SFX's 5 V leaked into the bins (7.44 read 5.7 mV); the mean is now removed first.
* Circuit 8: 8.30's guard read '3 A' where the hand line reads '3.0 A' (ERROR, fixed). 8.31 (13.5 A double fault) first used S12, which cannot push 13.5 A through its own 13.5 A limit; a 20 A-limit source (S12hi, test only) is used.
* Circuit 9 (first run): 9.06 compared U8's lowest VS (the plug-in ring, -27.5 V) with the hand's steady -26.4 V; the hand comparison now uses the settled value (9.06d) and the lowest keeps the -65 V limit (9.06c). 9.21c's first limit (FR_IN_F <= 0.1 V) read 105 mV of Q7 leakage; the limit is now what 'blocked' means for U10 (under its 1.24 V EN/UVLO). 9.26b read 1.98 V: U7 was modelled drawing its full 0.7 mA in UVLO (the DS start-up current is 75 uA typ; model corrected, self-check M.44 added) and C34 was still charging at 40 ms (run lengthened to 150 ms); its band is one-sided (the hand puts all the leakage into R42). The supply model gained its output capacitor (470 uF, ASSUMED) after circuit 9's runs: without it nothing absorbed the cable inductor's current when a FET snapped off or two supplies met, five mis-plug runs could not be simulated, and row 5's slow ramp showed non-physical 60-100 V spikes at U8's trip (a FAIL of 9.05c on that run). Circuits 7, 8 and 9 were run again with it. After the first mutants.py run: the light rings' data inputs got a 1 Mohm keeper (the D7-bypassed fault could not be simulated: singular matrix at U4's outputs), starting values are given only for nodes the deck has, and a part with every pin on GND is no longer current-sensed. All circuits were run again after these.
* Rows 4, 5, 6 and 11: once the supply had its output capacitor, the runs labelled 'plugged in live' were in fact the adapter switching on while plugged in (it rises over its capacitor's charge time, about 1.5-8 ms), so they were relabelled and a true live plug-in run was added for each (9.04L-9.06L, 9.11L: the adapter up and charged, a 1 us contact into 1 uH). Row 5's slow ramp, row 11's slow ramp and row 23's second case were also run with a 10 uF and a 47 uF output capacitor (no rating reached at either; not kept as checks at first: they are now 9.05f-i, 9.11f-i, 9.23e/f).
* 9.19c (R11 power) had a two-sided 5 % band and read 7.5 % under the hand line, which takes LED2 at 2 V; the violet LED drops more, so the hand is an upper bound and the band is now one-sided. 9.41e first summed the loss in the lead and the capacitors' ESR only, without the lead's plug-in step (1.13 J), then with it (25 mJ, F4's 0.11 ohm left out); it is now an energy balance over the capacitors and S24's input. 9.19 first ran for 40 ms, before S24 (1.5 A) had charged C15-C17 (19.96 V of 25.7 V); it runs 90 ms. The mis-plug runs now raise the supplies over 1 ms with 10 us steps, after a 150 us step let a floating node ring to -56 V in row 41 (9.41a's 'Q6 VDS 60.5 V' on the first run). A run that cannot be simulated now makes its own ERROR row instead of stopping the rest of its group, and a failed power-up is retried with another plug-in ramp.
* Second review (decisions rev 3.4). 9.02b: its limit was 150 uA (U8 alone) and it FAILED at 177 uA; DEC 11 row 2 now says <= 150 uA in U8 plus about 77 uA in R1 + R2 (9.45 V / 123k), <= 230 uA, which is the limit, and U8 now runs at its DS I(REV) maximum, 150 uA (models.lib: new parameter irev, default still the 100 uA typical): 226.9 uA. The other reversed supplies had no current check; 9.04i, 9.06i, 9.08i, 9.10i, 9.12i, 9.14i, 9.17i and 9.17j now show it (INFO: DEC 11 gives no figure) against the DS I(REV) maximum + the supply over its OV divider (netlist values) + 1 uA of TVS leakage (M.70, ASSUMED).
* Second review, two supplies (9.T): 9.T4 read max(-i) after 30 ms, which is S12's own output current (209 uA), not the current into it; it is now max(i) (12.8 A while C15-C17 empty into S12, then S24's whole 1.5 A, 9.T4b). 9.23d had the same sign error (now 13.5 A, S12's sink limit). The run is lengthened from 90 to 150 ms (it settles by 75 ms) and the ratings are gated: Q4 and Q3 against Fig. 11 per pulse (9.T5/9.T6), F2's I2t against 60 A2s (9.T7), C15-C17 against 35 V (9.T8). A second case with an S12 that cannot sink (9.TN, 300 ms, ASSUMED 1 kohm own load) shows the trip and re-close cycle, gated the same way (9.TN5-9.TN8) and S12's output against DEC 11's 16.82 V (9.TN2).
* Second review, 1.13: the run feeds SETUP from an ideal 12.24 V source (no supply limit), so 3.013 A is U3 + U5 at their 2.5 A current-limit inception, not a clipped figure; 1.13b repeats it at the DS maximum inception (5.0 A). 9.01d/e power the board from S9 at 8.55 V held at 2.2 A with no adapter capacitor and the modules at 5 A. All INFO except 9.01e (VIN_PROT >= 7.0 V at the end, DEC 13).
* Second review, 8.03 / 8.04: both read about 22 mV over the hand line because the 1N4148 model's junction (is 2.52 nA) leaks 215 nA of its own at 85 C on top of the subcircuit's ileak. That current is now measured (8.03j) and taken off ileak, so each diode leaks the figure named: 8.03 reads 3.396 V (hand 3.396 V). The limit is now IOVDD + 0.3 V with IOVDD read from the run (3.3 V: the same 3.6 V). 8.04 is set at the boundary leakage, 3.0 uA a line, and reads the limit by construction.
* Second review, 9.21c: its limit had been moved to 1.0 V after the first run read 105 mV, citing U10's 1.24 V typical EN/UVLO threshold; it is now the DS rising minimum, 1.16 V. 9.21e (INFO) adds Q7 at its DS IDSS maximum.
* Second review, ground bounce: 7.48-7.53 added (NT1 at 1 and 10 nH: re-crossings of 1.0 V by Q5's VGS at the die once off, gated at 0 against DEC 13's VGS(th) min; VGS against the PGND_UV net and NT1's voltage, INFO). 8.04 lost its limit (it sits on it by construction).

## What could not be simulated, and why

* Fuse trip times (F2's 10.1 A / 13.5 A opening, F4's 4.1 s in row 24): the fuses are their cold resistance plus R1max. F2's I2t on a re-plug is integrated from the simulated current (2.10) and compared with the DS melting figure; the trip times are the manufacturers' curves, not a simulation.
* What a supply does at its current limit (hiccup, latch): not stated by any source, so not simulated; rows 18 (S12 reversed), 20 (second case), 23 (second case) and 34 stay 'not shown harmless' (INFO).
* The speaker itself and the sound board's amplifier input: the coupling is given as voltages at NT1, +5V_SFX and in the speaker pair, not as sound.
* Rows with no source or no board part: 30 (the UV lead with nothing on it), 37 (S24 straight into the UV strip), 40 (strips straight into the board: impossible and no source). Rows 32, 35 and 36 are electrically the same as rows already run (41 / 34, 33, 13).
* Hours of heating: steady state only (the B.5 precedent's show-length stepping is not needed: every case here is held for good).
* The VS1000's own pins and the WS2812B ring inputs beyond the levels in circuit 8: their internals are not modelled.
* An adapter with no output capacitor at all: row 5's slow ramp aborts (time step too small at VIN_SETUP_F at U8's trip). Every SMPS adapter has some; 100 nF, 10 uF and 47 uF run clean (10 and 47 uF gated: 9.05f-i).

## Netlist and decisions.md

* No disagreement between `netlist.json` and `decisions.md` was found in the parts these circuits use.
* NT1 and NT2 have no electrical value in the netlist ('at least 1 mm of 1 oz'): modelled as 0.5 mOhm and 1 nH (models.lib NETTIE).
* XF2 (the ATO fuse holder) is listed on the same two nets as F2; it is not an electrical part here (F2 is the fuse).
* JP1 is open by default in both the netlist and DEC 7 (simulated open).

## Solver retries in this run

290 retries in 163 runs. A retry loosens the solver's absolute tolerances or the first time step (or, in circuit 9, changes the plug-in ramp); every result was still checked against its limits.

* UV PWM 8 A, 64 counts, Tj 75 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV PWM 8 A, 64 counts, Tj 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV PWM 8 A, 576 counts, Tj 68 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV PWM 10.1 A, 576 counts, Tj 71 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV PWM 13.5 A, 320 counts, Tj 80 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 1-count pulse, VDD 7.6 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 1-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 1-count pulse, VDD 8.4 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 1-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 2-count pulse, VDD 7.6 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 2-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 2-count pulse, VDD 8.4 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 2-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 3-count pulse, VDD 7.6 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 3-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 3-count pulse, VDD 8.4 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 3-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 4-count pulse, VDD 7.6 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 4-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 4-count pulse, VDD 8.4 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 4-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 5-count pulse, VDD 7.6 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 5-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 5-count pulse, VDD 8.4 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 5-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 6-count pulse, VDD 7.6 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 6-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 6-count pulse, VDD 8.4 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 6-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 7-count pulse, VDD 7.6 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 7-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 7-count pulse, VDD 8.4 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 7-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 8-count pulse, VDD 7.6 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 8-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 8-count pulse, VDD 8.4 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 8-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 9-count pulse, VDD 7.6 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 9-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 9-count pulse, VDD 8.4 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 9-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 10-count pulse, VDD 7.6 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 10-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV 10-count pulse, VDD 8.4 V, NTMFS5C628NL_LVT at 60 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV 10-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 1-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 1-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 3 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-4)
* FR 1-count pulse, VDD 8.4 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 1-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 4 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5, first step x4)
* FR 2-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 2-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 2-count pulse, VDD 8.4 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 2-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 3-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 3-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 3-count pulse, VDD 8.4 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 3-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 4-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 4-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 4-count pulse, VDD 8.4 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 4-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 5-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 5-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 5-count pulse, VDD 8.4 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 5-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 6-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 6-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 6-count pulse, VDD 8.4 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 6-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 7-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 7-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 7-count pulse, VDD 8.4 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 7-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 8-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 8-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 8-count pulse, VDD 8.4 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 8-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 9-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 9-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 9-count pulse, VDD 8.4 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 9-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 10-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 10-count pulse, VDD 7.6 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 10-count pulse, VDD 8.4 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 10-count pulse, VDD 8.4 V, NTMFS5C628NL_HVT at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR DUTY_MIN = 2 at 25 kHz, 12 periods: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* UV PWM 8 A, 128 counts, Tj 25 C: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* FR 11-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 12-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 13-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 14-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 15-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 16-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 17-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 18-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 19-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 20-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 21-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 22-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 23-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 24-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 25-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 26-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 27-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 28-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 29-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 30-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 31-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 32-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 33-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 34-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 35-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 36-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 37-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 38-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 39-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 40-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 41-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 42-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 43-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 44-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 45-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 46-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 47-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 48-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 49-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 50-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 51-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 52-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 53-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 54-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 55-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 56-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 57-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 58-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 59-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 60-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 61-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 62-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 63-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR 64-count pulse, VDD 7.6 V, NTMFS5C628NL at 25 C: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* FR PWM 1.5 A, 128 counts, Tj 25 C: 5 (retried with: method=gear itl4=100 abstol=1e-3 vntol=1e-5)
* SETUP alone, both lights commanded on: 5 (retried with: method=gear itl4=100 abstol=1e-3 vntol=1e-5)
* UV fading at 25 kHz with the board running: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV PWM, NT1 1 nH: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* UV PWM, NT1 10 nH: 2 (retried with: method=gear itl4=100 abstol=1e-5 vntol=1e-5, first step x4)
* row 7: S12 in J2, S9 in J1, UV strip on, Q5 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 13: S24 in J3, S9 in J1, fridge strip on, Q8 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 16: S12 in J3, S9 in J1, fridge strip on, Q8 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 18: S12 in J7, S9 in J1, Q5 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 20: S24 reversed in J7, S12 in J2, S9 in J1, Q5 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 21: S24 in J12, S9 in J1, Q8 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 23: S12 in J12, S24 in J3, S9 in J1, Q8 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 23: S12 in J12, S24 in J3, S9 in J1, Q8 on, adapter capacitors 10 uF: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 23: S12 in J12, S24 in J3, S9 in J1, Q8 on, adapter capacitors 47 uF: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 31: UV lead J7 -> J1, S12 in J2, Q5 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 33: the fridge strip on J7 (UV OUT), Q5 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 34: the UV strip on J12 (FRIDGE OUT), Q8 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 38: UV lead J7 -> J3, S12 in J2, fridge strip on, Q8 on, Q5 off: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 38: UV lead J7 -> J3, S12 in J2, fridge strip on, Q8 on, Q5 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* row 39: S12 in J3 with S24 in J12, Q8 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* two supplies: S24 in J7, S12 in J2, S9 in J1, Q5 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)
* two supplies: S24 in J7, S12 (no sink) in J2, S9 in J1, Q5 on: 1 (retried with: method=gear itl4=100 abstol=1e-4 vntol=1e-5)

## How to read the tables

* Every circuit is built from `b6/design/netlist.json` by net name and part value; only the device models (`models.lib`, each checked against its datasheet in circuit 0) and the outside world are written by hand.
* **Hand calc** is the line of `b6/tests/numbers/RESULTS.md` with that number, read at run time; a guard word must still be in that line, or the check is an ERROR. A check FAILS when it breaks its **limit** or falls outside its **agreement** band. Bands were fixed before each check's first run, except as listed above.
* Each circuit ends with a floating-node check: a node with no DC path to ground is a FAIL, even though the run is given a 1 Tohm keeper to finish.
* Circuit 9 runs every mis-plug row electrically, whether or not the plug fits, and scans every part the run reaches against its rating (capacitor voltage, FET VDS / VGS, diode reverse voltage and average current, TVS clamping, regulator and driver inputs, the LM74502's VS and GATE-SRC). A row DEC 11 calls harmless FAILS on any broken rating; a fuse over its hold current or a supply at its limit is listed as protection acting, not harm.

## 0. Models against their own datasheet figures (models.lib)

| id | quantity | simulated | hand calc | agreement | limit | result |
|---|---|---|---|---|---|---|
| M.01 | NTMFS5C628NL RDS(on) at VGS 10 V, ID 50 A, 25 C | 2.411 mohm | 2.4 mohm (DS max 2.4 mohm) | within 2 % |  | PASS |
| M.02 | NTMFS5C628NL RDS(on) at VGS 4.5 V, ID 50 A, 25 C | 3.348 mohm | 3.3 mohm (DS max 3.3 mohm) | within 2 % |  | PASS |
| M.03 | RDS(on) at 75 C / at 25 C (VGS 10 V, 50 A) | 1.242 x | 1.23 x (DS Fig. 5) | within 5 % |  | PASS |
| M.04 | RDS(on) at 100 C / at 25 C (VGS 10 V, 50 A) | 1.399 x | 1.38 x (DS Fig. 5) | within 5 % |  | PASS |
| M.05 | RDS(on) at 150 C / at 25 C (VGS 10 V, 50 A) | 1.787 x | 1.78 x (DS Fig. 5) | within 5 % |  | PASS |
| M.06 | drain current at VGS 2.5 V, VDS 5 V (transfer curve) | 23.89 A | 25 A (DS Fig. 2 (typical, read off the graph)) | within 15 % |  | PASS |
| M.07 | drain current at VGS 2.75 V, VDS 5 V (transfer curve) | 52.4 A | 50 A (DS Fig. 2 (typical, read off the graph)) | within 15 % |  | PASS |
| M.08 | drain current at VGS 3.0 V, VDS 5 V (transfer curve) | 91.1 A | 100 A (DS Fig. 2 (typical, read off the graph)) | within 15 % |  | PASS |
| M.09 | VGS(th) at 135 uA, VGS = VDS (typical card) | 1.555 V | 1.6 V (DS 1.2 to 2.0 V) | between 1.2 V and 2 V |  | PASS |
| M.10 | VGS(th) at 135 uA, high-threshold card (the slow corner) | 1.995 V | 2 V (DS max 2.0 V) | within 3 % |  | PASS |
| M.10L | VGS(th) at 135 uA, low-threshold card (the fast corner) | 1.195 V | 1.2 V (DS min 1.2 V) | within 3 % |  | PASS |
| M.11 | VGS(th) change from 25 C to 100 C | -352.4 mV | -375 mV (DS -5.0 mV/C x 75 C) | within 20 % |  | PASS |
| M.12 | body diode forward voltage at 1 A | 670.8 mV | 670 mV (DS Fig. 10 (typical)) | within 3 % |  | PASS |
| M.13 | body diode forward voltage at 40 A | 788.9 mV | 790 mV (DS Fig. 10 (typical)) | within 3 % |  | PASS |
| M.14 | gate charge to the plateau, Qgs (48 V, 50 A) | 9.74e-09 C | 1.2e-08 C (DS Qgs 12 nC typ) | within 30 % |  | PASS |
| M.15 | plateau charge, Qgd (drain leaves the clamp to the gate 0.2 V above its plateau) | 5.308e-09 C | 4.5e-09 C (DS Qgd 4.5 nC typ) | within 30 % |  | PASS |
| M.16 | total gate charge to 4.5 V | 2.174e-08 C | 2.4e-08 C (DS Qg 24 nC typ) | within 20 % |  | PASS |
| M.17 | total gate charge to 10 V | 4.52e-08 C | 5.2e-08 C (DS Qg 52 nC typ) | within 15 % |  | PASS |
| M.18 | gate plateau voltage at 50 A | 2.734 V | 3 V (DS Vgp 3.0 V typ) | within 15 % |  | PASS |
| M.19 | Coss at VDS 25 V (gate to source) | 1.689 nF | 1.7 nF (DS Coss 1700 pF typ) | within 10 % |  | PASS |
| M.20 | charge through Crss as the drain rises 0 -> 26.4 V | 2.799e-09 C | 2.9e-09 C (hand line 17.06: 2.9 nC through Crss to 26.4 V (its Fig. 7 fit)) | within 15 % |  | PASS |
| M.30 | LM74502 OV rising threshold (typical card) | 1.247 V | 1.25 V (DS VOVR 1.25 V typ) | within 1 % |  | PASS |
| M.31 | LM74502 OV falling threshold (typical card) | 1.146 V | 1.143 V (DS VOVF 1.143 V typ) | within 1 % |  | PASS |
| M.32 | LM74502 GATE-SRC with the pump at rest | 12.19 V | 12.4 V (DS pump turns off at VCAP-VS 12.4 V typ) | within 5 % | <= 15 V (DS GATE-SRC abs max 15 V) | PASS |
| M.33 | LM74502 gate driver enable delay with 0.47 uF on VCAP | 10.02 ms | 10.26 ms (DS Eq. 1: 75 us + C x 6.5 V / 300 uA (the model leaves out the 75 us)) | within 5 % |  | PASS |
| M.34 | LM74502 I_GATE: 4.7 nF charged 0.1 -> 5 V | 59.97 uA | 60 uA (DS I_GATE 60 uA typ) | within 3 % |  | PASS |
| M.35 | LM74502 OV turn-off: OV step to gate below 1 V (4.7 nF) | 591 ns | 600 ns (DS tOVP_OFF 0.6 us typ) | within 50 % | <= 1 us (DS tOVP_OFF max 1 us) | PASS |
| M.40 | UCC27524A output pull-down at 10 mA (ROL) | 500 mohm | 500 mohm (DS ROL 0.5 ohm typ (D)) | within 3 % |  | PASS |
| M.41 | UCC27524A output pull-up at -10 mA (ROH) | 5.001 ohm | 5 ohm (DS ROH 5 ohm typ (D, DC, PMOS only)) | within 3 % |  | PASS |
| M.44 | UCC27524A start-up current in UVLO (VDD 3.4 V, inputs low). _added 2026-12-18 after circuit 9's first run (the model drew 0.7 mA in UVLO)_ | 75 uA | 75 uA (DS IDD(off) 75 uA typ (25-145), D package) | within 5 % |  | PASS |
| M.42 | UCC27524A UVLO start (VDD rising, input high) | 4.156 V | 4.2 V (DS VON 4.2 V typ (3.7 to 4.65)) | within 2 % |  | PASS |
| M.43 | UCC27524A rise 20-80 % into 1.8 nF with the DC ROH (DS tR 7 ns typ, 18 max: the model is SLOWER, since ROH is the PMOS alone; timing results are on the slow side) | 12.79 ns |  |  |  | INFO |
| M.50 | LM2937-8 output at 12 V in, 0.2 A (vset 8.0) | 7.999 V | 8 V (DS / DEC 2.3) | within 0.5 % |  | PASS |
| M.51 | LM2937 in dropout: 8.0 V in, 0.2 A (DEC 2.3: 0.50 V) | 7.499 V | 7.5 V (DS / DEC 2.3) | within 0.5 % |  | PASS |
| M.52 | LM2937 in dropout: 8.0 V in, 50 mA (DS max 0.25 V) | 7.757 V | 7.75 V (DS / DEC 2.3) | within 0.5 % |  | PASS |
| M.53 | LM2937 ground current at 0.2 A | 20.01 mA | 20 mA (DS max 20 mA at full load (DEC 2.3 takes it)) | within 2 % |  | PASS |
| M.54 | OKI-78SR-5 output at 12 V in, 0.5 A | 4.975 V | 5 V (DS nominal) | within 1 % |  | PASS |
| M.54L | OKI-78SR-5 output change from 7.5 V to 36 V in (line regulation) | 0.002538 x | 0.002457 x (DS line regulation 0.25 % over 7-36 V) | within 5 % |  | PASS |
| M.60 | SB560 VF at 5 A | 650.1 mV | 650 mV (DS max 0.65 V) | within 2 % |  | PASS |
| M.61 | SB560 VF at 13.5 A | 1.016 V | 990 mV (DEC 4.7 line 0.45 + 0.04 I (not stated above 5 A)) | within 5 % |  | PASS |
| M.62 | 1N5819 VF at 0.1 A | 340 mV | 340 mV (DS max (DEC 2.3)) | within 2 % |  | PASS |
| M.63 | 1N5819 VF at 1 A | 600.1 mV | 600 mV (DS max (DEC 2.3)) | within 2 % |  | PASS |
| M.64 | 1N4148 VF at 10 mA | 689.6 mV |  |  | <= 1 V (DS max 1.0 V) | PASS |
| M.65 | 1N4148 VF at 28 uA | 419.4 mV | 430 mV (DS Fig. 2 typical, as DEC 7.3 reads it) | within 5 % |  | PASS |
| M.66 | BAT85 VF at 1 mA | 308 mV | 320 mV (DS max table) | within 5 % |  | PASS |
| M.67 | BAT85 VF at 10 mA | 400.9 mV | 400 mV (DS max table) | within 5 % |  | PASS |
| M.68 | SMBJ28CA voltage at 1 mA (VBR) | 34.24 V | 34.4 V (DEC: VBR 31.1 to 34.4 V (model at the maximum)) | between 31.1 V and 34.47 V |  | PASS |
| M.69 | SMBJ28CA clamp at 13.3 A (VC) | 46.15 V | 45.4 V (DEC: VC 45.4 V) | within 2 % |  | PASS |
| M.70 | SMBJ28CA leakage at 28 V (VRWM) | 28.5 pA |  |  | <= 1 uA (ASSUMED 1 uA at VRWM (typical SMBJ figure; no datasheet text read)) | PASS |
| M.71 | 74AHCT125 output HIGH at -8 mA, VCC 4.5 V | 3.8 V | 3.8 V (DS VOH min) | within 1 % |  | PASS |

## 1. SETUP input: J1 -> F1 -> U8 (LM74502) driving Q1 + Q2 -> VIN_PROT

| id | quantity | simulated | hand calc | agreement | limit | result |
|---|---|---|---|---|---|---|
| 1.01 | over-voltage trip, input rising (min corner: LM74502 min, divider min) | 13.95 V | 13.98 V (1.05) | within 2 % or 1 mV | >= 12.6 V (DEC 13: must pass the 9 V adapter's 12.6 V clamp) | PASS |
| 1.04 | over-voltage release, input falling (min corner). _read at the controller's comparator; the gate then needs ms to recharge through the dv/dt capacitor_ | 12.78 V | 12.76 V (1.08) | within 2 % or 1 mV | >= 12.75 V (DEC 13: release >= 12.75 V (above 12.24 V)) | PASS |
| 1.02 | over-voltage trip, input rising (typ corner: LM74502 typ, divider typ) | 15.35 V | 15.38 V (1.06) | within 2 % or 1 mV | >= 12.6 V (DEC 13: must pass the 9 V adapter's 12.6 V clamp) | PASS |
| 1.05 | over-voltage release, input falling (typ corner). _read at the controller's comparator; the gate then needs ms to recharge through the dv/dt capacitor_ | 14.09 V | 14.06 V (1.09) | within 2 % or 1 mV | >= 12.75 V (DEC 13: release >= 12.75 V (above 12.24 V)) | PASS |
| 1.03 | over-voltage trip, input rising (max corner: LM74502 max, divider max) | 16.79 V | 16.82 V (1.07) | within 2 % or 1 mV | >= 12.6 V (DEC 13: must pass the 9 V adapter's 12.6 V clamp) | PASS |
| 1.06 | over-voltage release, input falling (max corner). _read at the controller's comparator; the gate then needs ms to recharge through the dv/dt capacitor_ | 15.45 V | 15.42 V (1.10) | within 2 % or 1 mV | >= 12.75 V (DEC 13: release >= 12.75 V (above 12.24 V)) | PASS |
| 1.07 | highest input during the window run (the ramp's top): the cut-off has acted below it | 16.79 V |  |  | <= 21.6 V (DEC 13: must block >= 21.6 V) | PASS |
| 1.Fw | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 1.10 | first plug-in at 12.24 V, I_GATE 60 uA: highest current into the output | 601 mA | 583.6 mA (4.03) | within 15 % | <= 1 A (DEC 13: inrush <= 1 A on the first plug-in) | PASS |
| 1.11 | first plug-in at 12.24 V: output ramp time (5-95 % / 0.9) | 4.591 ms | 4.488 ms (4.07) | within 15 % |  | PASS |
| 1.12 | first plug-in at 12.24 V, I_GATE 77 uA: highest current into the output | 765.8 mA | 749 mA (4.04) | within 15 % | <= 1 A (DEC 13: inrush <= 1 A on the first plug-in) | PASS |
| 1.13 | first plug-in with U3 and U5 starting at once into C6 / C8 at their 2.5 A current-limit inception (DS typical; no soft start is stated): highest current into VIN_PROT. _over 1 A for 895 us; ideal 12.24 V source (no supply limit); VIN_PROT lowest once past 7 V: 7.009 V (the modules' 7 V minimum: the model's turn-on edge holds it there). Bench check: S9 on its lowest mains, scope VIN_PROT, +5V and +5V_SFX at plug-in; 9.01d/e run it from S9 held at 2.2 A with no adapter capacitor_ | 3.013 A |  |  | <= 1 A (DEC 13 inrush limit (written for C_OUT alone)) | INFO: over its limit (shown as a finding, not gated) |
| 1.13b | first plug-in with U3 and U5 starting at once into C6 / C8 at their 5 A current-limit inception (DS maximum; no soft start is stated): highest current into VIN_PROT. _over 1 A for 610 us; ideal 12.24 V source (no supply limit); VIN_PROT lowest once past 7 V: 7.006 V (the modules' 7 V minimum: the model's turn-on edge holds it there). Bench check: S9 on its lowest mains, scope VIN_PROT, +5V and +5V_SFX at plug-in; 9.01d/e run it from S9 held at 2.2 A with no adapter capacitor_ | 4.944 A |  |  | <= 1 A (DEC 13 inrush limit (written for C_OUT alone)) | INFO: over its limit (shown as a finding, not gated) |
| 1.Fi | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 1.14 | re-plug at 12.24 V with the output empty and the dv/dt capacitor charged: energy in Q1. _peak 78 W, 149.5 us above 10 % of the peak_ | 7.078 mJ |  |  | <= 16.03 mJ (DEC 13: <= 1/2 C V^2 = 16.03 mJ) | PASS |
| 1.15 | re-plug: Q1 average power over that pulse, against Fig. 11's line for its length | 47.34 W |  |  | <= 858 W (DS Fig. 11 (hand 4.25 / 4.35 readings) at 149.5 us) | PASS |
| 1.Fr | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |

## 2. UV input: J2 -> F2 -> U9 (LM74502) driving Q3 + Q4 -> UV_12V

| id | quantity | simulated | hand calc | agreement | limit | result |
|---|---|---|---|---|---|---|
| 2.01 | over-voltage trip, input rising (min corner: LM74502 min, divider min) | 13.95 V | 13.98 V (2.01) | within 2 % or 1 mV | >= 12.6 V (DEC 13: must pass the 9 V adapter's 12.6 V clamp) | PASS |
| 2.04 | over-voltage release, input falling (min corner). _read at the controller's comparator; the gate then needs ms to recharge through the dv/dt capacitor_ | 12.78 V | 12.76 V (2.04) | within 2 % or 1 mV | >= 12.75 V (DEC 13: release >= 12.75 V (above 12.24 V)) | PASS |
| 2.02 | over-voltage trip, input rising (typ corner: LM74502 typ, divider typ) | 15.52 V | 15.38 V (2.02) | within 2 % or 1 mV | >= 12.6 V (DEC 13: must pass the 9 V adapter's 12.6 V clamp) | PASS |
| 2.05 | over-voltage release, input falling (typ corner). _read at the controller's comparator; the gate then needs ms to recharge through the dv/dt capacitor_ | 14.09 V | 14.06 V (2.05) | within 2 % or 1 mV | >= 12.75 V (DEC 13: release >= 12.75 V (above 12.24 V)) | PASS |
| 2.03 | over-voltage trip, input rising (max corner: LM74502 max, divider max) | 16.79 V | 16.82 V (2.03) | within 2 % or 1 mV | >= 12.6 V (DEC 13: must pass the 9 V adapter's 12.6 V clamp) | PASS |
| 2.06 | over-voltage release, input falling (max corner). _read at the controller's comparator; the gate then needs ms to recharge through the dv/dt capacitor_ | 15.45 V | 15.42 V (2.06) | within 2 % or 1 mV | >= 12.75 V (DEC 13: release >= 12.75 V (above 12.24 V)) | PASS |
| 2.07 | highest input during the window run (the ramp's top): the cut-off has acted below it | 16.79 V |  |  | <= 21.6 V (DEC 13: must block >= 21.6 V) | PASS |
| 2.Fw | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 2.10 | first plug-in at 12.24 V, I_GATE 60 uA: highest current into the output | 815.6 mA | 818.2 mA (4.13) | within 15 % | <= 1.5 A (DEC 13: inrush <= 1.5 A on the first plug-in) | PASS |
| 2.11 | first plug-in at 12.24 V: output ramp time (5-95 % / 0.9) | 45.52 ms | 44.88 ms (4.15) | within 15 % |  | PASS |
| 2.12 | first plug-in at 12.24 V, I_GATE 77 uA: highest current into the output | 1.048 A | 1.05 A (4.14) | within 15 % | <= 1.5 A (DEC 13: inrush <= 1.5 A on the first plug-in) | PASS |
| 2.Fi | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 2.14 | re-plug at 12.24 V with the output empty and the dv/dt capacitor charged: energy in Q3. _peak 392.7 W, 412 us above 10 % of the peak_ | 64.04 mJ |  |  | <= 225.1 mJ (DEC 13: <= 1/2 C V^2 = 225.1 mJ) | PASS |
| 2.15 | re-plug: Q3 average power over that pulse, against Fig. 11's line for its length | 155.4 W |  |  | <= 858 W (DS Fig. 11 (hand 4.25 / 4.35 readings) at 412 us) | PASS |
| 2.16 | re-plug: F2 I2t. _hand: V^2 C / (2 R) with 2 x 42 mohm; the simulation adds F2, the FETs and the 1 uH_ | 2.419 A2s | 2.675 A2s (4.26) | hand is an upper bound: 0x to 1.25x of it | <= 60 A2s (DS ATOF 7.5 A melting I2t 60 A2s (DEC 4.3)) | PASS |
| 2.Fr | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |

## 3. FRIDGE input: J3 -> F3 -> U10 (LM74502) driving Q6 + Q7 -> FR_24V

| id | quantity | simulated | hand calc | agreement | limit | result |
|---|---|---|---|---|---|---|
| 3.01 | over-voltage trip, input rising (min corner: LM74502 min, divider min) | 30.02 V | 30.08 V (3.04) | within 2 % or 1 mV | >= 26.4 V (DEC 13: must pass 26.4 V) | PASS |
| 3.04 | over-voltage release, input falling (min corner). _read at the controller's comparator; the gate then needs ms to recharge through the dv/dt capacitor_ | 27.51 V | 27.45 V (3.07) | within 2 % or 1 mV | >= 27.45 V (DEC 13: release >= 27.45 V) | PASS |
| 3.02 | over-voltage trip, input rising (typ corner: LM74502 typ, divider typ) | 33.07 V | 33.14 V (3.05) | within 2 % or 1 mV | >= 26.4 V (DEC 13: must pass 26.4 V) | PASS |
| 3.05 | over-voltage release, input falling (typ corner). _read at the controller's comparator; the gate then needs ms to recharge through the dv/dt capacitor_ | 30.37 V | 30.3 V (3.08) | within 2 % or 1 mV | >= 27.45 V (DEC 13: release >= 27.45 V) | PASS |
| 3.03 | over-voltage trip, input rising (max corner: LM74502 max, divider max) | 36.21 V | 36.28 V (3.06) | within 2 % or 1 mV | >= 26.4 V (DEC 13: must pass 26.4 V) | PASS |
| 3.06 | over-voltage release, input falling (max corner). _read at the controller's comparator; the gate then needs ms to recharge through the dv/dt capacitor_ | 33.33 V | 33.26 V (3.09) | within 2 % or 1 mV | >= 27.45 V (DEC 13: release >= 27.45 V) | PASS |
| 3.07 | highest input during the window run (the ramp's top): the cut-off has acted below it | 36.21 V |  |  | <= 38 V (the run's top (DEC 5.2: D3 may clamp first, hand 3.15)) | PASS |
| 3.Fw | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 3.10 | first plug-in at 26.4 V, I_GATE 60 uA: highest current into the output | 399.5 mA | 401.8 mA (4.29) | within 15 % | <= 1 A (DEC 13: inrush <= 1 A on the first plug-in) | PASS |
| 3.11 | first plug-in at 26.4 V: output ramp time (5-95 % / 0.9) | 14.95 ms | 14.52 ms (4.31) | within 15 % |  | PASS |
| 3.12 | first plug-in at 26.4 V, I_GATE 77 uA: highest current into the output | 513.1 mA | 515.7 mA (4.30) | within 15 % | <= 1 A (DEC 13: inrush <= 1 A on the first plug-in) | PASS |
| 3.Fi | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 3.14 | re-plug at 26.4 V with the output empty and the dv/dt capacitor charged: energy in Q6. _peak 360.4 W, 128 us above 10 % of the peak_ | 30.18 mJ |  |  | <= 77.01 mJ (DEC 13: <= 1/2 C V^2 = 77.01 mJ) | PASS |
| 3.15 | re-plug: Q6 average power over that pulse, against Fig. 11's line for its length | 235.8 W |  |  | <= 858 W (DS Fig. 11 (hand 4.25 / 4.35 readings) at 128 us) | PASS |
| 3.Fr | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |

## 4. UV switch: D6 -> R17 -> U7 A -> R9 -> Q5; D4 freewheel; C15-C18; UV strip + lead on J7; UV supply on J2

| id | quantity | simulated | hand calc | agreement | limit | result |
|---|---|---|---|---|---|---|
| 4.01 | 8 A setting, continuous: strip current (the strip model's calibration) | 8.012 A |  |  |  | INFO |
| 4.02 | 8 A continuous, 60 C air: Q3 junction (Q4 the same). _conduction only, Rds at its own Tj (self-heated)_ | 68.98 C | 69.22 C (10.39) | rise over 60 C within 30 % | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.03 | 8 A continuous, 50 C air: Q3 junction (Q4 the same). _conduction only, Rds at its own Tj (self-heated)_ | 58.58 C | 58.8 C (10.38) | rise over 50 C within 30 % | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.04 | 10.1 A setting, continuous: strip current (the strip model's calibration) | 10.11 A |  |  |  | INFO |
| 4.05 | 10.1 A continuous, 60 C air: Q3 junction (Q4 the same). _conduction only, Rds at its own Tj (self-heated)_ | 74.69 C | 75.06 C (10.47) | rise over 60 C within 30 % | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.06 | 10.1 A continuous, 50 C air: Q3 junction (Q4 the same). _conduction only, Rds at its own Tj (self-heated)_ | 64.03 C | 64.38 C (10.46) | rise over 50 C within 30 % | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.07 | 13.5 A setting, continuous: strip current (the strip model's calibration) | 13.5 A |  |  |  | INFO |
| 4.08 | 13.5 A continuous, 60 C air: Q3 junction (Q4 the same). _conduction only, Rds at its own Tj (self-heated)_ | 87.85 C | 88.7 C (10.53) | rise over 60 C within 30 % | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.09 | 13.5 A continuous, 50 C air: Q3 junction (Q4 the same). _conduction only, Rds at its own Tj (self-heated)_ | 76.51 C | 77.19 C (10.52) | rise over 50 C within 30 % | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.Fdc | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 4.10 | 8 A strip, 0.5 uH lead (square current), 25 kHz, any duty, 60 C air: highest Q5 junction. _worst at duty 0.97 of 0.1, 0.3, 0.5, 0.7, 0.9, 0.97 (each self-heated, 2 passes); the hand line takes full conduction plus both edges at picked times_ | 73.8 C | 77.92 C (10.44) | hand rise over 60 C is an upper bound: 0.3x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.11 | 8 A, 0.5 uH lead, any duty: highest Q5 loss (conduction + switching). _worst at duty 0.97 of 0.1, 0.3, 0.5, 0.7, 0.9, 0.97 (each self-heated, 2 passes); hand 10.40: 348.7 mW at 50 C air_ | 275.9 mW |  |  |  | INFO |
| 4.12 | 8 A strip, 5 uH lead, any duty, 60 C air: highest Q5 junction. _worst at duty 0.97 of 0.1, 0.3, 0.5, 0.7, 0.9, 0.97 (each self-heated, 2 passes)_ | 72.38 C |  |  | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.13 | 8 A strip, either lead, any duty, 60 C air: highest D4 junction. _worst at duty 0.9 of 0.1, 0.3, 0.5, 0.7, 0.9, 0.97 (each self-heated, 2 passes), lead 5 uH; the hand line decays the full 8 A through 5 uH (an upper bound)_ | 64.83 C | 65.26 C (12.11) | hand rise over 60 C is an upper bound: 0.2x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.14 | 8 A, either lead, any duty: highest D4 loss | 193.2 mW | 210.6 mW (12.09) | hand is an upper bound: 0.2x to 1.3x of it |  | PASS |
| 4.15 | 8 A, either lead, any duty: highest D4 average current | 319.4 mA | 317.5 mA (12.08) | hand is an upper bound: 0.2x to 1.3x of it | <= 5 A (DS SB560 5 A average) | PASS |
| 4.16 | 8 A, 0.5 uH lead, 50 C air, at that worst duty: Q5 junction | 63.29 C | 67.44 C (10.43) | hand rise over 50 C is an upper bound: 0.3x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.17 | 8 A, 50 C air, at D4's worst duty and lead: D4 junction | 54.91 C | 55.26 C (12.10) | hand rise over 50 C is an upper bound: 0.2x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.Fsw | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 4.20 | 10.1 A strip, 0.5 uH lead, duty 0.97 (25 kHz), 60 C air: Q5 junction | 82.28 C | 86.76 C (10.50) | hand rise over 60 C is an upper bound: 0.3x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.21 | 10.1 A strip, 0.5 uH lead, duty 0.97 (25 kHz), 50 C air: Q5 junction | 71.44 C | 75.88 C (10.49) | hand rise over 50 C is an upper bound: 0.3x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.22 | 10.1 A strip, 5 uH lead, duty 0.97, 60 C air: Q5 junction | 79.81 C |  |  | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.23 | 10.1 A strip, 5 uH lead, duty 0.5 and 0.9, 60 C air: highest D4 junction | 67.5 C | 69.1 C (12.16) | hand rise over 60 C is an upper bound: 0.2x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.24 | 10.1 A, 5 uH lead, those duties: D4 average current | 462 mA |  |  | <= 5 A (DS SB560 5 A average) | PASS |
| 4.25 | 13.5 A strip, 0.5 uH lead, duty 0.97 (25 kHz), 60 C air: Q5 junction | 101.4 C | 106.5 C (10.56) | hand rise over 60 C is an upper bound: 0.3x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.26 | 13.5 A strip, 0.5 uH lead, duty 0.97 (25 kHz), 50 C air: Q5 junction | 89.79 C | 94.71 C (10.55) | hand rise over 50 C is an upper bound: 0.3x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.27 | 13.5 A strip, 5 uH lead, duty 0.97, 60 C air: Q5 junction | 96.59 C |  |  | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.28 | 13.5 A strip, 5 uH lead, duty 0.5 and 0.9, 60 C air: highest D4 junction | 72.77 C | 78.31 C (12.21) | hand rise over 60 C is an upper bound: 0.2x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 4.29 | 13.5 A, 5 uH lead, those duties: D4 average current | 697.3 mA |  |  | <= 5 A (DS SB560 5 A average) | PASS |
| 4.Fhe | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 4.30 | 8 A strip, 0.5 uH lead, duty 0.5, 25 kHz: ripple current in C15 (each of C15-C17) | 1.395 A | 1.333 A (12.42) | within 20 % | <= 2.038 A (DEC 13: <= 80 % of 2.548 A (hand 12.37)) | PASS |
| 4.31 | 10.1 A strip, 0.5 uH lead, duty 0.5, 25 kHz: ripple current in C15 (each of C15-C17) | 1.778 A | 1.683 A (12.45) | within 20 % | <= 2.548 A (DEC 13: <= 100 % of 2.548 A (hand 12.37)) | PASS |
| 4.32 | 13.5 A strip, 0.5 uH lead, duty 0.5, 25 kHz: ripple current in C15 (each of C15-C17) | 2.407 A | 2.25 A (12.48) | within 20 % | <= 2.548 A (DEC 13: <= 100 % of 2.548 A (hand 12.37)) | PASS |
| 4.33 | 8 A, duty 0.5: ripple current in C15-C17 together | 4.184 A | 4.007 A (12.34) | within 20 % |  | PASS |
| 4.34 | 8 A, duty 0.5: ripple current in the UV supply cable. _sensitive to the cable's assumed 1 uH / 42 mohm and the capacitors' ESR_ | 183.1 mA | 142.3 mA (12.35) | within 50 % |  | PASS |
| 4.35 | 8 A, duty 0.5: UV_12V ripple peak to peak (hand: 26.67 mV capacitive + 48 mV ESR, 12.50 / 12.51) | 94.17 mV |  |  |  | INFO |
| 4.Fri | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 4.36 | 8 A, lead 0.5 or 5 uH, 20 nH loop: highest Q5 drain voltage. _hand: 12.24 V + VF + 20 nH x I over its 28 ns current fall, an upper bound_ | 13.84 V | 18.75 V (12.56) | hand is an upper bound: 0.6x to 1.3x of it | <= 40 V (DEC 13: Q5 VDS <= 40 V while switching) | PASS |
| 4.37 | 10.1 A, lead 0.5 or 5 uH, 20 nH loop: highest Q5 drain voltage. _hand: 12.24 V + VF + 20 nH x I over its 28 ns current fall, an upper bound_ | 13.82 V | 20.35 V (12.57) | hand is an upper bound: 0.6x to 1.3x of it | <= 40 V (DEC 13: Q5 VDS <= 40 V while switching) | PASS |
| 4.38 | 13.5 A, lead 0.5 or 5 uH, 20 nH loop: highest Q5 drain voltage. _hand: 12.24 V + VF + 20 nH x I over its 28 ns current fall, an upper bound_ | 13.79 V | 22.92 V (12.58) | hand is an upper bound: 0.6x to 1.3x of it | <= 40 V (DEC 13: Q5 VDS <= 40 V while switching) | PASS |
| 4.39 | 13.5 A at 25 kHz, either lead: highest OV_UV (ringing) against U9's lowest trip | 992.7 mV |  |  | <= 1.165 V (DS VOVR min 1.165 V: no nuisance trip) | PASS |
| 4.40 | 13.5 A at 25 kHz, either lead: U9's OV comparator (0 = never tripped) | 0 |  |  | <= 0.5 (no nuisance trip) | PASS |
| 4.41 | 13.5 A at 25 kHz, either lead: highest Q5 gate-source voltage | 7.588 V |  |  | <= 15 V (DEC 13: VGS <= 15 V) | PASS |
| 4.Fed | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |

## 5. Fridge switch: D7 -> R19 -> U7 B -> R14 -> Q8; D8 freewheel; C22, C23; fridge strip + 2 uH lead on J12; S24 on J3

| id | quantity | simulated | hand calc | agreement | limit | result |
|---|---|---|---|---|---|---|
| 5.01 | 1.5 A setting, continuous: strip current (the strip model's calibration) | 1.51 A |  |  |  | INFO |
| 5.02 | 1.5 A continuous, 60 C air: Q6 junction (Q7 the same) | 60.77 C | 60.78 C (11.04) | rise over 60 C within 30 % | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 5.Fdc | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 5.03 | fridge strip 1.5 A, 25 kHz, any duty, 60 C air: highest Q8 junction. _duties 0.1, 0.5, 0.9, 0.97, each self-heated (2 passes); worst at 0.97; hand: switching by picks (48.6 mW) + the document's 18 mW Coss term, an upper bound_ | 62.77 C | 69.21 C (11.13) | hand rise over 60 C is an upper bound: 0.15x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 5.04 | fridge strip 1.5 A, any duty: highest Q8 loss. _duties 0.1, 0.5, 0.9, 0.97, each self-heated (2 passes); worst at 0.97; hand 11.12: 73.69 mW_ | 22.18 mW |  |  |  | INFO |
| 5.05 | fridge strip 1.5 A, any duty, 60 C air: highest D8 junction | 60.02 C |  |  | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 5.06 | fridge strip 1 A, duty 0.5, 25 kHz: ripple current in C22 | 407.3 mA |  |  | <= 410 mA (DEC 13: C22 0.41 A rms at 1 A) | PASS |
| 5.07 | fridge strip 1 A, duty 0.5, 60 C air: Q8 junction | 62.06 C | 66.66 C (11.26) | hand rise over 60 C is an upper bound: 0.15x to 1.3x of it | <= 125 C (DEC 13: Tj <= 125 C at 60 C air) | PASS |
| 5.08 | fridge strip 1 A, duty 0.5: D8 loss | 252.4 uW |  |  | <= 50 mW (DEC 5.1: under 50 mW (hand 11.27)) | PASS |
| 5.Fsw | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 5.09 | 1.5 A, 2 uH lead, 20 nH loop: highest Q8 drain voltage | 27.59 V |  |  | <= 40 V (DEC 13: Q8 VDS <= 40 V while switching) | PASS |
| 5.10 | 1.5 A, 5 uH lead, 20 nH loop: highest Q8 drain voltage | 27.77 V |  |  | <= 40 V (DEC 13: Q8 VDS <= 40 V while switching) | PASS |
| 5.11 | 25 kHz, 2 or 5 uH lead: highest OV_FR (ringing) against U10's lowest trip | 993.5 mV |  |  | <= 1.165 V (DS VOVR min 1.165 V: no nuisance trip) | PASS |
| 5.12 | 25 kHz, 2 or 5 uH lead: U10's OV comparator (0 = never tripped) | 0 |  |  | <= 0.5 (no nuisance trip) | PASS |
| 5.13 | 25 kHz, 2 or 5 uH lead: highest Q8 gate-source voltage | 7.588 V |  |  | <= 15 V (DEC 13: VGS <= 15 V) | PASS |
| 5.Fed | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |

## 6. Minimum duty: Mega pin -> U7 -> Q5 / Q8, strip + lead (UV 8 A, 5 uH; fridge 1.5 A, 2 uH), single pulses and 25 kHz runs

| id | quantity | simulated | hand calc | agreement | limit | result |
|---|---|---|---|---|---|---|
| 6.01 | Q5 fully-on time, 1 count, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 50.45 ns to 86.54 ns; hand with a 2.6 V plateau: 25.66 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 66.34 ns | 16.97 ns (14.01) | information only |  | INFO |
| 6.02 | Q5 fully-on time, 1 count, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 60.2 ns to 93.61 ns; hand with a 2.6 V plateau: 39.75 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 74.4 ns | 31.75 ns (14.03) | information only |  | INFO |
| 6.03 | Q5 fully-on time, 2 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 134.1 ns to 169.6 ns; hand with a 2.6 V plateau: 121.2 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 149.7 ns | 112.5 ns (14.05) | information only |  | INFO |
| 6.04 | Q5 fully-on time, 2 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 143.5 ns to 176.7 ns; hand with a 2.6 V plateau: 134.5 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 157.7 ns | 126.4 ns (14.07) | information only |  | INFO |
| 6.05 | Q5 fully-on time, 3 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 203.5 ns to 238.8 ns; hand with a 2.6 V plateau: 196.3 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 219 ns | 187.5 ns (14.09) | information only |  | INFO |
| 6.06 | Q5 fully-on time, 3 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 212.8 ns to 245.8 ns; hand with a 2.6 V plateau: 209.3 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 226.9 ns | 201.2 ns (14.11) | information only |  | INFO |
| 6.07 | Q5 fully-on time, 4 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 268.6 ns to 303.9 ns; hand with a 2.6 V plateau: 264.7 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 284.1 ns | 255.9 ns (14.13) | information only |  | INFO |
| 6.08 | Q5 fully-on time, 4 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 277.9 ns to 310.8 ns; hand with a 2.6 V plateau: 277.6 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 291.9 ns | 269.4 ns (14.15) | information only |  | INFO |
| 6.09 | Q5 fully-on time, 5 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 332.2 ns to 367.4 ns; hand with a 2.6 V plateau: 330.1 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 347.6 ns | 321.3 ns (14.17) | information only |  | INFO |
| 6.10 | Q5 fully-on time, 5 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 341.4 ns to 374.4 ns; hand with a 2.6 V plateau: 343 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 355.5 ns | 334.8 ns (14.19) | information only |  | INFO |
| 6.11 | Q5 fully-on time, 6 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 395.1 ns to 430.3 ns; hand with a 2.6 V plateau: 394.1 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 410.6 ns | 385.3 ns (14.21) | information only |  | INFO |
| 6.12 | Q5 fully-on time, 6 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 404.4 ns to 437.3 ns; hand with a 2.6 V plateau: 406.9 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 418.4 ns | 398.8 ns (14.23) | information only |  | INFO |
| 6.13 | Q5 fully-on time, 7 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 457.8 ns to 493 ns; hand with a 2.6 V plateau: 457.4 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 473.2 ns | 448.6 ns (14.25) | information only |  | INFO |
| 6.14 | Q5 fully-on time, 7 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 467 ns to 500 ns; hand with a 2.6 V plateau: 470.2 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 481.1 ns | 462 ns (14.27) | information only |  | INFO |
| 6.15 | Q5 fully-on time, 8 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 520.4 ns to 555.6 ns; hand with a 2.6 V plateau: 520.3 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 535.8 ns | 511.5 ns (14.29) | information only |  | INFO |
| 6.16 | Q5 fully-on time, 8 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 529.6 ns to 562.6 ns; hand with a 2.6 V plateau: 533.1 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 543.7 ns | 524.9 ns (14.31) | information only |  | INFO |
| 6.17 | Q5 fully-on time, 9 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 582.9 ns to 618.1 ns; hand with a 2.6 V plateau: 583 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 598.4 ns | 574.2 ns (14.33) | information only |  | INFO |
| 6.18 | Q5 fully-on time, 9 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 592.2 ns to 625.1 ns; hand with a 2.6 V plateau: 595.8 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 606.2 ns | 587.7 ns (14.35) | information only |  | INFO |
| 6.19 | Q5 fully-on time, 10 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 645.4 ns to 680.7 ns; hand with a 2.6 V plateau: 645.6 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 660.9 ns | 636.8 ns (14.37) | information only |  | INFO |
| 6.20 | Q5 fully-on time, 10 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 654.7 ns to 687.6 ns; hand with a 2.6 V plateau: 658.5 ns; the hand takes 8 A at the plateau, here the 5 uH lead holds the current low, so the plateau sits near VGS(th)_ | 668.7 ns | 650.3 ns (14.39) | information only |  | INFO |
| 6.21 | Q8 fully-on time, 1 count, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 43.62 ns to 81.86 ns; DEC 6.1's Q8 column: 49 ns_ | 58.14 ns | 34.55 ns (14.41) | information only |  | INFO |
| 6.22 | Q8 fully-on time, 1 count, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 51.56 ns to 89.34 ns; DEC 6.1's Q8 column: 61 ns_ | 70.28 ns | 48 ns (14.42) | information only |  | INFO |
| 6.23 | Q8 fully-on time, 2 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 128.7 ns to 165.8 ns; DEC 6.1's Q8 column: 141 ns_ | 142.6 ns | 130.2 ns (14.43) | information only |  | INFO |
| 6.24 | Q8 fully-on time, 2 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 136 ns to 172.9 ns; DEC 6.1's Q8 column: 152 ns_ | 154.4 ns | 142.9 ns (14.44) | information only |  | INFO |
| 6.25 | Q8 fully-on time, 3 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 198.3 ns to 235.3 ns; DEC 6.1's Q8 column: 214 ns_ | 212.2 ns | 205.4 ns (14.45) | information only |  | INFO |
| 6.26 | Q8 fully-on time, 3 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 205.5 ns to 242.4 ns; DEC 6.1's Q8 column: 226 ns_ | 223.9 ns | 217.8 ns (14.46) | information only |  | INFO |
| 6.27 | Q8 fully-on time, 4 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 263.6 ns to 300.6 ns; DEC 6.1's Q8 column: 282 ns (no hand line for this count)_ | 277.5 ns |  |  |  | INFO |
| 6.28 | Q8 fully-on time, 4 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 270.7 ns to 307.6 ns; DEC 6.1's Q8 column: 294 ns (no hand line for this count)_ | 289.1 ns |  |  |  | INFO |
| 6.29 | Q8 fully-on time, 5 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 327.3 ns to 364.2 ns; DEC 6.1's Q8 column: 348 ns (no hand line for this count)_ | 341.1 ns |  |  |  | INFO |
| 6.30 | Q8 fully-on time, 5 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 334.4 ns to 371.1 ns; DEC 6.1's Q8 column: 359 ns (no hand line for this count)_ | 352.8 ns |  |  |  | INFO |
| 6.31 | Q8 fully-on time, 6 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 390.3 ns to 427.3 ns; DEC 6.1's Q8 column: 411 ns (no hand line for this count)_ | 404.1 ns |  |  |  | INFO |
| 6.32 | Q8 fully-on time, 6 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 397.4 ns to 434.2 ns; DEC 6.1's Q8 column: 423 ns (no hand line for this count)_ | 415.8 ns |  |  |  | INFO |
| 6.33 | Q8 fully-on time, 7 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 453.1 ns to 490 ns; DEC 6.1's Q8 column: 475 ns (no hand line for this count)_ | 466.9 ns |  |  |  | INFO |
| 6.34 | Q8 fully-on time, 7 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 460.1 ns to 497 ns; DEC 6.1's Q8 column: 486 ns (no hand line for this count)_ | 478.5 ns |  |  |  | INFO |
| 6.35 | Q8 fully-on time, 8 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 515.7 ns to 552.6 ns; DEC 6.1's Q8 column: 538 ns (no hand line for this count)_ | 529.5 ns |  |  |  | INFO |
| 6.36 | Q8 fully-on time, 8 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 522.7 ns to 559.6 ns; DEC 6.1's Q8 column: 549 ns (no hand line for this count)_ | 541.1 ns |  |  |  | INFO |
| 6.37 | Q8 fully-on time, 9 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 578.3 ns to 615.2 ns; DEC 6.1's Q8 column: 600 ns (no hand line for this count)_ | 592.1 ns |  |  |  | INFO |
| 6.38 | Q8 fully-on time, 9 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 585.3 ns to 622.1 ns; DEC 6.1's Q8 column: 612 ns (no hand line for this count)_ | 603.7 ns |  |  |  | INFO |
| 6.39 | Q8 fully-on time, 10 counts, VDD 7.6 V (typical threshold, 25 C). _over the three threshold corners: 640.8 ns to 677.8 ns; DEC 6.1's Q8 column: 663 ns_ | 654.6 ns | 654.7 ns (14.47) | information only |  | INFO |
| 6.40 | Q8 fully-on time, 10 counts, VDD 8.4 V (typical threshold, 25 C). _over the three threshold corners: 647.8 ns to 684.7 ns; DEC 6.1's Q8 column: 674 ns_ | 666.2 ns | 666.9 ns (14.48) | information only |  | INFO |
| 6.41 | Q8 at 1 count, VDD 7.6 V, slowest threshold corner: fully-on time (fully on from 1 count) | 43.62 ns | 34.55 ns (14.49) | information only | >= 1 ns (DEC 6.1: Q8 fully on from 1 count) | PASS |
| 6.42 | Q8 at 1 count, VDD 8.4 V, slowest threshold corner: fully-on time (fully on from 1 count) | 51.56 ns | 48 ns (14.50) | information only | >= 1 ns (DEC 6.1: Q8 fully on from 1 count) | PASS |
| 6.43 | Q5 at 1 count, slowest threshold corner, either VDD: fully-on time (DEC 6.1: fully on from 1 count) | 50.45 ns |  |  | >= 1 ns (DEC 6.1) | INFO |
| 6.44 | Q5, 1 count: fully-on time spread over VDD and threshold (max / min). _50.45 ns to 93.61 ns_ | 1.855 x |  |  | <= 2 x (DEC 6.1's 2x rule) | INFO |
| 6.45 | Q5, 2 counts (DUTY_MIN): fully-on time spread over VDD and threshold (max / min). _134.1 ns to 176.7 ns_ | 1.317 x |  |  | <= 2 x (DEC 6.1: the count excluded is the one whose fully-on time spreads more than 2x) | PASS |
| 6.46 | Q8, 1 count: fully-on time spread over VDD and threshold (max / min). _43.62 ns to 89.34 ns_ | 2.048 x |  |  | <= 2 x (DEC 6.1's 2x rule) | INFO: over its limit (shown as a finding, not gated) |
| 6.47 | Q8, 2 counts (DUTY_MIN): fully-on time spread over VDD and threshold (max / min). _128.7 ns to 172.9 ns_ | 1.344 x |  |  | <= 2 x (DEC 6.1: the count excluded is the one whose fully-on time spreads more than 2x) | PASS |
| 6.Fta | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 6.48 | Q5 at DUTY_MIN = 2, 25 kHz, periods 3-12: cycle-to-cycle change of the fully-on time ((max - min) / mean). _150.2 ns to 150.3 ns_ | 0.0002896 x |  |  | <= 0.01 x (DEC 6.1 / 13: the DUTY_MIN pulse the same every cycle (1 %, fixed here)) | PASS |
| 6.49 | UV strip at DUTY_MIN, periods 3-12: cycle-to-cycle change of the light (strip charge per period). _average strip current 1.003 mA_ | 0.0002411 x |  |  | <= 0.01 x (the same every cycle (1 %, fixed here)) | PASS |
| 6.50 | Q8 at DUTY_MIN = 2, 25 kHz, periods 3-12: cycle-to-cycle change of the fully-on time ((max - min) / mean). _142.6 ns to 142.6 ns_ | 1.774e-05 x |  |  | <= 0.01 x (DEC 6.1 / 13: the DUTY_MIN pulse the same every cycle (1 %, fixed here)) | PASS |
| 6.51 | FR strip at DUTY_MIN, periods 3-12: cycle-to-cycle change of the light (strip charge per period). _average strip current 2.545 mA_ | 9.208e-06 x |  |  | <= 0.01 x (the same every cycle (1 %, fixed here)) | PASS |
| 6.Fcy | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 6.52 | UV strip: light (strip charge per period) from one count to the next, smallest ratio, counts 2-64 each and 96, 128, 192, 256, 384, 512, 639. _smallest between 63 and 64 counts_ | 1.029 x |  |  | >= 1.001 x (DEC 6.1 / 13: light rises with every count from DUTY_MIN up) | PASS |
| 6.53 | UV strip: average current at DUTY_MIN = 2 counts (25 kHz), against 8.167 A at 639 counts. _0.0123 % of it; 1 count: 733.9 uA_ | 1.001 mA |  |  |  | INFO |
| 6.54 | UV strip: first count whose light reaches 0.1 % of full (where light first shows; the bench gamma table decides) | 13 counts |  |  |  | INFO |
| 6.55 | FR strip: light (strip charge per period) from one count to the next, smallest ratio, counts 2-64 each and 96, 128, 192, 256, 384, 512, 639. _smallest between 63 and 64 counts_ | 1.017 x |  |  | >= 1.001 x (DEC 6.1 / 13: light rises with every count from DUTY_MIN up) | PASS |
| 6.56 | FR strip: average current at DUTY_MIN = 2 counts (25 kHz), against 1.51 A at 639 counts. _0.168 % of it; 1 count: 1.468 mA_ | 2.537 mA |  |  |  | INFO |
| 6.57 | FR strip: first count whose light reaches 0.1 % of full (where light first shows; the bench gamma table decides) | 2 counts |  |  |  | INFO |
| 6.Fcu | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |

## 7. Partial power (DEC 12) and coupling: the whole board, supplies on J1 / J2 / J3, the Mega on or off

| id | quantity | simulated | hand calc | agreement | limit | result |
|---|---|---|---|---|---|---|
| 7.01 | Q5 gate with U7 unpowered, drain ramping to 12.24 V (over 44.88 ms): highest VGS | 1.17 mV | 1.34 mV (17.11) | within 30 % or 1 mV | <= 1 V (DEC 13: VGS(th) min about 1.0 V at 60 C) | PASS |
| 7.02 | Q5 gate with U7 unpowered, drain stepping to 12.24 V (time constant 252 us): highest VGS | 104 mV | 113.9 mV (17.12) | within 30 % | <= 1 V (DEC 13: VGS(th) min about 1.0 V at 60 C) | PASS |
| 7.03 | Q5 gate with U7 unpowered, drain stepping to 12.24 V (time constant 44 us): highest VGS | 249.2 mV | 272.6 mV (17.13) | within 30 % | <= 1 V (DEC 13: VGS(th) min about 1.0 V at 60 C) | PASS |
| 7.04 | Q5 gate with U7 unpowered, drain stepping to 12.24 V (time constant 1 us): highest VGS | 528.7 mV | 571.2 mV (17.14) | hand is an upper bound: 0.5x to 1.15x of it | <= 1 V (DEC 13: VGS(th) min about 1.0 V at 60 C) | PASS |
| 7.05 | Q5 gate with U7 unpowered, drain stepping to 23.3 V (time constant 1 us): highest VGS | 683.9 mV | 714 mV (17.15) | hand is an upper bound: 0.5x to 1.15x of it | <= 1 V (DEC 13: VGS(th) min about 1.0 V at 60 C) | PASS |
| 7.06 | Q8 gate with U7 unpowered, drain ramping to 26.4 V (over 14.52 ms): highest VGS | 7.48 mV | 8.398 mV (17.04) | within 30 % or 1 mV | <= 1 V (DEC 13: VGS(th) min about 1.0 V at 60 C) | PASS |
| 7.07 | Q8 gate with U7 unpowered, drain stepping to 26.4 V (time constant 44 us): highest VGS | 365.8 mV | 397.7 mV (17.03) | within 30 % | <= 1 V (DEC 13: VGS(th) min about 1.0 V at 60 C) | PASS |
| 7.08 | Q8 gate with U7 unpowered, drain stepping to 26.4 V (time constant 1 us): highest VGS | 714.4 mV | 738.4 mV (17.02) | hand is an upper bound: 0.5x to 1.15x of it | <= 1 V (DEC 13: VGS(th) min about 1.0 V at 60 C) | PASS |
| 7.Fco | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 7.20 | USB only, every Mega output HIGH: +5V (back-power) | 0 V |  |  | <= 100 mV (DEC 12: no back-powering (0.1 V, fixed here)) | PASS |
| 7.21 | USB only, every Mega output HIGH: +5V_SFX (back-power) | 0 V |  |  | <= 100 mV (DEC 12: no back-powering (0.1 V, fixed here)) | PASS |
| 7.22 | USB only, every Mega output HIGH: VIN_PROT (back-power) | -1.475 uV |  |  | <= 100 mV (DEC 12: no back-powering (0.1 V, fixed here)) | PASS |
| 7.23 | USB only, every Mega output HIGH: V8_REG (back-power) | 8.32e-13 V |  |  | <= 100 mV (DEC 12: no back-powering (0.1 V, fixed here)) | PASS |
| 7.24 | USB only, every Mega output HIGH: UV_GATE (back-power) | -368.5 pV |  |  | <= 100 mV (DEC 12: no back-powering (0.1 V, fixed here)) | PASS |
| 7.25 | USB only, every Mega output HIGH: FR_GATE (back-power) | -221.2 pV |  |  | <= 100 mV (DEC 12: no back-powering (0.1 V, fixed here)) | PASS |
| 7.26 | USB only: VIN_SENSE (the code reads 0 V) | -266 nV |  |  | <= 50 mV (DEC 12: 0 V) | PASS |
| 7.27 | USB only: largest current out of any Mega output driven HIGH | 498.8 uA |  |  | <= 1 mA (DEC 12: no pin feeds an unpowered part (1 mA, fixed here; the pull-downs take 0.5 mA)) | PASS |
| 7.28 | SETUP on, Mega in reset: UV_DRV | 0 V |  |  | <= 1 V (DS U7 input low 1.0 V min) | PASS |
| 7.29 | SETUP on, Mega in reset: FR_DRV | 0 V |  |  | <= 1 V (DS U7 input low 1.0 V min) | PASS |
| 7.30 | SETUP on, Mega in reset: UV_GATE | -3.89e-13 V |  |  | <= 100 mV (gate held off (0.1 V, fixed here)) | PASS |
| 7.31 | SETUP on, Mega in reset: FR_GATE | -2.33e-13 V |  |  | <= 100 mV (gate held off (0.1 V, fixed here)) | PASS |
| 7.32 | SETUP on, Mega in reset: RING1_BUF | 0 V |  |  | <= 440 mV (U4 output LOW (DS VOL 0.44 V)) | PASS |
| 7.32b | SETUP on, Mega in reset: VIN_PROT (the board is up: the check above is not a dead board) | 12.22 V |  |  | >= 11.5 V (S12 less the input path) | PASS |
| 7.33 | S12 in J2 alone, the Mega off: UV_12V (LED2 lit) | 12.24 V |  |  | >= 11.63 V (DEC 12: the rail is live) | PASS |
| 7.34 | S12 in J2 alone: Q5 drain current (strip off) | 17.83 pA |  |  | <= 10 uA (DEC 12: IDSS 10 uA max at 25 C) | PASS |
| 7.35 | S12 in J2 alone: VIN_PROT and V8_REG (nothing else powered), the higher | 8.32e-13 V |  |  | <= 100 mV (DEC 12: nothing else powered (0.1 V, fixed here)) | PASS |
| 7.36 | S24 in J3 alone, the Mega off: FR_24V (LED3 lit) | 26.4 V |  |  | >= 25.08 V (DEC 12: the rail is live) | PASS |
| 7.37 | S24 in J3 alone: Q8 drain current (strip off) | 32.66 pA |  |  | <= 10 uA (DEC 12: IDSS 10 uA max at 25 C) | PASS |
| 7.38 | S24 in J3 alone: VIN_PROT and V8_REG (nothing else powered), the higher | 8.32e-13 V |  |  | <= 100 mV (DEC 12: nothing else powered (0.1 V, fixed here)) | PASS |
| 7.39 | SETUP alone, both lights commanded on: UV_12V and FR_24V, the higher (dark) | -1.045 mV |  |  | <= 100 mV (DEC 12: their rails are dead (0.1 V, fixed here)) | PASS |
| 7.Fst | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 7.40 | UV fading (8 A strip, 25 kHz, duty stepped every 1 ms): voltage across NT1 (PGND_UV - GND), peak | 606.1 mV |  |  |  | INFO |
| 7.41 | the same: NT1 voltage in the speaker band (1-20 kHz harmonics of the 1 ms tick), rms | 18.44 nV |  |  |  | INFO |
| 7.42 | the same: VIN_PROT ripple, peak to peak | 10.03 mV |  |  |  | INFO |
| 7.43 | the same: +5V_SFX ripple, peak to peak (U5 follows VIN_PROT by its DS line regulation only, ASSUMED at every frequency) | 3.075 uV |  |  |  | INFO |
| 7.44 | the same: +5V_SFX in the speaker band (1-20 kHz), rms | 520.5 nV |  |  |  | INFO |
| 7.45 | magnetic pick-up, UV lead next to the speaker pair for 0.5 m (M = 44.63 nH, ASSUMED geometry), 8 A at 1 kHz PWM, D = 0.5: emf in the speaker band (harmonics up to 20 kHz), rms. _-60 dB below the amplifier's 1.35 W full scale; at the PWM frequency itself 1.054 mV rms_ | 3.456 mV |  |  |  | INFO |
| 7.46 | magnetic pick-up, UV lead next to the speaker pair for 0.5 m (M = 44.63 nH, ASSUMED geometry), 8 A at 4 kHz PWM, D = 0.5: emf in the speaker band (harmonics up to 20 kHz), rms. _-53 dB below the amplifier's 1.35 W full scale; at the PWM frequency itself 4.386 mV rms_ | 7.582 mV |  |  |  | INFO |
| 7.47 | magnetic pick-up, UV lead next to the speaker pair for 0.5 m (M = 44.63 nH, ASSUMED geometry), 8 A at 25 kHz PWM, D = 0.5: emf in the speaker band (harmonics up to 20 kHz), rms (none of its harmonics falls in the band). _-250 dB below the amplifier's 1.35 W full scale; at the PWM frequency itself 28.34 mV rms_ | 0 V |  |  |  | INFO |
| 7.Fsp | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 7.48 | Q5 switching 8 A at 25 kHz, NT1 1 nH: times Q5's VGS at the die rises back through 1.0 V once it has fallen under it (until the next turn-on). _three periods; from 1 us after turn-off on, /VGS/ at the die at most 45.15 uV_ | 0 |  |  | <= 0 (DEC 13: Q5 VGS from coupling under VGS(th) min, about 1.0 V at 60 C) | PASS |
| 7.49 | the same, NT1 1 nH: Q5's VGS against the PGND_UV net (its source pad), the highest once it has fallen under 0.5 V. _a bump of about 15 ns at the turn-off edge: the voltage across the 10 nH of switching loop in Q5's source (ASSUMED), not seen at the die; the drain current stays within 8.121 A through it, and with no loop inductance there is no bump_ | 1.615 V |  |  | <= 1 V (VGS(th) min about 1.0 V at 60 C) | INFO: over its limit (shown as a finding, not gated) |
| 7.50 | the same, NT1 1 nH: voltage across NT1 (PGND_UV - GND), the largest. _-579.8 mV to 168.9 mV: the gate current's own L di/dt, inside Q5's gate loop, so not added to Q5's VGS at the die_ | 579.8 mV |  |  |  | INFO |
| 7.51 | Q5 switching 8 A at 25 kHz, NT1 10 nH: times Q5's VGS at the die rises back through 1.0 V once it has fallen under it (until the next turn-on). _three periods; from 1 us after turn-off on, /VGS/ at the die at most 45.36 uV_ | 0 |  |  | <= 0 (DEC 13: Q5 VGS from coupling under VGS(th) min, about 1.0 V at 60 C) | PASS |
| 7.52 | the same, NT1 10 nH: Q5's VGS against the PGND_UV net (its source pad), the highest once it has fallen under 0.5 V. _a bump of about 15 ns at the turn-off edge: the voltage across the 10 nH of switching loop in Q5's source (ASSUMED), not seen at the die; the drain current stays within 8.062 A through it, and with no loop inductance there is no bump_ | 1.629 V |  |  | <= 1 V (VGS(th) min about 1.0 V at 60 C) | INFO: over its limit (shown as a finding, not gated) |
| 7.53 | the same, NT1 10 nH: voltage across NT1 (PGND_UV - GND), the largest. _-3.301 V to 1.465 V: the gate current's own L di/dt, inside Q5's gate loop, so not added to Q5's VGS at the die_ | 3.301 V |  |  |  | INFO |
| 7.Fbo | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |

## 8. DC: Mega pins -> D9-D15 / U6 -> the sound board; BTN_EXT / STAFF_EXT clamps; U11 and the SETUP rails

| id | quantity | simulated | hand calc | agreement | limit | result |
|---|---|---|---|---|---|---|
| 8.01 | Mega LOW on D27-D33: highest sound-board pin (the 1N4148's VF at 33 uA), 25 C | 421.3 mV | 438.4 mV (15.10) | within 5 % | <= 990 mV (DEC 13: LOW <= 0.99 V (VS1000 VIL)) | PASS |
| 8.02 | Mega LOW on D27-D33: highest sound-board pin (the 1N4148's VF at 33 uA), 0 C | 484.4 mV | 490 mV (15.11) | within 5 % | <= 990 mV (DEC 13: LOW <= 0.99 V (VS1000 VIL)) | PASS |
| 8.03j | 1N4148 model: its junction's own reverse current at 85 C, 1.6 V (ileak 0), taken off the leakage set in 8.03 / 8.04. _first run: not taken off, so 8.03 / 8.04 read about 22 mV high (216 nA x 100k)_ | 214.7 nA |  |  |  | INFO |
| 8.03 | Mega HIGH on D27-D33, 1N4148 leakage 960.4 nA (85 C, hand 15.05): highest sound-board pin | 3.396 V | 3.396 V (15.07) | within 2 % or 1 mV | <= 3.6 V (DEC 13: sound-board pins <= IOVDD + 0.3 V (IOVDD 3.3 V in this run)) | PASS |
| 8.04 | Mega HIGH on D27-D33, 1N4148 leakage 3 uA each, the boundary leakage: 0.3 V over the 100k pull-up = 3.0 uA (DEC 7.3's requirement), where a pin reaches IOVDD + 0.3 V (3.6 V): highest sound-board pin. _sits on DEC 13's IOVDD + 0.3 V by construction: it shows the boundary, it is not a finding_ | 3.6 V |  |  |  | INFO |
| 8.Fli | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 8.05 | VS1000 TX HIGH at U6 1A (under R27 470k and U6's input) | 3.293 V |  |  | >= 2 V (DS U6 VIH 2.0 V (DEC 13: VOH >= 2.31 V against it)) | PASS |
| 8.06 | TX HIGH: the Mega's RX1 (D19) through U6 and R29 | 5 V |  |  | >= 3 V (Mega VIH 0.6 x 5 V (hand 15.17)) | PASS |
| 8.07 | ACT idle: SFX_ACT_3V3 (100k pull-up against R28 470k) | 2.721 V | 2.721 V (15.24) | within 1 % or 1 mV | >= 2 V (DS U6 VIH 2.0 V) | PASS |
| 8.08 | ACT idle: the Mega's A0 | 5 V |  |  | >= 3 V (Mega VIH 0.6 x 5 V) | PASS |
| 8.09 | TX LOW: the Mega's D19 | 0 V |  |  | <= 1.5 V (Mega VIL 0.3 x 5 V (hand 15.32)) | PASS |
| 8.10 | ACT LOW: the Mega's A0 | 0 V |  |  | <= 1.5 V (Mega VIL 0.3 x 5 V) | PASS |
| 8.11 | sound board unplugged: U6 1A (R27 470k against U6's 1 uA input leakage) | 470 mV | 470 mV (15.28) | within 1 % or 1 mV | <= 800 mV (DS U6 VIL 0.8 V: reads LOW) | PASS |
| 8.Fbu | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 8.12 | 24 V on BTN_EXT: D2 pin above the Mega's VCC | 354.5 mV | 367.9 mV (15.36) | within 10 % | <= 400 mV (DEC 13: pin <= VCC + 0.4 V) | PASS |
| 8.13 | 24 V on BTN_EXT: R32 current (the clamp's) | 3.967 mA | 3.964 mA (15.35) | within 5 % | <= 5 mA (DEC 13: clamp current <= 5 mA) | PASS |
| 8.14 | 24 V on BTN_EXT: R31 current | 1.9 mA | 1.9 mA (15.38) | within 1 % or 1 mA |  | PASS |
| 8.15 | 24 V on BTN_EXT: R31 power | 36.1 mW | 36.1 mW (15.40) | within 2 % | <= 250 mW (0.25 W part (ASSUMED, DEC 8)) | PASS |
| 8.16 | 24 V on BTN_EXT: R32 power | 73.97 mW | 73.86 mW (15.41) | within 10 % | <= 250 mW (0.25 W part (ASSUMED, DEC 8)) | PASS |
| 8.17 | 12 V on BTN_EXT: R32 current | 1.422 mA | 1.419 mA (15.42) | within 10 % | <= 5 mA (DEC 13) | PASS |
| 8.18 | 24 V on STAFF_EXT (J8): D3 pin above the Mega's VCC | 354.5 mV |  |  | <= 400 mV (DEC 13: pin <= VCC + 0.4 V) | PASS |
| 8.Fbu | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 8.19 | 8.55 V in, 1.26 A rings + 1.0 A sound + 0.2 A Mega: VIN_PROT | 8.298 V | 8.273 V (5.05) | within 2 % | >= 7 V (DEC 13: VIN_PROT >= 7.0 V) | PASS |
| 8.20 | the same, U11 at its 7.6 V minimum: VIN_MEGA (the lowest) | 7.218 V | 7.182 V (5.10) | within 3 % | >= 7 V (DEC 13: VIN_MEGA >= 7.0 V) | PASS |
| 8.21 | the same: +5V (U3 at 1.26 A) | 4.929 V |  |  | >= 4.8 V (DEC 13: 4.8-5.2 V) | PASS |
| 8.22 | the same: +5V_SFX (U5 at 1.0 A) | 4.942 V |  |  | >= 4.8 V (DEC 13: 4.8-5.2 V) | PASS |
| 8.23 | 12.24 V in, Mega 0.1 A, U11 at its 8.4 V maximum: VIN_MEGA (the highest; U11 regulates over the whole SETUP range, so the input does not move it) | 8.063 V | 8.2 V (5.18) | within 3 % | <= 8.4 V (DEC 13: VIN_MEGA <= 8.4 V) | PASS |
| 8.24 | U11 at 12.24 V in, 0.2 A Mega + U7 + R42, Vout at its 7.6 V minimum: loss. _the hand takes a 20-30 mA ground current_ | 1.204 W | 1.235 W (5.29) | hand is an upper bound: 0.7x to 1.1x of it |  | PASS |
| 8.25 | U11 junction at 12.24 V in, 60 C air (50 C/W) | 120.2 C | 121.7 C (5.31) | hand rise over 60 C is an upper bound: 0.7x to 1.1x of it | <= 125 C (DEC 13: U11 Tj <= 125 C) | PASS |
| 8.27 | U11 junction at 12.24 V in, 50 C air (50 C/W) | 110.2 C | 111.7 C (5.30) | hand rise over 50 C is an upper bound: 0.7x to 1.1x of it | <= 125 C (DEC 13: U11 Tj <= 125 C) | PASS |
| 8.28 | U11 at 9.45 V in, 0.2 A Mega + U7 + R42, Vout at its 7.6 V minimum: loss. _the hand takes a 20-30 mA ground current_ | 566.7 mW | 678.3 mW (5.26) | hand is an upper bound: 0.7x to 1.1x of it |  | PASS |
| 8.29 | U11 junction at 9.45 V in, 60 C air (50 C/W) | 88.33 C | 93.91 C (5.28) | hand rise over 60 C is an upper bound: 0.7x to 1.1x of it | <= 125 C (DEC 13: U11 Tj <= 125 C) | PASS |
| 8.Fra | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 8.30 | Q1 / Q2 at 3 A (adapter overload), 60 C air, 125 C/W: the hotter junction | 63.06 C | 63.15 C (11.02) | rise over 60 C within 30 % | <= 125 C (DEC 13: Tj <= 125 C) | PASS |
| 8.31 | Q1 / Q2 at 13.5 A (the double fault, until F1 trips), 60 C air, 125 C/W: the hotter junction | 158.4 C | 156.4 C (11.19) | rise over 60 C within 30 % | <= 175 C (DEC 13: Tj <= 175 C) | PASS |
| 8.Fin | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |

## 9. Mis-plug rows 1-41 (DEC 11) and two supplies at once

| id | quantity | simulated | hand calc | agreement | limit | result |
|---|---|---|---|---|---|---|
| 9.01a | row 1: S9 (8.55 V) in J1, rings 1.26 A, sound 1.0 A, Mega 0.2 A: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.01b | row 1: VIN_PROT | 8.298 V | 8.27 V (16.01) | within 2 % | >= 7 V (DEC 13: >= 7.0 V) | PASS |
| 9.01c | row 1: VIN_MEGA (U11 at its 7.6 V minimum) | 7.218 V | 7.182 V (16.02) | within 3 % | >= 7 V (DEC 13: >= 7.0 V) | PASS |
| 9.01d | row 1 power-up (S9 8.55 V, 2.2 A, no adapter capacitor, OKIs at 5 A): VIN_PROT lowest from its first 7 V until +5V and +5V_SFX are up. _S9 at 2.2 A at most; U11's output (V8_REG) is still rising (dropout) through it; S9's real overload response (hiccup, its timing) is not stated: bench check_ | 6.95 V |  |  | >= 7 V (OKI-78SR-5 7 V minimum (DS)) | INFO: over its limit (shown as a finding, not gated) |
| 9.01e | row 1 power-up, the same: VIN_PROT at the end (the board came up). _+5V 5 V, +5V_SFX 4.996 V at the end. It comes up in the model, with S9 held steady at 2.2 A; an S9 that hiccups on the surge is not shown: bench check_ | 8.528 V |  |  | >= 7 V (DEC 13: >= 7.0 V) | PASS |
| 9.02a | row 2: S9 reversed in J1: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.02b | row 2: current drawn from the reversed S9 (U8 at its DS I(REV) maximum, 150 uA, plus the OV divider R1 + R2). _U8's VS pin alone: 150 uA; first run: limit 150 uA (U8 alone) with U8 at 100 uA, 177 uA, FAIL_ | 226.9 uA |  |  | <= 230 uA (DEC 11 row 2 (rev 3.4): <= 150 uA in U8 + about 77 uA in R1 + R2, <= 230 uA in all) | PASS |
| 9.02c | row 2: VIN_PROT (blocked) | 194.3 uV |  |  | <= 100 mV (DEC 11: blocked (0.1 V, fixed here)) | PASS |
| 9.03a | row 3: S12 in J1, the show's full 5 V load, Mega 0.2 A: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.03b | row 3: U11 loss at 12.24 V, 0.2 A | 1.172 W | 1.235 W (16.03) | hand is an upper bound: 0.7x to 1.1x of it |  | PASS |
| 9.03c | row 3: U11 Tj at 0.2 A, 60 C air | 118.6 C | 121.7 C (16.05) | hand rise over 60 C is an upper bound: 0.7x to 1.1x of it | <= 125 C (DEC 13) | PASS |
| 9.03e | row 3: U11 Tj at 0.2 A, 50 C air | 108.6 C | 111.7 C (16.04) | hand rise over 50 C is an upper bound: 0.7x to 1.1x of it | <= 125 C (DEC 13) | PASS |
| 9.03d | row 3: U11 Tj at 0.1 A, 60 C air | 97.22 C | 98.55 C (16.07) | hand rise over 60 C is an upper bound: 0.7x to 1.1x of it | <= 125 C (DEC 13) | PASS |
| 9.03f | row 3: U11 Tj at 0.1 A, 50 C air | 87.22 C | 88.55 C (16.06) | hand rise over 50 C is an upper bound: 0.7x to 1.1x of it | <= 125 C (DEC 13) | PASS |
| 9.03g | row 3: VIN_MEGA, U11 at its 8.4 V maximum | 8.063 V |  |  | <= 8.4 V (DEC 13: <= 8.4 V) | PASS |
| 9.03h | row 3: the Mega's regulator at 0.1 A, 50 C air: 50 + (VIN_MEGA - 5) x 0.1 x 110. _VIN_MEGA from this simulation_ | 83.69 C | 85.2 C (16.08) | hand is an upper bound: 0.9x to 1.05x of it |  | PASS |
| 9.04a | row 4: S12 reversed in J1 (adapter switched on while plugged in): ratings broken. _no rating reached [run: supplies rise over 20 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.04i | row 4: current drawn from the reversed S12 (U8 at its DS I(REV) maximum, plus the OV divider R1 + R2). _U8's VS pin alone: 150 uA. DEC 11 gives no figure for this row: shown, not gated (the bound is the model's own parts)_ | 249.5 uA |  |  | <= 250.5 uA (DS I(REV) 150 uA max + 12.24 V / 123 kohm (R1 + R2) + 1 uA TVS (M.70, ASSUMED)) | INFO |
| 9.04b | row 4: VIN_PROT (U8 never on) | 239 uV |  |  | <= 100 mV (DEC 11: blocked / never on (0.1 V, fixed here)) | PASS |
| 9.05a | row 5: S24 in J1 (adapter switched on while plugged in): ratings broken. _no rating reached [run: supplies rise over 20 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.05b | row 5: VIN_PROT (U8 never on) | 391.1 uV |  |  | <= 100 mV (DEC 11: blocked / never on (0.1 V, fixed here)) | PASS |
| 9.06a | row 6: S24 reversed in J1 (adapter switched on while plugged in): ratings broken. _no rating reached [run: supplies rise over 20 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.06i | row 6: current drawn from the reversed S24 (U8 at its DS I(REV) maximum, plus the OV divider R1 + R2). _U8's VS pin alone: 150 uA. DEC 11 gives no figure for this row: shown, not gated (the bound is the model's own parts)_ | 364.7 uA |  |  | <= 365.6 uA (DS I(REV) 150 uA max + 26.4 V / 123 kohm (R1 + R2) + 1 uA TVS (M.70, ASSUMED)) | INFO |
| 9.06b | row 6: VIN_PROT (U8 never on) | 422.8 uV |  |  | <= 100 mV (DEC 11: blocked / never on (0.1 V, fixed here)) | PASS |
| 9.06c | row 6: U8 VS, the lowest (the plug-in step rings below -26.4 V) | -26.4 V |  |  | >= -65 V (DEC 13: VS >= -65 V) | PASS |
| 9.06d | row 6: U8 VS once settled | -26.4 V | -26.4 V (16.10) | within 2 % | >= -65 V (DEC 13: VS >= -65 V) | PASS |
| 9.04L | row 4: S12 reversed plugged live into J1 (charged adapter, 1 us contact): ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.04Lv | row 4, live plug: U8 VS, the furthest from 0 (the plug-in ring) | -15.96 V |  |  | >= -65 V (DEC 13: /VS/ <= 65 V) | PASS |
| 9.04Lb | row 4, live plug: VIN_PROT (U8 never on) | 2.052 mV |  |  | <= 100 mV (DEC 11: blocked / never on (0.1 V, fixed here)) | PASS |
| 9.05L | row 5: S24 plugged live into J1 (charged adapter, 1 us contact): ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.05Lv | row 5, live plug: U8 VS, the furthest from 0 (the plug-in ring) | 40.23 V |  |  | <= 65 V (DEC 13: /VS/ <= 65 V) | PASS |
| 9.05Lb | row 5, live plug: VIN_PROT (U8 never on) | 5.83 mV |  |  | <= 100 mV (DEC 11: blocked / never on (0.1 V, fixed here)) | PASS |
| 9.06L | row 6: S24 reversed plugged live into J1 (charged adapter, 1 us contact): ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.06Lv | row 6, live plug: U8 VS, the furthest from 0 (the plug-in ring) | -34.32 V |  |  | >= -65 V (DEC 13: /VS/ <= 65 V) | PASS |
| 9.06Lb | row 6, live plug: VIN_PROT (U8 never on) | 3.827 mV |  |  | <= 100 mV (DEC 11: blocked / never on (0.1 V, fixed here)) | PASS |
| 9.11L | row 11: S24 plugged live into J2 (charged adapter, 1 us contact), UV strip on, Q5 on: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.11Lv | row 11, live plug: U9 VS, the highest (the plug-in ring) | 34.64 V |  |  | <= 65 V (DEC 13: /VS/ <= 65 V) | PASS |
| 9.11Lb | row 11, live plug: UV_12V (U9 never on) | 1.069 mV |  |  | <= 100 mV (DEC 11: U9 never turns on (0.1 V, fixed here)) | PASS |
| 9.05c | row 5: S24 in J1, ramping up over 30 ms: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.05d | row 5, slow ramp: VIN_PROT peak (U8 trips on the way up). _run: supplies rise over 1000 us, steps <= 10 us_ | 11.57 V |  |  | <= 16.9 V (DEC 13: must block >= 21.6 V; the rail never above the trip window) | PASS |
| 9.05e | row 5: margin from the protected rail's peak to 21.6 V. _the hand margin is from the trip maximum (16.82 V); the simulation's is from the rail's own peak_ | 10.03 V | 4.779 V (16.09) | information only |  | INFO |
| 9.05f | row 5: S24 in J1, ramping up over 30 ms, the adapter's output capacitor only 10 uF: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.05g | row 5, slow ramp, adapter capacitor 10 uF: VIN_PROT peak. _U8 VS highest 26.4 V (rated 65 V); run: supplies rise over 1000 us, steps <= 10 us_ | 11.86 V |  |  | <= 16.9 V (DEC 13: must block >= 21.6 V; the rail never above the trip window) | PASS |
| 9.05h | row 5: S24 in J1, ramping up over 30 ms, the adapter's output capacitor only 47 uF: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.05i | row 5, slow ramp, adapter capacitor 47 uF: VIN_PROT peak. _U8 VS highest 26.4 V (rated 65 V); run: supplies rise over 1000 us, steps <= 10 us_ | 11.55 V |  |  | <= 16.9 V (DEC 13: must block >= 21.6 V; the rail never above the trip window) | PASS |
| 9.Fsetu | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 9.07a | row 7: S12 in J2 with the UV strip, Q5 fully on: ratings broken. _F2 at 7.708 A, over its 7.5 A hold (it trips: protection acting) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.09a | row 9: S9 in J2 with the UV strip, Q5 fully on: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.09b | row 9: voltage on the UV strip (UV_12V - UV_SW) | 9.403 V | 9.45 V (16.11) | hand is an upper bound: 0.8x to 1.01x of it | <= 9.45 V (DEC 11 row 9: <= 9.45 V) | PASS |
| 9.08a | row 8: S12 reversed in J2: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.08i | row 8: current drawn from the reversed S12 (U9 at its DS I(REV) maximum, plus the OV divider R6 + R7). _U9's VS pin alone: 150 uA. DEC 11 gives no figure for this row: shown, not gated (the bound is the model's own parts)_ | 249.5 uA |  |  | <= 250.5 uA (DS I(REV) 150 uA max + 12.24 V / 123 kohm (R6 + R7) + 1 uA TVS (M.70, ASSUMED)) | INFO |
| 9.08b | row 8: UV_12V (blocked) | 533.9 uV |  |  | <= 100 mV (DEC 11: blocked (0.1 V, fixed here)) | PASS |
| 9.10a | row 10: S9 reversed in J2: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.10i | row 10: current drawn from the reversed S9 (U9 at its DS I(REV) maximum, plus the OV divider R6 + R7). _U9's VS pin alone: 150 uA. DEC 11 gives no figure for this row: shown, not gated (the bound is the model's own parts)_ | 226.9 uA |  |  | <= 227.8 uA (DS I(REV) 150 uA max + 9.45 V / 123 kohm (R6 + R7) + 1 uA TVS (M.70, ASSUMED)) | INFO |
| 9.10b | row 10: UV_12V (blocked) | 533.9 uV |  |  | <= 100 mV (DEC 11: blocked (0.1 V, fixed here)) | PASS |
| 9.12a | row 12: S24 reversed in J2: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.12i | row 12: current drawn from the reversed S24 (U9 at its DS I(REV) maximum, plus the OV divider R6 + R7). _U9's VS pin alone: 150 uA. DEC 11 gives no figure for this row: shown, not gated (the bound is the model's own parts)_ | 364.7 uA |  |  | <= 365.6 uA (DS I(REV) 150 uA max + 26.4 V / 123 kohm (R6 + R7) + 1 uA TVS (M.70, ASSUMED)) | INFO |
| 9.12b | row 12: UV_12V (blocked) | 533.9 uV |  |  | <= 100 mV (DEC 11: blocked (0.1 V, fixed here)) | PASS |
| 9.11a | row 11: S24 in J2 (adapter switched on while plugged in), UV strip on, Q5 on: ratings broken. _no rating reached [run: supplies rise over 20 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.11b | row 11: UV_12V (U9 never on) | 548.6 uV |  |  | <= 100 mV (DEC 11: U9 never turns on (0.1 V, fixed here)) | PASS |
| 9.11c | row 11: S24 in J2, ramping up over 30 ms: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.11d | row 11, slow ramp: UV_12V peak (the 12 V strip never sees 24 V). _run: supplies rise over 1000 us, steps <= 10 us_ | 555.6 uV |  |  | <= 16.9 V (DEC 13: UV_12V <= 16.9 V whenever fed through J2) | PASS |
| 9.11e | row 11: margin from UV_12V's peak to 21.6 V | 21.6 V | 4.779 V (16.12) | information only |  | INFO |
| 9.11f | row 11: S24 in J2, ramping up over 30 ms, the adapters' output capacitors only 10 uF: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.11g | row 11, slow ramp, adapter capacitors 10 uF: UV_12V peak. _U9 VS highest 26.4 V (rated 65 V); run: supplies rise over 1000 us, steps <= 10 us_ | 555.9 uV |  |  | <= 16.9 V (DEC 13: UV_12V <= 16.9 V whenever fed through J2) | PASS |
| 9.11h | row 11: S24 in J2, ramping up over 30 ms, the adapters' output capacitors only 47 uF: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.11i | row 11, slow ramp, adapter capacitors 47 uF: UV_12V peak. _U9 VS highest 26.4 V (rated 65 V); run: supplies rise over 1000 us, steps <= 10 us_ | 555.7 uV |  |  | <= 16.9 V (DEC 13: UV_12V <= 16.9 V whenever fed through J2) | PASS |
| 9.Fuv_r | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 9.13a | row 13: S24 in J3, fridge strip on, Q8 fully on: ratings broken. _S24 at its 1.5 A limit (1.498 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.13b | row 13: FR_24V (the trip and release figures are circuit 3's checks 3.01-3.06) | 25.99 V |  |  |  | INFO |
| 9.15a | row 15: S9 in J3, fridge strip on, Q8 fully on: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.16a | row 16: S12 in J3, fridge strip on, Q8 fully on: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.16b | row 16: F3 current with 12 V on the fridge strip | 1.17 mA |  |  | <= 1.85 A (F3 hold 1.85 A (no trip needed)) | PASS |
| 9.14a | row 14: S24 reversed in J3: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.14i | row 14: current drawn from the reversed S24 (U10 at its DS I(REV) maximum, plus the OV divider R12 + R13). _U10's VS pin alone: 150 uA. DEC 11 gives no figure for this row: shown, not gated (the bound is the model's own parts)_ | 249.6 uA |  |  | <= 250.6 uA (DS I(REV) 150 uA max + 26.4 V / 265 kohm (R12 + R13) + 1 uA TVS (M.70, ASSUMED)) | INFO |
| 9.14b | row 14: FR_24V with S24 reversed (blocked) | 534.2 uV |  |  | <= 100 mV (DEC 11: blocked (0.1 V, fixed here)) | PASS |
| 9.17a | row 17: S9 reversed in J3: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.17i | row 17: current drawn from the reversed S9 (U10 at its DS I(REV) maximum, plus the OV divider R12 + R13). _U10's VS pin alone: 150 uA. DEC 11 gives no figure for this row: shown, not gated (the bound is the model's own parts)_ | 185.7 uA |  |  | <= 186.7 uA (DS I(REV) 150 uA max + 9.45 V / 265 kohm (R12 + R13) + 1 uA TVS (M.70, ASSUMED)) | INFO |
| 9.17b | row 17: FR_24V with S9 reversed (blocked) | 534.2 uV |  |  | <= 100 mV (DEC 11: blocked (0.1 V, fixed here)) | PASS |
| 9.17c | row 17: S12 reversed in J3: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.17j | row 17: current drawn from the reversed S12 (U10 at its DS I(REV) maximum, plus the OV divider R12 + R13). _U10's VS pin alone: 150 uA. DEC 11 gives no figure for this row: shown, not gated (the bound is the model's own parts)_ | 196.2 uA |  |  | <= 197.2 uA (DS I(REV) 150 uA max + 12.24 V / 265 kohm (R12 + R13) + 1 uA TVS (M.70, ASSUMED)) | INFO |
| 9.17d | row 17: FR_24V with S12 reversed (blocked) | 534.2 uV |  |  | <= 100 mV (DEC 11: blocked (0.1 V, fixed here)) | PASS |
| 9.Ffrid | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 9.18a | row 18: S12 in J7 (right way round), J1 empty: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.18c | row 18: S12 in J7: UV_12V (C15-C17 through Q5's body diode) | 11.72 V | 11.54 V (16.16) | within 0 % or 300 mV | <= 35 V (DEC 13: C15-C17 35 V) | PASS |
| 9.18b | row 18: S9 in J7 (right way round), J1 empty: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.18d | row 18: S9 in J7: UV_12V (C15-C17 through Q5's body diode) | 8.926 V | 8.75 V (16.17) | within 0 % or 300 mV | <= 35 V (DEC 13: C15-C17 35 V) | PASS |
| 9.18e | row 18: S12 in J7 with Q5 on (S9 in J1, show running): ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.18f | row 18: S9 in J7, S12 in J2, J1 empty (Q5 off): ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.18g | row 18: S9 reversed in J7 (D4 across it): ratings broken. _S9 at its 3 A limit (3.002 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.18i | row 18: S9 reversed: D4 heat (S9 held at its 3 A limit; its hiccup ASSUMED as a steady limit) | 1.672 W | 1.71 W (16.18) | within 20 % | <= 2 W (DEC 11 row 18: about 2 W, harmless) | PASS |
| 9.18h | row 18: S12 reversed in J7 (D4 across it): ratings broken (DEC 11: not shown harmless (S12 drives up to 13.5 A through D4)). _D4 13.51 A average over its 5 A; S12 at its 13.5 A limit (13.51 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 1 |  |  | <= 0 (a harmless row) | INFO: over its limit (shown as a finding, not gated) |
| 9.18j | row 18: S12 reversed: D4 heat at S12's 13.5 A limit (not shown harmless) | 13.72 W | 13.37 W (16.19) | information only |  | INFO |
| 9.19a | row 19: S24 in J7 (J3 empty), Q5 off: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.19b | row 19: UV_12V (C15-C17) with S24 at 26.4 V | 25.86 V | 25.7 V (16.21) | within 2 % | <= 35 V (DEC 13: C15-C17 35 V) | PASS |
| 9.19c | row 19: R11 power. _the hand takes LED2 at 2 V; the violet LED model drops more, so the hand is an upper bound (first run: a 5 % two-sided band, -7.5 %, FAIL; changed to one-sided)_ | 110.5 mW | 119.5 mW (16.23) | hand is an upper bound: 0.8x to 1.05x of it | <= 250 mW (DEC 11 row 19: R11 0.25 W) | PASS |
| 9.19d | row 19: S24 in J7 with Q5 on (S12 in J1): ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.20a | row 20: S24 reversed in J7, Q5 on, J2 empty: ratings broken. _S24 at its 1.5 A limit (1.5 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.20b | row 20: D4 heat at S24's 1.5 A limit | 719 mW | 750 mW (16.25) | within 30 % |  | PASS |
| 9.20c | row 20: C15-C17 voltage, the lowest (reverse rating not stated) | -479.2 mV |  |  | >= -1 V (ASSUMED -1 V) | INFO |
| 9.20d | row 20: S24 reversed in J7 with S12 in J2 and Q5 on: ratings broken (DEC 11: not shown harmless). _S24 at its 1.5 A limit (1.5 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (a harmless row) | INFO |
| 9.20e | row 20, second case: S12's current (its limit is 13.5 A) | 1.502 A |  |  |  | INFO |
| 9.Fuv_o | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 9.21a | row 21: S24 in J12 (J3 empty), Q8 off: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.21b | row 21: C22's stored energy, 1/2 x C22 x V^2 (C22 from the netlist) | 73.71 mJ | 76.67 mJ (16.26) | within 10 % |  | PASS |
| 9.21c | row 21: FR_IN behind Q7 (blocked back to J3: U10 stays off). _first run's limit was 0.1 V (fixed here, no source); it read 105 mV from Q7's leakage and the limit was moved to 1.0 V citing the 1.24 V typical; now the DS minimum, 1.16 V_ | 105.3 mV |  |  | <= 1.16 V (U10 stays off: EN/UVLO (tied to VS) under its DS rising threshold minimum, 1.16 V) | PASS |
| 9.21e | row 21 with Q7 at its DS IDSS maximum (10 uA, 25 C, 60 V): FR_IN behind Q7. _U10's model loads FR_IN with its EN sink (5 uA, DS max; no minimum stated) and 1 uA on VS; with neither, 10 uA x (R12 + R13) = 2.65 V, at VS POR's lowest rising point (2.2 V falling min + 0.44 V hysteresis min): 'U10 stays off' is not shown by stated limits alone_ | 162.8 mV |  |  | <= 1.16 V (U10's EN/UVLO rising minimum) | INFO |
| 9.21d | row 21: S24 in J12 with Q8 on: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.22a | row 22: S24 reversed in J12: ratings broken. _S24 at its 1.5 A limit (1.501 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.22b | row 22: D8 heat at S24's 1.5 A limit | 719.3 mW | 750 mW (16.27) | within 30 % |  | PASS |
| 9.23a | row 23: S12 in J12 (if its plug were 2.5 mm), J3 empty: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.23b | row 23: C22 charged by S12 through F4 and Q8's body diode | 11.75 V | 11.54 V (16.28) | within 0 % or 300 mV | <= 50 V (C22 50 V) | PASS |
| 9.23c | row 23: S12 in J12 while the fridge runs (S24 in J3, Q8 on): ratings broken (DEC 11: not shown harmless). _S24 at its 1.5 A limit (1.5 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (a harmless row) | INFO |
| 9.23d | row 23, second case: current pushed INTO S12's output (the model lets S12 sink; a real one may not). _first run read max(-i), S12's output current, not the current into it_ | 13.5 A |  |  |  | INFO |
| 9.23e | row 23: S12 in J12 while the fridge runs, the adapters' output capacitors only 10 uF: ratings broken (DEC 11: not shown harmless). _S24 at its 1.5 A limit (1.502 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (a harmless row) | INFO |
| 9.23f | row 23: S12 in J12 while the fridge runs, the adapters' output capacitors only 47 uF: ratings broken (DEC 11: not shown harmless). _S24 at its 1.5 A limit (1.501 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (a harmless row) | INFO |
| 9.24a | row 24: S12 reversed on J12 (impossible plug; bare wires): ratings broken (impossible in both designs). _D8 13.51 A average over its 5 A; F4 at 13.51 A, over its 1.85 A hold (it trips: protection acting); S12 at its 13.5 A limit (13.51 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 1 |  |  | <= 0 (a harmless row) | INFO: over its limit (shown as a finding, not gated) |
| 9.24b | row 24: D8 heat at S12's limit until F4 trips. _F4 carries it: F4's trip time (16.29) is its own curve, not simulated_ | 13.72 W | 13.5 W (16.30) | information only |  | INFO |
| 9.25a | row 25: S9 reversed on J12 (impossible plug; bare wires): ratings broken (impossible in both designs). _F4 at 3.002 A, over its 1.85 A hold (it trips: protection acting); S9 at its 3 A limit (3.002 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (a harmless row) | INFO |
| 9.25b | row 25: D8 heat with S9 reversed | 1.672 W | 1.71 W (16.31) | information only | <= 2 W (DEC 11 row 25: <= 2 W) | PASS |
| 9.25c | row 25: S9 on J12 while the fridge runs (bare wires): ratings broken (impossible plug; as row 23). _S24 at its 1.5 A limit (1.501 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (a harmless row) | INFO |
| 9.Ffr_o | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 9.26a | row 26: S9 in the Mega's own jack, SETUP off: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.26b | row 26: V8_REG at 60 C with D7's 2.9 mA leakage (into R42 and U7 in UVLO). _first run: 1.98 V, with U7 modelled drawing its full 0.7 mA in UVLO and C34 still charging at 40 ms; the model was corrected to the DS start-up current, the run lengthened to 150 ms, and the band made one-sided (the hand puts all the leakage into R42)_ | 2.844 V | 2.929 V (16.32) | hand is an upper bound: 0.8x to 1.05x of it | <= 3.7 V (DEC 13: <= 3.7 V (U7's lowest start)) | PASS |
| 9.27a | row 27: S12 in the Mega's own jack, SETUP off: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.27b | row 27: the Mega's regulator rise, (VIN_MEGA - 5) x 0.1 A x 110 C/W | 70.8 C | 69.3 C (16.33) | within 5 % |  | PASS |
| 9.27c | row 27: D7 reverse voltage | 11.4 V |  |  | <= 40 V (1N5819 40 V) | PASS |
| 9.28a | row 28: S24 in the Mega's own jack, SETUP off: ratings broken. _the Mega's VIN 25.6 V over its 15 V (the Mega, not our board) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.28b | row 28: the Mega's VIN (its regulator is rated 15 V: destroyed; owner accepts 'covered by the case') | 25.6 V |  |  | <= 15 V (the Mega's 15 V) | INFO: over its limit (shown as a finding, not gated) |
| 9.28c | row 28: D7 reverse, SETUP off | 25.56 V |  |  | <= 40 V (1N5819 40 V) | PASS |
| 9.29a | row 29: S24 reversed in the Mega's own jack, SETUP off: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.28d | row 28: S24 in the Mega's jack with SETUP on: ratings broken. _the Mega's VIN 25.6 V over its 15 V (the Mega, not our board) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.28e | row 28: D7 reverse, SETUP on. _the hand takes 24 V - 0.7 V; the simulation S24's 26.4 V_ | 17.58 V | 15.7 V (16.34) | information only | <= 40 V (1N5819 40 V) | PASS |
| 9.Fmega | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 9.31a | row 31: UV lead J7 -> J1 with S12 in J2, Q5 off: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.31c | row 31: NT1 current, Q5 off (the board's return from 12 V) | 1.298 A | 1.302 A (16.35) | within 20 % | <= 2 A (DEC 11 row 31: NT1 sized for 2 A) | PASS |
| 9.31e | row 31: VIN_PROT (the board runs from 12 V, as row 3) | 12.02 V |  |  | >= 7 V (DEC 13: >= 7.0 V) | PASS |
| 9.31b | row 31: UV lead J7 -> J1 with S12 in J2, Q5 on: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.31d | row 31: NT1 current, Q5 on (the board's return from 12 V) | 1.27 A |  |  | <= 2 A (DEC 11 row 31: NT1 sized for 2 A) | PASS |
| 9.31f | row 31: VIN_PROT (the board runs from 12 V, as row 3) | 12.02 V |  |  | >= 7 V (DEC 13: >= 7.0 V) | PASS |
| 9.33a | row 33: the fridge strip on UV OUT at 12 V (also row 35's circuit): ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.33b | row 33: the fridge strip's current at 12 V (read as S12's current; the strip is J2's only load) | 2.297 mA |  |  | <= 1 A (DEC 11 row 33: under 1 A) | PASS |
| 9.34a | row 34: the UV strip on FRIDGE OUT, Q8 on (the strip drawing 8 A at 11.7 V): ratings broken (DEC 11: not shown harmless (S24 at its limit)). _S24 at its 1.5 A limit (1.5 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (a harmless row) | INFO |
| 9.34b | row 34: current through F4 (S24's limit 1.5 A ASSUMED; F4 trips at 3.7 A; strip rating 6.0 A) | 1.499 A |  |  | <= 6 A (DEC 11 row 34: under the strip's 6.0 A) | INFO |
| 9.38a | row 38: UV lead J7 -> J3 with S12 in J2, fridge on, Q5 off: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.38c | row 38: NT1 / NT2 current, the higher (Q5 off) | 1.919 mA |  |  | <= 2 A (NT1, NT2 sized for 2 A) | PASS |
| 9.38b | row 38: UV lead J7 -> J3 with S12 in J2, fridge on, Q5 on: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.38d | row 38: NT1 / NT2 current, the higher (Q5 on) | 1.869 mA |  |  | <= 2 A (NT1, NT2 sized for 2 A) | PASS |
| 9.39a | row 39: S12 in J3 with S24 in J12 (impossible in every case), Q8 on: ratings broken (impossible: plug sizes). _S24 at its 1.5 A limit (1.501 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (a harmless row) | INFO |
| 9.Flead | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 9.41a | row 41: kit lead looped J12 -> J7 with S24 in J3: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.41d | row 41: C15-C17, the highest | 26.4 V |  |  | <= 35 V (DEC 13: 35 V (DEC 11 row 41: <= 26.4 V)) | PASS |
| 9.41e | row 41: energy lost as C22 shares its charge with C15-C18 (stored before + S24's input - stored after, over the 0.5 ms after the plug-in). _S24 put in 7.91 mJ over the window. First run: only the lead and the capacitors' ESR were summed (F4's 0.11 ohm, the largest resistance in the loop, was left out); now an energy balance_ | 43.64 mJ | 71.74 mJ (16.38) | hand is an upper bound: 0.5x to 1.05x of it |  | PASS |
| 9.41f | row 41: time for S24 to charge both to within 1 % of their final voltage | 52.55 ms | 52.88 ms (16.39) | within 30 % |  | PASS |
| 9.41g | row 41: C15-C18 + C22 + C23 (from the netlist) | 3.226 mF | 3.226 mF (16.41) | within 1 % |  | PASS |
| 9.41h | row 41: stored at the end, 1/2 x C x V^2 (V from this simulation) | 1.124 J | 1.122 J (16.40) | within 5 % |  | PASS |
| 9.41b | row 41: kit lead looped J12 -> J2 with S24 in J3: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.41c | row 41: kit lead looped J12 -> J1 with S24 in J3: ratings broken. _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (DEC 11: harmless) | PASS |
| 9.Floop | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 9.T1 | row 2S: S24 in J7 with S12 in J2 (reported, not required): ratings broken (DEC 11: reported, not required). _S24 at its 1.5 A limit (1.5 A; its behaviour there is not stated) [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (a harmless row) | INFO |
| 9.T2 | two supplies: the highest voltage on S12's output (J2) | 13.46 V | 16.82 V (16.43) | information only |  | INFO |
| 9.T3 | two supplies: the lowest voltage on S12's output once up | 12.24 V | 13.98 V (16.42) | information only |  | INFO |
| 9.T4 | two supplies: current pushed INTO S12's output, the highest (the model lets it sink). _first run read max(-i) after 30 ms, S12's own output current (209 uA), not the current into it_ | 12.79 A |  |  |  | INFO |
| 9.T4b | two supplies: current into S12's output at the end (S24's whole current, through Q4, Q3 and F2) | 1.498 A |  |  |  | INFO |
| 9.T9 | two supplies: U9's over-voltage trips (UV_IN stays under the trip: S12 takes the current). _UV_IN_F highest 13.6 V against the 13.98 V trip minimum_ | 0 |  |  |  | INFO |
| 9.T5 | two supplies, S12 sinking: Q4's worst pulse, average power over it, against Fig. 11's line for its length. _1 pulse(s); this one 384.7 mJ over 6.62 ms from 61.24 ms, peak 89.29 W_ | 58.1 W |  |  | <= 153.9 W (DS Fig. 11 (hand 4.25 / 4.35 readings) at 6.62 ms) | PASS |
| 9.T6 | two supplies, S12 sinking: Q3's worst pulse, average power over it, against Fig. 11's line for its length. _1 pulse(s); this one 6.122 mJ over 6.13 ms from 62.38 ms, peak 1.709 W_ | 998.8 mW |  |  | <= 162 W (DS Fig. 11 (hand 4.25 / 4.35 readings) at 6.13 ms) | PASS |
| 9.T7 | two supplies, S12 sinking: F2 I2t over the worst pulse | 491.8 mA2s |  |  | <= 60 A2s (DS ATOF 7.5 A melting I2t 60 A2s (DEC 4.3)) | PASS |
| 9.T8 | two supplies, S12 sinking: C15-C17, the highest | 26.33 V |  |  | <= 35 V (DEC 13: C15-C17 35 V) | PASS |
| 9.TN1 | row 2S: S24 in J7 with S12 that cannot sink in J2 (reported, not required): ratings broken (DEC 11: reported, not required). _no rating reached [run: supplies rise over 1000 us, steps <= 10 us]_ | 0 |  |  | <= 0 (a harmless row) | INFO |
| 9.TN2 | two supplies, S12 cannot sink: the highest voltage on S12's output (J2) | 15.46 V | 16.82 V (16.43) | information only | <= 16.82 V (DEC 11: S12 sees at most the UV trip window, 16.82 V) | PASS |
| 9.TN3 | two supplies, S12 cannot sink: U9's over-voltage trips in 300 ms. _first trip 72.41 ms; U9 back on every 41.21 ms (set by S12's own load and output capacitor, both ASSUMED), not 5-10 us_ | 6 |  |  |  | INFO |
| 9.TN4 | two supplies, S12 cannot sink: Q4's average power over the re-close cycles | 170 mW |  |  |  | INFO |
| 9.TN5 | two supplies, S12 cannot sink: Q4's worst pulse, average power over it, against Fig. 11's line for its length. _6 pulse(s); this one 4.879 mJ over 169.4 us from 194.9 ms, peak 59.86 W_ | 28.8 W |  |  | <= 858 W (DS Fig. 11 (hand 4.25 / 4.35 readings) at 169.4 us) | PASS |
| 9.TN6 | two supplies, S12 cannot sink: Q3's worst pulse, average power over it, against Fig. 11's line for its length. _6 pulse(s); this one 25.15 uJ over 109.4 us from 194.9 ms, peak 414.1 mW_ | 229.9 mW |  |  | <= 858 W (DS Fig. 11 (hand 4.25 / 4.35 readings) at 109.4 us) | PASS |
| 9.TN7 | two supplies, S12 cannot sink: F2 I2t over the worst pulse | 1.434 mA2s |  |  | <= 60 A2s (DS ATOF 7.5 A melting I2t 60 A2s (DEC 4.3)) | PASS |
| 9.TN8 | two supplies, S12 cannot sink: C15-C17, the highest | 26.4 V |  |  | <= 35 V (DEC 13: C15-C17 35 V) | PASS |
| 9.Ftwo_ | nodes with no DC path to ground (a floating gate or input), all runs of this circuit. _every node of every run has a DC path to ground_ | 0 |  |  | <= 0 (a node with no DC path is undefined in a real board) | PASS |
| 9.N24 | row 24: impossible in both designs (run on bare wires above) | - |  |  |  | INFO |
| 9.N25 | row 25: impossible (run on bare wires above) | - |  |  |  | INFO |
| 9.N29 | row 29: covered by the case; run above | - |  |  |  | INFO |
| 9.N30 | row 30: no source on the lead: nothing to simulate (its other end: rows 31, 38) | - |  |  |  | INFO |
| 9.N32 | row 32: impossible; electrically row 41's J7 case or row 34 | - |  |  |  | INFO |
| 9.N35 | row 35: the same circuit as row 33's J7 case | - |  |  |  | INFO |
| 9.N36 | row 36: correct use: row 13 | - |  |  |  | INFO |
| 9.N37 | row 37: off the board: S24 into the UV strip; no board part in the circuit | - |  |  |  | INFO |
| 9.N39 | row 39: impossible: run above | - |  |  |  | INFO |
| 9.N40 | row 40: impossible, and no source | - |  |  |  | INFO |

<!-- mutants:begin -->
## Fault injection (mutants.py)

Run by `python3 -I b6/tests/sim/mutants.py --write-results` on 2026-12-18 02:34 (158 s). Each fault is made in an in-memory copy of `design/netlist.json`; the file is never written, and its text is compared before and after the run. A fault is CAUGHT when a check that passes on the real netlist turns FAIL. Each fault is run on the circuits that contain the part it changes (column 'circuits run'); the baseline is those circuits on the real netlist.

**18 of 18 faults caught.**

| fault | circuits run | caught | checks that turn FAIL (first five) |
|---|---|---|---|
| D8 removed (the fridge freewheel diode) | 5,9 | yes | 5.09 (60.31 V: breaks its limit); 5.10 (60.46 V: breaks its limit); 9.22b (0 W: disagrees with the hand calculation) |
| Q5 gate and drain swapped | 4,7 | yes | 4.02 (60 C: disagrees with the hand calculation); 4.03 (50 C: disagrees with the hand calculation); 4.05 (60 C: disagrees with the hand calculation); 4.06 (50 C: disagrees with the hand calculation); 4.08 (60 C: disagrees with the hand calculation) and 25 more |
| R10 removed (Q5's gate pull-down) | 4,7 | yes | 7.01 (581.5 mV: disagrees with the hand calculation); 7.02 (578.3 mV: disagrees with the hand calculation); 7.03 (578.3 mV: disagrees with the hand calculation) |
| C32 fitted as 100 nF instead of 22 nF (SETUP dv/dt) | 1 | yes | 1.10 (151.8 mA: disagrees with the hand calculation); 1.11 (7.441 ms: disagrees with the hand calculation); 1.12 (190.2 mA: disagrees with the hand calculation) |
| R6 fitted as 100k instead of 113k (UV over-voltage divider) | 2 | yes | 2.01 (12.48 V: breaks its limit and disagrees with the hand calculation); 2.04 (-: no value (an edge or crossing never happened)); 2.02 (13.73 V: disagrees with the hand calculation); 2.05 (12.6 V: breaks its limit and disagrees with the hand calculation); 2.03 (15.01 V: disagrees with the hand calculation) and 1 more |
| NT1 shorted: PGND_UV joined to GND elsewhere | 7,9 | yes | 9.27a (7: breaks its limit); 9.28a (7: breaks its limit); 9.31c (0 A: disagrees with the hand calculation); 9.41b (3: breaks its limit) (2 ERROR rows as well) |
| D7 fitted backwards | 8 | yes | 8.20 (101.9 uV: breaks its limit and disagrees with the hand calculation); 8.23 (203.8 uV: disagrees with the hand calculation); 8.24 (283.4 mW: disagrees with the hand calculation); 8.25 (74.17 C: disagrees with the hand calculation); 8.27 (64.17 C: disagrees with the hand calculation) and 2 more |
| R42 missing (V8_REG bleed) | 9 | yes | 9.26b (8.45 V: breaks its limit and disagrees with the hand calculation) |
| code: DUTY_MIN set to 1 | 6 | yes | 6.47 (2.048 x: breaks its limit) |
| R15 removed (Q8's gate pull-down) | 5,7 | yes | 7.06 (780 mV: disagrees with the hand calculation); 7.07 (778.6 mV: disagrees with the hand calculation) |
| D4 fitted backwards | 4 | yes | 4.02 (inf: breaks its limit and disagrees with the hand calculation); 4.03 (inf: breaks its limit and disagrees with the hand calculation); 4.05 (inf: breaks its limit and disagrees with the hand calculation); 4.06 (inf: breaks its limit and disagrees with the hand calculation); 4.08 (inf: breaks its limit and disagrees with the hand calculation) and 8 more (2 ERROR rows as well) |
| C33 fitted as 10 nF instead of 33 nF (FRIDGE dv/dt) | 3 | yes | 3.10 (1.312 A: breaks its limit and disagrees with the hand calculation); 3.11 (4.572 ms: disagrees with the hand calculation); 3.12 (1.685 A: breaks its limit and disagrees with the hand calculation) |
| R11 fitted as 470 ohm instead of 4.7k (LED2) | 9 | yes | 9.19c (1.048 W: breaks its limit and disagrees with the hand calculation) |
| Q2 drain and source swapped | 1 | yes | 1.10 (691.3 nA: disagrees with the hand calculation); 1.12 (691.3 nA: disagrees with the hand calculation) |
| D7 bypassed (V8_REG bridged to VIN_MEGA) | 8,9 | yes | 8.20 (7.599 V: disagrees with the hand calculation); 8.23 (8.403 V: breaks its limit); 9.01c (7.599 V: disagrees with the hand calculation); 9.03g (8.403 V: breaks its limit); 9.18a (9: breaks its limit) and 6 more (4 ERROR rows as well) |
| D16 removed (SETUP dv/dt diode) | 1 | yes | 1.10 (17.02 A: breaks its limit and disagrees with the hand calculation); 1.11 (179.3 us: disagrees with the hand calculation); 1.12 (19.29 A: breaks its limit and disagrees with the hand calculation) |
| Q8 gate and drain swapped | 5 | yes | 5.02 (60 C: disagrees with the hand calculation); 5.03 (1652 C: breaks its limit and disagrees with the hand calculation); 5.07 (879.8 C: breaks its limit and disagrees with the hand calculation) |
| R42 fitted as 10k instead of 1k | 9 | yes | 9.10a (3: breaks its limit); 9.12a (3: breaks its limit); 9.26b (8.386 V: breaks its limit and disagrees with the hand calculation) |
<!-- mutants:end -->
