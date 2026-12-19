# Ordering: MagicMillipod carrier, rev B.5 (6 units, hand-soldered)

> **ON HOLD (2026-12-17): DO NOT ORDER B.5.** A new 24 V white LED strip and the UV light's real current (its supply is
> 12 V 10 A) change the board: revision B.6. See `CONFIRM_BEFORE_ORDERING.md` (top) and `TODO.md`.

| File | What it is |
|---|---|
| **`parts_to_buy.csv`** | **The master list. Buy from this one.** It covers every part soldered on the board, the sockets and plugs, and everything else one unit needs (amplifier, speaker, UV light and its lead, LED rings, button, cables, the one 12 V adapter, screws and standoffs). One line per part. |
| `CONFIRM_BEFORE_ORDERING.md` | What must be checked before money is spent. Do group A first. |

Two older lists stay where they are, unchanged by this work. **Do not order from them:** `design/bom.csv` is out of date (revision B.4), and the KiCad parts list has only the parts soldered on the board.

- `design/bom.csv` is the old B.4 planning list. It was written before the board's footprints existed, so it names generic parts ("screw terminal 2-pin 5.08 mm") with no hole sizes. It still has the B.4 UV parts: J7 as a 4-way screw terminal and the W1 wire link. It is kept as it is because the "source" column of `parts_to_buy.csv` points at its lines. (`design/netlist.py` no longer rewrites it unless run with `--bom`.)
- `kicad/fab/out/magicmillipod-parts.csv` is made from the board file. It holds only the 60 parts soldered on the board: no sockets, no plugs, nothing off the board. It is the B.5 board (J7 is the Wurth 694108301002 jack): `make_fab.sh` made it from the final board file on 2026-12-17 (`CONFIRM_BEFORE_ORDERING.md` A1).

## What changed for B.5

The owner's choice (`design/decisions.md` section 12): **one 12 V adapter powers the board, the amplifier and the UV
light**, and the UV light plugs into a DC socket on the board, "UV OUT".

