# MagicMillipod carrier board, revision B.6: circuit design freeze

Written 2026-12-17. This is step 1 of `design/B6_PLAN.md` (the approved plan): the circuit, decided part by part and net by net. The netlist, the sums suite, the simulation and the wiring tests are later steps and are built from this file.

**Revision 2, 2026-12-17.** Every change from revision 1 is listed by ref in section 16. Revision 1 is kept unchanged in `b6/design/_history/decisions_r1.md`. The new sums are in `b6/design/sources/b6calc2/` (calc2.py, cost2.py).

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

Resistors are 1 % metal film, 0.25 W, unless the table says otherwise. The six over-voltage divider resistors are 1 %, 100 ppm/K, 0805 SMD. No 0.1 % part is needed any more (sections 2.2, 4.2 and 5.2).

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
| 7 | The UV path has its own input (J2 UV IN), a **7.5 A** ATOF blade fuse, CSD18536KCS FETs (Q3–Q5) and a TI **UCC27524A** gate driver. | PICK; fuse decided (rev 2) | 6 A reel; the supply limits at 13.5 A (section 4) |
| 8 | New FRIDGE path (J3 FRIDGE IN, J12 FRIDGE OUT), built the same way at 1 A. The board replaces the kit's white controller box. | OWNER (plan), PICK (parts) | Sections 5 and 5.4 |
| 9 | Both lights are dimmed by Timer4 at **25 kHz** (TOP 639). | PICK, [sim] | Section 6 |
| 10 | Buttons are re-derived for a 5 V Mega: 10k pull-up, **4.7k** series resistor, 100 nF, BAT85 clamp to **+5V_MEGA**. New VOL+ and VOL− buttons on the board. | PICK | Section 8 |
| 11 | UV OUT (J7) stays a 5.5 x 2.5 mm socket. It is now an 8 A Same Sky PJ-063BH and needs an 8 A plug-to-plug lead. | PICK | Same reason as B.5 (the 2.1 mm supply plugs cannot enter), now rated 8 A |
| 12 | The ring buffer (74AHCT125) stays, but now does a different job. It sits on our +5V, so with USB only it is unpowered and cannot back-feed the rings. | PICK | Section 12 |
| 13 | Board numbering restarts. J4, J5, J6, J8, J9, J10, J11 and J7 keep their B.5 jobs; everything else is new. | PICK | Case labels can stay where the job is the same |
| 14 | (rev 2) The Mega's VIN is fed from an **8 V regulator, U11 (TI LM2937ES-8.0)**, then D7. The gate driver U7 runs from the same 8 V. | PICK | A 12 V supply in SETUP is now fully harmless (section 2.3) |
| 15 | (rev 2) The guard FETs Q1, Q2, Q6, Q7 and the fridge switch Q8 are a small **onsemi NTMFS5C628NL** (5 x 6 mm). | PICK | About $0.55 instead of $4.01 each (section 4.4) |
| 16 | (rev 2) FRIDGE OUT J12 is an **XT30** socket. The fridge lead and a pigtail on the fridge strip use XT30 too. | PICK | No UV or barrel plug fits it (section 5.4) |

Unchanged in concept: the ring and button-light connectors, J4's pin order (button pin next to ground), the staff button SW1 plus J8, the DIP switch SW2, J10 FROM AMP plus J11 SPEAKER, the power LED and the spare header.

---

## 2. SETUP input (9 V, feeds everything except the two lights)

### 2.1 Parts

| Ref | Part | Connections |
|---|---|---|
| J1 | Same Sky PJ-063AH DC jack, 5.5 x 2.1 mm (2.0 mm pin), 8 A 24 V [fact]. Label "SETUP 9V". [pick: 2.1 mm to match the adapter below; O3 resolved in rev 2, a 12 V plug here is harmless] | centre = VIN_SETUP, sleeve = GND, switch contact NC |
| F1 | Bourns MF-R300 resettable fuse, 30 V. Hold 3.00 A at 23 °C, 2.31 A at 50 °C, 2.04 A at 60 °C; trip 6.0 A; max time to trip 10.8 s at 15 A; R1max 0.08 Ω [fact] | VIN_SETUP to VIN_SETUP_F |
| D1 | Littelfuse SMBJ28CA TVS, bidirectional. VRWM 28 V, VBR 31.1–34.4 V, 600 W [fact] | VIN_SETUP_F to GND |
| C1 | 1 µF 50 V X7R 1206 | VIN_SETUP_F to GND |
| U8 | TI LM74502DDFR (SOT-23-8) | 1 EN/UVLO = VIN_SETUP_F; 2 GND = GND; 3 NC; 4 VCAP = VCAP_S; 5 VS = VIN_SETUP_F; 6 GATE = GATE_S; 7 OV = OV_S; 8 SRC = SRC_S |
| C2 | 0.47 µF 25 V X7R 0805 (VCAP) | VCAP_S to VIN_SETUP_F |
| R1 | **113k** 1 % 100 ppm 0805 (rev 2; was 100k 0.1 %) | VIN_SETUP_F to OV_S |
| R2 | 10.0k 1 % 100 ppm 0805 (rev 2; was 0.1 %) | OV_S to GND |
| C3 | 10 nF 50 V X7R 0805 | OV_S to GND |
| Q1 | onsemi **NTMFS5C628NLT1G** N-MOSFET, DFN5 5 x 6 mm (SO-8FL) (rev 2; was CSD18536KCS). Input side: blocks over-voltage | drain = VIN_SETUP_F, source = SRC_S, gate = GATE_S |
| Q2 | onsemi NTMFS5C628NLT1G (output side: blocks reverse polarity and back-feed) | drain = VIN_PROT, source = SRC_S, gate = GATE_S |
| D16 | 1N4148 (dv/dt diode) | anode = GATE_S, cathode = DVDT_S_D |
| R37 | 1k | DVDT_S_D to DVDT_S |
| C32 | 22 nF 50 V X7R (Cdvdt) | DVDT_S to GND |
| R38 | 10M (bleeds C32 between plug-ins) | DVDT_S to GND |
| C4 | 100 µF 35 V electrolytic, general purpose | VIN_PROT to GND |
| U11 | **TI LM2937ES-8.0/NOPB**, 8 V 500 mA LDO, TO-263 (KTT) (rev 2, new). Output 7.6–8.4 V over temperature, line and load; input 26 V continuous, 60 V for ≤ 100 ms; reverse input −15 V DC; thermal shutdown 150 °C; RθJA 41.8 °C/W (JEDEC board); Tj −40 to 125 °C [fact, TI SNVS100F]. Tab on at least 600 mm² of copper, both layers, stitched [pick] | 1 IN = VIN_PROT; 2 and tab GND = GND; 3 OUT = V8_REG |
| C35 | 1 µF 50 V X7R 1206, at U11's input (rev 2, new) | VIN_PROT to GND |
| C34 | 22 µF 50 V electrolytic at U11's output (rev 2, new). TI asks for at least 10 µF with ESR 0.01–3 Ω [fact]; the part's ESR is [to check on its datasheet] | V8_REG to GND |
| R42 | 1k 0.25 W bleed (rev 2, new): holds V8_REG low when D7 leaks backwards (section 2.4). 8.4 mA, 71 mW at 8.4 V | V8_REG to GND |
| D7 | 1N5819 Schottky, 40 V 1 A [fact]. **Rev 2: moved to U11's output** | anode = V8_REG, cathode = VIN_MEGA |
| TP1, TP2 | test points | TP1 = VIN_PROT, TP2 = VIN_MEGA |

VIN_MEGA goes only to the Mega's VIN pin (section 9.1). VIN_PROT feeds U3, U5 (section 3) and U11. **V8_REG** (new net, rev 2) feeds D7 and the gate driver U7 (section 4.4).

How the guard works [fact, LM74502 Figure 9-1]:
- The two FETs are common-source: sources joined at SRC, gates joined at GATE.
- With the gate off, Q1's body diode blocks forward current and Q2's body diode blocks reverse current. The pair blocks both ways.
- With a reversed plug, VS goes negative, the LM74502 stays off and Q2 blocks. VS is rated to −65 V; OV and EN may go as low as VS [fact, table 6.1].
- With the LM74502 on, the pair conducts both ways; the datasheet says it "does not have reverse current blocking". D7 therefore blocks anything fed into the Mega's own DC jack from reaching V8_REG, U11 and VIN_PROT (section 11, rows 26–29).
- Both FETs need VGS rated at least 15 V (the charge pump gives up to 13.9 V [fact]). The NTMFS5C628NL is rated ±20 V [fact].

**The dv/dt network (D16, R37, C32, R38) [pick, sim]** is TI's Figure 8-2 inrush circuit (RG plus Cdvdt from the gate to ground) with one diode added, D16.
- **Why the diode:** with a reversed plug, SRC is pulled to about −9 V. A bare capacitor to ground would then pull the gate above SRC through RG and turn the FETs on. D16 blocks that current. It also keeps C32 from slowing the over-voltage turn-off.
- **Why R38:** C32 stays charged after use, so R38 empties it in a few seconds (10M x 22 nF = 0.22 s).
- **Inrush:** Cdvdt = I_GATE x C_OUT / I_INRUSH [fact, Equation 2].
  - C_OUT = C4 100 + C5 22 + C7 22 + C34 22 + C35 1 + the Mega's own input capacitor about 47 (not stated) ≈ 214 µF (rev 2).
  - Target 0.5 A: Cdvdt = 60 µA x 190 µF / 0.5 A = 23 nF, so 22 nF is fitted (kept in rev 2).
  - That gives 60 µA x 214 µF / 22 nF = 0.58 A typical, 0.75 A at the highest I_GATE of 77 µA (I_GATE 40/60/77 µA [fact]). The ramp is 9.45 V x 22 nF / 60 µA = 3.5 ms (4.5 ms at 12.24 V).
  - This holds only for a plug-in after the dv/dt capacitor has emptied (section 13, inrush row).
  - VCAP check: C2 0.47 µF against 10 x the two NTMFS gates (2 x 3.6 nF) = 72 nF [fact, LM74502 rule]: met.

### 2.2 Over-voltage cut-off window

Threshold = V_OV pin x (1 + R1/R2). The LM74502 OV pin trips rising at 1.165 / 1.25 / 1.333 V (min/typ/max) and releases falling at 1.063 / 1.143 / 1.222 V. Pin leakage is at most 110 nA [fact, table 6.5].

**Rev 2.** The Mega's 15 V limit no longer sets this window: VIN_MEGA now comes from U11 and is at most 8.2 V for any SETUP input (section 2.3). The cut-off only has to pass the 9 V adapter, ride through a 12 V supply, and block 24 V. That is possible with ordinary 1 % resistors, so the 0.1 % parts are dropped.

Resistor spread: 1 % + 100 ppm/K x 35 K = 1.35 %. R1 = 113k, R2 = 10.0k (the same pair as the UV input, R6/R7), so k = 1 + R1/R2 = 12.30 (11.999 to 12.609).

| | min | typ | max |
|---|---|---|---|
| Trip (rising) | 1.165 x 11.999 = **13.98 V** | 1.25 x 12.3 = **15.38 V** | 1.333 x 12.609 + 110 nA x 113k = **16.82 V** |
| Release (falling) | 1.063 x 11.999 = **12.75 V** | 14.06 V | **15.42 V** |
| Filter | C3 with R1‖R2 = 9.19k: τ = 92 µs. It ignores short spikes on plug-in. | | |

Rev 1 (100k/10k at 0.1 %) was trip 12.77–14.72 V, release ≥ 11.65 V.

The owner's priorities, checked against this window:

1. **Never trip on a real 9 V adapter.** The Mean Well GST18A09-P1J [pick] is ±5 %, so 8.55–9.45 V, with 80 mVp-p ripple [fact].
   - Steady state: 9.45 V is 4.53 V below the lowest trip point (13.98 V).
   - The adapter's own over-voltage clamp is 110–140 %, so at most 12.6 V [fact]. That is below both the lowest trip point and the lowest release point (12.75 V), so even an adapter sitting at its clamp keeps the show running.
   - After a plug-in spike: the release point is at least 12.75 V, above 9.45 V, so U8 always switches back on.
2. **Always block 24 V.** The 24 V supply's tolerance is not stated; ±10 % is assumed, so 21.6–26.4 V. The highest trip point is 16.82 V, giving at least **4.78 V** of margin. D1 does not conduct at 26.4 V (VBR min 31.1 V).
3. **12 V passes, and is now fully harmless.** The Waveform supply is 12.0 V ±2 %, so 11.76–12.24 V [fact, PN 3091].
   - 12.24 V is 1.74 V below the lowest trip point, so it does not trip in steady state. The 1.74 V also covers the supply's own overshoot (not stated) and the cable ringing, which happens while U8 is still starting (5–19 ms) anyway.
   - If a transient ever did trip it, the release point is at least 12.75 V, **0.51 V above** 12.24 V, so U8 always switches back on. (In rev 1 a low-threshold unit could stay off.)
   - VIN_MEGA stays at 8.2 V or less (U11), and U11 runs at 112 °C or less in 50 °C air (section 2.3). Nothing on the board is stressed, so a 12 V supply in SETUP may be left there. The code can still flag it (VIN_SENSE, section 9.1).
