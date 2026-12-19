# Confirm before ordering: MagicMillipod carrier, rev B.5

> **ON HOLD (2026-12-17): DO NOT ORDER B.5.** Two new facts change the board (revision B.6): a 24 V white LED strip
> (AXMOTUT COB, 3 m) now shows the exhibit under normal light for 30 seconds before the UV show, and the UV light's own
> supply is 12 V 10 A (a full 5 m Waveform realUV reel draws 6.0 A, over B.5's 5 A UV path). See `TODO.md`. The B.5
> state is kept in `_rollback/`.

Written 2026-12-16 for B.4; brought up to B.5 the same night. Every "NOT CONFIRMED" item from the design files is in one
of the two groups below. The table at the end shows where each one went.

B.5 in one line: one 12 V adapter (5 A, 5.5 x 2.1 mm plug) powers the board, the amplifier and the UV light; the UV light
plugs into its own DC socket J7 "UV OUT" (5.5 x 2.5 mm, Wurth 694108301002); the W1 link and the 4-way screw terminal are
gone (`design/decisions.md` section 12).

2026-12-17: the code now dims the UV light at 25 kHz (`design/decisions.md` section 12). C1 then carries more ripple current:
it must be the Panasonic FR, and its ripple rating is checked in A6.

How to use this list:

1. Make the five choices in the first table.
2. Work down group A in order.
   - A1 to A4 must be settled before the circuit boards are ordered, because they could change the board itself.
   - A5 to A11 are checks at the shopping cart, using the datasheet line named.
   - A12 to A15 are caliper measurements on the real parts, taken before the case is printed.
3. Group B needs no action before ordering.

"Item n" refers to the table "MEASURE BEFORE PRINTING" in `case/README.md`.

## First: the owner's five open choices

| Choice | Options already found | What it decides |
|---|---|---|
| UV light | Not chosen. Its voltage and current are unknown (`design/decisions.md` line 320). It must be a plain 12 V DC light (no built-in mains driver); the board dims it by switching it on and off 25 000 times a second (25 kHz PWM, the code's rate since 2026-12-17). Its current must be within the limit (A5): with the adapter in the J1 jack, up to 3.74 A with an 8 ohm speaker at full volume, 2.82 A with a 4 ohm speaker at full volume, 3.85 A at normal volume (`tests/numbers/RESULTS.md` section 18). | It decides F2 (A5), whether Q2 needs a heatsink (A15), and whether J1 with the 5 A adapter is enough (over 3.85 A: a bigger supply into the screw terminal J1B). The light most likely has a female socket (in the owner's original build a male screw-terminal plug went into the UV light), so the lead is male-to-male: a 5.5 x 2.5 mm plug at the board end (UV OUT) and a plug of the light's size at the other, most likely 5.5 x 2.1 mm; check that size against the light you buy (`parts_to_buy.csv`, the UV light lead line). |
| Speaker | Dayton PC105-8 (Parts Express 295-160, 8 ohm), or GRS 10S-8 (8 ohm, smaller frame). The PC105-4 is out of stock (`TODO.md` line 29). | Loudness and current. Both fit the board's SPEAKER plug. With one adapter for everything (B.5) it also sets the largest UV light on J1: 3.74 A with either 8 ohm speaker at full volume (a 4 ohm one would give 2.82 A). |
| 5 V regulator (U3) | Murata OKI-78SR-5/1.5-W36-C: 1.5 A, about $5 to $7 (`design/decisions.md` line 32 sets this against $26.95 for the regulator it replaced). Pololu D24V22F5: 2.5 A; its own price is not in the files. | Both fit the same five holes. Pick the Pololu if a Pico W might run with the light brightness cap removed: that case is 1.685 A, over the Murata's 1.5 A (`tests/numbers/RESULTS.md` line 411). |
| LED rings (3 per unit) | Generic 7-LED WS2812B rings, about 23 mm (pads and holes vary by maker), or Adafruit NeoPixel Jewel 7 (product 2226) (`TODO.md` lines 49-50). | Nothing on the board: rings are wired by cable. |
| Which Pico | Pico, Pico 2 or a W version. The H / "with headers" versions come with pins already fitted (`design/decisions.md` line 322). | Whether you also buy 2 male pin strips per Pico. The board already copes with the Pico 2's early-chip input fault. |

The 12 V adapter is no longer an open choice in B.5 for a UV light up to 3.85 A: 12 V, 5 A (60 W), 5.5 x 2.1 mm plug,
centre positive, and not bigger when it feeds the J1 jack (A2 and `parts_to_buy.csv`). A light over 3.85 A needs a bigger
12 V supply into the screw terminal J1B instead (A5).

## Group A: could make a board or the case unusable if wrong (15 items)

### Before ordering the circuit boards

**A1. The factory files must match the final board file** (my own finding, not from a design file).
- **Gates:** board order.
- **Now (checked 2026-12-17):** the **B.5 board is final and the zip was made from it.** `sh kicad/fab/make_fab.sh
  kicad/magicmillipod.kicad_pcb` ran at 00:03 on 2026-12-17 and ended with "make_fab: OK" (`tests/_logs/fab_make.txt`).
  The zip (00:03:06) is newer than the board file (00:02:51), and `source_sha256` in `kicad/fab/out/board_facts.json`
  equals the board file's fingerprint (starts `a3256e9a79e8`): the test suite's "factory files: made from the current
  board" check passed on 2026-12-17. The board has the UV OUT jack J7 (Wurth 694108301002), no link W1 and no net
  UV_PSU_RAW.
  A test that stays true: `grep -c UV_PSU_RAW kicad/magicmillipod.kicad_pcb` must print 0 (it printed 0 again on 2026-12-17).
- **Rule that stays true:** the zip `kicad/fab/out/magicmillipod-fab.zip` is good only if `source_sha256` in `kicad/fab/out/board_facts.json` equals the fingerprint of `kicad/magicmillipod.kicad_pcb` (`shasum -a 256 kicad/magicmillipod.kicad_pcb`). Check it once more just before uploading.
- **If the board file is changed again:** run `sh kicad/fab/make_fab.sh kicad/magicmillipod.kicad_pcb` and upload only when it ends with "make_fab: OK" and the two fingerprints match.
- **Before paying:** in the factory's viewer, check that J1 shows three OVAL slots, and that J7 (UV OUT) shows three OVAL slots too (its hole pattern is the same as J1's: `design/parts_mechanical.md` section 6a-2).
- **History (B.4, 2026-12-16):** the fingerprints did not match while this list was first written: the zip's board started `f290309c2442`, and the board file had other fingerprints at 19:47 and at 19:50 (something was still editing it). The footprints and values of the 60 fitted parts still equalled the parts list at 19:48 and 19:57. At 22:14 the board file was still B.4 (`grep -c UV_PSU_RAW` printed 6); the B.5 board was there at 23:45.
- **If wrong:** do not upload; make the zip again.

