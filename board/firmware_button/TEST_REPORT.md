# Button version: test report (with the button timer)

**61 tests: 61 pass, 0 fail.** The three tests that failed before (07b, constant noise on the
visitor line, with `loop()` passes of 25, 50 and 100 ms) pass now. All 22 mutants are
caught. All three boards compile. 2026-12-17: the UV PWM moved from 1 kHz to 25 kHz; test 23
and mutant (x) are new (section "UV PWM at 25 kHz"). **Nothing ran on real hardware:** read "Not proven by
these tests" at the end before trusting this on the exhibit.

**One agreed rule is not fully met.** "A press that began while the light was off needs a
new press" holds for clean presses and for bouncy presses begun 7 ms or more before the
light. A press that is still bouncing when the light comes on (begun 5 ms or less before
it) started a show in 4 of 5 runs. It is measured inside test 13d, which passes; it is
listed here so that the pass does not hide it. See "Known limits".

**Files** in `firmware_button/`: `MagicMillipod/` (the sketch), `CHANGES.md`, `button_version.diff`,
`TEST_REPORT.md`, `tests/` (`run_tests.sh`, `run_mutants.sh`, `mutants/RESULTS.md`,
`last_run_output.txt`), `build/` (the three board builds, their logs, and temporary files).

## What was asked this round

| What was asked | Test | Result |
|---|---|---|
| Both buttons read by a 1 ms timer that does not depend on `loop()` | 14, 20 | PASS. One repeating timer, 1 ms start to start. GP14 and GP15 are each read once per timer call (193,939 reads in 193.9 s) |
| The state changes only after 40 samples in a row at the new level | 07c, and 07c at 6 speeds | PASS. 39 samples LOW and then HIGH: nothing. 40: a press. Shown on both buttons, for the press and for the release. The harness counts the reads itself and confirms each pulse got exactly 39 or 40 |
| The callback only updates small state: no Serial, no LEDs, no flash | every test | PASS. Checked in all 60 tests; mutant (t) shows the check can fail |
| The agreed behaviour is kept | 02, 05, 06, 08, 13b to 13e, 15 | PASS: show from Idle only and only with ring 3 white; a press begun in the dark needs a new press; buttons held at power-on start nothing; a held button gives one show; staff acts on release, 1 s or longer back to Idle, shorter skip or start |
| If the timer cannot be created: sample once per pass, same rule, one line on Serial | 21 | PASS. Exactly one line. Noise ignored, 150 ms press starts the show, 0.95 s short, 1.05 s long, held button one show (passes of 0.25 and 1 ms) |
| The fake clock fires the callback for every millisecond, also inside `delay()` | 20 | PASS. GP14 read 1000 times during a pass stuck for 1 s; GP15 read once per millisecond through the 1 s sound-board reset |
| A press that starts and ends inside one long blocked pass is seen when the pass returns (light on) | 20 | PASS with passes of 0.25, 25 and 100 ms. The show starts in the very next pass. Two presses inside one blocked pass give one show. A staff tap inside the real 1.2 s skip pass (sound-board reset) is seen too |
| 07, 07b, 07c pass with passes of 1, 5, 25, 30, 50, 100 ms | 18 tests | PASS, all 18 |
| Staff holds of 0.95 s and 1.05 s give short and long at every loop speed | 19 at 7 speeds | PASS at 0.25, 1, 5, 25, 30, 50 and 100 ms: 0.95 s and 0.99 s short, 1.01 s and 1.05 s long, clean and with 5 ms of bounce, 20 rounds per speed |
| Four new mutants, each caught | o, p, q, r | All four caught (table below) |

One test was added that was not asked for: 22. While the visit count is saved to flash the
real core holds interrupts off, and the SDK then makes all the missed timer calls at once.
The test holds interrupts off for 50 ms with the staff line LOW at the end: the 50 late
calls count as one sample, and no press is seen.

How fast a press works now (test 19, ten visitor presses per speed): the show starts at
most 45, 44, 49, 64, 71, 88 and 135 ms after the press begins, with passes of 0.25, 1, 5,
25, 30, 50 and 100 ms. That is 40 samples, up to 5 ms of bounce and one pass.

## UV PWM at 25 kHz (2026-12-17)

