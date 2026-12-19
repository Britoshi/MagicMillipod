#pragma once
#include <Arduino.h>
#include "Config.hpp"

#define Sound SoundBoard::Instance()

// The Adafruit Audio FX sound board (product 2217).
//
// SOUND_MODE == SOUND_SERIAL (default): commands over Serial1 at 9600 baud.
//   UG is pulled LOW for good, so every reset starts the board in serial mode.
//   Tracks: "#N". Volume: "+" / "-", answered with the new level ("00ddd").
//   The board has no "set volume" or "read volume" command, so after each
//   reset the level is found by one step DOWN (it can never make it louder)
//   and then stepped to the wanted level, before any track plays.
//
// SOUND_MODE == SOUND_PINS (fallback): the board's own trigger and volume pins,
//   each pulled LOW for a moment. See the BENCH-UNKNOWN notes in Config.hpp.
//
// All seven control pins are PULL LOW ONLY (SfxLine.hpp).
class SoundBoard {
public:
    static SoundBoard &Instance()
    {
        static SoundBoard instance;
        return instance;
    }

    SoundBoard(const SoundBoard &) = delete;
    SoundBoard &operator=(const SoundBoard &) = delete;

    // Power-up: the control pins to their resting state, the serial port open,
    // `level` = the volume to use (Settings::RestoreVolume()). No reset yet.
    void Begin(uint8_t level);

    // Resets the board, waits for it to start, then sets its volume.
    // Blocks: about 1.5 s when the board answers (up to about 4 s if it does not).
    void Restart();

    // Plays TRACK_INTRO, TRACK_PRESENTATION or TRACK_EXIT.
    void PlayTrack(uint8_t track);

    // One volume step: +1 up, -1 down. Never above VOLUME_MAX, never below VOLUME_MIN.
    void StepVolume(int8_t dir);

    // Every loop() pass: saves the volume once it has been still for VOLUME_SAVE_AFTER_MS.
    void Poll(uint32_t nowMs);

    // The level staff chose (what is saved).
    uint8_t Volume() const { return _target; }

    // The board's ACT line says a track is playing.
    bool IsPlaying();

private:
    SoundBoard() = default;

#if SOUND_MODE == SOUND_SERIAL
    void Send(const char *text);
    void DrainNow();
    void DrainFor(uint16_t ms);
    bool WaitForBanner();
    int  ReadVolumeReply(uint16_t timeoutMs);
    bool WaitForEcho(char c, uint16_t timeoutMs);
    int  SendStep(int8_t dir);
    void SyncVolume();
    void SetBlind();
    void StepDownToCap();
#else
    void Pulse(uint8_t pin, uint16_t lowMs, uint16_t highMs);
#endif
    void LogVolume(const __FlashStringHelper *what);

    uint8_t  _target      = VOLUME_DEFAULT;    // the level staff chose
    uint8_t  _level       = VOLUME_BOARD_TOP;  // the board's level: exact while _sure, otherwise the most it can be
    bool     _sure        = false;
    bool     _volumeSet   = false;             // the volume has been set since the last reset
    bool     _dirty       = false;             // changed and not yet saved
    uint32_t _changedAtMs = 0;
};
