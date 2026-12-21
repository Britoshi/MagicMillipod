# B.6 board notes (power stage), 2026-12-21

## 1. What each script does, in order (run from `b6/kicad/`, KiCad 10.0.9's Python)
1. `sh build.sh`: `make_footprints.py` / `check_footprints.py` (library, read only here), `make_schematic.py` (+ `sch_check.py`), `make_board.py` -> `build/unrouted.kicad_pcb` (169 parts at the frozen positions, no copper), ERC and DRC parity.
2. `make_power.py` reads `build/unrouted.kicad_pcb` and writes `magicmillipod_b6.kicad_pcb`. Stages: `stage_uv` (UV copper both layers + stitching vias), `stage_fridge` (fridge loop, 1.5 mm rule), `stage_wires` (hand-drawn short wires: NT1/NT2 links, GND and PGND_FR strip wires, gate wires of Q3/Q4/Q5, C18/D4 vias), `stage_drv` (the four wires at U7, see section 4; draws none by default), `stage_gnd` (GND fill both layers, stitching), `stage_silk` (labels). Then zones are filled, saved, loaded, filled again.
3. `drv_router.py`: 0.05 mm grid A* router used by `stage_drv` (every other net's copper is a wall; vias 0.6/0.3; result is checked by KiCad's DRC, not trusted).
4. Checks: `../tests/kicad/check_board.py magicmillipod_b6.kicad_pcb --power`, `drc_check.py build/drc_final.json` (after `kicad-cli pcb drc ... --refill-zones --schematic-parity`), `../tests/placement/reach.py ../design/placement.json` (runs on placement.json, so it cannot see copper or wires).

