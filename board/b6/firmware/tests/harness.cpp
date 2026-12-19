#include "harness.h"

// The real sketch headers: the harness reads the state straight from the
// sketch's own state machine object.
#include "StateMachine.hpp"
#include "VisitCounter.hpp"

#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>

extern StateMachine *stateMachine;   // defined in MagicMillipod.ino
void setup();
void loop();

// ------------------------------------------------------------------ state
const char *st_name(St s)
{
    switch (s) {
    case ST_BOOT:  return "Boot";
    case ST_IDLE:  return "Idle";
    case ST_INTRO: return "Introduction";
    case ST_PRES:  return "Presentation";
    case ST_EXIT:  return "ExitRoom";
    default:       return "Other";
    }
}

St current_state()
{
    if (!stateMachine) return ST_BOOT;
    State *s = stateMachine->currentState;
    if (s == &stateMachine->factory.idleState)         return ST_IDLE;
    if (s == &stateMachine->factory.introductionState) return ST_INTRO;
    if (s == &stateMachine->factory.presentationState) return ST_PRES;
    if (s == &stateMachine->factory.exitRoomState)     return ST_EXIT;
    return ST_OTHER;
}

uint32_t visit_count() { return VisitCount.GetCount(); }

// ------------------------------------------------------------------ checks
int g_failures = 0;

void fail(const char *fmt, ...)
{
    g_failures++;
    if (g_failures > 25) {
        if (g_failures == 26) printf("    ... more failed checks not shown\n");
        return;
    }
    va_list ap;
    va_start(ap, fmt);
    printf("    CHECK FAILED: ");
    vprintf(fmt, ap);
    printf("\n");
    va_end(ap);
}

void info(const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    printf("    ");
    vprintf(fmt, ap);
    printf("\n");
    va_end(ap);
}

// ------------------------------------------------------------------ monitor
Monitor mon;
void (*extra_observer)() = nullptr;

static int counts_on(uint8_t pin)
{
    const fake::PinState &p = fake::pins[pin];
    if (!p.ddr) return 0;
    if (p.pwm) return p.period_counts ? (int)((uint64_t)p.on_counts * DUTY_FULL / p.period_counts) : 0;
    return p.port ? DUTY_FULL : 0;
}
int uv_duty()     { return counts_on(D_UV); }
int fridge_duty() { return counts_on(D_FRIDGE); }

bool ring3_white()
{
    fake::Ring *r = fake::ring_on_pin(D_RING3);
    if (!r || r->n == 0) return false;
    for (uint8_t v : r->shown_raw)
        if (v != 255) return false;
    return true;
}

static uint64_t g_last_shows = UINT64_MAX;
static bool     g_light = false;

static void observe()
{
    mon.checks++;
    St s = current_state();
    int d = uv_duty();
    if (d > mon.uv_max_duty) mon.uv_max_duty = d;
    if (d != 0 && s != ST_PRES) {
        if (mon.uv_violations == 0) {
            mon.uv_first_t_us  = fake::now_us;
            mon.uv_first_state = s;
            mon.uv_first_duty  = d;
        }
        mon.uv_violations++;
    }
    int f = fridge_duty();
    if (f > mon.fridge_max_duty) mon.fridge_max_duty = f;
    if (f != 0 && (s == ST_IDLE || s == ST_EXIT || s == ST_BOOT)) {
        if (mon.fridge_violations == 0) {
            mon.fridge_first_t_us  = fake::now_us;
            mon.fridge_first_state = s;
            mon.fridge_first_duty  = f;
        }
        mon.fridge_violations++;
    }
    for (uint8_t pin : {D_UV, D_FRIDGE}) {
        const fake::PinState &p = fake::pins[pin];
        if (!p.pwm || p.on_counts >= (uint32_t)SPEC_DUTY_MIN) continue;
        if (mon.short_pulses == 0) {
            mon.short_first_t_us   = fake::now_us;
            mon.short_first_pin    = pin;
            mon.short_first_counts = (int)p.on_counts;
        }
        mon.short_pulses++;
    }
    uint64_t shows = 0;
    for (auto &r : fake::rings) shows += r.shows;
    if (shows != g_last_shows) {
        g_last_shows = shows;
        double mA = fake::led_current_mA();
        if (mA > mon.led_max_mA) mon.led_max_mA = mA;
        if (mA > mon.led_max_mA_by_state[s]) mon.led_max_mA_by_state[s] = mA;
    }
    bool white = ring3_white();
    if (white != g_light) {
        g_light = white;
        (white ? sim.light_on_t : sim.light_off_t).push_back(fake::now_us);
        if (white) sim._await_read = true;
        if (white && sim.on_light_on) sim.on_light_on(fake::now_us);
    }
    if (extra_observer) extra_observer();
}

