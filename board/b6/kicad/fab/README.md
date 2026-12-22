# B.6 factory files (b6/kicad/fab/)

Board: `b6/kicad/magicmillipod_b6.kicad_pcb`, sha1 `ef60ae059abd261ab5ab6187542cc142e8fccb3b`.
**Nothing here has been uploaded or ordered.** The owner still measures one ELEGOO Mega before ordering.

## Make and check

```sh
sh b6/kicad/fab/make_fab.sh b6/kicad/magicmillipod_b6.kicad_pcb          # export + 17 checks, about 25 s
python3 -I b6/kicad/fab/fab_mutants.py --scratch SOME_SCRATCH_FOLDER     # planted faults, under 1 min
```

The board is only read (a copy in `out/work/` is zone-filled). Exit 0 = passed; 1 = export or check failed;
3 = unconnected items in DRC.

## What to upload to JLCPCB (all in out/)

| Step | File |
|---|---|
| Gerbers | `magicmillipod_b6-fab.zip` (8 Gerbers including F.Paste, PTH and NPTH drill files) |
| Assembly BOM | `magicmillipod_b6-bom.csv` (25 lines, 77 parts) |
| Assembly placement (CPL) | `magicmillipod_b6-cpl.csv` (77 parts, top side) |

`manifest.json` records the board's sha1 and the hashes of the zip, its members, BOM and CPL. Not uploaded.

Options: FR-4, 2 layers, 150 x 100 mm, 1.6 mm, 1 oz, HASL lead-free or ENIG, vias tented, single PCB, quantity 10;
PCB assembly **Economic**, top side, 6 boards if the page offers it, otherwise all 10. No fiducials or edge rails (JLCPCB
[capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities): not required for Economic;
[FAQ](https://jlcpcb.com/help/article/pcb-assembly-faqs): JLCPCB adds fiducials itself).
BOM and CPL column names follow [JLCPCB's KiCad guide](https://jlcpcb.com/help/article/how-to-generate-the-bom-and-centroid-file-from-kicad)
and its
[BOM](https://jlcpcb.com/help/article/bill-of-materials-for-pcb-assembly) and
[placement file](https://jlcpcb.com/help/article/pick-place-file-for-pcb-assembly) pages (CSV accepted; map the part-number
column on the upload page if asked). `Quantity` is an extra column.

## Left out of assembly (92 footprints; list in out/assembly_left_out.txt)

65 through-hole parts (owner solders), 12 mounting holes H1-H12, 11 test points TP1-TP11, JP1, NT1, NT2, J9 (not
fitted). SMD parts with no LCSC number: none. C24 is 1 uF 25 V on the board; the 50 V part C1848 is used for it, as
on that line of decisions.md 15b (17.1 leaves the choice to this step).

## NOT CONFIRMED: look at these in JLCPCB's preview before paying

1. **Rotations** in the CPL are KiCad's. Check pin 1 of U7-U11, Q1-Q8 and the band of D16-D18 (D1-D3 are bidirectional).
2. **U11 position:** its KiCad anchor is 1.875 mm from the part's middle; the CPL has the middle of its pads
   (43.375, -79.000). Check it sits on its pads.
3. **Slots:** 22 routed slots (jacks); check they show as slots, and their widths (0.9 and 1.0 mm) are accepted.
4. **Vias reaching into SMD pads** (solder can wick into them; board left as it is):
   Q8 pad 5: one 0.3 mm via, wholly inside. Q6 pad 5: three 0.3 mm, half in (0.15 mm). Q1 pad 5: two 0.4 mm, 0.05 mm in.
   Q2 pad 5: two 0.4 mm, 0.09 mm in. Q2 pad 1 (1.0 x 0.75 mm source pad): two 0.4 mm, 0.03 and 0.06 mm in.
5. Stock on the order day (all 25 part pages said "Economic and Standard" on 2026-12-21).
6. That 6 of 10 boards can be assembled.
7. 0.6/0.3 mm vias with a 0.15 mm ring: accepted limits not re-read this step.

## What the checks cover

B.5's 13 checks adapted (zip, formats, outline, board_facts, holes, slots, copper_pads, mask_openings, edge_clearance,
copper_content, npth_clear, origin) plus cpl, bom, paste, board_hash. New: every SMD pad has its own copper flash and
mask opening; BOM LCSC numbers are re-read from decisions.md 15b.
Weak spots: hole sizes, vias, SMD pads and the jacks' 4 NPTH pegs are taken from the board itself, so those are not
independent of it; positions of pins and holes come from `b6/design/placement.json`.

Last run: **17 of 17 checks pass, make_fab exits 0; fab_mutants: unchanged copy passes, 29 of 29 planted faults
caught by the named check.** DRC on the filled copy: 0 unconnected, 155 warnings (141 track_width, 10 silk_overlap,
4 silk_over_copper), 0 errors. The 141 track_width warnings are thin taps on power nets; `b6/kicad/drc_check.py`
passes them by net name (BOARD_NOTES.md: not individually reviewed).