## 2. Measured gate figures (board as built, 2026-12-21)
- G1 (UV loop, per net, F.Cu / B.Cu): UV_IN 5.94, UV_IN_F 5.99, SRC_UV 4.56 / 5.50, UV_12V 4.24, UV_SW 4.49, PGND_UV 4.21 / 4.24 mm narrowest way (needs 4.2 split over both layers; all pass). Stitching vias 11 to 34 per pad.
- G2 (drain pads): outline joined 77 % Q3, 66 % Q4, 77 % Q5; copper round the pad 954 / 1195 / 746 mm2 on F.Cu, 940 / 1013 / 734 mm2 on B.Cu, 127 / 147 / 105 vias.
- G3: U11 tab 100 % joined, 1614 mm2 GND on F.Cu.
- G4 (fridge loop, needs 1.50): FR_IN 2.34, FR_IN_F 1.98, SRC_FR 1.80, FR_24V 4.70, FR_OUT_P 1.89, FR_SW 1.78, PGND_FR (Q8 to J3) 1.89 mm.
- G5: PGND_UV Q5 to NT1 1.83 mm, PGND_FR Q8 to NT2 0.98 mm (passes inside the check's tolerance; link vias 0.0319 mm2 against 0.0273 needed), each PGND net touches GND at its tie only. G10: NT1, NT2 are real net-tie footprints, 2.00 mm.
- G6: the J2, Q3, Q4, J7, Q5 loop is closed on its six nets, no GND in it. G7: the sound board's ground reaches J1 only through U5's ground pad.
- `--power`: 1129 checks, 0 FAIL, 14 not confirmed (all signal wires not drawn yet: VIN_SETUP, SRC_S, VIN_PROT, V8_REG U11 to D7, VIN_MEGA, +5V, +5V_SFX, SPK_P, SPK_N).
- FR_DRV_OUT length: not drawn, so none. Test route (section 4) was 134.8 mm, 0.4 mm wide, 2 vias (limit 230 mm, simulation 400 mm).

## 3. What the signal wiring must watch
- The W.GND check (U7.GND to J1.sleeve, 0.78 mm for 2 A) measures the GND fill's neck where the strip's GND wire (1.0 mm, x 95.4, turning west at y 75.0) enters the fill at x 86.8. Any wire that crosses the fill edge near y 75 to 79 cuts it: UV_DRV and FR_DRV did (0.61 and 0.53 mm). H12's courtyard (y to 75.0) and XF2 pad 1 stop the GND wire moving north or south.
- Keep the 0.97 mm gap under Q3/Q4/Q5 for the gate wires only. No top copper under J2 and J7. The strip x 94.7 to 97.25 is shared: GND, PGND_FR and what is left.
- U7's east side is walled by hand-drawn copper (section 4); redraw those wires before routing pins 5, 6 and 8.
- Silk: labels stay clear of pads and silk (stage_silk tests the board's own geometry); a jack, XF2 or SW2 label sits outside the part's body, the jacks' own + and - marks are in their footprints.

## 4. The four wires at U7: all stuck, with the smallest change for each
- **FR_DRV_OUT (U7.5 to R14).** Pocket round pin 5 is closed on top: west by the 1.0 mm GND link (x 96.9 to 97.9, y 35.5 to 39.0, to NT1.2), east by the UV_DRV_OUT wire (x 101.4, y 34.4 to 37.7) and R9.1, south by NT1.1 and its PGND_UV landing; the bottom there is UV copper. Second pinch: along the bottom edge the PGND_UV copper under J2 and the UV_SW copper under J7 end at y 96.1, the peg holes (x 93.0 and 112.0, y 97.25) leave no way between them and PGND_FR (y 98.95). Tested with `DRV_REROUTE=1 DRV_TRIM=1`: with the bottom copper edges cut back to y 95.35 (0.75 mm) and the three hand wires redrawn after FR_DRV_OUT, a 0.4 mm wire of 134.8 mm is found (0.3 mm if cut back only to 95.45). But the redrawn GND link then needs two vias (1.0 mm, 2 A): not acceptable, so the GND link needs a via array hop or U7 pin 3's link another way.
- **V8_REG (pins 1, 6, 8, C24, C25 to U11/C34).** Pin 1 cannot reach pins 6 and 8 on the top layer: the C24/C25 ground wire (x 98.0, y 32.3 to 35.5, and y 32.3 from x 98 to 102.5) and the GND link cut every way, the layer below is UV copper. Smallest change: C24 and C25 grounds returning through the bottom GND fill with their own vias, or the enable pins 1 and 8 tied elsewhere.
- **UV_DRV (pin 2 to R17.2, R18.1) and FR_DRV (pin 4 to R19.2, R20.1).** They route (0.25 mm, 2 vias each, down the bottom of the strip, back on top at x 96.3 and x 86.7) but cut the GND fill's neck (section 3) and gate W.GND fails (0.61 and 0.53 against 0.78). Smallest change: a second GND tie into the fill beside the first, or the two wires crossing the fill edge on the layer where the fill is not the GND return. `DRV_WIRES=UV_DRV,FR_DRV` draws them for a try.

### Brief I findings (2026-12-21, wires still NOT drawn; default board unchanged)
- FR_DRV_OUT needed two changes the earlier test did not name: (1) the UV_IN plate's west edge moved 1.4 mm east (UV_IN_SHAVE=90.95), because J2's lug pads (x 87.25 to 89.25) and the plate edge (x 90.0) leave 0.75 mm; (2) the bottom trim must be local (TRIM_LOCAL), the whole-length trim of 0.75 mm gives G1 PGND_UV 3.74 mm (FAIL). With both, FR_DRV_OUT routes (132 to 140 mm, 0.3 to 0.4 wide, 1 to 2 vias) and --power stays 0 FAIL.
- The router's GND_NECK box (83,72.5 to 90,77.5) and H12's courtyard (x 80.5 to 87.5, y 61 to 75) leave only y 77.6 and below for crossing into the GND fill; wires from the strip enter the fill there.
- The strip lane is the bottleneck. Between the GND wire (top x 95.4) and PGND_FR link (bottom x 94.55, then 95.4 from y 63) and PGND_UV (x 97.25) it is 1.8 mm wide at y 44-60 and 0.95 mm at y 63 to 76, on each layer; the top lane is closed at y 39-53.5 (PGND_UV plate x 95-97.25, y 44.5-53.5). West of it, shaving UV_IN_F gives lanes that dead-end at y 66 (GND wire and PGND_FR link wall them). FR_DRV_OUT (0.3), FR_DRV, UV_DRV and V8_REG together need about 1.7 of the 1.8 mm at y 44-60 and cannot swap layers (a via needs 0.6 mm).
- Slot under pins 4 and 5 (y 37.2 to 38.15) takes one 0.3 to 0.4 wire; the U7.3 to NT1.2 link must then go round the west of pin 4 (PLAN_S) or be a bottom-layer array.
- V8_REG: pins 1, 6, 8 join (bridge west of pin 7, 0.3 wide); C25.1 and C24.1 cannot join because the UV_DRV_OUT hand wire (x 101.4) fills the 0.73 mm between pin 6 and C25.1.
- Smallest bigger change (not made): the PGND_FR link at y 44.6 to 75.9 moved 1.0 mm west (or put on top between x 94.0 and 95.0 where it is free), or the PGND_UV top plate x 95-97.25, y 44.5-53.5 notched 0.9 mm, to give the strip a fourth lane; plus UV_DRV_OUT redrawn so C25.1/C24.1 join V8_REG.
- The DRV_* / PLAN_S / shave switches stay because the wires are not drawn by default.
