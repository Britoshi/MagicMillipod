# PCB + partial SMD assembly: JLCPCB vs competitors (checked 2026-12-22, public pages only)

Job: 150x100 mm, 2 layer, 1.6 mm, 1 oz, green, lead-free HASL, 5 bare boards; top-side SMD, 77 parts / 25 types / 204 joints per board; assemble 2 or 5.

**Bottom line: no competitor is verifiably cheaper from public pages.** No competitor publishes parts prices for this BOM, and most do not publish the price of this board size.

Source tiers: [F] = vendor page fetched and read; [S] = search-result summary only, not confirmed on the page; [T] = third party or old.

## Comparison (USD, before shipping and import duties)

"Ex-parts" = everything except the components. JLCPCB ex-parts: 2 assembled = 12.70 + 8.18 + 1.53 + 39.91 + (408 x 0.0176 = 7.18) = **69.50**; 5 assembled = 12.70 + 8.18 + 1.53 + 39.91 + (1020 x 0.0176 = 17.95) = **80.27**. Parts: 27.12 (2) and 57.62 (5, derived from 137.89 - 80.27).

| Service | 2 assembled | 5 assembled | Verdict |
|---|---|---|---|
| JLCPCB (baseline) | **96.62** (ex-parts 69.50) | **137.89** (ex-parts 80.27) | baseline |
| JLCPCB with a $9 SMT coupon, if it applies | 87.62 | 128.89 | coupon conditions not confirmed |
| PCBWay | 70.00 + parts for 5 (assembly minimum is 5) | 70.00 + parts | about $10 under JLCPCB ex-parts for 5; cheaper only if its parts cost under 67.89. For 2, probably dearer |
| NextPCB | not clear (Rev0 is 5 or 10 only) | parts + board (not published); assembly possibly 0 | possibly much cheaper; needs a quote |
| Makerfabs | 12.24 + parts + board + stencil (last two not published) | 30.60 + parts + board + stencil | hand soldered under 10 pcs |
| PCBgogo | needs quote | needs quote | unknown |
| Elecrow | needs quote | needs quote | unknown |
| Seeed Fusion | needs quote | needs quote | unknown |
| MacroFab | needs quote | needs quote | unknown |
| AISLER | likely far dearer | likely far dearer | per-part-number fee [S/T] |
| ALLPCB | not usable | not usable | suspension notice |

## PCBWay
- Assembly $29 for up to 20 pcs [F] https://www.pcbway.com/pcb-assembly.html (the sale page shows "$29 / 10pcs" and also "$88 / 10pcs") https://www.pcbway.com/activity/christmas2026.html
- $29 offer limits: all parts supplied by PCBWay; max 20 boards, 200 components per board, 600 per order, 100 types; new customers once a month. Board, parts and shipping quoted separately [F] https://www.pcbway.com/blog/PCB_Design_Layout/How_to_Get_29_PCB_Assembly_and_Meet_the_Requirements_e334dbde.html . This job fits.
- Board 150x100: page headline "US $41.00"; the page does not show which quantity or finish that price is for (quantity list starts at 5) [F] https://www.pcbway.com/pcb_prototype/2_Layer_pcb/150x100mm.html
- Ex-parts estimate: 41.00 + 29.00 = 70.00. Low to medium confidence.
- Stencil: included in the assembly quote [F] https://m.pcbway.com/assembly-faq.html (the assembly page also shows a confusing "$15/pcs" beside "free stencil")
- Per part type and per joint fee: none published.
- Parts: "We do not mark up" on sourced parts [F, FAQ above]; actual prices not published. Buy extra: at least 50 (or +30) of each 0805/1206 resistor, capacitor and diode type; 1 to 5 spare ICs [F, FAQ]. This can raise the parts bill above JLCPCB's.
- Minimum assembly quantity "as low as 5 pieces" [F] https://www.pcbway.com/assembly-capabilities.html
- Shipping: free up to $30 off with an assembly order, no end date shown [F] https://www.pcbway.com/project/free_shipping_pcba . Actual rate not published.
- Coupons (claim with account, valid 60 days): $5 on $30+, $10 on $59+, $15 on $109+ [F, sale page]. Sale end date not shown.