| Line in `parts_to_buy.csv` | B.4 | B.5 |
|---|---|---|
| J7 | 4-way screw terminal "UV LIGHT" (Phoenix 1715747) | DC jack "UV OUT", 5.5 x 2.5 mm, Wurth 694108301002 (datasheet read: `design/parts_mechanical.md` section 6a-2; 5 A, 30 V DC, same hole pattern as J1). A different size from 12V IN on purpose: the adapter's 5.5 x 2.1 mm plug cannot go into it, because the simulation found that the adapter in UV OUT overheats Q2 or D4 |
| W1 | unfitted wire link "ONE SUPPLY" (nothing to buy) | deleted |
| Separate UV light supply | an optional second supply on J7 | deleted: no UV supply input any more |
| 12 V supply | 3 A or more, rating open | 12 V, 5 A (60 W), 5.5 x 2.1 mm plug, centre positive. Not bigger when it plugs into J1 (F1 and F2 together hold 8 A and no fuse protects the 5 A jack); a bigger supply only through the screw terminal J1B. Never one with a 5.5 x 2.5 mm plug: it would fit UV OUT |
| UV light | voltage and current unknown | still OPEN, now with limits: a plain 12 V DC light (no built-in mains driver), dimmed by 25 kHz PWM (the code's rate since 2026-12-17); with the adapter in J1 up to 3.74 A (8 ohm speaker at full volume), 2.82 A (4 ohm speaker at full volume), 3.85 A at normal volume (the F2 limit) (`tests/numbers/RESULTS.md` section 18). Over 3.85 A, up to 5 A: J1B with a bigger supply, MF-R700, Q2 heatsink |
| UV light cable | 2-core wire to J7 pins 3 and 4 | OPEN: a male-to-male lead built like the owner's original build: two male screw-terminal DC plugs joined by two wires, plus to plus, about 18 AWG, short. Board end 5.5 x 2.5 mm; light end the size of the light's socket, most likely 5.5 x 2.1 mm (check it against the light). Or a ready-made male-to-male lead of those sizes. Light with bare wires: only the 5.5 x 2.5 mm screw-terminal plug |
| F2, Q2 heatsink | chosen from the light's current | unchanged parts; the notes now give the B.5 limits |
| Bare board | rev B.4 | rev B.5. The factory zip is made from the final B.5 board file (the fingerprints match, 2026-12-17). Check the J1 and J7 slots in the factory's viewer before paying (`CONFIRM_BEFORE_ORDERING.md` A1) |

## What changed on 2026-12-17 (the UV PWM at 25 kHz)

The code now dims the UV light at 25 kHz (25 000 switchings a second), above hearing, so it is not heard in the speaker
(`tests/sim/UV_AUDIO_NOISE.md`, `design/decisions.md` section 12).

| Line in `parts_to_buy.csv` | Before | Now |
|---|---|---|
| C1 (470 uF 35 V) | Panasonic EEUFR1V471 or Nichicon UVR1V471MPD | Panasonic EEUFR1V471 only. C1 carries the UV light's 25 kHz ripple current: about 0.99 A rms normally, up to 1.50 A at the worst gated case (`tests/numbers/RESULTS.md` rows 19.12, 19.13; `tests/sim/RESULTS.md` 2.29), so it needs a ripple-current rating of at least 1.5 A rms. The FR is listed at 1.79 A (element14, RS); the conditions of that rating were not confirmed (`CONFIRM_BEFORE_ORDERING.md` A6). The Nichicon UVR, listed at about 650 mA, is removed. Status: CHECK, then BUY |

C2 is unchanged: it sits on +5V behind the regulator and does not carry the UV ripple (`tests/numbers/RESULTS.md` section 19).

In `CONFIRM_BEFORE_ORDERING.md`: A1 says the factory zip is made from the final B.5 board; A2 now covers both jacks and the adapter's plug; A5
starts with "UV light current within the limit"; A10 drops the 4-way block; A14 drops J7's width.

Line numbers in the "source" column that point into `design/decisions.md`, `tests/numbers/RESULTS.md` and `TODO.md` were
moved to where those lines sit after the B.5 edits (matched by their text against the B.4 copy in `_rollback/`). Those
files are still being edited, so a line number may drift again; the section named next to it is the safer pointer.
The same was done for `design/parts_mechanical.md`, which got a section for the J7 jack (6a-2) at 22:14 that moved every
line after section 6a down by 25. Lines written for B.5 cite sections and rows instead of line numbers.

## How to read the master list

- **status:**
  - BUY;
  - CHECK, then BUY: do the numbered item in `CONFIRM_BEFORE_ORDERING.md` first;
  - OPEN: the owner's choice, with the options already found;
  - OPTIONAL;
  - NOTHING TO BUY.
- **part number to buy, or the sizes it must match:**
  - A maker's part number appears only where it is written in the design files.
  - Everywhere else the column says "choose: ..." and gives the sizes the board's holes, its neighbours and the case need.
- **source of this number:** the file and line (or datasheet section) each figure comes from.
- **"Item An" / "Bn":** these refer to `CONFIRM_BEFORE_ORDERING.md`.

**Spares rule** (the column "to buy"):

| Parts | Spares |
|---|---|
| Resistors, small capacitors, small diodes, LED | need + 20 %, at least + 4, rounded up to a multiple of 5 |
| Electrolytics, fuses, transistors, ICs, sockets, connectors, switches, plugs, LED rings, visitor buttons | need + 2 |
| Pico, sound board, amplifier, 5 V regulator | + 1, optional |
| Speaker, UV light, 12 V adapter | 6, no spare (add one if you like) |
| Screws | need + 20 %, rounded up to a multiple of 5 |
| Standoffs | need + 4 |
| Bare boards | 10 (the factory-file notes' number) |

## How the lists were merged

Steps 1 to 5 were done for B.4 (both older lists are B.4). Step 6 was run again on the B.5 list.

1. **Board parts** come from `kicad/fab/out/magicmillipod-parts.csv`: 60 parts, 35 lines. Each line was matched to `design/bom.csv` by reference. All 60 references are in both lists, with the same value text and the same count.
2. **What only `design/bom.csv` has:** its 96 parts are those 60, plus two other kinds of entry.
   - 17 entries are copper on the board, or unfitted. These are kept as "NOTHING TO BUY": mounting holes H1-H8, test points TP1-TP4, solder jumpers JP1-JP3, and the unfitted W1 and J9. (B.5 deleted W1, so 16 are left.)
   - 19 entries are off the board, and all are kept: 6 sockets, the amplifier, its 4 standoffs and 8 screws.
3. **Added from the other design files:**
   - the plugs for J4, J5, J6 and J11;
   - male pin strips, in case the Pico or the sound board come without pins;
   - the bare board (`kicad/fab/README.md` line 43);
   - the case screws (`case/README.md` lines 103-110);
   - from `TODO.md`, `design/decisions.md` and `tests/numbers/RESULTS.md`: the 12 V supply, speaker, LED rings, visitor button, UV light, cables, Q2 heatsink and PETG;
   - for B.5: the UV OUT jack J7 (Wurth 694108301002, from `TODO.md`) and the UV light's lead to it.
4. **Part numbers and sizes** come from the footprints (`kicad/pinmap.json`, `kicad/README.md`) and the datasheet facts in `design/parts_mechanical.md`. Lead sizes follow the board's final holes, which were enlarged at the KiCad stage (`kicad/README.md` lines 104-110).
5. **The board file changed during this work.** `kicad/magicmillipod.kicad_pcb` changed at 19:47 and again at 19:50, after the parts list and the factory zip were made (19:24).
   - At 19:48 and 19:57, the footprints and values of all 60 fitted parts still matched the parts list, so this master list stands.
   - If the board changes again, check this before ordering.
   - B.5: the board file was redone for B.5, and the factory zip and parts list were made again from the final board file (2026-12-17 00:03: 60 parts on 35 lines, J7 the Wurth 694108301002 jack; all 60 references are in this list). If the board changes again, make them again before ordering (`CONFIRM_BEFORE_ORDERING.md` A1).
6. **Checked by script after writing the CSV** (run again for B.5, against `design/netlist.json` rev B.5):
   - all 76 board references appear exactly once (B.4 had 77; W1 is gone);
   - each line's per-board count equals its number of references;
   - "for 6 boards" is 6 times that;
   - J9 has nothing to buy, and there is no W1 line;
   - 12 fields on every line; items numbered 1 to 69 without gaps;
   - every maker part number in the CSV appears in the project files outside `order/` (the 2-pin plug says "choose"; the J7 part number 694108301002 is in `TODO.md` and `design/parts_mechanical.md` section 6a-2).

## Where the two lists disagree, and which one was followed

| # | Disagreement | Followed | Why |
|---|---|---|---|
| 1 | J10 is on one line with J1B and J2 in `design/bom.csv` (3 pieces). The KiCad list gives J10 its own line. | Same part: 3 per board, Phoenix MKDS 1,5/ 2-5,08 | The KiCad footprint for J10 only swaps the two pad numbers (`kicad/fab/README.md` lines 171-172) |
| 2 | `design/bom.csv` names generic parts. The KiCad footprints are drawn for particular parts: J1, J4, J5, J6, J11, SW2 and the screw terminals. A generic part matching the bom text may not fit. | KiCad footprints, with their maker part numbers | The holes are drilled for those parts. J1: Wurth 694106301002. J4/J5/J6/J11: Wurth 691322310004/3/2. SW2: Wurth 418117270904. Screw terminals: Phoenix MKDS 1,5 at 5.08 mm. |
| 3 | 36 entries are in `design/bom.csv` only (holes, test points, jumpers, W1 (B.4 only), J9, sockets, amplifier, standoffs, screws). The KiCad list leaves them out on purpose (`kicad/README.md` lines 78-81). | `design/bom.csv` for the sockets, amplifier and hardware; the other 17 are "NOTHING TO BUY" | They are needed to build a unit, but they are not soldered parts |
| 4 | Plugs: `design/bom.csv` says "board header plus its matching plug" for J4, J5, J6 and J11, but counts only the header. The KiCad list has the header only. | Separate plug lines added | Each unit needs 4 plugs |
| 5 | Amplifier standoffs: `design/bom.csv` gives no height and says up to 3 mm of parts may sit under the amp. `design/placement.json` (line 6279) and `case/README.md` (line 110) say 8 mm M2.5 standoffs with up to 5 mm under the amp. | 8 mm | `design/decisions.md` section 4 (line 279) says the placement and case files win where they differ. The case height is built on 8 mm. |
| 6 | Amplifier screws: `design/bom.csv` gives 8 per unit with no length. No other file gives a length either. | 8 x M2.5 x 5 mm | Worked out here: 1.6 mm board plus 3.4 mm of thread, so the two screws in one 8 mm standoff cannot meet. Not from a file. |
| 7 | U3's 1x5 socket strip is in `design/bom.csv` but not in the KiCad list. `design/placement.json` allows for the Murata in an 8.5 mm socket and the Pololu flat on its own pins. | Kept, marked OPTIONAL | It lets the regulator be swapped. Soldering the regulator straight in also works. |
| 8 | Test points: `design/bom.csv` says the style is not given. The board uses bare 1.0 mm plated pads. | Nothing to buy | A bare pad needs no part |
| 9 | Hole and lead sizes: `design/bom.csv` has none (written before the footprints). The board's holes were enlarged later. | The board's holes | They are what the factory drills |

For B.4, no values or quantities differed between the two lists for the 60 soldered parts. For B.5 they differ only at J7: `design/bom.csv` still has the B.4 4-way screw terminal, while the KiCad parts list (made from the B.5 board) has the Wurth 694108301002 jack, as this list does.
