# MagicMillipod carrier board, revision B.6: circuit design freeze

Written 2026-12-17. This is step 1 of `design/B6_PLAN.md` (the approved plan): the circuit, decided part by part and net by net. The netlist, the sums suite, the simulation and the wiring tests are later steps and are built from this file.

The inputs were all read only:
- `b6/design/FACTS.md` (the facts);
- `b6/design/PINS.md` (the fixed pin map);
- `design/B6_PLAN.md` (the approved plan);
- `design/decisions.md` (B.5, for style).

Nothing in them was changed. What this file needs changed in PINS.md is listed in section 14.4, and the new facts for FACTS.md are in 14.6.

Every choice is marked:
- **[fact]**: read from FACTS.md, or from a maker's datasheet or a distributor page. The sources are in section 15.
- **[pick]**: chosen by Claude because someone had to. The owner has not confirmed it.
- **[to check on the bench]**: needs a measurement or a photo of the real part.
- **[sim]**: a number the simulation step must confirm.

"Not stated" means no source gives the figure; the margin chosen is then written next to it.

Net names are in CAPITALS. "NC" means not connected.

Design air temperature inside the closed case is **50 °C**, as in B.5. Every heat result is also given at 60 °C. The junction target is **125 °C or less** [pick].

Resistors are 1 % metal film, 0.25 W, unless the table says otherwise. The four over-voltage divider resistors are 0.1 %, 25 ppm/K, 0805 SMD (section 2.2).

---

## 1. What changed from B.5

| # | Change | Mark | Why |
|---|---|---|---|
| 1 | The Pico is replaced by the ELEGOO Mega 2560 R3. Our board is a shield on its pin strips; there is no cable between them. | OWNER (plan) | B6_PLAN "Controller and sound" |
| 2 | One 12 V adapter becomes **three supplies**, none shared: SETUP 9 V 2 A, UV 12 V 10 A, FRIDGE 24 V 1 A. Their three minus wires join on the board. | OWNER (plan) | B6_PLAN page 1 |
| 3 | Each input gets the same guard: fuse, then TVS, then a TI **LM74502** controller with **two back-to-back N-MOSFETs**. This gives a reverse-polarity block and an over-voltage cut-off, and stops back-feed while off. It replaces B.5's P-MOSFET plus zener guards. | PICK | The plan needs a cut-off "unless the plug sizes prevent the mistake". One controller does reverse and over-voltage, and blocks both directions when off (section 2.4). |
| 4 | The Parts Express TPA3116D2 amplifier, J2 AMP PWR, J3 AMP IN and the audio mix jumpers are gone. The speaker runs from the Adafruit 2217's own TS2012 amplifier (bridged output, R channel only). | OWNER (plan) | B6_PLAN "Speaker" |
| 5 | The sound board changes from the Audio FX Mini (trigger-only, 5 V via 1k resistors) to the **2217 on Serial1**. Every "pull low only" line is guarded by a **1N4148 diode, cathode at the Mega**. TX and ACT reach the Mega through a **74AHCT125** buffer powered by the Mega's 5 V. | PICK (diodes, buffer) | Section 7 |
| 6 | **Two** 5 V regulators, both Murata OKI-78SR-5/1.5: **+5V** for the LED rings and **+5V_SFX** for the sound board. | PICK | Audio and LED currents never share a regulator, and neither can be overloaded by code (section 3) |
| 7 | The UV path has its own input (J2 UV IN), a 10 A ATO blade fuse, CSD18536KCS switches and a TI **UCC27524A** gate driver. | PICK | 8 A load; the supply limits at 13.5 A (section 4) |
| 8 | New FRIDGE path (J3 FRIDGE IN, J12 FRIDGE OUT), built the same way at 1 A. | OWNER (plan), PICK (parts) | Section 5 |
| 9 | Both lights are dimmed by Timer4 at **25 kHz** (TOP 639). | PICK, [sim] | Section 6 |
| 10 | Buttons are re-derived for a 5 V Mega: 10k pull-up, **4.7k** series resistor, 100 nF, BAT85 clamp to **+5V_MEGA**. New VOL+ and VOL− buttons on the board. | PICK | Section 8 |
| 11 | UV OUT (J7) stays a 5.5 x 2.5 mm socket. It is now an 8 A Same Sky PJ-063BH and needs an 8 A plug-to-plug lead. | PICK | Same reason as B.5 (the 2.1 mm supply plugs cannot enter), now rated 8 A |
| 12 | The ring buffer (74AHCT125) stays, but now does a different job. It sits on our +5V, so with USB only it is unpowered and cannot back-feed the rings. | PICK | Section 12 |
| 13 | Board numbering restarts. J4, J5, J6, J8, J9, J10, J11 and J7 keep their B.5 jobs; everything else is new. | PICK | Case labels can stay where the job is the same |

Unchanged in concept: the ring and button-light connectors, J4's pin order (button pin next to ground), the staff button SW1 plus J8, the DIP switch SW2, J10 FROM AMP plus J11 SPEAKER, the power LED and the spare header.

---

## 2. SETUP input (9 V, feeds everything except the two lights)

### 2.1 Parts

| Ref | Part | Connections |
|---|---|---|
| J1 | Same Sky PJ-063AH DC jack, 5.5 x 2.1 mm (2.0 mm pin), 8 A 24 V [fact]. Label "SETUP 9V". [pick: 2.1 mm to match the adapter below; see 14.3 option O3] | centre = VIN_SETUP, sleeve = GND, switch contact NC |
| F1 | Bourns MF-R300 resettable fuse, 30 V. Hold 3.00 A at 23 °C, 2.31 A at 50 °C, 2.04 A at 60 °C; trip 6.0 A; max time to trip 10.8 s at 15 A; R1max 0.08 Ω [fact] | VIN_SETUP to VIN_SETUP_F |
| D1 | Littelfuse SMBJ28CA TVS, bidirectional. VRWM 28 V, VBR 31.1–34.4 V, 600 W [fact] | VIN_SETUP_F to GND |
| C1 | 1 µF 50 V X7R 1206 | VIN_SETUP_F to GND |
| U8 | TI LM74502DDFR (SOT-23-8) | 1 EN/UVLO = VIN_SETUP_F; 2 GND = GND; 3 NC; 4 VCAP = VCAP_S; 5 VS = VIN_SETUP_F; 6 GATE = GATE_S; 7 OV = OV_S; 8 SRC = SRC_S |
| C2 | 0.47 µF 25 V X7R 0805 (VCAP) | VCAP_S to VIN_SETUP_F |
| R1 | 100k 0.1 % 25 ppm 0805 | VIN_SETUP_F to OV_S |
| R2 | 10.0k 0.1 % 25 ppm 0805 | OV_S to GND |
| C3 | 10 nF 50 V X7R 0805 | OV_S to GND |
| Q1 | TI CSD18536KCS N-MOSFET, TO-220 (input side: blocks over-voltage) | drain = VIN_SETUP_F, source = SRC_S, gate = GATE_S |
| Q2 | TI CSD18536KCS (output side: blocks reverse polarity and back-feed) | drain = VIN_PROT, source = SRC_S, gate = GATE_S |
| D16 | 1N4148 (dv/dt diode) | anode = GATE_S, cathode = DVDT_S_D |
| R37 | 1k | DVDT_S_D to DVDT_S |
| C32 | 22 nF 50 V X7R (Cdvdt) | DVDT_S to GND |
| R38 | 10M (bleeds C32 between plug-ins) | DVDT_S to GND |
| C4 | 100 µF 35 V electrolytic, general purpose | VIN_PROT to GND |
| D7 | 1N5819 Schottky, 40 V 1 A [fact] | anode = VIN_PROT, cathode = VIN_MEGA |
| TP1, TP2 | test points | TP1 = VIN_PROT, TP2 = VIN_MEGA |

VIN_MEGA goes only to the Mega's VIN pin (section 9.1). VIN_PROT feeds U3, U5 (section 3) and the gate driver U7 (section 4.4).

How the guard works [fact, LM74502 Figure 9-1]:
- The two FETs are common-source: sources joined at SRC, gates joined at GATE.
- With the gate off, Q1's body diode blocks forward current and Q2's body diode blocks reverse current. The pair blocks both ways.
- With a reversed plug, VS goes negative, the LM74502 stays off and Q2 blocks. VS is rated to −65 V; OV and EN may go as low as VS [fact, table 6.1].
- With the LM74502 on, the pair conducts both ways; the datasheet says it "does not have reverse current blocking". D7 therefore blocks anything fed into the Mega's own DC jack from reaching VIN_PROT (section 11, rows 26–28).
- Both FETs need VGS rated at least 15 V. The CSD18536KCS is rated ±20 V [fact].

**The dv/dt network (D16, R37, C32, R38) [pick, sim]** is TI's Figure 8-2 inrush circuit (RG plus Cdvdt from the gate to ground) with one diode added, D16.
- **Why the diode:** with a reversed plug, SRC is pulled to about −9 V. A bare capacitor to ground would then pull the gate above SRC through RG and turn the FETs on. D16 blocks that current. It also keeps C32 from slowing the over-voltage turn-off.
- **Why R38:** C32 stays charged after use, so R38 empties it in a few seconds (10M x 22 nF = 0.22 s).
- **Inrush:** Cdvdt = I_GATE x C_OUT / I_INRUSH [fact, Equation 2].
  - C_OUT = C4 100 + C5 22 + C7 22 + the Mega's own input capacitor about 47 (not stated) ≈ 190 µF.
  - Target 0.5 A: Cdvdt = 60 µA x 190 µF / 0.5 A = 23 nF, so 22 nF is fitted.
  - That gives 0.52 A typical, and a ramp of 9.45 V x 22 nF / 60 µA = 3.5 ms.
  - I_GATE min and max are not taken from the datasheet here [sim].

### 2.2 Over-voltage cut-off window

Threshold = V_OV pin x (1 + R1/R2). The LM74502 OV pin trips rising at 1.165 / 1.25 / 1.333 V (min/typ/max) and releases falling at 1.063 / 1.143 / 1.222 V. Pin leakage is at most 110 nA [fact, table 6.5].

Resistor spread: 0.1 % + 25 ppm/K x 35 K = 0.19 %, so k = 1 + R1/R2 = 11.00 (10.963 to 11.038).

| | min | typ | max |
|---|---|---|---|
| Trip (rising) | 1.165 x 10.963 = **12.77 V** | 1.25 x 11 = **13.75 V** | 1.333 x 11.038 + 110 nA x 100k = **14.72 V** |
| Release (falling) | 1.063 x 10.963 = **11.65 V** | 12.57 V | **13.50 V** |
| Filter | C3 with R1‖R2 = 9.09k: τ = 91 µs. It ignores short spikes on plug-in. | | |

The owner's priorities, checked against this window:

1. **Never trip on a real 9 V adapter.** The Mean Well GST18A09-P1J [pick] is ±5 %, so 8.55–9.45 V, with 80 mVp-p ripple [fact].
   - Steady state: 9.45 V is 3.32 V below the lowest trip point (12.77 V).
   - The adapter's own over-voltage clamp is 110–140 %, so at most 12.6 V [fact]. That is still below 12.77 V, so even an adapter sitting at its clamp keeps the show running.
   - After a plug-in spike: the release point is at least 11.65 V, above 9.45 V, so U8 always switches back on.
2. **Always block 24 V.** The 24 V supply's tolerance is not stated; ±10 % is assumed, so 21.6–26.4 V. The highest trip point is 14.72 V, giving at least 6.9 V of margin. D1 does not conduct at 26.4 V (VBR min 31.1 V).
3. **12 V passes.** The Waveform supply is 12.0 V ±2 %, so 11.76–12.24 V [fact, PN 3091]. Its maximum, 12.24 V, is 0.53 V below the lowest trip point, so it does not trip in steady state.
   - It does not trip at plug-in either: U8 is still starting (5–19 ms) while the cable rings.
   - If a later transient ever did trip it, the release point can be as low as 11.65 V, which is below the supply. A low-threshold unit could then stay off until re-plugged.
   - Either way, running or staying off, the result is harmless.
   - Then VIN_MEGA ≈ 12.24 − 0.3 (D7) = 11.9 V. That is under ELEGOO's 12 V maximum, but the Mega regulator runs hot: (11.9 − 5) x 0.1 A x 110 °C/W = +76 °C, so 126 °C at 50 °C air against LD1117 Tj 125 °C [fact].
   - The Mega's own current of 0.1 A is not stated [to check on the bench].
   - So it runs, but must not be left that way.
