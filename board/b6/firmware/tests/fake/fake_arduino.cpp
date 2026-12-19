#include "Arduino.h"
#include "Adafruit_NeoPixel.h"
#include "EEPROM.h"
#include "FakeHost.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>

extern "C" void fake_isr_TIMER2_COMPA(void);   // the sketch's ISR(TIMER2_COMPA_vect)

namespace fake {

uint64_t now_us = 0;
void set_boot_millis(uint64_t ms) { now_us = ms * 1000ull; }

std::vector<PinEvent> events;
PinState pins[NUM_PINS];
uint64_t guard_violations = 0;
std::string guard_first;

struct Sched {
    std::vector<std::pair<uint64_t, int>> steps;
    size_t cursor = 0;
};
static Sched sched[NUM_PINS];

std::vector<Ring> rings;
uint32_t show_cost_us_per_pixel = 30;
uint32_t show_irq_off_us_per_pixel = 30;

uint8_t  eeprom[4096];
uint32_t eeprom_writes[4096];
uint64_t eeprom_write_count = 0;
int64_t  eeprom_writes_left = -1;
uint64_t eeprom_lost_writes = 0;
static uint64_t g_eeprom_busy_until = 0;
static struct EepromInit { EepromInit() { memset(eeprom, 0xFF, sizeof eeprom); } } g_eeprom_init;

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

// ---- tick and interrupts
TickState tick;
int      irq_off_depth = 0;
uint64_t irq_off_calls = 0;
uint64_t waits_with_irqs_off = 0;
static int g_quiet_hold = 0;           // interrupts held off by a test or by a library, not by the sketch

bool        in_timer_callback = false;
uint64_t    callback_violations = 0;
std::string callback_first_violation;
uint64_t stall_next_show_us = 0;

void (*observer)() = nullptr;
void (*read_hook)(uint8_t pin, int level) = nullptr;
static inline void notify() { if (observer) observer(); }

// Called by everything the ISR is not allowed to do.
static void not_in_callback(const char *what)
{
    if (!in_timer_callback) return;
    if (callback_violations++ == 0) callback_first_violation = what;
}

double tick_period_us() { return tick.active ? tick.period_cyc / 16.0 : 0.0; }

static void run_isr()
{
    in_timer_callback = true;
    fake_isr_TIMER2_COMPA();
    in_timer_callback = false;
    tick.calls++;
}

static void on_compare_match()
{
    if (irq_off_depth > 0) {
        if (tick.pending) tick.merged++;
        tick.pending = true;
    } else {
        run_isr();
    }
    tick.due_cyc += tick.period_cyc;
}

void advance(uint64_t us)
{
    not_in_callback("waited (delay or similar)");
    uint64_t target = now_us + us;
    if (in_timer_callback) { now_us = target; return; }
    if (irq_off_depth > 0 && g_quiet_hold == 0 && us > 0) waits_with_irqs_off++;
    for (;;) {
        uint64_t t_tick = tick.active ? (tick.due_cyc + 15) / 16 : UINT64_MAX;   // first whole us at or after the match
        uint64_t t_sfx  = sfx::next_event_us();
        uint64_t t = std::min(t_tick, t_sfx);
        if (t > target) break;
        if (t > now_us) now_us = t;
        if (t_sfx <= t_tick) sfx::run_event();
        else                 on_compare_match();
    }
    now_us = target;
}

static void deliver_pending()
{
    if (tick.pending && irq_off_depth == 0 && !in_timer_callback) {
        tick.pending = false;
        tick.late_calls++;
        run_isr();
    }
}

void hold_interrupts_for(uint64_t us)
{
    g_quiet_hold++;
    irq_off_depth++;
    advance(us);
    irq_off_depth--;
    g_quiet_hold--;
    deliver_pending();
}

// ---- pins
static void bad_pin(int pin, const char *what)
{
    fprintf(stderr, "FAKE ERROR: %s on pin %d (outside 0..%d)\n", what, pin, NUM_PINS - 1);
    exit(3);
}

static void log_event(uint8_t pin, Kind k, Cause c, int value)
{
    events.push_back(PinEvent{now_us, pin, k, c, value});
}

bool guarded(uint8_t pin) { return (pin >= 27 && pin <= 33) || pin == 54; }

static void guard_check(uint8_t pin, const char *how)
{
    if (!guarded(pin)) return;
    const PinState &p = pins[pin];
    bool bad = p.port || (pin == 54 && p.ddr);
    if (!bad) return;
    if (guard_violations++ == 0) {
        char b[200];
        snprintf(b, sizeof b, "D%d %s at %.6f s (PORT %d, output %d)", pin, how, now_us / 1e6, p.port ? 1 : 0, p.ddr ? 1 : 0);
        guard_first = b;
    }
}

double duty(uint8_t pin)
{
    const PinState &p = pins[pin];
    if (!p.ddr) return 0.0;
    if (p.pwm) return p.period_counts ? (double)p.on_counts / p.period_counts : 0.0;
    return p.port ? 1.0 : 0.0;
}

int line_low(uint8_t pin) { return pins[pin].ddr && !pins[pin].port ? 1 : 0; }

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
    if (pin == 54) return sfx::act_low() ? 0 : 1;     // ACT, driven by the sound board (3.3 V high)
    Sched &s = sched[pin];
    if (!s.steps.empty()) {
        while (s.cursor + 1 < s.steps.size() && s.steps[s.cursor + 1].first <= now_us) s.cursor++;
        if (s.steps[s.cursor].first <= now_us) return s.steps[s.cursor].second;
    }
    const PinState &p = pins[pin];
    if (p.ddr) return p.pwm ? 0 : (p.port ? 1 : 0);
    if (p.port) return 1;     // pull-up
    if (pin >= 27 && pin <= 33) return 1;   // the sound board's own pull-ups to 3.3 V
    return 0;                 // nothing connected reads low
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

// ---- Timer4: what D6 (OC4A) and D7 (OC4B) do
static void timer4_outputs(Cause cause);
static void timer2_changed();

} // namespace fake

