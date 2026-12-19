# Brief F: placement version 3 of the B.6 carrier board

Version 2 (saved in `b6/design/_history/placement_v2/`) passes the checker except 7e and 9a, but it cannot be wired: the UV copper fills both layers and fences the fridge corner in, and
D18, R40, R41 and TP9 stand outside that fence. Two package changes make room (decisions.md 17.5). Keep everything in version 2 that is not named here.

## Part 1: the package change (D16, D17, D18 -> 1N4148W in SOD-123; R16 -> 10k in 1206; values and nets unchanged)

1. `b6/kicad/`: `make_footprints.py`, `pinmap.json`, `check_footprints.py`, `drawings.py` where they name these parts; KiCad's own `Diode_SMD:D_SOD-123` and `Resistor_SMD:R_1206_3216Metric`. Pad 1 = K.
   Run `check_footprints.py`: exit 0.
2. `b6/tests/kicad/pads.py`: add D16, D17, D18, R16 to `SMD` (and the package tables that need it); rebuild the test board with `make_synthetic.py`; `check_board.py ... --routed` with 0 failures. Change no limit and no check.
3. `b6/tests/placement/`: only if a table there names these parts' packages.
4. `b6/design/parts_mechanical.md`: one line each.

## Part 2: placement

1. **The fence.** The fridge zone is x >= 125.5, y >= 47.75, down to the board's bottom edge. Every part with a pin on one of these nets stands wholly inside it: FR_IN, FR_IN_F, SRC_FR, FR_24V, FR_OUT_P, FR_SW,
   PGND_FR, GATE_FR, VCAP_FR, OV_FR, DVDT_FR, DVDT_FR_D, FR_GATE, LED3_A. Only NT2 (at U7) is outside; FR_DRV_OUT is the only wire from U7 to R14, and PGND_FR's link runs beside it.
   In the same way every part on a net that lives inside the UV ring stands inside the ring, and no other part stands inside either fence. Add this as a self-check in `placement.py`, computed from `netlist.json`.
2. Inside the zone: R12, R13, C21 at U10's OV pin (C21 within 5 mm), C19 and C20 at U10 (within 5), C33, R40, D18, R41 together near Q6 and Q7's gates, D3 nearer to J3 and F3 if it now can be. TP7 and TP9 reachable.
   Keep the current path's copper (1.5 mm) and its order as in version 2, or better. Run `optimise_fridge()` again with all the parts of the zone in it.
3. The total straight-line wire length and the crossings went up from version 1 to 2 (3269 -> 3582 mm, 335 -> 417). Bring both back to version 1's level or below by moving loose parts outside the fences.
4. PLACEMENT_NOTES.md and the picture up to date. Picture: the red "Arduino Mega" text is half hidden by the board edge; put it where it can be read. No leader line across another button.

Accepted, do not chase: checker 7e (PGND_FR's link is one of the six wires, measured on the routed board) and 9a for D2 and C11 only (they stand at the UV input on purpose).
