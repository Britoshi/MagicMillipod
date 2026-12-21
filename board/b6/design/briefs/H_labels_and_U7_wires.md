# Brief H: finish the power stage of the B.6 board (labels, four wires at U7, notes)

Brief G (`G_board_and_power.md`) is done except three things. Read `b6/kicad/PROGRESS.md` first: it says what exists and how it was checked.
Everything is made by `b6/kicad/build.sh` (schematic, unrouted board) and then `make_power.py` (power copper, wires, labels).

## 1. Printed labels that overlap (do this first)

The design-rule check on `magicmillipod_b6.kicad_pcb` reports 43 unexplained silkscreen warnings. Their list is at the end of PROGRESS.md's step 4b, or run the check yourself (command in step 4b).
Most come from `stage_silk()`: labels such as STAFF BTN CABLE, SPEAKER WIRE FROM SOUND BOARD, SOUND BOARD, UV IN, SETUP 9V, the + and - marks and RING 1/2 lie on connector outlines, pads or each other.
- Move or shrink **our** labels until none touches a pad, a connector outline or another label. Smallest readable size is 0.8 mm text height with 0.15 mm line width. The owner reads these while plugging cables in, so keep each label beside the thing it names.
- The sound board footprint's own pin names (U2) and the parts that stand under it by design are already explained in `drc_explained.json`. Add a reason there only for a real overlap you cannot remove, and name it in your report.

## 2. The four wires from U7 that are not drawn

V8_REG, UV_DRV, FR_DRV and FR_DRV_OUT at U7 (the gate driver). See section 6 of `b6/design/AREA_BUDGET.md` and brief G item 3. The other two of the six (GND, PGND_FR) and U7 pin 7 are already drawn.
- FR_DRV_OUT runs from U7 to Q8's gate side: at most 230 mm long (the simulation passes up to 400 mm), 0.3 mm or wider.
- Use the 0.97 mm gap under the UV chips only for the gates that already use it.
- If one of the four cannot get through without breaking a gate, draw the others. Then report which wire is stuck, where, and the smallest change that would free it (a part moved up to 0.5 mm, a via, the other layer). Do not move a part yourself.

## 3. BOARD_NOTES.md

One page in `b6/kicad/`: what each script does and in what order, the measured gate figures (G1 to G7 and G10), the FR_DRV_OUT length, and what the signal wiring must watch.

## Done means

- `sh build.sh`, then `make_power.py`. `check_board.py magicmillipod_b6.kicad_pcb --power` gives 0 FAIL. `drc_check.py` on the finished board gives 0 unexplained.
- `b6/tests/placement/reach.py ../design/placement.json` still shows every net reachable.
- Two lines added to PROGRESS.md after each of parts 1, 2 and 3.
