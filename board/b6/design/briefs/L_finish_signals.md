# Brief L: finish the signal wires (U9 corner, same board every run, clean ground)

State after brief K, rebuilt by the main agent from scratch (`sh build.sh`, `make_power.py`, `make_signals.py`):
- `--power` PASS, 0 FAIL, 0 not confirmed.
- `--routed` 5 FAIL:
  - the two U9 pins (U9.8 SRC_UV, U9.5 UV_IN_F);
  - 18 `clearance` items at U8, U9 and U10;
  - 2 `starved_thermal` (U6.7, SW4.2);
  - 5 unconnected (the two U9 pins and three GND vias that hang on one layer).
- `drc_check.py` FAILED (the same items).
- **The result is not the same from run to run.** The helper's run gave 5742 segments and 869 vias; the main agent's gave 5842 and 863, and only the helper's passed `drc_check`.

## 1. Same board every run
Find what makes `make_signals.py` and `sig_router.c` give a different board each time, and fix it. Likely causes:
- Python set or dict order over strings. Hash randomisation is on, and `-I` ignores PYTHONHASHSEED.
- Anything timed or random in the C code.

Sort every collection that sets the routing order. Prove it with two full runs (`build.sh`, `make_power.py`, `make_signals.py`) whose sorted segment and via lists are identical, ignoring uuids.

## 2. The U9 corner: fixed wires in `make_power.py` (`stage_wires`)
Today GATE_UV runs (106.27, 9.74) → (111.2, 9.74) → (111.2, 11.82) → U9.6. That wire fences in U9's north and east sides. Replace it with the plan below.

Pads, for reference (mm):
- U9 at (109.0, 11.5), on top. Left column x 107.20–108.53: 1 UV_IN_F, 2 PGND_UV, 3 NC, 4 VCAP_UV. Right column x 109.47–110.80: 8 SRC_UV, 7 OV_UV, 6 GATE_UV, 5 UV_IN_F. Rows at y 10.53, 11.18, 11.82, 12.47.
- R6: 1 UV_IN_F x 107.80–108.83; 2 OV_UV x 109.62–110.65; both y 7.79–9.20.
- R7: 1 OV_UV x 112.05–113.08; 2 PGND_UV x 113.88–114.90; both y 7.79–9.20.
- C13: 1 OV_UV x 111.80–112.80; 2 PGND_UV x 113.69–114.69; both y 10.55–12.00.
- D17: 2 GATE_UV x 111.80–112.69, y 13.60–14.79.
- C12: 1 VCAP_UV x 107.94–108.94; 2 UV_IN_F x 106.05–107.05; both y 13.80–15.25.

Draw these as fixed tracks, all on top unless marked:

| Net | Width | Path |
|---|---|---|
| GATE_UV | 0.3 | Q3.4's west leg on x 106.27 now stops at y 6.95, then runs east along y 6.95 to x 113.48. The router joins Q4.4 to this line. |
| GATE_UV | 0.3 | (113.48, 6.95) south between R7's pads to y 9.6; jog to x 113.245; south between C13's pads to y 13.2; then to D17.2's centre. |
| GATE_UV | 0.3 | D17.2 west to (111.3, 14.2), north to (111.3, 11.82), west into U9.6. |
| OV_UV | 0.25 | U9.7 east along y 11.18 to C13.1. |
| OV_UV | 0.25 | R6.2 to R7.1 along y 8.49. |
| OV_UV | 0.25 | R7.1 south to C13.1 (x about 112.4). |
| UV_IN_F | 0.25 | R6.1 to U9.1 (straight down). |
| UV_IN_F | 0.25 | U9.5 south along x 110.14 to y 15.7, west to x 107.6, then to C12.2. |
| SRC_UV | 0.25 | U9.8 west to (109.0, 10.53), north to a via at (109.0, 9.74) (0.6 / 0.3). |
| SRC_UV | 0.3, **bottom** | From that via, north along x 109.0 to y 5.5, inside the SRC_UV bottom area. |

The main agent checked the clearances on paper against the pads above; the tightest is 0.27 mm, from the via to R6.1's corner. Check them against everything else on the board.
- If something you find blocks a step, move that step by up to 0.3 mm and say so.
- If it needs more, stop and report what blocks it.

The bottom SRC_UV wire cuts a slot about 0.7 mm wide and 4 mm long into whichever plane is there (PGND_UV or UV_12V). G1 must still pass. Report G1's PGND_UV and UV_12V numbers before and after.

## 3. Clean ground after KiCad's own refill
DRC refills the zones itself (`--refill-zones`). After that refill there must be:
- no `via_dangling`;
- no `starved_thermal`;
- no unconnected GND item.

Do the check on KiCad's own fill (pcbnew's ZONE_FILLER), not on your own idea of where the fill goes. Remove stitching vias that end up with nothing on one side. Add a via or a short wire where a pad's thermal spokes land on an island.

## 4. The 0.15 mm pad gaps of U8, U9 and U10
Gate G9 counts them as errors. Add a custom rule in whatever writes `magicmillipod_b6.kicad_dru`:
- clearance 0.15 mm between two pads of the same footprint;
- only for U8, U9 and U10.

The reason is already written in `drc_explained.json` (the first `clearance` entry). Nothing else in the rule file changes.

## Rules
- Brief K's rules still hold.
- Do not edit `drc_check.py`, `drc_explained.json`, `check_board.py`, any test, any limit or the netlist.
- `drc_check.py` now matches thin-wire (`track_width`) warnings by net. A thin wire on a net that is not listed fails it. If that happens, report the net, the pads and why; do not widen the list.
- **Stop rule:** at most 3 full runs on the U9 plan. If it still fails, stop and report.

## Done means
- Two full runs from scratch give the identical board.
- `check_board.py --routed`: 0 FAIL. `--power`: 0 FAIL, and G1 still passes.
- `drc_check.py`: PASSED, 0 unconnected, parity 0.
- New `build/routed_top.png` and `build/routed_bottom.png`.
- BOARD_NOTES.md section 5 brought up to date: method, widths, vias, length, and what changed for brief L.
- Two lines in PROGRESS.md.