| What was asked | Test | Result |
|---|---|---|
| UV PWM at 25 kHz, with the reason in a comment; range 0-255 and brightness maths kept | (code) | `analogWriteFreq(1000)` became `analogWriteFreq(25000)` in `UVLightController.hpp`, with a three-line comment. Nothing else in the sketch changed |
| `analogWriteFreq(25000)` with range 255 accepted on RP2040 and RP2350 | 23 | PASS, by a copy of the installed core's set-up (arduino-pico 5.6.0, `wiring_analog.cpp`; divider in 8.4 fixed point, rounded to nearest as the pico-sdk does by default). At every system clock from 50 to 300 MHz: divider 1 to 256, no rescaling, wrap 254, 24978 to 25098 Hz. Default Pico (200 MHz) 24998 Hz, Pico 2 / 2W (150 MHz) 25031 Hz. Duty 0 always low, 255 always high |
| Nothing else uses `analogWriteFreq` (it sets every PWM pin) | 23, and read | PASS. Called once, in `setup()`; GP17 is the only pin written with `analogWrite`. By reading: the NeoPixels on GP16 use the PIO, and the core and libraries make no such call |
| The fake records the frequency and range | 23 | PASS. Kept at every `analogWrite`, with call counts |
| UV PWM at least 20 kHz and at most 40 kHz, range 255 | 04, 23 | PASS |
| Brightness 0 / 0.5 / 1.0 still give duty 0 / 127 / 255 | 23 | PASS, during a real Presentation, at 25000 Hz |
| A mutant with the frequency back at 1000 is caught | (x) | Caught by 04 and 23 |
| Three boards compile | build | PASS, sizes as in the table below (the line's change does not alter them) |

What the faster PWM costs on the board side (Q2 heat, C1 ripple, the fade's first and last
steps) is in `tests/numbers` section 19 and `tests/sim` 2.26 to 2.36, summed up in `CHANGES.md`.

## The 13 original scenarios

| # | Scenario | Result |
|---|---|---|
| 1 | Boot, one hour idle | PASS |
| 2 | Bouncy press | PASS, starts 41 to 50 ms after contact |
| 3 | Timeline | PASS per state (52.00, 121.21, 10.20 s). Changes at 52.00, 173.21, 183.41 s: the last is 0.41 s late |
| 4 | UV safety | PASS |
| 5 | Presses during show | PASS |
| 6 | Button held 30 min | PASS |
| 7 | Glitches | PASS (also 07b, 07c, and all three at six slower loop speeds) |
| 8 | Staff button | PASS |
| 9 | Responsiveness | Visitor-run shows PASS (longest pass 1.02 s). **Staff skips still stop `loop()` for 1.2 s, and 2.0 s into Idle** (test 09b, measured, unchanged). The buttons are sampled during that time now |
| 10 | 200 shows | PASS |
| 11 | Clock wrap | PASS |
| 12 | Sound lines | PASS. The reset pulses and their timing are unchanged |
| 13 | Ring 3 | PASS, **with a changed meaning** (since FIX 1): off through `setup()` and every sound-board reset, then white on every pass in Idle; off, off, red fade-in during the show. One check was dropped this round, see "Changes to the tests" |

## Mutants

A mutant is the sketch with one deliberate breakage. It counts as caught only by tests that
pass on the good sketch and fail on the mutant. Full table: `tests/mutants/RESULTS.md`.

| Mutant | Caught by |
|---|---|
| (a) no "Idle only" check | 05, 13c, 13d, 13e |
| (b) no debounce (1 sample) | 47 tests |
| (c) UV left on | 22 tests (04, 08, ...) |
| (d) sensor polling back | 48 tests |
| (e) ExitRoom re-fires | 23 tests (03, 04, ...) |
| (f) original `Time.hpp` | 11, 11d |
| (g) rewritten: late timer calls all count as samples | 21, 22 |
| (h) level-triggered visitor button | 05, 06, 13c, 13d, 15, 21 |
| (i) staff skip resets before leaving the state | 08 |
| (j) light before the reset (FIX 1 undone) | 05, 13, 13b x5, 13c, 13d, 13e |
| (k) rewritten: a press still being debounced when the light comes on counts | 13d |
| (l) `StartShow()` ignores the light | 13c, 13e |
| (m) rewritten: hold length measured 40 ms too long | 19 x7 |
| **(o) asked for: sampling once per `loop()` pass instead of the timer** | 33 tests: 02, 07c, 13b x4, 13d, 13e, 14, 20, 21, 22, and 07, 07b, 07c, 19 at the slower speeds |
| **(p) asked for: threshold 40 changed to 3** | 41 tests, among them 07, 07b and 07c at every speed |
| **(q) asked for: latch not cleared when the light turns white** | 05, 13c, 13d |
| **(r) asked for: callback samples only GP14** | 40 tests |
| (s) extra: staff release counted in the dark is kept | 13c |
| (t) extra: the callback writes the on-board LED | 59 tests (the always-on rule) |
| (v) extra: with no timer the buttons are not read | 21 |
| (w) extra: with no timer nothing is printed | 21 |
| **(x) 2026-12-17, asked for: the UV PWM back at 1 kHz** | 04, 23 |

Four mutants of earlier rounds test code that no longer exists (the 20 ms gap limit, the
"listening" switch, the hold slack, the "buttons read" gate). Their folders were moved to
`tests/mutants/retired/` and are not run. Mutants (g), (k) and (m) reuse those letters for
new breakages. Mutant (o) is not caught by 07, 07b and 19 with passes of 1 ms or less,
which is right: at that speed sampling once per pass gives the same samples. Tests 02, 07c,
13b, 14, 20 and 22 catch it at those speeds for other reasons.

## Board compiles (arduino-cli, `--warnings all`, same flash options as before, clean build)

Built again on 2026-12-17 with the 25 kHz sketch, with the same command as `tests/run_all.sh` but the build
output in a temporary folder (not in `build/`). Same sizes as before:

| Board | Flash option | Flash used | RAM |
|---|---|---|---|
| Pico | 2MB (Sketch 1MB, FS 1MB) | 100108 bytes (9%) | 9628 |
| Pico 2 | 4MB (Sketch 3MB, FS 1MB) | 96352 (3%) | 10680 |
| Pico 2W | same | 352996 (11%) | 71372 |

All three compile (exit code 0), with the one old `-Wreorder` warning and no new one. About
400 bytes larger than with FIX 2. The timer callback and the SDK's timer function are in
all three programs (checked in the linked files).

## Picks (nobody was awake to ask)

- Late timer calls made in one go count as one sample (a call less than 0.9 ms after the
  last counted sample is not counted). Not in the design that was asked for. Test 22.
- A visitor press still being debounced when the light turns white does not count either.
  Stricter than "clear the latch". Test 13d.
- A staff release is judged when it is counted, 40 ms after letting go: light off in Idle,
  nothing; light on, the show starts. Tests 13c, 13e.
- Each latch holds one event. Two visitor presses inside one busy pass: one show. Two staff
  presses inside one busy pass: only the second is acted on.
- Presses made during a busy pass are acted on when it returns.
- A hold of exactly 1.000 s is not tested: it sits on the line. 0.99 s is short, 1.01 s long.
- **A FIX 1 detail changed.** FIX 1 made the light wait for the first pass that had read the
  buttons since Idle began. That gate is gone: the buttons are read all the time now. So when
  staff send the exhibit back to Idle, the light comes on at the end of the same pass as the
  reset. The matching check in test 13 and mutant (n) went with it. What guards the rule now:
  tests 13b (a tap at 0 ms after the light, after every kind of staff press, must start the
  show) and 13c, 13d (nothing pressed before the light counts).
- The earlier picks stand (see `CHANGES.md`).

## Known limits (measured)

- **A press still bouncing when the light comes on can count.** Test 13d, 5 ms of bounce:
  presses begun 20, 12, 8 and 7 ms before the light never start a show (checked). Presses
  begun 5, 4, 2 and 1 ms before it did; the one begun 3 ms before it did not. Only this
  one pattern of bounce was run. The sketch cannot tell such a press from one that begins
  as the light comes on. This part of the test is reported, not required.
- With no timer (fallback) and passes of 5 ms, a 150 ms press is too short and a 400 ms
  press works: 40 samples take 40 passes there. Test 21, reported, not required.

Known limits that were not run:

- **Samples either side of a time with interrupts off count as one run.** Test 22 covers a
  5 ms glitch at the end of a 50 ms hold-off. A line that reads LOW on 40 samples in total,
  some before the flash write and the rest after it, with no HIGH sample between, would
  count as a press although nothing is known about the time in between. The old "20 ms per
  gap" rule covered this; it was removed as asked. The flash write happens once per show,
  in the pass that starts it.
- **The fallback's Serial line will normally not be seen on a real board.** It is printed in
  `setup()`, and the real core drops Serial text while no terminal is connected (read in
  the core's `SerialUSB.cpp`), which is the normal case just after power-on. The fallback
  itself does not depend on it.

## Changes to the tests themselves

Nothing was loosened to make a test pass. What changed, and why:

- **07c was rewritten**, as asked. It no longer puts glitches each side of a busy pass
  (there is no gap in the reads any more). It now checks 39 against 40 samples on both
  buttons, both edges, at every speed. Its two parts with a 1 s stall were kept.
- **13: one check dropped.** "Ring 3 is not white at the end of the pass that entered Idle"
  is gone, because with the timer the light may come on at the end of the same pass as the
  reset when staff send the exhibit back to Idle. In its place: GP14 is read within 1 ms
  of the light coming on, every time (measured 0.52 ms), and a fourth light-on (after a
  staff long press) was added.
- **13b: tighter.** The show must start within 40 ms + bounce + one pass of the tap (was
  100 ms flat), and the staff-long-press case now also runs with passes of 25 and 100 ms.
  The test's own bookkeeping of "which tap belongs to which light-on" was changed because
  the light can now come on inside the pass that resets.
- **13c: more.** Three short staff taps in the dark were added.
- **13d: more.** The bouncy presses near the light (see "Known limits").
- **13e: re-sorted.** The old test sorted each tap by the last three reads of the staff
  button. Now it sorts by when the release is counted: before the time-out (skip), with the
  light off (nothing), with the light on (next show). The sweep was widened from 1.0 s to
  2.4 s (60 taps) so that it reaches all three, and each case is now required, not only
  "no show with the light off".
- **14:** "read once per `loop()` pass" became "read once per timer call, one timer of 1 ms".
- **04 (2026-12-17):** its PWM check asked for exactly 1000 Hz; it now asks for 20 to 40 kHz with
  range 255. The fake now keeps the frequency and range in force at every `analogWrite`, and
  copies how the core turns them into the PWM divider (test 23).
- **19: the exact 1.000 s hold is gone**, replaced by 0.95, 0.99, 1.01 and 1.05 s, as asked.
  The start of the show must now come within 40 ms + bounce + one pass (was "within 400 ms").
  Speeds of 0.25 and 1 ms were added.
- **Helper presses are 150 ms (and 60 ms in test 07) at every speed again.** With FIX 2 they
  had to be 400 ms at slow passes.
- New tests 20, 21, 22. New rules checked in every test: the timer callback did nothing but
  read pins, and interrupts were never left off.
- 07, 07b, 07c and 19 also run with 1 ms passes. Test 07 now also checks that its noise
  really gave runs of 35 LOW reads.

## Not proven by these tests

- **Real loop speed.** The pass lengths here are the harness's own steps. How long a pass
  takes on the board was not measured. With the timer it should matter much less.
- **Real timer jitter.** The fake timer ticks exactly every 1 ms. On the board a tick can
  come late when another interrupt is running. A tick that comes more than 0.1 ms late makes
  the sketch skip the next one, so a press is then counted a little later than 40 ms.
- **The interrupt lock.** The fake calls the timer only while the sketch waits or between
  passes. It cannot interrupt `loop()` between two statements, so the tests cannot show that
  holding interrupts off in `loop()` is needed or enough. That part is by reading the code.
- **What the SDK really does.** That `add_repeating_timer_us` exists and can be used from a
  sketch on both chips is confirmed (all three boards compile and link it). That missed
  calls come in one go, and that flash writes hold interrupts off, was read in the installed
  core's source. The fake copies that reading. The real length of a hold-off was not measured.
- **Running out of timers.** The fallback was tested by making the fake refuse the timer.
  Whether the real SDK ever refuses was not tested (it has room for 16).
- **Real switch bounce.** The tests use up to 5 ms of chatter with one fixed random pattern.
  Bounce of 40 ms or more would look like several presses.
- **The real sound board**, the LEDs' own timing, and the electrical behaviour of the button
  and UV lines.
- **The UV PWM on a board (2026-12-17).** The 25 kHz figure, the divider and "no rescaling"
  come from reading the installed core and pico-sdk sources, copied into the fake. The pin's
  real frequency was not measured, the light was not looked at during a fade, and nobody listened
  for the whine. Q2's temperature at 25 kHz rests on the circuit model only (`tests/sim` 2.27).
- Type widths: the Mac is 64-bit.
