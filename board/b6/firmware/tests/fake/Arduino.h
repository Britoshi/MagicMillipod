// Fake Arduino layer for running the MagicMillipod sketch on a computer.
// It keeps the names and types of the real Arduino AVR core (arduino:avr 1.8.8,
// Mega 2560) for everything the sketch uses, and records what the sketch does
// to pins, timer registers, Serial1 and the EEPROM.
// Time is a fake clock: it only moves when the sketch waits (delay() and
// friends, a light ring's show(), an EEPROM write, a full serial buffer) or
// when the test harness steps it between loop() passes.
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>

#define F_CPU 16000000UL

#define HIGH 0x1
#define LOW  0x0
#define INPUT        0x0
#define OUTPUT       0x1
#define INPUT_PULLUP 0x2

#define LED_BUILTIN 13
static const uint8_t A0 = 54;

typedef bool    boolean;
typedef uint8_t byte;

#define _BV(bit) (1 << (bit))
#define constrain(amt, low, high) ((amt) < (low) ? (low) : ((amt) > (high) ? (high) : (amt)))

// Flash strings: on the host they are plain strings.
class __FlashStringHelper;
#define F(s)    (reinterpret_cast<const __FlashStringHelper *>(s))
#define PSTR(s) (s)
#define PROGMEM
#define strstr_P(a, b) strstr((a), (b))

void pinMode(uint8_t pin, uint8_t mode);
void digitalWrite(uint8_t pin, uint8_t val);
int  digitalRead(uint8_t pin);
int  analogRead(uint8_t pin);
void analogWrite(uint8_t pin, int val);

// On the Mega "unsigned long" is 32 bits. On this computer it is 64 bits, so
// the fake returns a value that has already wrapped at 2^32, as on the board.
unsigned long millis();
unsigned long micros();
void delay(unsigned long ms);
void delayMicroseconds(unsigned int us);

// cli() / sei(). The fake counts nesting so a test can see interrupts left off.
void noInterrupts();
void interrupts();

// ------------------------------------------------------------------ timer registers
// Each is an object that tells the fake when the sketch writes it.
namespace fake {
struct Reg8 {
    uint8_t v;
    void (*hook)(Reg8 &);
    operator uint8_t() const { return v; }
    Reg8 &operator=(unsigned x) { v = (uint8_t)x; if (hook) hook(*this); return *this; }
    Reg8 &operator=(const Reg8 &o) { return *this = (unsigned)o.v; }
    Reg8 &operator|=(unsigned x) { return *this = (unsigned)(v | x); }
    Reg8 &operator&=(unsigned x) { return *this = (unsigned)(v & x); }
};
struct Reg16 {
    uint16_t v;
    void (*hook)(Reg16 &);
    operator uint16_t() const { return v; }
    Reg16 &operator=(unsigned x) { v = (uint16_t)x; if (hook) hook(*this); return *this; }
    Reg16 &operator=(const Reg16 &o) { return *this = (unsigned)o.v; }
};
}
extern fake::Reg8  TCCR2A, TCCR2B, TCNT2, OCR2A, OCR2B, TIMSK2, TIFR2, ASSR;
extern fake::Reg8  TCCR4A, TCCR4B, TCCR4C;
extern fake::Reg16 TCNT4, ICR4, OCR4A, OCR4B, OCR4C;

// bit numbers, as in avr/iomxx0_1.h
#define WGM20 0
#define WGM21 1
#define COM2B0 4
#define COM2B1 5
#define COM2A0 6
#define COM2A1 7
#define CS20 0
#define CS21 1
#define CS22 2
#define WGM22 3
#define TOIE2 0
#define OCIE2A 1
#define OCIE2B 2
#define TOV2 0
#define OCF2A 1
#define OCF2B 2
#define WGM40 0
#define WGM41 1
#define COM4C0 2
#define COM4C1 3
#define COM4B0 4
#define COM4B1 5
#define COM4A0 6
#define COM4A1 7
#define CS40 0
#define CS41 1
#define CS42 2
#define WGM42 3
#define WGM43 4

// Interrupt service routines: the fake calls the one for Timer2 compare A.
#define ISR(vector) extern "C" void vector(void)
#define TIMER2_COMPA_vect fake_isr_TIMER2_COMPA
#define TIMER2_COMPB_vect fake_isr_TIMER2_COMPB
#define TIMER2_OVF_vect   fake_isr_TIMER2_OVF

// ------------------------------------------------------------------ Serial (USB, the debug log)
class FakeSerial {
public:
    void begin(unsigned long) {}
    size_t print(const __FlashStringHelper *s) { return print(reinterpret_cast<const char *>(s)); }
    size_t print(const char *s);
    size_t print(char c);
    size_t print(unsigned char v, int = 10);
    size_t print(int v, int = 10);
    size_t print(unsigned int v, int = 10);
    size_t print(long v, int = 10);
    size_t print(unsigned long v, int = 10);
    size_t print(double v, int = 2);
    size_t println();
    template <class T> size_t println(const T &v) { size_t n = print(v); return n + println(); }
    size_t println(const char *s) { size_t n = print(s); return n + println(); }
    size_t println(const __FlashStringHelper *s) { size_t n = print(s); return n + println(); }
};
extern FakeSerial Serial;

// ------------------------------------------------------------------ Serial1 (the sound board)
// 9600 baud: each byte takes 1.04 ms on the wire. 64-byte transmit and receive
// buffers, as HardwareSerial on the Mega.
class FakeSerial1 {
public:
    void begin(unsigned long baud);
    void end();
    int  available();
    int  peek();
    int  read();
    void flush();
    size_t write(uint8_t c);
    size_t print(const __FlashStringHelper *s) { return print(reinterpret_cast<const char *>(s)); }
    size_t print(const char *s);
    size_t print(char c) { return write((uint8_t)c); }
    size_t print(unsigned char v, int = 10) { return print((unsigned long)v); }
    size_t print(int v, int = 10) { return print((long)v); }
    size_t print(unsigned int v, int = 10) { return print((unsigned long)v); }
    size_t print(long v, int = 10);
    size_t print(unsigned long v, int = 10);
    size_t println() { return print("\r\n"); }
    template <class T> size_t println(const T &v) { size_t n = print(v); return n + println(); }
    explicit operator bool() const { return true; }
};
extern FakeSerial1 Serial1;