**A2. Barrel jacks J1 (12V IN) and J7 (UV OUT), and the adapter's plug: do the pins go into the board's slots, is the sleeve on terminal 2, and does the adapter fit only 12V IN?**
- **Gates:** board order and parts order (the 12 V adapter).
- **Source:** `kicad/README.md` lines 178-179 and 187-188; `design/parts_mechanical.md` NOT CONFIRMED item 23; board checker C.drill:J1.thickness and C.jackedge. For J7 and the adapter (B.5): `design/decisions.md` section 12; `tests/numbers/RESULTS.md` section 18; `tests/sim/RESULTS.md` section "A plug in the wrong socket (circuit 6)"; `TODO.md` (B.5 entry). J7's datasheet: `design/parts_mechanical.md` section 6a-2 (5 A, 30 V DC; hole pattern and terminals the same as J1's; the same two NOT CONFIRMED points as J1: how far it may overhang the edge, and sleeve = terminal 2). `design/decisions.md` (section 2.6, J7 row, and section 12 row 2) and `design/netlist.json` name the same J7: the 5.5 x 2.5 mm Wurth 694108301002.
- **Why J7 is a different jack:** the simulation found that the 12 V adapter pushed into UV OUT overheats the UV switch Q2 (adapter the right way round) or the diode D4 (adapter reversed). With a 5.5 x 2.5 mm jack for UV OUT, the adapter's 5.5 x 2.1 mm plug cannot go in. That protection works only if the adapter really has a 2.1 mm plug: **a 5.5 x 2.5 mm adapter would fit UV OUT and defeat it.**
- **Settle J1:** buy ONE Wurth 694106301002 first.
  - Measure each tab with calipers. Every tab must be thinner than the 0.7 mm slot; 0.5 mm or less gives the same 0.2 mm play as the rest of the board.
  - The side tab (terminal 3) must be no wider than 2.7 mm; its slot is 2.9 mm long.
  - Plug the 12 V adapter into the loose jack. The rear tab (terminal 1) must read +12 V against the front cross tab (terminal 2).
  - Check that the board factory can make 0.7 mm plated slots.
