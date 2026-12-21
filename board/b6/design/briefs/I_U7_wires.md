# Brief I: draw the four blocked wires at U7 (gate driver)

Read section 4 of `b6/kicad/BOARD_NOTES.md` first. It says why each wire is stuck, and the test routes the last helper found. `drv_router.py` and the `DRV_*` switches in `make_power.py` are its tools. Use them, or draw the wires by hand: your choice.

## The four wires
- V8_REG: U7 pins 1, 6 and 8, C24 and C25, joined to U11/C34.
- UV_DRV: U7 pin 2 to R17.2 and R18.1.
- FR_DRV: U7 pin 4 to R19.2 and R20.1.
- FR_DRV_OUT: U7 pin 5 to R14. At most 230 mm and at least 0.3 mm wide (0.4 if it fits).

## What you may change (the last helper was not allowed to; you are)
1. **Redraw any wire in `stage_wires()` around U7**: the U7.3 GND link, the C24/C25 ground wire and the UV_DRV_OUT wire. Each must still meet the width its gate measures. Where a 2 A wire changes layer, use enough vias: at least four 0.3 mm vias side by side, or more if the gate asks.
2. **Add a second GND path into the GND fill**, so that UV_DRV and FR_DRV may cross the fill's edge near (86, 75) without check W.GND (U7.GND to J1's sleeve, 0.78 mm) failing.
3. **Notch the UV copper locally** for a short wire or a via, on either layer. G1 (narrowest way of 4.2 mm over both layers) and G2 (drain copper of at least 645 mm2 at Q3, Q4 and Q5) must still pass, and the notch must stay clear of the gate gap under the chips.
4. **Move U7, C24, C25, R9, R10, R14 and R17 to R20 by up to 0.5 mm** for a reason you name. Do it through an `overrides` list in the scripts, never by editing `design/placement.json`. The placement checker (`b6/tests/placement/check_placement.py`) must give no new failure; 7e and 9a are accepted already.

If after all of that a wire still cannot get through, stop and report the smallest bigger change, such as U7 moved by a stated distance. Do not make that change.

## Done means
- All four wires drawn.
- `--power` gives 0 FAIL, and W.GND passes.
- `drc_check.py` gives 0 unexplained, with schematic parity 0.
- reach.py gives 0 cut off.
- FR_DRV_OUT length measured on the board.
- PROGRESS.md and section 4 of BOARD_NOTES.md say what changed.
- The `DRV_*` switches: whatever draws the wires runs by default. Remove switches nobody needs any more, or say why they stay.
