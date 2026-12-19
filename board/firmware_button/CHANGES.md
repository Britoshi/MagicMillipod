# MagicMillipod, button version: what changed and why

Written 2026-12-16 and updated the same day, in this order: FIX 1 (the light and the button
agree), FIX 2 (debounce at any loop speed), then the BUTTON TIMER, which replaces FIX 2's
debounce rule. 2026-12-17: the UV PWM moved from 1 kHz to 25 kHz (section at the end). This is a TEST COPY. The original project was only read, never changed.
The exact line-by-line changes are in `button_version.diff` (made by `make_diff.sh`).

## What the sketch does now

- The exhibit waits in Idle. One press of the visitor button (GP14) starts the show:
  Introduction 52 s, Presentation 121 s, ExitRoom 10 s, then back to Idle.
- **Button timer.** Both buttons are read every millisecond by a timer, not by `loop()`.
  A button changes state only after 40 samples in a row at the new level (about 40 ms).
  So the buttons work the same whatever `loop()` is doing, also while it sits in the 1 s
  sound-board reset.
- **FIX 1.** The white "press me" light (ring 3) is on only while a press is acted on at
  once. It stays off through `setup()` and through the 1 s sound-board reset at the start
  of Idle. A visitor press counts only if it BEGINS while the light is white.
- A visitor press at any other time does nothing.
- A button held down, or stuck, gives one press. A new show needs a release and a new press.
- Staff button (GP15), acts when it is let go: held 1 s or longer, back to Idle from
  anywhere. Shorter during the show, skip to the next part. Shorter in Idle, start the show.
- If the timer cannot be started, the sketch prints one line on Serial and reads the
  buttons once per `loop()` pass instead, with the same rule of 40 samples.
- The distance sensor, the calibration mode and the "visitor left" early exit are gone.
- Lights, sounds, UV ramp and all durations inside the three show states are as before.
- **UV PWM at 25 kHz** (2026-12-17), was 1 kHz: above hearing. Same 0-255 range and brightness maths.

## Files changed

| File | What changed | Why |
|---|---|---|
| `MagicMillipod.ino` | Sensor and calibration lines removed. `Buttons.Begin(14, 15)` in `setup()` starts the button timer. `loop()` only picks up what the timer saw: a visitor press (looked at only while the light is on) calls `StartShow()`; a staff release calls `ResetToIdle()`, `StartShow()` or `AdvanceToNextState()`, by its length and the state. | The new behaviour. |
| `ButtonManager.hpp` (new, button timer) | Owns the two buttons and the 1 ms repeating timer (Pico SDK `add_repeating_timer_us(-1000, ...)`). The timer callback reads the two pins and updates a few small variables, nothing else. `loop()` reads those with interrupts held off for an instant. Falls back to sampling once per pass if no timer is free. | The buttons must not depend on how fast `loop()` runs. |
| `DebouncedButton.hpp` (new; rewritten for the timer) | One button: 40 samples in a row to change state, one "pressed" and one "released" event per real press, and how long it was held. | Both buttons need the same rule. |
| `StateMachine.hpp`, `StateMachine.cpp` | `EnterCalibration()` became `StartShow()`. FIX 1: it starts the show only if `WaitingForPress()` is true (state is Idle AND the light is on). In `AdvanceToNextState()` (staff skip) the old state is now left BEFORE the 1 s sound-board reset, not after. Not touched by the button timer. | The "only when waiting" rule lives in one place. The reorder makes the UV go off the instant staff skip out of Presentation. |
| `StateFactory.hpp` | Calibration state removed. | Calibration is gone. |
| `IdleState.cpp`, `IdleState.hpp` | The "hand closer than 30 cm" check removed. Idle never leaves by itself. FIX 1: `OnStateEnter()` no longer switches ring 3 on. `OnStateUpdate()` does, once the reset is over: it first forgets every earlier press, then switches the light on. The reset and its timing are untouched. | The button starts the show. The light must not say "press me" while a press would not be acted on. |
| `IntroductionState.cpp`, `.hpp` | The "visitor left, go back to Idle" logic removed. | No sensor. |
| `PresentationState.cpp`, `.hpp` | The same "visitor left" logic removed. | No sensor. |
| `ExitRoomState.cpp`, `.hpp` | Now a plain 10 s, then Idle. The repeat of the sound trigger every 10 s removed. | No sensor; the trigger must fire once per show. |
| `Time.hpp` | The running time is now built up from 32-bit differences of `millis()`. | Bug in the original, found by test 11: see below. |
| `UVLightController.hpp` (2026-12-17) | `analogWriteFreq(1000)` became `analogWriteFreq(25000)`, with a comment giving the reason. `analogWriteRange(255)` and `SetBrightness()` unchanged. | Board B.5 feeds the UV light from the amplifier's 12 V adapter; at 1 kHz the switched light current is heard as a whine during the fades (`tests/sim/UV_AUDIO_NOISE.md`). |

