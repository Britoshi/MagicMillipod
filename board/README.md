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
- **Board file:** `b6/kicad/magicmillipod_b6.kicad_pcb`, fully wired, not yet approved. The thick power copper is in. Printed labels placed and checked (2026-12-21). The four control wires at the gate driver U7 are drawn and checked (2026-12-21). All signal wires are drawn and checked (2026-12-21): every connection is made, two separate rebuilds from scratch give the identical board, and every check passes (power 1150, wiring 1257, KiCad's rule check with 0 open connections and 0 schematic differences). Still to come before ordering: the factory files, the price, the case and the owner's approval. **Do not order this board yet.** The fridge light's ground wire
  (NT2 to PGND_FR) now goes to the fridge switch Q8 in `make_power.py`, checked on 2026-12-21: the power copper passes all its checks. Still to fix: printed labels that overlap. See `b6/kicad/PROGRESS.md`.
- **Case:** `b6/case/` (tray and lid for the Mega with our board on top), checked 2026-12-21: 19 of 19 checks, 12 of 12 planted faults caught, rebuilt and rechecked by the main agent. Not printed; the Mega and the plugs are not measured yet (see `b6/case/README.md`, NOT CONFIRMED).
- **Still to come:** factory files and price, then the owner's approval.

## Left out of this branch

- Datasheets and text taken from them (they belong to their makers). The documents name each source.
- Build output and the broken firmware copies used to test the tests. The scripts make them again.
- Working notes (`TODO.md`, `HANDOFF.md`), which some documents mention.

In the scripts and notes, `PROJECT` stands for this folder and `SCRATCH` for a temporary folder on the computer they were written on. Set those before running a script that uses them.
