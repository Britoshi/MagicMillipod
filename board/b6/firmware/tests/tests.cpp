// Host tests for the MagicMillipod sketch, board B.6 (Mega 2560).
// Each test runs in its own process (the sketch keeps global state), so the
// program runs ONE test per start: mm_tests <name>. run_tests.sh runs them all,
// in each of the four builds (default, fridgeB, volB, pins).
#include "harness.h"
#include "DimmedLight.hpp"    // the sketch's own lights (tests 23 and 50 call them directly)
#include "Schedule.hpp"       // the sketch's own fade shape (test 50 sweeps it)
#include "Settings.hpp"       // the sketch's own EEPROM records (read back by the volume and visit tests)
#include "SoundBoard.hpp"
#include "SwitchController.hpp"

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

// Dimming PWM: above hearing (B.5 tests/sim/UV_AUDIO_NOISE.md: at 1 kHz it was heard in the speaker). 20 kHz is the
// top of hearing; 40 kHz keeps the switching loss near the 25 kHz the board was checked at.
static const uint32_t UV_PWM_MIN_HZ = 20000;
static const uint32_t UV_PWM_MAX_HZ = 40000;

// The longest a loop() pass may block: the pass that enters Idle (or skips) and restarts the sound board.
// MEASURED with the board model (start-up 0.7 s, volume from 204 to 100): about 1.55 s. Limit with margin.
static const uint64_t RESTART_MAX_US = MS(2000);

// MEASURED with the sound-board model (fake/fake_soundboard.cpp: start-up 0.7 s, power-up volume 204):
// Idle begins, ring 3 stays off while Idle restarts the sound board (reset pulse, start-up, 0.3 s settle,
// volume 204 -> 100 in 52 steps of about 9.4 ms), then turns white. B.5 was 1020 ms (reset pulse + 1 s).
// Pins mode: reset, 1 s start-up wait, 102 Vol- pulses and 50 Vol+ pulses of 30 ms each.
static const uint64_t IDLE_DARK_US = PINS_MODE ? MS(5577) : MS(1577);
// setup() ends (and ring 3 first turns white) at about this time after power-on: 3 s of start-up wait plus one restart.
static const uint64_t SETUP_END_US = PINS_MODE ? MS(8988) : MS(4988);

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
    uint64_t rel = press(D_STAFF, t0, hold_us);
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

    CHECK(sfx_tracks(-1) == 0, "%d track(s) played with no input", sfx_tracks(-1));
    auto rst = pulses(D_SFX_RST);
    for (const Low &l : rst)
        CHECK(l.start < sim.setup_end_us, "reset pulse on D27 after start-up, at %.3f s", l.start / 1e6);
    CHECK(rst.size() == 1 && sfx_resets() == 1, "%zu reset pulse(s) on D27, expected exactly 1 (in setup())", rst.size());
    info("D27 (reset): %zu LOW pulse(s) of 10 ms, all inside setup(); no track played", rst.size());
    CHECK(mon.fridge_max_duty == 0, "fridge LED duty reached %d, expected 0 the whole time", mon.fridge_max_duty);

    CHECK(mon.uv_max_duty == 0, "UV duty reached %d, expected 0 the whole time", mon.uv_max_duty);
    CHECK(mon.uv_violations == 0, "UV was on outside Presentation");
    CHECK(visit_count() == 0, "visit counter is %u, expected 0", visit_count());
    info("%llu loop() passes in one hour; UV and fridge LED off the whole time", (ull)sim.passes);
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
        press(D_VISITOR, t0, MS(150), MS(5));         // 5 ms of bounce on press and on release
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
        int n = sfx_tracks(0, t0, s.t_idle_end + 1);
        CHECK(n == 1, "loop pass %llu us: track 0 started %d times, expected exactly once", (ull)step, n);
        uint64_t t_track = 0;
        for (const fake::sfx::Event &e : fake::sfx::log)
            if (e.type == fake::sfx::EV_TRACK && e.a == 0 && e.t_us >= t0) { t_track = e.t_us; break; }
        CHECK(t_track && t_track <= t0 + MS(160), "loop pass %llu us: track 0 started %.1f ms after first contact, limit 160 ms", (ull)step, ((double)t_track - (double)t0) / 1e3);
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
        for (const SoundEv &p : s.sound)
            info("sound board: %s at %.3f s after the start%s", sound_ev_name(p), p.rel_us / 1e6,
                 p.kind ? (" (volume " + std::to_string(p.level) + ")").c_str() : "");
        info("UV: on %.3f, full %.3f, falls from %.3f, off %.3f s into the Presentation", s.uv.first_on / 1e6, s.uv.full / 1e6, s.uv.fall / 1e6, s.uv.off / 1e6);
        info("fridge LED: on %.3f, full %.3f, falls from %.3f, off %.3f s into the %s", s.fridge.first_on / 1e6, s.fridge.full / 1e6,
             s.fridge.fall / 1e6, s.fridge.off / 1e6, FRIDGE_B ? "Presentation" : "Introduction");
        CHECK(sfx_tracks(1, s.t_intro, s.t_idle_end + 1) == 1, "track 1 did not start exactly once");
        CHECK(sfx_tracks(2, s.t_intro, s.t_idle_end + 1) == 1, "track 2 did not start exactly once");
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
    info("UV in Presentation: first on %.3f s, full at %.3f s, starts to fall %.3f s, 0 at %.3f s; peak %d of %d counts",
         s.uv.first_on / 1e6, s.uv.full / 1e6, s.uv.fall / 1e6, s.uv.off / 1e6, s.uv.max, DUTY_FULL);
    info("worst distance from a straight ramp: %.4f of full", s.uv.worst_err);
    CHECK(fake::pins[D_UV].pwm_hz >= UV_PWM_MIN_HZ && fake::pins[D_UV].pwm_hz <= UV_PWM_MAX_HZ,
          "UV PWM ran at %.0f Hz; expected %u to %u Hz (above hearing, test 23)", fake::pins[D_UV].pwm_hz, UV_PWM_MIN_HZ, UV_PWM_MAX_HZ);

    // (b) staff short press skips out of Presentation while UV is at full
    sim.run_for(2.0);
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach Presentation");
    sim.run_for(PRES_UV_FULL_S);
    CHECK(uv_duty() == DUTY_FULL, "UV duty %.0f s into Presentation is %d, expected full (%d)", PRES_UV_FULL_S, uv_duty(), DUTY_FULL);
    press(D_STAFF, fake::now_us + MS(10), MS(200));
    CHECK(sim.run_until_state(ST_EXIT, 4.0), "staff short press did not skip to ExitRoom");
    CHECK(uv_duty() == 0, "UV duty is %d right after the skip to ExitRoom, expected 0", uv_duty());
    sim.run_for(5.0);
    CHECK(uv_duty() == 0, "UV duty is %d during ExitRoom after a skip, expected 0", uv_duty());
    CHECK(sim.run_until_state(ST_IDLE, 20.0), "did not return to Idle");

    // (c) staff long press out of Presentation while UV is at full
    sim.run_for(2.0);
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach Presentation");
    sim.run_for(PRES_UV_FULL_S);
    CHECK(uv_duty() == DUTY_FULL, "UV duty %.0f s into Presentation is %d, expected full", PRES_UV_FULL_S, uv_duty());
    press(D_STAFF, fake::now_us + MS(10), MS(1300));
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
    press(D_VISITOR, t + SEC(5), MS(150));                            // Introduction: one press
    burst(D_VISITOR, t + SEC(10), 50, MS(60), MS(60), MS(2));         //               50 rapid presses
    press(D_VISITOR, t + SEC(57), MS(150));                           // Presentation: one press
    burst(D_VISITOR, t + SEC(70), 50, MS(60), MS(60), MS(2));         //               50 rapid presses
    press(D_VISITOR, t + SEC(120), SEC(3));                           //               one 3 s hold
    press(D_VISITOR, t + SEC(174), MS(150));                          // ExitRoom:     one press
    burst(D_VISITOR, t + SEC(175), 50, MS(60), MS(60), MS(2));        //               50 rapid presses
    press(D_VISITOR, t + SEC(182.5), SEC(5));                         // pressed in ExitRoom, still down 4 s into Idle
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
    uint64_t rel = press(D_VISITOR, t0, SEC(1800));     // held down for 30 minutes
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
        t = glitch_train(D_VISITOR, t, 1000, MS(1), {1, 2, 3, 7, 19, 39, 41, 97});
        t = glitch_train(D_VISITOR, t + MS(50), 1000, MS(5), {1, 5, 6, 13, 35, 45, 120});
        sim.run_until(t + SEC(1));
        CHECK(sim.changes.empty(), "loop pass %llu us: 1000 x 1 ms and 1000 x 5 ms glitches started a show at %.3f s; last reads of D2: %s",
              (ull)step, sim.changes.empty() ? 0.0 : sim.changes[0].t_us / 1e6, sim.visitor_reads_text().c_str());
        if (!sim.changes.empty()) return;
        info("loop pass %6llu us: 1000 x 1 ms and 1000 x 5 ms LOW glitches, no show", (ull)step);
    }
    // just under the debounce time: 35 ms lows do nothing either.
    // (The same glitches at every loop speed: nothing is made easier for the slow ones.)
    if (!slow_us) sim.step_us = 250;
    const std::vector<uint64_t> gaps = {30, 100};
    uint64_t t = glitch_train(D_VISITOR, fake::now_us + MS(10), 20, MS(35), gaps);
    sim.run_until(t + SEC(1));
    CHECK(sim.changes.empty(), "20 x 35 ms glitches started a show; last reads of D2: %s", sim.visitor_reads_text().c_str());
    CHECK(sfx_tracks(-1) == 0, "a track started during the noise");
    CHECK(visit_count() == 0, "visit counter is %u, expected 0", visit_count());
    if (!sim.changes.empty()) return;
    info("20 x 35 ms lows, %llu and %llu ms apart: no show", (ull)gaps[0], (ull)gaps[1]);
    // test set-up: the noise really did come close to the limit of 40 reads in a row
    info("longest run of LOW reads of D2 during all this noise: %d (40 would be a press)", sim.visitor_model.max_low_run);
    CHECK(sim.visitor_model.max_low_run >= 34 && sim.visitor_model.max_low_run <= 36,
          "test set-up: the longest run of LOW reads was %d, expected 35 (the sketch is not reading D2 once a millisecond)", sim.visitor_model.max_low_run);

    // and the button is not dead: one clean 60 ms press starts the show, at every loop speed
    const uint64_t clean = MS(60);
    glitch(D_VISITOR, fake::now_us + MS(10), clean);
    CHECK(sim.run_until_state(ST_INTRO, 1.0), "a clean %.0f ms press after the noise did not start the show", clean / 1e3);
}
static void t07() { t07_at(0); }

// ====================================================================== 07b
static std::vector<std::pair<uint64_t, std::string>> g_show_starts;   // every start of a show, with the last reads of D2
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
    glitch_train(D_VISITOR, fake::now_us + MS(10), 210000, MS(5), {5, 7, 11});
    std::vector<uint64_t> staff_t;          // when staff pressed
    bool clean = true;
    for (int k = 0; k < shows && clean; k++) {
        if (sim.state != ST_IDLE) { clean = false; break; }           // a show the noise started is running
        staff_t.push_back(fake::now_us + MS(20));
        long i = start_show(D_STAFF);                     // staff starts each show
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
            fail("noise on D2 started a show at %.4f s (loop() pass %.2f ms). The last reads of D2 were: %s",
                 st.first / 1e6, sim.step_us / 1e3, st.second.c_str());
    }
    CHECK(by_noise == 0, "%d show(s) were started by the noise, not by staff (the test stops at the first)", by_noise);
    if (clean) {
        CHECK(count_changes_to(ST_INTRO) == shows, "%d shows started, expected %d (noise must not start any)", count_changes_to(ST_INTRO), shows);
        CHECK(visit_count() == (uint32_t)shows, "visit counter is %u, expected %d", visit_count(), shows);
    }
    if (g_failures == 0) info("%d staff-started shows with constant noise on D2: no extra show", shows);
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
          pin == D_VISITOR ? sim.visitor_reads_text().c_str() : sim.staff_reads_text().c_str());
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
        exact_pulse(D_VISITOR, 39, 0, "A");
        sim.run_for(1.0);
        CHECK(sim.changes.empty() && sim.state == ST_IDLE, "A: D2 LOW for exactly 39 samples started a show (state %s)", st_name(sim.state));
        CHECK(sim.visitor_model.accepts.empty(), "A, test set-up: by the harness's count the pulse was a press");
        info("A: D2 LOW for exactly 39 samples, then HIGH: no show");
    }
    if (sim.state != ST_IDLE) return;

    // ---- B. visitor line, a glitch each side of a 1 s stall the sketch knows
    //         nothing about (loop() is away, the timer is not), light on
    {
        glitch(D_VISITOR, fake::now_us, MS(2));
        sim.pass();
        fake::advance(SEC(1));
        glitch(D_VISITOR, fake::now_us, MS(8));
        sim.run_for(2.0);
        CHECK(count_changes_to(ST_INTRO) == 0 && sim.state == ST_IDLE,
              "B: a 2 ms glitch, a 1 s stall and an 8 ms glitch started a show (state %s)", st_name(sim.state));
        info("B: D2 glitch, loop() away for 1 s, D2 glitch: no show");
    }
    if (sim.state != ST_IDLE) return;

    // ---- A2. visitor button: 40 samples LOW are a press
    {
        std::pair<uint64_t, uint64_t> p;
        exact_pulse(D_VISITOR, 40, 0, "A2", &p);
        bool ok = sim.run_until_state(ST_INTRO, 1.0);
        CHECK(ok, "A2: D2 LOW for exactly 40 samples did not start the show");
        if (!ok) return;
        CHECK(!sim.visitor_model.accepts.empty() && sim.visitor_model.accepts[0].level == 0,
              "A2, test set-up: by the harness's count the first change of D2 is not this press");
        if (sim.visitor_model.accepts.empty()) return;
        int64_t due = (int64_t)sim.visitor_model.accepts[0].t_us;      // the 40th LOW sample
        int64_t at  = (int64_t)sim.changes.back().t_us;                // start of the pass that started the show
        CHECK(at >= due && at <= due + (int64_t)pass_us,
              "A2: the show started %.2f ms after the 40th LOW sample, expected within one loop() pass (%.2f ms)", (at - due) / 1e3, pass_us / 1e3);
        info("A2: D2 LOW for exactly 40 samples: show started %.2f ms after the 40th sample", (at - due) / 1e3);
    }
    sim.run_for(3.0);                                // in Introduction, the 0.2 s trigger pass is over

    // ---- C. staff button, press edge: 39 samples LOW, then HIGH
    {
        exact_pulse(D_STAFF, 39, 0, "C");
        sim.run_for(1.5);
        CHECK(sim.state == ST_INTRO && sim.changes.size() == 1,
              "C: D3 LOW for exactly 39 samples was taken for a press (state %s, %zu state changes)", st_name(sim.state), sim.changes.size());
        info("C: D3 LOW for exactly 39 samples, then HIGH: no skip, no reset");
    }
    if (sim.state != ST_INTRO) return;

    // ---- D. staff line, a glitch each side of a 1 s stall, during the show
    {
        glitch(D_STAFF, fake::now_us, MS(2));
        sim.pass();
        fake::advance(SEC(1));
        glitch(D_STAFF, fake::now_us, MS(8));
        sim.run_for(2.0);
        CHECK(sim.state == ST_INTRO && sim.changes.size() == 1,
              "D: a 2 ms glitch, a 1 s stall and an 8 ms glitch on the staff line were taken for a press (state %s)", st_name(sim.state));
        info("D: D3 glitch, loop() away for 1 s, D3 glitch: no skip, no reset");
    }
    if (sim.state != ST_INTRO) return;

    // ---- E. staff button, release edge: held for 1.2 s with a gap of 39 samples HIGH
    //         in the middle. The gap is not a release, so this is ONE long press.
    {
        uint64_t t0 = fake::now_us + MS(20);
        fake::schedule(D_STAFF, t0, 0);
        auto gap = level_for_samples(D_STAFF, t0 + MS(500), 39, 1);
        uint64_t rel = t0 + MS(1200);
        fake::schedule(D_STAFF, rel, 1);
        sim.run_until(gap.second + MS(5));
        CHECK(sim.staff_model.last_high_run == 39, "E, test set-up: the gap got %d samples, meant to get exactly 39", sim.staff_model.last_high_run);
        sim.run_until(gap.second + MS(300));         // had the gap been a release, the skip would be over by now
        CHECK(sim.state == ST_INTRO && sim.changes.size() == 1,
              "E: a gap of 39 samples HIGH in a held staff press was taken for a release (state %s while still held)", st_name(sim.state));
        sim.run_until(rel + SEC(3));
        CHECK(sim.state == ST_IDLE && sim.changes.size() == 2 && sim.changes.back().from == ST_INTRO,
              "E: a 1.2 s staff press with a gap of 39 samples HIGH was not ONE long press (state %s, %zu state changes)", st_name(sim.state), sim.changes.size());
        info("E: D3 held 1.2 s with 39 samples HIGH in the middle: one long press, back to Idle");
    }
    if (sim.state != ST_IDLE || sim.changes.size() != 2) return;
    CHECK(ring3_white(), "test set-up: the light is not on again");

    // ---- F. staff button: 40 samples LOW are a (short) press: in Idle it starts the show
    {
        exact_pulse(D_STAFF, 40, 0, "F");
        bool ok = sim.run_until_state(ST_INTRO, 1.0);
        CHECK(ok, "F: D3 LOW for exactly 40 samples (a short staff press) did not start the show");
        if (!ok) return;
        info("F: D3 LOW for exactly 40 samples: a short press, the show starts");
    }
    sim.run_for(3.0);

    // ---- G. staff button, release edge: a gap of 40 samples HIGH IS a release.
    //         0.5 s down, 40 samples up, 0.5 s down: two short presses, two skips.
    {
        uint64_t t0 = fake::now_us + MS(20);
        fake::schedule(D_STAFF, t0, 0);
        auto gap = level_for_samples(D_STAFF, t0 + MS(500), 40, 1);
        uint64_t rel = gap.second + MS(500);
        fake::schedule(D_STAFF, rel, 1);
        sim.run_until(rel + SEC(4));
        CHECK(sim.state == ST_EXIT && sim.changes.size() == 5,
              "G: 0.5 s down, 40 samples up, 0.5 s down on the staff button did not skip twice (state %s, %zu state changes)", st_name(sim.state), sim.changes.size());
        info("G: D3 0.5 s down, 40 samples up, 0.5 s down: two short presses, skipped to Presentation and to ExitRoom");
    }
    CHECK(visit_count() == 2, "visit counter is %u, expected 2", visit_count());
}
static void t07c() { t07c_at(0); }

