Write the independent checker for the MagicMillipod carrier board's KiCad file, revision B.6: a shield on an ELEGOO Mega 2560 R3, 170 parts, two layers. The board does not exist yet. Your checker is written first, from the datasheets and the circuit document, so that a mistake in the board builder's pad maps cannot be copied into its own test.

ROOT = PROJECT

READ FIRST: ROOT/b6/design/STEP2_BRIEF.md. It fixes the board frame, what is decided, the gates G1–G10 and the rules for every helper. Follow it.

INDEPENDENCE RULE: another helper is writing ROOT/b6/kicad/ (footprints and pinmap.json), ROOT/b6/design/parts_mechanical.md and AREA_BUDGET.md right now. **Do not read those files.** Work out pad number → pin function yourself from the datasheets in ROOT/b6/design/sources/ and from KiCad's Arduino_Mega template.

INPUTS (read only):
- ROOT/b6/design/netlist.json and PINKEYS.md: which function goes to which net.
- ROOT/b6/design/decisions.md: sections 3.3, 4.3–4.5, 5, 7, 8, 10 and 13.
- ROOT/b6/design/PINS.md and FACTS.md section 5.
- The precedent: ROOT/tests/kicad/check_board.py, mutants.py and README.md (B.5), and B.5's routed board ROOT/kicad/magicmillipod.kicad_pcb as a file-format example.

DELIVERABLES, all under ROOT/b6/tests/kicad/:
1. **check_board.py**, run with KiCad's own Python on a given .kicad_pcb. It has three levels, chosen by flag:
   - `--unrouted`: parts and pads only;
   - `--power`: adds the power copper gates;
   - `--routed`: everything.

   It checks:
   - **Every pad of every part carries the right net**, by your own pad-function tables with the datasheet file and page named for each: the jacks (centre, sleeve, switch, lugs), DFN FETs, TO-263, SOIC and other ICs, diodes' cathodes, electrolytics' plus, LEDs, the OKI modules, the fuse holder, the DIP switch, the sound board's two rows, and all seven Mega headers.
   - **The Mega headers:** position of every pin within 0.1 mm of the template, its pin name and its net; not mirrored; on the correct side so that they plug down into the Mega.
   - **Mechanical:** the outline; holes H1–H12 (H11 may be dropped; accept it only if the board says so); the sound board's hole rectangle; SMD parts all on the top side; nothing but pins on the bottom; keep-outs over the Mega's ICSP headers; the left edge at Mega x 12.5; the parts that must be near an edge or near each other according to decisions.md.
   - **Gates G1 to G8 measured on the filled copper**, not on names or comments:
     - the narrowest path width along the UV and fridge current paths, on each layer;
     - drain copper area joined to each of Q3, Q4 and Q5, counting only copper solidly connected to the drain pad, with the number of stitching vias;
     - U11's tab copper;
     - PGND_UV and PGND_FR touching GND at exactly one net tie each, at U7's GND pin;
     - the sound board's separate ground return;
     - the smallest gap from UV_SW and FR_SW copper to the sound board, the speaker pair and the SFX nets.
   - **Every net connected** (routed level): a connectivity solve of your own over pads, tracks, vias and filled zones, not only KiCad's report.
   - **Copper widths** against the worst current of each power net in decisions.md, by IPC-2221, as B.5 did.
2. **mutants.py**: at least 40 planted faults at board level, each caught by a named check. Examples: a jack's centre and sleeve swapped; the DFN's gate and source swapped; an IC turned by 180 degrees; an electrolytic reversed; a header mirrored; a header shifted by one pin; a switched sleeve on GND; a second GND–PGND join; a drain area cut to 500 mm2 or joined by thermal spokes; a UV fill necked to 3 mm on one layer; a missing via group; an unconnected net; a part on the wrong side.
3. **A synthetic board builder** for your own tests: a small script that makes a correct .kicad_pcb from your own tables (simple pads and zones are enough), so that the checker and its mutants can run today, before the real board exists. Keep its output in your scratch folder or in tests/kicad/_work/.
4. **README.md**, one page: how to run it, what is covered and what is not.

RULES:
- Write only under ROOT/b6/tests/kicad/.
- Every limit comes from decisions.md, the brief or a datasheet, with the place named in the check's message. Nothing is fitted to a board.
- If a datasheet is missing or unclear about a pad, say so and mark that check INFO; do not guess.
- Make the parts format-tolerant where B.5 and KiCad allow a choice (zone names, footprint names), but strict about positions, nets and copper.
- Keep one full run under about two minutes; split the mutants over processes.

REPORT BACK (under 400 words):
- the checks by level, and the results on your synthetic board;
- the mutant score;
- every pad function you could not confirm from a datasheet;
- anything in decisions.md, PINS.md or netlist.json that looks wrong or too vague to check;
- what the real board's builder must provide for your checker to work (names, layers, fields).