## Files removed (not copied into the test copy)

`DistanceSensorManager.hpp`, `DistanceSensorManager.cpp`, `CalibrationState.hpp`,
`CalibrationState.cpp`, `CalibrationData.hpp`. GP12 and GP13 are no longer touched, and
`/calibration.txt` is no longer read or written.

## Files not changed at all

`AdafruitAudio.hpp`, `NeoPixelController.hpp`, `VisitCounter.hpp`
(still mounts the flash file system and keeps the visit count), `SwitchController.hpp`
(the four DIP pins are still set up; nothing reads them now), `State.hpp`, `State.cpp`.

## FIX 1: the light and the button agree

Before: Idle switched ring 3 to white and then did the 1 s sound-board reset, during which
`loop()` could not act on a press. At power-on `setup()` waited 3 more seconds. So the
light said "press me" for 1 s (4 s at power-on) before a tap could start anything.

Now:
- Ring 3 stays off through the reset (and through `setup()`), and turns white when the
  reset is over. Measured in the tests: after a show ring 3 is off for 1.02 s in Idle, then
  white; GP14 is read within 1 ms of it turning white.
- What a visitor sees: the button light comes on about 1 s later than in the original at
  the end of a show, and about 4 s later at power-on. Rings 1 and 2 are as before.
- A 100 ms tap that begins at the instant the light turns white, or any time after, starts
  the show (tests 13b: 0, 1, 50, 500 ms and 23 more delays; at power-on, after a show and
  after every kind of staff press; with `loop()` passes from 0.05 to 100 ms).
- While the light is off, no visitor press starts a show (tests 13c, 13d). This is checked
  in every test as well: a show that starts with ring 3 off fails the test it happens in.

## The button timer (replaces FIX 2's debounce rule)

Why. FIX 2 read each button once per `loop()` pass and accepted "3 reads in a row and
40 ms". With passes of 12 ms or more, steady noise on the visitor line (LOW for 5 ms, every
10 to 16 ms) could land on three reads in a row and start a show. Test 07b failed at 25,
50 and 100 ms. No rule that reads once per pass can fix that.

Now:
- A repeating timer of the Pico SDK calls the sketch every 1 ms (start to start). Each
  call reads GP14 and GP15 once.
- A button changes state at the 40th sample in a row at the new level. 39 samples and then
  one at the old level are nothing. That is the whole rule. The "3 reads and 40 ms, each
  gap counts at most 20 ms" rule is gone.
- The callback sets a "pressed" latch (visitor) and a "released" latch with the hold length
  (staff). `loop()` takes and clears them with interrupts off for an instant. The callback
  does not print, touch LEDs or write flash.
- Hold length = from the press being counted to the release being counted. Both are counted
  40 samples late, so the difference is the real hold to about a millisecond (plus bounce).
  The old 150 ms slack for slow passes is gone.
- At the instant the light turns white the sketch forgets: a visitor press already counted,
  a visitor press still being debounced (it gives no event when it completes), and a staff
  release already counted.
- A timer call that comes less than 0.9 ms after the last counted sample is not counted.
  Reason: while the visit count is written to flash the core holds interrupts off (tens of
  milliseconds for a flash erase), and the SDK then makes all the calls it missed at once.
  Those calls see the pins at ONE instant. Without this rule a short glitch at that instant
  would count as 50 samples. Both facts were read in the installed core (`LittleFS.cpp`,
  and `time.c` of the SDK), not measured on a board. Test 22.
- If `add_repeating_timer_us()` returns false: one line on Serial,
  `[Buttons] No timer free: the buttons are read once per loop() pass instead`, and
  `loop()` samples the buttons itself, at most once per 0.9 ms. Same rule of 40 samples.
  With passes longer than 1 ms a press must then last 40 passes. Test 21.

What changes for visitors and staff:
- A show starts 40 to 45 ms after the press begins, plus one `loop()` pass, at every loop
  speed (FIX 2: up to 296 ms with 100 ms passes).
- A press made while `loop()` is busy is no longer lost. A staff tap made during the 1.2 s
  of a skip is acted on when the skip is done: it skips again. Before, it was not seen.
