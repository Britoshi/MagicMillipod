// Stand-in for the part of the Pico SDK's pico/time.h that the sketch uses:
// one repeating timer. Names and types as in the SDK (2.x, as shipped with
// arduino-pico 5.6.0). The timer is driven by the fake clock: see
// fake::advance() in FakeHost.h.
#pragma once
#include <stdint.h>

typedef int32_t alarm_id_t;
typedef struct alarm_pool alarm_pool_t;
typedef struct repeating_timer repeating_timer_t;
typedef bool (*repeating_timer_callback_t)(repeating_timer_t *rt);

struct repeating_timer {
    int64_t delay_us;
    alarm_pool_t *pool;
    alarm_id_t alarm_id;
    repeating_timer_callback_t callback;
    void *user_data;
};

// delay_us < 0: one call every -delay_us, start to start. delay_us > 0: the
// next call comes delay_us after the callback returns. Returns false if no
// timer could be made.
bool add_repeating_timer_us(int64_t delay_us, repeating_timer_callback_t callback, void *user_data, repeating_timer_t *out);
bool cancel_repeating_timer(repeating_timer_t *timer);
