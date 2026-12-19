# Mutant results

Each mutant is the button sketch with one deliberate breakage (see mutation.diff in its folder).
The same tests were run against it. A test "catches" a mutant when it passes on the good
sketch and fails on the mutant.

Good sketch: 61 tests pass.

Test ids are the part of the test name before the first underscore (07c-25ms = test 07c with 25 ms loop passes).

| Mutant | What was broken | Tests that caught it |
|---|---|---|
| a_no_idle_check | (a) the "Idle only" check on the visitor button is removed (StartShow() starts from any state, and loop() takes a press in every state) | 05, 13c, 13d, 13e |
| b_no_debounce | (b) the debounce is removed (a button counts on the first sample at the new level) | 02, 06, 07, 07b, 07c, 08, 09b, 10, 11b, 11c, 12, 13, 13b-0ms, 13b-1ms, 13b-50ms, 13b-500ms, 13b-sweep, 13c, 13d, 13e, 21, 22, 19-0.25ms, 19-1ms, 19-5ms, 19-25ms, 19-30ms, 19-50ms, 19-100ms, 07-1ms, 07-5ms, 07-25ms, 07-30ms, 07-50ms, 07-100ms, 07b-1ms, 07b-5ms, 07b-25ms, 07b-30ms, 07b-50ms, 07b-100ms, 07c-1ms, 07c-5ms, 07c-25ms, 07c-30ms, 07c-50ms, 07c-100ms |
| c_uv_left_on | (c) UV is not switched off when Presentation is left | 04, 08, 09b, 12, 13b-0ms, 13b-1ms, 13b-50ms, 13b-500ms, 13c, 13d, 20, 21, 22, 19-0.25ms, 19-1ms, 19-5ms, 19-25ms, 19-30ms, 19-50ms, 19-100ms, 07c-50ms, 07c-100ms |
| d_sensor_polling_back | (d) the old distance-sensor polling is put back | 01, 02, 03, 04, 05, 06, 07b, 07c, 08, 09, 09b, 10, 11, 11b, 11d, 13, 13b-0ms, 13b-1ms, 13b-50ms, 13b-500ms, 13b-sweep, 13c, 13d, 13e, 14, 17, 20, 21, 22, 19-0.25ms, 19-1ms, 19-5ms, 19-25ms, 19-30ms, 19-50ms, 19-100ms, 07b-1ms, 07b-5ms, 07b-25ms, 07b-30ms, 07b-50ms, 07b-100ms, 07c-1ms, 07c-5ms, 07c-25ms, 07c-30ms, 07c-50ms, 07c-100ms |
| e_exit_refires_sound | (e) ExitRoom fires its sound trigger again after 10 s, as the original did | 03, 04, 05, 06, 07b, 10, 11, 11b, 11d, 17, 19-0.25ms, 19-1ms, 19-5ms, 19-25ms, 19-30ms, 19-50ms, 19-100ms, 07b-1ms, 07b-5ms, 07b-25ms, 07b-30ms, 07b-50ms, 07b-100ms |
| f_original_time_hpp | (f) extra: the original Time.hpp (time jumps back when millis() wraps after 49.7 days) | 11, 11d |
| g_burst_calls_all_counted | (g) extra: timer calls made late in one go all count as samples (no minimum time between samples) | 21, 22 |
| h_level_triggered | (h) extra: the visitor button starts a show whenever it is down (no "new press" needed) | 05, 06, 13c, 13d, 15, 21 |
| i_skip_resets_before_exit | (i) extra: a staff skip resets the sound board BEFORE leaving the state, as the original did (UV stays on 1 s longer) | 08 |
| j_light_before_reset | (j) FIX 1 undone: ring 3 turns white before the 1 s sound-board reset, as it did | 05, 13, 13b-0ms, 13b-1ms, 13b-50ms, 13b-500ms, 13b-sweep, 13c, 13d, 13e |
| k_press_in_progress_counts | (k) a visitor press still being debounced when ring 3 turns white counts (a press begun up to 40 ms before the light starts the show) | 13d |
| l_start_without_light | (l) StartShow() only checks for Idle, not for the light being on | 13c, 13e |
| m_hold_includes_debounce | (m) the length of a staff press is measured 40 ms too long (a 0.99 s hold counts as a long press) | 19-0.25ms, 19-1ms, 19-5ms, 19-25ms, 19-30ms, 19-50ms, 19-100ms |
| o_sample_once_per_loop | (o) ASKED FOR: timer sampling replaced by sampling once per loop() pass (same rule of 40 samples) | 02, 07c, 13b-0ms, 13b-1ms, 13b-50ms, 13b-500ms, 13d, 13e, 14, 20, 21, 22, 19-5ms, 19-25ms, 19-30ms, 19-50ms, 19-100ms, 07-5ms, 07-25ms, 07-30ms, 07-50ms, 07-100ms, 07b-5ms, 07b-25ms, 07b-30ms, 07b-50ms, 07b-100ms, 07c-1ms, 07c-5ms, 07c-25ms, 07c-30ms, 07c-50ms, 07c-100ms |
| p_threshold_3 | (p) ASKED FOR: the threshold of 40 samples changed to 3 | 02, 07, 07b, 07c, 08, 10, 11b, 13b-0ms, 13b-1ms, 13b-50ms, 13b-500ms, 13b-sweep, 13c, 13e, 21, 22, 19-0.25ms, 19-1ms, 19-5ms, 19-25ms, 19-30ms, 19-50ms, 19-100ms, 07-1ms, 07-5ms, 07-25ms, 07-30ms, 07-50ms, 07-100ms, 07b-1ms, 07b-5ms, 07b-25ms, 07b-30ms, 07b-50ms, 07b-100ms, 07c-1ms, 07c-5ms, 07c-25ms, 07c-30ms, 07c-50ms, 07c-100ms |
| q_latch_not_cleared_at_light | (q) ASKED FOR: the visitor press latch is not cleared when ring 3 turns white | 05, 13c, 13d |
| r_callback_only_gp14 | (r) ASKED FOR: the timer callback samples only GP14 (the staff button on GP15 is never sampled) | 04, 07b, 07c, 08, 09, 09b, 11c, 12, 13, 13b-0ms, 13b-1ms, 13b-50ms, 13b-500ms, 13b-sweep, 13c, 13d, 13e, 14, 20, 21, 22, 19-0.25ms, 19-1ms, 19-5ms, 19-25ms, 19-30ms, 19-50ms, 19-100ms, 07b-1ms, 07b-5ms, 07b-25ms, 07b-30ms, 07b-50ms, 07b-100ms, 07c-1ms, 07c-5ms, 07c-25ms, 07c-30ms, 07c-50ms, 07c-100ms |
| s_staff_release_kept_at_light | (s) extra: a staff release counted while ring 3 was off is not forgotten when it turns white | 13c |
| t_callback_writes_led | (t) extra: the timer callback does more than read pins (it writes the on-board LED) | 01, 02, 03, 04, 05, 06, 07, 07b, 07c, 08, 09, 09b, 10, 11, 11b, 11c, 11d, 12, 13, 13b-0ms, 13b-1ms, 13b-50ms, 13b-500ms, 13b-sweep, 13c, 13d, 13e, 14, 15, 16, 17, 18, 20, 22, 23, 19-0.25ms, 19-1ms, 19-5ms, 19-25ms, 19-30ms, 19-50ms, 19-100ms, 07-1ms, 07-5ms, 07-25ms, 07-30ms, 07-50ms, 07-100ms, 07b-1ms, 07b-5ms, 07b-25ms, 07b-30ms, 07b-50ms, 07b-100ms, 07c-1ms, 07c-5ms, 07c-25ms, 07c-30ms, 07c-50ms, 07c-100ms |
| v_fallback_does_not_sample | (v) extra: with no timer the buttons are not read at all (Poll() does nothing) | 21 |
| w_fallback_silent | (w) extra: with no timer nothing is printed on Serial | 21 |
| x_uv_pwm_1khz | (x) the UV PWM back at 1 kHz (heard as a whine in the speaker during the fades) | 04, 23 |

Every mutant was caught by at least one test.
