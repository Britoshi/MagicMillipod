# Independent checker for the B.6 board

Written before the board existed, from the datasheets and `b6/design/`. It reads nothing from `b6/kicad/`.

## Run

```
python3 b6/tests/kicad/check_board.py BOARD.kicad_pcb --unrouted   # parts and pads, under 1 s
python3 b6/tests/kicad/check_board.py BOARD.kicad_pcb --power      # + gates G1-G8, G10 and copper widths, 6 s
python3 b6/tests/kicad/check_board.py BOARD.kicad_pcb --routed     # + every net joined, KiCad's rule check (G9), 10 s
python3 b6/tests/kicad/mutants.py [--verbose]                      # planted faults, about 90 s; longer on a busy machine
python3 b6/tests/kicad/make_synthetic.py                           # rebuild the test board, about 45 s
```

Exit 1 on any FAIL. **NOTCONF** = could not be judged, a person must look. **INFO** = a figure without a limit.
`--verbose` prints passes too, `--json FILE` saves everything. The board file is never written to.

`pads.py` pad functions with datasheet and page; `copper.py` measures filled copper; `check_board.py` the checks;
`make_synthetic.py` + `router.py` a correct test board, **not for manufacture**; `mutants.py` the fault test, for that board only.

## Which net each gate measures

| Gate | Net and path | Limit |
|---|---|---|
| G1 | UV_IN J2 centre → XF2 · UV_IN_F XF2 → Q3 drain · SRC_UV Q3 → Q4 source · UV_12V Q4 drain → J7 centre · UV_SW J7 sleeve → Q5 drain · PGND_UV Q5 source → J2 sleeve | 4.2 mm on F.Cu **and** on B.Cu; vias at each SMD end for the bottom half |
| G2 | UV_IN_F at Q3 · UV_12V at Q4 · UV_SW at Q5 | 645 mm² on each layer, solid, no via in the pad |
| G3 | GND at U11's tab, F.Cu | 600 mm², solid |
| G4 | FR_IN J3 centre → F3 · FR_IN_F F3 → Q6 drain · SRC_FR Q6 → Q7 source · FR_24V Q7 drain → F4 · FR_OUT_P F4 → J12 centre · FR_SW J12 sleeve → Q8 drain · PGND_FR Q8 source → J3 sleeve | 1.5 mm |
| G5.link | PGND_FR Q8 source → NT2 · PGND_UV Q5 source → NT1 | 1.0 mm, vias for 2 A |
| G5 | PGND_UV and PGND_FR against GND | one touch each, at NT1 and NT2; tie 1.0 mm wide |
| G6 | the six G1 nets | complete without GND |
| G7 | GND of U2 → U5's ground pad → J1 sleeve | no other way |
| G8 | UV_SW, FR_SW against U2, SPK_P/N, SFX_*, +5V_SFX | not under U2; gaps reported |
| W | all other supply, return and speaker paths, D4, D8, C15-C17 (table `WIDTHS`) | IPC-2221, 10 °C, 1 oz |

G4, G5.link and W take both layers together and also look at the copper that crosses each end pad's outline (`.land`)
and at the vias of a layer change (`.vias`).

## What the board must provide

- References and net names as in `netlist.json` (a leading `/` is fine). No footprint for F2.
- Datasheet pad numbers on ICs, SW2, the OKI modules and connector rows; pad 1 or K = cathode, 1 or + = plus.
  Jacks, FETs, U11, U2, XF2, the buttons and the Mega headers are found by position.
- J13-J19 on B.Cu, or with the word "underside" in a field. J9 marked "do not populate". H1-H12 as footprints
  with a hole; H11 is the bare one without a standoff (left out with a board text "H11 dropped" it is NOTCONF, without one FAIL).
- Polarity and pin 1 marks on the silkscreen. NT1 and NT2 as real net-tie footprints.
- A bottom-side rule area that forbids footprints over the ICSP header.
- Fresh zone fills: save, **load again**, fill, save. A fill made on a board just built in memory differed by 2 to 4 %.
- The `.kicad_sch` beside the board with the same name; a written reason on every KiCad exclusion; electrical rules at "error".

## My readings, where the documents give no number

- **Width** = the widest disc that can travel from pad to pad. Parallel necks are not added up (strict side).
- **Drain area** counts copper joined without a neck under 4.2 mm, not under J2 or J7, and only if 60 % of the pad's outline is joined.
- **G7**: with U5's ground pad taken away, no ground pin of U2 may still reach J1's sleeve.
- **"At" a part** = closer to it than to the other parts on that net a capacitor or tie could serve (table `NEAR`).
- Changed after the first run on my own board: this "at" rule (it compared with every part on the net and refused C24 and C34 against
  D7), and stricter checks of landings, of nets KiCad rewrites and of H11. No limit was moved.
- **Landing** = both layers together, at least the width the path needs. **Vias** count with 18 µm of plating.

KiCad changes the net of a track that crosses other copper when it *opens* a file, and its own rule check then misses the
conflict. This checker goes by the nets written in the file (`R.file_nets`, `R.short`).

## Not covered

- A mistake in `pads.py` itself: the test board is built from the same tables. KiCad's own footprints agree in 17 cases;
  nothing independent confirms the GlobTek jacks, PJ-031DH, XF2 or the sound board.
- Part bodies, heights and collisions, heat, the plug's fit, silkscreen wording, the second ICSP header's place.
- Not confirmed from a maker's sheet: which LED lead is the cathode; whether the jacks' case lugs join the sleeve;
  J10 (Phoenix refused access); J4's own 4-pin sheet (the 3-pin one was read). Sources: the `src` notes in `pads.py`.