## NextPCB
- Rev0 first order: assembly free up to $500, 5 or 10 units only. Does not cover board, parts or shipping [F] https://www.nextpcb.com/offers ; [S] for the exclusions.
- Rev0 rules: 50x50 to 150x250 mm, 2 layer, green, 1 oz, lead-free HASL all allowed; parts only from HQ Online stock, others are NOT fitted [F] https://www.nextpcb.com/blog/what-is-nextpcb-rev0-pcba-service . No end date shown. Stock of this job's chips at HQ Online was not found.
- Small batch offer: up to $200 off assembly costs, 1 to 10 pcs, "Minimum order value: $50 in SMT costs", turnkey only, under 5% customer parts, reusable, no end date [F] https://www.nextpcb.com/offers . Unclear whether a job with under $50 of SMT cost gets anything.
- Stencil free with assembly; no minimum quantity [F] https://www.nextpcb.com/pcb-assembly-services . Setup, per part, per joint fees: not published.
- Board price for 150x100: not found. The $20 off + $10 off shipping new-customer offer (ends 2026-12-31) excludes PCBA [F] https://www.nextpcb.com/free-pcb-prototype
- Cheaper than JLCPCB for 5 if board price + (their parts - 57.62) is under 80.27.
- Sponsorship: 2 assembled units fully free including parts and shipping (up to $500), by application and approval, per chip-vendor campaign [F] https://www.nextpcb.com/free-pcba-prototypes-nextpcb-accelerator

## Makerfabs
- $0.03 per pad (204 pads taken as 204 joints: $6.12 per board). Under 10 boards are hand soldered. Stencil needed, price not published; "engineer starting fee" $0.1/minute only if testing; parts from distributors / Mouser / Digikey; ships DHL; page copyright 2023 [F] https://www.makerfabs.com/pcb-assembly.html
- Hand soldering is a real concern for 5x6 DFN parts with bottom pads.
- At equal parts prices, cheaper than JLCPCB only if board + stencil is under 57.26 (2) or 49.67 (5).

## PCBgogo
- Dec 5 2026 to Jan 31 2027: 10% off SMT + free stencil, up to 15% off PCB [F] https://www.pcbgogo.com/
- Minimum 1 pc; banner "$200 OFF" assembly with no terms [F] https://www.pcbgogo.com/pcb-assembly.html
- No setup fee, $30 off components on first order [S] same page / search summary.
- Assembly price shown only after review; US DHL marked "temporarily out of service" on the stencil quote page [F] https://www.pcbgogo.com/pcb-stencil-quote.html

## Elecrow
- Quote = PCB + stencil + parts + assembly + test. Sample shows stencil $12; no tariff for assembly. Passives need 50 + 30 extra; minimum 1 pc [F] https://www.elecrow.com/pcb-assembly.html

## Seeed Fusion
- Current pricing not retrievable: the order page needs login/upload for a price [F] https://www.seeedstudio.com/fusion_pcb.html ; the free-assembly page failed to load.
- "Free assembly for 5 PCBs, once per customer" dates from 2019; not confirmed current [T] https://www.prnewswire.com/news-releases/seeed-fusion-service-launches-free-assembly-for-5-pcbs-offer-300836175.html
- $25 setup [S/T], may be old.

## MacroFab
- No minimums, no public prices; instant quote needs files. Packages to 0.3 mm pitch [F] https://macrofab.com/pcb-assembly

## ALLPCB
- "$35 / 10 pcs" assembly + $30 off shipping, but the site says it "will temporarily suspend operations effective immediately" (undated) [F] https://www.allpcb.com/ , https://www.allpcb.com/pcb-assembly.html

## AISLER
- Reported EUR 15 per unique part number [S/T] https://community.aisler.net/t/customer-supplied-parts-for-your-assembly-project/1411 (that post concerns customer-supplied parts). If it applied to all 25 types: 25 x 15 = EUR 375. Not confirmed.

## JLCPCB coupons (lowers the baseline)
- Monthly SMT coupons $6 / $9 / $10 [F] https://jlcpcb.com/pcb-assembly (conditions not shown)
- A $9 PCBA coupon, orders over $1, valid to 2026-12-30 [S] https://jlcpcb.com/coupon-center
- Year-end coupons (Dec 1-31) need $200+ of PCBA spend for $15, so not useful here [F] https://jlcpcb.com/campaign/pcba-year-end-coupons-free-parts-2026
- Published fees [F] https://jlcpcb.com/help/article/pcb-assembly-price

## Not found / limits
- No competitor page shows prices for the chips or passives in this BOM.
- No page read names both 5x6 DFN and SOT-23-8 as supported; suitability is inferred from pitch limits, not stated.
- No reliable shipping rate for any vendor. Import duties excluded everywhere.
- PCBWay notes a factory holiday on January 1.

