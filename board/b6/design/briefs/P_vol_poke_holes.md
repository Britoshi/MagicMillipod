# Brief P: poke holes for VOL+ and VOL− in the case lid (2026-12-21)

The owner, 2026-12-21: "Yes, add poke holes" (to: add two small poke holes in the lid for VOL+ / VOL−?).
Read first: `b6/case/README.md`, `b6/case/case.py`, `b6/tests/case/run_checks.py`, `b6/tests/case/mutants.py`. Paths are relative to ROOT.

## What to make
- **Two holes through the lid top**, one over SW3 (VOL+) and one over SW4 (VOL−), centred on each button's body, worked out
  the same way as the STAFF hole over SW1 (`parts[ref]["body"]` centre in `derive`). Diameter **5.0 mm**: a pen refill, a small
  screwdriver or a straightened paper clip goes in. (STAFF's is 7 mm; the two buttons are only 8 mm apart, so 5 mm keeps a web.)
- **A guide tube under each hole**, so whatever goes in lands on the button: the button top is about 23 mm below the lid.
  Inner 5.0 mm, wall 1.2 mm, from the lid's underside down to **3.0 mm above the button top** (button height from
  placement.json). The two tubes may join where they touch. The lid prints top-down, so the tubes grow up from the top: no supports.
  Before fixing the tube length: every part whose body comes within the tube's outer radius + 1.0 mm must end at least 1.0 mm below
  the tube's end. If one does not, end the tube 1.0 mm above that part instead and report which part and the new length.
- **Labels** "VOL+" and "VOL-" on the lid top, same font, size and reading direction as the other lid labels, each next to its
  own hole, clear of every hole, vent and other label by the existing rules. Let the vents re-plan around the new holes.
- Put the two holes in `P["top_holes"]` (or beside it) so everything that already respects the STAFF and PWR holes respects these.

## Checks (add to run_checks.py; keep the 19 existing ones passing and unchanged)
1. Both holes are on the lid, within 0.3 mm of their button's centre, at least 4.8 mm clear all the way from the lid top to the
   tube's end (a straight drop from above reaches the button top with nothing in the way).
2. Each tube's end is at least 1.0 mm above every part under or beside it, and not lower than 3.0 mm above the button top.
3. Both labels are there and read the right text.
Add planted faults to mutants.py, each caught by the named check: a hole left out; a hole moved 2 mm; a tube 4 mm too long
(reaching the button); a label left out. All 12 existing faults must still be caught.

## You may write only
`b6/case/` (case.py, kernel.py if needed, build.sh, README.md, the STL files, case_manifest.json, renders), `b6/tests/case/`,
and `SCRATCH/p/`. Nothing in `b6/kicad/` or `b6/design/`.

## Rules
- No `rm -rf`, ever. Never delete a file you did not create. No installs, no downloads.
- Never make an existing check or limit weaker.
- Stop rule: one thing still failing after 5 attempts, stop and report.
- Blender: `/Applications/Blender.app`, headless through `b6/case/build.sh`. You are the only one using it.

## Done means
`build.sh` exits 0; `run_checks.py` all pass (19 old + the new); `mutants.py` catches every fault (12 old + 4 new); you looked at a
render of the lid top and one from below the lid showing the tubes; README lists the new holes and drops "No openings for VOL+ and VOL-".
Report in under 250 words: hole positions, tube length, anything nearby that limited it, every check result, anything not done.
