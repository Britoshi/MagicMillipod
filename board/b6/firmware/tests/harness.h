// Test harness: runs the sketch's setup() and loop() on the fake clock,
// scripts the buttons, and offers helpers to read back what happened.
#pragma once
#include "Arduino.h"
#include "FakeHost.h"

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

// Mega pin numbers, from b6/design/PINS.md (written out here, not taken from the sketch)
const uint8_t D_VISITOR   = 2;    // visitor button
const uint8_t D_STAFF     = 3;    // staff button
const uint8_t D_UV        = 6;    // UV dimming (Timer4 A)
const uint8_t D_FRIDGE    = 7;    // fridge LED dimming (Timer4 B)
const uint8_t D_RING1     = 22;
const uint8_t D_RING2     = 23;
const uint8_t D_RING3     = 24;   // light by the button
const uint8_t D_VOLUP     = 25;   // staff VOL+
const uint8_t D_VOLDN     = 26;   // staff VOL-
const uint8_t D_SFX_RST   = 27;   // sound board: reset
const uint8_t D_SFX_UG    = 28;   //              UG (LOW at reset = serial mode)
const uint8_t D_SFX_VOLUP = 29;   //              Vol+ pin
const uint8_t D_SFX_VOLDN = 30;   //              Vol- pin
const uint8_t D_SFX_T0    = 31;   //              trigger 0
const uint8_t D_SFX_T1    = 32;   //              trigger 1
const uint8_t D_SFX_T2    = 33;   //              trigger 2
const uint8_t D_DIP1      = 35;   // DIP switches 35..38
const uint8_t D_ACT       = 54;   // A0: the sound board's ACT

// The build being tested (run_tests.sh builds four)
#include "Config.hpp"
#if SOUND_MODE == SOUND_PINS
#define VARIANT_PREFIX "pins."
#elif VOLUME_WHILE_PLAYING == VOLUME_PAUSE_STEP_RESUME
#define VARIANT_PREFIX "volB."
#elif FRIDGE_SCHEDULE == FRIDGE_FIRST_30S_OF_PRESENTATION
#define VARIANT_PREFIX "fridgeB."
#else
#define VARIANT_PREFIX ""
#endif
const bool PINS_MODE = SOUND_MODE == SOUND_PINS;
const bool FRIDGE_B  = FRIDGE_SCHEDULE == FRIDGE_FIRST_30S_OF_PRESENTATION;

// The specified light schedule, in seconds (written out here, not taken from the sketch's constants).
// UV, from the start of the Presentation: first on, full, starts to fall, off.
const double SPEC_UV_ON   = FRIDGE_B ? 30.0 : 0.0;
const double SPEC_UV_FULL = FRIDGE_B ? 40.0 : 10.0;
const double SPEC_UV_FALL = FRIDGE_B ? 110.0 : 80.0;
const double SPEC_UV_OFF  = FRIDGE_B ? 120.0 : 90.0;
// a time in the Presentation at which the UV is at full
const double PRES_UV_FULL_S = FRIDGE_B ? 60.0 : 30.0;

// Dimming duty as timer counts: full = one whole period.
const int DUTY_FULL = (int)DIM_PWM_TOP + 1;
// The specified counts (written out here, not taken from the sketch's constants): the shortest pulse either
// light may get, and the count at which each light's fade begins and ends (b6/design/decisions.md 6.1).
const int SPEC_DUTY_MIN     = 2;
const int SPEC_UV_FIRST     = 13;
const int SPEC_FRIDGE_FIRST = 2;
inline int spec_first(uint8_t pin) { return pin == D_UV ? SPEC_UV_FIRST : SPEC_FRIDGE_FIRST; }

// The sketch reads time with millis(), so it sees whole milliseconds.
const uint64_t CLOCK_RES_US = 1000;

#define SEC(x) ((uint64_t)((x) * 1000000.0))
#define MS(x)  ((uint64_t)((x) * 1000.0))

enum St { ST_BOOT, ST_IDLE, ST_INTRO, ST_PRES, ST_EXIT, ST_OTHER, ST_COUNT };
const char *st_name(St s);
St current_state();          // read from stateMachine->currentState
uint32_t visit_count();      // VisitCount.GetCount()

