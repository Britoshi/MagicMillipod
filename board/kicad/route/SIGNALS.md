# Signal routing (route_signals.py)

One command, from the project root (it re-runs itself under KiCad's Python):

    python3 kicad/route/route_signals.py            # about 100 s: route, refill, stitch, DRC, pictures, checker
    python3 kicad/route/route_signals.py --no-pictures --no-checker   # about 60 s

Exit status: 0. The run used the full chain from ROOT: `sh kicad/build.sh`, then
`python3 kicad/route/route_power.py`, then this script. All its gates pass:

- every net routed;
- DRC and parity;
- geometry audit;
- locked copper unchanged;
- files it does not own unchanged;
- `check_board.py --routed` exits 0.

It reads only `kicad/route/power_routed.kicad_pcb` (plus the project's `.kicad_pro` for the net classes) and
writes `kicad/magicmillipod.kicad_pcb`, `kicad/route/signals_drc.json` and the pictures listed below. The power
copper is not touched: the 132 locked items are compared before and after, and every file the script does not
own is hashed at the start and checked again at the end.

**Repeatable (checked 2026-12-16).** The same `power_routed.kicad_pcb` gives the same tracks and vias on every
run. An earlier B.5 note said two runs, each after its own fresh `route_power.py`, gave different copper. That
was not reproduced on the current inputs: every run since then (with different `PYTHONHASHSEED`s, after fresh
`route_power.py` runs, and with the DRC report's violations and the GND zones fed in reversed order) gave the same
495 tracks and vias. The likely cause of the old difference is that the inputs changed between those runs (C5's
solid GND joint and the stub removal came the same day). The script did have order dependences that could make a
run differ, and they are now gone:
- the routing order broke MST-length ties by `id()`, a memory address; it now uses the pad's place in the list;
- starved thermals were fixed in the DRC report's order, which kicad-cli does not promise; they are now sorted by
  pad and layer;
- lost and cut-off GND islands were stitched in the zone filler's outline order; they are now sorted by geometry,
  layers in a fixed order, and the nearest legal stitch cell breaks ties by position.

The search limits are expansion counts, not clock time, and nothing is random. The board file itself is not
byte-identical between runs: KiCad gives new tracks fresh UUIDs and saves items sorted by UUID, so compare the
sorted geometry (net, layer, ends, width; via position, size and drill), not the file's hash.

The figures below are from the final B.5 run (`route_power.py`, then this script), which made the board in
`kicad/magicmillipod.kicad_pcb`.

## Method

A grid maze router written for this board (pure Python; KiCad's Python has no numpy).

- **Grid**: 0.15875 mm (1.27 mm / 8), 946 x 631 cells per layer, so the 2.54 mm pin rows and the Pico's pads
  lie on grid lines. Three owner arrays per layer (free / one net only / blocked): F.Cu track centres, B.Cu
  track centres, via centres. Obstacles are KiCad's own pad, track and zone shapes, inflated by clearance +
  half width + 0.025 mm and scan-converted. Locked copper, the power zones, every rule area (H1-H8 and the
  Pico antenna keep-out), NPTH holes (hole clearance 0.25 mm, hole to hole 0.5 mm) and the 0.5 mm edge band are
  hard obstacles.
- **Search**: A* over (cell, layer, heading). A step may turn only 45 degrees, so every track is 0/45/90 degrees
  and no corner is acute. Costs: F.Cu step 1, B.Cu step 3 (5 for audio), via 50 (about 8 mm of track),
  turn 3.
- **Soft costs**:
  - each GND pad's thermal spokes are kept clear (25 per cell);
  - a 5 mm halo round the UV loop copper and Q2/D4 for the audio and button nets;
  - B.Cu within 2 mm of the UV loop copper costs extra, because its return current runs in the plane there;
  - a 5 mm halo round button and audio copper for UV_3V3, UV_5V and UV_GATE;
  - a 3 mm halo round audio copper for every other net.
- **Multi-pad nets**: joined pad by pad, nearest first (Prim). Junctions are only at pads, so there are no
  T-junctions or stubs.
- **Long or walled-in connections**: each connection is tried forward, then backward. Then the search is
  steered by a cost-to-go field computed on a 4x coarser grid, which knows where the power-copper walls are.
  Each try has an expansion limit, and the heuristic weight rises in steps: 1.15, then 1.35, then 1.8.
- **Rip-up**: if a net finds no free path, a second search treats other signal tracks as passable at a high
  cost. The nets in that path are ripped up and queued again, and the contested cells gain history cost.
- **Order**: audio first, then buttons, then the rest, shortest first.
- **After routing**:
  - fill all zones;
  - add GND stitching vias (0.8/0.4, the GND class) in the cases listed under Results;
  - refill, and drop any stitching via that does not land in fill on both layers;
  - run DRC.
- **Starved thermal relief reported by DRC**: the script reads every `starved_thermal` item, gives each pad a
  second connection into its pour, refills, and runs DRC again, for up to 8 rounds. Locked copper is never
  touched.
  - **First choice, a GND stub**: a short straight GND track, 1.00 mm wide (the GND class width; 0.5 mm if that
    does not fit), at a multiple of 45 degrees.
    - It runs from just inside the pad, on top of one of the pad's spokes across the thermal gap, 1.4-4 mm out
      into fill.
    - That fill must reach more than this pad: the main pour, or a piece that holds another GND pad or a GND
      via.
    - Its whole centre line must lie on the pad or on fill. The checker passes a GND track only if it lies
      inside a filled GND zone, and KiCad counts the track as a connection.
    - Clearances come from the router's own owner arrays. Signal tracks re-routed later keep clear of the stub.
  - **If no stub fits**: signal tracks are moved off the pad's spokes. Two neighbouring spoke corridors are
    hard-blocked and the nets crossing them are re-routed. If nothing crosses them, all four corridors are
    blocked, carried 3 mm and then 6 mm past the spokes; a corridor stops at a pad, locked copper or a
    keep-out.

## Settings

| Item | Value |
|---|---|
| Track | 0.25 mm (class Default; all 46 signal nets are Default) |
| Signal via | 0.6 / 0.3 mm |
| Clearance | 0.2 mm, + 0.025 mm router margin |
| Copper to edge | 0.5 mm |
| GND stitching via | 0.8 / 0.4 mm |
| B.Cu step cost | 3 (audio nets 5) |
| Via cost | 50 |
| Turn cost | 3 |
| Spoke cost | 25 |
| UV halo | 5 mm |

B.Cu step costs of 5 and 8 were tried and rejected:

- they cut B.Cu only to about 100 mm;
- they gave more vias (42 and 59) and longer tracks (about 145 and 235 mm more);
- at cost 5, the DRC loop with its escalation still ended with a starved thermal relief at J9.3;
- cost 8 was run before the escalation existed, and also ended with one.

So 3 was kept. A rip-up pass that removes vias was
also tried: it took 5 more minutes for 3 fewer vias, and DRC rounds then added vias back, so it was taken out.

## Results (final board)

| Item | Result |
|---|---|
| Nets | 46 signal nets, 75 connections, all routed |
| Total track | 1331.6 mm: F.Cu 1175.2 mm, B.Cu 156.4 mm (12 %) |
| Signal vias | 40 |
| Narrowest signal track | 0.25 mm |
| GND stitching vias | 48 |
| GND stubs | 1 |

The 48 GND stitching vias are:

- 16 that keep F.Cu pour islands which island removal would otherwise drop;
- 20 in F.Cu pockets held only by one GND pad;
- 12 beside the long B.Cu runs (over 10 mm).

**Starved thermal reliefs.** DRC round 1 reported two:
- J9.3: the script added one 1.00 mm GND track, (26.60, 71.69) to (27.66, 72.75), from inside the pad over its
  spoke into fill holding a GND via;
- SW1.2: no room for a stub, so BTN_IN and STAFF_BTN were moved off its spokes (corridors carried 3 mm).
DRC round 2 was clean. (An earlier B.5 run had one instead, at U4.1, fixed by a stub into the main pour.)

**DRC** (kicad-cli 10.0.9, `--schematic-parity --refill-zones --severity-all`):
- 0 unconnected items;
- 0 parity differences;
- 2 violations, both declared: courtyard J2/J10, silk-to-edge at J1B (J7 is a jack in B.5, with no MKDS
  pin-1 triangle).

The geometry audit is clean: 45-degree segments only, no acute angles, no dangling ends.

Per class, all copper:

| Class | Length | On B.Cu | Vias | Narrowest |
|---|---|---|---|---|
| Default | 1331.6 mm | 156.4 mm | 40 | 0.25 mm |
| GND | 1.5 mm (the stub) | 0 | 48 | 1.00 mm |
| PWR12 | 163.0 mm | 11.6 mm | 0 | 1.40 mm |
| PWR5 | 344.1 mm | 9.4 mm | 4 | 0.65 mm |
| PWR_IN | 3.2 mm | 0 | 0 | 5.30 mm |
| SPK | 212.9 mm | 10.4 mm | 3 | 0.95 mm |
| UV | 75.9 mm | 0 | 6 | 2.80 mm |

**Distances**, edge to edge. Here "UV nets" means the UV class (the 2.8 mm loop: UV_PSU_P,
UV_LIGHT_P, UV_LIGHT_N; rev B.5 merged UV_PSU_RAW into VIN_RAW). The PWM logic nets UV_3V3 (GP17), UV_5V and UV_GATE are listed separately.

| From | To | Distance | Where |
|---|---|---|---|
| Audio | UV loop | 55.2 mm | |
| Audio | PWM logic | 19.2 mm | |
| Buttons | UV loop | 9.5 mm | |
| Buttons | PWM logic | 4.0 mm | R27 pad of BTN_IN to UV_5V |

The audio nets have 62 mm of track in all. Only 3.1 mm of it is on B.Cu: AUD_L has 3 vias where it must cross
AUD_R and AUD_MIX at the U2 pins and the JP1 jumper. No audio track crosses a cut in the bottom plane.

## check_board.py

**Passed.** `tests/kicad/check_board.py kicad/magicmillipod.kicad_pcb --routed` exits 0, with 0 failures. The
script runs it as its last gate, together with a run on the input board, so any failure that signal routing adds
is listed as "new".

An earlier run had failures from two upstream causes, both fixed upstream since:
- group A: the `unconnected-(...)` nets on unused pins (the checker now accepts them);
- group D: the 1.00 mm GND stub at C5.2, which route_power.py no longer adds.

The checker passes a GND track only if it lies inside a filled GND zone. That is why the script's stubs run on
top of a spoke across the thermal gap: a stub across the bare gap failed that check.

The 47 "not confirmed" items in group C are datasheet confirmations (drill sizes, connector notes). They have
nothing to do with routing.

## What looks wrong or weak in the pictures

- **Long B.Cu runs**: B.Cu is meant for short crossings, but these runs are long:

  | Net | B.Cu | Vias |
  |---|---|---|
  | +3V3 | 46.2 mm | 14 |
  | T0_PICO | 24.6 mm | 2 |
  | T2_PICO | 17.9 mm | 3 |
  | RING1_3V3 | 17.5 mm | 3 |
  | RING3_3V3 | 11.3 mm | 3 |
  | T1_PICO | 10.0 mm | 2 |

  Most of them run along the Pico and resistor pin rows, where the plane is already broken by the pins. They
  have stitching vias on both sides, and the bottom plane still looks whole in
  `signals_bottom_copper_seen_from_top.png`.
- **F.Cu GND pour**: it is cut into many pockets in the Pico and resistor block, and down the U4 / DIP-switch
  side. They are tied down by the stitching vias above.
- **Long nets from the Pico to the right half**: these run from the Pico on the left to U4 and the UV driver on
  the right. The vertical power bands in the middle of the board are in the way: each such net goes round
  them or crosses them with a pair of vias.

  | Net | Length | Notes |
  |---|---|---|
  | +3V3 | 176 mm | |
  | RING2_3V3 | 133 mm | |
  | RING3_3V3 | 96 mm | |
  | RING1_3V3 | 94 mm | |
  | UV_3V3 | 89 mm | the GP17 PWM line |

  They are legal, but a long PWM line is worth knowing about.
- **Not this script's copper**: the locked +5V track runs 0.59 mm from the left board edge (legal at 0.5 mm).

## Pictures

| File | What it shows |
|---|---|
| `signals_top_copper.png` / `.svg` | F.Cu with pours |
| `signals_bottom_copper_seen_from_top.png` / `.svg` | B.Cu with pours |
| `signals_both_layers_no_pours.png` / `.svg` | Both layers with the GND pours hidden: red F.Cu, blue B.Cu |
| `signals_render_top.png`, `signals_render_bottom.png` | `kicad-cli pcb render` of the finished board |

## Development aids

- `ROUTE_DEBUG=1` logs each search: its direction, weight, expansions, and the busiest 5 mm areas.
- `ROUTE_DUMP=<file>` writes the routes as JSON.

Neither changes the result.
