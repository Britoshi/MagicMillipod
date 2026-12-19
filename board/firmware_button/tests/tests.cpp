// Host tests for the button version of the MagicMillipod sketch.
// Each test runs in its own process (the sketch keeps global state), so the
// program runs ONE test per start: mm_tests <name>. run_tests.sh runs them all.
#include "harness.h"
#include "UVLightController.hpp"   // the sketch's own UV controller (test 23 calls it directly)

#include <algorithm>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <set>
#include <string>
#include <unistd.h>
#include <vector>

typedef unsigned long long ull;

// UV dimming PWM: above hearing (tests/sim/UV_AUDIO_NOISE.md: at 1 kHz it was heard in the speaker). 20 kHz is the top
// of hearing; 40 kHz keeps Q2's switching loss (it grows with the frequency) near the 25 kHz the board was checked at.
static const uint32_t UV_PWM_MIN_HZ = 20000;
static const uint32_t UV_PWM_MAX_HZ = 40000;

// ------------------------------------------------------------------ small helpers
static std::string ring_text(int pin)
{
    fake::Ring *r = fake::ring_on_pin(pin);
    if (!r) return "no ring on this pin";
    bool same = true;
    for (int i = 1; i < r->n; i++)
        for (int c = 0; c < 3; c++)
            if (r->shown_raw[i * 3 + c] != r->shown_raw[c]) same = false;
    char b[160];
    if (same) {
        if (r->shown_raw[0] == 0 && r->shown_raw[1] == 0 && r->shown_raw[2] == 0)
            snprintf(b, sizeof b, "off");
        else
            snprintf(b, sizeof b, "all %d pixels (%d,%d,%d), sent as (%d,%d,%d) after the brightness cap", r->n,
                     r->shown_raw[0], r->shown_raw[1], r->shown_raw[2], r->shown[0], r->shown[1], r->shown[2]);
    } else {
        snprintf(b, sizeof b, "mixed colours");
    }
    return b;
}

// true if any pixel of the ring shows a white or grey (r = g = b, not 0)
static bool ring_any_white(int pin)
{
    fake::Ring *r = fake::ring_on_pin(pin);
    if (!r) return false;
    for (int i = 0; i < r->n; i++) {
        int a = r->shown_raw[i * 3], b = r->shown_raw[i * 3 + 1], c = r->shown_raw[i * 3 + 2];
        if (a == b && b == c && a > 0) return true;
    }
    return false;
}

// n presses in a row, each low_us long with high_us between them
static uint64_t burst(uint8_t pin, uint64_t t, int n, uint64_t low_us, uint64_t high_us, uint64_t bounce_us)
{
    for (int k = 0; k < n; k++) {
        press(pin, t, low_us, bounce_us);
        t += low_us + high_us;
    }
    return t;
}

static uint64_t glitch_train(uint8_t pin, uint64_t t, int n, uint64_t low_us, const std::vector<uint64_t> &gaps_ms)
{
    for (int k = 0; k < n; k++) {
        glitch(pin, t, low_us);
        t += low_us + gaps_ms[k % gaps_ms.size()] * 1000ull;
    }
    return t;
}

// Presses the staff button for hold_us, checks nothing happens while it is
// down, then checks the state within 100 ms of the release.
// Returns the time the button was fully released.
static uint64_t staff_press(uint64_t hold_us, St expect, const char *what)
{
    uint64_t t0  = fake::now_us + MS(10);
    uint64_t rel = press(GP_STAFF, t0, hold_us);
    size_t   n0  = sim.changes.size();
    St       before = sim.state;
    sim.run_until(t0 + hold_us);
    CHECK(sim.changes.size() == n0, "%s: the state changed (%s -> %s) while the staff button was still held down",
          what, st_name(before), st_name(sim.state));
    sim.run_until(rel + MS(100));
    CHECK(sim.state == expect, "%s: state is %s within 100 ms of letting go, expected %s", what, st_name(sim.state), st_name(expect));
    if (expect != before && sim.changes.size() > n0) {
        const Change &c = sim.changes.back();
        CHECK(c.t_us >= rel && c.t_us <= rel + MS(100), "%s: the change came %.1f ms after release, expected 0 to 100 ms",
              what, ((double)c.t_us - (double)rel) / 1e3);
    }
    return rel;
}

// ====================================================================== 01
static void t01()
{
    sim.step_us = 1000;
    sim.boot();
    info("setup() returned after %.3f s of fake time, state = %s", sim.setup_end_us / 1e6, st_name(sim.state));
    CHECK(sim.state == ST_IDLE, "state after setup() is %s, expected Idle", st_name(sim.state));

    sim.run_for(3600.0);

    CHECK(sim.changes.empty(), "%zu state change(s) with no input; first %s -> %s at %.3f s", sim.changes.size(),
          sim.changes.empty() ? "" : st_name(sim.changes[0].from), sim.changes.empty() ? "" : st_name(sim.changes[0].to),
          sim.changes.empty() ? 0.0 : sim.changes[0].t_us / 1e6);
    CHECK(sim.state == ST_IDLE, "state after one hour is %s, expected Idle", st_name(sim.state));

    for (uint8_t pin : {GP_T0, GP_T1, GP_T2}) {
        auto p = pulses(pin);
        CHECK(p.empty(), "sound trigger GP%d went LOW %zu time(s); first at %.3f s for %.1f ms", pin, p.size(),
              p.empty() ? 0.0 : p[0].start / 1e6, p.empty() ? 0.0 : p[0].dur() / 1e3);
        info("GP%d: 0 trigger pulses; %zu zero-length LOW blip(s) from pinMode() at start-up", pin, lows(pin).size() - p.size());
    }
    auto rst = pulses(GP_RST);
    for (const Low &l : rst)
        CHECK(l.start < sim.setup_end_us, "reset pulse on GP5 after start-up, at %.3f s", l.start / 1e6);
    info("GP5 (reset): %zu LOW pulse(s) of 10 ms, all inside setup()", rst.size());

    CHECK(mon.uv_max_duty == 0, "UV duty reached %d, expected 0 the whole time", mon.uv_max_duty);
    CHECK(mon.uv_violations == 0, "UV was on outside Presentation");
    CHECK(visit_count() == 0, "visit counter is %u, expected 0", visit_count());
    CHECK(fake::pulse_in_calls == 0, "pulseIn() was called %llu times", (ull)fake::pulse_in_calls);
    info("%llu loop() passes in one hour; UV pin written %llu times, always 0", (ull)sim.passes, (ull)fake::pins[GP_UV].analogCalls);
}

// ====================================================================== 02
static void t02()
{
    sim.boot();
    for (uint64_t step : {50ull, 250ull, 1000ull, 5000ull, 15000ull}) {
        sim.step_us = step;
        sim.run_for(2.0);
        CHECK(sim.state == ST_IDLE, "not in Idle before the press (loop pass %llu us)", (ull)step);
        if (sim.state != ST_IDLE) return;

        size_t   n0 = sim.changes.size();
        uint64_t t0 = fake::now_us + MS(10);
        press(GP_VISITOR, t0, MS(150), MS(5));         // 5 ms of bounce on press and on release
        bool ok = sim.run_until_state(ST_INTRO, 1.0);
        CHECK(ok, "loop pass %llu us: the press did not start the show", (ull)step);
        if (!ok) return;
        double lat_ms = ((double)sim.changes.back().t_us - (double)t0) / 1e3;
        info("loop pass %4llu us: show started %.1f ms after first contact", (ull)step, lat_ms);
        CHECK(lat_ms <= 100.0, "loop pass %llu us: show started %.1f ms after first contact, limit 100 ms", (ull)step, lat_ms);
        CHECK(lat_ms >= 40.0, "loop pass %llu us: show started only %.1f ms after first contact: the 40 ms debounce did not happen", (ull)step, lat_ms);

        bool back = sim.run_until_state(ST_IDLE, 200.0);
        CHECK(back, "loop pass %llu us: show did not finish", (ull)step);
        if (!back) return;
        ShowSig s = show_sig(n0);
        CHECK(s.ok, "loop pass %llu us: %s", (ull)step, s.why.c_str());
        auto p = pulses(GP_T0, t0, s.t_idle_end + 1);
        CHECK(p.size() == 1, "loop pass %llu us: GP4 (trigger 0) went LOW %zu times, expected exactly once", (ull)step, p.size());
        if (p.size() >= 1) {
            CHECK(p[0].dur() >= MS(195) && p[0].dur() <= MS(205), "loop pass %llu us: GP4 pulse is %.1f ms, expected about 200", (ull)step, p[0].dur() / 1e3);
            CHECK(p[0].start <= t0 + MS(120), "loop pass %llu us: GP4 pulse starts %.1f ms after first contact", (ull)step, (p[0].start - t0) / 1e3);
        }
        CHECK(count_changes_to(ST_INTRO, n0) == 1, "loop pass %llu us: %d shows started from one press", (ull)step, count_changes_to(ST_INTRO, n0));
    }
    CHECK(visit_count() == 5, "visit counter is %u after 5 presses, expected 5", visit_count());
}

// ====================================================================== 03
static void t03()
{
    sim.boot();
    sim.run_for(2.0);
    long i = start_show();
    if (i < 0) return;
    bool back = sim.run_until_state(ST_IDLE, 200.0);
    CHECK(back, "the show did not return to Idle within 200 s (state %s)", st_name(sim.state));
    if (!back) return;

    ShowSig s = show_sig((size_t)i);
    check_nominal_show(s, "show");
    if (s.ok) {
        double a = (s.t_pres - s.t_intro) / 1e6, b = (s.t_exit - s.t_intro) / 1e6, c = (s.t_idle - s.t_intro) / 1e6;
        info("state changes %.3f s, %.3f s and %.3f s after the start (nominal 52, 173, 183)", a, b, c);
        info("state lengths: Introduction %.3f s, Presentation %.3f s, ExitRoom %.3f s", s.d_intro(), s.d_pres(), s.d_exit());
        // Each state times itself from its own start and is checked every 250 ms,
        // so each one may run up to 250 ms (plus one pass) long and the lateness adds up.
        const double slack = 0.25 + (sim.step_us + 1000) / 1e6;
        const double res   = CLOCK_RES_US / 1e6;   // the sketch's clock counts whole milliseconds
        CHECK(a >= 52.0 - res && a <= 52.0 + slack, "1st change at %.4f s, expected 52.000 to %.3f", a, 52.0 + slack);
        CHECK(b >= 173.0 - res && b <= 173.0 + 2 * slack, "2nd change at %.4f s, expected 173.000 to %.3f", b, 173.0 + 2 * slack);
        CHECK(c >= 183.0 - res && c <= 183.0 + 3 * slack, "3rd change at %.4f s, expected 183.000 to %.3f", c, 183.0 + 3 * slack);
        for (const Pulse &p : s.sound)
            info("GP%d LOW for %.0f ms at %.3f s after the start", p.pin, p.dur_us / 1e3, p.rel_us / 1e6);
        CHECK(pulses(GP_T1, s.t_intro, s.t_idle_end + 1).size() == 1, "GP2 (trigger 1) did not fire exactly once");
        CHECK(pulses(GP_T2, s.t_intro, s.t_idle_end + 1).size() == 1, "GP3 (trigger 2) did not fire exactly once");
    }

    sim.run_for(60.0);
    CHECK(sim.state == ST_IDLE, "one minute after the show the state is %s, expected Idle", st_name(sim.state));
    CHECK(count_changes_to(ST_INTRO) == 1, "%d shows ran, expected 1", count_changes_to(ST_INTRO));
    CHECK(visit_count() == 1, "visit counter is %u, expected 1", visit_count());
}

// ====================================================================== 04
static void t04()
{
    sim.boot();
    sim.run_for(1.0);

    // (a) one whole show
    long i = start_show();
    if (i < 0) return;
    bool back = sim.run_until_state(ST_IDLE, 200.0);
    CHECK(back, "show did not finish");
    if (!back) return;
    ShowSig s = show_sig((size_t)i);
    check_nominal_show(s, "full show");
    info("UV in Presentation: first on %.3f s, 255 at %.3f s, starts to fall %.3f s, 0 at %.3f s; peak duty %d",
         s.uv_first_on / 1e6, s.uv_full / 1e6, s.uv_fall / 1e6, s.uv_off / 1e6, s.uv_max);
    info("worst distance from a straight ramp: %.1f duty counts", s.uv_ramp_worst_err);
    CHECK(fake::pwm_freq >= UV_PWM_MIN_HZ && fake::pwm_freq <= UV_PWM_MAX_HZ && fake::pwm_range == 255,
          "PWM set to %u Hz, range %u; expected %u to %u Hz (above hearing, test 23), range 255",
          fake::pwm_freq, fake::pwm_range, UV_PWM_MIN_HZ, UV_PWM_MAX_HZ);

    // (b) staff short press skips out of Presentation while UV is at full
    sim.run_for(2.0);
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach Presentation");
    sim.run_for(30.0);
    CHECK(uv_duty() == 255, "UV duty 30 s into Presentation is %d, expected 255", uv_duty());
    press(GP_STAFF, fake::now_us + MS(10), MS(200));
    CHECK(sim.run_until_state(ST_EXIT, 3.0), "staff short press did not skip to ExitRoom");
    CHECK(uv_duty() == 0, "UV duty is %d right after the skip to ExitRoom, expected 0", uv_duty());
    sim.run_for(5.0);
    CHECK(uv_duty() == 0, "UV duty is %d during ExitRoom after a skip, expected 0", uv_duty());
    CHECK(sim.run_until_state(ST_IDLE, 20.0), "did not return to Idle");

    // (c) staff long press out of Presentation while UV is at full
    sim.run_for(2.0);
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach Presentation");
    sim.run_for(30.0);
    CHECK(uv_duty() == 255, "UV duty 30 s into Presentation is %d, expected 255", uv_duty());
    press(GP_STAFF, fake::now_us + MS(10), MS(1300));
    CHECK(sim.run_until_state(ST_IDLE, 3.0), "staff long press did not return to Idle");
    CHECK(uv_duty() == 0, "UV duty is %d right after the long press, expected 0", uv_duty());
    sim.run_for(5.0);

    CHECK(mon.uv_violations == 0, "UV was on outside Presentation at %llu recorded instants; first at %.3f s in %s with duty %d",
          (ull)mon.uv_violations, mon.uv_first_t_us / 1e6, st_name(mon.uv_first_state), mon.uv_first_duty);
    info("rule \"UV is 0 unless the state is Presentation\" checked at %llu instants", (ull)mon.checks);
}

// ====================================================================== 05
static void t05()
{
    sim.boot();
    sim.run_for(1.0);

    // reference: a show nobody disturbs
    long ia = start_show();
    if (ia < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "reference show did not finish");
    ShowSig a = show_sig((size_t)ia);
    check_nominal_show(a, "reference show");
    sim.run_for(2.0);
    uint32_t visits0 = visit_count();

    // the same show with the visitor button being pressed all through it
    long ib = start_show();
    if (ib < 0) return;
    uint64_t t = sim.changes[(size_t)ib].t_us;
    press(GP_VISITOR, t + SEC(5), MS(150));                            // Introduction: one press
    burst(GP_VISITOR, t + SEC(10), 50, MS(60), MS(60), MS(2));         //               50 rapid presses
    press(GP_VISITOR, t + SEC(57), MS(150));                           // Presentation: one press
    burst(GP_VISITOR, t + SEC(70), 50, MS(60), MS(60), MS(2));         //               50 rapid presses
    press(GP_VISITOR, t + SEC(120), SEC(3));                           //               one 3 s hold
    press(GP_VISITOR, t + SEC(174), MS(150));                          // ExitRoom:     one press
    burst(GP_VISITOR, t + SEC(175), 50, MS(60), MS(60), MS(2));        //               50 rapid presses
    press(GP_VISITOR, t + SEC(182.5), SEC(5));                         // pressed in ExitRoom, still down 4 s into Idle
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "disturbed show did not finish");
    ShowSig b = show_sig((size_t)ib);
    check_nominal_show(b, "disturbed show");
    check_same_show(a, b, MS(2), "disturbed show against the reference");
    if (a.ok && b.ok)
        info("reference %.3f / %.3f / %.3f s, disturbed %.3f / %.3f / %.3f s, %zu and %zu sound-line pulses",
             a.d_intro(), a.d_pres(), a.d_exit(), b.d_intro(), b.d_pres(), b.d_exit(), a.sound.size(), b.sound.size());

    sim.run_until(t + SEC(200));
    CHECK(sim.state == ST_IDLE, "state is %s after the disturbed show, expected Idle", st_name(sim.state));
    CHECK(count_changes_to(ST_INTRO) == 2, "%d shows started, expected 2 (the reference and the disturbed one)", count_changes_to(ST_INTRO));
    CHECK(visit_count() == visits0 + 1, "visit counter rose by %u, expected 1", visit_count() - visits0);

    // and the button still works for the next visitor
    long ic = start_show();
    CHECK(ic >= 0, "a fresh press after all that did not start a show");
}