// ====================================================================== 08
static bool uv_zero_event_at(uint64_t t_us)
{
    for (long k = (long)fake::events.size() - 1; k >= 0; k--) {
        const fake::PinEvent &e = fake::events[(size_t)k];
        if (e.pin != D_UV || (e.kind != fake::K_PWM && e.kind != fake::K_LEVEL)) continue;
        if (e.t_us > t_us) continue;
        return e.kind == fake::K_LEVEL && e.value == 0 && e.t_us == t_us;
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
    sim.run_for(PRES_UV_FULL_S);
    CHECK(uv_duty() == DUTY_FULL, "UV duty %.0f s into Presentation is %d, expected full", PRES_UV_FULL_S, uv_duty());
    staff_press(MS(1200), ST_IDLE, "long press in Presentation");
    CHECK(uv_duty() == 0, "UV duty is %d after the long press, expected 0", uv_duty());
    if (sim.state == ST_IDLE && !sim.changes.empty()) {
        const Change &c = sim.changes.back();
        CHECK(uv_zero_event_at(c.t_us), "UV was not written to 0 at the very instant the state left Presentation (%.3f s)", c.t_us / 1e6);
        info("long press in Presentation: UV full -> 0 at %.3f s, the same instant the state changed", c.t_us / 1e6);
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
    sim.run_for(PRES_UV_FULL_S - 15.0);
    CHECK(uv_duty() == DUTY_FULL, "UV duty %.0f s into Presentation is %d, expected full", PRES_UV_FULL_S - 15.0, uv_duty());
    staff_press(MS(150), ST_EXIT, "short press in Presentation");
    CHECK(uv_duty() == 0, "UV duty is %d after the skip to ExitRoom, expected 0", uv_duty());
    if (sim.state == ST_EXIT) {
        const Change &c = sim.changes.back();
        CHECK(uv_zero_event_at(c.t_us), "UV was not written to 0 at the very instant of the skip out of Presentation");
    }
    sim.run_for(3.0);
    staff_press(MS(150), ST_IDLE, "short press in ExitRoom");
    uint64_t tB = fake::now_us;
    int n0 = sfx_tracks(0, tA, tB), n1 = sfx_tracks(1, tA, tB), n2 = sfx_tracks(2, tA, tB), nr = sfx_resets(tA, tB);
    info("short-press walk: track 0 x%d, track 1 x%d, track 2 x%d, sound-board reset x%d", n0, n1, n2, nr);
    CHECK(n0 == 1 && n1 == 1 && n2 == 1, "short-press walk: tracks 0 / 1 / 2 started %d / %d / %d times, expected once each", n0, n1, n2);
    CHECK(nr == 4, "short-press walk: %d sound-board resets, expected 4 (one per skip, plus one on entering Idle)", nr);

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
    int     rst0 = sfx_resets();
    uint64_t t = glitch_train(D_STAFF, fake::now_us + MS(10), 200, MS(5), {5, 20, 45});
    sim.run_until(t + SEC(1));
    CHECK(sim.changes.size() == nc && sfx_resets() == rst0, "5 ms glitches on the staff line did something in Idle");
    if (start_show() < 0) return;
    sim.run_for(2.0);
    nc = sim.changes.size();
    rst0 = sfx_resets();
    t = glitch_train(D_STAFF, fake::now_us + MS(10), 200, MS(5), {5, 20, 45});
    sim.run_until(t + SEC(1));
    CHECK(sim.changes.size() == nc && sim.state == ST_INTRO && sfx_resets() == rst0, "5 ms glitches on the staff line did something during the show");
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
    CHECK(sim.max_block_us <= MS(5), "while waiting in Idle one loop() pass blocked for %.3f s, limit 5 ms", sim.max_block_us / 1e6);

    // (b) one whole visitor show, then one show ended by a staff long press
    long i = start_show();
    if (i < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    sim.run_for(60.0);
    if (start_show() < 0) return;
    sim.run_for(20.0);
    press(D_STAFF, fake::now_us + MS(10), MS(1200));
    CHECK(sim.run_until_state(ST_IDLE, 3.0), "staff long press did not return to Idle");
    sim.run_for(10.0);

    info("longest single loop() pass: %.3f s (at %.3f s, %s -> %s)", sim.max_block_us / 1e6, sim.max_block_t_us / 1e6,
         st_name(sim.max_block_from), st_name(sim.max_block_to));
    CHECK(sim.max_block_us <= RESTART_MAX_US, "one loop() pass blocked for %.3f s, limit %.3f s (at %.3f s, %s -> %s)", sim.max_block_us / 1e6,
          RESTART_MAX_US / 1e6, sim.max_block_t_us / 1e6, st_name(sim.max_block_from), st_name(sim.max_block_to));
    CHECK(sim.max_block_to == ST_IDLE, "the longest pass was not the one that entered Idle (the sound-board restart) but %s -> %s",
          st_name(sim.max_block_from), st_name(sim.max_block_to));
    CHECK(sim.min_idle_passes_per_s >= 50, "in Idle the loop ran only %llu time(s) in one second, need at least 50", (ull)sim.min_idle_passes_per_s);
    CHECK(sim.max_steady_idle_block_us <= MS(5), "in Idle one loop() pass waited %.3f ms inside the sketch, limit 5 ms", sim.max_steady_idle_block_us / 1e3);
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
        press(D_STAFF, fake::now_us + MS(10), MS(150));
        CHECK(sim.run_until_state(next[k], 15.0), "staff short press did not skip to %s", st_name(next[k]));
        b[k] = sim.max_block_us;
        sim.run_for(3.0);
    }
    info("staff short-press skip, time one loop() pass blocks: to Presentation %.3f s, to ExitRoom %.3f s, to Idle %.3f s",
         b[0] / 1e6, b[1] / 1e6, b[2] / 1e6);
    info("Cause: every skip restarts the sound board (reset, start-up, volume set) before the next state begins;");
    info("a skip into Idle restarts it twice (once for the skip, once on entering Idle), as B.5 did (B.5: 1.22 / 1.21 / 2.03 s).");
    // MEASURED with the sound-board model; the real board's start-up time is a bench item.
    const double want[3] = {PINS_MODE ? 5.706 : 1.578, PINS_MODE ? 5.696 : 1.568, PINS_MODE ? 11.151 : 3.144};
    const char *names[3] = {"Presentation", "ExitRoom", "Idle"};
    for (int k = 0; k < 3; k++)
        CHECK(std::fabs(b[k] / 1e6 - want[k]) <= 0.05, "skip to %s blocked %.3f s, measured before as %.3f s", names[k], b[k] / 1e6, want[k]);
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
            // 20 ms: the visit record written at the start of each show takes 3.4 ms per EEPROM byte that
            // changes (2 to 5 bytes), so the first track starts up to about 10 ms earlier or later.
            check_same_show(first, s, MS(20), label);
        }
        if (g_failures != f0) different++;
        sim.run_for(0.3);
    }
    CHECK(different == 0, "%d of %d shows differed from the specified timeline or from show 1", different, N);
    CHECK(count_changes_to(ST_INTRO) == N, "%d shows started, expected %d", count_changes_to(ST_INTRO), N);
    CHECK(visit_count() == (uint32_t)N, "visit counter is %u, expected %d", visit_count(), N);
    uint8_t slot = 0;
    uint32_t saved = Settings::LoadVisits(slot);
    CHECK(saved == (uint32_t)N, "the EEPROM holds a visit count of %u, expected %d", saved, N);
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
    press(D_VISITOR, t_press, MS(150));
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
    press(D_VISITOR, t_press, MS(150));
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
    int rst0 = sfx_resets();
    uint64_t rel = press(D_STAFF, t_press, MS(1200));
    sim.run_until(rel + SEC(3));
    CHECK(sim.state == ST_IDLE && count_changes_to(ST_INTRO) == 0,
          "a 1.2 s staff press across the wrap was not taken as a long press: state %s, %d show(s) started", st_name(sim.state), count_changes_to(ST_INTRO));
    CHECK(sfx_resets() == rst0 + 1, "expected one sound-board reset from the long press, saw %d", sfx_resets() - rst0);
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
// PULL LOW ONLY. The sound board's lines (D27..D33) are only ever pulled LOW or let go.
// (Any HIGH write or INPUT_PULLUP on them fails EVERY test: the always-on rule in main().)
// Here: every LOW on them is a deliberate one, of the right length.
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
        press(D_STAFF, fake::now_us + MS(10), MS(150));
        CHECK(sim.run_until_state(next, 5.0), "staff short press did not skip to %s", st_name(next));
    }
    sim.run_for(2.0);
    // a show ended by a staff long press, with VOL+ and VOL- pressed during it
    if (start_show() < 0) return;
    sim.run_for(3.0);
    press(D_VOLUP, fake::now_us + MS(10), MS(150));
    sim.run_for(1.0);
    press(D_VOLDN, fake::now_us + MS(10), MS(150));
    sim.run_for(1.0);
    press(D_STAFF, fake::now_us + MS(10), MS(1200));
    CHECK(sim.run_until_state(ST_IDLE, 4.0), "staff long press did not return to Idle");
    sim.run_for(10.0);

    struct Line { uint8_t pin; const char *name; int64_t want_us; };   // want_us: length of each LOW; 0 = never LOW; -1 = held LOW
    const Line serial_lines[] = {{D_SFX_RST, "RST", (int64_t)MS(10)}, {D_SFX_UG, "UG", -1}, {D_SFX_VOLUP, "Vol+", 0}, {D_SFX_VOLDN, "Vol-", 0},
                                 {D_SFX_T0, "T0", 0}, {D_SFX_T1, "T1", 0}, {D_SFX_T2, "T2", 0}};
    const Line pins_lines[]   = {{D_SFX_RST, "RST", (int64_t)MS(10)}, {D_SFX_UG, "UG", 0}, {D_SFX_VOLUP, "Vol+", (int64_t)MS(15)},
                                 {D_SFX_VOLDN, "Vol-", (int64_t)MS(15)}, {D_SFX_T0, "T0", (int64_t)MS(125)}, {D_SFX_T1, "T1", (int64_t)MS(125)},
                                 {D_SFX_T2, "T2", (int64_t)MS(125)}};
    for (const Line &L : PINS_MODE ? pins_lines : serial_lines) {
        std::vector<Low> l = lows(L.pin);
        int good = 0;
        for (const Low &x : l) {
            if (L.want_us == -1) {
                CHECK(x.open && x.start <= sim.setup_end_us, "D%d (%s) LOW from %.3f s %s; expected pulled LOW in setup() and held", L.pin, L.name,
                      x.start / 1e6, x.open ? "(held)" : "and let go");
                good++;
                continue;
            }
            CHECK(L.want_us > 0, "D%d (%s) was pulled LOW at %.3f s for %.1f ms; it should never be pulled LOW in this mode", L.pin, L.name,
                  x.start / 1e6, x.dur() / 1e3);
            if (L.want_us <= 0) continue;
            CHECK(!x.open, "D%d (%s) is still LOW at the end of the run (since %.3f s)", L.pin, L.name, x.start / 1e6);
            bool ok = (int64_t)x.dur() + 1000 >= L.want_us && (int64_t)x.dur() <= L.want_us + 1000;
            CHECK(ok, "D%d (%s) was LOW for %.1f ms at %.3f s; a deliberate pulse on this line is %.0f ms", L.pin, L.name, x.dur() / 1e3,
                  x.start / 1e6, L.want_us / 1e3);
            if (ok) good++;
        }
        if (L.want_us == -1) CHECK(l.size() == 1, "D%d (%s): %zu LOW periods, expected one (held from setup())", L.pin, L.name, l.size());
        info("D%d (%s): %d deliberate LOW%s%s", L.pin, L.name, good, L.want_us > 0 ? " pulses" : "", L.want_us == -1 ? " (held from setup() on)" : "");
        // never driven HIGH, never pulled up, by event record
        for (const fake::PinEvent &e : fake::events)
            if (e.pin == L.pin && ((e.kind == fake::K_LEVEL && e.value == 1) || (e.kind == fake::K_MODE && e.value == INPUT_PULLUP)))
                fail("D%d (%s) was %s at %.4f s", L.pin, L.name, e.kind == fake::K_LEVEL ? "driven HIGH" : "set INPUT_PULLUP", e.t_us / 1e6);
    }
    CHECK(fake::pins[D_ACT].mode == INPUT && !fake::pins[D_ACT].port && !fake::pins[D_ACT].ddr, "A0 (ACT) is not a plain input");
    CHECK(sim.sound_line_low_at_pass_end == 0, "a sound-board line was not at rest at the end of a loop() pass %llu times", (ull)sim.sound_line_low_at_pass_end);
    info("all seven lines at rest at the end of each of the %llu loop() passes; never HIGH, never pulled up", (ull)sim.passes);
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
// reset. What is checked instead: D2 is read within 1 ms of the light coming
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
    fake::Ring *r = fake::ring_on_pin(D_RING3);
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
    g_r3_seen[s].insert(ring_text(D_RING3));
    if ((s == ST_INTRO || s == ST_PRES || s == ST_EXIT) && ring_any_white(D_RING3)) g_r3_white_in_show++;
}

static void ring3_pass_end()
{
    bool white = ring3_white();
    if (sim.pass_before == ST_IDLE && sim.state == ST_IDLE && !white)
        fail("ring 3 is not white at the end of a loop() pass that began and ended in Idle (%.3f s): %s", fake::now_us / 1e6, ring_text(D_RING3).c_str());
}

