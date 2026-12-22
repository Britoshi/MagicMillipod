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
FR_DRV_OUT routes only with UV_IN_SHAVE=90.95 (shave UV_IN west edge 1.4 mm), DRV_TRIM=1, DRV_REROUTE=1; 139.9 mm 0.4 wide 2 vias (in make_power.py env switches; not yet default)
Brief I progress: DRV_TRIM must be local (TRIM_LOCAL=1, passes G1); UV_IN shave 90.95 + UV_INF shave 92.0; PLAN_S env = new plan (GND link west of pin 4, stubs+vias in slot under pins 4/5). Work in make_power.py; _history/pre_I has originals.
## Brief I (2026-12-21): NOT FINISHED. Default board unchanged (no U7 wire drawn): --power 0 FAIL (W.GND passes), drc_check 0 unexplained, parity 0, reach 0 cut off, placement only 7e/9a. Originals in _history/pre_I/.
New env switches in make_power.py (all default off): UV_IN_SHAVE=90.95 (UV_IN plate west edge x 89.55 to 90.95, both layers), UV_INF_SHAVE=92.0 (UV_IN_F stripe east edge 93.5 to 92.0), DRV_TRIM=1 TRIM_LOCAL=1 (bottom copper of PGND_UV x 90.2-95.8 and UV_SW x 109.8-115.3 cut to y 95.35 only at the peg holes; whole-length DRV_TRIM drops G1 PGND_UV to 3.74 and FAILS), PLAN_S=1 (GND link U7.3 to NT1.2 round the west of pin 4, FR_DRV_OUT and FR_DRV stubs + vias in the slot y 37.2-38.15 under pins 4/5, C24/C25 grounds by router), PLAN_LANE=1, GND_NECK=80,77.6,90,77.6 (switches the router's W.GND box off). Run: PLAN_S=1 UV_INF_SHAVE=92.0 UV_IN_SHAVE=90.95 DRV_TRIM=1 TRIM_LOCAL=1 GND_NECK=80,77.6,90,77.6 [PLAN_LANE=1] $KPY make_power.py
Results: FR_DRV_OUT alone routes (0.3 or 0.4 wide, 132 to 140 mm, 1-2 vias) and --power then has 0 FAIL. Any two of FR_DRV_OUT, FR_DRV, UV_DRV route; the third and V8_REG do not (see BOARD_NOTES.md section 4, Brief I).
## Brief J DONE (2026-12-21): all four U7 wires drawn by default, on the brief's lanes. Differs from the brief: UV_IN west edge not shaved (FR_DRV_OUT passes west of J2's lugs), GND zone edge not pulled. Originals in _history/pre_J/.
Wires: UV_DRV (0.25, 2 vias, 70.6 mm), FR_DRV (0.25, 4 vias, 67.4 mm), FR_DRV_OUT (0.3, 4 vias, 126.5 mm), V8_REG (0.25, 1 via, 108.5 mm). Added and checked together, not one at a time.
--power 0 FAIL (1129 checks, 14 not confirmed). W.GND U7.GND-J1.sleeve 0.78 (needs 0.78). G1 PGND_UV 4.21 F / 4.24 B; UV_IN_F 5.19 F (was 5.99, the GND link at x 93.4 cuts it) / 4.49 B; UV_IN 5.94.
drc_check: 0 unexplained, parity 0, unconnected 209 -> 198. All env switches in make_power.py removed; drv_router.py no longer called. BOARD_NOTES.md sections 1 to 4 updated.
Open, older than brief J: UV_GATE wire stops 0.12 mm short of R9 pad 2.
## Brief J CHECKED by the main agent (2026-12-21): four U7 wires drawn by default; UV_GATE gap closed.
Rerun from scratch, no env switches: --power PASS 1129 checks 0 FAIL (G1 36/36, G5 9/9, W 34 pass, 14 not confirmed = signal-stage power nets); --unrouted PASS 983; drc_check PASSED (48, all explained; the 11 new ones are the rerouted PGND_FR link's segments under the existing track_width reason); parity 0; unconnected 209 -> 197; reach 0 cut off. UV_GATE's wire to R9 pad 2 ended 0.12 short: now ends on the pad (only R10.1 to TP8 left, signal stage). Left for the signal stage: V8_REG D7.2 to R42.1 and U11 to D7.
Brief K (make_signals.py + sig_router.c): stage 1 (current nets) draws all 15; attempts 1-3 of signal routing did not converge (U9 corner pocket).
Attempt 4 running: better negotiation + hard legalize pass; PLATE= switch (off by default) tests signal vias through bottom PGND_UV.
Stages 1-3 drawn and saved: all nets except SRC_UV U9.8 and UV_IN_F U9.5 (pocket shut by make_power's GATE_UV wire). Grid 0.05 mm (0.1 missed header pad gaps).
Next: GND stage (pads cut off the fill), checks, pictures, BOARD_NOTES section 5.
Signals converge (0 overlaps). GND stage added: restart with GND_FIRST when signals wall off a GND pad. Now checking G3 (U11 tab area), thermals, DRC.
First full result: 2 left (U9.8, U9.5), GND one piece; open: G7 (a GND wire bridges sound ground), 2 VIN_PROT via groups, 5 starved thermals. Fixing.
GND restart-with-cut-pads oscillated; now every GND pad is a connection in the negotiation (fill is extra).
Now 4 left (U9.8, U9.5 pocket; VOL_UP, RING1_DATA not converged at 60 its), --power 0 FAIL. Raising ITERS.
Cleaned make_signals.py; now the clean end-to-end run from build/power.kicad_pcb.
Pictures + BOARD_NOTES section 5 next.
## Brief K ENDED (2026-12-21): signals drawn by make_signals.py; NOT complete: U9.8 and U9.5 left (walled by make_power's GATE_UV wire). --power 0 FAIL, drc_check PASSED, --routed 4 FAIL. See BOARD_NOTES.md section 5.
Brief L: U9 corner wired in make_power (all nets now route), SOT-23-8 pad-gap rule, GND cleanup; make_signals makes UUIDs from content so two full runs give a byte-identical board.
Brief L done: DRC 0 unconnected, --routed 0 FAIL, --power 0 FAIL (G1 unchanged), drc_check PASSED. See BOARD_NOTES.md section 5.
## Brief L CHECKED by the main agent (2026-12-21): two from-scratch runs (build.sh, make_power, make_signals) in separate copies gave byte-identical boards, identical to the helper's. --power PASS 1150, 0 FAIL (G1 PGND_UV 4.21 F / 4.24 B, UV_12V 4.24 / 4.24); --routed PASS 1257, 0 FAIL; KiCad DRC 0 unconnected, parity 0, 155 warnings (141 track_width, 10 silk_overlap, 4 silk_over_copper); drc_check PASSED.
