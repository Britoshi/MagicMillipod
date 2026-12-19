#pragma once
#include <Arduino.h>
#include <pico/time.h>
#include "DebouncedButton.hpp"

#define Buttons ButtonManager::Instance()

// The visitor button and the staff button.
//
// Both pins are sampled every millisecond by a repeating timer of the Pico
// SDK, not by loop(). So a press is seen whatever loop() is doing, also while
// it sits in the 1 s sound board reset. loop() only picks up the result.
//
// The timer callback runs as an interrupt. It reads the two pins and updates
// a few small variables, nothing else: no Serial, no LEDs, no flash.
// loop() reads those variables with interrupts held off for an instant.
class ButtonManager {
public:
    static const int32_t SAMPLE_PERIOD_US = 1000;

    // A sample that comes sooner than this after the one before is not
    // counted. The SDK makes up for timer calls it could not make in time
    // (interrupts are off while the visit count is written to flash) by
    // calling several times in a row; those calls all see the same instant.
    static const uint32_t MIN_SAMPLE_GAP_US = 900;

    static ButtonManager &Instance()
    {
        static ButtonManager instance;
        return instance;
    }

    ButtonManager(const ButtonManager &) = delete;
    ButtonManager &operator=(const ButtonManager &) = delete;

    void Begin(uint8_t visitorPin, uint8_t staffPin)
    {
        _visitor.Begin(visitorPin);
        _staff.Begin(staffPin);

        // Negative time: one call every SAMPLE_PERIOD_US, start to start.
        _timerRunning = add_repeating_timer_us(-(int64_t)SAMPLE_PERIOD_US, OnTimer, this, &_timer);
        if (!_timerRunning)
            Serial.println("[Buttons] No timer free: the buttons are read once per loop() pass instead");
    }

    // Call once per loop() pass. Does nothing while the timer is running;
    // without a timer this is where the buttons are sampled.
    void Poll()
    {
        if (!_timerRunning)
            SampleBoth();
    }

    bool UsingTimer() const { return _timerRunning; }

    // True once per visitor press.
    bool TakeVisitorPress()
    {
        noInterrupts();
        bool pressed = _visitor.TakePress();
        interrupts();
        return pressed;
    }

    // True once when the staff button is let go. heldMs = how long it was down.
    bool TakeStaffRelease(uint32_t &heldMs)
    {
        noInterrupts();
        bool released = _staff.TakeRelease(heldMs);
        interrupts();
        return released;
    }

    // Call at the instant the white "press me" light comes on. Whatever was
    // pressed or let go before this instant is forgotten, including a visitor
    // press that is still being debounced: only a press that begins with the
    // light on can start a show.
    void ForgetEarlierPresses()
    {
        noInterrupts();
        _visitor.ForgetPress();
        _staff.ForgetRelease();
        interrupts();
    }

private:
    ButtonManager() = default;

    // Timer interrupt. Keep it this small.
    static bool OnTimer(repeating_timer_t *timer)
    {
        static_cast<ButtonManager *>(timer->user_data)->SampleBoth();
        return true;    // keep the timer running
    }

    void SampleBoth()
    {
        uint32_t nowUs = micros();
        if (_sampled && (uint32_t)(nowUs - _lastSampleUs) < MIN_SAMPLE_GAP_US)
            return;     // a made-up call: the pins were sampled an instant ago
        _sampled      = true;
        _lastSampleUs = nowUs;

        uint32_t nowMs = millis();
        _visitor.Sample(nowMs);
        _staff.Sample(nowMs);
    }

    DebouncedButton   _visitor;
    DebouncedButton   _staff;
    repeating_timer_t _timer;
    bool              _timerRunning = false;
    volatile bool     _sampled      = false;
    volatile uint32_t _lastSampleUs = 0;
};
