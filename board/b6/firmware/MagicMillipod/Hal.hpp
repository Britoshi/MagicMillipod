#pragma once
#include <Arduino.h>
#include "Config.hpp"

// The only code that touches the Mega's timer registers.
//
// Timer4 dims the UV light (D6, OC4A) and the fridge LED (D7, OC4B): fast PWM
// with ICR4 as TOP (mode 14), prescaler 1, one frequency (DIM_PWM_HZ) for both.
// HIGH = light on. Off is the pin driven LOW with the timer let go of it.
//
// Timer2 makes the 1 ms button tick: CTC, 16 MHz / 64 / 250 = 1 kHz.
// Timer0 (millis, delay) is not touched.
namespace Hal {

const uint8_t DIM_UV     = 0;   // D6, OC4A
const uint8_t DIM_FRIDGE = 1;   // D7, OC4B

// One period of the dimming PWM is DIM_PWM_TOP + 1 timer counts.
const uint32_t DIM_PERIOD_COUNTS = (uint32_t)DIM_PWM_TOP + 1UL;

// Both lights off, Timer4 set up. Call once, early in setup().
void DimmerBegin();

// onCounts = for how many of the DIM_PERIOD_COUNTS counts of each period the light is on.
// 0 = off (pin LOW), DIM_PERIOD_COUNTS = fully on (pin HIGH all the time). Larger values count as fully on;
// anything above 0 but below DUTY_MIN is raised to DUTY_MIN, so a 1-count pulse is never made.
void DimmerSet(uint8_t channel, uint32_t onCounts);

// The counts last set by DimmerSet() (what the light is doing, without reading registers).
uint32_t DimmerOnCounts(uint8_t channel);

// Starts the 1 ms tick. onTick runs inside the Timer2 interrupt every millisecond.
const uint8_t  TICK_PRESCALER = 64;
const uint16_t TICK_COUNTS    = (uint16_t)(F_CPU / TICK_PRESCALER / 1000UL);   // 250
static_assert(F_CPU / TICK_PRESCALER / 1000UL == 250UL, "the button tick assumes a 16 MHz Mega");
void TickBegin(void (*onTick)());

} // namespace Hal
