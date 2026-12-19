#include "SoundBoard.hpp"
#include "SfxLine.hpp"
#include "Settings.hpp"
#include <string.h>

void SoundBoard::Begin(uint8_t level)
{
    _target = level;
    // All seven lines: pulled LOW or let go, nothing else (SfxLine.hpp).
#if SOUND_MODE == SOUND_SERIAL
    SfxLine::PullLow(PIN_SFX_UG);          // serial mode at the next reset
#else
    SfxLine::Release(PIN_SFX_UG);          // pins (GPIO) mode at the next reset
#endif
    SfxLine::Release(PIN_SFX_RST);
    SfxLine::Release(PIN_SFX_VOLUP);
    SfxLine::Release(PIN_SFX_VOLDN);
    SfxLine::Release(PIN_SFX_T0);
    SfxLine::Release(PIN_SFX_T1);
    SfxLine::Release(PIN_SFX_T2);
    pinMode(PIN_SFX_ACT, INPUT);           // 3.3 V signal: input, no pull-up, read with analogRead
#if SOUND_MODE == SOUND_SERIAL
    Serial1.begin(SFX_BAUD);
    Serial.println(F("[Sound] serial mode"));
#else
    Serial.println(F("[Sound] pins mode"));
#endif
    int act = analogRead(PIN_SFX_ACT);
    Serial.print(F("[Sound] ACT (A0) reads "));
    Serial.print(act);
    Serial.print(F(" of 1023: "));
    Serial.println(act < (int)SFX_ACT_PLAYING_BELOW ? F("playing") : F("not playing"));
}

bool SoundBoard::IsPlaying()
{
    return analogRead(PIN_SFX_ACT) < (int)SFX_ACT_PLAYING_BELOW;
}

void SoundBoard::Poll(uint32_t nowMs)
{
    if (_dirty && (uint32_t)(nowMs - _changedAtMs) >= VOLUME_SAVE_AFTER_MS)
    {
        Settings::SaveVolume(_target);
        _dirty = false;
        LogVolume(F("saved"));
    }
}

void SoundBoard::LogVolume(const __FlashStringHelper *what)
{
    Serial.print(F("[Volume] "));
    Serial.print(what);
    Serial.print(F(" "));
    Serial.println((unsigned)_target);
}

#if SOUND_MODE == SOUND_SERIAL
// ============================================================== serial mode

void SoundBoard::Send(const char *text)
{
    Serial1.print(text);
}

void SoundBoard::DrainNow()
{
    while (Serial1.available() > 0)
        Serial1.read();
}

void SoundBoard::DrainFor(uint16_t ms)
{
    uint32_t start = millis();
    while ((uint32_t)(millis() - start) < ms)
    {
        if (Serial1.read() < 0)
            delayMicroseconds(250);
    }
}

// Reads lines until one holds "Adafruit FX Sound Board", for SFX_BOOT_TIMEOUT_MS at most.
bool SoundBoard::WaitForBanner()
{
    char line[40];
    uint8_t n = 0;
    uint32_t start = millis();
    while ((uint32_t)(millis() - start) < SFX_BOOT_TIMEOUT_MS)
    {
        int c = Serial1.read();
        if (c < 0)
        {
            delayMicroseconds(250);
            continue;
        }
        if (c == '\r' || c == '\n')
        {
            line[n] = 0;
            if (strstr_P(line, PSTR("Adafruit FX Sound Board")) != nullptr)
                return true;
            n = 0;
            continue;
        }
        if (n < sizeof(line) - 1)
            line[n++] = (char)c;
    }
    return false;
}

// The answer to + or -: exactly five digits ("00ddd"), at most 204, then a line end.
// Returns the level, or -1 if no such line came within timeoutMs. Other lines are skipped.
int SoundBoard::ReadVolumeReply(uint16_t timeoutMs)
{
    char line[6];
    uint8_t n = 0;
    bool tooLong = false;
    uint32_t start = millis();
    while ((uint32_t)(millis() - start) < timeoutMs)
    {
        int c = Serial1.read();
        if (c < 0)
        {
            delayMicroseconds(250);
            continue;
        }
        if (c == '\r')
            continue;
        if (c == '\n')
        {
            if (n == 5 && !tooLong)
            {
                int v = 0;
                bool digits = true;
                for (uint8_t i = 0; i < 5; i++)
                {
                    if (line[i] < '0' || line[i] > '9') { digits = false; break; }
                    v = v * 10 + (line[i] - '0');
                }
                if (digits && v <= VOLUME_BOARD_TOP)
                    return v;
            }
            n = 0;
            tooLong = false;
            continue;
        }
        if (n < 5) line[n++] = (char)c;
        else       tooLong = true;
    }
    return -1;
}

