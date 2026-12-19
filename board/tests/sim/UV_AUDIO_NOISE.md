# Will the UV dimming be heard in the speaker? (rev B.5)

> **Applied 2026-12-17: fix (a), the UV PWM at 25 kHz.** `firmware_button/MagicMillipod/UVLightController.hpp` now
> sets `analogWriteFreq(25000)` (range 255 and brightness maths unchanged). Checked in the firmware host tests (test 04
> and new test 23, mutant x), in the hand calculations (`tests/numbers` section 19) and in the circuit simulation
> (`tests/sim` 2.05, 2.07 and new 2.26 to 2.36, faults "25 kHz: R13 ..."). Results there: Q2 about 100 C at 3.85 A,
> 50 C air, no heatsink (model; the hand bound cannot show it), C1 about 1 A rms of ripple (1.5 A at the hand's worst
> case, 1.79 A listing for the Panasonic FR; the Nichicon UVR is listed at 650 mA, too little), duty 1 dark and a few non-linear steps at each end of the fade. The text below is the
> analysis as written before the change, at 1 kHz; it was not re-run. NOT CONFIRMED on hardware: listen, and measure
> Q2, on the first unit.

Written 2026-12-17. Question: the UV light is dimmed by Q2 switching its minus side at 1 kHz (GP17, 8-bit PWM,
`firmware_button/MagicMillipod/UVLightController.hpp`). Since B.5 the light runs from the same 12 V adapter as the board
and the amplifier. Is the 1 kHz switching heard as a buzz or whine? Worked out for the largest UV light the board allows,
3.85 A (tests/numbers/RESULTS.md section 18), at 50 % duty (the worst ripple) and at 10 % and 90 %.

Nothing in the board, netlist, code or tests was changed. Everything below was computed with the project's own solvers
(route_power.py's ground-grid solve and run_sim.py's ngspice set-up), called from scripts outside the project.

## Answer

