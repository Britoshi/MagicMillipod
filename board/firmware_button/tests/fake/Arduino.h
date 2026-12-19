// Fake Arduino layer for running the MagicMillipod sketch on a computer.
// It keeps the same names and types as the real core (arduino-pico 5.6.0)
// for everything the sketch uses, and records what the sketch does to pins.
// Time is a fake clock: it only moves when the sketch calls delay() (and
// friends) or when the test harness steps it between loop() passes.
#pragma once
#include <stdint.h>
#include <stddef.h>

typedef uint8_t pin_size_t;

typedef enum { LOW = 0, HIGH = 1, CHANGE = 2, FALLING = 3, RISING = 4 } PinStatus;

typedef enum {
    INPUT = 0x0, OUTPUT = 0x1, INPUT_PULLUP = 0x2, INPUT_PULLDOWN = 0x3,
    OUTPUT_2MA = 0x4, OUTPUT_4MA = 0x5, OUTPUT_8MA = 0x6, OUTPUT_12MA = 0x7
} PinMode;

#define LED_BUILTIN 25

#define constrain(amt, low, high) ((amt) < (low) ? (low) : ((amt) > (high) ? (high) : (amt)))

void pinMode(pin_size_t pin, PinMode mode);
void digitalWrite(pin_size_t pin, PinStatus val);
PinStatus digitalRead(pin_size_t pin);
void analogWrite(pin_size_t pin, int val);
void analogWriteFreq(uint32_t freq);
void analogWriteRange(uint32_t range);

// On the Pico "unsigned long" is 32 bits. On this computer it is 64 bits, so
// the fake returns a value that has already wrapped at 2^32, as on the board.
unsigned long millis();
unsigned long micros();
void delay(unsigned long ms);
void delayMicroseconds(unsigned int us);
unsigned long pulseIn(uint8_t pin, uint8_t state, unsigned long timeout = 1000000L);

// Interrupts off / on again (they nest, as in the real core). While they are
// off the fake timer does not call; the calls it missed come when they are
// switched on again.
void noInterrupts();
void interrupts();

class FakeSerial {
public:
    void begin(unsigned long) {}
    size_t print(const char *s);
    size_t print(char c);
    size_t print(unsigned char v);
    size_t print(int v);
    size_t print(unsigned int v);
    size_t print(long v);
    size_t print(unsigned long v);
    size_t print(long long v);
    size_t print(unsigned long long v);
    size_t print(double v);
    size_t println();
    template <class T> size_t println(const T &v) { size_t n = print(v); return n + println(); }
    size_t println(const char *s) { size_t n = print(s); return n + println(); }
};
extern FakeSerial Serial;
