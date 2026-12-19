#include "Arduino.h"
#include "Adafruit_NeoPixel.h"
#include "LittleFS.h"
#include "pico/time.h"
#include "FakeHost.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace fake {

uint64_t now_us = 0;
void set_boot_millis(uint64_t ms) { now_us = ms * 1000ull; }

std::vector<PinEvent> events;
PinState pins[NUM_PINS];
uint32_t pwm_freq = 1000, pwm_range = 255;
int      pwm_freq_calls = 0, pwm_range_calls = 0;
uint64_t pulse_in_calls = 0;

struct Sched {
    std::vector<std::pair<uint64_t, int>> steps;
    size_t cursor = 0;
};
static Sched sched[NUM_PINS];

std::vector<Ring> rings;
uint32_t show_cost_us_per_pixel = 30;

bool fs_present = true, fs_mounted = false;
int  fs_begin_calls = 0, fs_format_calls = 0, fs_write_opens = 0;
std::map<std::string, std::string> files;

bool     trace = false;
uint64_t serial_lines = 0;
std::vector<std::string> serial_log;

int serial_count(const char *text)
{
    int n = 0;
    for (const std::string &l : serial_log)
        if (l.find(text) != std::string::npos) n++;
    return n;
}

// ---- repeating timer and interrupts
TimerState timer;
bool       timer_fail = false;
static repeating_timer_t *g_rt = nullptr;

int      irq_off_depth = 0;
uint64_t irq_off_calls = 0;
uint64_t waits_with_irqs_off = 0;
static bool g_test_hold = false;       // interrupts held off by a test, not by the sketch

bool        in_timer_callback = false;
uint64_t    callback_violations = 0;
std::string callback_first_violation;

uint64_t fs_write_irq_off_us = 0;
void (*on_fs_irq_hold)(uint64_t start_us, uint64_t len_us) = nullptr;
uint64_t stall_next_show_us = 0;

// Called by everything the timer callback is not allowed to do.
static void not_in_callback(const char *what)
{
    if (!in_timer_callback) return;
    if (callback_violations++ == 0) callback_first_violation = what;
}

static void call_timer()
{
    in_timer_callback = true;
    bool again = g_rt->callback(g_rt);
    in_timer_callback = false;
    timer.calls++;
    if (!again) { timer.active = false; return; }
    if (timer.delay_us < 0) timer.due_us += (uint64_t)(-timer.delay_us);   // start to start
    else                    timer.due_us = now_us + (uint64_t)timer.delay_us;
}

void advance(uint64_t us)
{
    not_in_callback("waited (delay or similar)");
    uint64_t target = now_us + us;
    if (in_timer_callback) { now_us = target; return; }
    if (irq_off_depth > 0) {
        if (!g_test_hold && us > 0) waits_with_irqs_off++;
        now_us = target;               // nothing is called; the calls come when interrupts are on again
        return;
    }
    while (timer.active && timer.due_us <= target) {
        if (timer.due_us > now_us) now_us = timer.due_us;
        call_timer();
    }
    now_us = target;
}

static void deliver_late_calls()
{
    // Calls that fell due while interrupts were off: all made now.
    while (timer.active && timer.due_us <= now_us) {
        timer.late_calls++;
        call_timer();
    }
}

void hold_interrupts_for(uint64_t us)
{
    g_test_hold = true;
    irq_off_depth++;
    advance(us);
    irq_off_depth--;
    g_test_hold = false;
    if (irq_off_depth == 0) deliver_late_calls();
}

void (*observer)() = nullptr;
void (*read_hook)(uint8_t pin, int level) = nullptr;

static inline void notify() { if (observer) observer(); }

static void bad_pin(int pin, const char *what)
{
    fprintf(stderr, "FAKE ERROR: %s on pin %d (outside 0..%d)\n", what, pin, NUM_PINS - 1);
    exit(3);
}

