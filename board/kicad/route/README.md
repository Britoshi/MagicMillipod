# Power routing (kicad/route/)

The high-current copper of the MagicMillipod carrier (rev B.5), laid by a script before any signal is routed,
and locked so that a later router (the autorouter or a person) keeps it.

## Run it

```
python3 kicad/route/route_power.py              # from the project root; re-runs itself under KiCad's Python
python3 kicad/route/route_power.py --selftest   # also shows the check rejects a bad board
python3 kicad/route/route_power.py --check-necks kicad/magicmillipod.kicad_pcb   # zone-neck and GND-return gates only, on any board
```

A run with `--selftest` took 36 s, and `--check-necks` alone 17 s. It:

1. copies `kicad/build/unrouted.kicad_pcb`, `.kicad_pro`, `.kicad_dru` and `fp-lib-table` here as
   `power_routed.*`. `build/` is only read. Pad positions are read from the board each run, and each pad's net
   is checked, so a rebuilt board (for example a moved silkscreen text) needs no change here;
2. adds the tracks, vias and zones below, all locked;
3. fills every zone, saves, and reloads to check that every added item is still there and locked;
4. prints per net: segments, narrowest track, length, length on B.Cu, vias and zones;
5. runs the zone-neck gate (see "Zone necks" below), because DRC does not check zone width, and the GND-return
   gate (see "The 8 A input ground return" below), a solve of the current in both GND pours;
6. runs `kicad-cli pcb drc --severity-all` (no refill, so it checks the fill that was saved) into `drc.json`;
7. writes the pictures;
8. exits 1 if anything fails. That covers:
   - any clearance, short, track crossing, hole, edge, keep-out (`items_not_allowed`), track width,
     via/annular, dangling, starved thermal or isolated copper violation, at any severity;
   - any unconnected item on a routed net or on GND;
   - any track narrower than its class;
   - any current path through a power zone narrower than the IPC-2221 width for its worst current, and any
     power zone that is on no listed path;
   - a ground return (8 A to J1B.2, 5 A to J1.2) loaded anywhere beyond the IPC-2221 width for its current, a
     GND via over 1 A, or a solve that fails (ngspice missing or an error is a FAIL, not a pass);
   - a lock/count mismatch.

Width rules: `kicad_dru` reports a power track under its class width only as a warning. The script still fails
on it. Refilling inside kicad-cli (`--refill-zones`) gives the same result as the saved fill.

`--selftest` checks on scratch copies, deleted afterwards, that the gates fail in four cases:
- the unrouted board: 31 unconnected items on power nets and GND;
- the routed board plus a 0.30 mm UV stub and a +5V track over a GND pad;
- the VIN_RAW J1–J1B leg made to carry the full 8 A input, which needs 5.29 mm;
- a starved ground return: both GND pours cut away in a ring 1.8 to 7.8 mm round J1B.2, leaving one 2 mm B.Cu
  strip. The GND-return gate fails it (equivalent width 1.24 mm against 5.29 mm for 8 A).

Last run (rev B.5, 2026-12-16): PASS, 132 locked items (126 tracks and vias, 6 zones); the self-test catches all
four faults. The DRC findings left are the 2 the
unrouted board already had: J10/J2 courtyard overlap (accepted in the design) and 1 silk-to-edge warning (J1B's
stock pin-1 triangle; J7 is a jack now and has none). There are 0 unconnected items on the power nets or GND.
The 75 unconnected items left are all signals.

## What is routed

All copper is on F.Cu unless the table says otherwise. Track widths are in mm.

