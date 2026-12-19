# Factory files for the MagicMillipod carrier (kicad/fab/)

## Make and check them: two commands

```sh
sh kicad/fab/make_fab.sh kicad/magicmillipod.kicad_pcb   # export + check, about 5 s
python3 kicad/fab/fab_mutants.py                         # proof that the check catches planted faults, about 20 s
```

`make_fab.sh BOARD` never writes BOARD. It copies BOARD with its `.kicad_pro` and `.kicad_dru` (same name, same
folder; it stops if the `.kicad_pro` is missing, because the zone fill would then use default rules) to
`out/work/magicmillipod.*`, fills every zone there with pcbnew, and exports from that filled copy. Exit status:

| Exit | Meaning |
|---|---|
| 0 | files exported, all 13 checks passed, DRC finds no unconnected item: **upload the zip** |
| 1 | an export step failed or a check failed: do not upload |
| 3 | the files check out, but DRC still finds unconnected items: the board is not finished, do not order (this gate is an addition of mine, not in the brief) |

## What to upload

**`out/magicmillipod-fab.zip`** and nothing else. It holds exactly 9 files, flat:

| File | Layer |
|---|---|
| `magicmillipod-F_Cu.gtl` / `-B_Cu.gbl` | top / bottom copper |
| `magicmillipod-F_Mask.gts` / `-B_Mask.gbs` | top / bottom solder mask |
| `magicmillipod-F_Silkscreen.gto` / `-B_Silkscreen.gbo` | top / bottom silkscreen |
| `magicmillipod-Edge_Cuts.gm1` | board outline |
| `magicmillipod-PTH.drl` | plated holes, vias and the six plated slots of the two barrel jacks J1 and J7 (Excellon, mm) |
| `magicmillipod-NPTH.drl` | the eight non-plated mounting holes H1 to H8 (Excellon, mm) |

No paste layers: every part is through-hole. The three solder jumpers JP1 to JP3 are bare top-copper pads with mask
openings, bridged by hand.

## Order options (JLCPCB names; other factories have the same fields)

| Field | Choose |
|---|---|
| Base material | FR-4 |
| Layers | 2 |
| Dimensions | 150 x 100 mm (the upload page reads it from the outline) |
| PCB quantity | 10 (6 units plus 4 spares) |
| Product type / different designs / delivery format | standard PCB / 1 / single PCB (no panel) |
| PCB thickness | 1.6 mm |
| Outer copper weight | 1 oz |
| Surface finish | HASL lead-free, or ENIG |
| Solder mask colour | any (silkscreen colour follows it) |
| Via covering | tented: the mask files already cover all vias (no openings on them) |
| Castellated holes, gold fingers, edge plating, impedance control | no |

Before paying: open the factory's Gerber viewer and confirm that **J1 and J7 each show three oval slots**, not
round holes (J1 at the left edge near y = 75 mm, J7 at the bottom edge near x = 70 mm), and that the outline has
rounded corners.

## Files in out/

| File | What |
|---|---|
| `magicmillipod-fab.zip` | the upload |
| the 9 files above, loose | same bytes as in the zip (the check insists) |
| `magicmillipod-PTH-drl_map.pdf`, `-NPTH-drl_map.pdf`, `magicmillipod-drill-report.txt` | KiCad's drill maps and drill table, for a person |
| `magicmillipod-job.gbrjob` | KiCad's Gerber job file; not uploaded |
| `magicmillipod-parts.csv` | parts to buy (see below) |
| `board_facts.json` | what the check takes from the board (hole sizes, plating, pad and via counts, via positions) |
| `check_report.txt`, `check_report.json` | the last check |
| `pictures/*.svg` | every layer as exported (see below) |
| `work/` | the filled copy of the board and its DRC report |

## Gerber and drill settings, and why

