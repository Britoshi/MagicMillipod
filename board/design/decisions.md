# MagicMillipod carrier board, revision B.5: design freeze

Written 2026-12-16 (night) while the owner was asleep. This file is the single
sheet every piece of the overnight work is built from: the wiring list, the
tests, the part placement, the case and the button code.

Revision A is the Claude Doc "MagicMillipod carrier board design spec" (rev 56).
Revision B = revision A plus the changes in section 1. Where this file and
revision A disagree, this file wins for the overnight work. Nothing here has
been written back into the spec document.

Revision B.1 (same night) folds in what the first round of checks and the part
drawings turned up. Section 7 lists exactly what moved from B to B.1.

Revision B.5 (2026-12-16, evening) makes one 12V adapter power everything and
turns the UV connector into a plain DC socket, "UV OUT". Section 12 lists what
moved from B.4 to B.5. Older sections keep their history; rows that B.5
replaced are marked "(B.4, replaced in B.5)".

Every choice is marked:
- **OWNER** = the owner said it (their words are in TODO.md).
- **PICK**  = chosen by Claude because someone had to; the owner has not confirmed it.

## 1. What changed from revision A

| # | Change | Mark | Why |
|---|--------|------|-----|
| 1 | The HC-SR04 distance sensor is gone. A visitor push button starts the show. | OWNER | "replacing the sensor ... with just the button" |
| 2 | The three light rings become generic 7-LED WS2812B rings (same type and count as the Adafruit Jewel 7). | OWNER (cheaper LED), PICK (which one) | Same LED type, so the light code does not change |
| 3 | The amplifier sits ON the board: Parts Express 320-699 (TPA3116D2 2x50W with volume knob), bolted to four standoffs. | OWNER (combine the boards, share 12V), PICK (flat on a bigger board) | It is the amp in today's wiring picture, in stock, 5 to 24V, with a published drawing |
| 4 | Board grows from 100 x 100 mm to 150 x 100 mm to carry the amp. | PICK | Adds about $22 to the whole 10-board order |
| 5 | 5V regulator: a 3-pin switching module with the 7805 pin order (first choice Murata OKI-78SR-5/1.5-W36-C, 7 to 36V in, 5V 1.5A). | PICK | About $5 to $7 against $26.95; measured light load is only about 0.22 A |
| 6 | The speaker plugs into the board (J11 SPEAKER) instead of into the amp's own terminals. A short jumper (J10) carries the amp output onto the board. | PICK | With a closed case, staff should never have to open the box to wire anything |
| 7 | Visitor button input on GP14 with its own pull-up, series resistor and capacitor. | PICK | It is on a long cable; the staff button stays on GP15 |
| 8 | Sensor parts R7, R8, R9 are deleted and their numbers retired. GP12 and GP13 go to the spare header. | follows from 1 | |
| 9 | New resistor numbers: R23 (Q1 gate), R24 (Q3 gate), R25 (LED1), R26, R27, C4 (visitor button). | PICK | Revision A did not number the first three |
| 10 | A 3D-printed case holds the board. | OWNER | "casing for it in 3D printing" |

Unchanged from revision A: every Pico pin already in use, the sound board and its
resistors, the level shifter, the UV switch and its protection, the 12V input
protection, the staff button, the DIP switch.

## 2. The circuit, net by net

Net names are in CAPITALS. "NC" means not connected.
All resistors are 1% metal film, 0.25 W (the button-input budgets in section 3 assume 1%).

### 2.1 Power input and rails

