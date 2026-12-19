# Host tests for the button sketch

These tests run the real sketch files from `../MagicMillipod/` on this computer. Nothing in
the sketch is changed for testing. A small fake Arduino layer stands in for the board.

## Run

```
./run_tests.sh       # builds, runs all 61 tests (a few seconds); exit code 0 only if all pass
./run_mutants.sh     # runs the same tests against 22 deliberately broken copies (about 2 minutes); writes mutants/RESULTS.md
MM_TRACE=1 build/mm_tests 03_full_timeline   # one test, with the sketch's Serial output and fake timestamps
```

Needs only `g++` (clang) with C++17 and `python3` (for the mutants).

Right now `./run_tests.sh` ends with **61 passed, 0 failed** and exit code 0.

## How it works

- `fake/Arduino.h`, `fake/fake_arduino.cpp`: `millis`, `micros`, `delay`, `pinMode`, `digitalWrite`,
  `digitalRead`, `analogWrite`, `pulseIn`, `noInterrupts`, `interrupts`, `Serial`. Time is a fake
  clock. It moves only when the sketch waits (`delay`, a light-ring `show()`, `pulseIn`) and by a
  fixed step after every `loop()` pass (250 us unless a test says otherwise; the slow-loop tests
  use 1 to 100 ms).
- `analogWriteFreq` and `analogWriteRange` are recorded (how often each is called, and the values in force at every
  `analogWrite`). `fake::pwm_hardware()` copies how the installed core (arduino-pico 5.6.0, `wiring_analog.cpp`)
  turns them into the RP2040 / RP2350 PWM divider and wrap at a given system clock, so test 23 can check the
  frequency the pin really gets. This copy was made by reading the core's source, not by measuring a board.
- `fake/pico/time.h`: the Pico SDK's repeating timer. Every move of the fake clock goes through
  one function, `fake::advance()`, which calls the sketch's timer callback at each instant it
  falls due on the way. So the timer keeps ticking while the sketch sits in `delay()`, as on
  the board. While the sketch holds interrupts off no call is made; the missed calls are all
  made when interrupts come back on, as the SDK does. A test can also make the timer fail to
  start, and give flash writes a time with interrupts off.
- Whatever the timer callback does besides reading pins (Serial, pin writes, LEDs, files,
  waiting) is counted as a violation.
- Every change on every pin is recorded with its time and what caused it. The last reads of
  both button pins are kept too, so a failure can show exactly what the sketch saw.
- `pinMode(pin, OUTPUT)` drives the pin LOW until the sketch writes HIGH, as the real core does.
- `millis()` wraps at 2^32 as on the Pico, although `unsigned long` is 64 bits on this computer.
- `fake/Adafruit_NeoPixel.h`: keeps the colours and applies the brightness cap like the real library.
- `fake/LittleFS.h`: files in memory. Can also act as a board built with "no FS".
- `harness.cpp`: runs `setup()` and `loop()`, scripts button presses (with contact bounce) and
  glitches as a time schedule, and reads the state from the sketch's own state machine.
  It also keeps its OWN count of the rule "40 reads in a row at the new level", from the reads
  the sketch makes, sharing no code with the sketch. Tests use it to place a pulse that gets
  exactly 39 or 40 samples and to know when a change was due.
- `tests.cpp`: the tests. Each runs in its own process because the sketch keeps global state.

Four rules are checked in every test, whatever the test is about:

- UV is 0 unless the state is Presentation (after every pin call, before every wait, after every pass).
- No show starts while ring 3, the white "press me" light, is off.
- The timer callback did nothing but read pins.
- Interrupts were never left off, and the sketch never waited with them off.

The harness can call back at the very instant ring 3 is sent its white colours. Tests 13b
use that to start a tap "0 ms after the light".

## The tests

01 to 13 are the thirteen scenarios that were first asked for. The rest were added:

- `07b`: noise during whole shows.
- `07c` (rewritten for the button timer): 39 samples at a new level are nothing, 40 are a press
  or a release, on both buttons; and a glitch each side of a 1 s stall.
- `09b`: MEASURED, not a requirement. Staff skips stop `loop()` for 1.2 to 2.0 s, as in the original.
- `11b`, `11c`, `11d`: more cases around the 49.7-day `millis()` wrap.
- `13` (re-specified with FIX 1): ring 3 is off through `setup()` and every reset, then white in Idle.
- `13b-0ms`, `-1ms`, `-50ms`, `-500ms`, `-sweep`: a 100 ms tap that begins that long after
  ring 3 turns white starts the show, within 40 ms + bounce + one pass.
- `13c`, `13d`, `13e`: the reverse. Presses in the dark, a press held from the dark into the
  light, and a staff tap let go just as the show ends: no show starts with the light off.
- `14` to `18`: pins used and the timer, buttons down at power-on, visit counter file, "no FS",
  LED current.
- `19-0.25ms` ... `19-100ms`: every `loop()` pass takes 0.25, 1, 5, 25, 30, 50 or 100 ms. A 400 ms
  press starts the show; staff holds of 0.95 s and 0.99 s are short, 1.01 s and 1.05 s long;
  a whole show still runs to time.
- `20`: a press made wholly inside one stuck `loop()` pass is seen when the pass returns.
- `21`: the timer cannot be started: one line on Serial, buttons read once per pass.
- `22`: interrupts off for 50 ms (a flash write): the late timer calls count as one sample.
- `23` (2026-12-17): the UV PWM is above hearing: 20 to 40 kHz with range 255, set once in `setup()`, also as
  the core sets up the divider at every system clock from 50 to 300 MHz (no rescaling, wrap 254, duty 0 always
  low, duty 255 always high), and brightness 0 / 0.5 / 1 still give duty 0 / 127 / 255. Test 04 checks the same
  20 to 40 kHz window.
- `07-1ms` ..., `07b-1ms` ..., `07c-1ms` ...: tests 07, 07b and 07c again with passes of 1, 5,
  25, 30, 50 and 100 ms.

## What the fake does not model

Real execution speed of `loop()`, jitter of the real timer, an interrupt landing between two
statements of `loop()`, the sound board, the LEDs' own timing, how long a flash write really
takes, electrical behaviour of any pin, USB serial. See `../TEST_REPORT.md`,
"Not proven by these tests".

## Folders

- `mutants/`: the broken copies, each with `mutation.diff`, plus `RESULTS.md`. A mutant counts
  as caught only by a test that passes on the good sketch and fails on the mutant.
  `mutants/originals/` holds three files copied from the original project that two mutants need.
  `mutants/retired/` holds four mutants of earlier rounds whose code no longer exists; they are
  not run.
- `evidence/`: output of tests 08 and 11 from before two fixes were made (see `../CHANGES.md`),
  and of a one-off run of test 07b with passes of 8 to 20 ms from before the button timer.
- `build/`: the test program and logs. Throwaway. `build/exp/` and `build/diffcheck_fix12/` are
  left from earlier rounds.
- `last_run_output.txt`: full output of the last complete run.

Temporary files of the last round are in `../build/` (not here): `fix2_tmp/`,
`diffcheck_timer/` (a copy used to check that `../button_version.diff` applies), earlier
versions of the three documents and of `tests.cpp`.