| Net | How | Width | Notes |
|---|---|---|---|
| VIN_RAW (8 A, RESULTS.md 18.24) | J1.1-F1.1 track; J1B.1 and F2.1 by one zone ("VIN_RAW input + F2 feed") | 5.30 track | Class PWR_IN 5.30 (B.4: 4.60 for 7.18 A). 5.3 does not fit past C5/TP2 or under J1B.2/C2.2, so those are a zone. Neck 2.88 mm, between TP2 and C5.2, on the J1B path only. The south strip from J1B.1 to F2.1 (B.4: to W1.1) carries only the UV current. |
| VIN_FUSED | zone F1.2 → north of Q1.3 → Q1.2 | neck 2.01 | Class PWR12 1.40 (3 A). The brief's 4.6 does not fit between J9 and Q1, which leave 2.7 mm. The neck was 2.35 in B.4; the J1–F1 track beside it is 0.7 mm wider now. |
| +12V (3 A) | Q1.3 → C1.1 (D1.1 and U3.3 branches) → north at x 72.4, east of H7 → west along y 44.4 → J2.1 from the west | 2.00, 1.40 where squeezed | 1.40 at: y 70.6 past SW1 and R24; past J10.2; and the D1, C5 and TP1 branches. TP1 is fed on B.Cu, pad to pad, because the VIN_RAW zone cuts it off. |
| UV_PSU_P, UV_LIGHT_P, UV_LIGHT_N (5 A, RESULTS.md 18.26/18.27) | tracks: F2's two load holes → Q3.2; Q3.3 → D4.1, D2.1 and J7.1 (centre); Q2.2 → north to y 76, west, south along x 81.9 → D4.2 → J7.2 (sleeve) along y 93.2 | 2.80 everywhere | Q3.2 and Q2.2 (middle TO-220 legs) are entered through small pad-entry zones on F.Cu and B.Cu in parallel. See below. UV_PSU_RAW is gone in B.5 (merged into VIN_RAW). |
| SPK_P, SPK_N | pair at 1.4–1.7 mm pitch: J10 east → down x 74.6/76.1 → east y 65/66.5 → down x 94.15/95.55, east of the Q2 heatsink area → west under Q2's legs → J11 | 0.95 | SPK_P starts on B.Cu at J10.1 and crosses under SPK_N, so the pair keeps its order. |
| +5V (1.69 A) | U3.5 → C2/R29 → east at y 92.7 between F2's input hole and its first load hole → down x 63 → south-edge trunk y 97.9 → J4.1, J5.1, J6.1, U4.14/C3.1 and R25.1 | 1.50 trunk; 1.0-1.2 branches; 0.80 U4 branch | |
| +5V west | U3.5 → B.Cu hop under the VIN_RAW zone → TP2 → J9.2 corridor (y 69.3), and along the west edge to D3.2 and U2.1 | 1.0 / 0.8 | 0.65 for about 31 mm along the west edge: x 0.87, between the 0.5 mm edge line and D3. |
| GND | pours (from board_setup.json) | | C5's GND pad joins both pours solidly; set in board_setup.json on 2026-12-16. The 1 mm stub that used to be the second thermal spoke is gone. |

**Why the pad-entry zones:** the TO-220 pads are 2.05 mm on a 2.54 mm pitch, which leaves 0.49 mm between legs.
No track wider than 2.63 mm can leave a middle leg straight down, and NETCLASSES.md's "2.77 fits" figure was
worked out for the older 1.905 mm pads. So each 2.8 mm track starts where its round end clears the next legs. A
locked zone of the same net joins it to the leg, filled to 0.2 mm from the neighbours.

That F.Cu copper alone is about 2.7–2.8 mm wide between the legs: 2.71 mm measured to the pad outline, 2.80 mm
to the drill wall. That is marginal against the 2.765 mm that 5 A needs. So:
- the same rectangle is also poured on B.Cu, from the leg's centre to just past the track start;
- the plated hole joins the two layers at the leg;
- 3 vias in a row across the track, 0.9 mm past its start, join them at the track end.
Together the two layers give 5.6 mm.

**Zones:**
- priority 10–12, above the GND pours (0);
- solid pad connection, so no thermal spokes in a power path;
- 0.2 mm clearance, 0.25 mm minimum width;
- islands removed;
- all locked.

## Zone necks against the current they carry

DRC does not check how wide a zone is. So for every current path through a power zone, the script looks up the
worst current that can flow along that path. It then:
1. shrinks the zone's fill by half the IPC-2221 width for that current (1 oz, outer layer, 10 °C rise: the
   formula NETCLASSES.md uses);
2. checks that the path's ends are still joined.

For zones in parallel on F.Cu and B.Cu, the two layers' necks are added, and the stitching vias must carry
B.Cu's share at 1 A each. A through-hole pad is taken at its drill wall, where the lead brings the current in. A
power zone on no listed path fails the gate. `--check-necks` runs the same gate, and the ground-return gate, on
the final board; both pass on
`kicad/magicmillipod.kicad_pcb` after signal routing (the table below is that final board,
`tests/_logs/necks.txt`).

The worst currents come from tests/numbers/RESULTS.md section 18, table "VIN_RAW currents for copper sizing"
(fuse hold currents at 23 °C), and NETCLASSES.md:
- the input, J1/J1B to the F1/F2 split, and its ground return: 8 A (18.24);
- board current through F1: 3 A (18.25);
- UV current out and back: 5 A (18.26, 18.27). It never flows through F1.

