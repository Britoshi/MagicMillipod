# Brief J: the four wires at U7, by a fixed lane plan

Briefs H and I found single wires, but never all four, because the lanes were left to the router. This brief fixes the lanes.
Draw the **through part** as explicit polylines (a `track()` list per segment, as `stage_wires()` does). Use the router (`drv_router.py`) only for short stubs inside the U7 pocket, if at all.
Section 4 of `b6/kicad/BOARD_NOTES.md` and the `PLAN_S`, `UV_IN_SHAVE`, `DRV_TRIM` and `TRIM_LOCAL` work from brief I are yours to reuse.

## Facts (measured on the board, mm, board coordinates)

- The pocket round U7 is closed by UV copper on both layers. Its **only exit is the gap at the UV fuse holder XF2**: XF2.2's pads end at x 94.70 (y 64.25 to 67.25, through-hole, both layers), and PGND_UV starts at x 97.25.
  With 0.25 clearance that leaves **x 94.95 to 97.00 per layer**.
- Below XF2.2 there is an open room R: x 88.3 to 94.7, y 67.25 to 77.75, both layers. XF2.1's pads start at y 77.75 (x 88.30 to 94.70).
- **West exit** of R, toward the Mega side: under the H12 rule area (x 80.5 to 87.5, y 68.0 to 75.0, no tracks, no vias), so at **y 75.0 to 77.5**.
- **South exit** of R: the channel between the GND zone edge (x 86.8) and XF2.1 (x 88.30), down past XF2.1 and the UV_IN plate. This is where FR_DRV_OUT and PGND_FR go.
- UV_IN_F: G1 measured 5.99 on each layer, against 4.2 needed. **Shave its east edge on the bottom layer only, from 93.5 to 92.0**, between U7 and C11/XF2. The bottom strip then runs from x 92.25 to 97.0.
  C11 is SMD on top, so the bottom needs no tongue to reach it. Keep the top as it is, since C11.1 needs the top zone.
- PGND_UV: G1 measured 4.21 against 4.2, so there is **no margin**. Do not cut it on its current path, Q5's source to J2's sleeve.
- Widths:
  - GND wire: 0.80 (gate W.GND, U7.GND to J1.sleeve at 2 A, needs 0.78).
  - PGND_FR link: 1.0 (G5).
  - UV_DRV, FR_DRV and V8_REG: 0.25 (no current gate; V8_REG feeds only U7 and its two capacitors).
  - FR_DRV_OUT: 0.30.

## The lanes through XF2.2 (west to east)

| Layer | 1 | 2 | 3 |
|---|---|---|---|
| top | sigT 0.25 (x 94.95 to 95.20) | GND 0.80 (95.45 to 96.25) | FR_DRV_OUT 0.30 (96.50 to 96.80) |
| bottom | sigB1 0.25 (94.95 to 95.20) | sigB2 0.25 (95.45 to 95.70) | PGND_FR 1.0 (95.95 to 96.95) |

sigT, sigB1 and sigB2 are UV_DRV, FR_DRV and V8_REG. Pick which is which from where they land: FR_DRV at R19/R20 (y 74), UV_DRV at R17/R18 (y 76.5 to 77), V8_REG at C34 (54, 76.5).

## Room R and the exits (this order avoids every crossing)

- **sigT** goes west on top at y about 68 to 70, then a via to the bottom at about (89.5, 70). On the bottom it drops to y 75.1 and goes west. It is the northernmost of the three.
- **sigB1 and sigB2** go down, then west on the bottom at about y 75.6 and 76.1, south of sigT. West of x 86.8 the three run at y 75.0 to 76.25 under the H12 rule area (0.25 wide, 0.25 apart), then on to their pads on the bottom, with a via up beside each top pad.
- **PGND_FR** (bottom) goes down the east side of R, then west at y 76.5 to 77.5, south of the three, then south through the channel at x 87.05 to 88.05. Below XF2.1 it rejoins its old path to the bottom edge. Its old run along y 75.9 and x 85.6 goes away.
  Widen the channel by pulling the GND zone edge west where needed.
- **GND** (top) goes down, then west at y 75.0 to 75.8 into the top GND fill at x 86.8. Nothing on top may cross the fill south or west of that entry, so W.GND keeps its width.
- **FR_DRV_OUT** (top) goes down the east side, then west at y about 77.35, the southernmost on top (keep 0.25 from XF2.1 at 77.75), then south through the channel on top at about x 87.6. It continues on brief I's route to R14.
- Above XF2, in the strip: everything except GND comes down on the **bottom** (the shaved strip is 4.75 wide). sigT and FR_DRV_OUT go up to the top with vias at y 59 to 64, placed so that GND, shown in the table, does not cross them.

## In the U7 pocket

- Pins 2 and 4 (UV_DRV, FR_DRV): via under U7's body to the bottom.
- Pin 1 (V8_REG): the same, and joined to pins 6 and 8 as brief I's PLAN_S did.
- Pin 5 (FR_DRV_OUT): out through the slot under pins 4 and 5, then a via to the bottom.
- **C24.1 and C25.1 must join V8_REG.** If the UV_DRV_OUT wire (pin 7 to R9, now along x 101.4) still blocks them, run that wire on the bottom: two vias, with a local notch in the bottom PGND_UV north of NT1 (about x 100.5 to 104.5, y 34 to 38.5). That copper is off PGND_UV's current path, but prove it: G1 PGND_UV must still read at least 4.2.

## Done means

- All four wires are drawn by default (`sh build.sh`, then `make_power.py` with no environment switches).
- Switches nobody needs any more are removed.
- `--power`: 0 FAIL, and the W.GND, G1 PGND_UV and FR_DRV_OUT length figures are written in PROGRESS.md.
- `drc_check`: 0 unexplained, parity 0.
- The number of unconnected items drops from 209, proving the wires land.
- BOARD_NOTES.md section 4 is rewritten for the drawn wires.

**Stop rule:** one honest attempt. If a lane above cannot be met, stop and report which one, by how much, and the smallest change that would fix it. Do not invent a different plan.
