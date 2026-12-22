# B.6 step 2: the board and the case, for your approval (2026-12-21)

Nothing has been uploaded, ordered or printed. Everything below was rerun by the main agent, not only by the helpers.
All of it is on GitHub, branch `full-board`, folder `board/`.

## What is done

| Part | State | Checked |
|---|---|---|
| **Board** `b6/kicad/magicmillipod_b6.kicad_pcb` | 150 x 100 mm, 2 layers, every part placed, every connection drawn | Two rebuilds from scratch give the identical board. Power checks 1150 pass, wiring checks 1257 pass, KiCad's rule check: 0 open connections, matches the schematic |
| **Case** `b6/case/` | tray and lid, PETG, 175 x 106 x 52 mm closed, holds the Mega with our board on top | 19 of 19 checks, 12 of 12 planted faults caught |
| **Factory files** `b6/kicad/fab/` | for JLCPCB **Economic** assembly: the factory fits the 77 small parts on top; you solder the 65 through-hole parts | 17 of 17 checks, 29 of 29 planted faults caught; every file tied to this exact board |
| **Price** `b6/order/PRICE_6.md` | about **$786 for 6 complete boards, $131 each** (10 bare boards, all assembled; 6 sound boards included) | adds up; shipping and tax not included |

Key numbers on the board:
- UV current copper: 4.21 to 4.24 mm wide on each layer (needs 4.2).
- Fridge drive wire: 126.5 mm, its return wire beside it (the design allows 232 mm; the simulation found no failure to 400 mm).
- No alignment marks needed: JLCPCB lists them as "Not necessary" for Economic assembly.

Pictures: `b6/kicad/build/routed_top.png`, `routed_bottom.png`; case: `b6/case/renders/`.

## Your decisions

1. **Approve the board and the case as they are?** If yes, the next step is the real-part checks below, then the order, and only with your OK.
2. **Small holes (vias) inside the big heat pads of four power transistors** (Q8: one; Q6: three, 0.15 mm into the pad; Q1, Q2: at the pad edges).
   During factory soldering a little solder can run down into them. My recommendation: **leave it.** Vias in heat pads are common, and the
   pads are large. The other choices: move them (a board rebuild and a full recheck) or pay JLCPCB to fill the holes.
3. **VOL+ / VOL−** sit inside: you take the lid off to change the volume. Add two small poke holes in the lid?
4. **The sound board's USB socket** is about 23 mm inside the wall, so a plug may not reach it. Load the sounds with the lid off?
5. **FRIDGE IN and FRIDGE OUT share one opening** in the wall, and a few wall strips between openings are 1.7 to 2 mm (the old case kept 4 mm). OK?

## Not confirmed yet (before ordering)

- **Measure one ELEGOO Mega**: outline, holes, USB and power socket, the ICSP headers' height. Also the plugs' body sizes. The case README lists each assumed size.
- **Part rotations** in the factory's placement file: only JLCPCB's upload preview shows them.
- **Price details**: the bare-board price ($30 is an allowance); whether 6 of 10 boards can be assembled (would make it about $735);
  how JLCPCB counts joints and spare parts.
- **U11 (the 8 V regulator)**: JLCPCB had 50 in stock, 6 needed. Order soon after approval.
- From the real parts: J10's drawing, J4's 4-pin sheet, the jacks' case lugs, which LED lead is the short one.
- **Case labels** are pressed-in text; the violet and yellow colours are not done. Heat inside the closed case is not measured.
- 141 rule-check warnings about thin wires, all on the small sense and control pins of the power circuits, pass by net name; not each one looked at.
