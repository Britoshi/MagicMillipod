# Independent placement checker, MagicMillipod B.6

    KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
    $KP -I check_placement.py b6/design/placement.json [--verbose] [--json F] [--notes PLACEMENT_NOTES.md]
    $KP -I make_synthetic.py OUTDIR   # two made-up legal boards, 340 x 200 (Y_OFF 120) and 320 x 170 (Y_OFF 95), B.5 format, notes in synth_notes.md
    $KP -I prove_geometry.py          # 188 comparisons with KiCad and with hand-worked areas and widths
    $KP -I mutants.py                 # 68 planted errors, each must fail its own check; the control must be clean (~40 s)

**What it does.** It loads the real footprints through KiCad and puts every part itself from x, y, rotation and side. What the placement says about
its own pads, areas and sizes is recomputed and any difference is flagged (0f, 3g). One line per check: PASS/FAIL (gated), LOOK, OPEN, INFO (never
gated), the number, the limit and its source. Exit 0 only if every gated check passes.

**Checks.** 0 inventory | 1 Mega headers, holes, one Y_OFF | 2 jack and terminal edges, plug room, J8, J11 lane | 3 FET and U11 copper areas (645 on
each layer, 600 on the top), foreign pads, overlaps | 4 UV copper width per leg and layer (widest disc through, after other nets' pads and 0.25
clearance) | 5 jacks 15 mm from Q3-Q5 | 6 switching loop | 7 U7 cluster, FR_DRV_OUT <= 230, PGND_FR from Q8's source | 8 bypass distance | 9 guards |
10 sound board | 11 ICSP keep-outs, leads, clipped leads | 12 sides | 13 fuse, buttons | 14 clearances | 15 test points. Limits without a number
in the rules are labelled readings or information.

**What it cannot see.** Wires and vias: only drawn copper areas (undrawn PGND_FR is LOOK 7e; drawn, 7e only shows Q8's source pads and NT2 on one piece). Heights come from parts_mechanical.md, not 3D models.
Plug size 11 mm is NOT CONFIRMED. Real inductance, heat, EMC. Non-plated holes (H5-H8) over an ICSP keep-out (only leads count). A part turned 180 degrees consistently (U7, a resistor: no rule orients it) is invisible. A non-rectangular
board outline (it assumes 0..W x 0..H). The synthetic boards test the checker; they are not a design.

**Convention.** J13-J19 must be written side "top" (pins point down by themselves): "bottom" mirrors them and fails 1a (12c LOOK says so). Side "bottom" = turn by `rotation` as seen from the top, then flip left-right (SetOrientation, then Flip); proven in `prove_geometry.py`.