- When staff send the exhibit back to Idle, ring 3 comes on at the end of the same pass as
  the reset (one pass earlier than with FIX 2). It is still off for the whole reset.

## What became of the three failing tests

07b at 25, 50 and 100 ms passes now. So do 07, 07b and 07c at 1, 5, 25, 30, 50 and 100 ms.
The noise is LOW for 5 ms at a time: 5 samples in a row at most, never 40, at any loop speed.

## Changes that go beyond the brief

1. **`Time.hpp`, the 49.7-day bug.** `millis()` wraps to 0 after 49.7 days of power. The
   original copied it straight into the time every state uses, so that time jumped back
   by 49.7 days. From then on no state would ever end: a show running at that moment
   stays in Introduction for good, and every later show sticks too, until a power cycle.
   Test 11 shows this with the original file (`tests/evidence/`, and mutant f). The fix
   adds up differences, which are correct across the wrap. Before the wrap the numbers
   are the same as before.
2. **Staff skip order** in `StateMachine::AdvanceToNextState()`: leave the state first,
   then reset the sound board. Before, the UV stayed on during the 1 s reset.

## Picks (nobody was awake to ask)

New with the button timer:
- **Late timer calls count as one sample** (the 0.9 ms rule above). Not in the design that
  was asked for; without it the 40-sample rule can be beaten at every show start.
- **A visitor press still being debounced when the light turns white does not count**, the
  same as one already counted. This is stricter than "clear the latch": a press begun up to
  40 ms before the light would otherwise start the show. Test 13d.
- **A staff release is judged at the moment it is counted** (40 ms after letting go). In
  Idle with the light still off it does nothing. With the light on it starts the show.
  Tests 13c, 13e.
- **Each latch holds one event.** Two visitor presses inside one busy pass give one show.
  If staff press twice inside one busy pass, only the second press is acted on.
- **Presses made during a busy pass are acted on when it returns.**
- **A hold of exactly 1.000 s sits on the line** and can go either way by a millisecond.
  The tests use 0.95 s and 0.99 s (short) and 1.01 s and 1.05 s (long).
- In the fallback (no timer) the buttons are sampled once per pass, at most once per 0.9 ms.
- **A FIX 1 detail changed.** FIX 1 made the light wait for the first pass that had read the
  buttons since Idle began. That gate is gone, because the buttons are read all the time
  now. When staff send the exhibit back to Idle, the light comes on at the end of the same
  pass as the reset.

Still standing:
- A press that begins while the light is OFF never counts, even if the button is still held
  when the light comes on. It must be let go and pressed again. Test 13d.
- A tap shorter than 40 ms is ignored.
- The staff button acts when it is LET GO, as in the original, not at the 1 s mark.
- A button already down at power-on is not a press. It must be released and pressed again.
- A staff-started show counts as a visit, the same as a visitor-started one.
- The staff long press in Idle still does what it did (re-enters Idle, resets the sound
  board). The light goes off for that second.
- State lengths are measured the way the code measures them: each state from its own
  start, checked every 250 ms. Measured: changes at 52.0 s, 173.2 s and 183.4 s after the start.

## Known limits

- **A press that is still bouncing when the light comes on can count.** If the first
  contact is inside the press's own bounce time before the light (about 5 ms or less), the
  sketch may take it for a press that begins as the light comes on. Measured in test 13d
  with 5 ms of bounce: 4 of 5 such presses started a show; presses begun 7 ms or more
  before the light never did. Closing this would mean ignoring real presses whenever the
  line is noisy at that instant, so it was left.
- **A visitor press and a short staff press picked up in the same pass in Idle** start the
  show and skip Introduction at once. Unchanged from before.
- **Samples either side of a time with interrupts off count as one run.** A line that reads
  LOW on 40 samples in total, some before the flash write and the rest after it, with no
  HIGH sample between, counts as a press. The old "20 ms per gap" rule covered this; it was
  removed as asked. The flash write happens once per show, in the pass that starts it.
