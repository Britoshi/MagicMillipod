# Price of the test order: 2 complete boards (USD, prices as read for the 6-board order)

Shipping, import duty and sales tax are **not included** (none guessed). Made by `price_test.py`.

## Total: $285.43, $142.72 per board

Without the sound boards: $225.53 ($112.77 per board).

The order: 5 bare boards, 2 of them assembled by JLCPCB (Economic, its minimum is 2), and the owner-soldered parts for 2.

| What | USD | How sure |
|---|---|---|
| Bare PCB: 5 boards | $12.70 | JLCPCB's on-line calculator, 2026-12-22 (2-day build) |
| Assembly setup | $8.18 | as PRICE_6 |
| Stencil | $1.53 | as PRICE_6 |
| Extended-part fee, 13 x $3.07 | $39.91 | as PRICE_6 |
| Joints, 204 per board x 2 x $0.0176 | $7.18 | as PRICE_6; JLCPCB's joint count NOT CONFIRMED |
| SMD parts for 2 (25 lines), with attrition / minimum pieces | $27.12 | price tier at the pieces charged; how JLCPCB charges attrition NOT CONFIRMED |
| Hand-soldered parts for 2 | $92.62 | unit prices, see below |
| Sound board (U2), 2 pieces | $59.90 | unit price |
| Sockets and screw plugs | $17.69 | 1x14 header price NOT CONFIRMED |
| Standoffs and screws | $18.60 | M2.5 screw price NOT CONFIRMED; nylon standoff is the price at 10, 8 needed |
| **Total** | **$285.43** | **$225.53 without the sound boards** |

Charged as a pack or minimum order:

- Signal diode (D9, D10, D11, D12, D13, D14, D15): 14 needed, 20 charged, $0.64
- Screw M3 pan head (H9, H10, H12): 12 needed, 100 charged, $0.25

The other unit prices are the ones read for the 6-board order; 1 or 2 pieces can cost somewhat more. No spares are included.

**Not in the total:** the Mega, speaker, power supplies, leads, case and tools; full list in PRICE_6.md, "Not in the total".

## NOT CONFIRMED

- Also: the attrition / minimum rule; the joint count; whether the two per-joint rates stack.
- Prices of the 1x14 header and M2.5 screws; the standoff price below 10 pieces; small-quantity prices of the other parts.
- LED colours (one listing) and the J2 / J3 plug size (check before buying).
- Stock is as read on 2026-12-21 and was not read again.

## Test now and 4 more later, or all 6 at once

Assumed (not read from any file): the later order is again 5 bare boards with **4 assembled**. Whether JLCPCB lets you assemble 4 of 5 (or 6 of 10) is NOT CONFIRMED. Packs are rounded up in each order separately; leftovers from the first are ignored.

All figures below are **without bare boards**.

| Plan | USD |
|---|---|
| Test order now (2 boards) | $272.73 |
| Later order (4 boards) | $488.03 |
| **Both together** | **$760.76** |
| Safe case: later order with 5 assembled (parts for 4), if 4 is not offered | $502.55 |
| Both together, safe case | $775.28 |
| All 6 at once, 6 assembled | $705.65 |
| All 6 at once, 10 assembled (PRICE_6's safe case) | $756.29 |

- Splitting costs $55.11 more than 6 assembled at once ($69.63 if the later order must assemble 5). Setup, stencil and extended-part fees are paid twice ($49.62 again); the rest is attrition, price tiers and packs.
- Against PRICE_6's safe case (10 assembled) splitting is $4.47 more, only because 6 boards are assembled and not 10.
- Bare boards on top: split = 2 x $12.70 = $25.40; all at once = one 10-board price, $20.30 (JLCPCB's calculator, 2026-12-22; PRICE_6 had allowed $30). Shipping is likely paid twice when split (assumed; not priced).
- **With bare boards, if JLCPCB lets you assemble only some of the boards (4 of 5, 6 of 10):** split $786.16, all 6 at once $725.95: the split costs $60.21 more.
- **With bare boards, if every board must be assembled (5 of 5, 10 of 10):** split $800.68, all 6 at once $776.59: the split costs $24.09 more.
- Which case applies shows only after the board files are uploaded to JLCPCB (checked 2026-12-22: the assembly options say to upload the Gerber files first). Shipping is extra each time: the calculator showed about $26 for bare boards alone, to its default address; the hand-soldered parts come from other sellers with their own shipping.
- If the test finds a fault in the board, the split saves most of a full 6-board order; if it finds none, it costs the amount above plus a second shipping.
- The all-at-once figures include the pack rounding, so they differ by under $1 from PRICE_6 (about $735 and $785.55, both with its $30 bare-board allowance).

## Check

The same code, run for 6 boards (10 or 6 assembled, pack rounding off), against PRICE_6.md: all 11 match (SMD parts for 10 assembled: $104.84).
