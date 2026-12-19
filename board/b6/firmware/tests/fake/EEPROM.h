// Stand-in for the AVR core's EEPROM library (arduino:avr 1.8.8, EEPROM 2.0):
// the Mega's 4 KB of EEPROM, blank (0xFF) unless a test fills it.
// A write takes 3.4 ms; like eeprom_write_byte() the next EEPROM access waits
// for it to finish (with interrupts ON). update() writes only a byte that differs.
#pragma once
#include <stdint.h>

class EEPROMClass {
public:
    uint8_t read(int idx);
    void    write(int idx, uint8_t val);
    void    update(int idx, uint8_t val);
    uint16_t length() { return 4096; }
};
extern EEPROMClass EEPROM;
