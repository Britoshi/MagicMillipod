#pragma once
#include <Arduino.h>
#include "Hal.hpp"

#define UVLight     DimmedLight::UV()
#define FridgeLight DimmedLight::Fridge()

// A light dimmed by Timer4: the UV (D6) or the fridge LED (D7).
// Brightness 0.0 = off, 1.0 = full. HIGH on the pin = light on. Anything above 0.0 starts at the
// count where this light first shows (Config.hpp): 0.0 -> off, just above -> that count, 1.0 -> full.
class DimmedLight {
public:
    static DimmedLight &UV()
    {
        static DimmedLight instance(Hal::DIM_UV, UV_FIRST_LIGHT_COUNTS);
        return instance;
    }
    static DimmedLight &Fridge()
    {
        static DimmedLight instance(Hal::DIM_FRIDGE, FRIDGE_FIRST_LIGHT_COUNTS);
        return instance;
    }

    DimmedLight(const DimmedLight &) = delete;
    DimmedLight &operator=(const DimmedLight &) = delete;

    void SetBrightness(float brightness)
    {
        if (!(brightness > 0.0f)) brightness = 0.0f;     // also catches NaN
        if (brightness > 1.0f) brightness = 1.0f;
        // counts on out of DIM_PERIOD_COUNTS (640 at 25 kHz), rounded to the nearest: off, or from
        // the first count that shows, in a straight line, to full
        uint32_t on = 0;
        if (brightness > 0.0f)
            on = _firstCounts + (uint32_t)(brightness * (float)(Hal::DIM_PERIOD_COUNTS - _firstCounts) + 0.5f);
        Hal::DimmerSet(_channel, on);
        // Log only the changes that matter (off, on, full): a fade has hundreds of steps.
        uint8_t state = on == 0 ? 0 : (on >= Hal::DIM_PERIOD_COUNTS ? 2 : 1);
        if (state != _loggedState)
        {
            _loggedState = state;
            Serial.print(_channel == Hal::DIM_UV ? F("[UV] ") : F("[Fridge] "));
            Serial.println(state == 0 ? F("off") : (state == 2 ? F("full") : F("on")));
        }
        _brightness = brightness;
    }

    float Brightness() const { return _brightness; }

private:
    DimmedLight(uint8_t channel, uint16_t firstCounts) : _channel(channel), _firstCounts(firstCounts) {}
    uint8_t  _channel;
    uint16_t _firstCounts;             // where this light first shows
    float    _brightness  = 0.0f;
    uint8_t  _loggedState = 0;
};
