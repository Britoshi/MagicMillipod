# B.6 placement notes, version 3 (placement.py; 150 x 100 mm, Y_OFF 74, runs in about 3 min)

Versions 1 and 2 are in `_history/placement_v1/` and `placement_v2/`. Version 2 = version 1 with brief E's seven fixes and the independent checker's findings. **Version 3 = version 2 with brief F** (next section; sections 1-7 below describe version 2 and where they changed, they say so). All 169 parts are placed; F2 stands in XF2 (not_placed); J9 is placed (not fitted).
Start: AREA_BUDGET.md plan A (hand-placed UV parts, copper rectangles, nearness rules), plus the fridge zone, U11, C8, copper polygons and labels.

**Zones.** Top edge J8 J4 J5 J6 J11; sound board over the Mega's left half; SETUP bottom left (U11 on its copper); UV on the right as in plan A; fridge at the right (x 125.5-149, y 47.75-86); jacks J1 J2 J7 J3 J12 at x 24, 93, 112, 126, 138.

## Version 3 (brief F)

**Part 1, the package change** (decisions.md 17.5): D16, D17, D18 are 1N4148W in SOD-123 (KiCad `Diode_SMD:D_SOD-123`, pad 1 = K, 1.35 high, SMD); R16 is 10k in 1206 (`Resistor_SMD:R_1206_3216Metric`). Footprints, `pinmap.json`, `check_footprints.py` (exit 0), `drawings.py`, `parts_mechanical.md`, the test board's SMD list and the checker's height table are updated; the rebuilt test board passes `check_board.py --routed` with 0 failures. No limit or check changed.