- **The fallback's Serial line will normally not be seen on a real board.** It is printed in
  `setup()`, and the real core drops Serial text while no terminal is connected (read in
  the core's `SerialUSB.cpp`). The fallback itself does not depend on it.
- **The interrupt lock in `loop()` cannot be tested on this computer**: the fake never
  interrupts `loop()` between two statements. See `TEST_REPORT.md`, "Not proven".

## Things found and left as they were

- **Staff skips stop `loop()` for 1.2 s (2.0 s when skipping from ExitRoom to Idle).**
  That is the sound-board reset the original does on every skip. The buttons are still
  sampled during that time now; what was pressed is acted on when the pass returns.
  Visitor-run shows never stop `loop()` for more than 1.02 s.
- **GP2, GP3, GP4, GP5 are driven LOW for an instant at start-up**, each time `pinMode()`
  runs on them (twice for the triggers). This is how the Pico core's `pinMode()` works.
  Unchanged from the original.
- The compiler warning `'StateMachine::factory' will be initialized after ... [-Wreorder]`
  is from the original code and is still there. It is harmless.
- The project README still describes the sensor version. It was not copied or rewritten.

## Building for a real board

Use a Flash Size option that has a file system, as the README says. Compiled here with
`2MB (Sketch: 1MB, FS: 1MB)` for the Pico and `4MB (Sketch: 3MB, FS: 1MB)` for the Pico 2
and Pico 2W. With the default "no FS" the show still runs, but the visit count starts
at 0 at every power-on and is never saved. The timer is part of the Pico SDK that the
board package already contains: nothing extra to install.

## UV PWM at 25 kHz (2026-12-17)

Why. Since board revision B.5 one 12 V adapter feeds the UV light, the board and the amplifier.
Q2 switches the light's current at the PWM rate, and that current's ripple on the shared 12 V
reaches the speaker. At 1 kHz the analysis (`tests/sim/UV_AUDIO_NOISE.md`) says it is clearly
heard as a whine during the two 10 s UV fades of every show. At 25 kHz it is above hearing.

The change: one line in `UVLightController::Begin()`, `analogWriteFreq(1000)` to
`analogWriteFreq(25000)`, plus a three-line comment. The range stays 255 and the brightness
maths stays `duty = (int)(brightness * 255)`, so 0 / 0.5 / 1.0 still give 0 / 127 / 255.

Checked in the installed core (arduino-pico 5.6.0, `cores/rp2040/wiring_analog.cpp`, and the
pico-sdk's `pwm_config_set_clkdiv`), not on a board:
- `analogWriteFreq()` accepts 100 Hz to 10 MHz, `analogWriteRange()` 3 to 65535; 25000 and 255
  are both inside.
- At the first `analogWrite()` the core works out divider = clock / (255 x 25000) and wrap 254.
  At every system clock from 50 to 300 MHz the divider stays between 1 and 256, so the core does
  not rescale the duty. Default Pico (200 MHz): divider 31.375, 24998 Hz. Default Pico 2 and 2W
  (150 MHz): divider 23.5, 25031 Hz. One duty step is 157 ns.
- Duty 0 holds the pin low, so the light is fully off; duty 255 is above the wrap, so it is fully on.
- `analogWriteFreq` sets one frequency for every pin that uses `analogWrite`. In this sketch only
  GP17 (the UV) does. The NeoPixel rings on GP16 (the same PWM slice) are driven by the PIO, not
  the PWM. Nothing else in the sketch, the core's file system or the libraries calls
  `analogWriteFreq` or `analogWriteRange`.

What 25 kHz costs, from the board checks (`tests/numbers` section 19, `tests/sim` 2.26 to 2.36):
- Q2 switches 25 times as often. The circuit model puts its junction at about 100 C with the
  largest light the board allows (3.85 A, 50 C air, no heatsink; 84 C at 1 kHz), under the 125 C
  target. The hand calculation's upper bound cannot show that (it gives 319 C): only the model
  does. Measure Q2 on the first unit.
- C1 carries about 1 A of ripple current (model and hand agree), 1.5 A at the hand's worst case,
  against 1.79 A for the Panasonic FR (a listing figure). The Nichicon UVR that the order list
  also allows is listed at 650 mA: C1 must be the Panasonic FR.
- The bottom and top of the fade are no longer exactly linear: one step (157 ns) is shorter than
  Q2's edges. Duty 1 stays dark and the light starts at duty 2; the last few steps arrive early.
  The light never steps backwards, and the fade still starts from dark and ends at full.

Tests: test 04's frequency check and the new test 23 (see `TEST_REPORT.md`), and mutant (x),
the frequency back at 1000, which both catch. `button_version.diff` was made again with
`make_diff.sh`. The owner's repository is not on this computer, so the original sketch was
rebuilt from the previous `button_version.diff` and the unchanged files; that rebuild gives the
previous diff back byte for byte, and the new diff differs from it only by the
`UVLightController.hpp` hunk.

Not done: nothing ran on a board, so the real PWM frequency was not measured, the light was not
looked at, and the speaker was not listened to.