- **Settle the adapter:** its label or listing must say 12 V, 5 A (60 W), 5.5 x 2.1 mm plug (2.1 mm centre hole), centre positive. Not bigger than 5 A if it plugs into J1: F1 and F2 together hold 8 A for hours and no fuse protects the 5 A jack; a bigger supply only through the screw terminal J1B.
- **Settle J7:** buy ONE Wurth 694108301002 at the same time.
  - Measure its tabs the same way as J1: its hole pattern is the same as J1's (`design/parts_mechanical.md` section 6a-2).
  - Push the 12 V adapter's plug into the loose J7: it must **NOT** go in.
  - Push a 5.5 x 2.5 mm plug (the UV light's lead) into it: it must go in, its centre must connect to terminal 1 (the board's UV light plus) and its sleeve to terminal 2; check with a meter.
  - J1 and J7 look alike. Keep them apart and mark J7 (for example a dot of paint) so they are not swapped when soldering.
  - After soldering, on EVERY board, before it is powered for the first time: push the 12 V adapter's plug into UV OUT. It must NOT go in. Then push it into 12V IN, where it must go in. If it goes into UV OUT, the two jacks were swapped: unsolder and swap them before any power is applied.
  - The other way round is not blocked: the UV light's 5.5 x 2.5 mm plug goes into 12V IN (J1's 2.0 mm pin) and makes loose contact (`design/parts_mechanical.md` section 6a-2). With nothing else plugged in that does nothing (simulation case c, harmless), but the light belongs in UV OUT.
- **If wrong:**
  - J1: widen the J1 slots in the footprint and rebuild before ordering. Or leave J1 off every board and bring 12 V in through the screw terminal J1B (same circuit; the case has a second "12V IN" opening for it).
  - J7 tabs do not fit: fix the J7 footprint and rebuild before ordering.
  - The adapter's plug goes into J7: stop. Check that the jack is the 694108301002 and that the adapter's plug is 5.5 x 2.1 mm; change whichever is wrong. Never run a unit whose adapter fits UV OUT.

**A3. 2-way pluggable header J11 (Wurth 691322310002): its own drawing was never read.**
- **Gates:** board order and case print.
- **Source:** `kicad/README.md` line 181; board checker C.note.plug:J11.
- **Settle:** on the 691322310002 datasheet, check four figures:
  - pitch 3.81 mm;
  - pin 0.8 mm square;
  - pin row 8.0 mm behind the open face;
  - body length about 8.8 mm (the case opening is 9.41 mm).
- **If wrong:** fix the footprint (and case item 12) before ordering.

**A4. Check the real amplifier against its drawing** (my own suggestion, not a NOT CONFIRMED item).
- **Gates:** board order.
- **What was found:** H5 to H8 are drilled at 76.2 x 43.94 mm. That is a dimensioned figure on the Parts Express drawing (`design/parts_mechanical.md` lines 362-363; `design/decisions.md` line 250), but no real amp board has been measured.
- **Settle:** buy ONE Parts Express 320-699 first. Measure the centre-to-centre spacing of its four holes. More than about 0.2 mm off the drawing and the M2.5 screws will not line up.
- **If wrong:** move H5 to H8 in `design/placement.json` and rebuild the board before ordering.

### At the shopping cart

**A5. UV light current within the limit, then the UV fuse F2: which fuse, and will it fit?**
- **Gates:** parts order (the UV light, F2, the Q2 heatsink and the 12 V supply).
- **Source:** `kicad/README.md` line 189; `design/decisions.md` section 2.6 (F2 row) and section 12; `tests/numbers/RESULTS.md` section 18 (UV current limits table, rows 18.05-18.07); board checker C.drill:F2.
- **First, the UV light's current must be within the limit** (B.5: one 12 V adapter feeds the board, the amplifier and the light). Read the light's current (or its watts divided by 12) from its listing. With the 5 A adapter in the J1 jack:
  - 8 ohm speaker at full volume (both speakers on offer): up to 3.74 A;
  - 4 ohm speaker at full volume: up to 2.82 A;
  - normal volume: up to 3.85 A (set by F2).
  - Over that, up to 5 A: a 12 V supply bigger than 5 A into the screw terminal J1B (never into the J1 jack), the MF-R700 in F2 and a heatsink on Q2 (A15). Over 5 A: not allowed (the UV path was worked out for 5 A, and J7 is rated 5 A: `design/parts_mechanical.md` section 6a-2).
