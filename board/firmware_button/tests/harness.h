// Test harness: runs the sketch's setup() and loop() on the fake clock,
// scripts the buttons, and offers helpers to read back what happened.
#pragma once
#include "Arduino.h"
#include "FakeHost.h"

#include <cstdint>
#include <string>
#include <utility>
#include <vector>

// Pico pin numbers, from the board's wiring list (design/decisions.md 2.2)
const uint8_t GP_T1      = 2;   // sound trigger 1 (Presentation track)
const uint8_t GP_T2      = 3;   // sound trigger 2 (ExitRoom track)
const uint8_t GP_T0      = 4;   // sound trigger 0 (Introduction track)
const uint8_t GP_RST     = 5;   // sound board reset
const uint8_t GP_VISITOR = 14;  // visitor button
const uint8_t GP_STAFF   = 15;  // staff button
const uint8_t GP_RING3   = 16;  // light by the button
const uint8_t GP_UV      = 17;  // UV light
const uint8_t GP_RING1   = 18;
const uint8_t GP_RING2   = 19;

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
    // LEDs
    double   led_max_mA = 0;
    double   led_max_mA_by_state[ST_COUNT] = {0};
};
extern Monitor mon;
int uv_duty();                      // duty now (0..255); a plain HIGH counts as 255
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

    // sound lines seen LOW at the end of a pass (must never happen)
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
    PinModel &model(uint8_t pin) { return pin == GP_VISITOR ? visitor_model : staff_model; }

    // For each time the light came on: how long until GP14 was next read.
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

struct Pulse { uint8_t pin; int64_t rel_us; int64_t dur_us; };

// Everything that matters about one show, measured from the record.
struct ShowSig {
    bool ok = false;           // the four state changes were found in the right order
    std::string why;
    uint64_t t_intro = 0, t_pres = 0, t_exit = 0, t_idle = 0, t_idle_end = 0;
    std::vector<Pulse> sound;  // LOW pulses on GP2..GP5 from t_intro to the end of the pass that entered Idle
    // UV, in microseconds after Presentation started (-1 = never)
    int64_t uv_first_on = -1, uv_full = -1, uv_fall = -1, uv_off = -1;
    int     uv_max = 0;
    bool    uv_monotone = true;   // only rises before full, only falls after
    double  uv_ramp_worst_err = 0;   // worst distance (in duty counts) from the ideal straight ramps
    double d_intro() const { return (t_pres - t_intro) / 1e6; }
    double d_pres()  const { return (t_exit - t_pres) / 1e6; }
    double d_exit()  const { return (t_idle - t_exit) / 1e6; }
};
// change_index = index in sim.changes of the change INTO Introduction
ShowSig show_sig(size_t change_index);
long    last_change_to(St s);                    // index in sim.changes, or -1
int     count_changes_to(St s, size_t from_index = 0);

// Checks one show against the specified behaviour: state lengths 52 / 121 / 10 s
// (each may be up to 250 ms plus one pass late), one sound trigger per state,
// one reset pulse on return to Idle, and the UV ramp. Reports with CHECK().
void check_nominal_show(const ShowSig &s, const char *label);
// Two shows must look the same (times within tol_us, same pulses in the same order).
void check_same_show(const ShowSig &a, const ShowSig &b, uint64_t tol_us, const char *label);

// Length of the helper presses: 150 ms at every loop speed.
uint64_t tap_len();

// Presses the visitor (or staff) button for tap_len() and runs until Introduction.
// Returns the index of that change in sim.changes, or -1 (and a failed check).
long start_show(uint8_t pin = GP_VISITOR);
