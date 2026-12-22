# Brief K: the signal wires of the B.6 board

The power stage is finished and checked: `sh build.sh`, then `make_power.py`, gives `magicmillipod_b6.kicad_pcb`. It has all the power copper, the four wires at U7 and the labels. 197 connections are left (KiCad's unconnected items).
Draw them all, in a new script `make_signals.py` that runs after `make_power.py`. Never draw them by hand in KiCad.

## Order

1. **The nets that carry current.** These are the 14 "not confirmed" lines of `check_board.py --power`: VIN_SETUP, SRC_S, VIN_PROT (three branches), V8_REG (U11 to D7, and D7.2 to R42.1), VIN_MEGA, +5V (three), +5V_SFX, SPK_P and SPK_N.
   Draw each at least as wide as its row in the W table of `b6/tests/kicad/check_board.py` (around line 955) asks, and wider where there is room.
2. **The short signal wires inside each group of parts.**
3. **Everything else.** The default is 0.25 mm wide, with 0.25 mm clearance, and vias of 0.6 mm with a 0.3 mm hole (check the board's own rules in `magicmillipod_b6.kicad_dru` and the board setup first).

## Rules

- Section 3 of `b6/kicad/BOARD_NOTES.md` ("what the signal wiring must watch") applies in full.
- Every power and copper area already drawn is a wall: UV, fridge, PGND and NT links, and the four U7 wires. Do not cut, move or narrow any of it.
- Signal wires may cross the GND fill; it flows round them. Watch the ground checks (W.GND rows, G7: the sound board's ground reaches J1 only through U5's ground pad). Add GND stitching vias where the fill would otherwise break into islands.
- No tracks or vias in the H rule areas. The ICSP keep-outs are bottom-side areas with no part on them; wires there are allowed.
- `drv_router.py` (a grid A* router) is there to use or extend. Freerouting and other downloads are not allowed.
- **Stop rule:** after 5 full routing attempts with nets still left, stop. Report which nets are left and why (what walls them in), and the smallest change that would free them. Do not move parts, change a copper area, or go to 4 layers yourself.

## Done means

- `check_board.py magicmillipod_b6.kicad_pcb --routed`: 0 FAIL. `--power` is still 0 FAIL.
- `drc_check.py` on the finished board: 0 unexplained, **0 unconnected**, parity 0.
- `build.sh` (or a note in BOARD_NOTES.md) says the full order: build.sh, then make_power.py, then make_signals.py.
- Pictures of both copper layers in `b6/kicad/build/` (routed_top.png and routed_bottom.png).
- Add a section 5 to BOARD_NOTES.md: wire widths per group, via count, total length, anything unusual.