4. **Why the cut-off does not also block 12 V** (that was a bonus, not a requirement):
   - The release point must stay above 9.45 V, or a plug-in spike could latch the board off. Release min = trip min x 1.063 / 1.165 = 0.912 x trip min, so trip min must be at least 9.45 / 0.912 = 10.36 V.
   - To block 12 V, trip max must be at most 11.76 V. The trip spread is (1.333 x 11.038) / (1.165 x 10.963) = 1.152, so trip min could be at most 11.76 / 1.152 = 10.21 V.
   - 10.36 V is more than 10.21 V. The LM74502's own reference cannot do both, even with 0.1 % resistors.
   - Two ways to block 12 V are options for the owner (section 14.3, O3): key the SETUP jack to 5.5 x 2.5 mm, or add a precision comparator.
5. **The Mega's regulator limit (15 V absolute).**
   - A slowly rising 24 V supply could pass through U8 until the trip point. VIN_MEGA then peaks at 14.72 V for less than 1 µs (OV turn-off is at most 1 µs [fact]). That is under 15 V.
   - In practice U8 needs 5–19 ms to start (VCAP charge: 75 µs + 0.47 µF x 6.5 V / (162 to 600 µA), section 4.2), so a normal 24 V supply is normally fully up before U8 could turn on.

The same sums with 1 % resistors give a trip max of 15.04 V, over the regulator's 15 V. That is why the divider uses 0.1 % parts [pick].

### 2.3 Feed to VIN_MEGA and headroom

Voltage at VIN_PROT at the worst-case load of 1.75 A (section 3.2):

| Start or drop | Volts |
|---|---|
| Adapter minimum | 8.55 V |
| Adapter cable, assumed 0.04 Ω (not stated) | −0.07 V |
| J1 contact, 30 mΩ max x 1.75 A | −0.05 V |
| F1 after a trip, R1max 0.08 Ω x 1.75 A | −0.14 V |
| Q1 + Q2, 2 x 1.65 mΩ x 1.1 x 1.75 A | −0.006 V |
| **VIN_PROT** | **8.28 V** |

- **U3 and U5 (OKI-78SR)** need at least 7 V [fact]: margin 1.28 V.
- **VIN_MEGA** = 8.28 − 0.35 (D7 at 0.2 A, about 0.3–0.35 V for a 1N5819 at that current) = **7.93 V**.
  - The Mega's minimum is 7 V [fact].
  - Its USB switch-over is at about 6.6 V [fact], so USB is disconnected with 1.33 V of margin.
- **Mega regulator at 9 V:** VIN_MEGA ≈ 8.6 V typical, so (8.6 − 5) x 0.1 A x 110 °C/W = +40 °C, giving **90 °C at 50 °C air**. That is under 125 °C.
  - At the plan's 0.2 A ceiling it would be +79 °C, so 129 °C.
  - So our board's load on +5V_MEGA is capped at **10 mA** [pick] (section 3.4).

### 2.4 Reverse plug and back-feed

- **Reversed SETUP plug:** U8 has VS < 0 and stays off. Q2's body diode blocks.
  - The only current is U8's reverse leakage of 100–150 µA [fact].
  - D1 stays off up to 31.1 V either way.