- **Then choose the fuse from the UV light's current:**
  - Up to 3.85 A: Bourns MF-R500. It holds 3.85 A at 50 C.
  - Up to 5 A: Bourns MF-R700. It holds 5.39 A at 50 C (`tests/numbers/RESULTS.md` lines 740-742, rows 17.35-17.37).
- **Check its fit:** no drawing was read for either fuse. On the chosen fuse's datasheet row, check:
  - lead spacing 5.1 or 10.2 mm (the board has holes for both);
  - lead diameter 1.0 mm or less (holes are 1.2 mm);
  - body up to 17.6 x 4.0 mm;
  - height up to 26 mm.
- **If none fits:** stop and ask. (The old fallback, "a fuse in the UV supply's lead", no longer applies: in B.5 there is no separate UV supply lead. No B.5 replacement has been worked out.)

**A6. C2, 470 uF 16 V; and C1's ripple-current rating (470 uF 35 V).**
- **Gates:** parts order and case print.
- **Source:** C2: board checker C.capspacing:C2 and C.drill:C2; case item 13. C1: `tests/numbers/RESULTS.md` section 19 (rows 19.12, 19.13, 19.15, 19.16, 19.27) and `tests/sim/RESULTS.md` check 2.29.
- **Settle C2:** on its datasheet, check:
  - the series is general-purpose, not "low ESR", "low impedance" or polymer;
  - the can is 10 mm across or less (10.5 mm with tolerance);
  - the lead spacing is 5.0 mm, or 3.5 mm on an 8 mm can (spread the leads);
  - the leads are 0.7 mm or less.
- **If C2 is wrong:** choose another part. A low-ESR C2 can stop the Murata regulator from starting (`design/decisions.md` line 271). A can over 10.5 mm blocks the case's AUX opening.
- **C1 (since the UV PWM runs at 25 kHz, 2026-12-17):** C1 carries the UV light's ripple current, about 0.99 A rms normally
  (3.85 A light at 50 % duty, amplifier plugged in) and up to 1.50 A rms at the worst gated case. **C1 needs a ripple-current
  rating of at least 1.5 A rms at 25 kHz.** (C2 sits behind the regulator and is not counted: section 19.)
  - Buy the Panasonic EEUFR1V471 (FR series). It is listed at **1.79 A** ripple current (element14 and RS listings); the
    conditions of that rating were **not confirmed**. On Panasonic's FR datasheet, read the EEUFR1V471 row's ripple current
    and the frequency and temperature it is given at (FR ratings are usually at 100 kHz and 105 C), and the frequency factor
    for 25 kHz: the rating times that factor must be 1.5 A or more.
  - The Nichicon UVR1V471MPD is no longer allowed: it is listed at about 650 mA, too small at 25 kHz.
  - With the amplifier unplugged, C1 reaches 1.69 to 1.80 A for moments of each 10 s fade (information): at the FR's listed
    1.79 A.
  - **If wrong:** choose another 470 uF 35 V low-impedance part with the same 10 x 16 mm can, 5.0 mm lead spacing and 0.6 mm
    leads, rated 1.5 A rms or more at 25 kHz.

**A7. C5, 22 uF 50 V.**
- **Gates:** parts order.
- **Source:** `kicad/README.md` line 184; board checker C.capspacing:C5 and C.drill:C5.
- **Settle:** on the datasheet, check:
  - the can is 6.3 mm across or less;
  - the lead spacing is 2.0 or 2.5 mm (the holes are 2.54 mm apart);
  - the leads are 0.7 mm or less;
  - the height is up to 12.5 mm.
- **If wrong:** choose another part. A 5 mm-spacing or 8 mm-wide part does not fit between its neighbours.

