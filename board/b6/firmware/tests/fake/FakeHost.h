// What the tests can see and control in the fake Arduino layer (Mega 2560).
// The sketch never includes this file.
#pragma once
#include <cstdint>
#include <deque>
#include <string>
#include <vector>

namespace fake {

// ---------------------------------------------------------------- clock
extern uint64_t now_us;              // fake time since "power-on reference", microseconds
void set_boot_millis(uint64_t ms);   // what millis() reads at power-on; call before setup()

// The ONLY way fake time moves forward (delay(), a ring show(), an EEPROM
// write, the harness's step between loop() passes, a stall injected by a test).
// On the way it delivers, in time order, every Timer2 compare match (the 1 ms
// button tick) and everything the sound board model does (bytes on the serial
// line, the end of its start-up, the end of a track). So the tick keeps
// running while the sketch sits in delay(), as on the board.
void advance(uint64_t us);

// ---------------------------------------------------------------- the 1 ms tick (Timer2, compare match A)
// Worked out from the Timer2 registers as the sketch writes them (mode, prescaler,
// OCR2A, TIMSK2), so a wrong register value gives a wrong tick.
struct TickState {
    bool     active     = false;   // compare A interrupt enabled and the timer clocked
    uint64_t period_cyc = 0;       // CPU cycles (1/16 us) from one compare match to the next
    uint64_t due_cyc    = 0;       // the next compare match
    uint64_t started_us = 0;       // when it last became active
    uint64_t calls      = 0;       // ISR runs so far
    uint64_t late_calls = 0;       // ISR runs that came late, when interrupts came back on
    uint64_t merged     = 0;       // compare matches that were lost: one was already pending (the AVR keeps ONE flag)
    bool     pending    = false;   // compare flag set while interrupts were off
    uint64_t starts     = 0;       // times the tick was (re)started
};
extern TickState tick;
double tick_period_us();           // 0 when not active

// Interrupts. While they are off the ISR does not run; a compare match sets the
// flag (once). When they come on again the ISR runs once, late.
extern int      irq_off_depth;
extern uint64_t irq_off_calls;         // noInterrupts() calls by the sketch
extern uint64_t waits_with_irqs_off;   // the sketch waited (delay ...) with interrupts off
void hold_interrupts_for(uint64_t us); // test helper: interrupts off, time passes, on again

// Adafruit_NeoPixel on AVR sends with interrupts off: this long per pixel (30 us at 800 kHz).
extern uint32_t show_irq_off_us_per_pixel;
// Test helper: the next ring show() takes this much longer (once), with interrupts ON.
// Stands for anything that blocks loop() for a while without the sketch knowing.
extern uint64_t stall_next_show_us;

// What the ISR did besides reading pins and millis() (it must do nothing else).
extern bool        in_timer_callback;
extern uint64_t    callback_violations;
extern std::string callback_first_violation;

// ---------------------------------------------------------------- pins
const int NUM_PINS = 70;            // D0..D69 (A0 = 54)

enum Kind  : uint8_t { K_MODE, K_LEVEL, K_PWM };
enum Cause : uint8_t { C_PINMODE, C_DIGITALWRITE, C_TIMER };

// One entry per CHANGE on a pin.
//   K_MODE : value = the mode passed to pinMode()
//   K_LEVEL: value = 0 or 1, the level an output pin now drives (from its PORT bit)
//   K_PWM  : value = timer counts the pin is HIGH per period (Timer4 drives it)
struct PinEvent {
    uint64_t t_us;
    uint8_t  pin;
    Kind     kind;
    Cause    cause;
    int      value;
};
extern std::vector<PinEvent> events;

struct PinState {
    int      mode = -1;          // -1 = pinMode() never called
    bool     ddr  = false;       // output
    bool     port = false;       // PORT bit: output level, or pull-up on an input
    bool     pwm  = false;       // Timer4 drives the pin (D6 / D7 only)
    uint32_t on_counts = 0, period_counts = 0;   // while pwm: HIGH for on_counts of every period_counts
    double   pwm_hz = 0;
    uint64_t modeCalls = 0, writeCalls = 0, readCalls = 0, analogReadCalls = 0, analogWriteCalls = 0;
};
extern PinState pins[NUM_PINS];
double duty(uint8_t pin);           // share of the time the pin is HIGH: 0..1 (an input counts as 0)
int    line_low(uint8_t pin);       // 1 if the pin pulls its line LOW (output, PORT 0)

// PULL LOW ONLY: the sound board's control pins (D27..D33) and its ACT line (A0).
// A violation is a PORT bit of 1 on any of them (digitalWrite HIGH, which on an
// input is the 5 V pull-up, or INPUT_PULLUP), or A0 made an output. At any time,
// setup() included. Every test fails if there is one.
extern uint64_t    guard_violations;
extern std::string guard_first;
bool guarded(uint8_t pin);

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

// ---------------------------------------------------------------- EEPROM (4 KB)
extern uint8_t  eeprom[4096];          // 0xFF = blank
extern uint32_t eeprom_writes[4096];   // real writes per byte
extern uint64_t eeprom_write_count;    // real writes in all
extern int64_t  eeprom_writes_left;    // -1: no limit. >= 0: after that many more writes the power is
                                       // "cut": later writes are lost (the sketch cannot tell)
extern uint64_t eeprom_lost_writes;

// ---------------------------------------------------------------- serial (USB debug log)
extern bool     trace;          // echo Serial output to stderr with timestamps
extern uint64_t serial_lines;
extern std::vector<std::string> serial_log;   // every line printed (the first 200000)
int serial_count(const char *text);           // how many logged lines contain this text

// ---------------------------------------------------------------- the sound board (Adafruit 2217)
// A model of the board as Adafruit describe it (b6/design/FACTS.md section 4),
// joined to Serial1 (TX1 -> its RX, its TX -> RX1, 9600 baud) and to its
// control lines D27..D33 and ACT (A0). Things Adafruit do not state are
// settings in `cfg`, so tests can try each answer.
namespace sfx {

enum Mode { RESET, BOOTING, UART, GPIO };
enum EvType {
    EV_RESET,        // RST pulled low
    EV_BOOT,         // start-up over: a = Mode it started in
    EV_LINE,         // a command line received (text)
    EV_VOL,          // volume changed: a = new level, b = '+' / '-' (serial) or 'u' / 'd' (pins)
    EV_TRACK,        // track started: a = track, b = level at that moment
    EV_TRACK_END,    // track played to its end: a = track
    EV_STOP,         // 'q': a = track stopped
    EV_PAUSE, EV_RESUME,
    EV_IGNORED,      // a command the board did not act on (text)
};
struct Event { uint64_t t_us; EvType type; int a; int b; std::string text; };

struct Config {
    int         power_up_level = 204;     // NOT STATED by Adafruit: the level after a reset
    uint64_t    boot_us        = 700000;  // RST let go -> "Adafruit FX Sound Board" line begins
    uint64_t    reply_delay_us = 1500;    // command in -> first byte of the answer
    bool        tx_dead        = false;   // nothing the board sends reaches the Mega
    int         garble         = 0;       // 0 clean; 1 every volume answer garbled; 2 every other one
    bool        vol_while_playing  = true;   // NOT STATED: + and - work while a track plays
    bool        vol_while_paused   = true;   // NOT STATED: + and - work while a track is paused
    bool        hash_while_playing = false;  // "#N" while a track plays: false = ignored (not a play-mode command)
    std::string eol            = "\n";    // what ends each line the board sends
    uint64_t    track_us[3]    = {50000000ull, 118000000ull, 9000000ull};
    int         gpio_step      = 2;       // NOT STATED: one pulse on Vol+ / Vol- in pins (GPIO) mode
};
extern Config cfg;
extern std::vector<Event> log;
extern Mode     mode;
extern int      level;
extern int      playing;            // track playing (or paused), -1 = none
extern bool     paused;
extern int      cap;                // the sketch's VOLUME_MAX (set by the harness)
extern uint64_t cap_violations;     // a track started above the cap, or the level rose above it once it was under
extern std::string cap_first;
extern uint64_t track_before_volume;   // tracks started with no volume command since the board's last start-up
extern uint64_t rx_overflow;        // bytes lost: the Mega's 64-byte receive buffer was full
extern uint64_t bytes_to_board;
extern bool     uart_begun;
extern unsigned long baud;

void power_on();                    // the board powers up with the lines as they are now
bool act_low();                     // ACT: LOW while a track plays
int  count(EvType t, uint64_t from_us = 0, uint64_t to_us = UINT64_MAX);
std::string text_sent();            // everything the Mega has sent so far, as text

// used by the fake core
void on_line_change(uint8_t pin);
uint64_t next_event_us();
void run_event();                   // the next event (its time is now)
void mega_tx(uint8_t c);
int  mega_rx_available();
int  mega_rx_read();
int  mega_rx_peek();
void mega_flush();
} // namespace sfx

// ---------------------------------------------------------------- hook
// Called after every pin call (except digitalRead), after every ring show(),
// after every timer register write, and before every clock jump.
extern void (*observer)();
// Called on every digitalRead() with the pin and the level it returned.
extern void (*read_hook)(uint8_t pin, int level);

} // namespace fake
