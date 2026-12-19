# Placement checker: handover, 2026-12-18 (brief: `b6/design/briefs/D_placement_checker.md`; how to run: `README.md`)

## State
- `check_placement.py` follows the Settled answers (FR_DRV_OUT <= 230, U11 gated on the top layer, H11 a bare hole that must be placed, C8 at the
  sound board's Vin, bodies under it <= 8.0 and nothing under the battery end, copper clearance 0.25). 59 gated checks pass on both synthetic boards (B.5 format, 8 LOOKs: 3g no sizes listed, 5b, 6a loop 51 nH, 7c, 7e PGND_FR undrawn, 8b C8 admitted, 10i USB 4.1, 14h H10).
- Proven: `prove_geometry.py` 188 of 188 agree with KiCad (rotations 0/90/180/270/30, top and bottom, courtyards) and with hand-worked areas/widths
  (incl. the 4.25 strip beside Q5's gate pad: measured 3.00). `mutants.py`: 68 of 68 planted errors caught by the intended check, control clean.
- Not run on a real `placement.json` yet (none existed). Run it, then read every LOOK.

## Changed from the first version, and why
- 7d is now gated at 230 (straight line = least it can be); new 7e (PGND_FR copper must start at Q8's source pads, LOOK if undrawn).
- 10c/10d: 8.0 and "no part at all" under the battery end (settled 5). 3d: U11 gate top layer only; bottom reported.
- 10e gates only the USB lane (nothing over 9 mm between socket and edge); the 3 mm "distance to edge" had no number in the rules, so it is INFO 10i (brief D).
- 14g: the sound board floating 11 mm up may hang over H9-H12's rings (screw heads are ~3 mm); reported as LOOK 14h. Own holes H5-H8 and other parts unchanged.
- Side "bottom" is now mirrored in the geometry (was ignored). J13-J19 must be "top". 3g/3i use 0.25 (settled 8). New 8d: C8 nearer U2 Vin than any other chip supply pin (a reading). The notes file for the synthetic boards is `synth_notes.md`, passed with `--notes`.

## Finding for the placer (not in the sources; found by hand over three positions, not by a scan)
At rotation 0 I found no position of the sound board that satisfies all of these together: both ICSP keep-outs (no lead over them), H5-H8 not touching H9/H10's
7 mm rings, the module body 1 mm inside the board, and C8 within 5 mm of Vin (J13's pin row is 3.3 mm above the module's top pad row). The synthetic board
uses USB 4.4 mm inside the edge, holes at x_mega 53 above H10, and C8 10.6 mm from Vin stated in the notes. Decide whether USB 3 mm or C8 5 mm gives way.

## Commands and ids
See `README.md`. Ids: 0a-0g, 1a-1f, 2a-2f, 3a-3j, 4a-4g, 5a-5b, 6a-6c, 7a-7e, 8a-8c, 9a-9b, 10a-10i, 11a-11f, 12a-12c, 13a-13b, 14a-14h, 15a, 16a.
`-I` drops the script's folder from `sys.path`: insert it before `import check_placement`. Use `/bin/ls`. The wx "assert traits" line is harmless.

## Still open
- Readings with no number in the rules: 2a-2c, 3f, 7a, 7b, 9a, 10b, 14h. Plugs 11 mm wide (B.5, NOT CONFIRMED).
- Copper clearance 0.25 is also printed at 0.20 and 0.30 (3j). Loop inductance (6a) is information only.
- Contradictions still in the sources: ICSP leads (decisions 10 allows 1.5 clipped, settled 3 none: used none); brief D names `b6/kicad/area_budget.py`, it is in `b6/design/`.
