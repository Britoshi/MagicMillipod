# B.6 board notes (power stage), 2026-12-21

## 1. What each script does, in order (run from `b6/kicad/`, KiCad 10.0.9's Python)
1. `sh build.sh`: `make_footprints.py` / `check_footprints.py` (library, read only here), `make_schematic.py` (+ `sch_check.py`), `make_board.py` -> `build/unrouted.kicad_pcb` (169 parts at the frozen positions, no copper), ERC and DRC parity.
2. `make_power.py` reads `build/unrouted.kicad_pcb` and writes `magicmillipod_b6.kicad_pcb`. Stages: `stage_uv` (UV copper both layers + stitching vias), `stage_fridge` (fridge loop, 1.5 mm rule), `stage_wires` (hand-drawn short wires: NT1/NT2 links, GND and PGND_FR strip wires, UV_DRV_OUT, gate wires of Q3/Q4/Q5, C18/D4 vias), `wire_uv_drv`, `wire_fr_drv`, `wire_fr_drv_out`, `wire_v8_reg` (the four wires at U7, section 4), `stage_gnd` (GND fill both layers, stitching), `stage_silk` (labels). Then zones are filled, saved, loaded, filled again.
3. `drv_router.py`: 0.05 mm grid A* router. No longer called by `make_power.py`; the four U7 wires are explicit polylines.
4. Checks: `../tests/kicad/check_board.py magicmillipod_b6.kicad_pcb --power`, `drc_check.py build/drc_final.json` (after `kicad-cli pcb drc ... --refill-zones --schematic-parity`), `../tests/placement/reach.py ../design/placement.json` (runs on placement.json, so it cannot see copper or wires).

5. `make_signals.py` (after 1 and 2): draws the signal wires on `magicmillipod_b6.kicad_pcb` (section 5). Full order: `sh build.sh`, then `$KPY make_power.py`, then `$KPY make_signals.py`.

