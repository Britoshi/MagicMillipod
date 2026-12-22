# Part swaps to the board maker's standard stock (checked 2026-12-22). Proposals only; no design file changed.

Stock and prices are today's. Datasheets: `https://datasheet.lcsc.com/datasheet/pdf/<id>.pdf?productCode=<C number>`.

## Result
| Case | JLCPCB fee lines (of 13) | Saved per order at $3.07 |
|---|---|---|
| Four Basic swaps (same values) | 9 | $12.28 |
| Plus the preferred TVS | **8** | **$15.35** |
| Plus your choice of new divider values for R1/R6 and R12 | 6 | $21.49 |
| Plus 10M, only if C26108 is restocked | 5 | $24.56 |

Left in every case: C18, Q1-Q8, U7, U8-U10, U11.
Part-price change is small: under $0.10 per order for the capacitors and resistors; the TVS saves about $0.7 (2 assembled) to $1.8 (5 assembled).

**NextPCB Rev0: a full build from HQ Online stock is NOT possible.** U11 (8 V LDO) has no equal there. Q1-Q8 have a replacement with trade-offs. Of the other 23 lines, 22 have something that ships immediately; R1/R6 (113k) was found only quote-only or 4-7 days, so it is NOT CONFIRMED for Rev0.

## A. JLCPCB
Fee rule, from https://jlcpcb.com/help/article/pcb-assembly-faqs : "The advantage of Preferred Extended Parts is that they are exempt from the Feeders Loading fee for Economic PCB assembly." This assumes the order is Economic assembly. The page is dated (it still says $3, not $3.07).
"Basic exists or not" comes from a full dump of the search API (351 Basic, 1235 preferred).

| Refs | Now | Proposed | Type, stock, unit price | Why equal or better | Datasheet id |
|---|---|---|---|---|---|
| C2, C12, C20 | C15972 0.47 uF 25 V | **C13967** CL21B474KBFNNNE, 50 V X7R 10 % 0805 (ratings from the listing and part number; its row was not found in the sheet text) | Basic, 537k, $0.0168 | Higher voltage. Capacitance at bias NOT CONFIRMED (no curve read); the VCAP need is 72 nF against 470 nF | 02336ea48ea44ca18c72517dd3cb7b47 |
| C14 | C107131 | **C5378** CL21B224KBFNNNE, 220 nF 50 V X7R 10 % | Basic, 616k, $0.014 | Same ratings. Capacitance at bias NOT CONFIRMED for either part | 02336ea48ea44ca18c72517dd3cb7b47 |
| C33 | C107150 | **C1739** FH 0805B333K500NT, 33 nF 50 V X7R 10 % | Basic, 116k, $0.0092 | Same ratings (FH series sheet; part decoded from its number). Bias NOT CONFIRMED | 09fe2daf22580a99fa7fea93ccb20fb7 |
| R2, R7, R13 | C84376 | **C17414** 0805W8F1002T5E, 10.0k 1 % | Basic, 36M, $0.0031 | 100 ppm (sheet table, above 10 ohm), 1/8 W, 150 V: same. Already on the BOM, so the two lines merge | 0a975aaa49b7c97f38a963127be4a823 |
| D1-D3 | C151259 Littelfuse SMBJ28CA | **C19077583** R+O SMBJ28CA | Preferred, 12k, $0.054 | Same VRWM 28 V, VBR 31.1-34.4 V, clamp 45.4 V, 600 W, bidirectional, SMB. **Slightly worse:** leakage 5 uA (the Littelfuse listing on HQ says 1 uA), Ipp 13.22 A against 13.3. Littelfuse's own sheet was not re-read; different maker | 29e006ceaae5808e6d17d021de7bda89 |
| R1, R6 | 113k | no Basic or preferred 113k. Options below, **not chosen** | | | |
| R12 | 255k | no Basic or preferred 255k. Options below, **not chosen** | | | |
| R38, R39, R41 | C114525 10M | **no swap today**: C26108 (preferred 0805 10M) has 0 stock; the only Basic 10M found is 0603 (wrong land) | | | |
| C18 | C170099 4.7 uF 50 V 1210 | **none**: no Basic or preferred 1210; C29823 is 1206 (wrong land) | stays extended | | |
| Q1-Q8 | NTMFS5C628NL | **none**: no Basic or preferred 5x6 MOSFET | stays extended | | |
| U7 | UCC27524ADR | **none** | stays extended | | |
| U8-U10 | LM74502DDFR | **none** | stays extended | | |
| U11 | LM2937ES-8.0 | **none** | stays extended | | |