static void on_read(uint8_t pin, int level)
{
    if (pin != D_VISITOR && pin != D_STAFF) return;
    std::vector<Sim::Read> &v = (pin == D_VISITOR) ? sim.visitor_reads : sim.staff_reads;
    if (v.size() >= 512) v.erase(v.begin(), v.begin() + 256);
    v.push_back(Sim::Read{fake::now_us, level});

    if (pin == D_VISITOR && sim._await_read) {
        sim._await_read = false;
        sim.light_to_read_us.push_back(fake::now_us - sim.light_on_t.back());
    }

    // the harness's own count of "40 reads in a row at the new level"
    Sim::PinModel &m = sim.model(pin);
    m.reads++;
    if (!level) m.low_reads++;
    if (!m.have) {                      // the first read (in setup()) is the level the button starts at
        m.have = true;
        m.level = m.cur_level = level;
        m.cur_len = 1;
        return;
    }
    if (level == m.cur_level) {
        m.cur_len++;
    } else {
        (m.cur_level ? m.last_high_run : m.last_low_run) = m.cur_len;
        m.cur_level = level;
        m.cur_len = 1;
    }
    if (!level && m.cur_len > m.max_low_run) m.max_low_run = m.cur_len;
    if (level == m.level) {
        m.run = 0;
    } else if (++m.run >= 40) {
        m.level = level;
        m.run = 0;
        m.accepts.push_back(Sim::Accept{fake::now_us, level});
    }
}

bool Sim::light_on_during(uint64_t a_us, uint64_t b_us) const
{
    // spans are [light_on_t[i], light_off_t[i]) ; the last one may still be open
    for (size_t i = 0; i < light_on_t.size(); i++) {
        uint64_t on  = light_on_t[i];
        uint64_t off = i < light_off_t.size() ? light_off_t[i] : UINT64_MAX;
        if (on <= b_us && a_us < off) return true;
    }
    return false;
}

// The last reads (up to 256), as runs of equal levels.
static std::string reads_text(const std::vector<Sim::Read> &all)
{
    if (all.empty()) return "no reads";
    size_t from = all.size() > 256 ? all.size() - 256 : 0;
    std::vector<std::pair<int, int>> runs;      // level, count
    for (size_t i = from; i < all.size(); i++) {
        if (runs.empty() || runs.back().first != all[i].level) runs.push_back({all[i].level, 0});
        runs.back().second++;
    }
    std::string out;
    char b[64];
    size_t first = runs.size() > 8 ? runs.size() - 8 : 0;
    for (size_t i = first; i < runs.size(); i++) {
        snprintf(b, sizeof b, "%s%s x%d", i == first ? "" : ", ", runs[i].first ? "HIGH" : "LOW", runs[i].second);
        out += b;
    }
    snprintf(b, sizeof b, " (last read at %.4f s)", all.back().t_us / 1e6);
    return out + b;
}

std::string Sim::visitor_reads_text() const { return reads_text(visitor_reads); }
std::string Sim::staff_reads_text() const   { return reads_text(staff_reads); }

// ------------------------------------------------------------------ simulation
Sim sim;

void Sim::boot()
{
    fake::observer  = observe;
    fake::read_hook = on_read;
    fake::sfx::cap  = VOLUME_MAX;
    fake::sfx::power_on();          // the sound board starts with the Mega, its lines let go
    setup();
    setup_end_us = fake::now_us;
    state = current_state();
    observe();
}

void Sim::reset_block_stats()
{
    max_block_us = 0;
    max_block_t_us = 0;
    max_steady_idle_block_us = 0;
    min_idle_passes_per_s = UINT64_MAX;
    idle_windows = 0;
    _idle_win_open = false;
}