using namespace fake;

// ------------------------------------------------------------------ registers
static void hook8_t2(fake::Reg8 &r);
static void hook8_t4(fake::Reg8 &);
static void hook16_t4(fake::Reg16 &);

// Values as the core's init() leaves them (wiring.c, Mega): Timer2 and Timer4 in
// 8-bit phase correct PWM at clk/64, no outputs connected, no interrupts.
fake::Reg8  TCCR2A{_BV(WGM20), hook8_t2}, TCCR2B{_BV(CS22), hook8_t2}, TCNT2{0, hook8_t2}, OCR2A{0, hook8_t2},
            OCR2B{0, hook8_t2}, TIMSK2{0, hook8_t2}, TIFR2{0, hook8_t2}, ASSR{0, hook8_t2};
fake::Reg8  TCCR4A{_BV(WGM40), hook8_t4}, TCCR4B{_BV(CS41) | _BV(CS40), hook8_t4}, TCCR4C{0, hook8_t4};
fake::Reg16 TCNT4{0, hook16_t4}, ICR4{0, hook16_t4}, OCR4A{0, hook16_t4}, OCR4B{0, hook16_t4}, OCR4C{0, hook16_t4};

static void hook8_t2(fake::Reg8 &r)
{
    not_in_callback("wrote a Timer2 register");
    if (&r == &TIFR2) {                       // writing 1 clears a flag; flags read back as 0
        if (r.v & _BV(OCF2A)) fake::tick.pending = false;
        r.v = 0;
    }
    fake::timer2_changed();
    notify();
}
static void hook8_t4(fake::Reg8 &)   { not_in_callback("wrote a Timer4 register"); fake::timer4_outputs(fake::C_TIMER); notify(); }
static void hook16_t4(fake::Reg16 &) { not_in_callback("wrote a Timer4 register"); fake::timer4_outputs(fake::C_TIMER); notify(); }