## Checked by the main agent (2026-12-22, public pages in the browser)
- NextPCB Rev0, confirmed on https://www.nextpcb.com/blog/what-is-nextpcb-rev0-pcba-service : "First-time Rev0 PCBA orders qualify for free assembly, up to $500 USD"; 5 or 10 assembled pieces; boards 50x50 to 150x250 mm, 1/2/4/6 layers, green only, 1 oz outer, lead-free HASL allowed; parts **only from HQ Online stock, others are not fitted**. Our board fits these limits (150 x 100, 2 layers, green, 1 oz, lead-free HASL).
- NextPCB small-batch offer confirmed on https://www.nextpcb.com/offers : up to $200 off SMT costs, 1-10 pcs, minimum $50 of SMT costs, turnkey only.
- HQ Online stock of our chips (searched one by one on hqonline.com):
  - LM74502DDFR (U8-U10): in stock, 3036, $0.966 each at 1 (JLCPCB: $1.061).
  - UCC27524ADR (U7): listed (1 result).
  - SMBJ28CA (D1-D3): listed (27 results).
  - **NTMFS5C628NLT1G (Q1-Q8): 0 results.**
  - **LM2937ES-8.0 (U11): 0 results** (only 3.3 V and 5.0 V LM2937 versions listed).
  - The passives were not searched.
- So under Rev0 the 8 power transistors and U11 would be left off unless replaced by parts HQ Online stocks. Board price at NextPCB: not published; needs the files uploaded to their quote page.

## PCBWay, read by the main agent on its public calculators (2026-12-23, no sign-in, no files uploaded)
- Boards (pcbway.com/orderonline.aspx): 150 x 100 mm, 2 layers, 1.6 mm, 6/6 mil, 0.3 mm holes (ours: 0.2 mm track and gap,
  0.3 mm holes), green, white, lead-free HASL, 1 oz, 5 pcs, 24 h build: **$42.84** (JLCPCB: $12.70).
- Assembly (pcbway.com/quotesmt.aspx): turnkey, top side, 5 pcs, 25 unique parts, 77 SMD parts, 0 BGA, 0 through-hole:
  **$29.00** (list $204.13). Shipping DHL to the US $28.95, "order discount" -$28.95, so shipping 0.
  "Final price is subject to our review." "Customs duties and VAT are not included." Parts are not in this price.
- Offer limits from the earlier notes: 200 parts per board, 600 per order, 100 types. This job: 77, 385, 25. Fits.
- Parts: PCBWay's own price needs a BOM upload. **Estimate** at LCSC prices with PCBWay's buy-extra rule (at least 50 of each
  resistor, capacitor and diode type; spare chips): $73.50 to $88.12 for 5 boards (JLCPCB charges $57.62 for the same 5).
- **5 assembled boards, shipping in:** PCBWay $71.84 + parts = about **$145 to $160**. JLCPCB after the 5 swaps:
  $122.54 + $25.68 shipping = **$148.22** (without the swaps $163.57). Even: PCBWay is cheaper only if its parts bill is
  under $76.38. JLCPCB with only 2 assembled (3 bare): $81.27 + $25.68 = about $107.
- Script: scratchpad pw/cmp.py (same data as price_test.py).

## One test board (2026-12-23, main agent)

The owner: "You see, the entire point was I wanted to test it on one board." Worked out with price_test.py's own functions (same prices, fees and pack rules); nothing new read from the web.

- **JLCPCB will not assemble fewer than 2** (Economic minimum, PRICE_TEST.md). The second assembled board adds only $14.17 (joints $3.59 + its parts $10.58), because setup, stencil and special-part fees are per order.
- **PCBWay assembles no fewer than 5** ("as low as 5 pieces", above). Even if it took 1, the estimate is $109-127 (board $42.84 + assembly $29.00 + parts $37-55): about the same as JLCPCB ($106.95 with the swaps, $122.30 without).

| One working board in hand | USD |
|---|---|
| JLCPCB: 5 bare boards, 2 assembled, factory shipping $25.68 (calculator default address) | $122.30 |
| the same with the 5 part swaps (PART_SWAPS.md, not applied yet) | $106.95 |
| Parts the owner buys and solders, for **one** board (hand parts $46.63, sound board $29.95, sockets and plugs $8.84, standoffs and screws $9.43) | $94.85 |
| **Total, with the swaps** | **$201.80** |
| Total, without the swaps | $217.15 |

- The $285.43 test order had the owner's parts for 2 boards ($188.81), no shipping and no swaps. On that same basis one board comes to $191.47 (96.62 + 94.85): buying the owner's parts for one saves $93.96. With factory shipping, as the files stand today: $217.15; with the swaps: $201.80.
- Not included: shipping from the sellers of the owner's parts, import duty, sales tax; the Mega, speaker, supplies, case. The owner's parts are priced at the unit prices read for the 6-board order; single pieces can cost a little more. The second assembled board gets no hand parts.
- If the owner already has a sound board, take $29.95 off.