static void log_event(uint8_t pin, Kind k, Cause c, int value)
{
    events.push_back(PinEvent{now_us, pin, k, c, value});
}

void schedule(uint8_t pin, uint64_t t_us, int level)
{
    if (pin >= NUM_PINS) bad_pin(pin, "schedule");
    Sched &s = sched[pin];
    if (!s.steps.empty() && t_us < s.steps.back().first) {
        fprintf(stderr, "FAKE ERROR: schedule for pin %d goes back in time\n", pin);
        exit(3);
    }
    s.steps.push_back({t_us, level});
}

int input_level(uint8_t pin)
{
    Sched &s = sched[pin];
    if (!s.steps.empty()) {
        while (s.cursor + 1 < s.steps.size() && s.steps[s.cursor + 1].first <= now_us) s.cursor++;
        if (s.steps[s.cursor].first <= now_us) return s.steps[s.cursor].second;
    }
    const PinState &p = pins[pin];
    if (p.output && !p.pwm) return p.level;
    if (p.mode == INPUT_PULLUP) return 1;
    return 0;   // plain input, pull-down or never configured: nothing connected reads low
}

Ring *ring_on_pin(int pin)
{
    for (auto &r : rings) if (r.pin == pin) return &r;
    return nullptr;
}

double led_current_mA()
{
    double sum = 0;
    for (auto &r : rings) for (uint8_t v : r.shown) sum += v;
    return sum / 255.0 * 20.0;
}

} // namespace fake

using namespace fake;

// ------------------------------------------------------------------ time
unsigned long millis() { return (unsigned long)(uint32_t)(now_us / 1000ull); }
unsigned long micros() { return (unsigned long)(uint32_t)now_us; }

void delay(unsigned long ms)
{
    notify();
    advance((uint64_t)ms * 1000ull);
}

void delayMicroseconds(unsigned int us)
{
    notify();
    advance(us);
}

void noInterrupts()
{
    irq_off_calls++;
    irq_off_depth++;
}

void interrupts()
{
    if (irq_off_depth > 0) irq_off_depth--;
    if (irq_off_depth == 0 && !in_timer_callback) deliver_late_calls();
}

// ------------------------------------------------------------------ repeating timer
bool add_repeating_timer_us(int64_t delay_us, repeating_timer_callback_t callback, void *user_data, repeating_timer_t *out)
{
    timer.adds++;
    if (!delay_us) delay_us = 1;
    out->delay_us  = delay_us;
    out->pool      = nullptr;
    out->callback  = callback;
    out->user_data = user_data;
    if (timer_fail || timer.active) {      // the fake has room for one timer
        out->alarm_id = 0;
        return false;
    }
    out->alarm_id  = 1;
    g_rt           = out;
    timer.active   = true;
    timer.delay_us = delay_us;
    timer.due_us   = now_us + (uint64_t)(delay_us < 0 ? -delay_us : delay_us);
    timer.started_us = now_us;
    return true;
}

bool cancel_repeating_timer(repeating_timer_t *t)
{
    if (t != g_rt || !timer.active) return false;
    timer.active = false;
    t->alarm_id  = 0;
    return true;
}

// No sensor exists in the fake: the echo never comes, so pulseIn() waits out
// its whole timeout and returns 0, exactly as the real one does with no echo.
unsigned long pulseIn(uint8_t pin, uint8_t, unsigned long timeout)
{
    if (pin >= NUM_PINS) bad_pin(pin, "pulseIn");
    pulse_in_calls++;
    pins[pin].readCalls++;
    notify();
    advance(timeout);
    return 0;
}

