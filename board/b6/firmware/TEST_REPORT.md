# B.6 firmware: test report

Date: 2026-12-18 (2026-12-17, plus the minimum duty and the fades' first counts). Everything here was run on the host (macOS, Apple clang, arduino-cli 1.5.1 with
core arduino:avr 1.8.8 and Adafruit NeoPixel 1.15.5). **Nothing has run on a real Mega or a real
sound board yet.** The sound board is a model built from Adafruit's description (FACTS.md section 4);
what Adafruit do not state is a setting of the model, and the tests try several values.

## 1. Mega build

```
cd b6/firmware/MagicMillipod
arduino-cli compile --fqbn arduino:avr:mega --warnings all .
arduino-cli compile --fqbn arduino:avr:mega --warnings all --build-property "compiler.cpp.extra_flags=-DFRIDGE_SCHEDULE=2" .
arduino-cli compile --fqbn arduino:avr:mega --warnings all --build-property "compiler.cpp.extra_flags=-DVOLUME_WHILE_PLAYING=2" .
arduino-cli compile --fqbn arduino:avr:mega --warnings all --build-property "compiler.cpp.extra_flags=-DSOUND_MODE=2" .
```

| Build | Flash (of 253952) | RAM, globals (of 8192) | Free for stack and heap |
|---|---|---|---|
| default | 15154 bytes (5%) | 622 bytes (7%) | 7570 bytes |
| fridge schedule (b) | 15072 (5%) | 622 (7%) | 7570 |
| volume while playing (b) | 15326 (6%) | 626 (7%) | 7566 |
| pins mode | 13586 (5%) | 459 (5%) | 7733 |

No warnings from the sketch's own files (the core's `new.cpp` gives four "unused parameter" warnings).

Stack: built once more with `-fstack-usage -fno-lto` (`compiler.cpp.extra_flags`). The largest frame
is 50 bytes (`SoundBoard::WaitForBanner`), then 25 (`SaveVisits`, `Ring2Rainbow`), 24 (`ReadVolumeReply`);
`loop()` 15, the Timer2 ISR 19. The deepest call chain (loop, skip, restart, banner wait, serial read,
plus an interrupt and the float library) stays well under 0.5 KB. The heap holds the state machine and
the three ring buffers (63 bytes), about 0.2 KB. Headroom: over 6.5 KB. (Estimated from the frame
sizes, not measured on the chip.)

## 2. Host tests

```
cd b6/firmware/tests
./run_tests.sh            # or QUIET=1 ./run_tests.sh
```

Result: **117 passed, 0 failed**, exit code 0 (about 10 s). Per build: default 88, fridgeB 11, volB 5,
pins 13. Full logs: `tests/build/logs/<test>.log`.

Every test also checks, all the time: no HIGH write or INPUT_PULLUP on a sound-board pin; the board never
made louder than the cap once under it and no track above it; no track before the volume is set; UV 0
outside the Presentation; fridge LED 0 in Idle and ExitRoom; no pulse under 2 counts on either light; no show
with ring 3 off; the tick ISR only reads pins.

What the requested tests found (measured with the model; `MM_TRACE=1` shows the sketch's own log):

| Asked for | Test(s) | Result |
|---|---|---|
| Start-up order | 30, volB.30, pins.30 | UG LOW before RST (by pin-event order); RST 10.0 ms; board up 0.71 s later; first command `-`; volume 100 set before `setup()` ends; first track at volume 100. Pins: UG never LOW, 102 Vol- then 50 Vol+ pulses before any track |
| Cap, buttons | 31, volB.31, pins.31; 36a..36i | VOL+ held 30 s stops at 160; never above (also with a silent board, garbled, late answers, odd start level) |
| Cap, stored value | 32b (200), 32c (204) | "saved level 200 -> using 160"; board at 160 before the first track |
| Cap, corrupt EEPROM | 32e (check), 32f (magic), 32a (blank) | default 100 |
| Save after 3 s | 33, pins.33 | nothing written by 2.9 s, saved by 3.1 s; 3 taps 1 s apart: one save; held 3 s (18 steps): 2 byte writes |
| Restore at power-up | 32g | stored 150 used, set before the first track |
| Volume while playing (a) and (b) | 34, volB.34 | (a) `+` sent while track 0 plays, no pause. (b) `=`, step, `>`: track paused 13.8 ms. Board ignoring steps while playing: (a) waits 100 ms, level set at the next restart; (b) works |
| Missing / garbled answers | 36a..36d | silent: start-up line missing logged, volume set blind (100), show runs; garbled / every other / 150 ms late: same. Longest pass (the restart in Idle): 3.64 s silent, 2.7 to 2.8 s otherwise |
| Line ends | 36e, 36f | CR LF and LF CR understood |
| Fridge (a) | 03, 40 | on 22.0 s, full 24.0 s into the Introduction, out over the Presentation's first 2 s; skip at 10 s: stays off; skip at 30 s: fades out from the Presentation's start; long press at 30 s into the Introduction and 0.5 s into the Presentation: off as Idle begins |
| Fridge (b) | fridgeB.03, fridgeB.41 | Presentation: fridge 0 to 2 s up, 30 to 32 s down; UV on 30.0, full 40.0, falls 110.0, off 120.0 s (121 s Presentation); the same after a skip; off at once on reset and on a skip into ExitRoom |
| UV unchanged under (a) | 04, 03 | UV full 9.993 s, falls 80.008 s, off 90.000 s (89.993 before the first-count rule), 640 of 640 counts |
| Minimum duty, never 1 count | 50, fridgeB.50; the rule checked in every test | every count 0..642 asked of `Hal::DimmerSet`: 1 gives 2, the rest as asked (full at most); every millisecond of every fade and a million brightness values: off, or at least the light's first count |
| Fades start where the light shows | 50, 51, 52 and fridgeB | off -> 13 (UV) or 2 (fridge) -> full in a straight line, never back; down to that count, then off. Real show: UV on 0.011, full 9.993, falls 80.008, off 90.000 s; fridge (a) on 22.001, full 23.999, out 2.000 s into the Presentation; reset mid-fade: straight to off |
| Wrap and 30 days | 11, 11b, 11c, 11d; 42, fridgeB.42 | show across the 49.7-day wrap normal; after 30 days (millis 2592005988): 52.000 / 121.011 / 10.001 s |
| Late or missed ticks | 22 | 8421 ticks late during a show, none lost; 10 ms hold-off merges 9 ticks: a 45 ms LOW is 36 samples (no show), a 60 ms press counts at 48.6 ms; staff holds unchanged |
| Pins mode basics | pins.01, 03, 08, 09b, 12, 14, 30, 31, 32a/b/e/g, 33 | tracks by 125 ms trigger pulses, volume by 15 ms pulses, pull-low-only, cap |
| Timer4 / Timer2 | 23, fridgeB.23 | mode 14, clk/1, ICR4 639: 25000 Hz, 640 steps; 0 = timer off the pin; 1 = steady HIGH; Timer2 CTC clk/64 OCR2A 249: 1 ms |
| DIP and ACT | 44 | "[DIP] 1-4: ON off ON off"; "[Sound] ACT (A0) reads 675 of 1023: not playing" |
| EEPROM | 16, 45 | visit count in the next record each show; 1000 saves: no byte written over 32 times; power cut mid-save: old or new value |

A bug the tests found and that is fixed: with answers arriving after the 100 ms wait (36d), a late answer to
the previous step was read as the answer to this one, and the board was stepped to 162. Now, once an answer
is missed, no later answer lowers the code's idea of the level until the next restart (`SoundBoard.cpp`,
`StepVolume`). Mutant v9 is that first version.

