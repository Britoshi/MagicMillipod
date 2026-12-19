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
ORIG = os.path.join(OUT, "originals")   # files copied from the original (sensor) project


def read(path):
    with open(path) as f:
        return f.read()


MUTANTS = [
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
        "what": "(c) UV is not switched off when Presentation is left",
        "edits": [("PresentationState.cpp",
                   "    Serial.println(\"[Presentation] Exited\"); \n    UVLight.SetBrightness(0.0f);\n",
                   "    Serial.println(\"[Presentation] Exited\"); \n")],
    },
    {
        "name": "d_sensor_polling_back",
        "what": "(d) the old distance-sensor polling is put back",
        "add_files": ["DistanceSensorManager.hpp", "DistanceSensorManager.cpp"],
        "edits": [("MagicMillipod.ino",
                   "#include \"SwitchController.hpp\"\n",
                   "#include \"DistanceSensorManager.hpp\"\n#include \"SwitchController.hpp\"\n"),
                  ("MagicMillipod.ino",
                   "    NeoPixels.Begin();\n",
                   "    DistanceSensorManager::Instance().Start();\n    NeoPixels.Begin();\n"),
                  ("MagicMillipod.ino",
                   "    Time.Update(now);\n",
                   "    Time.Update(now);\n    DistanceSensorManager::Instance().Update();\n")],
    },
    {
        "name": "e_exit_refires_sound",
        "what": "(e) ExitRoom fires its sound trigger again after 10 s, as the original did",
        "edits": [("ExitRoomState.hpp",
                   "    double _enterTime       = 0.0;\n",
                   "    double _enterTime       = 0.0;\n    double _lastRepeatTime  = 0.0;\n"),
                  ("ExitRoomState.cpp",
                   "    _enterTime = TimeManager::Instance().GetTime();\n",
                   "    _enterTime = TimeManager::Instance().GetTime();\n    _lastRepeatTime = _enterTime;\n"),
                  ("ExitRoomState.cpp",
                   "    double now = TimeManager::Instance().GetTime();\n\n    float t",
                   "    double now = TimeManager::Instance().GetTime();\n    if (now - _lastRepeatTime >= 10.0)\n    {\n"
                   "        _lastRepeatTime = now;\n        AdafruitAudio::Instance().PlayTrack(2);\n    }\n\n    float t")],
    },
    # ---- extra mutants, beyond the five that were asked for at first
    {
        "name": "f_original_time_hpp",
        "what": "(f) extra: the original Time.hpp (time jumps back when millis() wraps after 49.7 days)",
        "replace_files": ["Time.hpp"],
        "edits": [],
    },
    {
        "name": "g_burst_calls_all_counted",
        "what": "(g) extra: timer calls made late in one go all count as samples (no minimum time between samples)",
        "edits": [("ButtonManager.hpp",
                   "        if (_sampled && (uint32_t)(nowUs - _lastSampleUs) < MIN_SAMPLE_GAP_US)\n"
                   "            return;     // a made-up call: the pins were sampled an instant ago\n",
                   "")],
    },
    {
        "name": "h_level_triggered",
        "what": "(h) extra: the visitor button starts a show whenever it is down (no \"new press\" needed)",
        "edits": [("DebouncedButton.hpp",
                   "        bool pressed = _pressLatch;\n        _pressLatch = false;\n        return pressed;\n",
                   "        bool pressed = _pressLatch || _down;\n        _pressLatch = false;\n        return pressed;\n")],
    },
    {
        "name": "i_skip_resets_before_exit",
        "what": "(i) extra: a staff skip resets the sound board BEFORE leaving the state, as the original did (UV stays on 1 s longer)",
        "edits": [("StateMachine.cpp",
                   "        currentState->Exit();              // old state's lights and UV go off first\n"
                   "        AdafruitAudio::Instance().Reset(); // then the 1 s sound board reset\n",
                   "        AdafruitAudio::Instance().Reset();\n        currentState->Exit();\n")],
    },
    # ---- the white light (FIX 1)
    {
        "name": "j_light_before_reset",
        "what": "(j) FIX 1 undone: ring 3 turns white before the 1 s sound-board reset, as it did",
        "edits": [("IdleState.cpp",
                   "    UVLight.SetBrightness(0.0f);\n    AdafruitAudio::Instance().Reset();\n    // Ring 3",
                   "    UVLight.SetBrightness(0.0f);\n    NeoPixels.Ring3SetAll(255, 255, 255);\n    _ready = true;\n"
                   "    AdafruitAudio::Instance().Reset();\n    // Ring 3")],
    },
    {
        "name": "k_press_in_progress_counts",
        "what": "(k) a visitor press still being debounced when ring 3 turns white counts (a press begun up to 40 ms before the light starts the show)",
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
    # ---- the button timer: the four that were asked for
    {
        "name": "o_sample_once_per_loop",
        "what": "(o) ASKED FOR: timer sampling replaced by sampling once per loop() pass (same rule of 40 samples)",
        "edits": [("ButtonManager.hpp",
                   "        _timerRunning = add_repeating_timer_us(-(int64_t)SAMPLE_PERIOD_US, OnTimer, this, &_timer);\n"
                   "        if (!_timerRunning)\n"
                   "            Serial.println(\"[Buttons] No timer free: the buttons are read once per loop() pass instead\");\n",
                   "        _timerRunning = false;\n")],
    },
    {
        "name": "p_threshold_3",
        "what": "(p) ASKED FOR: the threshold of 40 samples changed to 3",
        "edits": [("DebouncedButton.hpp",
                   "static const uint8_t DEBOUNCE_SAMPLES = 40;",
                   "static const uint8_t DEBOUNCE_SAMPLES = 3;")],
    },
    {
        "name": "q_latch_not_cleared_at_light",
        "what": "(q) ASKED FOR: the visitor press latch is not cleared when ring 3 turns white",
        "edits": [("DebouncedButton.hpp",
                   "        _pressLatch = false;\n        if (!_down && _run > 0)\n",
                   "        if (!_down && _run > 0)\n")],
    },
    {
        "name": "r_callback_only_gp14",
        "what": "(r) ASKED FOR: the timer callback samples only GP14 (the staff button on GP15 is never sampled)",
        "edits": [("ButtonManager.hpp",
                   "        _visitor.Sample(nowMs);\n        _staff.Sample(nowMs);\n",
                   "        _visitor.Sample(nowMs);\n")],
    },
    # ---- the button timer: extra
    {
        "name": "s_staff_release_kept_at_light",
        "what": "(s) extra: a staff release counted while ring 3 was off is not forgotten when it turns white",
        "edits": [("ButtonManager.hpp",
                   "        _visitor.ForgetPress();\n        _staff.ForgetRelease();\n",
                   "        _visitor.ForgetPress();\n")],
    },
    {
        "name": "t_callback_writes_led",
        "what": "(t) extra: the timer callback does more than read pins (it writes the on-board LED)",
        "edits": [("ButtonManager.hpp",
                   "        static_cast<ButtonManager *>(timer->user_data)->SampleBoth();\n",
                   "        digitalWrite(LED_BUILTIN, HIGH);\n"
                   "        static_cast<ButtonManager *>(timer->user_data)->SampleBoth();\n")],
    },
    {
        "name": "v_fallback_does_not_sample",
        "what": "(v) extra: with no timer the buttons are not read at all (Poll() does nothing)",
        "edits": [("ButtonManager.hpp",
                   "        if (!_timerRunning)\n            SampleBoth();\n",
                   "")],
    },
    {
        "name": "w_fallback_silent",
        "what": "(w) extra: with no timer nothing is printed on Serial",
        "edits": [("ButtonManager.hpp",
                   "        if (!_timerRunning)\n"
                   "            Serial.println(\"[Buttons] No timer free: the buttons are read once per loop() pass instead\");\n",
                   "")],
    },
    # ---- the UV PWM above hearing (B.5, tests/sim/UV_AUDIO_NOISE.md)
    {
        "name": "x_uv_pwm_1khz",
        "what": "(x) the UV PWM back at 1 kHz (heard as a whine in the speaker during the fades)",
        "edits": [("UVLightController.hpp",
                   "        analogWriteFreq(25000);\n",
                   "        analogWriteFreq(1000);\n")],
    },
]

# Mutants of earlier rounds whose code no longer exists. Their folders were
# MOVED to mutants/retired/ (nothing deleted) and are not run any more:
#   g_no_sample_gap_guard     the "each gap counts at most 20 ms" rule is gone
#   k_visitor_always_listens  the visitor button is now always sampled, by the timer
#   m_hold_measured_short     the hold-length slack for slow passes is gone
#   n_light_in_reset_pass     the "buttons read since Idle began" gate is gone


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