**A8. Lead sizes of the other generic parts.**
- **Gates:** parts order.
- **What was found:** no datasheet was read for these, so the board checker could not confirm their holes. Source: `kicad/README.md` lines 183-184, and the board checker C.drill lines for R1 to R29 (26 resistors), C3, C4, LED1, U1 and U2.
- **Settle:** read the lead (wire) diameter on each datasheet.

| Parts | Must be |
|---|---|
| Resistors | 0.6 mm or less, DIN 0207 body (up to 6.3 x 2.5 mm) |
| C3, C4 | 0.6 mm or less, spacing 5.0 or 2.5 mm, body up to 6.0 x 3.2 mm |
| LED1 | leads fit a 0.9 mm hole |
| Socket strips | tails fit a 1.0 mm hole (the Wurth strips do: Wurth asks for 1.02 +/-0.15 mm) |

- **If wrong:** they will not go through the holes; buy another series.

**A9. Regulator U3: the exact variant, and which way up.**
- **Gates:** parts order.
- **Source:** `design/parts_mechanical.md` lines 277-281 and 340; NOT CONFIRMED item 11.
- **Settle:**
  - Order the Murata **OKI-78SR-5/1.5-W36-C** (vertical), not the -W36H-C: the horizontal one's pins read the other way round.
  - Download Murata's current datasheet and check pin 1 = +Vin, 2 = GND, 3 = +Vout, and the 300 uF low-ESR output limit. The copy that was read is revision C05, from a mirror site.
  - A Pololu D24V22F5 goes in parts side UP.
- **If wrong:** 12 V lands on the 5 V side and destroys the regulator and the 5 V parts. If a -W36H-C arrives, send it back and order the -W36-C; do not fit it. If Murata's current datasheet shows a different pin order, stop and re-check the U3 footprint before ordering boards.

**A10. Screw terminals: the 5.08 mm pitch.**
- **Gates:** parts order.
- **Source:** `design/parts_mechanical.md` section 6b and NOT CONFIRMED item 24.
- **Settle:**
  - Buy Phoenix MKDS 1,5/ 2-5,08 (1715721) for J1B, J2 and J10.
  - B.5: the 4-way block MKDS 1,5/ 4-5,08 (1715747) was B.4's J7. J7 is now the UV OUT jack (A2). Do not buy the 4-way.
- **If wrong:**
  - Never buy 5.00 mm pitch blocks (generic, or Wurth 691137710002). They are 0.08 mm short per pin, and the error adds up where blocks sit side by side (J2 and J10 form one row). If some arrive, return them and order the 5.08 mm Phoenix parts.

**A11. Pluggable plugs: do the Wurth plugs really mate with the Wurth headers?**
- **Gates:** parts order.
- **Source:** `design/parts_mechanical.md` NOT CONFIRMED item 25.
- **What was found:**
  - The header datasheets (691322310002/3/4) and the plug datasheet (691361300003/4) do not name each other.
  - The 2-pin plug's number is not in the files.
- **Settle:** check that the header's product page lists the plug as its mating part, or buy one header and one plug and try them.
- **If wrong:** buy the plug Wurth lists for its series 322 3.81 mm headers, then re-measure its height for A14.

### When the parts arrive, before printing the case

After every measurement that differs: put the number in the `design/placement.json` field named in `case/README.md` lines 145-163, then run `sh case/build.sh` and `sh tests/case/run.sh`.

**A12. Amplifier: the measurements the case is built round.**
- **Gates:** case print.
- **Source:** case items 1 to 5; `design/parts_mechanical.md` NOT CONFIRMED items 14, 17, 18; `kicad/README.md` line 190.
- **Measure:**
  - the top of its tallest part above the underside of its board (24.13 mm allowed);
  - each hole centre to the board edges (3.94 / 3.43 mm assumed);
  - the volume shaft: centre from the long edge, centre height, bushing diameter (7 mm assumed) and length (6 mm), and shaft tip to board edge;
  - the amp board's thickness (1.6 mm assumed).
- **Why it matters:** the tightest fit in the whole case is 0.08 mm above the volume bushing, in the worst case.

**A13. Pico and sound board heights in their 8.5 mm sockets.**
- **Gates:** case print.
- **Source:** case items 6 to 8; `design/parts_mechanical.md` NOT CONFIRMED items 4 to 7; `kicad/README.md` line 180.
- **Measure:**
  - the USB connector's centre above the carrier board (case openings: Pico 8.69 to 18.19 mm, sound board 8.99 to 18.49 mm);
  - the plugged-in height (16 mm allowed);
  - the sound board's USB overhang (0 to 0.5 mm assumed);
  - your USB cables' moulded plugs (up to 11 x 8.5 mm).