// ------------------------------------------------------------------ pins
// pinMode(OUTPUT) is modelled on the real core: gpio_init() clears the output
// latch and then the pin is switched to output, so the line is driven LOW
// until the sketch writes HIGH.
void pinMode(pin_size_t pin, PinMode mode)
{
    if (pin >= NUM_PINS) bad_pin(pin, "pinMode");
    not_in_callback("called pinMode()");
    PinState &p = pins[pin];
    p.modeCalls++;
    bool out = (mode == OUTPUT || mode == OUTPUT_2MA || mode == OUTPUT_4MA ||
                mode == OUTPUT_8MA || mode == OUTPUT_12MA);
    if (p.mode != (int)mode) log_event(pin, K_MODE, C_PINMODE, (int)mode);
    p.mode = (int)mode;
    p.pwm  = false;
    if (out) {
        if (!(p.output && p.level == 0)) log_event(pin, K_LEVEL, C_PINMODE, 0);
        p.output = true;
        p.level  = 0;
    } else {
        p.output = false;
        p.level  = -1;
    }
    notify();
}

void digitalWrite(pin_size_t pin, PinStatus val)
{
    if (pin >= NUM_PINS) bad_pin(pin, "digitalWrite");
    not_in_callback("called digitalWrite()");
    PinState &p = pins[pin];
    p.writeCalls++;
    int level = (val == LOW) ? 0 : 1;
    if (p.output) {
        if (p.pwm || p.level != level) log_event(pin, K_LEVEL, C_DIGITALWRITE, level);
        p.pwm   = false;
        p.level = level;
    }
    // a write to a pin that is not an output drives nothing; it is only counted
    notify();
}

PinStatus digitalRead(pin_size_t pin)
{
    if (pin >= NUM_PINS) bad_pin(pin, "digitalRead");
    pins[pin].readCalls++;
    int level = input_level(pin);
    if (read_hook) read_hook(pin, level);
    return level ? HIGH : LOW;
}

void analogWriteFreq(uint32_t freq)   { pwm_freq = freq;   pwm_freq_calls++; }
void analogWriteRange(uint32_t range) { pwm_range = range; pwm_range_calls++; }

void analogWrite(pin_size_t pin, int val)
{
    if (pin >= NUM_PINS) bad_pin(pin, "analogWrite");
    not_in_callback("called analogWrite()");
    PinState &p = pins[pin];
    p.analogCalls++;
    if (val < 0) val = 0;
    if ((uint32_t)val > pwm_range) val = (int)pwm_range;
    if (!p.pwm || p.duty != val) log_event(pin, K_PWM, C_ANALOGWRITE, val);
    p.pwm    = true;
    p.output = true;
    p.level  = -1;
    p.duty   = val;
    p.pwm_freq_at_write  = pwm_freq;    // the core applies frequency and range at analogWrite()
    p.pwm_range_at_write = pwm_range;
    notify();
}

namespace fake {
// Mirrors analogWrite()'s set-up in arduino-pico 5.6.0 (wiring_analog.cpp), including its float maths.
PwmHw pwm_hardware(uint32_t clk_hz, uint32_t freq, uint32_t range)
{
    PwmHw h;
    if (freq < 100) freq = 100;                 // analogWriteFreq() clamps to 100 Hz .. 10 MHz
    if (freq > 10000000) freq = 10000000;
    uint32_t scale = (range >= 3 && range <= 65535) ? range : 255;   // analogWriteRange() ignores others
    h.pseudo = 1;
    while (((float)clk_hz / ((float)scale * freq)) > 255.0f && scale < 32678) { h.pseudo++; scale *= 2; }
    h.slow = 1;
    while (((float)clk_hz / ((float)scale * freq)) < 1.0f && scale >= 6) { h.slow++; scale /= 2; }
    h.scale = scale;
    float div = (float)clk_hz / ((float)scale * freq);
    div += 0.5f / 16.0f;                        // PICO_CLKDIV_ROUND_NEAREST is 1 by default (pico/platform.h, both chips)
    uint32_t fixed = (uint32_t)(div * 16.0f);   // 8 integer + 4 fraction bits
    h.div = fixed / 16.0;
    h.div_ok = h.div >= 1.0 && h.div < 256.0;
    h.wrap = scale - 1;
    h.hz = h.div > 0 ? clk_hz / (h.div * (h.wrap + 1)) : 0;
    return h;
}
uint32_t PwmHw::level(int duty) const
{
    long v = duty;
    v <<= pseudo;
    v >>= slow;
    if (v < 0) v = 0;
    if ((uint32_t)v > scale) v = scale;
    return (uint32_t)v;
}
} // namespace fake

