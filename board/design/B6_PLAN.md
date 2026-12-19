# MagicMillipod carrier, revision B.6: redesign plan (for checking, nothing built yet)

Written 2026-12-17. Revision B.5 is on hold and not to be ordered; it is saved in `_rollback/`.

B.6 is a new board, not an edit of B.5. None of B.5's test results carry over: every check is redone.

Tags used below: **[decided]** = you decided it; **[my pick]** = I chose it, you can overrule;
**[to check]** = not confirmed yet, and the plan says how it gets confirmed.

---

## Page 1: the spec to sign off

### What plugs into each unit

| Plug in | What it is | Feeds | Buy? |
|---|---|---|---|
| SETUP power | **9 V, 2 A adapter** [my pick] | the Mega, the sound board, the inside and outside LEDs, the buttons | buy 6 (+ spares) |
| UV power | Waveform 12 V 10 A supply (your photo) [decided] | only the UV strip | have |
| FRIDGE power | the fridge strip's own 24 V 1 A supply [decided] | only the fridge LED | have (with the strip) |

- Three supplies, none shared [decided]. Their minus wires join on the board, which the dimming needs.
- **Why 9 V now, not 12 V:** I told you 12 V, at least 3 A earlier, but that was sized for the big amp, which is gone. Nothing on the setup side needs 12 V any more. ELEGOO recommends 7 to 9 V into the Mega and says never more than 12 V. [my pick]

### What each light does

| Light | Type | How the board runs it |
|---|---|---|
| Outside LED | colour LED ring, as today | data from the Mega [decided] |
| Inside LED | colour LED ring, as today | data from the Mega [decided] |
| UV | Waveform 12 V UV strip (most likely; a full 5 m reel draws 6 A) | UV power comes in, the board dims it, UV power goes out [decided] |
| Fridge LED | AXMOTUT 24 V warm-white COB strip, 3 m | fridge power comes in, the board dims it, fridge power goes out [decided] |