- **Note:** shorter sockets than 8.5 mm also change these numbers.

**A14. Connectors at the case wall.**
- **Gates:** case print.
- **Source:** case items 9 to 12; `design/parts_mechanical.md` NOT CONFIRMED items 24 and 25.
- **Measure:**
  - the barrel plug's axis, 6.4 mm above the board, and the plug body, up to 11 mm across (J1 and J7: both 6.4 mm, `design/parts_mechanical.md` sections 6a and 6a-2);
  - the pluggable plugs: top up to 12.5 mm, and the underside no more than 0.5 mm below the board top;
  - the screw-terminal wire holes, 2.3 to 5.1 mm above the board (estimated; J1B);
  - the real width of J11 (9.41 mm).
- **B.5:** `case/README.md` now has J7 as the UV OUT jack (row "Barrel jack J7 (UV OUT)"), and the case has its own
  12.6 mm UV OUT opening, made like J1's (case check 3.7: every barrel jack opening on its plug's axis). It allows a
  straight plug body up to 11 mm across: an angled plug, or a body over 11 mm, on the UV light's lead needs a wider
  opening (`case/README.md`, "Not proven").

**A15. Q2 heatsink, only if the UV light draws more than about 3 A.**
- **Gates:** parts order and case print.
- **Source:** `case/README.md` lines 74-77 and 214-216; case item 14; `design/decisions.md` section 12 (always for a light over 3.85 A).
- **Settle:**
  - Buy a clip-on TO-220 heatsink no taller than 25 mm. The lid's inside is 34.63 mm above the board.
  - Q2's metal tab is live (drain): the heatsink must touch nothing else.
- **If wrong:** with a taller heatsink the lid will not close, or sits too close to a hot part. Use a lower heatsink; or, for a light under about 3 A, fit none.

## Group B: harmless or easy to work around (32 items)

1. **JST XH J3 and J8: which face carries the slots.** This was worked out from the drawing, not labelled (`design/parts_mechanical.md` item 26; board checker C.note.jst; `design/placement.json` J3/J8 notes).
   - If a header goes in the other way round, J3 only swaps its two amp inputs. They carry the same mono mix (JP1 and JP3 bridged to MIX), and ground stays in the middle.
   - J8 is a button, which works either way.