static void t13()
{
    extra_observer = ring3_watch;
    sim.on_pass = ring3_pass_end;
    sim.boot();
    CHECK(sim.light_on_t.empty() && !ring3_white(),
          "ring 3 was white during setup() (first at %.3f s). It must stay off until loop() is running",
          sim.light_on_t.empty() ? 0.0 : sim.light_on_t[0] / 1e6);
    CHECK(ring_text(D_RING3) == "off", "ring 3 after setup(): %s; expected off", ring_text(D_RING3).c_str());
    sim.pass();
    CHECK(ring3_white(), "ring 3 after the first loop() pass: %s; expected white", ring_text(D_RING3).c_str());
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
    // After a show the light stays off for the sound-board restart (IDLE_DARK_US, measured), then comes on in the next pass.
    for (size_t k = 1; k < g_r3_dark_us.size(); k++) {
        info("after show %zu: Idle begins, ring 3 stays off for %.1f ms (the sound-board restart), then turns white", k, g_r3_dark_us[k] / 1e3);
        CHECK(g_r3_dark_us[k] + MS(20) >= IDLE_DARK_US && g_r3_dark_us[k] <= IDLE_DARK_US + MS(20) + sim.step_us,
              "after show %zu ring 3 was off for %.1f ms in Idle, expected %.0f +/- 20 ms", k, g_r3_dark_us[k] / 1e3, IDLE_DARK_US / 1e3);
    }
    CHECK(g_r3_dark_us.size() == 3, "ring 3 came on in Idle %zu times, expected 3", g_r3_dark_us.size());

    // a fourth time: staff send the exhibit back to Idle. The light is off for the reset and then comes on.
    if (start_show() < 0) return;
    sim.run_for(5.0);
    press(D_STAFF, fake::now_us + MS(10), MS(1200));
    CHECK(sim.run_until_state(ST_IDLE, 3.0), "staff long press did not return to Idle");
    sim.run_for(2.0);
    CHECK(g_r3_dark_us.size() == 4 && sim.light_on_t.size() == 4, "ring 3 came on %zu times, expected 4", sim.light_on_t.size());
    if (g_r3_dark_us.size() == 4) {
        info("after a staff long press: Idle begins, ring 3 stays off for %.1f ms (the sound-board restart), then turns white", g_r3_dark_us[3] / 1e3);
        CHECK(g_r3_dark_us[3] + MS(20) >= IDLE_DARK_US && g_r3_dark_us[3] <= IDLE_DARK_US + MS(20) + sim.step_us,
              "after a staff long press ring 3 was off for %.1f ms in Idle, expected %.0f +/- 20 ms", g_r3_dark_us[3] / 1e3, IDLE_DARK_US / 1e3);
    }
    CHECK(g_r3_white_not_idle == 0, "ring 3 was white outside Idle at %llu recorded instants", (ull)g_r3_white_not_idle);

    // every time the light came on, the visitor button was read within one millisecond
    uint64_t worst = 0;
    for (uint64_t d : sim.light_to_read_us) if (d > worst) worst = d;
    info("D2 was next read at most %.3f ms after ring 3 turned white (%zu times)", worst / 1e3, sim.light_to_read_us.size());
    CHECK(sim.light_to_read_us.size() == sim.light_on_t.size() && worst <= MS(1),
          "D2 was next read %.3f ms after ring 3 turned white, expected within 1 ms (%zu of %zu times measured)",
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
    press(D_VISITOR, t, MS(100), (g13_tap_t.size() % 2) ? MS(5) : 0);    // every second tap bounces for 5 ms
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
    press(D_STAFF, fake::now_us + MS(10), hold_us);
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
    press(D_STAFF, fake::now_us + MS(10), MS(1200));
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
    uint64_t e = press(D_VISITOR, t, len, bounce);
    g_dark_taps.push_back({t, e});
}

static void dark_watch()
{
    St s = current_state();
    if (s == g_dark_state) return;
    g_dark_state = s;
    if (s == ST_IDLE && g_dark_armed) {
        // Idle has just begun and its sound-board restart is starting: four taps inside it.
        uint64_t t = fake::now_us;
        dark_tap(t + MS(5),   MS(80),  0);
        dark_tap(t + MS(200), MS(80),  MS(5));
        dark_tap(t + MS(500), MS(100), 0);
        dark_tap(t + IDLE_DARK_US - MS(120), MS(100), MS(5));   // over about 15 ms before the light comes on
    }
}

static void t13c()
{
    // 1. taps while setup() runs
    dark_tap(SEC(0.5),  MS(100), 0);
    dark_tap(SEC(1.5),  MS(400), MS(5));
    dark_tap(SEC(3.0),  MS(100), 0);
    dark_tap(SEC(4.2),  MS(100), MS(5));
    dark_tap(SETUP_END_US - MS(140), MS(100), 0);     // over about 40 ms before the light comes on
    // and two short taps on the STAFF button while setup() runs (in Idle a short staff press starts the show)
    uint64_t staff_dark_a = SEC(2.2), staff_dark_b = SEC(4.5);
    uint64_t staff_dark_a_end = press(D_STAFF, staff_dark_a, MS(150), 0);
    uint64_t staff_dark_b_end = press(D_STAFF, staff_dark_b, MS(150), MS(5));
    extra_observer = dark_watch;
    sim.boot();
    sim.run_for(3.0);
    CHECK(count_changes_to(ST_INTRO) == 0 && sim.state == ST_IDLE, "a tap made while setup() was running started a show");
    CHECK(!sim.light_on_during(staff_dark_a, staff_dark_a_end + MS(41)) && !sim.light_on_during(staff_dark_b, staff_dark_b_end + MS(41)),
          "test set-up: a staff tap meant for the dark was not in the dark");
    int staff_starts = 0;

    // 2. taps all through a staff-started show, and in the dark second after it
    g_dark_armed = true;
    long i = start_show(D_STAFF);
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

    // 3. the dark time after a staff long press in Idle. Idle starts again about 41 ms after the
    //    button is let go (ring 3 goes off), and its sound-board restart then runs.
    {
        uint64_t rel = press(D_STAFF, fake::now_us + MS(10), MS(1200));
        dark_tap(rel + MS(100), MS(80),  0);
        dark_tap(rel + MS(500), MS(100), MS(5));
        dark_tap(rel + IDLE_DARK_US - MS(60), MS(100), 0);   // over about 20 ms before the light comes on
        // a short STAFF tap in the same dark second: let go, and counted as let go, before the light
        uint64_t s0 = rel + MS(300), s1 = press(D_STAFF, s0, MS(150), 0);
        sim.run_for(6.0);
        CHECK(!sim.light_on_during(s0, s1 + MS(41)), "test set-up: the staff tap in the dark second was not in the dark");
    }
    CHECK(count_changes_to(ST_INTRO) == staff_starts && sim.state == ST_IDLE,
          "a tap in the dark second after a staff long press in Idle started a show (%d shows, state %s)", count_changes_to(ST_INTRO), st_name(sim.state));

    // 4. the dark seconds when staff skip through a show
    if (start_show(D_STAFF) < 0) return;
    staff_starts++;
    for (St next : {ST_PRES, ST_EXIT, ST_IDLE}) {
        sim.run_for(2.0);
        uint64_t rel = press(D_STAFF, fake::now_us + MS(10), MS(150));
        dark_tap(rel + MS(300), MS(100), 0);          // inside the sound-board restart that every skip begins with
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
        g_hold = {t, press(D_VISITOR, t, g_hold_len_us, g_hold_bounce_us)};
    }
}

static bool held_into_light(const char *what, int shows_before)
{
    sim.run_until(std::max(fake::now_us, g_hold.second) + SEC(2));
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
    g_hold = {SEC(4.0), press(D_VISITOR, SEC(4.0), SEC(3.0), 0)};
    sim.boot();
    if (!held_into_light("pressed during setup()", 0)) return;

    // 2. pressed in the dark time after a whole show (about 120 ms before the light)
    g_hold_after_us = IDLE_DARK_US - MS(120); g_hold_len_us = MS(600); g_hold_armed = true;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    if (!held_into_light("pressed in the dark second after a show", 1)) return;

    // 3. pressed about 5 ms before the light, after a staff long press
    sim.run_for(3.0);
    g_hold_after_us = IDLE_DARK_US - MS(5); g_hold_len_us = MS(300); g_hold_armed = true;
    press(D_STAFF, fake::now_us + MS(10), MS(1200));
    CHECK(sim.run_until_state(ST_IDLE, 3.0), "test set-up: staff long press did not return to Idle");
    uint64_t idle_t = sim.changes.back().t_us;
    if (!held_into_light("pressed just before the light", 2)) return;
    // how long after Idle began the light came on, to the microsecond (used in 5)
    uint64_t dark_us = 0;
    for (uint64_t w : sim.light_on_t) if (w > idle_t && !dark_us) dark_us = w - idle_t;

    // 4. pressed during ExitRoom and held right through into Idle
    for (St next : {ST_PRES, ST_EXIT}) {
        sim.run_for(2.0);
        press(D_STAFF, fake::now_us + MS(10), MS(150));
        CHECK(sim.run_until_state(next, 4.0), "test set-up: staff short press did not skip to %s", st_name(next));
    }
    sim.run_for(2.0);
    g_hold = {fake::now_us + MS(10), press(D_VISITOR, fake::now_us + MS(10), SEC(12), 0)};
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
        // the light comes on dark_us after Idle begins (measured in 3)
        g_hold_after_us = dark_us - MS(before_ms); g_hold_len_us = MS(300); g_hold_bounce_us = MS(5); g_hold_armed = true;
        press(D_STAFF, fake::now_us + MS(10), MS(1200));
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
        press(D_STAFF, rel - MS(600), MS(600), 0);
        size_t n0 = sim.changes.size();
        size_t lights0 = sim.light_on_t.size();
        if (!sim.run_until_state(ST_IDLE, 30.0)) { fail("round %d: ExitRoom did not end", k + 1); return; }
        const Change c = sim.changes.back();
        bool by_staff = (c.t_end_us - c.t_us) > IDLE_DARK_US * 3 / 2;   // a staff skip does two restarts, a time-out one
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
            press(D_STAFF, fake::now_us + MS(10), MS(1200), 0);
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

    std::set<int> outputs = {D_UV, D_FRIDGE, LED_BUILTIN, D_RING1, D_RING2, D_RING3};
    if (!PINS_MODE) outputs.insert(D_SFX_UG);             // held LOW
    const std::set<int> pullups = {D_VISITOR, D_STAFF, D_VOLUP, D_VOLDN, 35, 36, 37, 38};
    std::set<int> inputs = {D_SFX_RST, D_SFX_VOLUP, D_SFX_VOLDN, D_SFX_T0, D_SFX_T1, D_SFX_T2, D_ACT};
    if (PINS_MODE) inputs.insert(D_SFX_UG);
    for (int pin = 0; pin < fake::NUM_PINS; pin++) {
        const fake::PinState &p = fake::pins[pin];
        bool touched = p.modeCalls || p.writeCalls || p.readCalls || p.analogReadCalls || p.analogWriteCalls;
        if (outputs.count(pin))      CHECK(p.mode == OUTPUT, "D%d should be an output, pinMode is %d", pin, p.mode);
        else if (pullups.count(pin)) CHECK(p.mode == INPUT_PULLUP, "D%d should be INPUT_PULLUP, pinMode is %d", pin, p.mode);
        else if (inputs.count(pin))  CHECK(p.mode == INPUT && !p.port, "D%d should be INPUT with no pull-up, pinMode %d, PORT %d", pin, p.mode, p.port ? 1 : 0);
        else CHECK(!touched, "D%d is used by the sketch (pinMode %llu, writes %llu, reads %llu) but should not be", pin,
                   (ull)p.modeCalls, (ull)p.writeCalls, (ull)p.readCalls);
        CHECK(p.analogWriteCalls == 0, "analogWrite() was used on D%d", pin);
    }
    // The buttons are read by the 1 ms tick: once in setup(), then once per tick, all four alike.
    const fake::TickState &tk = fake::tick;
    uint64_t matches = tk.calls + tk.merged;
    uint64_t ms_run = (fake::now_us - tk.started_us) / 1000;
    CHECK(tk.starts == 1 && tk.active && tk.period_cyc == 16000,
          "the sketch did not start exactly one 1 ms tick (%llu starts, running %d, period %.3f us)", (ull)tk.starts, tk.active ? 1 : 0, tk.period_cyc / 16.0);
    CHECK(matches == ms_run || matches + 1 == ms_run, "the tick fell due %llu times in %llu ms", (ull)matches, (ull)ms_run);
    CHECK(tk.merged == 0, "%llu ticks were lost (merged) in a plain run: interrupts were off for over 1 ms somewhere", (ull)tk.merged);
    for (int pin : {D_VISITOR, D_STAFF, D_VOLUP, D_VOLDN})
        CHECK(fake::pins[pin].readCalls == tk.calls + 1, "D%d read %llu times, expected once per tick (%llu) plus once at start-up",
              pin, (ull)fake::pins[pin].readCalls, (ull)tk.calls);
    CHECK(fake::irq_off_calls > 0, "loop() never held interrupts off to pick up the button state");
    info("one 1 ms tick; D2, D3, D25, D26 each read %llu times in %.1f s (%llu loop() passes): once per tick; %llu ticks ran late (light rings)",
         (ull)fake::pins[D_VISITOR].readCalls, ms_run / 1e3, (ull)sim.passes, (ull)tk.late_calls);
    for (int pin : {35, 36, 37, 38})
        CHECK(fake::pins[pin].readCalls == 1, "DIP switch pin D%d is read %llu times; expected once, at power-up", pin, (ull)fake::pins[pin].readCalls);
    CHECK(fake::sfx::uart_begun == !PINS_MODE && (PINS_MODE || fake::sfx::baud == 9600), "Serial1: begun %d at %lu baud; expected %s",
          fake::sfx::uart_begun ? 1 : 0, fake::sfx::baud, PINS_MODE ? "not used" : "9600 baud");
    info("outputs: D6 D7 D13 D22 D23 D24%s; inputs with pull-up: D2 D3 D25 D26 D35-D38; plain inputs: D27 D29-D33 A0%s",
         PINS_MODE ? "" : " D28 (UG, held LOW)", PINS_MODE ? " D28" : "");
}

// ====================================================================== 15 (extra)
static void t15()
{
    fake::schedule(D_VISITOR, 0, 0);     // both buttons already down (or shorted) at power-on
    fake::schedule(D_STAFF, 0, 0);
    sim.boot();
    int rst0 = sfx_resets();
    sim.run_for(600.0);
    CHECK(sim.changes.empty() && sim.state == ST_IDLE, "a button held down from power-on started something (state %s)", st_name(sim.state));
    fake::schedule(D_STAFF, fake::now_us + MS(10), 1);       // staff button let go
    sim.run_for(2.0);
    CHECK(sim.changes.empty() && sfx_resets() == rst0, "letting go of a staff button that was down since power-on did something");
    fake::schedule(D_VISITOR, fake::now_us + MS(10), 1);     // visitor button let go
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
    uint8_t slot = 4;
    Settings::SaveVisits(41, slot);              // left in the EEPROM by an earlier power cycle (record 5)
    uint64_t w0 = fake::eeprom_write_count;
    sim.boot();
    CHECK(visit_count() == 41, "visit counter after power-on is %u, expected the stored 41", visit_count());
    sim.run_for(1.0);
    if (start_show() < 0) return;
    CHECK(visit_count() == 42, "visit counter is %u after one show, expected 42", visit_count());
    uint8_t s2 = 0;
    uint32_t saved = Settings::LoadVisits(s2);
    CHECK(saved == 42 && s2 == 6, "the EEPROM holds %u in record %u, expected 42 in record 6 (the one after 41's)", saved, s2);
    // the 41 is still there, untouched, in record 5
    uint16_t a5 = Settings::VisitSlotAddr(5);
    CHECK(fake::eeprom[a5] == 41 && fake::eeprom[a5 + 4] == Settings::VisitCheck(41), "record 5 (the 41) was changed");
    info("stored count 41 loaded at power-on, 42 written into the next record at the start of the next show (%llu EEPROM writes)",
         (ull)(fake::eeprom_write_count - w0));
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
        const uint8_t pin = (k % 4 < 2) ? D_VISITOR : D_STAFF;
        uint64_t t0 = fake::now_us + step * (uint64_t)k / N;
        uint64_t rel = press(pin, t0, MS(400), bounce);
        bool ok = sim.run_until_state(ST_INTRO, 1.5);
        CHECK(ok, "round %d: a 400 ms press on GP%d (begun %.1f ms into a pass) did not start the show", k + 1, pin, (step * (uint64_t)k / N) / 1e3);
        if (!ok) return;
        shows++;
        int64_t lat = (int64_t)sim.changes.back().t_us - (int64_t)t0;
        if (pin == D_VISITOR) {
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
        press(D_STAFF, fake::now_us + into, hold_short, bounce);
        ok = sim.run_until_state(ST_PRES, 4.0);
        ok = ok && sim.changes.size() == n0 + 1 && sim.changes.back().from == ST_INTRO;
        CHECK(ok, "round %d: a staff press held %.2f s in Introduction (begun %.1f ms into a pass, %s) was NOT a short press: state %s, last change %s -> %s",
              k + 1, hold_short / 1e6, into / 1e3, bounce ? "bouncy" : "clean", st_name(sim.state),
              sim.changes.size() > n0 ? st_name(sim.changes[n0].from) : "-", sim.changes.size() > n0 ? st_name(sim.changes[n0].to) : "-");
        if (!ok) return;

        // (3) a staff press held 1.05 s (or 1.01 s) is a LONG press: back to Idle, UV off
        sim.run_for(12.0);
        CHECK(uv_duty() == DUTY_FULL, "round %d: UV duty 12 s into Presentation is %d, expected full", k + 1, uv_duty());
        const uint64_t into2 = (k == 0) ? 0 : (k == 1) ? 1 : step * (uint64_t)((k * 13) % N) / N;
        uint64_t rel2 = press(D_STAFF, fake::now_us + into2, hold_long, bounce);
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
    if (s.ok) info("  an untouched show: %.3f / %.3f / %.3f s, %zu sound events, UV full at %.2f s and off at %.2f s",
                   s.d_intro(), s.d_pres(), s.d_exit(), s.sound.size(), s.uv.full / 1e6, s.uv.off / 1e6);
    CHECK(count_changes_to(ST_INTRO) == shows, "%d shows started, expected %d", count_changes_to(ST_INTRO), shows);
    CHECK(visit_count() == (uint32_t)shows, "visit counter is %u, expected %d", visit_count(), shows);
    CHECK(sim.sound_line_low_at_pass_end == 0, "a sound line was LOW at the end of a loop() pass %llu times", (ull)sim.sound_line_low_at_pass_end);
}

// ====================================================================== 20
// The buttons are sampled by a timer, so a press is seen whatever loop() is
// doing: also a press that begins and ends while one loop() pass is stuck.
// Runs passes until one blocks for want_us or longer (the LED ring is updated every 20 ms).
// reads = how often D2 was read during that one pass.
static bool blocked_pass(uint64_t want_us, uint64_t *start, uint64_t *end, uint64_t *reads = nullptr)
{
    uint64_t give_up = fake::now_us + MS(250);
    while (fake::now_us < give_up) {
        uint64_t r0 = fake::pins[D_VISITOR].readCalls;
        sim.pass();
        if (sim.last_block_us >= want_us) {
            *start = sim.last_pass_start_us;
            *end   = sim.last_pass_start_us + sim.last_block_us;
            // the reads made while loop() ran (not those in the harness's wait between passes)
            if (reads) *reads = fake::pins[D_VISITOR].readCalls - r0 - sim.step_us / 1000;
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
            uint64_t t0 = fake::now_us + MS(300), t1 = press(D_VISITOR, t0, MS(150), MS(5));
            fake::stall_next_show_us = SEC(1);
            uint64_t bs = 0, be = 0, reads = 0;
            if (!blocked_pass(SEC(1), &bs, &be, &reads)) return;
            CHECK(bs < t0 && t1 + MS(41) < be, "A, test set-up: the press (%.4f to %.4f s) was not wholly inside the blocked pass (%.4f to %.4f s)",
                  t0 / 1e6, t1 / 1e6, bs / 1e6, be / 1e6);
            CHECK(sim.light_on_during(bs, be) && ring3_white() && sim.light_off_t.size() + 1 == sim.light_on_t.size(),
                  "A, test set-up: the light was not on through the blocked pass");
            CHECK(sim.state == ST_IDLE, "A, test set-up: the state changed inside the blocked pass");
            CHECK(reads + 2 >= (be - bs) / 1000 && reads <= (be - bs) / 1000 + 2,
                  "A: D2 was read %llu times during a loop() pass that was stuck for %.0f ms, expected once per millisecond", (ull)reads, (be - bs) / 1e3);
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
            press(D_VISITOR, t0, MS(100), MS(5));
            uint64_t t1 = press(D_VISITOR, t0 + MS(400), MS(100), 0);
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
            press(D_STAFF, t0, MS(150), 0);                           // first tap: skip to Presentation
            uint64_t u0 = t0 + MS(600), u1 = press(D_STAFF, u0, MS(150), MS(5));   // second tap, inside the skip
            uint64_t r0 = 0;
            sim.run_until(t0);
            r0 = fake::pins[D_STAFF].readCalls;
            uint64_t ra = fake::now_us;
            bool ok = sim.run_until_state(ST_PRES, 3.0);
            CHECK(ok, "C, test set-up: the first staff tap did not skip to Presentation");
            if (!ok) return;
            const Change c1 = sim.changes[n0];
            uint64_t reads = fake::pins[D_STAFF].readCalls - r0, ms = (fake::now_us - ra) / 1000;
            CHECK(c1.t_end_us - c1.t_us >= MS(1200), "C, test set-up: the skip pass blocked only %.0f ms", (c1.t_end_us - c1.t_us) / 1e3);
            CHECK(c1.t_us < u0 && u1 + MS(41) < c1.t_end_us, "C, test set-up: the second tap (%.4f to %.4f s) was not wholly inside the skip pass (%.4f to %.4f s)",
                  u0 / 1e6, u1 / 1e6, c1.t_us / 1e6, c1.t_end_us / 1e6);
            CHECK(reads + 2 >= ms && reads <= ms + 2, "C: D3 was read %llu times in %llu ms that include the 1 s sound-board reset", (ull)reads, (ull)ms);
            sim.run_for(3.0);
            CHECK(sim.changes.size() == n0 + 2 && sim.state == ST_EXIT,
                  "C: a staff tap made wholly inside the 1.2 s skip pass was lost or counted twice (state %s, %zu changes)", st_name(sim.state), sim.changes.size() - n0);
            if (sim.changes.size() == n0 + 2) {
                int64_t after = (int64_t)sim.changes[n0 + 1].t_us - (int64_t)c1.t_end_us;
                CHECK(after >= 0 && after <= (int64_t)step, "C: the second skip came %.2f ms after the first pass returned, expected in the very next pass", after / 1e3);
            }
            info("                      C: staff tap inside the 1.2 s pass of a skip (sound-board reset): seen, second skip in the next pass");
            press(D_STAFF, fake::now_us + MS(10), MS(1200), 0);
            CHECK(sim.run_until_state(ST_IDLE, 4.0), "could not get back to Idle");
        }
    }
}

// ====================================================================== 22
// Late and merged ticks. On the Mega the tick is Timer2's compare interrupt. While
// interrupts are off (a light ring's show() holds them off for about 0.2 ms) a tick
// that falls due runs late, when they come back on; several that fall due in one
// long hold-off run ONCE (the AVR keeps one flag). The 40-sample rule counts
// samples: a late sample is one sample, merged ticks are one sample, so a press
// may take a little longer to count, never less. Hold lengths use millis(), so a
// staff press is measured right whatever the ticks did.
static void t22()
{
    sim.boot();
    sim.run_for(2.0);
    CHECK(sim.state == ST_IDLE && ring3_white(), "test set-up: not waiting in Idle with the light on");
    if (sim.state != ST_IDLE) return;

    // A. a plain show: the rings make ticks late but lose none
    uint64_t late0 = fake::tick.late_calls;
    long i = start_show();
    if (i < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    check_nominal_show(show_sig((size_t)i), "show");
    uint64_t late = fake::tick.late_calls - late0;
    CHECK(late > 100, "test set-up: only %llu ticks ran late during a show; the rings' hold-offs are not being modelled", (ull)late);
    CHECK(fake::tick.merged == 0, "%llu ticks were merged during a plain show", (ull)fake::tick.merged);
    info("A: %llu ticks ran late during a show (a ring was being sent), none lost", (ull)late);
    sim.run_for(3.0);

    // B. a 45 ms LOW on D2 with interrupts off for 10 ms in the middle: 10 ticks merge into one,
    //    so the press gets about 36 samples: NOT a press. The harness's own count of the reads agrees.
    {
        uint64_t t0 = fake::now_us + MS(20);
        glitch(D_VISITOR, t0, MS(45));
        sim.run_until(t0 + MS(15));
        fake::hold_interrupts_for(MS(10));
        sim.run_until(t0 + MS(45) + MS(300));
        int run = sim.visitor_model.last_low_run;
        CHECK(run >= 34 && run <= 37, "B, test set-up: the 45 ms LOW with a 10 ms hold-off was read LOW %d times in a row, expected about 36", run);
        CHECK(count_changes_to(ST_INTRO) == 1 && sim.state == ST_IDLE, "B: a 45 ms LOW whose middle 10 ms were one merged tick started a show (%d samples)", run);
        info("B: 45 ms LOW, interrupts off for 10 ms in it: %d samples, %llu ticks merged so far: no show", run, (ull)fake::tick.merged);
    }
    // C. the same with 60 ms: about 51 samples, a press
    {
        uint64_t t0 = fake::now_us + MS(20);
        glitch(D_VISITOR, t0, MS(60));
        sim.run_until(t0 + MS(15));
        fake::hold_interrupts_for(MS(10));
        bool ok = sim.run_until_state(ST_INTRO, 1.0);
        CHECK(ok, "C: a 60 ms press with a 10 ms hold-off in it did not start the show");
        if (!ok) return;
        int64_t lat = (int64_t)sim.changes.back().t_us - (int64_t)t0;
        CHECK(lat >= (int64_t)MS(48) && lat <= (int64_t)MS(51), "C: the show started %.1f ms after the press began; expected 40 samples + 9 merged ticks = 48 to 51 ms", lat / 1e3);
        info("C: 60 ms press with interrupts off for 10 ms in it: show started %.1f ms after it began (40 samples)", lat / 1e3);
    }
    sim.run_for(3.0);
    // D. a staff glitch that is LOW only during a 50 ms hold-off and 2 ms after: 3 samples, nothing
    {
        size_t n0 = sim.changes.size();
        uint64_t t0 = fake::now_us + MS(20);
        sim.run_until(t0);
        glitch(D_STAFF, t0 + MS(1), MS(51));
        fake::hold_interrupts_for(MS(50));
        sim.run_until(t0 + SEC(2));
        CHECK(sim.changes.size() == n0 && sim.state == ST_INTRO, "D: a staff LOW seen as 3 samples around a 50 ms hold-off was taken for a press (state %s)", st_name(sim.state));
        info("D: staff line LOW through a 50 ms hold-off: read LOW %d times in a row, no skip", sim.staff_model.last_low_run);
    }
    // E. staff holds with hold-offs in them are measured by millis(): 0.95 s short, 1.05 s long
    {
        size_t n0 = sim.changes.size();
        uint64_t t0 = fake::now_us + MS(20);
        uint64_t rel = press(D_STAFF, t0, MS(950), 0);
        sim.run_until(t0 + MS(300));
        fake::hold_interrupts_for(MS(30));
        sim.run_until(t0 + MS(600));
        fake::hold_interrupts_for(MS(30));
        sim.run_until(rel + SEC(3));
        CHECK(sim.changes.size() == n0 + 1 && sim.state == ST_PRES, "E: a 0.95 s staff press with two 30 ms hold-offs in it was not a short press (state %s)", st_name(sim.state));
        sim.run_for(2.0);
        n0 = sim.changes.size();
        t0 = fake::now_us + MS(20);
        rel = press(D_STAFF, t0, MS(1050), 0);
        sim.run_until(t0 + MS(300));
        fake::hold_interrupts_for(MS(30));
        sim.run_until(t0 + MS(600));
        fake::hold_interrupts_for(MS(30));
        sim.run_until(rel + SEC(3));
        CHECK(sim.changes.size() == n0 + 1 && sim.state == ST_IDLE, "E: a 1.05 s staff press with two 30 ms hold-offs in it was not a long press (state %s)", st_name(sim.state));
        info("E: staff 0.95 s / 1.05 s with 60 ms of hold-offs in them: short / long, as without");
    }
    CHECK(fake::waits_with_irqs_off == 0, "the sketch waited with interrupts off");
}

// ====================================================================== 23 (dimming PWM, Timer4; tick, Timer2)
static void t23()
{
    sim.boot();
    // (a) the registers as setup() leaves them
    uint8_t wgm4 = (uint8_t)((TCCR4A & 3) | ((TCCR4B >> 1) & 0xC));
    CHECK(wgm4 == 14, "Timer4 is in mode %d, expected 14 (fast PWM, TOP = ICR4)", wgm4);
    CHECK((TCCR4B & 7) == 1, "Timer4 clock select %d, expected 1 (no prescaler)", TCCR4B & 7);
    CHECK(ICR4 == DIM_PWM_TOP, "ICR4 = %u, expected DIM_PWM_TOP = %u", (unsigned)ICR4, (unsigned)DIM_PWM_TOP);
    double hz = 16e6 / ((double)ICR4 + 1);
    CHECK(hz >= UV_PWM_MIN_HZ && hz <= UV_PWM_MAX_HZ, "dimming PWM at %.0f Hz, expected %u to %u Hz (above hearing)", hz, UV_PWM_MIN_HZ, UV_PWM_MAX_HZ);
    CHECK(std::fabs(hz - DIM_PWM_HZ) < 1.0, "dimming PWM at %.1f Hz, DIM_PWM_HZ is %lu", hz, (unsigned long)DIM_PWM_HZ);
    CHECK((TCCR4A & 0xF0) == 0, "after setup() a Timer4 output is connected (TCCR4A 0x%02X): a light is on", (unsigned)TCCR4A);
    for (uint8_t pin : {D_UV, D_FRIDGE})
        CHECK(fake::pins[pin].ddr && !fake::pins[pin].port && !fake::pins[pin].pwm, "D%d is not an output held LOW after setup()", pin);
    CHECK(TCCR2A == _BV(WGM21) && TCCR2B == _BV(CS22) && OCR2A == 249 && TIMSK2 == _BV(OCIE2A),
          "Timer2: TCCR2A 0x%02X TCCR2B 0x%02X OCR2A %u TIMSK2 0x%02X; expected CTC, clk/64, 249, compare A interrupt",
          (unsigned)TCCR2A, (unsigned)TCCR2B, (unsigned)OCR2A, (unsigned)TIMSK2);
    CHECK(fake::tick_period_us() == 1000.0, "the tick period is %.3f us, expected 1000", fake::tick_period_us());
    info("Timer4 mode 14, clk/1, ICR4 %u: %.0f Hz, %d steps; Timer2 CTC clk/64 OCR2A 249: %.0f us tick", (unsigned)ICR4, hz, DUTY_FULL, fake::tick_period_us());

    // (b) brightness -> counts on, both lights. Called in Presentation (a lit UV is allowed there),
    //     with the fridge in its own window: (a) it is checked in the Introduction, (b) in the Presentation.
    sim.run_for(1.0);
    if (start_show() < 0) return;
    struct Case { float b; uint32_t on; };
    auto check_light = [&](DimmedLight &L, uint8_t pin, const char *name) {
        const uint32_t first = (uint32_t)spec_first(pin), half = (uint32_t)((DUTY_FULL + spec_first(pin) + 1) / 2);
        const Case cases[] = {{0.0f, 0}, {1.0e-6f, first}, {1.0f / DUTY_FULL, first + 1}, {0.5f, half}, {1.0f, (uint32_t)DUTY_FULL}, {0.0f, 0}};
        for (const Case &c : cases) {
            L.SetBrightness(c.b);
            const fake::PinState &p = fake::pins[pin];
            uint32_t on = p.pwm ? p.on_counts : (p.port ? p.period_counts : 0);
            CHECK(on == c.on, "%s: SetBrightness(%.5f) gives %u counts on, expected %u", name, c.b, on, c.on);
            if (c.on == 0) CHECK(!p.pwm && !p.port, "%s: brightness 0 leaves the timer on the pin (a spike each period) or the pin HIGH", name);
            if (c.on == (uint32_t)DUTY_FULL) CHECK(p.pwm && p.on_counts == p.period_counts, "%s: brightness 1 is not HIGH all the time", name);
            if (p.pwm) CHECK(p.pwm_hz == hz, "%s: PWM at %.0f Hz", name, p.pwm_hz);
        }
        info("%s: brightness 0 / just above 0 / 0.5 / 1 -> 0 / %u / %u / %d counts of %d; 0 = timer off the pin, pin LOW", name, first, half, DUTY_FULL, DUTY_FULL);
    };
    if (!FRIDGE_B) check_light(FridgeLight, D_FRIDGE, "fridge LED (D7)");
    CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach Presentation");
    if (sim.state != ST_PRES) return;
    check_light(UVLight, D_UV, "UV (D6)");
    if (FRIDGE_B) check_light(FridgeLight, D_FRIDGE, "fridge LED (D7)");
    bool back = sim.run_until_state(ST_IDLE, 200.0);
    CHECK(back, "the show did not finish after the direct brightness calls");
    CHECK(uv_duty() == 0 && fridge_duty() == 0, "UV %d / fridge %d back in Idle, expected 0", uv_duty(), fridge_duty());
    int other = -1;
    for (const fake::PinEvent &e : fake::events)
        if (e.kind == fake::K_PWM && e.pin != D_UV && e.pin != D_FRIDGE) { other = e.pin; break; }
    CHECK(other < 0, "D%d was driven by a timer; only D6 and D7 may be", other);
}

// ====================================================================== B.6: helpers for the sound board and volume tests
static bool serial_has(const std::string &needle)
{
    for (const std::string &l : fake::serial_log)
        if (l.find(needle) != std::string::npos) return true;
    return false;
}

static const fake::sfx::Event *first_sfx(fake::sfx::EvType type, uint64_t from_us = 0, int a = -999)
{
    for (const fake::sfx::Event &e : fake::sfx::log)
        if (e.type == type && e.t_us >= from_us && (a == -999 || e.a == a)) return &e;
    return nullptr;
}

// The loudest the board was made by a step UP or was at when a track started. (After each
// reset it starts at its own power-up level, which may be above the cap; steps down from
// there are not counted. The model's always-on cap rule covers the rest.)
static int sfx_max_level(uint64_t from_us = 0)
{
    int m = -1;
    for (const fake::sfx::Event &e : fake::sfx::log) {
        if (e.t_us < from_us) continue;
        if (e.type == fake::sfx::EV_VOL && (e.b == '+' || e.b == 'u')) m = std::max(m, e.a);
        if (e.type == fake::sfx::EV_TRACK) m = std::max(m, e.b);
    }
    return m;
}

// a clean 150 ms tap on a button, and time to act on it
static void tap(uint8_t pin)
{
    uint64_t e = press(pin, fake::now_us + MS(10), MS(150), 0);
    sim.run_until(e + MS(300));
}

// the level the board is at once the sketch has set it (serial: the board's answer; pins: as counted)
static int board_level() { return fake::sfx::level; }

// ====================================================================== 30: start-up order
// Every start of the sound board: UG pulled LOW (serial mode) BEFORE the reset pulse,
// RST LOW 10 ms then let go, the board's start-up line awaited, the volume set to the
// saved level, and only then any track.
static void t30()
{
    sim.boot();
    sim.run_for(1.0);
    std::vector<Low> rst = lows(D_SFX_RST), ug = lows(D_SFX_UG);
    CHECK(rst.size() == 1, "%zu reset pulses during start-up, expected 1", rst.size());
    if (rst.empty()) return;
    CHECK(rst[0].dur() >= MS(10) && rst[0].dur() <= MS(11), "reset pulse %.2f ms, expected 10", rst[0].dur() / 1e3);
    if (!PINS_MODE) {
        CHECK(ug.size() == 1 && ug[0].open, "UG (D28) was not pulled LOW once and held (%zu LOW periods)", ug.size());
        // UG low strictly before RST low, by the order of the pin events
        long i_ug = -1, i_rst = -1;
        for (size_t k = 0; k < fake::events.size(); k++) {
            const fake::PinEvent &e = fake::events[k];
            bool low = (e.kind == fake::K_MODE && e.value == OUTPUT) || (e.kind == fake::K_LEVEL && e.value == 0);
            if (e.pin == D_SFX_UG && low && i_ug < 0) i_ug = (long)k;
            if (e.pin == D_SFX_RST && low && i_rst < 0 && e.kind == fake::K_MODE) i_rst = (long)k;
        }
        CHECK(i_ug >= 0 && i_rst >= 0 && i_ug < i_rst, "UG was not pulled LOW before the reset pulse (events %ld, %ld)", i_ug, i_rst);
        CHECK(fake::sfx::mode == fake::sfx::UART, "the board started in pins mode, not serial mode");
    } else {
        CHECK(ug.empty(), "pins mode: UG (D28) was pulled LOW");
        CHECK(fake::sfx::mode == fake::sfx::GPIO, "pins mode: the board started in serial mode");
    }
    const fake::sfx::Event *boot = first_sfx(fake::sfx::EV_BOOT);
    CHECK(boot != nullptr, "the board never finished starting");
    if (!boot) return;
    // the volume: set after the start-up, before setup() ends
    const fake::sfx::Event *v1 = first_sfx(fake::sfx::EV_VOL, boot->t_us);
    CHECK(v1 && v1->t_us < sim.setup_end_us, "no volume command between the board's start-up and the end of setup()");
    if (!PINS_MODE) {
        const fake::sfx::Event *l1 = first_sfx(fake::sfx::EV_LINE, boot->t_us);
        CHECK(l1 && l1->text == "-", "the first command after the start-up was \"%s\", expected the probe \"-\" (one step DOWN)",
              l1 ? l1->text.c_str() : "(none)");
        CHECK(serial_has("[Sound] volume 100 (board's answer)"), "no \"[Sound] volume 100 (board's answer)\" line on Serial");
    } else {
        int dn = 0, up = 0;
        bool order = true;
        for (const fake::sfx::Event &e : fake::sfx::log) {
            if (e.type != fake::sfx::EV_VOL) continue;
            if (e.b == 'd') { dn++; if (up) order = false; }
            if (e.b == 'u') up++;
        }
        CHECK(dn == (int)SFX_PINS_PULSES_TO_FLOOR && up == VOLUME_DEFAULT / VOLUME_STEP && order,
              "pins mode: %d Vol- then %d Vol+ pulses (in order: %d), expected %d then %d", dn, up, order ? 1 : 0,
              (int)SFX_PINS_PULSES_TO_FLOOR, VOLUME_DEFAULT / VOLUME_STEP);
    }
    CHECK(board_level() == VOLUME_DEFAULT && Sound.Volume() == VOLUME_DEFAULT, "after start-up the board is at %d (sketch: %d), expected %d",
          board_level(), Sound.Volume(), VOLUME_DEFAULT);
    CHECK(sfx_tracks(-1) == 0, "a track started during start-up");
    // the first track comes after all that
    long i = start_show();
    if (i < 0) return;
    sim.run_for(1.0);
    const fake::sfx::Event *tr = first_sfx(fake::sfx::EV_TRACK);
    CHECK(tr && tr->a == 0 && tr->b == VOLUME_DEFAULT && tr->t_us > v1->t_us, "the first track: %s",
          tr ? ("track " + std::to_string(tr->a) + " at volume " + std::to_string(tr->b)).c_str() : "none");
    info("start-up: %sRST LOW %.1f ms at %.3f s; board up at %.3f s; volume %d set by %.3f s; first track %.3f s, at volume %d",
         PINS_MODE ? "UG let go (pins mode); " : "UG LOW first; ", rst[0].dur() / 1e3, rst[0].start / 1e6, boot->t_us / 1e6,
         board_level(), sim.setup_end_us / 1e6, tr ? tr->t_us / 1e6 : 0.0, tr ? tr->b : -1);
}

// ====================================================================== 31: VOL+ / VOL- and the cap
static void t31()
{
    sim.boot();
    sim.run_for(1.0);
    // one tap, one step
    tap(D_VOLUP);
    CHECK(Sound.Volume() == VOLUME_DEFAULT + 2 && board_level() == VOLUME_DEFAULT + 2, "after one VOL+ tap: sketch %d, board %d, expected %d",
          Sound.Volume(), board_level(), VOLUME_DEFAULT + 2);
    tap(D_VOLDN);
    CHECK(Sound.Volume() == VOLUME_DEFAULT && board_level() == VOLUME_DEFAULT, "after one VOL- tap: sketch %d, board %d, expected %d",
          Sound.Volume(), board_level(), VOLUME_DEFAULT);
    // a 5 ms glitch is not a press
    glitch(D_VOLUP, fake::now_us + MS(10), MS(5));
    sim.run_for(0.5);
    CHECK(Sound.Volume() == VOLUME_DEFAULT, "a 5 ms glitch on VOL+ changed the volume to %d", Sound.Volume());
    // held 2 s: one step at once, then after 0.5 s one every 0.15 s
    uint64_t e = press(D_VOLUP, fake::now_us + MS(10), SEC(2), 0);
    sim.run_until(e + MS(500));
    int steps = (Sound.Volume() - VOLUME_DEFAULT) / 2;
    CHECK(steps >= 11 && steps <= 12, "VOL+ held 2 s: %d steps, expected 11 or 12 (1 at once, then every 150 ms after 500 ms)", steps);
    info("VOL+ held 2 s: %d steps (%d -> %d)", steps, VOLUME_DEFAULT, Sound.Volume());
    // both held: nothing
    int v0 = Sound.Volume();
    uint64_t t = fake::now_us + MS(10);
    press(D_VOLUP, t, SEC(2), 0);
    press(D_VOLDN, t + MS(100), SEC(1), 0);
    sim.run_until(t + SEC(3));
    CHECK(Sound.Volume() == v0 + 2, "VOL+ held, then VOL- held as well: volume %d, expected %d (the first step only)", Sound.Volume(), v0 + 2);
    // held 30 s: up to the cap, never past it
    e = press(D_VOLUP, fake::now_us + MS(10), SEC(30), 0);
    sim.run_until(e + MS(500));
    CHECK(Sound.Volume() == VOLUME_MAX && board_level() == VOLUME_MAX, "VOL+ held 30 s: sketch %d, board %d, expected the cap %d",
          Sound.Volume(), board_level(), VOLUME_MAX);
    CHECK(sfx_max_level() == VOLUME_MAX, "the board reached %d, cap %d", sfx_max_level(), VOLUME_MAX);
    CHECK(serial_has("[Volume] at the cap"), "no \"at the cap\" line on Serial");
    // during the show, with a track playing: still the cap
    if (start_show() < 0) return;
    sim.run_for(3.0);
    e = press(D_VOLUP, fake::now_us + MS(10), SEC(5), 0);
    sim.run_until(e + MS(500));
    CHECK(Sound.Volume() == VOLUME_MAX && board_level() == VOLUME_MAX && fake::sfx::playing == 0,
          "VOL+ held during the Introduction: sketch %d, board %d, track %d playing", Sound.Volume(), board_level(), fake::sfx::playing);
    // held down 20 s during the show: to the floor
    e = press(D_VOLDN, fake::now_us + MS(10), SEC(20), 0);
    sim.run_until(e + MS(500));
    CHECK(Sound.Volume() == VOLUME_MIN && board_level() == VOLUME_MIN, "VOL- held 20 s: sketch %d, board %d, expected the floor %d",
          Sound.Volume(), board_level(), VOLUME_MIN);
    CHECK(serial_has("[Volume] at the floor"), "no \"at the floor\" line on Serial");
    CHECK(fake::sfx::playing == 0, "track 0 stopped while the volume was turned down (playing: %d)", fake::sfx::playing);
    tap(D_VOLUP);
    CHECK(Sound.Volume() == VOLUME_MIN + 2 && board_level() == VOLUME_MIN + 2, "VOL+ from the floor: %d / %d", Sound.Volume(), board_level());
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "the show did not finish");
    info("VOL+ held 30 s stops at %d; VOL- held 20 s stops at %d; the board never went above %d", VOLUME_MAX, VOLUME_MIN, sfx_max_level());
}

// ====================================================================== 32: what is restored at power-up
// kind: 0 blank EEPROM, 1 stored 200 (above the cap), 2 stored 204 (the board's top), 3 stored 77 (odd),
//       4 bad check byte, 5 bad magic byte, 6 stored 150
static void t32_at(int kind)
{
    const int want[] = {VOLUME_DEFAULT, VOLUME_MAX, VOLUME_MAX, 76, VOLUME_DEFAULT, VOLUME_DEFAULT, 150};
    const char *what[] = {"blank EEPROM", "stored 200, above the cap", "stored 204", "stored 77 (odd)", "a record with a bad check byte",
                          "a record with a bad magic byte", "stored 150"};
    switch (kind) {
    case 1: Settings::SaveVolume(200); break;
    case 2: Settings::SaveVolume(204); break;
    case 3: Settings::SaveVolume(77); break;
    case 4: Settings::SaveVolume(150); fake::eeprom[EE_VOLUME_ADDR + 2] ^= 0x01; break;
    case 5: Settings::SaveVolume(150); fake::eeprom[EE_VOLUME_ADDR] ^= 0x01; break;
    case 6: Settings::SaveVolume(150); break;
    default: break;
    }
    sim.boot();
    sim.run_for(1.0);
    CHECK(Sound.Volume() == want[kind] && board_level() == want[kind], "%s: sketch %d, board %d, expected %d", what[kind],
          Sound.Volume(), board_level(), want[kind]);
    if (start_show() < 0) return;
    sim.run_for(1.0);
    const fake::sfx::Event *tr = first_sfx(fake::sfx::EV_TRACK);
    CHECK(tr && tr->b == want[kind], "%s: the first track played at volume %d, expected %d", what[kind], tr ? tr->b : -1, want[kind]);
    CHECK(sfx_max_level(sim.setup_end_us) <= VOLUME_MAX, "%s: the board went to %d after start-up", what[kind], sfx_max_level(sim.setup_end_us));
    std::string line;
    for (const std::string &l : fake::serial_log) if (l.find("[Volume]") != std::string::npos) { line = l; break; }
    info("%s: \"%s\"; the board at %d before the first track", what[kind], line.c_str(), tr ? tr->b : -1);
}

// ====================================================================== 33: saved 3 s after the last change; kept over restarts
static void t33()
{
    sim.boot();
    sim.run_for(1.0);
    uint8_t lv = 0;
    CHECK(!Settings::LoadVolume(lv), "a volume record was written at start-up");
    // one tap
    uint64_t w0 = fake::eeprom_write_count;
    uint64_t t0 = fake::now_us;
    tap(D_VOLUP);
    const fake::sfx::Event *v = first_sfx(fake::sfx::EV_VOL, t0);
    if (!v) { fail("the tap did not change the volume"); return; }
    uint64_t ts = v->t_us;                                    // about when the sketch made the step
    sim.run_until(ts + MS(2900));
    CHECK(fake::eeprom_write_count == w0, "the volume was saved within 2.9 s of the change (%llu writes)", (ull)(fake::eeprom_write_count - w0));
    sim.run_until(ts + MS(3100));
    CHECK(Settings::LoadVolume(lv) && lv == VOLUME_DEFAULT + 2, "3.1 s after the change the EEPROM holds %s %d, expected %d",
          Settings::LoadVolume(lv) ? "" : "no valid record,", lv, VOLUME_DEFAULT + 2);
    CHECK(fake::eeprom_write_count - w0 == 3, "%llu EEPROM writes for the first save, expected 3 (magic, level, check)", (ull)(fake::eeprom_write_count - w0));
    // three taps 1 s apart: one save, 3 s after the last
    w0 = fake::eeprom_write_count;
    for (int k = 0; k < 3; k++) { tap(D_VOLUP); sim.run_for(0.55); }
    const fake::sfx::Event *last = nullptr;
    for (const fake::sfx::Event &e : fake::sfx::log) if (e.type == fake::sfx::EV_VOL) last = &e;
    uint64_t tl = last->t_us;
    CHECK(fake::eeprom_write_count == w0, "taps 1 s apart: saved in between (%llu writes)", (ull)(fake::eeprom_write_count - w0));
    sim.run_until(tl + MS(2900));
    CHECK(fake::eeprom_write_count == w0, "saved within 2.9 s of the last tap");
    sim.run_until(tl + MS(3100));
    CHECK(Settings::LoadVolume(lv) && lv == VOLUME_DEFAULT + 8, "after three more taps the EEPROM holds %d, expected %d", lv, VOLUME_DEFAULT + 8);
    // held 3 s (a step every 150 ms after 0.5 s): no save while it changes, one after
    w0 = fake::eeprom_write_count;
    uint64_t e = press(D_VOLDN, fake::now_us + MS(10), SEC(3), 0);
    sim.run_until(e - MS(100));
    CHECK(fake::eeprom_write_count == w0, "VOL- held: saved while still changing");
    sim.run_until(e + SEC(4));
    uint64_t writes = fake::eeprom_write_count - w0;
    CHECK(Settings::LoadVolume(lv) && lv == Sound.Volume(), "after VOL- held 3 s the EEPROM holds %d, the sketch %d", lv, Sound.Volume());
    CHECK(writes <= 2, "VOL- held 3 s (%d steps): %llu EEPROM writes, expected at most 2 (level and check)", (VOLUME_DEFAULT + 8 - lv) / 2, (ull)writes);
    CHECK((VOLUME_DEFAULT + 8 - lv) / 2 >= 16, "test set-up: VOL- held 3 s made only %d steps", (VOLUME_DEFAULT + 8 - lv) / 2);
    info("saved 3 s after the last change: 1 tap -> 3 writes; 3 taps -> 1 save; held 3 s (%d steps) -> %llu writes; EEPROM holds %d",
         (VOLUME_DEFAULT + 8 - lv) / 2, (ull)writes, lv);
    // the chosen level is set again after each board restart (the board itself forgets it)
    int chosen = Sound.Volume();
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "the show did not finish");
    sim.run_for(3.0);
    CHECK(board_level() == chosen, "after the restart at the end of the show the board is at %d, chosen %d", board_level(), chosen);
    uint64_t t2 = fake::now_us;
    if (start_show() < 0) return;
    sim.run_for(1.0);
    const fake::sfx::Event *tr = first_sfx(fake::sfx::EV_TRACK, t2);
    CHECK(tr && tr->b == chosen, "the next show's track played at %d, chosen %d", tr ? tr->b : -1, chosen);
    info("the board is reset at each Idle; the chosen %d is set again each time", chosen);
}

// ====================================================================== 34: VOL+ / VOL- while a track plays
static void t34()
{
    const bool pause_mode = VOLUME_WHILE_PLAYING == VOLUME_PAUSE_STEP_RESUME;
    sim.boot();
    sim.run_for(1.0);
    // in Idle (nothing playing): a plain step, no pause in either mode
    tap(D_VOLUP);
    CHECK(fake::sfx::count(fake::sfx::EV_PAUSE) == 0 && fake::sfx::text_sent().find('=') == std::string::npos, "a pause was sent with nothing playing");
    if (start_show() < 0) return;
    sim.run_for(5.0);
    CHECK(fake::sfx::playing == 0, "test set-up: track 0 is not playing");
    uint64_t t0 = fake::now_us;
    int lv0 = board_level();
    tap(D_VOLUP);
    CHECK(board_level() == lv0 + 2, "VOL+ during track 0: board %d, expected %d", board_level(), lv0 + 2);
    CHECK(fake::sfx::playing == 0 && !fake::sfx::paused, "track 0 is not playing on after the step");
    const fake::sfx::Event *p = first_sfx(fake::sfx::EV_PAUSE, t0), *v = first_sfx(fake::sfx::EV_VOL, t0),
                           *r = first_sfx(fake::sfx::EV_RESUME, t0);
    if (pause_mode) {
        CHECK(p && v && r && p->t_us < v->t_us && v->t_us < r->t_us, "(b): not pause, step, resume, in that order");
        if (p && r) {
            CHECK(r->t_us - p->t_us <= MS(40), "(b): the track was paused for %.1f ms", (r->t_us - p->t_us) / 1e3);
            info("(b) pause / step / resume: track 0 paused for %.1f ms", (r->t_us - p->t_us) / 1e3);
        }
    } else {
        CHECK(!p && !r && v, "(a): a pause or resume was sent, or no step");
        info("(a) step sent directly while track 0 plays; no pause");
    }
    // a board that ignores + and - while a track plays (FACTS: listed as idle-mode commands; a bench item)
    fake::sfx::cfg.vol_while_playing = false;
    sim.reset_block_stats();
    t0 = fake::now_us;
    lv0 = board_level();
    int want = Sound.Volume() + 2;
    tap(D_VOLUP);
    CHECK(Sound.Volume() == want, "the sketch's level is %d, expected %d", Sound.Volume(), want);
    if (pause_mode) {
        CHECK(board_level() == lv0 + 2, "(b), board ignores steps while playing: board %d, expected %d (stepped while paused)", board_level(), lv0 + 2);
    } else {
        CHECK(board_level() == lv0, "(a), board ignores steps while playing: the board changed (%d)", board_level());
        CHECK(sim.max_block_us <= MS(SFX_REPLY_TIMEOUT_MS + 20), "(a): waiting for the answer blocked loop() %.1f ms", sim.max_block_us / 1e3);
        info("(a), board ignores steps while playing: no answer, loop() waited %.1f ms; the level is set at the next restart", sim.max_block_us / 1e3);
    }
    CHECK(fake::sfx::playing == 0, "track 0 is not playing on");
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "the show did not finish");
    sim.run_for(3.0);
    CHECK(board_level() == want, "after the restart in Idle the board is at %d, expected %d", board_level(), want);
}