4. **The cut-off still cannot block 12 V** (not required): to pass the 12.6 V adapter clamp the trip minimum must be above 12.6 V, and blocking 12 V would need a trip maximum below 11.76 V. The LM74502's own reference cannot do both. No longer needed, since 12 V is harmless.
5. **What the 16.82 V upper end touches.** A slowly rising supply could pass through U8 until the trip point (a lab supply; none of the owner's three supplies lies between 12.3 and 21.6 V).
   - VIN_PROT parts: U3, U5 take 36 V; U11 26 V continuous; C4 35 V; C5, C7, C34 50 V; Q1, Q2 60 V [fact]. All are above 16.82 V.
   - VIN_SENSE = 16.82 x 22 / 122 = 3.03 V, under 5 V.
   - U7 is no longer on VIN_PROT (it is on V8_REG), so its 18 V limit does not apply here.
   - U11 at 16.82 V would dissipate up to 2.3 W and could reach its 150 °C thermal shutdown. It then cycles off and on and the Mega may reset; nothing is damaged. This is outside the three supplies.
   - A normal 24 V supply is fully up before U8 could turn on: U8 needs 5–19 ms to start (VCAP charge: 75 µs + 0.47 µF x 6.5 V / (162 to 600 µA), section 4.2).

**Why not 0.1 %:** with 0.1 % parts the same pair gives trip 14.28–16.46 V and release ≥ 13.03 V. That gains nothing the board needs, so 1 % parts are used [pick]. Why 113k and not 100k: with 100k at 1 %, release could be as low as 11.41 V, below 12.24 V (a 12 V supply could then stay off after a transient), and the trip minimum (12.50 V) would sit under the 9 V adapter's 12.6 V clamp.

### 2.3 Feed to VIN_MEGA and headroom

**Rev 2: VIN_PROT → U11 (8 V LDO) → V8_REG → D7 → VIN_MEGA.** In rev 1, D7 fed VIN_MEGA straight from VIN_PROT, so a 12 V supply in SETUP put 11.9 V on the Mega and ran its regulator at 126 °C. U11 fixes VIN_MEGA near 7.6 V whatever comes in.

Voltage at VIN_PROT at the worst-case load of 1.78 A (section 3.2), rechecked for rev 2:

| Start or drop | Volts |
|---|---|
| Adapter minimum | 8.55 V |
| Adapter cable, assumed 0.04 Ω (not stated) | −0.07 V |
| J1 contact, 30 mΩ max x 1.78 A | −0.05 V |
| F1 after a trip, R1max 0.08 Ω x 1.78 A | −0.14 V |
| Q1 + Q2 (NTMFS5C628NL), 2 x 2.4 mΩ x 1.2 (warm) x 1.78 A | −0.01 V |
| **VIN_PROT** | **8.27 V** (rev 1: 8.28 V) |

- **U3 and U5 (OKI-78SR)** need at least 7 V [fact]: margin 1.27 V.

**VIN_MEGA minimum** (the Mega needs 7.0 V [fact]; its USB switch-over is at about 6.6 V [fact]):
- U11's output is 7.6–8.4 V over temperature, line and load [fact]. Its dropout is stated only at 50 mA (0.25 V max) and at full load (1.0 V max at 500 mA) [fact]. **At 0.2 A it is not stated.** The bound taken is the straight line between those two maxima: **0.50 V** [pick]. TI's typical curve (Fig. 1) shows about 0.25 V at 0.2 A.
- D7 (1N5819) at 0.2 A: 0.34 V max at 0.1 A and 0.60 V max at 1 A [fact]; on a log scale that gives **0.42 V** at 0.2 A.
- (a) U11 regulating: 7.6 − 0.42 = **7.18 V**.
- (b) U11 in dropout: 8.27 − 0.50 − 0.42 = 7.36 V. That is above (a), so U11 still regulates and **(a) governs: VIN_MEGA ≥ 7.18 V**, 0.18 V above 7.0 V and 0.58 V above the USB switch-over.
- U11 keeps regulating as long as its dropout at 0.2 A is 0.67 V or less. If the full-load 1.0 V figure applied at 0.2 A, VIN_MEGA would be 6.85 V: under 7.0 V, still above 6.6 V. The 0.2 A is the plan's ceiling; about 0.1 A is expected, where the bound is 0.33 V. [to check on the bench: VIN_MEGA with the adapter at its minimum, 14.2 check 1]
- Near dropout the LDO's ground current rises (TI Fig. 5 shows about 20 mA typical at 0.25 A). 30 mA is taken in the VIN_PROT budget (section 3.2).

**VIN_MEGA maximum:** 8.4 V (U11 max) − about 0.2 V (D7 at light load, not stated) = **8.2 V or less for every SETUP input up to the 16.82 V trip maximum.** U11 takes 26 V continuous and 60 V for 100 ms [fact]; the D1 clamp of 45.4 V lasts microseconds.

**Mega regulator (LD1117, 110 °C/W [fact]):**
- At 8.2 V and 0.1 A: (8.2 − 5) x 0.1 x 110 = +35 °C, so **85 °C at 50 °C air** (95 °C at 60 °C). Rev 1 gave 90 °C at 9 V and 126 °C at 12 V.
- At the plan's 0.2 A ceiling: +70 °C, so 120 °C at 50 °C air (130 °C at 60 °C).
- Our board's load on +5V_MEGA stays capped at **10 mA** [pick] (section 3.4).

**U11 heat** (output 0.214 A = Mega 0.200 ceiling + U7 0.005 + R42 0.008; ground current 20 mA, the table maximum at full load [fact]). RθJA 41.8 °C/W is TI's JEDEC 4-layer figure; **50 °C/W is taken for our 2-layer board** with at least 600 mm² on the tab [pick, sim].

| Input | U11 loss | Tj at 50 °C air | Tj at 60 °C air |
|---|---|---|---|
| 9.45 V (9 V adapter max; ground current 30 mA near dropout) | 0.68 W | 84 °C | 94 °C |
| **12.24 V (a 12 V supply in SETUP)**, Mega 0.2 A | **1.24 W** | **112 °C** | **122 °C** |
| 12.24 V, Mega 0.1 A (expected) | 0.77 W | 89 °C | 99 °C |
| 16.82 V (trip maximum, lab supply only), Mega 0.1 A | 1.39 W | 119 °C | 129 °C |

- At 12.24 V and the 0.2 A ceiling, U11 is at 122 °C in 60 °C air: under 125 °C, with little to spare [sim]. With the TI board figure it is 112 °C.
- Above that, U11's own thermal shutdown (150 °C) [fact] protects it. The Mega would reset; nothing is damaged.

**Why an LDO and why this one** [pick]:
- The load is 0.2 A at most, and the input is 8.3–12.24 V in normal use. A 1.2 W worst case does not justify a switcher and its noise beside the sound board.
- The LM2937 is rated for 26 V continuous and 60 V transients, and has reverse-battery protection to −15 V [fact].
- **TO-263 (ES)**: the SOT-223 version is rated only to 85 °C junction and 400 mA [fact]; the TO-220 (77.9 °C/W) runs hotter on a board than the TO-263.
- The datasheet says nothing about the output being held above the input. So **D7 stays as the back-feed block, on U11's output side**: the 23 V of row 28 then never reaches U11 (section 2.4).
- Also read and not chosen: TI LM2940-8.0 (1 A; dropout 0.2 V max at 100 mA, but ground current up to 60 mA at full load) [fact, SNVS769J].
- Price: $2.43 at 10, Digi-Key, 202 in stock. LCSC has only the SOT-223 version (C206469, 34 in stock).

### 2.4 Reverse plug and back-feed

- **Reversed SETUP plug:** U8 has VS < 0 and stays off. Q2's body diode blocks.
  - The only current is U8's reverse leakage of 100–150 µA [fact].
  - D1 stays off up to 31.1 V either way.
- **Something fed into VIN_PROT from behind** (nothing on the board can do this except the Mega's own jack, which D7 blocks): Q2's body diode blocks while U8 is off.
- **The Mega's own DC jack in use (rows 26–29), rev 2:**
  - VIN_MEGA is then up to 23.3 V (S24 through the Mega's M7). D7 sees 23.3 V reverse with SETUP off, or 23.3 − 7.6 = 15.7 V with SETUP on, against its 40 V rating [fact].
  - D7's reverse leakage is at most 1 mA at 25 °C and 10 mA at 100 °C (at 40 V) [fact]; on a log scale that is 2.9 mA at 60 °C. It flows into V8_REG.
  - **R42 (1k)** holds V8_REG at 2.9 V or less. U7's supply start threshold is 3.7 V min, 4.65 V max (SOIC, −40 to 140 °C), and its outputs are held low below it [fact, UCC27524A table], so the lights stay off. U11's output never sees more than that 2.9 V.
  - Without R42, V8_REG's only loads would be U7 and U11's output, and the leakage could lift it to an undefined level.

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

Current drawn from VIN_PROT at 8.27 V, taking 0.89 efficiency (rev 2):

| Load | Worst |
|---|---|
| U3: 1.263 x 5 / (0.89 x 8.27) | 0.858 A |
| U5: 1.0 x 5 / (0.89 x 8.27) | 0.679 A |
| U11 input: Mega 0.200 (plan ceiling; about 0.1 A expected [to check on the bench]) + U7 0.004 (1 mA plus gate charge (Q5 92 + Q8 42) nC x 25 kHz) + R42 0.008 + U11 ground current 0.030 near dropout | 0.243 A |
| U8 IQ 45 µA plus OV divider 9 V / 123k = 73 µA, plus VIN_SENSE divider 68 µA | 0.0002 A |
| **Total** | **1.780 A ≈ 1.78 A** (rev 1: 1.75 A) |

- Against the adapter's 2.0 A: 89 %.
- Against F1's hold at 60 °C (2.04 A): it holds (87 %).
- Typical total ≈ 0.14 + 0.27 + 0.1 ≈ 0.5 A.

**What limits the current:**
- Each OKI protects itself (current limit from 2.5 A, then hiccup).
- F1 protects J1 and the copper against a short.
- The adapter's own overload limit is 110–150 %, so 2.2–3.0 A [fact].
- No code setting can push either regulator past 1.5 A, because the two loads are on separate regulators.
- With **one** regulator the worst case would be 1.263 + 1.0 = 2.26 A, over 1.5 A, and only the ring brightness cap in the code would keep it at about 1.2 A. That is why there are two (O4, decided: two regulators).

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

## 4. UV path (12 V; the real reel draws 6.0 A; parts sized for 8 A and for what the 7.5 A fuse lets through)

### 4.1 Parts

| Ref | Part | Connections |
|---|---|---|
| J2 | **OPEN** (bound after the UV plug photo): 8 A jack, candidate Same Sky **PJ-063AH** 5.5 x 2.1 mm. Waveform's PN 3091 sheet says the plug is 2.1 x 5.5 mm [fact for PN 3091]. Label "UV 12V IN" | centre = UV_IN, sleeve = PGND_UV, switch contact NC |
| F2 | Littelfuse **028707.5PXCN** ATOF blade fuse, **7.5 A** (rev 2; was 0287010.PXCN 10 A), 32 V, interrupts 1000 A, cold resistance 10.91 mΩ, I²t 60 A²s [fact, ATOF 287 sheet, 09/27/2024] | UV_IN to UV_IN_F |
| XF2 | Keystone **3557-2** PCB fuse holder, ATO. Taken as 20 A (listings say 20 A or 30 A; Digi-Key's page says 30 A; the lower is used) | holds F2 |
| D2 | SMBJ28CA | UV_IN_F to PGND_UV |
| C11 | 1 µF 50 V X7R 1206 | UV_IN_F to PGND_UV |
| U9 | TI LM74502DDFR | 1 EN/UVLO = UV_IN_F; 2 GND = PGND_UV; 3 NC; 4 VCAP = VCAP_UV; 5 VS = UV_IN_F; 6 GATE = GATE_UV; 7 OV = OV_UV; 8 SRC = SRC_UV |
| C12 | 0.47 µF 25 V X7R | VCAP_UV to UV_IN_F |
| R6 | **113k** 1 % 100 ppm 0805 (rev 2; was 0.1 %) | UV_IN_F to OV_UV |
| R7 | 10.0k 1 % 100 ppm 0805 (rev 2; was 0.1 %) | OV_UV to PGND_UV |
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

**Rev 2: 1 % resistors.** Spread 1 % + 100 ppm/K x 35 K = 1.35 %, so k = 1 + 113/10 = 12.30 (11.999 to 12.609). This is the same window as SETUP (section 2.2).

| | min | typ | max |
|---|---|---|---|
| Trip | 1.165 x 11.999 = **13.98 V** | 15.38 V | 1.333 x 12.609 + 0.012 = **16.82 V** |
| Release | 1.063 x 11.999 = **12.75 V** | 14.06 V | 15.42 V |

Rev 1 (0.1 %): trip 14.28–16.46 V, release ≥ 13.03 V.

- **Waveform supply at its maximum, 12.24 V:**
  - Trip margin is 13.98 − 12.24 = 1.74 V. That covers the load-dump rise when the UV switches off from 8 A: ½ L I² = ½ x 1 µH x 64 = 32 µJ into 3000 µF, so ΔV = √(2 x 32 µJ / 3 mF) = 0.15 V, leaving 1.59 V. It also covers the supply's own overshoot, which is not stated.
  - Release margin is 12.75 − 12.24 = 0.51 V (rev 1: 0.79 V). After any trip, U9 switches back on.
  - **113k** [pick]: with 115k the release minimum would rise to 12.96 V, but the trip maximum to 17.09 V. 113k keeps one value for R1 and R6.
- **24 V supply (21.6–26.4 V):** always blocked, since the highest trip point is 16.82 V, **4.78 V below 21.6 V**.
  - The strip could see at most 16.82 V (rev 1: 16.46 V), and only during a slow ramp with U9 already started. Only a lab supply ramps that slowly.
- **Why 0.1 % is not needed here:** the cut-off protects a 12 V strip from 24 V. With 1 % parts it still blocks 21.6 V with 4.78 V to spare and still passes 12.24 V plus the load dump with 1.59 V to spare. 0.1 % would only move the 16.82 V slow-ramp peak to 16.46 V.
  - U9 needs T_DRV_EN = 75 µs + C12 x 6.5 V / I_CP. With I_CP between 162 and 600 µA [fact], that is 5.2–19 ms. A real supply is fully up by then, so the FETs never turn on.
- **Hot plug of the 12 V supply:**
  - The cable (about 1 µH, not stated) rings with C11. The peak is at most 2 x 12.24 = 24.5 V, below D2's 31.1 V.
  - U9 is still starting at that moment, so it is not a nuisance trip.
  - Ringing at f = 1 / (2π √(1 µH x 1 µF)) = 159 kHz is also filtered by C13: τ = 92 µs.
- **Inrush:**
  - C14 = 60 µA x 3000 µF / 0.82 A = 220 nF.
  - Inrush 0.82 A typical; ramp 12.24 V x 220 nF / 60 µA = 45 ms.
  - Q3 absorbs the charging energy, ½ C V² = ½ x 3 mF x 12.24² = 0.22 J, over 45 ms: an average of 5 W, inside a TO-220 FET's safe operating area for 50 ms [sim: check against the SOA curve].
  - The supply never sees more than about 1 A (1.05 A at I_GATE 77 µA) at a first plug-in, so its 13.5 A shut-off is not triggered.
  - **A re-plug within about 7 s is not controlled** (rev 2 correction; section 13, inrush row). C14 is still charged, and the ramp is then set by the supply and its cable. Q3 still takes at most 0.22 J.

### 4.3 What limits the current

- **The supply.** Waveform PN 3091: "Overcurrent shutoff: 13.5 A" [fact for PN 3091].
  - The owner's label (YHY-12010000, DS120120C8-W) is very likely that supply, since the sheet's 24 V model is named YHY-2400500 [to check: confirm by photo or with Waveform].
  - Whether the shutoff latches, hiccups or limits current is not stated.
- **F2, 7.5 A ATOF** (decided, rev 2; was 10 A), Littelfuse 287 series, 32 V, interrupting 1000 A [fact, ATOF 287 sheet revised 09/27/2024]:
  - **Load:** the full reel draws 6.0 A [fact, FACTS §2]. The UV is on for about 90 s per show of about 3 min 40 s (intro 52 s, presentation 121 s, exit 10 s, plus idle; FACTS §7). Worst case: shows back to back.
  - **Temperature rerating** [fact]: Littelfuse's "Typical Derating Curves" table gives the maximum allowed load for the 7.5 A part as **7 A at 20 °C and 6 A at 65 °C** (8 A at −40 °C, 5 A at 85 °C), with a 20 % temperature security margin already inside. The table is in whole amps. Straight-line between 20 and 65 °C [pick]: **6.33 A at 50 °C, 6.11 A at 60 °C**.
  - **Result: it holds 6.0 A at 60 °C, with no margin beyond the 20 % already inside Littelfuse's table.** No relief is claimed from the 90 s on-time: the fuse's thermal time constant is not stated, so the UV is treated as on continuously.
  - **Largest strip current it holds:** 6.0 A up to 65 °C air (6.1 A at 60 °C).
  - **Rule** [pick]: measure the full reel's current in the closed case at 12.24 V (14.2, check 3).
    - At 6.0 A or less: keep the 7.5 A fuse.
    - Above 6.0 A: cap the UV duty in code at 6.0 A / I_measured. The fuse sees the average current, because the 25 kHz ripple flows in C15–C17, not in the cable (section 4.7: 0.14 A rms in the cable). If the cap is missed, the fuse blows: a safe failure.
    - The other way out is the 10 A ATOF (8 A at 65 °C), which brings back rev 1's exposure of the 8 A jacks between 8 and 13.5 A.
  - Drop: cold resistance 10.91 mΩ [fact], so about 0.39 W at 6 A (more when hot; not stated).
  - It is also the backup if the supply's limit is missing or fails.
- **What a 7.5 A fuse lets through** [fact, opening times]:
  - 110 % (8.25 A): holds at least 100 h, so **everything under about 8.25 A is continuous**. Between 8.25 A and 10.1 A no time is stated; it is treated as continuous.
  - 135 % (**10.1 A**): opens in 0.75–600 s.
  - 160 % (12 A): opens in 0.25–50 s. The supply's **13.5 A** shut-off point is 180 %, above the 160 % row, so the fuse **opens within 50 s** there.
  - 200 % (15 A): 0.15–5 s. 350 %: 0.08–0.5 s.
  - So **the copper, XF2, Q3, Q4, Q5, D4 and C15–C17 are sized for 10.1 A continuous and 13.5 A for up to 50 s** (rev 1: 13.5 A continuous). The heat at those currents is in sections 4.5–4.7; all stay under 125 °C.
- **The 8 A jacks are still not fully protected.** J2, J7 and the lead's plugs are rated 8 A [fact]. Between 8 A and 10.1 A they run at up to 126 % of their rating (up to 3.1 W per jack at 30 mΩ), for as long as the fuse holds, which may be indefinitely just above 8 A. The band is now 8–10.1 A instead of rev 1's 8–13.5 A. Only a part-short in the strip or lead causes it: the strip itself draws 6.0 A.
- **No UV current sense** (O6, decided): the board does not measure the UV current.
- **Copper, IPC-2221 outer layer** [pick]:
  - Formula: I = 0.048 x ΔT^0.44 x A^0.725, with A in mil².
  - On one layer of 1 oz with a 20 °C rise: 10.1 A needs 4.8 mm, 13.5 A needs 7.1 mm. Split over both layers: 1.8 mm and 2.7 mm on each layer.
  - With a 10 °C rise, split over both layers: 10.1 A needs 2.8 mm and 13.5 A needs 4.2 mm on each layer.
  - **O5, decided: 1 oz copper.** The UV current nets are fills on **both** outer layers, stitched with vias, **at least 4.2 mm wide on each layer** (13.5 A with a 10 °C rise) and 6 mm wide where there is room (6 mm on both layers carries 17.5 A with a 10 °C rise). Those nets are UV_IN, UV_IN_F, SRC_UV, UV_12V, UV_SW and PGND_UV.
  - Why not 2 oz: with the 7.5 A fuse, 1 oz on both layers already holds 13.5 A with a 10 °C rise, and 1 oz is the fab's standard (B.5 was 1 oz). The 2 oz price difference was not checked.

### 4.4 Switch and gate driver

| Ref | Part | Connections |
|---|---|---|
| U7 | TI **UCC27524A**, SOIC-8 (D): dual 5 A, **non-inverting**. VDD 4.5–18 V (20 V absolute). Inputs and enables −5 to 20 V "not restricted by the voltage on the VDD pin". Input high at 2.3 V max, low at 1.0 V min. Outputs held low below UVLO, which turns on at 3.7 V min, 4.65 V max. ROH up to 7.5 Ω, ROL up to 1 Ω. Propagation delay up to 27 ns [fact] | **Rev 2: VDD, ENA and ENB move from VIN_PROT to V8_REG.** 1 ENA = V8_REG; 2 INA = UV_DRV; 3 GND = GND (the star for NT1 and NT2); 4 INB = FR_DRV; 5 OUTB = FR_DRV_OUT; 6 VDD = V8_REG; 7 OUTA = UV_DRV_OUT; 8 ENB = V8_REG |
| C24 | 1 µF 25 V X7R, at pin 6 | V8_REG to GND (rev 2) |
| C25 | 100 nF 50 V X7R, at pin 6 | V8_REG to GND (rev 2) |
| R17 | 1k | UV_PWM (Mega D6) to UV_DRV |
| R18 | 10k (pull-down: the UV stays off while the Mega is off or in reset) | UV_DRV to GND |
| R19 | 1k | FRIDGE_PWM (Mega D7) to FR_DRV |
| R20 | 10k (pull-down) | FR_DRV to GND |
| NT1 | net tie at U7 pin 3, sized for 2 A (at least 1 mm of 1 oz: 2 A needs 0.78 mm for a 10 °C rise; section 11, row 31) | PGND_UV to GND |
| NT2 | net tie at U7 pin 3, sized for 2 A | PGND_FR to GND |

**Polarity:** UV_PWM HIGH (5 V) gives INA = 5 x 10 / 11 = 4.55 V, above the 2.3 V threshold, so OUTA goes high and Q5 conducts and the light is on. LOW or an undriven pin: R18 holds INA at 0 V, so the light is off. The chain is non-inverting [fact], as PINS.md requires.

**VDD rail: V8_REG** (rev 2; was VIN_PROT) [pick]. Why V8_REG:
- It is 7.6–8.4 V for every SETUP input from the 9 V adapter's minimum up to the 16.82 V trip maximum (section 2.3). It clears the 4.65 V UVLO maximum by 2.9 V, and stays far under the 18 V recommended maximum. In rev 1 VDD followed VIN_PROT, up to 14.72 V.
- The gate drive no longer depends on which supply is in SETUP, so Q5's and Q8's switching times are fixed (section 6.1).
- It never comes from USB. With SETUP off, VDD = 0, the outputs cannot drive, and R10 and R15 hold both gates low.
- D7 keeps the Mega's own DC jack away from it; R42 holds it under the UVLO if D7 leaks (section 2.4).
- U7 adds about 4.3 mA to U11's load (1 mA plus gate charge (92 + 42) nC x 25 kHz).
- The gate drive is 7.6–8.4 V. CSD18536KCS on-resistance is flat above about 6 V (Fig. 4-7) [fact], so the 10 V figure applies: **1.6 mΩ maximum at 25 °C**, plus 3 % taken for 8 V, gives **1.65 mΩ** (unchanged). NTMFS5C628NL at 7.6 V is about 1.1 x its 10 V figure (Fig. 3) [fact], so 2.4 x 1.1 = **2.64 mΩ** for Q8.

**Why a driver chip at all:** charging the gate through 10 Ω straight from a Mega pin would take up to 50 mA, against the pin's 40 mA absolute maximum [fact].

**Why the CSD18536KCS** [pick] rather than the CSD18532KCS, which was also read:

| | CSD18532KCS (4.2 mΩ max, 62 °C/W, revision note says 65) | CSD18536KCS (1.6 mΩ max, 62 °C/W) |
|---|---|---|
| Q3, Q4 or Q5 at 13.5 A DC, 60 °C air, no heatsink | Tj 170 °C: fails | Tj **84 °C** |

The CSD18536KCS stays for Q3, Q4 and Q5 (the 6–10 A UV path). Price: $4.01 at 10 from Digi-Key (2,118 in stock); LCSC had only 5, at $7.58.

**Rev 2: the five low-current FETs (Q1, Q2, Q6, Q7, Q8) become one smaller, cheaper part: onsemi NTMFS5C628NLT1G** [pick]. Rev 1 used the CSD18536KCS for all eight ("one part type"); in these five places it was far larger than needed.

NTMFS5C628NL [fact, onsemi datasheet Rev 3, Jan 2026]:
- 60 V; VGS ±20 V; Tj up to 175 °C.
- Rds(on) max 2.4 mΩ at 10 V, 3.3 mΩ at 4.5 V. Normalised on-resistance (Fig. 5): about 1.1 at 50 °C, 1.4 at 100 °C, 1.55 at 125 °C.
- VGS(th) 1.2–2.0 V, about −5 mV/°C.
- Ciss 3600 pF, Coss 1700 pF, Crss 28 pF at 25 V (Crss about 500 pF at 0 V, Fig. 7).
- Qg 52 nC at 10 V; Qgs 12 nC, Qgd 4.5 nC, Qg(th) 6.0 nC; plateau about 3.0 V at 50 A. Internal gate resistance: not stated in the text read.
- RθJA 40 °C/W on 650 mm² of 2 oz copper; RθJC 1.3 °C/W. With 1 oz and smaller pads it is worse: **125 °C/W (a minimum-pad figure) is taken below** so the result holds whatever the layout gives.
- IDSS 10 µA at 25 °C. Package DFN5 5 x 6 mm (SO-8FL): pins 1–3 source, 4 gate, 5 and the pad drain.
- Price and stock (2026-12-17): $0.55 at 10, LCSC C145537, 3,697 in stock; $1.33 at 10, Digi-Key, 26,129 in stock.

Others looked at:

| Part | Rds max at 10 V | Price at 10 | Stock | Why not |
|---|---|---|---|---|
| TI CSD18536KCS (rev 1) | 1.6 mΩ | $4.01 (Digi-Key) | 2,118 | 7x the price; TO-220 size |
| TI CSD18531Q5A (5 x 6 SON) | 4.6 mΩ [fact] | $1.26 (LCSC) | 0 at LCSC; TI store out of stock; Mouser shows 7,362 (search snippet only) | not in stock where it was checked live; higher Rds |
| Infineon BSC028N06NS, BSC039N06NS (5 x 6) | datasheets not read | $0.89, $0.99 (LCSC) | 12,769 and 2,792 | not read; the NTMFS is cheaper |

**Heat**, 125 °C/W, 60 °C air, Rds warmed by Fig. 5 [calc2.py section F]:

| Case | Current | Loss per FET | Tj |
|---|---|---|---|
| SETUP guard Q1, Q2: the 9 V adapter at its overload limit until it hiccups (110–150 %) | 3.0 A | 25 mW | 63 °C |
| FRIDGE guard Q6, Q7: the 24 V supply at its assumed limit | 1.5 A | 6 mW | 61 °C |
| Q8 switching at 25 kHz, VDD 7.6 V, 26.4 V + D8 | 1.5 A | 49 mW switching + 18 mW Coss + 7 mW conduction = 73 mW | 69 °C |
| Double fault: S12 in SETUP plus an overload, F1 trip region | 6 A | 105 mW | 73 °C |
| Double fault: S12 in SETUP plus a short, until F1 trips (at most about 13 s, scaled from 10.8 s at 15 A [fact]) | 13.5 A | 0.83 W | 164 °C if it lasted; under the 175 °C maximum [sim] |

Q8's edges: switching charge Qgd 4.5 + (Qgs 12 − Qg(th) 6) = 10.5 nC (figures at 50 A, so on the safe side at 1.5 A); internal RG not stated, 2 Ω taken. Turn-on (7.6 − 2.4) / (7.5 + 10 + 2) = 0.27 A, so 39 ns; turn-off 2.4 / (1 + 10 + 2) = 0.18 A, so 57 ns.

**Inrush and dv/dt with the NTMFS:**
- First plug-in (dv/dt capacitor empty): SETUP 0.58 A typical, 0.75 A max, over 3.5–4.5 ms; Q1 takes ½ x 214 µF x 12.24² = 16 mJ. FRIDGE 0.40 A typical, 0.52 A max, over 14.5 ms; Q6 takes ½ x 221 µF x 26.4² = 77 mJ, an average of 5.3 W. Fig. 11's 10 ms line allows about 9 A at 13 V (about 120 W) [fact, read from the curve at Tc 25 °C]: far inside.
- Re-plug within a few seconds: the ramp is not controlled (section 13, inrush row). The input FET then takes at most ½CV²: 16 mJ (SETUP) or 77 mJ (FRIDGE), over roughly 30–110 µs. 77 mJ in 100 µs is about 770 W at an average of about 13 V. Fig. 11's 500 µs line allows about 66 A at 13 V (about 860 W for 500 µs), and a shorter pulse is allowed more, so it lies inside at Tc 25 °C. The margin at a warm case is [sim].
- VCAP rule (10 x the gate capacitance): 0.47 µF against 2 x 3.6 nF x 10 = 72 nF. Met.

**Drain-to-gate coupling at plug-in (Q8, U7 unpowered, R15 = 10k):**
- The charge through Crss as FR_24V rises 0 → 26.4 V is about 2.9 nC (Fig. 7, read). It lands on Cgs (about 3.6 nF) and drains through R15.
- FR_24V rising with a 1 µs time constant (a hard edge): VGS peaks at **0.71 V**. With 44 µs (cable-limited re-plug): 0.37 V. With the first-plug-in ramp (14.5 ms): 9 mV. [calc2.py section K]
- VGS(th) is at least 1.2 V at 25 °C, about 1.0 V at 60 °C. Margin at least 0.3 V.
- If it were ever exceeded, the fridge strip would glow for a few microseconds: harmless. R15 is the lever, but a weak one for fast edges (4.7k gives 0.68 V at 1 µs), because Cgs takes most of the charge.
- Q1, Q2, Q6 and Q7 are held at SRC by the LM74502 (GATE to SRC 0.4–2 Ω when off [fact]). Their reversed hot-plug stays a bench check (14.2, check 5).

**Package:** the 5 x 6 mm part has its drain pad underneath, so it needs reflow, hot air or a hot plate. The board already has SOT-23-8 (U8–U10) and SOIC-8 (U7) parts. If the boards must be soldered with an iron only, the fallback is rev 1's CSD18536KCS (TO-220) for all eight, at $4.01 each.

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

**Rev 2:** U7's VDD is now V8_REG, 7.6–8.4 V. At 7.6 V the turn-on current is (7.6 − 2.6) / 18.9 = 0.26 A, so t_on = 57 ns. The 25 kHz row becomes **170 mW** switching, Tj **68 °C** at 50 °C air and **79 °C** at 60 °C air [calc2.py section G]. The lower-frequency rows move by under 0.5 °C.

Other heat:
- **Q3 and Q4 at 8 A** (DC, no switching): 0.120 W each, so Tj 57 °C at 50 °C air, 68 °C at 60 °C.
- **At 10.1 A, continuous (what the 7.5 A fuse lets through, rev 2):** Q3 and Q4 0.20 W each, so 62 °C (50 °C air) or 73 °C (60 °C air). Q5 at 25 kHz, VDD 7.6 V: 76 °C or 87 °C.
- **At the supply's 13.5 A limit, now for at most 50 s (the fuse opens):** Q3 and Q4 are 0.36 W each, so 72.5 °C (50 °C air) or 83.8 °C (60 °C air) even if it lasted. Q5 switching at 25 kHz with 60 °C air: 102 °C if it lasted. All are under 125 °C.
- **U7:** (19 + 8) mW of gate drive plus 1 mA x 8.4 V ≈ 0.04 W, at 126 °C/W [fact], so +5 °C.

**The FETs are not the biggest heat source.** At 8 A, worst case (with the 7.5 A fuse the normal load is the 6.0 A reel; 8 A is kept as headroom):

| Source | Heat |
|---|---|
| J2 contacts: 8² x 30 mΩ max [fact] | up to 1.9 W |
| J7 contacts: 8² x 30 mΩ max | up to 1.9 W |
| F2 (7.5 A: cold resistance 10.91 mΩ [fact]; hot is higher, not stated) | about 0.7 W at 8 A (0.39 W at 6 A) |
| Q3 + Q4 + Q5 at 25 kHz | 0.12 + 0.12 + 0.30 W (rev 2: Q5 0.17 W switching at VDD 7.6 V + 0.125 W conduction; rev 1 0.29 W) |
| D4 | 0.19 W |
| **UV section total** | **about 5.2 W** worst; typical contact resistance is lower (not stated) |

- The PP3-002AH and PP3-002BH plugs are rated −25 to 70 °C [fact], and the jacks −25 to 85 °C.
- J2 and J7 sit in the case wall, half outside, but their temperature at 8 A is [to check on the bench] (14.2, check 5).
- The case vents (step 3) must cover the jacks as well as the FETs.

### 4.6 Heatsink

**Not needed** [pick, sim].
- Every FET stays at or below 87 °C at 10.1 A continuous, 102 °C at 13.5 A (now for at most 50 s), and 79 °C at 8 A, with no heatsink in 60 °C air.
- With a typical 20 °C/W clip-on (not chosen; RθJC 0.4 + interface about 0.5 + 20), Q5 at 8 A and 25 kHz would be 50 + 0.29 x 20.9 = 56 °C.
- The layout keeps 5 mm clear around Q3, Q4 and Q5 so a clip-on can be added after bench measurements. The case puts vents over them (plan step 3).

### 4.7 Freewheel diode, bulk capacitors, overshoot

**D4 (SB560).** The lead and strip wiring store energy (taken as 5 µH, not stated). At turn-off the current decays through D4 over t = L x I / V = 5 µH x 8 / 12.6 = 3.2 µs.

| f | D4 average current (½ x 8 x 3.2 µs x f) | D4 loss (about 0.6 V) |
|---|---|---|
| 1 kHz | 13 mA | 8 mW |
| 4 kHz | 51 mA | 30 mW |
| 25 kHz | 0.32 A | 0.19 W |

D4 is rated 5 A, with a 150 A surge rating [fact]. At 10.1 A (rev 2, the fuse's let-through): decay 4.0 µs, average 0.51 A, about 0.30 W at 25 kHz.

**Bulk C15–C17.** The PWM's ripple current at duty D = 0.5 is 8 x √(0.25) = 4.0 A rms. It splits between the bulk capacitors and the supply cable. The model: cable 1 µH and 42 mΩ, bulk 3000 µF with 6 mΩ ESR (neither stated); script `b6calc/ripple3.py`. The cable and bulk resonate at 1 / (2π √(1 µH x 3 mF)) = **2.9 kHz**.

| f | Bulk capacitors | Supply cable |
|---|---|---|
| 1 kHz | 2.85 A rms | 2.91 A rms |
| 2 kHz | 3.61 A rms | 1.97 A rms |
| 4 kHz | 3.96 A rms | 1.06 A rms |
| 25 kHz | 3.99 A rms (1.33 A per capacitor, 51 % of 2.6 A) | 0.14 A rms |

- The rating's frequency multiplier at 25 kHz is not stated [to check: Panasonic FR table].
- At the real 6 A reel, the 25 kHz ripple is 3.0 A rms.
- At 10.1 A (rev 2, the fuse's let-through): 5.05 A rms, 1.68 A per capacitor, 65 % of 2.6 A.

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
| J3 | **Designed for a 5.5 mm barrel plug** (rev 2): the fridge adapter's round plug looks like the common 5.5 mm type (FACTS §3b). Footprint: Same Sky PJ-063AH / PJ-063BH, which share one footprint and differ only in the centre pin (2.0 or 2.5 mm) [fact]. **The exact part stays OPEN** until the adapter's plug is measured (14.1). **Voltage rating:** the PJ-063 jacks are rated 24 V DC [fact], so J3 runs at its label with the nominal 24 V supply and above it at the assumed +10 % (26.4 V). The final J3 part should be a same-size jack rated 30 V or more if one fits [to check], or the PJ-063 kept on the strength of its 500 V AC withstand rating [fact] as a [pick]. Label "FRIDGE 24V IN" | centre = FR_IN, sleeve = PGND_FR (polarity [to check] from the adapter's label) |
| F3 | Bourns **MF-R185**, 30 V. Hold 1.85 A at 23 °C, 1.42 A at 50 °C, 1.26 A at 60 °C; trip 3.70 A; max time to trip 8.7 s at 9.25 A [fact] | FR_IN to FR_IN_F |
| D3 | SMBJ28CA | FR_IN_F to PGND_FR |
| C19 | 1 µF 50 V X7R | FR_IN_F to PGND_FR |
| U10 | TI LM74502DDFR | 1 EN/UVLO = FR_IN_F; 2 GND = PGND_FR; 3 NC; 4 VCAP = VCAP_FR; 5 VS = FR_IN_F; 6 GATE = GATE_FR; 7 OV = OV_FR; 8 SRC = SRC_FR |
| C20 | 0.47 µF 25 V X7R | VCAP_FR to FR_IN_F |
| R12 | **255k** 1 % 100 ppm 0805 (rev 2; was 243k 0.1 %) | FR_IN_F to OV_FR |
| R13 | 10.0k 1 % 100 ppm 0805 (rev 2; was 0.1 %) | OV_FR to PGND_FR |
| C21 | 10 nF 50 V | OV_FR to PGND_FR |
| Q6 | onsemi NTMFS5C628NLT1G (input side) (rev 2; was CSD18536KCS) | drain = FR_IN_F, source = SRC_FR, gate = GATE_FR |
| Q7 | onsemi NTMFS5C628NLT1G (output side) (rev 2) | drain = FR_24V, source = SRC_FR, gate = GATE_FR |
| D18 | 1N4148 (dv/dt diode) | anode = GATE_FR, cathode = DVDT_FR_D |
| R40 | 1k | DVDT_FR_D to DVDT_FR |
| C33 | 33 nF 50 V X7R. Inrush 60 µA x 221 µF / 33 nF = 0.40 A (0.52 A at I_GATE 77 µA); ramp 26.4 x 33 nF / 60 µA = 15 ms | DVDT_FR to PGND_FR |
| R41 | 10M | DVDT_FR to PGND_FR |
| C22 | 220 µF 50 V low-ESR electrolytic. Ripple at 25 kHz, 1 A, D = 0.5 is 0.41 A rms. Rev 1's candidate, Panasonic EEU-FR1H221, is out of stock at LCSC and Digi-Key (Digi-Key: backorder, 37-week lead time). **Rev 2 candidate: Nichicon UHE1H221MPD**, 1.05 A at 100 kHz, 10 x 16 mm, 5 mm pitch, 105 °C, $0.46 at 10, Digi-Key 63,321 in stock [fact, Digi-Key page] | FR_24V to PGND_FR |
| C23 | 1 µF 50 V X7R, next to D8 and Q8 | FR_24V to PGND_FR |
| F4 | Bourns MF-R185 (output fuse; see 5.3) | FR_24V to FR_OUT_P |
| J12 | **Amass XT30PW-F** (rev 2; was OPEN): 2-pin female XT30, right angle, PCB. 15 A rated (30 A instantaneous), 500 V DC, contact resistance 0.80 mΩ, −20 to 120 °C, 1000 cycles [fact, Amass spec V1.2]. Keyed housing. Label "FRIDGE OUT 24V" (section 5.4) | + = FR_OUT_P, − = FR_SW (switched minus, NOT ground) |
| Q8 | onsemi NTMFS5C628NLT1G (the switch) (rev 2; was CSD18536KCS) | drain = FR_SW, source = PGND_FR, gate = FR_GATE |
| R14 | 10 Ω 0.25 W | FR_DRV_OUT (U7 OUTB) to FR_GATE |
| R15 | 10k | FR_GATE to PGND_FR |
| D8 | SB560 (freewheel). **Cathode on FR_24V, upstream of F4** (see 5.3) | anode = FR_SW, cathode = FR_24V |
| LED3 | warm-white or yellow 3 mm LED, "FRIDGE PWR" [pick] | anode = LED3_A, cathode = PGND_FR |
| R16 | 10k 0.25 W: (26.4 − 2) / 10k = 2.4 mA, 60 mW | FR_24V to LED3_A |
| TP7, TP9 | test points | FR_24V, FR_GATE |

### 5.2 Window and heat

- **Over-voltage window, rev 2: R12 = 255k, R13 = 10.0k, 1 %** (spread 1.35 %), k = 26.50 (25.821 to 27.198):
  - Trip **30.08 / 33.12 / 36.28 V**; release **27.45 / 30.29 / 33.26 V** (min/typ/max).
  - Rev 1 (243k at 0.1 %): trip 29.37–33.87 V, release ≥ 26.80 V. With 243k at 1 % the release minimum would fall to 26.21 V, under 26.4 V, so the value moves up to 255k.
  - The 24 V supply at +10 % (26.4 V; tolerance not stated) is 3.68 V under the lowest trip point.
  - After a plug-in spike it releases, since 26.4 V is under the lowest release point of 27.45 V: margin **1.05 V** (rev 1: 0.4 V).
- **What bounds the top, and why 0.1 % is not needed:**
  - Nothing in scope needs the cut-off's upper end. None of the owner's supplies is above 26.4 V. F3 and F4 are rated 30 V and D3 starts to conduct at 31.1 V (VBR min) [fact], so supplies above 30 V are out of scope.
  - The LM74502's own spread forbids a tight top anyway: trip max / release min is at least 1.333 / 1.063 = 1.254 even with perfect resistors. With release held at 26.4 V or more, the trip maximum is at least 33.1 V, above D3's 31.1 V, whatever the tolerance.
  - So 1 % parts are used. 0.1 % would only move the trip maximum from 36.28 V to 35.48 V.
- **12 V or 9 V pushed into FRIDGE IN:** below the trip point, so it passes. The 24 V strip just stays dark or dim, which is harmless. If J3's size lets the 10 A supply in, F3 protects the copper against a fault (trips at 3.7 A within seconds).
- **Heat at 1 A** (rev 2, NTMFS5C628NL; the 1.5 A case is in section 4.4):
  - Conduction: Q6 and Q7 (driven by the LM74502's pump, at least 10.3 V): 1² x 2.4 mΩ x 1.1 = 2.6 mW each; Q8 (driven at 7.6 V): 1² x 2.64 mΩ x 1.1 = 2.9 mW.
  - Q8 switching at 25 kHz (edges 39 + 57 ns at VDD 7.6 V): ½ x 27 x 1 x 96 ns x 25 kHz = 32 mW, plus Coss 18 mW and conduction 3 mW, so 53 mW: Tj ≈ 50 + 125 x 0.053 = 57 °C (67 °C at 60 °C air) [calc2.py section F].
  - D8: under 50 mW.
  - F3 at 1 A: 1 x 0.11 Ω (R1max) = 0.11 W.
- **Copper:** at least 1.5 mm at 1 oz (2.5 A with a 20 °C rise needs 0.70 mm).

### 5.3 Why F4 and where D8 connects

- J12 (an XT30 socket, rev 2) takes no barrel plug, so a supply can reach FRIDGE OUT only on bare wires (or on a home-made XT30 lead).
- If the 12 V 10 A supply is wired in reversed, D8 conducts its full 13.5 A. With D8's cathode on FR_24V (upstream of F4), that current also passes through F4. F4 trips in at most about 8.7 x (9.25 / 13.5)² = 4.1 s (scaled from the 8.7 s at 9.25 A figure), and D8 carries about 10 W until then [sim: D8 junction].
- If D8's cathode were on FR_OUT_P instead, F4 would be bypassed.
- In normal use, F4 carries the strip current (1 A, 0.1 W) and also sits in the freewheel loop. It holds 1.26 A at 60 °C.

### 5.4 Fridge connections: J3, J12, the fridge lead and the strip end (rev 2)

**What the board replaces** [fact, FACTS §3b]: the kit's chain is adapter → barrel joint (black plug with ferrite into a white-sleeved socket lead) → white box "INPUT DC 5-24V" → lead into the case → second barrel joint (white-sleeved plug into a black socket) → strip in its aluminium channel. The board replaces the white box. FACTS does not say whether the white box's lead comes off the box, so **the design does not reuse it**: the board gets its own lead.

**J3 FRIDGE IN:** the adapter's own plug goes straight into J3 (section 5.1): a 5.5 mm jack, PJ-063AH or PJ-063BH on one footprint, exact part OPEN until the plug is measured. The adapter's 24 V reaches only the fridge guard. If it is pushed into J1 or J2 instead, the cut-offs block it (rows 5 and 11).

**J12 FRIDGE OUT and the fridge lead** [pick]:
- J12 = Amass XT30PW-F (female, on the board). The live side of every joint is the female half.
- **Fridge lead:** XT30U-M (male) at the board end → 18 AWG 2-core (1 A; length set in the case step) → XT30U-F (female) at the strip end.
- **Pigtail kept permanently on the fridge strip:** a short lead with a 5.5 mm barrel plug that fits the strip's black socket at one end and an XT30U-M at the other. The barrel joint is pushed home and locked with adhesive-lined heat-shrink over both halves.
  - The plug's inner size (2.1 or 2.5 mm) and the polarity of the original lead are [to check on the bench] with a meter on the white box's lead before it is retired. The XT30's keyed housing then carries that polarity.
  - Option: cut the strip's black socket off and solder the XT30U-M straight on. That is more permanent, but it modifies the kit.
- Labels and colours [pick]: the fridge lead and pigtail get "24 V FRIDGE" labels and yellow heat-shrink. The UV lead gets "12 V UV" labels and violet heat-shrink. The case labels at J7 and J12 match.

**(a) Every supply plug into J12 is harmless:** no barrel plug can enter an XT30 socket. A supply reaches J12 only on bare wires pushed into the contacts. Those are rows 21–25, unchanged (section 11).

**(b) The UV lead never fits J12, and the fridge lead never fits J7:**
- The UV lead ends in barrel plugs (PP3-002BH to the board, PP3-002AH to the strip). Neither enters an XT30 socket.
- The fridge lead ends in XT30 halves. Neither enters J7 (or J1, J2, J3), which are barrel sockets.

**(c) The strip-end swap** (a fridge lead into the UV strip's 5.5 x 2.1 socket would put 24 V on it):
- The fridge lead's strip end is an XT30U-F. It cannot enter the UV strip's barrel socket.
- The UV lead's strip end (a 5.5 x 2.1 plug) cannot enter the fridge pigtail's XT30U-M.
- The fridge strip's own barrel socket is occupied by the pigtail.

**What the board cannot prevent** (wiring and labelling only):
- The fridge adapter's own plug pushed straight into the UV strip's socket, bypassing the board, if the sizes match. The UV strip has a female socket at **both** ends (FACTS §2), so the unused end is also open. Mitigation [pick]: label the fridge adapter "24 V FRIDGE ONLY", and close the UV strip's unused end with a cap or blind plug.
- Someone removing the heat-shrunk pigtail and moving it to the UV strip.
- A home-made XT30 lead from some other supply.

---

## 6. Dimming frequency: 25 kHz [pick, sim]

Timer4 runs D6 (OC4A) and D7 (OC4B) together: fast PWM, ICR4 = TOP = **639**, prescaler 1, so 16 MHz / 640 = **25.0 kHz**, with 640 steps [fact, FACTS §5].

| Reason | 1 kHz | 4 kHz | 25 kHz |
|---|---|---|---|
| Q5 heat at 8 A, 50 °C air, no heatsink (4.5) | 57.8 °C | 59.1 °C | 67.7 °C (rev 2, VDD 7.6 V: 68 °C) |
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
  - One step is 62.5 ns. That is about the same as Q5's switching edges (57 + 72 ns at the rev 2 gate drive), so the first steps give partly-formed pulses. B.5 found "duty 1 stays dark".
  - The code needs a minimum duty (section 6.1).
- **O1, decided: 25 kHz.** The simulation still checks it (list below).

**What the simulation must confirm [sim]:**
1. Q3, Q4 and Q5 junction temperatures at 8 A, 10.1 A (continuous) and 13.5 A (50 s), and D4's, with no heatsink in 50 °C and 60 °C air, across the whole duty range.
2. Ripple current in each of C15–C17 against the Panasonic rating corrected for frequency.
3. Coupling into the speaker band:
   - the ground voltage across NT1 between GND and PGND_UV;
   - the +5V_SFX ripple when the UV is fading;
   - magnetic pick-up between a UV lead and a speaker pair over 0.5 m, at 1, 4 and 25 kHz.
4. Drain overshoot of Q5 and Q8 under 40 V (two-thirds of 60 V), including lead inductance up to 5 µH.
5. Ringing at OV_UV and OV_FR under PWM against the trip points, so there are no nuisance trips.
6. Low-duty linearity: the duty at which light output starts, and steps more than half a step off a straight line. Rev 2: confirm DUTY_MIN (section 6.1) with a strip model that includes the lead inductance.
7. Inrush at the first plug-in for all three inputs, against 1 A, and the uncontrolled re-plug case. **Rev 2 correction:** rev 1's "about 10 A for 4 ms on UV" was wrong; the re-plug current is set by the source and cable, and the input FET takes up to ½CV² (section 13, inrush row). Whether the gates stay at SRC during a reversed hot-plug depends on the LM74502's internals, so it is a bench check (14.2), not a simulation item.
8. The fridge strip at 25 kHz, in case it has constant-current chips inside [to check on the bench].
9. (rev 2) U11's junction at 12.24 V in, 0.2 A out, in 60 °C air, on the real copper (target ≤ 125 °C; the estimate is 122 °C).

### 6.1 Minimum duty for a smooth fade (rev 2) [sim]

At TOP 639 one count is 62.5 ns. Gate drive is now fixed at 7.6–8.4 V (U11). The table gives the time each FET is **fully on** (gate past the end of its plateau, the turn-off delay included) for a gate pulse of n counts. Model: driver resistance (ROH 7.5 Ω on, ROL 1 Ω off) + 10 Ω + internal RG, with each FET's gate-charge curve [calc2.py section J]. U7's own delay (up to 27 ns [fact]) shifts both edges.

| n | Gate pulse | Q5 (CSD18536KCS) at 7.6 V / 8.4 V | Q8 (NTMFS5C628NL) at 7.6 V / 8.4 V |
|---|---|---|---|
| 1 | 62.5 ns | **0 / 0 ns** (never fully on: stays on its plateau) | 49 / 61 ns |
| 2 | 125 ns | 39 / 69 ns | 141 / 152 ns |
| 3 | 188 ns | 146 / 175 ns | 214 / 226 ns |
| 4 | 250 ns | 234 / 262 ns | 282 / 294 ns |
| 5 | 313 ns | 313 / 340 ns | 348 / 359 ns |
| 6 | 375 ns | 386 / 413 ns | 411 / 423 ns |
| 7 | 438 ns | 456 / 483 ns | 475 / 486 ns |
| 8 | 500 ns | 524 / 551 ns | 538 / 549 ns |
| 9 | 563 ns | 590 / 617 ns | 600 / 612 ns |
| 10 | 625 ns | 655 / 682 ns | 663 / 674 ns |

What this shows:
- **Q5 at 1 count** never turns fully on. It passes a partly-formed pulse whose size depends on its threshold, so it varies from board to board and with temperature. At 2 counts it is fully on for 39–69 ns; from 3 counts on, each count adds 63–110 ns. Output rises steadily from 2 counts.
- **Q8** is fully on from 1 count.
- **The lead matters more than the FET for the UV** (5 µH taken, not stated, as in section 4.7). Even with the whole 12.24 V across the lead, the strip current needs L x I / V = 3.3 µs (about 52 counts) to reach 8 A, or 2.5 µs (39 counts) for 6 A. In practice it is slower, because the strip itself takes most of the voltage. Below about 50 counts (8 %) the light therefore grows roughly with n², not n: the bottom of the fade is very dim and then steep.
- The fridge lead's inductance is not stated either. With 2 µH taken, 1 A builds in 76 ns (about 1 count), so the fridge is nearly linear.
- **Flicker:** every 25 kHz period gives the same pulse, because the gate drive is regulated and the UV supply is ±2 %. So the bent bottom of the curve does not flicker. Visible steps at the bottom are the remaining issue.

**Code limit (into section 13)** [pick, sim]:
- **DUTY_MIN = 4 counts (250 ns, 0.63 %)** on both OCR4A (UV) and OCR4B (fridge). The code writes either 0 or at least 4, never 1–3. That covers Q5's partly-formed zone (1–2 counts) with 2 counts to spare. The fridge alone would need only 2; one value keeps the code simple.
- A fade starts at DUTY_MIN, not at 1, through a duty-to-light table (gamma) measured on the bench with the real strip and lead.
- Optional: at the bottom, alternate between two neighbouring counts from one 1 ms tick to the next to hide the coarse steps. Never alternate between 0 and a count below DUTY_MIN.
- The simulation must confirm, with the strip and lead modelled: that output rises with every count from DUTY_MIN up, that the DUTY_MIN pulse is the same from cycle to cycle, and the count where light first shows.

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
- Slow-ramp maximum: 16.82 x 0.18 = 3.03 V, under 5 V (rev 2; rev 1: 14.72 V gave 2.65 V).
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
  - The fridge section sits beside the UV section. The SETUP section (J1, U8, U3, U5, and U11 with its 600 mm² of tab copper) is near the Mega's power header.
  - The sound board is over the Mega's left half. J10 and J11 are next to it. J4, J5, J6 and J8 are on the opposite long edge from the power jacks.
  - SW3, SW4 (VOL±) and SW2 (DIP) sit under the lid, reachable.
- **Tall parts:** C15–C17 are 20 mm tall and the TO-220s about 20 mm with their tabs. The case height must allow at least 25 mm above our board.

---

## 11. Mis-plug matrix

**Supplies:**
- **S9:** 9 V 2 A, Mean Well GST18A09-P1J, 5.5 x 2.1 mm plug [fact].
- **S12:** Waveform 12 V 10 A, 5.5 x 2.1 mm per its datasheet [to check by photo], limit 13.5 A.
- **S24:** fridge supply, 24 V 1 A, a round barrel plug that looks like the common 5.5 mm type (FACTS §3b); the inner size is not measured. Current limit not stated (about 1.5 A assumed). **Rev 2: the rows assume it can enter any 5.5 mm socket**, and the three input guards stay, sized for any plug size.

**Polarity:** all three are taken as centre-positive [to check from the labels]. So a "reversed" row needs a centre-negative supply, a reversing adapter, or bare wires. It is still answered.

**Plug-size impossibilities:**
- S9 and S12 cannot enter J7 UV OUT: a 2.1 mm hole cannot go over a 2.5 mm pin.
- No barrel plug enters J12 (an XT30 socket, rev 2).
- The fridge lead's XT30 plug enters no barrel socket (J1, J2, J3, J7); the UV lead's barrel plugs do not enter J12 (section 5.4).

| # | Supply → socket | Possible? | What happens | Why harmless (part) | Number |
|---|---|---|---|---|---|
| 1 | S9 → J1 SETUP | normal | runs | | VIN_PROT ≥ 8.27 V; VIN_MEGA ≥ 7.18 V |
| 2 | S9 reversed → J1 | adapter or wiring only | U8 off; Q2's body diode blocks | Q2, U8 (VS rated to −65 V) | leakage ≤ 150 µA |
| 3 | S12 → J1 | **yes** (same 2.1 plug) | **rev 2: passes and runs normally, fully harmless, also left there for good.** VIN_MEGA stays at 8.2 V or less (U11). After any transient trip U8 switches back on (release ≥ 12.75 V > 12.24 V). The code may flag it (VIN_SENSE) | U11 (26 V rated) and D7; U8 trip ≥ 13.98 V | U11 1.24 W: 112 °C at 50 °C air, 122 °C at 60 °C (0.2 A ceiling); 89 °C / 99 °C at 0.1 A. Mega regulator 85 °C at 50 °C air (0.1 A). Rev 1: 126 °C, "not for continuous use" |
| 4 | S12 reversed → J1 | adapter only | blocked | Q2 | |
| 5 | S24 → J1 | yes, if its plug is 5.5 x 2.1 (taken as possible) | U8 never turns on (over-voltage) | U8 trip ≤ 16.82 V; D1 off below 31.1 V; Q1 rated 60 V | ≥ 4.78 V margin to 21.6 V |
| 6 | S24 reversed → J1 | adapter only | blocked | Q2 | VS −26.4 V within the −65 V rating |
| 7 | S12 → J2 UV IN | normal | | | |
| 8 | S12 reversed → J2 | adapter only | blocked | Q4, U9 | |
| 9 | S9 → J2 | yes | 9 V on the UV strip: dark or very dim | UV LEDs need about 3 x 3.3 V per segment (not stated) | ≤ 9.45 V |
| 10 | S9 reversed → J2 | adapter only | blocked | Q4 | |
| 11 | S24 → J2 | yes, if its plug fits J2 (taken as possible) | U9 never turns on; **the 12 V strip never sees 24 V** | U9 trip ≤ 16.82 V | ≥ 4.78 V margin to 21.6 V |
| 12 | S24 reversed → J2 | adapter only | blocked | Q4 | |
| 13 | S24 → J3 FRIDGE IN | normal | | | trip ≥ 30.08 V; release ≥ 27.45 V |
| 14 | S24 reversed → J3 | adapter or wires | blocked | Q7, U10 | |
| 15 | S9 → J3 | if J3 is the 2.0 mm-pin PJ-063AH | 9 V on a 24 V strip: dark | | |
| 16 | S12 → J3 | if J3 is the 2.0 mm-pin PJ-063AH | 12 V: strip dark or dim | F3 protects the copper against faults | F3 trips at 3.7 A |
| 17 | S9 or S12 reversed → J3 | adapter only | blocked | Q7 | |
| 18 | S9 or S12 → J7 UV OUT | **impossible, if both plugs really are 2.1 mm** (S9 [fact]; S12 [to check by photo]) | If S12's plug turns out to be 2.5 mm and it enters J7: the right way round, C15–C17 charge to about 11.5 V through Q5's body diode, which is harmless (as row 19). Reversed (needs centre-negative): D4 (5 A) sits straight across a 13.5 A supply until the supply shuts off. **Not shown harmless**, which is why J7 changes to a terminal block in that case (14.1) | 2.1 mm plug hole against a 2.5 mm pin | |
| 19 | S24 → J7 | only if its plug is 5.5 x 2.5 | 24 V across UV_12V and UV_SW. C15–C17 charge through Q5's body diode to 23.3 V. The UV strip is not connected (the socket is occupied). If S12 is also in J2, U9 sees its input pushed up through the FETs and trips | C15–C17 rated 35 V; R11 sized for 24 V; Q4's body diode blocks back to J2 | 23.3 V < 35 V. R11: 100 mW of 250 mW |
| 20 | S24 reversed → J7 | needs a centre-negative 2.5 mm supply | D4 conducts S24's limited current | D4 is 5 A | about 1.5 A x 0.5 V = 0.75 W |
| 21 | S24 → J12 FRIDGE OUT (bare wires) | wires only (rev 2: J12 is an XT30 socket; no barrel plug fits, section 5.4) | FR_24V charged to 24 V | C22 50 V; Q7's body diode blocks | |
| 22 | S24 reversed → J12 (wires) | wires only | D8 and F4 carry S24's limit | D8 5 A | about 0.75 W |
| 23 | S12 → J12 (wires) | wires only | 12 V on FR_24V | | |
| 24 | S12 reversed → J12 (wires) | wires only | D8 carries 13.5 A until F4 trips (D8's cathode is upstream of F4) | F4, D8 surge rating 150 A | F4 trips in ≤ about 4 s; D8 at about 10 W for that time [sim] |
| 25 | S9 either way → J12 (wires) | wires only | as rows 21–22 at 9 V and 2.2–3 A | D8 | ≤ 2 W |
| 26 | S9 → the Mega's own DC jack | covered by the case | the Mega runs from its jack (through M7); VIN_MEGA ≈ 8.3 V | **D7** (rev 2: now between V8_REG and VIN_MEGA) blocks back-feed, so U7, U11, U3 and U5 are not fed. Its leakage goes into R42 | V8_REG ≤ 2.9 V at 60 °C, under U7's 3.7 V start threshold |
| 27 | S12 → the Mega's jack | covered by the case | the Mega runs; its regulator is hot: (11.3 − 5) x 0.1 x 110 = +69 °C | D7, R42 | D7 reverse ≤ 11.3 V |
| 28 | S24 → the Mega's jack | **covered by the case (no opening)** | the Mega's regulator (15 V absolute) is destroyed. Our board is safe | D7 blocks: 23.3 V reverse with SETUP off, 23.3 − 7.6 = 15.7 V with SETUP on, against 40 V. U11 never sees it | owner accepts "covered by the case" |
| 29 | Any reversed → the Mega's jack | covered | M7 on the Mega blocks [fact] | | |
| 30 | The UV lead's 2.5 mm plug pushed into J1, J2 or J3 | yes, a loose fit | no source on the lead, so nothing happens | | |
| 32 | (rev 2) The UV lead (either end) → J12 | **impossible**: barrel plugs do not enter an XT30 socket | | J12's shape | |
| 33 | (rev 2) The fridge lead → J7 (or J1, J2, J3) | **impossible**: an XT30 plug does not enter a barrel socket | | J7's shape | |
| 34 | (rev 2) The fridge lead's strip end → the UV strip's 5.5 x 2.1 socket | **impossible**: an XT30U-F does not enter a barrel socket | | section 5.4 | |
| 35 | (rev 2) The UV lead's strip end → the fridge strip | **impossible** while the pigtail is fitted: the UV lead's barrel plug does not enter the pigtail's XT30U-M. (If the pigtail were removed: 12 V on a 24 V strip, dark or dim, harmless) | | pigtail | |
| 36 | (rev 2) The fridge strip's pigtail → J12 directly (no lead) | yes | the fridge strip on its own output: correct use | | |
| 37 | (rev 2) S24's own plug → the UV strip's socket, bypassing the board | **possible if the sizes match; the board cannot prevent it** | 24 V on the 12 V strip | labels only: "24 V FRIDGE ONLY" on the adapter; cap the UV strip's unused end (section 5.4) | |
| 38 | (rev 2) The UV lead's strip end (5.5 x 2.1 plug) → J3, with its board end in J7 and S12 in J2 | only if J3 is the 2.0 mm-pin PJ-063AH (a 2.1 mm plug cannot pass PJ-063BH's 2.5 mm pin) | UV_12V feeds FR_IN: 12 V into the fridge guard, which passes it (as row 16); the fridge strip is dark or dim. The return runs from PGND_FR through NT2 and NT1 to PGND_UV, or through the lead's sleeve and Q5 when Q5 is on | U10 and Q6/Q7 (below the trip point); F3; NT1, NT2 sized for 2 A | at most the fridge strip's current at 12 V (under 1 A, not stated) |

**Rows 21–25, rechecked for rev 2:** unchanged. J12 is now an XT30 socket, so each row needs bare wires pushed into its contacts (or a home-made XT30 lead). The parts these rows rely on did not change: D8, F4, and C22's 50 V rating.
- In rows 21 and 23 (the right way round), Q7's body diode blocks back to FR_IN. The supply charges C22 through F4, and the loop closes through Q8's body diode (FR_24V → C22 → PGND_FR → Q8's body diode → FR_SW). That body diode carries only C22's charge (at most ½ x 220 µF x 26.4² = 77 mJ) and LED3's few mA.
- In rows 22 and 24 (reversed), the loop is D8 and F4 only. Q8 is off, its body diode is reverse-biased, and its VDS is at most about 27 V against 60 V.

**Two supplies at once** (reported, not required): S24 in J7 with S12 in J2.
- U9 conducts in both directions while on, so S24 lifts UV_IN.
- The OV trip opens within 1 µs. Q4's body diode then blocks.
- VCAP stays charged, so U9 turns back on within microseconds (5–10 µs [fact]) once UV_IN falls below the release point. The board hiccups at a rate set by the two supplies' output capacitors.
- S12's output sees at most about 14.0–16.8 V in short bursts (rev 2 window), limited by S24's current of about 1.5 A [sim].

**Row 31 (lead in the wrong socket).** The UV lead's 2.1 mm strip end is pushed into J1 while its 2.5 mm end is in J7, with S12 in J2.
- UV_12V then feeds VIN_SETUP, so this is row 3 again: the board runs from 12 V.
- The board's return current (about 1.4 A) goes from GND to PGND_UV through NT1 (or through J1's sleeve, the lead and Q5 when Q5 is on).
- **NT1 and NT2 are therefore sized for 2 A**: at least 1 mm of 1 oz copper (rev 2; 0.78 mm carries 2 A with a 10 °C rise).
- Harmless, as row 3 (now fully harmless, rev 2).

---

## 12. Partial power

| State | What the board does | Why |
|---|---|---|
| **Mega off (SETUP off), light supplies on** | Both lights off. UV_12V and FR_24V are live, and LED2 and LED3 glow | U7 has VDD = 0. R10 and R15 hold the gates at 0 V. Drain-to-gate coupling at plug-in: the rails ramp under the dv/dt control (0.27 V/ms for UV), so Crss 39–51 pF x dV/dt is about 15 nA into 10k, which is nothing. **Rev 2, Q8 (NTMFS5C628NL), by charge** (about 2.9 nC through Crss as FR_24V rises to 26.4 V, onto Cgs of about 3.6 nF, draining through R15): 9 mV on the first-plug-in ramp; 0.37 V on a cable-limited re-plug edge; 0.71 V on a 1 µs edge; against VGS(th) ≥ 1.2 V (about 1.0 V at 60 °C) (section 4.4). Q5's re-plug edge is slow (84 mΩ of cable taken x 3 mF ≈ 0.25 ms) [sim] |
| **SETUP on, Mega in reset or bootloader** | Lights off; rings idle; sound board idle | R18 and R20 (plus U7's internal 120k) hold INA and INB low. R21–R23 hold the ring buffer inputs low. Mega pins are inputs, so the pull-low diodes stay off |
| **USB only (SETUP off)** | The Mega runs from USB (500 mA polyfuse [fact]). Buttons, VOL± and DIP work. No sound, no rings, no lights | +5V, +5V_SFX, VIN_PROT and V8_REG are all 0 V (the OKIs and U11 are fed only from VIN_PROT) |
| USB only: back-powering through data lines | **None** | RING*_DATA HIGH goes into U4, which is unpowered: II ≤ 1 µA at 5.5 V with VCC = 0 [fact]. Nothing reaches the ring or its supply. U4's unpowered output drives nothing into R24–R26 |
| USB only: why not series resistors alone | | Without a buffer, a resistor from the Mega would have to be under about 1k to carry 800 kHz data over 2 m (τ = R x 215 pF < 0.2 µs). It would then push (5 − 0.6) / 1k ≈ 4.4 mA into each ring's input clamp and partly power the ring. No single value does both jobs, so U4 does it |
| USB only: sound board lines | No back-power | D18 HIGH reverse-biases the 2217's own RX diode. Mega HIGH on D27–D33 reverse-biases D9–D15. U6 (on +5V_MEGA) sees 0 V inputs held by R27 and R28, and outputs LOW |
| USB only: lights | Off | U7 has no VDD; gates pulled down |
| USB only: VIN_SENSE | 0 V | The code knows there is no SETUP power |
| **SETUP alone** | The show runs with dark UV and fridge (their rails are dead) | |
| **UV supply alone** | UV_12V is live (LED2). Nothing else is powered. Strip off | Q5 off (R10). The only current is Q5's IDSS of 1 µA max [fact] |
| **Fridge supply alone** | FR_24V is live (LED3). Strip off | Q8 off (R15). Q8's IDSS is 10 µA max at 25 °C [fact] |
| **SETUP and USB** | The Mega takes VIN (rev 2: VIN_MEGA ≥ 7.18 V > 6.6 V), so USB power is disconnected [fact; to check on the ELEGOO board, plan check 3] | |

---

## 13. Limits the later tests must hold the design to

| Item | Limit | Source |
|---|---|---|
| SETUP cut-off (rev 2, 1 %) | trip 13.98–16.82 V, release ≥ 12.75 V. Must pass 9.45 V and the adapter's own 12.6 V clamp; must pass 12.24 V and switch back on after any transient (release > 12.24 V); must block ≥ 21.6 V | 2.2 |
| UV cut-off (rev 2, 1 %) | trip 13.98–16.82 V, release ≥ 12.75 V. Must pass 12.24 V plus 0.15 V load dump; must block ≥ 21.6 V; UV_12V ≤ 16.9 V in every row | 4.2 |
| FRIDGE cut-off (rev 2, 1 %) | trip 30.08–36.28 V, release ≥ 27.45 V. Must pass 26.4 V | 5.2 |
| Divider resistors | 1 %, 100 ppm/K or better; no 0.1 % part needed | 2.2, 4.2, 5.2 |
| LM74502 | VS −65 to 65 V; GATE − SRC ≤ 15 V; OV and EN ≥ −0.3 V (or ≥ VS when VS ≤ 0); OV off within 1 µs | [fact] LM74502 table 6.1 |
| Inrush at plug-in | **On the first plug-in after at least 10 s off:** SETUP ≤ 1 A (0.75 A at I_GATE max), UV ≤ 1.5 A (1.05 A), FRIDGE ≤ 1 A (0.52 A). **Re-plug within a few seconds (rev 2 correction):** the dv/dt capacitor is still charged (R x C: SETUP 0.22 s, UV 2.2 s, FRIDGE 0.33 s; three times that to empty), so D16–D18 stay off. While the output rises, the input FET (Q1, Q3, Q6) is a source follower: its VGS stays put, so I_GATE charges only that FET's Cgd, a few nC, in tens to hundreds of µs. The ramp is then set by the supply and its cable, not by the board. Rev 1's "60 µA / (2 x 8.8 nF) = 3.4 V/ms, about 10 A for 4 ms on UV" was wrong. Limits: the input FET's energy ≤ ½CV², i.e. Q1 16 mJ, Q6 77 mJ, Q3 0.22 J, each inside its SOA [sim]; F2's I²t on a UV re-plug about 2.7 A²s (cable taken as 2 x 42 mΩ, not stated) against 60 A²s melting [fact]. Whether the UV supply's 13.5 A shut-off acts on a re-plug is a bench check (14.2). After an over-voltage trip the rail stays charged, so there is no inrush | 2.1, 4.2, 4.4, 5.1 [sim] |
| Gates during a reversed hot-plug | stay at SRC (FETs off) | depends on the LM74502's internals: [to check on the bench] (14.2) |
| VIN_PROT | ≥ 7.0 V at 1.78 A from an 8.55 V adapter (OKI minimum); estimate 8.27 V | 2.3 |
| U11 (rev 2) | input ≤ 26 V continuous, ≤ 60 V for 100 ms; output 7.6–8.4 V; Tj ≤ 125 °C at 12.24 V in and 0.214 A out in 60 °C air (estimate 122 °C); output capacitor ≥ 10 µF with ESR 0.01–3 Ω | 2.1, 2.3 [fact, sim] |
| V8_REG with SETUP off | ≤ 3.7 V (U7's lowest start threshold) while the Mega's own jack is fed; estimate ≤ 2.9 V at 60 °C (R42) | 2.4 |
| VIN_MEGA (rev 2) | 7.0–8.4 V for every SETUP input from 8.55 V to 16.82 V (estimate 7.18–8.2 V; ≥ 6.6 V for the USB switch-over in every case); ≤ 15 V absolute (reachable only through the Mega's own jack, rows 27–28) | 2.3, FACTS §5 |
| +5V, +5V_SFX | 4.8–5.2 V; ≤ 1.5 A each (worst 1.263 A and 1.0 A); output capacitance within Murata's limit (ESR ≥ 0.01 Ω, ≤ 3300 µF) | 3 |
| +5V_MEGA load from our board | ≤ 10 mA (worst 7.4 mA) | 3.4 |
| Mega I/O pin | −0.5 to VCC + 0.5 V; ≤ 40 mA DC; reads LOW ≤ 0.3 VCC, HIGH ≥ 0.6 VCC; leakage ≤ 1 µA; pull-up 20–50k | [fact] ATmega2560 §31 |
| Button clamp | pin ≤ VCC + 0.4 V with 24 V on the wire; clamp current ≤ 5 mA | 8 |
| Sound board pins | ≤ 3.6 V (IOVDD + 0.3) whatever the Mega does; LOW ≤ 0.99 V; diode leakage ≤ 3 µA at 85 °C | 7.3 |
| VS1000 to U6 | VOH ≥ 2.31 V against VIH 2.0 V | 7.4 |
| WS2812B data | high ≥ 0.7 VDD; input within −0.5 to VDD + 0.5 V; VDD ≤ 5.3 V | ws2812b.txt |
| U7 | VDD 4.65 (UVLO max) to 18 V, now 7.6–8.4 V from V8_REG (rev 2); inputs −5 to 20 V | [fact] |
| MOSFETs Q3, Q4, Q5 (CSD18536KCS) | Q5: VDS ≤ 40 V while switching. Q3, Q4: VDS ≤ 60 V, including the SMBJ28CA clamp of 45.4 V at 13.3 A. VGS ≤ 15 V (±20 V rating). Tj ≤ 125 °C at 50 °C air with no heatsink, for 8 A at any duty at 25 kHz, for 10.1 A continuous, and for 13.5 A for 50 s (rev 2; rev 1: 13.5 A continuous) | 4.3, 4.5 |
| MOSFETs Q1, Q2, Q6, Q7, Q8 (NTMFS5C628NL, rev 2) | Q8: VDS ≤ 40 V while switching. Q1, Q2, Q6, Q7: VDS ≤ 60 V, including the 45.4 V clamp. VGS ≤ 15 V (±20 V rating). Tj ≤ 125 °C at 60 °C air: Q1/Q2 at 3.0 A, Q6/Q7 at 1.5 A, Q8 at 1.5 A switching at 25 kHz (estimates 61–69 °C on a minimum pad); Tj ≤ 175 °C in the 13.5 A double fault until F1 trips. Q8's VGS from drain coupling with U7 unpowered < VGS(th) min (estimate ≤ 0.71 V against 1.0 V at 60 °C) | 4.4 |
| D4 (SB560) | ≤ 5 A average, Tj ≤ 125 °C at 25 kHz with a 5 µH lead, at 8 A and at 10.1 A | 4.7 |
| C15–C17 | ripple ≤ 80 % of the frequency-corrected rating at 8 A and D = 0.5 (4.0 A rms total); ≤ 100 % at 10.1 A (5.05 A rms total); voltage ≤ 35 V in every row | 4.7 |
| C22 | ripple ≤ its rating (0.41 A rms at 1 A); ≤ 50 V | 5.1 |
| F1 / F2 / F3 / F4 | hold the worst steady load at 60 °C: 1.78 A against 2.04 A; **6.0 A against 6.11 A (7.5 A ATOF, Littelfuse's derating table; rev 2)**; 1 A against 1.26 A; 1 A against 1.26 A | 2, 4.3, 5 |
| F2 opening (rev 2) | carries ≤ 8.25 A for ≥ 100 h; opens 10.1 A within 600 s and 13.5 A within 50 s | [fact] ATOF 287 |
| UV copper (rev 2: 1 oz) | fills on both outer layers, ≥ 4.2 mm each; temperature rise ≤ 20 °C at 13.5 A (estimate 10 °C) | 4.3 |
| Jacks and plugs | ≤ 8 A (J2, J7, PP3-002AH and PP3-002BH); a plug and socket together are good only for the lower rating. Between 8 and 10.1 A the jacks are over rating (not protected, 4.3). The PJ-063 jacks are rated 24 V DC [fact]; the fridge supply's assumed +10 % (26.4 V) in J3 is above that label [to check: the supply's real voltage] | [fact] FACTS §6 |
| J12 and the fridge lead (rev 2) | XT30: ≤ 15 A, ≤ 500 V DC, −20 to 120 °C [fact]; no UV or barrel plug fits J12; no XT30 fits a barrel socket | 5.4 |
| Dimming | 25 kHz (TOP 639); HIGH = on; fully off with the Mega in reset or SETUP off | 6, 12 |
| **Minimum duty (rev 2)** | the code writes 0 or ≥ **DUTY_MIN = 4 counts** (250 ns) to OCR4A and OCR4B, never 1–3; fades start at DUTY_MIN through a bench-measured gamma table. The simulation must confirm that light output rises with every count from DUTY_MIN up, and that the DUTY_MIN pulse is the same every cycle | 6.1 [sim] |

---

## 14. Still open

### 14.1 Connectors (bound last)

| Ref | Status | Candidates | Waits for |
|---|---|---|---|
| J2 UV IN | **OPEN**: 8 A jack | Same Sky PJ-063AH (5.5 x 2.1) if the plug is 2.1 mm (Waveform's PN 3091 sheet says it is); PJ-063BH (5.5 x 2.5) otherwise. Final pick after the photo | photo of the UV supply's plug (plan check 2) |
| J3 FRIDGE IN | **designed for 5.5 mm (rev 2); exact part OPEN** | Same Sky PJ-063AH (2.0 mm pin, for a 2.1 mm plug) or PJ-063BH (2.5 mm pin); one footprint serves both. The kit's plug looks like the common 5.5 mm type (FACTS §3b) | the plug's inner size, measured (14.2) |
| J12 FRIDGE OUT | **decided (rev 2): Amass XT30PW-F** | with our own fridge lead (XT30U-M → 18 AWG → XT30U-F) and a pigtail on the strip (5.5 mm plug → XT30U-M), section 5.4 | the pigtail plug's inner size and polarity, measured (14.2) |
| J7 UV OUT | **recommended**: PJ-063BH (5.5 x 2.5, 8 A), **only if the J2 photo shows a 2.1 mm plug.** Fallback if the plug is 2.5 mm: a 2-pin 5.08 mm pluggable terminal block (no barrel plug fits) and a pigtail lead. A PTC in series with D4 (as F4 does on the fridge path) was looked at and not chosen: at 25 kHz D4 carries up to 1.3 A rms in normal use, so the PTC would need about 2.5 A hold and would take about 10 s to trip at 13.5 A | photo of the UV plug (plan check 2) |
| UV lead | **recommended**: Same Sky PP3-002BH (5.5 x 2.5 plug, 8 A, Digi-Key 2197312) to the board, and PP3-002AH (5.5 x 2.1 plug, 8 A) to the strip's female socket. 16 AWG, length set by the case position. Both plugs and both sockets are 8 A | B6_PLAN; length after the case step |
| J1 SETUP IN | **decided: PJ-063AH** (5.5 x 2.1), to suit GST18A09-P1J [pick] | O3 is resolved (rev 2): with U11, the 12 V supply in J1 is harmless, so J1 no longer needs a plug size that keeps it out | |

### 14.2 Bench checks

1. Plan check 3 on an ELEGOO Mega:
   - header positions, the USB-B and ICSP positions and heights, and the standoff (stack) height;
   - the Mega's current at 9 V;
   - whether 9 V on VIN cuts its USB power.
2. Fridge kit:
   - the plug, the strip connector and the supply's label (polarity, tolerance);
   - (rev 2) the adapter plug's inner size (2.1 or 2.5 mm, for J3), and the strip socket's inner size and the polarity on the white box's lead (for the pigtail plug, section 5.4);
   - (rev 2) whether the white box's lead comes off the box (not needed by the design, which makes its own lead);
   - the strip's current at 24 V;
   - how the strip dims at 25 kHz.
3. UV supply:
   - its plug, its polarity marking, and whether it really is PN 3091;
   - what its 13.5 A shut-off does (latch or hiccup), and whether a quick re-plug into the board sets it off (rev 2).
4. Adafruit 2217:
   - whether RST has a capacitor;
   - the 100k pull-ups on the pins used;
   - the gain setting;
   - the volume behaviour (plan check 4).
5. First built unit:
   - Measure the Q5, D4, J2, J7 and F2 temperatures at 8 A and 25 kHz in the closed case, and listen for any whine at the speaker.
   - Do a reversed hot-plug on each input, using a bench supply with its leads swapped and a current meter. The gates must stay at SRC with no reverse current, which shows that the D16–D18 dv/dt networks do not turn the FETs on.
   - (rev 2) **The real UV reel's current** at full duty in the closed case. F2 (7.5 A) holds 6.0 A at 60 °C. If the reel draws more, the code caps the UV duty at 6.0 / I_measured (the fuse sees the average current), or F2 changes to the 10 A ATOF (section 4.3).
   - (rev 2) VIN_MEGA with SETUP at its minimum (a bench supply at 8.55 V and 1.8 A load) must be ≥ 7.0 V; this settles U11's dropout at 0.2 A, which the datasheet does not state.
   - (rev 2) U11's case temperature with the 12 V supply in SETUP and the Mega busy, in the closed case: Tj estimate 112 °C at 50 °C air.
   - (rev 2) C34's ESR (or use a part with a stated ESR within 0.01–3 Ω).
   - (rev 2) A quick re-plug on each input (pull and re-insert within 1 s), with a current probe: the peak current and whether any supply shuts off.

### 14.3 Owner decisions (rev 2: O1–O6 all decided)

- **O1. Dimming at 25 kHz: decided.** The code keeps a minimum duty of 4 counts (section 6.1).
- **O2. UV fuse: decided, 7.5 A ATOF.** It holds the 6.0 A reel at 60 °C with no margin beyond the 20 % already inside Littelfuse's derating (section 4.3). The rule for a reel above 6.0 A is in 14.2 item 5.
- **O3. A 12 V supply in SETUP: resolved by U11** (rev 2). It is now harmless and may stay in for good (row 3). None of rev 1's three choices is needed.
- **O4. Two 5 V regulators: decided.**
- **O5. Copper: decided, 1 oz with both-layer fills of at least 4.2 mm** on the UV path (6 mm where there is room). 2 oz is not needed (section 4.3).
- **O6. No UV current sense: decided.** F2 and the supply's 13.5 A shut-off are the only UV current limits.
- Plan Q1 (fridge timing) and Q2 (keep ring 3) are still open. Neither changes the circuit: ring 3 stays wired.

**Open for the main agent (rev 2):**
- **Re-plug inrush.** After a pull and re-plug within about three R x C (SETUP 0.7 s, UV 6.6 s, FRIDGE 1.0 s), the inrush is not controlled by the board (section 13). The parts survive it on paper, but the UV supply's 13.5 A shut-off may act. A smaller R38–R41 (to empty the dv/dt capacitors faster) would load the LM74502's charge pump. The value is left at 10M until the bench re-plug test (14.2) and the simulation show whether it matters.

### 14.4 Pin-map change requests (PINS.md is not edited here)

1. **A1 = VIN_SENSE**: the SETUP voltage through 100k/22k. It tells the code whether the sound board and rings are powered, and flags a 12 V adapter. If refused: A1 is NC and R3, R4 and C10 are not fitted.
2. **New net +5V_SFX** from a second regulator (U5) for the sound board's Vin. PINS.md's last line says our +5V feeds the sound board.
3. **D22–D24 "series resistor at the source"** is done as 330 Ω at the U4 buffer outputs (the cable's source), not at the Mega pins. The Mega pins go straight to U4 with 10k pull-downs.
4. **Sound-board-side net names** take a `_3V3` suffix (SFX_TX_3V3, SFX_ACT_3V3, SFX_RST_3V3, and so on). PINS.md's names stay on the Mega side.
5. **J9 spares** (PINS.md lets the circuit step choose): D16, D17, D20, D21, D44, D45, A2.
6. ~~**Optional:** A3 = UV current sense, only if O6 is chosen.~~ Withdrawn (rev 2): O6 is decided as no current sense, so A3 stays as it is in PINS.md.

### 14.5 Picks that are not facts (all [pick])

- **Guards and FETs:** the LM74502 guard on all three inputs; the dv/dt networks with series diodes; 0.47 µF VCAP; 1 % 100 ppm/K dividers 113k/10k (SETUP and UV) and 255k/10k (fridge) (rev 2); CSD18536KCS for Q3–Q5 and NTMFS5C628NL for Q1, Q2, Q6–Q8 (rev 2).
- **Fuses and TVS:** MF-R300, MF-R185 twice, ATOF 7.5 A in a Keystone 3557-2 (rev 2); SMBJ28CA on each input.
- **Power parts:** UCC27524A on V8_REG (rev 2) with 10 Ω and 10k on each gate; SB560 freewheel diodes; 3 x 1000 µF on UV and 220 µF on fridge (UHE1H221MPD as the in-stock candidate, rev 2); two OKI-78SR regulators; U11 LM2937ES-8.0 with C34, C35 and R42, and D7 1N5819 after it (rev 2).
- **Sound board interface:** 1N4148 pull-low diodes; U6 buffer on +5V_MEGA with 470k and 1k; JP1.
- **Rings and buttons:** U4 on +5V with 330 Ω; 4.7k button resistors.
- **Connections (rev 2):** J12 XT30PW-F; our own fridge lead and a strip pigtail; labels and colours (section 5.4).
- **Choices:** 25 kHz; 1 oz copper with both-layer UV fills (rev 2); no heatsink; DUTY_MIN = 4 counts (rev 2).
- **Numbers taken as assumptions:** 50 °C case air (60 °C also checked); Mega draw 0.1 A (0.2 A ceiling); cable and lead inductances; the 24 V supply's ±10 %; the adapter cable's 0.04 Ω; U11's 50 °C/W on 600 mm² and the NTMFS's 125 °C/W on a minimum pad (rev 2); U11's dropout bound of 0.50 V at 0.2 A (rev 2).
- **Layout and parts list:** board size and left edge at x 12.5; J9 list; LED2 and LED3; the Mean Well adapter.
- Part stock and prices: checked live on 2026-12-17 for most lines (section 15b); the rest are marked "not checked".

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
- (rev 2) **LM2937ES-8.0 (TI SNVS100F):** the input, dropout, quiescent-current, thermal and output-capacitor figures quoted in section 2.
- (rev 2) **NTMFS5C628NL (onsemi):** the RDS(on), gate-charge, capacitance, threshold, IDSS and thermal figures quoted in section 4.4.
- (rev 2) **Littelfuse ATOF 287 series:** the temperature derating table and the opening-time rows quoted in section 4.3; 7.5 A part 028707.5PXCN, 10.91 mΩ, I²t 60 A²s.
- (rev 2) **Amass XT30PW-F (spec V1.2):** 15 A, 30 A instantaneous, 500 V DC, 0.80 mΩ, −20 to 120 °C, 1000 mating cycles.
- (rev 2) **Nichicon UHE1H221MPD:** 220 µF 50 V, 1.05 A ripple at 100 kHz, 105 °C 7000 h, 10 x 16 mm.
- (rev 2) **UCC27524A:** VDD start threshold 3.7 V min, 4.2 V typ, 4.65 V max (SOIC, −40 to 140 °C).
- (rev 2) **Same Sky PJ-063AH / PJ-063BH:** rated input voltage 24 V DC (the 8 A rating was already in FACTS).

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
| Littelfuse ATO 32 V blade fuse (257 series sheet; the 287 series replaces it) | opening times, resistance, interrupting rating (rev 1) | https://projectlab2019.phas.ubc.ca/projectlab.engphys.ubc.ca/wp-content/phys253/files/datasheets-elec/bladefuse0257010PXPV_10A_BatteryFuse.pdf |
| (rev 2) Littelfuse ATOF 287 series (09/27/2024) | temperature derating table, opening times, 7.5 A cold resistance and I²t | https://atta.szlcsc.com/upload/public/pdf/source/20241111/91E04417F12BBD778DD48F2D605DED7D.pdf (via LCSC C142688) |
| (rev 2) TI LM2937 (SNVS100F) | input ratings, dropout at 50 mA and full load, quiescent current, RθJA by package, output-capacitor ESR range, thermal shutdown | https://www.ti.com/lit/ds/symlink/lm2937.pdf |
| (rev 2) TI LM2940 (SNVS769J), read and not chosen | dropout, package | https://www.ti.com/lit/ds/symlink/lm2940-n.pdf |
| (rev 2) onsemi NTMFS5C628NL | RDS(on), Qg/Qgd/Qgs, Ciss/Crss, VGS(th), IDSS, RθJA, SOA (Fig. 11) | https://www.onsemi.com/download/data-sheet/pdf/ntmfs5c628nl-d.pdf |
| (rev 2) TI CSD18531Q5A, compared | RDS(on), Qg, package | https://www.ti.com/lit/ds/symlink/csd18531q5a.pdf |
| (rev 2) Amass XT30PW-F (spec V1.2) | current, voltage, contact resistance, temperature, cycles | https://datasheet.lcsc.com/datasheet/pdf/8e4f5fbe132d96575dda54e56e670896.pdf?productCode=C2913282 |
| (rev 2) TI UCC27524A, start threshold | VON 3.7/4.2/4.65 V | local copy `sources/b6ds/ucc27524a/ucc27524a.txt` |
| (rev 2) Same Sky PJ-063AH/BH, rated voltage | 24 V DC | local copies (scratchpad `b6calc2/pj063ah.txt`, `pj063bh.txt`, from FACTS §6's dl1 copies) |
| (rev 2) Digi-Key MX (prices and stock, USD, 2026-12-17) | LM2937ES-8.0, Keystone 3557-2, Nichicon UHE1H221MPD, Panasonic EEU-FR1H221 (backorder) and EEU-FR1V471, SMBJ28CA | https://www.digikey.com.mx/en/products/detail/texas-instruments/LM2937ES-8-0-NOPB/363868 ; https://www.digikey.com.mx/en/products/detail/keystone-electronics/3557-2/2137305 ; https://www.digikey.com.mx/en/products/detail/nichicon/UHE1H221MPD/589350 ; https://www.digikey.com.mx/en/products/detail/panasonic-industry/EEU-FR1H221/2433592 ; https://www.digikey.com.mx/en/products/detail/panasonic-industry/EEU-FR1V471/2433575 |
| (rev 2) Digi-Key MX, other lines | CSD18536KCS (296-47185-ND), PJ-063AH (2161208), PJ-063BH (2161209), PP3-002AH/BH (CP3-002AH-ND, CP3-002BH-ND), Phoenix 1715721 (277-1263-ND), Würth connectors and standoffs, A 14-LC-TT, GST18A09-P1J (1866-2051-ND) | detail pages of the form https://www.digikey.com.mx/en/products/detail/&lt;maker&gt;/&lt;part&gt;/&lt;id&gt;, ids as listed; notes in scratchpad `b6calc2/prices_b/notes.md` |
| (rev 2) LCSC (prices and stock, USD) | every line marked "LCSC C…" in section 15b | https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=&lt;C number&gt; |
| (rev 2) Adafruit, Parts Express | Adafruit 2217 (out of stock), 2341, 4864; Dayton PC105-8 | https://www.adafruit.com/product/2217 ; https://www.adafruit.com/product/2341 ; https://www.adafruit.com/product/4864 ; https://www.parts-express.com/Dayton-Audio-PC105-8-4-Full-Range-Poly-Cone-Driver-295-160 |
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

The rev 1 calculation scripts are in `SCRATCH/b6calc/` (ov.py, fet36.py, calc.py, ripple3.py). The rev 2 scripts are copied to `b6/design/sources/b6calc2/`: calc2.py (sections A–K: windows, budget, U11, fuse, copper, NTMFS heat, UV path at 10.1 and 13.5 A, inrush and re-plug, Q8 coupling, the lowest ten steps) and cost2.py (section 15b).

---

## 15b. Cost and part count against B.5 (rev 2)

Prices are per piece at about 10 pieces, in USD, checked live on 2026-12-17 at LCSC (JSON detail endpoint) or Digi-Key Mexico (USD pages), unless marked. Digi-Key US, Mouser and LCSC search pages refused automated access (403), so Mouser was not used. Script: `sources/b6calc2/cost2.py`. Line totals below are rounded to the cent; the totals are the script's.

**B.6 rev 2, on the board (per board):**

| Ref | Part | Qty | Each | Line | Source |
|---|---|---|---|---|---|
| U3, U5 | Murata OKI-78SR-5/1.5-W36-C | 2 | $10.879 | $21.76 | LCSC C6134431 |
| U11 | TI LM2937ES-8.0/NOPB | 1 | $2.430 | $2.43 | Digi-Key MX |
| U8–U10 | TI LM74502DDFR | 3 | $0.894 | $2.68 | LCSC C3236215 |
| U7 | TI UCC27524ADR | 1 | $0.250 | $0.25 | LCSC C185857 |
| U4, U6 | SN74AHCT125N + 2 DIP-14 sockets (A 14-LC-TT) | 2 + 2 | $0.630 + $0.471 | $2.20 | LCSC C354152; Digi-Key MX |
| Q3–Q5 | TI CSD18536KCS | 3 | $4.010 | $12.03 | Digi-Key MX 296-47185-ND |
| Q1, Q2, Q6–Q8 | onsemi NTMFS5C628NLT1G | 5 | $0.548 | $2.74 | LCSC C145537 |
| D1–D3 | SMBJ28CA | 3 | $0.178 | $0.53 | LCSC C151259 |
| D4, D8 | SB560 | 2 | $0.427 | $0.85 | LCSC C506560 |
| D7 | 1N5819 | 1 | $0.143 | $0.14 | LCSC C145202 |
| D9–D18 | 1N4148 | 10 | $0.032 | $0.32 | LCSC C917479 |
| D5, D6 | BAT85 | 2 | $0.312 | $0.62 | LCSC C5334431 |
| LED1–LED3 | 3 mm LED | 3 | $0.033 | $0.10 | LCSC C99771 |
| F1; F3, F4 | MF-R300; MF-R185 | 1; 2 | $0.285; $0.142 | $0.57 | LCSC C208487, C208484 |
| F2, XF2 | ATOF 7.5 A; Keystone 3557-2 | 1; 1 | $0.116; $0.989 | $1.11 | LCSC C142688; Digi-Key MX |
| C15–C17 | EEU-FR1V102 | 3 | $0.652 | $1.96 | LCSC C128518 |
| C22 | Nichicon UHE1H221MPD | 1 | $0.460 | $0.46 | Digi-Key MX 493-1609-ND |
| C4 | 100 µF 35 V electrolytic | 1 | $0.0626 | $0.06 | LCSC C88754 |
| C5, C7, C34 | 22 µF 50 V electrolytic | 3 | $0.0509 | $0.15 | LCSC C432364 |
| C6 | 470 µF 16 V | 1 | $0.0885 | $0.09 | LCSC C432444 |
| C8 | 220 µF 16 V | 1 | $0.0740 | $0.07 | LCSC C88757 |
| C1, C11, C19, C23, C24, C35 | 1 µF 50 V X7R 1206 | 6 | $0.0502 | $0.30 | LCSC C1848 |
| C2, C12, C20 | 0.47 µF 25 V X7R 0805 | 3 | $0.0253 | $0.08 | LCSC C15972 |
| C3, C13, C21 | 10 nF 50 V | 3 | $0.0067 | $0.02 | LCSC C1710 |
| C14; C32; C33 | 220 nF; 22 nF; 33 nF 50 V | 1; 1; 1 | $0.0142; $0.0078; $0.0077 | $0.03 | LCSC C107131, C1729, C107150 |
| C18 | 4.7 µF 50 V X7R 1210 | 1 | $0.1225 | $0.12 | LCSC C170099 |
| C9, C10, C25–C31 | 100 nF 50 V X7R 0805 | 9 | $0.0139 | $0.13 | LCSC C49678 |
| R1, R2, R6, R7, R12, R13 | 0805 1 % 100 ppm | 6 | $0.0035 | $0.02 | LCSC C84376 (113k and 255k values not checked) |
| other resistors | axial 1 % 0.25 W | 36 | $0.017 | $0.62 | LCSC C172967 (one listing's price used for every value) |
| J1, J2, J3; J7 | PJ-063AH x3 (J2, J3 OPEN; AH taken); PJ-063BH | 3; 1 | $1.466 | $5.86 | Digi-Key MX 2161208, 2161209 |
| J12 | Amass XT30PW-F | 1 | $0.317 | $0.32 | LCSC C2913282 |
| J4 | Würth 691322310004 header + 691361300004 plug | 1 | $2.627 | $2.63 | Digi-Key MX |
| J5, J6 | Würth 691322310003 + 691361300003 | 2 | $2.086 | $4.17 | Digi-Key MX |
| J11 | Würth 691322310002 + 691361300002 | 1 | $1.476 | $1.48 | Digi-Key MX |
| J10 | Phoenix 1715721 | 1 | $0.955 | $0.96 | Digi-Key MX 277-1263-ND |
| J8 | JST B2B-XH-A | 1 | $0.0376 | $0.04 | LCSC C158012 |
| sound-board sockets | Würth 61301411821 1x14 female | 2 | $0.80 | $1.60 | **not checked** (aggregator listing, not on Digi-Key) |
| J13; J14–J18; J19 | male headers 1x10; 1x8; 2x18 | 1; 5; 1 | $0.0735; $0.0445; $0.212 | $0.51 | LCSC C57369, C5156616, C168945 |
| SW1, SW3, SW4 | Omron B3F-1000 | 3 | $0.0997 | $0.30 | LCSC C93157 |
| SW2 | Würth 418117270904 | 1 | $1.127 | $1.13 | Digi-Key MX |
| H5–H8 | M2.5 x 8 standoff (Würth 970080154) | 4 | $0.436 | $1.74 | Digi-Key MX |
| H9–H12 | M3 x 11 standoff, steel (Würth 970110321) | 4 | $0.320 | $1.28 | Digi-Key MX |
| H1–H12 screws | M2.5 / M3 pan screws | 20 | $0.0025 | $0.05 | LCSC C357395, C357543 (MOQ 100) |
| **Total** | **51 order lines in cost2.py** | **174** | | **$74.50 per board; $446.99 for 6** | |

**B.5, on the board, priced the same way** (refs as in B.5's own parts list):

| Ref (B.5) | Part | Qty | Each | Line | Source |
|---|---|---|---|---|---|
| U3 | OKI-78SR-5/1.5-W36-C | 1 | $10.879 | $10.88 | LCSC C6134431 |
| U4 + socket | SN74AHCT125N + A 14-LC-TT | 1 + 1 | $0.630 + $0.471 | $1.10 | LCSC C354152; Digi-Key MX |
| Q1, Q3; Q2 | IRF4905PBF; IRLZ44NPBF | 2; 1 | $0.502; $0.620 | $1.62 | LCSC C2564, C38774 |
| D1, D2 | BZX55C12 | 2 | $0.0764 | $0.15 | LCSC C917498 |
| D3; D4; D5, D6 | 1N5819; SB560; BAT85 | 1; 1; 2 | $0.143; $0.427; $0.312 | $1.19 | LCSC |
| LED1 | LED | 1 | $0.0326 | $0.03 | LCSC C99771 |
| F1; F2 | MF-R300; MF-R500 | 1; 1 | $0.285; $0.451 | $0.74 | LCSC C208487, C208489 |
| C1 | Panasonic EEU-FR1V471 | 1 | $0.73 | $0.73 | Digi-Key MX |
| C2; C3, C4; C5 | 470 µF 16 V; 100 nF; 22 µF 50 V | 1; 2; 1 | $0.0885; $0.126; $0.0509 | $0.39 | LCSC |
| R1–R29 | axial 1 % | 26 | $0.0171 | $0.44 | LCSC C172967 |
| J1; J7 | Würth 694106301002; 694108301002 | 1; 1 | $0.922 | $1.84 | Digi-Key MX |
| J1B, J2, J10 | Phoenix 1715721 | 3 | $0.955 | $2.87 | Digi-Key MX |
| J3; J8 | JST B3B-XH-A; B2B-XH-A | 1; 1 | $0.0484; $0.0376 | $0.09 | LCSC |
| J4; J5, J6; J11 | Würth headers + plugs, as B.6 | 1; 2; 1 | as B.6 | $8.28 | Digi-Key MX |
| SW1; SW2 | B3F-1000; Würth 418117270904 | 1; 1 | $0.0997; $1.127 | $1.23 | LCSC; Digi-Key MX |
| U1 sockets | Würth 61302011821 1x20 female | 2 | $0.88 | $1.76 | Digi-Key MX |
| U2 sockets | 1x11 female | 2 | $0.145 | $0.29 | LCSC C2932674 |
| H5–H8; screws | M2.5 x 8 standoff; screws | 4; 12 | $0.436; $0.0025 | $1.77 | Digi-Key MX; LCSC |
| **Total** | **31 order lines in cost2.py** | **79** | | **$35.41 per board; $212.43 for 6** | |

**Change, B.6 rev 2 against B.5: +95 parts, +20 lines, +$39.09 per board, +$234.55 for 6.** Where it comes from:
- the second OKI regulator (O4): +$10.88;
- the three guards and the fridge switch (3 x LM74502 + 5 x NTMFS5C628NL + 3 x SMBJ28CA): +$5.95;
- the UV path FETs (3 x CSD18536KCS, $12.03, against B.5's three TO-220 FETs, $1.62): +$10.41;
- U11 with C34, C35, R42: +$2.55; U7: +$0.25;
- power connectors (B.6 J1, J2, J3, J7 + J12 against B.5 J1, J7 + J1B, J2; J10 is in both): +$2.43;
- the rest, net (fuse and holder, bulk and other capacitors, diodes, headers, standoffs, less the B.5 parts B.6 does not have): +$6.6.

**Rev 1 → rev 2:** the five small FETs (CSD18536KCS → NTMFS5C628NL) save **$17.31 per board** ($103.86 for 6); U11 + C34 + C35 + R42 add $2.55. Net of these two: **−$14.76 per board** against rev 1. (The F2 and C22 part changes were not priced against their rev 1 parts.)

**Leads, per unit (B.6), not on the board:** $8.39 per unit, $50.32 for 6.
- UV lead: PP3-002BH + PP3-002AH ($3.45, Digi-Key MX); 16 AWG 2-core, 1.5 m taken ($1.65, **not checked**: search snippets only, $0.74–1.46 per m).
- Fridge lead and pigtail: XT30U-M x2 + XT30U-F ($0.67, LCSC C99101, C99102); 18 AWG 2-core 1.5 m ($1.62, Digi-Key MX); the pigtail's 5.5 mm barrel plug and adhesive heat-shrink (**not checked**, $1.00 placeholder: the plug's inner size is not yet known).

**Not included, listed separately (per unit):**

| Item | B.6 | B.5 |
|---|---|---|
| PCB | not priced (size and maker not chosen) | not priced |
| Controller | ELEGOO Mega 2560 R3, $19.99 (**not checked**: search snippet; the ELEGOO page refused) | Raspberry Pi Pico, $4.00 (Adafruit 4864, live) |
| Sound | Adafruit 2217 Audio FX + 2x2 W amp, $29.95 (**out of stock** at adafruit.com on 2026-12-17) | Adafruit 2341 Audio FX Mini $19.95 (live) + amplifier PE 320-699 $13.98 (**not checked**: snippet) |
| Speaker | Dayton PC105-8, $17.79 (Parts Express 295-160, live) | not priced |
| SETUP adapter | Mean Well GST18A09-P1J, $12.80 at 10 (Digi-Key MX 1866-2051-ND, 59 in stock, live) | 12 V 5 A adapter (**not checked**) |
| UV supply | Waveform PN 3091 (**not checked**) | (the one 12 V adapter above) |
| Fridge supply | comes with the fridge kit | — |

**Notes:**
- **Adafruit 2217 is out of stock.** Six are needed. This is the one supply risk found.
- LCSC minimum orders: the 1N4148 is sold in 20s and the screws in 100s; the per-board figures use the unit price, not the minimum.
- One axial resistor price is used for every value; the 0805 113k and 255k values were not looked up (common E96 values).
- Stock seen on 2026-12-17: NTMFS5C628NLT1G 3,697 at LCSC and 26,129 at Digi-Key ($1.33 at 10 there); CSD18536KCS 2,118 at Digi-Key; LM2937ES-8.0 202 at Digi-Key; UHE1H221MPD 63,321 at Digi-Key; XT30PW-F 59,582 at LCSC; EEU-FR1H221 on backorder (37 weeks), hence the C22 candidate change.

---

## 16. What moved in revision 2

Refs are stable: new parts take new numbers, and no ref was reused.

**Added:**
- **U11** LM2937ES-8.0 (TO-263): 8 V regulator from VIN_PROT, feeding VIN_MEGA (through D7) and U7 (section 2).
- **C34** 22 µF 50 V electrolytic (U11 output), **C35** 1 µF 50 V X7R (U11 input), **R42** 1k 0.25 W bleed on V8_REG (section 2.1, 2.4).
- **Net V8_REG** (U11 output, D7 anode, U7 VDD/ENA/ENB, C24, C25, C34, R42).
- **Section 5.4** (fridge connections), **section 6.1** (minimum duty), **section 15b** (cost), this section.
- Mis-plug rows 32–38; §13 rows for U11, V8_REG, divider resistors, NTMFS, F2 opening, J12 and DUTY_MIN.

**Changed parts or values:**
- **R1, R2** 100k/10k 0.1 % → **113k/10k 1 % 100 ppm/K 0805** (SETUP window 13.98–16.82 V, release ≥ 12.75 V).
- **R6, R7** 113k/10k 0.1 % → **113k/10k 1 %** (UV window 13.98–16.82 V).
- **R12, R13** 243k/10k 0.1 % → **255k/10k 1 %** (fridge window 30.08–36.28 V, release ≥ 27.45 V).
- **Q1, Q2, Q6, Q7, Q8** CSD18536KCS → **NTMFS5C628NLT1G** (DFN5 5 x 6). Q3–Q5 stay CSD18536KCS.
- **F2** 0287010.PXCN 10 A ATO → **028707.5PXCN 7.5 A ATOF**.
- **J12** OPEN → **Amass XT30PW-F**; new fridge lead and strip pigtail (off-board).
- **J3** OPEN → designed for 5.5 mm, PJ-063AH or BH, part still OPEN.
- **J1** PJ-063AH confirmed (O3 resolved).
- **C22** EEU-FR1H221 → candidate **Nichicon UHE1H221MPD** (stock).
- **D7** moved: was VIN_PROT → VIN_MEGA; now V8_REG → VIN_MEGA.
- **U7** VDD, ENA, ENB moved from VIN_PROT to V8_REG; **C24, C25** moved with them.
- **NT1, NT2** sizing: 1 mm of 2 oz → 1 mm of 1 oz.
- **Copper:** 2 oz → **1 oz**, with UV fills on both layers ≥ 4.2 mm.

**Corrected:**
- The re-plug inrush: rev 1's "about 10 A for 4 ms on UV" (from 60 µA charging both FETs' gates) was wrong. The input FET is a source follower during the ramp, so the board does not control a quick re-plug; the limits are now energy (½CV²) and F2's I²t (sections 4.2, 6, 13).

**Updated text and numbers, by section** (these follow from the changes above):
- **Header:** the revision-2 note; the resistor line (six 1 % dividers, no 0.1 %).
- **§1:** rows 7 (7.5 A ATOF; CSD18536KCS for Q3–Q5) and 8 (the board replaces the kit's white box) changed; rows 14 (U11), 15 (NTMFS5C628NL) and 16 (J12 XT30) added.
- **§2.1:** the net text (VIN_PROT feeds U3, U5, U11; V8_REG feeds D7 and U7); the guard bullets; first-plug-in inrush (C_OUT 190 → 214 µF; 0.58 A typical, 0.75 A at the 77 µA maximum; 3.5 ms ramp); the VCAP check.
- **§2.2:** rewritten (1 % window and its four checks; why not 0.1 %; why 113k).
- **§2.3:** rewritten (VIN_PROT 8.27 V at 1.78 A; VIN_MEGA 7.18–8.2 V; U11 dropout bound; the Mega regulator at 85/95 °C at 0.1 A and 120/130 °C at 0.2 A; the U11 heat table; why an LDO and this package).
- **§2.4:** the Mega-jack bullet (D7 reverse voltage and leakage; R42; U7's start threshold).
- **§3.2:** the budget (1.780 A; U11 line); O4 recorded as decided.
- **§4:** title; F2 and XF2 rows (XF2: Digi-Key lists 30 A, 20 A still taken); R6, R7; §4.2 window, margins, UV inrush (1.05 A at 77 µA) and the re-plug bullet; §4.3 rewritten (fuse derating and rule, let-through 8.25 / 10.1 / 13.5 A, jacks unprotected 8–10.1 A, O5 copper, O6); §4.4 U7 UVLO, VDD rail on V8_REG, NT1 sizing, the CSD18536KCS stock note and the new NTMFS5C628NL block (comparison, heat, Q8 edges, inrush and re-plug SOA, drain-to-gate coupling, package); §4.5 rev 2 note, "Other heat" at 10.1 A and 13.5 A for 50 s, U7 heat, the heat table (F2 0.7 W at 8 A; Q5 0.30 W); §4.6 temperatures at 10.1 A and 13.5 A; §4.7 D4 and bulk ripple at 10.1 A.
- **§5:** §5.1 J3 (5.5 mm, part OPEN, the 24 V DC rating criterion), R12, R13, Q6, Q7, Q8, C33 (0.52 A at 77 µA), C22 candidate, J12; §5.2 window, margins, top bound and heat at 1 A; §5.3 J12 wording.
- **§6:** the 25 kHz table's Q5 entry (68 °C rev 2); the cost bullet (57 + 72 ns edges; minimum duty); O1 recorded; simulation items 1, 6, 7 (corrected) and 9 (new).
- **§9.1:** VIN_SENSE slow-ramp maximum 3.03 V.
- **§10:** placement adds U11 and its copper to the SETUP section.
- **§11:** S24 description (5.5 mm look, guards sized for any plug); the plug-size list; rows 1, 3, 5, 11, 13, 15, 16, 21, 26–28, 30; rows 21–25 rechecked (unchanged, note added); rows 32–38 added; the two-supplies bullet (14.0–16.8 V); row 31 (1 oz).
- **§12:** the Q8 coupling note; USB-only V8_REG; Q8 IDSS; VIN_MEGA ≥ 7.18 V.
- **§13:** the three cut-off rows; divider resistors; the inrush row (rewritten); VIN_PROT; U11 and V8_REG rows; VIN_MEGA; U7; the two MOSFET rows; D4 and C15–C17 at 10.1 A; F1–F4 (F2 6.0 A against 6.11 A); F2 opening; UV copper (1 oz); jacks (8–10.1 A band; the PJ-063's 24 V DC rating); J12; DUTY_MIN.
- **§14:** 14.1 J1, J3, J12; 14.2 new bench checks (fridge plug and pigtail, UV re-plug, reel current, VIN_MEGA at minimum, U11 temperature, C34 ESR, re-plug on each input); 14.3 O1–O6 decided and the re-plug open point; 14.4 item 6 withdrawn; 14.5 picks; 14.6 new facts.
- **§15:** new sources (rev 2 rows) and the scripts line.

**Decided:** O1 (25 kHz), O2 (7.5 A), O3 (resolved by U11), O4 (two regulators), O5 (1 oz), O6 (no UV current sense). Pin request 6 (A3) withdrawn.

**Removed parts:** none. The CSD18536KCS is removed from five positions (Q1, Q2, Q6, Q7, Q8), not from the design. No 0.1 % resistor is left.

**Still open after rev 2:** VIN_MEGA ≥ 7.0 V is not proven from the datasheet: 7.18 V rests on an interpolated 0.50 V dropout at 0.2 A, and the only stated maximum (1.0 V at full load) gives 6.85 V, which still clears the 6.6 V USB switch-over (bench check); U11 has about 3 °C of margin at 60 °C air on a picked 50 °C/W; F2 holds 6.0 A against 6.11 A at 60 °C, with no margin beyond Littelfuse's own; J2 (waits for the photo of the UV plug); J3's exact part (the fridge plug's inner size, and the PJ-063's 24 V DC rating against a 24 V ±10 % supply) and the pigtail plug (inner size and polarity); the NTMFS parts need reflow or hot air; U11's dropout at 0.2 A and its temperature (bench); the real UV reel current against the 6.0 A fuse rule (bench); the re-plug inrush and the R38–R41 value (bench and simulation); DUTY_MIN and every [sim] item in sections 6 and 13; the Adafruit 2217 stock; plan Q1 and Q2.
