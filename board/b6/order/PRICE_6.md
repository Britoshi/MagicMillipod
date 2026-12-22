# Price for 6 B.6 boards (snapshot 2026-12-21, USD)

Shipping, import duty and sales tax are **not included** (none guessed). Line by line: `parts_to_buy.csv`.

## Total: about $786 for 6 complete boards, about $131 per board

This takes the safe case: 10 bare boards, **all 10 assembled**. If the order page lets you assemble only 6 of the 10
(NOT CONFIRMED), it is about **$735, $122 per board**.

| What | USD | How sure |
|---|---|---|
| Bare PCB: 10 boards, 150 x 100 mm, 2 layers, 1.6 mm, 1 oz, lead-free HASL | $30.00 | **NOT CONFIRMED**: an allowance. No published price for this size was found (only the on-line calculator, not used). Nearest read: $5 for 10 at 100 x 100 mm ([pcbtools.eu][p], third party, checked 2026-12-03) |
| JLCPCB Economic assembly: setup | $8.18 | [price page][a] |
| stencil | $1.53 | [price page][a] |
| extended-part fee, 13 parts x $3.07 (12 others are Basic) | $39.91 | fee: [price page][a]; Basic/Extended: JLCPCB parts search |
| joints: 204 per board x 10 x ($0.016 + $0.0016) | $35.90 | both per-joint rows added (the page does not say they stack; safe side). JLCPCB's own joint count NOT CONFIRMED |
| SMD parts for 10 (25 lines), with attrition / minimum pieces | $104.84 | unit prices and stock: JLCPCB parts search, a link per line in the CSV; how attrition is charged NOT CONFIRMED |
| Parts the owner solders, for 6 (without the sound board) | $277.27 | decisions.md 15b prices, read 2026-12-17 |
| Sound board Adafruit 2217, 6 x $29.95 | $179.70 | [product page][s]: 22 in stock, $26.96 at 10 or more |
| Sockets and screw plugs, for 6 | $53.06 | 15b; the 1x14 sound-board header price NOT CONFIRMED |
| Standoffs and screws, for 6 | $55.15 | nylon M2.5 x 11: $1.854 at 10 ([Digi-Key MX][d]); M2.5 screws at $0.10 NOT CONFIRMED |
| **Total** | **$785.55** | **$130.93 per board** |

Without the sound boards: $605.85. Buying the suggested spares (hand parts, sockets, hardware) adds about $74.
Parts are priced at the unit price; other minimum order sizes (LCSC 20s and 100s) are not added.

## Quantities: what gets bought to end with 6

- **Bare boards:** order 10. JLCPCB's Economic PCBA takes 2 to 50 boards ([capabilities][c]). That the bare-board steps
  are 5, 10, 15 (so 6 is not sold) is **NOT CONFIRMED** (third-party posts only).
- **Assembled:** 10 in the total above. 6 of the 10 would take assembly and SMD parts from $190.37 to $139.73.
  Third-party posts suggest the choices are 2 or steps of 5; neither JLCPCB page read says.

## Economic PCBA: does every SMD part qualify?

No part was found that forces Standard. Limits from [JLCPCB capabilities][c]: single side, 10 x 10 to 470 x 500 mm,
0.8 to 1.6 mm thick, 2 to 50 pieces, smallest package 0402, smallest pin pitch 0.4 mm. Our board: top side only,
150 x 100 mm, 1.6 mm, 0805 smallest, 0.65 mm finest pitch. All 25 JLCPCB part pages read on 2026-12-21 (TO-263 and
DFN included) say "Economic and Standard" (`https://jlcpcb.com/partdetail/<C number>`).
LM2937ES stock at JLCPCB was 50 (6 needed): order early.

## Not in the total

Arduino Mega 2560, speaker, power adapters and supplies, the UV and fridge leads and cables, the case (filament and
its screws, H1-H4 and lid: being designed), tools, solder, wire.

[a]: https://jlcpcb.com/help/article/pcb-assembly-price
[c]: https://jlcpcb.com/capabilities/pcb-assembly-capabilities
[s]: https://www.adafruit.com/product/2217
[p]: https://pcbtools.eu/pcb-price-comparison
[d]: https://www.digikey.com.mx/en/products/detail/w%C3%BCrth-elektronik/970110155/9488700