### R1/R6 and R12 options (same method as decisions.md 2.2 and 5.2; V min / typ / max)
| R1,R6 / R2,R7 | Trip | Release | Note |
|---|---|---|---|
| 113k / 10.0k (now) | 13.98 / 15.38 / 16.82 | 12.75 / 14.06 / 15.42 | |
| 120k (C17436, preferred) / 10.0k | 14.77 / 16.25 / 17.78 | 13.48 / 14.86 / 16.30 | more room above 12.24 V; higher top |
| 100k (Basic, on BOM) / 9.1k (C17855, preferred) | 13.63 / 14.99 / 16.39 | 12.43 / 13.70 / 15.03 | release only 0.19 V above 12.24 V |
| 120k / 11k (C17429, preferred) | 13.54 / 14.89 / 16.29 | 12.35 / 13.61 / 14.93 | release only 0.11 V above 12.24 V |
| 150k (Basic) / 10.0k | 18.17 / 20.00 / 21.89 | 16.58 / 18.29 / 20.07 | fails: trip max above 21.6 V, so 24 V is not always blocked |
| 100k / 10.0k | 12.50 / 13.75 / 15.04 | 11.41 / 12.57 / 13.79 | fails (already rejected) |

In the 9.1k and 11k rows R13 stays 10.0k. With 120k/10.0k the 2.3 figures that use 16.82 V rise to 17.78 V (U11 takes 26 V; its heat at the top goes up).

| R12 / R13 | Trip | Release | Note |
|---|---|---|---|
| 255k / 10.0k (now) | 30.08 / 33.12 / 36.28 | 27.45 / 30.29 / 33.26 | |
| 270k (C17589, preferred) / 10.0k | 31.78 / 35.00 / 38.34 | 29.00 / 32.00 / 35.15 | passes 26.4 V with more margin; top is higher (D3 conducts from 31.1 V anyway) |
| 220k (Basic) / 10.0k | 26.11 / 28.75 / 31.49 | 23.83 / 26.29 / 28.87 | fails: release below 26.4 V |
| 220k / 9.1k | 28.58 / 31.47 / 34.47 | 26.08 / 28.78 / 31.60 | fails: release below 26.4 V |

10M alternatives in 0805 load the gate (the resistor hangs on it through D16 and 1k): at about 40 V on the fridge gate, 10M draws 4 uA, 2.2M (preferred) 18 uA, 1M (Basic) 40 uA, against I_GATE of 40 uA minimum. Not recommended without a new inrush check.

## B. NextPCB Rev0 (HQ Online stock)
"In stock" below means "Ship immediately". Whether "Ship in 4-7 Days" counts for Rev0 is NOT CONFIRMED.

### Q1-Q8
**Candidate: onsemi NTMFS5C612NLT1G**, HQ 933 immediately, $2.34 (1), $2.25 (10); 40 pieces for 5 boards is about $90. Datasheet id edda67a50516bbf1733c02bd5c1dd79d.
- Same maker, same case 488AA, same pinout, so the same land pattern. 60 V, VGS +/-20 V, 175 C, Vth 1.2-2.0 V: same.
- Better: Rds max 1.5 mOhm at 10 V and 2.3 at 4.5 V (now 2.4 / 3.3); RthJC 0.9 (1.3); RthJA 39 (40).
- **Worse:** avalanche energy 451 mJ against 565 mJ. **About twice the gate charge** (Qg 91 vs 52 nC, Qgd 10.9 vs 4.5 nC, Ciss 6660 vs 3600 pF, Coss 2953 vs 1700 pF).
  - Q5 by the 4.5 method (my estimate, assuming 1.1x Rds at 7.6 V and the old temperature curve): edges about 93 / 150 ns (43 / 68). At 6 A, 50 C air: 0.31 W, 66 C (0.22 W, 61 C). At 13.5 A, 60 C: 0.97 W, 108 C (0.93 W, 107 C). Under 125 C.
  - U7 supply: about 4.7 mA, inside the 5 mA bound. VCAP rule: 133 nF needed, 470 nF fitted.
  - **DUTY_MIN = 2 counts (6.1) NOT CONFIRMED**: simulated for the 628; a 125 ns pulse may not fully turn this part on. Re-simulate; 4 is the old fallback.
  - SOA / re-plug surge curves, ringing and audio coupling NOT CONFIRMED.

