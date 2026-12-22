# B.6 step 2: the board and the case, for your approval (2026-12-21)

Nothing has been uploaded, ordered or printed. All of it is on GitHub, branch `full-board`, folder `board/`.

## What is done, and what the main agent checked itself

| Part | State | Rerun by the main agent |
|---|---|---|
| **Board** `b6/kicad/magicmillipod_b6.kicad_pcb` | 150 x 100 mm, 2 layers, every part placed, every connection drawn | two rebuilds from scratch give the identical board; power checks 1150 pass; wiring checks 1257 pass; KiCad's rule check: 0 open connections, matches the schematic |
| **Case** `b6/case/` | tray and lid, PETG, 175 x 106 x 52 mm closed, holds the Mega with our board on top | rebuilt; 19 of 19 checks; 12 of 12 planted faults caught; all 7 pictures looked at |
| **Factory files** `b6/kicad/fab/` | for JLCPCB **Economic** assembly: the factory fits the 77 small parts on top; you solder the 65 through-hole parts | 17 of 17 checks; 29 of 29 planted faults caught; every assembly parts-list line compared with the netlist and the part numbers in decisions.md |
| **Parts list and price** `b6/order/` | about **$786 for 6 complete boards, $131 each** (10 bare boards, all assembled; 6 sound boards included) | the sum, and the three fixes: 4 nylon M2.5 x 11 standoffs per board, 3 big standoffs per board, the 0805 resistors on the factory side |

Not rerun by the main agent: the helper's reading of JLCPCB's fee tables and part pages (every part "Economic and Standard").

Key numbers on the board:
- UV current copper: 4.21 to 4.24 mm wide on each layer (needs 4.2: a thin margin).
- Fridge drive wire: 126.5 mm, its return wire beside it (the design allows 232 mm; the simulation found no failure to 400 mm).
  Only this wire was compared with the simulation, not the power loops.
- No alignment marks needed: JLCPCB lists them as "Not necessary" for Economic assembly.

Pictures: `b6/kicad/build/routed_top.png`, `routed_bottom.png`; case: `b6/case/renders/`.
The lid labels run sideways and read from the right-hand end (the fridge end) of the box.

## Your decisions

1. **Approve the board and the case, with two small fixes made in one rebuild?**
   - **Tooling holes.** JLCPCB's Economic assembly needs two or three 1.152 mm holes in opposite corners ("For Economic PCBA type,
     tooling holes are a must"; [JLCPCB](https://jlcpcb.com/help/article/How-to-add-tooling-holes-for-PCB-assembly-order)).
     The board has none. JLCPCB says it adds them by default, but not where. I would add them myself in the copper-free corners.
   - **Five small holes (vias) in or at the soldered pads of power transistors.** Two sit inside a big heat pad (Q8, Q6, both fridge side);
     three only touch a pad's edge (Q1, Q2). During factory soldering a little solder can run down into them. I would move all five just
     off the pads in the same rebuild.
   - After the rebuild: the full recheck and a fresh export, then the real-part checks below, then the order, only with your OK.
2. **VOL+ / VOL−** sit inside: you take the lid off to change the volume. Add two small poke holes in the lid?
3. **The sound board's USB socket** is about 23 mm inside the wall, so a plug may not reach it. Load the sounds with the lid off?
4. **FRIDGE IN and FRIDGE OUT share one opening** in the wall, and a few wall strips between openings are 1.7 to 2 mm (the old case kept 4 mm). OK?

## Not confirmed yet (before ordering or printing)

- **Measure one ELEGOO Mega**: outline, holes, USB and power socket, the ICSP headers' height. Also the plugs' body sizes. The case README lists each assumed size.
- **Factory placement file**: part rotations, and U11's position (written at its pad centre on purpose, not KiCad's anchor): only JLCPCB's upload preview shows them.
- **Price details**: the bare-board price ($30 is an allowance); whether 6 of 10 boards can be assembled (would make it about $735);
  how JLCPCB counts joints and spare parts.
- **U11 (the 8 V regulator)**: JLCPCB had 50 in stock; 10 needed if all 10 boards are assembled. Order soon after approval.
- **The case check is lighter than B.5's**: 19 checks and 12 planted faults (B.5: 108 and 39). No checks for print overhangs, wall
  thickness or screwdriver reach. The helper set three limits itself (4.5 to 5.5 mm under the Mega, 8 mm2 of vent per hot part, label
  likeness 0.85) and widened one label search (J8, 3.6 to 4.0 mm) after a first run. Case labels are pressed-in text; the violet and
  yellow colours are not done. Heat inside the closed case is not measured.
- **The factory checker** compares holes and pads with the board file itself, not with an independent source.
- From the real parts: J10's drawing, J4's 4-pin sheet, the jacks' case lugs, which LED lead is the short one.
- 141 rule-check warnings about thin wires, all on the small sense and control pins of the power circuits, pass by net name; not each one looked at.

## After your approval (2026-12-21)

You approved the board and the case with the two fixes. Both are done and checked again from scratch:
- **Tooling holes:** three 1.152 mm holes, TH1 (2.1, 7.75), TH2 (142.25, 2.1), TH3 (147.9, 92.25), each in a small copper-free ring. They sit 0.55 mm further along the edge than first planned, because at the first spots KiCad found them inside the mounting holes' screw-head areas.
- **Vias off the soldered pads:** 12 vias moved, not 5. My first count missed the ones that only touch a pad's edge. Q8's moved furthest, 1.2 mm, because the nearest legal spot was that far. The fridge copper widths are unchanged. No via on the board is now closer than 0.1 mm to any pad the board maker solders (885 checked).
- **Checks:** two clean rebuilds identical; power, wiring and KiCad's rule checks pass, as before; factory files 19 of 19 with 32 of 32 planted faults caught; case 19 of 19. The parts list and the price ($786 for 6) are unchanged.
- Your three case questions and the "Not confirmed yet" list above still stand.
