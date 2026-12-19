# B.6: facts the design rests on (read-only for helpers; only the main agent edits this file)

Written 2026-12-17 from three fact-check reports and the owner's messages. Every line names its source.
- **Not stated:** no source gives it. Do not fill it in with a guess.
- **Derived:** worked out from a schematic or datasheet, not stated in text.

The plan the owner approved is `../../design/B6_PLAN.md`. B.5 (on hold, untouched) is in `../../design/`, `../../tests/`, `../../kicad/`, `../../firmware_button/`.

## 1. The owner's decisions (2026-12-17)

**Supplies:** three, none shared.
- SETUP: an adapter to buy, **9 V 2 A** (my pick in the approved plan).
- UV: the existing Waveform 12 V 10 A supply.
- FRIDGE: the fridge strip's own 24 V 1 A supply.
- Their minus wires join on the board.

**Lights:**
- Inside and outside colour LED rings. The button light (ring 3) is kept: Q2 is unanswered, so this is the default.
- The UV strip, dimmed by the board.
- The **fridge LED**, a third light "controlled with the voltage like the UV" and dimmed by the board.

**Fridge LED timing:** it shows the fridge "how it looks normally for 30 seconds before going into the UV show". Q1 is unanswered, so the default is (a): the last 30 s of the introduction, UV timing unchanged. Option (b) is the first 30 s of the presentation, with the UV 30 s later. Both must stay possible in code from constants.

**Controller:** ELEGOO MEGA2560 R3, the six boards the owner has. Our board plugs on top as a shield. No Pico.

**Audio:**
- The big amplifier is dropped. The sound board is the Adafruit Audio FX + 2x2 W amp, 16 MB (product 2217).
- Requirement: "the speaker can't be too loud so the sound bleeds through".
- **Volume:** two staff buttons, VOL+ and VOL−, under the lid, read by the Mega. The code caps the top level, saves the level and restores it at every power-up.
- **Speaker:** Dayton PC105-8 (8 ohm). 40 W RMS; 86.3 dB at 2.83 V / 1 m (B.5 sources).

**Kept from B.5:**
- visitor button (with the light beside it);
- staff button SW1 and remote staff button J8;
- 4-way DIP switch (spare);
- power LED, test points, spare-pin header.

## 2. UV light and its supply