// ------------------------------------------------------------------ serial
FakeSerial Serial;
static std::string g_line;

static size_t emit(const char *s)
{
    not_in_callback("printed on Serial");
    g_line += s;
    return strlen(s);
}
size_t FakeSerial::print(const char *s)        { return emit(s); }
size_t FakeSerial::print(char c)               { char b[2] = {c, 0}; return emit(b); }
size_t FakeSerial::print(unsigned char v)      { return print((unsigned long long)v); }
size_t FakeSerial::print(int v)                { return print((long long)v); }
size_t FakeSerial::print(unsigned int v)       { return print((unsigned long long)v); }
size_t FakeSerial::print(long v)               { return print((long long)v); }
size_t FakeSerial::print(unsigned long v)      { return print((unsigned long long)v); }
size_t FakeSerial::print(long long v)          { char b[32]; snprintf(b, sizeof b, "%lld", v); return emit(b); }
size_t FakeSerial::print(unsigned long long v) { char b[32]; snprintf(b, sizeof b, "%llu", v); return emit(b); }
size_t FakeSerial::print(double v)             { char b[48]; snprintf(b, sizeof b, "%.2f", v); return emit(b); }
size_t FakeSerial::println()
{
    not_in_callback("printed on Serial");
    serial_lines++;
    if (trace) fprintf(stderr, "[%12.3f s] %s\n", now_us / 1e6, g_line.c_str());
    if (serial_log.size() < 200000) serial_log.push_back(g_line);
    g_line.clear();
    return 2;
}

// ------------------------------------------------------------------ light rings
Adafruit_NeoPixel::Adafruit_NeoPixel(uint16_t n, int16_t pin, neoPixelType)
{
    Ring r;
    r.pin = pin;
    r.n   = n;
    r.staged_raw.assign(n * 3, 0);
    r.staged.assign(n * 3, 0);
    r.shown_raw.assign(n * 3, 0);
    r.shown.assign(n * 3, 0);
    rings.push_back(r);
    _index = (int)rings.size() - 1;
}

void Adafruit_NeoPixel::begin()
{
    // the real library does exactly this
    pinMode((pin_size_t)rings[_index].pin, OUTPUT);
    digitalWrite((pin_size_t)rings[_index].pin, LOW);
}

void Adafruit_NeoPixel::setBrightness(uint8_t b)
{
    Ring &r = rings[_index];
    r.brightness = b;
    r.brightness_history.push_back(b);
    // (the real library also rescales pixels already in its buffer; the sketch
    // only sets brightness while every pixel is still 0)
}

void Adafruit_NeoPixel::setPixelColor(uint16_t n, uint32_t c)
{
    Ring &r = rings[_index];
    if (n >= r.n) return;
    uint8_t rr = (uint8_t)(c >> 16), gg = (uint8_t)(c >> 8), bb = (uint8_t)c;
    r.staged_raw[n * 3 + 0] = rr;
    r.staged_raw[n * 3 + 1] = gg;
    r.staged_raw[n * 3 + 2] = bb;
    uint8_t stored = (uint8_t)(r.brightness < 0 ? 0 : r.brightness + 1); // library keeps b+1; 0 = no scaling
    if (stored) {
        rr = (uint8_t)((rr * stored) >> 8);
        gg = (uint8_t)((gg * stored) >> 8);
        bb = (uint8_t)((bb * stored) >> 8);
    }
    r.staged[n * 3 + 0] = rr;
    r.staged[n * 3 + 1] = gg;
    r.staged[n * 3 + 2] = bb;
}

