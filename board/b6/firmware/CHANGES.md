# B.6 firmware: what changed from B.5

B.5 (`firmware_button/MagicMillipod`) ran on a Raspberry Pi Pico. B.6 runs on an
ELEGOO Mega 2560 R3 (ATmega2560, 5 V, 16 MHz, 8 KB RAM), with the pins, timers
and serial port fixed in `b6/design/PINS.md`. The show (states, lengths, UV
schedule under fridge schedule (a), ring lights, staff button) is the same.
Build: `arduino-cli compile --fqbn arduino:avr:mega` in `b6/firmware/MagicMillipod`.

Every pin and setting is in one file: `MagicMillipod/Config.hpp`.

## 1. The port

| Was (Pico, B.5) | Now (Mega, B.6) | Where |
|---|---|---|
| `pico/multicore.h`, repeating timer for the 1 ms button sample | Timer2 CTC at 1 kHz (16 MHz / 64 / 250); the compare-match interrupt samples all four buttons (D2, D3, D25, D26). Timer0 untouched | `Hal.cpp` `TickBegin`, `ButtonManager.hpp` |
| `analogWrite` at `analogWriteFreq(25000)`, range 255 | Timer4 fast PWM mode 14 (TOP = ICR4), prescaler 1. D6 = UV (OCR4A), D7 = fridge LED (OCR4B). One constant `DIM_PWM_HZ` = 25000; `DIM_PWM_TOP` = 16 MHz / 25 kHz − 1 = 639 (640 steps). HIGH = on. Off = the timer lets go of the pin (pin LOW), not OCR = 0, which still gives a one-count spike every period | `Hal.cpp`, `DimmedLight.hpp` (replaces `UVLightController.hpp`) |
| LittleFS file `/visits.txt` | AVR EEPROM with `EEPROM.update`: the visit count (32 records of 5 bytes used in turn, each with a check byte) and the volume (magic, level, check) | `Settings.hpp`, `VisitCounter.hpp` |
| Time as `double` seconds since power-on | Time as `uint32_t` milliseconds from `millis()`, differences by wrap-safe unsigned subtraction (`MsSince`), turned into float seconds only for short differences (`SecondsSince`) | `Time.hpp`, all states |
| GP pin numbers | PINS.md pin numbers, named in `Config.hpp` | all |
| Strings in RAM | `F()` / `PSTR` strings in flash | all |
| `AdafruitAudio.hpp` (trigger pulses on GP2..GP5) | `SoundBoard.hpp/.cpp`: the sound board over Serial1, or by its pins (fallback) | see 2 |

Also fixed on the way: the `StateMachine` constructor's initializer order (`-Wreorder`, inherited from B.5).

The 1 ms tick and the light rings: `NeoPixel::show()` turns interrupts off for about
0.2 ms per ring. A tick that falls due then runs late; several that fall due in one
long hold-off run once (the AVR keeps one flag). The 40-sample debounce counts
samples, so a late tick is one sample and merged ticks are one sample: a press can
take a little longer to count, never less. Staff hold lengths are measured with
`millis()`, so they are unaffected. Test 22 covers this.

## 2. Sound board over serial (Adafruit 2217), `SOUND_MODE = SOUND_SERIAL` (default)

- Every start of the board (`SoundBoard::Restart`, at every entry to Idle and every staff skip, as B.5 reset it):
  UG (D28) pulled LOW, then RST (D27) LOW 10 ms and let go, then the "Adafruit FX Sound Board" line
  is awaited (2 s at most; if it does not come, a line is logged and it carries on), the rest of the
  start-up text is dropped for 0.3 s, and the volume is set to the saved level before any track.
- Volume: the board has no "set" or "read". The level is found by one step DOWN (`-`), read from the
  5-digit answer, then stepped to the wanted level, never above it. Answers must be exactly 5 digits
  and at most 204, else they are ignored. No answer within 100 ms: the volume is set "blind"
  (102 steps down, then up to the level, 10 ms apart), never louder than it was.
- Tracks: `#N` + line end (unpadded, as Adafruit's library sends it), N = 0, 1, 2 for the Introduction, Presentation and ExitRoom, the same
  audio that B.5's T0/T1/T2 pulses played (FACTS: `#N` follows the board's own file listing; bench check).
  If ACT says a track is still playing, `q` (stop) is sent first, because `#N` is not a play-mode command.
