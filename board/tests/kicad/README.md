# Independent board check (tests/kicad)

These scripts check the MagicMillipod carrier board file (`.kicad_pcb`). The checks compare it with
the design data (`design/netlist.json`, `design/placement.json`,
`tests/numbers/RESULTS.md`) and with datasheet facts copied by hand from
`design/parts_mechanical.md`. They are written without reading the board generator
(`kicad/make_board.py`, `make_footprints.py`, `drc_check.py`, `pinmap.json`). That way a
mistake in the generator is not copied into its own test.

Both scripts start KiCad's own Python (`/Applications/KiCad/KiCad.app/.../python3`) for
themselves. They also need `kicad-cli` at `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`.

## Commands

```
python3 tests/kicad/check_board.py kicad/build/unrouted.kicad_pcb
python3 tests/kicad/check_board.py kicad/magicmillipod.kicad_pcb --routed      # once routed
python3 tests/kicad/mutants.py                                                 # planted faults
python3 tests/kicad/mutants.py kicad/magicmillipod.kicad_pcb --check-args=--routed
```

`check_board.py` options:

| Option | What it does |
|---|---|
| `--routed` | Every DRC unconnected item becomes a failure. Use it when the board is routed. |
| `--json FILE` | Writes every result, with its stable check ID, to FILE. |
| `--workdir DIR` | Sets the folder for the staged copy. Default: a new temp folder. |
| `--no-drc` | Skips kicad-cli. |
| `--lead-measure diagonal\|width` | Chooses how a square or rectangular lead is sized for the drill rule. See below. |
| `--verbose` | Prints passing lines too. |

`check_board.py` exits 0 only when no check fails. Results are PASS, FAIL (counts against the exit
code), NOTCONF (could not be confirmed from the data available, printed but not counted) and INFO.

## The board files are never written

The board, its `.kicad_pro`, its `.kicad_dru` and the `fp-lib-table` are copied into the work folder. In
the copied table, `${KIPRJMOD}` is rewritten to the original folder, so the project library still
resolves. pcbnew and kicad-cli only ever open the copy: kicad-cli writes a `.kicad_prl` beside
the board it checks. The input files are hashed before and after the run (check `Z.inputs_unchanged`).

## Check groups

### A. Read-back

1. Every netlist part is on the board, with no extra parts. The refs, values and DNP flags must
   match `fitted`: J9 is present but DNP, and H1-H8 are present (W1 is deleted in rev B.5).
2. Every part is on the top side.
3. Every placement pin has exactly one pad within 0.05 mm of its `placement.json` coordinate. That
   pad carries the netlist net, or no net for an unconnected pin.
4. No pad is left over.
5. No pad carries a net that is not in the netlist, and every netlist net has a pad.
   - KiCad gives each unused pin its own net, named like `unconnected-(U2-BUS-Pad3)`. This is
     accepted only on a pin the netlist leaves without a net. The name must be exactly
     `unconnected-(REF-PIN-PadN)` or `unconnected-(REF-PadN)` for that pad.
   - Each such net must be on exactly one pad of the board.
   - No track, via or copper zone may carry such a net.
   - A pin that the netlist gives a real net must carry exactly that net.
6. Pads of different nets do not overlap on either copper layer. This uses KiCad's own pad
   polygons.

### B. Geometry

1. The Edge.Cuts outline is exactly four lines and four R2 arcs: 150 x 100 with a radius of 2.
   It is one closed outline.
2. H1-H8 are at their placement positions, as unplated holes with the placement drill: M3 is
   3.2 mm and M2.5 is 2.7 mm.
3. For each hole, the clear circle from `placement.json` (`clear_diameter`, less 0.05 mm for the
   polygon) lies inside rule areas on F.Cu and B.Cu. Those rule areas forbid tracks, vias and
   zone fill.

### C. Footprints against datasheet facts

Each item prints CONFIRMED with the fact it used, or NOTCONF with the reason.

- **TO-220 (Q1-Q3):** The pad numbers are G=1, D=2, S=3. The tab side comes from two outline
  cues: the body depth on each side, and the tab strip line. Seen from the printed front, the
  legs must read G, D, S. The tab side must agree with `placement.json`.