- **UV supply** (owner's photo of the label): Waveform Lighting AC/DC adapter, MODEL YHY-12010000, P/N DS120120C8-W. Input 100–240 V 2.5 A; **output 12 V 10 A**. Plug size not confirmed (photo requested); probably 5.5 x 2.1 mm.
- **UV strip:** most likely Waveform realUV LED strip, spec sheet PN 7021 Rev 2.0 (04-09-2023). Not confirmed that the installed light is this strip, and its length is unknown.
  - 12 V constant voltage, 400 mA/ft (4.8 W/ft).
  - A full 5 m reel draws **6.0 A / 72 W**. Maximum run 16.4 ft.
  - Cut points every 25 mm.
  - **Female 5.5 x 2.1 mm DC cable (18 AWG) on both ends.** So the board's UV OUT reaches the strip through a plug-to-plug lead.
  - Waveform's matching supply is PN 3091, 12 V 120 W (= 10 A).
- **UV current limit for B.6: 8 A** (approved plan), so the strip's length never matters.

## 3. Fridge LED

- **Strip:** AXMOTUT COB LED strip, 2700K warm white, 3 m, model AM-320-3-2700, 24 V.
  - Owner: "It uses an 8mm wide, 2-pin connector". That is probably the strip's own clip connector (not confirmed).
  - Its current draw is not stated (the listing could not be read). Its supply caps it at 1 A.
- **Fridge supply:** 24 V 1000 mA (owner).
  - Owner: "the 24 v LED seemed to use a smaller dc plug but cannot confirm".
  - Plug size **unknown**: photos of the kit have been requested.
  - Whether the kit has an in-line dimmer or remote is unknown. The plan says any such part is left out and the board drives the strip directly.

### 3b. The fridge LED as installed (owner's video, 2026-12-17, 21.7 s; frames and transcript in `SCRATCH/vid1/`)

Owner, speaking in the video: "So this is where the LEDs start. They go and then they connect right there first. And then they go to this white thing and then they go in the fridge and they connect again right there."

What the frames show:
1. A small black plug-in adapter on a power strip on top of the fridge. It is small, consistent with 24 V 1 A, not the 120 W UV brick. Its label was not readable.
2. A round DC barrel joint (black plug with a ferrite bead) into a white-sleeved socket lead.
3. **A white box labelled "INPUT DC 5-24V" with a QR code**: the kit's own controller (dimmer, remote or app). It sits between the adapter and the strip.
4. A lead from the box into the glass case. Inside, a second round DC barrel joint (white-sleeved plug into a black socket) at the top edge.
5. The strip runs in an aluminium channel along the inside edge of the case.

So both joints are **round DC barrel connectors**. The 8 mm 2-pin clip is at the strip itself, inside the channel. **The plug sizes are still not measurable from the video.** They look like the common 5.5 mm type.

What this means for B.6:
- The board takes the white box's place. The adapter plugs into FRIDGE IN; the lead into the case plugs into FRIDGE OUT. The white box is left out, as the plan says.
- **Swap risk at the strip end:** the UV strip's socket is 5.5 x 2.1 female [§2], and the fridge strip's is probably the same. A fridge lead pushed into the UV strip's socket would put 24 V on the 12 V UV strip. The board cannot prevent that on its own, so the leads must be keyed or labelled.

## 4. Adafruit Audio FX + 2x2 W amp, 16 MB (product 2217)

Sources: learn.adafruit.com/adafruit-audio-fx-sound-board (pages: pinouts, serial-audio-control, triggering-audio, tour, powering-it, faq, downloads), adafruit.com/product/2217, github.com/adafruit/Adafruit-Audio-FX-Sound-Board-PCBs, github.com/adafruit/Adafruit_Soundboard_library, VS1000 and ST TS2012 datasheets.

**Supply**
- Vin is 3–5.5 V DC, polarity protected.
- Derived: Vin feeds the TS2012 amplifier through an MBR120 Schottky diode.

**Logic level: 3.3 V (VS1000 chip). Its pins are NOT 5 V-safe.**
- T00–T10, Vol+, Vol−, UG, RST and ACT go directly to VS1000 pins with 100k pull-ups to 3.3 V.
- The VS1000's absolute maximum is IOVDD + 0.3 V, with IOVDD at most 3.6 V.
- The Mega may only pull them LOW or let go (OUTPUT LOW / INPUT with no pull-up). Never HIGH, never INPUT_PULLUP.
- Adafruit: the trigger pins "are meant to be connected to switches to ground and not voltage levels".
- FAQ: pins #9 and #10 "require more current to trigger".

**Serial pins**
- RX has its own level shifting: a 1N4148 diode plus a 100k pull-up to 3.3 V. Adafruit says 3–5 V logic is fine.
- TX is 3.3 V logic. Adafruit says it "can be read from a 3.3V or 5V logic".
- **Margin:** the ATmega2560 reads HIGH from 0.6 × VCC, which is 3.0 V at 5 V. A 3.3 V high clears that by only about 0.3 V.

**ACT** goes low while a track plays.
- Derived: it is VS1000 GPIO0_12, which also drives the on-board LED through 470 ohm, so its high level is 3.3 V.
- Its voltage is not stated.

**Modes:** "either UART mode or GPIO (button) mode - but not at the same time!"
- The mode is chosen at reset: UG tied to GND gives UART mode.
- In UART mode the trigger pins do nothing, and tracks play only by serial: `#NN\n`, or `P` + 8.3 file name with the dot removed + `\n`.

**UART**
- 9600 baud TTL.
- Volume `+\n` / `-\n`. The board replies with the new level as 5 ASCII characters (two zeros, then three digits) and a newline.
- Range "0 (silent) to 204 (loudest) in 2-increments".
- There is no command to read or set an absolute level.
- The volume commands are listed under idle-mode commands. Whether they work during playback is **not stated**, so this is a bench test.
- Play-mode commands: `=` pause, `>` resume, `q` stop, `t`, `s`.

**Reset (Adafruit's library):** pull RST low for 10 ms, release (INPUT), wait 1 s, expect a line containing "Adafruit FX Sound Board".

**Volume pins (Vol+, Vol−)**
- Pull to ground to step the volume. GPIO mode only.
- Step size and power-up level: **not stated**.
- No readback.
- "The volume is not stored during power cycling or resets".

**Amplifier: TS2012**
- 4 ohm: 2.2 W at 1 % THD, 2.8 W at 10 % THD (Adafruit).
- 8 ohm (TS2012 datasheet, 5 V): 1.35 W at 1 % THD, 1.65 W at 10 % THD per channel.
- The outputs are bridge-tied (BTL): never parallel R and L. One speaker goes on one channel.
- Gain is disputed:
  - The product page says it is set to 6 dB since 2017.
  - The older GitHub files read as 18 dB, or 12 dB by the schematic's table.
  - Check the physical board.
- Current at full volume into 2 x 4 ohm: "as much as 2 Amp spikes", or "assume spikes of 1A". Idle current is not stated; the TS2012 alone draws 5–8 mA.

**Size**
- 2.00 x 0.90 in (50.8 x 22.86 mm), from the fab print and board file. The product page contradicts itself.
- Headers: 2 rows of 14 pins at 0.1 in, rows 0.80 in (20.32 mm) apart.
  - Top row: Vin, Gnd, BUS, PB, TX, RX, UG, Vol+, Vol−, CS, Gnd, R, L, Gnd.
  - Bottom row: Rst, 0–10, Act, Gnd.
- Four 2.5 mm holes on 1.83 x 0.73 in centres (46.48 x 18.54 mm).
- Two 2-pin 3.5 mm terminal blocks at the right end: R+/R− and L−/L+.
- The silkscreen was updated on 2023-08-22; whether anything moved is not stated. **Not pin-compatible with the Audio FX Mini (2341)** that B.5 used.
- Fab print: https://cdn-learn.adafruit.com/assets/assets/000/021/012/original/adafruit_products_sfxampprint.png

## 5. ELEGOO MEGA2560 R3 / Arduino Mega 2560 Rev3

Sources: docs.arduino.cc/hardware/mega-2560, Arduino datasheet A000067 (rev 5), Rev3e schematic A000067-schematics.pdf, older R3 schematic, ST LD1117 datasheet, ATmega2560 datasheet, ArduinoCore-avr (`pins_arduino.h`, `wiring.c`, `Tone.cpp`), Servo `ServoTimers.h`, ELEGOO product page and wiki, KiCad 10 "Arduino Mega Shield" template. Copies are in `SCRATCH/megaresearch/`, with the datasheet drawings at `SCRATCH/p-13.png`, `p-14.png` and `p-07.png`.

**Size:** 101.5 x 53.3 mm (Arduino and ELEGOO).

**Header and hole coordinates:** from KiCad's bundled template `/Applications/KiCad/KiCad.app/Contents/SharedSupport/template/Arduino_Mega/Arduino_Mega.kicad_pcb`. They agree with Arduino's drawing to about 0.3 mm. Origin is the lower-left corner, top view, with USB and the DC jack on the left edge. Units are mm, pin centres.

| Header | Pins | x | y |
|---|---|---|---|
| Top, 10 pins | SCL, SDA, AREF, GND, D13…D8 | 18.80 → 41.66 | 50.80 |
| Top, 8 pins | D7…D0 | 45.72 → 63.50 | 50.80 |
| Top, 8 pins | D14…D21 | 68.58 → 86.36 | 50.80 |
| Bottom, 8 pins | NC, IOREF, RESET, 3V3, 5V, GND, GND, VIN | 27.94 → 45.72 | 2.54 |
| Bottom, 8 pins | A0–A7 | 50.80 → 68.58 | 2.54 |
| Bottom, 8 pins | A8–A15 | 73.66 → 91.44 | 2.54 |
| 2x18 | 5V pair at y 50.80, then D22/D23 … D52/D53, GND pair at y 7.62 | 93.98 (even pins) and 96.52 (odd pins) | 7.62 → 50.80 |

- **Holes:** (13.97, 2.54), (15.24, 50.80), (66.04, 7.62), (66.04, 35.56), (90.17, 50.80), (96.52, 2.54). Ø3 mm on Arduino's drawing, 3.2 mm in the template.
- **Sockets:** USB-B at about x −6…+10, y 32…43.5; DC jack at about x −3…+11, y 3…12 (scaled ±1 mm). Their heights are **not stated**: forums say about 11 mm for USB-B. **Measure the ELEGOO board.**

**VIN**
- Arduino gives 7–12 V. ELEGOO's product page says 7–9 V recommended; the ELEGOO wiki says 7–12 V and "Do NOT exceed 12V on Vin".
- The 5 V regulator is an LD1117 / NCP1117 / SPX1117 type in SOT-223 (Arduino's documents disagree on which). LD1117: absolute maximum input 15 V, 110 °C/W, Tj 125 °C, 800 mA minimum limit.
- Derived: heat is (VIN − 5) × I. At 9 V the limit is about 200 mA on the Mega's 5 V before it overheats at 25 °C ambient. This is an estimate, not a spec.
- **The VIN header pin joins after the DC jack's reverse diode (M7). Feeding the VIN pin has NO reverse protection on the Mega.**

**USB auto-switch** (derived from the Rev3e schematic)
- Comparator LMV358: VIN/2 against 3.3 V, so the switch acts above about 6.6 V on VIN. It turns off P-MOSFET T1, which separates USB 5 V from the board's 5 V.
- It senses the VIN net, so it works when VIN is fed through the header pin.
- USB has a 500 mA polyfuse.
- **Never feed 5 V into the Mega's 5V pin:** with USB plugged in, the two supplies fight through T1.
- ELEGOO does not publish a schematic. "The power source is selected automatically" (ELEGOO). **Measure one.**

**Timers** (`pins_arduino.h`, ATmega2560 datasheet)

| Timer | Pins | Notes |
|---|---|---|
| Timer0 (8-bit) | D13, D4 | millis/micros/delay. Do not touch |
| Timer2 (8-bit) | D10, D9 | tone() |
| Timer1 (16-bit) | D11, D12 | |
| Timer3 (16-bit) | D5, D2, D3 | |
| Timer4 (16-bit) | D6, D7, D8 | |
| Timer5 (16-bit) | D46, D45, D44 | Servo takes Timer5 first |

- One timer gives one frequency on all its pins.
- 16 MHz, prescaler 1, fast PWM with ICR TOP:
  - 25 kHz gives TOP 639 (640 steps);
  - 4 kHz gives TOP 3999;
  - 1 kHz gives TOP 15999.
- `analogWrite()` assumes 0–255, so write the OCRnx registers directly.

**Code:**
- `double` is 4 bytes on AVR, the same as `float` (Arduino reference).
- Adafruit_NeoPixel blocks interrupts while sending data.
- The Mega has native EEPROM.
- Build tools here: `arduino-cli` with core `arduino:avr` 1.8.8 and the Adafruit NeoPixel 1.15.5 library are already installed.

## 6. Power jacks and plugs rated above 5 A

Source: maker datasheets saved in `SCRATCH/dl1/` (pj063ah.pdf, pj063bh.pdf, pj-082bh.pdf, pp3-002a.pdf, pp3-002ah.pdf and others). Stock and prices are from undated search snippets: check them live.

| Part | Plug it takes | Rating | Mounting |
|---|---|---|---|
| Same Sky PJ-063AH | 5.5 x 2.1 (2.0 mm pin) | 8 A / 24 V DC | TH, right angle |
| Same Sky PJ-063BH | 5.5 x 2.5 | 8 A / 24 V DC | TH, right angle |
| Same Sky PJ-082BH | 5.5 x 2.5 only | 10 A / 36 V DC | datasheet says reflow |
| GlobTek JACK-C-PC-10A-RA(R) | 5.5 x 2.1 (Ø2.0 pin) | 10 A / 50 V DC | TH, right angle |
| Kycon KLDHCX-8-0202-A / -B | 2.0 / 2.5 mm pin | 8 A / 24 V | TH, right angle |
| Switchcraft RASPC10 | 2.0 mm pin | 11 A with its own S10 plug only | TH, right angle |

- **GlobTek JACK-C-PC-10A-RA(R):** GlobTek's own test at 10 A and 55 °C, on 2 oz copper, puts the pin at about 116 °C. GlobTek says the board must be rated 130 °C or more.
- **Kycon KLDHCX-8:** Kycon says to use tuning-fork plugs.
- **Look high-current but are not:** Cliff FC68148 "DC10A" is 5 A; GCT DCJ200-10 is 5 A; Würth WR-DC through-hole jacks are 5 A.
- **Plugs:**
  - Same Sky PP3-002AH (5.5 x 2.1): 8 A / 24 V DC.
  - Same Sky PP3-002A: 6 A.
  - The moulded plug on a generic LED-strip supply has no published rating.
  - A plug and jack together are good only for the lower of their two ratings.

## 6b. Added 2026-12-17 from the circuit step (decisions.md §14.6 and §15)

- **Waveform PN 3091 supply sheet** (Rev 2.0, 04-15-2023, https://www.waveformlighting.com/datasheets/CS_3091_UV.pdf):
  - 12.0 V DC ±2 %, 10 A, 120 W;
  - "Overcurrent shutoff: 13.5 A", plus short-circuit protection;
  - 2.1 x 5.5 mm barrel plug, 16 AWG 1200 mm cable;
  - the sheet's 24 V model is YHY-2400500.
  - **NOT CONFIRMED that the owner's supply (YHY-12010000, DS120120C8-W) is PN 3091.** The model naming suggests it. The 13.5 A sizing and the UV OUT keying rest on it, so confirm by a photo of the plug and label.
  - Whether the shutoff latches, hiccups or limits current: not stated.
- **Mean Well GST18A09 (9 V 2 A):** ±5 %, 80 mVp-p ripple, over-voltage clamp 110–140 %, overload 110–150 % (hiccup). Plug code P1J = 5.5 x 2.1 mm. Code for a 2.5 mm plug: not confirmed.
- **Part figures:** LM74502, UCC27524A, CSD18536KCS, Bourns MF-R, ATO 10 A fuse, VS1000 (VOH ≥ 0.7 IOVDD at −1 mA; VIL ≤ 0.3 IOVDD), 1N4148 leakage. As quoted in decisions.md, with the datasheets in `sources/` (b6ds, ds, dl1, megaresearch) and the URLs in decisions.md §15.

## 6c. Added 2026-12-18 from circuit revisions 2 and 3 (copied from decisions.md section 14.6)

- (rev 2) **LM2937ES-8.0 (TI SNVS100F):** the input, dropout, quiescent-current, thermal and output-capacitor figures quoted in section 2.
- (rev 2) **NTMFS5C628NL (onsemi):** the RDS(on), gate-charge, capacitance, threshold, IDSS and thermal figures quoted in section 4.4.
- (rev 2) **Littelfuse ATOF 287 series:** the temperature derating table and the opening-time rows quoted in section 4.3; 7.5 A part 028707.5PXCN, 10.91 mΩ, I²t 60 A²s.
- (rev 2) **Amass XT30PW-F (spec V1.2):** 15 A, 30 A instantaneous, 500 V DC, 0.80 mΩ, −20 to 120 °C, 1000 mating cycles. (Rev 3: no longer used on the board.)
- (rev 2) **Nichicon UHE1H221MPD:** 220 µF 50 V, 1.05 A ripple at 100 kHz, 105 °C 7000 h, 10 x 16 mm.
- (rev 2) **UCC27524A:** VDD start threshold 3.7 V min, 4.2 V typ, 4.65 V max (SOIC, −40 to 140 °C).
- (rev 2) **Same Sky PJ-063AH / PJ-063BH:** rated input voltage 24 V DC (the 8 A rating was already in FACTS).
- (rev 3) **GlobTek JACK-C-PC-10A-RA(R) / JACK-L-PC-10A-RA(R):** for 5.5 x 2.1 / 5.5 x 2.5 plugs (2.0 / 2.5 mm pin); 10 A, 50 V DC, 30 mΩ max, 100 MΩ at 500 V DC, 500 V AC withstand, −25 to 85 °C, 5000 cycles, copper centre pin; two terminals; one shared PCB layout (not the PJ-063's). GlobTek's thermal note: at 10 A in 55 °C air on 22 x 28 mm of 2 oz copper, the centre pin reached 116.4 °C (C) and 132.8 °C (L); GlobTek recommends board material rated at least 130 °C there.
- (rev 3) **Same Sky PJ-031DH:** 1.3 mm pin (3.5 x 1.35 plug), 3.5 A, 24 V DC, 50 mΩ, −25 to 85 °C, through-hole right angle. **PP3-002D:** 3.5 x 1.35 cable plug, 5 A, 24 V DC, 30 mΩ, −25 to 70 °C. **PP3-002BH:** 5.5 x 2.5 cable plug, 8 A, 24 V DC, −25 to 70 °C.
- (rev 3) **No 3.0 mm-pin barrel jack rated 8 A or more was found:** Same Sky PJ-048H (3.0 mm pin, 6.5 mm, 5 A, 24 V DC) and Adam Tech ADC-H-010 (3.0 mm pin, 5 A, 12 V DC) are the nearest.
- (rev 3) **onsemi NTMFS4C08N (same SO-8FL case as the NTMFS5C628NL):** RθJA 49.8 °C/W on a 1 in² 1 oz pad, 164.6 °C/W on the minimum recommended pad; RθJC 4.9 °C/W.
- (rev 3) **NTMFS5C628NL Fig. 13** (single-pulse ZθJC, read): about 0.07 °C/W at 0.1 ms, 0.18 at 0.5 ms, 0.25 at 1 ms, 0.7 at 10 ms, 1.3 from 0.1 s.
- (rev 3) **Panasonic FR (FR-A sheet):** ripple frequency factor for 390–1000 µF: 0.65 at 60 Hz, 0.75 at 120 Hz, 0.90 at 1 kHz, 0.98 at 10 kHz, 1.00 at 100 kHz.
- (rev 3) **Vishay SB560:** IFSM 220 A (8.3 ms); RθJA 25 °C/W and RθJL 8 °C/W with 9.5 mm leads (rev 2 wrote 150 A).
- (rev 3) **Littelfuse ATOF 10 A (0287010.PXCN):** derating 10 A at 20 °C, 8 A at 65 °C, 7 A at 85 °C; cold resistance 7.70 mΩ; I²t 115 A²s.
- (rev 3) **TI LM2940-8.0 (SNVS769J):** input 6–26 V, 60 V for 100 ms, −15 V reverse; dropout 0.2 V max at 100 mA, 1 V at 1 A; ground current up to 60 mA at 1 A, higher in dropout; RθJA 40.9 °C/W (TO-263); output capacitor at least 22 µF with ESR inside TI's curve.
- (rev 3) **LCSC stock (2026-12-17):** LM2937ES-8.0/NOPB TO-263 is now listed (C2870296, 50); every SMD part of the board is in stock (section 15b).

## 7. The show today (B.5 test copy `../../firmware_button/MagicMillipod/`)

- **Introduction:** DURATION 52 s, FADE_DURATION 10 s.
- **Presentation:** DURATION 121 s.
  - The UV ramps 0→1 at UV_RAMP_SPEED 0.1/s (10 s).
  - It holds, then fades from UV_FADE_START 80 s at UV_FADE_SPEED 0.1/s.
- **Exit:** 10 s.
- **Buttons:**
  - The visitor button starts the show while the white "press me" light is on.
  - The staff button: a short press starts the show from idle, or skips a state; holding 1 s or more resets to idle.
  - Both buttons are sampled every 1 ms by a timer.
- **Clock:** time is kept in `double` seconds in `Time.hpp`, which is 32-bit on AVR. That loses precision after weeks of uptime, so B.6 keeps whole milliseconds (uint32_t, wrap-safe subtraction).
- **Sound board:** today's code drives the reset and trigger pins HIGH at start-up (`MagicMillipod.ino`). On a 5 V Mega that would harm the 3.3 V sound board. B.6 must never do it.