// ====================================================================== 06
static void t06()
{
    sim.boot();
    sim.run_for(2.0);
    uint64_t t0  = fake::now_us + MS(10);
    uint64_t rel = press(GP_VISITOR, t0, SEC(1800));     // held down for 30 minutes
    sim.run_until(rel + SEC(60));

    int shows = count_changes_to(ST_INTRO);
    CHECK(shows == 1, "%d show(s) started while the button was held for 30 minutes, expected exactly 1", shows);
    CHECK(visit_count() == 1, "visit counter is %u, expected 1", visit_count());
    CHECK(sim.state == ST_IDLE, "state is %s, expected Idle", st_name(sim.state));
    long i = last_change_to(ST_INTRO);
    if (shows == 1 && i >= 0) check_nominal_show(show_sig((size_t)i), "the one show");
    info("button held from %.3f s to %.3f s: %d show", t0 / 1e6, rel / 1e6, shows);

    // after the release, a new press starts a new show
    long j = start_show();
    CHECK(j >= 0 && count_changes_to(ST_INTRO) == 2, "after release and a new press, %d shows in total, expected 2", count_changes_to(ST_INTRO));
}

// ====================================================================== 07
// slow_us = 0: the three fast loop speeds. Otherwise every loop() pass takes
// slow_us of fake time, from power-on.
static void t07_at(uint64_t slow_us)
{
    if (slow_us) sim.step_us = slow_us;
    sim.boot();
    sim.run_for(1.0);
    const std::vector<uint64_t> steps = slow_us ? std::vector<uint64_t>{slow_us} : std::vector<uint64_t>{50, 250, 1000};
    for (uint64_t step : steps) {
        sim.step_us = step;
        uint64_t t = fake::now_us + MS(10);
        t = glitch_train(GP_VISITOR, t, 1000, MS(1), {1, 2, 3, 7, 19, 39, 41, 97});
        t = glitch_train(GP_VISITOR, t + MS(50), 1000, MS(5), {1, 5, 6, 13, 35, 45, 120});
        sim.run_until(t + SEC(1));
        CHECK(sim.changes.empty(), "loop pass %llu us: 1000 x 1 ms and 1000 x 5 ms glitches started a show at %.3f s; last reads of GP14: %s",
              (ull)step, sim.changes.empty() ? 0.0 : sim.changes[0].t_us / 1e6, sim.visitor_reads_text().c_str());
        if (!sim.changes.empty()) return;
        info("loop pass %6llu us: 1000 x 1 ms and 1000 x 5 ms LOW glitches, no show", (ull)step);
    }
    // just under the debounce time: 35 ms lows do nothing either.
    // (The same glitches at every loop speed: nothing is made easier for the slow ones.)
    if (!slow_us) sim.step_us = 250;
    const std::vector<uint64_t> gaps = {30, 100};
    uint64_t t = glitch_train(GP_VISITOR, fake::now_us + MS(10), 20, MS(35), gaps);
    sim.run_until(t + SEC(1));
    CHECK(sim.changes.empty(), "20 x 35 ms glitches started a show; last reads of GP14: %s", sim.visitor_reads_text().c_str());
    CHECK(pulses(GP_T0).empty() && pulses(GP_T1).empty() && pulses(GP_T2).empty(), "a sound trigger fired during the noise");
    CHECK(visit_count() == 0, "visit counter is %u, expected 0", visit_count());
    if (!sim.changes.empty()) return;
    info("20 x 35 ms lows, %llu and %llu ms apart: no show", (ull)gaps[0], (ull)gaps[1]);
    // test set-up: the noise really did come close to the limit of 40 reads in a row
    info("longest run of LOW reads of GP14 during all this noise: %d (40 would be a press)", sim.visitor_model.max_low_run);
    CHECK(sim.visitor_model.max_low_run >= 34 && sim.visitor_model.max_low_run <= 36,
          "test set-up: the longest run of LOW reads was %d, expected 35 (the sketch is not reading GP14 once a millisecond)", sim.visitor_model.max_low_run);

    // and the button is not dead: one clean 60 ms press starts the show, at every loop speed
    const uint64_t clean = MS(60);
    glitch(GP_VISITOR, fake::now_us + MS(10), clean);
    CHECK(sim.run_until_state(ST_INTRO, 1.0), "a clean %.0f ms press after the noise did not start the show", clean / 1e3);
}
static void t07() { t07_at(0); }

// ====================================================================== 07b
static std::vector<std::pair<uint64_t, std::string>> g_show_starts;   // every start of a show, with the last reads of GP14
static void note_show_start()
{
    if (sim.state == ST_INTRO && sim.pass_before != ST_INTRO)
        g_show_starts.push_back({sim.last_pass_start_us, sim.visitor_reads_text()});
}

static void t07b_at(uint64_t slow_us)
{
    if (slow_us) sim.step_us = slow_us;
    sim.on_pass = note_show_start;
    sim.boot();
    sim.run_for(1.0);
    const int shows = 8;
    // noise on the visitor line for the whole run: LOW 5 ms, then HIGH 5, 7 or 11 ms
    glitch_train(GP_VISITOR, fake::now_us + MS(10), 210000, MS(5), {5, 7, 11});
    std::vector<uint64_t> staff_t;          // when staff pressed
    bool clean = true;
    for (int k = 0; k < shows && clean; k++) {
        if (sim.state != ST_IDLE) { clean = false; break; }           // a show the noise started is running
        staff_t.push_back(fake::now_us + MS(20));
        long i = start_show(GP_STAFF);                     // staff starts each show
        if (i < 0) { clean = false; break; }
        if (sim.changes[(size_t)i].t_us < staff_t.back() + tap_len()) { clean = false; break; }   // started before staff let go
        bool back = sim.run_until_state(ST_IDLE, 200.0);
        CHECK(back, "show %d did not finish", k + 1);
        if (!back) { clean = false; break; }
        char label[32];
        snprintf(label, sizeof label, "show %d", k + 1);
        check_nominal_show(show_sig((size_t)i), label);
        sim.run_for(3.0);
    }
    // every show must have been started by a staff press (it starts when the press is let go)
    int by_noise = 0;
    for (auto &st : g_show_starts) {
        bool by_staff = false;
        for (uint64_t ts : staff_t)
            if (st.first >= ts + tap_len() && st.first <= ts + tap_len() + SEC(1)) by_staff = true;   // on letting go
        if (by_staff) continue;
        if (by_noise++ < 3)
            fail("noise on GP14 started a show at %.4f s (loop() pass %.2f ms). The last reads of GP14 were: %s",
                 st.first / 1e6, sim.step_us / 1e3, st.second.c_str());
    }
    CHECK(by_noise == 0, "%d show(s) were started by the noise, not by staff (the test stops at the first)", by_noise);
    if (clean) {
        CHECK(count_changes_to(ST_INTRO) == shows, "%d shows started, expected %d (noise must not start any)", count_changes_to(ST_INTRO), shows);
        CHECK(visit_count() == (uint32_t)shows, "visit counter is %u, expected %d", visit_count(), shows);
    }
    if (g_failures == 0) info("%d staff-started shows with constant noise on GP14: no extra show", shows);
}
static void t07b() { t07b_at(0); }

// ====================================================================== 07c
// The debounce rule itself, on both buttons and both edges: a button changes
// state at the 40th sample in a row at the new level, never sooner.
// 39 samples LOW and then one HIGH are nothing. 40 are a press.
// The pulses are placed against the sketch's own 1 ms timer so that they get
// exactly 39 or 40 samples, and the harness's own count of the reads confirms
// that they did.
//
// History: test 07c used to put a glitch each side of a busy loop() pass,
// because the buttons were read by loop() and a busy pass left a gap in the
// reads. With the timer there is no such gap. Parts B and D (a glitch each
// side of a 1 s stall) are kept; test 22 does the same around the one gap that
// is left, the time interrupts are off while the visit count is saved.
static bool exact_pulse(uint8_t pin, int n, int level, const char *what, std::pair<uint64_t, uint64_t> *out = nullptr)
{
    auto p = level_for_samples(pin, fake::now_us + MS(20), n, level);
    if (out) *out = p;
    sim.run_until(p.second + MS(5));
    const Sim::PinModel &m = sim.model(pin);
    int got = level ? m.last_high_run : m.last_low_run;
    CHECK(got == n, "%s, test set-up: the pulse got %d samples, meant to get exactly %d; last reads of GP%d: %s", what, got, n, pin,
          pin == GP_VISITOR ? sim.visitor_reads_text().c_str() : sim.staff_reads_text().c_str());
    return got == n;
}

static void t07c_at(uint64_t slow_us)
{
    if (slow_us) sim.step_us = slow_us;
    sim.boot();
    sim.run_for(1.0);
    CHECK(sim.state == ST_IDLE && ring3_white(), "test set-up: not waiting in Idle with the light on");
    const uint64_t pass_us = sim.step_us + MS(2);    // one pass, generously

    // ---- A. visitor button, press edge: 39 samples LOW, then HIGH
    {
        exact_pulse(GP_VISITOR, 39, 0, "A");
        sim.run_for(1.0);
        CHECK(sim.changes.empty() && sim.state == ST_IDLE, "A: GP14 LOW for exactly 39 samples started a show (state %s)", st_name(sim.state));
        CHECK(sim.visitor_model.accepts.empty(), "A, test set-up: by the harness's count the pulse was a press");
        info("A: GP14 LOW for exactly 39 samples, then HIGH: no show");
    }
    if (sim.state != ST_IDLE) return;

    // ---- B. visitor line, a glitch each side of a 1 s stall the sketch knows
    //         nothing about (loop() is away, the timer is not), light on
    {
        glitch(GP_VISITOR, fake::now_us, MS(2));
        sim.pass();
        fake::advance(SEC(1));
        glitch(GP_VISITOR, fake::now_us, MS(8));
        sim.run_for(2.0);
        CHECK(count_changes_to(ST_INTRO) == 0 && sim.state == ST_IDLE,
              "B: a 2 ms glitch, a 1 s stall and an 8 ms glitch started a show (state %s)", st_name(sim.state));
        info("B: GP14 glitch, loop() away for 1 s, GP14 glitch: no show");
    }
    if (sim.state != ST_IDLE) return;

    // ---- A2. visitor button: 40 samples LOW are a press
    {
        std::pair<uint64_t, uint64_t> p;
        exact_pulse(GP_VISITOR, 40, 0, "A2", &p);
        bool ok = sim.run_until_state(ST_INTRO, 1.0);
        CHECK(ok, "A2: GP14 LOW for exactly 40 samples did not start the show");
        if (!ok) return;
        CHECK(!sim.visitor_model.accepts.empty() && sim.visitor_model.accepts[0].level == 0,
              "A2, test set-up: by the harness's count the first change of GP14 is not this press");
        if (sim.visitor_model.accepts.empty()) return;
        int64_t due = (int64_t)sim.visitor_model.accepts[0].t_us;      // the 40th LOW sample
        int64_t at  = (int64_t)sim.changes.back().t_us;                // start of the pass that started the show
        CHECK(at >= due && at <= due + (int64_t)pass_us,
              "A2: the show started %.2f ms after the 40th LOW sample, expected within one loop() pass (%.2f ms)", (at - due) / 1e3, pass_us / 1e3);
        info("A2: GP14 LOW for exactly 40 samples: show started %.2f ms after the 40th sample", (at - due) / 1e3);
    }
    sim.run_for(3.0);                                // in Introduction, the 0.2 s trigger pass is over

    // ---- C. staff button, press edge: 39 samples LOW, then HIGH
    {
        exact_pulse(GP_STAFF, 39, 0, "C");
        sim.run_for(1.5);
        CHECK(sim.state == ST_INTRO && sim.changes.size() == 1,
              "C: GP15 LOW for exactly 39 samples was taken for a press (state %s, %zu state changes)", st_name(sim.state), sim.changes.size());
        info("C: GP15 LOW for exactly 39 samples, then HIGH: no skip, no reset");
    }
    if (sim.state != ST_INTRO) return;

    // ---- D. staff line, a glitch each side of a 1 s stall, during the show
    {
        glitch(GP_STAFF, fake::now_us, MS(2));
        sim.pass();
        fake::advance(SEC(1));
        glitch(GP_STAFF, fake::now_us, MS(8));
        sim.run_for(2.0);
        CHECK(sim.state == ST_INTRO && sim.changes.size() == 1,
              "D: a 2 ms glitch, a 1 s stall and an 8 ms glitch on the staff line were taken for a press (state %s)", st_name(sim.state));
        info("D: GP15 glitch, loop() away for 1 s, GP15 glitch: no skip, no reset");
    }
    if (sim.state != ST_INTRO) return;

    // ---- E. staff button, release edge: held for 1.2 s with a gap of 39 samples HIGH
    //         in the middle. The gap is not a release, so this is ONE long press.
    {
        uint64_t t0 = fake::now_us + MS(20);
        fake::schedule(GP_STAFF, t0, 0);
        auto gap = level_for_samples(GP_STAFF, t0 + MS(500), 39, 1);
        uint64_t rel = t0 + MS(1200);
        fake::schedule(GP_STAFF, rel, 1);
        sim.run_until(gap.second + MS(5));
        CHECK(sim.staff_model.last_high_run == 39, "E, test set-up: the gap got %d samples, meant to get exactly 39", sim.staff_model.last_high_run);
        sim.run_until(gap.second + MS(300));         // had the gap been a release, the skip would be over by now
        CHECK(sim.state == ST_INTRO && sim.changes.size() == 1,
              "E: a gap of 39 samples HIGH in a held staff press was taken for a release (state %s while still held)", st_name(sim.state));
        sim.run_until(rel + SEC(3));
        CHECK(sim.state == ST_IDLE && sim.changes.size() == 2 && sim.changes.back().from == ST_INTRO,
              "E: a 1.2 s staff press with a gap of 39 samples HIGH was not ONE long press (state %s, %zu state changes)", st_name(sim.state), sim.changes.size());
        info("E: GP15 held 1.2 s with 39 samples HIGH in the middle: one long press, back to Idle");
    }
    if (sim.state != ST_IDLE || sim.changes.size() != 2) return;
    CHECK(ring3_white(), "test set-up: the light is not on again");

    // ---- F. staff button: 40 samples LOW are a (short) press: in Idle it starts the show
    {
        exact_pulse(GP_STAFF, 40, 0, "F");
        bool ok = sim.run_until_state(ST_INTRO, 1.0);
        CHECK(ok, "F: GP15 LOW for exactly 40 samples (a short staff press) did not start the show");
        if (!ok) return;
        info("F: GP15 LOW for exactly 40 samples: a short press, the show starts");
    }
    sim.run_for(3.0);

    // ---- G. staff button, release edge: a gap of 40 samples HIGH IS a release.
    //         0.5 s down, 40 samples up, 0.5 s down: two short presses, two skips.
    {
        uint64_t t0 = fake::now_us + MS(20);
        fake::schedule(GP_STAFF, t0, 0);
        auto gap = level_for_samples(GP_STAFF, t0 + MS(500), 40, 1);
        uint64_t rel = gap.second + MS(500);
        fake::schedule(GP_STAFF, rel, 1);
        sim.run_until(rel + SEC(4));
        CHECK(sim.state == ST_EXIT && sim.changes.size() == 5,
              "G: 0.5 s down, 40 samples up, 0.5 s down on the staff button did not skip twice (state %s, %zu state changes)", st_name(sim.state), sim.changes.size());
        info("G: GP15 0.5 s down, 40 samples up, 0.5 s down: two short presses, skipped to Presentation and to ExitRoom");
    }
    CHECK(visit_count() == 2, "visit counter is %u, expected 2", visit_count());
}
static void t07c() { t07c_at(0); }

// ====================================================================== 08
static bool uv_zero_event_at(uint64_t t_us)
{
    for (long k = (long)fake::events.size() - 1; k >= 0; k--) {
        const fake::PinEvent &e = fake::events[(size_t)k];
        if (e.pin != GP_UV || e.kind != fake::K_PWM) continue;
        if (e.t_us > t_us) continue;
        return e.value == 0 && e.t_us == t_us;
    }
    return false;
}