These match JLCPCB's own KiCad export guide
([KiCad 9 guide](https://jlcpcb.com/help/article/how-to-generate-gerber-and-drill-files-in-kicad-9), read
2026-12-16; [KiCad 8 guide](https://jlcpcb.com/help/article/How-to-generate-Gerber-and-Drill-files-in-KiCad-8)):
zone fill before plotting, Protel extensions, X2 format, netlist attributes, 4.6 mm, Excellon in mm with decimal
numbers, absolute origin, PTH and NPTH in separate files. **One difference:** that guide ticks "use alternate drill
mode for oval holes" (G85 slots); the brief asked for routed slots, so the default here stays routed.
`OVAL_FORMAT=alternate sh kicad/fab/make_fab.sh BOARD` writes G85 slots instead; `check_fab.py` reads both (tried:
13 of 13 checks pass with G85 too).

- **Protel file extensions (.gtl .gbl .gts .gbs .gto .gbo .gm1) with Gerber X2 attributes inside.** Upload pages
  identify layers by these extensions first. X2 makes each file also state its own layer (`%TF.FileFunction`) and
  mark pads, vias, tracks and nets; `check_fab.py` compares the two, so a misnamed or swapped file cannot pass, and
  it finds the GND pour by its net name. These are kicad-cli's defaults (no `--no-x2`, no `--no-netlist`,
  no `--no-protel-ext`). If a factory's viewer ever refuses X2, re-export with `--no-x2`; the check's GND test then
  needs adapting.
- Format 4.6 in mm, absolute coordinates (board top-left corner at 0,0; file Y = minus placement y). Aperture
  macros kept, so pads stay flashed pads.
- **Soldermask subtracted from silkscreen**: no ink on pads. It also puts every mask opening into the silk files
  as a cut-out, which the check uses to prove the silk shares the other files' origin.
- **Drill: Excellon, mm, decimal numbers, plated and non-plated in separate files, oval holes as routed slots**
  (`G00` to the start, `M15` tool down, `G01` to the end, `M16` tool up), absolute origin, the same origin as the
  Gerbers. Drill map (PDF) and drill report for a person.

## What check_fab.py checks

`check_fab.py ZIP` reads the files **from inside the zip** with its own Gerber RS-274X/X2 and Excellon reader (Python
standard library only; any command, aperture or macro primitive it does not know is a failure, never skipped).
Positions and the outline come from `design/placement.json`; only what placement.json cannot know comes from the
board (`board_facts.json`): each hole's size and plating, the pad and via counts, the via positions. Exit 0 only if
all 13 checks pass.

Thresholds that are mine, not the brief's: copper ring at least 0.15 mm and mask opening at least 0.10 mm past each
plated hole (each measured to 0.0005 mm and passed within 0.001, so the board's smallest via, 0.6/0.3 with a ring of
exactly 0.15, passes), GND pour at least 10 % of the board per layer, mounting holes clear to placement.json's
clear diameter. Vias are not in placement.json: they are matched to the board's vias instead, and are tented, so they
need no mask opening.

Last run (rev B.5, inside `bash tests/run_all.sh --rebuild --no-case`): board `kicad/magicmillipod.kicad_pcb` as
written by the signal router (sha256 197a2716aa1f...), fully routed. **All 13 checks pass; make_fab exits 0.** DRC
on the filled copy: 0 unconnected items, 2 violations (the declared J2/J10 courtyard overlap and J1B's silk-to-edge
warning).

| Check | What it requires | Last result |
|---|---|---|
| zip | exactly the 7 Gerbers + PTH + NPTH, flat, nothing else; loose copies byte-identical | pass |
| formats | every file reads; mm; each Gerber's X2 file function matches its extension; drill tools tagged | pass |
| outline | Edge.Cuts is one closed loop, 150 x 100 mm from (0,0), every point within 0.01 mm of the r 2 mm rounded rectangle and back, four 90 degree arcs of r 2 | pass: within 0.0005 mm |
| board_facts | the board's 234 drilled pads sit on the 234 drilled pins/holes of placement.json (0.01 mm) | pass (B.4: 237; W1's 2 holes and J7's 4th are gone) |
| holes_npth | every NPTH hit on a placement hole, the board's size, the board says non-plated | pass: H1-H8, 3.2/2.7 mm, **non-plated** (board and placement.json agree) |
| holes_pth | every plated hit on a placement pin (0.01 mm) with the board's size and plated, or on a board via (tool tagged ViaDrill); none missing, none twice; pad holes = board PTH pad count | pass: 327 = 226 pad holes (board: 226 PTH pads) + 101 vias (board: 101) |
| slots | each slotted pad is a slot (routed or G85) of the board's width, length and direction (also checked against placement.json's slot direction) | pass: 6 of 6. J1 0.7 x 3.3 and 0.7 x 2.9 along y, 0.7 x 2.9 along x; J7 0.7 x 3.3 and 0.7 x 2.9 along x, 0.7 x 2.9 along y; all routed |
| copper_pads | every plated hole has a pad flash centred on it (0.01 mm) on F.Cu and B.Cu covering it with a ring of at least 0.15 mm; every copper flash sits on a plated hole or a placement pad | pass: smallest ring 0.296 (pads, U1), 0.149 (the 0.6/0.3 vias); 0 stray flashes |
| mask_openings | every plated pad hole has a mask opening centred on it on F.Mask and B.Mask, at least 0.10 mm past the hole; no opening off a hole or pad | pass: 0.296; all 101 vias tented |
| edge_clearance | all copper (pads, tracks, pours) inside the outline and at least 0.5 mm from it | pass: 0.5005 mm both layers (the GND pour, drawn at the 0.5 mm rule) |
| copper_content | both copper layers non-empty; GND pour regions (by X2 net name) cover at least 10 % of the board on each | pass: F.Cu 10466 mm2 (70 %), B.Cu 13103 mm2 (87 %) |
| npth_clear | no copper within each mounting hole's clear diameter in placement.json (7 mm M3, 6 mm M2.5) | pass: nearest 3.00 mm from a centre |
| origin | measured per file: median offset of each file's features from where they belong is 0 (0.01 mm): Edge.Cuts corner, both drill files, both copper, both mask, both silk (its mask cut-outs on the mask openings); X2 SameCoordinates equal | pass: all +0.000 |

## Planted faults (fab_mutants.py)

It copies the top-level files of `out/` to `SCRATCH/fab_mutants/NN_name/`
(change with `--scratch`), plants one fault per copy inside the zip (and in the loose copy, so the two still agree),
runs `check_fab.py`, and requires the unchanged copy to pass and every fault to fail **in the check named for it**.
Last run (rev B.5 board's files): unchanged copy passes, **20 of 20 caught**.

| # | Fault | Must fail | Also failed |
|---|---|---|---|
| 1 | one pad hole deleted from the PTH file | holes_pth | copper_pads, mask_openings |
| 2 | one via hole deleted | holes_pth | copper_pads |
| 3 | Edge.Cuts units MM to IN (outline x 25.4) | outline | formats, edge_clearance |
| 4 | outline redrawn with square corners | outline | |
| 5 | PTH file moved 1 mm | holes_pth | slots, copper_pads, mask_openings, origin |
| 6 | B.Mask left out of the zip | zip | formats, mask_openings, origin |
| 7 | a paste layer added to the zip | zip | |
| 8 | one 1.0 mm hole moved to the 0.9 mm tool | holes_pth | |
| 9 | a jack slot turned into a round hole (same tool) | slots | |
| 10 | a J1 slot 0.2 mm short (0.1 off each end, centre kept) | slots | |
| 11 | PTH header says INCH, numbers unchanged | formats | holes_pth, slots, copper_pads, mask_openings, origin |
| 12 | H1 moved 0.05 mm | holes_npth | mask_openings |
| 13 | the 8 mounting holes moved into the plated file | holes_pth | holes_npth, copper_pads, mask_openings, origin |
| 14 | a GND pad flash deleted from F.Cu (the pour still surrounds it) | copper_pads | |
| 15 | the GND pour removed from B.Cu | copper_content | |
| 16 | a B.Cu track 0.175 mm from the north edge | edge_clearance | |
| 17 | one B.Mask opening deleted | mask_openings | |
| 18 | F.Cu moved 1 mm | copper_pads | edge_clearance, npth_clear, origin |
| 19 | F.Silkscreen moved 1 mm | origin | |
| 20 | F.Cu and B.Cu contents swapped, names kept | formats | |

## Pictures

`out/pictures/*.svg` are drawn by `check_fab.py` **from the files it parsed** (not by KiCad), so they show what the
factory gets: `F_Cu`, `B_Cu`, `F_Mask`, `B_Mask` (openings), `F_Silkscreen`, `B_Silkscreen`, `Edge_Cuts`, `Drills`
(plated orange, non-plated blue, routed slots pink), and `composite_top` / `composite_bottom` (copper, mask openings,
silk, holes). Bottom layers are drawn as seen from the top, not mirrored.

## Parts list (out/magicmillipod-parts.csv)

From the board's footprints: Reference, Value, Footprint, Quantity, one line per value and footprint (35 lines,
60 parts). Left out: the DNP part **J9** (W1 is deleted in rev B.5), and what the board marks "exclude from BOM" because it is copper,
not a part: mounting holes H1-H8, bare test pads TP1-TP4, solder jumpers JP1-JP3. J10 is a separate line from
J1B/J2 only because its footprint swaps pads 1 and 2; it is the same Phoenix MKDS 1,5 2-way part. Not on the board and
so not in this list, but in `design/bom.csv`: the female headers and DIP-14 socket for U1, U2, U3 and U4, the mating
plugs of J4/J5/J6/J11, the amplifier board, its standoffs and screws.

## Not checked / look at this

- Re-run `make_fab.sh` and `fab_mutants.py` whenever the board changes; order only on exit 0. `board_facts.json`
  records the board's hash at the copy and warns if the file changed during the export.
- **J1 and J7 plated slots 0.7 mm wide**: not checked against the jack's tab thickness (NOT CONFIRMED in
  `kicad/README.md`) nor against the factory's minimum plated slot width. Confirm both, and confirm the slots in the
  factory's viewer.
- Silk: the stock pin-1 triangle of J1B runs past the south edge (1 DRC warning); the factory trims silk at
  the edge. The check does not test silk against the outline.
- Hole sizes follow the board, which differs from placement.json's drill figures on purpose for some parts (table in
  `kicad/README.md`); positions follow placement.json.
- DRC itself is not this folder's gate (the routing helpers own it); `make_fab.sh` prints its counts and stops an
  order only on unconnected items. On the last run: 1 courtyard overlap (J2/J10, declared "ganged"), 1 silk-to-edge
  warning (J1B), 0 unconnected items. The copy in `out/work/` sits away from the footprint library, so its "footprint not in library" warnings
  are left out of the count.
