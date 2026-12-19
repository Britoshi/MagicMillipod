// What the tests can see and control in the fake Arduino layer.
// The sketch never includes this file.
#pragma once
#include <cstdint>
#include <map>
#include <string>
#include <vector>

namespace fake {

// ---------------------------------------------------------------- clock
extern uint64_t now_us;              // fake time since "power-on reference", microseconds
void set_boot_millis(uint64_t ms);   // what millis() reads at power-on; call before setup()

// The ONLY way fake time moves forward (delay(), a ring show(), the harness's
// step between loop() passes, a stall injected by a test). If the sketch has
// started a repeating timer, its callback is called at every instant it falls
// due on the way, with now_us set to that instant: so a timer keeps running
// while the sketch sits in delay(), as on the board.
void advance(uint64_t us);

// ---------------------------------------------------------------- repeating timer (pico/time.h)
struct TimerState {
    bool     active   = false;
    int64_t  delay_us = 0;       // as given to add_repeating_timer_us()
    uint64_t due_us   = 0;       // when the next call is due
    uint64_t started_us = 0;     // when the sketch started it
    uint64_t calls    = 0;       // callback calls so far
    uint64_t adds     = 0;       // add_repeating_timer_us() calls so far (also failed ones)
    uint64_t late_calls = 0;     // calls delivered late, after interrupts were off
};
extern TimerState timer;
extern bool timer_fail;          // true: add_repeating_timer_us() returns false (no timer free)

// Interrupts. While they are off no timer call is made. When they come on
// again every call that fell due meanwhile is made at once, one after the
// other at the same instant, as the SDK does for a timer with a negative delay.
extern int      irq_off_depth;
extern uint64_t irq_off_calls;         // noInterrupts() calls by the sketch
extern uint64_t waits_with_irqs_off;   // the sketch waited (delay, show ...) with interrupts off
void hold_interrupts_for(uint64_t us); // test helper: interrupts off, time passes, on again
// Called when a file write is about to hold interrupts off: start and length of the hold-off.
extern void (*on_fs_irq_hold)(uint64_t start_us, uint64_t len_us);

// Test helper: the next ring show() takes this much longer (once). Stands for
// anything that blocks loop() for a while without the sketch knowing.
extern uint64_t stall_next_show_us;

// What the timer callback did besides reading pins (it must do nothing else).
extern bool        in_timer_callback;
extern uint64_t    callback_violations;
extern std::string callback_first_violation;

// Fake time the board spends with interrupts off for each write to a file
// (flash erase and program). 0 unless a test sets it.
extern uint64_t fs_write_irq_off_us;

// ---------------------------------------------------------------- pins
const int NUM_PINS = 30;

enum Kind  : uint8_t { K_MODE, K_LEVEL, K_PWM };
enum Cause : uint8_t { C_PINMODE, C_DIGITALWRITE, C_ANALOGWRITE };

// One entry per CHANGE on a pin (a write that changes nothing is counted in
// PinState but not logged).
//   K_MODE : value = the PinMode passed to pinMode()
//   K_LEVEL: value = 0 or 1, the level an output pin now drives
//   K_PWM  : value = duty written with analogWrite()
struct PinEvent {
    uint64_t t_us;
    uint8_t  pin;
    Kind     kind;
    Cause    cause;
    int      value;
};
extern std::vector<PinEvent> events;

struct PinState {
    int      mode   = -1;    // -1 = pinMode() never called
    bool     output = false; // pin is driving the line
    int      level  = -1;    // 0/1 when driving as a plain output, else -1
    bool     pwm    = false; // analogWrite() owns the pin
    int      duty   = 0;
    uint32_t pwm_freq_at_write  = 0;   // analogWriteFreq() value in force at this pin's last analogWrite() (0 = never)
    uint32_t pwm_range_at_write = 0;   // analogWriteRange() value in force at that analogWrite()
    uint64_t modeCalls = 0, writeCalls = 0, readCalls = 0, analogCalls = 0;
};
extern PinState pins[NUM_PINS];

extern uint32_t pwm_freq;      // last analogWriteFreq() (core default 1000)
extern uint32_t pwm_range;     // last analogWriteRange() (core default 255)
extern int      pwm_freq_calls, pwm_range_calls;

// What the real core (arduino-pico 5.6.0, cores/rp2040/wiring_analog.cpp, analogWrite()) makes of a
// frequency and range on a chip whose system clock is clk_hz: the same scale loops, the PWM clock
// divider in 8.4 fixed point rounded to the nearest step (pico-sdk pwm_config_set_clkdiv with its
// default PICO_CLKDIV_ROUND_NEAREST = 1) and wrap = scale - 1. The counter runs 0..wrap, so the
// output is high for `level` counts of wrap + 1: level 0 is always low, a level above wrap always high.
struct PwmHw {
    uint32_t scale = 0;          // analogScale after the core's adjustments
    int      pseudo = 1, slow = 1;   // the core's analogWritePseudoScale / analogWriteSlowScale
    double   div = 0;            // divider actually set (8.4 fixed point)
    bool     div_ok = false;     // 1 <= div < 256, the range the hardware divider has
    uint32_t wrap = 0;
    double   hz = 0;             // the PWM frequency the pin really gets
    uint32_t level(int duty) const;  // the compare level analogWrite(pin, duty) sets
};
PwmHw pwm_hardware(uint32_t clk_hz, uint32_t freq, uint32_t range);

extern uint64_t pulse_in_calls;

// Scripted input: from time t_us on, a read of this pin returns level.
// Times for one pin must be given in rising order.
void schedule(uint8_t pin, uint64_t t_us, int level);
int  input_level(uint8_t pin);     // what digitalRead() would return now

// ---------------------------------------------------------------- light rings
struct Ring {
    int pin = -1;
    int n   = 0;
    int brightness = -1;                 // last setBrightness() value, -1 = never set
    std::vector<int> brightness_history; // every value ever set
    std::vector<uint8_t> staged_raw, staged;   // r,g,b per pixel: as asked / after the brightness cap
    std::vector<uint8_t> shown_raw, shown;     // what the last show() sent
    uint64_t shows = 0;
};
extern std::vector<Ring> rings;
Ring  *ring_on_pin(int pin);
double led_current_mA();   // all rings, from the shown (capped) values, 20 mA per channel at 255
extern uint32_t show_cost_us_per_pixel;   // fake time one show() takes per pixel (30)

// ---------------------------------------------------------------- file system
extern bool fs_present;    // false = board built with the "no FS" flash option
extern bool fs_mounted;
extern int  fs_begin_calls, fs_format_calls, fs_write_opens;
extern std::map<std::string, std::string> files;

// ---------------------------------------------------------------- serial
extern bool     trace;          // echo Serial output to stderr with timestamps
extern uint64_t serial_lines;
extern std::vector<std::string> serial_log;   // every line printed (the first 200000)
int serial_count(const char *text);           // how many logged lines contain this text

// ---------------------------------------------------------------- hook
// Called after every pin call (except digitalRead), after every ring show(),
// and before every clock jump (delay, delayMicroseconds, pulseIn).
extern void (*observer)();
// Called on every digitalRead() with the pin and the level it returned.
extern void (*read_hook)(uint8_t pin, int level);

} // namespace fake