bool SoundBoard::WaitForEcho(char want, uint16_t timeoutMs)
{
    uint32_t start = millis();
    while ((uint32_t)(millis() - start) < timeoutMs)
    {
        int c = Serial1.read();
        if (c == want)
            return true;
        if (c < 0)
            delayMicroseconds(250);
    }
    return false;
}

// One + or -. Returns the level the board answers with, or -1.
int SoundBoard::SendStep(int8_t dir)
{
    DrainNow();
    Send(dir > 0 ? "+" SFX_EOL : "-" SFX_EOL);
    return ReadVolumeReply(SFX_REPLY_TIMEOUT_MS);
}

// The board answered with a level above the cap: step it down at once.
void SoundBoard::StepDownToCap()
{
    for (uint8_t i = 0; _sure && _level > VOLUME_MAX && i < VOLUME_BOARD_TOP / VOLUME_STEP + 2; i++)
    {
        int r = SendStep(-1);
        if (r < 0)
            _sure = false;            // _level stays the most it can be (above the cap): no + until the next reset
        else
            _level = (uint8_t)r;
    }
}

// No (sensible) answer: 102 steps down reach 0 from anywhere, then up to the wanted level.
// Never louder than where it started, or than the wanted level.
void SoundBoard::SetBlind()
{
    Serial.println(F("[Sound] no answer to the volume commands: setting the volume blind"));
    for (uint8_t i = 0; i < VOLUME_BOARD_TOP / VOLUME_STEP; i++)
    {
        Send("-" SFX_EOL);
        delay(SFX_BLIND_STEP_MS);
    }
    for (uint8_t i = 0; i < _target / VOLUME_STEP; i++)
    {
        Send("+" SFX_EOL);
        delay(SFX_BLIND_STEP_MS);
    }
    DrainNow();
    _level = _target;
    _sure  = false;
}

// After a reset: find the level with one step DOWN, then step to the wanted level.
void SoundBoard::SyncVolume()
{
    _sure  = false;
    _level = VOLUME_BOARD_TOP;
    int r = SendStep(-1);
    if (r < 0)
    {
        SetBlind();
    }
    else
    {
        _level = (uint8_t)r;
        _sure  = true;
        for (uint8_t i = 0; i < VOLUME_BOARD_TOP / VOLUME_STEP + 2; i++)
        {
            int8_t dir;
            if (_level > _target)                           dir = -1;
            else if (_level + VOLUME_STEP <= (int)_target)  dir = +1;
            else                                            break;
            r = SendStep(dir);
            if (r < 0)
            {
                SetBlind();
                break;
            }
            _level = (uint8_t)r;
        }
    }
    _volumeSet = true;
    Serial.print(F("[Sound] volume "));
    Serial.print((unsigned)_level);
    Serial.println(_sure ? F(" (board's answer)") : F(" (not confirmed)"));
}

void SoundBoard::Restart()
{
    _volumeSet = false;
    SfxLine::PullLow(PIN_SFX_UG);          // (already low since Begin(); serial mode at this reset)
    SfxLine::PullLow(PIN_SFX_RST);
    delay(SFX_RESET_PULSE_MS);
    SfxLine::Release(PIN_SFX_RST);
    DrainNow();
    if (WaitForBanner())
        DrainFor(SFX_SETTLE_MS);           // the rest of its start-up text
    else
        Serial.println(F("[Sound] no \"Adafruit FX Sound Board\" line after the reset; carrying on"));
    SyncVolume();
}

void SoundBoard::PlayTrack(uint8_t track)
{
    if (!_volumeSet)
        SyncVolume();                      // never a track before the volume is set
    if (IsPlaying())
    {
        // still playing the last track: stop it first, or "#N" may be ignored
        Send("q");
        uint32_t start = millis();
        while (IsPlaying() && (uint32_t)(millis() - start) < SFX_STOP_TIMEOUT_MS)
            delay(1);
    }
    DrainNow();
    Serial1.print('#');
    Serial1.print((unsigned)track);
    Serial1.print(SFX_EOL);
    Serial.print(F("[Sound] track "));
    Serial.println((unsigned)track);
}