void Adafruit_NeoPixel::clear()
{
    Ring &r = rings[_index];
    std::fill(r.staged_raw.begin(), r.staged_raw.end(), 0);
    std::fill(r.staged.begin(), r.staged.end(), 0);
}

void Adafruit_NeoPixel::show()
{
    Ring &r = rings[_index];
    r.shown_raw = r.staged_raw;
    r.shown     = r.staged;
    not_in_callback("sent data to a light ring");
    r.shows++;
    notify();
    uint64_t stall = stall_next_show_us;
    stall_next_show_us = 0;
    advance((uint64_t)show_cost_us_per_pixel * r.n + stall);   // sending the data takes time
}

uint16_t Adafruit_NeoPixel::numPixels() const { return (uint16_t)rings[_index].n; }

// ------------------------------------------------------------------ file system
FakeFS LittleFS;
static std::vector<std::string> g_open;   // handle -> path

bool FakeFS::begin()
{
    fs_begin_calls++;
    if (!fs_present) return false;   // real core: begin() returns false when the FS size is 0
    fs_mounted = true;               // (a blank flash is formatted automatically on first mount)
    return true;
}

bool FakeFS::format()
{
    fs_format_calls++;
    if (!fs_present) return false;   // real core: format() returns false when the FS size is 0
    files.clear();
    return true;
}

File FakeFS::open(const char *path, const char *mode)
{
    not_in_callback("opened a file");
    if (!fs_mounted) return File();  // real core: open() on an unmounted FS gives an invalid File
    bool write = (mode[0] == 'w');
    if (write) {
        files[path] = "";
        fs_write_opens++;
    } else if (!files.count(path)) {
        return File();
    }
    g_open.push_back(path);
    return File((int)g_open.size() - 1, write);
}

// The real core writes to flash with interrupts off. A test can give that a length.
static void flash_write()
{
    not_in_callback("wrote to a file");
    if (!fs_write_irq_off_us) return;
    if (on_fs_irq_hold) on_fs_irq_hold(now_us, fs_write_irq_off_us);
    hold_interrupts_for(fs_write_irq_off_us);
}

long File::parseInt()
{
    if (_handle < 0) return 0;
    const std::string &s = files[g_open[_handle]];
    while (_pos < s.size() && !(s[_pos] == '-' || (s[_pos] >= '0' && s[_pos] <= '9'))) _pos++;
    if (_pos >= s.size()) return 0;
    char *end = nullptr;
    long v = strtol(s.c_str() + _pos, &end, 10);
    _pos = (size_t)(end - s.c_str());
    return v;
}

float File::parseFloat()
{
    if (_handle < 0) return 0;
    const std::string &s = files[g_open[_handle]];
    while (_pos < s.size() && !(s[_pos] == '-' || s[_pos] == '.' || (s[_pos] >= '0' && s[_pos] <= '9'))) _pos++;
    if (_pos >= s.size()) return 0;
    char *end = nullptr;
    float v = strtof(s.c_str() + _pos, &end);
    _pos = (size_t)(end - s.c_str());
    return v;
}

size_t File::printNumber(long long v)
{
    if (_handle < 0 || !_write) return 0;
    char b[32];
    snprintf(b, sizeof b, "%lld\r\n", v);
    files[g_open[_handle]] += b;
    flash_write();
    return strlen(b);
}

size_t File::printNumber(unsigned long long v)
{
    if (_handle < 0 || !_write) return 0;
    char b[32];
    snprintf(b, sizeof b, "%llu\r\n", v);
    files[g_open[_handle]] += b;
    flash_write();
    return strlen(b);
}

size_t File::println(double v)
{
    if (_handle < 0 || !_write) return 0;
    char b[48];
    snprintf(b, sizeof b, "%.2f\r\n", v);
    files[g_open[_handle]] += b;
    flash_write();
    return strlen(b);
}

void File::close() { _handle = -1; }
