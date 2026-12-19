#pragma once
#include <Arduino.h>
#include <EEPROM.h>
#include "Config.hpp"

// What is kept across power cycles, in the Mega's own EEPROM (4 KB, about
// 100,000 writes per byte). Only EEPROM.update() writes: a byte that already
// holds the value is not written again.
//
// Volume: one record of 3 bytes at EE_VOLUME_ADDR: magic, level, check.
// Written only when the level has been still for a few seconds (SoundBoard).
//
// Visit count: EE_VISIT_SLOTS records of 5 bytes (count, 4 bytes, then a check
// byte) from EE_VISITS_ADDR. Each new count goes into the NEXT record, so each
// byte is written once every EE_VISIT_SLOTS visits. At power-up the valid
// record with the highest count wins. A record cut short by a power cut fails
// its check, so the one before it is used (at most one visit is lost).
namespace Settings {

const uint8_t VISIT_RECORD_BYTES = 5;

inline uint8_t VolumeCheck(uint8_t level) { return (uint8_t)(level ^ 0x5A); }

// True if the record is valid; level is then what it holds (not yet capped).
inline bool LoadVolume(uint8_t &level)
{
    uint8_t magic = EEPROM.read(EE_VOLUME_ADDR);
    uint8_t v     = EEPROM.read(EE_VOLUME_ADDR + 1);
    uint8_t check = EEPROM.read(EE_VOLUME_ADDR + 2);
    if (magic != EE_VOLUME_MAGIC || check != VolumeCheck(v))
        return false;
    level = v;
    return true;
}

inline void SaveVolume(uint8_t level)
{
    EEPROM.update(EE_VOLUME_ADDR + 1, level);
    EEPROM.update(EE_VOLUME_ADDR + 2, VolumeCheck(level));
    EEPROM.update(EE_VOLUME_ADDR, EE_VOLUME_MAGIC);
}

// The level to use at power-up: the saved one if valid, else VOLUME_DEFAULT;
// then brought inside VOLUME_MIN..VOLUME_MAX and onto the board's steps of 2.
inline uint8_t RestoreVolume()
{
    uint8_t level = 0;
    bool ok = LoadVolume(level);
    if (!ok)
        level = VOLUME_DEFAULT;
    int v = level;
    if (v > (int)VOLUME_MAX) v = VOLUME_MAX;
    v -= v % VOLUME_STEP;
    int floorLevel = VOLUME_MIN;
    if (v < floorLevel) v = floorLevel;
    uint8_t used = (uint8_t)v;
    Serial.print(F("[Volume] "));
    if (ok) { Serial.print(F("saved level ")); Serial.print((unsigned)level); }
    else    Serial.print(F("no valid saved level, default"));
    Serial.print(F(" -> using "));
    Serial.print((unsigned)used);
    Serial.print(F(" (cap "));
    Serial.print((unsigned)VOLUME_MAX);
    Serial.println(F(")"));
    return used;
}

inline uint16_t VisitSlotAddr(uint8_t slot) { return (uint16_t)(EE_VISITS_ADDR + (uint16_t)slot * VISIT_RECORD_BYTES); }

inline uint8_t VisitCheck(uint32_t count)
{
    uint8_t sum = (uint8_t)(count) + (uint8_t)(count >> 8) + (uint8_t)(count >> 16) + (uint8_t)(count >> 24);
    return (uint8_t)(sum ^ 0xA5);   // an erased (0xFF) or zeroed record does not pass
}

// The saved visit count (0 if none). slot = the record it came from.
inline uint32_t LoadVisits(uint8_t &slot)
{
    uint32_t best = 0;
    bool found = false;
    slot = EE_VISIT_SLOTS - 1;        // with nothing saved, the first count goes into record 0
    for (uint8_t s = 0; s < EE_VISIT_SLOTS; s++)
    {
        uint16_t a = VisitSlotAddr(s);
        uint32_t c = (uint32_t)EEPROM.read(a) | ((uint32_t)EEPROM.read(a + 1) << 8) |
                     ((uint32_t)EEPROM.read(a + 2) << 16) | ((uint32_t)EEPROM.read(a + 3) << 24);
        if (EEPROM.read(a + 4) != VisitCheck(c))
            continue;
        if (!found || c > best)
        {
            best  = c;
            slot  = s;
            found = true;
        }
    }
    return best;
}

// Writes count into the record after `slot`, and moves slot on to it.
inline void SaveVisits(uint32_t count, uint8_t &slot)
{
    slot = (uint8_t)((slot + 1) % EE_VISIT_SLOTS);
    uint16_t a = VisitSlotAddr(slot);
    EEPROM.update(a,     (uint8_t)(count));
    EEPROM.update(a + 1, (uint8_t)(count >> 8));
    EEPROM.update(a + 2, (uint8_t)(count >> 16));
    EEPROM.update(a + 3, (uint8_t)(count >> 24));
    EEPROM.update(a + 4, VisitCheck(count));      // the check byte last
}

} // namespace Settings