- PULL LOW ONLY: RST, UG, VOLUP, VOLDN and T0..T2 are only ever OUTPUT LOW or INPUT with no pull-up,
  all through `SfxLine.hpp` (`PullLow`, `Release`). Nothing writes them HIGH or uses INPUT_PULLUP.
- ACT (A0) is read with `analogRead` (playing below 338 counts = 1.65 V) and logged at power-up.

## 3. Staff volume buttons VOL+ (D25), VOL− (D26)

- Active LOW, internal pull-up, debounced like the other buttons (40 samples of the 1 ms tick).
- One step (2 of 204) per press; held: repeats after 0.5 s, every 0.15 s. Both held: nothing.
- `VOLUME_MAX` = 160 is never exceeded: a step up is refused if either the wanted level or the most
  the board could be at would pass it. A stored level above the cap is cut to the cap. `VOLUME_MIN` = 0.
  `VOLUME_DEFAULT` = 100 when the EEPROM holds no valid record.
- If an answer is ever missed, later answers cannot be told from late ones, so until the next
  restart the code counts every `+` as heard and every `-` as not (found by test 36d: a board that
  answers 150 ms late could otherwise be stepped to 162).
- Saved to EEPROM only once the level has been still for 3 s; restored at every power-up, and set
  again after every board restart (the board forgets it at a reset).
- `VOLUME_WHILE_PLAYING`: (a) `VOLUME_STEP_DIRECT` (default) sends `+`/`-` as they are; (b)
  `VOLUME_PAUSE_STEP_RESUME` pauses (`=`), steps, resumes (`>`), only while a track plays.
  With (a), if the board ignores steps while playing (FACTS lists them as idle-mode commands),
  the step waits 100 ms for an answer that does not come, and the new level is set at the next restart.

## 4. Fridge LED (D7), `FRIDGE_SCHEDULE`

- (a) `FRIDGE_LAST_30S_OF_INTRO` (default): on for the last 30 s of the 52 s Introduction (fade in
  from 22 s over 2 s), faded out over the first 2 s of the Presentation. UV timing unchanged.
- (b) `FRIDGE_FIRST_30S_OF_PRESENTATION`: on for the first 30 s of the Presentation (2 s fades), the UV
  ramp moved 30 s later: up 30 to 40 s, fade from 110 s, off at 120 s, inside the 121 s Presentation.
- Off in Idle and ExitRoom; a staff reset turns UV and fridge LED off before anything else; a staff
  skip goes straight to the next state's schedule (from (a)'s Introduction, the Presentation fades the
  fridge LED out from wherever it was).

### Minimum duty and where the fades start (2026-12-18, from the circuit simulation; decisions.md 6.1, 13, 17.3)

- `DUTY_MIN` = 2 counts (125 ns), both lights: `Hal::DimmerSet`, the only code that lights either
  output (`DimmerBegin` only clears the registers), gives 0 or at least 2 counts, never 1. (There was no minimum in the code before: fades passed through 1.)
  Counts are the length of the pulse; the compare register holds one less, so 2 counts is OCR = 1.
- A fade up jumps from off to the count where that light first shows (`UV_FIRST_LIGHT_COUNTS` = 13,
  `FRIDGE_FIRST_LIGHT_COUNTS` = 2) and rises in a straight line to full in the same time as before; a fade down
  runs to that count, then goes off (`DimmedLight::SetBrightness`). Both counts rest on the simulation's assumed
  lead: **set them on the bench**. `DUTY_MIN` may not be above either (checked at compile time).

## 5. Fallback: `SOUND_MODE = SOUND_PINS`

UG let go (pins mode), tracks by pulling T0..T2 LOW for 125 ms, volume by pulsing VOLUP/VOLDN LOW
(15 ms low, 15 ms gap). At every board start (not only at power-up: a reset loses the board's volume,
FACTS section 4, and the cap must hold after it): 102 pulses down to the floor, then up to the saved level.
**Bench-unknown** (marked in `Config.hpp`): the step of one pulse, the floor, the board's power-up level
and the pulse timing. The cap holds only if one pulse is one step of 2. A restart in this mode blocks
`loop()` for about 5.7 s (the volume pulses), 11.2 s for a skip into Idle.

## 6. DIP switches and ACT

DIP1..DIP4 (D35..D38): INPUT_PULLUP, read once at power-up and logged (`[DIP] 1-4: ON off ...`), no behaviour.