- **Something fed into VIN_PROT from behind** (nothing on the board can do this except the Mega's own jack, which D7 blocks): Q2's body diode blocks while U8 is off.

---

## 3. Our 5 V rails: +5V (rings) and +5V_SFX (sound board)

### 3.1 Parts

| Ref | Part | Connections |
|---|---|---|
| U3 | Murata OKI-78SR-5/1.5-W36-C: 7–36 V in, 5 V (4.8–5.2 V) at 1.5 A, current limit starts at 2.5–5 A then hiccups, 89–92.5 % efficient [fact] | 1 Vin = VIN_PROT, 2 GND = GND, 3 Vout = +5V |
| C5 | 22 µF 50 V electrolytic, at U3's input | VIN_PROT to GND |
| C6 | 470 µF 16 V **general-purpose** electrolytic (not low-ESR). Murata allows up to 3300 µF when ESR is at least 0.01 Ω, or 300 µF when it is low [fact] | +5V to GND |
| U5 | Murata OKI-78SR-5/1.5-W36-C | 1 Vin = VIN_PROT, 2 GND = GND, 3 Vout = +5V_SFX |
| C7 | 22 µF 50 V electrolytic, at U5's input | VIN_PROT to GND |
| C8 | 220 µF 16 V general-purpose electrolytic, at the sound board's Vin pin | +5V_SFX to GND |
| C9 | 100 nF 50 V X7R, at the sound board's Vin pin | +5V_SFX to GND |
| LED1 | green 3 mm LED, "5V" | anode = LED1_A, cathode = GND |
| R5 | 1k: (5 − 2.0) / 1k = 3 mA | +5V to LED1_A |
| TP3, TP4, TP5 | test points | +5V, +5V_SFX, +5V_MEGA |

+5V feeds U4 (the ring buffer) and J4, J5 and J6 pin 1. +5V_SFX feeds only the sound board's Vin pin. **+5V_MEGA is never joined to +5V or +5V_SFX** [fact, PINS.md].

### 3.2 Worst case written out

| Load | Rail | Worst | Typical | Source |
|---|---|---|---|---|
| 3 rings x 7 WS2812B x 60 mA (full white, brightness cap removed) | +5V | 1.26 A | 0.22 A with the code's cap of 80 | B.5 limits table (code) and arithmetic |
| U4 74AHCT125 (inputs at full CMOS level) + LED1 | +5V | 0.003 A | 0.003 A | [fact] |
| **U3 output** | | **1.263 A of 1.5 A (84 %)** | 0.22 A | |
| Sound board (TS2012 driving one 8 Ω speaker) | +5V_SFX | 1.0 A spikes ("assume spikes of 1A") | about 0.4 A average at 1.35 W: 1.35 / 0.85 = 1.6 W plus the VS1000; neither the 0.85 nor the VS1000 figure is stated | [fact] for the spikes |
| **U5 output** | | **1.0 A of 1.5 A (67 %)** | 0.4 A | |

Current drawn from VIN_PROT at 8.28 V, taking 0.89 efficiency:

| Load | Worst |
|---|---|
| U3: 1.263 x 5 / (0.89 x 8.28) | 0.857 A |
| U5: 1.0 x 5 / (0.89 x 8.28) | 0.679 A |
| Mega via D7 (plan ceiling; about 0.1 A expected [to check on the bench]) | 0.200 A |
| U7: 1 mA plus gate charge 2 x 92 nC x 25 kHz = 4.6 mA | 0.006 A |
| U8 IQ 45 µA plus OV divider 9 V / 110k = 82 µA | 0.0001 A |
| **Total** | **1.742 A ≈ 1.75 A** |

- Against the adapter's 2.0 A: 87 %.
- Against F1's hold at 60 °C (2.04 A): it holds.
- Typical total ≈ 0.14 + 0.27 + 0.1 ≈ 0.5 A.

**What limits the current:**
- Each OKI protects itself (current limit from 2.5 A, then hiccup).
- F1 protects J1 and the copper against a short.
- The adapter's own overload limit is 110–150 %, so 2.2–3.0 A [fact].
- No code setting can push either regulator past 1.5 A, because the two loads are on separate regulators.
- With **one** regulator the worst case would be 1.263 + 1.0 = 2.26 A, over 1.5 A, and only the ring brightness cap in the code would keep it at about 1.2 A. That is why there are two [pick].

**Voltage limits:**
- The OKI's 5.2 V maximum is under the WS2812B's 5.3 V figure [fact, ws2812b.txt] and the sound board's 5.5 V [fact].
- A 1 A audio spike dips +5V_SFX by 150–200 mV [fact, load-step figure], to at least 4.6 V. The sound board needs at least 3 V.

### 3.3 How LED and audio currents are kept out of the sound board's amplifier

1. **Separate regulator.** WS2812B LEDs switch their current internally at a few hundred hertz to about 1 kHz. Those steps sit on +5V and never reach +5V_SFX. The only shared point is VIN_PROT, where each OKI's input capacitor and its own regulation reject them.
2. **Star ground.**
   - The SETUP minus (J1 sleeve) is the GND star.
   - The ring return currents come back through J4, J5 and J6 pin GND to U3's ground pad, then to the star.
   - The sound board's ground pins have their own trace to U5's ground pad, then to the star.
3. **The light currents never enter GND.**
   - UV current returns from Q5's source on its own net, PGND_UV, to the J2 sleeve (UV supply minus).
   - The fridge current returns on PGND_FR to the J3 sleeve.
   - Each meets GND at exactly one point: net ties NT1 and NT2 at U7's GND pin (section 4.4).
   - The 8 A loop is J2 → Q3/Q4 → J7 → strip → Q5 → PGND_UV → J2. It never crosses NT1, so no UV current flows in GND.
4. **The speaker output is bridged and floating** (SPK_P, SPK_N), as in B.5. Neither side ever touches GND (section 7.4).
5. **Wiring.** The speaker pair is twisted and kept away from the UV and fridge leads. That is a case and wiring rule for step 3.

### 3.4 The Mega's 5 V (+5V_MEGA) budget [pick: 10 mA or less]

| Load | mA |
|---|---|
| U6 (74AHCT125): ICC about 0.04, plus ΔICC up to 1.5 mA for each of the 2 inputs sitting at 3.3 V | ≤ 3.0 |
| Pull-ups R31, R33, R35, R36: 10k each, 0.5 mA while pressed | ≤ 2.0 |
| Pull-downs on Mega outputs: R21–R23 at 0.5 mA each; R17+R18 and R19+R20 at 0.45 mA each | ≤ 2.4 |
| **Total** | **≤ 7.4 mA** |

In a fault, a clamp current of up to 5.9 mA flows *into* this rail (section 8). It is absorbed by the Mega's own load of about 0.1 A.

---

## 4. UV path (8 A at 12 V)

### 4.1 Parts

| Ref | Part | Connections |
|---|---|---|
| J2 | **OPEN** (bound after the UV plug photo): 8 A jack, candidate Same Sky **PJ-063AH** 5.5 x 2.1 mm. Waveform's PN 3091 sheet says the plug is 2.1 x 5.5 mm [fact for PN 3091]. Label "UV 12V IN" | centre = UV_IN, sleeve = PGND_UV, switch contact NC |
| F2 | Littelfuse **0287010.PXCN** ATO blade fuse, 10 A, 32 V, interrupts 1000 A [fact, ATO sheet] | UV_IN to UV_IN_F |
| XF2 | Keystone **3557-2** PCB fuse holder, ATO. Taken as 20 A (listings say 20 A or 30 A; the lower is used) | holds F2 |
| D2 | SMBJ28CA | UV_IN_F to PGND_UV |
| C11 | 1 µF 50 V X7R 1206 | UV_IN_F to PGND_UV |
| U9 | TI LM74502DDFR | 1 EN/UVLO = UV_IN_F; 2 GND = PGND_UV; 3 NC; 4 VCAP = VCAP_UV; 5 VS = UV_IN_F; 6 GATE = GATE_UV; 7 OV = OV_UV; 8 SRC = SRC_UV |
| C12 | 0.47 µF 25 V X7R | VCAP_UV to UV_IN_F |
| R6 | **113k** 0.1 % 25 ppm | UV_IN_F to OV_UV |
| R7 | 10.0k 0.1 % 25 ppm | OV_UV to PGND_UV |
| C13 | 10 nF 50 V | OV_UV to PGND_UV |
| Q3 | CSD18536KCS (input side) | drain = UV_IN_F, source = SRC_UV, gate = GATE_UV |
| Q4 | CSD18536KCS (output side) | drain = UV_12V, source = SRC_UV, gate = GATE_UV |
| D17 | 1N4148 (dv/dt diode) | anode = GATE_UV, cathode = DVDT_UV_D |
| R8 | 1k (RG) | DVDT_UV_D to DVDT_UV |
| C14 | 220 nF 50 V X7R (Cdvdt) | DVDT_UV to PGND_UV |
| R39 | 10M | DVDT_UV to PGND_UV |
| C15, C16, C17 | Panasonic **EEU-FR1V102**: 1000 µF 35 V, 12.5 x 20 mm, 2.6 A ripple each (100 kHz, 105 °C), Z 0.018 Ω [fact, Arrow listing] | UV_12V to PGND_UV |
| C18 | 4.7 µF 50 V X7R 1210, in the tight loop between D4's cathode and Q5's source | UV_12V to PGND_UV |
| J7 | Same Sky **PJ-063BH** DC jack, 5.5 x 2.5 mm (2.5 mm pin), 8 A 24 V [fact]. Label "UV OUT". **Conditional on the J2 photo:** this keying works only if the UV supply's plug really is 2.1 mm. If it is 2.5 mm, J7 becomes a 2-pin 5.08 mm pluggable terminal block, rated 10 A or more, that no barrel plug fits, and the UV lead becomes a pigtail with a PP3-002AH at the strip end (section 14.1) | centre = UV_12V, sleeve = **UV_SW** (the switched minus, NOT ground), switch contact NC |
| Q5 | CSD18536KCS (the switch, low side) | drain = UV_SW, source = PGND_UV, gate = UV_GATE |
| R9 | 10 Ω 0.25 W (gate resistor) | UV_DRV_OUT (U7 OUTA) to UV_GATE |
| R10 | 10k (gate pull-down) | UV_GATE to PGND_UV |
| D4 | Vishay SB560 Schottky, 5 A 60 V, 0.65 V at 5 A [fact] (freewheel) | anode = UV_SW, cathode = UV_12V |
| LED2 | violet or blue 3 mm LED, "UV PWR" [pick] | anode = LED2_A, cathode = PGND_UV |
| R11 | 4.7k 0.25 W: (12.24 − 2) / 4.7k = 2.2 mA, 22 mW. With 24 V pushed into UV OUT (section 11, row 19): 4.7 mA, 100 mW | UV_12V to LED2_A |
| TP6, TP8, TP11 | test points | UV_12V, UV_GATE, UV_SW |

UV_12V feeds **only** C15–C18, D4, R11 and J7. Nothing else is powered from it.

### 4.2 Over-voltage window (24 V must never reach the 12 V strip)

k = 1 + 113/10 = 12.30 (12.258 to 12.342).

| | min | typ | max |
|---|---|---|---|
| Trip | 1.165 x 12.258 = **14.28 V** | 15.38 V | 1.333 x 12.342 + 0.012 = **16.46 V** |
| Release | 1.063 x 12.258 = **13.03 V** | 14.06 V | 15.09 V |

- **Waveform supply at its maximum, 12.24 V:**
  - Trip margin is 2.04 V. That covers the load-dump rise when the UV switches off from 8 A: ½ L I² = ½ x 1 µH x 64 = 32 µJ into 3000 µF, so ΔV = √(2 x 32 µJ / 3 mF) = 0.15 V. It also covers the supply's own overshoot, which is not stated.
  - Release margin is 13.03 − 12.24 = 0.79 V.
  - **113k instead of 110k** [pick]: with 110k the release minimum is 12.71 V, a margin of only 0.47 V.
- **24 V supply (21.6–26.4 V):** always blocked, since the highest trip point is 16.46 V, 5.1 V below 21.6 V.
  - The strip could see at most 16.46 V, and only during a slow ramp with U9 already started.
  - U9 needs T_DRV_EN = 75 µs + C12 x 6.5 V / I_CP. With I_CP between 162 and 600 µA [fact], that is 5.2–19 ms. A real supply is fully up by then, so the FETs never turn on.
- **Hot plug of the 12 V supply:**
  - The cable (about 1 µH, not stated) rings with C11. The peak is at most 2 x 12.24 = 24.5 V, below D2's 31.1 V.
  - U9 is still starting at that moment, so it is not a nuisance trip.
  - Ringing at f = 1 / (2π √(1 µH x 1 µF)) = 159 kHz is also filtered by C13: τ = 92 µs.
- **Inrush:**
  - C14 = 60 µA x 3000 µF / 0.82 A = 220 nF.
  - Inrush 0.82 A typical; ramp 12.24 V x 220 nF / 60 µA = 45 ms.
  - Q3 absorbs the charging energy, ½ C V² = ½ x 3 mF x 12.24² = 0.22 J, over 45 ms: an average of 5 W, inside a TO-220 FET's safe operating area for 50 ms [sim: check against the SOA curve].
  - The supply never sees more than about 1 A at plug-in, so its 13.5 A shut-off is not triggered.

### 4.3 What limits the current

- **The supply.** Waveform PN 3091: "Overcurrent shutoff: 13.5 A" [fact for PN 3091].
  - The owner's label (YHY-12010000, DS120120C8-W) is very likely that supply, since the sheet's 24 V model is named YHY-2400500 [to check: confirm by photo or with Waveform].
  - Whether the shutoff latches, hiccups or limits current is not stated.
- **F2, 10 A ATO**, interrupting 1000 A at 32 V [fact]:
  - Fuse opening times [fact]: 110 % for 100 h minimum; 135 % in 0.75–600 s; 200 % in 0.15–5 s; 350 % in 0.08–0.5 s.
  - It carries 8 A (80 %) indefinitely per the 110 % / 100 h line.
  - Its derating at 50–60 °C is not stated in the 2006 sheet. Littelfuse's general guidance is usually to run fuses at about 75 % or less [to check]; 8 A is 80 %.
  - The real full reel, 6 A, is 60 %. Option O2 covers this.
  - It is the backup if the supply's limit is missing or fails, and it protects against dead shorts above 20 A.
  - Its drop: cold resistance 7.70 mΩ, 109 mV typical at 10 A [fact], so about 0.5–0.7 W at 8 A.
- **What happens between 8 A and 13.5 A:**
  - Nothing on the board stops it: 13.5 A is 135 % of F2, which may take 0.75 to 600 s to open.
  - So **the copper, Q3, Q4, Q5, XF2 and C15–C17 are sized for 13.5 A continuous** (below).
  - The 8 A jacks J2 and J7 and the lead's plugs are the weak point. They are rated 8 A [fact] and run over rating in that band.
  - Only a part-short in the strip or lead causes this band. The strip itself cannot draw more than 6 A (full reel, [fact]).
  - Waveform's own supply-plus-strip pairing has the same exposure.
  - Two other ways to handle it are owner decisions (section 14.3): O2, a 7.5 A fuse; or O6, a UV current sense.
- **Copper, IPC-2221 outer layer** [pick]:
  - Formula: I = 0.048 x ΔT^0.44 x A^0.725, with A in mil².
  - 13.5 A with a 10 °C rise needs 5.4 mm of 2 oz copper. With a 20 °C rise it needs 3.6 mm of 2 oz, or 7.2 mm of 1 oz.
  - **Pick: 2 oz copper; the UV current nets as fills at least 6 mm wide on both outer layers, stitched with vias.** Those nets are UV_IN, UV_IN_F, SRC_UV, UV_12V, UV_SW and PGND_UV.
  - If 1 oz is kept, use at least 4.2 mm on each of both layers (6.75 A per layer with a 10 °C rise).

### 4.4 Switch and gate driver

| Ref | Part | Connections |
|---|---|---|
| U7 | TI **UCC27524A**, SOIC-8 (D): dual 5 A, **non-inverting**. VDD 4.5–18 V (20 V absolute). Inputs and enables −5 to 20 V "not restricted by the voltage on the VDD pin". Input high at 2.3 V max, low at 1.0 V min. Outputs held low below UVLO, which turns on at 4.65 V max. ROH up to 7.5 Ω, ROL up to 1 Ω. Propagation delay up to 27 ns [fact] | 1 ENA = VIN_PROT; 2 INA = UV_DRV; 3 GND = GND (the star for NT1 and NT2); 4 INB = FR_DRV; 5 OUTB = FR_DRV_OUT; 6 VDD = VIN_PROT; 7 OUTA = UV_DRV_OUT; 8 ENB = VIN_PROT |
| C24 | 1 µF 25 V X7R, at pin 6 | VIN_PROT to GND |
| C25 | 100 nF 50 V X7R, at pin 6 | VIN_PROT to GND |
| R17 | 1k | UV_PWM (Mega D6) to UV_DRV |
| R18 | 10k (pull-down: the UV stays off while the Mega is off or in reset) | UV_DRV to GND |
| R19 | 1k | FRIDGE_PWM (Mega D7) to FR_DRV |
| R20 | 10k (pull-down) | FR_DRV to GND |
| NT1 | net tie at U7 pin 3, sized for 2 A (at least 1 mm of 2 oz; section 11, row 31) | PGND_UV to GND |
| NT2 | net tie at U7 pin 3, sized for 2 A | PGND_FR to GND |

**Polarity:** UV_PWM HIGH (5 V) gives INA = 5 x 10 / 11 = 4.55 V, above the 2.3 V threshold, so OUTA goes high and Q5 conducts and the light is on. LOW or an undriven pin: R18 holds INA at 0 V, so the light is off. The chain is non-inverting [fact], as PINS.md requires.

**VDD rail: VIN_PROT** [pick]. Why VIN_PROT:
- It is at least 8.28 V with a 9 V adapter, so it clears the 4.65 V UVLO maximum by 3.6 V.
- It never comes from USB. With SETUP off, VDD = 0, the outputs cannot drive, and R10 and R15 hold both gates low.
- It is at most 14.72 V (slow-ramp case, section 2.2), under the 18 V recommended maximum.
- D7 keeps the Mega's own DC jack away from it.
- The gate drive is 8.3–12 V. CSD18536KCS on-resistance is flat above about 6 V (Fig. 4-7) [fact], so the 10 V figure applies: **1.6 mΩ maximum at 25 °C**, plus 3 % taken for 8 V, gives **1.65 mΩ**.

**Why a driver chip at all:** charging the gate through 10 Ω straight from a Mega pin would take up to 50 mA, against the pin's 40 mA absolute maximum [fact].

**Why the CSD18536KCS** [pick] rather than the CSD18532KCS, which was also read:

| | CSD18532KCS (4.2 mΩ max, 62 °C/W, revision note says 65) | CSD18536KCS (1.6 mΩ max, 62 °C/W) |
|---|---|---|
| Q3, Q4 or Q5 at 13.5 A DC, 60 °C air, no heatsink | Tj 170 °C: fails | Tj **84 °C** |

One part type is used for all eight FETs (Q1–Q8): six boards, no risk of mixing up two look-alike TO-220s, and a small extra cost.

### 4.5 Losses at 8 A for each candidate frequency (Q5, no heatsink, 50 °C air)

**Model:**
- Conduction: I² x 1.65 mΩ x k(Tj), with k from CSD18536KCS Fig. 4-8: 1.10 at 50 °C, 1.22 at 75 °C, 1.38 at 100 °C, 1.55 at 125 °C. Worst case is taken at full duty.
- Switching: E = ½ x V x I x (t_on + t_off), with V = 12.24 + 0.6 (D4) = 12.84 V.
- Edge times from charge and driver current:
  - Switching charge = Qgd 14 nC + (Qgs 18 − Qg(th) 17) nC = 15 nC [fact].
  - Plateau ≈ 2.6 V (Fig. 4-4) [fact].
  - Turn-on current = (8.4 − 2.6) / (ROH 7.5 + 10 + RG(int) 1.4) = 0.31 A, so t_on = 49 ns.
  - Turn-off current = 2.6 / (ROL 1.0 + 10 + 1.4) = 0.21 A, so t_off = 72 ns.
  - E = ½ x 12.84 x 8 x 121 ns = **6.2 µJ per cycle**.
  - Output-capacitance loss ½ x 2.5 nF x 12.84² x f is added.
- Junction: RθJA 62 °C/W [fact], iterated with k(Tj).
- Script: `SCRATCH/b6calc/fet36.py`.

| f | TOP (16 MHz) | Steps | Switching loss | Conduction loss | Q5 Tj at 50 °C air | at 60 °C air | Gate-drive power (in U7 and R9) |
|---|---|---|---|---|---|---|---|
| 1 kHz | 15999 | 16000 | 6 mW | 120 mW | 57.8 °C | 68.2 °C | 0.8 mW |
| 2 kHz | 7999 | 8000 | 13 mW | 120 mW | 58.3 °C | 68.6 °C | 1.5 mW |
| 4 kHz | 3999 | 4000 | 26 mW | 121 mW | 59.1 °C | 69.4 °C | 3.1 mW |
| **25 kHz** | **639** | **640** | **160 mW** | **125 mW** | **67.7 °C** | **78.0 °C** | 19 mW |

Other heat at 8 A:
- **Q3 and Q4** (DC, no switching): 0.120 W each, so Tj 57 °C at 50 °C air, 68 °C at 60 °C.
- **At the supply's 13.5 A limit, continuous:** Q3 and Q4 are 0.36 W each, so 72.5 °C (50 °C air) or 83.8 °C (60 °C air). Q5 switching at 25 kHz with 60 °C air: 102 °C. All are under 125 °C.
- **U7:** (19 + 19) mW of gate drive plus 1 mA x 8.4 V ≈ 0.05 W, at 126 °C/W [fact], so +6 °C.

**The FETs are not the biggest heat source.** At 8 A, worst case:

| Source | Heat |
|---|---|
| J2 contacts: 8² x 30 mΩ max [fact] | up to 1.9 W |
| J7 contacts: 8² x 30 mΩ max | up to 1.9 W |
| F2 | 0.5–0.7 W |
| Q3 + Q4 + Q5 at 25 kHz | 0.12 + 0.12 + 0.29 W |
| D4 | 0.19 W |
| **UV section total** | **about 5.2 W** worst; typical contact resistance is lower (not stated) |

- The PP3-002AH and PP3-002BH plugs are rated −25 to 70 °C [fact], and the jacks −25 to 85 °C.
- J2 and J7 sit in the case wall, half outside, but their temperature at 8 A is [to check on the bench] (14.2, check 5).
- The case vents (step 3) must cover the jacks as well as the FETs.

### 4.6 Heatsink

**Not needed** [pick, sim].
- Every FET stays at or below 102 °C at 13.5 A, and at or below 78 °C at 8 A, with no heatsink in 60 °C air.
- With a typical 20 °C/W clip-on (not chosen; RθJC 0.4 + interface about 0.5 + 20), Q5 at 8 A and 25 kHz would be 50 + 0.29 x 20.9 = 56 °C.
- The layout keeps 5 mm clear around Q3, Q4 and Q5 so a clip-on can be added after bench measurements. The case puts vents over them (plan step 3).

### 4.7 Freewheel diode, bulk capacitors, overshoot

**D4 (SB560).** The lead and strip wiring store energy (taken as 5 µH, not stated). At turn-off the current decays through D4 over t = L x I / V = 5 µH x 8 / 12.6 = 3.2 µs.

| f | D4 average current (½ x 8 x 3.2 µs x f) | D4 loss (about 0.6 V) |
|---|---|---|
| 1 kHz | 13 mA | 8 mW |
| 4 kHz | 51 mA | 30 mW |
| 25 kHz | 0.32 A | 0.19 W |

D4 is rated 5 A, with a 150 A surge rating [fact].

**Bulk C15–C17.** The PWM's ripple current at duty D = 0.5 is 8 x √(0.25) = 4.0 A rms. It splits between the bulk capacitors and the supply cable. The model: cable 1 µH and 42 mΩ, bulk 3000 µF with 6 mΩ ESR (neither stated); script `b6calc/ripple3.py`. The cable and bulk resonate at 1 / (2π √(1 µH x 3 mF)) = **2.9 kHz**.

| f | Bulk capacitors | Supply cable |
|---|---|---|
| 1 kHz | 2.85 A rms | 2.91 A rms |
| 2 kHz | 3.61 A rms | 1.97 A rms |
| 4 kHz | 3.96 A rms | 1.06 A rms |
| 25 kHz | 3.99 A rms (1.33 A per capacitor, 51 % of 2.6 A) | 0.14 A rms |

- The rating's frequency multiplier at 25 kHz is not stated [to check: Panasonic FR table].
- At the real 6 A reel, the 25 kHz ripple is 3.0 A rms.

**Ripple on UV_12V at 25 kHz:**
- Capacitive: 8 x 0.25 / (25 kHz x 3 mF) = 27 mV.
- ESR: 8 x 6 mΩ = 48 mV.
- Inductance: 5 nH x (8 A / 72 ns) = 0.56 V spikes lasting under 100 ns. These are removed by C18 and by C13's 92 µs filter on the OV pin. The OV pin sits on the input side anyway.

**Drain overshoot (Q5):** 12.24 + 0.75 (D4 at 8 A) + 20 nH (loop, not stated) x 8 A / 72 ns (2.2 V) = **15.2 V**, against 60 V [sim].

---

## 5. Fridge path (1 A at 24 V)

### 5.1 Parts

| Ref | Part | Connections |
|---|---|---|
| J3 | **OPEN**: match the fridge supply's plug (photo). Use PJ-063AH if the plug is 5.5 x 2.1, PJ-063BH if 5.5 x 2.5, or a smaller jack if the plug is smaller. Label "FRIDGE 24V IN" | centre = FR_IN, sleeve = PGND_FR |
| F3 | Bourns **MF-R185**, 30 V. Hold 1.85 A at 23 °C, 1.42 A at 50 °C, 1.26 A at 60 °C; trip 3.70 A; max time to trip 8.7 s at 9.25 A [fact] | FR_IN to FR_IN_F |
| D3 | SMBJ28CA | FR_IN_F to PGND_FR |
| C19 | 1 µF 50 V X7R | FR_IN_F to PGND_FR |
| U10 | TI LM74502DDFR | 1 EN/UVLO = FR_IN_F; 2 GND = PGND_FR; 3 NC; 4 VCAP = VCAP_FR; 5 VS = FR_IN_F; 6 GATE = GATE_FR; 7 OV = OV_FR; 8 SRC = SRC_FR |
| C20 | 0.47 µF 25 V X7R | VCAP_FR to FR_IN_F |
| R12 | 243k 0.1 % 25 ppm | FR_IN_F to OV_FR |
| R13 | 10.0k 0.1 % 25 ppm | OV_FR to PGND_FR |
| C21 | 10 nF 50 V | OV_FR to PGND_FR |
| Q6 | CSD18536KCS (input side) | drain = FR_IN_F, source = SRC_FR, gate = GATE_FR |
| Q7 | CSD18536KCS (output side) | drain = FR_24V, source = SRC_FR, gate = GATE_FR |
| D18 | 1N4148 (dv/dt diode) | anode = GATE_FR, cathode = DVDT_FR_D |
| R40 | 1k | DVDT_FR_D to DVDT_FR |
| C33 | 33 nF 50 V X7R. Inrush 60 µA x 221 µF / 33 nF = 0.40 A; ramp 26.4 x 33 nF / 60 µA = 15 ms | DVDT_FR to PGND_FR |
| R41 | 10M | DVDT_FR to PGND_FR |
| C22 | 220 µF 50 V low-ESR electrolytic. Ripple at 25 kHz, 1 A, D = 0.5 is 0.41 A rms. Candidate Panasonic EEU-FR1H221 [to check: ripple rating at least 0.6 A] | FR_24V to PGND_FR |
| C23 | 1 µF 50 V X7R, next to D8 and Q8 | FR_24V to PGND_FR |
| F4 | Bourns MF-R185 (output fuse; see 5.3) | FR_24V to FR_OUT_P |
| J12 | **OPEN**: the strip's connector (photo). Placeholder: 2-pin pluggable terminal block, 5.08 mm. Label "FRIDGE OUT" | 1 = FR_OUT_P, 2 = FR_SW (switched minus, NOT ground) |
| Q8 | CSD18536KCS (the switch) | drain = FR_SW, source = PGND_FR, gate = FR_GATE |
| R14 | 10 Ω 0.25 W | FR_DRV_OUT (U7 OUTB) to FR_GATE |
| R15 | 10k | FR_GATE to PGND_FR |
| D8 | SB560 (freewheel). **Cathode on FR_24V, upstream of F4** (see 5.3) | anode = FR_SW, cathode = FR_24V |
| LED3 | warm-white or yellow 3 mm LED, "FRIDGE PWR" [pick] | anode = LED3_A, cathode = PGND_FR |
| R16 | 10k 0.25 W: (26.4 − 2) / 10k = 2.4 mA, 60 mW | FR_24V to LED3_A |
| TP7, TP9 | test points | FR_24V, FR_GATE |

### 5.2 Window and heat

- **Over-voltage window, k = 25.30:**
  - Trip **29.37 / 31.62 / 33.87 V**; release **26.80 / 28.92 / 31.05 V** (min/typ/max).
  - The 24 V supply at +10 % (26.4 V; tolerance not stated) is 2.97 V under the lowest trip point.
  - After a plug-in spike it releases, since 26.4 V is under the lowest release point of 26.80 V. The margin is only 0.4 V with ±10 %, and 1.6 V with a more typical ±5 % [to check: the supply's label].
  - This cut-off only matters for a 36 V or 48 V supply, which none of the owner's supplies is. F3 and F4 are rated 30 V, so supplies above 30 V are out of scope.
- **12 V or 9 V pushed into FRIDGE IN:** below the trip point, so it passes. The 24 V strip just stays dark or dim, which is harmless. If J3's size lets the 10 A supply in, F3 protects the copper against a fault (trips at 3.7 A within seconds).
- **Heat at 1 A:**
  - Q6, Q7, Q8 conduction: 1² x 1.65 mΩ x 1.1 = 1.8 mW each.
  - Q8 switching at 25 kHz: ½ x 26.4 x 1 x 121 ns x 25 kHz = 40 mW, so Tj ≈ 50 + 62 x 0.042 = 53 °C.
  - D8: under 50 mW.
  - F3 at 1 A: 1 x 0.11 Ω (R1max) = 0.11 W.
- **Copper:** at least 1.5 mm at 1 oz (2.5 A with a 20 °C rise needs 0.70 mm).

### 5.3 Why F4 and where D8 connects

- J12 takes no barrel plug, so a supply can reach FRIDGE OUT only on bare wires.
- If the 12 V 10 A supply is wired in reversed, D8 conducts its full 13.5 A. With D8's cathode on FR_24V (upstream of F4), that current also passes through F4. F4 trips in at most about 8.7 x (9.25 / 13.5)² = 4.1 s (scaled from the 8.7 s at 9.25 A figure), and D8 carries about 10 W until then [sim: D8 junction].
- If D8's cathode were on FR_OUT_P instead, F4 would be bypassed.
- In normal use, F4 carries the strip current (1 A, 0.1 W) and also sits in the freewheel loop. It holds 1.26 A at 60 °C.

---

## 6. Dimming frequency: 25 kHz [pick, sim]

Timer4 runs D6 (OC4A) and D7 (OC4B) together: fast PWM, ICR4 = TOP = **639**, prescaler 1, so 16 MHz / 640 = **25.0 kHz**, with 640 steps [fact, FACTS §5].

| Reason | 1 kHz | 4 kHz | 25 kHz |
|---|---|---|---|
| Q5 heat at 8 A, 50 °C air, no heatsink (4.5) | 57.8 °C | 59.1 °C | 67.7 °C |
| D4 average current with a 5 µH lead | 13 mA | 51 mA | 0.32 A |
| Audible through the shared ground | In the audio band. The star ground stops conduction, but magnetic pick-up from the 8 A UV lead into speaker wiring run beside it is possible. An earlier rough estimate for a speaker pair alongside the UV lead was about 33–39 dB SPL at 2–4 kHz (not stated; [sim]). B.5 measured 43–58 dB at 1 kHz through a shared supply, a path B.6 no longer has. | same as 1 kHz | Above hearing by every path |
| Supply-cable ripple (3000 µF bulk) | 2.91 A rms | 1.06 A rms; 4 kHz is also just above the 2.9 kHz cable resonance | 0.14 A rms |
| Bulk capacitor ripple | 2.85 A rms | 3.96 A rms | 3.99 A rms (51 % of rating) |
| Camera: leftover flicker in a 1/60 s exposure, about 1 / (f x t) | 6 % | 1.5 % | 0.24 % |
| Camera: rolling-shutter bands at short exposures | coarse bands | fine bands | finer than a few sensor rows |
| Fade smoothness at the bottom: first step | 0.006 % | 0.025 % | 0.156 % |

**Pick 25 kHz.**
- With the CSD18536KCS, heat no longer argues for a low frequency. The plan's reason for 1–4 kHz ("cuts the UV switch's heat a lot") came from a 25 mΩ-class switch. Here 25 kHz costs 0.17 W more in Q5 and 0.18 W more in D4, at most +10 °C.
- 25 kHz is the only candidate that is inaudible by every coupling path. It barely loads the supply cable. It is the best for visitors' phone cameras.
- 4 kHz sits next to the cable resonance.
- **Cost:** a coarser fade at the bottom.
  - One step is 62.5 ns. That is about the same as Q5's switching edges (49 + 72 ns), so the first two or three steps give partly-formed pulses. B.5 found "duty 1 stays dark".
  - The code may dither the bottom steps (alternate between neighbouring duties from one 1 ms tick to the next), or start a fade at duty 3.
- **The plan said "the simulation picks the frequency".** This is a pick for the simulation to confirm or overturn. Section 14.3 O1 asks the owner to accept 25 kHz.

**What the simulation must confirm [sim]:**
1. Q3, Q4 and Q5 junction temperatures at 8 A and 13.5 A, and D4's, with no heatsink in 50 °C and 60 °C air, across the whole duty range.
2. Ripple current in each of C15–C17 against the Panasonic rating corrected for frequency.
3. Coupling into the speaker band:
   - the ground voltage across NT1 between GND and PGND_UV;
   - the +5V_SFX ripple when the UV is fading;
   - magnetic pick-up between a UV lead and a speaker pair over 0.5 m, at 1, 4 and 25 kHz.
4. Drain overshoot of Q5 and Q8 under 40 V (two-thirds of 60 V), including lead inductance up to 5 µH.
5. Ringing at OV_UV and OV_FR under PWM against the trip points, so there are no nuisance trips.
6. Low-duty linearity: the duty at which light output starts, and steps more than half a step off a straight line.
7. Inrush at the first plug-in for all three inputs, against 1 A, and the uncontrolled re-plug case (about 10 A for 4 ms on UV). Whether the gates stay at SRC during a reversed hot-plug depends on the LM74502's internals, so it is a bench check (14.2), not a simulation item.
8. The fridge strip at 25 kHz, in case it has constant-current chips inside [to check on the bench].

---

## 7. Sound board (U2, Adafruit 2217 Audio FX + 2x2 W amp, 16 MB)

### 7.1 Mounting

- [pick] Two 1x14 female headers (2.54 mm pitch), 20.32 mm apart [fact], plus four M2.5 standoffs at its 2.5 mm holes, which sit on a 46.48 x 18.54 mm rectangle [fact] (holes H5–H8).
- The board sits over the Mega, as far as possible from the UV section.
- Its R+/R− terminal block (3.5 mm) is fitted. Two short wires run from R+ and R− to J10. L−/L+ are left empty.

### 7.2 Header pins

| Sound board pin | Net |
|---|---|
| Vin | +5V_SFX |
| Gnd (top row pins 2, 11, 14; bottom row last pin) | GND |
| TX | SFX_TX_3V3 (to U6 pin 2) |
| RX | SFX_RX (Mega D18 TX1, direct. The board's own 1N4148 and 100k shift it [fact]. Mega HIGH reverse-biases that diode; LOW gives about 0.45 V at the VS1000, under 0.99 V) |
| UG | SFX_UG_3V3 |
| Vol+ | SFX_VOLUP_3V3 |
| Vol− | SFX_VOLDN_3V3 |
| Rst | SFX_RST_3V3 |
| 0, 1, 2 | SFX_T0_3V3, SFX_T1_3V3, SFX_T2_3V3 |
| Act | SFX_ACT_3V3 (to U6 pin 5) |
| BUS, PB, CS, R, L (line outputs), 3 to 10 | NC. Pins 9 and 10 "require more current to trigger" [fact] and are not used. |

| Ref | Part | Connections |
|---|---|---|
| JP1 | 2-pad solder jumper, **OPEN** by default [pick] | SFX_UG_3V3 to GND. If bridged, the board always starts in UART mode, whatever the code does |

### 7.3 "Pull low only" lines: one 1N4148 per line, cathode at the Mega [pick]

| Ref | Part | Anode (sound board side) | Cathode (Mega side, PINS.md net) |
|---|---|---|---|
| D9 | 1N4148 | SFX_RST_3V3 | SFX_RST (D27) |
| D10 | 1N4148 | SFX_UG_3V3 | SFX_UG (D28) |
| D11 | 1N4148 | SFX_VOLUP_3V3 | SFX_VOLUP (D29) |
| D12 | 1N4148 | SFX_VOLDN_3V3 | SFX_VOLDN (D30) |
| D13 | 1N4148 | SFX_T0_3V3 | SFX_T0 (D31) |
| D14 | 1N4148 | SFX_T1_3V3 | SFX_T1 (D32) |
| D15 | 1N4148 | SFX_T2_3V3 | SFX_T2 (D33) |

**When a wrong sketch drives the pin HIGH (5 V):**
- The diode sees 5 − 3.3 = 1.7 V reverse and blocks.
- The only current is diode leakage, which adds to the board's 100k pull-up: ΔV = I_R x 100k.
- The pin must stay at or below IOVDD + 0.3 V, which requires **I_R ≤ 3 µA**.
- 1N4148 leakage is at most 25 nA at 20 V and 25 °C, and at most 50 µA at 150 °C [fact]. Taking the same doubling every 11.4 °C as between those two points, it is at most 0.21 µA at 60 °C and 0.96 µA at 85 °C.
- That gives ΔV ≤ 0.1 V, so the pin stays at 3.4 V or less, under 3.6 V (**3x margin on the leakage**).
- A BAT85 was rejected: Schottky leakage is µA-class when warm.

**When the Mega drives the pin LOW (it still reads low):**
- The diode carries 3.3 V / 100k = 33 µA.
- At the sound board: LOW = Mega VOL (about 0 at 33 µA; 0.9 V at 20 mA [fact]) + 1N4148 VF at 33 µA.
- That VF is about 0.44 V typical at 25 °C (Vishay Fig. 2: 0.43 V at 28 µA) [fact]. At 0 °C, with about −2 mV/°C, it is 0.49 V. No maximum is stated at this current, so 0.15 V is added: **0.64 V or less**.
- The VS1000 reads LOW below 0.3 x IOVDD = 0.99 V [fact] (VIL, and the xRESET Schmitt level). **Margin 0.35 V.**

**Other states:**
- Mega pin as INPUT without pull-up: the line floats high on the board's own pull-up. That is idle.
- Sound board unpowered, Mega HIGH: the diode is reverse-biased, so nothing back-powers the board.

### 7.4 TX and ACT into the Mega: buffered (U6) [pick]

| Ref | Part | Connections |
|---|---|---|
| U6 | TI SN74AHCT125N (DIP-14, in a socket): input high at 2.0 V min, output high at least 3.8 V at −8 mA, II ±1 µA at 5.5 V **even with VCC = 0** [fact] | 14 VCC = +5V_MEGA; 7 GND = GND; 1, 4, 10, 13 (all OE) = GND; 2 (1A) = SFX_TX_3V3; 3 (1Y) = SFX_TX_B; 5 (2A) = SFX_ACT_3V3; 6 (2Y) = SFX_ACT_B; 9 (3A), 12 (4A) = GND; 8 (3Y), 11 (4Y) = NC |
| C27 | 100 nF 50 V, at U6 | +5V_MEGA to GND |
| R27 | 470k (holds the input if the sound board is unplugged) | SFX_TX_3V3 to GND |
| R28 | 470k | SFX_ACT_3V3 to GND |
| R29 | 1k | SFX_TX_B to SFX_TX (Mega D19 RX1) |
| R30 | 1k | SFX_ACT_B to SFX_ACT (Mega A0) |

**Why buffer:**
- The VS1000's guaranteed output high is only 0.7 x IOVDD = 2.31 V (at −1 mA) [fact]. The Mega needs 0.6 x VCC = 3.0 V [fact]. A direct wire works only on typical parts.
- The AHCT reads HIGH from 2.0 V, so even the worst-case 2.31 V clears it. In practice the load is only 7 µA, so the line sits near 3.3 V.
- A sketch that wrongly makes D19 or A0 an OUTPUT now meets a 5 V buffer through 1k (at most 5 mA), never a 3.3 V sound board pin.
- U6 is on +5V_MEGA, so the Mega always sees a defined level. With SETUP off, the sound board is unpowered, U6 outputs LOW, and D19 sees a UART break; the code ignores it (VIN_SENSE, section 9.1).

**The value of R27 and R28 (470k):**
- **Undriven ACT.** R28 forms a divider with the board's 100k pull-up. If ACT were ever undriven it would sit at 3.3 x 470 / 570 = 2.72 V: HIGH, "not playing", 0.72 V above VIH.
  - With 220k it would be 2.27 V, only 0.27 V above VIH.
  - ACT being actively driven is derived, not stated: it drives the board's LED through 470 Ω.
- **Sound board unplugged.** AHCT input leakage of up to 1 µA [fact] x 470k = 0.47 V, under VIL 0.8 V. With 1M it could reach 1 V, which is undefined.
- **Board fitted but unpowered:** the input is 0 V.
- **Load on the VS1000 TX:** 3.3 V / 470k = 7 µA.

### 7.5 Speaker

| Ref | Part | Connections |
|---|---|---|
| J10 | Screw terminal 2-pin 5.08 mm, "FROM AMP" | 1 = SPK_P (from the 2217's R+), 2 = SPK_N (from R−) |
| J11 | Pluggable terminal block 2-pin 3.81 mm, "SPEAKER" | 1 = SPK_P, 2 = SPK_N |

- The speaker is a Dayton PC105-8, 8 Ω [fact, plan], on **one channel only (R)**.
- The output is bridged (BTL): **never parallel R and L, and never connect SPK_P or SPK_N to GND** [fact].
- SPK_P and SPK_N touch only J10 and J11.
- Power available: 1.35 W into 8 Ω at 1 % THD [fact]. Loudness is limited by the volume cap in the code (plan).

---

## 8. Buttons (5 V Mega, with 12 V and 24 V nearby)

| Ref | Part | Connections |
|---|---|---|
| J4 | Pluggable terminal block 4-pin 3.81 mm, "BUTTON" (B.5 pin order) | 1 = +5V, 2 = LIGHT_DATA, 3 = GND, 4 = BTN_EXT |
| R31 | 10k (pull-up, connector side) | BTN_EXT to +5V_MEGA |
| R32 | **4.7k** series | BTN_EXT to BTN_IN (Mega D2) |
| C28 | 100 nF 50 V | BTN_IN to GND |
| D5 | BAT85 small-signal Schottky (clamp) | anode = BTN_IN, cathode = +5V_MEGA |
| J8 | JST-XH 2-pin, "STAFF BTN" | 1 = STAFF_EXT, 2 = GND |
| SW1 | 6 mm tactile, staff button on the board | STAFF_EXT to GND |
| R33 | 10k | STAFF_EXT to +5V_MEGA |
| R34 | 4.7k | STAFF_EXT to STAFF_BTN (Mega D3) |
| C29 | 100 nF 50 V | STAFF_BTN to GND |
| D6 | BAT85 | anode = STAFF_BTN, cathode = +5V_MEGA |
| SW3 | 6 mm tactile, "VOL+", on the board under the lid | VOL_UP (Mega D25) to GND |
| R35 | 10k | VOL_UP to +5V_MEGA |
| C30 | 100 nF 50 V | VOL_UP to GND |
| SW4 | 6 mm tactile, "VOL−" | VOL_DN (Mega D26) to GND |
| R36 | 10k | VOL_DN to +5V_MEGA |
| C31 | 100 nF 50 V | VOL_DN to GND |
| SW2 | DIP switch, 4 positions | position n: DIPn (D35, D36, D37, D38) to GND. The Mega's internal pull-ups are used [fact, PINS.md] |

**Why these values:**
- **Reading LOW.** Pressing a button pulls the pin to 0 V through 4.7k. The BAT85's warm leakage (2 µA max at 25 V and 25 °C [fact]; up to 20 µA assumed when warm, not stated) gives 4.7k x 20 µA = 0.09 V, far under the Mega's VIL of 0.3 x 5 = 1.5 V [fact].
- **Filter.** 4.7k x 100 nF = 0.47 ms. The code also debounces for 40 ms.
- **24 V touching BTN_EXT or STAFF_EXT** (a slipped wire, or the fridge supply):
  - R32 carries (24 − 5.36) / 4.7k = **4.0 mA** into D5. BAT85 VF is 0.32–0.40 V at 1–10 mA [fact], so the pin is held at **VCC + 0.36 V, under VCC + 0.5 V** [fact, ATmega absolute maximum].
  - R31 carries (24 − 5) / 10k = 1.9 mA, so 5.9 mA in total flows into +5V_MEGA. The Mega's own load of about 0.1 A absorbs it and the rail does not rise.
  - R31 dissipates 36 mW and R32 74 mW, both within 0.25 W.
- **12 V on those wires:** 1.4 mA. Harmless.
- **Negative voltages:** none exist on the board. All three supplies' minus wires are joined, and the switched minus outputs (UV_SW, FR_SW) sit between 0 V and the rail. So there is one clamp diode per input, as in B.5.
- **On-board buttons (VOL+, VOL−, DIP):** no cable, so no series resistor or clamp is needed.
- **24 V on J4 pin 1 or 2** (the ring's +5V or data): **not protected.** It would destroy ring 3, U4 channel 3 and other loads on +5V. This is avoided physically:
  - The only 24 V that leaves the case is the FRIDGE OUT lead, on its own connector type.
  - The button cable runs separately.
  - Rule for the case and wiring step: J4, J5 and J6 cables are never bundled with the fridge lead.

### 8.1 Rings and the button light (ring 3)

| Ref | Part | Connections |
|---|---|---|
| U4 | TI SN74AHCT125N (DIP-14, in a socket) | 14 VCC = **+5V**; 7 GND; 1, 4, 10, 13 (OE) = GND; 2 (1A) = RING1_DATA (D22); 3 (1Y) = RING1_BUF; 5 (2A) = RING2_DATA (D23); 6 (2Y) = RING2_BUF; 9 (3A) = RING3_DATA (D24); 8 (3Y) = RING3_BUF; 12 (4A) = GND; 11 (4Y) = NC |
| C26 | 100 nF 50 V, at U4 | +5V to GND |
| R21, R22, R23 | 10k pull-downs (rings idle while the Mega resets) | RING1_DATA, RING2_DATA, RING3_DATA to GND |
| R24 | 330 Ω (series resistor at the cable's source) | RING1_BUF to RING1_OUT |
| R25 | 330 Ω | RING2_BUF to RING2_OUT |
| R26 | 330 Ω | RING3_BUF to LIGHT_DATA |
| J5 | Pluggable terminal block 3-pin 3.81 mm, "RING 1 OUTSIDE" | 1 = +5V, 2 = RING1_OUT, 3 = GND |
| J6 | Pluggable terminal block 3-pin 3.81 mm, "RING 2 INSIDE" | 1 = +5V, 2 = RING2_OUT, 3 = GND |

- **Data levels:** U4 output high is at least 3.8 V at −8 mA (VCC 4.5 V) [fact]. It is close to VCC at the WS2812B's ±1 µA input load. The WS2812B reads HIGH from 0.7 x VDD, which is 3.64 V at 5.2 V [fact, ws2812b.txt].
- **Edge speed:** 330 Ω x (cable about 200 pF + 15 pF) gives τ = 71 ns, against WS2812B bit times of 0.4–0.8 µs.
- **Ring 3** (plan question Q2: keep or drop) stays wired. If it is dropped, J4 pins 1 and 2 are simply left empty.

---

## 9. Mega headers, J9 spare header, LEDs, test points, mounting

### 9.1 The shield's male headers (Mega coordinates from FACTS §5) [fact for positions; pick for which pins are fitted]

| Ref | Header | Pins to nets |
|---|---|---|
| J13 | 1x10 at y 50.80, x 18.80 → 41.66 | SCL, SDA, AREF, D13–D8 = NC (SDA/SCL are taken from D20/D21 instead); GND = GND |
| J14 | 1x8 at y 50.80, x 45.72 → 63.50 (D7…D0) | D7 = FRIDGE_PWM; D6 = UV_PWM; D3 = STAFF_BTN; D2 = BTN_IN; D5, D4, D1, D0 = NC |
| J15 | 1x8 at y 50.80, x 68.58 → 86.36 (D14…D21) | D16 = SPARE_D16; D17 = SPARE_D17; D18 = SFX_RX; D19 = SFX_TX; D20 = SPARE_D20; D21 = SPARE_D21; D14, D15 = NC |
| J16 | 1x8 at y 2.54, x 27.94 → 45.72 | NC, IOREF NC, RESET NC, 3V3 NC, 5V = +5V_MEGA, GND, GND, VIN = VIN_MEGA |
| J17 | 1x8 at y 2.54, x 50.80 → 68.58 (A0–A7) | A0 = SFX_ACT; A1 = VIN_SENSE (**pin-map request 1**; if refused, NC and R3/R4/C10 not fitted); A2 = SPARE_A2; A3–A7 = NC |
| J18 | 1x8 at y 2.54, x 73.66 → 91.44 (A8–A15) | all NC; fitted only to hold the board mechanically [pick] |
| J19 | 2x18 at x 93.98 (even pins) / 96.52 (odd pins), y 50.80 → 7.62 | row y 50.80 (5V pair) = +5V_MEGA; D22 = RING1_DATA; D23 = RING2_DATA; D24 = RING3_DATA; D25 = VOL_UP; D26 = VOL_DN; D27 = SFX_RST; D28 = SFX_UG; D29 = SFX_VOLUP; D30 = SFX_VOLDN; D31 = SFX_T0; D32 = SFX_T1; D33 = SFX_T2; D34 = NC; D35–D38 = DIP1–DIP4; D44 = SPARE_D44; D45 = SPARE_D45; D39–D43 and D46–D53 = NC; row y 7.62 (GND pair) = GND. Dn is in row y = 50.80 − 2.54 x (1 + floor((n − 22) / 2)), on the x 93.98 column for even n and x 96.52 for odd n |

| Ref | Part | Connections |
|---|---|---|
| R3 | 100k 1 % | VIN_PROT to VIN_SENSE |
| R4 | 22k 1 % | VIN_SENSE to GND |
| C10 | 100 nF 50 V (holds the ADC input still; the source is 18k) | VIN_SENSE to GND |

**VIN_SENSE** = VIN_PROT x 22 / 122:
- 9 V adapter: 1.49–1.70 V.
- 12 V adapter: 2.21 V.
- Slow-ramp maximum: 14.72 x 0.18 = 2.65 V, under 5 V.
- The code can then tell three things apart:
  - SETUP present (the rings and sound board have power);
  - USB only (0 V);
  - a 12 V adapter in SETUP (over 2.0 V), which it can flag with LED blinks [pick].

### 9.2 J9 spare header (1x10, 2.54 mm, not fitted) [pick]

| Pin | Net |
|---|---|
| 1 | +5V_MEGA |
| 2 | GND |
| 3 | SPARE_D20 (SDA) |
| 4 | SPARE_D21 (SCL) |
| 5 | SPARE_D16 (TX2) |
| 6 | SPARE_D17 (RX2) |
| 7 | SPARE_D44 (Timer5 PWM) |
| 8 | SPARE_D45 (Timer5 PWM) |
| 9 | SPARE_A2 |
| 10 | GND |

D44 and D45 are both in row 13 of the J19 2x18 header (y 20.32): D44 on the x 93.98 column, D45 on the x 96.52 column.

D50–D53 (SPI) and the sound board lines are kept apart, as PINS.md requires.

### 9.3 LEDs, test points, holes

- **LEDs:**
  - LED1 "5V" (section 3).
  - LED2 "UV PWR" and LED3 "FRIDGE PWR" [pick, optional; they show inside the case only].
- **Test points:** TP1 VIN_PROT, TP2 VIN_MEGA, TP3 +5V, TP4 +5V_SFX, TP5 +5V_MEGA, TP6 UV_12V, TP7 FR_24V, TP8 UV_GATE, TP9 FR_GATE, TP10 GND, TP11 UV_SW.
- **Holes:**
  - H1–H4: board to case, M3, near the corners. They also hold up the overhang.
  - H5–H8: sound board standoffs, M2.5, on a 46.48 x 18.54 mm rectangle.
  - H9–H12: to the Mega's holes at (66.04, 7.62), (66.04, 35.56), (90.17, 50.80) and (96.52, 2.54) [fact], with M3 standoffs. Their length equals the header stack: about 11 mm (8.5 mm female header plus about 2.5 mm male-header plastic) [to check on the bench].
  - The Mega's holes at (13.97, 2.54) and (15.24, 50.80) are not used, because our board's edge is too close (section 10).

---

## 10. Mechanical (concept only; the layout step decides)

- **Stack.** The board plugs onto the Mega through J13–J19 at the FACTS §5 positions. These agree with Arduino's drawing to about 0.3 mm [fact].
  - Confirm on one ELEGOO board with calipers [to check on the bench, plan check 3].
- **USB-B and DC jack.**
  - **Our board's left edge is at Mega x = 12.5 mm** [pick].
  - The USB-B (x −6 to +10) and the DC jack (x −3 to +11) [fact] then lie entirely outside our outline, so their height does not matter. The forum figure is about 11 mm and the real height is to be measured.
  - Clearance to the nearest pads: J13 starts at x 18.80, giving 5.4 mm of board edge to the pad.
  - The case gives an opening for the USB-B on the left wall (code uploads).
  - The Mega's DC jack gets **no opening**. Covering it is how the "supply in the Mega's own jack" row is handled (section 11).
- **The Mega's two ICSP 2x3 headers** (one by the ATmega2560, one by the 16U2): pin tops are about 2.5 mm below our board's underside (not stated).
  - Through-hole leads over them are clipped to 1.5 mm or less, and no bottom-side parts go there.
  - Their positions are [to check on the bench].
- **Size.** About 150 x 100 mm [pick, like B.5]. It overhangs the Mega to the right (and beyond y 0 and y 53.3 as the layout needs). The overhang rests on case posts at H1–H4.
- **Placement concept:**
  - All five power connectors along one long edge, in this order: J1 SETUP IN, J2 UV IN, J7 UV OUT, J3 FRIDGE IN, J12 FRIDGE OUT. Each has a printed label, and the case has pressed-in labels (step 3).
  - The UV section (J2, XF2, Q3, Q4, Q5, D4, C15–C18, J7) sits together at the right-hand overhang, away from the sound board. The FETs are lined up along the edge, with 5 mm clear for an optional clip-on, and the case has vents above them.
  - The fridge section sits beside the UV section. The SETUP section (J1, U8, U3, U5) is near the Mega's power header.
  - The sound board is over the Mega's left half. J10 and J11 are next to it. J4, J5, J6 and J8 are on the opposite long edge from the power jacks.
  - SW3, SW4 (VOL±) and SW2 (DIP) sit under the lid, reachable.
- **Tall parts:** C15–C17 are 20 mm tall and the TO-220s about 20 mm with their tabs. The case height must allow at least 25 mm above our board.

---

## 11. Mis-plug matrix

**Supplies:**
- **S9:** 9 V 2 A, Mean Well GST18A09-P1J, 5.5 x 2.1 mm plug [fact].
- **S12:** Waveform 12 V 10 A, 5.5 x 2.1 mm per its datasheet [to check by photo], limit 13.5 A.
- **S24:** fridge supply, 24 V 1 A, **plug unknown**, current limit not stated (about 1.5 A assumed).

**Polarity:** all three are taken as centre-positive [to check from the labels]. So a "reversed" row needs a centre-negative supply, a reversing adapter, or bare wires. It is still answered.

**Plug-size impossibilities:**
- S9 and S12 cannot enter J7 UV OUT: a 2.1 mm hole cannot go over a 2.5 mm pin.
- No barrel plug enters J12.
- S24 enters J1 or J2 only if its plug is 5.5 mm.

| # | Supply → socket | Possible? | What happens | Why harmless (part) | Number |
|---|---|---|---|---|---|
| 1 | S9 → J1 SETUP | normal | runs | | VIN_PROT ≥ 8.28 V |
| 2 | S9 reversed → J1 | adapter or wiring only | U8 off; Q2's body diode blocks | Q2, U8 (VS rated to −65 V) | leakage ≤ 150 µA |
| 3 | S12 → J1 | **yes** (same 2.1 plug) | normally passes, and the Mega runs from 11.9 V. After a rare transient trip, a low-threshold unit may stay off (release can be as low as 11.65 V). Both outcomes are harmless | under the 12 V maximum; U8 trip ≥ 12.77 V | Mega regulator 126 °C at 50 °C air, 0.1 A: runs but **not for continuous use**. Option O3 removes this row |
| 4 | S12 reversed → J1 | adapter only | blocked | Q2 | |
| 5 | S24 → J1 | if its plug is 5.5 | U8 never turns on (over-voltage) | U8 trip ≤ 14.72 V; D1 off below 31.1 V; Q1 rated 60 V | |
| 6 | S24 reversed → J1 | adapter only | blocked | Q2 | VS −26.4 V within the −65 V rating |
| 7 | S12 → J2 UV IN | normal | | | |
| 8 | S12 reversed → J2 | adapter only | blocked | Q4, U9 | |
| 9 | S9 → J2 | yes | 9 V on the UV strip: dark or very dim | UV LEDs need about 3 x 3.3 V per segment (not stated) | ≤ 9.45 V |
| 10 | S9 reversed → J2 | adapter only | blocked | Q4 | |
| 11 | S24 → J2 | if its plug is 5.5 | U9 never turns on; **the 12 V strip never sees 24 V** | U9 trip ≤ 16.46 V | ≥ 5.1 V margin to 21.6 V |
| 12 | S24 reversed → J2 | adapter only | blocked | Q4 | |
| 13 | S24 → J3 FRIDGE IN | normal | | | trip ≥ 29.37 V |
| 14 | S24 reversed → J3 | adapter or wires | blocked | Q7, U10 | |
| 15 | S9 → J3 | only if J3 is 5.5 x 2.1 | 9 V on a 24 V strip: dark | | |
| 16 | S12 → J3 | only if J3 is 5.5 x 2.1 | 12 V: strip dark or dim | F3 protects the copper against faults | F3 trips at 3.7 A |
| 17 | S9 or S12 reversed → J3 | adapter only | blocked | Q7 | |
| 18 | S9 or S12 → J7 UV OUT | **impossible, if both plugs really are 2.1 mm** (S9 [fact]; S12 [to check by photo]) | If S12's plug turns out to be 2.5 mm and it enters J7: the right way round, C15–C17 charge to about 11.5 V through Q5's body diode, which is harmless (as row 19). Reversed (needs centre-negative): D4 (5 A) sits straight across a 13.5 A supply until the supply shuts off. **Not shown harmless**, which is why J7 changes to a terminal block in that case (14.1) | 2.1 mm plug hole against a 2.5 mm pin | |
| 19 | S24 → J7 | only if its plug is 5.5 x 2.5 | 24 V across UV_12V and UV_SW. C15–C17 charge through Q5's body diode to 23.3 V. The UV strip is not connected (the socket is occupied). If S12 is also in J2, U9 sees its input pushed up through the FETs and trips | C15–C17 rated 35 V; R11 sized for 24 V; Q4's body diode blocks back to J2 | 23.3 V < 35 V. R11: 100 mW of 250 mW |
| 20 | S24 reversed → J7 | needs a centre-negative 2.5 mm supply | D4 conducts S24's limited current | D4 is 5 A | about 1.5 A x 0.5 V = 0.75 W |
| 21 | S24 → J12 FRIDGE OUT (bare wires) | wires only | FR_24V charged to 24 V | C22 50 V; Q7's body diode blocks | |
| 22 | S24 reversed → J12 (wires) | wires only | D8 and F4 carry S24's limit | D8 5 A | about 0.75 W |
| 23 | S12 → J12 (wires) | wires only | 12 V on FR_24V | | |
| 24 | S12 reversed → J12 (wires) | wires only | D8 carries 13.5 A until F4 trips (D8's cathode is upstream of F4) | F4, D8 surge rating 150 A | F4 trips in ≤ about 4 s; D8 at about 10 W for that time [sim] |
| 25 | S9 either way → J12 (wires) | wires only | as rows 21–22 at 9 V and 2.2–3 A | D8 | ≤ 2 W |
| 26 | S9 → the Mega's own DC jack | covered by the case | the Mega runs from its jack (through M7); VIN_MEGA ≈ 8.3 V | **D7** blocks back-feed into VIN_PROT, so U7, U3 and U5 are not fed | |
| 27 | S12 → the Mega's jack | covered by the case | the Mega runs; its regulator is hot: (11.3 − 5) x 0.1 x 110 = +69 °C | D7 | |
| 28 | S24 → the Mega's jack | **covered by the case (no opening)** | the Mega's regulator (15 V absolute) is destroyed. Our board is safe | D7 blocks: 23.3 − 8.3 = 15 V reverse against 40 V | owner accepts "covered by the case" |
| 29 | Any reversed → the Mega's jack | covered | M7 on the Mega blocks [fact] | | |
| 30 | The UV lead's 2.5 mm plug pushed into J1 or J2 | yes, a loose fit | no source on the lead, so nothing happens | | |

**Two supplies at once** (reported, not required): S24 in J7 with S12 in J2.
- U9 conducts in both directions while on, so S24 lifts UV_IN.
- The OV trip opens within 1 µs. Q4's body diode then blocks.
- VCAP stays charged, so U9 turns back on within microseconds (5–10 µs [fact]) once UV_IN falls below the release point. The board hiccups at a rate set by the two supplies' output capacitors.
- S12's output sees at most about 14.3–16.5 V in short bursts, limited by S24's current of about 1.5 A [sim].

**Row 31 (lead in the wrong socket).** The UV lead's 2.1 mm strip end is pushed into J1 while its 2.5 mm end is in J7, with S12 in J2.
- UV_12V then feeds VIN_SETUP, so this is row 3 again: the board runs from 12 V.
- The board's return current (about 1.4 A) goes from GND to PGND_UV through NT1 (or through J1's sleeve, the lead and Q5 when Q5 is on).
- **NT1 and NT2 are therefore sized for 2 A**: at least 1 mm of 2 oz copper.
- Harmless, as row 3.

---

## 12. Partial power

| State | What the board does | Why |
|---|---|---|
| **Mega off (SETUP off), light supplies on** | Both lights off. UV_12V and FR_24V are live, and LED2 and LED3 glow | U7 has VDD = 0. R10 and R15 hold the gates at 0 V. Drain-to-gate coupling at plug-in: the rails ramp under the dv/dt control (0.27 V/ms for UV), so Crss 39–51 pF x dV/dt is about 15 nA into 10k, which is nothing. Even a hard step gives VGS = 24 x Crss/(Crss + Cgs) = 24 x 51 / 8790 = 0.14 V |
| **SETUP on, Mega in reset or bootloader** | Lights off; rings idle; sound board idle | R18 and R20 (plus U7's internal 120k) hold INA and INB low. R21–R23 hold the ring buffer inputs low. Mega pins are inputs, so the pull-low diodes stay off |
| **USB only (SETUP off)** | The Mega runs from USB (500 mA polyfuse [fact]). Buttons, VOL± and DIP work. No sound, no rings, no lights | +5V, +5V_SFX and VIN_PROT are all 0 V (the OKIs are fed only from VIN_PROT) |
| USB only: back-powering through data lines | **None** | RING*_DATA HIGH goes into U4, which is unpowered: II ≤ 1 µA at 5.5 V with VCC = 0 [fact]. Nothing reaches the ring or its supply. U4's unpowered output drives nothing into R24–R26 |
| USB only: why not series resistors alone | | Without a buffer, a resistor from the Mega would have to be under about 1k to carry 800 kHz data over 2 m (τ = R x 215 pF < 0.2 µs). It would then push (5 − 0.6) / 1k ≈ 4.4 mA into each ring's input clamp and partly power the ring. No single value does both jobs, so U4 does it |
| USB only: sound board lines | No back-power | D18 HIGH reverse-biases the 2217's own RX diode. Mega HIGH on D27–D33 reverse-biases D9–D15. U6 (on +5V_MEGA) sees 0 V inputs held by R27 and R28, and outputs LOW |
| USB only: lights | Off | U7 has no VDD; gates pulled down |
| USB only: VIN_SENSE | 0 V | The code knows there is no SETUP power |
| **SETUP alone** | The show runs with dark UV and fridge (their rails are dead) | |
| **UV supply alone** | UV_12V is live (LED2). Nothing else is powered. Strip off | Q5 off (R10). The only current is Q5's IDSS of 1 µA max [fact] |
| **Fridge supply alone** | FR_24V is live (LED3). Strip off | Q8 off (R15) |
| **SETUP and USB** | The Mega takes VIN (VIN_MEGA ≥ 7.93 V > 6.6 V), so USB power is disconnected [fact; to check on the ELEGOO board, plan check 3] | |

---

## 13. Limits the later tests must hold the design to

| Item | Limit | Source |
|---|---|---|
| SETUP cut-off | trip 12.77–14.72 V, release ≥ 11.65 V. Must pass 9.45 V (and the adapter's own 12.6 V clamp); must block ≥ 21.6 V; VIN_MEGA ≤ 15 V in every row | 2.2 |
| UV cut-off | trip 14.28–16.46 V, release ≥ 13.03 V. Must pass 12.24 V plus 0.15 V load dump; must block ≥ 21.6 V; UV_12V ≤ 16.5 V in every row | 4.2 |
| FRIDGE cut-off | trip 29.37–33.87 V, release ≥ 26.80 V. Must pass 26.4 V | 5.2 |
| LM74502 | VS −65 to 65 V; GATE − SRC ≤ 15 V; OV and EN ≥ −0.3 V (or ≥ VS when VS ≤ 0); OV off within 1 µs | [fact] LM74502 table 6.1 |
| Inrush at plug-in | **On the first plug-in after at least 10 s off:** SETUP ≤ 1 A, UV ≤ 1.5 A, FRIDGE ≤ 1 A. On a re-plug within about 10 s, the dv/dt capacitor is still charged (UV: R39 x C14 = 10M x 220 nF = 2.2 s) and the ramp is set only by the FET gate capacitance: 60 µA / (2 x 8.8 nF) = 3.4 V/ms, so about 3000 µF x 3.4 V/ms ≈ 10 A for about 4 ms on UV. That is under the supply's 13.5 A limit [sim]. After an over-voltage trip the rail stays charged, so there is no inrush | 2.1, 4.2, 5.1 [sim] |
| Gates during a reversed hot-plug | stay at SRC (FETs off) | depends on the LM74502's internals: [to check on the bench] (14.2) |
| VIN_PROT | ≥ 7.0 V at 1.75 A from an 8.55 V adapter (OKI minimum) | 2.3 |
| VIN_MEGA | 7.0–12 V in normal use (≥ 6.6 V for the USB switch-over); ≤ 15 V absolute | FACTS §5 |
| +5V, +5V_SFX | 4.8–5.2 V; ≤ 1.5 A each (worst 1.263 A and 1.0 A); output capacitance within Murata's limit (ESR ≥ 0.01 Ω, ≤ 3300 µF) | 3 |
| +5V_MEGA load from our board | ≤ 10 mA (worst 7.4 mA) | 3.4 |
| Mega I/O pin | −0.5 to VCC + 0.5 V; ≤ 40 mA DC; reads LOW ≤ 0.3 VCC, HIGH ≥ 0.6 VCC; leakage ≤ 1 µA; pull-up 20–50k | [fact] ATmega2560 §31 |
| Button clamp | pin ≤ VCC + 0.4 V with 24 V on the wire; clamp current ≤ 5 mA | 8 |
| Sound board pins | ≤ 3.6 V (IOVDD + 0.3) whatever the Mega does; LOW ≤ 0.99 V; diode leakage ≤ 3 µA at 85 °C | 7.3 |
| VS1000 to U6 | VOH ≥ 2.31 V against VIH 2.0 V | 7.4 |
| WS2812B data | high ≥ 0.7 VDD; input within −0.5 to VDD + 0.5 V; VDD ≤ 5.3 V | ws2812b.txt |
| U7 | VDD 4.65 (UVLO max) to 18 V; inputs −5 to 20 V | [fact] |
| MOSFETs (CSD18536KCS) | Q5 and Q8: VDS ≤ 40 V while switching. Guard FETs Q1–Q4, Q6, Q7: VDS ≤ 60 V, including the SMBJ28CA clamp of 45.4 V at 13.3 A. All: VGS ≤ 15 V (±20 V rating); Tj ≤ 125 °C at 50 °C air with no heatsink, for 8 A at any duty at 25 kHz, and for 13.5 A continuous | 4.5 |
| D4 (SB560) | ≤ 5 A average, Tj ≤ 125 °C at 25 kHz with a 5 µH lead | 4.7 |
| C15–C17 | ripple ≤ 80 % of the frequency-corrected rating at 8 A and D = 0.5 (4.0 A rms total); voltage ≤ 35 V in every row | 4.7 |
| C22 | ripple ≤ its rating (0.41 A rms at 1 A); ≤ 50 V | 5.1 |
| F1 / F2 / F3 / F4 | hold the worst steady load at 60 °C: 1.75 A against 2.04 A; 8 A against 10 A (derating not stated); 1 A against 1.26 A; 1 A against 1.26 A | 2, 4.3, 5 |
| UV copper | temperature rise ≤ 20 °C at 13.5 A continuous | 4.3 |
| Jacks and plugs | ≤ 8 A (J2, J7, PP3-002AH and PP3-002BH); a plug and socket together are good only for the lower rating | [fact] FACTS §6 |
| Dimming | 25 kHz (TOP 639); HIGH = on; fully off with the Mega in reset or SETUP off | 6, 12 |

---

## 14. Still open

### 14.1 Connectors (bound last)

| Ref | Status | Candidates | Waits for |
|---|---|---|---|
| J2 UV IN | **OPEN**: 8 A jack | Same Sky PJ-063AH (5.5 x 2.1) if the plug is 2.1 mm (Waveform's PN 3091 sheet says it is); PJ-063BH (5.5 x 2.5) otherwise. Final pick after the photo | photo of the UV supply's plug (plan check 2) |
| J3 FRIDGE IN | **OPEN** | match the fridge supply's plug ("smaller dc plug" [fact]) | fridge kit photos (plan check 1) |
| J12 FRIDGE OUT | **OPEN** | the strip's own 2-pin connector ("8mm wide") if its mate can be bought; otherwise a 2-pin 5.08 mm pluggable block with the strip lead wired in | fridge kit photos |
| J7 UV OUT | **recommended**: PJ-063BH (5.5 x 2.5, 8 A), **only if the J2 photo shows a 2.1 mm plug.** Fallback if the plug is 2.5 mm: a 2-pin 5.08 mm pluggable terminal block (no barrel plug fits) and a pigtail lead. A PTC in series with D4 (as F4 does on the fridge path) was looked at and not chosen: at 25 kHz D4 carries up to 1.3 A rms in normal use, so the PTC would need about 2.5 A hold and would take about 10 s to trip at 13.5 A | photo of the UV plug (plan check 2) |
| UV lead | **recommended**: Same Sky PP3-002BH (5.5 x 2.5 plug, 8 A, Digi-Key 2197312) to the board, and PP3-002AH (5.5 x 2.1 plug, 8 A) to the strip's female socket. 16 AWG, length set by the case position. Both plugs and both sockets are 8 A | B6_PLAN; length after the case step |
| J1 SETUP IN | PJ-063AH (5.5 x 2.1), to suit GST18A09-P1J [pick] | or PJ-063BH, see O3 | owner (O3) |

### 14.2 Bench checks

1. Plan check 3 on an ELEGOO Mega:
   - header positions, the USB-B and ICSP positions and heights, and the standoff (stack) height;
   - the Mega's current at 9 V;
   - whether 9 V on VIN cuts its USB power.
2. Fridge kit:
   - the plug, the strip connector and the supply's label (polarity, tolerance);
   - the strip's current at 24 V;
   - how the strip dims at 25 kHz.
3. UV supply:
   - its plug, its polarity marking, and whether it really is PN 3091;
   - what its 13.5 A shut-off does (latch or hiccup).
4. Adafruit 2217:
   - whether RST has a capacitor;
   - the 100k pull-ups on the pins used;
   - the gain setting;
   - the volume behaviour (plan check 4).
5. First built unit:
   - Measure the Q5, D4, J2, J7 and F2 temperatures at 8 A and 25 kHz in the closed case, and listen for any whine at the speaker.
   - Do a reversed hot-plug on each input, using a bench supply with its leads swapped and a current meter. The gates must stay at SRC with no reverse current, which shows that the D16–D18 dv/dt networks do not turn the FETs on.

### 14.3 Owner decisions

- **O1. Dimming at 25 kHz** instead of the plan's 1–4 kHz.
  - Heat no longer decides it: +10 °C at most with the CSD18536KCS.
  - 25 kHz is the only frequency that is silent and camera-safe.
  - Cost: a coarser bottom of the fade (640 steps).
- **O2. UV fuse 10 A, or 7.5 A.**
  - 10 A holds 8 A (80 % of rating; the real 6 A reel is 60 %) but leaves the 8 A jacks unprotected between 8 and 13.5 A.
  - 7.5 A protects the jacks, but the board then carries only about 6–6.5 A for good in a warm case. That is enough for the full 6 A reel, not for 8 A.
- **O3. A 12 V supply in SETUP** (now: it passes; the Mega's regulator reaches about 126 °C at 50 °C air). Three choices:
  - (a) Accept it.
  - (b) Use a 5.5 x 2.5 mm SETUP jack (PJ-063BH) with a 9 V 2 A adapter that has a 5.5 x 2.5 plug. The 12 V plug then cannot enter, and every new row this creates is harmless (the 9 V adapter in UV OUT just puts 9 V on an unused rail). Mean Well's code for a 2.5 mm plug is not confirmed: a search turned up only "P1J" (2.1 mm) [to check].
  - (c) Add a precision comparator (about 1 % reference) on U8's EN pin to cut off at about 10.6 V. It needs about 4 more parts and is not designed yet.
- **O4. Two 5 V regulators** [pick], instead of one regulator plus a brightness cap in the code (saves about $6 per board).
- **O5. 2 oz copper** [pick], instead of 1 oz with both-layer fills of at least 4.2 mm for the UV path.
- **O6. Optional UV current sense** (a shunt in PGND_UV and an amplifier into a spare analog pin), so the code could limit the UV below 8 A. Not designed.
- Plan Q1 (fridge timing) and Q2 (keep ring 3) are still open. Neither changes the circuit: ring 3 stays wired.

### 14.4 Pin-map change requests (PINS.md is not edited here)

1. **A1 = VIN_SENSE**: the SETUP voltage through 100k/22k. It tells the code whether the sound board and rings are powered, and flags a 12 V adapter. If refused: A1 is NC and R3, R4 and C10 are not fitted.
2. **New net +5V_SFX** from a second regulator (U5) for the sound board's Vin. PINS.md's last line says our +5V feeds the sound board.
3. **D22–D24 "series resistor at the source"** is done as 330 Ω at the U4 buffer outputs (the cable's source), not at the Mega pins. The Mega pins go straight to U4 with 10k pull-downs.
4. **Sound-board-side net names** take a `_3V3` suffix (SFX_TX_3V3, SFX_ACT_3V3, SFX_RST_3V3, and so on). PINS.md's names stay on the Mega side.
5. **J9 spares** (PINS.md lets the circuit step choose): D16, D17, D20, D21, D44, D45, A2.
6. **Optional:** A3 = UV current sense, only if O6 is chosen.

### 14.5 Picks that are not facts (all [pick])

- **Guards and FETs:** the LM74502 guard on all three inputs; the dv/dt networks with series diodes; 0.47 µF VCAP; 0.1 % dividers 100k/10k, 113k/10k and 243k/10k; CSD18536KCS throughout.
- **Fuses and TVS:** MF-R300, MF-R185 twice, ATO 10 A in a Keystone 3557-2; SMBJ28CA on each input.
- **Power parts:** UCC27524A on VIN_PROT with 10 Ω and 10k on each gate; SB560 freewheel diodes; 3 x 1000 µF on UV and 220 µF on fridge; two OKI-78SR regulators; D7 1N5819.
- **Sound board interface:** 1N4148 pull-low diodes; U6 buffer on +5V_MEGA with 470k and 1k; JP1.
- **Rings and buttons:** U4 on +5V with 330 Ω; 4.7k button resistors.
- **Choices:** 25 kHz; 2 oz copper; no heatsink.
- **Numbers taken as assumptions:** 50 °C case air; Mega draw 0.1 A; cable and lead inductances; the 24 V supply's ±10 %; the adapter cable's 0.04 Ω.
- **Layout and parts list:** board size and left edge at x 12.5; J9 list; LED2 and LED3; the Mean Well adapter.
- Part stock and prices: none was checked live [to check].

### 14.6 New facts for FACTS.md (for the main agent to add)

- **Waveform PN 3091 supply sheet (Rev 2.0, 04-15-2023):**
  - 12.0 V DC ±2 %, 10 A, 120 W;
  - "Overcurrent shutoff: 13.5 A", plus short-circuit protection;
  - **2.1 x 5.5 mm** barrel plug; 16 AWG, 1200 mm cable; UL Class II;
  - the sheet's 24 V model is named YHY-2400500.
- **Mean Well GST18A09:** 9 V ±5 %, 2.0 A, 80 mVp-p ripple, over-voltage clamp 110–140 %, overload 110–150 % (hiccup); P1J = 2.1 mm plug.
- **LM74502, UCC27524A, CSD18536KCS:** the key figures as quoted in sections 2 and 4.
- **Bourns MF-R:** the MF-R185 and MF-R300 rows as quoted.
- **ATO 10 A fuse:** opening times, 7.70 mΩ cold resistance, 1000 A interrupting rating.
- **VS1000:** VOH ≥ 0.7 IOVDD at −1 mA; VIL ≤ 0.3 IOVDD.
- **1N4148:** leakage at most 25 nA at 25 °C and at most 50 µA at 150 °C.

---

## 15. Sources (datasheets read for B.6)

| Part | Figures used | Where |
|---|---|---|
| TI LM74502 (SNOSDE5A) | thresholds, absolute maximums, Fig. 8-2 and 9-1, Eq. 2 | https://www.ti.com/lit/ds/symlink/lm74502.pdf |
| TI UCC27524A (SLUSBP4C) | pins, thresholds, ROH/ROL, UVLO, 126.4 °C/W | https://www.ti.com/lit/ds/symlink/ucc27524a.pdf |
| TI CSD18536KCS (SLPS532C) | 1.6 mΩ max, Qg/Qgd/Qgs, Fig. 4-4, 4-7, 4-8, 62 °C/W | https://www.ti.com/lit/ds/symlink/csd18536kcs.pdf |
| TI CSD18532KCS (SLPS361C), compared and rejected | 4.2 mΩ max, Fig. 3-8 | https://www.ti.com/lit/ds/symlink/csd18532kcs.pdf |
| TI SN74AHCT125 (SCLS264R) | VIH, VOH, II at VCC = 0 | https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf |
| Vishay 1N4148 (81857) | VF at low current, IR | https://www.vishay.com/docs/81857/1n4148.pdf |
| Vishay SB560 | 5 A, 60 V, VF | https://www.vishay.com/docs/88721/sb520.pdf |
| Vishay 1N5819 | 40 V, 1 A | https://www.vishay.com/docs/88525/1n5817.pdf |
| Vishay BAT85 | VF, IR | as B.5 (parts_mechanical.md section 6m) |
| Littelfuse SMBJ28CA | VRWM, VBR, VC | https://www.digikey.com.mx/en/products/detail/littelfuse-inc/SMBJ28CA/286003 (LCSC C151259) |
| Littelfuse ATO 32 V blade fuse (257 series sheet; the 287 series replaces it) | opening times, resistance, interrupting rating | https://projectlab2019.phas.ubc.ca/projectlab.engphys.ubc.ca/wp-content/phys253/files/datasheets-elec/bladefuse0257010PXPV_10A_BatteryFuse.pdf |
| Keystone 3557-2 | ATO PCB holder, 20 A taken | LCSC C352820 listing |
| Bourns MF-R | MF-R185 and MF-R300 rows, derating | https://www.bourns.com/docs/Product-Datasheets/mfr.pdf |
| Murata OKI-78SR-5/1.5 | input range, current limit, output capacitance, efficiency | as B.5 (parts_mechanical.md; local copy ds/oki.txt) |
| Panasonic EEU-FR1V102 | 1000 µF 35 V, 2.6 A, 0.018 Ω | https://www.arrow.com/en/products/eeu-fr1v102/panasonic.html |
| Waveform PN 3091 supply | 12 V ±2 %, 13.5 A shut-off, 2.1 x 5.5 plug | https://www.waveformlighting.com/datasheets/CS_3091_UV.pdf |
| Mean Well GST18A | ±5 %, over-voltage clamp, overload, ripple | https://www.meanwellaustralia.com.au/sites/default/files/2025-02/MEAN%20WELL%20GST18A%20DATA%20SHEET.pdf |
| Same Sky PJ-063AH/BH, PP3-002AH/BH | 8 A, sizes, contact resistance | FACTS §6 (dl1 copies); PP3-002BH: https://www.digikey.com/en/products/detail/same-sky-formerly-cui-devices/PP3-002BH/2197312 |
| VLSI VS1000 | VOH, VIL, absolute maximum, xRESET | vlsi.fi datasheet, local copy scratchpad/ds/vs1000.txt |
| ATmega2560 | §31 absolute maximum and DC characteristics | FACTS §5 sources (scratchpad/megaresearch/m2560.txt) |
| WS2812B | VDD, VIH, input range | local copy scratchpad/ds/ws2812b.txt |
| Traco TSR 3 (rejected: the 24 V model needs at least 10 V in) | | https://www.tracopower.com/sites/default/files/products/datasheets/tsr3_datasheet.pdf |

The calculation scripts are in `SCRATCH/b6calc/` (ov.py, fet36.py, calc.py, ripple3.py).