namespace fake {

// Timer2's prescaler table (it differs from the other timers): CS22:0 = 1..7 -> 1, 8, 32, 64, 128, 256, 1024.
static uint32_t t2_prescale(uint8_t cs)
{
    static const uint32_t p[8] = {0, 1, 8, 32, 64, 128, 256, 1024};
    return p[cs & 7];
}

static void timer2_changed()
{
    uint8_t  wgm = (uint8_t)((TCCR2A.v & 3) | ((TCCR2B.v & _BV(WGM22)) ? 4 : 0));
    uint32_t pre = t2_prescale(TCCR2B.v);
    bool     on  = pre != 0 && (TIMSK2.v & _BV(OCIE2A));
    uint64_t counts;
    switch (wgm) {
    case 2:  counts = (uint64_t)OCR2A.v + 1; break;               // CTC, TOP = OCR2A
    case 1:  counts = 510; break;                                  // phase correct 8-bit: one match per 510 counts
    case 5:  counts = 2ull * (OCR2A.v ? OCR2A.v : 1); break;       // phase correct, TOP = OCR2A
    case 7:  counts = (uint64_t)OCR2A.v + 1; break;                // fast PWM, TOP = OCR2A
    default: counts = 256; break;                                  // normal, fast PWM 8-bit
    }
    uint64_t period = counts * pre;
    if (!on) {
        tick.active = false;
        return;
    }
    // (re)start from now: a register write resets the phase, as setting TCNT2 = 0 does
    tick.active     = true;
    tick.period_cyc = period;
    tick.due_cyc    = now_us * 16 + period;
    tick.started_us = now_us;
    tick.starts++;
}

static void set_pwm(uint8_t pin, bool pwm, uint32_t on, uint32_t period, double hz, Cause cause)
{
    PinState &p = pins[pin];
    bool was = p.pwm;
    uint32_t was_on = p.on_counts;
    p.pwm = pwm;
    if (pwm) {
        p.on_counts = on;
        p.period_counts = period;
        p.pwm_hz = hz;
        if (p.ddr && (!was || was_on != on)) log_event(pin, K_PWM, cause, (int)on);
    } else {
        p.on_counts = 0;
        if (was && p.ddr) log_event(pin, K_LEVEL, cause, p.port ? 1 : 0);
    }
}

// What the two pins do, from TCCR4A/B, ICR4 and OCR4A/B (ATmega2560 datasheet, 17.9.3 fast PWM).
static void timer4_outputs(Cause cause)
{
    uint8_t  wgm = (uint8_t)((TCCR4A.v & 3) | ((TCCR4B.v >> 1) & 0xC));   // WGM43:0
    static const uint32_t pres[8] = {0, 1, 8, 64, 256, 1024, 0, 0};
    uint32_t pre = pres[TCCR4B.v & 7];
    uint32_t top;
    bool     fast = false, known = true;
    switch (wgm) {
    case 14: top = ICR4.v;  fast = true; break;
    case 15: top = OCR4A.v; fast = true; break;
    case 5:  top = 0xFF;    fast = true; break;
    case 6:  top = 0x1FF;   fast = true; break;
    case 7:  top = 0x3FF;   fast = true; break;
    case 1:  top = 0xFF;  break;          // phase correct 8-bit (the core's set-up)
    case 2:  top = 0x1FF; break;
    case 3:  top = 0x3FF; break;
    case 10: top = ICR4.v; break;
    case 11: top = OCR4A.v; break;
    default: top = 0xFFFF; known = false; break;
    }
    for (int ch = 0; ch < 2; ch++) {
        uint8_t pin = ch == 0 ? 6 : 7;
        uint8_t com = ch == 0 ? (TCCR4A.v >> 6) & 3 : (TCCR4A.v >> 4) & 3;
        uint16_t ocr = ch == 0 ? OCR4A.v : OCR4B.v;
        if (com == 0 || com == 1) {           // disconnected (1 = toggle on match: only on A in some modes; treated as off)
            set_pwm(pin, false, 0, 0, 0, cause);
            continue;
        }
        uint32_t period = fast ? top + 1 : 2 * top;
        uint32_t on;
        if (pre == 0 || !known || top == 0) {
            on = 0;                           // timer stopped / not a PWM mode: treat the output as stuck low
        } else if (fast) {
            on = ocr >= top ? period : (uint32_t)ocr + 1;     // non-inverting: HIGH from BOTTOM to the match
        } else {
            on = ocr >= top ? period : 2u * ocr;              // phase correct: HIGH while the count is below OCR
        }
        if (com == 3) on = period - on;       // inverting
        double hz = (pre && period) ? 16e6 / pre / period : 0;
        set_pwm(pin, true, on, period, hz, cause);
    }
}

} // namespace fake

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
    deliver_pending();
}

// ------------------------------------------------------------------ pins
static void pin_changed(uint8_t pin)
{
    if (pin >= 27 && pin <= 33) sfx::on_line_change(pin);
}

