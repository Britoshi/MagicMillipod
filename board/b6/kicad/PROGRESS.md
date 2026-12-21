# B.6 board and power: progress (agent G)
Step 0: copied B.5 scripts into b6/kicad/ (renamed to magicmillipod_b6.*), schematic_setup.json is B.5-only and must be rewritten (auto symbols per part, blocks by placement zone).
## Step 1 DONE (2026-12-19): schematic + unrouted board.
Done and checked: `sh build.sh` passes (ERC 0, netlist 496 pads match, 169 footprints at placement positions within 0.0001 mm, DRC parity 0, all DRC items explained in drc_explained.json); `check_board.py build/unrouted.kicad_pcb --unrouted` PASS (983 checks, 0 fail). Files: make_schematic.py (auto symbols X_<ref>, blocks by placement zone), make_board.py -> build/unrouted.kicad_pcb, sch_check.py, drc_check.py.
Next: make_power.py (reads build/unrouted.kicad_pcb, adds power copper + GND fill + silk, writes magicmillipod_b6.kicad_pcb); UV copper, G1, G2 first.
## Step 2 DONE (2026-12-19): UV copper. make_power.py (stage_uv) -> magicmillipod_b6.kicad_pcb; --power: G1, G2, G6 pass (see BOARD_NOTES later). 
Next: step 3 fridge + SETUP copper (U11 tab 600 mm2 = GND fill, G3; fridge loop 1.5 mm, G4), GND zone.
## Step 3 DONE (2026-12-19): fridge copper (G4 7 loop legs pass, widths 1.78-4.7 mm), GND fill both layers + stitching, U11 tab 1120 mm2 (G3), sound ground isolated (G7 pass). make_power.py stages: stage_uv, stage_fridge, stage_gnd.
Not yet: G5.link (PGND_UV Q5->NT1, PGND_FR Q8->NT2 links), the six wires, gate wires, C18/D4 loop, silk. Next = step 4 (wires).
## Step 4 DONE in part (2026-12-19): check_board --power 0 FAIL (G1-G7, G10 pass; W 14 not confirmed = unrouted signal nets); drc_check on the finished board passes (42 explained, parity 0).
Drawn: NT1 link, GND wire U7.3 -> GND fill (1.0, top), PGND_FR NT2.1 -> J3 sleeve (1.0, bottom, along the bottom edge), U7.7 -> R9 -> R10 and Q5 gate under the chip, Q3 gate under the chip to U9.6, Q4 gate stub, C24/C25 ground, C18/D4 vias.
NOT drawn: V8_REG, UV_DRV, FR_DRV, FR_DRV_OUT wires from U7 (corridor puzzle, see BOARD_NOTES). Next = step 5 silkscreen.
## Step 4b DRAFTED, NOT RUN (2026-12-19, cloud session without KiCad 10): PGND_FR link moved to Q8's source pins.
The open point from step 4: the 1.0 mm PGND_FR wire from NT2 pin 1 ended on J3's sleeve (124.5, 94.5); brief G item 3 wants it from Q8's own source pins.
`stage_wires()` now runs it along the bottom edge past J3 (y 98.95), up x 132.8 between J3's right lugs and FR_SW's bottom copper, and onto two vias at (134.4, 79.7) and (134.4, 80.5) inside the top PGND_FR copper that touches Q8's source pads. The two old end segments to J3's sleeve are gone, so the link meets PGND_FR only at Q8.
Hand-measured from placement.json and make_power.py's rectangles (no KiCad): 0.50 mm to FR_SW, 0.55 mm to J3's lugs (same net, kept apart on purpose), 0.55 mm to the board edge, vias 1.37 mm from D3 pad 1. drc_explained.json's track_width reason now says Q8 instead of J3.
magicmillipod_b6.kicad_pcb has NOT been regenerated: it still has the old wire. To check, from b6/kicad/ with KiCad 10's Python as KPY:
  sh build.sh && $KPY make_power.py
  $KPY ../tests/kicad/check_board.py magicmillipod_b6.kicad_pcb --power     (G5.link.width:PGND_FR must pass, G4 unchanged)
  kicad-cli pcb drc --format json --severity-all --refill-zones -o build/drc_final.json magicmillipod_b6.kicad_pcb && $KPY drc_check.py build/drc_final.json
Watch: the link now runs 11 mm beside FR_SW (the switched node) at 0.5 mm on the bottom layer; it carries no current, but say so if the simulation cares.
Step 5 silkscreen: the board file already holds all 18 placement labels, the 16 signal names at J4 J5 J6 J8 J10 J11, plus and minus at the five jacks and J9's DO NOT POPULATE (stage_silk ran). Not yet looked at in a render.
Still not drawn: V8_REG, UV_DRV, FR_DRV, FR_DRV_OUT at U7 (left for a session with KiCad: the corridor needs the real copper to judge).
## Step 4b RUN AND CHECKED (2026-12-21, Mac, KiCad 10.0.9): duet's PGND_FR link to Q8 works.
build.sh passes; make_power.py ran; check_board --power PASS, 1129 checks, 0 FAIL (G4 18/18, G5 9/9 with the new link), 14 not confirmed = signal wires not drawn yet; --unrouted PASS 983; reach.py: 0 of 99 nets cut off.
DRC: 43 unexplained, all silkscreen (40 silk_overlap, 17 silk_over_copper, of which 14 explained): labels from stage_silk run over connector outlines, pads and the sound board's pin names. They were already there before duet's change. Next = fix the labels, then the four wires at U7, then BOARD_NOTES.md.
## Brief H part 1 DONE (2026-12-21, KiCad 10.0.9): printed labels. stage_silk() in make_power.py now reads the board's own silk lines, silk texts, pads and bodies (build_obstacles) and puts every label at the nearest free spot (1.0 to 0.8 mm, one to three lines, flat or upright, never nearer another named part than its own).
drc_check: 0 unexplained (silk_overlap 10 and silk_over_copper 4 left, all the sound board's own pin names over D9 D11 R33 D6 C15/D4, already explained). The jacks' footprints already print + and -, so our duplicates are gone. All 18 labels and 16 pin names placed.
Part 1 addendum: a name now may stand inside its own part's body only for J4 J5 J6 J8 J11 and U2 (INSIDE_OK); jacks, XF2, SW2 stand over the board and would cover the ink, so J1 J2 J3 J7 J12 XF2 SW2 labels sit just outside the body (checked in a render). drc_check still 0 unexplained.
## Brief H part 2 DONE as far as it can go (2026-12-21): none of the four U7 wires is drawn, each one stuck (BOARD_NOTES.md section 4).
FR_DRV_OUT: pin 5's pocket is walled by the hand-drawn GND link, UV_DRV_OUT wire and NT1, and the bottom copper of J2/J7 stops at y 96.1 above the peg holes (trimmed to 95.35 and the walls redrawn it routes: 134.8 mm, 0.4 wide). V8_REG: C24/C25 ground wire and GND link separate pin 1 from pins 6, 8. UV_DRV and FR_DRV route (2 vias each) but drop gate W.GND:U7.GND-J1.sleeve to 0.61 / 0.53 mm (needs 0.78), so they are not drawn.
New in make_power.py: stage_drv (grid router drv_router.py; draws nothing unless DRV_WIRES / DRV_REROUTE / DRV_TRIM env vars are set). Board unchanged by it: --power 0 FAIL, drc_check 0 unexplained, reach 0 cut off.
## Brief H part 3 DONE (2026-12-21): BOARD_NOTES.md written (scripts and order, measured G1 to G7 and G10, what signal wiring must watch, the four stuck wires).