static void t08()
{
    sim.boot();
    sim.run_for(1.0);

    // 1. long press while waiting: stays in Idle, no show
    staff_press(MS(1500), ST_IDLE, "long press in Idle");
    CHECK(count_changes_to(ST_INTRO) == 0, "a long press in Idle started a show");

    // 2. long press during Introduction
    if (start_show() < 0) return;
    sim.run_for(5.0);
    staff_press(MS(1200), ST_IDLE, "long press in Introduction");

    // 3. long press during Presentation, UV at full
    sim.run_for(1.0);
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach Presentation");
    sim.run_for(30.0);
    CHECK(uv_duty() == 255, "UV duty 30 s into Presentation is %d, expected 255", uv_duty());
    staff_press(MS(1200), ST_IDLE, "long press in Presentation");
    CHECK(uv_duty() == 0, "UV duty is %d after the long press, expected 0", uv_duty());
    if (sim.state == ST_IDLE && !sim.changes.empty()) {
        const Change &c = sim.changes.back();
        CHECK(uv_zero_event_at(c.t_us), "UV was not written to 0 at the very instant the state left Presentation (%.3f s)", c.t_us / 1e6);
        info("long press in Presentation: UV duty 255 -> 0 at %.3f s, the same instant the state changed", c.t_us / 1e6);
    }

    // 4. long press during ExitRoom
    sim.run_for(1.0);
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_EXIT, 200.0), "did not reach ExitRoom");
    sim.run_for(3.0);
    staff_press(MS(1200), ST_IDLE, "long press in ExitRoom");

    // 5. short presses walk through the whole show
    sim.run_for(2.0);
    uint64_t tA = fake::now_us;
    uint32_t v0 = visit_count();
    staff_press(MS(150), ST_INTRO, "short press in Idle (starts the show)");
    CHECK(visit_count() == v0 + 1, "visit counter did not rise by 1 for a staff-started show");
    sim.run_for(5.0);
    staff_press(MS(150), ST_PRES, "short press in Introduction");
    sim.run_for(15.0);
    CHECK(uv_duty() == 255, "UV duty 15 s into Presentation is %d, expected 255", uv_duty());
    staff_press(MS(150), ST_EXIT, "short press in Presentation");
    CHECK(uv_duty() == 0, "UV duty is %d after the skip to ExitRoom, expected 0", uv_duty());
    if (sim.state == ST_EXIT) {
        const Change &c = sim.changes.back();
        CHECK(uv_zero_event_at(c.t_us), "UV was not written to 0 at the very instant of the skip out of Presentation");
    }
    sim.run_for(3.0);
    staff_press(MS(150), ST_IDLE, "short press in ExitRoom");
    uint64_t tB = fake::now_us;
    size_t n0 = pulses(GP_T0, tA, tB).size(), n1 = pulses(GP_T1, tA, tB).size(), n2 = pulses(GP_T2, tA, tB).size(), nr = pulses(GP_RST, tA, tB).size();
    info("short-press walk: GP4 x%zu, GP2 x%zu, GP3 x%zu, GP5 reset x%zu", n0, n1, n2, nr);
    CHECK(n0 == 1 && n1 == 1 && n2 == 1, "short-press walk: triggers fired %zu / %zu / %zu times (GP4 / GP2 / GP3), expected once each", n0, n1, n2);
    CHECK(nr == 4, "short-press walk: %zu reset pulses on GP5, expected 4 (one per skip, plus one on entering Idle)", nr);

    // 6. 900 ms is still a short press, 1100 ms is a long one
    sim.run_for(2.0);
    if (start_show() < 0) return;
    sim.run_for(3.0);
    staff_press(MS(900), ST_PRES, "900 ms press in Introduction (short: skip)");
    sim.run_for(3.0);
    staff_press(MS(1100), ST_IDLE, "1100 ms press in Presentation (long: back to Idle)");

    // 7. glitches on the staff line do nothing, in Idle and during a show
    sim.run_for(2.0);
    size_t  nc = sim.changes.size();
    size_t  rst0 = pulses(GP_RST).size();
    uint64_t t = glitch_train(GP_STAFF, fake::now_us + MS(10), 200, MS(5), {5, 20, 45});
    sim.run_until(t + SEC(1));
    CHECK(sim.changes.size() == nc && pulses(GP_RST).size() == rst0, "5 ms glitches on the staff line did something in Idle");
    if (start_show() < 0) return;
    sim.run_for(2.0);
    nc = sim.changes.size();
    rst0 = pulses(GP_RST).size();
    t = glitch_train(GP_STAFF, fake::now_us + MS(10), 200, MS(5), {5, 20, 45});
    sim.run_until(t + SEC(1));
    CHECK(sim.changes.size() == nc && sim.state == ST_INTRO && pulses(GP_RST).size() == rst0, "5 ms glitches on the staff line did something during the show");
    staff_press(MS(1200), ST_IDLE, "long press to finish");

    CHECK(mon.uv_violations == 0, "UV was on outside Presentation at %llu recorded instants; first at %.3f s in %s with duty %d",
          (ull)mon.uv_violations, mon.uv_first_t_us / 1e6, st_name(mon.uv_first_state), mon.uv_first_duty);
    CHECK(visit_count() == (uint32_t)count_changes_to(ST_INTRO), "visit counter %u does not match the %d shows started", visit_count(), count_changes_to(ST_INTRO));
}

