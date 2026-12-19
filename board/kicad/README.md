# MagicMillipod carrier, rev B.5: KiCad 10 schematic and board (placed, not routed)

## Rebuild and check: one command

```sh
sh kicad/build.sh
```

Runs headless with KiCad 10.0.9 from `/Applications/KiCad/KiCad.app` (set `KICAD_APP` to use another copy). It never opens
the GUI, downloads or installs anything, and writes only under `kicad/`. Takes about 25 s. Exit 0 means all seven steps passed:

1. `make_schematic.py` writes the schematic `magicmillipod.kicad_sch` (and the same file as `build/unrouted.kicad_sch`),
   the symbol library `MagicMillipod.kicad_sym` and the symbol library tables. It stops with exit 1 if a part has no
   symbol, or if a symbol's pin numbers are not exactly the footprint's pads in `pinmap.json`; with exit 3 if KiCad has
   saved the schematic or the library since (see "Schematic" below).
2. `kicad-cli sch erc`: every severity, `build/erc.json`.
3. `kicad-cli sch export netlist` writes `build/schematic.net`; `sch_check.py` fails on any ERC violation and on any
   difference between that netlist and `design/netlist.json`: the parts, values, footprints, DNP flags, net names, and the
   net of every pad (231 pads). It writes `build/sch_summary.md`.
