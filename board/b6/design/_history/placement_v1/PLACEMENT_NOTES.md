# B.6 placement notes (placement.py; 150 x 100 mm, Y_OFF 74, runs in about 25 s)

Start: AREA_BUDGET.md plan A (hand-placed UV parts, copper rectangles, 32 nearness rules). On top of it: more rules, fridge zone, U11, C8, copper polygons, labels. All 169 parts are placed; F2 stands in XF2 (not_placed). J9 is placed (not fitted).

**Zones.** Top edge J8 J4 J5 J6 J11; signals and ring driver below them; sound board over the Mega's left half with D-diodes, R27-R30, C9 under it; U6, J10, J9, SW2 right of it; SETUP bottom left (U11 on its 603 mm2 copper, tab on the copper, leads pointing right); UV on the right as in plan A; fridge at the right bottom; jacks J1 J2 J7 J3 J12 at x 24, 93, 112, 126, 138.

**Rules, measured (check() in placement.py prints all of them).**
- 3 Drain copper after pads and 0.25 clearance: Q3 726, Q4 701, Q5 705 mm2 on both layers; U11 603 mm2 top (bottom not drawn).
- 4 UV path, plates, six wires, pad clearances: 0 problems (area_budget.py's own checks, re-run on my plan).
- 5 J2/J7 pads to Q3/Q4/Q5: 37.3 / 36.6 mm (rule 15).
- 6 Switching loop about 14.7 nH (20 assumed); D4 must lie flat.
- 8 Bypass pad to pad: C26 3.0, C27 3.0, C19 3.5/4.1, C20 2.4/2.5, C21 3.7, C1 2.2, C2 4.9, C3 2.3, C34 4.9, C35 4.0, C9 2.6, C23 4.9, C12 1.9, C13 2.0, C24 4.7, C25 2.5, C18 3.0 mm. Over 5 mm: C5 6.8 (U3 pin 1), C7 8.1 (U5 pin 1), C6 8.7 (U3 out), C8 12.9 (sound board Vin).
- 14 No courtyard overlap, no pad pair under 0.6 mm (other nets), no body pair under 0.5 mm (F.Fab outlines), nothing inside the 7 mm rings of H1-H4. Bodies 1.0 from the edge: three exceptions below.
- 3/11 No through-hole part touches either ICSP keep-out. 35 through-hole parts over the Mega are listed in `clip_leads`.
- 10 Under the sound board only low parts (no SW, LED, TP; nothing under the battery end).

**Changes from the floorplan.** PGND_UV widened on top (x 96.05-97.25, y 47.5-50.5) for settled item 10 (4.2 mm beside Q5's gate pad, 2.55 left for the GND wire). Fridge zone hand-seeded: F3 upright left, Q6/Q7 above it, Q8 between the jacks, D8 horizontal over Q8 (anode over its drain), F4 along the bottom, C22 top right, R14/R15 in the corner by J3. Loose parts then moved to shorten signal wires (ratsnest 3269 mm without GND, 98 nets).

**Does not fit (smallest change).**
1. C8 (12.5 high) cannot be at the Vin pin: the strip above the sound board is 6.64 mm, its courtyard 6.9; it may not go under the board. It sits 12.9 mm away. Fix: sound board 0.6 mm lower, or the owner accepts a 12.9 mm lead.
2. D3 (fridge TVS) found no room in the fridge zone at 0.5 mm spacing: it stands between J2 and J7 at the bottom edge, about 30 mm from J3 (rule 9 not met). Fix: about 40 mm2 more fridge area (move F3 column or free part of the UV_12V strip), or 0.25 mm spacing there.
3. LED3 is 17.9 mm from R16 (my own 10 mm limit). R39 6.5 from C14 (limit 5, own).
4. Body to edge: F4 0.6, U2 0.7 (its USB overhang, by design), others 1.0 or more.
5. C5/C7/C6: U3/U5's caps are 6.8-8.7 mm away (my 5 mm limit is the brief's bypass rule; these are bulk caps).

**Fridge copper.** Only the PGND_FR stub at Q8's own source pins (1.5 wide, top) and a 1.5 wide bottom-layer corridor from it to J3's lug are drawn. FR_24V, FR_SW, FR_IN_F fills are NOT drawn; G4 (1.5 mm) is not measured.

**Routing, worst two spots.** (1) Q8's gate corner: FR_DRV_OUT arrives at x 133.5 from below and must reach R14 on the left, across the PGND_FR corridor; PGND_FR cannot go round on top (0.8 mm between R14/R15 and Q8). Fix to try: turn Q8 180 degrees and move R14/R15 to its right (F4 would have to move). (2) The strip x 94.7-97.25 beside XF2: six wires, three per layer. Also the 6.63 mm channel between the J13-J15 courtyards and the sound board (net count not measured). Straight-line crossings of the ratsnest: 335 (not a routing result).

**Not checked.** Real ELEGOO positions, heights marked NOT CONFIRMED, plug clearances at the five jacks, UV_SW distance to the sound board (G8), NT1/NT2 path, wire lengths, bottom-layer copper, the picture's label widths are estimated.