// ====================================================================== 35, 36: a board that does not answer, or answers wrongly
// kind: 0 silent (its TX line dead), 1 every volume answer garbled, 2 every other one garbled,
//       3 answers 150 ms late, 4 lines end "\r\n", 5 lines end "\n\r", 6 starts at 0, 7 starts at 100, 8 starts at 203
static void t36_at(int kind)
{
    const char *what[] = {"silent board", "every answer garbled", "every other answer garbled", "answers 150 ms late",
                          "lines end CR LF", "lines end LF CR", "board starts at 0", "board starts at 100", "board starts at 203"};
    switch (kind) {
    case 0: fake::sfx::cfg.tx_dead = true; break;
    case 1: fake::sfx::cfg.garble = 1; break;
    case 2: fake::sfx::cfg.garble = 2; break;
    case 3: fake::sfx::cfg.reply_delay_us = MS(150); break;
    case 4: fake::sfx::cfg.eol = "\r\n"; break;
    case 5: fake::sfx::cfg.eol = "\n\r"; break;
    case 6: fake::sfx::cfg.power_up_level = 0; break;
    case 7: fake::sfx::cfg.power_up_level = 100; break;
    case 8: fake::sfx::cfg.power_up_level = 203; break;
    }
    const bool answers = kind >= 4;                     // the sketch should get sensible answers
    sim.boot();
    sim.run_for(1.0);
    CHECK(serial_has(kind == 0 ? "no \"Adafruit FX Sound Board\" line" : "[Sound] volume"), "%s: no start-up line on Serial", what[kind]);
    if (!answers) CHECK(serial_has("setting the volume blind") && serial_has("(not confirmed)"), "%s: the sketch did not fall back to setting the volume blind", what[kind]);
    else          CHECK(serial_has("(board's answer)"), "%s: the volume was not confirmed by the board", what[kind]);
    int lv = board_level();
    if (kind == 8) CHECK(lv == 99, "%s: the board is at %d after start-up, expected 99 (odd levels: the step below 100)", what[kind], lv);
    else           CHECK(lv == VOLUME_DEFAULT, "%s: the board is at %d after start-up, expected %d", what[kind], lv, VOLUME_DEFAULT);
    CHECK(sim.setup_end_us <= SEC(10), "%s: setup() took %.2f s", what[kind], sim.setup_end_us / 1e6);
    // a whole show runs as normal
    sim.reset_block_stats();
    long i = start_show();
    if (i < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "%s: the show did not finish", what[kind]);
    check_nominal_show(show_sig((size_t)i), what[kind]);
    sim.run_for(6.0);
    info("%s: start-up took %.2f s; the longest loop() pass in the show %.2f s (the restart in Idle); board at %d", what[kind],
         sim.setup_end_us / 1e6, sim.max_block_us / 1e6, board_level());
    CHECK(sim.max_block_us <= SEC(4), "%s: a loop() pass blocked %.2f s", what[kind], sim.max_block_us / 1e6);
    // VOL+ held: never past the cap
    uint64_t e = press(D_VOLUP, fake::now_us + MS(10), SEC(40), 0);
    sim.run_until(e + SEC(1));
    CHECK(board_level() <= VOLUME_MAX && sfx_max_level() <= VOLUME_MAX, "%s: VOL+ held 40 s took the board to %d", what[kind], sfx_max_level());
    if (answers || kind == 0) CHECK(board_level() >= VOLUME_MAX - 2, "%s: VOL+ held 40 s stopped at %d", what[kind], board_level());
    info("%s: VOL+ held 40 s: board at %d (cap %d)", what[kind], board_level(), VOLUME_MAX);
    // and down again
    for (int k = 0; k < 3; k++) tap(D_VOLDN);
    CHECK(board_level() <= VOLUME_MAX, "%s: %d", what[kind], board_level());
}