- **Diode bands:** The band marks must sit toward the K pad on both silk and fab.
- **Electrolytic `+` marks** must sit beside the `+` pad.
- **LED flat** must sit on the K side.
- **U3:** The holes must form one 2.54 mm row in the order PG, EN, VIN, GND, VOUT.
  - The 10.9 x 9.3 Murata outline must be centred on GND, with the front 3.7 mm from the row.
    Seen from the front, the pins must read VIN, GND, VOUT.
  - The 17.78 mm square Pololu outline must read PG to VOUT left to right in its top view.
- **U1 Pico, U2 Audio FX Mini, U4 DIP-14 and the J1 and J7 barrel jacks:** Each footprint is fitted
  rigidly to the datasheet top-view coordinates, with no mirror allowed.
  - Then the USB end, the pin-1 notch or the jack face is moved by the same fit. It is checked
    against the footprint drawing and `placement.json`.
  - For U4, the /OE pins 1, 4, 10 and 13, plus VCC, GND and each buffer's A/Y pair, are
    checked against their nets.
  - For J1 (Würth 694106301002, `parts_mechanical.md` 6a) and J7 (694108301002, 6a-2, the
    2.5 mm-pin member with the same hole pattern), each slot's position and direction against
    the plug axis are checked. A slot may be enlarged by up to 0.3 mm but never shrunk, and its
    copper must stay at least the Würth pad size. The slot's clearance to the tab is judged by
    `C.drill:J1.n` / `C.drill:J7.n`.
  - The footprint must be the jack's own part (its name holds the Würth number): J1's 2.1 mm-pin
    part in UV OUT would take the 12 V adapter's plug.
  - Nets: J1 centre VIN_RAW, sleeve GND; J7 centre UV_LIGHT_P, sleeve UV_LIGHT_N. `C.jack:J7.sleeve`
    reads J7 pin 2's pad on the board: it must be UV_LIGHT_N (Q2's switched minus), never GND.
- **JST XH (J3, J8):** Looking at the slotted face, pin 1 is on the right.
- **Pluggable headers (J4-J6, J11):** The open face is the 8.0 mm side. Facing it, hole 1 is at
  the left.
- **Screw terminals:** The wire-entry face is 4.6 mm from the pin row and the back is 5.2 mm.
- **Switches:** In the SW1 tactile switch, the same-net holes are the 6.5 mm pairs that are
  joined inside the part. In the SW2 DIP switch, each A hole sits opposite its B hole, 7.62 mm
  apart.
- **JP1 and JP3:** The common pad sits in the middle.
- **Drill rule:** The smallest drill of each part must be at least its lead size plus 0.2 mm,
  with a 0.01 mm rounding allowance.
  - Lead sizes are the maximum figures in `parts_mechanical.md`.
  - A round lead is sized by its diameter.
  - A square or rectangular lead is sized by its **diagonal** by default. That is its largest
    cross-section, and the practice in IPC-2222 and the KiCad library. `--lead-measure width`
    uses the larger side instead.
  - Both margins are printed either way.
  - Parts with no lead size in the data are listed as NOTCONF: resistors, ceramic caps, C2, C5,
    LED1, F2, the U1/U2 socket tails, and the J1 and J7 terminal thickness.
  - Drills that differ from the `placement.json` pin drill fields are INFO, not failures,
    because those fields are planning values. They are printed as one table at the end of the
    report.

### D. Copper widths

1. Currents are read from `tests/numbers/RESULTS.md`:

   | Nets | Row and current |
   |---|---|
   | VIN_RAW | 18.24 (8 A: rev B.5 input, F1 + F2 hold at 23 C) |
   | VIN_FUSED, +12V | 18.25 (3 A), and not less than 13.25 |
   | UV_PSU_P, UV_LIGHT_P | 18.26 (5 A), and not less than 13.24 or the brief's 5 A |
   | UV_LIGHT_N | 18.27 (5 A), and not less than 13.24 or the brief's 5 A |
   | GND | 18.24 (8 A; information only: GND is carried by the pours) |
   | SPK | 13.17 (2.237 A) |
   | +5V | 8.10 (1.685 A) |

2. The IPC-2221 width is recomputed for an external layer, 1 oz copper and a 10 C rise:
   I = 0.048 dT^0.44 A^0.725.
3. Each net's effective net class must be at least that width.
4. GND must have pours on both copper layers. After the zones are refilled, DRC must show no GND
   unconnected item. This is gated even before routing.
