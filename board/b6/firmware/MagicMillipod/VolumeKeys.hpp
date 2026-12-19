#pragma once
#include <stdint.h>
#include "Config.hpp"

// Turns the staff VOL+ and VOL- buttons into volume steps.
// Each press is one step. A button held for VOLUME_REPEAT_DELAY_MS repeats,
// one step every VOLUME_REPEAT_EVERY_MS, until it is let go. Both held: nothing.
// Where the volume may go (the cap) is decided by SoundBoard, not here.
class VolumeKeys {
public:
    // Call once per loop() pass. pressed = a new press was taken from the
    // button (ButtonManager), down = the button is held now.
    // Returns +1 or -1 for one step, 0 for none.
    int8_t Update(uint32_t nowMs, bool upPressed, bool upDown, bool dnPressed, bool dnDown)
    {
        if (upDown && dnDown)
        {
            _held = 0;
            return 0;
        }
        if (upPressed && !dnDown)
            return Start(+1, nowMs);
        if (dnPressed && !upDown)
            return Start(-1, nowMs);
        if ((_held > 0 && !upDown) || (_held < 0 && !dnDown))
            _held = 0;
        if (_held != 0 && (int32_t)(nowMs - _nextMs) >= 0)
        {
            _nextMs = nowMs + VOLUME_REPEAT_EVERY_MS;
            return _held;
        }
        return 0;
    }

private:
    int8_t Start(int8_t dir, uint32_t nowMs)
    {
        _held   = dir;
        _nextMs = nowMs + VOLUME_REPEAT_DELAY_MS;
        return dir;
    }

    int8_t   _held   = 0;
    uint32_t _nextMs = 0;
};
