#!/usr/bin/env python3
"""Builds the deliberately broken copies of the sketch ("mutants") used to
prove that the tests can fail.

Each mutant is a full copy of ../MagicMillipod with ONE change, written to
mutants/<name>/MagicMillipod/. The change is an exact text replacement; if the
text to replace is not found the script stops, so a mutant can never silently
be the same as the good sketch. mutants/<name>/mutation.diff shows the change.

Run again after changing the sketch: files are overwritten, nothing is deleted.
"""
import difflib
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKETCH = os.path.normpath(os.path.join(HERE, "..", "MagicMillipod"))
OUT = os.path.join(HERE, "mutants")
ORIG = os.path.join(OUT, "originals")   # files copied from the original (sensor) project (no B.6 mutant uses them)


def read(path):
    with open(path) as f:
        return f.read()


MUTANTS = [
    # ---- carried over from B.5, rewritten against the B.6 text
    {
        "name": "a_no_idle_check",
        "what": "(a) the \"Idle only\" check on the visitor button is removed (StartShow() starts from any state, and loop() takes a press in every state)",
        "edits": [("StateMachine.cpp",
                   "    if (!WaitingForPress())\n        return; // a press does nothing outside Idle, or before the light is on\n\n",
                   ""),
                  ("MagicMillipod.ino",
                   "    if (stateMachine->WaitingForPress() && Buttons.TakeVisitorPress())\n",
                   "    if (Buttons.TakeVisitorPress())\n")],
    },
    {
        "name": "b_no_debounce",
        "what": "(b) the debounce is removed (a button counts on the first sample at the new level)",
        "edits": [("DebouncedButton.hpp",
                   "static const uint8_t DEBOUNCE_SAMPLES = 40;",
                   "static const uint8_t DEBOUNCE_SAMPLES = 1;")],
    },
    {
        "name": "c_uv_left_on",
        "what": "(c) UV is not switched off when the Presentation is left (ExitRoom switches it off as it begins)",
        "edits": [("PresentationState.cpp",
                   "    Serial.println(F(\"[Presentation] Exited\"));\n    UVLight.SetBrightness(0.0f);\n",
                   "    Serial.println(F(\"[Presentation] Exited\"));\n")],
    },
    {
        "name": "e_exit_plays_track_twice",
        "what": "(e) ExitRoom plays its track a second time 5 s in",
        "edits": [("ExitRoomState.cpp",
                   "void ExitRoomState::OnStateUpdate()\n{\n",
                   "void ExitRoomState::OnStateUpdate()\n{\n    static bool again = false;\n"
                   "    if (!again && TimeManager::Instance().MsSince(_enterMs) >= 5000UL)\n"
                   "    {\n        again = true;\n        Sound.PlayTrack(TRACK_EXIT);\n    }\n")],
    },
    {
        "name": "h_level_triggered",
        "what": "(h) the visitor button starts a show whenever it is down (no \"new press\" needed)",
        "edits": [("DebouncedButton.hpp",
                   "        bool pressed = _pressLatch;\n        _pressLatch = false;\n        return pressed;\n",
                   "        bool pressed = _pressLatch || _down;\n        _pressLatch = false;\n        return pressed;\n")],
    },
    {
        "name": "i_skip_restarts_before_exit",
        "what": "(i) a staff skip restarts the sound board BEFORE leaving the state, as B.5's original did (UV and fridge LED stay on 1.5 s longer)",
        "edits": [("StateMachine.cpp",
                   "        currentState->Exit();              // old state's lights and UV go off first\n"
                   "        Sound.Restart();                   // then the sound board reset (stops the track), about 1.5 s\n",
                   "        Sound.Restart();\n        currentState->Exit();\n")],
    },
    {
        "name": "j_light_before_restart",
        "what": "(j) ring 3 turns white before the sound-board restart in Idle (B.5 FIX 1 undone)",
        "edits": [("IdleState.cpp",
                   "    NeoPixels.SetAll(0, 0, 255);\n    Sound.Restart();\n",
                   "    NeoPixels.SetAll(0, 0, 255);\n    NeoPixels.Ring3SetAll(255, 255, 255);\n    _ready = true;\n    Sound.Restart();\n")],
    },
    {
        "name": "k_press_in_progress_counts",
        "what": "(k) a visitor press still being debounced when ring 3 turns white counts",
        "edits": [("DebouncedButton.hpp",
                   "        _pressLatch = false;\n        if (!_down && _run > 0)\n            _runVoid = true;\n",
                   "        _pressLatch = false;\n")],
    },
    {
        "name": "l_start_without_light",
        "what": "(l) StartShow() only checks for Idle, not for the light being on",
        "edits": [("StateMachine.cpp",
                   "    if (!WaitingForPress())\n",
                   "    if (currentState != &factory.idleState)\n")],
    },
    {
        "name": "m_hold_includes_debounce",
        "what": "(m) the length of a staff press is measured 40 ms too long (a 0.99 s hold counts as a long press)",
        "edits": [("DebouncedButton.hpp",
                   "            _pressAtMs = nowMs;\n",
                   "            _pressAtMs = nowMs - DEBOUNCE_SAMPLES;\n")],
    },
    {
        "name": "p_threshold_3",
        "what": "(p) the threshold of 40 samples changed to 3",
        "edits": [("DebouncedButton.hpp",
                   "static const uint8_t DEBOUNCE_SAMPLES = 40;",
                   "static const uint8_t DEBOUNCE_SAMPLES = 3;")],
    },
    {
        "name": "q_latch_not_cleared_at_light",
        "what": "(q) the visitor press latch is not cleared when ring 3 turns white",
        "edits": [("DebouncedButton.hpp",
                   "        _pressLatch = false;\n        if (!_down && _run > 0)\n",
                   "        if (!_down && _run > 0)\n")],
    },
    {
        "name": "r_tick_skips_staff",
        "what": "(r) the 1 ms tick samples the visitor and volume buttons but not the staff button",
        "edits": [("ButtonManager.hpp",
                   "        _staff.Sample(nowMs);\n",
                   "")],
    },
    {
        "name": "s_staff_release_kept_at_light",
        "what": "(s) a staff release counted while ring 3 was off is not forgotten when it turns white",
        "edits": [("ButtonManager.hpp",
                   "        _visitor.ForgetPress();\n        _staff.ForgetRelease();\n",
                   "        _visitor.ForgetPress();\n")],
    },
    {
        "name": "t_tick_writes_led",
        "what": "(t) the tick interrupt does more than read pins (it writes the on-board LED)",
        "edits": [("ButtonManager.hpp",
                   "        Instance().SampleAll();      // constructed before the tick was started (Begin)\n",
                   "        digitalWrite(LED_BUILTIN, HIGH);\n        Instance().SampleAll();\n")],
    },
    # ---- B.6: PULL LOW ONLY
    {
        "name": "u1_sound_line_driven_high",
        "what": "(u1) a sound-board line is let go by driving it HIGH (OUTPUT HIGH, 5 V into the 3.3 V board)",
        "edits": [("SfxLine.hpp",
                   "inline void Release(uint8_t pin)\n{\n    pinMode(pin, INPUT);\n}\n",
                   "inline void Release(uint8_t pin)\n{\n    pinMode(pin, OUTPUT);\n    digitalWrite(pin, HIGH);\n}\n")],
    },
    {
        "name": "u2_sound_line_pulled_up",
        "what": "(u2) a sound-board line is let go with INPUT_PULLUP (the Mega's pull-up to 5 V)",
        "edits": [("SfxLine.hpp",
                   "    pinMode(pin, INPUT);\n",
                   "    pinMode(pin, INPUT_PULLUP);\n")],
    },
    {
        "name": "u3_ug_after_reset",
        "what": "(u3) UG pulled LOW only after the reset pulse (the board starts in pins mode)",
        "edits": [("SoundBoard.cpp",
                   "    SfxLine::PullLow(PIN_SFX_UG);          // serial mode at the next reset\n",
                   "    SfxLine::Release(PIN_SFX_UG);\n"),
                  ("SoundBoard.cpp",
                   "    SfxLine::PullLow(PIN_SFX_UG);          // (already low since Begin(); serial mode at this reset)\n"
                   "    SfxLine::PullLow(PIN_SFX_RST);\n    delay(SFX_RESET_PULSE_MS);\n    SfxLine::Release(PIN_SFX_RST);\n",
                   "    SfxLine::PullLow(PIN_SFX_RST);\n    delay(SFX_RESET_PULSE_MS);\n    SfxLine::Release(PIN_SFX_RST);\n"
                   "    SfxLine::PullLow(PIN_SFX_UG);\n")],
    },
    # ---- B.6: the volume
    {
        "name": "v1_no_volume_cap",
        "what": "(v1) the volume cap is removed from VOL+ (serial mode): only the board's own top, 204, limits it",
        "edits": [("SoundBoard.cpp",
                   "        // THE CAP: neither the wanted level nor the most the board can be at may pass VOLUME_MAX\n"
                   "        if (_target + VOLUME_STEP > VOLUME_MAX || _level + VOLUME_STEP > VOLUME_MAX)\n",
                   "        if (_target + VOLUME_STEP > VOLUME_BOARD_TOP)\n")],
    },
    {
        "name": "v2_no_volume_cap_pins",
        "what": "(v2) the volume cap is removed from VOL+ in pins mode",
        "edits": [("SoundBoard.cpp",
                   "        // THE CAP\n        if (_target + VOLUME_STEP > VOLUME_MAX || _level + VOLUME_STEP > VOLUME_MAX)\n",
                   "        if (_target + VOLUME_STEP > VOLUME_BOARD_TOP)\n")],
    },
    {
        "name": "v3_stored_volume_not_capped",
        "what": "(v3) a stored volume above the cap is used as it is",
        "edits": [("Settings.hpp",
                   "    if (v > (int)VOLUME_MAX) v = VOLUME_MAX;\n",
                   "")],
    },
    {
        "name": "v4_probe_up",
        "what": "(v4) after a reset the level is found with one step UP instead of down",
        "edits": [("SoundBoard.cpp",
                   "    int r = SendStep(-1);\n    if (r < 0)\n    {\n        SetBlind();\n",
                   "    int r = SendStep(+1);\n    if (r < 0)\n    {\n        SetBlind();\n")],
    },
    {
        "name": "v5_volume_after_first_track",
        "what": "(v5) the volume is set after the first track has been started, not before",
        "edits": [("SoundBoard.cpp",
                   "    SyncVolume();\n}\n\nvoid SoundBoard::PlayTrack",
                   "}\n\nvoid SoundBoard::PlayTrack"),
                  ("SoundBoard.cpp",
                   "    if (!_volumeSet)\n        SyncVolume();                      // never a track before the volume is set\n",
                   ""),
                  ("SoundBoard.cpp",
                   "    Serial1.print(SFX_EOL);\n",
                   "    Serial1.print(SFX_EOL);\n    if (!_volumeSet)\n        SyncVolume();\n")],
    },
    {
        "name": "v6_saved_at_once",
        "what": "(v6) the volume is saved to the EEPROM at every change, not 3 s after the last one",
        "edits": [("SoundBoard.cpp",
                   "    if (_dirty && (uint32_t)(nowMs - _changedAtMs) >= VOLUME_SAVE_AFTER_MS)\n",
                   "    if (_dirty)\n")],
    },
    {
        "name": "v7_eeprom_write_not_update",
        "what": "(v7) the volume record is written with EEPROM.write (every byte, every save) instead of EEPROM.update",
        "edits": [("Settings.hpp",
                   "    EEPROM.update(EE_VOLUME_ADDR, EE_VOLUME_MAGIC);\n",
                   "    EEPROM.write(EE_VOLUME_ADDR, EE_VOLUME_MAGIC);\n")],
    },
    {
        "name": "v8_no_blind_fallback",
        "what": "(v8) when the board does not answer the volume probe, nothing is done (it stays at its power-up level)",
        "edits": [("SoundBoard.cpp",
                   "    if (r < 0)\n    {\n        SetBlind();\n    }\n",
                   "    if (r < 0)\n    {\n    }\n")],
    },
    {
        "name": "v9_late_answer_trusted",
        "what": "(v9) after a missed answer, the next answer is trusted (it may be a late one to the step before: the code's first version, found by test 36d)",
        "edits": [("SoundBoard.cpp",
                   "    if (r >= 0 && _sure)\n    {\n        // Every earlier step was answered, so this answer is to this step.\n        _level = (uint8_t)r;\n",
                   "    if (r >= 0)\n    {\n        _level = (uint8_t)r;\n        _sure  = true;\n")],
    },
    {
        "name": "v10_hold_does_not_repeat",
        "what": "(v10) holding VOL+ / VOL- does not repeat",
        "edits": [("VolumeKeys.hpp",
                   "        if (_held != 0 && (int32_t)(nowMs - _nextMs) >= 0)\n",
                   "        if (false)\n")],
    },
    {
        "name": "v11_b_no_resume",
        "what": "(v11) VOLUME_WHILE_PLAYING (b): the track is paused for the step but not resumed",
        "edits": [("SoundBoard.cpp",
                   "        Send(\">\");                         // resume\n        WaitForEcho('>', SFX_ECHO_TIMEOUT_MS);\n",
                   "")],
    },
    # ---- B.6: tracks
    {
        "name": "w1_no_stop_before_track",
        "what": "(w1) a track still playing is not stopped (q) before the next \"#N\" (which the board then ignores)",
        "edits": [("SoundBoard.cpp",
                   "        Send(\"q\");\n",
                   "")],
    },
    {
        "name": "w2_wrong_track_number",
        "what": "(w2) the Presentation plays track 2 instead of track 1",
        "edits": [("Config.hpp",
                   "const uint8_t TRACK_PRESENTATION = 1;",
                   "const uint8_t TRACK_PRESENTATION = 2;")],
    },
    {
        "name": "w3_skip_without_restart",
        "what": "(w3) a staff skip does not restart the sound board (the old track is not stopped by a reset)",
        "edits": [("StateMachine.cpp",
                   "        Sound.Restart();                   // then the sound board reset (stops the track), about 1.5 s\n",
                   "")],
    },
    # ---- B.6: fridge LED and UV
    {
        "name": "x1_fridge_on_after_reset",
        "what": "(x1) a staff reset (long press) does not switch the fridge LED off",
        "edits": [("StateMachine.cpp",
                   "    FridgeLight.SetBrightness(0.0f);\n    currentState->Exit();",
                   "    currentState->Exit();"),
                  ("IdleState.cpp",
                   "    UVLight.SetBrightness(0.0f);\n    FridgeLight.SetBrightness(0.0f);\n    NeoPixels.SetAll(0, 0, 255);",
                   "    UVLight.SetBrightness(0.0f);\n    NeoPixels.SetAll(0, 0, 255);")],
    },
    {
        "name": "x2_fridge_on_into_exitroom",
        "what": "(x2) the fridge LED is not switched off when the Presentation is left (schedule b: on into ExitRoom after a skip)",
        "edits": [("PresentationState.cpp",
                   "    UVLight.SetBrightness(0.0f);\n    FridgeLight.SetBrightness(0.0f);\n}",
                   "    UVLight.SetBrightness(0.0f);\n}"),
                  ("ExitRoomState.cpp",
                   "    UVLight.SetBrightness(0.0f);\n    FridgeLight.SetBrightness(0.0f);\n    NeoPixels.Ring1Fade",
                   "    UVLight.SetBrightness(0.0f);\n    NeoPixels.Ring1Fade")],
    },
    {
        "name": "x3_fridge_a_late",
        "what": "(x3) fridge LED (a) comes on 2 s late (at 24 s into the Introduction)",
        "edits": [("Config.hpp",
                   "constexpr float FRIDGE_INTRO_ON_AT_S = (float)INTRO_MS / 1000.0f - FRIDGE_ON_S;",
                   "constexpr float FRIDGE_INTRO_ON_AT_S = (float)INTRO_MS / 1000.0f - FRIDGE_ON_S + 2.0f;")],
    },
    {
        "name": "x4_fridge_b_uv_not_delayed",
        "what": "(x4) fridge schedule (b): the UV ramp is not moved 30 s later",
        "edits": [("Config.hpp",
                   "constexpr float UV_RAMP_START_S = FRIDGE_ON_S;",
                   "constexpr float UV_RAMP_START_S = 0.0f;")],
    },
    {
        "name": "x5_off_is_ocr_zero",
        "what": "(x5) off is OCR = 0 with the timer still on the pin (a one-count spike every period)",
        "edits": [("Hal.cpp",
                   "        TCCR4A = TCCR4A & (uint8_t)~connect;\n",
                   "        if (channel == DIM_UV) OCR4A = 0; else OCR4B = 0;\n        TCCR4A = TCCR4A | connect;\n")],
    },
    {
        "name": "x6_dimming_pwm_2khz",
        "what": "(x6) the dimming PWM with prescaler 8 (3.1 kHz, in the hearing range)",
        "edits": [("Hal.cpp",
                   "    TCCR4B = _BV(WGM43) | _BV(WGM42) | _BV(CS40);     // mode 14",
                   "    TCCR4B = _BV(WGM43) | _BV(WGM42) | _BV(CS41);     // mode 14")],
    },
    # ---- B.6: the minimum duty and where each fade starts
    {
        "name": "x7_duty_min_1",
        "what": "(x7) DUTY_MIN = 1: a 1-count pulse can be given to a light",
        "edits": [("Config.hpp",
                   "const uint16_t DUTY_MIN = 2;",
                   "const uint16_t DUTY_MIN = 1;")],
    },
    {
        "name": "x8_fade_starts_at_zero",
        "what": "(x8) a fade starts at 0 counts instead of at the count where the light first shows",
        "edits": [("DimmedLight.hpp",
                   "on = _firstCounts + (uint32_t)(brightness * (float)(Hal::DIM_PERIOD_COUNTS - _firstCounts) + 0.5f);",
                   "on = (uint32_t)(brightness * (float)Hal::DIM_PERIOD_COUNTS + 0.5f);")],
    },
    {
        "name": "x9_uv_fade_down_stays_at_first",
        "what": "(x9) the UV's fade down stops at its first visible count and stays there (off only as the Presentation ends); so does the fridge LED's under schedule (b)",
        "edits": [("Schedule.hpp",
                   "    if (v < 0.0f) return 0.0f;\n",
                   "    if (v <= 0.0f) return t >= offAt ? 1.0e-6f : 0.0f;\n")],
    },
    {
        "name": "x10_fridge_fade_down_stays_at_first",
        "what": "(x10) fridge schedule (a): the fade down stops at the first visible count and stays there (off only as the Presentation ends)",
        "edits": [("PresentationState.cpp",
                   "    if (f < 0.0f) f = 0.0f;\n",
                   "    if (f < 1.0e-6f) f = 1.0e-6f;\n")],
    },
    {
        "name": "x11_first_counts_swapped",
        "what": "(x11) the two lights' first visible counts are swapped (UV 2, fridge LED 13)",
        "edits": [("Config.hpp",
                   "const uint16_t UV_FIRST_LIGHT_COUNTS     = 13;\nconst uint16_t FRIDGE_FIRST_LIGHT_COUNTS = 2;\n",
                   "const uint16_t UV_FIRST_LIGHT_COUNTS     = 2;\nconst uint16_t FRIDGE_FIRST_LIGHT_COUNTS = 13;\n")],
    },
    # ---- B.6: clock and tick
    {
        "name": "y1_float_seconds_since_power_on",
        "what": "(y1) time differences are worked out as float seconds since power-on (coarse after days of uptime)",
        "edits": [("Time.hpp",
                   "\tfloat SecondsSince(uint32_t sinceMs) const { return (float)MsSince(sinceMs) / 1000.0f; }",
                   "\tfloat SecondsSince(uint32_t sinceMs) const { return (float)_nowMs / 1000.0f - (float)sinceMs / 1000.0f; }")],
    },
    {
        "name": "y2_not_wrap_safe",
        "what": "(y2) the Introduction's end is worked out as now >= start + 52 s (wrong across the millis() wrap)",
        "edits": [("IntroductionState.cpp",
                   "    if (TimeManager::Instance().MsSince(_enterMs) >= INTRO_MS)\n",
                   "    if (TimeManager::Instance().NowMs() >= _enterMs + INTRO_MS)\n")],
    },
    {
        "name": "y3_tick_2khz",
        "what": "(y3) Timer2 prescaler 32 instead of 64 (a 0.5 ms tick: 40 samples are 20 ms)",
        "edits": [("Hal.cpp",
                   "    TCCR2B = _BV(CS22);                               // clk/64",
                   "    TCCR2B = _BV(CS21) | _BV(CS20);                   // clk/64")],
    },
    # ---- B.6: EEPROM and switches
    {
        "name": "z1_visit_check_ignored",
        "what": "(z1) a visit record is taken without checking its check byte (blank records read as 4294967295)",
        "edits": [("Settings.hpp",
                   "        if (EEPROM.read(a + 4) != VisitCheck(c))\n            continue;\n",
                   "")],
    },
    {
        "name": "z2_dip_without_pullup",
        "what": "(z2) the DIP switch pins are plain inputs (no pull-up: an open switch floats)",
        "edits": [("SwitchController.hpp",
                   "            pinMode(_pins[i], INPUT_PULLUP);\n",
                   "            pinMode(_pins[i], INPUT);\n")],
    },
]

