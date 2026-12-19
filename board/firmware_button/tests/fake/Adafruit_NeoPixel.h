// Stand-in for the Adafruit NeoPixel library (1.15.5). It keeps the colours
// the sketch asks for, applies the brightness cap the same way the real
// library does ((value * (brightness + 1)) >> 8), and records every show().
#pragma once
#include <Arduino.h>

#define NEO_GRB    0x52
#define NEO_KHZ800 0x0000

typedef uint16_t neoPixelType;

class Adafruit_NeoPixel {
public:
    Adafruit_NeoPixel(uint16_t n, int16_t pin, neoPixelType type);
    void begin();
    void show();
    void clear();
    void setBrightness(uint8_t b);
    void setPixelColor(uint16_t n, uint32_t c);
    uint16_t numPixels() const;
    static uint32_t Color(uint8_t r, uint8_t g, uint8_t b)
    {
        return ((uint32_t)r << 16) | ((uint32_t)g << 8) | b;
    }

private:
    int _index; // slot in the fake's ring table
};
