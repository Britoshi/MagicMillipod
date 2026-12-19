# Wiring-list checks for the MagicMillipod carrier board, revision B.5

These checks were written from `design/decisions.md` alone, by someone who never
looked at the wiring list. They read `design/netlist.json` and say whether it
matches the design and whether the design, as wired, is electrically safe.

Python 3 standard library only. Nothing to install.

## Run it (two commands, from the project folder)

```sh
python3 -I tests/wiring/test_wiring.py     # the checks
python3 -I tests/wiring/mutants.py         # proof that the checks bite
```

Both read `design/netlist.json`. To check another file, set `NETLIST`:

```sh
NETLIST=/some/other/netlist.json python3 -I tests/wiring/test_wiring.py
```

(The stand-in `sample/netlist.json` is still revision B.4, so it fails the B.5 checks: see "The `sample/` folder" below.)

If the file is missing or is not valid JSON, both stop at once with a
`NETLIST FILE MISSING` / `NOT VALID JSON` message and a non-zero exit status.

## No check is expected to fail

Up to revision B.2 one check, `b43`, failed on purpose: the staff-button plug
(J8 pin 1) had a 1k series resistor and no clamp diode, so a mistaken 12 V
there reached GP15. Revision B.3 gave that plug the visitor button's
protection (R28 2.2k and the BAT85 clamp D6), and `b43` is now an ordinary
check with the same limits as `b42`. `KNOWN_DESIGN_FINDINGS` in
`test_wiring.py` is empty; if a design finding ever has to stand again, that
is where it is declared, and `mutants.py` accepts exactly the checks on that
list and nothing else.

## What `test_wiring.py` checks

| Group | Class names | What it is |
|-------|-------------|------------|
| Self-checks | `S_...` | The value reader ("10k", "330R", "0.1uF", "470 uF 35V"...), this file's own tables, and the wrong-voltage arithmetic on made-up boards. Never reads the netlist. |
| Layer A, tables | `A1_`, `A2_`, `A3_` | decisions.md section 2 repeated part by part and pin by pin: the board name, which parts exist, which must not (R7, R8, R9, anything of the distance sensor), kinds, values, labels, jumper and link defaults, every pin, every net's exact members. |
| Layer B, reasoning | `B1_` to `B9_` | Electrical properties worked out from a graph of the netlist, without looking pins up in the tables: floating gates, level-shifter rules, 3.3 V safety of every Pico pin, button levels, sound-board lines, speaker isolation, reversed-plug searches, power tree, polarity, connector roles, lonely nets. |

Add `-v` to see every check by name. Exit status is 0 only if every check passes.

A check that cannot read a value (for example a capacitor with no voltage
rating in its `value` text) fails and says so. That is a gap in the wiring
list, not necessarily a wrong part.

Where decisions.md does not fix how something is written, the sensible forms
are accepted:

- Wire links: B.5 deleted the ONE SUPPLY link W1 and there must be none. A
  part of kind `link`, `jumper`, `wire_link`, `wirelink` or `wire`, or a
  2-pad jumper whose name starts with W, counts as a wire link, so W1 coming
  back under another spelling is still caught (`b46`).
- F2: a `value` that states the 5 A hold current, or says the hold current is
  still to be decided (TBD, placeholder).
- U2: extra unused trigger pins (T8 and up) are allowed if unconnected.

### Reasoning checks added for revisions B.1 to B.5