void Sim::pass()
{
    uint64_t t0 = fake::now_us;
    St before = state;
    bool light = ring3_white();
    loop();
    uint64_t t1 = fake::now_us;
    St after = current_state();
    uint64_t block = t1 - t0;
    pass_before        = before;
    last_pass_start_us = t0;
    last_block_us      = block;
    if (after == ST_INTRO && before != ST_INTRO && !light) {
        if (shows_started_light_off == 0) first_dark_start_us = t0;
        shows_started_light_off++;
    }

    if (after != before) {
        changes.push_back(Change{t0, t1, before, after});
        state = after;
    }
    if (block > max_block_us) {
        max_block_us   = block;
        max_block_t_us = t0;
        max_block_from = before;
        max_block_to   = after;
    }
    passes++;

    // the sound board's lines must be at rest whenever loop() returns
    for (uint8_t pin : {D_SFX_RST, D_SFX_VOLUP, D_SFX_VOLDN, D_SFX_T0, D_SFX_T1, D_SFX_T2})
        if (fake::line_low(pin)) sound_line_low_at_pass_end++;
    if (fake::line_low(D_SFX_UG) != (PINS_MODE ? 0 : 1)) sound_line_low_at_pass_end++;

    observe();
    if (on_pass) on_pass();

    fake::advance(step_us);

    if (before == ST_IDLE && after == ST_IDLE) {
        if (block > max_steady_idle_block_us) max_steady_idle_block_us = block;
        if (!_idle_win_open) {
            _idle_win_open  = true;
            _idle_win_start = t0;
            _idle_win_count = 0;
        }
        _idle_win_count++;
        if (fake::now_us - _idle_win_start >= 1000000ull) {
            if (_idle_win_count < min_idle_passes_per_s) min_idle_passes_per_s = _idle_win_count;
            idle_windows++;
            _idle_win_start = fake::now_us;
            _idle_win_count = 0;
        }
    } else {
        _idle_win_open = false;
    }
}

void Sim::run_until(uint64_t t_us) { while (fake::now_us < t_us) pass(); }
void Sim::run_for(double seconds)  { run_until(fake::now_us + SEC(seconds)); }

bool Sim::run_until_state(St s, double timeout_s)
{
    uint64_t end = fake::now_us + SEC(timeout_s);
    while (state != s && fake::now_us < end) pass();
    return state == s;
}

// ------------------------------------------------------------------ inputs
static uint32_t g_rng = 20261216u;
static uint32_t rnd()
{
    g_rng = g_rng * 1664525u + 1013904223u;
    return g_rng >> 8;
}

static void bounce_edge(uint8_t pin, uint64_t t_us, uint64_t bounce_us, int final_level)
{
    int level = final_level;
    fake::schedule(pin, t_us, level);          // first contact
    uint64_t t = t_us;
    while (bounce_us) {
        t += 100 + rnd() % 600;                // chatter every 0.1 to 0.7 ms
        if (t >= t_us + bounce_us) break;
        level = !level;
        fake::schedule(pin, t, level);
    }
    fake::schedule(pin, t_us + bounce_us, final_level);
}

uint64_t press(uint8_t pin, uint64_t t_us, uint64_t hold_us, uint64_t bounce_us)
{
    bounce_edge(pin, t_us, bounce_us, 0);
    bounce_edge(pin, t_us + hold_us, bounce_us, 1);
    return t_us + hold_us + bounce_us;
}

void glitch(uint8_t pin, uint64_t t_us, uint64_t low_us)
{
    fake::schedule(pin, t_us, 0);
    fake::schedule(pin, t_us + low_us, 1);
}

std::pair<uint64_t, uint64_t> level_for_samples(uint8_t pin, uint64_t t_us, int n, int level)
{
    if (!fake::tick.active || fake::tick.period_cyc != 16000) {
        fail("test set-up: level_for_samples() needs the sketch's 1 ms tick to be running");
        return {t_us, t_us};
    }
    uint64_t g = (fake::tick.due_cyc + 15) / 16;             // the next tick
    if (t_us > g) g += ((t_us - g + 999) / 1000) * 1000;     // first tick at or after t_us
    uint64_t a = g + 500, b = a + (uint64_t)n * 1000;        // ticks g+1 ms ... g+n ms fall inside
    fake::schedule(pin, a, level);
    fake::schedule(pin, b, !level);
    return {a, b};
}

