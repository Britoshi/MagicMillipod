# Brief E: fix the first placement of the B.6 carrier board

The first placement is saved in `b6/design/_history/placement_v1/`. Change `b6/design/placement.py` so it writes a better one. The rules are in
`C_placement.md` ("Settled answers" and "Hard rules"); this file lists what is wrong with version 1. Touch nothing that is not on the list.

## Must be fixed

1. **D3 (fridge surge protector) belongs in the fridge zone**, beside F3 and Q6, near J3. Between J2 and J7 its wire would have to cut the UV copper. There is room: the area budget's packing
   fits all fridge parts, D3 included, in x 125.7-149.5, y 48-86, and version 1 leaves gaps there.
2. **Order of the fridge zone.** The current runs J3 centre → F3 → (D3 to the return) → Q6 → Q7 → C22 and D8's cathode → F4 → J12 centre; and back J12 sleeve → Q8 drain (D8's anode) →
   Q8 source → J3 sleeve. Let the parts follow that path so it can be drawn 1.5 mm wide without crossing itself. A short optimiser over this zone alone (positions on a 0.25 mm grid, four
   rotations, cost = length of the current path + gate wires + overlaps) is better than moving parts by hand.
3. **Draw the fridge copper** in `copper_areas`: FR_IN, FR_IN_F, SRC_FR, FR_24V, FR_OUT_P, FR_SW, PGND_FR, each at least 1.5 mm wide along the whole current path, both layers allowed.
   Use the pin names and nets in `netlist.json`. Leave 0.25 mm to other nets. PGND_FR joins GND nowhere but NT2.
4. **Q8's gate corner:** R14 and R15 on the side where FR_DRV_OUT arrives, so it does not cross PGND_FR's copper. The return link to NT2 starts at Q8's source pins.
5. **VOL+ and VOL− stand side by side**, VOL− left and VOL+ right, 8 to 15 mm between centres, with nothing between them. Version 1 has them on opposite sides of the board. They are SW3 and SW4;
   read in `netlist.json` which is which. The staff button stands at least 15 mm from them so nobody presses it by mistake.
6. **F4** at least 1.0 mm from the board edge (now 0.6).
7. **Labels** must not hide a part: the button names go beside the buttons, not on them. "BUTTON + RING 3", "UV IN" and the like may stay on their connectors. "SPK FROM BOARD" becomes "SPEAKER WIRE FROM SOUND BOARD".

## Accepted as they are (do not spend time on them)

C8 at 12.9 mm from the sound board's Vin (C9 is 2.6 mm from it), C5, C6, C7 at 7 to 9 mm, LED3 and R39, the sound board 0.7 mm from the edge. Write each distance in PLACEMENT_NOTES.md, as rule 8 asks.

## Check yourself

Run the self-checks in `placement.py`. Then run the independent checker, `b6/tests/placement/check_placement.py b6/design/placement.json --notes b6/design/PLACEMENT_NOTES.md` (commands in its README.md), and go through
every FAIL: fix the placement, or, when you are sure the checker is wrong, say why in your report. **Never edit the checker and never read its code to find a way round it.** If it isn't finished yet, do the rest first and look again.
