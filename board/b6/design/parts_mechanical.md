# B.6 parts: mechanical and pin-order reference

Written 2026-12-18. Every figure was read from the named drawing, datasheet, CAD file or page. **(derived)** = worked out by arithmetic,
**(estimate)** = scaled or judged, **NOT CONFIRMED** = not found; the safe value taken is given and repeated in the list at the end.
"B.5 §" = carried over from `design/parts_mechanical.md`, where the full source is.

Conventions:
- Millimetres. "Top view" = looking down on the component side. Positions use the footprint's own frame: x right, **y down**.
- "Below" = lead length under the part's seat. The board is 1.6 thick, so a lead sticks out by "below" minus 1.6.
- Drill rule (as B.5): hole at least 0.2 over the lead's largest size (its diagonal if square or flat), copper ring at least 0.30.
- The same figures are typed by hand in `b6/kicad/drawings.py`, same section numbers. `check_footprints.py` holds every KiCad footprint to them.
- "LCSC Cxxxx" = the maker's PDF as hosted by LCSC; the link is given at first use.

## Summary of footprints

| § | Refs | Footprint (`MM:` = our `MagicMillipod.pretty`, else KiCad 10's own) | Height above board | Below |
|---|---|---|---|---|
| 1 | J2, J7, J3 | MM:BarrelJack_GlobTek_JACK-C_JACK-L_PC-10A-RA | 10.0 | 2.2 |
| 2 | J1 | MM:BarrelJack_SameSky_PJ-063AH | 9.0 | 3.2 max |
| 3 | J12 | MM:BarrelJack_SameSky_PJ-031DH | 7.6 max | 3.3 max |
| 4 | Q1–Q8 | MM:ONSemi_SO-8FL_488AA_SolidDrainSource | 1.1 | SMD |
| 5 | U8–U10 | Package_TO_SOT_SMD:SOT-23-8 | 1.1 | SMD |
| 6 | U7 | Package_SO:SOIC-8_3.9x4.9mm_P1.27mm | 1.75 | SMD |
| 7 | U11 | MM:TO-263-3_TabPin4_SolidTab | 4.83 | SMD |
| 8 | U4, U6 | MM:DIP-14_W7.62mm_Socket_Drill1.0mm | 10.3 with chip | 3.45 max |
| 9 | U3, U5 | MM:Converter_DCDC_Murata_OKI-78SR_Vertical_Drill1.1mm | 16.5 | 3.3 |
| 10 | XF2 + F2 | MM:FuseHolder_Blade_ATO_Keystone_3557-2 (F2 has none: it stands in XF2) | **20 with fuse** | 2.8 |
| 11 | F1; F3, F4 | MM:Fuse_PTC_Radial_P5.1mm_..._Drill1.1mm; ..._Drill0.8mm | 19.4 | cut |
| 12 | D1–D3 | Diode_SMD:D_SMB | 2.61 | SMD |
| 13 | D4, D8; D7; D5, D6, D9–D15 | Diode_THT: DO-201AD P15.24; DO-41 P10.16; DO-35 P7.62 | 5.5; 2.9; 1.9 | cut |
| 13b | D16, D17, D18 | Diode_SMD:D_SOD-123 (1N4148W; pad 1 = cathode; decisions.md 17.5) | 1.35 | SMD |
| 14 | LED1–3 | LED_THT:LED_D3.0mm | 5.5 | cut |
| 15 | R axial; R, C chips | Resistor_THT:R_Axial_DIN0207 P10.16; 0805, 1206, 1210 | 2.8; 0.6–2.7 | cut; SMD |
| 16 | C15–C17; C22; C4, C8; C6; C5, C7, C34 | Capacitor_THT:CP_Radial D12.5 P5; D10 P5; D6.3 P2.5; D8 P3.5; D5 P2 | **22.0**; 17.5; 12.5; 13.0; 12.5 | cut |
| 17 | SW1, SW3, SW4 | Button_Switch_THT:SW_TH_Tactile_Omron_B3F-100x | 4.5 | 3.5 |
| 18 | SW2 | MM:SW_DIP_x04_Wuerth_418117270904 | 6.95 | 3.9 |
| 19 | J4; J5, J6; J11 | MM:TerminalBlock_Wuerth 4-, 3-, 2-way | 12.5 with plug | 3.8 |
| 20 | J10 | MM:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_..._Drill1.5mm | 13.8 | 3.5 |
| 21 | J8 | MM:JST_XH_B2B-XH-A_..._Drill1.15mm | 9.8 with plug | 3.4 |
| 22 | J13–J19; J9 | MM:MegaHeader_1x08, _1x10, _2x18 (underside); MM:PinHeader_1x10_..._Drill1.15mm | 1.4 solder; 8.6 | 8.54; 3.0 |
| 23 | U2 | MM:AudioFX_Amp_2217_2x14_P2.54mm_Socketed | 25 allowed | 3.4 |
| 24 | NT1, NT2; JP1; TP1–TP11 | NetTie-2_SMD_Pad2.0mm; SolderJumper-2_P1.3mm_Open; TestPoint_THTPad_D2.0mm | 0 | 0 |
| 25 | H1–H4, H9, H10, H12; H5–H8; H11 | MM:MountingHole_3.2mm_M3_Clear7.0mm; _2.7mm_M2.5_Clear6.0mm; MM:Hole_3.2mm_Bare | | |

Tallest on the board: C15–C17, 22.0. The case rule "at least 25 mm above our board" (decisions.md §10) holds.

---

## 1. GlobTek JACK-C-PC-10A-RA(R) and JACK-L-PC-10A-RA(R): J2, J7, J3

Sources: JACK-C, drawing Rev E, p. 2 (`sources/b6ds2/globtek_c.pdf`). JACK-L, Rev E1, p. 3:
https://datasheet.lcsc.com/datasheet/pdf/957d03299073b11f8af6f6260bd5c606.pdf?productCode=C3095430
(`sources/b6ds2/globtek_l.pdf` is only a 3D picture, with no dimensions.)

**One footprint fits both: YES.** Every number of the two "recommended P.C.B. layout (top view)" drawings is the same:

| Figure | JACK-C | JACK-L | Ours |
|---|---|---|---|
| Peg hole, behind the plug face | 2.75, dia 1.6 +0.1/-0 | same | 1.7, unplated |
| Terminal 2, behind the face | 6.0, slot 3.00 x 0.80 | same | slot 3.1 x 0.9, pad 4.4 x 2.2 |
| Four case lugs: distance from the centre line | 4.75 each side, slots 2.00 x 0.80 | same | slot 2.1 x 0.9, pad 3.2 x 2.0 |
| Four case lugs: behind the face | 5.5 and 10.2 | same | same |
| Terminal 1, behind the face | 12.0, dia 1.4 +0.1/-0 | same | 1.5, pad dia 3.0 |
| Body, width x depth x height | 10.0 x 13.0 x 10.0 | same | |
| Opening: centre above the board, diameter | 5.10, dia 6.50 | same | |
| Legs below the seat | 2.2 | same | |
| **Centre pin** | **dia 2.0** | **dia 2.5** | the only difference that matters |

- **Terminal 1 = centre pin = pad 1. Terminal 2 = sleeve = pad 2.**
- **Extra lugs: four, on the metal case.** GlobTek's own evaluation board puts them on the sleeve ("-") copper. Our four lug pads are numbered **2**, so they
  can only take the sleeve's net: PGND_UV on J2, **UV_SW on J7**, PGND_FR on J3. The cases of J2, J7 and J3 are therefore at different potentials and must not touch.
- The fifth hole is a plastic peg.
- No switch contact: pin key `switch` has no pad (`null`).
- The slot thickness of the lugs and terminals is not on the drawing; the slots are GlobTek's own plus 0.1 (its tolerance is +0.1/-0).
- The side view shows the pin pointing away from the dimensioned face. The layout, the photo, the 3D view and the evaluation board all agree with the positions above.

## 2. Same Sky PJ-063AH: J1

Source: `sources/dl1/pj063ah.pdf`, 09/30/2025, p. 2, "recommended PCB layout (top view)".

| Item | Value |
|---|---|
| Terminal 1 = **centre**, 12.0 behind the face | slot 3.0 x 1.0, tab 2.6 x 0.4 |
| Terminal 2 = **sleeve**, 6.0 behind | slot 2.3 x 1.0, tab 1.9 x 0.25 |
| Two shield tabs at 4.5 each side, 5.0 behind | slots 2.5 x 1.0, tabs 2.1 x 0.4 |
| Peg, 3.0 behind | dia 1.6 |
| Body | 10 wide x 13 deep x 9 high; opening centre 5.0 up; legs 3.0 +/-0.2; pin dia 2.0 |

- **There is no switch contact on this sheet** (PINKEYS.md and decisions.md §2.1 list one). Pin key `switch` is `null`. Harmless: the netlist leaves it open.
- Whether the shield tabs join the sleeve inside is not stated. Both pads are numbered 2 (GND), which is right either way.
- KiCad's `BarrelJack_CUI_PJ-063AH_Horizontal` has the same pads (difference 0.00). It is redrawn so that all five jacks share one origin, the plug-face centre, and no silk lies on the board edge.

## 3. Same Sky PJ-031DH: J12

Source: `sources/b6ds2/pj-031dh.pdf`, 09/12/2024, p. 2, "recommended PCB layout (top view)".

| Item | Value (face toward +y, origin = plug-face centre) |
|---|---|
| Terminal 1 = **centre** | (0, -10.9), slot 1.5 x 1.0, tab 1.0 wide |
| Terminal 2 = **sleeve** | (0, -6.0), slot 1.5 x 1.0 |
| Terminal 3 = **switch** | (+2.8, -8.3), slot 1.0 x 1.5 |
| Body | 5.0 +/-0.2 wide, 11.1 +/-0.3 deep, 7.4 +/-0.2 high; opening centre 4.7 up; legs 3.0 +/-0.3; pin dia 1.3 |

- No lugs, no shield, no peg.
- Terminal 3 rests on terminal 2 while no plug is in, so **pad 3 sits at FR_SW**. It has no net; keep GND and other copper clear of it.

## 4. onsemi NTMFS5C628NL, DFN5 5 x 6 (case 488AA): Q1–Q8

Source: `sources/b6ds2/ntmfs5c628nl.pdf`, p. 1 (pinout, marking diagram) and p. 7 (case 488AA issue N, "soldering footprint").

- Top view, pin 1 at the top left: **pins 1, 2, 3 = source, 4 = gate** down the left side; **5 and the tab = drain** on the right.
- Land pattern: lead pads 1.000 x 0.750 at 1.270 pitch; gap to the tab 0.965; tab 4.530 x 4.560 with two ears 0.495 x 0.905. Height 1.10 max.
- KiCad's `ONSemi_SO-8FL_488AA` matches: largest difference 0.001.
- **One change, and it matters:** KiCad's pad 5 is set *not* to join a copper fill (`zone_connect 0`). Our copy sets pads 1, 2, 3 and 5 to a solid join, as gate G2 needs.

## 5. TI LM74502 in SOT-23-8 (DDF): U8–U10

Source: https://www.ti.com/lit/ds/symlink/lm74502.pdf, p. 3 (pins), p. 27–28 (DDF0008A).
1 EN/UVLO, 2 GND, 3 NC, 4 VCAP, 5 VS, 6 GATE, 7 OV, 8 SRC (counter-clockwise from the top left).
TI's lands 1.05 x 0.45 at +/-1.3, pitch 0.65. KiCad's are 1.325 x 0.50: 0.025 short on the outside, 0.30 longer inward. Used unchanged. Height 1.1.

## 6. TI UCC27524A in SOIC-8 (D): U7

Source: https://www.ti.com/lit/ds/symlink/ucc27524a.pdf, p. 3 (pins), p. 42–43 (D0008A).
1 ENA, 2 INA, 3 GND, 4 INB, 5 OUTB, 6 VDD, 7 OUTA, 8 ENB.
TI's lands 1.55 x 0.60 at +/-2.7. KiCad's are 1.95 x 0.60: 0.025 short on the outside, 0.425 longer inward. Used unchanged. Height 1.75.

## 7. TI LM2937ES-8.0 in TO-263 (KTT): U11

Source: `sources/b6ds2/lm2937.pdf`, p. 3 (pins), p. 29–30 (KTT0003B).
**1 = IN, 2 = GND, 3 = OUT, tab = GND.** KiCad numbers the tab 4: pin key `GND_TAB` = pad 4.
TI's lands: leads 2.16 x 1.07 at 2.54 pitch; tab 6.99 long, 10.8 wide; lead-pad centre to the tab's far edge 14.17.
KiCad's `TO-263-3_TabPin4` covers all of it (0.00 short, up to 1.99 longer); gap between lead pads and tab 2.15.
Our copy joins the tab to its copper solidly. Body 14.35 x 10.41, 4.83 high max.

## 8. TI SN74AHCT125N in a DIP-14 socket: U4, U6

Sources: SN74AHCT125 p. 3 (B.5 §6j); Assmann A 14-LC-TT socket, ASS 0810 CO rev 04 (B.5 §6f).
1 1OE, 2 1A, 3 1Y, 4 2OE, 5 2A, 6 2Y, 7 GND, 8 3Y, 9 3A, 10 3OE, 11 4Y, 12 4A, 13 4OE, 14 VCC.
Socket 17.78 x 10.16, 5.10 high, tails 3.15 +/-0.30, recommended hole 1.0. Chip up to 19.69 long. Height with chip 10.2 **(derived upper bound)**.
Our copy: drill 1.0 (KiCad 0.8), and the **courtyard is 0.9 longer at each end**, because the chip overhangs KiCad's socket courtyard by up to 0.6.

## 9. Murata OKI-78SR-5/1.5-W36-C: U3, U5 (B.5 §4)

1 = VIN, 2 = GND, 3 = VOUT, left to right with the labelled face toward +y. Pitch 2.54, pins 0.76 +/-0.05, recommended hole 1.00 +/-0.08.
10.4 wide, 8.64 deep max, 16.5 high, pins 3.3. Drill 1.1 (KiCad 1.0), pads 1.8.

## 10. Keystone 3557-2 holder with the ATOF fuse standing in it: XF2, F2

Sources: Keystone catalogue p. 41: https://datasheet.lcsc.com/datasheet/pdf/b4c520b41b68724db8bb5ee22faeacae.pdf?productCode=C352820 ;
Littelfuse ATOF 287, `sources/b6ds2/atof287.pdf`, 09/27/2024, p. 2.

| Item | Value |
|---|---|
| Holder | 19.8 x 6.8 x 7.4 high; 30 A (UL) |
| Legs | four: two per clip, 13.5 x 3.4; each 1.57 x 0.41, 2.8 long |
| Keystone's hole | dia 1.60 |
| Fuse | 19.1 wide, 18.8 high, 5.1 thick, blades 6.5 |
| **Total height** | 7.4 + (18.8 - 6.5) = **19.7 (derived)**, if the fuse body rests on the holder. Not on either sheet: **NOT CONFIRMED, take 20** |

- **Keystone's own hole is smaller than its leg's diagonal** (1.62 against 1.60): a press fit. Our rule gives drill **1.85**, pad 3.0.
- Both legs of a clip carry the same pad number. Pulling the fuse needs about 20 more above it: lid off.

## 11. Bourns MF-R300 and MF-R185: F1; F3, F4

Source: Bourns MF-R p. 2: https://datasheet.lcsc.com/datasheet/pdf/20de6cc30e68e6441dc42c8f465218c2.pdf?productCode=C208484 (MF-R300 also B.5 §6h).

| | MF-R300 | MF-R185 |
|---|---|---|
| Body, max: width x height x thickness | 12.0 x 18.3 x 3.0 | 12.0 x 18.4 x 3.0 |
| Lead pitch | 5.1 +/-0.7 | 5.1 +/-0.7 |
| Lead | dia 0.81 | dia 0.51 |
| Drill, pad | 1.1, 2.0 | 0.8, 1.8 |

Allow 1 mm of stand-off: 19.4 high.

## 12. Littelfuse SMBJ28CA, DO-214AA: D1–D3

Source: https://datasheet.lcsc.com/datasheet/pdf/4ab84a227fae39f9eac85241b8264ead.pdf?productCode=C151259 p. 5.
Sheet limits: pad width at least 2.26, length at least 2.16, gap at most 2.74. KiCad's D_SMB: 2.30, 2.50, 1.80. Bidirectional: either way round. 2.61 high.

## 13. Axial diodes: pad 1 = cathode = the banded end

| Refs | Part | Body | Lead | Pitch, drill | Source |
|---|---|---|---|---|---|
| D4, D8 | SB560, DO-201AD | 7.2–9.5 x dia 4.8–5.3 | 1.22–1.32 | **15.24**, 1.6 | Vishay 88721 p. 3, https://www.vishay.com/docs/88721/sb520.pdf |
| D7 | 1N5819, DO-41 | 4.1–5.2 x dia 2.0–2.7 | 0.71–0.86 | 10.16, 1.1 | Vishay 88525 (B.5 §6i) |
| D5, D6 | BAT85S, DO-35 | 3.1–3.9 x dia 1.3–1.7 | 0.4–0.6 | 7.62, 0.8 | Vishay 85513 p. 2 (B.5 §6m) |
| D9–D15 | 1N4148, DO-35 | 3.4 max x dia 1.5–1.75 | 0.55 max | 7.62, 0.8 | Vishay 81857 p. 3, `sources/b6ds/d1n4148/v.pdf` |
| D16, D17, D18 | 1N4148W, SOD-123 (decisions.md 17.5, replaces DO-35) | 2.55–2.85 x 1.40–1.70, 1.35 max high | SMD | KiCad D_SOD-123, pads 0.9 x 1.2, span 4.2 | standard SOD-123 outline (pitch is KiCad's) |

SB560 at KiCad's shorter 12.70 pitch would leave only 1.6 from the body to the bend: too tight for a 1.3 mm lead. Leads 25.4 min: cut.

## 14. 3 mm LEDs: LED1–LED3

Source: Everlight 204-10SURD/S530-A3-L p. 4: https://en.everlight.com/wp-content/uploads/2021/02/204-10SURDS530-A3-L_V3.pdf
Lens 3.0 +/-0.2, flange 4.0 +/-0.3, 5.2 +/-0.3 high, leads 0.5 square at 2.54. **Pad 1 = cathode** (flat side, short lead).
Drill 0.9: 0.19 over the diagonal, 0.007 under our rule, accepted as in B.5. The LED2 and LED3 part numbers are not chosen: **NOT CONFIRMED**, any 3 mm LED at 2.54 pitch fits.

## 15. Resistors and chip capacitors

- **Axial, nine parts** (R11, R24–R26, R31–R34, R42; rev 3.5): Yageo MFR-25, 6.3 +/-0.5 x dia 2.4 +/-0.2, lead 0.55 +/-0.05: https://datasheet.lcsc.com/datasheet/pdf/78d4ba5bf7705bcd93e9318716385ddc.pdf?productCode=C172967 . Pitch 10.16, drill 0.8.
- **R16** (10k, since decisions.md 17.5): 1206, KiCad Resistor_SMD:R_1206_3216Metric, body 3.2 x 1.6, 0.6 high, SMD.
  A 7.62 pitch leaves 0.4 from the body to the bend. Not used.
- 0805 (the other 32 resistors: R1–R10, R12–R15, R17–R23, R27–R30, R35–R41, and the small capacitors), 1206 (C1, C11, C19, C23, C24, C35), 1210 (C18): KiCad's own IPC-7351 patterns on the standard bodies.
  Samsung's sheet gives only a rule (land width between 2/3 and 1 times the part): **no maker's pattern was compared, NOT CONFIRMED**; taken as standard.

## 16. Radial electrolytics: pad 1 = plus

| Refs | Part | Can, largest | Pitch | Lead | Drill | Source |
|---|---|---|---|---|---|---|
| C15–C17 | Panasonic EEUFR1V102 | dia 13.0 x **22.0** | 5.0 +/-0.5 | 0.6 +/-0.05 | 1.2 | FR sheet p. 1, https://datasheet.lcsc.com/datasheet/pdf/b4990d306adae1aff4b5e62ea77b1ba9.pdf?productCode=C128518 |
| C22 | Nichicon UHE1H221MPD | dia 10.5 x 17.5 | 5.0 | 0.6 | 1.0 | UHE sheet p. 1 |
| C4, C8 | Rubycon YXJ 6.3 x 11 | dia 6.8 x 12.5 | 2.5 | 0.5 | 0.8 | YXJ sheet: https://datasheet.lcsc.com/datasheet/pdf/e4a40c021ad2baa60c037d4479ef99de.pdf?productCode=C88754 |
| C6 | Rubycon YXJ 8 x 11.5 | dia 8.5 x 13.0 | 3.5 | 0.6 | 0.8 | same |
| C5, C7, C34 | Rubycon YXJ 5 x 11 | dia 5.5 x 12.5 | 2.0 | 0.5 | 0.8 | same |

## 17. Omron B3F-1000: SW1, SW3, SW4 (B.5 §6f)

Holes 6.5 x 4.5, dia 1.0, terminals 0.7 x 0.3, plunger top 4.3 +/-0.2. The two holes **6.5 apart** are joined inside (one pad number); the switch closes between the rows 4.5 apart.

## 18. Würth 418117270904, 4-pole DIP switch: SW2 (B.5 §6f)

Rows 7.62, pitch 2.54, body 11.16 x 9.9, actuator top 6.85, pins 0.6 x 0.2 (drill 0.85). Each pole joins the two pins straight across. Numbered like a DIP-8: **nA = pad n, nB = pad 9 - n**.

## 19. Würth 3.81 mm pluggable terminals: J4, J5, J6, J11 (B.5 §6c)

Headers 691322310004, ...003, ...002. Pin row 8.0 behind the open face, 1.2 from the rear; body 2.5 past the end pins; 7.2 high; pin 0.8 square, 3.5 below; hole 1.4.
**Open face toward +y, pin 1 at the left.** On the top board edge they are turned 180 degrees, so pin 1 is then at the right as seen from above.
The plug stands 9.0 out of the open face **(derived)**; allow 12.5 for its top **(estimate)**.
The 2-way sheet (J11) was not read: its length, 8.81, is worked out from the 3- and 4-way: **NOT CONFIRMED**.

## 20. Phoenix MKDS 1,5/2-5,08 (1715721): J10 (B.5 §6b)

Pitch 5.08, body 10.16 x 9.8, 13.8 high, pin 0.9 square and 3.5 long. Pin row 4.6 from the wire-entry face, which points to +y. Drill 1.5 (the sheet's 1.3 only just takes the 1.27 diagonal).

## 21. JST B2B-XH-A: J8 (B.5 §6d)

Pitch **2.50**, body 7.4 x 5.75, 7.0 high (9.8 with plug), post 0.64 square and 3.4 long. Drill 1.15.
Slotted face toward -y, pin 1 at the left in that view. Which side the slots are on was worked out in B.5: **NOT CONFIRMED**, look at a real one.

## 22. 2.54 mm headers: J13–J19 (underside), J9

- J19: Ckmtw 2x18, https://datasheet.lcsc.com/datasheet/pdf/f1e3228f4f7a49d49737122348437589.pdf?productCode=C168945 ; J14–J18: Zhouri 1x8,
  https://datasheet.lcsc.com/datasheet/pdf/2b0aad031cd5aaf3aaf9d995e0fb9960.pdf?productCode=C5156616 . Plastic 2.54, pin 6.0 under it, tail 3.0, pin 0.64 square, hole 1.02.
- J13, 1x10 (LCSC C57369): its sheet leaves the plastic height and the pin length open. **NOT CONFIRMED: check 2.54 and 6.0 when ordering**, or J13 will hold the board off the others.
- **Stack: 8.5 (Mega socket) + 2.54 = 11.04 between the Mega's top and our underside (derived).**
- Footprints are drawn **as seen from above** and placed on the top side, rotation 0, **never flipped**. Pad 1 = the first pin below. The solder joints take a narrow strip on top, the plastic a courtyard on the bottom.

| Ref | First pad (Mega x, y; y up) | Order |
|---|---|---|
| J13 | 18.80, 50.80 | along x: SCL, SDA, AREF, GND, D13 … D8 |
| J14 | 45.72, 50.80 | along x: D7 … D0 |
| J15 | 68.58, 50.80 | along x: D14 … D21 |
| J16 | 27.94, 2.54 | along x: NC, IOREF, RESET, 3V3, 5V, GND, GND, VIN |
| J17 | 50.80, 2.54 | along x: A0 … A7 |
| J18 | 73.66, 2.54 | along x: A8 … A15 |
| J19 | 93.98, 50.80 | rows falling in y: 5V 5V, D22 D23, … D52 D53, GND GND; even pins at x 93.98, odd at 96.52 |

KiCad's template numbers its 2x18 from the **GND** end. Ours starts at the 5V end, so compare by position and name, not by pad number.

## 23. Adafruit 2217 sound board: U2

Source: Adafruit's own board file "Adafruit EZ-SFX with Amp.brd": https://github.com/adafruit/Adafruit-Audio-FX-Sound-Board-PCBs

| Item | Value | Against decisions.md §7 and FACTS §4 |
|---|---|---|
| Outline | 50.8 x 22.86 | confirmed |
| Two rows of 14, 2.54 pitch | 20.32 apart | confirmed |
| Four holes | dia 2.5 on 46.482 x 18.542 | confirmed |
| Pin names and order | all 28 | confirmed against the silk text in the board file |
| Pins | Vin, Gnd, BUS, PB, TX, RX, UG, V+, V-, CS, Gnd, R, L, Gnd (pads 1–14); Rst, 0–10, Act, Gnd (pads 15–28) | both rows counted from the USB end |
| R+, R- terminal pads | 41.0 right of Vin; 4.9 and 8.4 below it | |

- Our frame: origin = Vin, micro-USB toward -x. Module from (-7.62, -1.27) to (43.18, 21.59). The USB is taken to stick out 0.25: **NOT CONFIRMED**.
- **Height in its sockets:** socket 8.5 +/-0.15 + pin plastic 2.54 = **11.04** from our board to the module's underside **(derived)**. The socket figure is Würth's 20-way (B.5 §6-L);
  the 14-way sheet and its tails were **not read**. Allow 25 to the top of its terminals **(estimate)**.
- A battery connector hangs **under** the module at its USB end, x -8.6 to -1.1, y 6.2 to 14.2 from Vin. Height not read: **NOT CONFIRMED, take 6**, so at most 4 high below it.

## 24. Net ties, jumper, test points: NT1, NT2, JP1, TP1–TP11

KiCad's `NetTie-2_SMD_Pad2.0mm`: two 2 mm pads joined by a **2.0 wide** copper bridge (at least 1 asked for), with KiCad's own net-tie marking. Proof: a test board with two nets joined by it passes KiCad's
rule check; the same board without the marking is reported as a short.

## 25. Holes and standoffs

| Holes | Hole | Kept clear, both sides | Standoff |
|---|---|---|---|
| H1–H4, H9, H10, H12 | 3.2 | dia 7.0 | M3 (H9, H10, H12: 970110321, M3 x 11) |
| H5–H8 | 2.7 | dia 6.0 | M2.5 x **11**, see below |
| H11 | 3.2 | dia 3.7 | **none** |

| Standoff | Thread x length | Across flats | Across corners (derived, flats x 1.1547) |
|---|---|---|---|
| Würth 970110321 | M3 x 11 | 5.5 | 6.35 |
| Würth 970080154 | M2.5 x 8 | 5.0 | 5.77 |

Both flats come from distributors' listings; Würth's own sheets refused access: **NOT CONFIRMED on the maker's drawing**.

**H11: leave the standoff out.**
- H11 is 3.81 from D21's pin (J15) and 3.81 from the 5V pin (J19). Each header's plastic ends 1.27 beyond its pin, so there is 2.54 on each side of the hole: **5.08 in all**.
- The standoff is 5.5 across its flats, its narrowest size. **It fits in no orientation.** A screw head on top, 5.5 to 6 wide, would also reach 2.75 to 3.0, where the two solder pads start (2.9 from the hole's centre).
- H9, H10 and H12 hold the board, with the 86 header pins. H11 stays a bare hole.
- At H9 and H12 the nearest pins are 5.08 away, so the plastic starts at 3.81: a 6.35 hex (3.18 to the corner) clears by 0.63.

**H5–H8: two corrections to decisions.md §15b.**
- 970080154 is **8 mm** long, but the module sits **11.04** up. It needs **11 mm**, like H9–H12.
- It is brass, 2.89 from centre to corner. The module's live speaker pads come within **2.80** (L) and 2.95 (R+) of the hole centres. Use **nylon** M2.5 x 11 standoffs, or none at that end.
- The module's holes are 2.5: tight for an M2.5 screw. Try one, or use M2.

---

## 26. How the footprints were checked

`check_footprints.py` loads every footprint with KiCad's own Python and compares it with `drawings.py`, typed separately from the sheets.

| Check | Result |
|---|---|
| Loads in pcbnew 10.0.9 | 45 footprints, 169 parts (F2 has none) |
| Hole positions against the drawings | 0.00 difference on all through-hole parts |
| Land patterns against the makers' | largest shortfall **0.025** (U7, U8–U10); our limit 0.05 |
| J13–J19 against KiCad's Arduino_Mega template, position **and** name | 86 of 86 pins; largest difference **0.004**; D8 to D7 gap 4.06 |
| H9–H12 against the template | within the same 0.004 |
| Net ties through KiCad's rule check | pass; fail without the marking |
| Planted errors (mirrored header, 2.50 pitch, swapped jack pads, gate at the wrong corner, …) | **24 of 24 caught**, clean copy passes |

Changed after the first run, and why:
- The land check first compared pad centres, which is wrong where our pads are longer than the maker's. It now asks whether our pads cover the maker's lands. The 0.05 limit did not change.
- The DIP-14 courtyard was really too short, so the footprint was changed, not the check. U2's drill went from 1.10 to 1.15 to meet the drill rule without a rounding allowance.

## NOT CONFIRMED (complete list)

**Check before ordering:** J13's plastic height and pin length (§22). Standoff flats, from distributors only (§25). LED2 and LED3 parts (§14). The 14-way socket's height and tails (§23). J11's 2-way length (§19).
**Check on the real parts:** fuse height in the holder, 20 taken (§10). The 2217's USB overhang, 0.25, and battery connector height, 6 (§23). JST slotted side (§21). GlobTek lug and terminal thickness (§1).
**Check on one ELEGOO Mega:** all header and hole positions, ICSP positions, and heights of what stands under our board (AREA_BUDGET.md §5). Everything here uses Arduino's own outline.
**Taken as standard:** chip land patterns (§15). Plug-body sizes of the three adapters: unknown; AREA_BUDGET.md §3 says what width there is room for.
