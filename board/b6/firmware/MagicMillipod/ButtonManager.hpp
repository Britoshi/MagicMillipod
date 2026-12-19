#pragma once
#include <Arduino.h>
#include "Config.hpp"
#include "DebouncedButton.hpp"
#include "Hal.hpp"

#define Buttons ButtonManager::Instance()

// The four buttons: visitor, staff, and the staff VOL+ and VOL- under the lid.
//
// All four pins are sampled every millisecond by the Timer2 interrupt (Hal),
// not by loop(). So a press is seen whatever loop() is doing, also while it
// sits in the sound board's restart.
//
// The interrupt reads the four pins and updates a few small variables, nothing
// else: no Serial, no LEDs, no EEPROM. loop() reads those variables with
// interrupts held off for an instant.
//
// On the Mega a tick cannot be lost to a burst of catch-up calls (B.5's Pico
// timer could): when interrupts are off, the timer's compare flag stays set and
// the interrupt runs ONCE as soon as they are on again. A late tick is one
// sample; several ticks missed in one long hold-off are one sample.
class ButtonManager {
public:
    static ButtonManager &Instance()
    {
        static ButtonManager instance;
        return instance;
    }

    ButtonManager(const ButtonManager &) = delete;
    ButtonManager &operator=(const ButtonManager &) = delete;

    void Begin()
    {
        _visitor.Begin(PIN_VISITOR_BUTTON);
        _staff.Begin(PIN_STAFF_BUTTON);
        _volUp.Begin(PIN_VOL_UP);
        _volDn.Begin(PIN_VOL_DN);
        Hal::TickBegin(OnTick);      // the 1 ms tick
    }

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

    // True once per VOL+ (VOL-) press.
    bool TakeVolUpPress()
    {
        noInterrupts();
        bool pressed = _volUp.TakePress();
        interrupts();
        return pressed;
    }
    bool TakeVolDnPress()
    {
        noInterrupts();
        bool pressed = _volDn.TakePress();
        interrupts();
        return pressed;
    }

    // True while VOL+ (VOL-) is held down (debounced).
    bool VolUpDown()
    {
        noInterrupts();
        bool down = _volUp.IsDown();
        interrupts();
        return down;
    }
    bool VolDnDown()
    {
        noInterrupts();
        bool down = _volDn.IsDown();
        interrupts();
        return down;
    }

    // Call at the instant the white "press me" light comes on. Whatever was
    // pressed or let go before this instant is forgotten, including a visitor
    // press that is still being debounced: only a press that begins with the
    // light on can start a show. (The VOL buttons are not touched.)
    void ForgetEarlierPresses()
    {
        noInterrupts();
        _visitor.ForgetPress();
        _staff.ForgetRelease();
        interrupts();
    }

private:
    ButtonManager() = default;

    // Runs inside the Timer2 interrupt. Keep it this small.
    static void OnTick()
    {
        Instance().SampleAll();      // constructed before the tick was started (Begin)
    }

    void SampleAll()
    {
        uint32_t nowMs = millis();
        _visitor.Sample(nowMs);
        _staff.Sample(nowMs);
        _volUp.Sample(nowMs);
        _volDn.Sample(nowMs);
    }

    DebouncedButton _visitor;
    DebouncedButton _staff;
    DebouncedButton _volUp;
    DebouncedButton _volDn;
};
