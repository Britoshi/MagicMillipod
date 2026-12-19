#include "Hal.hpp"

namespace {
uint32_t g_onCounts[2] = {0, 0};
void (*volatile g_onTick)() = nullptr;
}

void Hal::DimmerBegin()
{
    // Pins LOW first, then outputs: the lights are off now and stay off until DimmerSet().
    // The PORT bit of D6 and D7 stays 0 for good; "on" is the timer driving the pin.
    digitalWrite(PIN_UV_PWM, LOW);
    pinMode(PIN_UV_PWM, OUTPUT);
    digitalWrite(PIN_FRIDGE_PWM, LOW);
    pinMode(PIN_FRIDGE_PWM, OUTPUT);

    // The Arduino core's init() left Timer4 running (8-bit phase correct PWM, clk/64), so every
    // register is written whole, not OR-ed into.
    TCCR4B = 0;                                       // stop the timer while it is set up
    TCCR4A = _BV(WGM41);                              // mode 14 (low bits); both outputs let go of their pins
    TCCR4C = 0;
    ICR4   = DIM_PWM_TOP;                             // TOP: DIM_PWM_HZ = 16 MHz / (TOP + 1)
    OCR4A  = 0;
    OCR4B  = 0;
    TCNT4  = 0;
    TCCR4B = _BV(WGM43) | _BV(WGM42) | _BV(CS40);     // mode 14 (fast PWM, TOP = ICR4), clk/1: running
    g_onCounts[0] = 0;
    g_onCounts[1] = 0;
}

void Hal::DimmerSet(uint8_t channel, uint32_t onCounts)
{
    if (channel > DIM_FRIDGE)
        return;
    if (onCounts > DIM_PERIOD_COUNTS)
        onCounts = DIM_PERIOD_COUNTS;
    if (onCounts != 0 && onCounts < DUTY_MIN)
        onCounts = DUTY_MIN;                          // never a 1-count pulse (Config.hpp)
    const uint8_t connect = (channel == DIM_UV) ? _BV(COM4A1) : _BV(COM4B1);
    if (onCounts == 0)
    {
        // Off: the timer lets go of the pin, which is then LOW (its PORT bit). OCR = 0 would not do:
        // in fast PWM it still gives a one-count spike every period (ATmega2560 datasheet 17.9.3).
        TCCR4A = TCCR4A & (uint8_t)~connect;
    }
    else
    {
        // Non-inverting fast PWM: the pin is HIGH from BOTTOM up to and including the compare match,
        // so OCR = n - 1 gives n counts on; OCR = TOP is HIGH all the time.
        const uint16_t ocr = (uint16_t)(onCounts - 1UL);
        if (channel == DIM_UV)
            OCR4A = ocr;
        else
            OCR4B = ocr;
        TCCR4A = TCCR4A | connect;                    // COM4x1:0 = 10, non-inverting
    }
    g_onCounts[channel] = onCounts;
}

uint32_t Hal::DimmerOnCounts(uint8_t channel)
{
    return channel <= DIM_FRIDGE ? g_onCounts[channel] : 0;
}

void Hal::TickBegin(void (*onTick)())
{
    g_onTick = onTick;
    noInterrupts();
    // The core's init() set Timer2 to 8-bit phase correct PWM, clk/64 (for analogWrite on D9/D10,
    // which this sketch does not use). Every register is written whole.
    TCCR2B = 0;                                       // stop
    TCCR2A = _BV(WGM21);                              // CTC, TOP = OCR2A, outputs let go of D9/D10
    TCNT2  = 0;
    OCR2A  = (uint8_t)(TICK_COUNTS - 1);              // 250 counts
    TIFR2  = _BV(OCF2A);                              // clear a stale compare flag (written as 1)
    TIMSK2 = _BV(OCIE2A);                             // compare match A interrupt on
    TCCR2B = _BV(CS22);                               // clk/64 (Timer2's table: CS22:0 = 100): 1 kHz
    interrupts();
}

// The 1 ms tick. Keep it small: it only calls the button sampler.
ISR(TIMER2_COMPA_vect)
{
    void (*f)() = g_onTick;
    if (f)
        f();
}