void SoundBoard::StepVolume(int8_t dir)
{
    if (dir > 0)
    {
        // THE CAP: neither the wanted level nor the most the board can be at may pass VOLUME_MAX
        if (_target + VOLUME_STEP > VOLUME_MAX || _level + VOLUME_STEP > VOLUME_MAX)
        {
            LogVolume(F("at the cap"));
            return;
        }
        _target = (uint8_t)(_target + VOLUME_STEP);
    }
    else
    {
        if (_target < VOLUME_MIN + VOLUME_STEP)
        {
            LogVolume(F("at the floor"));
            return;
        }
        _target = (uint8_t)(_target - VOLUME_STEP);
    }
    _dirty       = true;
    _changedAtMs = millis();

    bool paused = false;
#if VOLUME_WHILE_PLAYING == VOLUME_PAUSE_STEP_RESUME
    if (IsPlaying())
    {
        DrainNow();
        Send("=");                         // pause
        WaitForEcho('=', SFX_ECHO_TIMEOUT_MS);
        paused = true;
    }
#endif
    int r = SendStep(dir);
    if (r >= 0 && _sure)
    {
        // Every earlier step was answered, so this answer is to this step.
        _level = (uint8_t)r;
        StepDownToCap();
        if (_sure)
            _target = _level;              // the board's answer is what is heard
    }
    else
    {
        // No answer, or an answer that may be a late one to an EARLIER step (once
        // one answer has been missed they cannot be told apart). As far as the cap
        // is concerned a + was heard and a - was not, and the board is never taken
        // to be quieter than it said. Sure again after the next restart.
        if (dir > 0)
            _level = (uint8_t)(_level + VOLUME_STEP);
        if (r > (int)_level)
            _level = (uint8_t)r;
        _sure = false;
    }
    if (paused)
    {
        Send(">");                         // resume
        WaitForEcho('>', SFX_ECHO_TIMEOUT_MS);
    }
    LogVolume(F("now"));
}

#else
// ============================================================== pins mode

void SoundBoard::Pulse(uint8_t pin, uint16_t lowMs, uint16_t highMs)
{
    SfxLine::PullLow(pin);
    delay(lowMs);
    SfxLine::Release(pin);
    delay(highMs);
}

// BENCH-UNKNOWN: the board's power-up volume and the step of one pin pulse. This takes the level
// to the floor with SFX_PINS_PULSES_TO_FLOOR pulses on Vol-, then up with one pulse per VOLUME_STEP.
void SoundBoard::Restart()
{
    _volumeSet = false;
    SfxLine::Release(PIN_SFX_UG);
    SfxLine::PullLow(PIN_SFX_RST);
    delay(SFX_RESET_PULSE_MS);
    SfxLine::Release(PIN_SFX_RST);
    delay(SFX_PINS_BOOT_MS);
    for (uint8_t i = 0; i < SFX_PINS_PULSES_TO_FLOOR; i++)
        Pulse(PIN_SFX_VOLDN, SFX_PINS_VOL_PULSE_MS, SFX_PINS_VOL_GAP_MS);
    for (uint8_t i = 0; i < _target / VOLUME_STEP; i++)
        Pulse(PIN_SFX_VOLUP, SFX_PINS_VOL_PULSE_MS, SFX_PINS_VOL_GAP_MS);
    _level     = _target;
    _sure      = false;
    _volumeSet = true;
    LogVolume(F("set by pins to"));
}

void SoundBoard::PlayTrack(uint8_t track)
{
    if (!_volumeSet)
        Restart();
    const uint8_t pins[3] = { PIN_SFX_T0, PIN_SFX_T1, PIN_SFX_T2 };
    if (track > 2)
        return;
    SfxLine::PullLow(pins[track]);
    delay(SFX_PINS_TRIGGER_MS);
    SfxLine::Release(pins[track]);
    Serial.print(F("[Sound] track "));
    Serial.println((unsigned)track);
}

void SoundBoard::StepVolume(int8_t dir)
{
    if (dir > 0)
    {
        // THE CAP
        if (_target + VOLUME_STEP > VOLUME_MAX || _level + VOLUME_STEP > VOLUME_MAX)
        {
            LogVolume(F("at the cap"));
            return;
        }
        _target = (uint8_t)(_target + VOLUME_STEP);
    }
    else
    {
        if (_target < VOLUME_MIN + VOLUME_STEP)
        {
            LogVolume(F("at the floor"));
            return;
        }
        _target = (uint8_t)(_target - VOLUME_STEP);
    }
    _dirty       = true;
    _changedAtMs = millis();
    Pulse(dir > 0 ? PIN_SFX_VOLUP : PIN_SFX_VOLDN, SFX_PINS_VOL_PULSE_MS, SFX_PINS_VOL_GAP_MS);
    _level = _target;
    LogVolume(F("now"));
}
#endif
