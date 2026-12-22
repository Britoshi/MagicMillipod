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


## 5. Signal wiring (brief K, finished by brief L, `make_signals.py`, 2026-12-21)
**Result: every connection is drawn.** DRC on the finished board: 0 unconnected, parity 0; left are warnings only (141 `track_width`, 10 `silk_overlap`, 4 `silk_over_copper`). `--routed` PASS 1260 checks, 0 FAIL; `--power` PASS 1153 checks, 0 FAIL, 0 not confirmed; `drc_check.py` PASSED.

**Method.** `sig_router.c` (compiled into `build/` with clang on each run): 0.05 mm grid, A*, negotiated congestion (PathFinder, McMurchie and Ebeling 1995). It starts from `build/power.kicad_pcb` (a copy of make_power's board), so it can be rerun. A full run (build.sh, make_power, make_signals) took 14 minutes on this Mac with two running side by side (brief O).

**Widths** (stage 1, mm; needed by IPC-2221 in brackets): VIN_SETUP and VIN_SETUP_F 2.5 (1.37); SRC_S 2.0 (1.37); VIN_PROT to U3 and U5 1.5 (0.67), to U11 1.0; V8_REG 0.8 and 0.5; VIN_MEGA 0.8; +5V 1.5 (0.41); +5V_SFX 1.2 (0.30); SPK_P and SPK_N 0.6 (0.14); GND U3 to J4/J6 1.5 / 1.0 (0.41); sound return U2.2 to U5.2 0.6 (0.30).
Stage-1 vias are 0.8 / 0.4 mm, in groups of 2 to 4 where one barrel is not enough. Everything else: 0.25 mm tracks, 0.6 / 0.3 vias. Signal-to-signal clearance ends at 0.20 mm (the board rule), not 0.25.

**Totals:** 885 vias on the board (596 from make_power); 4.46 m of track (0.65 m from make_power).

**What brief L changed.**
- *Same board every run.* KiCad saves items in UUID order and breaks ties between zones of equal priority by UUID, and make_power's UUIDs are new every run. `make_signals.py` now gives every item a UUID made from its content (`fixed_uuids`), refills from the re-read file (`save`), and sorts what it hands the router. Three runs from build.sh and two more from make_power gave a byte-identical `magicmillipod_b6.kicad_pcb`. The router's input is still not always the same: in two dumped runs the first 22 router jobs matched and job 23 (a late GND join) differed in filled-outline points (for example 192 against 191); the cause is not found and the board came out the same. make_power's own output still differs from run to run in its filled areas (for example FR_IN top 13.36 or 14.29 mm2, bottom PGND_UV 1215.3 or 1217.8 mm2): use the board only after make_signals.
- *U9 corner* (`stage_wires`): fixed wires as in brief L, no step moved. GATE_UV runs along y 6.95 and between the pads of R7 and C13 to D17.2; OV_UV, UV_IN_F and the SRC_UV escape (via at 109.0, 9.74, then bottom to y 5.5) are drawn too. G1 is unchanged by it: PGND_UV 4.21 / 4.24 mm, UV_12V 4.24 / 4.24 mm (needs 4.2 split over both layers).
- *Ground*, judged on KiCad's own fill: GND vias with copper on only one layer are removed (2: at 63, 57 and 75, 51), and a fill island that hangs on one through-hole pad gets a via where one fits. Two islands have no room for one (near 40.6, 53.5 and 55.4, 75.9); the DRC reports nothing for them.
- *Rule* "SOT-23-8 pad gaps" (in `make_board.py`): 0.15 mm between two pads of U8, of U9 or of U10. The `.kicad_dru` beside the board is a copy of the generated `build/unrouted.kicad_dru` (make_board leaves it alone once the board exists).

**Unusual, to know:**
- Every GND pad has its own 0.25 mm wire as well as the fill, because the signal wires cut the fill into pieces.
- No wire or via of GND crosses the edge of the sound ground pour (gate G7).
- Pads U6.1, U6.10, JP1.2, R27.2, SW3.2, SW4.2, C28.2, C29.2 keep 0.6 mm extra room round them (thermal spokes).
- The `track_width` warnings are all on UV_POWER / FR_POWER nets or PGND (thin sense and supply taps). `drc_check.py` passes them by net name, so read them as not individually reviewed. G1, G4 and the W rows pass.

Pictures: `build/routed_top.png`, `build/routed_bottom.png`.

### Brief O (2026-12-21): tooling holes, and no via within 0.1 mm of a factory-soldered pad
**Tooling holes** (JLCPCB Economic assembly, [page](https://jlcpcb.com/help/article/How-to-add-tooling-holes-for-PCB-assembly-order)): TH1 (2.1, 7.75), TH2 (142.25, 2.1), TH3 (147.9, 92.25): 1.152 mm non-plated, mask opening 1.448, a 2.5 mm copper-free disc on both layers; board only, out of the BOM and position file (`make_board.py`). The brief's spots (2.1, 7.2), (142.8, 2.1), (147.9, 92.8) made KiCad report `npth_inside_courtyard` with H1, H2 and H4 (centres 3.72 mm from H, 4.12 needed); moved along the board edge to 4.20 (the main agent's approval). One GND stitching via, at (3, 9), is no longer placed (it would reach into TH1's disc).
**The via rule:** via copper at least 0.1 mm from the copper of every pad of every SMD-attribute footprint, whatever the nets. The brief's list of five counted only holes reaching a pad; copper to copper there were 19 (11 from make_power, 8 from make_signals).

| make_power via | From | To | mm |
|---|---|---|---|
| FR_SW, Q8 pad 5 | (137.05, 83.30) | (136.85, 83.00) | 0.36 |
| FR_SW, Q8 pad 5 | (137.95, 83.30) | (136.85, 83.82) | 1.22 |
| FR_SW, Q8 (did not break the rule; moved to make room, drills 0.5 apart) | (137.05, 84.20) | (137.15, 84.57) | 0.38 |
| FR_SW, Q8 pad 5 | (137.95, 84.20) | (137.95, 84.27) | 0.07 |
| FR_IN_F, Q6 pad 5 | (129.30, 66.10) | (128.89, 66.10) | 0.41 |
| SRC_FR x3, Q6 pads 1-3 | (130.4 / 131.4 / 132.4, 69.10) | y 69.20 | 0.10 |
| SRC_FR x3, Q7 pads 1-3 | (135.55, 65.4 / 66.4 / 67.4) | x 135.38 | 0.17 |
| UV_DRV_OUT, U7 pad 7 (its two tracks follow) | (101.35, 34.25) | (101.46, 34.25) | 0.11 |

A first try with one Q8 via east of the FR_SW square narrowed FR_OUT_P (G4) from 1.89 to 1.77 mm, so all four stay in the square.
**Stage-1 vias by net, before to after:** SRC_S 7 to 8, +5V_SFX 1 to 2, VIN_PROT 4 to 4, VIN_SETUP 4 to 4, VIN_SETUP_F 4 to 4.
**Results:** two from-scratch runs byte-identical (sha1 `9ff09e8f6608cdddcd478a7c870336401f9421a1`). `--power` 1153 checks 0 FAIL, `--routed` 1260 checks 0 FAIL; G1, G2 and G4 figures are the same as on the finished board before this change (PGND_UV 4.21 F / 4.24 B, UV_12V 4.24 / 4.24). DRC 0 unconnected, parity 0, the same 155 warnings. Nearest via to a factory pad: 0.108 mm. Copper nearest each tooling hole edge: TH1 0.67 (GND), TH2 0.92 (SRC_UV), TH3 3.08 (FR_SW).
**make_signals.py:** vias keep 0.15 mm from factory pads (router walls for vias only, and `via_fits`); footprint rule areas are walls too. A stage-1 via group that loses spots to the rule searches further out (no more than half the track width) and takes the fullest of a few sweep orders.
