# MagicMillipod carrier board, revision B.6: circuit design freeze

Written 2026-12-17. This is step 1 of `design/B6_PLAN.md` (the approved plan): the circuit, decided part by part and net by net. The netlist, the sums suite, the simulation and the wiring tests are later steps and are built from this file.

**Revision 2, 2026-12-17.** Every change from revision 1 is listed by ref in section 16. Revision 1 is kept unchanged in `b6/design/_history/decisions_r1.md`. The new sums are in `b6/design/sources/b6calc2/` (calc2.py, cost2.py).

**Revision 3, 2026-12-17.** It writes in the owner's four decisions of 2026-12-17: (A) FRIDGE OUT J12 is a plain round DC socket that takes the kit's own lead, with labels and colours against the strip-end swap; (B) the board maker solders the SMD parts and the owner hand-solders the through-hole parts, so Q3–Q5 become the same onsemi NTMFS5C628NL as the other five FETs; (C) F2 sits in its holder and its value (7.5 A or 10 A) is chosen on the bench from the measured reel current, so the whole UV path is sized for 13.5 A continuous; (D) the sound board is unchanged. Every change from revision 2 is listed by ref in section 17; section 16 is kept as it was. Revision 2 is kept unchanged in `b6/design/_history/decisions_r2.md`. The new sums are in `b6/design/sources/b6calc3/` (calc3.py, cost3.py, and the two lookup helpers jlc.py and lcsc.py).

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

**Rev 3.7, 2026-12-21 (text only, no circuit change):** the J7, J12 and UV-lead rows that still described the rev 3 "default" now open with the O7 decision of rev 3.2; the old text is kept as history. The copy before this edit is `b6/design/_history/decisions_before_rev3_7_2026-12-21.md`.

