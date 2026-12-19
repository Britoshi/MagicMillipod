#pragma once
#include <Arduino.h>
#include "Settings.hpp"

#define VisitCount VisitCounterManager::Instance()

// How many shows have started, kept in the EEPROM (Settings.hpp).
class VisitCounterManager {
public:
    static VisitCounterManager &Instance()
    {
        static VisitCounterManager instance;
        return instance;
    }

    VisitCounterManager(const VisitCounterManager &) = delete;
    VisitCounterManager &operator=(const VisitCounterManager &) = delete;

    void Begin()
    {
        _count = Settings::LoadVisits(_slot);
        Serial.print(F("[VisitCounter] Loaded count: "));
        Serial.println(_count);
    }

    void Increment()
    {
        _count++;
        Settings::SaveVisits(_count, _slot);
        Serial.print(F("[VisitCounter] Visit #"));
        Serial.println(_count);
    }

    uint32_t GetCount() const { return _count; }

private:
    VisitCounterManager() = default;
    uint32_t _count = 0;
    uint8_t  _slot  = 0;
};
