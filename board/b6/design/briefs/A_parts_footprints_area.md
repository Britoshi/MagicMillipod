Prepare the mechanical data, the KiCad footprints and an area budget for the MagicMillipod carrier board, revision B.6: a shield on an ELEGOO Mega 2560 R3 for an exhibit controller, 170 parts, starting size 150 x 100 mm, two layers. Placement and routing come after you and are built on your numbers, so a wrong hole position here means a scrapped board.

ROOT = PROJECT

READ FIRST: ROOT/b6/design/STEP2_BRIEF.md. It fixes the board frame, what is decided, the gates and the rules for every helper. Follow it.

THEN READ:
- ROOT/b6/design/netlist.json and PINKEYS.md: parts, and pin keys by function.
- ROOT/b6/design/decisions.md: sections 2.2, 3, 4, 5, 7, 8, 10, 15 and 15b (exact part numbers).
- The precedent, read only: ROOT/design/parts_mechanical.md, ROOT/kicad/make_footprints.py, ROOT/kicad/MagicMillipod.pretty/, ROOT/kicad/pinmap.json, ROOT/kicad/README.md.

DELIVERABLES
1. **ROOT/b6/design/parts_mechanical.md**, in B.5's format, covering every part kind on the board: pad or hole positions, drill, body outline, height above the board, and lead length below it.
   - Every number carries its source: datasheet file and page, KiCad footprint name, or URL. Otherwise write NOT CONFIRMED and the safe value taken.
   - Where B.5's file already has a part that is reused (OKI-78SR, resistors, electrolytics, terminals, switches and so on), carry the entry over with its source.
   - Take special care with:
     - **GlobTek JACK-C-PC-10A-RA(R) and JACK-L-PC-10A-RA(R)** (sources/b6ds2/globtek_c.pdf, globtek_l.pdf). Compare the two hole patterns number by number and say whether one footprint fits both. The owner was told it does. Say which terminal is the centre and which the sleeve, and whether there is any extra lug.
     - **PJ-031DH** (b6ds2/pj-031dh.pdf) and **PJ-063AH**: which pin is centre, sleeve and switch, and any lug joined to the sleeve.
     - **NTMFS5C628NL** DFN5 5 x 6 (case 488AA): pins 1–3 source, 4 gate, 5 and the tab drain.
     - **LM74502, UCC27524A, the U4/U6 logic chips, LM2937ES-8.0 (TO-263)**: packages and pin numbers to PINKEYS functions.
     - **Keystone 3557-2** with the ATOF fuse standing in it: total height.
     - **Adafruit 2217**: outline, the two 1x14 rows, the four holes, height when socketed. decisions.md section 7 and FACTS.md section 4 have figures; say what is confirmed.
     - The **Würth standoffs** 970080154 and 970110321: width across flats and across corners.
     - D4 and D8 (SB560), C15–C17, C22, the MF-R parts and the DIP switch.
2. **ROOT/b6/kicad/make_footprints.py and ROOT/b6/kicad/MagicMillipod.pretty/**, plus **ROOT/b6/kicad/pinmap.json** (netlist pin key → KiCad pad number, for every part).
   - Use KiCad's bundled footprints where they match the datasheet, after comparing them with the datasheet's land pattern number by number. Record the comparison and the largest difference.
   - Draw only the rest by hand, from the drawings.
   - NT1 and NT2 need net-tie footprints that KiCad's rule check accepts as deliberate joins, with at least 1 mm of copper.
   - The Mega headers are male headers on the underside. Check each pad's position **and its pin name** against KiCad's Arduino_Mega template.
   - Load every footprint with KiCad's own Python (pcbnew) to prove it parses.
3. **ROOT/b6/design/AREA_BUDGET.md**, with a small script **area_budget.py** beside it. Does everything fit 150 x 100?
   - Count: every courtyard on the top side; the copper areas (645 mm2 of drain copper for each of Q3, Q4 and Q5; 600 mm2 for U11); the sound board's shadow and what may sit under it, given its height; the keep-outs round the header pins; edge clearance; the H1–H4 corners.
   - Check the bottom edge length for five jacks with their plugs side by side, and the top edge for J4, J5, J6 and J8.
   - Through-hole parts over the Mega: list what stands on the Mega under our board (its headers, ICSP pins, reset button, crystal, chips) with heights where known, and where our clipped leads could touch something.
   - Propose a floorplan: zones with coordinates, and the Y_OFF to use. It is a proposal for the placement helper, not a placement.
   - Give a plain verdict: fits with margin, tight, or does not fit, with the fill percentage next to B.5's own.
4. **H11:** settle it as the brief says, with the numbers.

CHECK YOUR OWN WORK: plant at least 8 errors in scratch copies (a mirrored header, pads 1 and 2 swapped on a jack, a 2.50 mm pitch, the DFN gate at the wrong corner and so on) and show that your self-checks catch them.

WRITE ONLY: ROOT/b6/design/parts_mechanical.md, AREA_BUDGET.md, area_budget.py, and ROOT/b6/kicad/. Another helper is writing ROOT/b6/tests/ at the same time, as an independent check of your pad maps; do not read or write its files.

REPORT BACK (under 500 words):
- the fit verdict, with numbers;
- the GlobTek answer;
- the H11 answer;
- every NOT CONFIRMED figure that matters for placement or ordering;
- any mistake you found in decisions.md or netlist.json;
- what you checked and how, and what you did not check.
