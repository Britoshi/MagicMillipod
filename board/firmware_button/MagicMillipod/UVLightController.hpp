#pragma once
#include <Arduino.h>

#define UV_LIGHT_PIN 17
#define UVLight UVLightController::Instance()

class UVLightController {
public:
    static UVLightController &Instance()
    {
        static UVLightController instance;
        return instance;
    }

    UVLightController(const UVLightController &) = delete;
    UVLightController &operator=(const UVLightController &) = delete;

    void Begin()
    {
        pinMode(UV_LIGHT_PIN, OUTPUT);
        // PWM at 25 kHz, above hearing. Since board revision B.5 the UV light shares the 12 V adapter with
        // the amplifier, and at the old 1 kHz its switched current was heard as a whine in the speaker
        // during the fades (tests/sim/UV_AUDIO_NOISE.md). Same 0-255 range, so the brightness maths is unchanged.
        analogWriteFreq(25000);
        analogWriteRange(255);
        SetBrightness(0.0f);
    }

    // brightness: 0.0 = off, 1.0 = full power
    void SetBrightness(float brightness)
    {
        brightness = constrain(brightness, 0.0f, 1.0f);
        int duty = (int)(brightness * 255);
        if (duty != _lastDuty)
        {
            Serial.print("[UV] Brightness: ");
            Serial.print(brightness);
            Serial.print(" -> duty: ");
            Serial.println(duty);
            _lastDuty = duty;
        }
        analogWrite(UV_LIGHT_PIN, duty);
    }

private:
    UVLightController() = default;
    int _lastDuty = -1;
};