- **UV limit: 8 A** [my pick]. That covers a full 5 m reel (6 A) with room to spare, so the strip's length never matters.
- **Correction:** earlier I said the board would carry the UV supply's full 10 A. It can't, honestly: the strongest common power socket for that plug is rated 8 A, and the supply's own plug has no published rating at all.
- **UV lead:** the UV strip ends in a socket (Waveform's spec sheet: a 5.5 x 2.1 mm socket on both ends), as in your old build. So it connects to UV OUT with a short plug-to-plug lead.
  - That lead's plugs must be rated for 8 A too. An 8 A plug exists: Same Sky PP3-002AH, 5.5 x 2.1 mm.
  - The 4 A screw-terminal plug in the B.5 list is not enough for a full reel.
  - The exact UV OUT socket and lead are settled in step 1. [to check]
- **Fridge limit:** its supply's 1 A, plus margin.
- **Fridge LED kit:** if it includes a remote or a small controller box, that is left out. The board drives the strip directly. [my pick]

### The show

- **Fridge LED:** lights the inside of the fridge normally for 30 seconds before the UV show [decided]. When exactly is still open (question Q1).
- **UV:** fades up, holds and fades down as today (10 s up, 10 s down).
- **LED colours, buttons and timings:** everything else stays as today.
  - Introduction 52 s, presentation 121 s, exit 10 s.
  - The visitor button starts the show.
  - The staff button starts, skips, or holds to reset.

### Controller and sound

- **Arduino:** ELEGOO Mega 2560 R3, the six boards you have [decided]. Our board plugs on top of it like a shield, so there is no wiring between them. [my pick]
- **Speaker:** the big amp is gone [decided]. The speaker runs from Adafruit's sound board with the amp built in, the Audio FX + 2x2 W amp, 16 MB (product 2217).
- **Loudness:** that amp's chip is rated 1.35 W into an 8 ohm speaker, plenty for one visitor at the fridge.
  - Flat out, it could still reach about 87 dB at 1 m, and Adafruit's pages disagree on its gain setting.
  - So the **volume cap in the code** is what stops bleed-through, not the amp's size.
- **Volume:** two staff buttons, VOL+ and VOL−, under the lid [decided].
  - They go to the Mega, which sets the sound board's volume over a serial link.
  - That link is the only way the sound board reports its volume back, so only it lets the Mega enforce a top limit and restore the level after every power-up. [my pick]
  - The limit is set once, by ear, at the exhibit.
- **Speaker:** Dayton PC105-8 (8 ohm), as in B.5. It handles 40 W, so it's never at risk.

---

## Page 2: how the board does it (technical)

### Power
- **SETUP 9 V in:**
  - reverse-polarity guard;
  - fuse;
  - our 5 V step-down regulator, which feeds the LEDs and the sound board, its own 5 V rail sized for its 1 A audio peaks;
  - the Mega's VIN pin, so the Mega makes its own 5 V.
- **Mega's VIN pin:** it has no reverse protection of its own, so our guard covers it.
  - With VIN fed, the Mega cuts its USB power off by itself (above about 6.6 V). That makes plugging in USB to load code safe.
  - This is confirmed from Arduino's own Mega 2560 schematic. **[to check]** on the ELEGOO copy, which has no published schematic: measure one.
- **UV 12 V in, 8 A path:**
  - fuse;
  - reverse guard;
  - a cut-off that keeps the UV path off if the voltage is too high (see mis-plugs);
  - low-side switch with heatsink;
  - diode across the strip;
  - UV OUT.
  - Copper sized for 8 A. Candidate socket: Same Sky PJ-063AH (8 A, 24 V, 2.0 mm pin, about $1 to $2, in stock). **[to check]**: the Waveform supply's plug size.
- **FRIDGE 24 V in, 1 A path:** fuse, reverse guard, low-side switch, diode across the strip, FRIDGE OUT. Small parts.
- **Mega's own regulator:** it only powers the Mega. At 9 V in, my estimate from its datasheet is about 200 mA at most before it gets too hot (not a spec). Our regulator carries everything else.
- **[to check] in step 1:**
  - **Switch drive:** the Mega's pin alone can't drive the UV switch hard enough at 8 A (a 5 V pin through 100 ohm would draw about 50 mA, over its 40 mA limit). So a driver chip stays between the Mega and both switches.
  - **What limits the UV current:** a resettable fuse that carries 6 to 8 A won't trip before the 10 A supply's own limit does. So step 1 decides what actually caps it: fuse type, copper sized for the supply's short-circuit current, or both.

### Dimming
- **Pins:** UV and fridge LED share one 16-bit timer on the Mega (pins D6 and D7, timer 4) at one frequency. The Mega's clock (timer 0) is left alone.
- **Frequency:** re-decided from scratch [to check].
  - B.5 used 25 kHz only because the UV shared the big amp's supply. That's gone, but the grounds still join.
  - Lower frequencies (1 to 4 kHz) cut the UV switch's heat a lot at 8 A.
  - The simulation picks the frequency: the UV switch's heat against any sound in the speaker.

### Sound board (Adafruit 2217)
- **Serial (UART) mode** at 9600 baud, on the Mega's second serial port (Serial1). Tracks are started by serial commands, because the trigger pins don't work in that mode.
- **Volume:** 0 to 204, in steps of 2. The board answers each change with the new level.
- **Not 5 V safe:** it runs at 3.3 V.
  - Its serial input has its own level shifting, so the Mega's 5 V serial line is fine.
  - Its RESET pin may only be pulled low by the Mega, never driven high. The code does that.
- **Its 3.3 V outputs (TX, ACT)** sit only about 0.3 V above the level the Mega reads as "high". Adafruit says 5 V boards read them; checked on the bench.
- **The other mode is wired too.** The sound board's mode pin (UG), its volume pins and its trigger pins also go to Mega pins, pulled low only. If the bench test favours the other mode, only the code changes, not the board.
- **[to check] on one bench board:**
  - whether volume changes work while a track is playing (Adafruit lists them as idle-only). If they don't, the Mega pauses the track for a moment, changes the volume and resumes it. Otherwise staff wouldn't hear their own adjustment until the next track.
  - its volume at power-up.

### Mega fit
- **Plugs onto the Mega's pin strips.** Header positions come from Arduino's drawing and KiCad's Mega shield template (they agree to about 0.3 mm).
- **USB socket clearance:** the Mega's USB socket is about 11 mm tall. Our board must clear it, with taller pins or no copper above it. **[to check]**: measure on one ELEGOO board.
- **Size:** likely bigger than the Mega and overhanging it, with the Mega's USB socket reachable through the case for code updates. Final size comes from the layout step.

### Mis-plugs: every one must be harmless
The plugs are fixed by supplies you already own, so the board must cope. The checks cover each of the three supplies pushed into each input and each output, plus each one reversed.

The dangerous case is the 24 V fridge supply in the wrong place:
- in UV IN, it would put 24 V on the 12 V UV strip;
- in SETUP IN, it would put 24 V on the Mega (its regulator's limit is 15 V).

So both inputs get an over-voltage cut-off, unless the plug sizes make the mistake impossible. The SETUP cut-off sits just above 9 V. Then the 12 V UV supply pushed into SETUP simply doesn't power the board, instead of putting 12 V (ELEGOO's stated maximum) on the Mega.

The other wrong places (the 9 V or the 12 V supply in FRIDGE, the 9 V in UV) only dim or don't light the strip. I expect those to be harmless; the checks confirm it.

### Partial power
- **Mega unplugged or off, light supplies on:** both lights stay off (gate pull-downs).
- **USB only:** the show may run but has no 5 V LEDs or sound. Checked, not assumed.

### Code (port from the Pico to the Mega)
- **Mega versions of four parts:** LED driving, the dimming timer, saved settings (the Mega's built-in EEPROM: visits and volume) and the button timer.
- **Clock fix:** on the Mega the show clock loses precision after weeks of running. The code keeps time in whole milliseconds instead.
- **New:**
  - fridge LED control and the 30 s;
  - VOL+ and VOL− with the cap;
  - sound board over serial;
  - the volume restored at power-up.
- **Repository:** the code stays in the test copy here, not your repository, until you say so.

---

## Page 3: how the work runs

Helpers do the work; I check each result before the next step.

| Step | What | Who | Then |
|---|---|---|---|
| 0 | Bench checks with real parts (list below) | you | most can run alongside steps 1 to 2 |
| 1 | Circuit: parts read from datasheets, wiring list, sums (power, heat, fuses), simulation (dimming frequency, switch heat, mis-plugs, partial power, noise into the speaker), wiring tests | one helper | **STOP: I send you the circuit and connector list to approve** |
| 1b | Code port and new features, with tests and builds | one helper, alongside step 1 once the pins are fixed | |
| 2 | Board layout, copper routing, the independent checks, factory files | one helper | |
| 3 | Case for the Mega and board stack (USB opening, new sockets, vents over the UV switch) and the parts list | two helpers in parallel | |
| 4 | Every check run again, then the files sent to you | me | |

This is about as big as the whole board so far (B.4 plus B.5). The stop after step 1 is where you can change course cheaply.

### Bench checks with the real parts (before any board is ordered)

| # | Check | Blocks |
|---|---|---|
| 1 | **The fridge strip kit** (when it arrives; photos are enough): the 24 V adapter's plug and its size if printed, what's in the box, the strip's own connector | the connector list at the step 1 stop |
| 2 | **The Waveform UV supply:** its plug size (probably 5.5 x 2.1 mm; a photo of the plug end is enough) | the connector list at the step 1 stop |
| 3 | **One ELEGOO Mega:** the pin-strip positions and the USB socket height (calipers), and that 9 V on VIN cuts its USB power | step 2 (layout) |
| 4 | **One Adafruit 2217 sound board** (to buy): play the narration through the speaker at the exhibit, set the top volume by ear, test volume changes during playback, and note its power-up volume | the final code only; the board works either way |

---

## Page 4: what I need from you

- **Q1. When does the fridge LED's 30 s happen?**
  - (a) The last 30 s of the introduction. The UV then starts at the presentation as today, and the audio is unchanged.
  - (b) The first 30 s of the presentation. The UV moves 30 s later and still fits in the 121 s.
  - Also: should it fade in and out, or switch on and off?
- **Q2. The button light (ring 3,** which glows beside the visitor button while waiting): keep it or drop it? You said two LEDs, inside and outside.
- **Q3. Setup adapter 9 V, 2 A:** OK?
- **Q4. Approve this plan,** so step 1 (circuit) and step 1b (code) can start. They stop after step 1 for your approval.
  - No download is needed: the Arduino tools for the Mega (Arduino AVR Boards 1.8.8) and the LED library are already installed here.
  - The sound board's serial link is written into our own code, with no extra library.