| Ref | Part | Connections |
|-----|------|-------------|
| J1  | DC barrel jack 5.5 x 2.1 mm, centre positive, label "12V IN" | centre pin = VIN_RAW, sleeve = GND, switch contact not connected |
| J1B | Screw terminal 2-pin 5.08 mm, in parallel with J1, label "12V IN" | 1 = VIN_RAW, 2 = GND |
| F1  | Resettable PTC fuse, 3 A hold, rated 30V or more | VIN_RAW to VIN_FUSED |
| Q1  | IRF4905 P-MOSFET (reverse-polarity guard) | drain = VIN_FUSED, source = +12V, gate = Q1_GATE |
| R23 | 10k | Q1_GATE to GND |
| D1  | 12V zener, 0.5 W | cathode = +12V, anode = Q1_GATE |
| C1  | 470 uF 35V electrolytic | + = +12V, - = GND |
| J2  | Screw terminal 2-pin 5.08 mm, "AMP PWR" | 1 = +12V, 2 = GND |
| U3  | 5V switching regulator on a row of five holes: PG, EN, VIN, GND, VOUT | VIN = +12V, GND = GND, VOUT = +5V, PG and EN not connected. The row takes the 3-pin Murata OKI-78SR-5/1.5-W36-C in the VIN, GND, VOUT holes, or the 5-pin Pololu D24V22F5 in all five |
| C5  | 22 uF 50V electrolytic, right at U3's input | + = +12V, - = GND |
| C2  | 470 uF 16V general-purpose electrolytic (NOT a low-ESR or polymer type) | + = +5V, - = GND |
| D3  | 1N5819 Schottky | anode = +5V, cathode = VSYS |
| R29 | 470 ohm (bleeder: keeps the 5V rail near 0 V when only the Pico's USB is powering things) | +5V to GND |
| LED1 | green LED | anode = LED1_A, cathode = GND |
| R25 | 1k | +5V to LED1_A |
| TP1..TP4 | test points | TP1 = +12V, TP2 = +5V, TP3 = +3V3, TP4 = GND |

The body diode of Q1 points from drain (input) to source (rail), so a correct
supply turns it on and a reversed supply leaves it off.

### 2.2 Pico (U1, in two 1x20 female headers)

| Pico pin | Net | Goes to |
|----------|-----|---------|
| VSYS (pin 39) | VSYS | D3 cathode |
| 3V3 OUT (pin 36) | +3V3 | pull-ups R1 to R4 and R26, clamp diodes D5 and D6, TP3, J9 |
| all GND pins (3, 8, 13, 18, 23, 28, 38) and AGND (33) | GND | |
| GP2 | T1_PICO | sound trigger 1 |
| GP3 | T2_PICO | sound trigger 2 |
| GP4 | T0_PICO | sound trigger 0 |
| GP5 | RST_PICO | sound board reset |
| GP6, GP7, GP8, GP9 | DIP1, DIP2, DIP3, DIP4 | SW2 |
| GP14 | BTN_IN | visitor button (new) |
| GP15 | STAFF_BTN | SW1 directly; J8 through R28 |
| GP16 | RING3_3V3 | buffer channel 3 (the light by the button) |
| GP17 | UV_3V3 | buffer channel 4 (UV gate) |
| GP18 | RING1_3V3 | buffer channel 1 |
| GP19 | RING2_3V3 | buffer channel 2 |
| GP20 | ACT_PICO | JP2 |
| GP0, GP1, GP12, GP13, GP21, GP22 | SPARE_GP0, SPARE_GP1, SPARE_GP12, SPARE_GP13, SPARE_GP21, SPARE_GP22 | J9 |
| GP10, GP11, GP26, GP27, GP28, RUN, 3V3_EN, ADC_VREF, VBUS | NC | |

### 2.3 Sound board (U2, Adafruit Audio FX Mini 16MB, in female headers)

| Sound board pin | Net |
|-----------------|-----|
| Vin | +5V |
| Gnd (every ground pin; the Mini has four: GND_1 to GND_4) | GND |
| trigger 0 | T0_SFX |
| trigger 1 | T1_SFX |
| trigger 2 | T2_SFX |
| Rst | RST_SFX |
| Act | ACT_SFX |
| L | AUD_L |
| R | AUD_R |
| UG, triggers 3 and up, TX, RX, CS, Bus, anything else | NC |

| Ref | Value | Connections |
|-----|-------|-------------|
| R1  | 10k | T0_PICO to +3V3 |
| R2  | 10k | T1_PICO to +3V3 |
| R3  | 10k | T2_PICO to +3V3 |
| R4  | 10k | RST_PICO to +3V3 |
| R19 | 1k  | T0_PICO to T0_SFX |
| R20 | 1k  | T1_PICO to T1_SFX |
| R21 | 1k  | T2_PICO to T2_SFX |
| R22 | 1k  | RST_PICO to RST_SFX |
| JP2 | 2-pad solder jumper, OPEN by default | ACT_SFX to ACT_PICO |
| R5  | 1k  | AUD_L to AUD_MIX |
| R6  | 1k  | AUD_R to AUD_MIX |
| JP1 | 3-pad solder jumper, default bridged to the MIX side | common = AMP_IN_A, side A = AUD_L, side B = AUD_MIX |
| JP3 | 3-pad solder jumper, default bridged to the MIX side | common = AMP_IN_B, side A = AUD_R, side B = AUD_MIX |
| J3  | JST-XH 3-pin, "AMP IN" | 1 = AMP_IN_A, 2 = GND, 3 = AMP_IN_B |

### 2.4 Amplifier and speaker

The amplifier is a separate ready-made board (Parts Express 320-699) bolted to
the carrier on four standoffs (mounting holes H5 to H8). It connects by three
short jumpers and nothing else:

1. J2 (AMP PWR) to the amp's power terminal (the middle pair of its six screws: PWR+, PWR-).
2. J3 (AMP IN) to the amp's 3-pin line-in connector (L+, G, R+), with the 3-pin cable that comes with the amp.
3. The amp's RIGHT speaker output (the top pair of its six screws: R-, R+) to J10.

| Ref | Part | Connections |
|-----|------|-------------|
| J10 | Screw terminal 2-pin 5.08 mm, "FROM AMP" | 1 = SPK_P, 2 = SPK_N |
| J11 | Pluggable terminal block 2-pin 3.81 mm, "SPEAKER" | 1 = SPK_P, 2 = SPK_N |

SPK_P and SPK_N are a bridged output. NEITHER is ground. They connect to J10
and J11 only and must never touch GND or any other net.

### 2.5 Level shifter (U4, 74AHCT125, DIP-14 in a socket)

| U4 pin | Net |
|--------|-----|
| 14 VCC | +5V |
| 7 GND | GND |
| 1, 4, 10, 13 (the four output enables) | GND |
| 2 (1A) | RING1_3V3 |
| 3 (1Y) | RING1_5V |
| 5 (2A) | RING2_3V3 |
| 6 (2Y) | RING2_5V |
| 9 (3A) | RING3_3V3 |
| 8 (3Y) | RING3_5V |
| 12 (4A) | UV_3V3 |
| 11 (4Y) | UV_5V |

| Ref | Value | Connections |
|-----|-------|-------------|
| R14 | 4.7k | RING1_3V3 to GND |
| R15 | 4.7k | RING2_3V3 to GND |
| R16 | 4.7k | RING3_3V3 to GND |
| R17 | 4.7k | UV_3V3 to GND |
| R10 | 330 ohm | RING1_5V to RING1_DATA |
| R11 | 330 ohm | RING2_5V to RING2_DATA |
| R12 | 330 ohm | RING3_5V to LIGHT_DATA |
| R13 | 100 ohm | UV_5V to UV_GATE |
| C3  | 100 nF 50V ceramic | +5V to GND, at U4 |

### 2.6 UV light switch

| Ref | Part | Connections |
|-----|------|-------------|
| J7  | DC barrel jack 5.5 x 2.5 mm, centre positive (Wurth 694108301002, 5 A, 30 V: the 2.5 mm-pin version of J1's jack, same body and holes), label "UV OUT" (B.5). The 12V adapter's 5.5 x 2.1 mm plug cannot go over its 2.5 mm pin, so the supply cannot be pushed into UV OUT; the light needs a lead with a 5.5 x 2.5 mm plug | centre pin = UV_LIGHT_P, sleeve = UV_LIGHT_N (the switched minus, NOT ground), switch contact not connected |
| F2  | Resettable PTC fuse for the UV branch, rated 30V or more, hold current chosen once the light's current is known (Bourns MF-R500, 5 A hold, as the placeholder: inside a warm case it holds only about 3.9 A, so a 5 A light needs the MF-R700); a wire link gives revision A's behaviour | VIN_RAW to UV_PSU_P (B.5; was UV_PSU_RAW) |
| Q3  | IRF4905 P-MOSFET (reverse guard for the UV branch) | drain = UV_PSU_P, source = UV_LIGHT_P, gate = Q3_GATE |
| R24 | 10k | Q3_GATE to GND |
| D2  | 12V zener, 0.5 W | cathode = UV_LIGHT_P, anode = Q3_GATE |
| Q2  | IRLZ44N N-MOSFET (the switch) | drain = UV_LIGHT_N, source = GND, gate = UV_GATE |
| R18 | 10k | UV_GATE to GND |
| D4  | SB560 Schottky | cathode = UV_LIGHT_P, anode = UV_LIGHT_N |

(B.4, replaced in B.5) J7 was a 4-pin screw terminal "UV LIGHT": 1 = UV_PSU_RAW,
2 = GND (supply minus), 3 = UV_LIGHT_P, 4 = UV_LIGHT_N. W1 was an unfitted wire
link "ONE SUPPLY" from VIN_RAW to UV_PSU_RAW. Both are gone in B.5 and the net
UV_PSU_RAW is merged into VIN_RAW.

The UV light's current never flows through F1, Q1 or the +12V rail. It comes in
through the 12V input (J1 or J1B) and the shared input copper (VIN_RAW), leaves
through its own fuse F2 and its own reverse guard Q3, and returns through Q2 to
ground and out of the input's ground pin. So the 12V input, its copper and its
ground carry board + amplifier + UV light together.

One way to power the UV light (B.5, OWNER: "okay, let's do that design."): one 12V
adapter in 12V IN (J1, or the screw terminal J1B) powers the board, the amplifier
and the UV light. The UV light plugs into UV OUT (J7). There is no UV supply input.
The 12V input feeds the UV light through its own fuse F2 and its own reverse guard
Q3, both ahead of F1 and Q1, so F1 carries only the board and the amplifier. The
adapter and the input connector must be rated for board + amplifier + UV light
together: the limits are worked out in tests/numbers/RESULTS.md section 18 (the
jack J1 is rated 5 A, so on J1 use a 5 A adapter, not a bigger one; above that, or
with a bigger adapter, use J1B: section 12). Brightness is unchanged: Q2 switches
the light's minus at 1 kHz PWM from GP17, 0 to 255 (25 kHz since 2026-12-17: section 12, row 11).

UV OUT is a live 12V socket. Had it been the same size as 12V IN, a plug could go
into the wrong one. What each mis-plug does is simulated in tests/sim (circuit 6)
and summarised in section 12. Q3 and F2 do not protect against it: an adapter in
UV OUT runs the board backwards through Q3 and Q2's body diode, and a reversed
adapter in UV OUT is shorted by D4. Three of the five cases are not harmless, and
all three need the adapter's plug in UV OUT. That is why J7 is the 5.5 x 2.5 mm
jack (section 12, row 2): the adapter's 2.1 mm plug cannot enter it.

(B.4, replaced in B.5) The old text offered two ways: a separate UV supply on J7
pins 1 and 2, or the wire link W1 from the 12V input; "never do both", and never
wire one supply to both J1 and J7 by hand, because with a reversed plug that
shorted the supply through the board's ground. In B.5 there is no second input,
so that hazard cannot arise (a reversed adapter in UV OUT is a different hazard:
section 12, case e).

### 2.7 Buttons, switch, lights and spare header

| Ref | Part | Connections |
|-----|------|-------------|
| J4  | Pluggable terminal block 4-pin 3.81 mm, "BUTTON" | 1 = +5V, 2 = LIGHT_DATA, 3 = GND, 4 = BTN_EXT |
| R26 | 10k | BTN_EXT to +3V3 |
| R27 | 2.2k | BTN_EXT to BTN_IN |
| C4  | 100 nF 50V ceramic | BTN_IN to GND |
| D5  | BAT85 small-signal Schottky (clamp; chosen for its low leakage, NOT a 1N5819) | anode = BTN_IN, cathode = +3V3 |
| J5  | Pluggable terminal block 3-pin 3.81 mm, "RING 1 FRONT" | 1 = +5V, 2 = RING1_DATA, 3 = GND |
| J6  | Pluggable terminal block 3-pin 3.81 mm, "RING 2 BACK" | 1 = +5V, 2 = RING2_DATA, 3 = GND |
| SW1 | 6 mm tactile button (staff) | STAFF_BTN to GND |
| J8  | JST-XH 2-pin, "STAFF BTN" | 1 = STAFF_EXT, 2 = GND |
| R28 | 2.2k | STAFF_EXT to STAFF_BTN |
| D6  | BAT85 small-signal Schottky (clamp, same job as D5) | anode = STAFF_BTN, cathode = +3V3 |
| SW2 | DIP switch, 4 positions | position n: DIPn to GND |
| J9  | Pin header 1x10, not fitted, "SPARE" | 1 = +3V3, 2 = +5V, 3 = GND, 4 = SPARE_GP0, 5 = SPARE_GP1, 6 = SPARE_GP12, 7 = SPARE_GP13, 8 = SPARE_GP21, 9 = SPARE_GP22, 10 = GND |

The visitor button is an ordinary push button wired between J4 pin 4 and J4
pin 3. Pressing it pulls BTN_EXT, and through R27 BTN_IN, low. The small light
next to it is ring 3, wired to J4 pins 1 (5V), 2 (data) and 3 (ground). Ground
sits between the button pin and everything else, so a slipped wire can only
"press the button". D5 keeps GP14 at or below about 3.7 V (the Pico's limit is its 3.3V rail plus 0.5 V = 3.8 V) even if 5V or 12V is
wired to the button pin by mistake.

### 2.8 Mounting holes

| Ref | Purpose |
|-----|---------|
| H1 to H4 | Board to case, M3 (3.2 mm holes), one near each corner |
| H5 to H8 | Amplifier standoffs for M2.5 screws (2.7 mm holes): a 76.2 x 43.94 mm rectangle, from the Parts Express 320-699 drawing. The amp's own holes are drawn as 2.79 mm, so M3 is not confirmed to fit |

## 3. Limits the tests must hold the design to

Figures marked (verified) were read from the maker's datasheet or page earlier
in this session. Figures marked (code) were read from the project's code.

| Item | Limit | Source |
|------|-------|--------|
| Pico GPIO input | absolute maximum = the 3.3V rail + 0.5 V (3.8 V); reads LOW below 0.8 V and HIGH above 2.0 V; internal pull-up 50k to 80k (Pico) or 32k to 86k (Pico 2) | RP2040 and RP2350 datasheets (parts_mechanical.md sections 7 and 8) |
| Pico 2 input leakage (erratum RP2350-E9, chip stepping A2) | an input can source about 120 uA while its voltage is between 0.8 and 2.0 V, so anything that pulls a Pico 2 input LOW must do it through 8.2k or less; here every LOW is made through 4.7k or less (button inputs 2.2k, level-shifter inputs 4.7k) | RP2350 datasheet (parts_mechanical.md section 8); fixed from stepping A3; which stepping a bought Pico 2 carries is not known |
| BAT85 clamp diode | forward drop at most 0.32 V at 1 mA and 0.40 V at 10 mA; reverse leakage at most 2 uA at 25 V and 25 C, about 0.8 uA typical at 3 V and 60 C | Vishay BAT85S datasheet (parts_mechanical.md section 6m) |
| Pico GPIO at reset | input with a weak pull-down: 50k to 80k (Pico), 36k to 113k (Pico 2) | RP2040 and RP2350 datasheets (parts_mechanical.md sections 7 and 8) |
| IRF4905 | VDS -55 V, VGS +/-20 V, 0.02 ohm at -10 V gate, threshold -2 to -4 V, 62 C/W to air | (verified) |
| IRLZ44N | VDS 55 V, VGS +/-16 V, 0.025 ohm at 5 V gate, 0.035 ohm at 4 V, threshold 1 to 2 V | (verified) |
| SB560 | 5 A, 60 V, 0.65 V at 5 A | (verified) |
| 74AHCT125 at 5V | input HIGH from 2.0 V; 8 mA rated output; pin numbers as in section 2.5 | TI datasheet SCLS264R (see parts_mechanical.md) |
| WS2812B data input | HIGH needs 0.7 x its supply, so 3.5 V at 5 V | WS2812B datasheet figure, from memory |
| Sound board | 3 to 5.5 V supply; triggers pulled up by 100k inside, active low, need about 125 ms; reset is a 3.3 V pin with a pull-up | (verified, Adafruit) |
| Amplifier chip TPA3116D2 | 4.5 to 26 V, absolute maximum 30 V | (verified) |
| Amplifier board 320-699 | 5 to 24 V | (verified, Parts Express page) |
| Regulator OKI-78SR-5/1.5 | 7 to 36 V in, 1.5 A out; at most 300 uF of low-ESR capacitance on its output (3300 uF where the capacitor's ESR is 0.01 ohm or more); no reverse-polarity protection of its own; 10 to 22 uF recommended at its input | Murata datasheet, read from a mirror copy (see parts_mechanical.md) |
| Light rings | about 0.22 A worst case with the code's brightness cap of 80; 1.26 A if someone removed the cap | (code) and arithmetic |
| UV output | 25 kHz PWM, up to 100% duty (1 kHz until 2026-12-17; section 12, row 11) | (code) |
| Supply | 12V nominal; the board must survive 24V and a reversed plug on the 12V input (B.4: on both the main and the UV inputs; B.5 has one input only). Plugs put into the wrong socket (12V IN and UV OUT are the same size) are reported, not required, in section 12 | revision A, B.5 |
| Fuse F1 | Bourns MF-R300: 3 A hold at 23 C, 2.31 A at 50 C, 30 V | Bourns datasheet (see parts_mechanical.md) |

## 4. Mechanical concept

This section was the starting brief. What was actually built is in design/placement.json (layout: the amplifier stands on 8 mm M2.5 standoffs, parts up to 5 mm may sit under it, none do) and case/README.md (the case as built). Where they differ, those two files are right.

Board: 150 x 100 mm, 2 layers, 1.6 mm, through-hole parts only.
Coordinates: origin at the top-left corner, x to the right (0 to 150), y down (0 to 100).

| Edge | What sits there |
|------|-----------------|
| West (x = 0) | The Pico's USB port, the sound board's USB port, and the 12V jack J1 |
| South (y = 100) | Every cable to the exhibit: J7 UV OUT (B.4: UV LIGHT), J11 SPEAKER, J4 BUTTON, J5 RING 1, J6 RING 2 |
| East (x = 150) | The amplifier's volume shaft, pointing out through the case wall |
| North (y = 0) | Nothing |

- The amplifier lies flat in the north-east corner, long side along x, its
  volume shaft toward the east wall and its screw terminals toward the middle
  of the board, with J2 and J10 right next to those terminals.
- Nothing taller than 3 mm goes under the amplifier.
- J3 sits near the amplifier's line-in connector; J2 and J3 share one ground point (revision A's amp-ground rule).
- 12V parts (J1, F1, Q1, C1, U3) stay together near the west edge, away from the audio path.
- Board mounting holes about 4 mm in from each corner.

Case: two printed pieces, a tray and a lid.
- Assumed printer: 220 x 220 x 250 mm bed, 0.4 mm nozzle, PLA or PETG, no supports.
- Walls and floor about 2.4 mm. The board sits on four posts and is held by M3 screws.
- A cut-out for every connector on the west and south edges, a hole for the volume shaft, vent slots over the amplifier and regulator, and tabs for screwing the box to a wall.
- Labels pressed into the plastic next to each cut-out, matching the board's labels.

## 5. Button behaviour for the code (PICK, not yet agreed by the owner)

This section was the starting brief. The code as written and tested is described in firmware_button/CHANGES.md and firmware_button/TEST_REPORT.md (buttons read by a 1 ms timer, 40 ms debounce, the button light comes on only when the button is live). Where they differ, those two files are right.

- Waiting: ring 3 (the light by the button) glows white, as the sensor-box light does today.
- A visitor press while waiting starts the show: introduction 52 s, presentation 121 s, exit message 10 s, then back to waiting.
- Visitor presses at any other time do nothing.
- A button held down, or stuck, must not start a second show. A new show needs a release and a new press.
- Staff button on GP15: a short press while waiting starts the show (replaces "calibration"); a short press during the show skips ahead; held 1 second or longer it goes back to waiting.
- Both buttons are debounced.
- The distance sensor code, calibration, and the two sensor-only switch settings are removed. The four DIP switches stay on the board for future use.

## 6. Still open

- Installing KiCad and ngspice needs the owner's yes. Until then there is no routed board file and no circuit simulation, only checked wiring, placement, code and case.
- UV light voltage and current are still unknown; revision A's default is 12V, under 5 A.
- Replacement speaker (the PC105-4 is back-ordered).
- Which Pico goes in the final units.

## 7. What moved from revision B to B.1

| # | Change | Why |
|---|--------|-----|
| 1 | J4 pin order is now +5V, LIGHT_DATA, GND, BTN_EXT (was +5V, GND, BTN_EXT, LIGHT_DATA). | Two reviewers found that a slipped wire could put 5V on the button pin. |
| 2 | Button network: R26 (10k pull-up) now sits on the connector side, R27 is 2.2k (was 1k), and D5 (BAT85) clamps GP14 to the 3.3V rail. D5 must be a low-leakage small-signal Schottky: a power Schottky such as the 1N5819 can leak enough when warm to hold the pin high while the button is pressed. | Survives 5V or 12V wired to the button pin by mistake. |
| 3 | R28 (1k) added between the staff-button plug J8 and GP15. New net STAFF_EXT. | GP15 used to leave the board with no protection. |
| 4 | C2 is 470 uF 16V general-purpose (was 1000 uF 10V). | The cheaper regulator limits the capacitance it will start into. |
| 5 | C5 (22 uF 50V) added at the regulator's input. | Recommended by the regulator's datasheet. |
| 6 | U3 sits on five holes (PG, EN, VIN, GND, VOUT). | One row takes either the Murata or the Pololu regulator; both pin orders were read from the makers' drawings. |
| 7 | F2 added in the UV supply line. New net UV_PSU_RAW on J7 pin 1. (B.4, replaced in B.5: F2 stays, fed from VIN_RAW; UV_PSU_RAW is gone.) | Revision A had no fuse in the UV path. |
| 8 | H5 to H8 are M2.5 holes. | The amp's holes are drawn as 2.79 mm. |
| 9 | J1 and J1B are labelled "12V IN". J7 keeps the label "UV LIGHT"; the words "UV SUPPLY HERE, OR FIT W1 (NOT BOTH)" are printed beside it as extra board text. (B.4, replaced in B.5: J7 is labelled "UV OUT" and the extra text is obsolete.) | The label was missing. |
| 10 | The amp's right speaker output feeds J10. | Fixed so the build notes can name one terminal pair. |

## 8. What moved from B.1 to B.2

| # | Change | Why |
|---|--------|-----|
| 1 | R27 is 2.2k (B.1 said 4.7k). | A Pico 2 (older chip stepping) can leak up to 120 uA out of an input pin. Through 4.7k, with the strongest internal pull-up (32k) and the diode's leakage added, a pressed button could read as high as 1.14 V, over the 0.8 V limit. Through 2.2k it is 0.53 V at worst. |
| 2 | D5 is a BAT85 (B.1 first said 1N5819). | Low leakage. |
| 3 | W1 added: an unfitted wire link from the 12V input to the UV supply input. (B.4, replaced in B.5: W1 deleted, the UV branch is always fed from the 12V input.) | Lets one supply run everything, which the owner asked for, without the reversed-plug short. Owner's call per unit. |
| 4 | C3 and C4 are 100 nF 50V ceramic. | Rating was missing. |

(B.4, replaced in B.5) Known hazard, not fixed by the board: if ONE supply feeds both J1 and J7 and the
main plug is wired backwards, the supply is shorted through the board's ground,
bypassing F1 and Q1. Two separate supplies do not have this problem. The board
text next to J7 reads "UV SUPPLY HERE, OR FIT W1 (NOT BOTH)".
In B.5 J7 has no supply input and W1 is gone, so this hazard and that board text no longer apply.

## 9. What moved from B.2 to B.3 (last change of the night unless a check fails)

| # | Change | Why |
|---|--------|-----|
| 1 | Staff-button plug J8: R28 is 2.2k (was 1k) and D6 (BAT85) clamps GP15 to the 3.3V rail. | The independent check showed a mistaken 12V on that plug would push 8 mA into the Pico pin. Now it is the same protected input as the visitor button. |
| 2 | R14 to R17 are 4.7k (were 10k). | These hold the lights' and the UV switch's control lines LOW while the Pico is not driving them. The Pico 2 chip fault needs 8.2k or less for a LOW to be certain; this matters most for the UV switch. |

## 10. What moved from B.3 to B.4

| # | Change | Why |
|---|--------|-----|
| 1 | R29 (470 ohm) added from the 5V rail to ground. | The voltage and current checks found one case they could not rule out: Pico on USB only, 12V off, a separate UV supply on, and the code asking for UV. Leakage back through D3 could lift the dead 5V rail to about 2 V, enough for the UV switch to turn half on and overheat. With R29 the rail stays under 0.5 V, so the switch stays off. In B.5 that case can no longer happen (the UV light has no supply of its own, so with 12V off it is unpowered); R29 stays, unchanged, and still keeps the dead 5V rail low on USB power. |

## 11. KiCad stage, 2026-12-16 (circuit unchanged, still B.4)

The circuit (parts, values, connections) did not change. These are the physical changes made while turning B.4 into a KiCad board. The details live in kicad/README.md, kicad/route/README.md and kicad/route/SIGNALS.md; where they differ from sections 4 to 6 here, those files are right.

| # | Change | Why |
|---|--------|-----|
| 1 | 23 small parts moved, most by 0.6 to 1.3 mm; JP2 11.4 mm north, SW1 2.6 mm west, TP1 and C5 a few mm. No connector on a board edge moved. design/courtyards.json now holds each real footprint's courtyard and the placement checks forbid overlaps, except J2/J10, declared as one ganged terminal row. | KiCad's real footprints are bigger than the planning outlines; its rule check found 14 courtyard overlaps. |
| 2 | Holes enlarged: screw terminals J1B, J2, J7, J10 1.30 to 1.50 mm; TO-220 Q1 to Q3 1.30 to 1.40 mm; JST XH J3, J8 and pin strip J9 to 1.15 mm; SW2 0.80 to 0.85 mm; J1 slots 0.10 mm longer. | Square and flat leads must clear the hole by their diagonal; the screw terminals had only 0.03 mm to spare. |
| 3 | C5's ground pad joins the ground fill solidly (no thermal spokes). | It is in the regulator's input current loop, and its thermal connection was starved. |
| 4 | Copper: power nets routed first, wide and locked (12 V input as copper areas, UV 2.8 mm, speaker 0.95 mm, 5 V at least 0.65 mm, 12 V 1.4 to 2.0 mm); signals routed by a script (grid maze router) at 0.25 mm, mostly on the top layer so the bottom stays a ground plane; ground stitching vias added. | KiCad has no built-in autorouter; the owner did not answer about downloading Freerouting. |

## 12. What moved from B.4 to B.5

The owner asked how the UV light works, said "I expected the uv light to be just like dc connector not 4 whatever it is",
and, offered one supply for the UV light, the board and everything else, answered: "okay, let's do that design."

So in B.5 one 12V adapter powers the board, the amplifier and the UV light. The UV light plugs into one DC socket on
the board, "UV OUT". There is no UV supply input any more. Brightness is still PWM dimming by Q2 (GP17, 1 kHz, 0 to 255),
with no code change. (Later, on 2026-12-17, the PWM moved to 25 kHz: row 11.)

| # | Change | Mark | Why |
|---|--------|------|-----|
| 1 | W1 deleted. Net UV_PSU_RAW merged into VIN_RAW, so F2 pin 1 is on VIN_RAW. | OWNER | One supply for everything. The UV branch leaves the input before F1 and Q1, so it keeps its own fuse F2 and its own reverse guard Q3: without Q3 a reversed adapter would be shorted through Q2's body diode and D4. F2 sits on VIN_RAW, not on +12V, so the UV current never flows through F1. |
| 2 | J7 is a DC barrel jack 5.5 x 2.5 mm, Wurth 694108301002 (5 A, 30 V DC, 30 mohm max; the 2.5 mm-pin version of J1's 694106301002, identical body and hole pattern, parts_mechanical.md 6a-2), label "UV OUT". Pin 1 (centre) = UV_LIGHT_P, pin 2 (sleeve) = UV_LIGHT_N, pin 3 (switch contact) not connected. First written as the same part as J1 (5.5 x 2.1 mm); changed after the mis-plug simulation below. | OWNER (a DC socket), PICK (the part) | The light plugs in like any 12V DC lamp, on a lead with a 5.5 x 2.5 mm plug. The 12V adapter's 5.5 x 2.1 mm plug has a 2.1 mm hole and cannot go over the 2.5 mm pin, so mis-plugs (a), (b) and (e) below cannot happen. The sleeve is the switched minus, not ground: tied to ground the light would sit across 12V at full brightness and could not be dimmed. |
| 3 | F2, Q3, R24, D2, Q2, R13, R18 and D4 unchanged. R29 unchanged. | PICK | R29 was added in B.4 for a separate UV supply on while 12V is off. In B.5 that cannot happen; R29 stays because it still holds the dead 5V rail low when the Pico runs on USB alone. |
| 4 | Everything else unchanged. | | |

What this costs: the 12V input (J1 or J1B), the adapter and the VIN_RAW copper now carry board + amplifier + UV light
together. The limits are in tests/numbers/RESULTS.md section 18 ("VIN_RAW currents for copper sizing" is the table the
copper is sized from). Plugs in the wrong socket are simulated in tests/sim, circuit 6.

Figures from tests/numbers section 18 (lights capped; UV path limits at 50 C air, Q2 with no heatsink held to 125 C):

| Input | 4 ohm speaker, full power | 8 ohm, full power | 8 ohm, normal volume |
|-------|---------------------------|-------------------|----------------------|
| J1 jack (5 A) | UV light up to 2.82 A (set by J1) | 3.74 A (J1) | 3.85 A (F2 placeholder; J1 alone would allow 4.66 A) |
| J1B screw terminal (17.5 A) | 3.85 A (F2 placeholder) | 3.85 A | 3.85 A |

Above 3.85 A the next limits are Q2 without a heatsink (about 4.5 A) and J7's 5 A. A 5 A light needs J1B, the MF-R700 in
F2 and a heatsink on Q2. The adapter: "12 V, at least 5 A / 60 W" is right for J1 (5 A x 12 V = 60 W), but on J1 it must
be a 5 A adapter, not a bigger one: F1 and F2 together hold 8 A for hours and no fuse protects the 5 A jack itself; a bigger
adapter only with J1B. F2 (MF-R500) is still a sound placeholder: B.5 does not change its current or its voltage.
VIN_RAW copper: the input copper (J1/J1B to the F1/F2 split, and its ground return) 8 A long term, 16 A before a fuse
must open; the F1 branch 3 A (6 A); the UV branch out and back 5 A (10 A).

A plug in the wrong socket (tests/sim circuit 6; 5 A adapter with its own limit assumed at 5.5 to 7.5 A, 50 C air, no
heatsink; Q2's body diode bracketed between the model and a flat 1.3 V):

| Case | Verdict | What happens |
|------|---------|--------------|
| (a) adapter in UV OUT, 12V IN empty | NOT HARMLESS (pessimistic end) | The board powers up backwards (+12V at 11.4 V) through Q3, whose gate sits at board ground, and returns through Q2. It works, so it may go unnoticed. Idle: Q2 59 C. UV off, amplifier at full power (2.19 A): Q2 124 C by the model, 226 C at the pessimistic end, against 175 C. UV on: cool. |
| (b) adapter in UV OUT, light in 12V IN | NOT HARMLESS | The light is on at once (11.1 V) whatever the code does. Q2's body diode: 150 C (model) / 295 C (pessimistic) with a 3 A light and the board idle; 201 C (model) at full power, when F2 carries 4.9 A, over its 3.85 A hold, and may or may not open. |
| (c) light in 12V IN, nothing else | HARMLESS | No source; nothing happens. |
| (d) adapter reversed into 12V IN, light on UV OUT | HARMLESS | Q1 and Q3 both block (12.6 V and 25.2 V reversed); under 1 nA flows; the light sees nothing. |
| (e) adapter reversed into UV OUT | NOT HARMLESS | D4 is forward-biased straight across the adapter with no fuse in the loop: 5.5 A to 7.5 A (D4 139 C to 184 C against 150 C, J7 over its 5 A), 127 A from an adapter with no limit. The rest of the board stays dead. |

The table above is for a UV OUT jack the same size as 12V IN. Fix APPLIED (row 2): (a), (b) and (e) all need the adapter's
plug to fit UV OUT, so UV OUT is the 5.5 x 2.5 mm jack the adapter's 2.1 mm plug cannot enter, with a 2.5 mm plug on the
light; this prevents all three with no circuit change. Not applied, for the record (they were the options had the jack stayed the same as J1): for (e),
a small resettable fuse (about 0.5 A hold) in series with D4, which in normal use carries only microsecond turn-off pulses;
for (a), a heatsink on Q2 (under 44 C/W junction to air in total); (b) needs under 15 C/W for the 5 A light, or F2 to open
first. Stopping the board from running backwards at all would take an ideal-diode controller in place of Q3.

Physical changes on the board for B.5 (the circuit above is unchanged by them; details in kicad/README.md,
kicad/route/README.md and kicad/route/SIGNALS.md):

| # | Change | Mark | Why |
|---|--------|------|-----|
| 5 | W1's two holes, its "ONE SUPPLY" label and the "UV SUPPLY HERE, OR FIT W1 (NOT BOTH)" note are gone. | OWNER | W1 is deleted (row 1). |
| 6 | J7 is the 5.5 x 2.5 mm jack at (69.85, 100.0), plug face flush with the south edge, opening south, footprint BarrelJack_Wuerth_694108301002 (J1's slot pattern under its own name). Silk "UV OUT" east of it and "5.5x2.5" west of it. placement.json case_openings asks for a 12 mm plug opening in the south wall at x 69.85, like J1's (the case itself, case/, was not rebuilt in this step). | PICK | Row 2. The old 4-way MKDS block is gone with its pin-1 triangle, so the J7 silk-to-edge DRC warning is gone too. |
| 7 | F2 moved from (61.60, 86.36), lying east-west, to (57.79, 95.25), turned 90 degrees, VIN_RAW lead (pin 1) at the south. It is the only part that moved. | PICK | F2 pin 1 is now on VIN_RAW: this puts its input lead on the copper strip from J1B along the south edge, 2.3 mm from W1's old input hole, and moves its body out of the new jack's way. Q3 is 0.77 mm away (courtyards). |
| 8 | Input copper (VIN_RAW tracks, class PWR_IN) 4.60 to 5.30 mm; the GND class current 8 A. UV class unchanged at 2.80 mm, now 3 nets (UV_PSU_RAW is gone). | PICK | IPC-2221, 1 oz outer layer, 10 C rise: 8 A needs 5.29 mm (RESULTS.md 18.24); 5 A needs 2.77 mm (18.26, 18.27); 3 A needs 1.37 mm (18.25). |
| 9 | UV loop re-laid: F2 to Q3 on a 2.8 mm track, Q3 to D4 and J7's centre, Q2 to D4 and J7's sleeve, all 2.8 mm on F.Cu; the VIN_RAW strip from J1B now ends at F2 pin 1; the +5V trunk goes round F2's south end. | PICK | The loop is J7 - Q3 - Q2, short and wide (row 6, 7). |
| 10 | Zone-neck gate (kicad/route/route_power.py) re-derived from RESULTS.md section 18: J1-J1B leg and J1B-F2 strip 5 A each (the 8 A splits at the inlet pad), F1-Q1 3 A, UV pad entries 5 A; new: the UV return Q2 source to J1 / J1B ground pin through the two GND pours, 5 A (UV share only; the 8 A total input ground return is not gated, widest single B.Cu corridor 3.21 / 3.86 mm against 5.29 mm: NOT CONFIRMED). The gate now rebuilds a zone fill's holes before shrinking it (KiCad stores fills with zero-width cuts that split the GND pours when shrunk). | PICK | Results in kicad/route/README.md, "Zone necks". |

Code change for B.5 (2026-12-17; no board change):

| # | Change | Mark | Why |
|---|--------|------|-----|
| 11 | UV PWM from 1 kHz to 25 kHz: `analogWriteFreq(25000)` in firmware_button/MagicMillipod/UVLightController.hpp. Range 255 and the brightness maths unchanged (0 / 0.5 / 1 give duty 0 / 127 / 255). Checked in the installed core (arduino-pico 5.6.0): divider 31.375 at the Pico's 200 MHz, 23.5 at the Pico 2's 150 MHz, wrap 254, no rescaling at any clock from 50 to 300 MHz; only GP17 uses analogWrite. | PICK (fix (a) of tests/sim/UV_AUDIO_NOISE.md) | B.5 feeds the light from the amplifier's adapter. At 1 kHz the light's switched current puts a ripple on the shared +12V that the amplifier picks up through its own ground return: a 1 kHz whine of about 43 to 58 dB SPL at 1 m during the two 10 s fades of every show (UV_AUDIO_NOISE.md). At 25 kHz it is above hearing. Costs: (1) Q2 switches 25 times as often: about 100 C at 3.85 A, 50 C air, no heatsink, by the circuit model (84 C at 1 kHz; target 125 C), and 148 C at 5 A (118 C at 1 kHz), so a 5 A light's heatsink matters more. The hand calculation's bound (maximum gate charge) gives 319 C at 3.85 A and cannot clear it: NOT CONFIRMED by hand; measure Q2 on the first unit. (2) C1 ripple current about 1.0 A rms (model and hand agree), 1.5 A at the hand's worst case with the amplifier plugged in, 1.7 to 1.8 A with it unplugged and 1.95 A with a 5 A light (both over), against 1.79 A for the Panasonic FR (a listing figure, conditions not confirmed); only during the fades. The Nichicon UVR1V471MPD that order/parts_to_buy.csv also allows is listed at 650 mA (RS, Future Electronics): too little, so C1 must be the Panasonic FR (order/ not changed here). (3) With an inductive light (5 uH of wiring) D4's average current grows 25 times: up to 1.4 A at 3.85 A and 2.4 A at 5 A (upper bounds, inside its 5 A and 150 C). (4) One duty step is 157 ns, shorter than Q2's edges: duty 1 stays dark and the light starts at duty 2; 9 steps at the bottom and 4 at the top are more than half a step off a straight line. The fade never steps backwards, duty 0 is fully off and 255 fully on. (5) 25 times as many switching edges: more radiated noise at 25 kHz and up, not assessed. (6) A light with its own driver electronics may behave differently at 25 kHz; not known. Figures: tests/numbers section 19, tests/sim 2.05, 2.07 and 2.26 to 2.36, firmware tests 04 and 23. |
