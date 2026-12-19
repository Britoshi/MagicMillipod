# B.6 wiring checks

Independent checks of `b6/design/netlist.json`, the MagicMillipod carrier board, revision B.6.

They were written from `b6/design/decisions.md` (revision 3.2) and `b6/design/PINS.md`, without opening `netlist.py` or `netlist.json`. Revision 3.3 was diffed afterwards: it corrects figures only (§17.2, no circuit change), and nothing checked here moved. `PINKEYS.md` was used only for the spelling of part kinds and pin keys. The netlist was loaded for the first time by running the finished checks. Python 3 standard library only.

## Run

From the project folder:

```
python3 -I b6/tests/wiring/test_wiring.py        # exit 0 only if every check passes
python3 -I b6/tests/wiring/test_wiring.py -v     # every check by name
python3 -I b6/tests/wiring/mutants.py            # planted faults; prints "Score: N of M mutants caught."
python3 -I b6/tests/wiring/mutants.py --synthetic   # the same faults on a board built from the tables
NETLIST=/other.json python3 -I b6/tests/wiring/test_wiring.py
```

`mutants.py` exit codes:
- **0:** every fault is caught and the untouched netlist is clean.
- **1:** a fault was missed or could not be applied.
- **2:** every fault is caught, but the untouched netlist fails a check.

Neither script ever writes the netlist.

## What is checked

| Group | Checks | What it does |
|---|---|---|
| S, self-checks | 8 | The value readers. My own tables against a separate hand count of pins per net and parts per kind (170 parts). The Mega map transcribed twice (decisions.md §9.1 and PINS.md) and compared. The cut-off window and inrush arithmetic, which must reproduce decisions.md's own numbers. A board built from the tables, which must pass every A and B check. |
| A, tables | 25 | decisions.md's part tables, part by part and pin by pin:<br>- refs and kinds;<br>- fitted (J9 only not fitted);<br>- resistor values;<br>- capacitor values and voltage ratings;<br>- part numbers and labels;<br>- pin-key sets;<br>- every pin's net;<br>- exact members of every net;<br>- the pin-1 = first-named-net order;<br>- JP1 not closed. |
| B, reasoning | 46 | Follows the copper on a small graph model and works out the numbers from part values. Details below. |

What layer B covers:
- **Input guards, all three (§2.1, §2.2, §4.1, §5.1, §13):**
  - the fuse is in series from the jack centre;
  - the TVS sits on the fused line;
  - the back-to-back pair has joined sources and gates, and blocks both ways when off;
  - the LM74502 pins;
  - the OV window with 1.35 % spread;
  - the dv/dt diode, RG, Cdvdt and bleed;
  - first-plug inrush at 77 µA;
  - the VCAP rule.
- **Output switches (§4.1, §5.1, §5.3):**
  - each light's sleeve goes only to its FET drain and freewheel anode;
  - low side on the light's own return;
  - D4's cathode on J7's centre; D8's cathode upstream of F4;
  - a reversed supply on J12 must pass F4;
  - UV_12V and FR_24V feed only their stated loads.
- **Gate drive (§4.4):**
  - every gate has a pull-down to its own source;
  - U7 is fed and enabled from V8_REG;
  - D6 and D7 each reach the right light through 1k with a 10k pull-down, then OUTx, then 10 Ω.
- **Rails:**
  - VIN_MEGA is fed only through D7;
  - +5V_MEGA never reaches +5V or +5V_SFX;
  - each 5 V rail has its own regulator and loads;
  - every regulator is fed from the SETUP guard;
  - the R42 bleed and the U11 output capacitor;
  - back-feed from the Mega's jack and from USB.
- **Grounds (§3.3):**
  - PGND_UV and PGND_FR meet GND only through NT1 and NT2, at U7's GND;
  - both light loops close without GND.
- **Sound board (§7):**
  - no 5 V source reaches a 3.3 V-side pin;
  - the pull-low lines are 1N4148s;
  - TX and ACT go through U6 on the Mega's 5V;
  - the speaker pair floats.
- **Mega headers:** they match PINS.md, with no shared signal nets and the spares going only to J9.
- **Buttons (§8, §13):**
  - clamp current at most 5 mA with 24 V on the wire;
  - the pin stays at most VCC + 0.4 V;
  - resistor heat;
  - J4's button pin sits beside GND.
- **Other:**
  - rings (§8.1);
  - capacitor polarity and ratings against each rail's worst voltage;
  - a reversed plug on each input;
  - LED currents;
  - no floating IC pins or one-pin nets.

The figures that layer B takes, and the ones I assumed, are printed at the top of every run.

## Result against the current netlist.json (2026-12-17)

- **Checks:** 78 of 79 pass, including all 46 in layer B.
- **The one failure is `a25`:** LED1, LED2, LED3, SW3 and SW4 have no label.
  - decisions.md gives them "5V", "UV PWR", "FRIDGE PWR", "VOL+" and "VOL−".
  - It writes these the same way as the connector names, which the netlist does carry.
  - The netlist has the names only inside each part's `value` text. For the connectors it uses `label`.
  - This is cosmetic; there is no wiring effect.
- **Mutants:** 95 faults, all 95 caught; exit 2 because of `a25`.
- **On the synthetic board:** also 95 of 95, and every check is set off by at least one fault except `a25`, which has no fault of its own (one would be scored missed on the current netlist).

## Not covered

- Copper widths, layout and thermal behaviour.
- Footprints and the mechanical fit of plugs.
- Firmware.
- Anything that needs a time or AC model (ringing, EMI, switching).
- TVS clamping, which is never conducted in the model.
- Things inside parts: U2's grounds being joined inside the board, its RX diode, the Mega's own circuits.
- **JP1 "open by default":** the netlist schema has no field for it, so a closed JP1 is caught only if a `default` field or the value text says so.
- **Open choices,** which are accepted in any allowed form: J2 and J3 (JACK-C or JACK-L), F2 (7.5 A or 10 A), C24 (25 V in §4.4, 50 V in the §15b BOM).
- Jack polarity marked [to check] in decisions.md (J3, J12).
- Pin-1 order on two-pin parts is a convention (PINKEYS.md); only `a24` checks it.