// As the AVR core (wiring_digital.c): INPUT clears DDR and PORT, INPUT_PULLUP
// clears DDR and sets PORT, OUTPUT sets DDR and keeps PORT as it was.
void pinMode(uint8_t pin, uint8_t mode)
{
    if (pin >= NUM_PINS) bad_pin(pin, "pinMode");
    not_in_callback("called pinMode()");
    PinState &p = pins[pin];
    p.modeCalls++;
    bool was_out = p.ddr;
    if (p.mode != (int)mode) log_event(pin, K_MODE, C_PINMODE, (int)mode);
    p.mode = (int)mode;
    if (mode == OUTPUT) {
        p.ddr = true;
        if (!was_out) {
            if (p.pwm) log_event(pin, K_PWM, C_PINMODE, (int)p.on_counts);
            else       log_event(pin, K_LEVEL, C_PINMODE, p.port ? 1 : 0);
        }
    } else {
        p.ddr  = false;
        p.port = (mode == INPUT_PULLUP);
    }
    guard_check(pin, mode == INPUT_PULLUP ? "set INPUT_PULLUP" : mode == OUTPUT ? "made an output" : "set INPUT");
    pin_changed(pin);
    notify();
}

static bool timer_pin(uint8_t pin) { return pin == 6 || pin == 7; }

// As the AVR core: a pin on a timer is first let go by the timer (turnOffPWM
// clears its COM bits), then the PORT bit is set or cleared (on an input that
// switches the pull-up).
void digitalWrite(uint8_t pin, uint8_t val)
{
    if (pin >= NUM_PINS) bad_pin(pin, "digitalWrite");
    not_in_callback("called digitalWrite()");
    PinState &p = pins[pin];
    p.writeCalls++;
    if (timer_pin(pin)) {
        uint8_t mask = pin == 6 ? (uint8_t)(_BV(COM4A1) | _BV(COM4A0)) : (uint8_t)(_BV(COM4B1) | _BV(COM4B0));
        if (TCCR4A.v & mask) TCCR4A = TCCR4A.v & (uint8_t)~mask;
    }
    bool level = val != LOW;
    if (p.port != level) {
        p.port = level;
        if (p.ddr && !p.pwm) log_event(pin, K_LEVEL, C_DIGITALWRITE, level ? 1 : 0);
    }
    guard_check(pin, level ? "written HIGH" : "written LOW");
    pin_changed(pin);
    notify();
}

int digitalRead(uint8_t pin)
{
    if (pin >= NUM_PINS) bad_pin(pin, "digitalRead");
    pins[pin].readCalls++;
    if (timer_pin(pin)) {
        uint8_t mask = pin == 6 ? (uint8_t)(_BV(COM4A1) | _BV(COM4A0)) : (uint8_t)(_BV(COM4B1) | _BV(COM4B0));
        if (TCCR4A.v & mask) { not_in_callback("read a PWM pin"); TCCR4A = TCCR4A.v & (uint8_t)~mask; }
    }
    int level = input_level(pin);
    if (read_hook) read_hook(pin, level);
    return level ? HIGH : LOW;
}

// 10-bit, 5 V reference. Only A0 (the sound board's ACT, 3.3 V high) is modelled.
int analogRead(uint8_t pin)
{
    if (pin < 54) pin += 54;                  // analogRead(0) means A0, as in the core
    if (pin >= NUM_PINS) bad_pin(pin, "analogRead");
    not_in_callback("called analogRead()");
    pins[pin].analogReadCalls++;
    advance(112);                             // one conversion: 13 ADC clocks at 125 kHz
    if (pin == 54) return sfx::act_low() ? 4 : 675;
    return 0;
}

void analogWrite(uint8_t pin, int val)
{
    if (pin >= NUM_PINS) bad_pin(pin, "analogWrite");
    not_in_callback("called analogWrite()");
    pins[pin].analogWriteCalls++;
    // The sketch does not use analogWrite(). Recorded as a plain level so a test sees it.
    pinMode(pin, OUTPUT);
    digitalWrite(pin, val > 127 ? HIGH : LOW);
}

// ------------------------------------------------------------------ EEPROM
EEPROMClass EEPROM;

static void eeprom_wait()
{
    if (now_us < g_eeprom_busy_until) advance(g_eeprom_busy_until - now_us);
}

uint8_t EEPROMClass::read(int idx)
{
    not_in_callback("read the EEPROM");
    if (idx < 0 || idx >= 4096) { fprintf(stderr, "FAKE ERROR: EEPROM read at %d\n", idx); exit(3); }
    eeprom_wait();
    return eeprom[idx];
}