| Check | Question it answers |
|-------|---------------------|
| `b15` | Visitor button: pull-up on the cable side, one series resistor, only the capacitor and the clamp on GP14 itself; pressed reads LOW against the Pico's internal pull-up, released reads HIGH even against the reset pull-down. |
| `b40` | The only pin beside each button pin is ground, so a slipped wire can only "press the button". |
| `b41` | Each clamp diode (D5 on GP14, D6 on GP15) has its anode on the Pico pin and its cathode on +3V3, and nothing can lift the pin above +3V3 in normal use, so it never conducts. No diode feeds any Pico pin from a rail. |
| `b42` | 5 V or 12 V on J4 pin 4: GP14 stays under 3.8 V, and the current tipped into +3V3 stays under what the Pico always draws. |
| `b43` | The same for J8 pin 1 and GP15. |
| `b44` | The regulator's EN pin is not pulled low and its PG pin is left open. |
| `b45` | Every LOW on a Pico input survives the leakage budget: (120 uA erratum RP2350-E9 + 3.3 V / 32k internal pull-up + the clamp diode's leakage) x the series resistor stays under 0.8 V with 0.25 V to spare. With R27 or R28 at 2.2k that is 0.535 V against a limit of 0.55 V. SW1 and the DIP switch sit straight on their pins. Only allowed clamp-diode types pass (BAT85). |
| `b49` | Every pull-down on a Pico pin (R14 to R17) is 8.2k or less, keeps the line under 0.8 V against 120 uA (4.7k gives 0.56 V), and loads the pin with under 1 mA when it drives HIGH (4.7k gives 0.70 mA). Only the four level-shifter inputs are pulled down. |
| `b29` | Three electrolytics where the regulator needs them, rated for 24 V, not more capacitance than it will start into. |
| `b30` | B.5: the one 12 V input (J1, with J1B in parallel) goes straight to exactly two fuses, F1 for the board and F2 for the UV light, and nothing else taps it; each fuse leads straight to its own reverse guard's drain; F2 sits on the input itself, not on +12V (there the UV current would run through F1 and Q1). |
| `b46` | B.5: no wire link (W1 is gone) and no second supply input: only 12V IN (J1, J1B) lands on the copper ahead of the reverse guards, and each UV OUT pin is the only connector on its net. |
| `b47` | B.5: the 12 V input feeds the UV light through F2 and Q3 only (take either out and it goes dark), its current does not pass F1 or Q1, and the board still hangs on its own fuse. |
| `b48` | B.5: with the plug reversed, both guards hold: only the input net and the piece between each fuse and its guard follow the input down; no net behind Q1 or Q3 is dragged negative or conducts. |
| `b50` | B.4: the 5 V rail has a plain resistor straight to ground (R29), so that with only the Pico's USB powered, what leaks back through D3 cannot lift the dead rail. Two lines: 1k or less, and 1 mA x the resistance (1% high) at or under 0.5 V. 470 ohm gives 0.47 V. A path through the LED, a diode, a MOSFET, a chip or a module does not count, and neither does a resistor to another rail. |
| `b51` | That same resistor takes under 15 mA from the 5 V rail at 5.2 V, 1% low. 470 ohm takes 11.2 mA. |

The two lines of `b50` do not agree with each other: 1 mA into 1k is 1.0 V, not
0.5 V. The 0.5 V line is the tighter one and allows about 495 ohm, so a part
between 500 ohm and 1k passes the "1k or less" line and fails the other. With
`b51` the window for R29 is about 350 to 495 ohm.

B.5 also changed these checks: `b22` (a reversed plug leaves the UV branch dead,
now that F2 hangs on the 12 V input), `b25` (two guards on the one input, one
feeding the 12 V rail, one feeding UV OUT's centre), `b28` (with F2 out, the UV
nets touch only ground), `b35` (UV OUT, like the speaker pair, carries no ground)
and `b36` (UV OUT: centre from the UV guard's source, sleeve to the switch's
drain and NOT ground, pin 3 the jack's unconnected switch contact).

### What the file prints before the checks

The exceptions it allows on purpose:

- nets allowed to have a single pin: none
- Pico pins that reach an off-board connector with no series resistor: the six spare pins on J9 (not fitted)
- switch inputs with no pull-up resistor on the board (the code must enable the Pico's own): GP6 to GP9 (DIP switch), GP15 (staff button)
- connector pins allowed to be unconnected: J1 pin 3 and J7 pin 3 (the switch contacts of the two barrel jacks)
- connectors that must not carry ground: J10 and J11 (bridged speaker pair), J7 (UV OUT, whose sleeve is the lamp's switched minus)

The figures it uses for the button inputs:

- internal pull-up at its strongest 32k (Pico 2), reset pull-down at its strongest 36k (Pico 2), input leakage 120 uA: decisions.md section 3 and parts_mechanical.md sections 7 and 8
- BAT85 forward drop, at most 0.24 V at 0.1 mA, 0.32 V at 1 mA, 0.40 V at 10 mA, 0.50 V at 30 mA, 0.80 V at 100 mA: the datasheet table in parts_mechanical.md section 6m
- BAT85 leakage allowed for: 20 uA. This is the coordinator's allowance; the datasheet guarantees only 2 uA at 25 V and 25 C
- ASSUMED, given by the coordinator: the Pico always draws at least 15 mA from +3V3
- ASSUMED, from memory: if a Pico pin has a protection diode to +3V3, it drops about 0.6 V (used only to describe a button pin that has lost its clamp diode)

The figures it uses for the 5 V bleeder:

- the dead 5 V rail must stay at or under 0.5 V: decisions.md section 10
- all resistors are 1%: decisions.md section 2
- ASSUMED, given by the coordinator and not read from a datasheet by the author of these checks: up to 1 mA leaks back through D3; the path to ground is 1k or less; the load is under 15 mA at 5.2 V

And the worked figures: what 5 V and 12 V do at each button pin, pass or fail.

## What `mutants.py` does

It loads the wiring list, breaks a copy of it in memory in one deliberate way
(the file is never written), runs every check, and repeats for each fault in
its list: swapped connector pins, a dropped pull-up, a wrong resistor value, a
reversed diode, a bridged MOSFET, an output enable tied high, UV OUT's centre
and sleeve swapped or its sleeve on ground, W1 or a second UV supply input put
back (B.4 had them, B.5 must not), and so on.

It prints one row per fault: how many layer A and layer B checks caught it, and
the verdict. Add `-v` to list every check that fired, with its message.

- The untouched netlist is run first. Checks that already fail there are left
  out of the scoring, so a broken netlist cannot "catch" everything.
- Each fault names the layer that must notice it. It is `MISSED` if that layer
  stays silent, even when the other layer catches it.
- Some faults also name one check that must notice them (the `by` column).
  If that check stays silent the fault is `MISSED`.
- A fault that cannot be applied (the netlist lacks the part or pin) is
  `NOT APPLIED`, which also fails the run.
- At the end it lists any check that no fault set off. Such a check is unproven.

Exit status: 0 = every fault caught and the untouched netlist fails nothing
(or nothing but declared design findings); 1 = a fault was missed or not applied;
2 = every fault caught, but the untouched netlist (or a self-check) fails
something else.

## The `sample/` folder

`sample/netlist.json` is a stand-in wiring list, built by
`sample/make_sample.py`, used only to develop these checks. It is not the real
wiring list and proves nothing about it. No check and no script reads it
(`test_wiring.py`, `mutants.py` and `tests/run_all.sh` all use
`design/netlist.json`); it is only an example of the `NETLIST=` option.

It was left at revision B.4 on purpose (4-way J7, W1, net UV_PSU_RAW) and was
not rebuilt for B.5. Run against it, 17 of the 81 checks in `test_wiring.py`
now fail (unittest reports 24 failures, counting sub-checks; checked
2026-12-16): that is expected, not a fault in the checks.

## One thing the reversed-plug search cannot see on its own

The literal reversed-plug search on the main input (`b21`) treats only diodes,
body diodes, small resistors and the fuses as conductors. In that model nothing
on a correct board joins ground to the +12V rail, so `b21` stays green even if
Q1 is fitted drain-for-source or bridged. Two more checks cover that:
`b23` repeats the search with the loads (electrolytics, regulator, logic chip,
modules, amplifier) conducting backwards, and `b24` asks which nets a reversed
input can drag negative. On the UV branch (B.5: fed from the same input through
F2) the literal search (`b22`) is enough, because Q2's body diode and the
flyback diode D4 already form the path; only Q3 stands in the way.

A plug pushed into the wrong socket (12V IN and UV OUT) is not a wiring-list
question; `tests/sim` (circuit 6) works those cases out.
