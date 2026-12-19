# Brief C: part placement, MagicMillipod carrier board B.6

You place all 170 parts of a shield for an ELEGOO Mega 2560 R3. Routing comes after you and is done by script, so a placement that looks tidy but cannot be routed is a failure. Starting size 150 x 100 mm, two layers.

ROOT is the session folder that holds `design/` (B.5) and `b6/` (B.6).

## Read, in this order

1. `b6/design/STEP2_BRIEF.md`: board frame, what is decided, gates G1–G10, rules for helpers.
2. `b6/design/parts_mechanical.md`, `AREA_BUDGET.md`, `b6/kicad/pinmap.json` and `MagicMillipod.pretty/`: sizes, pads and the proposed floorplan. These are finished and checked before you start. The floorplan is a proposal; improve on it and say why.
3. `b6/design/decisions.md`: sections 2.2, 3, 4.3–4.5, 5, 7, 8, 9.2, 9.3 and 10.
4. `b6/design/netlist.json`.
5. B.5 as the precedent, read only: `design/placement.py` (structure and output format), `design/courtyards.py`.

## Deliver, under `b6/design/`

- `placement.py`, which writes `placement.json` (B.5's format plus the fields below) and `placement.svg`; `--png` renders the picture.
- `courtyards.json`, from the real KiCad footprints, as B.5 did.

Fields in `placement.json` beyond B.5's, so the independent checker can read it:
`Y_OFF` (number); per part `side` ("top" or "bottom"); `not_placed` (list of {ref, reason}; only F2 and J9 may be in it; H11 stays as a bare hole);
`keepouts` (the ICSP ones say "ICSP" and are marked to-check); `copper_areas` (list of {owner, net, layers, polygon});
`clip_leads` (refs of through-hole parts over the Mega whose leads must be clipped).

- `PLACEMENT_NOTES.md`, one page: the zones, every rule below with its measured value, what you traded off, what routing should watch.

The picture goes to the owner, who is not an electronics person. Make it readable: real part outlines, the Mega's outline underneath in a light tone, and plain labels on everything the owner will touch (SETUP 9V, UV IN, UV OUT, FRIDGE IN, FRIDGE OUT, BUTTON, RING 1–3, SPEAKER, VOL+, VOL−, fuse, SOUND BOARD). No label may cover another or run off the board.

## Settled answers (main agent, 2026-12-18; they win over older text)

1. H11 is placed, as a bare hole. Only F2 (it stands in XF2) and J9 (not populated) may be missing.
2. ICSP: KiCad's template shows one header; the second keep-out comes from AREA_BUDGET.md section 5. Both count, both are "to check".
3. No through-hole lead of ours over an ICSP keep-out, clipped or not.
4. C8 goes at the sound board's Vin pin (decisions.md 3.1), not in the SETUP zone.
5. Under the sound board: bodies up to 8.0 mm. No part at all under its battery-connector end.
6. FR_DRV_OUT: at most 230 mm. PGND_FR's link to NT2 starts at Q8's own source pins.
7. U11: 600 mm2 on the **top** layer is the gate; the bottom layer is reported.
8. Copper clearance for areas and power fills: 0.25 mm.
9. The UV copper is listed in `copper_areas` on both layers (net, layers, polygon), all six UV nets, so its width can be measured: 4.2 mm at every point, beside Q5's gate pad too.
10. **Known pinch in the floorplan, fix it:** with Q5 at (103.75, 47.25), angle 0, its gate pad covers x 100.50-101.50, y 48.78-49.53. The PGND_UV strip (x 97.25-101.5)
    is then only 100.50 - 0.25 - 97.25 = **3.0 mm** wide on the top layer, against 4.2. Widen it on the top layer to x 96.05 or less from about y 47.5 to 50.5, and keep
    1.0 mm for the GND wire (plus 0.25 each side) between it and UV_IN_F (right edge x 93.5). The six wires to U7 pass there: GND on top, the other five on the bottom.
11. Start from the packing that `area_budget.py --where` prints (it passes all its nearness rules) and improve it. Don't start from an empty board.

## Hard rules

1. **Mega headers and H9–H12** sit exactly where FACTS section 5 puts them. One `Y_OFF` for all of them. H11 is a bare hole without a standoff.
2. **Edges:** J1, J2, J7, J3, J12 on the bottom long edge with their openings at the board edge, far enough apart for their plugs. J4, J5, J6, J8 on the top long edge.
3. **UV copper has to exist.** Reserve and draw three separate drain areas of at least 645 mm2 each, clear on **both** layers of through-hole pads of other nets: Q3 on UV_IN_F, Q4 on UV_12V, Q5 on UV_SW. Reserve 600 mm2 for U11's tab. Give each as a polygon in `placement.json`, with its area after subtracting pads and clearances.
4. **UV path:** J2 → XF2 → Q3 → Q4 → J7 → (strip) → J7's sleeve → Q5 → NT1 side → J2's sleeve. Every leg must leave room for a 4.2 mm fill on both layers, 6 mm where possible. Draw the corridors. The loop must close without crossing GND copper (G6).
5. **Jack pads J2 and J7 at least 15 mm from the nearest of Q3, Q4, Q5** (section 4.5).
6. **The fast switching loop is Q5 drain → D4 → C18 → Q5 source.** Keep it as small as the parts allow and estimate its inductance: the simulation assumed 20 nH for the whole loop, and NT1's path at 0.5 mOhm and 1 nH. C15–C17 are bulk storage and may stand further off, at least one of them near.
7. **U7, NT1, NT2, C24 and C25 at Q5; R9 at Q5's gate; R14 and R15 at Q8's gate.** NT1 and NT2 sit at U7's GND pin: one point, as G5 says. The wire FR_DRV_OUT to R14 may be up to 230 mm long (simulated without a failure to 400 mm, `b6/tests/sim/WIRE_HANDOVER.md`). **Its return link PGND_FR must leave from Q8's own source pins**, not from somewhere else on that copper: landed elsewhere, the simulation reads 17 V on the gate against the 15 V design limit. You may reshape the copper outlines in AREA_BUDGET.md, as long as every gate still holds with room for via holes and gate notches.
8. **Every bypass capacitor at its chip's supply pin.** Report the pad-to-pad distance for each; say so where one is over 5 mm.
9. **Each input guard** (TVS, LM74502, its two FETs and its small parts) together, near its own jack.
10. **Sound board over the Mega's left half, as far from UV_SW copper as it goes.** J10 and J11 beside it. Its terminal block and micro-USB stay reachable. Nothing under it taller than its sockets allow, with 3 mm to spare. H5–H8 clear.
11. **Through-hole parts over the Mega** only where their clipped leads cannot touch its USB, DC jack, ICSP pins, header bodies or anything else `AREA_BUDGET.md` lists. No part at all in the ICSP keep-outs' bottom side.
12. **SMD on the top side only**, all through-hole bodies on the top, only the Mega header pins pointing down.
13. **Buttons, DIP switch, fuse:** reachable with the lid off. The fuse can be pulled without touching a hot part.
14. Clearances: bodies 0.5 mm, pads of different parts 0.6 mm, courtyards must not overlap, bodies 1.0 mm from the board edge unless they are edge connectors, 7 mm clear round H1–H4 for screw heads.
15. Test points reachable by a probe with the sound board fitted.

**If it does not fit:** do not shrink a rule, enlarge the board or drop a part. Stop and report what does not fit, by how much, and the smallest change that would fix it.

## Check your own work

- A self-check in `placement.py` for every rule above that can be computed, with the numbers printed.
- Look at the rendered picture yourself before reporting, and fix what is unreadable or wrong.
- Estimate routability: total ratsnest length, crossings, and the narrowest channel beside the Mega headers next to the number of nets that must pass it. Name the worst two spots.
- An independent helper checks your `placement.json` afterwards. Do not write tests for it.

## Write only

`b6/design/placement.*`, `courtyards.*`, `PLACEMENT_NOTES.md`, and your scratch folder `SCRATCH/b6place/`.

## Report back (under 500 words)

Whether it fits; each rule's measured number where one exists; what you changed from the floorplan and why; the two worst routing spots; anything in the sources that looks wrong; what you did not check.