Also looked at:
- TI CSD18540Q5B (2.2 mOhm, lower charge Qgd 6.7 nC, 175 C): only 80 pieces, "4-7 Days", $2.80; SON land pattern NOT compared with ours. Datasheet id 45425ebd9f23a1198c031b3c2fd5a108.
- Infineon BSC014N06NS (in stock; 40 pieces about $36 against about $90): **rejected by the equal-or-better rule**: 150 C maximum against 175 C. The 4.4 double-fault row (164 C) was worked for the 628 at 2.4 mOhm, not for this 1.45 mOhm part, and was not redone. Also Vth 2.1-3.3 V (1.2-2.0), and its TDSON-8 outline was NOT compared with our 488AA pads.
- BSC027N06LS5 (2.7 mOhm) and BSC028N06NS (2.8): rejected, Rds above 2.4.
- AON6262E (779 immediately, $0.36), BSC016N06NS (110 immediately) and CSD18532Q5B (4-6 days): sheets not read, so not proposed.
- This was a search of named candidates, not a parametric search.
- NTMFS5C628NL, NVMFS5C628NL, NTMFS5C604NL, NTMFS5C645NL: 0 results.

### U11
**No equal found.** Need: fixed 8 V, dropout at most 0.67 V at 0.2 A (decisions 2.3), 26 V input, reverse-input protection, TO-263 with IN / GND tab / OUT.
- MC7808BD2T and L7808CD2T have the package, but drop about 2 V (HQ listing text, "2V@(1A)"; no sheet read): from 8.27 V they would give about 6.3 V, so VIN_MEGA about 5.9 V (needs 7.0). Rejected.
- 0 results or no 8 V version: LM2937, LM2940 (all listed rows are other voltages), LD29080, LD29150, MIC2940, MIC29150, TL750M08, TL750L08, L4940D2T85, NCV8675, LM1084/1085 listings. This is a search by family name, not a full parametric search.
- Way round: leave U11 off Rev0 and hand-solder an LM2937ES-8.0 bought elsewhere (large TO-263 tab, needs hot air or a big iron).

### Other 23 lines
| BOM line | HQ Online |
|---|---|
| C1 group, C3, C9, C14, C32, C33, D1-D3 (Littelfuse), R2, R3, R4, R5, R9, R10, R16, R27, R38, U7, U8-U10 | same part number, ship immediately |
| C18 | same, immediately, 137 pieces |
| C2/C12/C20 | CL21B474KAFNNNE is 3-4 days; CL21B474KBFNNNE (50 V) immediately but only 41 pieces (enough for 10 boards) |
| D16-D18 | Semtech (ST) 1N4148W 4-6 days; JSCJ 1N4148W (100 V, 150 mA, SOD-123) immediately; its sheet was not read |
| R1, R6 | AC0805 113k: quote only. Yageo RC0805FR-07113KL (91k) or UNI-ROYAL 0805W8F1133T5E: 1 %, 100 ppm, 4-7 days |
| R12 | RC0805 255k is 4-7 days; Yageo AC0805FR-07255KL (3950) immediately, 1 %, 100 ppm |

Equals for R1/R6 and R12 rest on the HQ listing text, not a datasheet read.

## Not confirmed, in short
Capacitance under bias (C2 group, C14, C33); HQ delivery times counting for Rev0; NTMFS5C612NL switching behaviour beyond the sum above; R+O TVS surge behaviour beyond its sheet.

## Checked by the main agent (2026-12-22)
Re-read from JLCPCB's search API: C13967 (470 nF 50 V X7R 0805), C5378 (220 nF 50 V X7R 0805), C1739 (33 nF 50 V X7R 0805) and
C17414 (10 kOhm 1 % 100 ppm 0805) are Basic, in stock; C19077583 (SMBJ28CA, SMB, 600 W, 28 V) is extended but **preferred**,
in stock 12,047. The five swaps keep every land pattern. Not yet applied: they need the owner's yes, then the BOM, the
decisions.md 15b numbers and the factory files remade and rechecked.