5. Every track segment on a power net must be at least its width, or lie inside a filled zone of
   its own net.

### E. Silkscreen

- These board-level silk texts must be present, after whitespace is normalised:
  - "UV OUT" and "5.5x2.5" (exact)
  - "rev B.5" (substring)
- None of rev B.4's W1 texts may be back ("W1", "UV SUPPLY ...", "ONE SUPPLY"), and there is no
  W1 part (`E.text:noW1`).
- Every label in `placement.json` must have its own text, within 10 mm of its part or its edge
  position.
- Footprint texts such as GND inside U2 and U3 do not count.

### F. DRC

The board copy is checked with this command:

```
kicad-cli pcb drc --format json --severity-all --refill-zones
```

- Counts are printed by type and severity.
- Every error-severity violation fails, with one exception. A courtyard overlap is accepted only
  for a pair that `placement.json` declares under `"ganged"` with a reason. Today that pair is
  J2/J10. The overlap must also be no deeper than the declared `courtyards_overlap_by` plus
  0.05 mm. Any other overlap fails.
- Unconnected items fail only with `--routed`.
- The check also fails if the project downgrades a core rule from error (clearance, shorting,
  courtyards, edge clearance and others).
- Stored DRC exclusions are counted.

## Planted faults (mutants.py)

1. The script copies the board into its own folder for each fault. The default folder is
   `SCRATCH/mutants`, and an earlier run there is moved
   to the Trash.
2. It plants one fault per copy. Each edit runs in a separate KiCad process.
3. It runs `check_board.py --json` on each copy.
4. It compares the failing IDs with those of an untouched control copy that was loaded and saved
   the same way.

A fault is CAUGHT when it adds a new failing ID in the group it targets. Some faults need a part
whose check is clean in the control. Each such fault lists candidates and takes the first clean
one, so the test still means something while the board has unrelated failures.

The faults cover all six groups:

- A: an `unconnected-(...)` net on a pin that has a real net, two pads sharing one
  `unconnected-(...)` net, a track touching an unused pad, a duplicate reference, swapped nets, a TO-220 turned 180 degrees, a part moved 0.3 mm, a deleted part, a bogus
  net, an electrolytic fitted backwards, a part flipped to the bottom side, two Pico pads swapped,
  overlapping pads, and an unfitted part made fitted.
- C: a drill 0.3 mm smaller.
  - The polarity mark, band, LED flat, TO-220 tab, U3 outline, U4 notch or pluggable open face
    is turned round while the copper stays the same.
  - The Pico pad numbers are swapped.
  - The jack slot is turned, on J1 and on J7.
  - J7's pin 2 joined to GND (caught by `C.jack:J7.sleeve`).
  - J7 given J1's 2.1 mm-pin footprint.
- B: a keep-out removed, a hole moved, an M2.5 hole drilled 3.2 mm, an outline arc deleted, and a
  keep-out that allows fill.
- D: the UV class narrowed, VIN_RAW put in the wrong class, a 0.25 mm UV track, and the GND pours
  removed.
- E: the UV OUT label deleted, rev B.4's W1 warning put back, "rev B.4" in place of B.5, and the
  BUTTON label deleted.
- F: the clearance rule downgraded, and two nets 0.1 mm apart.
  - An undeclared courtyard overlap, made by sliding R10 into R14.
  - J2/J10 removed from `"ganged"` in a copy of `placement.json`.
  - J10 pushed 0.5 mm deeper into J2.

There are three controls, which must add **no** failure in their group:

- a 3 mm UV track, for group D
- a 0.25 mm GND track inside the GND pour, for group D
- a label moved 0.5 mm, for group E

The script exits 0 when every fault is caught, both controls pass and the original files are
unchanged.

When this was tried, saving the copy with pcbnew put two crossing tracks of different nets onto
one net. For that reason the short-circuit fault uses two nets 0.1 mm apart instead.

Group D refills the zones of the in-memory copy before it judges tracks against zone fill, so a
stale fill stored in the file cannot hide a narrow track.

Caveats that are not failures appear as separate `C.note.*` NOTCONF items: the JST slotted face,
the screw-terminal face, the LED flat and the 2-pin J11. This keeps the orientation checks
themselves able to fail.
