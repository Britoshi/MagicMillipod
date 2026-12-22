# MagicMillipod carrier board

Work in progress. **Nothing here is ready to order.** The firmware in the repo's main folder is unchanged; everything for the new board is in this folder.

| Folder | What it is | State |
|---|---|---|
| `b6/` | **Revision B.6**, the current design: a shield for the ELEGOO MEGA2560 R3, with UV, fridge light, ring lights and sound | being laid out, see below |
| `design/`, `kicad/`, `case/`, `firmware_button/`, `order/`, `tests/` | **Revision B.5**, the earlier board for the Raspberry Pi Pico 2 | on hold, kept for reference, do not order |

## B.6 so far (2026-12-19)

- **Circuit:** approved. `b6/design/decisions.md` (revision 3.6), `b6/design/netlist.json`.
- **Firmware for the Mega:** `b6/firmware/MagicMillipod/`, with its tests in `b6/firmware/tests/`.
- **Placement, version 3:** every part has its place and passed its checks, except two small points accepted on purpose. Picture: `b6/design/placement.png`.
- **Board file:** `b6/kicad/magicmillipod_b6.kicad_pcb`, fully wired, **approved by the owner on 2026-12-21**, with the two fixes asked for done the same day (three tooling holes for the board maker's machines, and no via on or touching a pad the board maker solders). The thick power copper is in. Printed labels placed and checked (2026-12-21). The four control wires at the gate driver U7 are drawn and checked (2026-12-21). All signal wires are drawn and checked (2026-12-21): every connection is made, two separate rebuilds from scratch give the identical board, and every check passes (after the fixes: power 1153, wiring 1260, KiCad's rule check with 0 open connections and 0 schematic differences, factory files 19 of 19). **Do not order this board yet:** the real-part checks below come first. The fridge light's ground wire
  (NT2 to PGND_FR) now goes to the fridge switch Q8 in `make_power.py`, checked on 2026-12-21: the power copper passes all its checks. Still to fix: printed labels that overlap. See `b6/kicad/PROGRESS.md`.
- **Case:** `b6/case/` (tray and lid for the Mega with our board on top), checked 2026-12-21: 22 of 22 checks, 16 of 16 planted faults caught, rebuilt and rechecked by the main agent. The lid has 5 mm poke holes with guide tubes over VOL+ and VOL- (owner's yes, 2026-12-21). Not printed; the Mega and the plugs are not measured yet (see `b6/case/README.md`, NOT CONFIRMED).
- **Factory files:** `b6/kicad/fab/` (Gerbers, drills, assembly parts list and placement file for JLCPCB Economic assembly, 77 parts on the top), checked 2026-12-21 (again after the fixes): 19 of 19 checks, 32 of 32 planted faults caught, rerun by the main agent; tied to the board by its hash. Not uploaded. Part rotations are NOT CONFIRMED until JLCPCB's preview.
- **Parts list and price:** `b6/order/` (parts_to_buy.csv, PRICE_6.md): about $786 for 6 complete boards ($131 each) with 10 bare boards, shipping and tax not included; the bare-board price is an allowance (NOT CONFIRMED).
- **Test order price:** `b6/order/PRICE_TEST.md` (2026-12-22): 5 bare boards, 2 assembled by JLCPCB, parts for 2 complete boards: about **$285** ($143 per board; $226 without the 2 sound boards), shipping and tax not included. Bare boards read from JLCPCB's calculator: 5 for $12.70, 10 for $20.30 (PRICE_6.md had allowed $30, so all 6 at once is about $776, not $786). Small-quantity prices, JLCPCB's spare-part rule and joint count are not confirmed, so it may run somewhat higher. Not ordered.
- **Still to come:** real-part checks before ordering (measure the Mega and the plugs, the J10 and J4 drawings, jack lugs, the LED lead; the board maker's preview for part turns and U11's position; U11 stock), and three small case questions to the owner (VOL+/VOL- poke holes, the sound board's USB depth, the shared J3/J12 notch).

## Left out of this branch

- Datasheets and text taken from them (they belong to their makers). The documents name each source.
- Build output and the broken firmware copies used to test the tests. The scripts make them again.
- Working notes (`TODO.md`, `HANDOFF.md`), which some documents mention.

In the scripts and notes, `PROJECT` stands for this folder and `SCRATCH` for a temporary folder on the computer they were written on. Set those before running a script that uses them.
