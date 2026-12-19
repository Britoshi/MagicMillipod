# MagicMillipod case: tray + lid

A two-piece printed box for the 150 x 100 mm board. Everything here is made by
one script from `design/placement.json`. No mesh is edited by hand.

All numbers below are for placement revision **B.5**. They change when the
placement file changes; the build prints the current ones.

**What changed for B.5** (design/decisions.md section 12): the UV light now
plugs into a DC jack, **UV OUT** (J7, Wurth 694108301002, 5.5 x 2.5 mm), on the
south edge at x 69.85, instead of the old 4-way screw terminal "UV LIGHT".

- Its opening is made exactly like the 12V IN jack's (J1) on the west wall:
  12.6 mm wide, centred on the plug's axis (6.4 mm above the board), up to
  z 12.9, with the same 0.6 mm tray relief under it. It is its own notch now:
  the old terminal's wire slot, which ran into the long south notch, is gone.
- The lid label reads "UV OUT". The old "UV LIGHT" label is gone, and so is
  the "UV supply" wording; that wording never reached the case.
- The AUX notch had to move a little, 0.5 mm west to x 48.21. Choice 4 below
  explains why.
- F2 now stands upright at x 55.8 to 59.8, y 81.4 to 99.0. It is 26 mm tall,
  under the 34.6 mm inside the lid. It is 1.55 mm from the south wall's inside
  face, 3.6 mm along the wall from the AUX notch and 3.8 mm from the UV OUT
  notch. The nearest post (H3, x 4) and the lid's corner columns are far
  away. The fit checks include F2, also grown 0.4 mm.
- New check 3.7: every barrel jack's opening must sit on that jack's plug axis.
  Two new seeded faults test it: UV OUT opening missing, and UV OUT opening
  shifted 1 mm.
- The test that finds the lid's screw holes (check 5.3) now only counts loops
  that are empty inside. The new 4.37 x 2.4 mm strip of wall between UV OUT
  and the long south notch has nearly the size and area of a 3.4 mm square
  hole, and was being counted as a fifth screw hole.

## One command

| What | Command (from the project folder) | Time |
|---|---|---|
| Build the STL files and the pictures | `sh case/build.sh` | 5 s |
| Build without pictures | `sh case/build.sh --no-render` | 3 s |
| Check everything: checks 1 to 8 (67 results), 39 seeded faults, and a rebuild from a changed placement file (108 results in all) | `sh tests/case/run.sh` | 4 to 8 min (B.5 run: 7.3 min) |
| The same without the seeded faults | `sh tests/case/run.sh --no-mutants` | 45 s |
| Check a case built somewhere else | `sh tests/case/run.sh --case DIR --placement FILE` | |
| Try another design number | `sh case/build.sh --set tab_hole_out=10` | |

Both run Blender 5.2 in the background (`--background --factory-startup`); no
window opens and a running Blender is not touched. `run.sh` exits 0 only when
every check passes and every seeded fault is caught, and keeps its output in
`tests/case/last_run.txt`.

## How to rebuild after measuring

1. Edit **`design/placement.json`**: put the measured number in the field named
   in the table "MEASURE BEFORE PRINTING" below. Edit nothing else.
2. Build: **`sh case/build.sh`** (writes `tray.stl`, `lid.stl`, the board mock
   and the pictures, and prints every dimension).
3. Test: **`sh tests/case/run.sh`** (must end with `RESULT: ALL PASS`).

If the build stops with "DESIGN RULE BROKEN", or a check fails, the line says
which rule and by how much. No number from the placement file is written into
the scripts.

## Files

| File | What |
|---|---|
| `case.py` | the generator: design numbers at the top (`DESIGN`), prints every derived dimension |
| `render.py` | the pictures (called by `case.py`) |
| `tray.stl` | tray, as it prints: floor on the bed, millimetres |
| `lid.stl` | lid, as it prints: upside down, its top on the bed, millimetres |
| `board_mock.stl` | the board with every part, the amplifier, the volume shaft and the plugs. For fit checks, not for printing. Board top at z = 0 |
| `case_manifest.json` | every derived number, written with the STL files |
| `renders/` | 10 pictures, 1600 px wide |

## Sizes

| Piece | Size |
|---|---|
| Tray (with wall tabs) | 185.8 x 127.8 x 10.0 mm |
| Lid | 169.8 x 119.8 x 37.03 mm |
| Closed box | 185.8 x 127.8 x 47.03 mm (the box body is 155.8 x 105.8; corner columns and tabs stick out) |

Inside: 151 x 101 mm, 6 mm of air under the board, 34.63 mm above it
(amplifier top 32.13 + 2.5).