2. **Screw terminals: which face is 4.6 mm from the pins.** This was read from the drawing's shapes (item 24; board checker C.note.screw J1B/J2/J7/J10; in B.5 J7 is a jack, so J1B/J2/J10). The layout leaves room for either face.
3. **M3 through the amp's 2.79 mm holes** (item 13; `kicad/README.md` line 190; `design/bom.csv` line 42). M2.5 is used, and fits either way.
4. **The standoff length on the amp's sales page** (0.2 in / 4 mm, which disagree; item 21). Not used: the layout uses 8 mm M2.5 standoffs.
5. **The amp's terminal pitch (5.0 or 5.08 mm) and its connector positions (+/-1 mm)** (items 15, 16). These are joined by loose wires and the supplied cable, so nothing on the board must line up.
6. **Which pin of the amp's line-in is pin 1** (item 19). The mono mix makes the left/right order irrelevant, and ground is in the middle.
7. **The amp's cable plug and J3** (my observation). The amp's input is described as "JST-XH 2.54 mm", while J3 is a true JST XH, 2.50 mm. If the supplied cable does not fit, make a 3-wire lead with XH housings.
8. **The amp's own reverse-polarity protection** (item 20) is a sales claim only. Q1 on the carrier already protects the amp's supply.
9. **The amp's own capacitor ratings are unknown** (`tests/numbers/RESULTS.md` line 293). This only matters above 24 V: use a 12 V supply.
10. **Pico 1 board thickness and its bottom mounting-hole position** (items 1, 2). The Pico is held by its pins and the holes are not used. Its height is measured in A13.
11. **The debug connector on Pico H boards** (item 3). It sits on top of the Pico, far below the lid.
12. **The sound board's ACT pin voltage** (item 8). JP2 is left open, so ACT is not connected to the Pico.
13. **The sound board's trigger minimum low time** (item 9). This is a firmware timing (125 ms is used), not a part choice.
14. **Two sound-board pin names were read indirectly** (item 10). They are backed by the schematic and the silkscreen, and the board checker confirmed the footprint (C.afx).
15. **The Murata's shutdown temperature** (item 12). Its load is 0.45 A of its 1.5 A (`tests/numbers/RESULTS.md` line 409).
16. **TO-220 height, 17.8 to 20.6 mm depending on how far the legs go in** (item 27; case item 15). 21 mm is allowed, and the lid is 34.6 mm up.
17. **Socket plus 74AHCT125 height, 10.2 mm at most** (item 28). Far below the lid.
18. **The 1N5242B zener was not read** (item 29). Buy the BZX55C12. The board checker confirmed every diode hole against its datasheet lead (C.drill D1 to D6).
19. **LED rings differ by maker** (item 30). They are wired by cable and held by their rim, with no footprint on the board. Check that the chosen ring accepts up to 5.2 V; the margin is 1.9 % (`tests/numbers/RESULTS.md` line 588).
20. **The Nexperia BAT85 was not read, and leakage above 25 C is from typical curves** (item 31). Buy the Vishay BAT85S. The button checks already use worst-case allowances.
21. **Pico chip details** (items 32 to 37: RP2040 pins while unpowered, the RP2350 datasheet revision, the size of the E9 fault, which chip stepping you get, 5 V tolerance, the ADC pins). The board already handles the worst case: every input that must rest low has 4.7 k or less. Nothing to buy differently.
22. **LED1: flat side = cathode, and where its dome sits under the lid hole** (board checker C.note.led; case item 16). A backwards LED just stays dark: turn it round. The dome position is cosmetic.
23. **F1's height (its kinked legs are not on the drawing) and its 1.1 mm hole** (`design/placement.json` F1 note; `kicad/README.md` line 186). The board checker confirmed 0.29 mm of play on its 0.81 mm leg, and the lid is far above it.
24. **SW1's 1.1 mm hole against Omron's 1.0 +/-0.1 mm** (`kicad/README.md` line 186). Inside Omron's range.
25. **How far J1 may stick out past the board edge, and the CUI PJ-102AH** (item 23; board checker C.jackedge). J1 sits flush, as the drawing's face reference gives. Do not buy the CUI part. B.5: the same for J7 (UV OUT): its drawing gives no overhang either, so it is placed flush like J1 (`design/parts_mechanical.md` section 6a-2).
26. **The ground track width (1.0 mm, against 4.56 mm by the formula) and the UV tracks narrowing to 2.63 mm at the TO-220 pads** (`kicad/README.md` lines 191-194). Ground is carried by the two copper pours (69 % and 87 % of the board). The narrowing is a few millimetres long, 0.17 mm narrower.
27. **Board checker F.skipped and D.gndconnected.** These come from the `--no-drc` run asked for here. The factory-file run on the final B.5 board (2026-12-17 00:03, `tests/_logs/fab_make.txt`) shows 0 unconnected items in its rule check.
28. **Old "not routed / not finished" text.** The title of `kicad/README.md` still says the board is "placed, not routed" (`kicad/fab/README.md` no longer says it is not finished). The logs say it was routed and checked. Only the text is out of date.
29. **U3's 1x5 socket and the Murata** (my observation). Whether the Murata's 0.76 mm round, 3.3 mm long pins seat firmly in a socket strip is not checked. If loose, solder the regulator straight into the board.
30. **Case assumptions** (`case/README.md` lines 165-166). Wall-screw heads up to 9 mm, an AUX cable up to 4 mm, and wires up to 3.6 mm over their insulation. Choose to suit, or file the opening.
31. **Nothing has been printed yet** (`case/README.md` lines 98-101 and 223-234).
    - Untested: the screw fit in the 2.8 mm pilot holes, the bridges and warping.
    - The lid file varies slightly between builds; the shape stays the same.
    - Some case checks take shapes from the case script itself, and only the agent has looked at the pictures.
    - Print one corner first, as the case README says.
    - The bare board size (case item 17) is what the factory makes: 150 x 100 x 1.6 mm.
32. **The WS2812B input threshold is "from memory"** (`design/decisions.md` line 267). U4 drives a full 5 V signal, well above it.