void EEPROMClass::write(int idx, uint8_t val)
{
    not_in_callback("wrote the EEPROM");
    if (idx < 0 || idx >= 4096) { fprintf(stderr, "FAKE ERROR: EEPROM write at %d\n", idx); exit(3); }
    eeprom_wait();
    if (eeprom_writes_left == 0) { eeprom_lost_writes++; return; }
    if (eeprom_writes_left > 0) eeprom_writes_left--;
    eeprom[idx] = val;
    eeprom_writes[idx]++;
    eeprom_write_count++;
    g_eeprom_busy_until = now_us + 3400;      // the write runs on by itself for 3.4 ms
}

void EEPROMClass::update(int idx, uint8_t val)
{
    if (read(idx) != val) write(idx, val);
}

// ------------------------------------------------------------------ Serial (USB)
FakeSerial Serial;
static std::string g_line;

static size_t emit(const char *s)
{
    not_in_callback("printed on Serial");
    g_line += s;
    return strlen(s);
}
size_t FakeSerial::print(const char *s)                { return emit(s); }
size_t FakeSerial::print(char c)                       { char b[2] = {c, 0}; return emit(b); }
size_t FakeSerial::print(unsigned char v, int)         { return print((unsigned long)v); }
size_t FakeSerial::print(int v, int)                   { return print((long)v); }
size_t FakeSerial::print(unsigned int v, int)          { return print((unsigned long)v); }
size_t FakeSerial::print(long v, int)                  { char b[32]; snprintf(b, sizeof b, "%ld", v); return emit(b); }
size_t FakeSerial::print(unsigned long v, int)         { char b[32]; snprintf(b, sizeof b, "%lu", v); return emit(b); }
size_t FakeSerial::print(double v, int)                { char b[48]; snprintf(b, sizeof b, "%.2f", v); return emit(b); }
size_t FakeSerial::println()
{
    not_in_callback("printed on Serial");
    serial_lines++;
    if (trace) fprintf(stderr, "[%12.3f s] %s\n", now_us / 1e6, g_line.c_str());
    if (serial_log.size() < 200000) serial_log.push_back(g_line);
    g_line.clear();
    return 2;
}

// ------------------------------------------------------------------ Serial1 (the sound board)
FakeSerial1 Serial1;
void   FakeSerial1::begin(unsigned long b) { sfx::uart_begun = true; sfx::baud = b; }
void   FakeSerial1::end()                  { sfx::uart_begun = false; }
int    FakeSerial1::available()            { not_in_callback("used Serial1"); return sfx::mega_rx_available(); }
int    FakeSerial1::peek()                 { return sfx::mega_rx_peek(); }
int    FakeSerial1::read()                 { not_in_callback("used Serial1"); return sfx::mega_rx_read(); }
void   FakeSerial1::flush()                { sfx::mega_flush(); }
size_t FakeSerial1::write(uint8_t c)       { not_in_callback("used Serial1"); sfx::mega_tx(c); return 1; }
size_t FakeSerial1::print(const char *s)   { size_t n = 0; while (*s) n += write((uint8_t)*s++); return n; }
size_t FakeSerial1::print(long v, int)          { char b[24]; snprintf(b, sizeof b, "%ld", v); return print(b); }
size_t FakeSerial1::print(unsigned long v, int) { char b[24]; snprintf(b, sizeof b, "%lu", v); return print(b); }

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
    pinMode((uint8_t)rings[_index].pin, OUTPUT);
    digitalWrite((uint8_t)rings[_index].pin, LOW);
}

void Adafruit_NeoPixel::setBrightness(uint8_t b)
{
    Ring &r = rings[_index];
    r.brightness = b;
    r.brightness_history.push_back(b);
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

// On AVR the library sends the data with interrupts off (about 30 us per pixel):
// a tick that falls due meanwhile runs late, when they come back on.
void Adafruit_NeoPixel::show()
{
    Ring &r = rings[_index];
    not_in_callback("sent data to a light ring");
    r.shown_raw = r.staged_raw;
    r.shown     = r.staged;
    r.shows++;
    notify();
    g_quiet_hold++;
    irq_off_depth++;
    advance((uint64_t)show_irq_off_us_per_pixel * r.n);
    irq_off_depth--;
    g_quiet_hold--;
    deliver_pending();
    uint64_t rest = show_cost_us_per_pixel > show_irq_off_us_per_pixel
                        ? (uint64_t)(show_cost_us_per_pixel - show_irq_off_us_per_pixel) * r.n : 0;
    uint64_t stall = stall_next_show_us;
    stall_next_show_us = 0;
    if (rest + stall) advance(rest + stall);
}

uint16_t Adafruit_NeoPixel::numPixels() const { return (uint16_t)rings[_index].n; }
