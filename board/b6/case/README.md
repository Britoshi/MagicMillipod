# MagicMillipod B.6 case: tray + lid

Holds the ELEGOO Mega 2560 R3 with our 150 x 100 mm board on top of it. Two printed pieces, made by one script from
`b6/design/placement.json`. Nothing has been printed, and no size of the Mega has been measured on a real one.

| What | Command (from the project folder) |
|---|---|
| Build `tray.stl`, `lid.stl`, `case_manifest.json`, `renders/` | `sh b6/case/build.sh` (15 s) |
| Check the case (22 checks) | `python3 -I b6/tests/case/run_checks.py` (12 s) |
| Planted faults (16 of 16 caught) | `python3 -I b6/tests/case/mutants.py` (1 min) |

All three run Blender in the background. `kernel.py` and `meshlib.py` hold code copied from B.5.

## Sizes
Box body 175.3 x 105.8 mm; tray with wall tabs 205.3 x 119.8 x 21.6; lid 189.3 x 119.8 x 29.9; closed about 51.5 mm high.

- The box is about 20 mm longer on the west than our board: the Mega's USB-B socket reaches 18.5 mm past our board's edge.
- Under our board: 5 mm (floor to Mega), Mega 1.6, gap 11.04. Our board rests on four posts at H1-H4.
- Above our board: 27.5 mm (tallest is the sound board, 25, plus 2.5).
- The Mega is not screwed to the tray. It hangs from our board (86 header pins, standoffs at H9, H10, H12) and rests on
  three pads with pegs in its three free holes. The pads stop 0.5 mm short on purpose.

## Openings and labels
Lettering is pressed 0.6 mm in: on the lid's top beside each opening, except MEGA USB (on the tray's west wall, below it).

| Wall | Part | Label | Board's silkscreen | Opening, mm wide x from-to above the board |
|---|---|---|---|---|
| bottom | J1 | SETUP 9V | SETUP 9V | 12 x -1.0 to 11.0 |
| bottom | J2 | UV 12V IN | UV IN | 12 x -0.9 to 11.1 |
| bottom | J7 | UV OUT 12V | UV OUT | 12 x -0.9 to 11.1 |
| bottom | J3 | FRIDGE 24V IN | FRIDGE IN | 12 x -0.9 to 11.1; one notch with J12 |
| bottom | J12 | FRIDGE OUT 24V | FRIDGE OUT | 9.2 x 0.1 to 9.3 |
| top | J8 | STAFF BTN CABLE | STAFF BTN CABLE | 5.6 x 0 to 12 (cable notch) |
| top | J4, J5, J6, J11 | BUTTON + RING 3, RING 1, RING 2, SPEAKER | same | one long notch, 0 to 13 |
| west | sound board USB | SOUND USB | none | 13 x 0 to 19.2 |
| west | Mega USB-B | MEGA USB | none | 16 x -14.1 to 0 |

Lid holes: STAFF (7 mm, over SW1) and PWR (5 mm, over LED1), as in B.5. The button is 23 mm under the lid: use a rod.

Poke holes VOL+ (over SW3) and VOL- (over SW4), 5 mm, labelled on the outer side of each. Centres in board x, y: VOL+
76.15, 29.65; VOL- 68.15, 29.65. Under each a guide tube (5 mm inside, 1.2 mm wall, 20 mm long) ends 3 mm above the
button top, so a pen refill, small screwdriver or straightened paper clip lands on the button. The two tubes are
0.6 mm apart. No part near them limits their length. Whether pressing this way works has not been tried on a print.

No openings for: the Mega's own DC jack (covered, owner's decision), the DIP switch, LED2 and LED3.

Vent slots (2.2 mm) sit over the UV section, all five power jacks, the other FETs and the regulators. Heat in the closed
case has not been measured.

**Thin wall strips** (B.5 kept 4 mm; here openings merge only under 1.5 mm): between J8 and J4 about 1.7 mm, between J7 and
J3 2.0 mm. J3 and J12 share one notch (about 1.4 mm would have been left), so only the labels tell those two plugs apart.

Label rules (check 5.3, B.5's figures): 1 mm between labels, 2 mm to slots and holes. Cap height 3.2 mm (B.5: 4).

## Print settings
- PETG (the closed case is taken as 50 to 60 C inside; PLA softens around 60 C).
- 0.4 mm nozzle, 0.2 mm layers, 3 perimeters, 5 top and bottom layers, 25 % infill, no supports.
- Tray floor down. Lid upside down (top on the bed). Both fit a 220 x 220 bed.
- Print one post and one screw column first to try the screws in the 2.8 mm pilot holes.

## Screws
4 x M3 x 6 (board to posts); 4 x M3 x 12, head 6 mm or less (lid, a screwdriver shaft 6 mm or less);
4 wall screws up to 4 mm. Standoffs and their screws belong to the board's parts list.

## Assembly order
1. Sound board on its four nylon M2.5 x 11 standoffs (screws under our board, so before step 3).
2. M3 x 11 standoffs at H9, H10, H12, screwed to our board from above.
3. Plug our board onto the Mega, then the three screws from under the Mega.
4. Lower both into the tray: USB to the west, pegs into the Mega's holes.
5. Four M3 x 6 at H1-H4. Lid on. Four M3 x 12.

## NOT CONFIRMED (measure before printing)
| What | Taken | Where to change it |
|---|---|---|
| Mega outline, holes, USB-B and DC jack positions (FACTS 5, scaled, +/-1) | as FACTS 5 | `case.py` `openings`, `derive`; the checker's copy |
| Mega USB-B height | 11 (forum figure) | `openings` |
| Board underside to Mega top | 11.04 (derived; J13's header plastic open) | `mega_gap` |
| Mega's solder leads and screw heads under it | fit in 5 mm | `mega_under` |
| Barrel plug bodies: J1, J2, J7, J3 / J12 | 11 / 8.5 across | `openings` |
| USB plug bodies: USB-B / micro-USB | 12 x 11 / 11 x 8.5 | `openings` |
| Sound board: parts' top / USB connector height | 25 / 1.1 above its board | placement.json / `openings` |
| F2 standing in XF2 | 20 high | placement.json |
| Terminal plug top; J8 cable | 12.5; 4 mm cable | `openings` |

Not checked here: print overhangs and wall thickness by script (B.5 did), screwdriver reach, the wall tabs' screw access.
