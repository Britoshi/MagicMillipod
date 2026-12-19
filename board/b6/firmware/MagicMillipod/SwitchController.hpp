#pragma once
#include <Arduino.h>
#include "Config.hpp"

#define Switches SwitchController::Instance()

// The four DIP switches (SW2, D35..D38, switch to GND, internal pull-ups).
// Spare: read once at power-up and written to the log, no other function yet.
class SwitchController {
public:
    static SwitchController &Instance()
    {
        static SwitchController instance;
        return instance;
    }

    SwitchController(const SwitchController &) = delete;
    SwitchController &operator=(const SwitchController &) = delete;

    void Begin()
    {
        for (uint8_t i = 0; i < 4; i++)
            pinMode(_pins[i], INPUT_PULLUP);
        delayMicroseconds(100);              // let the pull-ups charge the lines
        _bits = 0;
        Serial.print(F("[DIP] 1-4:"));
        for (uint8_t i = 0; i < 4; i++)
        {
            bool on = digitalRead(_pins[i]) == LOW;
            if (on) _bits |= (uint8_t)(1 << i);
            Serial.print(on ? F(" ON") : F(" off"));
        }
        Serial.println();
    }

    // As read at power-up. index 0..3 = DIP1..DIP4.
    bool IsOn(uint8_t index) const
    {
        if (index > 3) return false;
        return (_bits >> index) & 1;
    }

private:
    SwitchController() = default;
    uint8_t _pins[4] = { PIN_DIP1, PIN_DIP2, PIN_DIP3, PIN_DIP4 };
    uint8_t _bits = 0;
};