// ====================================================================== 37: a track still playing when the next one is due
static void t37()
{
    fake::sfx::cfg.track_us[0] = 60000000ull;     // the Introduction's track runs 8 s past the Introduction
    fake::sfx::cfg.track_us[1] = 125000000ull;    // the Presentation's 4 s past the Presentation
    sim.boot();
    sim.run_for(1.0);
    long i = start_show();
    if (i < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "the show did not finish");
    ShowSig s = show_sig((size_t)i);
    check_nominal_show(s, "tracks longer than their states");
    const fake::sfx::Event *q0 = first_sfx(fake::sfx::EV_STOP, s.t_intro, 0), *t1 = first_sfx(fake::sfx::EV_TRACK, s.t_intro, 1);
    const fake::sfx::Event *q1 = first_sfx(fake::sfx::EV_STOP, s.t_intro, 1), *t2 = first_sfx(fake::sfx::EV_TRACK, s.t_intro, 2);
    CHECK(q0 && t1 && q0->t_us < t1->t_us, "track 0 was not stopped (q) before track 1");
    CHECK(q1 && t2 && q1->t_us < t2->t_us, "track 1 was not stopped (q) before track 2");
    CHECK(fake::sfx::count(fake::sfx::EV_IGNORED) == 0, "the board ignored %d command(s)", fake::sfx::count(fake::sfx::EV_IGNORED));
    if (q0 && t1) info("track 0 still playing at the Presentation: stopped, then track 1 started %.1f ms later", (t1->t_us - q0->t_us) / 1e3);
}

