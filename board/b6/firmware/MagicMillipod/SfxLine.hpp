#pragma once
#include <Arduino.h>

// PULL LOW ONLY.
//
// The sound board runs at 3.3 V and its pins are not 5 V safe; the Mega is 5 V.
// Its RST, UG, Vol+, Vol- and T0..T2 pins may ONLY be pulled LOW or let go:
// OUTPUT LOW, or INPUT with no pull-up. Never digitalWrite HIGH (on an input
// that also turns on the Mega's pull-up to 5 V), never INPUT_PULLUP.
//
// Every access to those seven pins goes through these two functions, and
// nothing else in the sketch touches them.
namespace SfxLine {

// Pull the line LOW. The PORT bit is cleared first, so the pin can never
// drive HIGH, even for an instant, when it becomes an output.
inline void PullLow(uint8_t pin)
{
    digitalWrite(pin, LOW);
    pinMode(pin, OUTPUT);
}

// Let go of the line: the sound board's own 100k pull-up to 3.3 V takes it.
// The AVR core's pinMode(INPUT) also clears the PORT bit: no pull-up to 5 V.
inline void Release(uint8_t pin)
{
    pinMode(pin, INPUT);
}

} // namespace SfxLine