**Rev 3.5:** 26 resistors are 1 % 0805 SMD, 0.125 W (R3–R5, R8–R10, R14, R15, R17–R23, R27–R30, R35–R41), fitted by the board maker. **Rev 3.6:** R16 is a 1206 SMD, 0.25 W. The other nine ordinary resistors (R11, R24–R26, R31–R34, R42) stay 1 % metal film, 0.25 W, through-hole, because they run warm or face an outside cable. Values and nets are unchanged. The six over-voltage divider resistors are 1 %, 100 ppm/K, 0805 SMD. No 0.1 % part is needed any more (sections 2.2, 4.2 and 5.2).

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
| 7 | The UV path has its own input (J2 UV IN), an ATOF blade fuse in a holder, onsemi NTMFS5C628NL FETs (Q3–Q5) and a TI **UCC27524A** gate driver. **Rev 3:** F2 is 7.5 A or 10 A, chosen on the bench from the reel current; Q3–Q5 change from CSD18536KCS to NTMFS5C628NL; the path is sized for 13.5 A continuous. | PICK; fuse rule and FETs OWNER (rev 3) | 6 A reel; the supply limits at 13.5 A (section 4) |
| 8 | New FRIDGE path (J3 FRIDGE IN, J12 FRIDGE OUT), built the same way at 1 A. The board replaces the kit's white controller box. | OWNER (plan), PICK (parts) | Sections 5 and 5.4 |
| 9 | Both lights are dimmed by Timer4 at **25 kHz** (TOP 639). | PICK, [sim] | Section 6 |
| 10 | Buttons are re-derived for a 5 V Mega: 10k pull-up, **4.7k** series resistor, 100 nF, BAT85 clamp to **+5V_MEGA**. New VOL+ and VOL− buttons on the board. | PICK | Section 8 |
| 11 | **Decided (rev 3.2, O7; marked rev 3.7): J12 = Same Sky PJ-031DH (3.5 mm, 1.3 mm pin), J7 = GlobTek JACK-L (2.5 mm pin), the UV lead's board end = PP3-002BH, the fridge lead = a bought 3.5 x 1.35 mm to 5.5 mm cable. The rest of this cell is rev 3 history.** UV OUT (J7) is a 5.5 mm socket with a plug-to-plug lead. **Rev 3:** a GlobTek 10 A 50 V jack. Its centre pin is 2.0 mm (lead PP3-002AH at both ends) with the 5.5 mm J12, or 2.5 mm (lead PP3-002BH at the board end) with the 3.5 mm J12 of option O7. | PICK | The pin sizes are set so that the UV lead never fits J12 (section 5.4) |
| 12 | The ring buffer (74AHCT125) stays, but now does a different job. It sits on our +5V, so with USB only it is unpowered and cannot back-feed the rings. | PICK | Section 12 |
| 13 | Board numbering restarts. J4, J5, J6, J8, J9, J10, J11 and J7 keep their B.5 jobs; everything else is new. | PICK | Case labels can stay where the job is the same |
| 14 | (rev 2) The Mega's VIN is fed from an **8 V regulator, U11 (TI LM2937ES-8.0)**, then D7. The gate driver U7 runs from the same 8 V. | PICK | A 12 V supply in SETUP is now fully harmless (section 2.3) |
| 15 | (rev 2) The guard FETs Q1, Q2, Q6, Q7 and the fridge switch Q8 are a small **onsemi NTMFS5C628NL** (5 x 6 mm). **Rev 3: Q3, Q4 and Q5 too, so all eight FETs are one part.** | PICK; Q3–Q5 OWNER (rev 3) | About $0.55 instead of $4.01 each (section 4.4). Q3–Q5 each need about 645 mm² of drain copper |
| 16 | **Decided (rev 3.2, O7; marked rev 3.7): J12 = Same Sky PJ-031DH (3.5 mm, 1.3 mm pin), J7 = GlobTek JACK-L (2.5 mm pin), the UV lead's board end = PP3-002BH, the fridge lead = a bought 3.5 x 1.35 mm to 5.5 mm cable. The rest of this cell is rev 3 history.** (rev 2) FRIDGE OUT J12 was an XT30 socket. **Rev 3: J12 is a plain round DC socket that takes the kit's own fridge lead.** It is designed for a 5.5 mm plug with a 2.5 mm pin (GlobTek JACK-L, 50 V). Option O7 is a 3.5 mm socket (Same Sky PJ-031DH) with the lead re-plugged. The XT30 parts, the new fridge lead and the strip pigtail are removed. | OWNER (rev 3); pin size and O7 PICK | Section 5.4 |
| 17 | (rev 3) J2, J3 and J7 become GlobTek 10 A, 50 V DC jacks: JACK-C (2.0 mm pin) or JACK-L (2.5 mm pin), which share one footprint. | PICK | J3 now has a rating above the fridge supply's 26.4 V; J2 and J7 are rated 10 A (section 5.4) |
| 18 | (rev 3) Assembly: the board maker reflows every SMD part; the owner hand-solders every through-hole part. Every SMD part is in stock at LCSC (section 15b). | OWNER | Decision B |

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
| D16 | 1N4148W, SOD-123 SMD (rev 3.6) (dv/dt diode) | anode = GATE_S, cathode = DVDT_S_D |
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
- Price: $2.43 at 10, Digi-Key, 202 in stock (rev 2).
- **Rev 3, LCSC check (the maker buys and reflows U11):** LCSC now lists the TO-263 part, **LM2937ES-8.0/NOPB, C2870296, 50 in stock, $2.53 at 10** (2026-12-17). Rev 2's "LCSC has only the SOT-223" is out of date. Six boards need six, so it is not flagged, but the stock is thin: order early.
- **Backup if that stock goes, also at LCSC: TI LM2940S-8.0/NOPB (TO-263), C2873027, 14 in stock, $4.62 at 10.** Checked against this section's needs [fact, SNVS769J]:
  - Output 7.6–8.4 V over 5 mA–1 A, but specified only for VIN ≥ 9.4 V. Below that it is in dropout.
  - Dropout 0.2 V max at 100 mA and 1 V max at 1 A; **at 0.2 A it is not stated**. The straight line gives 0.29 V. Then VIN_MEGA ≥ 8.27 − 0.29 − 0.42 = 7.56 V in dropout and ≥ 7.18 V while regulating, so the 7.0 V need is met either way.
  - Input 26 V continuous (the input range is 6–26 V), 60 V for ≤ 100 ms; reverse input −15 V DC. Back-feed is handled by D7, as with the LM2937.
  - Ground current: 10–20 mA at 5 mA out, up to 60 mA at 1 A, and TI says higher ground currents "only exist" in dropout (VIN − VOUT ≤ 3 V). That is exactly where it runs from the 9 V adapter. At 0.2 A it is not stated. With 30 mA taken, at 12.24 V in and 0.214 A out it dissipates (12.24 − 8) x 0.214 + 12.24 x 0.03 = 1.28 W with VOUT at 8 V. **Rev 3.3 (independent sums, b6/tests/numbers 5.41–5.42): at VOUT's 7.6 V minimum, the main table's convention, it is 1.36 W, so 128 °C in 60 °C air on the 50 °C/W taken: 3 °C over the 125 °C target** in the 12 V-in-SETUP fault at the 0.2 A ceiling. At the expected 0.1 A it is under the target. RθJA is 40.9 °C/W (TO-263, JEDEC) [fact].
  - It needs at least 22 µF on the output with an ESR inside TI's curve [fact]. C34 (22 µF) meets the value; its ESR would be [to check on its datasheet].
  - Verdict: usable as a backup at the cost of about 6 °C more (128 °C against U11's 122 °C at the 0.2 A ceiling; rev 3.3) and less certainty on the ground current. The LM2937ES-8.0 stays the pick.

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
4. **The speaker output is bridged and floating** (SPK_P, SPK_N), as in B.5. Neither side ever touches GND (section 7.5).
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

## 4. UV path (12 V; the real reel draws 6.0 A; rev 3: parts sized for 13.5 A continuous, what the 10 A fuse lets through)

### 4.1 Parts

| Ref | Part | Connections |
|---|---|---|
| J2 | **OPEN** (bound after the UV plug photo). **Rev 3 candidate: GlobTek JACK-C-PC-10A-RA(R)**: for a 5.5 x 2.1 mm plug (2.0 mm pin), 10 A, 50 V DC, contact resistance 30 mΩ max, −25 to 85 °C, through-hole, right angle [fact, GlobTek drawing Rev E]. JACK-L (2.5 mm pin) fits the same footprint if the plug is 2.5 mm. Rev 2's candidate PJ-063AH (8 A) also fits a 2.1 mm plug, but on its own footprint. Waveform's PN 3091 sheet says the plug is 2.1 x 5.5 mm [fact for PN 3091]. Label "UV 12V IN" | centre = UV_IN, sleeve = PGND_UV (GlobTek: two terminals, no switch contact) |
| F2 | **Rev 3: socketed in XF2; value chosen on the bench** (section 4.3): Littelfuse **028707.5PXCN** ATOF **7.5 A** (cold resistance 10.91 mΩ, I²t 60 A²s) if the full reel draws 6.0 A or less in the closed case, otherwise **0287010.PXCN** ATOF **10 A** (7.70 mΩ, I²t 115 A²s). Both are 32 V and interrupt 1000 A [fact, ATOF 287 sheet, 09/27/2024]. LCSC C142688 (7.5 A, 860 in stock) and C142683 (10 A, 8,995 in stock) | UV_IN to UV_IN_F |
| XF2 | Keystone **3557-2** PCB fuse holder, ATO. Taken as 20 A (listings say 20 A or 30 A; Digi-Key's page says 30 A; the lower is used). Holds either F2 value, and 20 A covers 13.5 A continuous | holds F2 |
| D2 | SMBJ28CA | UV_IN_F to PGND_UV |
| C11 | 1 µF 50 V X7R 1206 | UV_IN_F to PGND_UV |
| U9 | TI LM74502DDFR | 1 EN/UVLO = UV_IN_F; 2 GND = PGND_UV; 3 NC; 4 VCAP = VCAP_UV; 5 VS = UV_IN_F; 6 GATE = GATE_UV; 7 OV = OV_UV; 8 SRC = SRC_UV |
| C12 | 0.47 µF 25 V X7R | VCAP_UV to UV_IN_F |
| R6 | **113k** 1 % 100 ppm 0805 (rev 2; was 0.1 %) | UV_IN_F to OV_UV |
| R7 | 10.0k 1 % 100 ppm 0805 (rev 2; was 0.1 %) | OV_UV to PGND_UV |
| C13 | 10 nF 50 V | OV_UV to PGND_UV |
| Q3 | onsemi **NTMFS5C628NLT1G** (input side) (rev 3; was CSD18536KCS). Drain pad on at least 645 mm² of UV_IN_F copper (section 4.5) | drain = UV_IN_F, source = SRC_UV, gate = GATE_UV |
| Q4 | onsemi **NTMFS5C628NLT1G** (output side) (rev 3). Drain pad on at least 645 mm² of UV_12V copper | drain = UV_12V, source = SRC_UV, gate = GATE_UV |
| D17 | 1N4148W, SOD-123 SMD (rev 3.6) (dv/dt diode) | anode = GATE_UV, cathode = DVDT_UV_D |
| R8 | 1k (RG) | DVDT_UV_D to DVDT_UV |
| C14 | 220 nF 50 V X7R (Cdvdt) | DVDT_UV to PGND_UV |
| R39 | 10M | DVDT_UV to PGND_UV |
| C15, C16, C17 | Panasonic **EEU-FR1V102**: 1000 µF 35 V, 12.5 x 20 mm, 2.6 A ripple each (100 kHz, 105 °C), Z 0.018 Ω [fact, Arrow listing]. Rev 3: frequency factor 0.98 at 10 kHz and 1.00 at 100 kHz for 390–1000 µF [fact, Panasonic FR-A sheet] | UV_12V to PGND_UV |
| C18 | 4.7 µF 50 V X7R 1210, in the tight loop between D4's cathode and Q5's source | UV_12V to PGND_UV |
| J7 | **Decided (rev 3.2, O7; marked rev 3.7): J12 = Same Sky PJ-031DH (3.5 mm, 1.3 mm pin), J7 = GlobTek JACK-L (2.5 mm pin), the UV lead's board end = PP3-002BH, the fridge lead = a bought 3.5 x 1.35 mm to 5.5 mm cable. The rest of this cell is rev 3 history.** **Rev 3: GlobTek 10 A 50 V DC jack**, footprint fixed, part set by O7 (section 5.4). **JACK-C-PC-10A-RA(R)** (2.0 mm pin) with the 5.5 mm J12; the UV lead then has a PP3-002AH (5.5 x 2.1) at both ends. **JACK-L-PC-10A-RA(R)** (2.5 mm pin) with the 3.5 mm J12 of option O7; the lead then has a PP3-002BH at the board end. Label "UV OUT 12V". Rev 2's PJ-063BH (8 A) and its terminal-block fallback are replaced. No 5.5 mm jack with a 3.0 mm pin is made for 8 A or more (section 5.4) | centre = UV_12V, sleeve = **UV_SW** (the switched minus, NOT ground) |
| Q5 | onsemi **NTMFS5C628NLT1G** (the switch, low side) (rev 3; was CSD18536KCS). Drain pad on at least 645 mm² of UV_SW copper | drain = UV_SW, source = PGND_UV, gate = UV_GATE |
| R9 | 10 Ω 0.25 W (gate resistor) | UV_DRV_OUT (U7 OUTA) to UV_GATE |
| R10 | 10k (gate pull-down) | UV_GATE to PGND_UV |
| D4 | Vishay SB560 Schottky, 5 A 60 V, 0.65 V at 5 A [fact] (freewheel) | anode = UV_SW, cathode = UV_12V |
| LED2 | violet or blue 3 mm LED, "UV PWR" [pick] | anode = LED2_A, cathode = PGND_UV |
| R11 | 4.7k 0.25 W: (12.24 − 2) / 4.7k = 2.2 mA, 22 mW. With 24 V pushed into UV OUT (section 11, row 19): 4.7 mA, 103 mW (120 mW at row 19's 25.7 V; rev 3.3) | UV_12V to LED2_A |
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
  - Q3 absorbs the charging energy, ½ C V² = ½ x 3 mF x 12.24² = 0.22 J, over 45 ms: an average of 5 W.
  - **Rev 3, Q3 is now the NTMFS5C628NL (DFN, RθJC 1.3 °C/W)** [calc3.py section G]. The peak is at the start of the ramp: 12.24 V x 0.82 A = 10 W (12.9 W at I_GATE 77 µA). Fig. 11's 10 ms line allows about 120 W at 13 V (at Tc 25 °C) [fact, read]. The DC limit at Tc 25 °C is (175 − 25) / 1.3 = 115 W. So it is far inside. Junction over case: 10 W x ZθJC(45 ms) 1.1 °C/W (Fig. 13, read) = 11 °C [sim].
  - The supply never sees more than about 1 A (1.05 A at I_GATE 77 µA) at a first plug-in, so its 13.5 A shut-off is not triggered.
  - **A re-plug within about 7 s is not controlled** (rev 2 correction; section 13, inrush row). C14 is still charged, and the ramp is then set by the supply and its cable. Q3 still takes at most 0.22 J.
  - **Rev 3, re-plug with the NTMFS in Q3** [sim; calc3.py section G]. The model: a 12.24 V source behind 84 mΩ and 1 µH of cable (neither stated) into 3 mF from 0 V. The gate is charged by I_GATE (40–77 µA) against Crss feedback, and Q3 is a square-law FET through 50 A at its 3.0 V plateau, with Vth 1.2–2.0 V [pick].
    - Q3 takes 40–89 mJ, mostly within 0.24–0.45 ms, at an average of 164–204 W and a peak of 332 W or less.
    - Fig. 11's 500 µs line allows about 66 A at 13 V, about 860 W, at Tc 25 °C (rev 2 reading). The pulse is inside by about 4x.
    - Junction over case: at most 34 °C (Fig. 13 single pulse, 0.17 °C/W at 0.45 ms).
    - Bound: if the whole 0.22 J fell on Q3 within 250 µs, that is 899 W, about on the 500 µs line. That case is not expected, but it is why the margin at a warm case is [sim].

### 4.3 What limits the current

- **The supply.** Waveform PN 3091: "Overcurrent shutoff: 13.5 A" [fact for PN 3091].
  - The owner's label (YHY-12010000, DS120120C8-W) is very likely that supply, since the sheet's 24 V model is named YHY-2400500 [to check: confirm by photo or with Waveform].
  - Whether the shutoff latches, hiccups or limits current is not stated.
- **F2, ATOF blade fuse in XF2; rev 3: the value is a bench choice** (owner's decision C, 2026-12-17). Littelfuse 287 series, 32 V, interrupting 1000 A [fact, ATOF 287 sheet revised 09/27/2024]:
  - **Load:** the full reel draws 6.0 A [fact, FACTS §2]. The UV is on for about 90 s per show of about 3 min 40 s (intro 52 s, presentation 121 s, exit 10 s, plus idle; FACTS §7). Worst case: shows back to back. No relief is claimed from the 90 s on-time: the fuse's thermal time constant is not stated, so the UV is treated as on continuously.
  - **Temperature rerating** [fact]: Littelfuse's "Typical Derating Curves" table gives the maximum allowed load, with a 20 % temperature security margin already inside, in whole amps. The values between table points are a straight line [pick] [calc3.py section J].

    | Part | 20 °C | 50 °C | 60 °C | 65 °C | 85 °C |
    |---|---|---|---|---|---|
    | 7.5 A, 028707.5PXCN | 7 A | 6.33 A | 6.11 A | 6 A | 5 A |
    | 10 A, 0287010.PXCN | 10 A | 8.67 A | 8.22 A | 8 A | 7 A |

  - **Rule** [owner's decision C]: measure the full reel's current at full duty in the closed case, with the supply at its normal voltage (14.2, check 5).
    - **6.0 A or less: fit the 7.5 A fuse.** It holds 6.0 A up to 65 °C air (6.11 A at 60 °C), with no margin beyond the 20 % already inside Littelfuse's table.
    - **Above 6.0 A: fit the 10 A fuse.** It holds 8.22 A at 60 °C air, 8.67 A at 50 °C.
    - Optional extra, not required: cap the UV duty in code at (the chosen fuse's held current) / I_measured. The fuse sees the average current, because the 25 kHz ripple flows in C15–C17, not in the cable (section 4.7: 0.14 A rms in the cable at 8 A).
  - Drop (cold resistance [fact]): 7.5 A part 10.91 mΩ, 0.39 W at 6 A; 10 A part 7.70 mΩ, 0.28 W at 6 A and 1.40 W at 13.5 A. Hot resistance is higher (not stated).
  - It is also the backup if the supply's limit is missing or fails.
- **What each fuse lets through** [fact, opening times: 110 % at least 100 h; 135 % 0.75–600 s; 160 % 0.25–50 s; 200 % 0.15–5 s; 350 % 0.08–0.5 s]:
  - 7.5 A: holds 8.25 A (110 %) for at least 100 h; opens 10.1 A (135 %) in 0.75–600 s and 12 A (160 %) in 0.25–50 s. 13.5 A is 180 % and opens within 50 s. Between 8.25 and 10.1 A no time is stated; it is treated as continuous. **Continuous up to 10.1 A.**
  - 10 A: holds 11 A (110 %) for at least 100 h; 13.5 A is exactly 135 %, which opens in 0.75–600 s; 16 A (160 %) opens in 0.25–50 s. Between 11 and 13.5 A no time is stated, so 13.5 A is treated as continuous. **Continuous up to 13.5 A**, which is also the supply's shut-off.
  - **So the copper, XF2, Q3, Q4, Q5, D4 and C15–C17 are sized for 13.5 A continuous** (rev 3; rev 2: 10.1 A continuous and 13.5 A for 50 s), whichever fuse is fitted. The heat at 8, 10.1 and 13.5 A is in sections 4.5–4.7: everything stays under 125 °C at 60 °C air.
- **The jacks and plugs are not fully protected** (they are not covered by the 13.5 A sizing). A plug and socket together are good only for the lower of their two ratings. Only a part-short in the strip or the lead causes these currents: the strip itself draws 6.0 A. Contact heat is at 30 mΩ max per contact pair [fact] [calc3.py section J].

  | Part | Rating | Band over its rating, 7.5 A fuse | Band over its rating, 10 A fuse |
  |---|---|---|---|
  | J2, J7: GlobTek JACK-C/L (rev 3) | 10 A | 10–10.1 A (101 %, 3.1 W) | 10–13.5 A (up to 135 %, 5.5 W) |
  | UV lead plugs PP3-002AH / PP3-002BH, and so the J7 pair | 8 A | 8–10.1 A (up to 126 %, 3.1 W) | 8–13.5 A (up to 169 %, 5.5 W) |
  | J2 if it stays a PJ-063AH (rev 2 candidate) | 8 A | 8–10.1 A | 8–13.5 A |

  - The 10 A fuse brings back rev 1's exposure of the 8 A plugs between 8 and 13.5 A, for as long as the fault lasts. That is the price of a reel above 6.0 A. No 5.5 mm cable plug rated above 8 A was found (section 5.4).
- **No UV current sense** (O6, decided): the board does not measure the UV current.
- **Copper, IPC-2221 outer layer** [pick]:
  - Formula: I = 0.048 x ΔT^0.44 x A^0.725, with A in mil².
  - On one layer of 1 oz with a 20 °C rise: 10.1 A needs 4.8 mm, 13.5 A needs 7.1 mm. Split over both layers: 1.8 mm and 2.7 mm on each layer.
  - With a 10 °C rise, split over both layers: 10.1 A needs 2.8 mm and 13.5 A needs 4.2 mm on each layer.
  - **O5, decided: 1 oz copper.** The UV current nets are fills on **both** outer layers, stitched with vias, **at least 4.2 mm wide on each layer** (13.5 A with a 10 °C rise) and 6 mm wide where there is room (6 mm on both layers carries 17.5 A with a 10 °C rise). Those nets are UV_IN, UV_IN_F, SRC_UV, UV_12V, UV_SW and PGND_UV.
  - Why not 2 oz: 1 oz on both layers already holds 13.5 A with a 10 °C rise, and 1 oz is the fab's standard (B.5 was 1 oz). The 2 oz price difference was not checked.
  - **Rev 3:** 13.5 A is now continuous (10 A fuse), and the 4.2 mm figure already covers it. Q3, Q4 and Q5 each also need about 645 mm² of their drain net for heat (section 4.5); those areas are part of the same UV_IN_F, UV_12V and UV_SW fills.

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
- U7 adds about 4.3 mA to U11's load (1 mA plus gate charge (92 + 42) nC x 25 kHz). **Rev 3:** with an NTMFS5C628NL in Q5 as well, about **3.1 mA**: 1 mA + (42 + 42) nC x 25 kHz. The 42 nC is the NTMFS gate charge at 8 V, a straight line between 24 nC at 4.5 V and 52 nC at 10 V [calc3.py section L]. The 5 mA in U11's load stays as a bound.
- The gate drive is 7.6–8.4 V. CSD18536KCS on-resistance is flat above about 6 V (Fig. 4-7) [fact], so the 10 V figure applies: **1.6 mΩ maximum at 25 °C**, plus 3 % taken for 8 V, gives **1.65 mΩ** (rev 2, Q5). NTMFS5C628NL at 7.6 V is about 1.1 x its 10 V figure (Fig. 3) [fact], so 2.4 x 1.1 = **2.64 mΩ** for Q8 and, **rev 3, for Q5**. Q3 and Q4 are driven by U9's charge pump (at least 10.3 V), so their 2.4 mΩ figure applies.

**Why a driver chip at all:** charging the gate through 10 Ω straight from a Mega pin would take up to 50 mA, against the pin's 40 mA absolute maximum [fact].

**Rev 2: why the CSD18536KCS** [pick] rather than the CSD18532KCS, which was also read (kept as history; rev 3 replaces it, below):

| | CSD18532KCS (4.2 mΩ max, 62 °C/W, revision note says 65) | CSD18536KCS (1.6 mΩ max, 62 °C/W) |
|---|---|---|
| Q3, Q4 or Q5 at 13.5 A DC, 60 °C air, no heatsink | Tj 170 °C: fails | Tj **84 °C** |

In rev 2 the CSD18536KCS stayed for Q3, Q4 and Q5 (the 6–10 A UV path). Price: $4.01 at 10 from Digi-Key (2,118 in stock); LCSC had only 5, at $7.58.

**Rev 3: Q3, Q4 and Q5 become the NTMFS5C628NLT1G too, so all eight FETs are one part** (owner's decision B: the board maker reflows the SMD parts, so a DFN is no longer a hand-soldering problem). At 13.5 A continuous in 60 °C air, each on 645 mm² of 1 oz drain copper:

| | CSD18536KCS (rev 2), TO-220, no heatsink, 62 °C/W | NTMFS5C628NL (rev 3), 645 mm² of 1 oz, 50 °C/W |
|---|---|---|
| Q3, Q4 (DC) | 84 °C | **89 °C** |
| Q5 (25 kHz, VDD 7.6 V) | 102 °C | **107 °C** (118 °C with a 10 °C local board rise) |
| Price at 10 | $4.01 (Digi-Key) | $0.55 (LCSC C145537, 3,707 in stock) |

The NTMFS holds 13.5 A continuous on a pad that fits the board (section 4.5), so no fix is needed. If the bench shows otherwise, the smallest fix is 2 oz copper on the same areas: onsemi's own 40 °C/W figure on 650 mm² of 2 oz gives Q5 96 °C [calc3.py section B].

**Rev 2: the five low-current FETs (Q1, Q2, Q6, Q7, Q8) become one smaller, cheaper part: onsemi NTMFS5C628NLT1G** [pick]. Rev 1 used the CSD18536KCS for all eight ("one part type"); in these five places it was far larger than needed.

NTMFS5C628NL [fact, onsemi datasheet Rev 3, Jan 2026]:
- 60 V; VGS ±20 V; Tj up to 175 °C.
- Rds(on) max 2.4 mΩ at 10 V, 3.3 mΩ at 4.5 V. Normalised on-resistance (Fig. 5): about 1.1 at 50 °C, 1.4 at 100 °C, 1.55 at 125 °C.
- VGS(th) 1.2–2.0 V, about −5 mV/°C.
- Ciss 3600 pF, Coss 1700 pF, Crss 28 pF at 25 V (Crss about 500 pF at 0 V, Fig. 7).
- Qg 52 nC at 10 V; Qgs 12 nC, Qgd 4.5 nC, Qg(th) 6.0 nC; plateau about 3.0 V at 50 A. Internal gate resistance: not stated in the text read.
- RθJA 40 °C/W on 650 mm² of 2 oz copper; RθJC 1.3 °C/W. With 1 oz and smaller pads it is worse: **125 °C/W (a minimum-pad figure) is taken below** so the result holds whatever the layout gives.
- (rev 3) Thermal impedance (Fig. 13, single pulse, read): about 0.07 °C/W at 0.1 ms, 0.18 at 0.5 ms, 0.25 at 1 ms, 0.7 at 10 ms, 1.1 at 45 ms, 1.3 from 0.1 s.
- (rev 3) Same package, second anchor: onsemi **NTMFS4C08N** (SO-8FL, case 488AA) states RθJA **49.8 °C/W on a 1 in² (645 mm²) 1 oz pad** and **164.6 °C/W on the minimum recommended pad** (its RθJC is 4.9 °C/W) [fact, NTMFS4C08N datasheet]. Rev 2's 125 °C/W for the small FETs sits between these two anchors, and the NTMFS4C08N minimum-pad figure says it is not conservative for a truly minimal pad. For Q1, Q2 and Q6–Q8 in the cases of the table below, 164.6 °C/W adds at most about 4 °C (all stay under 80 °C). The exception is the 13.5 A double fault: on a truly minimum pad Q1 or Q2 would not settle under 175 °C. It lasts at most about 13 s (F1), so the layout gives Q1 and Q2 drain copper well beyond the minimum pad (the SETUP nets are wide anyway), and the simulation checks that fault [sim].
- IDSS 10 µA at 25 °C. Package DFN5 5 x 6 mm (SO-8FL): pins 1–3 source, 4 gate, 5 and the pad drain.
- Price and stock (2026-12-17): $0.55 at 10, LCSC C145537, 3,697 in stock (3,707 at the rev 3 check); $1.33 at 10, Digi-Key, 26,129 in stock. Eight per board, 48 for six boards.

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
- VCAP rule (10 x the gate capacitance): 0.47 µF against 2 x 3.6 nF x 10 = 72 nF. Met. (Rev 3: the same for U9 with Q3 and Q4 now NTMFS; rev 2 checked it against the larger CSD gates.)

**Drain-to-gate coupling at plug-in (Q8, U7 unpowered, R15 = 10k):**
- The charge through Crss as FR_24V rises 0 → 26.4 V is about 2.9 nC (Fig. 7, read). It lands on Cgs (about 3.6 nF) and drains through R15.
- FR_24V rising with a 1 µs time constant (a hard edge): VGS peaks at **0.71 V**. With 44 µs (cable-limited re-plug): 0.37 V. With the first-plug-in ramp (14.5 ms): 9 mV. [calc2.py section K]
- VGS(th) is at least 1.2 V at 25 °C, about 1.0 V at 60 °C. Margin at least 0.3 V.
- If it were ever exceeded, the fridge strip would glow for a few microseconds: harmless. R15 is the lever, but a weak one for fast edges (4.7k gives 0.68 V at 1 µs), because Cgs takes most of the charge.
- Q1, Q2, Q6 and Q7 are held at SRC by the LM74502 (GATE to SRC 0.4–2 Ω when off [fact]). Their reversed hot-plug stays a bench check (14.2, check 5).

**Package:** the 5 x 6 mm part has its drain pad underneath, so it needs reflow, hot air or a hot plate. **Rev 3: decided by the owner (decision B): the board maker reflows every SMD part** (U7–U11, Q1–Q8, D1–D3 and the SMD capacitors and divider resistors). The owner hand-solders the through-hole parts. The rev 2 fallback (CSD18536KCS for all eight if only an iron is used) is no longer needed.

### 4.5 Losses and junction temperatures (rev 3: Q3–Q5 are NTMFS5C628NL on 645 mm² of drain copper, no heatsink)

**Pad area per DFN** [pick, sim] [calc3.py sections A and B]:
- **What is needed at 13.5 A continuous in 60 °C air for Tj ≤ 125 °C:** Q3 and Q4 dissipate 0.68 W each at 125 °C and need RθJA ≤ 96 °C/W. Q5 dissipates 0.99 W and needs ≤ 66 °C/W. With a 10 °C local board rise from the neighbours and the copper itself, the limits are ≤ 81 and ≤ 55 °C/W.
- **The anchors for this package:** 49.8 °C/W on 645 mm² of 1 oz and 164.6 °C/W on the minimum recommended pad (NTMFS4C08N, same SO-8FL case); 40 °C/W on 650 mm² of 2 oz (NTMFS5C628NL) [fact]. No maker figure between them was found, so no curve is drawn between them.
- **Pick: each of Q3, Q4 and Q5 sits on at least 645 mm² of its own drain net on the top layer (1 oz).** The same area is mirrored on the bottom layer and joined by thermal vias (0.3 mm drill at about 1 mm pitch, placed around the drain pad, not in it, so no solder wicks away) [pick]. Only the top-layer anchor, **50 °C/W**, is credited; the bottom copper and the vias are margin.
  - Q3's area is UV_IN_F, Q4's is UV_12V and Q5's is UV_SW. These are the UV fills of section 4.3, widened.
  - Together that is 3 x 645 = 1,935 mm² of top copper, about 13 % of a 150 x 100 mm board. It goes in the UV section at the right-hand overhang (section 10).
- **The minimum pad fails:** Q5 at 10.1 A in 60 °C air would reach 179 °C.
- Q5's area is the switching node UV_SW. Its capacitance through 1.6 mm of FR-4 is small (about 16 pF), but its coupling into the audio is part of simulation item 3 (section 6).

**Model** [calc3.py section B]:
- Conduction: I² x Rds x k(Tj). Rds is 2.4 mΩ for Q3 and Q4 (gates from U9's pump) and 2.64 mΩ for Q5 (7.6 V drive). k comes from NTMFS Fig. 5: 1.10 at 50 °C, 1.23 at 75 °C, 1.38 at 100 °C, 1.55 at 125 °C. Worst case is taken at full duty.
- Q5 switching: E = ½ x 12.84 V x I x (t_on + t_off), with 12.84 V = 12.24 V + 0.6 V for D4.
  - Switching charge: Qgd 4.5 + (Qgs 12 − Qg(th) 6) = 10.5 nC [fact]. Internal RG is not stated; 2 Ω is taken.
  - Plateau at 8–13.5 A: 2.8 V is taken for turn-on and 2.0 V for turn-off, the slow end of each (Vth 1.2–2.0 V; 3.0 V at 50 A) [pick].
  - Turn-on: (7.6 − 2.8) / (7.5 + 10 + 2) = 0.25 A, so 43 ns (37 ns at VDD 8.4 V). Turn-off: 2.0 / (1 + 10 + 2) = 0.15 A, so 68 ns.
  - Output capacitance: ½ x 2.5 nF (energy-equivalent at 12 V, taken) x 12.84² x f.
- Junction: RθJA 50 °C/W, iterated with k(Tj).

**Q5 at 8 A by frequency** (VDD 7.6 V) [calc3.py section C]:

| f | TOP (16 MHz) | Steps | Switching loss | Conduction loss | Q5 Tj at 50 °C air | at 60 °C air | Gate-drive power (in U7 and R9) |
|---|---|---|---|---|---|---|---|
| 1 kHz | 15999 | 16000 | 6 mW | 195 mW | 60.0 °C | 70.5 °C | 0.4 mW |
| 2 kHz | 7999 | 8000 | 12 mW | 195 mW | 60.3 °C | 70.8 °C | 0.7 mW |
| 4 kHz | 3999 | 4000 | 24 mW | 195 mW | 61.0 °C | 71.4 °C | 1.4 mW |
| **25 kHz** | **639** | **640** | **148 mW** | **201 mW** | **67.4 °C** | **77.9 °C** | 8.8 mW |

Rev 2 (CSD18536KCS, 62 °C/W, VDD 7.6 V) gave 170 mW + 125 mW at 25 kHz: 68 °C and 79 °C. The NTMFS has more conduction loss and less switching loss, and the result is the same within 1 °C. (The rev 1 and rev 2 table, from `b6calc/fet36.py` and calc2.py section G, is in `_history/decisions_r2.md`.)

**Q3, Q4 and Q5 at the three currents** (Tj in 50 °C / 60 °C air; 645 mm², 50 °C/W) [calc3.py section B]:

| Current | Why | Q3, Q4 each (DC) | Q5 at 25 kHz, VDD 7.6 V |
|---|---|---|---|
| 8 A | headroom over the 6.0 A reel | 0.18 W: 59 / 69 °C | 0.35 W (0.20 conduction + 0.15 switching): 67 / 78 °C |
| 10.1 A | continuous with the 7.5 A fuse | 0.29 W: 64 / 75 °C | 0.52 W: 76 / 87 °C |
| **13.5 A** | **continuous with the 10 A fuse** (the supply's shut-off) | **0.54 W: 77 / 89 °C** | **0.89 W: 95 / 107 °C** |

- All are under 125 °C.
- The three FETs together give 2.08 W at 13.5 A, and the copper carries its own I²R. With a 10 °C local board rise on top of 60 °C air, Q3 and Q4 reach 100 °C and Q5 118 °C at 13.5 A [sim].
- On onsemi's 2 oz figure (40 °C/W on 650 mm²), Q5 is 96 °C at 13.5 A in 60 °C air.
- **U7:** (9 + 9) mW of gate drive plus 1 mA x 8.4 V ≈ 0.03 W, at 126 °C/W [fact], so +3 °C.

**The FETs are not the biggest heat source.** At 8 A, worst case (the normal load is the 6.0 A reel; 8 A is kept as headroom):

| Source | Heat |
|---|---|
| J2 contacts: 8² x 30 mΩ max [fact] | up to 1.9 W |
| J7 contacts: 8² x 30 mΩ max | up to 1.9 W |
| F2 at 8 A (cold resistance [fact]; hot is higher, not stated) | 0.70 W (7.5 A part) or 0.49 W (10 A part); 0.39 / 0.28 W at 6 A |
| Q3 + Q4 + Q5 at 25 kHz | 0.18 + 0.18 + 0.35 W |
| D4 | 0.21 W |
| **UV section total** | **about 5.4 W** worst; typical contact resistance is lower (not stated) |

- At 13.5 A (a fault with the 10 A fuse): up to 5.5 W in each contact pair, 1.4 W in F2 (cold figure), 2.1 W in the FETs and 0.73 W in D4, about 15 W for as long as the fault lasts.
- The PP3-002AH and PP3-002BH plugs are rated −25 to 70 °C [fact], and the jacks −25 to 85 °C.
- **GlobTek's own thermal note** for these jacks (on 22 x 28 mm of 2 oz copper on both sides, in still air) [fact]:
  - at 10 A in 55 °C air the centre pin reached 116.4 °C (JACK-C) and 132.8 °C (JACK-L);
  - at 8 A in 85 °C air it reached 156.5 °C and 142.0 °C;
  - GlobTek recommends board material rated at least 130 °C for the 55 °C / 10 A case.
- Scaled by I² to the 6.0 A reel in 50 °C air [pick], the pin is about 72 °C (JACK-C) or 78 °C (JACK-L). The board's FR-4 temperature rating is [to check with the maker].
- J2 and J7 sit in the case wall, half outside, but their temperature at 8 A is [to check on the bench] (14.2, check 5).
- The case vents (step 3) must cover the jacks as well as the FETs.
- **Rev 3: the jacks' heat and the FET copper.** J7's centre lands on UV_12V (Q4's drain net) and its sleeve on UV_SW (Q5's); J2 reaches Q3's net (UV_IN_F) through F2. At 10–13.5 A a jack-and-plug pair puts out up to 3.0–5.5 W at its 30 mΩ maximum (section 4.3), several times Q5's 0.9 W. The Tj figures above do not include it.
  - **Pick:** the jack pads sit outside the 645 mm² areas, joined to them by the ≥ 4.2 mm current paths of section 4.3, at least 15 mm from the nearest FET [pick].
  - The FET and jack temperatures with both carrying the reel current are [to check on the bench] (14.2).

### 4.6 Heatsink

**Not needed** [pick, sim].
- In 60 °C air, on 645 mm² of 1 oz drain copper, every FET stays at or below:
  - 107 °C at 13.5 A continuous (118 °C with a 10 °C local board rise);
  - 87 °C at 10.1 A;
  - 78 °C at 8 A.
- **Rev 3:** a DFN takes no clip-on heatsink, so rev 2's 5 mm of clearance for a clip-on is dropped. If the bench shows a FET too hot, the levers are 2 oz copper (Q5 96 °C at 13.5 A) or more drain copper.
- The case puts vents over the UV section (plan step 3).

### 4.7 Freewheel diode, bulk capacitors, overshoot

**D4 (SB560).** The lead and strip wiring store energy (taken as 5 µH, not stated). At turn-off the current decays through D4 over t = L x I / V = 5 µH x I / 12.6 V. Rev 3 VF model: a straight line through VF 0.65 V max at 5 A [fact], i.e. 0.45 V + 0.04 V/A [pick]; above 5 A it is not stated. RθJA is 25 °C/W with 9.5 mm leads [fact] [calc3.py section E].

| Current | Decay | D4 average at 25 kHz | D4 loss | D4 Tj at 50 / 60 °C air |
|---|---|---|---|---|
| 6.0 A (reel) | 2.4 µs | 0.18 A | 0.11 W | 53 / 63 °C |
| 8 A | 3.2 µs | 0.32 A | 0.21 W | 55 / 65 °C |
| 10.1 A | 4.0 µs | 0.51 A | 0.36 W | 59 / 69 °C |
| **13.5 A** | 5.4 µs | 0.90 A | **0.73 W** | **68 / 78 °C** |

- Rev 2's lower-frequency figures at 8 A stand: 13 mA and 8 mW at 1 kHz, 51 mA and 34 mW at 4 kHz (rev 3.3: on rev 3's VF line; rev 2's flat 0.6 V gave 30 mW).
- D4 is rated 5 A average, with a 220 A surge for 8.3 ms [fact]. (Rev 2 wrote 150 A; the Vishay SB520–SB560 sheet says 220 A.)

**Bulk C15–C17.** The PWM's ripple current at duty D = 0.5 is 8 x √(0.25) = 4.0 A rms. It splits between the bulk capacitors and the supply cable. The model: cable 1 µH and 42 mΩ, bulk 3000 µF with 6 mΩ ESR (neither stated); script `b6calc/ripple3.py`. The cable and bulk resonate at 1 / (2π √(1 µH x 3 mF)) = **2.9 kHz**.

| f | Bulk capacitors | Supply cable |
|---|---|---|
| 1 kHz | 2.85 A rms | 2.91 A rms |
| 2 kHz | 3.61 A rms | 1.97 A rms |
| 4 kHz | 3.96 A rms | 1.06 A rms |
| 25 kHz | 3.99 A rms (1.33 A per capacitor) | 0.14 A rms |

- **Rev 3: the rating corrected for frequency** (this closes rev 2's open check). Panasonic's FR factor for 390–1000 µF is 0.98 at 10 kHz and 1.00 at 100 kHz [fact, FR-A sheet]. 0.98 is taken for 25 kHz, so the rating is 2.6 x 0.98 = **2.55 A rms per capacitor** (at 105 °C) [calc3.py section F].

| Strip current at D = 0.5 | Total ripple | Per capacitor | Share of 2.55 A |
|---|---|---|---|
| 6.0 A (reel) | 3.00 A rms | 1.00 A | 39 % |
| 8 A | 4.00 A rms | 1.33 A | 52 % |
| 10.1 A | 5.05 A rms | 1.68 A | 66 % |
| **13.5 A (rev 3, continuous)** | **6.75 A rms** | **2.25 A** | **88 %** |

- All are under the rating, which is stated at 105 °C. In 50–60 °C air the capacitors run cooler than that point.

**Ripple on UV_12V at 25 kHz:**
- Capacitive: 8 x 0.25 / (25 kHz x 3 mF) = 27 mV.
- ESR: 8 x 6 mΩ = 48 mV.
- Inductance (rev 3, NTMFS current fall about 28 ns): 5 nH x 8 A / 28 ns = 1.4 V spikes at 8 A, 2.4 V at 13.5 A, each lasting under 100 ns. These are removed by C18 and by C13's 92 µs filter on the OV pin. The OV pin sits on the input side anyway.

**Drain overshoot (Q5), rev 3** [calc3.py section D]:
- The drain current falls in about 28 ns: Qgs − Qg(th) = 6 nC leaves through 1 + 10 + 2 Ω from a 2.8 V plateau, at 0.22 A.
- With 20 nH of loop (not stated), the peak is 12.24 + VF(D4) + 20 nH x I / 28 ns. That gives **18.8 V at 8 A, 20.3 V at 10.1 A and 22.9 V at 13.5 A**, against 40 V (two-thirds of 60 V) [sim].
- Rev 2 (CSD18536KCS, 72 ns) gave 15.2 V at 8 A.

---

## 5. Fridge path (1 A at 24 V)

### 5.1 Parts

| Ref | Part | Connections |
|---|---|---|
| J3 | **Designed for a 5.5 mm barrel plug** (rev 2): the fridge adapter's round plug looks like the common 5.5 mm type (FACTS §3b). **Rev 3: GlobTek JACK-C-PC-10A-RA(R) (2.0 mm pin) or JACK-L-PC-10A-RA(R) (2.5 mm pin): 10 A, 50 V DC, 30 mΩ max, −25 to 85 °C, through-hole [fact, GlobTek drawings Rev E/E1]. The two share one footprint** (not the PJ-063's: no PJ-063-size jack rated above 24 V was found). This answers rev 2's voltage point: the jack is now rated above the fridge supply's assumed 26.4 V; the adapter's own plug has no stated rating (section 5.4). **The exact part stays OPEN** until the adapter's plug is measured (14.1). Label "FRIDGE 24V IN" | centre = FR_IN, sleeve = PGND_FR (polarity [to check] from the adapter's label) |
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
| D18 | 1N4148W, SOD-123 SMD (rev 3.6) (dv/dt diode) | anode = GATE_FR, cathode = DVDT_FR_D |
| R40 | 1k | DVDT_FR_D to DVDT_FR |
| C33 | 33 nF 50 V X7R. Inrush 60 µA x 221 µF / 33 nF = 0.40 A (0.52 A at I_GATE 77 µA); ramp 26.4 x 33 nF / 60 µA = 15 ms | DVDT_FR to PGND_FR |
| R41 | 10M | DVDT_FR to PGND_FR |
| C22 | 220 µF 50 V low-ESR electrolytic. Ripple at 25 kHz, 1 A, D = 0.5 is 0.41 A rms. Rev 1's candidate, Panasonic EEU-FR1H221, is out of stock at LCSC and Digi-Key (Digi-Key: backorder, 37-week lead time). **Rev 2 candidate: Nichicon UHE1H221MPD**, 1.05 A at 100 kHz, 10 x 16 mm, 5 mm pitch, 105 °C, $0.46 at 10, Digi-Key 63,321 in stock [fact, Digi-Key page] | FR_24V to PGND_FR |
| C23 | 1 µF 50 V X7R, next to D8 and Q8 | FR_24V to PGND_FR |
| F4 | Bourns MF-R185 (output fuse; see 5.3) | FR_24V to FR_OUT_P |
| J12 | **Decided (rev 3.2, O7; marked rev 3.7): J12 = Same Sky PJ-031DH (3.5 mm, 1.3 mm pin), J7 = GlobTek JACK-L (2.5 mm pin), the UV lead's board end = PP3-002BH, the fridge lead = a bought 3.5 x 1.35 mm to 5.5 mm cable. The rest of this cell is rev 3 history.** **Rev 3: a round DC socket for the kit's own fridge lead** (owner's decision A; rev 2's Amass XT30PW-F is removed). **Designed for a 5.5 mm plug with a 2.5 mm pin: GlobTek JACK-L-PC-10A-RA(R)**, 10 A, 50 V DC [fact]. **The exact part stays OPEN** until the lead's board-end plug is measured. Option O7 (recommended, owner to decide): Same Sky **PJ-031DH**, a 3.5 mm socket with a 1.3 mm pin, 3.5 A, 24 V DC, through-hole [fact], with the lead re-plugged (section 5.4). Label "FRIDGE OUT 24V" | centre = FR_OUT_P, sleeve = FR_SW (switched minus, NOT ground). Polarity to match the kit lead [to check on the bench] |
| Q8 | onsemi NTMFS5C628NLT1G (the switch) (rev 2; was CSD18536KCS) | drain = FR_SW, source = PGND_FR, gate = FR_GATE |
| R14 | 10 Ω 0.25 W | FR_DRV_OUT (U7 OUTB) to FR_GATE |
| R15 | 10k | FR_GATE to PGND_FR |
| D8 | SB560 (freewheel). **Cathode on FR_24V, upstream of F4** (see 5.3) | anode = FR_SW, cathode = FR_24V |
| LED3 | warm-white or yellow 3 mm LED, "FRIDGE PWR" [pick] | anode = LED3_A, cathode = PGND_FR |
| R16 | 10k 0.25 W, 1206 SMD (rev 3.6): (26.4 − 2) / 10k = 2.4 mA, 60 mW | FR_24V to LED3_A |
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

- **Rev 3:** J12 is a 5.5 mm socket with a 2.5 mm pin (or a 3.5 mm socket under O7). A 2.1 mm supply plug (S9; S12 per its sheet) cannot enter it, so a supply reaches FRIDGE OUT reversed only through an adapter or on bare wires (section 11, rows 21–25).
- If the 12 V 10 A supply ever is connected reversed, D8 conducts its full 13.5 A. With D8's cathode on FR_24V (upstream of F4), that current also passes through F4. F4 trips in at most about 8.7 x (9.25 / 13.5)² = 4.1 s (scaled from the 8.7 s at 9.25 A figure). Until then D8 carries about 13 W (VF taken as 1.0 V at 13.5 A; above 5 A not stated) [sim: D8 junction] [calc3.py section K].
- If D8's cathode were on FR_OUT_P instead, F4 would be bypassed.
- In normal use, F4 carries the strip current (1 A, 0.1 W) and also sits in the freewheel loop. It holds 1.26 A at 60 °C.
- (rev 3) F4 also caps the current into anything that is wrongly put on FRIDGE OUT, such as the UV strip (section 5.4): it trips at 3.7 A within seconds.

### 5.4 Fridge connections: J3, J12, the kit's fridge lead and the strip end (rev 3)

**Rev 3.2 (main agent, 2026-12-17): option O7 below is decided, with a bought ready-made 3.5 x 1.35 mm to 5.5 mm cable in place of the "kit lead" (there is no separate kit lead: the cable into the case is the white box's own output cable). J12 = PJ-031DH, J7 = JACK-L, UV lead board end PP3-002BH. See 14.3.**

**What the board replaces** [fact, FACTS §3b]: the kit's chain is adapter → barrel joint (black plug with ferrite into a white-sleeved socket lead) → white box "INPUT DC 5-24V" → lead into the case → second barrel joint (white-sleeved plug into a black socket) → strip in its aluminium channel. The board replaces the white box. **Rev 3 (owner's decision A, 2026-12-17): the kit's own lead into the case is reused, from J12 to the strip's black socket.** Rev 2's XT30 socket, its new fridge lead and the strip pigtail are removed.

**J3 FRIDGE IN:** the adapter's own plug goes straight into J3 (section 5.1): GlobTek JACK-C or JACK-L on one footprint, 50 V DC, exact part OPEN until the plug is measured. The adapter's 24 V reaches only the fridge guard. If it is pushed into J1 or J2 instead, the cut-offs block it (rows 5 and 11).

**The kit lead's board end.** FACTS §3b does not say whether the lead comes off the white box [to check on the bench, 14.2 item 2].
- **If it ends in a plug that comes out of the box:** measure the plug (outer and inner size). Also measure the polarity, with a meter on the box's socket while the box still runs, before it is retired.
- **If it is wired into the box (or ends in a socket):** the owner cuts it at the box, keeping it as long as possible, and solders on a plug, with centre = the wire that was + at the box [to check with a meter]. The plug depends on J12:
  - **Same Sky PP3-002BH** for the 5.5 mm J12: 5.5 x 2.5 mm, 8 A, 24 V DC, −25 to 70 °C, cable plug [fact];
  - **Same Sky PP3-002D** for option O7: 3.5 x 1.35 mm, 5 A, 24 V DC, −25 to 70 °C [fact];
  - **Same Sky PP3-002AH** (5.5 x 2.1 mm, 8 A, 24 V DC) only if a 2.1 mm plug were wanted. That is not recommended (see the table).
- The strip end of the lead is not touched.

**Which board-side swaps matter.** Two are harmful:
1. **The UV lead's board end into J12:** the UV strip on FRIDGE OUT, so up to 26.4 V on a 12 V strip.
2. **S12 (or S9) into J12**, with S24 in J3, S9 or S12 powering SETUP, and the fridge switched on:
   - Q8 then holds the supply's minus at ground while F4 holds its plus at FR_24V, so up to 26.4 V is forced across a 12 V supply's output in its own polarity.
   - Nothing on the board blocks it; only S24's limit (about 1.5 A assumed) and F4 (trips at 3.7 A) bound the current.
   - **Not shown harmless** (S12's output capacitor rating is not stated). Rev 2's XT30 kept every barrel plug out of J12; a 5.5 mm J12 does not, so the pin size has to.
- A 2.1 mm plug hole cannot pass a 2.5 mm pin. A 2.5 mm hole goes loosely onto a 2.0 mm pin and often makes contact.
- **So J12 takes the 2.5 mm pin, and every plug that must stay out of J12 has a 2.1 mm hole:** the UV lead (PP3-002AH at both ends), S9 [fact] and S12 [fact for PN 3091; to check by photo]. J7 then needs a 2.0 mm pin (GlobTek JACK-C).
- With the 2.5 mm J12, swaps 1 and 2 are impossible. **If the S12 photo shows a 2.5 mm plug, swap 2 becomes possible again, and O7 is then required, not optional.**

**No larger barrel family for J7 exists at 8 A.** The brief asked for a J7 and UV-lead family that no 5.5 mm plug fits, such as 6.3 or 6.5 mm with a 3.0 mm pin, rated at least 8 A (10 A preferred), with both the PCB jack and the cable plug in stock. Found:
- Same Sky **PJ-048H**: 3.0 mm pin, 6.5 mm, **5 A**, 24 V DC, through-hole right angle [fact].
- Adam Tech **ADC-H-010**: 3.0 mm pin, **5 A**, 12 V DC; Digi-Key MX 1,127 in stock, $0.775 [fact].
- Both are under 8 A. No 3.0 mm-pin jack rated 8 A or more, with a matching cable plug, was found at Digi-Key or LCSC.
- The "6.5 mm" in the GlobTek and Same Sky PJ-080BH / PJ-082BH (10 A) listings is the socket's bore for a 5.5 mm plug, not a different family.
- So the answer comes from the other side: the decision table and option O7 below.

**Option O7 (recommended): a smaller family for J12.** J12 carries only 1 A, so it can be a 3.5 mm socket.
- **J12 = Same Sky PJ-031DH:** 1.3 mm pin, for a 3.5 x 1.35 mm plug; 3.5 A, 24 V DC, 50 mΩ, −25 to 85 °C, through-hole right angle [fact]. Digi-Key MX CP-031DH-ND, 2,675 in stock, $0.678 at 10; LCSC C3094924, 35 in stock.
- **Lead plug = Same Sky PP3-002D:** 3.5 x 1.35 mm cable plug, 5 A, 24 V DC, 30 mΩ [fact]. Digi-Key MX CP3-1003-ND, 15,707 in stock, $2.056 at 10.
- No 5.5 mm plug (the UV lead, S9, S12, S24) enters a 3.5 mm socket. The PP3-002D's 1.35 mm hole cannot pass any 2.0 or 2.5 mm pin. **Every board-side swap between J7 and J12, and every supply into J12, becomes impossible by size.** The kit lead's strip end is not re-plugged, so it can still be looped back into J1 or J2 (J3 or J7 if its size fits) while its board end sits in J12: row 41, harmless.
- J7 can then go back to a 2.5 mm pin (GlobTek JACK-L) with a PP3-002BH at the UV lead's board end. That also keeps S9 and S12 (2.1 mm) out of J7, as in B.5 and rev 2.
- What it costs:
  - the owner solders one plug onto each of the six kit leads, at the board end only;
  - the board is $2.51 cheaper and the leads $0.33 dearer per unit, against the default [cost3.py];
  - J12's footprint changes, so O7 must be decided before layout.
- O7 needs the owner's yes (14.3).

**Decision table by what the kit lead's board end turns out to be** (bench check 14.2 item 2):

| Kit lead's board end | Do | J12 | J7; UV lead's board end | Board-side swaps that stay possible |
|---|---|---|---|---|
| A plug of 3.5 x 1.35 mm, or another with a hole under 2.0 mm and a body under 5.5 mm (such as 4.0 x 1.7 mm; the owner remembered the 24 V LED using "a smaller dc plug") | keep it | a jack matched to it (PJ-031DH for 3.5 x 1.35) | JACK-L (2.5 mm pin); PP3-002BH | **none**. Supplies: S24 enters J7 only if its plug is 2.5 mm (rows 19, 20) |
| A plug of 5.5 x 2.5 mm | keep it (the default design), or re-plug for O7 | JACK-L (2.5 mm pin) | JACK-C (2.0 mm pin); PP3-002AH | the fridge lead into J7 (a loose fit: 12 V on the 24 V strip, harmless, row 33). Supplies: S9, S12 or S24 into J7 (harmless the right way round; reversed through an adapter, S12 (row 18) and S24 while S12 runs the UV (row 20) are not shown harmless) |
| A plug of 5.5 x 2.1 mm | re-plug: PP3-002D (O7, recommended), or PP3-002BH (then as the row above) | as chosen | as chosen | as the row chosen. **Keeping the 2.1 mm plug is not recommended:** J12 would then need a 2.0 mm pin, and swaps 1 and 2 above become possible |
| Wired into the box, a socket, or any other plug | cut at the box; fit PP3-002D (O7, recommended) or PP3-002BH | as chosen | as chosen | as the row chosen |

In every row, the kit lead's strip end can also be looped back into J1 or J2 (J3 or J7 if its size fits) while its board end sits in J12: row 41, harmless.

**Voltage ratings** (rev 2's open point on J3):
- **J3 and the 5.5 mm J12:** the GlobTek jacks are rated 50 V DC, above 26.4 V [fact]. No PJ-063-footprint jack rated above 24 V was found; the GlobTek footprint is different, but JACK-C and JACK-L share it.
- **Plugs, and O7's jack:** the PP3-002AH, PP3-002BH and PP3-002D plugs, and the PJ-031DH jack, are labelled 24 V DC [fact]. No 5.5 mm or 3.5 mm cable plug rated above 24 V was found. The adapter's own plug and the kit lead's plug have no stated rating.
- So with the fridge supply at its assumed 26.4 V, the plug side (and O7's jack) run up to 10 % above their label.
  - The label is not a breakdown figure: the same parts are tested at 100 MΩ insulation at 500 V DC and a 500 V AC withstand [fact].
  - **Risk accepted as a [pick].** The fridge supply's real voltage is [to check on the bench]; at 24.0 V or less there is no issue.

**Labels and colours** [pick] (the owner's chosen guard for the strip end):
- "24 V FRIDGE" labels and yellow heat-shrink on the kit lead at both ends. "12 V UV" labels and violet heat-shrink on the UV lead at both ends.
- Case labels at J7 ("UV OUT 12V", violet) and J12 ("FRIDGE OUT 24V", yellow) match. The fridge adapter gets a "24 V FRIDGE ONLY" label.
- **The UV strip's unused end is closed** with a blind plug (a PP3-002AH with its cable entry sealed under heat-shrink) or a cap [pick]. The UV strip has a female socket at both ends (FACTS §2).

**What only the labels guard against** (residual risk, accepted by the owner on 2026-12-17):
- **The kit lead's strip end into the UV strip's 5.5 x 2.1 socket** (row 34), if its plug fits there. The UV strip then runs from FRIDGE OUT.
  - It would try to draw far more than its 6.0 A at 24 V.
  - The current is capped by S24's own limit (about 1.5 A assumed, not stated) and by F4 (hold 1.26 A at 60 °C, trips at 3.7 A within seconds). Both are under the strip's normal 6.0 A, so it is probably dim rather than burnt.
  - S24's behaviour at its limit is not stated, so this is **not shown harmless**.
- **The same lead in the UV strip's free end while the UV lead is in the other end.** FR_24V and UV_12V then meet in the strip's own wiring.
  - UV_12V is pulled up toward the fridge voltage through F4. C15–C17 (35 V) take it, and U9 trips at 16.82 V or less and blocks S12.
  - The strip still sees the fridge voltage. **Not shown harmless.** The blind plug on the unused end stops this case.
- **S24's own plug pushed into the UV strip's socket, bypassing the board** (row 37), if the sizes match. Then only S24's own limit applies.
- Home-made leads from some other supply.

---

## 6. Dimming frequency: 25 kHz [pick, sim]

Timer4 runs D6 (OC4A) and D7 (OC4B) together: fast PWM, ICR4 = TOP = **639**, prescaler 1, so 16 MHz / 640 = **25.0 kHz**, with 640 steps [fact, FACTS §5].

| Reason | 1 kHz | 4 kHz | 25 kHz |
|---|---|---|---|
| Q5 heat at 8 A, 50 °C air, no heatsink (4.5) | 60.0 °C (rev 3, NTMFS on 645 mm²; rev 2: 57.8 °C) | 61.0 °C (rev 2: 59.1 °C) | 67.4 °C (rev 3; rev 2, CSD at VDD 7.6 V: 68 °C) |
| D4 average current with a 5 µH lead | 13 mA | 51 mA | 0.32 A |
| Audible through the shared ground | In the audio band. The star ground stops conduction, but magnetic pick-up from the 8 A UV lead into speaker wiring run beside it is possible. An earlier rough estimate for a speaker pair alongside the UV lead was about 33–39 dB SPL at 2–4 kHz (not stated; [sim]). B.5 measured 43–58 dB at 1 kHz through a shared supply, a path B.6 no longer has. | same as 1 kHz | Above hearing by every path |
| Supply-cable ripple (3000 µF bulk) | 2.91 A rms | 1.06 A rms; 4 kHz is also just above the 2.9 kHz cable resonance | 0.14 A rms |
| Bulk capacitor ripple | 2.85 A rms | 3.96 A rms | 3.99 A rms (52 % of the frequency-corrected 2.55 A per capacitor) |
| Camera: leftover flicker in a 1/60 s exposure, about 1 / (f x t) | 6 % | 1.5 % | 0.24 % |
| Camera: rolling-shutter bands at short exposures | coarse bands | fine bands | finer than a few sensor rows |
| Fade smoothness at the bottom: first step | 0.006 % | 0.025 % | 0.156 % |

**Pick 25 kHz.**
- With a few-mΩ switch, heat no longer argues for a low frequency. The plan's reason for 1–4 kHz ("cuts the UV switch's heat a lot") came from a 25 mΩ-class switch. Here (rev 3, NTMFS5C628NL on 645 mm²) 25 kHz costs 0.15 W more in Q5 and about 0.2 W more in D4, at most +8 °C.
- 25 kHz is the only candidate that is inaudible by every coupling path. It barely loads the supply cable. It is the best for visitors' phone cameras.
- 4 kHz sits next to the cable resonance.
- **Cost:** a coarser fade at the bottom.
  - One step is 62.5 ns. That is about the same as Q5's switching edges (rev 3, NTMFS: 43 + 68 ns at VDD 7.6 V; rev 2, CSD: 57 + 72 ns), so the first steps give short or uneven pulses. B.5 found "duty 1 stays dark".
  - The code needs a minimum duty (section 6.1).
- **O1, decided: 25 kHz.** The simulation still checks it (list below).

**What the simulation must confirm [sim]:**
1. Q3, Q4 and Q5 junction temperatures at 8 A, 10.1 A and (rev 3) **13.5 A continuous**, and D4's, with no heatsink in 50 °C and 60 °C air, across the whole duty range, on the real drain copper (645 mm² each, with the three FETs' mutual heating; estimate Q5 107 °C at 13.5 A in 60 °C air).
2. Ripple current in each of C15–C17 against the Panasonic rating corrected for frequency (rev 3: 2.55 A per capacitor; estimate 2.25 A at 13.5 A).
3. Coupling into the speaker band:
   - the ground voltage across NT1 between GND and PGND_UV;
   - the +5V_SFX ripple when the UV is fading;
   - magnetic pick-up between a UV lead and a speaker pair over 0.5 m, at 1, 4 and 25 kHz.
4. Drain overshoot of Q5 and Q8 under 40 V (two-thirds of 60 V), including lead inductance up to 5 µH (rev 3 estimate for Q5: 22.9 V at 13.5 A).
5. Ringing at OV_UV and OV_FR under PWM against the trip points, so there are no nuisance trips.
6. Low-duty linearity: the duty at which light output starts, and steps more than half a step off a straight line. Rev 2: confirm DUTY_MIN (section 6.1) with a strip model that includes the lead inductance. Rev 3: DUTY_MIN is now 2 counts, with Q5 an NTMFS.
7. Inrush at the first plug-in for all three inputs, against 1 A, and the uncontrolled re-plug case (rev 3: Q3 is now a DFN; estimate 40–89 mJ on a re-plug, section 4.2). **Rev 2 correction:** rev 1's "about 10 A for 4 ms on UV" was wrong; the re-plug current is set by the source and cable, and the input FET takes up to ½CV² (section 13, inrush row). Whether the gates stay at SRC during a reversed hot-plug depends on the LM74502's internals, so it is a bench check (14.2), not a simulation item.
8. The fridge strip at 25 kHz, in case it has constant-current chips inside [to check on the bench].
9. (rev 2) U11's junction at 12.24 V in, 0.2 A out, in 60 °C air, on the real copper (target ≤ 125 °C; the estimate is 122 °C).

### 6.1 Minimum duty for a smooth fade (rev 2; rev 3: Q5 is an NTMFS5C628NL) [sim]

At TOP 639 one count is 62.5 ns. Gate drive is now fixed at 7.6–8.4 V (U11). The table gives the time each FET is **fully on** (gate past the end of its plateau, the turn-off delay included) for a gate pulse of n counts. Model: driver resistance (ROH 7.5 Ω on, ROL 1 Ω off) + 10 Ω + internal RG, with each FET's gate-charge curve [calc2.py section J; rev 3: calc3.py section I]. U7's own delay (up to 27 ns [fact]) shifts both edges. **Rev 3:** Q5's curve is the NTMFS at 8 A: plateau 2.6–2.8 V (taken between Vth 1.2–2.0 V and the 3.0 V plateau at 50 A), charge to the plateau scaled from 12 nC at 3.0 V, and a plateau of 4.5 nC (the 48 V figure, so long). Each Q5 cell gives the range over that plateau.

| n | Gate pulse | Q5 (rev 3, NTMFS5C628NL at 8 A) at 7.6 V / 8.4 V | Q5 (rev 2, CSD18536KCS) at 7.6 V / 8.4 V | Q8 (NTMFS5C628NL) at 7.6 V / 8.4 V |
|---|---|---|---|---|
| 1 | 62.5 ns | **17–26 / 32–40 ns** | 0 / 0 ns (never fully on) | 49 / 61 ns |
| 2 | 125 ns | 112–121 / 126–134 ns | 39 / 69 ns | 141 / 152 ns |
| 3 | 188 ns | 187–196 / 201–209 ns | 146 / 175 ns | 214 / 226 ns |
| 4 | 250 ns | 256–265 / 269–277 ns | 234 / 262 ns | 282 / 294 ns |
| 5 | 313 ns | 321–330 / 335–343 ns | 313 / 340 ns | 348 / 359 ns |
| 6 | 375 ns | 385–394 / 399–407 ns | 386 / 413 ns | 411 / 423 ns |
| 7 | 438 ns | 448–457 / 462–470 ns | 456 / 483 ns | 475 / 486 ns |
| 8 | 500 ns | 511–520 / 525–533 ns | 524 / 551 ns | 538 / 549 ns |
| 9 | 563 ns | 574–583 / 587–596 ns | 590 / 617 ns | 600 / 612 ns |
| 10 | 625 ns | 637–645 / 650–658 ns | 655 / 682 ns | 663 / 674 ns |

What this shows:
- **Rev 3: Q5 (NTMFS) is now fully on from 1 count**, like Q8. At 1 count it is fully on for only 17–40 ns, a spread of more than 2x over its threshold and VDD, so the 1-count pulse varies from board to board. From 2 counts it is fully on for 112–134 ns (±9 %), and each further count adds 63–75 ns.
- (Rev 2: the CSD18536KCS never turned fully on at 1 count and passed a partly-formed pulse.)
- **Q8** is fully on from 1 count; at 2 counts 141–152 ns.
  - Rev 3.3: the Q8 column rests on a gate-charge plateau the datasheet does not state. The independent sums (b6/tests/numbers 14.41–14.48, with section 4.4's 2.4 V plateau) give 35 / 48 ns at 1 count and run 7–14 ns lower throughout. Either way Q8 is fully on from 1 count (gated there as 14.49–14.50), so DUTY_MIN = 2 stands. The simulation sets the figures.
  - **Rev 3.4, the simulation (b6/tests/sim, section 6):** Q8 is fully on for 58 / 70 ns at 1 count, 143 / 154 ns at 2, 212 / 224 ns at 3 and 655 / 666 ns at 10 (VDD 7.6 / 8.4 V). From 2 counts up it sides with this table's column (within 2 ns); at 1 count it is about 9 ns above it. Over VDD and the threshold corners, Q8's 1-count pulse spreads 2.05x (6.46), over the 2x rule, so 1 count is excluded for Q8 as well as Q5. At DUTY_MIN = 2 the spread is 1.32x (Q5) and 1.34x (Q8), the light rises with every count (UV 1.029x, fridge 1.017x per count at the least) and the pulse changes by under 0.03 % from cycle to cycle. **DUTY_MIN = 2 is confirmed.**
  - With the 5 µH UV lead taken, the UV strip's light first reaches 0.1 % of full at 13 counts and the fridge strip's at 2 (6.54, 6.57). The bench gamma table starts the UV fade where light first shows.
- **The lead matters more than the FET for the UV** (5 µH taken, not stated, as in section 4.7). Even with the whole 12.24 V across the lead, the strip current needs L x I / V = 3.3 µs (about 52 counts) to reach 8 A, or 2.5 µs (39 counts) for 6 A. In practice it is slower, because the strip itself takes most of the voltage. Below about 50 counts (8 %) the light therefore grows roughly with n², not n: the bottom of the fade is very dim and then steep.
- The fridge lead's inductance is not stated either. With 2 µH taken, 1 A builds in 76 ns (about 1 count), so the fridge is nearly linear.
- **Flicker:** every 25 kHz period gives the same pulse, because the gate drive is regulated and the UV supply is ±2 %. So the bent bottom of the curve does not flicker. Visible steps at the bottom are the remaining issue.

**Code limit (into section 13)** [pick, sim]:
- **Rev 3: DUTY_MIN = 2 counts (125 ns, 0.31 %)** on both OCR4A (UV) and OCR4B (fridge); rev 2 had 4. The code writes either 0 or at least 2, never 1.
  - Rev 2 chose 4 to cover the CSD18536KCS's partly-formed zone (1–2 counts) with 2 counts to spare, and noted that the fridge alone would need only 2.
  - With an NTMFS in Q5 as well, both lights are in the fridge's case. Count 1 is excluded because its fully-on time spreads more than 2x.
  - **The margin is smaller than rev 2's:** 2 is only one count above the excluded count, where rev 2 kept two counts clear. So DUTY_MIN = 2 stays a [pick] until simulation item 6 confirms it, with 4 as the fallback.
  - One constant keeps the code simple. If the simulation or the bench gamma table shows an uneven 2-count pulse, raising it back to 4 costs only the two dimmest steps, which the lead's inductance makes nearly dark anyway (below).
- A fade starts at DUTY_MIN, not at 1, through a duty-to-light table (gamma) measured on the bench with the real strip and lead.
- Optional: at the bottom, alternate between two neighbouring counts from one 1 ms tick to the next to hide the coarse steps. Never alternate between 0 and a count below DUTY_MIN.
- The light at 2–4 counts is tiny either way: through a 5 µH lead the strip current reaches only about 12.24 V x 125 ns / 5 µH = 0.3 A in a 2-count pulse. Where the light first shows comes from the bench gamma table, not from DUTY_MIN.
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
  - The only 24 V that leaves the case is the FRIDGE OUT lead (rev 3: the kit's own lead on a round DC plug, labelled and yellow; section 5.4). Its plug cannot enter J4, J5 or J6, which are pluggable terminal blocks.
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
  - The UV section (J2, XF2, Q3, Q4, Q5, D4, C15–C18, J7) sits together at the right-hand overhang, away from the sound board. **Rev 3:** Q3, Q4 and Q5 are DFNs, each on at least 645 mm² of its drain net (UV_IN_F, UV_12V, UV_SW) on the top layer, mirrored on the bottom and stitched with thermal vias (section 4.5): about 1,935 mm² of top copper in all. The areas are spread out so the three FETs heat each other as little as possible, and UV_SW's area is kept away from the sound board and audio wiring. The case has vents above them. (Rev 2's 5 mm of clearance for clip-ons on TO-220s is dropped.)
  - The fridge section sits beside the UV section. The SETUP section (J1, U8, U3, U5, and U11 with its 600 mm² of tab copper) is near the Mega's power header.
  - The sound board is over the Mega's left half. J10 and J11 are next to it. J4, J5, J6 and J8 are on the opposite long edge from the power jacks.
  - SW3, SW4 (VOL±) and SW2 (DIP) sit under the lid, reachable. **Rev 3.8, 2026-12-21 (owner's yes, case only):** the lid has a 5 mm poke hole over SW3 and over SW4, each with a guide tube ending 3 mm above the button, labelled VOL+ and VOL- (`b6/case/`).
- **Tall parts:** C15–C17 are 20 mm tall (rev 3: the TO-220s are gone; the GlobTek jacks are about 10 mm tall (GlobTek drawing, read), and the fuse standing in XF2 is not stated here). The case height must allow at least 25 mm above our board.

---

## 11. Mis-plug matrix

**Supplies:**
- **S9:** 9 V 2 A, Mean Well GST18A09-P1J, 5.5 x 2.1 mm plug [fact].
- **S12:** Waveform 12 V 10 A, 5.5 x 2.1 mm per its datasheet [to check by photo], limit 13.5 A.
- **S24:** fridge supply, 24 V 1 A, a round barrel plug that looks like the common 5.5 mm type (FACTS §3b); the inner size is not measured. Current limit not stated (about 1.5 A assumed). **Rev 2: the rows assume it can enter any 5.5 mm socket**, and the three input guards stay, sized for any plug size. Rev 3: still assumed. Where a row turns on S24's inner size (J12's 2.5 mm pin, J3's pin, O7's J7), the row says so.

**Polarity:** all three are taken as centre-positive [to check from the labels]. So a "reversed" row needs a centre-negative supply, a reversing adapter, or bare wires. It is still answered.

**Rev 3: what can be on at the same time.** Each row is answered for every state the board can be in, not only for a dead board:
- Q5 and Q8 can switch on only when U7 has VDD. That comes only from V8_REG, so from J1 holding S9 or S12 (S24 in J1 is blocked by U8). "Q5 on" or "Q8 on" therefore means S9 or S12 is in J1.
- The fridge guard U10 conducts (both ways) only with S24 in J3. The UV guard U9 conducts only with a supply in J2 below its 13.98–16.82 V trip.
- There is one S9, one S12 and one S24 per unit.

**Rev 3.2: O7 is decided (14.3), so in every row below read the O7 reading, not the "rev 3 default".** The "kit lead" is now a bought 3.5 x 1.35 mm to 5.5 mm cable. The simulation still runs every row electrically, whether or not the plug fits.

**Plug-size impossibilities (rev 3).** These hold for the default design (J7 with a 2.0 mm pin, J12 with a 2.5 mm pin); option O7 is given in brackets:
- S9 and S12 (2.1 mm holes) cannot enter J12: a 2.1 mm hole cannot pass a 2.5 mm pin. (O7: no 5.5 mm plug enters J12's 3.5 mm socket.)
- The UV lead (PP3-002AH, 2.1 mm, at both ends) cannot enter J12. (O7: the same, by body size.)
- S9 and S12 do enter J7 in the default design (2.0 mm pin). (O7: J7 has a 2.5 mm pin and they cannot, as in rev 2.)
- The kit fridge lead's 5.5 x 2.5 plug goes loosely onto J7's 2.0 mm pin. (O7: its 3.5 x 1.35 plug cannot pass any 2.0 or 2.5 mm pin.)

| # | Supply → socket | Possible? | What happens | Why harmless (part) | Number |
|---|---|---|---|---|---|
| 1 | S9 → J1 SETUP | normal | runs | | VIN_PROT ≥ 8.27 V; VIN_MEGA ≥ 7.18 V |
| 2 | S9 reversed → J1 | adapter or wiring only | U8 off; Q2's body diode blocks | Q2, U8 (VS rated to −65 V) | leakage ≤ 150 µA in U8, plus about 77 µA in the OV divider R1 + R2 (9.45 V / 123k): ≤ 230 µA in all (rev 3.4; the simulation reads 177 µA with U8 at 100 µA) |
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
| 15 | S9 → J3 | if J3 is the 2.0 mm-pin JACK-C (S24's plug is 2.1 mm) | 9 V on a 24 V strip: dark | | |
| 16 | S12 → J3 | if J3 is the 2.0 mm-pin JACK-C | 12 V: strip dark or dim | F3 protects the copper against faults | F3 trips at 3.7 A |
| 17 | S9 or S12 reversed → J3 | adapter only | blocked | Q7 | |
| 18 | S9 or S12 → J7 UV OUT | **rev 3 default: yes** (a 2.1 mm plug on a 2.0 mm pin). O7: impossible (2.5 mm pin) | **The right way round:** S12 charges C15–C17 to about 11.5 V through Q5's body diode (S9: about 8.8 V), and LED2 lights. The UV strip is not connected (J7 is occupied). Q4's body diode blocks UV_12V from SRC_UV while U9 is off. With Q5 on (the other supply in J1, show running), the supply in J7 sees only C15–C17. If S9 is in J7 and S12 in J2, J1 is empty, so Q5 stays off and S9 just floats. **Reversed** (a centre-negative supply or a reversing adapter): D4 sits across the supply. S9 hiccups at 2.2–3 A (D4 about 2 W: harmless). S12 drives up to 13.5 A through D4 until its shut-off acts (latch or hiccup not stated): **not shown harmless** | C15–C17 35 V; Q4's body diode; D4 5 A, 220 A surge | right way: UV_12V ≤ 12.24 V. S12 reversed: D4 about 13 W while it lasts [sim] |
| 19 | S24 → J7 | **rev 3 default: yes** (any 5.5 mm plug goes onto a 2.0 mm pin; a 2.5 mm one loosely). O7: only if S24's plug is 5.5 x 2.5 (as rev 2) | 24 V across UV_12V and UV_SW. C15–C17 charge through Q5's body diode to about 23.3 V (25.7 V at the assumed 26.4 V). The UV strip is not connected. J3 is then empty, so the fridge is dark. If S12 is also in J2, U9 sees its input pushed up through the FETs and trips (two supplies, below) | C15–C17 rated 35 V; R11 sized for 24 V; Q4's body diode blocks back to J2 while U9 is off | ≤ 25.7 V < 35 V. R11: 120 mW of 250 mW (at 25.7 V; rev 3.3) |
| 20 | S24 reversed → J7 | **rev 3 default:** any centre-negative 5.5 mm supply or a reversing adapter (2.0 mm pin). O7: a 2.5 mm one only (as rev 2) | D4 conducts S24's limited current. While Q5 is on (S9 or S12 in J1), D4 holds UV_12V about 0.5 V below PGND_UV, so C15–C17 see about −0.5 V (reverse rating not stated). **If S12 is also in J2 (U9 on) and Q5 is on**, S12's 12.24 V is put across S24's output the wrong way during each on-time, bounded only by S12's limit and F2: **not shown harmless** (rev 2 had the same case behind a 2.5 mm plug; rev 3 checks every state) | D4 is 5 A | about 1.5 A x 0.5 V = 0.75 W |
| 21 | S24 → J12 FRIDGE OUT | rev 3 default: only if S24's plug is 5.5 x 2.5. O7: impossible. J3 is then empty (one S24) | **Q8 off:** S24 charges C22 through F4 and Q8's body diode (FR_24V → C22 → PGND_FR → Q8's body diode → FR_SW). Q7's body diode blocks back to FR_IN, U10 stays off, LED3 lights. (Rev 3.4: Q7's leakage lifts the empty input. The simulation reads 0.16 V at Q7's 10 µA maximum. On stated limits alone the worst case is 2.65 V, which reaches U10's lowest power-on threshold (2.64 V). If U10 did turn on, J3's empty centre pin would be live at up to 26.4 V, touching nothing, so the outcome is harmless either way. Under O7 S24 cannot reach J12 directly, but the looped lead of row 41 (J7 to J12) can still feed FR_24V with J3 empty.) **Q8 on** (S9 or S12 in J1): S24 sees only C22. The fridge strip is not connected | C22 50 V; Q7's body diode; Q8's body diode carries only C22's charge | ≤ ½ x 220 µF x 26.4² = 77 mJ |
| 22 | S24 reversed → J12 | a centre-negative 2.5 mm supply or an adapter; O7: impossible | D8 and F4 carry S24's limit; Q8's body diode is reverse-biased | D8 5 A | about 1.5 A x 0.5 V = 0.75 W |
| 23 | S12 → J12 | **rev 3: impossible** if S12's plug is 2.1 mm (a 2.1 mm hole against J12's 2.5 mm pin) [to check by photo]. O7: impossible | If S12's plug were 2.5 mm: with J3 empty, S12 charges C22 to about 11.3 V through F4 and Q8's body diode (harmless; with Q8 on it sees only C22). **With S24 in J3, S9 in J1 and the fridge on, Q8 forces up to 26.4 V across S12's output in its own polarity**, bounded only by S24's limit and F4: **not shown harmless**. O7 then becomes required (section 5.4) | J12's 2.5 mm pin, or O7 | |
| 24 | S12 reversed → J12 | rev 3: impossible in both designs (2.1 mm hole) | If it ever happened (bare wires): D8 carries up to 13.5 A until F4 trips (D8's cathode is upstream of F4) | F4; D8 surge rating 220 A | F4 trips in about 4.1 s or less; D8 about 13 W for that time [sim] |
| 25 | S9 either way → J12 | rev 3: impossible in both designs (S9's 2.1 mm plug [fact]) | On bare wires: as rows 21–22 at 9 V and 2.2–3 A. The right way round with S24 in J3 and the fridge on, 26.4 V would be forced across S9's output (as row 23) | J12's pin | ≤ 2 W reversed |
| 26 | S9 → the Mega's own DC jack | covered by the case | the Mega runs from its jack (through M7); VIN_MEGA ≈ 8.3 V | **D7** (rev 2: now between V8_REG and VIN_MEGA) blocks back-feed, so U7, U11, U3 and U5 are not fed. Its leakage goes into R42 | V8_REG ≤ 2.9 V at 60 °C, under U7's 3.7 V start threshold |
| 27 | S12 → the Mega's jack | covered by the case | the Mega runs; its regulator is hot: (11.3 − 5) x 0.1 x 110 = +69 °C | D7, R42 | D7 reverse ≤ 11.3 V |
| 28 | S24 → the Mega's jack | **covered by the case (no opening)** | the Mega's regulator (15 V absolute) is destroyed. Our board is safe | D7 blocks: 23.3 V reverse with SETUP off, 23.3 − 7.6 = 15.7 V with SETUP on, against 40 V. U11 never sees it | owner accepts "covered by the case" |
| 29 | Any reversed → the Mega's jack | covered | M7 on the Mega blocks [fact] | | |
| 30 | The UV lead's plug pushed into J1, J2 or J3 | rev 3 default: yes (2.1 mm plugs on 2.0 mm pins; J3 only with the 2.0 mm pin). O7: its 2.5 mm board end goes loosely onto J1's or J2's 2.0 mm pin | no source on the lead, so nothing happens. With its other end in J7 and S12 in J2: row 31 (J1) and row 38 (J3) | | |
| 31 | The UV lead's free end → J1, with its other end in J7 and S12 in J2 | rev 3.2: with J7's 2.5 mm pin the UV lead's board end is a 5.5 x 2.5 plug, which goes loosely onto J1's 2.0 mm pin | as row 3: the board runs from 12 V; written out under "Row 31" below this table | NT1, NT2 sized for 2 A | |
| 32 | The UV lead (either end) → J12 | **impossible** (rev 3): a 2.1 mm hole cannot pass J12's 2.5 mm pin (O7: a 5.5 mm plug cannot enter a 3.5 mm socket) | | J12's pin (or size) | |
| 33 | The kit's fridge lead → J7, J1, J2 or J3 | rev 3 default: yes. Its 5.5 x 2.5 plug goes loosely onto a 2.0 mm pin (J7, J1, J2) or fits J3's 2.5 mm pin. O7: impossible (a 1.35 mm hole cannot pass any 2.0 or 2.5 mm pin) | **J7:** the fridge strip runs from UV OUT at 12 V: dark or dim. **J1, J2, J3:** with its other end on the fridge strip or free, there is no source on the lead (other end in J12: row 41), and each input is fed only from its own socket (Q2's, Q4's and Q7's body diodes block back-feed while off), so nothing happens | 12 V on a 24 V strip | at most the fridge strip's current at 12 V (under 1 A, not stated) |
| 34 | The kit lead's strip end → the UV strip's 5.5 x 2.1 socket | **possible if its plug fits; the board cannot prevent it.** Owner-accepted residual risk (rev 3) | The UV strip runs from FRIDGE OUT: up to 26.4 V on a 12 V strip. The current is capped by S24's limit (about 1.5 A assumed) and F4 (trips at 3.7 A), both under the strip's 6.0 A | labels, colours and a blind plug on the UV strip's unused end (section 5.4). **Not shown harmless** (S24's behaviour at its limit is not stated) | |
| 35 | The UV lead's strip end → the fridge strip's black socket | if its 2.1 mm plug fits that socket (size not measured) | 12 V on a 24 V strip: dark or dim | harmless | |
| 36 | The kit lead reversed (strip end into J12, board end into the fridge strip) | only if each of its plugs fits the other socket | the same circuit, centre to centre: correct use | | |
| 37 | S24's own plug → the UV strip's socket, bypassing the board | **possible if the sizes match; the board cannot prevent it** | up to 26.4 V on the 12 V strip, with only S24's own limit | labels only: "24 V FRIDGE ONLY" on the adapter; a blind plug on the UV strip's unused end (section 5.4) | |
| 38 | The UV lead's free end (5.5 x 2.1 plug) → J3, with its other end in J7 and S12 in J2 | only if J3 is the 2.0 mm-pin JACK-C (a 2.1 mm plug cannot pass a 2.5 mm pin) | UV_12V feeds FR_IN: 12 V into the fridge guard, which passes it (as row 16); the fridge strip is dark or dim. The return runs from PGND_FR through NT2 and NT1 to PGND_UV, or through the lead's sleeve and Q5 when Q5 is on | U10 and Q6/Q7 (below the trip point); F3; NT1, NT2 sized for 2 A | at most the fridge strip's current at 12 V (under 1 A, not stated) |
| 39 | (rev 3) S9 or S12 → J3 together with S24 → J12 (the two fridge-side sockets swapped) | **impossible in every case.** J3 is matched to S24's plug. If S24's plug is 2.1 mm, S9 or S12 can enter J3, but S24 cannot pass J12's 2.5 mm pin (O7: cannot enter J12 at all). If S24's plug is 2.5 mm, J3 has a 2.5 mm pin and S9 or S12 cannot enter it | | plug sizes | |
| 40 | (rev 3) Either strip straight into J7 or J12 (no lead) | impossible: the strips and the board both have sockets | | | |
| 41 | (rev 3) The kit lead looped back: board end in J12, strip end in J1, J2, J3 or J7 (or the lead the other way round) | **possible in both designs** if its strip-end plug is a 5.5 mm plug (not measured): J1, J2 and the default J7 have 2.0 mm pins; J3 and O7's J7 only if its hole is 2.5 mm. The other way round needs the strip-end plug to fit J12's 2.5 mm pin; under O7 it is impossible | The lead joins J12's centre (FR_OUT_P, which is FR_24V through F4; rev 3.2 wording) and sleeve (FR_SW) to the other socket's centre and sleeve; neither strip is on it. **J7:** with S24 in J3, UV_12V is pulled to the fridge voltage. C22 first shares its charge with C15–C17 through the lead (about 59 mJ lost in the lead and the capacitors), then S24 charges them through F4 at its own limit (about 50 ms at 1.5 A). From then on it is row 19: Q4's body diode blocks while U9 is off; with S12 in J2, U9 trips (two supplies, below). The sleeves tie UV_SW to FR_SW, but with no load on either, Q5 and Q8 switching moves no current (D4 and D8 stay reverse-biased). **J2:** 24 V on UV IN; U9 stays off (row 11). The sleeve grounds FR_SW, bypassing Q8, with no load on it. **J1:** 24 V on SETUP IN; U8 stays off (row 5); with J1 taken, U7 has no supply, so Q5 and Q8 stay off. **J3:** S24 then cannot be in J3, so the fridge path has no source and nothing flows | C15–C17 35 V; Q4's body diode or U9's trip; U8; U9; F4 | ≤ 26.4 V on C15–C17; ≤ ½ x 3.22 mF x 26.4² = 1.1 J stored [sim for the plug-in step] |

**Rows 21–25, redone for rev 3** (J12 is a barrel socket again, not rev 2's XT30). Each row is answered with J3 empty and with S24 in J3, and with Q8 off and on. The new finding is row 23's second case, a 12 V supply in J12 while the fridge runs: that is why J12 has a 2.5 mm pin, or O7's 3.5 mm socket. The parts these rows rely on did not change: D8, F4, and C22's 50 V rating.
- In rows 21 and 23 (the right way round), Q7's body diode blocks back to FR_IN. The supply charges C22 through F4, and the loop closes through Q8's body diode (FR_24V → C22 → PGND_FR → Q8's body diode → FR_SW). That body diode carries only C22's charge (at most ½ x 220 µF x 26.4² = 77 mJ) and LED3's few mA.
- In rows 22 and 24 (reversed), the loop is D8 and F4 only. Q8 is off, its body diode is reverse-biased, and its VDS is at most about 27 V against 60 V.

**Two supplies at once** (reported, not required): S24 in J7 with S12 in J2. Rev 3: in the default design S24 fits J7 whatever its plug size (row 19). The show can run only with S9 in J1.
- U9 conducts in both directions while on, so S24 lifts UV_IN.
- The OV trip opens within 1 µs. Q4's body diode then blocks.
- VCAP stays charged, so U9 turns back on within microseconds (5–10 µs [fact]) once UV_IN falls below the release point. The board hiccups at a rate set by the two supplies' output capacitors.
- S12's output sees at most about 14.0–16.8 V in short bursts (rev 2 window), limited by S24's current of about 1.5 A [sim].
- **Rev 3.4, corrected by the simulation (b6/tests/sim 9.T1–9.T8, 9.TN1–9.TN8).** The three bullets above assumed a fast hiccup; the runs show otherwise. All ratings pass in both cases.
  - U9 turns on through its soft start, about 60 ms after the plug-in.
  - **If S12 can sink current** (most adapters cannot): OV never trips (UV_IN peaks at 13.6 V, under the 13.98 V minimum). C15–C17, charged to 26.3 V by S24, empty into S12: 12.8 A peak; Q4 takes 0.38 J over 6.6 ms (58 W against Fig. 11's 154 W line); F2 sees 0.49 A²s of its 60. After that, S24's whole 1.5 A flows into S12's output, continuously.
  - **If S12 cannot sink** (its own load taken as 1 kΩ, not stated): U9 trips at about 72 ms. It re-closes only when UV_IN decays to the release point, about every 41 ms with that load, not within microseconds. Each re-close costs Q4 4.9 mJ (28.8 W against 858 W). J2 sits at 14–15.5 V continuously, not in bursts, under the 16.82 V trip maximum.
  - What S12 itself does with current pushed into its output is not stated; this case stays "reported, not required". Under O7 it needs S24's plug to be 5.5 x 2.5 (row 19).

**Row 31 (lead in the wrong socket).** The UV lead's free end (rev 3 default: both ends are 2.1 mm) is pushed into J1 while its other end is in J7, with S12 in J2.
- UV_12V then feeds VIN_SETUP, so this is row 3 again: the board runs from 12 V.
- The board's return current (about 1.4 A) goes from GND to PGND_UV through NT1 (or through J1's sleeve, the lead and Q5 when Q5 is on).
- **NT1 and NT2 are therefore sized for 2 A**: at least 1 mm of 1 oz copper (rev 2; 0.78 mm carries 2 A with a 10 °C rise).
- Harmless, as row 3 (now fully harmless, rev 2).

---

## 12. Partial power

| State | What the board does | Why |
|---|---|---|
| **Mega off (SETUP off), light supplies on** | Both lights off. UV_12V and FR_24V are live, and LED2 and LED3 glow | U7 has VDD = 0. R10 and R15 hold the gates at 0 V. Drain-to-gate coupling at plug-in: the rails ramp under the dv/dt control (0.27 V/ms for UV), so Crss 39–51 pF x dV/dt is about 15 nA into 10k, which is nothing. **Rev 2, Q8 (NTMFS5C628NL), by charge** (about 2.9 nC through Crss as FR_24V rises to 26.4 V, onto Cgs of about 3.6 nF, draining through R15): 9 mV on the first-plug-in ramp; 0.37 V on a cable-limited re-plug edge; 0.71 V on a 1 µs edge; against VGS(th) ≥ 1.2 V (about 1.0 V at 60 °C) (section 4.4). Q5's re-plug edge is slow (84 mΩ of cable taken x 3 mF ≈ 0.25 ms) [sim]. **Rev 3, Q5 (now NTMFS5C628NL, R10 = 10k), by charge** [calc3.py section H]: UV_SW rising to 12.24 V gives VGS peaks of 0.01 V on the first-plug-in ramp, 0.11 V on the 0.25 ms re-plug edge, 0.26 V on a 44 µs edge and 0.54 V on a 1 µs edge. With S24 in J7 (23.3 V, row 19) the 1 µs case is 0.69 V. All are under VGS(th) min 1.2 V (about 1.0 V at 60 °C), a margin of at least 0.31 V |
| **SETUP on, Mega in reset or bootloader** | Lights off; rings idle; sound board idle | R18 and R20 (plus U7's internal 120k) hold INA and INB low. R21–R23 hold the ring buffer inputs low. Mega pins are inputs, so the pull-low diodes stay off |
| **USB only (SETUP off)** | The Mega runs from USB (500 mA polyfuse [fact]). Buttons, VOL± and DIP work. No sound, no rings, no lights | +5V, +5V_SFX, VIN_PROT and V8_REG are all 0 V (the OKIs and U11 are fed only from VIN_PROT) |
| USB only: back-powering through data lines | **None** | RING*_DATA HIGH goes into U4, which is unpowered: II ≤ 1 µA at 5.5 V with VCC = 0 [fact]. Nothing reaches the ring or its supply. U4's unpowered output drives nothing into R24–R26 |
| USB only: why not series resistors alone | | Without a buffer, a resistor from the Mega would have to be under about 1k to carry 800 kHz data over 2 m (τ = R x 215 pF < 0.2 µs). It would then push (5 − 0.6) / 1k ≈ 4.4 mA into each ring's input clamp and partly power the ring. No single value does both jobs, so U4 does it |
| USB only: sound board lines | No back-power | D18 HIGH reverse-biases the 2217's own RX diode. Mega HIGH on D27–D33 reverse-biases D9–D15. U6 (on +5V_MEGA) sees 0 V inputs held by R27 and R28, and outputs LOW |
| USB only: lights | Off | U7 has no VDD; gates pulled down |
| USB only: VIN_SENSE | 0 V | The code knows there is no SETUP power |
| **SETUP alone** | The show runs with dark UV and fridge (their rails are dead) | |
| **UV supply alone** | UV_12V is live (LED2). Nothing else is powered. Strip off | Q5 off (R10). The only current is Q5's IDSS: rev 3, NTMFS5C628NL, 10 µA max at 25 °C [fact] (rev 2's 1 µA was the CSD18536KCS figure) |
| **Fridge supply alone** | FR_24V is live (LED3). Strip off | Q8 off (R15). Q8's IDSS is 10 µA max at 25 °C [fact] |
| **SETUP and USB** | The Mega takes VIN (rev 2: VIN_MEGA ≥ 7.18 V > 6.6 V), so USB power is disconnected [fact; to check on the ELEGOO board, plan check 3] | |

---

## 13. Limits the later tests must hold the design to

| Item | Limit | Source |
|---|---|---|
| SETUP cut-off (rev 2, 1 %) | trip 13.98–16.82 V, release ≥ 12.75 V. Must pass 9.45 V and the adapter's own 12.6 V clamp; must pass 12.24 V and switch back on after any transient (release > 12.24 V); must block ≥ 21.6 V | 2.2 |
| UV cut-off (rev 2, 1 %) | trip 13.98–16.82 V, release ≥ 12.75 V. Must pass 12.24 V plus 0.15 V load dump; must block ≥ 21.6 V; UV_12V ≤ 16.9 V in every state where UV_12V is fed through J2 (rev 3.1, main agent: scoped). Rows 19 and 41 (a 24 V source reaching UV_12V from J7's side, with no UV strip connected) may lift UV_12V to 26.4 V; there the limit is C15–C17's 35 V and Q4's body diode blocking back to J2 while U9 is off | 4.2, 11 |
| FRIDGE cut-off (rev 2, 1 %) | trip 30.08–36.28 V, release ≥ 27.45 V. Must pass 26.4 V | 5.2 |
| Divider resistors | 1 %, 100 ppm/K or better; no 0.1 % part needed | 2.2, 4.2, 5.2 |
| LM74502 | VS −65 to 65 V; GATE − SRC ≤ 15 V; OV and EN ≥ −0.3 V (or ≥ VS when VS ≤ 0); OV off within 1 µs | [fact] LM74502 table 6.1 |
| Inrush at plug-in | **On the first plug-in after at least 10 s off:** SETUP ≤ 1 A (0.75 A at I_GATE max), UV ≤ 1.5 A (1.05 A), FRIDGE ≤ 1 A (0.52 A). **Re-plug within a few seconds (rev 2 correction):** the dv/dt capacitor is still charged (R x C: SETUP 0.22 s, UV 2.2 s, FRIDGE 0.33 s; three times that to empty), so D16–D18 stay off. While the output rises, the input FET (Q1, Q3, Q6) is a source follower: its VGS stays put, so I_GATE charges only that FET's Cgd, a few nC, in tens to hundreds of µs. The ramp is then set by the supply and its cable, not by the board. Rev 1's "60 µA / (2 x 8.8 nF) = 3.4 V/ms, about 10 A for 4 ms on UV" was wrong. Limits: the input FET's energy ≤ ½CV², i.e. Q1 16 mJ, Q6 77 mJ, Q3 0.22 J, each inside its SOA [sim] (rev 3: Q3 is an NTMFS; estimate 40–89 mJ over 0.24–0.45 ms, against Fig. 11's 500 µs line of about 860 W, section 4.2); F2's I²t on a UV re-plug about 2.7 A²s (cable taken as 2 x 42 mΩ, not stated) against 60 A²s (7.5 A) or 115 A²s (10 A) melting [fact]. Whether the UV supply's 13.5 A shut-off acts on a re-plug is a bench check (14.2). After an over-voltage trip the rail stays charged, so there is no inrush. **Rev 3.4, the SETUP limit is for C_OUT alone.** When U3 and U5 start, they charge C6 (470 µF) and C8 (220 µF) at their current limit; Murata states no soft start or start-up time. The simulation (1.13) gives 3.0 A from S9 with the modules at their 2.5 A minimum limit, and 4.9 A at their 5 A maximum, above 1 A for under 1 ms. VIN_PROT holds at about 7.0 V, and from S9 at 8.55 V held to 2.2 A the board still comes up in simulation. That result is model-dependent: it rests on the module model's own 7 V turn-on, Murata states no under-voltage start or stop threshold (its note only says to stay above "the undervoltage shutdown voltage"), and VIN_PROT dips to 6.95 V, just under the 7.0 V VIN_PROT line below. Whether the 9 V adapter rides through that millisecond or hiccups (its 110–150 % overload response time is not stated) is a bench check (14.2, item 5) | 2.1, 4.2, 4.4, 5.1 [sim] |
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
| MOSFETs Q3, Q4, Q5 (rev 3: NTMFS5C628NL; rev 2: CSD18536KCS) | Q5: VDS ≤ 40 V while switching (estimate 22.9 V at 13.5 A). Q3, Q4: VDS ≤ 60 V, including the SMBJ28CA clamp of 45.4 V at 13.3 A. VGS ≤ 15 V (±20 V rating). **Tj ≤ 125 °C at 60 °C air with no heatsink, for 8 A at any duty at 25 kHz, and for 10.1 A and 13.5 A continuous** (rev 3; rev 2: 13.5 A for 50 s). Estimates on 645 mm² of 1 oz each: Q3/Q4 69 / 75 / 89 °C and Q5 78 / 87 / 107 °C at 8 / 10.1 / 13.5 A. Each sits on at least 645 mm² of its drain net on the top layer. Q5's VGS from drain coupling with U7 unpowered < VGS(th) min (estimate ≤ 0.69 V against 1.0 V at 60 °C) | 4.2, 4.3, 4.5, 12 |
| MOSFETs Q1, Q2, Q6, Q7, Q8 (NTMFS5C628NL, rev 2) | Q8: VDS ≤ 40 V while switching. Q1, Q2, Q6, Q7: VDS ≤ 60 V, including the 45.4 V clamp. VGS ≤ 15 V (±20 V rating). Tj ≤ 125 °C at 60 °C air: Q1/Q2 at 3.0 A, Q6/Q7 at 1.5 A, Q8 at 1.5 A switching at 25 kHz (estimates 61–69 °C at 125 °C/W; rev 3: at most about 4 °C more at the NTMFS4C08N's 164.6 °C/W minimum-pad figure); Tj ≤ 175 °C in the 13.5 A double fault until F1 trips (rev 3: needs drain copper beyond the minimum pad on Q1 and Q2, [sim]). Q8's VGS from drain coupling with U7 unpowered < VGS(th) min (estimate ≤ 0.71 V against 1.0 V at 60 °C) | 4.4 |
| D4 (SB560) | ≤ 5 A average, Tj ≤ 125 °C at 25 kHz with a 5 µH lead, at 8 A, 10.1 A and (rev 3) 13.5 A continuous (estimate 78 °C at 13.5 A in 60 °C air) | 4.7 |
| C15–C17 | ripple ≤ 80 % of the frequency-corrected rating (rev 3: 2.55 A per capacitor) at 8 A and D = 0.5 (4.0 A rms total, 52 %); ≤ 100 % at 10.1 A (66 %) and (rev 3) at 13.5 A continuous (6.75 A rms total, 88 %); voltage ≤ 35 V in every row | 4.7 |
| C22 | ripple ≤ its rating (0.41 A rms at 1 A); ≤ 50 V | 5.1 |
| F1 / F2 / F3 / F4 | hold the worst steady load at 60 °C: 1.78 A against 2.04 A; **F2 (rev 3): the measured reel current against 6.11 A (7.5 A fitted, reel ≤ 6.0 A) or 8.22 A (10 A fitted, reel above 6.0 A)**, Littelfuse's derating table; 1 A against 1.26 A; 1 A against 1.26 A | 2, 4.3, 5 |
| F2 opening (rev 3) | 7.5 A: carries ≤ 8.25 A for ≥ 100 h; opens 10.1 A within 600 s and 13.5 A within 50 s. 10 A: carries ≤ 11 A for ≥ 100 h; opens 13.5 A within 0.75–600 s, 16 A within 50 s. The UV path is sized for 13.5 A continuous either way | [fact] ATOF 287 |
| UV copper (rev 2: 1 oz) | fills on both outer layers, ≥ 4.2 mm each; temperature rise ≤ 20 °C at 13.5 A continuous (estimate 10 °C). Rev 3: Q3, Q4 and Q5 each on ≥ 645 mm² of drain copper on the top layer, mirrored below | 4.3, 4.5 |
| Jacks and plugs (rev 3) | J2, J7 (GlobTek): ≤ 10 A; the UV lead's PP3-002AH / PP3-002BH: ≤ 8 A; a plug and socket together are good only for the lower rating. Not protected over their rating (4.3): with the 7.5 A fuse 8–10.1 A (plugs) and 10–10.1 A (jacks); with the 10 A fuse 8–13.5 A (plugs) and 10–13.5 A (jacks). Voltage: J3 and the 5.5 mm J12 (GlobTek) 50 V DC; J1 (PJ-063AH), every PP3 plug and O7's PJ-031DH 24 V DC, against the fridge supply's assumed 26.4 V (accepted as a [pick], 5.4) | [fact] FACTS §6, GlobTek, Same Sky |
| J12 and the fridge lead (rev 3; rev 3.2: O7 decided, so J12 = PJ-031DH 3.5 mm, J7 = JACK-L 2.5 mm pin, and the lead is a bought 3.5 x 1.35 to 5.5 mm cable) | J12 a round DC socket for the kit's lead: 5.5 mm with a **2.5 mm pin** (GlobTek JACK-L) or, under O7, 3.5 mm with a 1.3 mm pin (PJ-031DH, 3.5 A). The UV lead and the 2.1 mm supplies (S9, S12) must not fit J12; J7's pin is 2.0 mm (2.5 mm under O7). Rows 18–25 and 30–41 are answered; those not shown harmless (18 and 20 reversed through an adapter, 23 if S12's plug is 2.5 mm, 34, 37) are listed in 14.3 and 17 | 5.4, 11 |
| Dimming | 25 kHz (TOP 639); HIGH = on; fully off with the Mega in reset or SETUP off | 6, 12 |
| **Minimum duty (rev 3)** | the code writes 0 or ≥ **DUTY_MIN = 2 counts** (125 ns; rev 2: 4) to OCR4A and OCR4B, never 1; fades start at DUTY_MIN through a bench-measured gamma table. The simulation must confirm that light output rises with every count from DUTY_MIN up, and that the DUTY_MIN pulse is the same every cycle (if not, DUTY_MIN goes back to 4) | 6.1 [sim] |

---

## 14. Still open

### 14.1 Connectors (bound last)

| Ref | Status | Candidates | Waits for |
|---|---|---|---|
| J2 UV IN | **OPEN** | Rev 3 candidate: GlobTek JACK-C-PC-10A-RA(R) (2.0 mm pin, 10 A, 50 V) if the plug is 2.1 mm, as Waveform's PN 3091 sheet says; JACK-L (2.5 mm pin) on the same footprint otherwise. Rev 2's PJ-063AH (8 A) is the alternative. **If the plug is 2.5 mm, option O7 also becomes required** (row 23) | photo of the UV supply's plug (plan check 2) |
| J3 FRIDGE IN | **designed for 5.5 mm; exact part OPEN** | Rev 3: GlobTek JACK-C (2.0 mm pin, for a 2.1 mm plug) or JACK-L (2.5 mm pin), 10 A, **50 V DC**; one footprint serves both | the adapter plug's inner size, measured (14.2) |
| J12 FRIDGE OUT | **Decided (rev 3.2, O7; marked rev 3.7): J12 = Same Sky PJ-031DH (3.5 mm, 1.3 mm pin), J7 = GlobTek JACK-L (2.5 mm pin), the UV lead's board end = PP3-002BH, the fridge lead = a bought 3.5 x 1.35 mm to 5.5 mm cable. The rest of this cell is rev 3 history.** **rev 3: a round DC socket for the kit's own lead; designed for 5.5 mm with a 2.5 mm pin (GlobTek JACK-L); exact part OPEN** | Default: JACK-L, with the kit lead's 5.5 x 2.5 plug (kept or fitted, PP3-002BH). **O7 (recommended): Same Sky PJ-031DH** (3.5 mm, 1.3 mm pin) with the lead re-plugged with a PP3-002D. Decision table in section 5.4. Rev 2's XT30PW-F is removed | the kit lead's board end measured (plug or wired in; size; polarity), and the owner's answer on O7 (14.3) |
| J7 UV OUT | **Decided (rev 3.2, O7; marked rev 3.7): J12 = Same Sky PJ-031DH (3.5 mm, 1.3 mm pin), J7 = GlobTek JACK-L (2.5 mm pin), the UV lead's board end = PP3-002BH, the fridge lead = a bought 3.5 x 1.35 mm to 5.5 mm cable. The rest of this cell is rev 3 history.** **rev 3: footprint fixed (GlobTek), part set by O7** | JACK-C (2.0 mm pin) with the 5.5 mm J12; JACK-L (2.5 mm pin) under O7. Both 10 A, 50 V. Rev 2's PJ-063BH and its terminal-block fallback are removed. No 3.0 mm-pin family rated 8 A or more exists (PJ-048H and ADC-H-010 are 5 A), section 5.4 | O7 |
| UV lead | **Decided (rev 3.2, O7; marked rev 3.7): J12 = Same Sky PJ-031DH (3.5 mm, 1.3 mm pin), J7 = GlobTek JACK-L (2.5 mm pin), the UV lead's board end = PP3-002BH, the fridge lead = a bought 3.5 x 1.35 mm to 5.5 mm cable. The rest of this cell is rev 3 history.** **rev 3: PP3-002AH at both ends (default)** | PP3-002AH (5.5 x 2.1, 8 A) at both ends with the 5.5 mm J12; under O7, PP3-002BH (5.5 x 2.5) at the board end and PP3-002AH at the strip end. 16 AWG, length set by the case position. Violet heat-shrink and "12 V UV" labels | O7; length after the case step |
| Fridge lead | **rev 3: the kit's own lead, reused** (owner's decision A) | Re-plugged at the board end only if it is wired into the white box, a socket, a 5.5 x 2.1 plug (not recommended to keep), or for O7: PP3-002BH (5.5 x 2.5) or PP3-002D (3.5 x 1.35). Yellow heat-shrink and "24 V FRIDGE" labels | the lead's board end, measured (14.2) |
| UV strip's unused end | **rev 3: closed** | a blind plug (PP3-002AH sealed under heat-shrink) or a cap [pick] | |
| J1 SETUP IN | **decided: PJ-063AH** (5.5 x 2.1), to suit GST18A09-P1J [pick] | O3 is resolved (rev 2): with U11, the 12 V supply in J1 is harmless, so J1 no longer needs a plug size that keeps it out | |

### 14.2 Bench checks

1. Plan check 3 on an ELEGOO Mega:
   - header positions, the USB-B and ICSP positions and heights, and the standoff (stack) height;
   - the Mega's current at 9 V;
   - whether 9 V on VIN cuts its USB power.
2. Fridge kit:
   - the plug, the strip connector and the supply's label (polarity, tolerance);
   - (rev 2) the adapter plug's inner size (2.1 or 2.5 mm, for J3);
   - **(rev 3) the kit lead's board end:** whether it comes off the white box, and if so its plug's outer and inner size; the polarity, with a meter on the box's output while it still runs. This picks the row of section 5.4's decision table, and with it J12, J7 and the UV lead's board-end plug;
   - (rev 3) the kit lead's strip-end plug size, and whether it fits the UV strip's 5.5 x 2.1 socket (row 34: labels only);
   - (rev 3) the fridge supply's real output voltage at no load and at 1 A (the 24 V DC label on the plugs, section 5.4);
   - the strip's current at 24 V;
   - how the strip dims at 25 kHz.
3. UV supply:
   - its plug, its polarity marking, and whether it really is PN 3091 (rev 3: a 2.5 mm plug would make O7 required, row 23);
   - what its 13.5 A shut-off does (latch or hiccup), and whether a quick re-plug into the board sets it off (rev 2).
4. Adafruit 2217:
   - whether RST has a capacitor;
   - the 100k pull-ups on the pins used;
   - the gain setting;
   - the volume behaviour (plan check 4).
5. First built unit:
   - Measure the Q5, D4, J2, J7 and F2 temperatures at 8 A and 25 kHz in the closed case, and listen for any whine at the speaker. (Rev 3: also the Q3, Q4 and Q5 case temperatures on their 645 mm² areas, with J2 and J7 carrying the same current, section 4.5.)
   - Do a reversed hot-plug on each input, using a bench supply with its leads swapped and a current meter. The gates must stay at SRC with no reverse current, which shows that the D16–D18 dv/dt networks do not turn the FETs on.
   - (rev 3) **The real UV reel's current** at full duty in the closed case. **This picks F2** (owner's decision C, section 4.3): 6.0 A or less → the 7.5 A ATOF; above 6.0 A → the 10 A ATOF (holds 8.22 A at 60 °C). A duty cap in code is optional.
   - (rev 2) VIN_MEGA with SETUP at its minimum (a bench supply at 8.55 V and 1.8 A load) must be ≥ 7.0 V; this settles U11's dropout at 0.2 A, which the datasheet does not state.
   - (rev 2) U11's case temperature with the 12 V supply in SETUP and the Mega busy, in the closed case: Tj estimate 112 °C at 50 °C air.
   - (rev 2) C34's ESR (or use a part with a stated ESR within 0.01–3 Ω).
   - (rev 2) A quick re-plug on each input (pull and re-insert within 1 s), with a current probe: the peak current and whether any supply shuts off.
   - (rev 3.4) **First power-up from the 9 V adapter**, with the Mega and the sound board fitted, ten times from cold: the board must start every time. This shows whether the adapter rides through the 5 V modules' start-up surge (up to about 3–5 A for under 1 ms, section 13 inrush row) or hiccups.

### 14.3 Owner decisions (rev 2: O1–O6 all decided; rev 3: A–D decided, O7 open)

- **O1. Dimming at 25 kHz: decided.** The code keeps a minimum duty (rev 3: 2 counts; rev 2: 4; section 6.1).
- **O2. UV fuse: decided, rev 3 (decision C): socketed, 7.5 A or 10 A ATOF by the measured reel current** (6.0 A or less → 7.5 A). The UV path is sized for the 10 A fuse's 13.5 A (section 4.3; 14.2 item 5).
- **O3. A 12 V supply in SETUP: resolved by U11** (rev 2). It is now harmless and may stay in for good (row 3). None of rev 1's three choices is needed.
- **O4. Two 5 V regulators: decided.**
- **O5. Copper: decided, 1 oz with both-layer fills of at least 4.2 mm** on the UV path (6 mm where there is room). 2 oz is not needed (section 4.3).
- **O6. No UV current sense: decided.** F2 and the supply's 13.5 A shut-off are the only UV current limits.
- Plan Q1 (fridge timing) and Q2 (keep ring 3) are still open. Neither changes the circuit: ring 3 stays wired.

**Rev 3, the owner's decisions of 2026-12-17, written in:**
- **A. FRIDGE OUT J12 is a plain round DC socket that takes the kit's own lead.** Only labels, colours and a blind plug guard the strip-end swap (residual risk accepted). Section 5.4.
- **B. The board maker solders the SMD parts; the owner hand-solders the through-hole parts.** Q3–Q5 become NTMFS5C628NL. Sections 4.4 and 15b.
- **C. F2 sits in its holder; its value is a bench choice by the reel current.** The UV path is sized for 13.5 A continuous. Section 4.3.
- **D. The sound board is unchanged** (Adafruit 2217; section 7 untouched).

**Rev 3.2 (main agent, 2026-12-17): O7 is decided.** The video frames show the white box's cables leaving it through moulded strain reliefs: the "lead into the case" is the white box's own output cable, so there is no separate kit lead to reuse. The owner's decision A (a round socket, labels, nothing to cut or solder) is met by O7's socket plus **one bought, ready-made cable per unit**: 3.5 x 1.35 mm male to 5.5 mm male, straight through, centre-positive at both ends, its 5.5 mm end matching the strip lead's black socket (2.1 or 2.5 mm, the same as the white box's own output plug) [to check before buying; price not checked]. No PP3-002D is soldered. **J12 = Same Sky PJ-031DH; J7 = GlobTek JACK-L (2.5 mm pin); the UV lead's board end = PP3-002BH.** Wherever this document gives a "rev 3 default" reading and an "O7" reading, the O7 reading applies; the "kit lead" in sections 5.4 and 11 is now this bought cable (row 41 loop-back unchanged: harmless).

**O7 (rev 3: new, open; recommended; rev 3.2: decided, see above): J12 as a 3.5 mm socket.** Same Sky PJ-031DH on the board, with the kit lead re-plugged at its board end with a PP3-002D, and J7 then a 2.5 mm pin with a PP3-002BH on the UV lead.
- **Yes:** every board-side swap between J7 and J12, and every supply into J12 or J7 except a 2.5 mm S24 into J7, is impossible by size. (The kit lead's strip end can still be looped back into J1 or J2: row 41, harmless.) It costs six plug solder jobs, and the board is $2.51 cheaper.
- **No:** J12 is the 5.5 mm JACK-L with a 2.5 mm pin. Then the fridge lead and every supply can enter J7 (rev 2 kept S9 and S12 out). That is harmless the right way round; reversed through an adapter, S12 (row 18), and S24 while S12 runs the UV (row 20), are not shown harmless.
- **O7 becomes required** if the kit lead's plug is 5.5 x 2.1 and is kept, or if the UV supply's plug is 2.5 mm.
- Section 5.4.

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

- **Guards and FETs:** the LM74502 guard on all three inputs; the dv/dt networks with series diodes; 0.47 µF VCAP; 1 % 100 ppm/K dividers 113k/10k (SETUP and UV) and 255k/10k (fridge) (rev 2); NTMFS5C628NL for all eight FETs (rev 3; the part for Q3–Q5 is the owner's decision B, the 645 mm² drain areas and the thermal vias are picks).
- **Fuses and TVS:** MF-R300, MF-R185 twice, ATOF 7.5 A or 10 A in a Keystone 3557-2 (rev 3); SMBJ28CA on each input.
- **Power parts:** UCC27524A on V8_REG (rev 2) with 10 Ω and 10k on each gate; SB560 freewheel diodes; 3 x 1000 µF on UV and 220 µF on fridge (UHE1H221MPD as the in-stock candidate, rev 2); two OKI-78SR regulators; U11 LM2937ES-8.0 with C34, C35 and R42, and D7 1N5819 after it (rev 2).
- **Sound board interface:** 1N4148 pull-low diodes; U6 buffer on +5V_MEGA with 470k and 1k; JP1.
- **Rings and buttons:** U4 on +5V with 330 Ω; 4.7k button resistors.
- **Connections (rev 3):** GlobTek JACK-C/L for J2, J3, J7 and the 5.5 mm J12; J12's 2.5 mm pin and J7's 2.0 mm pin; option O7 (PJ-031DH, PP3-002D); the re-plug parts; labels, colours and the UV strip's blind plug (section 5.4).
- **Choices:** 25 kHz; 1 oz copper with both-layer UV fills (rev 2); no heatsink; DUTY_MIN = 2 counts (rev 3; rev 2: 4).
- **Numbers taken as assumptions:** 50 °C case air (60 °C also checked); Mega draw 0.1 A (0.2 A ceiling); cable and lead inductances; the 24 V supply's ±10 %; the adapter cable's 0.04 Ω; U11's 50 °C/W on 600 mm² and the NTMFS's 125 °C/W on a minimum pad (rev 2); U11's dropout bound of 0.50 V at 0.2 A (rev 2); (rev 3) 50 °C/W for Q3–Q5 on 645 mm² of 1 oz (from the NTMFS4C08N figure), the NTMFS plateau of 2.0–2.8 V at 8–13.5 A, the re-plug model's cable (84 mΩ, 1 µH), SB560's VF line above 5 A, the jack-pin temperature scaled by I², and the 24 V plug label accepted at 26.4 V.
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
- (rev 2) **Amass XT30PW-F (spec V1.2):** 15 A, 30 A instantaneous, 500 V DC, 0.80 mΩ, −20 to 120 °C, 1000 mating cycles. (Rev 3: no longer used on the board.)
- (rev 2) **Nichicon UHE1H221MPD:** 220 µF 50 V, 1.05 A ripple at 100 kHz, 105 °C 7000 h, 10 x 16 mm.
- (rev 2) **UCC27524A:** VDD start threshold 3.7 V min, 4.2 V typ, 4.65 V max (SOIC, −40 to 140 °C).
- (rev 2) **Same Sky PJ-063AH / PJ-063BH:** rated input voltage 24 V DC (the 8 A rating was already in FACTS).
- (rev 3) **GlobTek JACK-C-PC-10A-RA(R) / JACK-L-PC-10A-RA(R):** for 5.5 x 2.1 / 5.5 x 2.5 plugs (2.0 / 2.5 mm pin); 10 A, 50 V DC, 30 mΩ max, 100 MΩ at 500 V DC, 500 V AC withstand, −25 to 85 °C, 5000 cycles, copper centre pin; two terminals; one shared PCB layout (not the PJ-063's). GlobTek's thermal note: at 10 A in 55 °C air on 22 x 28 mm of 2 oz copper, the centre pin reached 116.4 °C (C) and 132.8 °C (L); GlobTek recommends board material rated at least 130 °C there.
- (rev 3) **Same Sky PJ-031DH:** 1.3 mm pin (3.5 x 1.35 plug), 3.5 A, 24 V DC, 50 mΩ, −25 to 85 °C, through-hole right angle. **PP3-002D:** 3.5 x 1.35 cable plug, 5 A, 24 V DC, 30 mΩ, −25 to 70 °C. **PP3-002BH:** 5.5 x 2.5 cable plug, 8 A, 24 V DC, −25 to 70 °C.
- (rev 3) **No 3.0 mm-pin barrel jack rated 8 A or more was found:** Same Sky PJ-048H (3.0 mm pin, 6.5 mm, 5 A, 24 V DC) and Adam Tech ADC-H-010 (3.0 mm pin, 5 A, 12 V DC) are the nearest.
- (rev 3) **onsemi NTMFS4C08N (same SO-8FL case as the NTMFS5C628NL):** RθJA 49.8 °C/W on a 1 in² 1 oz pad, 164.6 °C/W on the minimum recommended pad; RθJC 4.9 °C/W.
- (rev 3) **NTMFS5C628NL Fig. 13** (single-pulse ZθJC, read): about 0.07 °C/W at 0.1 ms, 0.18 at 0.5 ms, 0.25 at 1 ms, 0.7 at 10 ms, 1.3 from 0.1 s.
- (rev 3) **Panasonic FR (FR-A sheet):** ripple frequency factor for 390–1000 µF: 0.65 at 60 Hz, 0.75 at 120 Hz, 0.90 at 1 kHz, 0.98 at 10 kHz, 1.00 at 100 kHz.
- (rev 3) **Vishay SB560:** IFSM 220 A (8.3 ms); RθJA 25 °C/W and RθJL 8 °C/W with 9.5 mm leads (rev 2 wrote 150 A).
- (rev 3) **Littelfuse ATOF 10 A (0287010.PXCN):** derating 10 A at 20 °C, 8 A at 65 °C, 7 A at 85 °C; cold resistance 7.70 mΩ; I²t 115 A²s.
- (rev 3) **TI LM2940-8.0 (SNVS769J):** input 6–26 V, 60 V for 100 ms, −15 V reverse; dropout 0.2 V max at 100 mA, 1 V at 1 A; ground current up to 60 mA at 1 A, higher in dropout; RθJA 40.9 °C/W (TO-263); output capacitor at least 22 µF with ESR inside TI's curve.
- (rev 3) **LCSC stock (2026-12-17):** LM2937ES-8.0/NOPB TO-263 is now listed (C2870296, 50); every SMD part of the board is in stock (section 15b).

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
| (rev 2) Amass XT30PW-F (spec V1.2), not used in rev 3 | current, voltage, contact resistance, temperature, cycles | https://datasheet.lcsc.com/datasheet/pdf/8e4f5fbe132d96575dda54e56e670896.pdf?productCode=C2913282 |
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
| (rev 3) onsemi NTMFS4C08N (same SO-8FL case 488AA) | RθJA on 1 in² 1 oz and on the minimum pad; RθJC | https://www.onsemi.com/pdf/datasheet/ntmfs4c08n-d.pdf |
| (rev 3) onsemi NTMFS5C628NL, again | Fig. 13 (thermal impedance), Fig. 11 (SOA) for Q3 | https://www.onsemi.com/download/data-sheet/pdf/ntmfs5c628nl-d.pdf |
| (rev 3) GlobTek JACK-C-PC-10A-RA(R), drawing Rev E | 10 A, 50 V DC, 30 mΩ, temperature, PCB layout | https://de.globtek.com/pdf/JACK-C-PC-10A-RA(R)-RevE-Effective%2001_09_2021%2004_21.pdf |
| (rev 3) GlobTek JACK-L-PC-10A-RA(R), drawing Rev E1 | as JACK-C, 2.5 mm pin; mating plugs | https://datasheet.lcsc.com/datasheet/pdf/957d03299073b11f8af6f6260bd5c606.pdf?productCode=C3095430 |
| (rev 3) GlobTek thermal note for its 10 A jacks | pin temperatures at 8 and 10 A, board rating | https://globtek.com/news/thermal-design-for-high-current-pcb-mount-barrel-jacks |
| (rev 3) Same Sky PJ-031DH, PP3-002D, PP3-002BH | ratings, sizes | https://www.sameskydevices.com/product/resource/pj-031dh.pdf ; https://www.sameskydevices.com/product/resource/pp3-002d.pdf ; https://www.sameskydevices.com/product/resource/pp3-002bh.pdf |
| (rev 3) Same Sky PJ-048H, PJ-080BH, PJ-082BH; Adam Tech ADC-H-010 (the 3.0 mm-pin search) | pin sizes, current and voltage ratings | https://www.sameskydevices.com/product/resource/pj-048h.pdf ; https://www.sameskydevices.com/product/resource/pj-080bh.pdf ; https://www.sameskydevices.com/product/resource/pj-082bh.pdf ; https://app.adam-tech.com/products/download/data_sheet/203724/adc-h-010-x-data-sheet.pdf |
| (rev 3) Panasonic FR-A series sheet (copy hosted by CERN) | ripple frequency factors; EEUFR1V102 row (2600 mA, 0.018 Ω) | https://sy-dep-epc-lpc.web.cern.ch/components/datasheets/epc-lpc%20(converters)/FR-Aluminium-Capacitor_Panasonic.pdf |
| (rev 3) Vishay SB520–SB560, again | IFSM 220 A, RθJA 25 °C/W, RθJL 8 °C/W | https://www.vishay.com/docs/88721/sb520.pdf (local copy `sources/ds/sb560.txt`) |
| (rev 3) Digi-Key MX (prices and stock, USD, 2026-12-17) | GlobTek JACK-C (1939-1086-ND) and JACK-L; PJ-031DH (CP-031DH-ND); PP3-002D (CP3-1003-ND) | https://www.digikey.com.mx/en/products/detail/globtek-inc/JACK-C-PC-10A-RA-R/8597889 ; https://www.digikey.com.mx/en/products/detail/globtek-inc/JACK-L-PC-10A-RA-R/8597890 ; https://www.digikey.com.mx/en/products/result?keywords=PJ-031DH ; https://www.digikey.com.mx/en/products/result?keywords=PP3-002D |
| (rev 3) LCSC and JLCPCB parts search (C numbers, stock) | every "LCSC C…" line in section 15b; the 0805 113k and 255k values; LM2937ES-8.0 and LM2940S-8.0 TO-263 | https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=&lt;C number&gt; ; https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList |

The rev 1 calculation scripts are in `SCRATCH/b6calc/` (ov.py, fet36.py, calc.py, ripple3.py). The rev 2 scripts are copied to `b6/design/sources/b6calc2/`: calc2.py (sections A–K: windows, budget, U11, fuse, copper, NTMFS heat, UV path at 10.1 and 13.5 A, inrush and re-plug, Q8 coupling, the lowest ten steps) and cost2.py (section 15b).

**Rev 3:** the scripts are copied to `b6/design/sources/b6calc3/`: calc3.py (sections A–L: thermal anchors; Q3–Q5 at 8, 10.1 and 13.5 A; Q5 by frequency; overshoot; D4; C15–C17; UV guard VCAP, inrush and re-plug; Q5 coupling; the lowest ten steps; F2 both values and the jack bands; mis-plug numbers; U7 supply) and cost3.py (section 15b), with their output (calc3_out.txt, cost3_out.txt) and the two lookup helpers jlc.py and lcsc.py.

---

## 15b. Cost and part count against B.5 (rev 3)

Prices are per piece at about 10 pieces, in USD, checked live on 2026-12-17 at LCSC (JSON detail endpoint) or Digi-Key Mexico (USD pages), unless marked. Digi-Key US, Mouser and LCSC search pages refused automated access (403), so Mouser was not used. Script: `sources/b6calc3/cost3.py` (rev 2: `sources/b6calc2/cost2.py`). Line totals below are rounded to the cent; the totals are the script's. **Rev 3 prices the default design**: the 5.5 mm J12 (GlobTek JACK-L), J2, J3 and J7 as GlobTek JACK-C, and F2 as the 10 A part (the dearer; the 7.5 A part is $0.027 less). Option O7 is priced as a difference below.

**SMD parts, rev 3 (owner's decision B: the board maker buys and reflows these; LCSC checked 2026-12-17):**

| Ref | Part | Package | LCSC | Stock | Each at 10 | Flag |
|---|---|---|---|---|---|---|
| U7 | TI UCC27524ADR | SOIC-8 | C185857 | 6,130 | $0.250 | |
| U8–U10 | TI LM74502DDFR | SOT-23-8 | C3236215 | 9,031 | $0.894 | |
| U11 | TI LM2937ES-8.0/NOPB | TO-263-3 | C2870296 | 50 | $2.533 | stock thin (6 needed). Backup: LM2940S-8.0/NOPB, C2873027, 14 in stock, $4.62 (section 2.3) |
| Q1–Q8 | onsemi NTMFS5C628NLT1G | SO-8FL | C145537 | 3,707 | $0.548 | 48 needed |
| D1–D3 | Littelfuse SMBJ28CA | SMB | C151259 | 20,060 | $0.178 | |
| C1, C11, C19, C23, C24, C35 | 1 µF 50 V X7R (Samsung CL31B105KBHNNNE) | 1206 | C1848 | 442,700 | $0.050 | |
| C2, C12, C20 | 0.47 µF 25 V X7R (Samsung CL21B474KAFNNNE) | 0805 | C15972 | 16,240 | $0.025 | |
| C3, C13, C21 | 10 nF 50 V X7R (Samsung CL21B103KBANNNC) | 0805 | C1710 | 505,400 | $0.007 | |
| C14 | 220 nF 50 V X7R (Yageo CC0805KKX7R9BB224) | 0805 | C107131 | 233,750 | $0.014 | |
| C32 | 22 nF 50 V X7R (Samsung CL21B223KBANNNC) | 0805 | C1729 | 110,500 | $0.008 | |
| C33 | 33 nF 50 V X7R (Yageo CC0805KRX7R9BB333) | 0805 | C107150 | 2,269,700 | $0.008 | |
| C18 | 4.7 µF 50 V X7R (Samsung CL32B475KBUYNNE) | 1210 | C170099 | 4,920 | $0.123 | |
| C9, C10, C25–C31 | 100 nF 50 V X7R (Yageo CC0805KRX7R9BB104) | 0805 | C49678 | 170,980 | $0.014 | |
| R2, R7, R13 | 10.0k 1 % ±100 ppm (Yageo RC0805FR-0710KL) | 0805 | C84376 | 1,462,900 | $0.0035 | |
| R1, R6 | 113k 1 % ±100 ppm (Yageo AC0805FR-07113KL) | 0805 | C228262 | 4,200 | $0.0045 | |
| R12 | 255k 1 % ±100 ppm (Yageo RC0805FR-07255KL) | 0805 | C273871 | 300 | $0.0053 | |
| D16, D17, D18 (rev 3.6) | 1N4148W, 75 V 150 mA (Semtech) | SOD-123 | C81598 | 1,625,750 | $0.0123 | |
| R16 (rev 3.6) | 10k 1 % 0.25 W (UNI-ROYAL 1206W4F1002T5E) | 1206 | C17902 | 500,400 | $0.0056 | |
| R5, R8, R17, R19, R29, R30, R37, R40 (rev 3.5) | 1k 1 % (UNI-ROYAL 0805W8F1001T5E) | 0805 | C17513 | 26,691,500 | $0.0028 | |
| R10, R15, R18, R20–R23, R35, R36 (rev 3.5) | 10k 1 % (UNI-ROYAL 0805W8F1002T5E) | 0805 | C17414 | 25,918,700 | $0.0032 | |
| R9, R14 (rev 3.5) | 10 Ω 1 % (UNI-ROYAL 0805W8F100JT5E) | 0805 | C17415 | 1,255,600 | $0.0037 | |
| R3 (rev 3.5) | 100k 1 % (UNI-ROYAL 0805W8F1003T5E) | 0805 | C149504 | 949,500 | $0.0035 | |
| R4 (rev 3.5) | 22k 1 % (UNI-ROYAL 0805W8F2202T5E) | 0805 | C17560 | 499,400 | $0.0051 | |
| R27, R28 (rev 3.5) | 470k 1 % (UNI-ROYAL 0805W8F4703T5E) | 0805 | C17709 | 153,000 | $0.0028 | |
| R38, R39, R41 (rev 3.5) | 10M 1 % ±100 ppm (Yageo RC0805FR-0710ML) | 0805 | C114525 | 29,858 (JLCPCB) | $0.0034 | not a JLCPCB standard part; the six values above are |

- **No SMD part is flagged: every one is in stock at LCSC.** Rev 2's flag on U11 ("not at LCSC") is out of date: the TO-263 part is now listed. Its stock is thin, so it should be ordered early, and the backup is named.
- The small capacitors and resistors are sold in 20s to 100s; the per-board figures use the unit price. Their "at 10" prices are rev 2's; the stock is the rev 3 check.
- **Through-hole parts stay through-hole** (the owner solders them): U3, U5, U4 and U6 in sockets, D4–D18, LED1–LED3, F1, F3, F4, XF2, C4–C8, C15–C17, C22, C34, the nine axial resistors left in rev 3.6 (R11, R24–R26, R31–R34, R42), every connector, the switches and the headers.

**B.6 rev 3, on the board (per board; the default design):**

| Ref | Part | Qty | Each | Line | Source |
|---|---|---|---|---|---|
| U3, U5 | Murata OKI-78SR-5/1.5-W36-C | 2 | $10.879 | $21.76 | LCSC C6134431 |
| U11 | TI LM2937ES-8.0/NOPB | 1 | $2.533 | $2.53 | LCSC C2870296 (rev 3; rev 2: Digi-Key MX $2.43) |
| U8–U10 | TI LM74502DDFR | 3 | $0.894 | $2.68 | LCSC C3236215 |
| U7 | TI UCC27524ADR | 1 | $0.250 | $0.25 | LCSC C185857 |
| U4, U6 | SN74AHCT125N + 2 DIP-14 sockets (A 14-LC-TT) | 2 + 2 | $0.630 + $0.471 | $2.20 | LCSC C354152; Digi-Key MX |
| Q1–Q8 | onsemi NTMFS5C628NLT1G (rev 3: Q3–Q5 too) | 8 | $0.548 | $4.38 | LCSC C145537 |
| D1–D3 | SMBJ28CA | 3 | $0.178 | $0.53 | LCSC C151259 |
| D4, D8 | SB560 | 2 | $0.427 | $0.85 | LCSC C506560 |
| D7 | 1N5819 | 1 | $0.143 | $0.14 | LCSC C145202 |
| D9–D18 | 1N4148 | 10 | $0.032 | $0.32 | LCSC C917479 |
| D5, D6 | BAT85 | 2 | $0.312 | $0.62 | LCSC C5334431 |
| LED1–LED3 | 3 mm LED | 3 | $0.033 | $0.10 | LCSC C99771 |
| F1; F3, F4 | MF-R300; MF-R185 | 1; 2 | $0.285; $0.142 | $0.57 | LCSC C208487, C208484 |
| F2, XF2 | ATOF 10 A (the 7.5 A part is $0.116); Keystone 3557-2 | 1; 1 | $0.143; $0.989 | $1.13 | LCSC C142683 (C142688); Digi-Key MX |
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
| R2, R7, R13; R1, R6; R12 | 0805 1 % 100 ppm: 10.0k; 113k; 255k | 3; 2; 1 | $0.0035; $0.0045; $0.0053 | $0.02 | LCSC C84376, C228262, C273871 (rev 3: values looked up) |
| other resistors (**rev 3.5: 26 of these are now 0805, see the table above; the total is redone with the parts list in step 2**) | axial 1 % 0.25 W | 36 | $0.017 | $0.62 | LCSC C172967 (one listing's price used for every value) |
| J1 | Same Sky PJ-063AH | 1 | $1.466 | $1.47 | Digi-Key MX 2161208 |
| J2, J3, J7 | GlobTek JACK-C-PC-10A-RA(R) (J2, J3 OPEN; J7 set by O7; C taken) | 3 | $3.186 | $9.56 | Digi-Key MX 1939-1086-ND |
| J12 | GlobTek JACK-L-PC-10A-RA(R) (rev 3; part OPEN; O7: PJ-031DH $0.678) | 1 | $3.186 | $3.19 | Digi-Key MX |
| J4 | Würth 691322310004 header + 691361300004 plug | 1 | $2.627 | $2.63 | Digi-Key MX |
| J5, J6 | Würth 691322310003 + 691361300003 | 2 | $2.086 | $4.17 | Digi-Key MX |
| J11 | Würth 691322310002 + 691361300002 | 1 | $1.476 | $1.48 | Digi-Key MX |
| J10 | Phoenix 1715721 | 1 | $0.955 | $0.96 | Digi-Key MX 277-1263-ND |
| J8 | JST B2B-XH-A | 1 | $0.0376 | $0.04 | LCSC C158012 |
| sound-board sockets | Würth 61301411821 1x14 female | 2 | $0.80 | $1.60 | **not checked** (aggregator listing, not on Digi-Key) |
| J13; J14–J18; J19 | male headers 1x10; 1x8; 2x18 | 1; 5; 1 | $0.0735; $0.0445; $0.212 | $0.51 | LCSC C57369, C5156616, C168945 |
| SW1, SW3, SW4 | Omron B3F-1000 | 3 | $0.0997 | $0.30 | LCSC C93157 |
| SW2 | Würth 418117270904 | 1 | $1.127 | $1.13 | Digi-Key MX |
| H5–H8 | M2.5 x 8 standoff (Würth 970080154) **(rev 3.5: wrong length and metal; use M2.5 x 11 nylon, part and price in step 2's parts list)** | 4 | $0.436 | $1.74 | Digi-Key MX |
| H9–H12 **(rev 3.5: three, H11 has none)** | M3 x 11 standoff, steel (Würth 970110321) | 4 | $0.320 | $1.28 | Digi-Key MX |
| H1–H12 screws | M2.5 / M3 pan screws | 20 | $0.0025 | $0.05 | LCSC C357395, C357543 (MOQ 100) |
| **Total** | **52 order lines in cost3.py** | **174** | | **$72.27 per board; $433.64 for 6** (rev 2: $74.50; $446.99) | |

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

**Change, B.6 rev 3 against B.5: +95 parts, +21 lines, +$36.87 per board, +$221.21 for 6.** Where it comes from:
- the second OKI regulator (O4): +$10.88;
- the three guards and the fridge switch (3 x LM74502 + 5 x NTMFS5C628NL + 3 x SMBJ28CA): +$5.95;
- the UV path FETs (rev 3: 3 x NTMFS5C628NL, $1.64, against B.5's three TO-220 FETs, $1.62): +$0.02;
- U11 with C34, C35, R42: +$2.65; U7: +$0.25;
- power connectors (B.6 J1 PJ-063AH + J2, J3, J7, J12 GlobTek, $14.21, against B.5 J1, J7 Würth + J1B, J2 Phoenix, $3.75; J10 is in both): +$10.46;
- the rest, net (fuse and holder, bulk and other capacitors, diodes, headers, standoffs, less the B.5 parts B.6 does not have): +$6.7.

**Rev 2 → rev 3: −$2.23 per board (−$13.36 for 6)**; the part count is unchanged at 174, with one more order line. Where it comes from [cost3.py]:
- Q3–Q5, CSD18536KCS → NTMFS5C628NL: −$10.39;
- J2 and J3, PJ-063AH → GlobTek JACK-C: +$3.44; J7, PJ-063BH → GlobTek JACK-C: +$1.72;
- J12, XT30PW-F → GlobTek JACK-L: +$2.87;
- U11 priced at LCSC instead of Digi-Key: +$0.10; F2 priced as the 10 A part: +$0.03; the divider values looked up: +$0.00.

**Option O7** (J12 = PJ-031DH; J7 = JACK-L at the same price): the board is **$2.51 cheaper: $69.77 per board, $418.59 for 6.**

**Rev 2's breakdown against B.5** (kept for reference: +95 parts, +20 lines, +$39.09 per board, +$234.55 for 6):
- the second OKI regulator (O4): +$10.88;
- the three guards and the fridge switch (3 x LM74502 + 5 x NTMFS5C628NL + 3 x SMBJ28CA): +$5.95;
- the UV path FETs (3 x CSD18536KCS, $12.03, against B.5's three TO-220 FETs, $1.62): +$10.41;
- U11 with C34, C35, R42: +$2.55; U7: +$0.25;
- power connectors (B.6 J1, J2, J3, J7 + J12 against B.5 J1, J7 + J1B, J2; J10 is in both): +$2.43;
- the rest, net (fuse and holder, bulk and other capacitors, diodes, headers, standoffs, less the B.5 parts B.6 does not have): +$6.6.

**Rev 1 → rev 2:** the five small FETs (CSD18536KCS → NTMFS5C628NL) save **$17.31 per board** ($103.86 for 6); U11 + C34 + C35 + R42 add $2.55. Net of these two: **−$14.76 per board** against rev 1. (The F2 and C22 part changes were not priced against their rev 1 parts.)

**Leads, per unit (B.6 rev 3), not on the board:** $9.55 per unit, $57.28 for 6 (rev 2: $8.39, $50.32). The kit's own fridge lead is reused; rev 2's XT30 parts, the 18 AWG fridge lead and the pigtail are gone.
- UV lead: PP3-002AH x2 ($3.45, Digi-Key MX); 16 AWG 2-core, 1.5 m taken ($1.65, **not checked**: search snippets only, $0.74–1.46 per m).
- The UV strip's blind plug: a PP3-002AH ($1.72, Digi-Key MX).
- The fridge lead's re-plug: a PP3-002BH ($1.72, Digi-Key MX). It is needed only if the kit lead is wired into the box, ends in a socket, or has a 2.1 mm plug; it is included as the worst case.
- Labels and coloured heat-shrink for both leads: **not checked**, $1.00 placeholder.
- **Option O7:** the re-plug becomes a PP3-002D ($2.06, Digi-Key MX), and the UV lead's board end a PP3-002BH (same price): $9.88 per unit.

Rev 2's leads, for reference:
- UV lead: PP3-002BH + PP3-002AH ($3.45, Digi-Key MX); 16 AWG 2-core, 1.5 m taken ($1.65, **not checked**: search snippets only, $0.74–1.46 per m).
- Fridge lead and pigtail: XT30U-M x2 + XT30U-F ($0.67, LCSC C99101, C99102); 18 AWG 2-core 1.5 m ($1.62, Digi-Key MX); the pigtail's 5.5 mm barrel plug and adhesive heat-shrink (**not checked**, $1.00 placeholder: the plug's inner size is not yet known).

**Not included, listed separately (per unit):**

| Item | B.6 | B.5 |
|---|---|---|
| PCB | not priced (size and maker not chosen) | not priced |
| Controller | ELEGOO Mega 2560 R3, $19.99 (**not checked**: search snippet; the ELEGOO page refused) | Raspberry Pi Pico, $4.00 (Adafruit 4864, live) |
| Sound | Adafruit 2217 Audio FX + 2x2 W amp, $29.95 (**stock: parked by the owner**, rev 3; out of stock at adafruit.com on 2026-12-17) | Adafruit 2341 Audio FX Mini $19.95 (live) + amplifier PE 320-699 $13.98 (**not checked**: snippet) |
| Speaker | Dayton PC105-8, $17.79 (Parts Express 295-160, live) | not priced |
| SETUP adapter | Mean Well GST18A09-P1J, $12.80 at 10 (Digi-Key MX 1866-2051-ND, 59 in stock, live) | 12 V 5 A adapter (**not checked**) |
| UV supply | Waveform PN 3091 (**not checked**) | (the one 12 V adapter above) |
| Fridge supply | comes with the fridge kit | — |

**Notes:**
- **Adafruit 2217: stock: parked by the owner** (rev 3, decision D). It was out of stock at adafruit.com on 2026-12-17, and six are needed.
- LCSC minimum orders: the 1N4148 is sold in 20s and the screws in 100s; the per-board figures use the unit price, not the minimum.
- One axial resistor price is used for every value. (Rev 3: the 0805 113k and 255k values are now looked up: C228262 and C273871, both ±100 ppm.)
- Stock seen on 2026-12-17: NTMFS5C628NLT1G 3,697 at LCSC and 26,129 at Digi-Key ($1.33 at 10 there); CSD18536KCS 2,118 at Digi-Key; LM2937ES-8.0 202 at Digi-Key; UHE1H221MPD 63,321 at Digi-Key; XT30PW-F 59,582 at LCSC; EEU-FR1H221 on backorder (37 weeks), hence the C22 candidate change. Rev 3: NTMFS5C628NLT1G 3,707 at LCSC; GlobTek JACK-C 3,486 and JACK-L 1,008 at Digi-Key MX (0 at LCSC: C3095381, C3095430); PJ-031DH 2,675 and PP3-002D 15,707 at Digi-Key MX; PP3-002AH 0 and PP3-002BH 51 at LCSC (C22451977, C22359738), so the plugs come from Digi-Key; ATOF 10 A 8,995 and 7.5 A 860 at LCSC.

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

---

## 17. What moved in revision 3

Refs are stable: no ref was added, removed or reused; the changes are part choices for existing refs and off-board items. Section 16 (what moved in revision 2) is kept as it was.

**The owner's decisions written in (2026-12-17):**
- **A:** J12 is a round DC socket for the kit's own lead, with labels and colours for the strip end.
- **B:** the board maker reflows the SMD parts and the owner hand-solders the through-hole parts; Q3–Q5 become NTMFS5C628NL.
- **C:** F2 is socketed and its value follows the measured reel current; the UV path is sized for 13.5 A continuous.
- **D:** the sound board is unchanged; section 7 is not touched.

**Added:**
- **Option O7** (an owner decision, open): J12 = Same Sky PJ-031DH, with the kit lead re-plugged with a PP3-002D; J7 is then JACK-L, and the UV lead's board end a PP3-002BH (sections 5.4, 14.3).
- Off-board items:
  - a blind plug (PP3-002AH) for the UV strip's unused end;
  - the kit lead's re-plug (PP3-002BH or PP3-002D), only where needed (sections 5.4, 15b).
- Mis-plug rows 39 (the two fridge-side sockets swapped), 40 (a strip straight into the board) and 41 (the kit lead looped from J12 back into J1, J2, J3 or J7: harmless), and the "what can be on at the same time" note in section 11.
- The SMD parts table with LCSC numbers and stock (section 15b); this section.

**Removed:**
- **J12's Amass XT30PW-F**, the off-board XT30 fridge lead (XT30U-M, 18 AWG, XT30U-F) and the strip pigtail (rev 2, section 5.4).
- **J7's PJ-063BH** and its 5.08 mm terminal-block fallback.
- The CSD18536KCS from Q3, Q4 and Q5. No CSD18536KCS is left in the design.

**Changed parts or values:**
- **Q3, Q4, Q5:** CSD18536KCS (TO-220) → **onsemi NTMFS5C628NLT1G** (DFN5 5 x 6). Each sits on at least 645 mm² of its drain net (top layer, 1 oz, mirrored below with thermal vias). All eight FETs are now one part.
- **F2:** a fixed 028707.5PXCN → **7.5 A (028707.5PXCN) or 10 A (0287010.PXCN) ATOF, chosen on the bench** (a reel at 6.0 A or less gets the 7.5 A part).
- **J2** candidate: PJ-063AH → **GlobTek JACK-C-PC-10A-RA(R)** (10 A, 50 V; JACK-L if the plug is 2.5 mm). Still OPEN.
- **J3:** the PJ-063AH/BH footprint → **the GlobTek JACK-C/JACK-L footprint** (50 V DC). Part still OPEN.
- **J7:** PJ-063BH → **GlobTek JACK-C** (2.0 mm pin) by default, **JACK-L** (2.5 mm pin) under O7.
- **J12:** XT30PW-F → **a round DC socket, designed for the GlobTek JACK-L** (2.5 mm pin). Part OPEN; under O7, PJ-031DH.
- **UV lead:** PP3-002BH + PP3-002AH → **PP3-002AH at both ends** (default), or PP3-002BH + PP3-002AH (O7).
- **Fridge lead:** our own XT30 lead → **the kit's own lead**, re-plugged at the board end only if needed.
- **DUTY_MIN:** 4 → **2 counts**.
- **U11:** part unchanged; now priced and sourced at LCSC (C2870296). LM2940S-8.0/NOPB is named as the backup.
- **R1, R6, R12:** values unchanged; the LCSC parts are named (C228262, C273871, ±100 ppm).

**Corrected:**
- SB560 surge rating: 150 A → **220 A**, as the Vishay sheet says (section 4.7, rows 18 and 24).
- Q5's IDSS in section 12: 1 µA (the CSD figure) → **10 µA** (NTMFS).
- U11 "not at LCSC" (rev 2, section 2.3) → listed at LCSC (C2870296, 50 in stock).
- The NTMFS minimum-pad figure. Rev 2's 125 °C/W is not the minimum-pad figure for this package: the NTMFS4C08N gives 164.6 °C/W (section 4.4). The small FETs' results move by about 4 °C or less, but the 13.5 A double fault needs drain copper beyond the minimum pad on Q1 and Q2 [sim].

**Updated text and numbers, by section** (these follow from the changes above):
- **Header:** the revision-3 note.
- **§1:** rows 7, 11, 15 and 16 changed; rows 17 (GlobTek jacks) and 18 (assembly) added.
- **§2.3:** U11's LCSC stock and price; the LM2940S-8.0 backup assessed.
- **§4:**
  - title (13.5 A continuous); §4.5 also gains the jacks' heat note;
  - §4.1: J2, F2, XF2, Q3, Q4, C15–C17 (frequency factor), J7, Q5;
  - §4.2: Q3's first-plug-in SOA and the re-plug with the NTMFS;
  - §4.3: the F2 rule, derating for both values, the let-through for both, the 13.5 A sizing, the jacks-and-plugs exposure table, the copper note;
  - §4.4: U7's supply current (3.1 mA), Q5's Rds, the rev 3 FET comparison, the NTMFS4C08N anchor and Fig. 13, the VCAP note, the package and assembly paragraph;
  - §4.5 rewritten: pad area, model, frequency table, the 8 / 10.1 / 13.5 A table, the heat budget, GlobTek's thermal note;
  - §4.6: no clip-on;
  - §4.7: the D4 table up to 13.5 A, the frequency-corrected ripple table, the inductive spike, the overshoot.
- **§5:**
  - §5.1: J3 and J12;
  - §5.3: the J12 wording, D8 at about 13 W, F4 as a current cap;
  - §5.4 rewritten: the kit lead, the two harmful swaps, the 3.0 mm-pin search, O7, the decision table, voltage ratings, labels, residual risk.
- **§6:**
  - the table's Q5 and bulk entries, the frequency bullet, the edge times, simulation items 1, 2, 4, 6 and 7;
  - §6.1: the model note, the table (an NTMFS column for Q5 added; the rev 2 column kept), the findings, DUTY_MIN = 2, the light at 2 counts.
- **§8:** the line on the 24 V lead.
- **§10:** UV placement (DFN copper areas; no clip-on clearance); tall parts.
- **§11:** the supplies note; the state note; the plug-size list; rows 15, 16, 18, 19, 20, 21–25, 30 and 32–38 redone; rows 39–41 added; the rows 21–25 note; the two-supplies note; row 31's wording.
- **§12:** Q5's coupling with the NTMFS; Q5's IDSS.
- **§13:** the inrush row (Q3 a DFN; 115 A²s for the 10 A fuse); the MOSFET rows; D4; C15–C17; F1–F4 (F2 at both values); F2 opening; UV copper; jacks and plugs; J12; DUTY_MIN.
- **§14:**
  - 14.1: J2, J3, J12, J7 and the UV lead; rows for the fridge lead and the blind plug added;
  - 14.2: the fridge-lead checks, the fridge supply's voltage, the S12 plug note, the FET temperatures, the reel current picking F2;
  - 14.3: decisions A–D and O7; O1 and O2 updated;
  - 14.5: picks; 14.6: new facts.
- **§15:** the rev 3 sources and the scripts line; the XT30 rows marked as no longer used.
- **§15b:** the SMD/LCSC table; the B.6 rev 3 table and totals; the change against B.5 and against rev 2; O7's price; leads; the 2217 marked "stock: parked by the owner"; notes.

**Money:**
- rev 3 $72.27 per board, $433.64 for 6;
- rev 2 $74.50 (−$2.23 per board);
- B.5 $35.41 (+$36.87 per board);
- O7 $69.77 per board;
- leads $9.55 per unit ($9.88 under O7).

**Still open after rev 3:**
- **J12's exact part and J7's pin:** the kit lead's board end (a plug or wired in; its size; its polarity) and the owner's answer on O7.
- **J2:** the UV plug photo. A 2.5 mm plug would also make O7 required.
- **J3:** the adapter plug's inner size.
- **F2's value:** the reel current, measured in the closed case.
- **The 24 V DC label** of the plugs (and of O7's jack) against the fridge supply's assumed 26.4 V: accepted as a pick. The supply's real voltage is a bench check.
- **Labels only:** the strip-end swap (row 34) and S24 straight into the UV strip (row 37). Accepted by the owner; not shown harmless.
- **J7 is open to every supply in the default design** (rev 2 kept S9 and S12 out). Right way round, harmless. Reversed through an adapter: S12 (row 18), and S24 while S12 runs the UV (row 20), are not shown harmless. O7 removes row 18's case; row 20's then needs a 2.5 mm centre-negative supply, as in rev 2.
- **DUTY_MIN = 2** keeps only one count of margin above the excluded count (rev 2 kept two): a [pick] until the simulation, with 4 as the fallback.
- **The jacks' heat on the FET copper** (section 4.5): the jack pads are kept off the 645 mm² areas [pick]; the temperatures are a bench check.
- **[sim]:**
  - Q3–Q5 on the real copper (estimate: Q5 107 °C at 13.5 A in 60 °C air, 118 °C with a 10 °C local rise);
  - the re-plug pulse in Q3;
  - DUTY_MIN = 2;
  - every other [sim] item in sections 6 and 13.
- **Carried from rev 2:**
  - VIN_MEGA ≥ 7.0 V rests on an interpolated U11 dropout (bench);
  - U11 has about 3 °C of margin at 60 °C;
  - the re-plug inrush and the R38–R41 value;
  - U11's thin LCSC stock;
  - plan Q1 and Q2;
  - the Adafruit 2217 stock (parked by the owner).

### 17.1 Revision 3.2 (main agent, 2026-12-17; no circuit change)

- **O7 decided** (14.3, 5.4, 11): J12 = Same Sky PJ-031DH (3.5 mm); J7 = GlobTek JACK-L (2.5 mm pin); the UV lead's board end = PP3-002BH. The "kit lead" does not exist as a separate part (the video shows the cable into the case is the white box's own moulded output cable), so the owner's "round socket, nothing to cut or solder" is met by one **bought ready-made cable per unit**, 3.5 x 1.35 mm male to 5.5 mm male (5.5 mm end matched to the strip lead's socket, 2.1 or 2.5 mm, [to check before buying]; price not checked). In section 11, read every row's O7 reading.
- **Cost:** with O7 the board is $69.77 (rev 3's O7 figure, cost3.py); the PP3-002D is no longer needed; the bought cable is not priced.
- **§13 UV cut-off row:** "UV_12V ≤ 16.9 V" scoped to states fed through J2 (rows 19 and 41 may reach 26.4 V; limit C15–C17's 35 V).
- **§11:** row 31 added to the table as a pointer (it was only in the text below); row 41's "J12's centre (FR_24V)" corrected to FR_OUT_P (FR_24V through F4), as in J12's own table row.
- **§3.3:** the speaker cross-reference corrected to section 7.5.
- **Left as found, for the BOM step:** C24 is 1 µF 25 V in section 4.4 but priced in 15b on the 50 V line with C1 etc.; either rating works (V8_REG ≤ 8.4 V), and one part number is chosen at the BOM step. The netlist follows section 4.4.
- Found by the netlist helper; it keeps its own list of readings as "# READING:" comments in `netlist.py`.

### 17.2 Revision 3.3 (main agent, 2026-12-17; no circuit change)

Figures corrected after the independent sums (`b6/tests/numbers`, 13 FAILs from 4 causes; now 741 of 741 gated checks pass):
- **§2.3, LM2940 backup:** at VOUT's 7.6 V minimum (the main table's convention) it is 1.36 W and 128 °C in 60 °C air, 3 °C over the 125 °C target in the 12 V-in-SETUP fault at the 0.2 A ceiling (rev 3 wrote 1.28 W, 124 °C at VOUT 8 V). The verdict now says about 6 °C more than U11. The LM2937ES-8.0 stays the pick.
- **§4.7, D4 at 4 kHz:** 34 mW on rev 3's VF line (rev 2's flat 0.6 V gave 30 mW).
- **§4.1 R11 and §11 row 19:** 103 mW at 24 V, 120 mW at row 19's 25.7 V (was "100 mW"); still under 250 mW.
- **§6.1, the Q8 column:** a note that it rests on an unstated plateau; the independent model is 7–14 ns lower; Q8 is fully on from 1 count either way; the simulation sets the figures. In the sums suite, lines 14.41–14.48 became information lines and 14.49–14.50 gate the claim itself.

### 17.3 Revision 3.4 (main agent, 2026-12-18; no circuit change)

From the circuit simulation (`b6/tests/sim`; after its follow-up: 489 checks, 369 PASS, 120 INFO, 0 FAIL, 0 ERROR; 18 of 18 planted faults caught):
- **§11 row 2:** the reversed-S9 current is U8's 150 µA maximum plus about 77 µA in R1 + R2, so ≤ 230 µA in all (the old "≤ 150 µA" left the divider out; the simulation reads 227 µA with U8 at its maximum).
- **§11 row 21:** a note on Q7's leakage lifting the empty FR input (simulation 0.16 V; 2.65 V on stated limits alone, at U10's 2.64 V power-on threshold). Harmless if it happens. Under O7 it is still reachable through row 41's looped lead.
- **§11 "Two supplies at once":** corrected. There is no fast hiccup: U9 turns on after about 60 ms. If S12 sinks, C15–C17 empty into it (Q4 0.38 J, F2 0.49 A²s) and then S24's 1.5 A flows into it. If S12 cannot sink, U9 trips and re-closes about every 41 ms (Q4 4.9 mJ each), with J2 at 14–15.5 V. Every rating passes.
- **§6.1:** the simulation's Q8 timing (58 / 70 ns at 1 count, 143 / 154 ns at 2). Q8's 1-count spread is 2.05x, so 1 count is excluded for Q8 too. **DUTY_MIN = 2 confirmed.** The UV strip first shows light at about 13 counts (5 µH lead taken), the fridge strip at 2.
- **§13 inrush row:** the 5 V modules' start-up surge into C6 and C8 (3.0–4.9 A for under 1 ms, soft start not stated). The board still comes up from S9 at 8.55 V and 2.2 A in simulation, but that is model-dependent (the module model's 7 V turn-on; Murata states no threshold). Whether the real adapter and modules ride through it is a new bench check (§14.2 item 5).
- Checked by the simulation, no change needed:
  - The ring data lines are held low by R21–R23 through U4 while the Mega is in reset (no floating input).
  - Q5 never turns back on from the ground bounce across NT1 (606 mV peak with 1 nH taken). The layout rule stands: NT1 at U7's GND pin, with no power or logic current through it (§4.4).
  - The sound-board pins' 3 µA leakage in §7.3 is the boundary (0.3 V over 100k); the expected 0.96 µA at 85 °C gives 3.40 V.

### 17.4 Revision 3.5 (main agent, 2026-12-18; no change to values or nets)

From the first layout step (the area budget and `parts_mechanical.md` in this folder):
- **26 resistors go from axial through-hole to 0805 SMD:** R3–R5, R8–R10, R14, R15, R17–R23, R27–R30, R35–R41. The owner's decision B already has the board maker fit the small parts. The trial packing's spare room between parts goes from 0.25 to 0.75 mm and the board from 71 % to 66 % full; there are 156 fewer resistors to hand-solder over 6 boards.
  - Worst steady heat in any of them is 27 mW (R5, 1k across the whole 5.2 V) against 125 mW. R9 and R14 carry under 11 mW on average (the gate charge at 25 kHz). R8, R37 and R40 only carry the dv/dt capacitors' charge (tens of µJ, rarely).
  - **Kept axial:** R11 (103–120 mW in row 19), R16 (60 mW), R42 (71 mW), R31–R34 (button cables; 74 mW in R32 with 24 V on the cable) and R24–R26 (ring cables; about 80 mW if the cable is shorted to 5 V).
- **H11 has no standoff:** the M3 hex is 5.5 mm wide and the gap between the header bodies is 5.08 mm. H9, H10 and H12 hold the board. H11 stays as a bare hole.
- **H5–H8:** the sound board needs 11 mm, not 8 mm, and nylon, because the holes sit close to its speaker pads.
- **PGND_FR to NT2:** this link carries no fridge current in normal use, so it follows NT2's own rule (at least 1 mm, 2 A, row 31), not the fridge loop's 1.5 mm.
- **J1 (PJ-063AH)** has no switch contact on the maker's 2025 drawing. Section 2.1 and PINKEYS.md list one as not connected, so nothing changes.

### 17.5 Revision 3.6 (main agent, 2026-12-18; no change to values or nets)

From the second placement: the UV copper fences the fridge corner in on both layers, so every part on a fridge net must stand inside that corner, and it was full.
- **D16, D17, D18** (the dv/dt diodes) go from the axial 1N4148 to the same diode in SOD-123, 1N4148W. R37, R8 and R40 (1k) limit their current to 24 mA at most.
- **R16** (10k, 60 mW) goes from axial to 1206, 250 mW.
- D9–D15 stay axial 1N4148.
