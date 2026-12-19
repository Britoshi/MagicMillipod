# MagicMillipod board B.6: the circuit, for your OK before layout

Step 1 of the plan (the circuit) is finished and tested. Step 2 is the board layout and the case. Nothing is ordered.

## What the board does

- It sits on the ELEGOO Mega as a shield.
- Three supply sockets, never shared:
  - **SETUP 9 V** runs the Mega, the sound, the rings and the buttons;
  - **UV 12 V IN** feeds only the UV light;
  - **FRIDGE 24 V IN** feeds only the fridge light.
- Each input has a fuse, a surge clamp, and reverse and over-voltage protection. A wrong or reversed plug either does nothing or is blocked.
- Two light outputs, both dimmed at 25 kHz, which is silent and flicker-free:
  - **UV OUT 12 V**;
  - **FRIDGE OUT 24 V**: on for the last 30 s of the introduction, then a 2 s fade as the UV starts its 10 s ramp.
- Adafruit 2217 sound board, with VOL+ and VOL− buttons on the board and a volume cap.
- The visitor button, the staff button, and two light rings plus the button light.

## Connectors (what plugs in where)

| Socket | Label | Type | What goes in |
|---|---|---|---|
| J1 | SETUP 9V | round 5.5 x 2.1 | the 9 V 2 A adapter (Mean Well GST18A09) |
| J2 | UV 12V IN | round 5.5, 10 A | the Waveform 12 V UV supply. Pin size 2.0 or 2.5 mm, picked from your photo of its plug |
| J3 | FRIDGE 24V IN | round 5.5, 10 A | the fridge kit's 24 V adapter. Pin size picked from your photo of its plug |
| J7 | UV OUT 12V | round 5.5 x 2.5, 10 A | the UV lead: a 5.5 x 2.5 plug at the board end, a 5.5 x 2.1 plug at the strip end |
| J12 | FRIDGE OUT 24V | small round 3.5 x 1.35 | a bought 3.5 x 1.35 → 5.5 mm plug-to-plug cable to the fridge strip's socket, one per unit (settled) |
| J4 | BUTTON | 4-pin plug-in terminal | the visitor button and its light (same pin order as B.5) |
| J5 | RING 1 OUTSIDE | 3-pin plug-in terminal | outside light ring |
| J6 | RING 2 INSIDE | 3-pin plug-in terminal | inside light ring |
| J8 | STAFF BTN | JST-XH 2-pin | staff button |
| J10 | FROM AMP | 2-pin screw terminal | the sound board's amplifier output |
| J11 | SPEAKER | 2-pin plug-in terminal | the speaker |

The sockets are deliberately different sizes, so that where possible each supply only fits its own socket.

## Defaults I picked (say if you want any changed)

- The button light (ring 3) is kept.
- The 9 V 2 A adapter is used for SETUP.
- The UV fuse is chosen at the bench: 7.5 A if the real UV reel draws 6 A or less, 10 A if it draws more.
- After each show the button light stays dark for about 1.6 s while the sound board restarts (B.5: about 1 s).

## Cost

- **$69.77 per board, $418.59 for 6**, for the parts that go on the board.
- B.5 was $35.41 per board, priced the same way.
- **Not included:**
  - the bare circuit board itself (not priced until layout sets its size);
  - the sound board ($29.95);
  - the speaker ($17.79);
  - the 9 V adapter ($12.80);
  - the UV lead and the fridge cable (a few dollars each);
  - the Megas (you already have them).

## Tests (all pass)

| Test | Result | Planted faults caught |
|---|---|---|
| Independent hand sums, redone from the datasheets | 741 of 741 checks | 13 of 13 |
| Wiring checks, written from the design alone | 79 tests | 95 of 95 |
| Circuit simulation (KiCad's simulator) | 369 pass/fail checks all pass, plus 120 information lines | 18 of 18 |

The simulation covers:
- switch and diode temperatures, and capacitor ripple;
- hum into the speaker;
- voltage spikes, and false trips of the cut-offs;
- the dimmest light steps;
- plug-in surges;
- all 41 wrong-plug cases, run electrically whether or not the plug would physically fit.

**The dimmest setting is confirmed.** Both lights brighten with every step from the lowest setting, and that pulse is identical every cycle.

## Wrong plugs the board cannot fully protect against

Most of these need an adapter, bare wires, or the case to be opened:
- **A 12 V supply plugged backwards into UV OUT** (needs a reversing adapter with a 2.5 mm plug): a diode carries the supply's 13.5 A until the supply shuts itself off.
- **A 24 V supply plugged backwards into UV OUT while the UV supply is also in** (needs a reversing adapter): its effect depends on what the supplies do at their current limit, which isn't stated anywhere.
- **The fridge supply in the Mega's own socket:** it would kill the Mega's regulator. The case covers that socket (you accepted this).
- **The fridge cable's strip end in the UV strip's socket:** 24 V on a 12 V strip, limited by the fridge supply. Labels only (you accepted this).
- **The 24 V adapter plugged straight into the UV strip:** the same 24 V on a 12 V strip, off the board entirely. Labels only (you accepted this).
- **The 24 V adapter in UV OUT while the UV supply is in UV IN** (possible only if the fridge adapter's plug is 5.5 x 2.5; your photo will tell): the board passes every rating. But the UV supply has either 1.5 A pushed back into it or 14–15.5 V held on it, and how a supply reacts to that isn't stated anywhere.

## Checks on the first built unit (bench)

1. **The UV reel's real current** at full brightness. This picks the UV fuse.
2. **First power-up from the 9 V adapter, ten times from cold** (new). The 5 V parts draw a surge of up to 3–5 A for under 1 ms at start-up, and their maker gives no soft-start figure. The simulation comes up, but that depends on its model. This shows whether the real adapter rides through it or cuts out.
3. **Temperatures in the closed case:** the UV switches, the sockets, the 8 V regulator, the fuse.
4. **The Mega's input voltage** with the adapter at its lowest.
5. **A quick unplug and re-plug** on each input.
6. **Sound board:** reset, pull-ups, gain and volume behaviour.
7. **The fridge kit and the UV supply:** plug sizes, polarity, real voltage, and the strip's current at 24 V.
8. **On one ELEGOO Mega:** the header, USB and power-socket positions and heights. Layout is drawn to the standard Arduino Mega outline; this confirms the ELEGOO matches it.

## Still needed from you

Photos of:
- the fridge adapter's plug and its label;
- the Waveform UV supply's plug end.

These pick the pin size in J2 and J3. The two pin sizes share one footprint, so the photos don't hold up layout; they're needed before ordering. The UV strip's length also helps.

## Parts note

The 8 V regulator (TI LM2937ES-8.0) has only 50 in stock at LCSC; 6 are needed. A backup (LM2940S-8.0) is named. It runs hotter: 128 °C, 3 °C over its 125 °C target, in one fault case (a 12 V adapter in the SETUP socket at full load).

## Not done yet

- **Firmware:** set the dimmest step to 2 (confirmed above) and start the UV fade where its light first shows (about step 13). Small changes, done before the boards arrive.

## Next

On your OK: step 2, the board layout and the case.