4. `make_board.py` (KiCad's Python) writes the footprint library and the board, reloads the board and checks it. It stops
   with exit 1 and a list of problems if any pad is more than 0.05 mm from its pin in `design/placement.json`, if a pin has
   no pad, if a net or a part is missing or extra, if a footprint is not linked to its symbol, or if a polarity / pin-1 /
   TO-220 order check fails. It stops with exit 2 if a fitted part has no footprint or a pin has no pad in `pinmap.json`.
5. `kicad-cli pcb drc --schematic-parity` refills the zones, checks every severity, compares the board with
   `build/unrouted.kicad_sch` and writes `build/drc.json` (exit 5 = it found violations).
6. `drc_check.py` sorts the violations, measures every courtyard overlap and fails on any courtyard overlap other than the
   pairs declared under `"ganged"` in `placement.json`, on anything else not listed in `drc_explained.json`, and on any
   schematic parity difference (none can be explained away). It writes `build/drc_summary.md`.
7. `kicad-cli pcb render` draws `build/render_top.png` and `build/render_bottom.png`, plus SVG plots of the copper and silk;
   `kicad-cli sch export pdf` writes `build/schematic.pdf`.

KiCad's Python prints many harmless wx "assert" lines; `build.sh` sends them to `build/kicad_stderr.log`.

The gates were tested on copies of the inputs: Q1 turned 180 more than it should be exits 1 (pins D and S 5.08 and
10.16 mm off), U3 with its EN pad dropped from `pinmap.json` exits 2, C1 with no footprint exits 2; with `"ganged"`
removed from `placement.json` the J10/J2 overlap fails `drc_check.py`; an ERC violation or a netlist with one pin moved,
or J9's DNP flag dropped, fails `sch_check.py`; a schematic with one value, one footprint, one label or one DNP flag
changed gives one parity difference each; deleting the power flags gives 3 "power pin not driven" errors.

## Files

| File | What it is |
|---|---|
| `build.sh` | The one command above |
| `make_schematic.py` | Builds `magicmillipod.kicad_sch` from `design/netlist.json`, `pinmap.json` and `schematic_setup.json` |
| `schematic_setup.json` | Which symbol draws each part, the blocks, notes and power flags of the schematic, the off-board amplifier's wiring (with its source) and the title block |
| `MagicMillipod.kicad_sym`, `sym-lib-table` | Project symbols (Pico, Audio FX Mini, 5-hole regulator row, amplifier) and the symbol library table. Generated. |
| `sch_check.py` | Gate on ERC and on the schematic's netlist against `design/netlist.json` (step 3) |
| `mm_ids.py`, `sexpr.py` | The UUIDs shared by schematic and board (they link each footprint to its symbol), and a small KiCad file reader |
| `make_board.py` | Builds `build/unrouted.kicad_pcb` from `design/netlist.json`, `design/placement.json`, `pinmap.json` and `board_setup.json`, then runs the checks. Nothing on the board is hand-edited. |
| `make_footprints.py` | Writes `MagicMillipod.pretty/` (called by `make_board.py`) |
| `pinmap.json` | For every part: footprint, netlist pin to pad map, the pin the footprint is anchored on, rotation offset, drill, and the source of each. A source file: edit it by hand (a one-off helper wrote the first copy and is not kept); `make_board.py` checks every entry against `placement.json` |
| `board_setup.json` | Board rules (JLCPCB), IPC-2221 inputs, net classes and their currents with sources, zones, hole keepouts, silkscreen sizes and marks |
| `drc_check.py` | Gate on the DRC and parity report (step 6) |
| `drc_explained.json` | The DRC violations that stay, each with its reason |
| `NETCLASSES.md` | Net-class table (current, IPC width, class width, sources) and the pads where a class width cannot land at full width. Generated. |
| `magicmillipod.kicad_sch` | The schematic (one A2 sheet). Generated: see "Schematic" below before editing it in KiCad. |
| `magicmillipod.kicad_pro`, `magicmillipod.kicad_dru`, `fp-lib-table` | Project settings (net classes, rules, library table) for the routed board. KiCad pairs a board with the project of the same name in the same folder, so route a copy saved as `kicad/magicmillipod.kicad_pcb`. Once that file exists, `make_board.py` leaves these three files alone (`--overwrite-project` forces a rewrite). |
| `MagicMillipod.pretty/` | Project footprint library. Generated. |
| `build/unrouted.kicad_pcb` | The board: outline, 76 footprints, 56 nets (plus KiCad's one-pad "unconnected-(...)" nets on the 23 unused pins), GND pours on both layers, hole keepouts, silkscreen. No tracks. |
| `build/unrouted.kicad_sch` | The schematic again, beside the board, for the parity check |
| `build/unrouted.kicad_pro`, `.kicad_dru`, `fp-lib-table`, `sym-lib-table` | The same settings, paired with `build/unrouted.kicad_pcb` (same name, same folder). `build/` is rewritten on every run: never route in it. |
| `build/drc.json`, `build/drc_summary.md` | DRC and parity report and its summary |
| `build/erc.json`, `build/schematic.net`, `build/sch_summary.md` | ERC report, the schematic's netlist, and their summary |
| `build/schematic.pdf` | The schematic as a PDF |
| `build/render_top.png`, `build/render_bottom.png`, `build/*.svg` | Pictures |

## Schematic

- One A2 sheet in nine blocks (power in and protection, 5 V regulator, Pico, sound board and mono mix, level shifter and
  LED outputs, UV switch, buttons, amplifier and speaker, DIP switch / test points / mounting holes). Title block:
  "MagicMillipod carrier", rev B.5, 2026-12-16.
- Every pin carries a global net label with its net name, so KiCad's net names are the board's (no wires); a pin that
  `netlist.json` leaves unconnected carries a no-connect flag. Symbol pin numbers are the footprint's pad numbers.
- Stock KiCad symbols for the discrete parts (R, C, diodes, IRF4905, IRLZ44N, 74AHCT125 in 5 units, connectors,
  switches, jumpers, test points, mounting holes); project symbols for the Pico, the Audio FX Mini, the 5-hole regulator
  row and the amplifier. Reference, value and footprint of every part equal `netlist.json` and `pinmap.json`.
- J9 is marked DNP (and out of the BOM and position files), like its footprint (W1 is deleted in B.5). JP1 to JP3, test points and
  mounting holes are out of the BOM, as their footprints are.
- AMP1 (the Parts Express 320-699 on standoffs) is drawn only to show its wiring to J2, J3 and J10 (decisions.md 2.4):
  "exclude from board", not in the BOM, not compared with `netlist.json`.
- Power flags (PWR_FLAG) on GND, +12V and VSYS: their power-input pins are fed through passive parts (connectors, Q1, D3),
  which ERC cannot see as a source. +5V and +3V3 need none (U3 VOUT and the Pico's 3V3 are power outputs).
- ERC: 0 violations, every severity, nothing excluded or lowered.
- Board link: each footprint's path is its symbol's UUID (`mm_ids.py`), and pads of unused pins carry the
  "unconnected-(U1-GP10-Pad14)" nets KiCad gives them (names read from `build/schematic.net`), so "Update PCB from
  Schematic" has nothing to change: parity 0 differences.
- `kicad-cli sch export netlist` prints "schematic has annotation errors": KiCad's annotation check objects to **J1B**
  (a reference ending in a letter, which KiCad uses for unit letters). ERC, the netlist and parity all handle J1B
  correctly; it is kept because `netlist.json` and the board use it. In KiCad, do not run Annotate with "reset existing
  annotations", or J1B is renumbered.
- `magicmillipod.kicad_sch` and `MagicMillipod.kicad_sym` are generated. Once KiCad saves either (its "generator" changes),
  `make_schematic.py` refuses to overwrite it and `build.sh` stops at step 1 (exit 3); `python3 make_schematic.py
  --overwrite` replaces it.

## How parts are placed

Each footprint is placed so the pad of its `anchor_pin` lands on that pin's coordinate in `placement.json`, turned by the
placement rotation plus `rotation_offset`. Every other pad is then checked against its own pin; the worst is 0.000 mm.
Pads are the footprints' own sizes; `placement.json` pad figures were not copied. Every hole is at least 0.2 mm over the
lead's diagonal (a square or flat lead has to clear its corners), even where that is larger than the maker's recommended
hole; pads grow with the hole so the copper ring stays at least 0.30 mm. Pad centres do not move.

| Part | Lead | Was | Now | Pad | Why |
|---|---|---|---|---|---|
| J1B, J2, J10 (Phoenix MKDS 1,5) | 0.9 x 0.9 mm, 1.273 diagonal | 1.30 | 1.50 | 2.6 kept (ring 0.55) | 1.30 cleared the corners by 0.03 mm |
| Q1, Q2, Q3 (TO-220) | 1.01 x 0.61 max, 1.18 diagonal | 1.30 | 1.40 | 1.905 x 2.0 -> 2.05 x 2.2 (ring 0.325; 0.49 copper between pads) | 1.30 cleared by 0.12 |
| J3, J8 (JST XH), J9 (pin strip) | 0.64 square, 0.905 diagonal | 0.95 / 1.00 / 1.00 | 1.15 | 1.7 x 1.95/2.0 -> 1.8 x 2.05; 1.7 -> 1.8 (ring 0.325) | cleared by 0.05 to 0.10 |
| SW2 (Wurth DIP switch) | 0.6 x 0.2, 0.632 diagonal | 0.80 | 0.85 | 1.6 kept (ring 0.375) | 0.80 cleared by 0.17 |
| J1, J7 (barrel jacks) slots | tabs 2.8 (T1) and 2.4 (T2) wide, +/-0.3 | 3.2 / 2.8 / 2.8 long | 3.3 / 2.9 / 2.9 long | kept (0.45 to 0.5 ring) | the drawn slots cleared the widest tab by 0.1; T3's tab is not dimensioned, taken as T2's. Slot width 0.7 kept: the tab thickness is not in the notes read (NOT CONFIRMED) |

The changed footprints are copies of the stock ones in `MagicMillipod.pretty` with only the drill (and pad size where
listed) changed; `make_board.py` prints every hole that differs from `placement.json`.

## Pin-map choices (full sources in pinmap.json)

- **Q1 to Q3** (TO-220: IRF4905 and IRLZ44N): G = pad 1, D = pad 2, S = pad 3, tab north. Copy of the stock footprint
  drilled to 1.4 mm.
- **Diodes D1 to D6, LED1**: K = pad 1 (square pad, band or flat), A = pad 2.
- **Electrolytics C1, C2, C5**: + = pad 1 (square pad, "+" on the silk).
- **J1** (Wurth 694106301002 barrel jack, 5.5 x 2.1 mm, custom): 1 = centre pin (+, VIN_RAW), 2 = sleeve (GND), 3 = switch
  contact (no net). Plated oval slots from the Wurth recommended hole pattern; origin on the plug face.
- **J7** "UV OUT" (Wurth 694108301002 barrel jack, 5.5 x 2.5 mm, custom `BarrelJack_Wuerth_694108301002`, rev B.5): the same
  body and hole pattern as J1 (parts_mechanical.md 6a-2), so J1's slots and pads under its own name. 1 = centre pin
  (UV_LIGHT_P), 2 = sleeve (UV_LIGHT_N, Q2's switched minus, NOT ground), 3 = switch contact (no net). Plug face flush
  with the south edge, opening south. Its 2.5 mm pin keeps the 12 V adapter's 2.1 mm plug out.
- **J10**: copy of the stock MKDS 2-way with pads 1 and 2 swapped, so the pin-1 mark is on SPK_P as `placement.json` numbers it.
- **U1** (Pico): stock `RaspberryPi_Pico_Common_THT`, pins 1 to 40 as printed on the Pico, USB toward the west board edge.
  The stock footprint carries the Pico W antenna copper keepout (both layers) at the end away from the USB.
- **U2** (Audio FX Mini, custom): pads 1 to 11 = top row VIN, GND, BUS, TX, RX, UG, CS, GND, R, L, GND; pads 12 to 22 =
  bottom row RST, 0 to 7, ACT, G. USB end toward the west; pin names on the silk.
- **U3** (custom 5-hole row): 1 PG, 2 EN, 3 VIN, 4 GND, 5 VOUT, so either a Pololu (all five) or a Murata (holes 3 to 5) fits.
- **SW2** (Wurth 418117270904, custom): numbered like a DIP-8, pole n joins pad n and pad 9-n.
- **U4**: DIP-14 socket, stock numbering, drilled to 1.0 mm.
- **J3, J8** (JST XH): stock footprint (drilled to 1.15 mm) turned 180 so pin 1 is east with the slotted face south.
- **J4, J5, J6, J11** (Wurth WR-TBL 3.81 mm, custom): hole 1 on the left with the open face toward the south edge.
- **J9** is not fitted (DNP): its holes are on the board. W1 and its holes are gone in B.5.

## Board content

- 150 x 100 mm, 2 mm corner radius. The Pico footprint brings its own "Antenna Copper Keep Out" (no tracks, vias, pads
  or pour, both layers) under the Pico's far end, away from the USB.
- H1 to H4 M3 (3.2 mm), H5 to H8 M2.5 (2.7 mm), each with a keepout for tracks, vias
  and pours on both layers.
- GND pours on F.Cu and B.Cu: solid connection on J1, J1B, Q2 source, D4, C1 and C2 negative, J2 and U3 GND (J7 pin 2 is
  UV_LIGHT_N in B.5, not GND, so no pour touches it);
  thermal relief elsewhere.
- Amplifier outline and its terminal labels on F.Fab.
- Silkscreen: every reference, every `placement.json` label, pin-1 and polarity marks, "MagicMillipod carrier rev B.5",
  "UV OUT" east of J7 and "5.5x2.5" west of it (B.4's "UV SUPPLY HERE, OR FIT W1 (NOT BOTH)" and "ONE SUPPLY" are gone
  with W1). The text placer keeps every text clear of pads, holes and
  other silk; it moved the stock "K" letters of D1, D2 and D3 off other silk. South-edge labels sit in the 3.25 mm gap
  to the right of their own connector, except J5 and J6 (the two identical 3-pin ring headers), whose labels are centred
  above them so the two cannot be confused.
- F.Fab (assembly drawing): amplifier outline and labels, each footprint's Fab outline and reference. Part values (the
  netlist's long descriptions) are hidden on every part, since most ran into each other; they stay in the file.
- D4 is set to a solid pour connection as asked, but neither of its pins is on GND (UV_LIGHT_P / UV_LIGHT_N), so no pour
  touches it.
- Rules: 1 oz copper, clearance 0.2, track 0.2, via 0.6/0.3, copper to edge 0.5, hole to hole 0.5. Net classes: see
  `NETCLASSES.md`. Each power class has a warning-level minimum-width rule so a router that necks a track shows up in DRC.

## DRC (see build/drc_summary.md)

- 106 unconnected items: expected, there are no tracks yet.
- 1 courtyard overlap (error): J2 and J10, 1.0 mm, where the two MKDS blocks sit end to end on purpose; declared under
  `"ganged"` in `placement.json`. Any other overlap fails the build.
- Schematic parity: 0 differences.
- 1 silk-to-edge warning: the stock MKDS pin-1 triangle of J1B runs off the south edge; a "1" is printed beside pin 1
  instead. (B.4 had a second one on J7, a 4-way MKDS block then; J7 is a jack now.)

## Rev B.5 (what changed on the board)

One 12 V input for everything (design/decisions.md section 12). W1 and its holes are deleted; J7 is the 5.5 x 2.5 mm
"UV OUT" jack at (69.85, 100.0), flush with the south edge; F2 moved to (57.785, 95.25), turned 90 degrees, its VIN_RAW
lead at the south end on the input strip (it is the only part that moved); net classes: PWR_IN 5.30 mm for 8 A, UV 2.80 mm
for 5 A on UV_PSU_P, UV_LIGHT_P and UV_LIGHT_N (UV_PSU_RAW merged into VIN_RAW). B.4's "Not done" item (no room for the W1
note next to J7) went away with W1.

## NOT CONFIRMED

- J1: the sleeve = terminal 2 assignment rests on the Wurth circuit diagram (its printed note is loosely worded). How far
  the jack may overhang the edge is not on the drawing. The CUI PJ-102AH alternative was not read.
- U2: Audio FX Mini USB connector overhang past its own board edge (photo only).
- J11: the 2-way Wurth 691322310002 drawing was not read; its body length is worked out from the 3 and 4-way drawing.
- J7: as J1 (sleeve = terminal 2 from the circuit diagram; overhang not on the drawing). The 694108301002 drawing was read
  and compared with J1's line by line (parts_mechanical.md 6a-2).
- Lead sizes not on a drawing read, so drills are 0.2 mm over an assumed lead: test points, LED, resistors (0.6 mm),
  ceramic discs (0.6 mm), the 22 uF electrolytic (C5, up to 0.7 mm).
- Drills that differ from `placement.json` on purpose: the table under "How parts are placed", plus F1 1.1 (lead 0.81 +
  0.2) and SW1 1.1 (stock; Omron asks 1.0 +/-0.1).
- J1 slot width 0.7 mm: the terminal tab thickness was not in the notes read, so the 0.2 mm margin across the slot is
  not checked.
- F2 and the UV class: the UV light current is unknown; 5 A is the brief's assumption.
- Amplifier outline: from the Parts Express drawing, good to about 1 mm. Whether M3 passes the amp's 2.79 mm holes.
- The 8 A input ground return (rev B.5) is now gated in route_power.py (and --check-necks): both GND pours solved
  together as a resistor grid with the vias as links give an equivalent width of 7.26 mm for 8 A to J1B (5.29 needed)
  and 4.04 mm for 5 A to J1 (2.77 needed); see kicad/route/README.md. Two single grid cells run above the IPC load
  (the edge of J1B.2's pad, and a 1.28 mm side neck near J1 carrying 1.07 A): judged harmless, not gated.
- J7 and J1 have identical holes: on the board the 2.5 mm-pin jack is told apart from the 2.1 mm one only by its
  footprint name (the checker reads it), so the part fitted must be checked by hand.
- GND's class width is 1.0 mm, not its IPC width (5.29 mm for 8 A): the two pours carry the return; the class width is only for
  short stubs.
- UV class widths cannot land at full width on the TO-220 pads of Q2 and Q3 (2.63 mm fits now that the pads are 2.05 mm
  wide, class is 2.80 mm): the last stretch to those pads necks down by 0.17 mm.
