# Brief N: B.6 case (2026-12-21)

Read first: `b6/design/STEP2_BRIEF.md` (shared rules; they all apply). Paths are relative to ROOT.

## The board is frozen
`b6/kicad/magicmillipod_b6.kicad_pcb` and `b6/design/placement.json` are final for this step. Read them; never write them,
or anything else in `b6/kicad/` or `b6/design/`. If something does not fit, stop and report; do not move parts.

## You may write only
`b6/case/` (new), `b6/tests/case/` (new), and `SCRATCH/n/`.

## The job
Adapt B.5's case (`case/`: case.py, build.sh, render.py, README.md; `tests/case/`: run_checks.py, mutants.py, meshlib.py;
all read only) to B.6, made by one script from `b6/design/placement.json` and the board, like B.5. Two printed pieces (tray and lid)
unless B.6 needs otherwise; say why if so.

What is new in B.6, and must be read from the sources, not assumed:
- **It holds the ELEGOO Mega 2560 R3 under our 150 x 100 board** (a shield: our male headers plug down into the Mega).
  Mega outline, holes and the heights of its USB-B, DC jack and ICSP headers: `b6/design/FACTS.md` section 5,
  `PINS.md`, `parts_mechanical.md`. The Mega's measurements are NOT CONFIRMED on a real board; keep the margins visible.
- **The case covers the Mega's own DC jack** (decided by the owner). For **USB** access: follow what decisions.md and
  B.5's case did; if neither settles it, make no opening and list it as a question for the owner.
- **Openings and labels** for every jack and connector on the edges: J1, J2, J7, J3, J12 on the bottom long edge; J4, J5, J6, J8
  on the top long edge (positions from placement.json). Labels are the only guard against wrong plugs, so the checker must
  match each wall or lid label to the silkscreen name at its own opening, e.g. J7 "UV OUT 12V" and J12 "FRIDGE OUT 24V"
  (decisions.md 5.4).
- **VOL+ / VOL− (SW3, SW4)** sit on the board under the lid (decisions.md section 8); follow that.
- **Vents** over the UV section and the power jacks (decisions.md around 4.5: "The case vents ... must cover the jacks as well as the FETs").
- **Heights:** the sound board (U2) on **M2.5 x 11 mm nylon** standoffs, with its parts; F2 upright in XF2; the tallest parts. Every part clears the lid.
- Fixing: H9, H10 and H12 hold the board; H11 is a bare hole (no standoff).

## Checks
Like B.5: fit and clearance checks run on the meshes, plus planted faults that the checker must catch (at least a label
swapped between two openings, an opening moved off its jack, a part taller than the lid, a missing vent). Renders: top, both long
sides, and a view with the lid off, as PNGs in `b6/case/renders/`.

## Rules
- No `rm -rf` (ever, with or without arguments). Never delete a file you did not create.
- No installs or downloads of software. Python standard library (`python3 -I`); numpy is not installed.
- Stop rule: if one thing still fails after 5 attempts, stop and report; do not build a new tool around it.
- Keep scripts to about a minute.

## Done means
`sh b6/case/build.sh` makes tray.stl, lid.stl and the renders; `b6/tests/case/run_checks.py` passes; the mutants catch every
planted fault; `b6/case/README.md` lists every opening with its label, the print settings, and what is NOT CONFIRMED.
Report in under 400 words: files made, checks and results, open questions for the owner.
