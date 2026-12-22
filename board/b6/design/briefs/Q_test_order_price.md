# Brief Q: price a small test order (2026-12-22)

The owner, 2026-12-22: "Price the test order" (offered: 5 bare boards, 2 assembled by JLCPCB, parts for 2 complete boards).
Read first: `b6/order/price.py`, `b6/order/PRICE_6.md`, `b6/order/parts_to_buy.csv`, `b6/order/jlc_parts.json`,
`b6/kicad/fab/out/magicmillipod_b6-bom.csv`. Paths are relative to ROOT. Run scripts from ROOT.

## The test order
- **Bare boards:** 5 (JLCPCB's smallest). The price is a parameter `PCB5` at the top of your script, default `None`, printed
  as "NOT CONFIRMED" when None; the main agent fills it in from JLCPCB's calculator.
- **JLCPCB Economic assembly of 2 boards** (its minimum is 2: https://jlcpcb.com/capabilities/pcb-assembly-capabilities):
  the SMD parts charged exactly as `price.py`'s `smd(n)` does for n = 2 (attrition `lossNumber`, minimum `leastPatchNumber`,
  the price tier at the charged quantity); setup $8.18 and stencil $1.53 once; the extended-part fee $3.07 once per extended
  part line; joints 204 per board x 2 x ($0.016 + $0.0016), as PRICE_6 does.
- **Parts the owner solders, for 2 complete boards:** every non-JLCPCB row of parts_to_buy.csv at its "per board" count x 2,
  with its unit price. Where a row's notes or source give a pack size or minimum (e.g. "sold in 20s", "MOQ 100"), charge the
  pack or minimum and list those rows. Otherwise say once that unit prices are the ones read for the 6-board order and that
  1 or 2 pieces can cost somewhat more. Keep the sound board (U2) as its own line, and give the total with and without it.
- Shipping, duty and tax are not included (say so; guess none).

## What to write
- `b6/order/price_test.py`: reads the files above, writes `b6/order/PRICE_TEST.md`, prints the sums. It must not write any
  other file. Do not change price.py, parts_to_buy.csv or PRICE_6.md.
- `PRICE_TEST.md`, short, in plain words, laid out like PRICE_6.md: the total and per board; a table by group (bare boards,
  each assembly fee, SMD parts, hand parts, sound boards, sockets and plugs, standoffs and screws); what is NOT CONFIRMED;
  and one short section comparing: the test order now plus a later order for the other 4 boards, against ordering all 6 at once
  (setup, stencil and extended-part fees are paid again on a second order). Mark every number you did not read from a file.
- Check your own sums: for n = 6 the same code must give PRICE_6's assembly lines (setup, stencil, ext, joints, SMD parts
  for 10 assembled boards = $104.84). Say whether it does.

## Rules
- No `rm -rf`. Never delete a file you did not create. No installs, no downloads, no web lookups (the data is in the files).
- Write only `b6/order/price_test.py`, `b6/order/PRICE_TEST.md` and `SCRATCH/q/`.
- Report in under 200 words: the totals, the cross-check result, anything not done.