## 2. Measured gate figures (board as built, 2026-12-21)
- G1 (UV loop, per net, F.Cu / B.Cu): UV_IN 5.94, UV_IN_F 5.19 / 4.49 (was 5.99; its bottom stripe is now 1.5 mm narrower), SRC_UV 4.56 / 5.50, UV_12V 4.24, UV_SW 4.49, PGND_UV 4.21 / 4.24 mm narrowest way (needs 4.2 split over both layers; all pass). Stitching vias 11 to 34 per pad.
- G2 (drain pads): outline joined 77 % Q3, 66 % Q4, 77 % Q5; copper round the pad 954 / 1195 / 746 mm2 on F.Cu, 940 / 1013 / 734 mm2 on B.Cu, 127 / 147 / 105 vias.
- G3: U11 tab 100 % joined, 1614 mm2 GND on F.Cu.
- G4 (fridge loop, needs 1.50): FR_IN 2.34, FR_IN_F 1.98, SRC_FR 1.80, FR_24V 4.70, FR_OUT_P 1.89, FR_SW 1.78, PGND_FR (Q8 to J3) 1.89 mm.
- G5: PGND_UV Q5 to NT1 1.83 mm, PGND_FR Q8 to NT2 0.98 mm (passes inside the check's tolerance; link vias 0.0319 mm2 against 0.0273 needed), each PGND net touches GND at its tie only. G10: NT1, NT2 are real net-tie footprints, 2.00 mm.
- G6: the J2, Q3, Q4, J7, Q5 loop is closed on its six nets, no GND in it. G7: the sound board's ground reaches J1 only through U5's ground pad.
- `--power`: 1129 checks, 0 FAIL, 14 not confirmed (signal wires not drawn yet: VIN_SETUP, SRC_S, VIN_PROT, V8_REG U11 to D7, VIN_MEGA, +5V, +5V_SFX, SPK_P, SPK_N).
- W.GND U7.GND to J1.sleeve: passes at the 0.78 mm it needs (the check reports "at least" the threshold, not the neck's real width).
- FR_DRV_OUT: 126.5 mm of track, 0.3 mm wide, 4 vias (limit 230 mm, simulation 400 mm).

## 3. What the signal wiring must watch
- The W.GND check (U7.GND to J1.sleeve, 0.78 mm for 2 A) passes; its margin is not measured. The strip's GND wire (top, 1.0 wide, 0.8 from y 58) enters the GND fill at x 86.8, y 75.4. Any new copper across the fill there, on top above all, is likely to fail it.
- Keep the 0.97 mm gap under Q3/Q4/Q5 for the gate wires only. No top copper under J2 and J7.
- The gap at XF2 pin 2 (x 94.95 to 97.0, both layers) is full (section 4). H12's rule area allows no track or via.
- Silk: labels stay clear of pads and silk (stage_silk tests the board's own geometry); a jack, XF2 or SW2 label sits outside the part's body, the jacks' own + and - marks are in their footprints.
- Open: `UV_GATE` is not complete. The wire from Q5's gate ends at (103.6, 40.6), 0.12 mm short of R9 pad 2 (DRC: unconnected, track_dangling). This was so before brief J.

## 4. The four wires at U7: drawn (brief J, lane plan)
| Wire | Width | Vias | Track length | Path |
|---|---|---|---|---|
| UV_DRV (U7.2 to R17.2, R18.1) | 0.25 | 2 | 70.6 | via under U7, bottom down the strip, lane bottom 2, y 76.1 west, up between R17 and R18 |
| FR_DRV (U7.4 to R19.2, R20.1) | 0.25 | 4 | 67.4 | via under U7, bottom, up to top at y 60.5, lane top 1, via (89.5, 70), bottom y 75.1 west |
| FR_DRV_OUT (U7.5 to R14.1) | 0.30 | 4 | 126.5 | slot under pins 4/5, bottom, top from y 59.5 (lane top 3), y 77.35 west, channel x 87.6, via (87.6, 86.8), bottom x 86.8 and along the edge, top to R14 |
| V8_REG (U7.1/6/8, C24, C25, C34, U11.3) | 0.25 | 1 | 108.5 | pins and capacitors on top; via at pin 1, bottom lane 1, y 75.6 west to C34, top to U11.3 |

Lanes at XF2 pin 2: top FR_DRV 95.075, GND 95.85 (0.8), FR_DRV_OUT 96.65; bottom V8_REG 95.075, UV_DRV 95.575, PGND_FR 96.45 (1.0).

Copper changed to make room:
- UV_IN_F bottom stripe: east edge 93.5 to 92.0. G1 bottom 4.49 (needs 4.2). The top outline is unchanged, but the GND link at x 93.4 cuts into it: G1 top 5.99 to 5.19.
- Bottom PGND_UV (x 90.2 to 95.8) and UV_SW (x 109.8 to 115.3) end at y 95.35 at J2's and J7's peg holes. G1 PGND_UV unchanged, 4.21 / 4.24.
- GND link U7.3 to NT1.2 goes west of pin 4; C24/C25 grounds return north of pin 1.
- UV_DRV_OUT crosses past C24/C25 on the bottom (2 vias), a small notch in bottom PGND_UV.
- PGND_FR: now lane 3, west at y 77.0, channel x 87.55, then x 85.6 as before.
- GND stitching vias (`via_ok`) now stay clear of other nets' tracks.

Differences from the brief:
- UV_IN's west edge was not shaved; FR_DRV_OUT passes west of J2's lugs.
- The GND zone edge was not pulled west (PGND_FR has 0.25 mm without it).
- FR_DRV_OUT leaves the top channel at (87.6, 86.8) by a via, so no top copper crosses the GND fill there.
- V8_REG's bridge to pin 6 runs at x 98.7, and pin 1 joins pin 8 straight across on top.


## 5. Signal wiring (brief K, `make_signals.py`, 2026-12-21)
**Result: 2 connections are NOT drawn: U9.8 (SRC_UV) and U9.5 (UV_IN_F).** The board must not be ordered like this: U9 is the UV-side gate driver.

Why: the GATE_UV wire from `make_power.py` (`stage_wires`) runs north and east of U9.7 / U9.8, and PGND_UV covers the whole bottom layer there. The only way out of that corner is the 0.96 mm slot under U9, room for one wire, and no 0.6 mm via fits.
Smallest fix found (two changes, neither made, both need the owner's yes):
1. In `stage_wires`, let GATE_UV go (106.265, 9.74) to (109.0, 9.74), down the slot to y 11.6 and enter U9.6 from the west, instead of running east to x 111.2.
2. Let signal vias pass through the bottom PGND_UV plate in the U9 corner (about x 103 to 130, y 6.5 to 26, away from the G1 loop).
Tried only on the U9 signal nets alone, in a scratch copy: all joined. With the PGND_UV pads' own vias routed in the same trial, one UV_IN_F pin was still left, and it was not tried on the whole board. With change 1 alone, one pin is left.

**Method.** `sig_router.c` (compiled into `build/` with clang on each run): 0.05 mm grid, A*, negotiated congestion (PathFinder, McMurchie and Ebeling 1995). It starts from `build/power.kicad_pcb` (a copy of make_power's board), so it can be rerun. One run takes about 6 minutes.

**Widths** (stage 1, mm; needed by IPC-2221 in brackets): VIN_SETUP and VIN_SETUP_F 2.5 (1.37); SRC_S 2.0 (1.37); VIN_PROT to U3 and U5 1.5 (0.67), to U11 1.0; V8_REG 0.8 and 0.5; VIN_MEGA 0.8; +5V 1.5 (0.41); +5V_SFX 1.2 (0.30); SPK_P and SPK_N 0.6 (0.14); GND U3 to J4/J6 1.5 / 1.0 (0.41); sound return U2.2 to U5.2 0.6 (0.30).
Stage-1 vias are 0.8 / 0.4 mm, in groups of 2 to 4 where one barrel is not enough. Everything else: 0.25 mm tracks, 0.6 / 0.3 vias.

**Totals:** 273 vias added (869 on the board); 3.75 m of track added (4.37 m in all).

**Unusual, to know:**
- Signal-to-signal clearance ended at 0.20 mm (the board rule), not the brief's 0.25.
- Every GND pad has its own 0.25 mm wire as well as the fill, because the signal wires cut the fill into pieces. 8 extra vias tie fill islands.
- No wire or via of GND crosses the edge of the sound ground pour (gate G7).
- Pads U6.1, U6.10, JP1.2, R27.2, SW3.2, SW4.2, C28.2, C29.2 keep 0.6 mm extra room round them (thermal spokes).
- DRC `track_width` warnings went from 15 to 137. All are on UV_POWER / FR_POWER nets or PGND (thin sense and supply taps). `drc_check.py` passes them only because its PGND_FR entry names no part, so read them as not individually reviewed. G1, G4 and the W rows still pass.
- `--routed` keeps one FAIL that wiring cannot clear: `D.drc:clearance 18`, the 0.15 mm pad gaps of U8, U9 and U10 (explained in `drc_explained.json`, identical on the unwired board).

**Checks:** `--power` PASS, 0 FAIL. `--routed` 4 FAIL: the two U9 pins (R.net twice, D.unconnected once) and the clearance item above. `drc_check.py`: PASSED, 2 unconnected, parity 0. Pictures: `build/routed_top.png`, `build/routed_bottom.png`.