# Mutants of earlier rounds whose code no longer exists. They are not run any more.
# Retired in B.5 (folders in mutants/retired/, copied from B.5, nothing deleted):
#   g_no_sample_gap_guard     the "each gap counts at most 20 ms" rule is gone
#   k_visitor_always_listens  the visitor button is now always sampled, by the timer
#   m_hold_measured_short     the hold-length slack for slow passes is gone
#   n_light_in_reset_pass     the "buttons read since Idle began" gate is gone
# Retired in B.6 (the code they broke is not in the Mega sketch; their B.5 folders are in
# firmware_button/tests/mutants/, untouched):
#   d_sensor_polling_back     the distance sensor code (Pico pins, pulseIn) cannot be put back on the Mega sketch
#   f_original_time_hpp       the B.5 Time.hpp API (double seconds) is gone; y1 and y2 break the new clock instead
#   g_burst_calls_all_counted the minimum gap between samples is gone: the AVR merges late ticks itself (test 22)
#   o_sample_once_per_loop    the Pico repeating timer is gone; y3 breaks the Timer2 tick instead
#   v_fallback_does_not_sample, w_fallback_silent   there is no "no timer" fallback on the Mega (Timer2 is always free)
#   x_uv_pwm_1khz             analogWriteFreq is gone; x6 breaks the Timer4 frequency instead