// ====================================================================== 09
static void t09()
{
    sim.step_us = 1000;
    sim.boot();

    // (a) ten minutes waiting in Idle, nothing pressed
    sim.run_for(600.0);
    info("in Idle: at least %llu loop() passes in every second (%llu whole seconds measured, harness pass time %llu us)",
         (ull)sim.min_idle_passes_per_s, (ull)sim.idle_windows, (ull)sim.step_us);
    info("in Idle: the sketch itself waits at most %.3f ms inside one pass", sim.max_steady_idle_block_us / 1e3);
    CHECK(sim.idle_windows >= 500, "only %llu whole Idle seconds were measured in ten minutes", (ull)sim.idle_windows);
    CHECK(sim.min_idle_passes_per_s >= 50, "in Idle the loop ran only %llu time(s) in one second, need at least 50", (ull)sim.min_idle_passes_per_s);
    CHECK(sim.max_steady_idle_block_us <= MS(5), "in Idle one loop() pass waited %.3f ms inside the sketch, limit 5 ms", sim.max_steady_idle_block_us / 1e3);
    CHECK(sim.max_block_us <= MS(1100), "while waiting in Idle one loop() pass blocked for %.3f s, limit 1.100 s", sim.max_block_us / 1e6);
    CHECK(fake::pulse_in_calls == 0, "pulseIn() was called %llu times: the sensor code is still there", (ull)fake::pulse_in_calls);

    // (b) one whole visitor show, then one show ended by a staff long press
    long i = start_show();
    if (i < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    sim.run_for(60.0);
    if (start_show() < 0) return;
    sim.run_for(20.0);
    press(GP_STAFF, fake::now_us + MS(10), MS(1200));
    CHECK(sim.run_until_state(ST_IDLE, 3.0), "staff long press did not return to Idle");
    sim.run_for(10.0);

    info("longest single loop() pass: %.3f s (at %.3f s, %s -> %s)", sim.max_block_us / 1e6, sim.max_block_t_us / 1e6,
         st_name(sim.max_block_from), st_name(sim.max_block_to));
    CHECK(sim.max_block_us <= MS(1100), "one loop() pass blocked for %.3f s, limit 1.100 s (at %.3f s, %s -> %s)", sim.max_block_us / 1e6,
          sim.max_block_t_us / 1e6, st_name(sim.max_block_from), st_name(sim.max_block_to));
    CHECK(sim.min_idle_passes_per_s >= 50, "in Idle the loop ran only %llu time(s) in one second, need at least 50", (ull)sim.min_idle_passes_per_s);
    CHECK(sim.max_steady_idle_block_us <= MS(5), "in Idle one loop() pass waited %.3f ms inside the sketch, limit 5 ms", sim.max_steady_idle_block_us / 1e3);
    CHECK(fake::pulse_in_calls == 0, "pulseIn() was called %llu times: the sensor code is still there", (ull)fake::pulse_in_calls);
}

// ====================================================================== 09b
static void t09b()
{
    sim.step_us = 1000;
    sim.boot();
    sim.run_for(1.0);
    if (start_show() < 0) return;
    sim.run_for(5.0);

    uint64_t b[3] = {0, 0, 0};
    const St next[3] = {ST_PRES, ST_EXIT, ST_IDLE};
    for (int k = 0; k < 3; k++) {
        sim.reset_block_stats();
        press(GP_STAFF, fake::now_us + MS(10), MS(150));
        CHECK(sim.run_until_state(next[k], 4.0), "staff short press did not skip to %s", st_name(next[k]));
        b[k] = sim.max_block_us;
        sim.run_for(3.0);
    }
    info("staff short-press skip, time one loop() pass blocks: to Presentation %.3f s, to ExitRoom %.3f s, to Idle %.3f s",
         b[0] / 1e6, b[1] / 1e6, b[2] / 1e6);
    info("these are OVER the 1.1 s line of scenario 9. Cause: the sound board reset (1.01 s) that the original code");
    info("does before every skip, plus the 0.2 s trigger pulse, or plus a second reset when the skip lands in Idle.");
    // The figures follow from the delays in AdafruitAudio.hpp, which this version does not change.
    CHECK(b[0] >= MS(1200) && b[0] <= MS(1250), "skip to Presentation blocked %.3f s, expected about 1.22 s", b[0] / 1e6);
    CHECK(b[1] >= MS(1200) && b[1] <= MS(1250), "skip to ExitRoom blocked %.3f s, expected about 1.21 s", b[1] / 1e6);
    CHECK(b[2] >= MS(2020) && b[2] <= MS(2060), "skip to Idle blocked %.3f s, expected about 2.03 s", b[2] / 1e6);
}

// ====================================================================== 10
static void t10()
{
    sim.step_us = 1000;
    sim.boot();
    sim.run_for(1.0);
    const int N = 200;
    ShowSig first;
    int different = 0;
    for (int k = 0; k < N; k++) {
        long i = start_show();
        if (i < 0) { fail("show %d did not start", k + 1); return; }
        if (!sim.run_until_state(ST_IDLE, 200.0)) { fail("show %d did not finish", k + 1); return; }
        ShowSig s = show_sig((size_t)i);
        char label[32];
        snprintf(label, sizeof label, "show %d", k + 1);
        int f0 = g_failures;
        check_nominal_show(s, label);
        if (k == 0) {
            first = s;
            info("show 1: %.3f / %.3f / %.3f s, %zu sound-line pulses", s.d_intro(), s.d_pres(), s.d_exit(), s.sound.size());
        } else {
            check_same_show(first, s, MS(3), label);
        }
        if (g_failures != f0) different++;
        sim.run_for(0.3);
    }
    CHECK(different == 0, "%d of %d shows differed from the specified timeline or from show 1", different, N);
    CHECK(count_changes_to(ST_INTRO) == N, "%d shows started, expected %d", count_changes_to(ST_INTRO), N);
    CHECK(visit_count() == (uint32_t)N, "visit counter is %u, expected %d", visit_count(), N);
    CHECK(fake::files.count("/visits.txt") && fake::files["/visits.txt"] == "200\r\n", "/visits.txt holds \"%s\", expected \"200\"",
          fake::files.count("/visits.txt") ? fake::files["/visits.txt"].c_str() : "(no file)");
    CHECK(mon.uv_violations == 0, "UV was on outside Presentation at %llu instants", (ull)mon.uv_violations);
    CHECK(sim.sound_line_low_at_pass_end == 0, "a sound line was LOW at the end of a loop() pass %llu times", (ull)sim.sound_line_low_at_pass_end);
    info("%d shows back to back, %.1f hours of fake time, %llu loop() passes; visit counter %u", N, fake::now_us / 3.6e9, (ull)sim.passes, visit_count());
}

// ====================================================================== 11
static const uint64_t WRAP_MS = 4294967296ull;   // 2^32 ms = 49.7 days

static void t11()
{
    fake::set_boot_millis(WRAP_MS - 40000);       // power-on reference 40 s before the wrap
    sim.boot();
    uint64_t t_press = (WRAP_MS - 30000) * 1000ull;
    CHECK(fake::now_us < t_press, "setup() ran past the planned press time");
    press(GP_VISITOR, t_press, MS(150));
    sim.run_until(t_press - MS(1));
    CHECK(sim.state == ST_IDLE, "not in Idle before the press");
    unsigned long m0 = millis();
    bool ok = sim.run_until_state(ST_INTRO, 1.0);
    CHECK(ok, "the press 30 s before the wrap did not start the show");
    if (!ok) return;
    long ia = last_change_to(ST_INTRO);

    bool back = sim.run_until_state(ST_IDLE, 200.0);
    unsigned long m1 = millis();
    info("millis() read %lu when the show started and %lu about %.0f s later: the counter wrapped in between", m0, m1,
         (fake::now_us - sim.changes[(size_t)ia].t_us) / 1e6);
    CHECK(m1 < m0, "millis() did not wrap during the show");
    CHECK(back, "the show that crossed the wrap did not finish: still in %s %.0f s after it started", st_name(sim.state),
          (fake::now_us - sim.changes[(size_t)ia].t_us) / 1e6);
    if (!back) return;
    ShowSig a = show_sig((size_t)ia);
    check_nominal_show(a, "show across the wrap");
    if (a.ok) info("show across the wrap: %.3f / %.3f / %.3f s", a.d_intro(), a.d_pres(), a.d_exit());

    // a second show, wholly after the wrap
    sim.run_for(5.0);
    long ib = start_show();
    if (ib < 0) return;
    bool back2 = sim.run_until_state(ST_IDLE, 200.0);
    CHECK(back2, "the first show after the wrap did not finish: still in %s", st_name(sim.state));
    if (!back2) return;
    ShowSig b = show_sig((size_t)ib);
    check_nominal_show(b, "first show after the wrap");
    check_same_show(a, b, MS(2), "show after the wrap against the show across it");
    if (b.ok) info("show after the wrap:  %.3f / %.3f / %.3f s", b.d_intro(), b.d_pres(), b.d_exit());
    CHECK(visit_count() == 2, "visit counter is %u, expected 2", visit_count());
}

// ====================================================================== 11b
static void t11b()
{
    fake::set_boot_millis(WRAP_MS - 5800);        // loop() starts about 0.36 s before the wrap
    sim.boot();
    uint64_t t_press = (WRAP_MS - 20) * 1000ull;  // first contact 20 ms before the wrap
    CHECK(fake::now_us < t_press, "setup() ran past the planned press time");
    press(GP_VISITOR, t_press, MS(150));
    bool ok = sim.run_until_state(ST_INTRO, 1.0);
    CHECK(ok, "a press whose 40 ms debounce spans the wrap did not start the show");
    if (!ok) return;
    double lat_ms = ((double)sim.changes.back().t_us - (double)t_press) / 1e3;
    info("press 20 ms before the wrap: show started %.1f ms after first contact", lat_ms);
    CHECK(lat_ms >= 40.0 && lat_ms <= 100.0, "show started %.1f ms after first contact, expected 40 to 100 ms", lat_ms);
    long i = last_change_to(ST_INTRO);
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    check_nominal_show(show_sig((size_t)i), "show started across the wrap");
}

// ====================================================================== 11c
static void t11c()
{
    fake::set_boot_millis(WRAP_MS - 6500);        // loop() starts about 1.06 s before the wrap
    sim.boot();
    uint64_t t_press = (WRAP_MS - 500) * 1000ull; // staff button down 0.5 s before the wrap, up 0.7 s after it
    CHECK(fake::now_us < t_press, "setup() ran past the planned press time");
    size_t rst0 = pulses(GP_RST).size();
    uint64_t rel = press(GP_STAFF, t_press, MS(1200));
    sim.run_until(rel + SEC(3));
    CHECK(sim.state == ST_IDLE && count_changes_to(ST_INTRO) == 0,
          "a 1.2 s staff press across the wrap was not taken as a long press: state %s, %d show(s) started", st_name(sim.state), count_changes_to(ST_INTRO));
    CHECK(pulses(GP_RST).size() == rst0 + 1, "expected one sound-board reset from the long press, saw %zu", pulses(GP_RST).size() - rst0);
    info("1.2 s staff press across the wrap: taken as a long press (back to Idle), no show");
}

// ====================================================================== 11d
static void t11d()
{
    fake::set_boot_millis(WRAP_MS - 260000);      // power-on reference 260 s before the wrap
    sim.boot();
    sim.run_for(1.0);
    long ia = start_show();                       // a whole show before the wrap
    if (ia < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "the show before the wrap did not finish");
    unsigned long m0 = millis();
    sim.run_until((WRAP_MS + 10000) * 1000ull);   // wait in Idle across the wrap
    unsigned long m1 = millis();
    CHECK(m1 < m0, "millis() did not wrap while waiting in Idle");
    CHECK(sim.state == ST_IDLE, "state is %s after waiting across the wrap, expected Idle", st_name(sim.state));
    long ib = start_show();                       // a whole show after the wrap
    if (ib < 0) return;
    bool back = sim.run_until_state(ST_IDLE, 200.0);
    CHECK(back, "the first show after the wrap did not finish: still in %s %.0f s after it started", st_name(sim.state),
          (fake::now_us - sim.changes[(size_t)ib].t_us) / 1e6);
    if (!back) return;
    ShowSig a = show_sig((size_t)ia), b = show_sig((size_t)ib);
    check_nominal_show(a, "show before the wrap");
    check_nominal_show(b, "show after the wrap");
    check_same_show(a, b, MS(2), "show after the wrap against the show before it");
    info("show before the wrap %.3f / %.3f / %.3f s; wrap while in Idle; show after it %.3f / %.3f / %.3f s",
         a.d_intro(), a.d_pres(), a.d_exit(), b.d_intro(), b.d_pres(), b.d_exit());
}

// ====================================================================== 12
static void t12()
{
    sim.boot();
    sim.run_for(10.0);
    // a whole show
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    sim.run_for(2.0);
    // a show walked through with staff short presses
    if (start_show() < 0) return;
    for (St next : {ST_PRES, ST_EXIT, ST_IDLE}) {
        sim.run_for(3.0);
        press(GP_STAFF, fake::now_us + MS(10), MS(150));
        CHECK(sim.run_until_state(next, 4.0), "staff short press did not skip to %s", st_name(next));
    }
    sim.run_for(2.0);
    // a show ended by a staff long press
    if (start_show() < 0) return;
    sim.run_for(3.0);
    press(GP_STAFF, fake::now_us + MS(10), MS(1200));
    CHECK(sim.run_until_state(ST_IDLE, 3.0), "staff long press did not return to Idle");
    sim.run_for(10.0);

    for (uint8_t pin : {GP_T0, GP_T1, GP_T2, GP_RST}) {
        uint64_t want = (pin == GP_RST) ? MS(10) : MS(200);
        int blips = 0, good = 0;
        uint64_t longest = 0;
        for (const Low &l : lows(pin)) {
            CHECK(!l.open, "GP%d is still LOW at the end of the run (since %.3f s)", pin, l.start / 1e6);
            if (l.dur() > longest) longest = l.dur();
            if (l.dur() == 0) {
                blips++;
                CHECK(l.cause == fake::C_PINMODE && l.start <= sim.setup_end_us, "GP%d: zero-length LOW outside start-up, at %.3f s", pin, l.start / 1e6);
                continue;
            }
            bool ok = l.dur() + 1000 >= want && l.dur() <= want + 1000;
            CHECK(ok, "GP%d was LOW for %.1f ms at %.3f s; a deliberate pulse on this line is %.0f ms", pin, l.dur() / 1e3, l.start / 1e6, want / 1e3);
            CHECK(l.dur() <= MS(250), "GP%d was LOW for %.1f ms at %.3f s, longer than 250 ms", pin, l.dur() / 1e3, l.start / 1e6);
            if (ok) good++;
        }
        CHECK(fake::pins[pin].output && fake::pins[pin].level == 1, "GP%d is not HIGH at the end of the run", pin);
        info("GP%d: %d pulses of %.0f ms, longest LOW %.1f ms, %d zero-length LOW blip(s) from pinMode() during setup()", pin, good, want / 1e3, longest / 1e3, blips);
    }
    CHECK(sim.sound_line_low_at_pass_end == 0, "a sound line was LOW at the end of a loop() pass %llu times", (ull)sim.sound_line_low_at_pass_end);
    info("all four lines were HIGH at the end of each of the %llu loop() passes", (ull)sim.passes);
}

// ====================================================================== 13
// Ring 3 is the white "press me" light by the visitor button.
// Changed with FIX 1. It used to turn white the moment Idle began, a second
// before loop() could act on a press (four seconds at power-on). It must stay
// off through setup() and through the sound-board reset, and be white on every
// later pass in Idle.
//
// Changed again with the button timer. The check "ring 3 is not white at the
// end of the pass that entered Idle" is gone: the buttons are now read every
// millisecond whatever loop() does, so when staff send the exhibit back to
// Idle the light may come on at the end of that same pass, right after the
// reset. What is checked instead: GP14 is read within 1 ms of the light coming
// on, every time. Tests 13b to 13e check what a press then does.
static std::map<int, std::set<std::string>> g_r3_seen;
static uint64_t g_r3_white_in_show = 0, g_r3_white_not_idle = 0;
static uint64_t g_r3_last_shows = UINT64_MAX;
static St       g_r3_last_state = ST_BOOT;
static St       g_r3_obs_state = ST_BOOT;
static uint64_t g_r3_idle_since = 0;            // when the state was first seen as Idle (0 = light already on, or not Idle)
static std::vector<uint64_t> g_r3_dark_us;      // per Idle entry: time in Idle before the light came on

static void ring3_watch()
{
    St s = current_state();
    if (s != g_r3_obs_state) {
        g_r3_obs_state  = s;
        g_r3_idle_since = (s == ST_IDLE) ? fake::now_us : 0;
    }
    fake::Ring *r = fake::ring_on_pin(GP_RING3);
    if (!r) return;
    bool white = ring3_white();
    if (white && s != ST_IDLE) g_r3_white_not_idle++;
    if (white && g_r3_idle_since) {
        g_r3_dark_us.push_back(fake::now_us - g_r3_idle_since);
        g_r3_idle_since = 0;
    }

    if (r->shows == g_r3_last_shows && s == g_r3_last_state) return;
    g_r3_last_shows = r->shows;
    g_r3_last_state = s;
    g_r3_seen[s].insert(ring_text(GP_RING3));
    if ((s == ST_INTRO || s == ST_PRES || s == ST_EXIT) && ring_any_white(GP_RING3)) g_r3_white_in_show++;
}

static void ring3_pass_end()
{
    bool white = ring3_white();
    if (sim.pass_before == ST_IDLE && sim.state == ST_IDLE && !white)
        fail("ring 3 is not white at the end of a loop() pass that began and ended in Idle (%.3f s): %s", fake::now_us / 1e6, ring_text(GP_RING3).c_str());
}

static void t13()
{
    extra_observer = ring3_watch;
    sim.on_pass = ring3_pass_end;
    sim.boot();
    CHECK(sim.light_on_t.empty() && !ring3_white(),
          "ring 3 was white during setup() (first at %.3f s). It must stay off until loop() is running",
          sim.light_on_t.empty() ? 0.0 : sim.light_on_t[0] / 1e6);
    CHECK(ring_text(GP_RING3) == "off", "ring 3 after setup(): %s; expected off", ring_text(GP_RING3).c_str());
    sim.pass();
    CHECK(ring3_white(), "ring 3 after the first loop() pass: %s; expected white", ring_text(GP_RING3).c_str());
    if (!sim.light_on_t.empty())
        info("power-on: setup() ends at %.3f s; ring 3 turns white at %.3f s, in the first loop() pass", sim.setup_end_us / 1e6, sim.light_on_t[0] / 1e6);
    sim.run_for(5.0);
    for (int k = 0; k < 2; k++) {
        if (start_show() < 0) return;
        CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
        sim.run_for(5.0);
    }
    for (St s : {ST_IDLE, ST_INTRO, ST_PRES}) {
        std::string all;
        for (const std::string &t : g_r3_seen[s]) all += (all.empty() ? "" : " | ") + t;
        info("ring 3 in %-12s: %s", st_name(s), all.c_str());
    }
    info("ring 3 in %-12s: red only, fading in from off to (255,0,0) [sent as (80,0,0)] over 5 s, then steady; %zu different levels seen",
         st_name(ST_EXIT), g_r3_seen[ST_EXIT].size());
    info("(the \"off\" seen in Idle is the 1 s sound-board reset at the start of Idle, and the instant a show starts)");
    CHECK(g_r3_white_in_show == 0, "ring 3 showed white or grey during the show %llu time(s)", (ull)g_r3_white_in_show);
    CHECK(g_r3_white_not_idle == 0, "ring 3 was white outside Idle at %llu recorded instants", (ull)g_r3_white_not_idle);
    CHECK(g_r3_seen[ST_INTRO].size() == 1 && g_r3_seen[ST_INTRO].count("off"), "ring 3 is not simply off during Introduction");
    CHECK(g_r3_seen[ST_PRES].size() == 1 && g_r3_seen[ST_PRES].count("off"), "ring 3 is not simply off during Presentation");
    {
        // ExitRoom: red only, fading in
        bool red_only = true;
        for (const std::string &t : g_r3_seen[ST_EXIT])
            if (t != "off" && t.find(",0,0), sent") == std::string::npos) red_only = false;
        CHECK(red_only, "ring 3 shows something other than red during ExitRoom");
        CHECK(g_r3_seen[ST_EXIT].count("all 7 pixels (255,0,0), sent as (80,0,0) after the brightness cap"), "ring 3 never reaches full red in ExitRoom");
    }
    CHECK(sim.light_on_t.size() == 3, "ring 3 turned white %zu times, expected 3 (power-on and after each of the two shows)", sim.light_on_t.size());
    // After a show the light stays off for the sound-board reset (1.01 s plus 10 ms of ring-1 set-up), then comes on in the next pass.
    for (size_t k = 1; k < g_r3_dark_us.size(); k++) {
        info("after show %zu: Idle begins, ring 3 stays off for %.1f ms (the sound-board reset), then turns white", k, g_r3_dark_us[k] / 1e3);
        CHECK(g_r3_dark_us[k] >= MS(1000) && g_r3_dark_us[k] <= MS(1030) + sim.step_us,
              "after show %zu ring 3 was off for %.1f ms in Idle, expected 1000 to 1030 ms", k, g_r3_dark_us[k] / 1e3);
    }
    CHECK(g_r3_dark_us.size() == 3, "ring 3 came on in Idle %zu times, expected 3", g_r3_dark_us.size());

    // a fourth time: staff send the exhibit back to Idle. The light is off for the reset and then comes on.
    if (start_show() < 0) return;
    sim.run_for(5.0);
    press(GP_STAFF, fake::now_us + MS(10), MS(1200));
    CHECK(sim.run_until_state(ST_IDLE, 3.0), "staff long press did not return to Idle");
    sim.run_for(2.0);
    CHECK(g_r3_dark_us.size() == 4 && sim.light_on_t.size() == 4, "ring 3 came on %zu times, expected 4", sim.light_on_t.size());
    if (g_r3_dark_us.size() == 4) {
        info("after a staff long press: Idle begins, ring 3 stays off for %.1f ms (the sound-board reset), then turns white", g_r3_dark_us[3] / 1e3);
        CHECK(g_r3_dark_us[3] >= MS(1000) && g_r3_dark_us[3] <= MS(1030) + sim.step_us,
              "after a staff long press ring 3 was off for %.1f ms in Idle, expected 1000 to 1030 ms", g_r3_dark_us[3] / 1e3);
    }
    CHECK(g_r3_white_not_idle == 0, "ring 3 was white outside Idle at %llu recorded instants", (ull)g_r3_white_not_idle);

    // every time the light came on, the visitor button was read within one millisecond
    uint64_t worst = 0;
    for (uint64_t d : sim.light_to_read_us) if (d > worst) worst = d;
    info("GP14 was next read at most %.3f ms after ring 3 turned white (%zu times)", worst / 1e3, sim.light_to_read_us.size());
    CHECK(sim.light_to_read_us.size() == sim.light_on_t.size() && worst <= MS(1),
          "GP14 was next read %.3f ms after ring 3 turned white, expected within 1 ms (%zu of %zu times measured)",
          worst / 1e3, sim.light_to_read_us.size(), sim.light_on_t.size());
}

// ====================================================================== 13b
// REQUIREMENT (was a "MEASURED" note before FIX 1): a 100 ms tap that begins
// at or after the instant ring 3 turns white starts the show.
// The tap is scheduled from inside the fake, at the very instant the ring is
// sent its white colours, so "+0 ms" really is the same instant.
static uint64_t g13_offset_us = 0;
static bool     g13_armed = true;
static std::vector<uint64_t> g13_tap_t;      // first contact of every tap
static std::vector<uint64_t> g13_light_t;    // the light-on instant it follows
static int64_t  g13_lat_max_us = 0;
static size_t   g13_taps_checked = 0;        // taps already looked at by g13_expect_show()

static void g13_on_light(uint64_t w)
{
    if (!g13_armed) return;
    uint64_t t = w + g13_offset_us;
    press(GP_VISITOR, t, MS(100), (g13_tap_t.size() % 2) ? MS(5) : 0);    // every second tap bounces for 5 ms
    g13_tap_t.push_back(t);
    g13_light_t.push_back(w);
}

// How soon after first contact a tap must have started the show: 40 samples,
// up to 5 ms of bounce, and one loop() pass to pick it up.
static int64_t g13_lat_limit() { return (int64_t)(MS(47) + sim.step_us + MS(1)); }

// The light has just come on, or is about to, and a tap follows it by itself.
// The show must start, promptly.
static bool g13_expect_show(const char *path)
{
    bool ok = sim.run_until_state(ST_INTRO, 4.0 + g13_offset_us / 1e6);
    if (g13_tap_t.size() != g13_taps_checked + 1) {
        fail("%s: ring 3 turned white %zu time(s) here, expected exactly once", path, g13_tap_t.size() - g13_taps_checked);
        return false;
    }
    g13_taps_checked++;
    uint64_t t = g13_tap_t.back(), w = g13_light_t.back();
    bool bounce = (g13_tap_t.size() % 2) == 0;
    CHECK(ok, "%s: ring 3 turned white at %.4f s; a 100 ms tap that began %.1f ms later did NOT start the show", path, w / 1e6, g13_offset_us / 1e3);
    if (!ok) return false;
    const Change &c = sim.changes.back();
    int64_t lat = (int64_t)c.t_us - (int64_t)t;
    CHECK(c.from == ST_IDLE && lat >= (int64_t)MS(39) && lat <= g13_lat_limit(),
          "%s: the show started %.1f ms after the tap began, expected 40 to %.1f ms (40 samples, bounce, one loop() pass)", path, lat / 1e3, g13_lat_limit() / 1e3);
    if (lat > g13_lat_max_us) g13_lat_max_us = lat;
    info("%-46s white at %9.4f s, %s tap from +%.1f ms: show started %.1f ms after the tap began",
         path, w / 1e6, bounce ? "bouncy" : "clean ", g13_offset_us / 1e3, lat / 1e3);
    return true;
}

static bool g13_staff(uint64_t hold_us, St expect, double timeout_s)
{
    press(GP_STAFF, fake::now_us + MS(10), hold_us);
    bool ok = sim.run_until_state(expect, timeout_s);
    CHECK(ok, "test set-up: a %.0f ms staff press did not lead to %s (state %s)", hold_us / 1e3, st_name(expect), st_name(sim.state));
    return ok;
}

static void t13b_at(uint64_t offset_us)
{
    g13_offset_us = offset_us;
    sim.on_light_on = g13_on_light;
    int shows = 0;

    // 1. power-on
    sim.boot();
    CHECK(g13_tap_t.empty(), "ring 3 turned white during setup(), at %.3f s, long before any button is read", g13_light_t.empty() ? 0.0 : g13_light_t[0] / 1e6);
    if (!g13_expect_show("power-on")) return;
    shows++;

    // 2. after a whole show
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    if (!g13_expect_show("after a whole show")) return;
    shows++;

    // 3. after a staff long press during Introduction
    sim.run_for(5.0);
    if (!g13_staff(MS(1200), ST_IDLE, 3.0)) return;
    if (!g13_expect_show("after a staff long press in Introduction")) return;
    shows++;

    // 4. after staff short presses skip through the whole show (Idle is entered straight after a first reset)
    for (St next : {ST_PRES, ST_EXIT, ST_IDLE}) {
        sim.run_for(2.0);
        if (!g13_staff(MS(150), next, 4.0)) return;
    }
    if (!g13_expect_show("after staff skips to the end")) return;
    shows++;

    // 5. after a staff long press during Presentation (UV on)
    sim.run_for(2.0);
    if (!g13_staff(MS(150), ST_PRES, 4.0)) return;
    sim.run_for(15.0);
    if (!g13_staff(MS(1200), ST_IDLE, 3.0)) return;
    if (!g13_expect_show("after a staff long press in Presentation")) return;
    shows++;

    // 6. after a staff long press while already waiting in Idle (Idle starts again)
    g13_armed = false;
    sim.run_for(3.0);
    if (!g13_staff(MS(1200), ST_IDLE, 3.0)) return;
    sim.run_for(3.0);
    CHECK(sim.state == ST_IDLE && ring3_white(), "test set-up: not waiting in Idle with the light on");
    g13_armed = true;
    press(GP_STAFF, fake::now_us + MS(10), MS(1200));
    if (!g13_expect_show("after a staff long press in Idle")) return;
    shows++;

    // 7. the same as 3, with loop() passes of 50 us, 1 ms, 5 ms, 25 ms and 100 ms
    for (uint64_t step : {50ull, 1000ull, 5000ull, 25000ull, 100000ull}) {
        sim.step_us = step;
        sim.run_for(5.0);
        if (!g13_staff(MS(1200), ST_IDLE, 3.0)) return;
        char label[64];
        snprintf(label, sizeof label, "the same, loop() pass %llu us", (ull)step);
        if (!g13_expect_show(label)) return;
        shows++;
    }

    CHECK(count_changes_to(ST_INTRO) == shows && (int)g13_tap_t.size() == shows,
          "%d shows started from %zu taps, expected %d of each", count_changes_to(ST_INTRO), g13_tap_t.size(), shows);
    CHECK(visit_count() == (uint32_t)shows, "visit counter is %u, expected %d", visit_count(), shows);
    info("%d taps, each %.1f ms after ring 3 turned white: %d shows; slowest start %.1f ms after the tap began",
         shows, offset_us / 1e3, shows, g13_lat_max_us / 1e3);
}

// Many more offsets, one after another: staff sends the exhibit back to Idle each time.
static void t13b_sweep()
{
    sim.on_light_on = g13_on_light;
    g13_offset_us = 250;                         // power-on: a quarter of a millisecond after the light
    sim.boot();
    if (!g13_expect_show("power-on")) return;
    int shows = 1;
    const uint64_t offs[] = {0, 100, 200, 300, 400, 500, 700, 1000, 2000, 3000, 5000, 10000, 20000, 39000, 40000, 41000,
                             100000, 250000, 1000000, 2000000, 5000000, 30000000};
    for (uint64_t off : offs) {
        sim.run_for(3.0);
        g13_offset_us = off;
        if (!g13_staff(MS(1200), ST_IDLE, 3.0)) return;
        char label[64];
        snprintf(label, sizeof label, "offset %.1f ms", off / 1e3);
        bool ok = sim.run_until_state(ST_INTRO, 4.0 + off / 1e6);
        CHECK(g13_tap_t.size() == g13_taps_checked + 1, "%s: ring 3 did not turn white exactly once", label);
        CHECK(ok, "%s: a 100 ms tap that began that long after ring 3 turned white did NOT start the show", label);
        if (!ok || g13_tap_t.size() != g13_taps_checked + 1) return;
        g13_taps_checked++;
        int64_t lat = (int64_t)sim.changes.back().t_us - (int64_t)g13_tap_t.back();
        CHECK(lat >= (int64_t)MS(39) && lat <= g13_lat_limit(), "%s: the show started %.1f ms after the tap began, expected 40 to %.1f ms", label, lat / 1e3, g13_lat_limit() / 1e3);
        if (lat > g13_lat_max_us) g13_lat_max_us = lat;
        shows++;
    }
    CHECK(count_changes_to(ST_INTRO) == shows, "%d shows started, expected %d", count_changes_to(ST_INTRO), shows);
    info("%d taps at offsets from 0 to 30 s after ring 3 turned white: %d shows; slowest start %.1f ms after the tap began",
         shows, count_changes_to(ST_INTRO), g13_lat_max_us / 1e3);
}

// ====================================================================== 13c
// The reverse of 13b: while ring 3 is not white, a visitor press does nothing.
// Every tap here begins and ends with the light off. Afterwards the record is
// used to check that this really was so.
static St   g_dark_state = ST_BOOT;
static bool g_dark_armed = false;
static std::vector<std::pair<uint64_t, uint64_t>> g_dark_taps;    // [first contact, line solid HIGH again]

static void dark_tap(uint64_t t, uint64_t len, uint64_t bounce)
{
    uint64_t e = press(GP_VISITOR, t, len, bounce);
    g_dark_taps.push_back({t, e});
}

static void dark_watch()
{
    St s = current_state();
    if (s == g_dark_state) return;
    g_dark_state = s;
    if (s == ST_IDLE && g_dark_armed) {
        // Idle has just begun and its 1 s sound-board reset is starting: four taps inside that second.
        uint64_t t = fake::now_us;
        dark_tap(t + MS(5),   MS(80),  0);
        dark_tap(t + MS(200), MS(80),  MS(5));
        dark_tap(t + MS(500), MS(100), 0);
        dark_tap(t + MS(900), MS(100), MS(5));        // over about 15 ms before the light comes on
    }
}

static void t13c()
{
    // 1. taps while setup() runs
    dark_tap(SEC(0.5),  MS(100), 0);
    dark_tap(SEC(1.5),  MS(400), MS(5));
    dark_tap(SEC(3.0),  MS(100), 0);
    dark_tap(SEC(4.5),  MS(100), MS(5));
    dark_tap(SEC(5.30), MS(100), 0);                  // over about 40 ms before the light comes on
    // and two short taps on the STAFF button while setup() runs (in Idle a short staff press starts the show)
    uint64_t staff_dark_a = SEC(2.2), staff_dark_b = SEC(5.0);
    uint64_t staff_dark_a_end = press(GP_STAFF, staff_dark_a, MS(150), 0);
    uint64_t staff_dark_b_end = press(GP_STAFF, staff_dark_b, MS(150), MS(5));
    extra_observer = dark_watch;
    sim.boot();
    sim.run_for(3.0);
    CHECK(count_changes_to(ST_INTRO) == 0 && sim.state == ST_IDLE, "a tap made while setup() was running started a show");
    CHECK(!sim.light_on_during(staff_dark_a, staff_dark_a_end + MS(41)) && !sim.light_on_during(staff_dark_b, staff_dark_b_end + MS(41)),
          "test set-up: a staff tap meant for the dark was not in the dark");
    int staff_starts = 0;

    // 2. taps all through a staff-started show, and in the dark second after it
    g_dark_armed = true;
    long i = start_show(GP_STAFF);
    if (i < 0) return;
    staff_starts++;
    uint64_t t = sim.changes[(size_t)i].t_us;
    dark_tap(t + SEC(5),   MS(100), MS(5));           // Introduction
    dark_tap(t + SEC(20),  MS(400), 0);
    dark_tap(t + SEC(60),  MS(100), 0);               // Presentation
    dark_tap(t + SEC(100), SEC(2),  MS(5));
    dark_tap(t + SEC(176), MS(100), 0);               // ExitRoom
    dark_tap(t + SEC(180), MS(400), MS(5));
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    sim.run_for(3.0);
    CHECK(count_changes_to(ST_INTRO) == staff_starts && sim.state == ST_IDLE,
          "a tap during the show, or in the dark second after it, started a show (%d shows, state %s)", count_changes_to(ST_INTRO), st_name(sim.state));

    // 3. the dark second after a staff long press in Idle. Idle starts again about 41 ms after the
    //    button is let go (ring 3 goes off), and its reset then runs for a second.
    {
        uint64_t rel = press(GP_STAFF, fake::now_us + MS(10), MS(1200));
        dark_tap(rel + MS(100), MS(80),  0);
        dark_tap(rel + MS(500), MS(100), MS(5));
        dark_tap(rel + MS(940), MS(100), 0);          // over about 20 ms before the light comes on
        // a short STAFF tap in the same dark second: let go, and counted as let go, before the light
        uint64_t s0 = rel + MS(300), s1 = press(GP_STAFF, s0, MS(150), 0);
        sim.run_for(6.0);
        CHECK(!sim.light_on_during(s0, s1 + MS(41)), "test set-up: the staff tap in the dark second was not in the dark");
    }
    CHECK(count_changes_to(ST_INTRO) == staff_starts && sim.state == ST_IDLE,
          "a tap in the dark second after a staff long press in Idle started a show (%d shows, state %s)", count_changes_to(ST_INTRO), st_name(sim.state));

    // 4. the dark seconds when staff skip through a show
    if (start_show(GP_STAFF) < 0) return;
    staff_starts++;
    for (St next : {ST_PRES, ST_EXIT, ST_IDLE}) {
        sim.run_for(2.0);
        uint64_t rel = press(GP_STAFF, fake::now_us + MS(10), MS(150));
        dark_tap(rel + MS(300), MS(100), 0);          // inside the 1 s reset that every skip begins with
        CHECK(sim.run_until_state(next, 4.0), "test set-up: staff short press did not skip to %s", st_name(next));
    }
    sim.run_for(3.0);
    CHECK(count_changes_to(ST_INTRO) == staff_starts && sim.state == ST_IDLE,
          "a tap in the dark while staff skipped through the show started a show (%d shows, state %s)", count_changes_to(ST_INTRO), st_name(sim.state));

    // the record: every tap lay wholly in the dark, and some came close to the light
    int lit = 0;
    uint64_t closest = UINT64_MAX;
    for (auto &p : g_dark_taps) {
        if (sim.light_on_during(p.first, p.second)) {
            if (lit++ < 3) fail("test set-up: the tap from %.4f s to %.4f s was not wholly in the dark", p.first / 1e6, p.second / 1e6);
            continue;
        }
        for (uint64_t on : sim.light_on_t)
            if (on >= p.second && on - p.second < closest) closest = on - p.second;
    }
    CHECK(sim.light_on_t.size() == 4, "ring 3 turned white %zu times, expected 4", sim.light_on_t.size());
    info("%zu visitor taps (80 ms to 2 s long), every one with ring 3 off from start to end: no show", g_dark_taps.size());
    info("3 short staff taps with ring 3 off (two during setup(), one in the reset second): no show");
    info("the closest one ended %.1f ms before ring 3 turned white", closest / 1e3);
    CHECK(closest <= MS(30), "test set-up: no tap ended within 30 ms of the light coming on (closest %.1f ms)", closest / 1e3);
    CHECK(visit_count() == (uint32_t)staff_starts, "visit counter is %u, expected %d (the staff-started shows)", visit_count(), staff_starts);

    // and the button is not dead: with the light on, a tap starts the show
    g_dark_armed = false;
    CHECK(ring3_white(), "ring 3 is not white at the end");
    long j = start_show();
    CHECK(j >= 0, "with ring 3 white again, a tap did not start the show");
}

// ====================================================================== 13d
// A press that begins with ring 3 off and is still held when it turns white
// does not start the show either. The button has to be let go and pressed
// again. (The same rule as "a button already down at power-on is not a press".)
static St   g_hold_state = ST_BOOT;
static bool g_hold_armed = false;
static uint64_t g_hold_after_us = 0, g_hold_len_us = 0, g_hold_bounce_us = 0;
static std::pair<uint64_t, uint64_t> g_hold;

static void hold_watch()
{
    St s = current_state();
    if (s == g_hold_state) return;
    g_hold_state = s;
    if (s == ST_IDLE && g_hold_armed) {
        g_hold_armed = false;
        uint64_t t = fake::now_us + g_hold_after_us;
        g_hold = {t, press(GP_VISITOR, t, g_hold_len_us, g_hold_bounce_us)};
    }
}

static bool held_into_light(const char *what, int shows_before)
{
    sim.run_until(g_hold.second + SEC(2));
    uint64_t on = 0;
    for (uint64_t w : sim.light_on_t) if (w > g_hold.first && w < g_hold.second) on = w;
    CHECK(on != 0 && !sim.light_on_during(g_hold.first, g_hold.first),
          "%s, test set-up: the press (%.4f s to %.4f s) did not begin in the dark and end in the light", what, g_hold.first / 1e6, g_hold.second / 1e6);
    bool ok = count_changes_to(ST_INTRO) == shows_before && sim.state == ST_IDLE;
    CHECK(ok, "%s: a press that began %.1f ms BEFORE ring 3 turned white, and was held for %.1f ms after, started a show", what,
          ((double)on - (double)g_hold.first) / 1e3, ((double)g_hold.second - (double)on) / 1e3);
    if (!ok) return false;
    info("%-44s pressed %7.1f ms before the light, let go %6.1f ms after it: no show", what,
         ((double)on - (double)g_hold.first) / 1e3, ((double)g_hold.second - (double)on) / 1e3);
    // let go and pressed again, it works
    long i = start_show();
    CHECK(i >= 0, "%s: after letting go, a new tap did not start the show", what);
    return i >= 0;
}

static void t13d()
{
    extra_observer = hold_watch;
    // 1. pressed while setup() runs, still held 1.5 s after the light comes on
    g_hold = {SEC(4.0), press(GP_VISITOR, SEC(4.0), SEC(3.0), 0)};
    sim.boot();
    if (!held_into_light("pressed during setup()", 0)) return;

    // 2. pressed in the dark second after a whole show (about 120 ms before the light)
    g_hold_after_us = MS(900); g_hold_len_us = MS(600); g_hold_armed = true;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    if (!held_into_light("pressed in the dark second after a show", 1)) return;

    // 3. pressed about 5 ms before the light, after a staff long press
    sim.run_for(3.0);
    g_hold_after_us = MS(1015); g_hold_len_us = MS(300); g_hold_armed = true;
    press(GP_STAFF, fake::now_us + MS(10), MS(1200));
    CHECK(sim.run_until_state(ST_IDLE, 3.0), "test set-up: staff long press did not return to Idle");
    if (!held_into_light("pressed just before the light", 2)) return;

    // 4. pressed during ExitRoom and held right through into Idle
    for (St next : {ST_PRES, ST_EXIT}) {
        sim.run_for(2.0);
        press(GP_STAFF, fake::now_us + MS(10), MS(150));
        CHECK(sim.run_until_state(next, 4.0), "test set-up: staff short press did not skip to %s", st_name(next));
    }
    sim.run_for(2.0);
    g_hold = {fake::now_us + MS(10), press(GP_VISITOR, fake::now_us + MS(10), SEC(12), 0)};
    CHECK(sim.run_until_state(ST_IDLE, 20.0), "ExitRoom did not end");
    if (!held_into_light("pressed during ExitRoom, held into Idle", 3)) return;

    CHECK(visit_count() == 4, "visit counter is %u, expected 4", visit_count());

    // 5. the same as 3 with contacts that BOUNCE for 5 ms, begun 20 ms to 1 ms before the light.
    //    Begun 7 ms or more before the light (the bouncing is over before the light): never a show.
    //    Begun inside its own bounce time before the light: MEASURED, see the report. The sketch
    //    cannot tell such a press from one that begins as the light comes on.
    std::string measured;
    int measured_shows = 0, measured_n = 0;
    for (int before_ms : {20, 12, 8, 7, 5, 4, 3, 2, 1}) {
        sim.run_for(3.0);
        if (sim.state != ST_INTRO) { fail("5, test set-up: not in Introduction"); return; }
        int shows0 = count_changes_to(ST_INTRO);
        size_t lights0 = sim.light_on_t.size();
        // the light comes on 1020.4 ms after Idle begins (see 3)
        g_hold_after_us = MS(1020.4) - MS(before_ms); g_hold_len_us = MS(300); g_hold_bounce_us = MS(5); g_hold_armed = true;
        press(GP_STAFF, fake::now_us + MS(10), MS(1200));
        CHECK(sim.run_until_state(ST_IDLE, 3.0), "5, test set-up: staff long press did not return to Idle");
        sim.run_until(g_hold.second + SEC(2));
        if (sim.light_on_t.size() != lights0 + 1) { fail("5, test set-up: the light did not come on once"); return; }
        double real_before = ((double)sim.light_on_t[lights0] - (double)g_hold.first) / 1e3;
        CHECK(real_before > before_ms - 0.5 && real_before < before_ms + 0.5, "5, test set-up: the press began %.2f ms before the light, meant %d", real_before, before_ms);
        bool show = count_changes_to(ST_INTRO) > shows0;
        if (before_ms >= 7) {
            CHECK(!show, "5: a bouncy press begun %.1f ms before ring 3 turned white (bouncing over before the light) started a show", real_before);
        } else {
            measured_n++;
            if (show) measured_shows++;
            char b[48];
            snprintf(b, sizeof b, "%s%.1f ms: %s", measured.empty() ? "" : ", ", real_before, show ? "show" : "no show");
            measured += b;
        }
        if (!show && start_show() < 0) return;          // back into Introduction for the next round
    }
    g_hold_bounce_us = 0;
    info("bouncy presses (5 ms of bounce) begun 20, 12, 8 and 7 ms before the light: no show");
    info("MEASURED, bouncy presses begun inside their own bounce time before the light: %s", measured.c_str());
    info("  (%d of %d started a show: a known limit, the press is still bouncing when the light comes on)", measured_shows, measured_n);
}

// ====================================================================== 13e
// The staff button near the end of a show. A staff tap let go just as ExitRoom
// times out can be counted as let go while Idle is doing its 1 s sound-board
// reset, with the light off. It must not start a new show with the light off.
//
// What must happen is decided by WHEN the release is counted (the 40th sample
// HIGH), which the harness works out from its own count of the reads:
//   before ExitRoom's time-out        -> the tap skips ExitRoom
//   while ring 3 is still off         -> nothing happens
//   after ring 3 has turned white     -> the tap starts the next show
// Run with loop() passes of 100 ms. The tap is moved through all three in steps.
static void t13e()
{
    sim.step_us = MS(100);
    sim.boot();
    sim.run_for(2.0);
    int dark = 0, started = 0, skipped = 0;
    const int N = 60;
    for (int k = 0; k < N; k++) {
        if (start_show() < 0) return;
        if (!sim.run_until_state(ST_EXIT, 200.0)) { fail("round %d: did not reach ExitRoom", k + 1); return; }
        uint64_t e = sim.changes.back().t_us;
        uint64_t rel = e + SEC(9.5) + MS(40) * (uint64_t)k;      // let go 9.5 s to 11.9 s after ExitRoom began
        press(GP_STAFF, rel - MS(600), MS(600), 0);
        size_t n0 = sim.changes.size();
        size_t lights0 = sim.light_on_t.size();
        if (!sim.run_until_state(ST_IDLE, 30.0)) { fail("round %d: ExitRoom did not end", k + 1); return; }
        const Change c = sim.changes.back();
        bool by_staff = (c.t_end_us - c.t_us) > MS(1500);        // a staff skip does two resets, a time-out one
        sim.run_until(std::max(fake::now_us, rel) + SEC(3));
        bool new_show = sim.changes.size() > n0 + 1;

        // when the release was counted, and when the light came on
        uint64_t acc = 0, white = 0;
        for (const Sim::Accept &a : sim.staff_model.accepts)
            if (a.level == 1 && a.t_us >= rel) { acc = a.t_us; break; }
        if (sim.light_on_t.size() > lights0) white = sim.light_on_t[lights0];
        if (!acc || !white) { fail("round %d, test set-up: no release counted or the light did not come on", k + 1); return; }
        CHECK(acc >= rel + MS(39) && acc <= rel + MS(40), "round %d, test set-up: the release was counted %.1f ms after letting go, expected 39 to 40",
              k + 1, ((double)acc - (double)rel) / 1e3);

        if (by_staff) {
            skipped++;
            CHECK(acc <= c.t_us, "round %d: ExitRoom was skipped by a release counted only after the skip began", k + 1);
            CHECK(!new_show, "round %d: the tap skipped ExitRoom and then a show started as well", k + 1);
        } else if (acc <= white) {
            dark++;
            CHECK(!new_show, "round %d: a staff tap counted as let go %.1f ms BEFORE ring 3 turned white started a show", k + 1, ((double)white - (double)acc) / 1e3);
        } else {
            started++;
            CHECK(new_show, "round %d: a staff tap counted as let go %.1f ms AFTER ring 3 turned white did not start the show", k + 1, ((double)acc - (double)white) / 1e3);
        }
        if (sim.state != ST_IDLE) {
            press(GP_STAFF, fake::now_us + MS(10), MS(1200), 0);
            if (!sim.run_until_state(ST_IDLE, 4.0)) { fail("round %d: could not get back to Idle", k + 1); return; }
        }
        sim.run_for(2.0);
    }
    info("%d staff taps let go 9.5 s to 11.9 s after ExitRoom began (it times out at 10 s):", N);
    info("  %2d skipped ExitRoom (release counted before the time-out)", skipped);
    info("  %2d were counted as let go while ring 3 was still off: nothing happened", dark);
    info("  %2d were counted as let go with ring 3 white: the next show started", started);
    CHECK(dark >= 5 && skipped >= 3 && started >= 3,
          "test set-up: the sweep did not reach all three cases well (%d skipped, %d in the dark, %d started a show)", skipped, dark, started);
    // The always-on rule (checked at the end of every test) is what fails here
    // if a show ever starts with ring 3 off.
}

// ====================================================================== 14 (extra)
static void t14()
{
    sim.boot();
    sim.run_for(2.0);
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    sim.run_for(2.0);

    const std::set<int> outputs = {2, 3, 4, 5, 16, 17, 18, 19, LED_BUILTIN};
    const std::set<int> pullups = {6, 7, 8, 9, 14, 15};
    for (int pin = 0; pin < fake::NUM_PINS; pin++) {
        const fake::PinState &p = fake::pins[pin];
        bool touched = p.modeCalls || p.writeCalls || p.readCalls || p.analogCalls;
        if (outputs.count(pin)) {
            CHECK(p.mode == OUTPUT, "GP%d should be an output, pinMode is %d", pin, p.mode);
        } else if (pullups.count(pin)) {
            CHECK(p.mode == INPUT_PULLUP, "GP%d should be INPUT_PULLUP, pinMode is %d", pin, p.mode);
        } else {
            CHECK(!touched, "GP%d is used by the sketch (pinMode %llu, writes %llu, reads %llu) but should not be", pin,
                  (ull)p.modeCalls, (ull)p.writeCalls, (ull)p.readCalls);
        }
    }
    for (int pin : {12, 13}) {
        const fake::PinState &p = fake::pins[pin];
        CHECK(!(p.modeCalls || p.writeCalls || p.readCalls || p.analogCalls), "GP%d (old sensor pin) is still touched by the sketch", pin);
    }
    CHECK(fake::pulse_in_calls == 0, "pulseIn() was called %llu times", (ull)fake::pulse_in_calls);
    // The buttons are read by a 1 ms timer: once in setup(), then once per timer call, both pins alike.
    const fake::TimerState &tm = fake::timer;
    uint64_t r14 = fake::pins[GP_VISITOR].readCalls, r15 = fake::pins[GP_STAFF].readCalls;
    uint64_t ms_run = (fake::now_us - tm.started_us) / 1000;
    CHECK(tm.adds == 1 && tm.active && tm.delay_us == -1000,
          "the sketch did not start exactly one repeating timer of 1 ms, start to start (%llu started, running %d, delay %lld us)",
          (ull)tm.adds, tm.active ? 1 : 0, (long long)tm.delay_us);
    CHECK(tm.calls == ms_run, "the timer was called %llu times in %llu ms", (ull)tm.calls, (ull)ms_run);
    CHECK(r14 == tm.calls + 1 && r15 == tm.calls + 1,
          "buttons are not read exactly once per timer call (GP14 %llu, GP15 %llu, timer calls %llu)", (ull)r14, (ull)r15, (ull)tm.calls);
    CHECK(fake::serial_count("[Buttons]") == 0, "the sketch reported a button problem on Serial although the timer started");
    CHECK(fake::irq_off_calls > 0, "loop() never held interrupts off to pick up the button state");
    info("one 1 ms timer; GP14 and GP15 each read %llu times in %.1f s (%llu loop() passes): once per millisecond", (ull)r14, ms_run / 1e3, (ull)sim.passes);
    for (int pin : {6, 7, 8, 9})
        CHECK(fake::pins[pin].readCalls == 0, "DIP switch pin GP%d is read (%llu times); it should have no function", pin, (ull)fake::pins[pin].readCalls);
    info("outputs: GP2 GP3 GP4 GP5 GP16 GP17 GP18 GP19 and the on-board LED; inputs with pull-up: GP6-GP9, GP14, GP15");
    info("GP12 and GP13: never configured, written or read; pulseIn() never called");
}

// ====================================================================== 15 (extra)
static void t15()
{
    fake::schedule(GP_VISITOR, 0, 0);     // both buttons already down (or shorted) at power-on
    fake::schedule(GP_STAFF, 0, 0);
    sim.boot();
    size_t rst0 = pulses(GP_RST).size();
    sim.run_for(600.0);
    CHECK(sim.changes.empty() && sim.state == ST_IDLE, "a button held down from power-on started something (state %s)", st_name(sim.state));
    fake::schedule(GP_STAFF, fake::now_us + MS(10), 1);       // staff button let go
    sim.run_for(2.0);
    CHECK(sim.changes.empty() && pulses(GP_RST).size() == rst0, "letting go of a staff button that was down since power-on did something");
    fake::schedule(GP_VISITOR, fake::now_us + MS(10), 1);     // visitor button let go
    sim.run_for(2.0);
    CHECK(sim.changes.empty(), "letting go of a visitor button that was down since power-on started a show");
    CHECK(visit_count() == 0, "visit counter is %u, expected 0", visit_count());
    long i = start_show();                                    // a real press now works
    CHECK(i >= 0, "after release, a new press did not start a show");
    info("buttons down from power-on for 10 minutes: no show; after release a new press starts one");
}

// ====================================================================== 16 (extra)
static void t16()
{
    fake::files["/visits.txt"] = "41\r\n";      // left in flash by an earlier power cycle
    sim.boot();
    CHECK(fake::fs_begin_calls >= 1 && fake::fs_mounted, "the file system was not mounted in setup()");
    CHECK(fake::fs_format_calls == 0, "the file system was formatted although it mounted");
    CHECK(visit_count() == 41, "visit counter after power-on is %u, expected the stored 41", visit_count());
    sim.run_for(1.0);
    if (start_show() < 0) return;
    CHECK(visit_count() == 42, "visit counter is %u after one show, expected 42", visit_count());
    CHECK(fake::files["/visits.txt"] == "42\r\n", "/visits.txt holds \"%s\", expected \"42\"", fake::files["/visits.txt"].c_str());
    CHECK(fake::files.size() == 1, "%zu files in flash, expected only /visits.txt (no calibration file)", fake::files.size());
    info("stored count 41 loaded at power-on, 42 written at the start of the next show; only /visits.txt exists");
}

// ====================================================================== 17 (extra)
static void t17()
{
    fake::fs_present = false;                    // board built with the "no FS" flash option
    sim.boot();
    info("no FS: LittleFS.begin() called %d times, format() %d time(s), all failed", fake::fs_begin_calls, fake::fs_format_calls);
    CHECK(sim.state == ST_IDLE, "state after setup() is %s", st_name(sim.state));
    sim.run_for(1.0);
    long i = start_show();
    if (i < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    check_nominal_show(show_sig((size_t)i), "show with no file system");
    CHECK(visit_count() == 1, "visit counter in memory is %u, expected 1", visit_count());
    CHECK(fake::files.empty(), "a file was written although there is no file system");
    info("the show runs normally; the count (1) lives in memory only and is lost at power-off");
}

// ====================================================================== 18 (extra)
static void t18()
{
    sim.boot();
    sim.run_for(5.0);
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    sim.run_for(5.0);
    for (auto &r : fake::rings) {
        CHECK(r.brightness_history.size() == 1 && r.brightness == 80, "ring on GP%d: brightness set %zu time(s), last value %d; expected once, 80",
              r.pin, r.brightness_history.size(), r.brightness);
        CHECK(r.n == 7, "ring on GP%d has %d pixels, expected 7", r.pin, r.n);
    }
    CHECK(fake::rings.size() == 3, "%zu rings, expected 3", fake::rings.size());
    info("LED current asked for (20 mA per colour at full, after the brightness cap of 80):");
    for (St s : {ST_IDLE, ST_INTRO, ST_PRES, ST_EXIT})
        info("  %-12s peak %.1f mA", st_name(s), mon.led_max_mA_by_state[s]);
    CHECK(mon.led_max_mA <= 220.0, "LED current peaked at %.1f mA, above the 220 mA worst case the board was sized for", mon.led_max_mA);
    CHECK(mon.led_max_mA >= 200.0, "LED current peaked at only %.1f mA: the lights are not doing what the original does", mon.led_max_mA);
}

// ====================================================================== 19
// The buttons must work the same however long a loop() pass takes.
// Every pass here costs `step` of fake time, from power-on.
//
// Changed with the button timer: the staff hold used to be checked with one
// press of exactly 1.000 s, which the old code could only meet by counting any
// hold from 0.85 s as long when passes were slow. The hold is now measured by
// the timer to about a millisecond, so the check is the stricter pair:
// 0.95 s and 0.99 s are SHORT, 1.01 s and 1.05 s are LONG, at every speed.
// A hold of exactly 1.000 s is not tested: it sits on the line.
static void t19_at(uint64_t step)
{
    sim.step_us = step;
    sim.boot();
    sim.run_for(2.0);
    CHECK(sim.state == ST_IDLE && ring3_white(), "not waiting in Idle with the light on (state %s)", st_name(sim.state));

    const int N = 20;
    int shows = 0;
    int64_t vis_min = INT64_MAX, vis_max = 0, rst_min = INT64_MAX, rst_max = 0;
    const int64_t lat_limit = (int64_t)(MS(47) + step + MS(1));     // 40 samples, 5 ms of bounce, one pass to pick it up
    for (int k = 0; k < N; k++) {
        const uint64_t bounce = (k % 2) ? MS(5) : 0;     // every second round the contacts bounce for 5 ms
        // rounds 1, 2, 5, 6 ...: holds of 0.95 s and 1.05 s. The others: 0.99 s and 1.01 s.
        const uint64_t hold_short = (k % 4 < 2) ? MS(950) : MS(990);
        const uint64_t hold_long  = (k % 4 < 2) ? MS(1050) : MS(1010);

        // (1) a 400 ms press starts the show: visitor button in rounds 1, 2, 5, 6 ..., staff button in the others.
        //     Each round the press begins at a different point of the loop() pass.
        sim.run_for(1.5);
        if (sim.state != ST_IDLE) { fail("round %d: not in Idle (state %s)", k + 1, st_name(sim.state)); return; }
        const uint8_t pin = (k % 4 < 2) ? GP_VISITOR : GP_STAFF;
        uint64_t t0 = fake::now_us + step * (uint64_t)k / N;
        uint64_t rel = press(pin, t0, MS(400), bounce);
        bool ok = sim.run_until_state(ST_INTRO, 1.5);
        CHECK(ok, "round %d: a 400 ms press on GP%d (begun %.1f ms into a pass) did not start the show", k + 1, pin, (step * (uint64_t)k / N) / 1e3);
        if (!ok) return;
        shows++;
        int64_t lat = (int64_t)sim.changes.back().t_us - (int64_t)t0;
        if (pin == GP_VISITOR) {
            CHECK(lat >= (int64_t)MS(39) && lat <= lat_limit,
                  "round %d: the show started %.1f ms after the visitor press began, expected 40 to %.1f ms (40 samples, bounce, one loop() pass)",
                  k + 1, lat / 1e3, lat_limit / 1e3);
            if (lat < vis_min) vis_min = lat;
            if (lat > vis_max) vis_max = lat;
        }

        // (2) a staff press held 0.95 s (or 0.99 s) during the show is a SHORT press: it skips to Presentation
        sim.run_until(std::max(fake::now_us, rel) + SEC(2));
        // rounds 1 and 2: the press begins exactly as a pass starts, and 1 us after that
        const uint64_t into = (k == 0) ? 0 : (k == 1) ? 1 : step * (uint64_t)((k * 7) % N) / N;
        size_t n0 = sim.changes.size();
        press(GP_STAFF, fake::now_us + into, hold_short, bounce);
        ok = sim.run_until_state(ST_PRES, 4.0);
        ok = ok && sim.changes.size() == n0 + 1 && sim.changes.back().from == ST_INTRO;
        CHECK(ok, "round %d: a staff press held %.2f s in Introduction (begun %.1f ms into a pass, %s) was NOT a short press: state %s, last change %s -> %s",
              k + 1, hold_short / 1e6, into / 1e3, bounce ? "bouncy" : "clean", st_name(sim.state),
              sim.changes.size() > n0 ? st_name(sim.changes[n0].from) : "-", sim.changes.size() > n0 ? st_name(sim.changes[n0].to) : "-");
        if (!ok) return;

        // (3) a staff press held 1.05 s (or 1.01 s) is a LONG press: back to Idle, UV off
        sim.run_for(12.0);
        CHECK(uv_duty() == 255, "round %d: UV duty 12 s into Presentation is %d, expected 255", k + 1, uv_duty());
        const uint64_t into2 = (k == 0) ? 0 : (k == 1) ? 1 : step * (uint64_t)((k * 13) % N) / N;
        uint64_t rel2 = press(GP_STAFF, fake::now_us + into2, hold_long, bounce);
        n0 = sim.changes.size();
        ok = sim.run_until_state(ST_IDLE, 6.0);
        ok = ok && sim.changes.size() == n0 + 1 && sim.changes.back().from == ST_PRES;
        CHECK(ok, "round %d: a staff press held %.2f s in Presentation (begun %.1f ms into a pass, %s) was NOT a long press: state %s, last change %s -> %s",
              k + 1, hold_long / 1e6, into2 / 1e3, bounce ? "bouncy" : "clean", st_name(sim.state),
              sim.changes.size() > n0 ? st_name(sim.changes[n0].from) : "-", sim.changes.size() > n0 ? st_name(sim.changes[n0].to) : "-");
        if (!ok) return;
        CHECK(uv_duty() == 0, "round %d: UV duty is %d after the long press, expected 0", k + 1, uv_duty());
        int64_t rl = (int64_t)sim.changes.back().t_us - (int64_t)rel2;
        if (rl < rst_min) rst_min = rl;
        if (rl > rst_max) rst_max = rl;
    }
    info("%d rounds, each press begun at a different point of the %.2f ms loop() pass:", N, step / 1e3);
    info("  400 ms visitor press: show started %.1f to %.1f ms after the press began", vis_min / 1e3, vis_max / 1e3);
    info("  400 ms staff press: always a short press (started the show in Idle)");
    info("  staff holds of 0.95 s and 0.99 s: always short (skip). Holds of 1.01 s and 1.05 s: always long (back to Idle,");
    info("  %.0f to %.0f ms after letting go). Clean and with 5 ms of bounce.", rst_min / 1e3, rst_max / 1e3);

    // (4) one untouched show at this loop speed
    sim.run_for(2.0);
    long i = start_show();
    if (i < 0) return;
    shows++;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "the untouched show did not finish");
    ShowSig s = show_sig((size_t)i);
    check_nominal_show(s, "untouched show");
    if (s.ok) info("  an untouched show: %.3f / %.3f / %.3f s, %zu sound-line pulses, UV full at %.2f s and off at %.2f s",
                   s.d_intro(), s.d_pres(), s.d_exit(), s.sound.size(), s.uv_full / 1e6, s.uv_off / 1e6);
    CHECK(count_changes_to(ST_INTRO) == shows, "%d shows started, expected %d", count_changes_to(ST_INTRO), shows);
    CHECK(visit_count() == (uint32_t)shows, "visit counter is %u, expected %d", visit_count(), shows);
    CHECK(sim.sound_line_low_at_pass_end == 0, "a sound line was LOW at the end of a loop() pass %llu times", (ull)sim.sound_line_low_at_pass_end);
}

// ====================================================================== 20
// The buttons are sampled by a timer, so a press is seen whatever loop() is
// doing: also a press that begins and ends while one loop() pass is stuck.
// Runs passes until one blocks for want_us or longer (the LED ring is updated every 20 ms).
// reads = how often GP14 was read during that one pass.
static bool blocked_pass(uint64_t want_us, uint64_t *start, uint64_t *end, uint64_t *reads = nullptr)
{
    uint64_t give_up = fake::now_us + MS(250);
    while (fake::now_us < give_up) {
        uint64_t r0 = fake::pins[GP_VISITOR].readCalls;
        sim.pass();
        if (sim.last_block_us >= want_us) {
            *start = sim.last_pass_start_us;
            *end   = sim.last_pass_start_us + sim.last_block_us;
            // the reads made while loop() ran (not those in the harness's wait between passes)
            if (reads) *reads = fake::pins[GP_VISITOR].readCalls - r0 - sim.step_us / 1000;
            return true;
        }
    }
    fail("test set-up: no loop() pass blocked for %.1f s", want_us / 1e6);
    return false;
}

static void t20()
{
    sim.boot();
    for (uint64_t step : {250ull, 25000ull, 100000ull}) {
        sim.step_us = step;
        sim.run_for(2.0);
        CHECK(sim.state == ST_IDLE && ring3_white(), "test set-up: not waiting in Idle with the light on");
        if (sim.state != ST_IDLE) return;
        int shows0 = count_changes_to(ST_INTRO);

        // ---- A. the light is on. One loop() pass gets stuck for 1 s (the next LED update takes 1 s longer:
        //         it stands for anything that blocks). A 150 ms visitor press begins and ends inside that pass.
        {
            uint64_t t0 = fake::now_us + MS(300), t1 = press(GP_VISITOR, t0, MS(150), MS(5));
            fake::stall_next_show_us = SEC(1);
            uint64_t bs = 0, be = 0, reads = 0;
            if (!blocked_pass(SEC(1), &bs, &be, &reads)) return;
            CHECK(bs < t0 && t1 + MS(41) < be, "A, test set-up: the press (%.4f to %.4f s) was not wholly inside the blocked pass (%.4f to %.4f s)",
                  t0 / 1e6, t1 / 1e6, bs / 1e6, be / 1e6);
            CHECK(sim.light_on_during(bs, be) && ring3_white() && sim.light_off_t.size() + 1 == sim.light_on_t.size(),
                  "A, test set-up: the light was not on through the blocked pass");
            CHECK(sim.state == ST_IDLE, "A, test set-up: the state changed inside the blocked pass");
            CHECK(reads + 2 >= (be - bs) / 1000 && reads <= (be - bs) / 1000 + 2,
                  "A: GP14 was read %llu times during a loop() pass that was stuck for %.0f ms, expected once per millisecond", (ull)reads, (be - bs) / 1e3);
            bool ok = sim.run_until_state(ST_INTRO, 1.0);
            CHECK(ok, "A (loop pass %.2f ms): a 150 ms press made wholly inside a loop() pass that was stuck for 1 s was lost", step / 1e3);
            if (!ok) return;
            int64_t after = (int64_t)sim.changes.back().t_us - (int64_t)be;
            CHECK(after >= 0 && after <= (int64_t)step, "A: the show started %.2f ms after the stuck pass returned, expected in the very next pass", after / 1e3);
            info("loop pass %6.2f ms. A: 150 ms press inside a pass stuck for 1 s, light on: read %llu times, show starts in the next pass",
                 step / 1e3, (ull)reads);
            CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
            sim.run_for(3.0);
            CHECK(count_changes_to(ST_INTRO) == shows0 + 1 && sim.state == ST_IDLE, "A: one press gave %d shows", count_changes_to(ST_INTRO) - shows0);
        }

        // ---- B. two presses inside one stuck pass give ONE show, and none is kept for later
        {
            uint64_t t0 = fake::now_us + MS(300);
            press(GP_VISITOR, t0, MS(100), MS(5));
            uint64_t t1 = press(GP_VISITOR, t0 + MS(400), MS(100), 0);
            fake::stall_next_show_us = SEC(1);
            uint64_t bs = 0, be = 0;
            if (!blocked_pass(SEC(1), &bs, &be)) return;
            CHECK(bs < t0 && t1 + MS(41) < be, "B, test set-up: the two presses were not wholly inside the blocked pass");
            bool ok = sim.run_until_state(ST_INTRO, 1.0);
            CHECK(ok, "B: two presses inside one stuck pass started no show");
            if (!ok) return;
            CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
            sim.run_for(5.0);
            CHECK(count_changes_to(ST_INTRO) == shows0 + 2 && sim.state == ST_IDLE,
                  "B: two presses inside one stuck pass gave %d shows, expected 1", count_changes_to(ST_INTRO) - shows0 - 1);
            info("                      B: two presses inside one stuck pass: one show, nothing kept for later");
        }

        // ---- C. the real blocked pass: a staff skip (1 s sound-board reset, then the 0.2 s trigger pulse).
        //         A second staff tap made wholly inside it is acted on in the next pass: a second skip.
        {
            if (start_show() < 0) return;
            sim.run_for(3.0);
            size_t n0 = sim.changes.size();
            uint64_t t0 = fake::now_us + MS(20);
            press(GP_STAFF, t0, MS(150), 0);                           // first tap: skip to Presentation
            uint64_t u0 = t0 + MS(600), u1 = press(GP_STAFF, u0, MS(150), MS(5));   // second tap, inside the skip
            uint64_t r0 = 0;
            sim.run_until(t0);
            r0 = fake::pins[GP_STAFF].readCalls;
            uint64_t ra = fake::now_us;
            bool ok = sim.run_until_state(ST_PRES, 3.0);
            CHECK(ok, "C, test set-up: the first staff tap did not skip to Presentation");
            if (!ok) return;
            const Change c1 = sim.changes[n0];
            uint64_t reads = fake::pins[GP_STAFF].readCalls - r0, ms = (fake::now_us - ra) / 1000;
            CHECK(c1.t_end_us - c1.t_us >= MS(1200), "C, test set-up: the skip pass blocked only %.0f ms", (c1.t_end_us - c1.t_us) / 1e3);
            CHECK(c1.t_us < u0 && u1 + MS(41) < c1.t_end_us, "C, test set-up: the second tap (%.4f to %.4f s) was not wholly inside the skip pass (%.4f to %.4f s)",
                  u0 / 1e6, u1 / 1e6, c1.t_us / 1e6, c1.t_end_us / 1e6);
            CHECK(reads + 2 >= ms && reads <= ms + 2, "C: GP15 was read %llu times in %llu ms that include the 1 s sound-board reset", (ull)reads, (ull)ms);
            sim.run_for(3.0);
            CHECK(sim.changes.size() == n0 + 2 && sim.state == ST_EXIT,
                  "C: a staff tap made wholly inside the 1.2 s skip pass was lost or counted twice (state %s, %zu changes)", st_name(sim.state), sim.changes.size() - n0);
            if (sim.changes.size() == n0 + 2) {
                int64_t after = (int64_t)sim.changes[n0 + 1].t_us - (int64_t)c1.t_end_us;
                CHECK(after >= 0 && after <= (int64_t)step, "C: the second skip came %.2f ms after the first pass returned, expected in the very next pass", after / 1e3);
            }
            info("                      C: staff tap inside the 1.2 s pass of a skip (sound-board reset): seen, second skip in the next pass");
            press(GP_STAFF, fake::now_us + MS(10), MS(1200), 0);
            CHECK(sim.run_until_state(ST_IDLE, 4.0), "could not get back to Idle");
        }
    }
}

// ====================================================================== 21
// If the timer cannot be started the sketch says so once on Serial and reads
// the buttons once per loop() pass instead, with the same rule of 40 samples.
static void t21()
{
    fake::timer_fail = true;
    sim.boot();
    CHECK(fake::timer.adds == 1 && !fake::timer.active && fake::timer.calls == 0, "test set-up: the timer was not asked for once and refused");
    int lines = fake::serial_count("[Buttons]");
    CHECK(lines == 1, "the sketch printed %d line(s) about the buttons on Serial, expected exactly one saying the timer is missing", lines);
    for (const std::string &l : fake::serial_log)
        if (l.find("[Buttons]") != std::string::npos) info("Serial: %s", l.c_str());

    for (uint64_t step : {250ull, 1000ull}) {
        sim.step_us = step;
        sim.run_for(2.0);
        CHECK(sim.state == ST_IDLE && ring3_white(), "not waiting in Idle with the light on");
        int shows0 = count_changes_to(ST_INTRO);
        uint64_t r0 = fake::pins[GP_VISITOR].readCalls, p0 = sim.passes;

        // noise does nothing
        uint64_t t = glitch_train(GP_VISITOR, fake::now_us + MS(10), 300, MS(5), {5, 7, 11});
        t = glitch_train(GP_VISITOR, t + MS(50), 10, MS(30), {30, 100});
        sim.run_until(t + SEC(1));
        CHECK(count_changes_to(ST_INTRO) == shows0, "loop pass %.2f ms, no timer: 5 ms and 30 ms glitches started a show", step / 1e3);
        if (sim.state != ST_IDLE) return;

        // a bouncy 150 ms visitor press starts the show
        uint64_t t0 = fake::now_us + MS(10);
        press(GP_VISITOR, t0, MS(150), MS(5));
        bool ok = sim.run_until_state(ST_INTRO, 1.0);
        CHECK(ok, "loop pass %.2f ms, no timer: a 150 ms press did not start the show", step / 1e3);
        if (!ok) return;
        double lat = ((double)sim.changes.back().t_us - (double)t0) / 1e3;
        CHECK(lat >= 35.0 && lat <= 100.0, "loop pass %.2f ms, no timer: the show started %.1f ms after first contact, expected 35 to 100 ms", step / 1e3, lat);

        // staff: 0.95 s is short (skip), 1.05 s is long (back to Idle)
        sim.run_for(3.0);
        staff_press(MS(950), ST_PRES, "no timer: 0.95 s staff press in Introduction (short: skip)");
        sim.run_for(3.0);
        staff_press(MS(1050), ST_IDLE, "no timer: 1.05 s staff press in Presentation (long: back to Idle)");
        sim.run_for(3.0);

        // a held button gives one show
        uint64_t rel = press(GP_VISITOR, fake::now_us + MS(10), SEC(200), MS(5));
        sim.run_until(rel + SEC(5));
        CHECK(count_changes_to(ST_INTRO) == shows0 + 2 && sim.state == ST_IDLE,
              "loop pass %.2f ms, no timer: a button held for 200 s gave %d show(s), expected 1", step / 1e3, count_changes_to(ST_INTRO) - shows0 - 1);
        uint64_t reads = fake::pins[GP_VISITOR].readCalls - r0, passes = sim.passes - p0;
        CHECK(reads <= passes, "no timer: GP14 was read %llu times in %llu loop() passes, expected at most once per pass", (ull)reads, (ull)passes);
        info("loop pass %.2f ms, no timer: noise ignored; 150 ms press starts the show after %.1f ms; staff 0.95 s short, 1.05 s long; held button one show",
             step / 1e3, lat);
    }
    CHECK(fake::serial_count("[Buttons]") == 1, "the line about the missing timer was printed %d times, expected once", fake::serial_count("[Buttons]"));
    CHECK(fake::timer.calls == 0 && fake::timer.adds == 1, "the timer was asked for again or called");

    // MEASURED, not a requirement: without the timer a press has to last 40 loop() passes.
    sim.step_us = MS(5);
    sim.run_for(2.0);
    int shows1 = count_changes_to(ST_INTRO);
    press(GP_VISITOR, fake::now_us + MS(10), MS(150), 0);
    sim.run_for(2.0);
    bool short_ok = count_changes_to(ST_INTRO) > shows1;
    if (short_ok) { CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish"); sim.run_for(2.0); }
    int shows2 = count_changes_to(ST_INTRO);
    press(GP_VISITOR, fake::now_us + MS(10), MS(400), 0);
    bool long_ok = sim.run_until_state(ST_INTRO, 2.0);
    info("MEASURED with no timer and 5 ms loop() passes: a 150 ms press %s, a 400 ms press %s (40 samples now take 40 passes)",
         short_ok ? "starts the show" : "is too short to count", long_ok ? "starts the show" : "does NOT start the show");
    CHECK(long_ok && count_changes_to(ST_INTRO) == shows2 + 1, "no timer, 5 ms passes: a 400 ms press did not start the show");
}

// ====================================================================== 22
// The one time the timer cannot run: while the visit count is written to
// flash, the real core holds interrupts off (tens of milliseconds for a flash
// erase). When they come back on, the SDK makes all the timer calls it missed
// at once. Those calls see the pins at ONE instant and must count as ONE sample.
static uint64_t g22_hold_start = 0, g22_hold_len = 0;
static int      g22_holds = 0;
static void g22_on_hold(uint64_t start, uint64_t len)
{
    g22_holds++;
    g22_hold_start = start;
    g22_hold_len   = len;
    // a 5 ms LOW on the staff line that is there at the instant interrupts come back on
    glitch(GP_STAFF, start + len - MS(2), MS(5));
}

static void t22()
{
    sim.boot();
    sim.run_for(2.0);
    fake::fs_write_irq_off_us = MS(50);
    fake::on_fs_irq_hold = g22_on_hold;

    for (int k = 0; k < 3; k++) {
        uint64_t late0 = fake::timer.late_calls;
        g22_holds = 0;
        long i = start_show();                       // the visit count is saved as the show starts
        if (i < 0) return;
        CHECK(g22_holds == 1, "test set-up: interrupts were held off %d times as the show started, expected once", g22_holds);
        uint64_t late = fake::timer.late_calls - late0;
        CHECK(late >= 49 && late <= 51, "test set-up: %llu timer calls were made late in one go, expected about 50", (ull)late);
        sim.run_until(g22_hold_start + g22_hold_len + MS(300));
        int low_run = sim.staff_model.last_low_run;          // LOW reads of GP15 the sketch made for this glitch
        CHECK(low_run >= 1 && low_run <= 5,
              "round %d: the sketch read GP15 LOW %d times in a row around the hold-off; the glitch was 5 ms long, 3 ms of it after the hold-off", k + 1, low_run);
        sim.run_until(g22_hold_start + g22_hold_len + SEC(3));
        size_t changes_in_show = sim.changes.size() - (size_t)i;
        CHECK(sim.state == ST_INTRO && changes_in_show == 1,
              "round %d: %llu late timer calls that all saw GP15 LOW at one instant were taken for a staff press (state %s); last reads of GP15: %s",
              k + 1, (ull)late, st_name(sim.state), sim.staff_reads_text().c_str());
        info("round %d: interrupts off for %.0f ms, then %llu timer calls at once with GP15 LOW: %d LOW sample(s) counted, no skip", k + 1,
             g22_hold_len / 1e3, (ull)late, low_run);
        if (sim.state != ST_INTRO) return;

        // the staff button still works afterwards: 0.95 s short, then 1.05 s long
        staff_press(MS(950), ST_PRES, "after the hold-off: 0.95 s staff press (short: skip)");
        sim.run_for(2.0);
        staff_press(MS(1050), ST_IDLE, "after the hold-off: 1.05 s staff press (long: back to Idle)");
        sim.run_for(3.0);
    }
    // a staff press held right through the hold-off is still one press of the right length
    {
        g22_holds = 0;
        fake::on_fs_irq_hold = nullptr;
        uint64_t t0 = fake::now_us + MS(20);
        press(GP_VISITOR, t0, MS(150), 0);                     // starts the show about 40 ms later
        uint64_t rel = press(GP_STAFF, t0 - MS(10), MS(700), 0);   // down before the show starts, up 0.7 s later
        bool ok = sim.run_until_state(ST_INTRO, 1.0);
        CHECK(ok, "test set-up: the visitor press did not start the show");
        if (!ok) return;
        size_t n0 = sim.changes.size();
        sim.run_until(rel + SEC(3));
        CHECK(sim.changes.size() == n0 + 1 && sim.state == ST_PRES,
              "a 0.7 s staff press held through the 50 ms hold-off was not one short press (state %s, %zu changes)", st_name(sim.state), sim.changes.size() - n0);
        info("a 0.7 s staff press held through the hold-off: one short press, one skip");
    }
    CHECK(fake::waits_with_irqs_off == 0, "the sketch waited with interrupts off");
}

// ====================================================================== 23 (UV PWM above hearing)
static void t23()
{
    sim.boot();
    const fake::PinState &uv = fake::pins[GP_UV];

    // (a) what setup() asks the core for
    CHECK(fake::pwm_freq_calls == 1 && fake::pwm_range_calls == 1,
          "setup() called analogWriteFreq() %d times and analogWriteRange() %d times, expected once each",
          fake::pwm_freq_calls, fake::pwm_range_calls);
    CHECK(uv.pwm && uv.analogCalls >= 1, "GP17 was not set up with analogWrite() in setup()");
    CHECK(uv.pwm_freq_at_write >= UV_PWM_MIN_HZ && uv.pwm_freq_at_write <= UV_PWM_MAX_HZ,
          "GP17's PWM frequency is %u Hz, expected %u to %u Hz (above hearing)", uv.pwm_freq_at_write, UV_PWM_MIN_HZ, UV_PWM_MAX_HZ);
    CHECK(uv.pwm_range_at_write == 255, "GP17's PWM range is %u, expected 255", uv.pwm_range_at_write);
    info("setup(): analogWriteFreq(%u), analogWriteRange(%u), GP17 duty %d", uv.pwm_freq_at_write, uv.pwm_range_at_write, uv.duty);

    // (b) what the real core (arduino-pico 5.6.0) makes of it, at every system clock the board menus offer.
    //     The defaults are 200 MHz on the original Pico and 150 MHz on the Pico 2 / Pico 2 W.
    const uint32_t clocks_mhz[] = {50, 100, 120, 125, 128, 133, 150, 176, 200, 225, 240, 250, 276, 300};
    double hz_lo = 1e12, hz_hi = 0;
    for (uint32_t mhz : clocks_mhz) {
        fake::PwmHw h = fake::pwm_hardware(mhz * 1000000u, uv.pwm_freq_at_write, uv.pwm_range_at_write);
        CHECK(h.div_ok, "%u MHz: PWM clock divider %.4f is outside the hardware's 1 to 255.94", mhz, h.div);
        CHECK(h.pseudo == 1 && h.slow == 1 && h.wrap == 254,
              "%u MHz: the core rescales the range (pseudo-scale %d, slow-scale %d, wrap %u); expected wrap 254", mhz, h.pseudo, h.slow, h.wrap);
        CHECK(h.hz >= UV_PWM_MIN_HZ && h.hz <= UV_PWM_MAX_HZ, "%u MHz: the pin gets %.0f Hz, expected %u to %u Hz", mhz, h.hz, UV_PWM_MIN_HZ, UV_PWM_MAX_HZ);
        CHECK(h.level(0) == 0, "%u MHz: brightness 0 sets level %u, expected 0 (always low: light fully off)", mhz, h.level(0));
        CHECK(h.level(255) > h.wrap, "%u MHz: brightness 1.0 sets level %u, not above wrap %u (the output would not be steady on)", mhz, h.level(255), h.wrap);
        CHECK(h.level(127) == 127 && h.level(1) == 1, "%u MHz: duty 127 / 1 set levels %u / %u, expected 127 / 1", mhz, h.level(127), h.level(1));
        hz_lo = std::min(hz_lo, h.hz);
        hz_hi = std::max(hz_hi, h.hz);
        if (mhz == 200 || mhz == 150)
            info("%u MHz (default %s): divider %.4f, wrap %u, %.0f Hz; one duty step %.1f ns", mhz, mhz == 200 ? "Pico" : "Pico 2",
                 h.div, h.wrap, h.hz, 1e9 / (h.hz * (h.wrap + 1)));
    }
    info("over every menu clock from 50 to 300 MHz the pin gets %.0f to %.0f Hz", hz_lo, hz_hi);

    // (c) the brightness maths is unchanged: 0 / 0.5 / 1.0 give duty 0 / 127 / 255. Called in Presentation, where a
    //     lit UV is allowed (the always-on rule checks every other state); the show then carries on as normal.
    sim.run_for(1.0);
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach Presentation");
    if (sim.state != ST_PRES) return;
    const float bright[] = {0.0f, 0.5f, 1.0f};
    const int   want[]   = {0, 127, 255};
    for (int k = 0; k < 3; k++) {
        UVLight.SetBrightness(bright[k]);
        CHECK(uv.pwm && uv.duty == want[k] && uv_duty() == want[k], "SetBrightness(%.1f) gave duty %d (PWM %d), expected %d",
              bright[k], uv.duty, uv.pwm ? 1 : 0, want[k]);
        CHECK(uv.pwm_freq_at_write >= UV_PWM_MIN_HZ && uv.pwm_freq_at_write <= UV_PWM_MAX_HZ,
              "SetBrightness(%.1f) wrote GP17 at %u Hz", bright[k], uv.pwm_freq_at_write);
    }
    info("SetBrightness 0 / 0.5 / 1.0 -> duty 0 / 127 / 255 at %u Hz", uv.pwm_freq_at_write);
    bool back = sim.run_until_state(ST_IDLE, 200.0);
    CHECK(back, "the show did not finish after the direct brightness calls");
    CHECK(uv_duty() == 0, "UV duty is %d back in Idle, expected 0", uv_duty());

    // (d) analogWriteFreq() is global in arduino-pico: nothing else may change it, and no other pin may run as PWM
    CHECK(fake::pwm_freq_calls == 1 && fake::pwm_range_calls == 1,
          "after a show analogWriteFreq() has been called %d times and analogWriteRange() %d times, expected once each (in setup())",
          fake::pwm_freq_calls, fake::pwm_range_calls);
    int other = -1;
    for (const fake::PinEvent &e : fake::events)
        if (e.kind == fake::K_PWM && e.pin != GP_UV) { other = e.pin; break; }
    CHECK(other < 0, "GP%d was driven with analogWrite(); only GP17 (UV) may use PWM", other);
}

// ====================================================================== registry
struct TestDef {
    const char *name;
    const char *title;
    void (*fn)();
};

// The part of a name before the first '_' is the test's short id (used in the mutant table).
static const TestDef g_tests[] = {
    {"01_boot_idle_one_hour",        "Boot goes to Idle and stays there for an hour; no trigger; UV 0", t01},
    {"02_press_with_bounce",         "Bouncy visitor press starts the show within 100 ms; GP4 LOW once for 200 ms", t02},
    {"03_full_timeline",             "One show: state changes, one trigger per state, back to Idle", t03},
    {"04_uv_safety",                 "UV is 0 outside Presentation at every instant; ramp 10 s, hold to 80 s, off by 90 s", t04},
    {"05_presses_during_show",       "Visitor presses during the show (incl. bursts of 50) change nothing", t05},
    {"06_button_held_down",          "Visitor button held for 30 minutes: exactly one show", t06},
    {"07_noise_glitches",            "1000 x 1 ms and 1000 x 5 ms glitches on GP14 never start a show", t07},
    {"07b_noise_through_shows",      "Constant noise on GP14 through 8 staff-started shows starts no extra show", t07b},
    {"07c_39_samples_are_nothing",   "39 samples at a new level are nothing, 40 are a press or a release (both buttons); glitches each side of a stall", t07c},
    {"08_staff_button",              "Staff button: long press to Idle from every state (UV 0 at once), short press skips / starts", t08},
    {"09_responsiveness",            "No loop() pass over 1.1 s in visitor-run shows; Idle loop at least 50 passes a second", t09},
    {"09b_staff_skip_block_measured","MEASURED: staff short-press skips block 1.2 s to 2.0 s (over the 1.1 s line; original behaviour)", t09b},
    {"10_endurance_200_shows",       "200 shows back to back, all the same; visit counter +200", t10},
    {"11_clock_wrap",                "Show that starts 30 s before the 49.7-day millis() wrap runs normally, and so does the next", t11},
    {"11b_press_across_wrap",        "Visitor press whose debounce spans the millis() wrap starts the show", t11b},
    {"11c_staff_hold_across_wrap",   "Staff long press held across the millis() wrap is still a long press", t11c},
    {"11d_idle_across_wrap",         "A show, then the millis() wrap while waiting in Idle, then another show: both normal", t11d},
    {"12_sound_lines_idle_high",     "GP2 GP3 GP4 GP5 are HIGH except deliberate 200 ms / 10 ms pulses", t12},
    {"13_button_light_ring3",        "Ring 3 is off through setup() and every sound-board reset, white in Idle, not white during the show", t13},
    {"13b-0ms_tap_as_light_comes_on",   "A 100 ms tap that begins the instant ring 3 turns white starts the show (power-on, after a show, after staff presses)", [] { t13b_at(0); }},
    {"13b-1ms_tap_as_light_comes_on",   "The same, tap begins 1 ms after ring 3 turns white", [] { t13b_at(MS(1)); }},
    {"13b-50ms_tap_as_light_comes_on",  "The same, tap begins 50 ms after ring 3 turns white", [] { t13b_at(MS(50)); }},
    {"13b-500ms_tap_as_light_comes_on", "The same, tap begins 500 ms after ring 3 turns white", [] { t13b_at(MS(500)); }},
    {"13b-sweep_tap_offsets",        "The same for 23 more offsets from 0 to 30 s after ring 3 turns white", t13b_sweep},
    {"13c_presses_in_the_dark",      "While ring 3 is not white no visitor press and no short staff press starts a show (setup, show, reset seconds)", t13c},
    {"13d_held_as_light_comes_on",   "A press begun with ring 3 off and still held when it turns white starts no show; a new press does", t13d},
    {"13e_staff_tap_as_show_ends",   "A staff tap let go as ExitRoom times out: nothing if counted with ring 3 off, next show if counted with it white", t13e},
    {"14_pins_used",                 "Only the expected pins are used; GP12, GP13 and pulseIn() never", t14},
    {"15_buttons_down_at_power_on",  "Buttons already down at power-on start nothing", t15},
    {"16_visit_counter_file",        "Visit count is loaded from flash at power-on and saved at each show", t16},
    {"17_no_file_system",            "With the \"no FS\" flash option the show still runs; the count is not saved", t17},
    {"18_led_brightness_and_current","LED brightness cap stays 80; LED current stays within 220 mA", t18},
    {"20_press_inside_blocked_pass", "A press made wholly inside one stuck loop() pass (light on) is seen when the pass returns; so is a staff tap inside the 1 s reset", t20},
    {"21_no_timer_fallback",         "If the 1 ms timer cannot be started: one line on Serial, buttons read once per loop() pass, same 40-sample rule", t21},
    {"22_interrupts_held_off",       "Timer calls made late in one go (interrupts off for a flash write) count as one sample, not fifty", t22},
    {"23_uv_pwm_above_hearing",      "UV PWM 20 to 40 kHz with range 255 (also as the real core sets it up, 50 to 300 MHz); brightness 0 / 0.5 / 1 -> duty 0 / 127 / 255", t23},
    // ---- every loop() pass takes 0.25 (the usual harness step), 1, 5, 25, 30, 50 or 100 ms
    {"19-0.25ms_loop_buttons",       "loop() pass 0.25 ms: 400 ms press starts the show; staff 0.95 s short, 1.05 s long; show timeline holds", [] { t19_at(250); }},
    {"19-1ms_slow_loop_buttons",     "loop() pass 1 ms: the same", [] { t19_at(MS(1)); }},
    {"19-5ms_slow_loop_buttons",     "loop() pass 5 ms: the same", [] { t19_at(MS(5)); }},
    {"19-25ms_slow_loop_buttons",    "loop() pass 25 ms: the same", [] { t19_at(MS(25)); }},
    {"19-30ms_slow_loop_buttons",    "loop() pass 30 ms: the same", [] { t19_at(MS(30)); }},
    {"19-50ms_slow_loop_buttons",    "loop() pass 50 ms: the same", [] { t19_at(MS(50)); }},
    {"19-100ms_slow_loop_buttons",   "loop() pass 100 ms: the same", [] { t19_at(MS(100)); }},
    {"07-1ms_noise_glitches",        "loop() pass 1 ms: 1000 x 1 ms and 1000 x 5 ms glitches on GP14 never start a show", [] { t07_at(MS(1)); }},
    {"07-5ms_noise_glitches",        "loop() pass 5 ms: the same", [] { t07_at(MS(5)); }},
    {"07-25ms_noise_glitches",       "loop() pass 25 ms: the same", [] { t07_at(MS(25)); }},
    {"07-30ms_noise_glitches",       "loop() pass 30 ms: the same", [] { t07_at(MS(30)); }},
    {"07-50ms_noise_glitches",       "loop() pass 50 ms: the same", [] { t07_at(MS(50)); }},
    {"07-100ms_noise_glitches",      "loop() pass 100 ms: the same", [] { t07_at(MS(100)); }},
    {"07b-1ms_noise_through_shows",  "loop() pass 1 ms: constant noise on GP14 through 8 staff-started shows starts no extra show", [] { t07b_at(MS(1)); }},
    {"07b-5ms_noise_through_shows",  "loop() pass 5 ms: the same", [] { t07b_at(MS(5)); }},
    {"07b-25ms_noise_through_shows", "loop() pass 25 ms: the same", [] { t07b_at(MS(25)); }},
    {"07b-30ms_noise_through_shows", "loop() pass 30 ms: the same", [] { t07b_at(MS(30)); }},
    {"07b-50ms_noise_through_shows", "loop() pass 50 ms: the same", [] { t07b_at(MS(50)); }},
    {"07b-100ms_noise_through_shows","loop() pass 100 ms: the same", [] { t07b_at(MS(100)); }},
    {"07c-1ms_39_samples_are_nothing",   "loop() pass 1 ms: 39 samples at a new level are nothing, 40 are a press or a release (both buttons)", [] { t07c_at(MS(1)); }},
    {"07c-5ms_39_samples_are_nothing",   "loop() pass 5 ms: the same", [] { t07c_at(MS(5)); }},
    {"07c-25ms_39_samples_are_nothing",  "loop() pass 25 ms: the same", [] { t07c_at(MS(25)); }},
    {"07c-30ms_39_samples_are_nothing",  "loop() pass 30 ms: the same", [] { t07c_at(MS(30)); }},
    {"07c-50ms_39_samples_are_nothing",  "loop() pass 50 ms: the same", [] { t07c_at(MS(50)); }},
    {"07c-100ms_39_samples_are_nothing", "loop() pass 100 ms: the same", [] { t07c_at(MS(100)); }},
};

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "--list")) {
        for (const TestDef &t : g_tests) printf("%s\n", t.name);
        return 0;
    }
    if (argc != 2) {
        fprintf(stderr, "usage: %s <test name> | --list\n", argv[0]);
        return 2;
    }
    for (const TestDef &t : g_tests) {
        if (strcmp(argv[1], t.name)) continue;
        alarm(900);                                  // a hung test is killed, which counts as a failure
        fake::trace = getenv("MM_TRACE") != nullptr;
        printf("--- %s: %s\n", t.name, t.title);
        t.fn();
        // Rules that are checked in EVERY test, whatever else it is about.
        CHECK(fake::callback_violations == 0,
              "ALWAYS-ON RULE: the timer callback did something other than read pins, %llu time(s); the first: it %s",
              (ull)fake::callback_violations, fake::callback_first_violation.c_str());
        CHECK(fake::irq_off_depth == 0 && fake::waits_with_irqs_off == 0,
              "ALWAYS-ON RULE: interrupts were left off (depth %d) or the sketch waited with them off (%llu times)",
              fake::irq_off_depth, (ull)fake::waits_with_irqs_off);
        CHECK(sim.shows_started_light_off == 0,
              "ALWAYS-ON RULE: %llu show(s) started while ring 3 (the white \"press me\" light) was off; first at %.4f s",
              (ull)sim.shows_started_light_off, sim.first_dark_start_us / 1e6);
        CHECK(mon.uv_violations == 0,
              "ALWAYS-ON RULE: UV was on outside Presentation at %llu recorded instants; first at %.3f s in %s with duty %d",
              (ull)mon.uv_violations, mon.uv_first_t_us / 1e6, st_name(mon.uv_first_state), mon.uv_first_duty);
        printf("%s %s  %s\n", g_failures ? "FAIL" : "PASS", t.name, t.title);
        return g_failures ? 1 : 0;
    }
    fprintf(stderr, "no test named %s\n", argv[1]);
    return 2;
}