MEASURED, not requirements (09b, 13): the board restart in Idle keeps ring 3 off 1.577 s after each show
(B.5: 1.020 s). Staff skips block `loop()` 1.578 s (to the Presentation), 1.568 s (to ExitRoom), 3.144 s
(to Idle: two restarts, as in B.5). Pins mode: 5.706 / 5.696 / 11.151 s.

## 3. Mutation testing

```
cd b6/firmware/tests
./run_mutants.sh          # writes tests/mutants/RESULTS.md (a run of named mutants writes RESULTS_partial.md)
```

48 mutants, each one deliberate breakage of the sketch, each run through all four builds.
Result (full run, 2026-12-18): **48 of 48 mutants caught**, exit code 0 (`tests/mutants/RESULTS.md` lists the tests that caught each). Among them: a sound pin driven HIGH (u1),
INPUT_PULLUP on a sound pin (u2), UG after the reset (u3), the cap removed in serial (v1) and pins
mode (v2), a stored level not capped (v3), the probe going up (v4), the volume set after the first
track (v5), saved at once (v6), `EEPROM.write` instead of `update` (v7), no blind fallback (v8), the
late-answer bug (v9), no repeat (v10), (b) without resume (v11), no `q` before `#N` (w1), the fridge
LED left on after a reset (x1) or into ExitRoom (x2), off as OCR = 0 (x5), PWM at 3.1 kHz (x6), `DUTY_MIN` = 1 (x7), a fade
starting at 0 (x8), a fade down that stays at the first count (x9 UV, x10 fridge), the two first counts swapped (x11), float
seconds since power-on (y1), a non-wrap-safe compare (y2), the tick at 2 kHz (y3), and 15 of B.5's
mutants rewritten for B.6. Seven B.5 mutants are retired because the code they broke is gone
(`make_mutants.py` lists them and why).

One mutant was rewritten after it survived. v9 first only dropped `&& _sure` from the test that
decides whether an answer is trusted; no test caught it, because with that change alone the wanted
level (`_target`) still stops the steps at the cap in 36d, so the cap is held twice over. It was then
rewritten to be the code's actual first version (an answer after a missed one is trusted and
`_target` is set from it), which 36d catches. The weaker form is not a bug the cap can see.

## 4. Not proven by these tests (bench items)

- The real board's start-up time (model 0.7 s), its power-up volume (model 204), its answer delay.
- Whether lines must end `\n` or `\r\n` (`SFX_EOL`; Adafruit's library sends `\r\n`).
- That `#0`, `#1`, `#2` are the B.5 T0, T1, T2 sounds (FACTS: `#N` follows the board's listing order).
- Whether `+`/`-` work while a track plays, and while it is paused; whether `#N` works while playing.
- Pins mode: the step of one Vol pulse, the floor, the pulse timing. **The cap holds in pins mode only
  if one pulse is one step of 2.**
- Electrical: D19 (RX1) reads the board's 3.3 V TX with 0.3 V margin; ACT's 3.3 V high reads about 675 of 1023.
- ACT steers two things, not only the log: `q` is sent before `#N` only if ACT says a track is playing,
  and (b) pauses only then. The model ignores `q`, `=` and `>` when nothing plays. If the real board
  instead keeps them as text of the next line, a false "playing" reading (a track ending at that instant)
  would turn `#1` into `q#1` and that track would not start. Bench check: send `q` to an idle board, then `#0`.
- Where each light really first shows (`UV_FIRST_LIGHT_COUNTS` 13, `FRIDGE_FIRST_LIGHT_COUNTS` 2 come from the
  simulation's assumed lead).
- Real timing of `loop()`, real NeoPixel interrupt hold-offs, the EEPROM's real write time.