## Whole unit against the budget (2026-12-23, main agent)

The owner's budget: ideally under $120 a unit, $140 at most, everything included. Figures are per unit when 6 are made
together (6 of 10 boards assembled), not including the Mega (owned), the UV supply and the fridge supply. Shipping and duty
from Digi-Key, LCSC, Adafruit and Parts Express are NOT counted. Prices read 2026-12-23 unless marked; the price notes from the
helper were checked by the main agent for C48888165, C18212380, C440859, C441183 (LCSC JSON) and DFR0299 (dfrobot.com).

| Line | Per unit | Source |
|---|---|---|
| Board (factory work $26.67, sound board $29.95, two 5 V regulators $21.76, the rest of the owner's parts) | $120.99 | PRICE_6 basis |
| Speaker, Dayton PC105-8 | $17.79 | read 2026-12-16 |
| 9 V adapter, Mean Well GST18A09-P1J | $12.80 | read 2026-12-17 |
| UV and fridge leads (option O7) | $9.88 | decisions.md 15b; cable and labels not checked |
| 3 LED rings, ElectroPeak ELC-02-015 at $0.62 | $1.86 | read; its shipping from abroad and ring size not checked |
| Visitor button | $3.00 | ALLOWANCE, not chosen |
| Case plastic, at most 206 g PETG (solid volume of tray.stl + lid.stl) at Polymaker $18.99/kg | $3.91 | read |
| JLCPCB shipping, $25.68 / 6 | $4.28 | calculator default address |
| **Total** | **$174.51** | |

Cuts that keep the board as laid out (part changes only):

| Cut | Saves | What changes |
|---|---|---|
| U3, U5: OKI-78SR → RLT K7805-2000R3, LCSC C48888165, $2.19 (backup YLPTEC C18212380, $3.11, 507 in stock) | $17.38 | Same pin order and 2.54 mm pitch, 6.5-36 V in, 2 A. Small-brand copy. The board's 22 µF in and 470/220 µF out meet its minimum capacitors; its MAXIMUM load capacitance against C6 470 µF NOT CHECKED. Body 11.5 x 9 x 17.5 mm: clearance to neighbours and hole size NOT CHECKED. RLT has 43 in stock; the YLPTEC backup needs 8 V in against VIN_PROT's 8.27 V worst case (tight) |
| Speaker → GRS 10S-8, $9.99 | $7.80 | Smaller frame |
| The 5 part swaps (PART_SWAPS.md) | $2.56 | Factory files remade |
| 9 V adapter → Triad WSU090-2000, $11.43 (not the -R, which is centre negative) | $1.37 | Plug size from a snippet only |
| **After these** | **$145.40** | |

Cuts that change the board (re-layout and re-check):

| Cut | Saves | What changes |
|---|---|---|
| J4, J5, J6, J11 + plugs: Würth → Cixi Kefa KF2EDGR/KF2EDGK 3.81 mm | $7.13 | Same 3.81 mm pitch; footprints (pin offset, hole size) NOT compared. If they match, this needs no re-layout and the part-only total is $138.27 |
| Sound board: Adafruit 2217 → DFRobot DFPlayer Mini $5.70 + SanDisk 16 GB card $13.95 | $10.30 | New footprint and new sound code |
| **After all of these** | **$127.97** | Still before the other shops' shipping and duty |

Possible, NOT counted (not checked against the mis-plug matrix, decisions.md section 11):

| Cut | Saves | Why not counted |
|---|---|---|
| Drop the SETUP and FRIDGE input guards (U8, U10 and their 20 parts; factory maths re-run) | $5.08 beyond the swaps | Row 5: a 24 V plug in SETUP would then be stopped by nothing. U11 would see up to the assumed 26.4 V against its 26 V rating and burn about 3.9 W. Reversed supplies on those inputs would no longer be blocked |
| U2: Adafruit 2217 → 2210 (2 MB, with amp), $24.95 | $5.00 | Same pinout NOT CHECKED; the show's sounds must fit in 2 MB |
| H5-H8: a cheaper M2.5 x 11 nylon standoff than Würth's $1.854 | up to about $7 | Not looked for |

Caveats: the rings line rests on one shop whose shipping is unknown (the estimate on file was about $8.40 for 3). Assembling only 6 of 10 boards is NOT CONFIRMED with JLCPCB.

Not a cut: the UV input guard stays (a 24 V plug in UV IN would reach the 12 V strip). The steel M2.5 x 8 standoff named
earlier as a cut is the wrong length (decisions.md 15b, rev 3.5): withdrawn. A cheaper M2.5 x 11 nylon standoff was not looked for.