def main():
    names = sorted(f for f in os.listdir(SKETCH) if f.endswith((".ino", ".hpp", ".h", ".cpp")))
    for m in MUTANTS:
        mdir = os.path.join(OUT, m["name"], "MagicMillipod")
        os.makedirs(mdir, exist_ok=True)
        for f in names:
            shutil.copyfile(os.path.join(SKETCH, f), os.path.join(mdir, f))
        for f in m.get("add_files", []) + m.get("replace_files", []):
            shutil.copyfile(os.path.join(ORIG, f), os.path.join(mdir, f))
        for fname, old, new in m["edits"]:
            path = os.path.join(mdir, fname)
            text = read(path)
            if text.count(old) != 1:
                sys.exit("mutant %s: text to replace found %d times in %s (need exactly 1)" % (m["name"], text.count(old), fname))
            with open(path, "w") as f:
                f.write(text.replace(old, new))
        # record the change
        diff = []
        for f in sorted(os.listdir(mdir)):
            a = read(os.path.join(SKETCH, f)).splitlines(True) if os.path.exists(os.path.join(SKETCH, f)) else []
            b = read(os.path.join(mdir, f)).splitlines(True)
            diff += list(difflib.unified_diff(a, b, "button/" + f, "mutant/" + f))
        if not diff:
            sys.exit("mutant %s is identical to the sketch" % m["name"])
        with open(os.path.join(OUT, m["name"], "mutation.diff"), "w") as f:
            f.writelines(diff)
        with open(os.path.join(OUT, m["name"], "WHAT.txt"), "w") as f:
            f.write(m["what"] + "\n")
        print("made", m["name"])


if __name__ == "__main__":
    main()