| | At 3.85 A, 50 % duty |
|---|---|
| 1. Ground shift in the board copper between the sound board's ground and the amplifier's ground, from the UV return current | **155 to 182 µV peak to peak** (0.040 to 0.047 mV per amp of UV current); 271 µV pp worst single pin |
| 2. Ripple on +12V at J2 (AMP PWR) | **198 mV peak to peak** (193 mV pp at the amplifier's own capacitor); 1 kHz part 94 mV peak |
| 3. That ripple drives 0.49 A rms (audio band) through the amplifier's own supply capacitor, and the current returns through the PWR- jumper, the amplifier cable's G wire and 0.17 mΩ of board copper | **1.6 to 4.5 mV rms** at the amplifier input (3 to 9 mΩ of jumper, ASSUMED): **about 22 to 31 dB below average speech** |
| Path 1 alone (+ magnetic pickup, estimated) | 91 µV rms, 56 dB below speech: inaudible next to path 3 |
| Path 2 through the amplifier's -70 dB supply rejection | 21 µV rms at the speaker, 92 dB below speech: inaudible |
| Loudness of the buzz at 1 m, volume at the loudest clean setting (speech then about 77 dB SPL) | **46 to 56 dB SPL** (43 to 52 at 10 % or 90 % duty; 43 to 58 over all the amplifier-capacitor cases) |

**Verdict: clearly audible**, as a 1 kHz whine or buzz during the two 10 s UV fades of every show:
- It is 20 to 34 dB below the speech. Since it rides on the signal ahead of the volume knob, that ratio does not change
  with volume.
- At 43 to 58 dB SPL it is above a 35 to 45 dBA exhibit room. It is a pure tone, so it stands out in every pause.
- At 0 % and 100 % brightness the pin is held steady and there is no PWM, so there is no buzz.

**What causes it.** Not the board copper (path 1) and not the amplifier's supply rejection (path 2). The cause is that
the amplifier shares the UV light's 12 V supply:
- Through the adapter's 60 mΩ lead, the UV current puts a 1 kHz square ripple on +12V.
- The amplifier's own input capacitor (about 1000 µF, ASSUMED) charges and discharges with that ripple, at about half an
  amp rms.
- That current returns to the board through the amplifier's PWR- jumper. The few mΩ of that jumper lift the amplifier's
  ground against the sound board's ground, by millivolts, and the amplifier amplifies that difference along with the
  sound. This is the classic common-impedance ground loop: the cable's G wire and the PWR- jumper are two returns in
  parallel.

**Fix (details in section 6): move the UV PWM to 25 kHz.**
- One line of firmware, `analogWriteFreq(25000)`, no board change.
- It puts the whole effect, all three paths, at 25 kHz and above, where nobody hears it.
- By the model Q2 rises from 84 C to 99 C (25 kHz, 3.85 A, 50 C air, no heatsink), under the 125 C target. C1's
  ripple current rises to 0.99 A rms, against about 1.8 A for the Panasonic FR part.
- Check Q2's temperature and listen on the first unit.

The two other fixes asked about do not work on this path:
- A separate UV return track (fix b) only removes path 1, which is 30 dB smaller.
- More bulk capacitance (fix c, C1 x10) only lowers the buzz by about 4 dB.

## 1. The audio path and its ground points

The audio path is: U2 (Audio FX Mini) L/R → R5/R6 → mix → J3 pins 1/3 → the amplifier's 30 cm 3-pin cable (L+, G, R+) →
the amplifier's input. The amplifier is powered from +12V through J2 (pin 2 = GND) and drives the speaker through
J10/J11. J10 is the bridged speaker pair, **not** ground, and its mounting holes H5 to H8 are unplated (no net), so the
amplifier touches the board's ground only through:
- J3.2, by the cable's G wire;
- J2.2, by the PWR- wire.

Its input ground and power ground are taken as joined inside it (usual on TPA3116D2 boards; not checked on the 320-699).

The amplifier amplifies L+ minus its own input ground. L+ is referenced to U2's ground. So the noise at its input is
V(U2 ground) - V(amplifier ground), made of two parts:
- **On the board** (sections 2 and 2b): the potential of J2.2 and J3.2 against U2's GND pins.
- **Off the board** (section 2b): any current returning from the amplifier lifts its ground above J2.2 by that current
  times the PWR- jumper in parallel with the cable's G wire. That jumper is 10 cm of 18 to 20 AWG with a screw
  terminal at each end (order/parts_to_buy.csv line 54). The G wire is the amplifier's own 30 cm 3-pin cable, with
  JST-XH contacts.

| Point | Pad | Position (mm) |
|---|---|---|
| Sound board ground | U2.2, U2.8, U2.11, U2.22 (its four GND pins; U2's own ground plane joins them, so their mean is the reference) | (10.79, 10.16), (26.04, 10.16), (33.66, 10.16), (33.66, 30.48) |
| Amplifier input ground | J3.2 | (48.26, 19.68) |
| Amplifier power ground | J2.2 | (46.35, 26.67) |
| UV current enters GND | Q2.3 (Q2's source) | (90.81, 79.38) |
| UV current leaves | J1.2 (DC jack) or J1B.2 (screw terminal) | (7.70, 74.93) / (16.51, 94.61) |

All the audio points are in the north part of the board. The UV current flows along the south. So the ground shift
between the audio points comes only from the fringe of the UV return current spreading through the two GND pours.

## 2. Ground path: grid solve of both GND pours

**Method.**
- I used `gnd_return_gate()` from kicad/route/route_power.py, imported (not copied), on a copy of
  kicad/magicmillipod.kicad_pcb with its zones refilled in memory.
- The gate reports only the potential at Q2.3. The potential at an audio pad X comes from reciprocity, which is exact
  in a resistor network. Scenario `(sink, 1 A, {Q2.3: 0, X: 1})` returns V(Q2.3) for 1 A injected at X, and this equals
  V(X) for 1 A injected at Q2.3.
- Two checks:
  - With `{Q2.3: 1 A}` alone the script reproduces the unmodified gate on the same board: 2.72 mΩ to J1.2 and 2.07 mΩ to
    J1B.2.
  - A second form, `{Q2.3: 1, J3.2: 1}` minus `{Q2.3: 1}`, agrees to 5 digits.

**The gate's copper shrink had to be turned off for this question.**
- The gate shrinks the copper by half a grid pitch before sampling. That is right for its job, because it can only
  understate copper.
- At 0.5 mm the shrink cuts the 0.5 mm thermal spokes of J3.2 and U2's GND pads (the solver then reports J3.2 as "not
  joined"). It also cuts the narrow pour necks around the north pocket, which isolates that pocket. The audio points then
  come out nearly equal: 1.5 µV/A, about 25 times too low.
- So I wrapped `gnd_copper()` (a monkey-patch in the calling script; route_power.py is unchanged) so that it samples the
  fill exactly as KiCad stores it (shrink 0). KiCad's fill already drops necks under its 0.25 mm minimum width.
- Optionally, the wrapper also fills the thermal gap of the five audio pads. That makes no difference without the shrink:
  40.3 µV/A both ways at 0.2 mm.
- Without the shrink the result settles with grid pitch: U2 - J2.2 lies within about ±6 % of 38 µV/A from 0.5 mm to
  0.2 mm. The finest grid, 0.2 mm, is used.

| Grid | Copper | R(Q2.3 → J1.2) | U2 mean - J2.2 | U2 mean - J3.2 | J3.2 - J2.2 | worst single U2 pin vs J2.2 / J3.2 |
|---|---|---|---|---|---|---|
| 0.50 mm | gate's shrink (for reference) | 2.72 mΩ | -1.5 µV/A | -0.01 µV/A | 1.5 µV/A | 2.0 µV/A / (not kept) (pocket cut off: wrong) |
| 0.30 mm | gate's shrink | 1.96 mΩ | -27.1 | -31.4 | 4.2 | 42.5 / 46.7 |
| 0.25 mm | gate's shrink | 1.77 mΩ | -31.6 | -37.5 | 5.9 | 60.2 / 66.1 |
| 0.50 mm | no shrink | 1.56 mΩ | -36.8 | -43.3 | 6.5 | 68.5 / 75.0 |
| 0.35 mm | no shrink | 1.48 mΩ | -38.7 | -45.6 | 6.9 | 65.9 / 72.8 |
| 0.25 mm | no shrink | 1.45 mΩ | -36.2 | -43.3 | 7.0 | 69.3 / 76.4 |
| **0.20 mm** | **no shrink** | **1.43 mΩ** | **-40.3** | **-47.3** | **7.0** | **63.4 / 70.4** |

With the supply on J1B (screw terminal) instead, 0.20 mm and no shrink give: U2 - J2.2 = -29.4 µV/A,
U2 - J3.2 = -35.0 µV/A, worst pin 54.2 µV/A. The J1 jack is the worse case and is used below.

**Result, at 3.85 A.** The UV current is a 0 / 3.85 A square wave, so the ground shift is a square wave of the same
shape:

| | Per amp | At 3.85 A, peak to peak |
|---|---|---|
| U2 ground - amplifier ground (between the J2.2 and J3.2 figures) | 40 to 47 µV/A (0.040 to 0.047 mV/A) | **155 to 182 µV pp** |
| Worst single U2 pin | 70 µV/A | 271 µV pp |

The whole north ground also rises about 0.9 mV/A against J1.2 (3.4 mV pp), but it rises together and that common part
is not heard.

The peak to peak is the same at every duty; the duty only changes the spectrum. Harmonic n has amplitude
(2/nπ)·Vpp·|sin(nπD)|. In the audio band (harmonics 1 to 19) that gives 90 µV rms at 50 % (82 µV of it at 1 kHz) and
53 µV rms at 10 % or 90 % (25 µV at 1 kHz).

Not modelled:
- The Pico's and U2's own ground planes as extra parallel paths between their pins. U2's plane is why its pin mean is
  used.
- Inductance of the copper. At up to 20 kHz the pours carry the current resistively.

## 2b. The amplifier capacitor's current through its own ground return (the main path)

The amplifier board has its own bulk capacitor across PWR+ and PWR-. run_sim models it, as in the inrush check, as
1.2 mF (1000 µF +20 %) with 0.07 Ω, behind 0.02 Ω of + jumper, all ASSUMED. The +12V ripple of section 4 drives
current in and out of that capacitor. Its return path is amplifier ground → PWR- jumper → J2.2, with the cable's G wire
→ J3.2 in parallel.

**The current** is the current into the amplifier's + jumper, (V(J2.1) - V(amp node)) / 0.02 Ω, minus its 0.24 A mean.
It comes from the same simulation as section 4, at 3.85 A:

| Case | Capacitor current, audio band (1 to 19 kHz) rms | 1 kHz part (peak) |
|---|---|---|
| 50 %, 1.2 mF, ESR 0.07 Ω (base) | **491 mA** | 586 mA |
| 10 % or 90 % | 342 mA | 182 mA (3 kHz 201, 2 kHz 203) |
| 50 %, 470 µF | 346 mA | 355 mA |
| 50 %, 2.2 mF, ESR 0.04 Ω | 632 mA | 767 mA |
| 50 %, ESR 0.03 / 0.15 Ω | 581 / 373 mA | 668 / 460 mA |
| 50 %, C1 x10 (fix c) | 316 mA | 330 mA |

Check: at 1 kHz the capacitor node carries 87.8 mV peak, and |0.07 - j0.133| Ω = 0.150 Ω, which gives 0.585 A.

**The voltage it makes at the amplifier input** is I x (R_PWR- ∥ R_G + R_board):
- R_PWR- is the 10 cm 18 to 20 AWG jumper (2.1 to 3.3 mΩ) plus two screw-terminal contacts. ASSUMED 3 to 9 mΩ in total.
- R_G is 30 cm of thin cable wire plus two JST-XH contacts, roughly 50 to 90 mΩ. It hardly changes the parallel value.
- R_board is J2.2 to U2's GND pins in the board copper, per amp entering at J2.2, from the same gate solve. I pointed
  the gate's reported pad at J2.2 and used reciprocity, with shrink 0:

| Grid | Sink | R(J2.2 → sink) | U2 mean - J2.2 | J3.2 - J2.2 |
|---|---|---|---|---|
| 0.35 mm | J1.2 | 1.31 mΩ | -181 µV/A | -98 µV/A |
| 0.25 mm | J1.2 | 1.28 mΩ | **-175 µV/A** | -95 µV/A |
| 0.25 mm | J1B.2 | 1.42 mΩ | -165 µV/A | -96 µV/A |

So R_board ≈ 0.17 mΩ. That is small next to the jumper, but already about as large as the whole of path 1.

| Case | Jumper 3 mΩ | 5 mΩ | 9 mΩ |
|---|---|---|---|
| 50 %, base | 1.56 mV rms (-31 dB vs speech) | **2.54 mV rms (-27 dB)** | 4.50 mV rms (-22 dB) |
| 10 % / 90 % | 1.09 mV (-34 dB) | 1.77 mV (-30 dB) | 3.14 mV (-25 dB) |
| 50 %, smallest capacitor current (470 µF) | 1.10 mV (-34 dB) | 1.79 mV (-30 dB) | 3.18 mV (-25 dB) |
| 50 %, largest (2.2 mF, 0.04 Ω) | 2.01 mV (-29 dB) | 3.27 mV (-25 dB) | 5.80 mV (-20 dB) |

These are 15 to 60 times the board-copper term of section 2 (91 µV rms).

The amplifier draws its own audio-following current through the same jumper. That is normal for any amplifier wired
this way and is not a buzz. What is new in B.5 is the 1 kHz square ripple that the UV light puts on the shared +12V.

Not modelled: the amplifier's own copper between its PWR- screw and its line-in G pin, which adds to or subtracts from
the jumper figure.

## 3. Magnetic pickup (estimated, not simulated)

The ground loop is J3.2 → cable G wire → amplifier ground plane → PWR- wire → J2.2 → board. It also picks up the UV
loop's changing field. I estimated the mutual inductance with the Neumann integral between two sketched loops:
- The UV loop: J1 → south VIN_RAW strip → F2 → Q3 → J7 → UV_LIGHT_N track → Q2, then back to J1 along the pours, which
  is a straight or bowed centre line. That is 12 to 16 cm².
- The audio loop: J3 → cable over the amplifier at 20 mm height → line-in at the amplifier's east edge → amplifier
  ground → PWR- → J2. That is 13 cm². The 30 cm cable is given two routings: held over the amplifier, or with its slack
  dropped to y = 65 mm.

The geometry is a sketch: treat the figures as order of magnitude.

| Cable | M | EMF per odd harmonic (flat up to 19 kHz) | Total, 1 to 19 kHz |
|---|---|---|---|
| tidy, over the amplifier | 0.42 to 0.70 nH | 6.5 to 10.7 µV peak | 14 to 24 µV rms |
| slack dropped toward the UV wiring (y 65) | 2.1 to 3.9 nH | 32 to 60 µV peak | 72 to 135 µV rms |

These add in quadrature with the ground term (90° apart). With the cable tidy they add almost nothing (91 µV rms in
total at 50 %). With the cable dropped they add up to about 190 µV rms with the worst pin. Capacitive coupling from Q2's
12 V drain swing to the audio tracks is under 1 µV: those tracks are over 50 mm away.

## 4. Supply path: ripple on +12V (ngspice)

**Set-up.** I used tests/sim/run_sim.py's own pieces (`World`, `main_supply`, `regulator`, `u4_uv_channel`,
`simulate`), imported, on a circuit generated from design/netlist.json:
- The adapter on J1: 12 V, 0.06 Ω, 3 µH (as circuits 1 and 2).
- U3, U4 channel 4, and GP17 driven by a 1 kHz 3.3 V pulse through the Pico's 170 Ω.
- F1, Q1, C1, C5, C2, F2, Q3, Q2, D4 from the netlist.
- The light on J7:
  - a constant 3.85 A (the worst case for ripple; Q2 measured 3.865 A), or
  - a 3.01 Ω resistance with 5 µH of wiring.
- The amplifier on J2 as in the inrush check: 0.02 Ω, 1.2 mF, 0.07 Ω. It draws 0.24 A (RESULTS 9.11, normal volume, 4 ohm: the larger draw) or
  35 mA idle.
- A 12 ms transient, measured over PWM periods 8 to 11. The last two periods agree with the two before them within
  0.1 mV (0.5 mV for the C1 x47 case).
- The board's input copper (1 to 3 mΩ) is left out against the 60 mΩ lead, an error of a few %. So the J1 and J1B
  cases are the same here.

| Case (3.85 A) | VIN_RAW pp | +12V at J2 pp | Amplifier capacitor pp | Amplifier capacitor: 1, 3, 5, 7 kHz (mV peak) | Amplifier capacitor, ac rms |
|---|---|---|---|---|---|
| 50 %, constant-current light | 472 mV | **198 mV** | 193 mV | 87.8, 20.5, 12.5, 9.2 | 65.8 mV |
| 10 % | 496 mV | 145 mV | 131 mV | 27.2, 16.6, 12.5, 7.5 (even harmonics too: 2 kHz 19.5) | 33.0 mV |
| 90 % | 495 mV | 144 mV | 130 mV | 27.1, 16.6, 12.5, 7.5 (2 kHz 19.5) | 33.0 mV |
| 50 %, resistive light + 5 µH | 434 mV | 196 mV | 191 mV | 87.1, 20.3, 12.3, 9.1 | 65.2 mV |
| 50 %, amplifier idle (35 mA) | 472 mV | 198 mV | 193 mV | 87.8, 20.5, 12.5, 9.2 | 65.8 mV |
| 50 %, amplifier unplugged (no 1.2 mF) | 649 mV | 244 mV | (none) | J2.1: 144.3, 46.1, 28.1, 20.7 | 113 mV at J2.1 |
| 50 %, C1 x10 (4700 µF) | 514 mV | 163 mV | 115 mV | 49.5, 14.6, 10.0, 8.0 | 39.3 mV |
| 50 %, C1 x47 (22 mF; still drifting slowly, 192 / 132 mV pp over the window, 188 / 127 mV over the last 2 periods) | 530 mV | 188 mV | 127 mV | 46.5, 14.3, 9.8, 7.9 | 37.4 mV |

**Why the ripple is this size.**
- The UV current makes VIN_RAW sag by 3.85 A x 0.06 Ω = 0.23 V. The 3 µH cable rings at each edge, which takes VIN_RAW
  to 0.47 V pp.
- Q1 conducts both ways when it is on, and C1 and the amplifier's capacitor sit behind only F1 + Q1 (0.055 Ω). So +12V
  follows VIN_RAW within about 0.1 ms.
- More capacitance cannot stop this: its 0.07 Ω ESR and the back-feed through Q1 and F1 make it supply part of the UV
  pulse itself (section 6c).

The +5V regulator (U3) is a behavioural model with ideal line rejection, so its 1 mV pp is not a real figure. U2 is fed
from +5V (Vin) and makes its own 3.3 V on its module. So the 0.2 V step on +12V reaches U2's audio only through U3's line
rejection and then U2's own regulator. NOT modelled: expected to be far below the ground term, but not computed.

## 5. Comparison and verdict

**Signal level.**
- Audio FX Mini full scale is 0.6 V rms (RESULTS 10.09). The mono mix loses 0.2 to 1.3 dB (10.05, 10.07), giving about
  0.55 V rms at J3.
- Average speech is taken as -20 dBFS (ASSUMED, typical for narration normalised to its peaks), giving **55 mV rms at
  J3**.

**Amplifier.**
- Its gain is not in the files. TPA3116D2 boards are set to 20, 26, 32 or 36 dB, and a similar board (Sure AA-AB32178)
  is 26 dB.
- The volume knob sits before the chip, so the ground noise and the music pass through it together. Their ratio does not
  depend on the knob or the gain.
- Absolute levels are given at the "loudest clean" setting: 0 dBFS just reaches the unclipped 8.5 W into 8 Ω (RESULTS
  9.03 is 1/8 of that). That is a gain of 15 from J3, and speech then averages 0.82 V rms = 85 mW.
- Supply rejection: the TPA3116D2's kSVR is -70 dB typical, at 200 mVpp ripple at 1 kHz, gain 20 dB, inputs
  AC-grounded (TI datasheet SLOS708G, electrical characteristics). Our ripple, 193 mV pp at 1 kHz, matches that test
  condition. -50 dB is also shown as a pessimistic bound for higher gain settings and the 3 to 7 kHz harmonics.
- The supply ripple comes out at the speaker at a fixed level, whatever the knob.

**Speaker.** 88 dB SPL at 1 W, 1 m (ASSUMED, on the loud side for a 4 in full-range such as the PC105-8), so speech at
the loudest clean setting is 77 dB SPL at 1 m.

| Path, 3.85 A | Duty | Buzz | Relative to average speech | At the loudest clean setting, 1 m |
|---|---|---|---|---|
| **Amplifier capacitor current through its ground return (section 2b), jumper 3 / 5 / 9 mΩ** | 50 % | **1.56 / 2.54 / 4.50 mV rms** at the amplifier input | **-31 / -27 / -22 dB** | **46 / 51 / 56 dB SPL** |
| same | 10 % / 90 % | 1.09 / 1.77 / 3.14 mV rms | -34 / -30 / -25 dB | 43 / 47 / 52 dB SPL |
| same, over every amplifier-capacitor case | 50 % | 1.10 to 5.80 mV rms | -34 to -20 dB | 43 to 58 dB SPL |
| Board copper (U2 vs amplifier ground, 47 µV/A) + magnetic, cable tidy | 50 % | 91 µV rms at J3 (82 µV at 1 kHz) | -56 dB | 22 dB SPL |
| same | 10 % / 90 % | 55 µV rms (25 µV at 1 kHz) | -60 dB | 17 dB SPL |
| Worst: worst U2 pin (70 µV/A) + cable slack against the UV wiring (3.9 nH) | 50 % | 190 µV rms | -49 dB | 28 dB SPL |
| Worst, as above | 10 % / 90 % | 157 µV rms | -51 dB | 26 dB SPL |
| Supply ripple x kSVR -70 dB (datasheet) | 50 % | 21 µV rms at the speaker | -92 dB | -15 dB SPL |
| Supply ripple x kSVR -50 dB (pessimistic) | 50 % | 208 µV rms at the speaker | -72 dB | 5 dB SPL |
| Supply ripple, 10 % / 90 % | | 10 to 104 µV rms at the speaker | -98 to -78 dB | -21 to -1 dB SPL |

**Reading the numbers.**
- Hearing's threshold for a 1 kHz tone in silence is about 0 to 5 dB SPL.
- In a room with 35 dBA of background, a 1 kHz tone needs roughly 15 to 20 dB SPL to be noticed (the noise in its
  critical band). In a 45 dBA room it needs about 25 to 30 dB SPL.

**Verdict.**
- The supply path through the amplifier's supply rejection is inaudible (5 dB SPL even with the pessimistic -50 dB).
- The board-copper path gives about 22 dB SPL. On its own that would be faint at most.
- The amplifier capacitor's ground return gives 43 to 58 dB SPL at 1 m at the loudest clean setting, 20 to 34 dB below
  the speech. It scales with the volume knob, together with the speech: with speech at 65 dB SPL it is still about
  31 to 46 dB SPL. That is above the 15 to 30 dB SPL a 1 kHz tone needs to be noticed in a 35 to 45 dBA room.
- Overall: **clearly audible** during the fades, in every pause of the narration. Even the most favourable bracket
  (470 µF, 3 mΩ) is 34 dB below the speech, and a steady tone at that level is heard.

**When.** `PresentationState` ramps the UV from 0 to 1 over the first 10 s of the presentation and from 1 back to 0
between 80 s and 90 s (0.1 per second), with narration playing. At 0 the PWM output is held low, and at 255 of 255 it is
held high: the RP2040's PWM keeps the pin high when the level is above the wrap value. That is expected, not tested on
hardware. So the 1 kHz content exists only for those 2 x 10 s per show. It is loudest as the duty passes 50 %, and its
pitch stays at 1 kHz while its tone changes with the duty.

## 6. Fixes, with numbers (none applied when written; (a) applied 2026-12-17, see the note at the top)

**(a) PWM above hearing, 20 or 25 kHz.** This is one line, `analogWriteFreq(25000)`, with no board change.
- It moves all of the switching content (all three paths and the magnetic pickup) to 25 kHz and up, so nothing is left
  in the audio band.
- Simulated at 25 kHz, 3.85 A, 50 %:
  - The +12V ripple at the amplifier falls to 112 mV pp.
  - The amplifier capacitor now takes more of the pulse (0.78 A rms), because the adapter cable's 3 µH blocks fast
    current.
  - That gives 2.3 to 7 mV rms at 25 kHz at the amplifier input, and at most about 0.1 V at 25 kHz on the speaker
    (about 1 mW). That is inaudible and harmless.
- Prefer 25 kHz to 20 kHz: at 20 kHz the same level could sit near the top of a child's hearing.
- C1's ripple current rises from 0.35 A rms (1 kHz) to 0.99 A rms (25 kHz, 50 %). The Panasonic EEUFR1V471B is listed
  at 1.79 A (element14 and RS listings, conditions not confirmed). The Nichicon UVR alternative was not checked.
  The amplifier's own capacitor (0.50 → 0.78 A rms) has no known rating.
  Both only see it during the 20 s of fades per show.
- Q2's heat with today's gate drive (74AHCT125 → R13 100 Ω): simulated by the run_sim 2.07 method at 3.85 A, 12 V,
  the 5 V rail at its 4.8 V low end (slowest gate drive), then a self-heated junction at duty just under 100 % in
  50 C air, no heatsink:

| Light | Switching energy / cycle | 1 kHz | 20 kHz | 25 kHz |
|---|---|---|---|---|
| resistive, no wiring inductance | 4.54 + 3.58 = 8.1 µJ | 8 mW, Tj 83.9 C | 162 mW, Tj 95.6 C | 203 mW, Tj 98.7 C |
| resistive + 5 µH (D4 clamps) | 0.26 + 6.27 = 6.5 µJ | 7 mW, Tj 83.7 C | 131 mW, Tj 93.2 C | 163 mW, Tj 95.7 C |

- Conduction is 0.54 to 0.58 W (it grows as Q2 warms).
- The 125 C no-heatsink target allows 1.21 W in total, about 0.55 W of it left for switching once conduction has
  risen to about 0.66 W at 125 C. So at 25 kHz the switching loss could be about 2.7 times the model's before Q2
  reaches 125 C, and Q2 would still be far from its 175 C limit.
- The hand calculation's upper bound (RESULTS 6.15: the datasheet's maximum gate charge and ½ V·I·t per edge, 12 times the
  model at 1 kHz) would give 2.45 W and 280 C. That bound is far too pessimistic, but it is why the first unit should be
  checked: Q2's tab, the light held at a high brightness, PWM at 25 kHz.
- In this firmware the PWM only runs during the 20 s of fades per show, so the real average heat is far lower.
- What it costs:
  - One PWM step is 157 ns at 25 kHz. Q2 needs about 0.7 µs to turn fully on (sim check 2.05), so the bottom 2 % of the
    fade is not linear.
  - 25 times more switching edges means more radio-frequency noise.
  - A UV lamp with its own driver or an input capacitor may not like 25 kHz PWM (nor 1 kHz). Its type is still unknown.

**(b) A separate copper return for the UV current.** A new net, joined to GND only at J1.2/J1B.2, would run as a 2.8 mm
track from Q2.3 to the inlet, about 85 to 100 mm.
- It only takes away the board-copper term (40 to 47 µV/A, 91 µV rms). The main term (section 2b, 1.6 to 4.5 mV rms) does
  not flow in that copper: it is driven by the +12V ripple. It is untouched, so the buzz stays clearly audible.
- Its cost:
  - About 15 mΩ against today's 1.4 mΩ through the pours: 58 mV drop and 0.22 W at 3.85 A.
  - A net tie.
  - A re-route of the south half past F1/Q1/U3/C1, and every routing gate run again.
- The most work and risk, for no audible gain. Not useful.

**(c) More bulk capacitance.**
- Simulated with C1 at 10 and 47 times 470 µF: the 1 kHz ripple at the amplifier only drops from 88 to 50 and 47 mV
  peak, which is -5 dB.
- The amplifier capacitor's audio-band current drops from 491 to 316 mA rms with C1 x10. That takes the main term from
  -27 to -31 dB below speech (5 mΩ jumper): still clearly audible.
- It saturates because C1 sits behind 0.055 Ω (F1 + Q1, which conduct both ways) and its own 0.07 Ω ESR, so it ends up
  feeding the UV pulses.
- Inrush rises with the capacitance (RESULTS section 16). Not useful.

**(d) Not asked for, but free: cable dressing.** Keep the amplifier's 30 cm line-in cable on the amplifier's north side
and its slack away from the board's south half (J1, F2, J7, Q2). That keeps M at about 0.4 to 0.7 nH instead of 2 to
4 nH. It is a minor term next to section 2b.

**Not asked for, larger changes, not evaluated in detail:**
- Give the UV light its own adapter again (the B.4 arrangement). That removes the shared +12V ripple at its source.
- Filter the amplifier's feed (an inductor of the order of 1 mH, 2 A in series with J2.1).
- Both are board or hardware changes. (a) does the same job in software.

**Smallest and safest: (a), PWM at 25 kHz.**
- It is the only one of the three that fixes the audible path.
- One line of code. By the model Q2 stays under 100 C, against a 125 C target.
- Check on the first unit: Q2's temperature with the light held at a high brightness, and a listen during a fade.
- (b) and (c) do not remove the buzz.

## 7. Assumptions and limits

ASSUMED (not in the project files):
- **The two that set the main term:**
  - the amplifier's own bulk capacitor: run_sim's 1.2 mF with 0.07 Ω, bracketed 470 µF to 2.2 mF and 0.03 to 0.15 Ω;
  - the PWR- jumper in parallel with the cable's G wire: 3 to 9 mΩ, including the contacts.
  
  A measurement on the first unit would settle both: the 1 kHz voltage between the amplifier's line-in G pin and
  U2's GND during a fade.
- speech averages -20 dBFS;
- the speaker gives 88 dB SPL at 1 W, 1 m;
- the amplifier's input and power grounds are joined, and its volume knob comes before the chip;
- the amplifier's gain (any of 20 to 36 dB; the ground-path ratio does not depend on it);
- PSRR at the 3 to 7 kHz harmonics and at higher gain bracketed at -50 dB;
- the masking levels in section 5 are textbook figures, not a listening test;
- the UV light is resistive or constant-current, with no input capacitor.

The magnetic term rests on a sketched geometry. The cable's real route on the unit sets it.

Side finding:
- The unmodified gate on today's kicad/magicmillipod.kicad_pcb gives:
  - R(Q2.3 → J1.2) 2.72 mΩ;
  - J1.2 equivalent width 3.83 mm;
  - a peak GND via current of 0.50 A;
  - 82,456 grid nodes.
- kicad/route/README.md lists 2.60 mΩ, 4.04 mm, 0.26 A and 86,122 nodes for "the final board". The board has changed
  since that table was written. It still passes the gate (3.83 mm against 2.765 mm; 0.50 A against 1 A per via).

## Appendix: how it was run

From the project root, with nothing written into the project. Scripts were in the session scratchpad. Their cores:

```python
# Ground (KiCad's python3 -B): reciprocity through the unmodified gate, copper sampled as filled (shrink 0)
sys.path.insert(0, "kicad/route"); import pcbnew, route_power as rp
rp.board = pcbnew.LoadBoard(copy_of("kicad/magicmillipod.kicad_pcb")); pcbnew.ZONE_FILLER(rp.board).Fill(rp.board.Zones())
orig = rp.gnd_copper
rp.gnd_copper = lambda layer, erode, cut=None: orig(layer, 0, cut)       # (the run also optionally bridged the 5 audio pads)
OBS = ["U2.2", "U2.8", "U2.11", "U2.22", "J3.2", "J2.2"]
sc = []
for sink in ("J1.2", "J1B.2"):
    sc.append((sink, 1.0, {"Q2.3": 1.0}, sink + " self"))
    sc += [(sink, 1.0, {"Q2.3": 0.0, x: 1.0}, sink + " " + x) for x in OBS]
rows, _ = rp.gnd_return_gate(verbose=False, scenarios=sc, pitch=0.2)
# row["drop_mv"] of "<sink> <X>" = V(X) - V(sink) in mV per amp injected at Q2.3 (reciprocity)
```

```python
# Supply (python3 -I -B): run_sim's own world pieces
sys.path.insert(0, "tests/sim"); import run_sim as rs
nl = rs.load_netlist(); w = rs.World(nl)
rs.rail33(w); rs.main_supply(w, 12.0); rs.regulator(w, 5.0); rs.u4_uv_channel(w)
w.add("VW_GP", ["~gp", "0"], "PULSE(0 3.3 0.2m 10n 10n 0.5m 1m)"); w.add("RW_GP", ["~gp", "U1.GP17"], "{PICO_RH}")
a, b = w.n("J7.1"), w.n("J7.2"); w.add("BW_LIGHT", ["J7.1", "J7.2"], f"I=3.85*tanh(V({a},{b})/0.5)", dc=False)
w.add("RW_AMPJ", ["J2.1", "~ampa"], "0.02"); w.add("CW_AMP", ["~ampa", "~ampb"], "1.2m", dc=False)
w.add("RW_AMPESR", ["~ampb", "J2.2"], "0.07"); w.add("BW_AMPI", ["~ampa", "J2.2"], "I=0.24*tanh(V(w_ampa)/0.5)", dc=False)
s = rs.simulate(nl, "UV PWM ripple", w, ".tran 0.5u 12m 0 1u", tstop=12e-3, sense=[("Q2", "D")])   # scale={"C1": k} for (c)
# measured: s.net("VIN_RAW"), s.pin("J2.1"), s.w("ampa") over t = 7.2 to 11.2 ms; harmonics by DFT of a uniform resample
# section 2b: amplifier capacitor current = (s.pin("J2.1") - s.w("ampa")) / 0.02, harmonics 1..19; C1 current by
# sense=[("C1", "-")] and s.isense("C1", "-"); fix (a) with the PULSE period at 40 us and a 0.05 us step
```

```python
# Section 2b board part: the same gate, with its reported pad pointed at J2.2 (rp.GND_UV_ENTRY = "J2.2"), shrink 0,
# scenarios (sink, 1, {"J2.2": 1}) and (sink, 1, {"J2.2": 0, X: 1}) for X in U2's GND pins and J3.2 (reciprocity).
```

Q2 at 20 and 25 kHz: run_sim check 2.07's switching transient, with the light at 11.6 V / 3.85 A, gave E_on + E_off.
Then the junction temperature was solved as Tj = 50 + 62 x (P_cond(Tj) + E x f), with P_cond from an `.op` at
instance temperature Tj. The mutual inductance is the Neumann double sum over 0.5 mm segments, checked at 1, 0.5 and
0.25 mm (it did not change).