## 7. Behaviour that differs from B.5 (measured with the sound-board model)

- The board restart (at each Idle and each skip) takes about 1.58 s instead of B.5's 1.02 s, because the
  volume is now set after every reset (0.7 s board start-up is the model's figure; the real one is a bench item).
  Ring 3 stays off for that time after each show. A skip into Idle restarts twice, as in B.5: 3.14 s.
- No "no timer" fallback: Timer2 is always free on the Mega.

## Named constants and their defaults (`Config.hpp`)

| Constant | Default | |
|---|---|---|
| `DIM_PWM_HZ` | 25000 | UV and fridge PWM; `DIM_PWM_TOP` = 639 follows |
| `DUTY_MIN` | 2 | counts of 62.5 ns; both lights |
| `UV_FIRST_LIGHT_COUNTS` / `FRIDGE_FIRST_LIGHT_COUNTS` | 13 / 2 | counts; bench |
| `FRIDGE_SCHEDULE` | `FRIDGE_LAST_30S_OF_INTRO` (a) | or `FRIDGE_FIRST_30S_OF_PRESENTATION` (b) |
| `FRIDGE_ON_S` / `FRIDGE_FADE_S` | 30 / 2 | |
| `UV_RAMP_S`, `UV_FADE_AFTER_RAMP_START_S`, `UV_FADE_S` | 10, 80, 10 | as B.5 |
| `SOUND_MODE` | `SOUND_SERIAL` | or `SOUND_PINS` |
| `VOLUME_WHILE_PLAYING` | `VOLUME_STEP_DIRECT` (a) | or `VOLUME_PAUSE_STEP_RESUME` (b) |
| `VOLUME_MAX` / `VOLUME_MIN` / `VOLUME_DEFAULT` | 160 / 0 / 100 | of 204, steps of 2 |
| `VOLUME_SAVE_AFTER_MS` | 3000 | |
| `VOLUME_REPEAT_DELAY_MS` / `VOLUME_REPEAT_EVERY_MS` | 500 / 150 | |
| `TRACK_INTRO` / `TRACK_PRESENTATION` / `TRACK_EXIT` | 0 / 1 / 2 | |
| `SFX_BAUD` | 9600 | |
| `SFX_EOL` | `"\n"` | Adafruit's library sends `"\r\n"`; bench check |
| `SFX_RESET_PULSE_MS` / `SFX_BOOT_TIMEOUT_MS` / `SFX_SETTLE_MS` | 10 / 2000 / 300 | |
| `SFX_REPLY_TIMEOUT_MS` / `SFX_ECHO_TIMEOUT_MS` / `SFX_BLIND_STEP_MS` / `SFX_STOP_TIMEOUT_MS` | 100 / 50 / 10 / 200 | |
| `SFX_ACT_PLAYING_BELOW` | 338 | analogRead counts (1.65 V) |
| `SFX_PINS_BOOT_MS` / `SFX_PINS_TRIGGER_MS` / `SFX_PINS_VOL_PULSE_MS` / `SFX_PINS_VOL_GAP_MS` / `SFX_PINS_PULSES_TO_FLOOR` | 1000 / 125 / 15 / 15 / 102 | pins mode, bench-unknown |
| `EE_VOLUME_ADDR` / `EE_VOLUME_MAGIC` / `EE_VISITS_ADDR` / `EE_VISIT_SLOTS` | 0 / 0xB6 / 16 / 32 | |
| `INTRO_MS` / `PRESENTATION_MS` / `EXIT_MS` / `STAFF_LONG_PRESS_MS` | 52000 / 121000 / 10000 / 1000 | as B.5 |

## Files

New: `Config.hpp`, `Hal.hpp/.cpp`, `SfxLine.hpp`, `Schedule.hpp`, `DimmedLight.hpp`, `Settings.hpp`,
`VolumeKeys.hpp`, `SoundBoard.hpp/.cpp`. Rewritten: `MagicMillipod.ino`, `Time.hpp`, `ButtonManager.hpp`,
`VisitCounter.hpp`, `SwitchController.hpp`, the four states. Edited: `DebouncedButton.hpp`,
`NeoPixelController.hpp`, `State.hpp/.cpp`, `StateMachine.cpp`. Gone: `AdafruitAudio.hpp`,
`UVLightController.hpp` (copies in the Trash, `b6fw_replaced_copies`; the B.5 originals are untouched).
