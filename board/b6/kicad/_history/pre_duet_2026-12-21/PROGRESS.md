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