// ------------------------------------------------------------------ record
std::vector<Low> lows(uint8_t pin, uint64_t from_us, uint64_t to_us)
{
    std::vector<Low> out;
    bool in_low = false;
    Low cur{0, 0, fake::C_PINMODE, false};
    for (const fake::PinEvent &e : fake::events) {
        if (e.pin != pin) continue;
        bool goes_low = (e.kind == fake::K_LEVEL && e.value == 0);
        bool ends_low = (e.kind == fake::K_LEVEL && e.value == 1) || e.kind == fake::K_PWM ||
                        (e.kind == fake::K_MODE && e.value != OUTPUT);
        if (!in_low && goes_low) {
            in_low = true;
            cur = Low{e.t_us, e.t_us, e.cause, false};
        } else if (in_low && ends_low) {
            in_low = false;
            cur.end = e.t_us;
            if (cur.start >= from_us && cur.start < to_us) out.push_back(cur);
        }
        if (e.t_us >= to_us && !in_low) break;
    }
    if (in_low) {
        cur.end  = fake::now_us;
        cur.open = true;
        if (cur.start >= from_us && cur.start < to_us) out.push_back(cur);
    }
    return out;
}

std::vector<Low> pulses(uint8_t pin, uint64_t from_us, uint64_t to_us)
{
    std::vector<Low> out;
    for (const Low &l : lows(pin, from_us, to_us))
        if (l.dur() > 0 || l.open) out.push_back(l);
    return out;
}

long last_change_to(St s)
{
    for (long i = (long)sim.changes.size() - 1; i >= 0; i--)
        if (sim.changes[i].to == s) return i;
    return -1;
}

int count_changes_to(St s, size_t from_index)
{
    int n = 0;
    for (size_t i = from_index; i < sim.changes.size(); i++)
        if (sim.changes[i].to == s) n++;
    return n;
}

// The light on `pin` from ref_us to end_us: an envelope that should rise from
// spec_on to spec_full (seconds after ref_us), hold, fall from spec_fall to spec_off.
// It jumps from off to the light's first count, rises in a straight line from there to
// full, falls in a straight line back to that count, and then goes off.
LightSig light_sig(uint8_t pin, uint64_t ref_us, uint64_t end_us, double spec_on, double spec_full, double spec_fall, double spec_off)
{
    LightSig g;
    int last = 0;
    const double x0 = (double)spec_first(pin) / DUTY_FULL;
    // how far the light is from the line at progress p (0 = the dark end of the ramp, 1 = full);
    // off is right only at the dark end itself
    auto err = [&](int v, double p) { return v == 0 ? std::fabs(p) : std::fabs((double)v / DUTY_FULL - (x0 + (1.0 - x0) * p)); };
    for (const fake::PinEvent &e : fake::events) {
        if (e.pin != pin) continue;
        int v;
        if (e.kind == fake::K_PWM)        v = fake::pins[pin].period_counts ? (int)((uint64_t)e.value * DUTY_FULL / fake::pins[pin].period_counts) : 0;
        else if (e.kind == fake::K_LEVEL) v = e.value ? DUTY_FULL : 0;
        else continue;
        if (e.t_us < ref_us) { last = v; continue; }
        if (e.t_us > end_us) break;
        int64_t rel = (int64_t)(e.t_us - ref_us);
        double  sec = rel / 1e6;
        if (v > g.max) g.max = v;
        if (g.first_on < 0 && v > 0) g.first_on = rel;
        if (g.full < 0) {
            if (v < last) g.monotone = false;
            if (v >= DUTY_FULL) g.full = rel;
            else if (sec >= spec_on && sec <= spec_full)
                g.worst_err = std::max(g.worst_err, err(v, (sec - spec_on) / (spec_full - spec_on)));
        } else {
            if (v > last) g.monotone = false;
            if (g.fall < 0 && v < DUTY_FULL) g.fall = rel;
            if (g.off < 0 && v == 0) g.off = rel;
            if (sec >= spec_fall && sec <= spec_off)
                g.worst_err = std::max(g.worst_err, err(v, 1.0 - (sec - spec_fall) / (spec_off - spec_fall)));
        }
        last = v;
    }
    return g;
}

