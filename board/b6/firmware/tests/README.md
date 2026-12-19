# Host tests for the B.6 (Mega 2560) sketch

These tests run the real sketch files from `../MagicMillipod/` on this computer. Nothing in
the sketch is changed for testing. A fake Mega layer stands in for the board, and a model of
the Adafruit sound board (product 2217) is joined to its Serial1 and control lines.

## Run

```
./run_tests.sh       # builds the four variants, runs all 117 tests in parallel (about 10 s); exit 0 only if all pass
./run_mutants.sh     # the same tests against 48 deliberately broken copies (about 10 minutes); writes mutants/RESULTS.md
./run_mutants.sh v1_no_volume_cap        # only the named mutants (writes mutants/RESULTS_partial.md)
MM_TRACE=1 build/mm_tests 03_full_timeline        # one test, with the sketch's Serial output and fake timestamps
build/mm_tests_pins pins.03_full_timeline         # a test in another build
```

Needs only `g++` (clang) with C++17, `python3` (for the mutants) and `xargs`.

## The four builds

The sketch has three compile-time choices (`Config.hpp`). `run_tests.sh` builds four programs:

| Program | Flag | Test name prefix |
|---|---|---|
| `mm_tests` | (defaults) | none |
| `mm_tests_fridgeB` | `-DFRIDGE_SCHEDULE=2` | `fridgeB.` |
| `mm_tests_volB` | `-DVOLUME_WHILE_PLAYING=2` | `volB.` |
| `mm_tests_pins` | `-DSOUND_MODE=2` | `pins.` |

Each test says which builds it runs in (the registry at the end of `tests.cpp`).

## How it works

- `fake/Arduino.h`, `fake/fake_arduino.cpp`: the AVR core as `wiring_digital.c` does it
  (`pinMode(INPUT)` clears the PORT bit, `INPUT_PULLUP` sets it, `OUTPUT` keeps it,
  `digitalWrite(HIGH)` on an input turns the pull-up on, `digitalWrite`/`digitalRead` on D6/D7
  take the timer off the pin), `millis` wrapping at 2^32, `analogRead`, `noInterrupts`,
  `Serial`, `Serial1`, and the Timer2 and Timer4 registers. Time is a fake clock that moves only
  when the sketch waits and by a fixed step after every `loop()` pass (250 us unless a test says
  otherwise).
- Timer2: from TCCR2A/B, OCR2A and TIMSK2 the fake works out the compare interrupt and calls
  the sketch's ISR at each instant it falls due, also inside `delay()`. While interrupts are off a
  due tick waits; several that fall due in one hold-off run ONCE, as the AVR's single flag does.
  A light ring's `show()` holds interrupts off 30 us per pixel, as the AVR library does.
- Timer4: from TCCR4A/B, ICR4, OCR4A/B the fake works out what D6 and D7 output: off, a duty in
  counts of the period, or steady HIGH, and the frequency. Mode 14 fast PWM is modelled exactly
  (OCR = n - 1 gives n counts high, OCR = 0 still gives one count).
- `fake/EEPROM.h`: 4 KB, 3.4 ms per real write, writes counted per byte; a test can cut the power
  after a number of writes.
- `fake/fake_soundboard.cpp`: the sound board as Adafruit describe it (FACTS.md section 4): RST
  low stops it, let go it starts after 0.7 s in serial mode if UG is low, else pins mode, prints its
  start-up lines, answers `+`/`-` with `00ddd`, plays `#N`, ACT low while playing, `=`, `>`, `q`
  while playing. What Adafruit do not state is a setting (`sfx::cfg`): power-up level, start-up
  time, answer delay, a dead TX line, garbled answers, line ends, whether `+`/`-` work while
  playing or paused, whether `#N` works while playing, track lengths, the pin step.
- `harness.cpp`: runs `setup()` and `loop()`, scripts button presses (with bounce) and glitches,
  reads the state from the sketch's own state machine, and keeps its OWN count of the 40-sample
  rule from the reads the sketch makes.

Rules checked in EVERY test, whatever it is about:

- PULL LOW ONLY: no sound-board line (D27..D33) is ever driven HIGH or set INPUT_PULLUP (and A0
  is never pulled up). The fake checks this at every pin call.
- The board is never made louder than `VOLUME_MAX` once it has been at or under it since its
  start, and no track starts above it.
- No track starts before a volume command after the board's start.
- UV is 0 unless the state is Presentation; the fridge LED is 0 in Idle and ExitRoom.
- Neither light ever gets a pulse shorter than 2 counts (`DUTY_MIN`).
- No show starts while ring 3 (the white "press me" light) is off.
- The tick ISR only reads pins; interrupts are never left off, and nothing waits with them off.

## The tests

01 to 23 are B.5's tests, adapted (sound pulses became sound-board events; `/visits.txt` became the
EEPROM; 13, 13c, 13d, 13e use the measured restart time; 09b is re-measured; 21 (no-timer fallback)
and 17 (no file system) are gone with the code they tested; 22 is now late and merged Timer2 ticks;
23 is now the Timer4 and Timer2 registers). New for B.6:

- `30` start-up order; `31` VOL+/VOL- and the cap; `32a`..`32g` what is restored at power-up
  (blank, above the cap, 204, odd, bad check, bad magic, 150); `33` saved 3 s after the last change,
  set again after each restart; `34` volume while playing, (a) and (b).
- `36a`..`36i` a board that does not answer, garbles answers, answers late, ends lines CR LF or
  LF CR, or starts at 0, 100 or 203.
- `37` a track still playing when the next is due.
- `40` fridge (a) and `41` fridge (b) with skips and resets.
- `42` a show after 30 days of uptime (11 is the show across the 49.7-day wrap).
- `50` the minimum duty and every position of every fade, swept; `51` the fades of a real show (first count,
  straight line, off at the end, times); `52` fades cut short by a staff reset or skip.
- `44` DIP switches and ACT logged; `45` EEPROM wear and power cuts; `46` constants at their defaults.

## What the fake does not model

Real execution speed, the real sound board's timings (start-up, answer delay, power-up volume,
whether volume commands work while playing), the pins-mode step size, electrical levels (the
0.3 V margin on D19, ACT's 3.3 V), the LEDs' own timing, USB serial. See `../TEST_REPORT.md`.

## Folders

- `mutants/`: the broken copies, each with `mutation.diff`, plus `RESULTS.md`. A mutant counts
  as caught only by a test that passes on the good sketch and fails on the mutant.
  `mutants/originals/` holds files from the original project (no B.6 mutant uses them).
  `mutants/retired/` holds four B.5 mutants of earlier rounds; they are not run.
- `build/`: the test programs and logs. Throwaway.