The 8 A input total splits at the inlet pad: from J1.1 the 5.3 mm track takes F1's share and the zone F2's; from
J1B.1 the strip takes F2's share and the J1B–J1 leg F1's. So no VIN_RAW zone neck carries 8 A. The J1–J1B leg
carries:
- with J1 (5 A jack) feeding: the UV current;
- with J1B feeding: only the board current.

The UV return (Q2's source to the input's ground pin) runs through the two GND pours in parallel. Both ends are
plated-through pads joined solidly to both pours, so each layer carries its share pad to pad and no via is needed.
The two GND rows of the neck table check only the widest single corridor, for the UV share (5 A). The whole
return, 8 A to J1B.2 and 5 A to J1.2, is checked by the field solve in the next section (the last two rows).

Measuring method: KiCad stores a zone fill "fractured" (every hole joined to the outline by a zero-width cut).
Shrinking that as it is opens every cut into a gap and splits the GND pours, with their hundreds of holes, into
pieces. The gate rebuilds the holes first. The power zones have few holes, so their figures did not move: the
B.4 board measured this way still gives VIN_FUSED 2.35 mm and UV pad entries 5.60 mm.

| Zone | Path | Neck: where | Width | Worst current through it | IPC width needed | OK |
|---|---|---|---|---|---|---|
| VIN_RAW | J1.1 – J1B.1 | between TP2 and C5.2, x 8.2–11.1 at y 85.1 | 2.88 mm | 5.0 A (J1 feeding: the UV current) | 2.765 mm | OK |
| VIN_RAW | J1B.1 – F2.1 | under C2.2, between its pad and the 0.5 mm edge line | 3.15 mm | 5.0 A (the UV current, F2 hold) | 2.765 mm | OK |
| VIN_FUSED | F1.2 – Q1.2 | the zone's column, between the J1–F1 track and Q1.3 | 2.01 mm | 3.0 A (F1 hold) | 1.367 mm | OK |
| UV_PSU_P (F.Cu + B.Cu) | Q3.2 – track | between Q3.1 and Q3.3 | 2.80 + 2.80 mm (was 2.71, F.Cu only) | 5.0 A | 2.765 mm | OK; vias carry 2.5 A on 3 |
| UV_LIGHT_N (F.Cu + B.Cu) | Q2.2 – track | between Q2.1 and Q2.3 | 2.80 + 2.80 mm (was 2.71, F.Cu only) | 5.0 A | 2.765 mm | OK; vias carry 2.5 A on 3 |
| GND (F.Cu + B.Cu) | Q2.3 – J1.2 | B.Cu, west and south of J1's shunt pad J1.3 (about x 5–8, y 80–84) | 0.00 + 3.21 mm (F.Cu: no single corridor) | 5.0 A (UV share only, J1 feeding) | 2.765 mm | OK; pad to pad |
| GND (F.Cu + B.Cu) | Q2.3 – J1B.2 | B.Cu, along F2's three pads and Q3 (x 57–64) | 0.00 + 3.86 mm | 5.0 A (UV share only, J1B feeding) | 2.765 mm | OK; pad to pad |
| GND, both pours solved (field solve) | Q2.3 + J2.2 / U3.4 / C1.2 / C2.2 – J1B.2 | B.Cu just north of J1B.2, at (17.5, 93.5) | 7.26 mm equivalent | 8.0 A (UV 5 A + board 3 A, J1B feeding) | 5.288 mm | OK; GND vias at most 0.21 A |
| GND, both pours solved (field solve) | Q2.3 + J2.2 / U3.4 / C1.2 / C2.2 – J1.2 | B.Cu between J1.1 and F1.2, at (12.5, 78.0) | 4.04 mm equivalent | 5.0 A (J1's rating: UV 5 A, or UV 2 A + board 3 A) | 2.765 mm | OK; GND vias at most 0.26 A |

The J1–F1 5.3 mm track carries at most the board current (3 A) in normal use; it is sized for the 8 A input anyway.

## The 8 A input ground return (field solve)

RESULTS.md 18.24 row 1: with the supply on J1B, up to 8 A returns to J1B.2 (the UV light's 5 A plus the board's
3 A, F2's and F1's hold currents together); through J1 it is at most 5 A, the jack's rating. No single GND corridor
is 5.29 mm wide, but the two pours carry the current in parallel. So `gnd_return_gate()` solves the current in
both pours at once, and the result is that the return is **proven and gated**: it runs in every
`route_power.py` run and in `--check-necks` on the final board (the figures here; `tests/_logs/necks.txt`).

**Method.**
- **Copper:** each layer's GND copper (pour fill, GND pads, tracks and via rings) is shrunk by half the grid
  pitch, so the grid never overstates it. It is then sampled on a 0.5 mm grid (86,122 joined points on the two
  layers). Each step between neighbouring points is one square of 1 oz copper, 0.49 mΩ.
- **Between the layers:** each GND via and plated GND pad joins F.Cu and B.Cu through its hole wall: copper
  resistivity x board thickness / (π x drill x 20 µm plating). A soldered lead only lowers this.
- **Where current enters and leaves:** at the pad's hole, as one node on both layers.
- **Solver:** KiCad's own ngspice, with the KLU solver, solves the network once per entry point; the cases are
  then summed. Every solve is checked to deliver exactly 1 A into the sink. A missing library or an ngspice error
  fails the gate.

**Cases.** Current enters GND at Q2.3 (the UV light's return) and at the board's ground entries. Those entries
are J2.2 (the amplifier's supply ground; J10 carries only the speaker pair), U3's GND pin, C1's minus and C2's
minus. The board current's split between them is unknown, so each entry takes the whole 3 A in turn. Each case is
judged separately:
- J1B.2: UV 5 A + board 3 A;
- J1.2: UV 5 A, and UV 2 A + board 3 A.

**Criterion.** An IPC-2221 track wide enough for current I (width W, 1 oz, 10 °C rise) carries I/W amps per mm
of width. On each layer, the current per mm of width is averaged (RMS) over every square W wide, using the copper
cells in it. That average must not exceed I/W anywhere. The pad lands of J1B.2 and J1.2 are left out, because
the current has to crowd into the pin there. Put another way, I divided by the worst such average, the
"equivalent width", must be at least W. Also, no 0.8/0.4 GND via may carry more than 1 A.

Why a square W wide: copper heats by J² x sheet resistance per area, and in 35 µm copper on FR4 the heat spreads
over far more than W. So copper loaded, square by square, no more than the IPC track runs no hotter than that
track does.

**Result (final board, 0.5 mm grid):**

| Sink | Current | Worst case | Equivalent width | IPC width | Resistance Q2.3 to sink | Worst GND via | Copper loss |
|---|---|---|---|---|---|---|---|
| J1B.2 | 8 A | board 3 A entering at U3.4 | 7.26 mm (1.10 A/mm over 4.5 mm squares, B.Cu just north of J1B.2) | 5.288 mm | 2.09 mΩ | 0.21 A | at most 0.12 W |
| J1.2 | 5 A | board 3 A entering at U3.4 | 4.04 mm (1.24 A/mm over 2.5 mm squares, B.Cu between J1.1 and F1.2) | 2.765 mm | 2.60 mΩ | 0.26 A | at most 0.07 W |

**Grid check.** The verdict does not depend on the grid. The same gate on the same board, at three pitches (the
averaging square is the largest odd number of cells that fits in the IPC width, so it changes a little with the
pitch):

| Grid pitch | J1B.2, 8 A (needs 5.288 mm) | J1.2, 5 A (needs 2.765 mm) |
|---|---|---|
| 0.5 mm (the gate) | 7.26 mm | 4.04 mm |
| 0.4 mm | 8.13 mm | 3.86 mm |
| 0.3 mm | 8.11 mm | 4.82 mm |

The smallest margin is 1.37 times the IPC width, at J1B.2 on the 0.5 mm grid.

**Single grid cells** are above I/W in two places. These are not the criterion, because an IPC track does the
same:
- **J1B.2:** 1.82 A/mm against 1.51 A/mm, in one 0.5 mm cell 0.3 mm from the edge of J1B.2's land. The current
  crowds into the pin there, as it would at the end of a 5.3 mm track. The land is hemmed in by J1B.1 and by the
  +5V B.Cu hop's via, and F.Cu carries none of this current there because the VIN_RAW strip covers that spot.
- **J1.2:** 2.11 A/mm against 1.81 A/mm, in a neck of B.Cu at (12.5, 78.0) between J1.1's and J1.3's
  clearances. The neck is 1.28 mm wide in the fill, and the 0.5 mm grid sees one cell row of it after the
  half-cell shrink. It is a side path: it carries 1.06 A of the 5 A, and 1.07 A when re-solved on a 0.25 mm grid
  (four cell rows). By IPC-2221 a 1.28 mm track may carry 2.9 A, and 1.07 A needs only 0.33 mm (narrow tracks may
  carry more amps per mm).

The whole return dissipates at most 0.12 W in the pours. An 8 A IPC track 5.29 mm wide dissipates about 6 mW
per mm, so the return is about as lossy as 20 mm of such a track.

The figures depend on the signal router's B.Cu copper and its GND stitching vias. That is why `--check-necks`
runs this gate on the final board too. The signal router is now repeatable (SIGNALS.md), so a rebuild from the
same inputs gives the same figures.

## Vias and the bottom layer

Assumption: about **1 A per 0.8/0.4 mm via** (plated 0.4 mm barrel). This is conservative; IPC-2221 gives about
2 A at a 10 °C rise.

| Where | Vias | Current |
|---|---|---|
| SPK_P at J10, 3 in a row at y 42.6 | 3 | 2.24 A, about 0.75 A each |
| +5V west hop, U3.5 side | 2 | Pico VSYS, USB sound card U2, J9 spare: well under 2 A |
| +5V west hop, TP2 side | 2 | same |
| UV pad entries at Q3.2 and Q2.2, 3 each across the 2.8 mm track | 6 | B.Cu's share of 5 A, at most about 2.5 A, so about 0.83 A a via |
| +12V | 0 | |
| VIN | 0 | |

B.Cu copper added, all short:

| Net | Length on B.Cu |
|---|---|
| +12V to TP1 | 11.6 mm |
| SPK_P under SPK_N at J10 | 10.4 mm |
| +5V hop | 9.4 mm |
| UV_PSU_P / UV_LIGHT_N pad-entry patches at Q3.2 and Q2.2, each 2.8 x 3.4 mm | 2 patches |

The B.Cu GND pour gives up 26 mm² to the two pad-entry patches (their fill plus the pour's 0.3 mm clearance).
The script prints this figure. The TP1 and +5V-hop tracks cross under the VIN_RAW zone's J1B–J1 leg; that
crossing is what gets them past it. Apart from those two patches under the UV legs, nothing on B.Cu lies under
any of these, so the bottom GND pour is whole there:
- the UV loop;
- the J1–F1–Q1 input;
- the +12V main run.

## For the signal router

- **The +12V/SPK band.** +12V, SPK_P and SPK_N together form a band about 6 mm wide on F.Cu. It runs from J2/J10
  down x 72–76 and east along y 65–71 to x 95. Signals from the Pico to the east half (+3V3 to D5/R26/TP3,
  U4's inputs, J4) cross it on B.Cu with a via each side, or go round north of J2.
- **The +5V corridor.** It runs at y 69.3 under the Pico's south row and leaves a channel about 2 mm wide (room
  for 4 tracks of 0.25 mm) between the row and the corridor.
- **J9.1 (+3V3).** It is boxed on F.Cu: the corridor is north of it and the VIN_FUSED zone south of it. All pads
  are through-hole, so reach it on B.Cu.
- **U4.11 → R13.1 (UV_5V).** The +5V branch up to U4 (x 112.85) is in the way. Go round it north of C3/U4, or
  cross it on B.Cu.
- **Groups that are self-contained.** Everything inside the +12V loop (SW1, J8, D6, R28) has open F.Cu to the
  Pico. Two gate groups need nothing from outside:
  - UV_GATE (Q2.1, R18.1, R13.2) sits in its own pocket between UV_LIGHT_N and SPK_P;
  - Q3_GATE (Q3.1, D2.2, R24.1).

## Things to look at

- **J1.1 → F1.1 segment.** It is the one segment that is not on a 45° grid: a 3.2 mm straight pad-to-pad
  segment, 5.3 mm wide.
- **Q2 heatsink area.** UV_LIGHT_N runs under part of the Q2 clip-on heatsink keep-clear area (F.Fab only).
  It is the drain net, the same net as the tab and heatsink. No other net runs there.
- **Bare F.Cu pockets.** The fill drops two small enclosed F.Cu pockets as GND islands. This is normal: no pad
  hangs on them, and B.Cu GND is under both.
  - x 16–20.6, y 79–84: between the VIN_RAW and VIN_FUSED zones and +12V;
  - B.4 had a second one at x 67.5–73.5, y 81.5–85, between UV_PSU_P and UV_LIGHT_P. The B.5 UV loop is laid
    differently there; this list was not re-checked for B.5.

## Files

| File | What |
|---|---|
| `route_power.py` | the script; all route geometry is in `route_all()` |
| `power_routed.kicad_pcb` | routed board (with `.kicad_pro`, `.kicad_dru`, `fp-lib-table`) |
| `drc.json` | the DRC report of the last run |
| `top_copper.svg` / `.png` | F.Cu as it will be made, GND pour included |
| `bottom_copper_seen_from_top.svg` / `.png` | B.Cu, not mirrored |
| `power_copper_both_layers.svg` / `.png` | power copper only, GND pours left out (F.Cu red over B.Cu blue) |
| `render_top.png`, `render_bottom.png` | 3D renders |
