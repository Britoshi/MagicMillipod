#pragma once
#include <Arduino.h>

// One push button wired between a pin and GND (active low, internal pull-up).
//
// Sample() reads the pin once. ButtonManager calls it every millisecond from
// the Timer2 interrupt, so it does not matter what loop() is doing at the time.
// A tick that comes late (interrupts held off, e.g. while a light ring's data
// is sent) is still one sample; ticks merged into one (interrupts off for more
// than 1 ms) are one sample too: the rule counts samples, so a press then takes
// a sample or two longer to count, never less.
//
// The button's state changes only after DEBOUNCE_SAMPLES samples in a row at
// the new level. 39 LOW samples followed by one HIGH sample are nothing.
//
// A press and a release are kept ("latched") until loop() takes them. Each
// latch holds one event: a second press before the first is taken is not
// counted twice.
//
// Everything in here is used either from the timer callback or by
// ButtonManager with interrupts held off, never both at once.
class DebouncedButton {
public:
    static const uint8_t DEBOUNCE_SAMPLES = 40;

    void Begin(uint8_t pin)
    {
        _pin = pin;
        pinMode(_pin, INPUT_PULLUP);
        // Take the level as it is, with no event: a button already down at
        // power-on is not a press.
        _down = digitalRead(_pin) == LOW;
    }

    // One sample. nowMs = millis() at the time of the sample.
    void Sample(uint32_t nowMs)
    {
        bool raw = digitalRead(_pin) == LOW;

        if (raw == _down)
        {
            // the pin agrees with the button's state: nothing to debounce
            _run     = 0;
            _runVoid = false;
            return;
        }

        _run = _run + 1;
        if (_run < DEBOUNCE_SAMPLES)
            return;

        // DEBOUNCE_SAMPLES samples in a row at the new level: it is real.
        _down = raw;
        _run  = 0;
        bool counts = !_runVoid;
        _runVoid = false;

        if (_down)
        {
            _pressSeen = counts;
            _pressAtMs = nowMs;
            if (counts)
                _pressLatch = true;
        }
        else
        {
            if (_pressSeen)
            {
                // Press and release are both seen DEBOUNCE_SAMPLES late, so
                // the difference is how long the button was held.
                _heldMs       = (uint32_t)(nowMs - _pressAtMs);
                _releaseLatch = true;
            }
            _pressSeen = false;
        }
    }

    // True once per press.
    bool TakePress()
    {
        bool pressed = _pressLatch;
        _pressLatch = false;
        return pressed;
    }

    // True once per release of a press that was seen. heldMs = how long the
    // button was down.
    bool TakeRelease(uint32_t &heldMs)
    {
        bool released = _releaseLatch;
        _releaseLatch = false;
        heldMs = _heldMs;
        return released;
    }

    // Forget a press that has been latched, and one that is still being
    // debounced right now: it will give no event when it completes. The button
    // must be let go and pressed again.
    // Known limit: a press whose contacts are still bouncing at this instant
    // (first contact a few milliseconds ago) can count as a new press.
    void ForgetPress()
    {
        _pressLatch = false;
        if (!_down && _run > 0)
            _runVoid = true;
    }

    // Forget a release that has been latched.
    void ForgetRelease()
    {
        _releaseLatch = false;
    }

    // The debounced state now: true while the button is (counted as) down.
    bool IsDown() const { return _down; }

private:
    uint8_t           _pin          = 0;
    volatile bool     _down         = false;   // debounced state
    volatile uint8_t  _run          = 0;       // samples in a row that differ from _down
    volatile bool     _runVoid      = false;   // the change being debounced gives no event
    volatile bool     _pressSeen    = false;   // the press now held down was a counted one
    volatile bool     _pressLatch   = false;
    volatile bool     _releaseLatch = false;
    volatile uint32_t _pressAtMs    = 0;
    volatile uint32_t _heldMs       = 0;
};
