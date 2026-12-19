# B.6: Mega 2560 pin, timer and serial-port map (shared by the circuit and the code)

Fixed 2026-12-17 by the main agent. **Only the main agent edits this file.** A helper that needs a change asks for it in its report; it never edits this file itself. Facts behind it: `FACTS.md` §4–5.

Net names in the right-hand column are the names the wiring list (netlist) must use.

## Pins

| Mega pin | Net | Direction | Job | Rule |
|---|---|---|---|---|
| D0, D1 | (Mega's own USB serial) | | code upload and debug log | not used by our board |
| D2 | BTN_IN | in | visitor button | external interrupt INT4 capable; external pull-up, clamped for 5 V |
| D3 | STAFF_BTN | in | staff button (SW1 on board, J8 remote) | INT5 capable; same protection as D2 |
| D6 | UV_PWM | out | UV dimming (Timer4 channel A) | to the UV switch's gate driver; pull-down so the UV is off while the Mega is off or resetting |
| D7 | FRIDGE_PWM | out | fridge LED dimming (Timer4 channel B) | same rule as D6 |
| D13 | (Mega's own "L" LED) | out | set as an output and never blinked, as in B.5 (it would be hidden under the shield anyway) | not wired to our board |
| D18 (TX1) | SFX_RX | out | serial to the sound board's RX | the sound board's RX has its own diode level shifting |
| D19 (RX1) | SFX_TX | in | serial from the sound board's TX (3.3 V) | 0.3 V margin; the circuit step decides whether a 5 V buffer with TTL-level inputs sits in between |
| D22 | RING1_DATA | out | outside LED ring data | series resistor at the source |
| D23 | RING2_DATA | out | inside LED ring data | series resistor at the source |
| D24 | RING3_DATA | out | the light beside the visitor button | series resistor at the source |
| D25 | VOL_UP | in | staff VOL+ button | pull-up to +5V_MEGA; button to GND |
| D26 | VOL_DN | in | staff VOL− button | pull-up to +5V_MEGA; button to GND |
| D27 | SFX_RST | out, **pull low only** | sound board reset | must never put more than 3.6 V on the sound board pin, whatever the code does |
| D28 | SFX_UG | out, **pull low only** | sound board mode pin (low at reset = serial mode) | same rule |
| D29 | SFX_VOLUP | out, **pull low only** | sound board's own Vol+ pin (fallback mode only) | same rule |
| D30 | SFX_VOLDN | out, **pull low only** | sound board's own Vol− pin (fallback mode only) | same rule |
| D31 | SFX_T0 | out, **pull low only** | sound trigger 0 (fallback mode only) | same rule |
| D32 | SFX_T1 | out, **pull low only** | sound trigger 1 (fallback mode only) | same rule |
| D33 | SFX_T2 | out, **pull low only** | sound trigger 2 (fallback mode only) | same rule |
| D35, D36, D37, D38 | DIP1, DIP2, DIP3, DIP4 | in | SW2 positions 1–4 (spare settings) | switch to GND; Mega internal pull-ups |
| A0 (D54) | SFX_ACT | in | sound board ACT (low while playing), through the U6 5 V buffer | analog-capable |
| A1 (D55) | VIN_SENSE | in (analog) | SETUP voltage through 100k/22k: tells the code whether the rings and sound board are powered | added 2026-12-17 (decisions.md §14.4 request 1) |
| D16, D17, D20, D21, D44, D45, A2 | SPARE_* | | to the spare header J9 | added 2026-12-17 (request 5) |
| all other pins | NC | | | D50–D53 (SPI) unused |

**Changes accepted 2026-12-17**, from the circuit step's requests in decisions.md §14.4:
- **Request 3:** the ring data pins D22–D24 go to the U4 buffer (on our +5V). The 330 ohm series resistors sit at the buffer outputs, at the cable's source. The buffer stops a USB-only Mega from back-powering the rings.
- **Request 4:** SFX_TX (D19) and SFX_ACT (A0) reach the Mega through the U6 buffer on +5V_MEGA. Sound-board-side nets carry a `_3V3` suffix (SFX_RST_3V3, SFX_TX_3V3, and so on); the names in this table are the Mega side.
- **Request 6 refused:** an optional UV current sense on A3 is not added.

**Polarity:**
- UV_PWM and FRIDGE_PWM: HIGH means the light is on, LOW or an undriven pin means off. The circuit must keep this; an inverting driver is not allowed.
- The buttons read LOW when pressed.

## Timers

| Timer | Use |
|---|---|
| Timer0 | Arduino millis/micros/delay. Untouched |
| Timer1 | free; reserved as the second dimming timer if UV and fridge must run at different frequencies (would move FRIDGE_PWM to D11, via this file) |
| Timer2 | the 1 ms button tick (CTC: 16 MHz / 64 / 250 = 1 kHz). tone() is not used |
| Timer3 | free (D2/D3 are plain inputs) |
| Timer4 | UV and fridge dimming, one frequency, set by the circuit step's simulation |
| Timer5 | free |

## Serial ports

| Port | Use |
|---|---|
| Serial (D0/D1, USB) | upload and debug log |
| Serial1 (D18/D19) | sound board, 9600 baud |
| Serial2, Serial3 | free |

## Power pins

| Mega pin | Net | Rule |
|---|---|---|
| VIN | VIN_MEGA | our protected SETUP 9 V feed. The Mega has no reverse protection on this pin |
| 5V | +5V_MEGA | the Mega's own 5 V, used on our board only for small loads (pull-ups, clamps, a logic buffer), budget set by the circuit step. **Never joined to our +5V rail.** |
| 3V3 | NC | not used |
| GND (all) | GND | |
| IOREF, RESET, AREF, NC | NC | not used (RESET is left to the Mega's own button) |

Our own regulators make two 5 V rails:
- **+5V** for the LED rings, the button light and the U4 buffer;
- **+5V_SFX** for the sound board's Vin, from a second regulator so LED current never reaches the audio. This is request 2, accepted 2026-12-17.

Neither rail is ever joined to +5V_MEGA.
