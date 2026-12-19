# Brief G: board file, schematic and power copper, B.6

Placement version 3 is accepted and frozen (`b6/design/placement.json`, copy in `_history/placement_v3/`). Turn it into a KiCad 10 schematic and board, with all power copper finished and no signal wires yet.

## Start from B.5's scripts (read only, in ROOT/kicad/)

`build.sh`, `make_schematic.py`, `sch_check.py`, `make_board.py`, `drc_check.py`, `sexpr.py`, `mm_ids.py`, `board_setup.json`, `schematic_setup.json`, `NETCLASSES.md`, `magicmillipod.kicad_dru`. Copy what you need to `b6/kicad/` and adapt it.
The footprints, `pinmap.json` and the library in `b6/kicad/` are finished: don't change them.

## Deliver in `b6/kicad/`

1. `magicmillipod_b6.kicad_sch` and `.kicad_pcb` (same name), made by scripts from `netlist.json`, `pinmap.json` and `placement.json`; `build.sh` rebuilds everything. ERC clean, parity 0.
2. **Power copper on the board**, from `copper_areas`, refined so every gate in `STEP2_BRIEF.md` that concerns copper passes: G1–G7 and G10. UV nets on both layers, stitched with 0.3 mm vias; solid joins; via holes and gate
   notches must leave 645 mm2 at Q3, Q4 and Q5 and 600 mm2 at U11. The gate wires of Q3 and Q5 leave through the 0.97 mm gap under the chip: keep that gap free of fills.
3. The short, critical wires that belong to it, drawn now because their place is decided: the six wires to U7 (GND, V8_REG, UV_DRV, FR_DRV, FR_DRV_OUT, PGND_FR; AREA_BUDGET.md section 6), NT1 and NT2, U7 to R9 to Q5's gate,
   C24 and C25, PGND_FR from Q8's own source pins to NT2 (at least 1.0 mm), C18 and D4's loop, Q3 and Q4's gate way out.
4. GND: one fill on both layers outside the UV ring and the fridge corner, never touching PGND_UV or PGND_FR. The sound board's ground returns by its own trace to U5's ground pad (G7).
5. Silkscreen: the plain names from the placement picture on everything the owner touches; the **signal name at every wire position** of J4, J5, J6, J8, J10, J11; plus and minus marks at the power jacks; pin 1 and polarity marks.
   J9 marked "do not populate".
6. `BOARD_NOTES.md`, one page: what each script does, measured gate figures, what the signal router must watch.

## Check

- `b6/tests/kicad/README.md`, "What the board must provide": meet all of it, so the checker can judge the board (fills saved, loaded again, filled, saved).
- `check_board.py BOARD --unrouted` and `--power`: 0 FAIL. `drc_check.py`: nothing unexplained except the unrouted wires. Never change the checker or a limit; if you are sure it is wrong, say why.
- `b6/tests/placement/reach.py` shows each net still has a way out; after your copper is in, no net may be walled off.

Placement may move by up to 0.5 mm for a reason you name (change `placement.py`'s output through an `overrides` list in your script, not by editing the frozen file); the placement checker must still pass on the moved version.
