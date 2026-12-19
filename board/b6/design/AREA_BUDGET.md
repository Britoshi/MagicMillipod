# B.6 area budget: does everything fit 150 x 100 mm?

## State on 2026-12-18 evening

| Item of the change list | State |
|---|---|
| 1. 26 resistors to 0805 | **Done**: library, `pinmap.json` (value texts of rev 3.5 too), `parts_mechanical.md` section 15 |
| 2. UV part redrawn, nearness rules in the packing | **Done**: packs with all 32 rules on, 0.25 spare; drain areas Q3 724, Q4 701, Q5 705 mm2; loop about 15 nH against 20 |
| 3. G4 covers the fridge loop only | **Done**, section 6 |
| 4. R11 and R16 | **Fit**; R16's return is room only, because the fridge copper is not drawn |

Fill: 50.9 % parts, 65.8 % with copper at 645 each, **67.1 %** with the copper as drawn. All checks and planted errors pass.

**For the next person** (details in section 6; nothing here is half done):
1. Draw the fridge zone's copper (FR_24V, PGND_FR; G4 1.5 wide) and check that LED3's return reaches it (10 from Q8's source pads).
2. Route the short wires round U7: gate wire from R9 between C18's pads (1.8 free, 0.7 needed), V8_REG to pins 1, 6 and 8, GND past NT2 (1.55 free, 1.40 needed).
3. Subtract via holes and notches from the drain areas: 79, 56 and 60 mm2 are in hand. PGND_UV and the UV_12V foot have only 0.05 over 4.2.
4. Mount D4 flat: each mm higher adds nearly 2 nH.
5. FR_DRV_OUT is 136 long: have its inductance checked once in the simulation.
6. Tight against my own limits: U7's output to Q5's gate way out is 10.0 of 10, TP8 to R9 9.9 of 10.

Written 2026-12-18, changed the same day for rev 3.5 (26 resistors to 0805) and for the tight corners of the UV part. Numbers come from `area_budget.py` beside this file, which reads the real KiCad courtyards (about 10 seconds):

    KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
    $KP -I b6/design/area_budget.py --where --svg floorplan.svg

Board frame: mm, origin top left, x right, y down, seen from above. This is a proposal for the placement helper, **not a placement**.

## 1. Verdict

**It fits, but the right-hand side is tight.** Keep 150 x 100, the decided jack order, and **Y_OFF = 74**.

| | B.6 | B.5 |
|---|---|---|
| Parts and holes counted | 169 | 76 |
| Courtyards, each plug-in board counted whole | 7,632 mm2 = **50.9 %** | **42.5 %** |
| Plus the FET and U11 copper (3 x 645 + 600) | 9,865 mm2 = **65.8 %** | none needed |
| Plus the area blocked under B.5's amplifier | none | **71.0 %** |
| B.6 with low parts under the sound board | 8,923 mm2 = **59.5 %** | |

- With all axial resistors it was 56.1, 71.0 and 64.7 %. The plan below draws Q3, Q4 and Q5 larger than the 645 counted here: 196 mm2 more, which makes 67.1 % and, with low parts under the sound board, 60.8 %.
- In the trial packing every part, copper area and keep-out found a place with no overlap **and with all 32 nearness rules of section 6 on**, with **0.25 mm of extra room** between neighbouring courtyards. At 0.50 only Q7 is left over.
  The parts placed by hand do not get that extra room: some of their courtyards touch (Q5 and D4: 0.03).
- The old plan with the small resistors had 0.75 of extra room. The larger drain areas and the nearness rules used up the difference.
- **The UV and fridge side is the tightest place.** There is no room there for another function or for larger parts.
- **Wiring was not tested**, except the six wires named in section 6.

## 2. Where the area goes (courtyards, mm2)

| Group | Area | | Group | Area |
|---|---|---|---|---|
| UV (with XF2, C15–C17, D4) | 885 | | U6, J10, J9 | 433 |
| SETUP, regulators, VIN sense | 815 | | Hole rings | 392 |
| Five jacks | 729 | | Ring driver | 355 |
| Fridge | 615 | | Q3, Q4, Q5, U11 (on their own copper) | 301 |
| Top-edge connectors | 580 | | Sound board sockets | 218 |
| Buttons, DIP switch | 529 | | Sound board parts | 216 |
| Mega header solder joints | 507 | | Gate driver U7, net ties, R17–R20 | 113 |

**By halves:** left of x 86 (over the Mega) 57 %, right of it 63 %.

**Jack order.** With the fridge jacks between J1 and J2, the wiring would be easier, but the left half rises to 66 % and the trial left J9, R3, R4 and R5 over. (That plan did not get the careful UV drawing of section 6, so this is not proof.) So the decided order stays: **J1, J2, J7, J3, J12**.

## 3. The two long edges

**Bottom, plug faces on y = 100.** The five courtyards need 54.8 of the 135 between the rings of H3 and H4: plenty.

| Jack | x | To the next |
|---|---|---|
| J1 SETUP IN | 24 | 69 |
| J2 UV IN | 93 | 19 |
| J7 UV OUT | 112 | 14 |
| J3 FRIDGE IN | 126 | 12 |
| J12 FRIDGE OUT | 138 | |

- Plugs side by side: 14 leaves room for two bodies 13 across; 12 for two of 11 (what B.5 allowed). The kit's round plug is about 8.3 **(estimate)**. The three adapters' plug bodies are **NOT CONFIRMED: measure them**.
- The metal cases of J2, J7 and J3 carry different nets. They are 9 and 4 apart here: they must never touch.

**Top, open faces on y = 0.** J8, J4, J5, J6, J11 need 61.3 of 135. Courtyards start at x 8.5, 17.5, 35.5, 49.75 and 64.0, and end at 73.4.
J11 (speaker) also needs an edge for its plug, and this one is nearest the sound board's speaker terminals.

## 4. Fixed points at Y_OFF = 74

| Item | Board x, y | | Item | Board x, y |
|---|---|---|---|---|
| J13 first pin (SCL) | 6.30, 23.20 | | H1, H2 | 4, 4; 146, 4 |
| J14 first pin (D7) | 33.22, 23.20 | | H3, H4 | 4, 96; 146, 96 |
| J15 first pin (D14) | 56.08, 23.20 | | H9 | 53.54, 66.38 |
| J16 first pin (NC) | 15.44, 71.46 | | H10 | 53.54, 38.44 |
| J17 first pin (A0) | 38.30, 71.46 | | H11 (bare) | 77.67, 23.20 |
| J18 first pin (A8) | 61.16, 71.46 | | H12 | 84.02, 71.46 |
| J19 first pin (5V) | 81.48, 23.20 | | U2 Vin | 8.62, 32.30 |
| H5, H6 | 3.16, 33.19; 49.64, 33.19 | | H7, H8 | 3.16, 51.73; 49.64, 51.73 |

Why 74: at 73.5 H11's ring runs into Q3's copper, and at 73 U4 no longer fits above J13–J15. 74, 74.5 and 75 to 79 all pack; 74 keeps U11's copper closest to a square. Below 62.1 the top connectors run into J13–J15; above 79 H12's ring runs into U11's copper.

Why the sound board sits there: 1.0 inside the left edge, as in B.5, so a USB plug reaches it. Its top row at Mega y 41.7 keeps 6.5 between H6 and H10 and keeps the Vin lead off ICSP1.

**Under the sound board** (x 1.0–51.8, y 31.0–53.9; underside 11.04 up):
- Parts up to **7 mm** high; only **4 mm** at its USB end (x 0–7.6, y 38.4–46.5), where its battery connector hangs down (height NOT CONFIRMED).
- Good for D9–D15, R27–R30, C9, C27 and JP1 (2.8 at most). **Never** SW1–SW4, LEDs or test points: they must be reached or seen.

## 5. What stands on the Mega under our board

Positions: Arduino's own board file. ELEGOO's copy may differ: **measure one**. Gap between the boards: 11.04. Longest lead left by a part that is not clipped: 2.3 (SW2).

| On the Mega | Board x, y | Height |
|---|---|---|
| Header sockets | under J13–J19 | 8.5 |
| **ICSP, 2x3 pins** | 52.40, 46.06 | about 8.5 (2.54 + 6.0; NOT CONFIRMED) |
| **ICSP1, 2x3 pins** | 5.79, 27.77 | same |
| Reset button | 61.67, 46.06 | NOT CONFIRMED, take 5 |
| Two electrolytics | 5.9, 64.9 and 13.0, 64.9 | NOT CONFIRMED, take 6 |
| 16 MHz crystal; resonator | 5.9, 48.0; 25.9, 59.4 | NOT CONFIRMED, take 4 |
| ATmega2560; ATmega16U2; LEDs | 38.3, 45.7; 7.4, 39.2; x 63.7 and 15.4 | about 1 |
| USB-B; DC jack | end at x -3.0 and x -1.1 | about 11, **outside our board** |

- **Only the two ICSP headers can be touched:** 2.5 is left above their pins.
- **Keep-outs, no through-hole leads and no bottom parts** (1.5 round the plastic): **x 48.4–56.4, y 40.8–51.4** and **x 0.5–11.1, y 23.7–31.8**. KiCad's template has only the first; the second is from Arduino's file.
  SMD parts on top are fine. The trial respects both. J13's row and U2's Vin lead pass just outside the second one.
- The screw heads under H5 and H8 reach into these zones, 0.6 or more beside the nearest pin (H8 is the close one): heads at most 5 across and 2 high.
- Everywhere else over the Mega: clip leads to 2.0 or less. That leaves over 3 above everything but the headers.

## 6. Proposed floorplan

| Zone | x | y | What |
|---|---|---|---|
| Top edge | 8–74 | 0–10 | J8, J4, J5, J6, J11 |
| Signals | 0.5–80 | 10–22 | U4 and its resistors, SW1, SW3, SW4, button parts |
| Sound | 0.5–52 | 24–54 | U2; its low parts underneath |
| Middle | 52–80 | 24–70 | U6, J10 (by the speaker terminals), J9, SW2 |
| SETUP | 0.5–58 | 54–70 | U3, U5, C4, C6, F1, D1, U8, D7 |
| SETUP | 0.5–62 | 72.8–99.5 | U11 copper (0.5–46, 72.75–85.9), J1, Q1, Q2, C8, C34 |
| Driver inputs | 62–86.5 | 73–99.5 | R17–R20 |
| UV | 77.5–149.5 | 0.5–100 | see below; U7, C24, C25, NT1, NT2 stand inside it, next to Q5 |
| Fridge | 125.25–149.5 | 47.5–100 | all fridge parts, J3, J12 |

**The UV part is a ring.** Gate G1 wants at least 4.2 on **both** layers, so nothing can cross the UV current. The plus side goes round the outside; the minus side comes back inside.

| Copper | Rectangles (x0, y0)–(x1, y1) | Size |
|---|---|---|
| UV_IN, J2 centre to XF2 | (90, 82.75)–(95, 86) | 5.0 wide |
| XF2, upright | (87.75, 62.25)–(95.25, 82.75) | pad 1 at the bottom |
| UV_IN_F, XF2 to Q3 | (87.5, 31.5)–(93.5, 62.25) | 6.0 wide |
| **UV_IN_F, Q3's area** | (77.5, 0.5)–(104.25, 21) and (87.5, 21)–(104.25, 31.5) | **724 mm2** |
| SRC_UV, Q3 to Q4 along the top | (106.75, 0.5)–(140.75, 6) | 5.5 wide |
| **UV_12V, Q4's area** | (134.5, 8)–(149.5, 47.5) and (120, 40)–(134.5, 47.5) | **701 mm2** |
| UV_12V, down to J7's centre | (120, 47.5)–(125.25, 86) and (110.25, 81.75)–(120, 86) | 5.25 and 4.25 wide |
| **UV_SW, Q5's area** | (102.5, 44)–(119.75, 50.5), (101.75, 50.5)–(119.75, 81.5), (101.75, 81.5)–(109.5, 86) | **705 mm2** |
| PGND_UV, Q5 to J2's sleeve | (97.25, 44)–(101.5, 86) | 4.25 wide |

Copper on one layer only, for the switching loop and the capacitors' ripple (not for the 13.5 A):

| Copper | Layer | Rectangles |
|---|---|---|
| UV_SW, Q5's drain to D4's anode | top | (105.5, 39.5)–(109.5, 44) |
| UV_12V, D4's cathode back to C18 | bottom | (102.6, 38.4)–(120, 43.75) |
| UV_12V, under D4; at C18's pad | top | (109.75, 38.2)–(120, 43.75); (102.9, 41)–(105.25, 43.75) |
| UV_12V, to C15 and C16; to C17 | top | (108.5, 32.5)–(134.5, 38.2), (120, 38.2)–(134.5, 40); (129, 17)–(134.5, 20) |
| PGND_UV, at C18 | both | (97.25, 40.65)–(101.1, 44) |
| PGND_UV, to C15–C17 and U9's parts | bottom | (97.25, 38.15)–(102.4, 40.65), (97.25, 31.75)–(134.25, 38.15), (104.5, 6.5)–(134.25, 31.75) |

- **These are outlines.** Each drain area has 56 to 79 mm2 over the 645 for via holes, gate notches and foreign wires; the UV_SW neck is not counted in the 705. PGND_UV and the UV_12V foot are only 0.05 over the 4.2. Measure again after placement.
- **Everything on PGND_UV or the UV gates must stand inside the ring**: U9, D2, C11, C13–C18, R7, R9, R10, R39, LED2 and the parts between them. To the right of Q4 or of the UV_12V strip their return cannot reach them. That is why Q4's copper sits at the far right: it makes the inside big enough.
- **How Q3, Q4 and Q5 must be turned.** A chip cannot be mirrored, so the side its gate comes out on is forced. KiCad counts angles anticlockwise.

| | Centre | KiCad angle | Drain points | Gate pad lands at | Way out for the gate wire |
|---|---|---|---|---|---|
| Q3 | 104.5, 3.6 | 180 | left | 107.25, 1.70, by the board edge | **under the chip**, down to y 6.7 |
| Q4 | 137.6, 8.5 | 270 | down | 135.69, 5.75 | straight left, into the ring |
| Q5 | 103.75, 47.25 | 0 | right | 101.00, 49.16, on the far side from U7 | **under the chip**, up to y 44.2, then between C18's pads to R9 |

  Under Q3 and Q5 the gap between the source pads and the drain pad is 0.97: one 0.3 wire fits on the top layer with 0.33 either side. The current is inside the chip there, so no power copper is cut. I found no other way out that keeps 4.2 on both layers.
  Q5 is then over 30 from the jack pads (the rule is 15).
- UV_SW stays about 50 from the sound board, at least 28 from J10, and 16 from J19.

**Parts placed by hand** (footprint origin; KiCad angle). They are a proposal that passes the checks, not the only answer:

| Part | x, y | Angle | | Part | x, y | Angle |
|---|---|---|---|---|---|---|
| C18 | 102, 42.4 | 180 | | U7 | 97.6, 35 | 0 |
| D4 | 123, 41.25 | 180 | | C25 | 102.5, 34.2 | 90 |
| R9 | 103.85, 38.9 | 270 | | C24 | 104.75, 34.15 | 90 |
| R10 | 107.08, 36.25 | 90 | | NT1 | 99.4, 39.15 | 180 |
| D2 | 95.35, 52 | 0 | | NT2 | 94.7, 41.2 | 90 |
| C11 | 95.37, 57.5 | 0 | | XF2 | 89.8, 79.25 | 90 |
| C15 | 114.8, 34.1 | 90 | | U9 | 109, 11.5 | 0 |
| C16 | 127.94, 34.1 | 90 | | TP11 | 112, 62 | 0 |
| C17 | 130.4, 18.4 | 180 | | TP6 | 130, 44 | 0 |
| TP8 | 106.1, 30.2 | 0 | | | | |

- **The switching loop, Q5's drain → D4 → C18 → Q5's source, comes to about 14.7 nH.** decisions.md section 4.7 assumes 20 for the drain overshoot.
  This is an estimate from the pad positions: thin parallel conductors that share the current as a fast edge does, with D4 flat on the board (axis 3 up). The same routine gives textbook values for wire rectangles within 4 % and for flat strip pairs within about 10 % (20 % for the widest one tried).
  **D4 must lie flat:** each mm higher adds nearly 2 nH, and at 6 up the loop is at 20. With the UV_12V and PGND_UV copper on one layer only it is 16.9.
- C18's minus pad is 3.0 from Q5's nearest source pad. D4's anode hole leaves 1.75 of the bottom UV_12V copper beside it; keep that free of other holes.
- D2 and C11 stand between UV_IN_F and PGND_UV, just above XF2, across the wire strip. GND (1.0 wide) passes between their pads on top, where 1.8 is free; the other five wires pass below, on the bottom layer (3.75 free, 3.25 needed). Past NT2 GND has 1.55 on top and needs 1.40.

**The 32 nearness rules** are in the script (`PLAN['A']['rules']`), pad centre to pad centre. The 5 mm limit is the placement brief's rule for bypass parts, used here for every close part; **all other limits are my own choice.** The table leaves out the LED parts and Q8. TP8 is 9.9 from R9, of 10.

| Parts | Near to | Limit | Reached |
|---|---|---|---|
| C24, C25; NT1, NT2 (GND) | U7 pin 6; U7 pin 3 | 5 | 4.7, 2.5; 4.2, 3.6 |
| U7's UV output; R9; R10 | Q5's gate way out; the same; R9 | 10; 5; 5 | 10.0; 4.7; 4.2 |
| C18 | Q5's source | 5 | 3.0 |
| D2, C11 | UV_IN_F and PGND_UV copper, XF2's side of Q3 | 0.5 | 0.0, 0.4 |
| U9's gate pin; D17 | Q3's gate way out; U9 pin 6 | 10 | 6.4; 3.2 |
| C12; C13, R6, R7 | U9 pins 4 and 5; pin 7 | 5 | 1.9; 2.0–3.2 |
| R8; C14; R39 | D17; R8; C14 | 10; 5; 5 | 2.4; 2.1; 2.3 |
| R14, R15 | Q8's gate | 5 | 2.3, 3.3 |

- **R11 and R16 (axial) fit.** R11 is 1.4 from Q4's copper, LED2 stands 2.7 from it, and LED2's other leg goes into the PGND_UV copper inside the ring. R16 is 6.8 from C22's FR_24V pin, LED3 2.7 from R16, and LED3's other leg 10 from Q8's source pads with no UV copper between.
  The fridge zone's own copper (PGND_FR, FR_24V) is **not drawn**, so that last link is room, not proof.

**Six wires have to get into the ring:** GND, V8_REG, UV_DRV, FR_DRV, FR_DRV_OUT, PGND_FR. No others do.
- **All six go under XF2, between its two clips** (y 67.3–77.7, both layers). There the current is in the fuse, so no UV copper is cut. Then up the strip x 94.7–97.25 beside the upper clip: 2.55 wide. **Keep that strip free.**
  It takes three wires per layer, at most 2.4 with 0.2 gaps on both sides of each (B.5's rule file): top GND 1.0, V8_REG 0.25, UV_DRV 0.2; bottom PGND_FR 1.0, FR_DRV_OUT 0.4, FR_DRV 0.2. Above XF2, V8_REG and UV_DRV change to the bottom layer to pass D2 and C11.
- FR_DRV_OUT and PGND_FR go on to the fridge side: down at x 84–87, then right **along the bottom edge under J2 and J7, on the bottom layer**. PGND_FR at y 98.95 (1.0 wide), FR_DRV_OUT at y 96.75, stepping up to 95.75 at each peg hole (0.4 wide).
  I measured this route: at least 0.35 to every pad and peg hole, 0.36 between the two wires, 0.55 to the board edge, 0.30 to the PGND_UV fill.
- **Decided: gate G4 (1.5 mm) covers the fridge current loop only**, J3 → Q6/Q7 → J12 → Q8 → J3's sleeve. The link from PGND_FR to NT2 carries no fridge current in normal use and follows NT2's own rule: **at least 1.0 mm** (2 A, decisions.md section 11, "Row 31"). It is drawn 1.0 here. Past the two peg holes 1.15 is the most that fits.
- PGND_FR comes up to the top layer in the 1.9 gap between J7 and J3 and ends on J3's sleeve lug. FR_DRV_OUT stays below and comes up between J3 and J12.
- Use no top copper under J2 and J7: whether their metal cases touch the board is not known.
- **FR_DRV_OUT is about 136 long**, from U7 pin 5 to R14 at Q8 (155 in the old plan): 30 inside the ring, 101 under XF2 and the jacks, 4 at Q8.
  Keep it beside PGND_FR all the way. A shorter way down between PGND_UV and UV_SW exists (about 105), but there its return runs far away, so the gate loop would be larger. I found no length or inductance for this wire in decisions.md or in the simulation's notes: worth one check.

## 7. How this was checked

- Two separate overlap tests: a 0.25 mm map, and exact outlines, pair by pair (186 outlines: no overlap).
- The script follows the UV current from J2 to J7 and back, checks every width against 4.2, every area against 645 or 600 and the gaps between nets, and floods outward from PGND_UV to see that no UV part is cut off.
- New: the pads of every part placed by hand against all foreign copper, every one-layer plate joined to its net, room for the six wires beside XF2, D2, C11 and NT2, the 32 nearness rules, and the loop against 20 nH.
- The hand-placed pads, taken from the table above, agree with KiCad's own placement to 0.001 mm.
- Twenty-one planted errors, each caught for the reason it was planted: copper too small, path too narrow, path broken, two jacks overlapping, sound board 2 mm too low, a standoff ring at H11, a 140 mm board, C17 outside the ring, Q5, C18 and D4 each turned round, two nets touching, C18 0.15 from UV_SW, C18 or C25 too far away, the loop too large with C18's rule switched off, a rule that cannot be kept, a loose plate, XF2 0.5 or NT2 0.2 too far right, a GND wire too wide. The clean copy passes.
- The MSI helper reported 55 % for the parts and about 72 % with copper (its files were not seen). My nearest figures, with all resistors axial, were 56.1 % and 71.0 %.
- Changed after a first run, old plan: the trial first put SW1–SW4 under the sound board, Q5's copper across J7's centre pin, U7 outside the ring, and the UV guard's small parts to the right of Q4. These are now rules in the script.
- Changed after a first run, this plan: C18 moved 0.1 (it was 0.15 from UV_SW copper; 0.2 is the rule), U9, R10 and TP8 placed by hand, NT2 moved 0.15 and TP6 moved off the narrow UV_12V strip, C15 and C16 moved 0.05, the ruled parts packed in another order.
  The loop estimate went from 17.5 to 13.8 when the UV_12V copper under D4 was counted on both layers, as drawn, and to 14.7 with the hole at D4's anode. **No limit and no nearness rule was relaxed.** (For a while TP8 was measured from R10 instead of R9; that was looser, and it is back to R9.)
- The gate wires' ways out and the six-wire route under the jacks were worked out by hand from pad positions; the script only checks the gap under Q3 and Q5 and the room in the strip.
- Not checked: all other wiring (also the short wires between U7, its capacitors and the net ties), the fridge zone's copper, nearness of parts outside the UV and gate circuits (such as C26 at U4 or C19 and C20 at U10), the ground plane, heat, the loops of C15–C17, the case.
