# Brief M: B.6 factory files, parts list and price for 6 (2026-12-21)

Read first: `b6/design/STEP2_BRIEF.md` (shared rules; they all apply). Paths are relative to ROOT.

## The board is frozen
`b6/kicad/magicmillipod_b6.kicad_pcb` is checked and final for this step (sha1 starts `ef60ae059abd261a`). Do not write it,
its `.kicad_pro` / `.kicad_dru`, or any other file in `b6/kicad/` outside `b6/kicad/fab/`. If the board looks wrong, stop and report.

## You may write only
`b6/kicad/fab/` (new), `b6/order/` (new), and `SCRATCH/m/`.

## 1. Factory files (`b6/kicad/fab/`)
Adapt B.5's `kicad/fab/` (make_fab.sh, check_fab.py, fab_facts.py, fab_mutants.py, README.md; read only) to B.6:
- Every expected count (layers, drills, slots, holes, part counts) is read from the B.6 board, never copied from B.5.
- Gerbers + drill files in one zip, as B.5. Record the board's sha1 in the output so the zip is tied to this board.
- **Assembly outputs, new:** a placement file (CPL) and a parts list (BOM) in JLCPCB's upload format, for the
  **77 SMD parts on the top side only** (footprints with the SMD attribute). Through-hole parts, holes, test points,
  JP1, NT1, NT2 and anything marked "exclude from position files" are left out; say how many and which.
  LCSC numbers come from `b6/design/decisions.md` section 15b; a part with none is listed, not guessed.
- Part rotations in the CPL: write them as KiCad gives them and mark them **NOT CONFIRMED** (only JLCPCB's upload preview shows them).
- **No fiducials on the board, decided:** JLCPCB's capabilities page lists fiducials and edge rails as "Not necessary" for
  Economic PCBA (https://jlcpcb.com/capabilities/pcb-assembly-capabilities); its FAQ says JLCPCB adds fiducial marks itself
  (https://jlcpcb.com/help/article/pcb-assembly-faqs). Check whether every SMD part qualifies for **Economic** PCBA there
  (part sizes, packages such as TO-263 and DFN, board thickness, quantity); report any that would force Standard.
- The checker plants faults and must catch each: at least a through-hole part in the CPL, an SMD part missing from it,
  a BOM line with a wrong LCSC number or a wrong count, a missing gerber layer, and a zip that does not match the board hash.

## 2. Parts list (`b6/order/`)
One CSV like B.5's `order/parts_to_buy.csv` (read only), split into: what JLCPCB fits, what the owner buys and solders,
and hardware. Include these known fixes:
- sound board standoffs: **M2.5 x 11 mm nylon**, 4 per board (not 8 mm brass);
- big standoffs: **3 per board** (H9, H10, H12; H11 stays a bare hole);
- the 26 resistors that are 0805 SMD now (decisions.md 17.4) are in the JLCPCB part, not the hand-solder part.

## 3. Price for 6 boards
- Bare board: 150 x 100 mm, 2 layers, 1.6 mm, 1 oz. Use JLCPCB's published prices and options. Find the quantities it
  actually sells (6 may not be one) and the Economic PCBA quantity limits. No account, no gerber upload, no login, no quote form.
- Assembly: setup, stencil, per-joint and extended-part fees, from JLCPCB's published tables, with the parts from 15b.
- Hand-solder parts and hardware from 15b's prices.
- Write every figure as a dated snapshot with its link; anything not read from a page is NOT CONFIRMED with the value taken.
  Shipping and tax: say whether included; do not guess them.
- Give one total for 6 complete boards, and per board.

## Rules
- No `rm -rf` (ever, with or without arguments). Never delete a file you did not create.
- No installs, no downloads of software, no accounts. Reading web pages is fine. Never send the owner's name, email or
  the project's name to any site.
- Stop rule: if one thing still fails after 5 attempts, stop and report; do not build a new tool around it.
- Keep scripts to about a minute.

## Done means
`sh b6/kicad/fab/make_fab.sh b6/kicad/magicmillipod_b6.kicad_pcb` exits 0; the mutants script catches every planted fault;
`b6/kicad/fab/README.md` says what to upload and what is NOT CONFIRMED; `b6/order/` holds the parts list and
`PRICE_6.md` with the total. Report in under 400 words: files made, checks run and their results, the price, what is not confirmed.
