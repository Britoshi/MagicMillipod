# Brief O: tooling holes and vias off the soldered pads, in one rebuild (2026-12-21)

The owner approved the board and the case on 2026-12-21 ("Approve, do the fixes"). These two fixes are the only changes.
Read first: `b6/design/STEP2_BRIEF.md` (shared rules), `b6/kicad/BOARD_NOTES.md` section 5, `b6/kicad/fab/README.md`.
Paths are relative to ROOT.

## Fix 1: three tooling holes for JLCPCB Economic assembly
JLCPCB: "For Economic PCBA type, tooling holes are a must": 1.152 mm round non-plated holes with 0.148 mm solder-mask
expansion, two or three, in opposite corners, away from traces
(https://jlcpcb.com/help/article/How-to-add-tooling-holes-for-PCB-assembly-order).

| Ref | Centre (mm, board frame, y down) | Notes (measured by the main agent on the current board) |
|---|---|---|
| TH1 | (2.1, 7.2) | GND fill on both layers here; nearest via 1.14 mm from the hole edge |
| TH2 | (142.8, 2.1) | no copper near; H2's hole 1.55 mm away |
| TH3 | (147.9, 92.8) | no copper near; H4's hole 1.55 mm away; UV_12V fill ends at y 89.5 |

Each: an NPTH pad, drill 1.152 mm, mask opening 1.448 mm (0.148 expansion), and a **copper-free disc 2.5 mm across on both
layers** (a keep-out in the footprint, so the fills stay away). Footprint attributes: board only (not in the schematic),
excluded from the BOM and the position file. Made in `make_board.py` from one short list with these three rows and a comment
citing the JLCPCB page. A spot may move by up to 0.3 mm if the rules force it; otherwise stop and report.

## Fix 2: no via in or touching a factory-soldered pad
Measured on the current board (via hole reaching into the pad copper):

| Pad | Net | Via (centre, size) | Placed by |
|---|---|---|---|
| Q8 pad 5 | FR_SW | (137.95, 83.30), 0.6 / 0.3, hole wholly inside | make_power.py |
| Q6 pad 5 | FR_IN_F | (129.30, 66.10), 0.6 / 0.3, centre inside; third via of `vrow('FR_IN_F', 129.3, 63.7, 3, 0, 1.2)` | make_power.py |
| Q1 pad 5 | VIN_SETUP_F | (10.50, 87.15), 0.8 / 0.4, rim touches | make_signals.py |
| Q2 pad 5 | VIN_PROT | (37.15, 92.00), 0.8 / 0.4, rim touches | make_signals.py |
| Q2 pad 1 | SRC_S | (31.55, 91.15), 0.8 / 0.4, rim touches | make_signals.py |

**The rule, for every via on the board:** its copper stays at least 0.1 mm from the copper of every pad of every
factory-soldered part (the 77 SMD parts; footprints with the SMD attribute), whatever the nets. A via that joins such a pad
reaches it by a short track.
- make_power.py: move the two vias. Keep each via count and keep them in the same copper on both layers.
- make_signals.py (and sig_router.c if needed): forbid via positions that break the rule, for every net, the GND stitching included.
- Add a check to `b6/kicad/fab/check_fab.py` that fails on any via breaking the rule, and one that checks the three tooling
  holes (count, 1.152 mm, NPTH, no copper within the 2.5 mm disc, mask opening). Add a planted fault for each to
  `fab_mutants.py`: a via in Q8's pad, a missing tooling hole, a tooling hole drilled 1.0 mm.

## You may write only
`b6/kicad/make_board.py`, `make_power.py` (the two vias only), `make_signals.py`, `sig_router.c`, the generated board and
`build/`, `b6/kicad/fab/` (the two new checks and mutants, then a fresh export), `BOARD_NOTES.md`, `PROGRESS.md`,
`b6/kicad/fab/README.md`, and `SCRATCH/o/`.
`b6/tests/kicad/check_board.py` only if it reports the new tooling holes as unknown parts: then teach it to accept exactly
board-only footprints named TH1 to TH3 that are 1.152 mm NPTH holes with no copper, nothing broader, and say so.
Never: placement.json, netlist.json, decisions.md, drc_explained.json, any limit, any existing check made weaker, the case.
If KiCad's rule check reports anything new, stop and report it; do not explain it away.

## Rules
- No `rm -rf` (ever, with or without arguments). Never delete a file you did not create.
- No installs, no downloads, no accounts. Python standard library or KiCad's Python.
- Stop rule: one thing still failing after 5 attempts, stop and report. At most 4 full runs (build.sh, make_power, make_signals; about 7.5 minutes each).
- The board must stay **the same on every run**: keep the content-made UUIDs working for the new footprints.

## Done means
- Two full runs from scratch give a byte-identical board.
- `check_board.py --power`: 0 FAIL, and G1 still 4.2 mm or more on each layer (give the PGND_UV and UV_12V numbers).
- `check_board.py --routed`: 0 FAIL. `drc_check.py` on the finished board: PASSED, 0 unconnected, parity 0.
- `make_fab.sh`: exit 0 with the two new checks; `fab_mutants.py`: every planted fault caught, the three new ones included.
- No via within 0.1 mm of a factory-soldered pad, anywhere (give the count of vias checked).
- BOARD_NOTES section 5, PROGRESS and the fab README say what changed.
Report in under 300 words: what changed, every check and its result, anything not done.