// ---------------------------------------------------------------- checks
extern int g_failures;
void fail(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
void info(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
#define CHECK(cond, ...) do { if (!(cond)) fail(__VA_ARGS__); } while (0)

// ---------------------------------------------------------------- always-on monitor
// Updated after every pin call, every ring show(), before every delay, and
// after every loop() pass.
struct Monitor {
    uint64_t checks = 0;
    // UV rule: duty must be 0 whenever the state is not Presentation
    uint64_t uv_violations = 0;
    uint64_t uv_first_t_us = 0;
    St       uv_first_state = ST_BOOT;
    int      uv_first_duty = 0;
    int      uv_max_duty = 0;
    // fridge rule: duty must be 0 in Idle, ExitRoom (and during start-up)
    uint64_t fridge_violations = 0;
    uint64_t fridge_first_t_us = 0;
    St       fridge_first_state = ST_BOOT;
    int      fridge_first_duty = 0;
    int      fridge_max_duty = 0;
    // minimum-duty rule: while the timer drives D6 or D7, a pulse is never shorter than SPEC_DUTY_MIN counts
    uint64_t short_pulses = 0;
    uint64_t short_first_t_us = 0;
    int      short_first_pin = 0, short_first_counts = 0;
    // LEDs
    double   led_max_mA = 0;
    double   led_max_mA_by_state[ST_COUNT] = {0};
};
extern Monitor mon;
int uv_duty();                      // counts on per period now (0..DUTY_FULL); a plain HIGH counts as DUTY_FULL
int fridge_duty();                  // the same for the fridge LED
extern void (*extra_observer)();    // optional per-test hook, called with the monitor
bool ring3_white();                 // the "press me" light: all pixels of ring 3 are showing (255,255,255)

// ---------------------------------------------------------------- simulation
struct Change {
    uint64_t t_us;       // start of the loop() pass in which the state changed
    uint64_t t_end_us;   // end of that pass
    St from, to;
};

struct Sim {
    uint64_t step_us = 250;   // fake time one loop() pass costs on top of what the sketch itself waits
    uint64_t setup_end_us = 0;
    St state = ST_BOOT;
    std::vector<Change> changes;
    uint64_t passes = 0;

    // how long single loop() passes blocked
    uint64_t max_block_us = 0, max_block_t_us = 0;
    St max_block_from = ST_BOOT, max_block_to = ST_BOOT;
    uint64_t max_steady_idle_block_us = 0;   // passes that start and end in Idle

    // loop() passes per second while waiting in Idle (whole 1 s windows)
    uint64_t min_idle_passes_per_s = UINT64_MAX, idle_windows = 0;

    // sound-board lines not at rest at the end of a pass: T0..T2, Vol+/-, RST let go;
    // UG pulled low in serial mode, let go in pins mode (must never happen)
    uint64_t sound_line_low_at_pass_end = 0;

    void (*on_pass)() = nullptr;

    // the last loop() pass
    St       pass_before = ST_BOOT;     // state when it started
    uint64_t last_pass_start_us = 0;    // when it started (= when it read the buttons)
    uint64_t last_block_us = 0;         // how long loop() took

    // The white "press me" light (ring 3), watched at every pin call, show() and wait.
    std::vector<uint64_t> light_on_t, light_off_t;      // every instant it came on / went off
    void (*on_light_on)(uint64_t t_us) = nullptr;       // called at the instant it comes on
    bool light_on_during(uint64_t a_us, uint64_t b_us) const;   // on at any moment in [a, b]?
    // ALWAYS-ON RULE, checked in every test: the light was on at the start of
    // every pass that started a show (changed the state to Introduction).
    uint64_t shows_started_light_off = 0, first_dark_start_us = 0;

    // the last reads of each button (the sketch's timer reads them every millisecond)
    struct Read { uint64_t t_us; int level; };
    std::vector<Read> visitor_reads, staff_reads;       // newest last, at most 256 each
    std::string visitor_reads_text() const;             // e.g. "HIGH x3, LOW x40 (last read at 6.5071 s)"
    std::string staff_reads_text() const;

    // The harness's OWN count of the debounce rule, kept from the reads the
    // sketch makes: the state changes at the 40th read in a row at the new
    // level. It shares no code with the sketch. Tests use it to know how many
    // samples a pulse really got, and when a change was due.
    struct Accept { uint64_t t_us; int level; };        // level 0 = button down
    struct PinModel {
        bool     have = false;
        int      level = 1;                             // debounced level by this count
        int      run = 0;                               // reads in a row that differ from it
        uint64_t reads = 0, low_reads = 0;
        int      cur_level = 1, cur_len = 0;            // the run of equal reads going on now
        int      last_low_run = 0, last_high_run = 0;   // length of the last finished run of each level
        int      max_low_run = 0;                       // longest finished or current run of LOW reads
        std::vector<Accept> accepts;
    };
    PinModel visitor_model, staff_model;
    PinModel &model(uint8_t pin) { return pin == D_VISITOR ? visitor_model : staff_model; }

    // For each time the light came on: how long until D2 was next read.
    std::vector<uint64_t> light_to_read_us;
    bool _await_read = false;

    void boot();                       // runs setup()
    void pass();                       // one loop() pass
    void run_until(uint64_t t_us);
    void run_for(double seconds);
    bool run_until_state(St s, double timeout_s);
    void reset_block_stats();

private:
    bool _idle_win_open = false;
    uint64_t _idle_win_start = 0, _idle_win_count = 0;
};
extern Sim sim;

// ---------------------------------------------------------------- scripted inputs
// A press with contact bounce on both edges. t_us is the first contact.
// The line is solid LOW from t_us+bounce_us until t_us+hold_us, then bounces
// for bounce_us and is solid HIGH. Returns the time the line is solid HIGH again.
uint64_t press(uint8_t pin, uint64_t t_us, uint64_t hold_us, uint64_t bounce_us = 5000);
void     glitch(uint8_t pin, uint64_t t_us, uint64_t low_us);   // clean LOW pulse

// Puts `pin` at `level` for a time that the sketch's 1 ms timer samples exactly
// n times, then back. The pulse begins half a millisecond after the first timer
// tick at or after t_us. Returns it as [start, end). Needs the timer running.
std::pair<uint64_t, uint64_t> level_for_samples(uint8_t pin, uint64_t t_us, int n, int level);

// ---------------------------------------------------------------- reading the record
struct Low {
    uint64_t start, end;
    fake::Cause cause;    // what pulled the line low: pinMode() or digitalWrite()
    bool open;            // still low at the end of the record
    uint64_t dur() const { return end - start; }
};
// LOW periods of an output pin that START in [from_us, to_us)
std::vector<Low> lows(uint8_t pin, uint64_t from_us = 0, uint64_t to_us = UINT64_MAX);
// the same, but only those that lasted longer than zero ("pulses")
std::vector<Low> pulses(uint8_t pin, uint64_t from_us = 0, uint64_t to_us = UINT64_MAX);

// What the sound board did: a reset, or a track starting.
struct SoundEv { int kind; int track; int64_t rel_us; int level; };   // kind 0 = reset, 1 = track
const char *sound_ev_name(const SoundEv &e);

// One light (UV or fridge) over a time window: when it first came on, reached
// full, started to fall and was off again, in microseconds after the window's
// reference instant (-1 = never), and the worst distance from the ideal straight
// ramps (as a share of full). A ramp runs between the light's first count (spec_first) and full.
struct LightSig {
    int64_t first_on = -1, full = -1, fall = -1, off = -1;
    int     max = 0;
    bool    monotone = true;
    double  worst_err = 0;
};

// Everything that matters about one show, measured from the record.
struct ShowSig {
    bool ok = false;           // the four state changes were found in the right order
    std::string why;
    uint64_t t_intro = 0, t_pres = 0, t_exit = 0, t_idle = 0, t_idle_end = 0;
    std::vector<SoundEv> sound;   // resets and track starts from t_intro to the end of the pass that entered Idle
    LightSig uv;                  // from the start of the Presentation
    LightSig fridge;              // (a): from the start of the Introduction; (b): from the start of the Presentation
    double d_intro() const { return (t_pres - t_intro) / 1e6; }
    double d_pres()  const { return (t_exit - t_pres) / 1e6; }
    double d_exit()  const { return (t_idle - t_exit) / 1e6; }
};
LightSig light_sig(uint8_t pin, uint64_t ref_us, uint64_t end_us, double spec_on, double spec_full, double spec_fall, double spec_off);

// change_index = index in sim.changes of the change INTO Introduction
ShowSig show_sig(size_t change_index);
long    last_change_to(St s);                    // index in sim.changes, or -1
int     count_changes_to(St s, size_t from_index = 0);

// Checks one show against the specified behaviour: state lengths 52 / 121 / 10 s
// (each may be up to 250 ms plus one pass late), one track per state (0, 1, 2),
// one sound-board reset on return to Idle, the UV and the fridge LED schedules.
// Reports with CHECK().
void check_nominal_show(const ShowSig &s, const char *label);
// Two shows must look the same (times within tol_us, same sound events in the same order).
void check_same_show(const ShowSig &a, const ShowSig &b, uint64_t tol_us, const char *label);

// Length of the helper presses: 150 ms at every loop speed.
uint64_t tap_len();

// Presses the visitor (or staff) button for tap_len() and runs until Introduction.
// Returns the index of that change in sim.changes, or -1 (and a failed check).
long start_show(uint8_t pin = D_VISITOR);

// Sound board helpers
int  sfx_tracks(int track, uint64_t from_us = 0, uint64_t to_us = UINT64_MAX);   // track -1 = any
int  sfx_resets(uint64_t from_us = 0, uint64_t to_us = UINT64_MAX);