ShowSig show_sig(size_t i)
{
    ShowSig s;
    const std::vector<Change> &c = sim.changes;
    if (i + 3 >= c.size()) {
        s.why = "fewer than four state changes recorded for this show";
        return s;
    }
    if (c[i].to != ST_INTRO || c[i + 1].from != ST_INTRO || c[i + 1].to != ST_PRES ||
        c[i + 2].from != ST_PRES || c[i + 2].to != ST_EXIT ||
        c[i + 3].from != ST_EXIT || c[i + 3].to != ST_IDLE) {
        char b[200];
        snprintf(b, sizeof b, "state order was %s>%s, %s>%s, %s>%s, %s>%s",
                 st_name(c[i].from), st_name(c[i].to), st_name(c[i + 1].from), st_name(c[i + 1].to),
                 st_name(c[i + 2].from), st_name(c[i + 2].to), st_name(c[i + 3].from), st_name(c[i + 3].to));
        s.why = b;
        return s;
    }
    s.ok = true;
    s.t_intro    = c[i].t_us;
    s.t_pres     = c[i + 1].t_us;
    s.t_exit     = c[i + 2].t_us;
    s.t_idle     = c[i + 3].t_us;
    s.t_idle_end = c[i + 3].t_end_us;

    for (const fake::sfx::Event &e : fake::sfx::log) {
        if (e.t_us < s.t_intro) continue;
        if (e.t_us > s.t_idle_end) break;
        if (e.type == fake::sfx::EV_RESET) s.sound.push_back(SoundEv{0, -1, (int64_t)(e.t_us - s.t_intro), 0});
        if (e.type == fake::sfx::EV_TRACK) s.sound.push_back(SoundEv{1, e.a, (int64_t)(e.t_us - s.t_intro), e.b});
    }
    s.uv = light_sig(D_UV, s.t_pres, c[i + 2].t_end_us, SPEC_UV_ON, SPEC_UV_FULL, SPEC_UV_FALL, SPEC_UV_OFF);
    if (FRIDGE_B) s.fridge = light_sig(D_FRIDGE, s.t_pres, c[i + 2].t_end_us, 0.0, 2.0, 30.0, 32.0);
    else          s.fridge = light_sig(D_FRIDGE, s.t_intro, c[i + 2].t_end_us, 22.0, 24.0,
                                       s.d_intro(), s.d_intro() + 2.0);
    return s;
}

const char *sound_ev_name(const SoundEv &e)
{
    if (e.kind == 0) return "reset";
    static const char *names[] = {"track 0", "track 1", "track 2"};
    return (e.track >= 0 && e.track <= 2) ? names[e.track] : "track ?";
}