**Part 2, the two fences** (self-check `F1` in `check()`, from `netlist.json`):
- Fridge fence x >= 125.5, y >= 47.75: every part on a fridge net stands wholly inside, except **J3: its courtyard is x 120.0-132.0, 5.55 mm outside** (does not fit, item 6 below). No other part stands inside it (the holes H4 aside). NT2 is outside at U7 as allowed.
- UV ring (the cells reachable from the PGND_UV strip without crossing UV copper, plus the UV copper): every part on a ring net stands inside; no other part does. U7, NT1, NT2, C24, C25 are the driver group at Q5, counted as ring residents. The packing refuses any spot that breaks either fence (`fence_ok`).
- **All 25 parts of the fridge zone are annealed together** (`optimise_fridge()`, 25 parts incl. D18 R40 R41 R13 TP7 TP9 R12 C33; 12 runs of 60 000 steps starting from the version-2 places; courtyard to courtyard 0.25 mm, the 0.5 / 0.6 mm body and pad gaps are checked afterwards by the checker: pass). At 0.5 mm spare no run found room (the 25 parts need 85 % of the zone); at 0.25 mm they fit. `HAND` holds the result and the router drew all seven nets at 1.5 mm (narrowest piece 1.5).
- D3 now stands 5.2 mm from F3 (centres; its FR_IN_F pad 4.5 mm from F3's pad) and 8.3 mm (pad to pad) from J3's sleeve pad, against 18.4 / 24.4 in version 2. Bypass pad to pad: C19 4.6 / 3.0, C20 2.1 / 2.1, **C21 3.4** (was 6.1; U10's OV pin).
- Wire and crossings: `relocate()` moves each loose part to the legal spot that lowers the spanning-tree length plus 3 per crossing of the nets it touches. Ratsnest 3582 -> **3316 mm**, crossings 417 -> **332** (version 1: 3269 mm, 335). Crossings are at version 1's level; wire is 47 mm (1.4 %) above it (item 7 below).
- Picture: "Arduino Mega" is now two short lines left of the board edge; a self-check finds no leader line across another label button.

## The seven fixes of brief E (version 2; the fridge numbers in 1, 2 and 4 are replaced by the section above)

1. **D3 (fridge TVS) is in the fridge zone**, at (127.8, 63.4). Distances: to Q6's drain pad 8.3 mm, to F3's output pad 15.5 mm, to J3's centre pad 22.5 mm, to J3's sleeve 24.4 mm (version 1: about 30 mm, between J2 and J7).
   It is not touching F3: the zone has exactly one free slot that fits it (an exhaustive search of every position and turn, with the other 16 parts fixed, found two, this one and the same one turned 180 degrees).
2. **Order of the fridge zone.** `optimise_fridge()` in placement.py (simulated annealing, 17 parts: F3 D3 Q6 Q7 Q8 F4 D8 C22 C23 R14 R15 and the small parts with a nearness rule U10 C19 C20 C21 R16 LED3; 16 runs on a 0.25 mm grid, four turns;
   cost = length of every net's shortest tree + 25 per crossing between different nets + nearness penalties; overlaps with other parts or the UV copper forbidden). The result is stored in `HAND`. The real test is the router (fix 3): 1.5 mm copper for the whole path.
   Path, both ways, each net drawn without a crossing on the same layer: J3 centre > F3 > Q6/D3 > Q6 > Q7 > C22, D8 cathode > F4 > J12 centre; return J12 sleeve > Q8 drain, D8 anode > Q8 source > J3 sleeve.
3. **Fridge copper drawn** (`route_fridge()`, a grid router, 0.25 mm grid, 1.5 mm wide squares, 0.25 mm clear of every other net's pads and copper, both layers with via squares): FR_IN, FR_IN_F, SRC_FR, FR_24V, FR_OUT_P, FR_SW, PGND_FR.
   Narrowest drawn piece 1.5 mm. Run length (mm) / vias: PGND_FR 50 / 3, FR_OUT_P 26 / 1, SRC_FR 23 / 4, FR_SW 21 / 1, FR_24V 17 / 0, FR_IN_F 15 / 1, FR_IN 4 / 0. Pad bars over Q6, Q7, Q8 source/drain pad groups. PGND_FR touches no GND copper.
   The small parts (C19-C21 on FR_IN_F/PGND_FR, U10, TP7, R12, R13, R40, R41, C33) connect with thin traces (not drawn).
4. **Q8's gate corner.** R14 at (135.5, 85.0), pad FR_DRV_OUT 2.0 mm from the point where FR_DRV_OUT arrives (133.5, 86.0), R14 to Q8's gate pad 4.4 mm, R15 beside it. The straight line from the arrival point to R14 crosses none of the PGND_FR copper.
   The return link to NT2 leaves Q8's own source pads (the PGND_FR copper starts on them); the link itself is a WIRE (see "Does not fit", 3).
5. **VOL- (SW4) at x 70.4, VOL+ (SW3) at x 78.4, both y 26.4: 8.0 mm between centres, side by side, nothing between them** (that strip is reserved). Staff button SW1: 58.3 mm from VOL-, 66.1 mm from VOL+ (centres).
6. **F4**: body 2.2 mm from the right edge (was 0.6).
7. **Labels** now go beside buttons, fuses and the DIP switch (a thin dashed line points to the part); only connectors and the sound board carry their name on them. "SPEAKER WIRE FROM SOUND BOARD" replaces "SPK FROM BOARD". Labels are checked not to cover any body or pad of another part.

## Also fixed (independent checker, `check_placement.py`)

- UV copper now reaches its pads: UV_IN 89.55-95.5 x 77.75-89.5 (XF2 to J2's centre pad, 5.95 wide), UV_IN_F down to y 66.0 (XF2's far pins), PGND_UV strip down to y 96.1 and a plate to J2's sleeve pad, UV_12V stub to J7's centre pad,
  UV_SW plates to J7's pads and sleeve (4.5 and 4.2 wide); PGND_UV top plate x 95.0-97.25, y 44.5-53.5 (the width beside Q5's gate pad). 0.25 mm between PGND_UV and UV_12V everywhere (was 0.20).
- Areas are listed from the polygons (exact area minus the sampled cut-outs); copper outlines are listed once; the 12 mounting holes are in `parts` only.
- C16 moved 0.56 mm right and C17 0.7 mm up: C15-C16-C17 bodies at least 0.5 mm apart at the maker's largest size (13 mm cans).

## Rules, measured (check() in placement.py prints all of them)

- 3 Drain copper after pads and 0.25 clearance: Q3 724, Q4 701, Q5 705 mm2 on both layers; U11 602 mm2 top (bottom not drawn).
- 4 UV path: 0 problems in area_budget.py's checks; checker widths 4a 5.95, 4b 5.95, 4c 4.50, 4d 4.24, 4e and 4f at least 4.2 (both layers).
- 5 J2/J7 pads to Q3/Q4/Q5: 37.3 / 36.6 mm.
- 6 Switching loop about 14.7 nH (20 assumed); D4 must lie flat.
- 7 FR_DRV_OUT, U7 to R14: 60 mm straight (limit 230).
- 8 Bypass pad to pad, mm: C26 4.3, C27 3.0, C19 5.0 (FR_IN_F) / 3.3 (PGND_FR), C20 2.9 / 3.4, C21 3.4 (version 3), C1 2.2, C2 4.9, C3 2.3, C34 4.9, C35 4.0, C9 2.6, C23 5.0, C12 1.9, C13 2.0, C24 4.7, C25 2.5, C18 3.0.
  Over 5 mm and accepted: **C5 6.8** (U3 pin 1), **C7 8.1** (U5 pin 1), **C6 8.7** (U3 out), **C8 12.9** (sound board Vin; C9 is 2.6 mm from it). LED3 and R39 as in version 1 (R39 to C14 6.5 mm).
- 14 No courtyard overlap, no pad pair under 0.6 mm (other nets), no body pair under 0.5 mm, nothing inside the 7 mm rings of H1-H4. Bodies 1.0 mm from the edge except U2 (0.7, its USB overhang, by design) and U8 (0.99 by my own measure; the checker reads 1.00).
- 3/11 No through-hole part touches either ICSP keep-out. 34 through-hole parts over the Mega are in `clip_leads`.
- 10 Under the sound board only low parts; nothing under the battery end.

## Does not fit / not met (smallest change)

1. **7e, PGND_FR as drawn copper from Q8's source pads to NT2 pad 1.** Impossible in copper: the fridge zone is fenced in by UV copper on both layers (the UV_12V strip at x 120-125 and Q4's area above), NT2 sits inside the UV ring.
   The link is one of the six wires to U7 (the GND channel x 93.75-95). Smallest change: accept the wire, or let the checker treat the wire as the link.
2. **9a, D2 and C11 (UV guard) stand nearer U10 than their own U9** (43 / 40 mm against 43 / 48 mm). Both are fixed by the floorplan (U9 top right, J2 bottom). Fix: move D2 and C11 up to U9 (about 40 mm), which breaks the guard-near-its-jack reading, or accept.
3. C8 at 12.9 mm from the Vin pin (strip above the sound board is 0.3 mm too narrow); accepted by the owner.
4. (version 2's "fridge zone is full" is closed: D18, R40, R41, R13, TP9 are inside in version 3.)
5. 14 (own check) U8 0.99 mm from the edge.
6. **J3 cannot stand wholly inside the fridge fence** (brief F fence rule): its courtyard is x 120.0-132.0, 5.55 mm left of x 125.5. Moving it right needs 22.1 mm of the bottom edge for J3 (12.0) + J12 (6.9) + the plug gap (3.2), and H4's 7 mm ring leaves only 14 mm (x 125.5-139.5). Smallest change: let the fence start at x 120 below y 86 (no UV copper is there: UV_12V's strip ends at y 86), or give up the 7 mm ring at H4.
7. **Wire length 3316 mm against version 1's 3269 (+47)**: crossings are met (332 against 335). The rest comes from version 1's other floorplan (SW2, J10, SW3/SW4 and the Mega-header parts stood 30-60 mm from where plan A puts them); the local moves are exhausted (6 passes of `improve()` and 4 of `relocate()` end at 3316-3330). Smallest change: free SW2/J10/SW3/SW4 from their plan-A zones.

## Routing, worst two spots
(1) The fridge zone: 25 parts and seven 1.5 mm nets in 23.5 x 38 mm (85 % of the area at 0.5 mm spacing); C19-C21 and U10's traces have no copper drawn. (2) The strip x 93.75-97.25 beside XF2: six wires, three per layer. Also the 6.63 mm channel between the J13-J15 courtyards and the sound board.
Ratsnest (GND left out): 3316 mm over 98 nets (version 1: 3269, version 2: 3582); straight-line crossings 332 (version 1: 335, version 2: 417; not a routing result).

## Not checked
Real ELEGOO positions, heights marked NOT CONFIRMED, plug clearances, UV_SW distance to the sound board (G8), NT1/NT2 path, wire lengths, vias' own clearance (the router squares are 1.5 mm), bottom-layer copper under U11, label widths in the picture are estimated.
