#pragma once

// The level (0..1) of a light that is off until `onAt`, rises in a straight
// line to full over `rise` seconds, stays full until `offAt`, then falls in a
// straight line to off over `fall` seconds. All times in seconds from the start
// of the state. A light that never falls: give offAt beyond the state's end.
inline float Envelope(float t, float onAt, float rise, float offAt, float fall)
{
    float up   = (rise > 0.0f) ? (t - onAt) / rise : (t >= onAt ? 1.0f : 0.0f);
    float down = (fall > 0.0f) ? 1.0f - (t - offAt) / fall : (t < offAt ? 1.0f : 0.0f);
    float v    = up < down ? up : down;
    if (v < 0.0f) return 0.0f;
    if (v > 1.0f) return 1.0f;
    return v;
}