**Tray reliefs.** The tray wall's top edge is lowered in three places, so that
every opening is free over its whole rectangle with its tolerances:

| Under | Wall | Along the wall | Lowered by | Wall left |
|---|---|---|---|---|
| 12V IN (J1) | west | y 68.63 to 81.23 (12.6 mm) | 0.6 mm (band 0.1 + 0.5) | 9.4 mm (7.0 above the inside floor) |
| UV OUT (J7) | south | x 63.55 to 76.15 (12.6 mm) | 0.6 mm (band 0.1 + 0.5) | 9.4 mm (7.0 above the inside floor) |
| SPEAKER, BUTTON, RING 1, RING 2 (J11, J4, J5, J6) | south | x 80.52 to 142.165 (61.6 mm) | 1.0 mm (band 0.5 + 0.5) | 9.0 mm (6.6 above the inside floor) |

**The two DC jacks.** 12V IN (J1, west) and UV OUT (J7, south) have the same
body, so their openings are the same: 12.6 mm wide (the opening's 12 + 2 x 0.3
tolerance; the plug's 11 mm body + 1 mm needs 12), from below the board's top
up to z 12.9, centred on the plug's axis 6.4 mm above the board. That leaves
6.3 mm on each side of the axis for a plug of radius 5.5. The UV light's plug
is a 5.5 x 2.5 mm one. The 12 V adapter's 5.5 x 2.1 mm plug cannot go into
UV OUT.

Everywhere else the tray wall stops at the board's top surface.

## Heat

- Vent slots, 2.2 mm wide, through the lid's top: 12 over the amplifier, 3 over
  the regulator U3, 3 over the UV switch Q2. 18 slots, 1180 mm2.
- **UV switch heatsink.** The lid's top is 34.63 mm above the board. A heatsink
  of the 30 mm the placement file allows ends **4.63 mm** under the lid's top,
  not the 10 mm the placement file asks for. This was kept as it is.
  **Use a heatsink no taller than 25 mm, or none below 3 A of UV light.**
- Print in PETG (see below).

## Print settings

- **Material: PETG.** The UV switch transistor's tab runs at about 75 C at 3 A.
  PLA softens at about 60 C, so a PLA lid can sag over it.
- 0.4 mm nozzle, 0.2 mm layers, **no supports**, no brim needed.
- 3 perimeters, 5 top and bottom layers, 25 % infill. Walls, floor and lid top
  are 2.4 mm and print solid.
- **Tray:** as exported, floor down. No overhangs at all. The three reliefs are
  shallow steps in the top of the wall.
- **Lid:** as exported, upside down (top on the bed). The labels are pressed
  0.6 mm into the face on the bed, so they print as part of the first three
  layers.
- Bridges in the lid, all short: the roof of each screw counterbore (two layers:
  5.5 mm then 3.4 mm span) and the roofs of the pressed-in letters (about 1 mm).
- Late in the lid print the wall strips between notches stand alone. The
  narrowest are 4.37 mm (between UV OUT and the long south notch) and 4.98 mm
  (between PICO USB and 12V IN). Do not print the lid very fast near the end.
- Bed: 220 x 220. The tray leaves 17 mm each side, the lid 25 mm.
- Before the real print, print one corner (a post and a column) and try an M3
  screw in the 2.8 mm pilot holes. Too tight in your PETG: `--set pilot_d=2.9`
  (the checks hold the pilot at 2.8, so change `SPEC["pilot_d"]` in
  `tests/case/run_checks.py` as well).

## Screws

| Count | Screw | Where |
|---|---|---|
| 4 | M3 x 6, pan head | board to the four posts (H1 to H4), straight into plastic |
| 4 | M3 x 12, head up to 6 mm across | lid to tray, down the four corner columns. The head sits 5 mm above the split line, 29 mm down a 6.5 mm hole; the screw goes 7 mm into the tray |
| 4 | wall screws up to 4 mm, head up to 9 mm | through the 4.5 mm holes in the four tabs |
| 4 + 8 | M2.5 x 8 mm standoffs and their screws | amplifier to board (part of the board, not the case) |

A screwdriver for the lid screws needs a shaft no thicker than 6 mm and at least
35 mm long.

## Assembly order

1. Fit the amplifier to the board on its four standoffs. The standoff screws
   are under the board, so this comes first.
2. Lower the board into the tray: USB and 12 V jack to the west, UV OUT jack
   and terminals to the south, volume shaft to the east. 0.5 mm clear all round.
3. Four M3 x 6 at H1 to H4. A 6 mm screwdriver reaches all four with the
   amplifier fitted (checked).
4. Only if the 12 V supply is wired to the screw terminal (12V IN, J1B)
   instead of the jack: wire it now. Its screws are on top, so the lid must be
   off. Nothing else needs wiring with the lid off. The UV light plugs into
   UV OUT and the adapter into 12V IN, with the lid on or off.
5. Take the knob off the volume shaft. The shaft's notch is 13.8 mm wide.
6. Lower the lid. Every opening is a notch open at the bottom, so the lid goes
   on over plugs and wires that are already in.
7. Four M3 x 12 down the corner columns.
8. Knob back on. Wall screws through the four tabs: all four are reachable from
   straight above with the lid on (checked, with plugs in).

**The STAFF hole needs a pen or a rod about 30 mm long.** The button is 30 mm
below the lid's 7 mm hole; a finger does not reach it.

**The PWR hole only shows the light when you look from straight above.** The
LED is about 26 mm below its 5 mm hole. From the side you see nothing (a 5 mm
clear rod in the hole would carry the light up; none is designed).

## MEASURE BEFORE PRINTING

Nothing below is confirmed. Each is an estimate in `design/placement.json`.
Measure the real part, change the field, run `sh case/build.sh`, then
`sh tests/case/run.sh`.

| # | Measure | Field in placement.json | Now | What it moves in the case |
|---|---|---|---|---|
| 1 | Amplifier: top of its tallest part above the underside of its board | `amplifier.top_height` (= 8 + that) | 32.13 | lid height (top_height + 2.5 + 2.4) |
| 2 | Amplifier: each mounting hole centre to the board's edges (taken as centred) | `amplifier.shape`, `amplifier.outline`, `amplifier.input_edge_x`, then `amplifier.outline_tolerance` | east edge at x 148.08, tolerance 1.0 | room to the east wall: 2.42 mm as drawn, 1.42 mm if the outline is 1 mm further east, 1.02 mm if it is also 0.4 mm bigger |
| 3 | Volume shaft: centre from the amplifier's long edge, centre above its board, shaft tip to board edge | `amplifier.shaft.y`, `.z_above_board_top`, `.protrusion`, `.tolerance_y`, `.tolerance_z` AND `case_openings` VOL: `centre_along_edge`, `z_bottom`, `z_top`, `tolerance_along_edge`, `tolerance_z` | y 19.8, z 18.1 (a guess), +/-1.5 and +/-5 | the east notch: now 13.8 wide x 27.1 tall because the shaft's place is a guess. Width = bushing 7 + 2 x (shaft 1.5 + amplifier 1.0) + 2 x 0.4 + 1. Small tolerances give a small notch. **The tightest fit in the case** is the bushing under the notch's top edge: 0.08 mm left when the shaft is 5 mm too high and 0.4 mm bigger. Sideways the worst case leaves 0.48 mm |
| 4 | Volume bushing: diameter and length | `case_openings` VOL `plug_allowed` text ("bushing up to 7 mm": the script reads the number), and `bushing_len` in `case.py` | 7, 6 | width of the east notch (bushing + 6.8 now) |
| 5 | Amplifier board thickness | `amplifier.pcb_thickness_assumed` | 1.6 | shaft height (item 3) |
| 6 | Sound board (U2): USB connector centre above the carrier board, and how far it sticks out | `case_openings` U2-USB `z_bottom`, `z_top`; `parts` U2 `usb.connector_centre_z`, `usb.face_coord`, `height` | z 8.99 to 18.49 | SOUND USB notch height |
| 7 | Pico (U1): USB connector centre above the carrier board; plugged-in height | `case_openings` U1-USB `z_bottom`, `z_top`; `parts` U1 `usb.connector_centre_z`, `height` | z 8.69 to 18.19 | PICO USB notch height |
| 8 | Your USB plugs' moulded body | `case_openings` U1-USB and U2-USB `plug_allowed` ("up to 11 x 8.5 mm"), `width` | 11 x 8.5 | USB notch width (now 13) |
| 9 | Barrel jack J1 (12V IN): plug axis above the board, face flush with the board's west edge; plug body diameter | `case_openings` J1 `centre_along_edge`, `z_bottom`, `z_top`, `plug_allowed`; `parts` J1 `mating.axis_z` | axis 6.4, body up to 11 | 12V IN notch. Only the Wurth jack was read; a CUI PJ-102AH may differ |
| 10 | Barrel jack J7 (UV OUT): plug axis above the board, face flush with the board's south edge; the UV light's plug body diameter | `case_openings` J7 `centre_along_edge`, `z_bottom`, `z_top`, `plug_allowed`; `parts` J7 `mating.axis_z`, `mating.face` | x 69.85, axis 6.4, body up to 11 | UV OUT notch, made like J1's (12.6 wide, up to z 12.9). Wurth 694108301002 drawing read; a CUI PJ-102AH may differ. The light's 5.5 x 2.5 mm plug is assumed to have a straight body up to 11 mm across. Move the jack and its opening together: check 3.7 fails if they drift apart |
| 11 | Pluggable terminals J11, J4, J5, J6: top of the plug above the board, and its underside | `case_openings` J11/J4/J5/J6 `z_top`, `z_bottom`; `parts` ... `mating.plug_top_z`, `mating.plug_protrusion`; `terminal_plug_underside` in `case.py` | top 12.5 (11.6 estimated), underside 0.5 | height of the long south notch. The tray wall is lowered 1.0 mm under these four, so a plug whose underside is up to 0.5 mm below the board's top still goes in |
| 12 | Screw terminal J1B: height of the wire holes | `case_openings` J1B `z_bottom`, `z_top`; `parts` J1B `wire_entry.wire_z` | 1 to 7 (holes 2.3 to 5.1) | the optional 12V IN wire notch |
| 13 | J11 2-way header: real width | `case_openings` J11 `width`, `centre_along_edge` | 9.41 | west end of the long south notch. The wall between it and the UV OUT notch is 4.37 mm wide. If the header is more than 0.74 mm wider, that wall drops under 4 mm, and the script joins the two notches into one by itself |
| 14 | Parts at the south edge between the regulator U3 and the UV fuse F2: U3's and F2's outlines, and C2's can | `parts` U3, F2, C2 `shape` | U3 to x 40.64, F2 from x 55.79, C2 ends 2.04 mm from the edge | where the AUX notch goes (choice 4). Its centre must fall in x 42.64 to 53.79, and it sits in the middle, 48.21. A part reaching within 1.7 mm of the edge there moves it |
| 15 | Q2 heatsink, if fitted: height | `keepouts` Q2 `heatsink_height_allow` | 30 | fits under the lid (34.63 inside) with 4.63 mm above it. The placement file asks for 10 mm to any case wall: the side walls are 23 mm away, the lid's top is 10 mm away only for a heatsink up to 24.6 mm. See "Heat" |
| 16 | Tall parts F1, Q1, Q2, Q3, F2, U1, U2 | `parts` ... `height` | 21, 21, 21, 21, 26, 16, 16 | nothing unless one is taller than the amplifier. F2's 26 is an allowance for a larger fuse; it now stands 1.05 mm from the board's south edge (1.55 mm from the wall) |
| 17 | LED1: where its dome is | `parts` LED1 `shape` | centre (139.065, 66.04) | the 5 mm hole in the lid |
| 18 | The bare board | `board.width`, `board.height`, `board.thickness` | 150 x 100 x 1.6 | pocket (0.5 mm clear), post height |

Also assumed in `case.py`, not in the placement file: wall screw head up to
9 mm, AUX cable 4 mm, bare wire 3.6 mm over its insulation.

## Choices made (the owner was not asked)

1. **Volume notch 13.8 mm wide.** Bushing 7 + 2 x (shaft tolerance 1.5 +
   amplifier outline tolerance 1.0) + 2 x 0.4 growth + 1, all from the placement
   file. The shaft is fixed to the amplifier, so both tolerances add up. The
   design text's rule (shaft diameter + 2 x tolerance, 9 mm) and the placement
   file's opening (8 + 2 x 1.5, 11 mm) are both narrower. The notch's height
   was not changed. The north-east screw column is 11.9 mm from the notch.
2. **Lid screw hole is a 3.4 mm square**, not round, and the counterbore roof is
   two short bridges. This is what lets the lid print upside down with no
   support.
3. Corner columns: 11 mm across, axis 1.5 mm diagonally outside each outer
   corner. Head seat 5 mm above the split line.
4. **AUX notch centred at x 48.21** (B.4: 48.7). The rule in the script puts
   it in the middle of the widest stretch of the south edge where:
   - no part comes within 1.7 mm of the board's edge, which is where the AUX
     cable's inside end lies;
   - the notch keeps 4.5 mm of wall from every other notch.
   In B.5 that stretch is between the regulator U3 and the UV fuse F2, in front
   of C2: the same place as before. The B.4 rule ("4.5 mm west of the long
   south notch") would now have put it on top of the UV OUT jack. The plain
   "4.5 mm west of UV OUT" would have put the cable into F2. It is 24.5 mm
   from the J1B notch and 11.3 mm from the UV OUT notch.
5. Wall tabs: two north at x 30 and 120, one west and one east at y 95.5 (the
   first place 8 mm clear of the 12V IN notch). 12 wide, 3 thick, hole 9 mm
   outside the wall.
6. Vents: 12 slots over the amplifier (6 mm apart), 3 over U3 (5 mm apart) and
   3 over the UV switch Q2 (4.25 mm apart, so the bars between them are
   2.05 mm), 1180 mm2. The three slots under
   the VOLUME label are shorter. Every slot is at least 3 mm from any label.
7. **The three slots over Q2 are equal and wholly above it**: 2.2 x 13.7 mm
   each, centred over Q2 and its heatsink keep-out, 90.4 mm2. To make room the
   **SPEAKER label lies flat** along the south wall (it reads left to right),
   still centred on its opening and 2.5 mm from the wall. Reading north like
   its neighbours it would run through the slots. It is 22 mm long over a
   9.4 mm opening:
   - its west end reaches 1.2 mm over the UV OUT opening, whose own label
     (reading north) is 2.8 mm away;
   - its east end reaches 3.7 mm over the BUTTON opening, whose label is
     2.8 mm away.
   The rule in the script is general: any label within 3 mm of these slots is
   laid flat.
8. **One relief under the four terminal plugs, not four.** Taken one by one,
   the reliefs under J11, J4, J5 and J6 would leave strips of wall about 2 mm
   wide and 1 mm tall between them. They are joined into one, by the same 4 mm
   rule as the notches above them. The UV OUT relief stays separate, because
   it is 4.37 mm from them.
9. Labels: Blender's built-in font, 4 mm capitals. "RING 1 FRONT" and "RING 2
   BACK" are shortened to "RING 1" and "RING 2". "12V IN" is there twice (jack
   and the optional screw terminal). West and east labels read left to right;
   south labels are turned to read from the right-hand side, except SPEAKER
   (choice 7). STAFF and PWR sit 2.2 mm north of their holes. Every label is
   at least 2 mm from every slot and hole.
10. In the board mock:
   - the unfitted J9 is drawn at its fitted height (W1 is gone in B.5);
   - JP1 to JP3 (no height) are left out;
   - terminal plugs start 0.5 mm above the board;
   - both DC plugs (12V IN and UV OUT) are drawn the same way: an 11 mm
     cylinder on the jack's axis, from the jack's face out to 15 mm past the
     wall, plus a 5.5 mm sleeve 9 mm into the jack.

## Not proven

- **Q2 heatsink and the lid's top.** 4.63 mm above a 30 mm heatsink, not the
  10 mm asked for (see "Heat"). The lid height follows the design rule (tallest
  part + 2.5) and was not raised. No temperature was calculated or measured.
- **The volume bushing is a guess** (7 mm across, from the placement file's
  "bushing up to 7 mm"; 6 mm long). The notch width follows it.
- **Above the bushing only 0.08 mm is left in the worst case** (shaft 5 mm too
  high and everything 0.4 mm bigger). The notch was widened, not made taller:
  its top is still the placement file's `z_top` + `tolerance_z` (27.1). To get
  more, raise VOL `z_top` in the placement file, or measure the shaft (item 3).
- **What the checks take from the generator instead of measuring:** the moved
  and grown copies of the board mock (built by the generator's own mock
  builder, then read back from disk), the list of named bridges and where they
  are, the label boxes, and the list of wall tabs used for the expected tray
  size. Everything else is measured on the STL files.
- **The UV light's plug** is taken as a straight 5.5 x 2.5 mm barrel plug with
  a body up to 11 mm across, the same allowance as the 12 V adapter's plug.
  Neither the light nor its lead has been seen. An angled plug, or a body over
  11 mm, needs a wider UV OUT notch. Change `plug_allowed` and `width` of J7 in
  the placement file.
- `lid.stl` is not the same file byte for byte on every build: the triangle
  count moves between about 11700 and 11800 while the shape stays the same
  (volume within 0.2 mm3). For B.4, four more builds in a row passed every
  check; that was not repeated for B.5. `tray.stl` is identical every time.
- Nothing was printed. Screw fit in the pilot holes, bridge quality and warping
  are not checked by any script.
- The pictures were looked at by the agent that made them, not by a person.

No longer in this list (now pass/fail checks): every opening rectangle is tested
whole, below the split line too (check 3.1, with the reliefs measured in 3.6);
and check 2.8 moves the amplifier by its full tolerance in x and y with the
shaft riding on it, moves the shaft a further 1.5 mm along the wall and 5 mm in
height, grows everything 0.4 mm, in all 16 combinations: 0 mm3 in the case.