// ====================================================================== 40: fridge LED, schedule (a), with skips and resets
static int fridge_at(uint64_t t_us)
{
    int v = 0;
    for (const fake::PinEvent &e : fake::events) {
        if (e.t_us > t_us) break;
        if (e.pin != D_FRIDGE) continue;
        if (e.kind == fake::K_PWM) v = (int)((uint64_t)e.value * DUTY_FULL / fake::pins[D_FRIDGE].period_counts);
        if (e.kind == fake::K_LEVEL) v = e.value ? DUTY_FULL : 0;
    }
    return v;
}

static int fridge_max(uint64_t from_us, uint64_t to_us)
{
    int m = fridge_at(from_us);
    for (const fake::PinEvent &e : fake::events)
        if (e.pin == D_FRIDGE && e.t_us >= from_us && e.t_us <= to_us) m = std::max(m, fridge_at(e.t_us));
    return m;
}

static void t40()
{
    sim.boot();
    sim.run_for(1.0);
    // 1. a whole show: on from 22 s into the Introduction (2 s fade in), out over the Presentation's first 2 s
    long i = start_show();
    if (i < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    ShowSig s = show_sig((size_t)i);
    check_nominal_show(s, "whole show");
    CHECK(fridge_at(s.t_intro + SEC(21.9)) == 0 && fridge_at(s.t_intro + SEC(23)) > DUTY_FULL * 4 / 10 && fridge_at(s.t_intro + SEC(23)) < DUTY_FULL * 6 / 10,
          "fridge LED at 21.9 / 23 s into the Introduction: %d / %d counts", fridge_at(s.t_intro + SEC(21.9)), fridge_at(s.t_intro + SEC(23)));
    info("whole show: fridge LED on %.3f s, full %.3f s, falls from %.3f s, off %.3f s after the show started; UV as in B.5",
         s.fridge.first_on / 1e6, s.fridge.full / 1e6, s.fridge.fall / 1e6, s.fridge.off / 1e6);
    sim.run_for(3.0);
    // 2. skip at 10 s into the Introduction (fridge still off): it stays off in the Presentation
    if (start_show() < 0) return;
    sim.run_for(10.0);
    tap(D_STAFF);
    CHECK(sim.run_until_state(ST_PRES, 5.0), "skip did not reach the Presentation");
    uint64_t tp = sim.changes.back().t_us;
    sim.run_for(5.0);
    CHECK(fridge_max(tp, fake::now_us) == 0, "skip at 10 s: the fridge LED came on in the Presentation (%d counts)", fridge_max(tp, fake::now_us));
    // 3. a long press at 2 s into the Presentation: Idle, all off
    press(D_STAFF, fake::now_us + MS(10), MS(1200), 0);
    CHECK(sim.run_until_state(ST_IDLE, 4.0), "long press did not return to Idle");
    sim.run_for(3.0);
    // 4. skip at 30 s into the Introduction (fridge full): the Presentation fades it out over 2 s from its start
    if (start_show() < 0) return;
    sim.run_for(30.0);
    CHECK(fridge_duty() == DUTY_FULL, "30 s into the Introduction the fridge LED is at %d, expected full", fridge_duty());
    tap(D_STAFF);
    CHECK(sim.run_until_state(ST_PRES, 5.0), "skip did not reach the Presentation");
    tp = sim.changes.back().t_end_us;      // the skip's pass ends after the sound-board restart; the Presentation's clock starts there
    sim.run_for(4.0);
    int a = fridge_at(tp + MS(1)), b = fridge_at(tp + SEC(1)), c = fridge_at(tp + MS(2100));
    CHECK(a > DUTY_FULL * 95 / 100 && b > DUTY_FULL * 4 / 10 && b < DUTY_FULL * 6 / 10 && c == 0,
          "skip at 30 s: fridge LED at 0 / 1 / 2.1 s into the Presentation %d / %d / %d counts, expected full / half / 0", a, b, c);
    // 5. skip again (4 s into the Presentation) -> ExitRoom: fridge LED and UV off
    tap(D_STAFF);
    CHECK(sim.run_until_state(ST_EXIT, 5.0), "skip did not reach ExitRoom");
    CHECK(fridge_duty() == 0 && uv_duty() == 0, "ExitRoom: fridge %d, UV %d", fridge_duty(), uv_duty());
    press(D_STAFF, fake::now_us + MS(10), MS(1200), 0);
    CHECK(sim.run_until_state(ST_IDLE, 4.0), "long press did not return to Idle");
    sim.run_for(3.0);
    // 6. a long press at 30 s into the Introduction (fridge full): off in the same instant Idle begins
    if (start_show() < 0) return;
    sim.run_for(30.0);
    press(D_STAFF, fake::now_us + MS(10), MS(1200), 0);
    CHECK(sim.run_until_state(ST_IDLE, 4.0), "long press did not return to Idle");
    uint64_t ti = sim.changes.back().t_us;
    CHECK(fridge_at(ti - 1) == DUTY_FULL && fridge_at(ti + MS(1)) == 0, "long press with the fridge LED on: %d before, %d 1 ms into Idle",
          fridge_at(ti - 1), fridge_at(ti + MS(1)));
    sim.run_for(3.0);
    // 7. a long press let go 0.5 s into the Presentation (fridge fading): off at once
    if (start_show() < 0) return;
    sim.run_for(51.2);
    press(D_STAFF, fake::now_us + MS(10), MS(1200), 0);
    CHECK(sim.run_until_state(ST_IDLE, 4.0), "long press did not return to Idle");
    ti = sim.changes.back().t_us;
    CHECK(sim.changes[sim.changes.size() - 2].to == ST_PRES, "test set-up: the long press did not end in the Presentation");
    CHECK(fridge_at(ti - 1) > 0 && fridge_at(ti - 1) < DUTY_FULL, "test set-up: the fridge LED was not fading (%d) when Idle began", fridge_at(ti - 1));
    CHECK(fridge_at(ti + MS(1)) == 0, "long press while the fridge LED fades: %d counts 1 ms into Idle", fridge_at(ti + MS(1)));
    info("skips: from the Introduction at 10 s the Presentation starts dark and stays dark; at 30 s it fades out over 2 s");
    info("       (%d / %d / %d counts at 0 / 1 / 2.1 s); into ExitRoom: off. Long presses (Introduction at 30 s, Presentation", a, b, c);
    info("       at 0.5 s): off as Idle begins");
}

// ====================================================================== 41: fridge LED, schedule (b), with skips and resets
static void t41()
{
    sim.boot();
    sim.run_for(1.0);
    // 1. a whole show: on for the Presentation's first 30 s (2 s fades), UV 30 s later than (a), off by 120 s
    long i = start_show();
    if (i < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    ShowSig s = show_sig((size_t)i);
    check_nominal_show(s, "whole show");
    CHECK(fridge_at(s.t_pres - MS(1)) == 0, "(b): the fridge LED was on in the Introduction");
    CHECK(s.uv.off <= (int64_t)SEC(120.1) && s.uv.first_on >= (int64_t)SEC(30), "(b): UV on %.2f s, off %.2f s into the Presentation", s.uv.first_on / 1e6, s.uv.off / 1e6);
    info("(b) whole show: fridge on %.3f, full %.3f, falls %.3f, off %.3f; UV on %.3f, full %.3f, falls %.3f, off %.3f s into the Presentation (121 s)",
         s.fridge.first_on / 1e6, s.fridge.full / 1e6, s.fridge.fall / 1e6, s.fridge.off / 1e6,
         s.uv.first_on / 1e6, s.uv.full / 1e6, s.uv.fall / 1e6, s.uv.off / 1e6);
    sim.run_for(3.0);
    // 2. skip at 30 s into the Introduction: the Presentation's own schedule from its start
    if (start_show() < 0) return;
    sim.run_for(30.0);
    CHECK(fridge_duty() == 0, "(b): fridge LED on 30 s into the Introduction");
    tap(D_STAFF);
    CHECK(sim.run_until_state(ST_PRES, 5.0), "skip did not reach the Presentation");
    long ip = (long)sim.changes.size() - 1;
    CHECK(sim.run_until_state(ST_EXIT, 130.0), "the Presentation did not end");
    uint64_t tp = sim.changes[(size_t)ip].t_end_us, te = sim.changes.back().t_us;   // the skip's pass ends after the restart
    LightSig f = light_sig(D_FRIDGE, tp, te, 0.0, 2.0, 30.0, 32.0), u = light_sig(D_UV, tp, te, 30.0, 40.0, 110.0, 120.0);
    CHECK(f.first_on >= 0 && f.first_on <= (int64_t)MS(300) && std::llabs(f.full - (int64_t)SEC(2)) <= (int64_t)MS(60) &&
          std::llabs(f.fall - (int64_t)SEC(30)) <= (int64_t)MS(60) && std::llabs(f.off - (int64_t)SEC(32)) <= (int64_t)MS(60),
          "after a skip into the Presentation the fridge LED was on/full/falls/off at %.3f/%.3f/%.3f/%.3f s", f.first_on / 1e6, f.full / 1e6, f.fall / 1e6, f.off / 1e6);
    CHECK(std::llabs(u.first_on - (int64_t)SEC(30)) <= (int64_t)MS(300) && std::llabs(u.off - (int64_t)SEC(120)) <= (int64_t)MS(60),
          "after a skip into the Presentation UV on %.3f, off %.3f s", u.first_on / 1e6, u.off / 1e6);
    sim.run_until_state(ST_IDLE, 20.0);
    sim.run_for(3.0);
    // 3. long press 10 s into the Presentation (fridge full): off as Idle begins
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach the Presentation");
    sim.run_for(10.0);
    CHECK(fridge_duty() == DUTY_FULL, "(b): fridge LED at %d 10 s into the Presentation, expected full", fridge_duty());
    press(D_STAFF, fake::now_us + MS(10), MS(1200), 0);
    CHECK(sim.run_until_state(ST_IDLE, 4.0), "long press did not return to Idle");
    uint64_t ti = sim.changes.back().t_us;
    CHECK(fridge_at(ti + MS(1)) == 0, "long press: fridge LED %d counts 1 ms into Idle", fridge_at(ti + MS(1)));
    sim.run_for(3.0);
    // 4. skip 31 s into the Presentation (fridge fading, UV rising): ExitRoom, both off at once
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach the Presentation");
    sim.run_for(30.9);
    CHECK(fridge_duty() > 0 && uv_duty() > 0, "test set-up: fridge %d, UV %d at 31 s into the Presentation", fridge_duty(), uv_duty());
    tap(D_STAFF);
    CHECK(sim.run_until_state(ST_EXIT, 5.0), "skip did not reach ExitRoom");
    ti = sim.changes.back().t_us;
    CHECK(fridge_at(ti + MS(1)) == 0 && uv_duty() == 0, "skip into ExitRoom: fridge %d, UV %d", fridge_at(ti + MS(1)), uv_duty());
    info("(b) skips and long presses: the Presentation's own schedule after a skip; off at once into ExitRoom or Idle");
}

// ====================================================================== 42: after 30 days of uptime
static void t42()
{
    const uint64_t DAY_MS = 24ull * 3600 * 1000;
    fake::set_boot_millis((uint32_t)(30 * DAY_MS));
    sim.boot();
    sim.run_for(1.0);
    unsigned long m = millis();
    long i = start_show();
    if (i < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "the show did not finish");
    ShowSig s = show_sig((size_t)i);
    check_nominal_show(s, "show after 30 days");
    info("millis() %lu (%.2f days) at the start; show %.3f / %.3f / %.3f s; UV full %.3f s, off %.3f s", m, m / 8.64e7,
         s.d_intro(), s.d_pres(), s.d_exit(), s.uv.full / 1e6, s.uv.off / 1e6);
}

// ====================================================================== 44: DIP switches and ACT logged at power-up
static void t44()
{
    fake::schedule(35, 0, 0);       // DIP 1 ON (switch to ground)
    fake::schedule(37, 0, 0);       // DIP 3 ON
    sim.boot();
    sim.run_for(1.0);
    CHECK(serial_has("[DIP] 1-4: ON off ON off"), "no \"[DIP] 1-4: ON off ON off\" line");
    CHECK(Switches.IsOn(0) && !Switches.IsOn(1) && Switches.IsOn(2) && !Switches.IsOn(3), "the switches read wrongly");
    CHECK(serial_has("[Sound] ACT (A0) reads") && serial_has("not playing"), "no ACT line");
    CHECK(fake::pins[D_ACT].analogReadCalls >= 1, "A0 never read");
    std::string act;
    for (const std::string &l : fake::serial_log) if (l.find("ACT") != std::string::npos) act = l;
    info("logged: \"[DIP] 1-4: ON off ON off\", \"%s\"", act.c_str());
}

// ====================================================================== 45: EEPROM wear and power cuts
static void t45()
{
    // the sketch's own record code, called directly
    uint8_t slot = 0;
    for (uint32_t n = 1; n <= 1000; n++) Settings::SaveVisits(n, slot);
    uint32_t most = 0;
    for (int a = EE_VISITS_ADDR; a < Settings::VisitSlotAddr(EE_VISIT_SLOTS); a++) most = std::max(most, fake::eeprom_writes[a]);
    uint8_t s2 = 0;
    CHECK(Settings::LoadVisits(s2) == 1000, "1000 saves: loads %u", Settings::LoadVisits(s2));
    CHECK(most <= 1000 / EE_VISIT_SLOTS + 2, "1000 saves: one EEPROM byte written %u times, expected about %d (spread over %d records)",
          most, 1000 / EE_VISIT_SLOTS, EE_VISIT_SLOTS);
    info("1000 visit saves: no byte written more than %u times (100000 is the EEPROM's rated life)", most);
    // power cut part-way through a save: the old count or the new one, never anything else
    for (int k = 0; k <= 5; k++) {
        memset(fake::eeprom, 0xFF, sizeof fake::eeprom);
        uint8_t sl = 0;
        for (uint32_t n = 1; n <= 40; n++) Settings::SaveVisits(n, sl);        // records hold 9..40 (the last 32)
        fake::eeprom_writes_left = k;
        Settings::SaveVisits(41, sl);
        fake::eeprom_writes_left = -1;
        uint8_t s3 = 0;
        uint32_t got = Settings::LoadVisits(s3);
        CHECK(got == 40 || got == 41, "power cut after %d writes of a visit save: loads %u, expected 40 or 41", k, got);
    }
    for (int k = 0; k <= 3; k++) {
        memset(fake::eeprom, 0xFF, sizeof fake::eeprom);
        Settings::SaveVolume(120);
        fake::eeprom_writes_left = k;
        Settings::SaveVolume(140);
        fake::eeprom_writes_left = -1;
        uint8_t lv = 0;
        bool ok = Settings::LoadVolume(lv);
        CHECK(!ok || lv == 120 || lv == 140, "power cut after %d writes of a volume save: loads %d", k, lv);
        uint8_t used = Settings::RestoreVolume();
        CHECK(used == 120 || used == 140 || used == VOLUME_DEFAULT, "power cut after %d writes of a volume save: restores %d", k, used);
    }
    info("power cut after 0..5 writes of a visit save: loads the old or the new count; volume: old, new or the default");
}

// ====================================================================== 46: the named constants keep their specified defaults
static void t46()
{
    struct C { const char *name; long have, want; } c[] = {
        {"DIM_PWM_HZ", (long)DIM_PWM_HZ, 25000},           {"DIM_PWM_TOP", (long)DIM_PWM_TOP, 639},
        {"DUTY_MIN", DUTY_MIN, 2},
        {"UV_FIRST_LIGHT_COUNTS", UV_FIRST_LIGHT_COUNTS, 13}, {"FRIDGE_FIRST_LIGHT_COUNTS", FRIDGE_FIRST_LIGHT_COUNTS, 2},
        {"VOLUME_MAX", VOLUME_MAX, 160},                    {"VOLUME_MIN", VOLUME_MIN, 0},
        {"VOLUME_SAVE_AFTER_MS", (long)VOLUME_SAVE_AFTER_MS, 3000},
        {"FRIDGE_ON_S", (long)FRIDGE_ON_S, 30},             {"FRIDGE_FADE_S", (long)FRIDGE_FADE_S, 2},
        {"FRIDGE_SCHEDULE", FRIDGE_SCHEDULE, FRIDGE_LAST_30S_OF_INTRO},
        {"SOUND_MODE", SOUND_MODE, SOUND_SERIAL},           {"VOLUME_WHILE_PLAYING", VOLUME_WHILE_PLAYING, VOLUME_STEP_DIRECT},
        {"SFX_BAUD", (long)SFX_BAUD, 9600},                 {"SFX_RESET_PULSE_MS", (long)SFX_RESET_PULSE_MS, 10},
        {"SFX_BOOT_TIMEOUT_MS", (long)SFX_BOOT_TIMEOUT_MS, 2000}, {"SFX_PINS_TRIGGER_MS", (long)SFX_PINS_TRIGGER_MS, 125},
        {"TRACK_INTRO", TRACK_INTRO, 0}, {"TRACK_PRESENTATION", TRACK_PRESENTATION, 1}, {"TRACK_EXIT", TRACK_EXIT, 2},
        {"INTRO_MS", (long)INTRO_MS, 52000}, {"PRESENTATION_MS", (long)PRESENTATION_MS, 121000}, {"EXIT_MS", (long)EXIT_MS, 10000},
    };
    for (const C &x : c) CHECK(x.have == x.want, "%s is %ld, specified %ld", x.name, x.have, x.want);
    info("%zu named constants at their specified defaults", sizeof c / sizeof c[0]);
}

// ====================================================================== 50: the minimum duty and the first count, swept
// what the pin does now, in timer counts: 0 = off and LOW
static int pin_counts(uint8_t pin)
{
    const fake::PinState &p = fake::pins[pin];
    return p.pwm ? (int)p.on_counts : (p.port ? DUTY_FULL : 0);
}

static void t50()
{
    sim.boot();
    sim.run_for(1.0);
    if (start_show() < 0) return;
    CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach Presentation");      // a lit UV and a lit fridge LED are allowed here
    if (sim.state != ST_PRES) return;

    // (a) every count asked of the only code that writes OCR4A and OCR4B
    for (uint8_t ch : {Hal::DIM_UV, Hal::DIM_FRIDGE}) {
        const uint8_t pin = ch == Hal::DIM_UV ? D_UV : D_FRIDGE;
        for (int n = 0; n <= DUTY_FULL + 2; n++) {
            // from off and from full: what was there before must not matter
            for (uint32_t before : {0u, (uint32_t)DUTY_FULL}) {
                Hal::DimmerSet(ch, before);
                Hal::DimmerSet(ch, (uint32_t)n);
                int want = n == 0 ? 0 : std::min(std::max(n, SPEC_DUTY_MIN), DUTY_FULL);
                CHECK(pin_counts(pin) == want, "D%d: %d counts asked for, %d given, expected %d", pin, n, pin_counts(pin), want);
                CHECK((int)Hal::DimmerOnCounts(ch) == want, "D%d: DimmerOnCounts() says %u after %d, expected %d", pin, Hal::DimmerOnCounts(ch), n, want);
            }
        }
        Hal::DimmerSet(ch, 0);
    }

    // (b) every millisecond of every fade, through the sketch's own fade shape and lights
    struct Fade { DimmedLight &L; uint8_t pin; const char *name; float rise, offAt, fall; };
    const Fade fades[] = {
        {UVLight, D_UV, "UV", UV_RAMP_S, UV_FADE_AFTER_RAMP_START_S, UV_FADE_S},
        {FridgeLight, D_FRIDGE, "fridge LED", FRIDGE_FADE_S, FRIDGE_ON_S, FRIDGE_FADE_S},
    };
    for (const Fade &f : fades) {
        const int first = spec_first(f.pin);
        auto at = [&](uint32_t ms) { f.L.SetBrightness(Envelope((float)ms / 1000.0f, 0.0f, f.rise, f.offAt, f.fall)); return pin_counts(f.pin); };
        std::set<int> seen;
        const uint32_t up = (uint32_t)(f.rise * 1000), down0 = (uint32_t)(f.offAt * 1000), down1 = down0 + (uint32_t)(f.fall * 1000);
        int last = at(0);
        CHECK(last == 0, "%s: %d counts at the very start of the fade up, expected off", f.name, last);
        for (uint32_t ms = 1; ms <= up; ms++) {
            int v = at(ms);
            seen.insert(v);
            if (ms == 1) CHECK(v == first, "%s: the fade up starts at %d counts, expected %d", f.name, v, first);
            CHECK(v >= first && v >= SPEC_DUTY_MIN, "%s: %d counts %u ms into the fade up, expected at least %d", f.name, v, ms, first);
            CHECK(v >= last, "%s: the fade up steps back from %d to %d counts at %u ms", f.name, last, v, ms);
            double line = first + (double)(DUTY_FULL - first) * ms / up;
            CHECK(std::fabs(v - line) <= 0.51, "%s: %d counts %u ms into the fade up, the straight line is at %.2f", f.name, v, ms, line);
            last = v;
        }
        CHECK(last == DUTY_FULL, "%s: %d counts at the end of the fade up, expected full", f.name, last);
        CHECK(at(down0) == DUTY_FULL, "%s: not full as the fade down begins", f.name);
        last = DUTY_FULL;
        for (uint32_t ms = down0 + 1; ms < down1; ms++) {
            int v = at(ms);
            seen.insert(v);
            CHECK(v >= first && v >= SPEC_DUTY_MIN, "%s: %d counts %u ms into the fade down, expected at least %d until its end", f.name, v, ms - down0, first);
            CHECK(v <= last, "%s: the fade down steps up from %d to %d counts at %u ms", f.name, last, v, ms - down0);
            last = v;
        }
        CHECK(last == first, "%s: the last step of the fade down is %d counts, expected %d", f.name, last, first);
        CHECK(at(down1) == 0 && at(down1 + 1) == 0 && at(down1 + 1000) == 0, "%s: not off at the end of the fade down (%d counts)", f.name, pin_counts(f.pin));
        CHECK((int)seen.size() == DUTY_FULL - first + 1, "%s: the fades used %zu different counts, expected all %d from %d to %d", f.name, seen.size(),
              DUTY_FULL - first + 1, first, DUTY_FULL);

        // (c) a million brightness values from 0 to 1, for the rounding
        last = 0;
        for (int k = 0; k <= 1000000; k++) {
            f.L.SetBrightness((float)k / 1.0e6f);
            int v = pin_counts(f.pin);
            if (v < last || (k > 0 && v < first) || (k == 0 && v != 0)) {
                fail("%s: brightness %.6f gives %d counts after %d", f.name, k / 1.0e6, v, last);
                break;
            }
            last = v;
        }
        for (float odd : {-1.0f, -1.0e-30f, 0.0f, NAN}) {
            f.L.SetBrightness(odd);
            CHECK(pin_counts(f.pin) == 0, "%s: brightness %g gives %d counts, expected off", f.name, odd, pin_counts(f.pin));
        }
        for (float tiny : {1.0e-45f, 1.0e-30f, 1.0e-9f}) {
            f.L.SetBrightness(tiny);
            CHECK(pin_counts(f.pin) == first, "%s: brightness %g gives %d counts, expected %d", f.name, tiny, pin_counts(f.pin), first);
        }
        f.L.SetBrightness(0.0f);
        info("%s: off -> %d -> %d counts over %u ms, then %d -> %d -> off over %u ms; every count from %d to %d used, never 1", f.name,
             first, DUTY_FULL, up, DUTY_FULL, first, down1 - down0, first, DUTY_FULL);
    }
}

// ====================================================================== 51: the fades as a real show makes them
// Every change of one light between two instants, as counts.
struct Step { uint64_t t_us; int v; };
static std::vector<Step> steps_of(uint8_t pin, uint64_t from_us, uint64_t to_us)
{
    std::vector<Step> out;
    for (const fake::PinEvent &e : fake::events) {
        if (e.pin != pin || e.t_us < from_us || e.t_us > to_us) continue;
        if (e.kind == fake::K_PWM) out.push_back({e.t_us, e.value});
        if (e.kind == fake::K_LEVEL) out.push_back({e.t_us, e.value ? DUTY_FULL : 0});
    }
    return out;
}

static void t51()
{
    sim.boot();
    sim.run_for(1.0);
    long i = start_show();
    if (i < 0) return;
    CHECK(sim.run_until_state(ST_IDLE, 200.0), "show did not finish");
    ShowSig s = show_sig((size_t)i);
    check_nominal_show(s, "whole show");
    if (!s.ok) return;

    // Times in ms, on the sketch's own clock: the state's start is the millisecond its first pass began in.
    struct L { uint8_t pin; const char *name; uint64_t ref; double on, full, fall, off; } lights[] = {
        {D_UV, "UV", s.t_pres, SPEC_UV_ON * 1e3, SPEC_UV_FULL * 1e3, SPEC_UV_FALL * 1e3, SPEC_UV_OFF * 1e3},
        // (a): the fade down is timed from the start of the Presentation, so it is given from there
        {D_FRIDGE, "fridge LED", FRIDGE_B ? s.t_pres : s.t_intro, FRIDGE_B ? 0.0 : 22000.0, FRIDGE_B ? 2000.0 : 24000.0,
         FRIDGE_B ? 30000.0 : (double)(s.t_pres / 1000 - s.t_intro / 1000), FRIDGE_B ? 32000.0 : (double)(s.t_pres / 1000 - s.t_intro / 1000) + 2000.0},
    };
    for (const L &l : lights) {
        const int first = spec_first(l.pin);
        const double ref = (double)(l.ref / 1000);
        std::vector<Step> st = steps_of(l.pin, l.ref, s.t_idle_end);
        // leading "off" entries (the state's own switch-off as it begins) are not part of the fade
        while (!st.empty() && st.front().v == 0) st.erase(st.begin());
        CHECK(!st.empty() && st.back().v == 0, "%s: never came on, or was never switched off", l.name);
        if (st.empty()) continue;
        int last = 0, peak = 0, low = DUTY_FULL, lowest_down = DUTY_FULL;
        bool down = false;
        double t_on = -1, t_full = -1, t_fall = -1, t_off = -1;
        for (const Step &e : st) {
            double t = e.t_us / 1e3 - ref;                       // ms after the state began
            if (t_on < 0) t_on = t;
            if (t_off >= 0) { fail("%s: changes again (%d counts) at %.1f ms, after its fade down", l.name, e.v, t); break; }
            if (e.v == 0) { t_off = t; continue; }
            CHECK(e.v >= first && e.v >= SPEC_DUTY_MIN, "%s: %d counts at %.1f ms, expected 0 or at least %d", l.name, e.v, t, first);
            if (!down && e.v < last) { down = true; t_fall = t; }
            if (!down) { CHECK(t < l.fall - 1, "%s: still rising at %.1f ms", l.name, t); }
            else       { CHECK(t >= l.fall - 1, "%s: the fade up steps back from %d to %d counts at %.1f ms", l.name, last, e.v, t);
                         CHECK(e.v <= last, "%s: the fade down steps up from %d to %d counts at %.1f ms", l.name, last, e.v, t);
                         lowest_down = std::min(lowest_down, e.v); }
            // on the straight line between its first count and full, to within one count (and the 1 ms clock)
            double p = down ? (l.off - t) / (l.off - l.fall) : (t - l.on) / (l.full - l.on);
            double line = first + (DUTY_FULL - first) * p, per_ms = (DUTY_FULL - first) / (l.full - l.on);
            CHECK(std::fabs(e.v - line) <= 0.51 + 2 * per_ms, "%s: %d counts at %.1f ms, the straight line is at %.1f", l.name, e.v, t, line);
            if (e.v == DUTY_FULL && t_full < 0) t_full = t;
            low  = std::min(low, e.v);
            peak = std::max(peak, e.v);
            last = e.v;
        }
        // The four times, unchanged from before the first-count rule: on as the fade begins (the first pass after the
        // state's entry, which sends the track command, about 11 ms), full and off at the specified ends. A count is
        // rounded to the nearest, so full and the first step down come up to half a count (UV 8 ms, fridge 2 ms) inside.
        const double half = 0.5 * (l.full - l.on) / (DUTY_FULL - first) + 1;
        CHECK(t_on > l.on && t_on <= l.on + 15, "%s: on at %.1f ms, expected %.0f to %.0f", l.name, t_on, l.on, l.on + 15);
        CHECK(t_full >= l.full - half - 1 && t_full <= l.full + 1, "%s: full at %.1f ms, expected %.0f", l.name, t_full, l.full);
        CHECK(t_fall >= l.fall && t_fall <= l.fall + 15, "%s: falls from %.1f ms, expected %.0f", l.name, t_fall, l.fall);
        CHECK(t_off >= l.off - 1 && t_off <= l.off + 2, "%s: off at %.1f ms, expected %.0f", l.name, t_off, l.off);
        CHECK(peak == DUTY_FULL && lowest_down == first, "%s: peak %d, last step before off %d; expected %d and %d", l.name, peak, lowest_down, DUTY_FULL, first);
        info("%s: on %.1f ms at %d counts, full %.1f, falls from %.1f, through %d counts to off at %.1f ms (%zu changes)", l.name, t_on, st.front().v, t_full,
             t_fall, lowest_down, t_off, st.size());
    }
}

// ====================================================================== 52: fades cut short by the staff
static void t52()
{
    sim.boot();
    for (uint8_t pin : {D_UV, D_FRIDGE}) CHECK(pin_counts(pin) == 0, "D%d gives %d counts after setup()", pin, pin_counts(pin));
    sim.run_for(1.0);

    // (a) a long press let go at many points of the UV's fade up and down: from the running value straight to off
    int lo = DUTY_FULL, hi = 0;
    for (double at : {0.05, 0.3, 1.0, 5.0, 85.0, 89.0, 89.9}) {
        if (start_show() < 0) return;
        uint64_t t_intro = sim.changes.back().t_us;
        sim.run_until(t_intro + SEC(40));
        // held 1.2 s; the release counts after 40 samples. The Presentation begins 52 s after the Introduction.
        press(D_STAFF, t_intro + SEC(52 + SPEC_UV_ON + at) - MS(1240), MS(1200), 0);
        CHECK(sim.run_until_state(ST_PRES, 60.0), "did not reach Presentation");
        CHECK(sim.run_until_state(ST_IDLE, SPEC_UV_ON + at + 1), "the long press did not return to Idle");
        const Change c = sim.changes.back();
        CHECK(c.from == ST_PRES && c.to == ST_IDLE, "test set-up: the long press was not let go in the Presentation");
        std::vector<Step> was = steps_of(D_UV, t_intro, c.t_us - 1), st = steps_of(D_UV, c.t_us, c.t_end_us), sf = steps_of(D_FRIDGE, c.t_us, c.t_end_us);
        int before = was.empty() ? 0 : was.back().v;
        CHECK(before >= SPEC_UV_FIRST && before < DUTY_FULL, "test set-up: %.2f s into the Presentation's UV the light is at %d counts", at, before);
        lo = std::min(lo, before);
        hi = std::max(hi, before);
        CHECK(st.size() == 1 && st[0].v == 0 && st[0].t_us == c.t_us, "reset with the UV at %d counts: %zu changes, the first to %d counts; expected one, straight to off",
              before, st.size(), st.empty() ? -1 : st[0].v);
        CHECK(sf.empty() || (sf.size() == 1 && sf[0].v == 0), "reset with the UV at %d counts: the fridge LED changed to %d counts", before, sf.empty() ? 0 : sf[0].v);
        CHECK(uv_duty() == 0 && fridge_duty() == 0, "after the reset: UV %d, fridge %d counts", uv_duty(), fridge_duty());
        sim.run_for(2.0);
    }
    info("reset at 7 points of the UV's fades (%d to %d counts): straight to off", lo, hi);

    if (FRIDGE_B) return;
    // (b) schedule (a): a skip in the middle of the fridge LED's fade up. The Presentation takes it down from
    //     where it was, through its first count, to off 2 s after it began.
    if (start_show() < 0) return;
    sim.run_until(sim.changes.back().t_us + SEC(22.2));
    tap(D_STAFF);
    CHECK(sim.run_until_state(ST_PRES, 5.0), "skip did not reach the Presentation");
    uint64_t tp = sim.changes.back().t_end_us;            // the skip's pass ends after the restart; the Presentation's clock starts there
    int from = fridge_at(tp);
    CHECK(from > SPEC_FRIDGE_FIRST && from < DUTY_FULL, "test set-up: the fridge LED was not part-way up (%d counts) at the skip", from);
    sim.run_for(4.0);
    std::vector<Step> st = steps_of(D_FRIDGE, tp, fake::now_us);
    CHECK(st.size() > 2 && st.back().v == 0 && st[st.size() - 2].v == SPEC_FRIDGE_FIRST, "skip part-way up: the fade down does not end %d counts -> off", SPEC_FRIDGE_FIRST);
    int last = from;
    for (const Step &e : st) {
        CHECK(e.v < last && e.v != 1, "skip part-way up: %d counts after %d", e.v, last);
        last = e.v;
    }
    if (!st.empty()) {
        double off = (st.back().t_us - tp) / 1e6;
        CHECK(off >= 1.98 && off <= 2.01, "skip part-way up: off %.3f s into the Presentation, expected 2.0", off);
        info("skip with the fridge LED part-way up (%d counts): down to %d, then off %.3f s into the Presentation", from, SPEC_FRIDGE_FIRST, off);
    }
}

// ====================================================================== registry
// Which builds a test runs in. run_tests.sh builds four: the default, and one for each other
// choice (fridge schedule b, volume by pause/step/resume, sound board in pins mode).
enum : unsigned { V_DEF = 1, V_FRIDGEB = 2, V_VOLB = 4, V_PINS = 8, V_ALL = 15 };
static unsigned this_variant()
{
    if (PINS_MODE) return V_PINS;
    if (VOLUME_WHILE_PLAYING == VOLUME_PAUSE_STEP_RESUME) return V_VOLB;
    if (FRIDGE_B) return V_FRIDGEB;
    return V_DEF;
}

struct TestDef {
    const char *name;
    const char *title;
    void (*fn)();
    unsigned variants;
};

// The part of a name before the first '_' is the test's short id (used in the mutant table).
// In the other builds the name gets the build's prefix: fridgeB.03_full_timeline.
static const TestDef g_tests[] = {
    {"01_boot_idle_one_hour",        "Boot goes to Idle and stays there for an hour; no track; UV and fridge LED 0", t01, V_DEF | V_PINS},
    {"02_press_with_bounce",         "Bouncy visitor press starts the show within 100 ms; track 0 once", t02, V_DEF},
    {"03_full_timeline",             "One show: state changes, one track per state, one reset back in Idle, UV and fridge schedules", t03, V_ALL},
    {"04_uv_safety",                 "UV is 0 outside Presentation at every instant; ramp, hold, fade as specified; off at once on skip / reset", t04, V_DEF | V_FRIDGEB},
    {"05_presses_during_show",       "Visitor presses during the show (incl. bursts of 50) change nothing", t05, V_DEF},
    {"06_button_held_down",          "Visitor button held for 30 minutes: exactly one show", t06, V_DEF},
    {"07_noise_glitches",            "1000 x 1 ms and 1000 x 5 ms glitches on D2 never start a show", t07, V_DEF},
    {"07b_noise_through_shows",      "Constant noise on D2 through 8 staff-started shows starts no extra show", t07b, V_DEF},
    {"07c_39_samples_are_nothing",   "39 samples at a new level are nothing, 40 are a press or a release (both buttons); glitches each side of a stall", t07c, V_DEF},
    {"08_staff_button",              "Staff button: long press to Idle from every state (UV 0 at once), short press skips / starts", t08, V_DEF | V_FRIDGEB | V_PINS},
    {"09_responsiveness",            "Idle loop at least 50 passes a second, no wait over 5 ms; the only long pass is the sound-board restart (under 2 s)", t09, V_DEF},
    {"09b_staff_skip_block_measured","MEASURED: how long staff skips block loop() (sound-board restart)", t09b, V_DEF | V_PINS},
    {"10_endurance_200_shows",       "200 shows back to back, all the same; visit counter +200 (also in the EEPROM)", t10, V_DEF},
    {"11_clock_wrap",                "Show that starts 30 s before the 49.7-day millis() wrap runs normally, and so does the next", t11, V_DEF | V_FRIDGEB},
    {"11b_press_across_wrap",        "Visitor press whose debounce spans the millis() wrap starts the show", t11b, V_DEF},
    {"11c_staff_hold_across_wrap",   "Staff long press held across the millis() wrap is still a long press", t11c, V_DEF},
    {"11d_idle_across_wrap",         "A show, then the millis() wrap while waiting in Idle, then another show: both normal", t11d, V_DEF},
    {"12_sound_lines_pull_low_only", "Sound-board lines: only pulled LOW (deliberate pulses of the right length) or let go; never HIGH", t12, V_ALL},
    {"13_button_light_ring3",        "Ring 3 is off through setup() and every sound-board restart, white in Idle, not white during the show", t13, V_DEF},
    {"13b-0ms_tap_as_light_comes_on",   "A 100 ms tap that begins the instant ring 3 turns white starts the show (power-on, after a show, after staff presses)", [] { t13b_at(0); }, V_DEF},
    {"13b-1ms_tap_as_light_comes_on",   "The same, tap begins 1 ms after ring 3 turns white", [] { t13b_at(MS(1)); }, V_DEF},
    {"13b-50ms_tap_as_light_comes_on",  "The same, tap begins 50 ms after ring 3 turns white", [] { t13b_at(MS(50)); }, V_DEF},
    {"13b-500ms_tap_as_light_comes_on", "The same, tap begins 500 ms after ring 3 turns white", [] { t13b_at(MS(500)); }, V_DEF},
    {"13b-sweep_tap_offsets",        "The same for 23 more offsets from 0 to 30 s after ring 3 turns white", t13b_sweep, V_DEF},
    {"13c_presses_in_the_dark",      "While ring 3 is not white no visitor press and no short staff press starts a show (setup, show, restart)", t13c, V_DEF},
    {"13d_held_as_light_comes_on",   "A press begun with ring 3 off and still held when it turns white starts no show; a new press does", t13d, V_DEF},
    {"13e_staff_tap_as_show_ends",   "A staff tap let go as ExitRoom times out: nothing if counted with ring 3 off, next show if counted with it white", t13e, V_DEF},
    {"14_pins_used",                 "Only the PINS.md pins are used, each as it should be; buttons read once per 1 ms tick; DIP read once", t14, V_DEF | V_PINS},
    {"15_buttons_down_at_power_on",  "Buttons already down at power-on start nothing", t15, V_DEF},
    {"16_visit_counter_eeprom",      "Visit count is loaded from the EEPROM at power-on and saved (next record) at each show", t16, V_DEF},
    {"18_led_brightness_and_current","LED brightness cap stays 80; LED current stays within 220 mA", t18, V_DEF},
    {"20_press_inside_blocked_pass", "A press made wholly inside one stuck loop() pass (light on) is seen when the pass returns; so is a staff tap inside a restart", t20, V_DEF},
    {"22_late_and_merged_ticks",     "Ticks made late by interrupts held off count as one sample each; merged ticks as one; staff hold lengths unchanged", t22, V_DEF},
    {"23_dimming_pwm_and_tick_registers", "Timer4 mode 14, clk/1, 25 kHz, 0 = pin LOW (no spike), 1 = steady HIGH; Timer2 CTC 1 kHz", t23, V_DEF | V_FRIDGEB},
    // slower loop() passes
    {"19-0.25ms_loop_buttons",       "loop() pass 0.25 ms: 400 ms press starts the show; staff 0.95 s short, 1.05 s long; show timeline holds", [] { t19_at(250); }, V_DEF},
    {"19-1ms_slow_loop_buttons",     "loop() pass 1 ms: the same", [] { t19_at(MS(1)); }, V_DEF},
    {"19-5ms_slow_loop_buttons",     "loop() pass 5 ms: the same", [] { t19_at(MS(5)); }, V_DEF},
    {"19-25ms_slow_loop_buttons",    "loop() pass 25 ms: the same", [] { t19_at(MS(25)); }, V_DEF},
    {"19-30ms_slow_loop_buttons",    "loop() pass 30 ms: the same", [] { t19_at(MS(30)); }, V_DEF},
    {"19-50ms_slow_loop_buttons",    "loop() pass 50 ms: the same", [] { t19_at(MS(50)); }, V_DEF},
    {"19-100ms_slow_loop_buttons",   "loop() pass 100 ms: the same", [] { t19_at(MS(100)); }, V_DEF},
    {"07-1ms_noise_glitches",        "loop() pass 1 ms: 1000 x 1 ms and 1000 x 5 ms glitches on D2 never start a show", [] { t07_at(MS(1)); }, V_DEF},
    {"07-5ms_noise_glitches",        "loop() pass 5 ms: the same", [] { t07_at(MS(5)); }, V_DEF},
    {"07-25ms_noise_glitches",       "loop() pass 25 ms: the same", [] { t07_at(MS(25)); }, V_DEF},
    {"07-30ms_noise_glitches",       "loop() pass 30 ms: the same", [] { t07_at(MS(30)); }, V_DEF},
    {"07-50ms_noise_glitches",       "loop() pass 50 ms: the same", [] { t07_at(MS(50)); }, V_DEF},
    {"07-100ms_noise_glitches",      "loop() pass 100 ms: the same", [] { t07_at(MS(100)); }, V_DEF},
    {"07b-1ms_noise_through_shows",  "loop() pass 1 ms: constant noise on D2 through 8 staff-started shows starts no extra show", [] { t07b_at(MS(1)); }, V_DEF},
    {"07b-5ms_noise_through_shows",  "loop() pass 5 ms: the same", [] { t07b_at(MS(5)); }, V_DEF},
    {"07b-25ms_noise_through_shows", "loop() pass 25 ms: the same", [] { t07b_at(MS(25)); }, V_DEF},
    {"07b-30ms_noise_through_shows", "loop() pass 30 ms: the same", [] { t07b_at(MS(30)); }, V_DEF},
    {"07b-50ms_noise_through_shows", "loop() pass 50 ms: the same", [] { t07b_at(MS(50)); }, V_DEF},
    {"07b-100ms_noise_through_shows","loop() pass 100 ms: the same", [] { t07b_at(MS(100)); }, V_DEF},
    {"07c-1ms_39_samples_are_nothing",   "loop() pass 1 ms: 39 samples at a new level are nothing, 40 are a press or a release (both buttons)", [] { t07c_at(MS(1)); }, V_DEF},
    {"07c-5ms_39_samples_are_nothing",   "loop() pass 5 ms: the same", [] { t07c_at(MS(5)); }, V_DEF},
    {"07c-25ms_39_samples_are_nothing",  "loop() pass 25 ms: the same", [] { t07c_at(MS(25)); }, V_DEF},
    {"07c-30ms_39_samples_are_nothing",  "loop() pass 30 ms: the same", [] { t07c_at(MS(30)); }, V_DEF},
    {"07c-50ms_39_samples_are_nothing",  "loop() pass 50 ms: the same", [] { t07c_at(MS(50)); }, V_DEF},
    {"07c-100ms_39_samples_are_nothing", "loop() pass 100 ms: the same", [] { t07c_at(MS(100)); }, V_DEF},
    // ---- B.6: sound board, volume, fridge LED, clock, EEPROM
    {"30_startup_order",             "Sound board start: UG LOW before the reset pulse, RST 10 ms, start-up awaited, volume set, then any track", t30, V_DEF | V_VOLB | V_PINS},
    {"31_volume_buttons_and_cap",    "VOL+ / VOL-: one step per tap, repeat when held, both held nothing; held 30 s stops at the cap, held down stops at the floor", t31, V_DEF | V_VOLB | V_PINS},
    {"32a_volume_blank_eeprom",      "Blank EEPROM: the default volume, set before the first track", [] { t32_at(0); }, V_DEF | V_PINS},
    {"32b_volume_stored_above_cap",  "Stored 200 (above the cap): the cap is used", [] { t32_at(1); }, V_DEF | V_PINS},
    {"32c_volume_stored_204",        "Stored 204 (the board's top): the cap is used", [] { t32_at(2); }, V_DEF},
    {"32d_volume_stored_odd",        "Stored 77 (odd): 76", [] { t32_at(3); }, V_DEF},
    {"32e_volume_bad_check",         "Volume record with a bad check byte: the default", [] { t32_at(4); }, V_DEF | V_PINS},
    {"32f_volume_bad_magic",         "Volume record with a bad magic byte: the default", [] { t32_at(5); }, V_DEF},
    {"32g_volume_restored",          "Stored 150: restored at power-up and set before the first track", [] { t32_at(6); }, V_DEF | V_PINS},
    {"33_volume_saved_after_3s",     "Volume saved only 3 s after the last change (one save for a burst or a hold); set again after every board restart", t33, V_DEF | V_PINS},
    {"34_volume_while_playing",      "VOL+ during a track: (a) step sent directly, (b) pause, step, resume; a board that ignores steps while playing", t34, V_DEF | V_VOLB},
    {"36a_silent_board",             "Sound board never answers: carries on, volume set blind, show runs, never above the cap", [] { t36_at(0); }, V_DEF},
    {"36b_garbled_answers",          "Every volume answer garbled: volume set blind, show runs, never above the cap", [] { t36_at(1); }, V_DEF},
    {"36c_every_other_answer_garbled","Every other volume answer garbled: the same", [] { t36_at(2); }, V_DEF},
    {"36d_answers_150ms_late",       "Answers come 150 ms late (after the 100 ms wait): the same", [] { t36_at(3); }, V_DEF},
    {"36e_lines_end_crlf",           "Board lines end CR LF: answers understood", [] { t36_at(4); }, V_DEF},
    {"36f_lines_end_lfcr",           "Board lines end LF CR: answers understood", [] { t36_at(5); }, V_DEF},
    {"36g_board_starts_at_0",        "Board starts at volume 0: set up to the saved level", [] { t36_at(6); }, V_DEF},
    {"36h_board_starts_at_100",      "Board starts at volume 100", [] { t36_at(7); }, V_DEF},
    {"36i_board_starts_at_203",      "Board starts at an odd 203: 99, never above", [] { t36_at(8); }, V_DEF},
    {"37_track_still_playing",       "A track still playing when the next state begins is stopped (q) before the next one (#N is ignored while playing)", t37, V_DEF},
    {"40_fridge_a_skip_and_reset",   "Fridge LED (a): last 30 s of the Introduction, out over the Presentation's first 2 s; skips and long presses", t40, V_DEF},
    {"41_fridge_b_skip_and_reset",   "Fridge LED (b): first 30 s of the Presentation, UV 30 s later, off by 120 s; skips and long presses", t41, V_FRIDGEB},
    {"42_thirty_days_uptime",        "A show after 30 days of uptime runs to the millisecond (no float seconds since power-on)", t42, V_DEF | V_FRIDGEB},
    {"44_dip_and_act_logged",        "DIP switches read once at power-up and logged; ACT (A0) read and logged", t44, V_DEF},
    {"45_eeprom_wear_and_power_cut", "Visit records spread the wear; a power cut mid-save leaves the old or the new value", t45, V_DEF},
    {"46_constants_defaults",        "The named constants have their specified defaults", t46, V_DEF},
    {"50_fade_sweep",                "Every count and every millisecond of every fade, both lights: never 1 count, starts and ends at the first count, never steps back", t50, V_DEF | V_FRIDGEB},
    {"51_fades_in_a_show",           "The fades of a real show: every change on the specified line, off at the end, start and end times unchanged", t51, V_DEF | V_FRIDGEB},
    {"52_fades_cut_short",           "Staff reset and skip in the middle of fades: off at once, or down through the first count to off; never 1 count", t52, V_DEF | V_FRIDGEB},
//NEWTESTS
};

static std::string full_name(const TestDef &t) { return std::string(VARIANT_PREFIX) + t.name; }

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "--list")) {
        for (const TestDef &t : g_tests)
            if (t.variants & this_variant()) printf("%s\n", full_name(t).c_str());
        return 0;
    }
    if (argc != 2) {
        fprintf(stderr, "usage: %s <test name> | --list\n", argv[0]);
        return 2;
    }
    for (const TestDef &t : g_tests) {
        if (!(t.variants & this_variant()) || full_name(t) != argv[1]) continue;
        alarm(900);                                  // a hung test is killed, which counts as a failure
        fake::trace = getenv("MM_TRACE") != nullptr;
        printf("--- %s: %s\n", argv[1], t.title);
        t.fn();
        // Rules that are checked in EVERY test, whatever else it is about.
        CHECK(fake::guard_violations == 0,
              "ALWAYS-ON RULE (PULL LOW ONLY): a sound-board line was driven HIGH or pulled up, %llu time(s); the first: %s",
              (ull)fake::guard_violations, fake::guard_first.c_str());
        CHECK(fake::sfx::cap_violations == 0,
              "ALWAYS-ON RULE (VOLUME CAP %d): %llu time(s); the first: %s", VOLUME_MAX, (ull)fake::sfx::cap_violations, fake::sfx::cap_first.c_str());
        CHECK(fake::sfx::track_before_volume == 0,
              "ALWAYS-ON RULE: %llu track(s) started before the volume was set after the sound board's start-up", (ull)fake::sfx::track_before_volume);
        CHECK(fake::callback_violations == 0,
              "ALWAYS-ON RULE: the tick ISR did something other than read pins, %llu time(s); the first: it %s",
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
        CHECK(mon.fridge_violations == 0,
              "ALWAYS-ON RULE: the fridge LED was on in Idle or ExitRoom at %llu recorded instants; first at %.3f s in %s with duty %d",
              (ull)mon.fridge_violations, mon.fridge_first_t_us / 1e6, st_name(mon.fridge_first_state), mon.fridge_first_duty);
        CHECK(mon.short_pulses == 0,
              "ALWAYS-ON RULE: a light's pulse was shorter than %d counts at %llu recorded instants; first at %.3f s on D%d with %d count(s)",
              SPEC_DUTY_MIN, (ull)mon.short_pulses, mon.short_first_t_us / 1e6, mon.short_first_pin, mon.short_first_counts);
        printf("%s %s  %s\n", g_failures ? "FAIL" : "PASS", argv[1], t.title);
        return g_failures ? 1 : 0;
    }
    fprintf(stderr, "no test named %s\n", argv[1]);
    return 2;
}