## Where every NOT CONFIRMED item went

| Source | Items | Here |
|---|---|---|
| `design/parts_mechanical.md`, list at lines 977-1028 | 1, 2 / 3 / 4, 5, 6, 7 / 8 / 9 / 10 / 11 / 12 / 13 / 14, 17, 18 / 15, 16 / 19 / 20 / 21 / 22 (none) / 23 / 24 / 25 / 26 / 27 / 28 / 29 / 30 / 31 / 32-37 | B10 / B11 / A13 / B12 / B13 / B14 / A9 / B15 / B3 / A12 / B5 / B6 / B8 / B4 / - / A2, B25 / A10, A14, B2 / A11, A14 / B1 / B16 / B17 / B18 / B19 / B20 / B21 |
| `kicad/README.md`, lines 176-194 | J1 sleeve, overhang, CUI / U2 USB / J11 / J7 (B.4 4-way; a jack in B.5) / lead sizes / drills that differ / J1 slot width / F2 and UV current / amp outline, M3 / GND width / UV neck-down | A2, B25 / A13 / A3 / A10 / A7, A8 / B23, B24 / A2 / A5 / A12, B3 / B26 / B26 |
| Board checker (`check_board.py --routed --no-drc`): 46 NOTCONF in group C, 1 in D, 1 in F | C.capspacing C2, C5 / C.note.led / C.jackedge / C.drill:J1.thickness / C.note.jst J3, J8 / C.note.plug J11 / C.note.screw x4 / C.drill C2, C5 / C.drill C3, C4, LED1, R x26, U1, U2 / C.drill F2 / D.gndconnected, F.skipped | A6, A7 / B22 / B25 / A2 / B1 / A3 / B2 / A6, A7 / A8 / A5 / B27 |
| `case/README.md` MEASURE BEFORE PRINTING, lines 139-166 | 1-5 / 6-8 / 9-12 / 13 / 14 / 15 / 16 / 17 / assumed in case.py | A12 / A13 / A14 / A6 / A15 / B16 / B22 / B31 / B30 |
| `case/README.md` "Not proven", lines 212-234 | heatsink / bushing, 0.08 mm / generator-taken checks / lid.stl varies / nothing printed / pictures seen only by the agent | A15 / A12 / B31 / B31 / B31 / B31 |
| `TODO.md` | speaker, regulator, UV light, LED rings, which Pico | First table |
| `design/decisions.md` | WS2812B threshold "from memory" (line 267) / UV light unknown (line 320) | B32 / First table, A5 |
| `kicad/fab/README.md` lines 177-183 | board not finished / J1 slot width and factory minimum slot | B28, A1 / A2 |
| My own findings and suggestions (not NOT CONFIRMED items in any file) | the factory zip was older than the board file (B.4; for B.5 it was made from the final board) / check the real amp against its drawing / the amp cable's plug against J3 / the Murata in a socket strip | A1 / A4 / B7 / B29 |
| B.5 (`design/decisions.md` section 12, `tests/numbers/RESULTS.md` section 18, `tests/sim` circuit 6, `TODO.md`) | the B.5 board exists; upload only the zip made from the final B.5 board / J7 = Wurth 694108301002 (datasheet read, `design/parts_mechanical.md` section 6a-2; overhang and sleeve = terminal 2 as for J1) / the adapter's plug must be 5.5 x 2.1 and not fit UV OUT / UV light current within the limit / the lead from the light to UV OUT | A1 / A2, B25 / A2 / A5, first table / first table |
| 2026-12-17, UV PWM at 25 kHz (`tests/numbers/RESULTS.md` section 19, `tests/sim/RESULTS.md` 2.29) | C1's ripple current (0.99 A rms normally, 1.50 A worst gated case) against the Panasonic FR's listed 1.79 A, conditions not confirmed; the Nichicon UVR (about 650 mA) removed | A6 |
| `design/placement.json` "unconfirmed" (44 parts) | resistors "nothing to measure" / J3, J8 / J1 / F1 / Q1-Q3 / C5 / C2 / J7 / F2 / J11, J4-J6 plugs / C3, C4 / U4 / LED1 / U1, U2 | A8 / B1 / A2 / B23 / B16 / A7 / A6 / A10 (B.4 4-way; the B.5 jack is A2) / A5 / A3, A11, A14 / A8 / B17 / B22 / A13 |