void check_nominal_show(const ShowSig &s, const char *label)
{
    CHECK(s.ok, "%s: not a complete show: %s", label, s.why.c_str());
    if (!s.ok) return;

    // The sketch keeps time in whole milliseconds (millis()), the record in
    // microseconds, so a time measured here can read up to 1 ms short.
    const double res = CLOCK_RES_US / 1e6;
    // one state-machine check step (250 ms) plus one loop() pass of slack
    const double slack = 0.25 + (sim.step_us + 1000) / 1e6;
    CHECK(s.d_intro() >= 52.0 - res && s.d_intro() <= 52.0 + slack, "%s: Introduction lasted %.4f s, expected 52.000 to %.3f", label, s.d_intro(), 52.0 + slack);
    CHECK(s.d_pres() >= 121.0 - res && s.d_pres() <= 121.0 + slack, "%s: Presentation lasted %.4f s, expected 121.000 to %.3f", label, s.d_pres(), 121.0 + slack);
    CHECK(s.d_exit() >= 10.0 - res && s.d_exit() <= 10.0 + slack, "%s: ExitRoom lasted %.4f s, expected 10.000 to %.3f", label, s.d_exit(), 10.0 + slack);

    // sound: exactly four events, in this order: the three tracks, and the reset on return to Idle
    struct Want { int kind; int track; uint64_t after; } want[4] = {
        {1, 0,  s.t_intro},   // Introduction track
        {1, 1,  s.t_pres},    // Presentation track
        {1, 2,  s.t_exit},    // ExitRoom track
        {0, -1, s.t_idle},    // sound board reset on return to Idle
    };
    CHECK(s.sound.size() == 4, "%s: %zu sound events (resets and track starts) during the show, expected exactly 4", label, s.sound.size());
    for (size_t k = 0; k < s.sound.size(); k++) {
        const SoundEv &p = s.sound[k];
        if (k >= 4) {
            fail("%s: extra sound event: %s at %.3f s after the start", label, sound_ev_name(p), p.rel_us / 1e6);
            continue;
        }
        int64_t after = (int64_t)(s.t_intro + p.rel_us) - (int64_t)want[k].after;
        CHECK(p.kind == want[k].kind && p.track == want[k].track, "%s: sound event %zu is %s, expected %s (at %.3f s)", label, k + 1,
              sound_ev_name(p), sound_ev_name(SoundEv{want[k].kind, want[k].track, 0, 0}), p.rel_us / 1e6);
        CHECK(after >= 0 && after <= (int64_t)MS(60), "%s: %s starts %.1f ms after its state began, expected 0 to 60 ms", label, sound_ev_name(p), after / 1e3);
        if (p.kind == 1)
            CHECK(p.level <= VOLUME_MAX, "%s: %s started at volume %d, above the cap %d", label, sound_ev_name(p), p.level, VOLUME_MAX);
    }

    // The sketch changes a light once per loop() pass, so each of these times
    // can only be met to within one pass. The pass time is therefore added to
    // the allowed error (0.25 ms in most tests, up to 100 ms in the slow-loop tests).
    const int64_t pass = (int64_t)sim.step_us + 1000;
    // In pins mode each state's track starts with a 125 ms trigger pulse in the state's first pass,
    // so a light that changes with the state change is late by that much.
    const int64_t enter = PINS_MODE ? (int64_t)MS(SFX_PINS_TRIGGER_MS + 15) : 0;
    auto light = [&](const LightSig &g, const char *name, double on, double full, double fall, double off) {
        const double ramp_rate = 1.0 / (full - on);                 // share of full per second
        CHECK(g.max == DUTY_FULL, "%s: %s peak %d of %d counts, expected full", label, name, g.max, DUTY_FULL);
        CHECK(g.first_on >= (int64_t)SEC(on) && g.first_on <= (int64_t)SEC(on + 0.5) + pass,
              "%s: %s first on at %.3f s, expected %.2f to %.2f s", label, name, g.first_on / 1e6, on, on + 0.5);
        CHECK(g.full >= (int64_t)SEC(full - 0.05) && g.full <= (int64_t)SEC(full + 0.05) + pass,
              "%s: %s full at %.3f s, expected %.2f +/- 0.05 (plus one pass)", label, name, g.full / 1e6, full);
        CHECK(g.fall >= (int64_t)SEC(fall) - (int64_t)CLOCK_RES_US && g.fall <= (int64_t)SEC(fall + 0.05) + pass + enter,
              "%s: %s started to fall at %.4f s, expected %.2f to %.2f (plus one pass)", label, name, g.fall / 1e6, fall, fall + 0.05);
        CHECK(g.off >= (int64_t)SEC(off - 0.05) - pass && g.off <= (int64_t)SEC(off + 0.05) + pass,
              "%s: %s off at %.3f s, expected %.2f +/- 0.05 (plus or minus one pass)", label, name, g.off / 1e6, off);
        CHECK(g.monotone, "%s: %s did not rise then fall cleanly", label, name);
        const double tol = 3.0 / 255.0 + ramp_rate * (pass / 1e6);
        CHECK(g.worst_err <= tol, "%s: %s ramps are up to %.4f of full off a straight line, allowed %.4f", label, name, g.worst_err, tol);
    };
    light(s.uv, "UV", SPEC_UV_ON, SPEC_UV_FULL, SPEC_UV_FALL, SPEC_UV_OFF);
    if (FRIDGE_B) light(s.fridge, "fridge LED (from the start of the Presentation)", 0.0, 2.0, 30.0, 32.0);
    else          light(s.fridge, "fridge LED (from the start of the Introduction)", 22.0, 24.0, s.d_intro(), s.d_intro() + 2.0);
}

void check_same_show(const ShowSig &a, const ShowSig &b, uint64_t tol_us, const char *label)
{
    CHECK(a.ok && b.ok, "%s: one of the two shows is not complete (%s / %s)", label, a.why.c_str(), b.why.c_str());
    if (!a.ok || !b.ok) return;
    auto near = [&](int64_t x, int64_t y) { return (uint64_t)std::llabs(x - y) <= tol_us; };
    CHECK(near(a.t_pres - a.t_intro, b.t_pres - b.t_intro), "%s: Introduction %.3f s against %.3f s", label, b.d_intro(), a.d_intro());
    CHECK(near(a.t_exit - a.t_pres, b.t_exit - b.t_pres), "%s: Presentation %.3f s against %.3f s", label, b.d_pres(), a.d_pres());
    CHECK(near(a.t_idle - a.t_exit, b.t_idle - b.t_exit), "%s: ExitRoom %.3f s against %.3f s", label, b.d_exit(), a.d_exit());
    CHECK(a.sound.size() == b.sound.size(), "%s: %zu sound events against %zu", label, b.sound.size(), a.sound.size());
    for (size_t k = 0; k < a.sound.size() && k < b.sound.size(); k++) {
        CHECK(a.sound[k].kind == b.sound[k].kind && a.sound[k].track == b.sound[k].track, "%s: sound event %zu is %s against %s", label, k + 1,
              sound_ev_name(b.sound[k]), sound_ev_name(a.sound[k]));
        CHECK(near(a.sound[k].rel_us, b.sound[k].rel_us), "%s: sound event %zu at %.3f s against %.3f s", label, k + 1, b.sound[k].rel_us / 1e6, a.sound[k].rel_us / 1e6);
        CHECK(a.sound[k].level == b.sound[k].level, "%s: sound event %zu at volume %d against %d", label, k + 1, b.sound[k].level, a.sound[k].level);
    }
    const uint64_t uv_tol = tol_us + MS(20);
    auto uv_near = [&](int64_t x, int64_t y) { return (uint64_t)std::llabs(x - y) <= uv_tol; };
    auto same_light = [&](const LightSig &x, const LightSig &y, const char *name) {
        CHECK(x.max == y.max, "%s: %s peak %d against %d", label, name, y.max, x.max);
        CHECK(uv_near(x.first_on, y.first_on) && uv_near(x.full, y.full) && uv_near(x.fall, y.fall) && uv_near(x.off, y.off),
              "%s: %s times (on/full/fall/off) %.3f/%.3f/%.3f/%.3f s against %.3f/%.3f/%.3f/%.3f s", label, name,
              y.first_on / 1e6, y.full / 1e6, y.fall / 1e6, y.off / 1e6, x.first_on / 1e6, x.full / 1e6, x.fall / 1e6, x.off / 1e6);
    };
    same_light(a.uv, b.uv, "UV");
    same_light(a.fridge, b.fridge, "fridge LED");
}

uint64_t tap_len() { return MS(150); }

long start_show(uint8_t pin)
{
    uint64_t t0 = fake::now_us + MS(20);
    press(pin, t0, tap_len());
    bool ok = sim.run_until_state(ST_INTRO, 1.5);
    CHECK(ok, "a %.0f ms press on D%d at %.3f s did not start the show (state is %s)", tap_len() / 1e3, pin, t0 / 1e6, st_name(sim.state));
    return ok ? last_change_to(ST_INTRO) : -1;
}

int sfx_tracks(int track, uint64_t from_us, uint64_t to_us)
{
    int n = 0;
    for (const fake::sfx::Event &e : fake::sfx::log)
        if (e.type == fake::sfx::EV_TRACK && (track < 0 || e.a == track) && e.t_us >= from_us && e.t_us < to_us) n++;
    return n;
}

int sfx_resets(uint64_t from_us, uint64_t to_us) { return fake::sfx::count(fake::sfx::EV_RESET, from_us, to_us); }
