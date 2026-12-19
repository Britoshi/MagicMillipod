#pragma once
#include <Arduino.h>
#include <stdint.h>

// ============================================================================
// MagicMillipod, board B.6 on an ELEGOO Mega 2560 R3.
// Every pin, and every setting the owner or the bench may want to change, is
// in this one file.
//
// The pins follow b6/design/PINS.md. That file is the master: change a pin
// there first, then here.
// ============================================================================

// ---------------------------------------------------------------- pins (PINS.md)
const uint8_t PIN_VISITOR_BUTTON = 2;    // BTN_IN     visitor button, LOW = pressed
const uint8_t PIN_STAFF_BUTTON   = 3;    // STAFF_BTN  staff button (SW1 on the board, J8 remote), LOW = pressed
const uint8_t PIN_UV_PWM         = 6;    // UV_PWM     UV dimming, Timer4 channel A (OC4A). HIGH = light on
const uint8_t PIN_FRIDGE_PWM     = 7;    // FRIDGE_PWM fridge LED dimming, Timer4 channel B (OC4B). HIGH = light on
const uint8_t PIN_RING1          = 22;   // RING1_DATA outside LED ring
const uint8_t PIN_RING2          = 23;   // RING2_DATA inside LED ring
const uint8_t PIN_RING3          = 24;   // RING3_DATA the light beside the visitor button
const uint8_t PIN_VOL_UP         = 25;   // VOL_UP     staff VOL+ button, LOW = pressed
const uint8_t PIN_VOL_DN         = 26;   // VOL_DN     staff VOL- button, LOW = pressed
// The sound board's own pins. PULL LOW ONLY: see SfxLine.hpp.
const uint8_t PIN_SFX_RST        = 27;   // SFX_RST    reset
const uint8_t PIN_SFX_UG         = 28;   // SFX_UG     mode: LOW at reset = serial (UART) mode
const uint8_t PIN_SFX_VOLUP      = 29;   // SFX_VOLUP  the board's Vol+ pin (pins mode only)
const uint8_t PIN_SFX_VOLDN      = 30;   // SFX_VOLDN  the board's Vol- pin (pins mode only)
const uint8_t PIN_SFX_T0         = 31;   // SFX_T0     trigger 0 (pins mode only)
const uint8_t PIN_SFX_T1         = 32;   // SFX_T1     trigger 1 (pins mode only)
const uint8_t PIN_SFX_T2         = 33;   // SFX_T2     trigger 2 (pins mode only)
const uint8_t PIN_DIP1           = 35;   // DIP1..DIP4 SW2 positions 1-4, switch to GND (spare, no function)
const uint8_t PIN_DIP2           = 36;
const uint8_t PIN_DIP3           = 37;
const uint8_t PIN_DIP4           = 38;
const uint8_t PIN_SFX_ACT        = A0;   // SFX_ACT    the sound board's ACT: LOW while a track plays, 3.3 V high
// Serial1 (D18 TX1 -> SFX_RX, D19 RX1 <- SFX_TX) talks to the sound board. Serial (USB) is the debug log.

// ---------------------------------------------------------------- the show
const uint32_t INTRO_MS        = 52000UL;    // Introduction
const uint32_t PRESENTATION_MS = 121000UL;   // Presentation (UV)
const uint32_t EXIT_MS         = 10000UL;    // ExitRoom
const uint32_t STAFF_LONG_PRESS_MS = 1000UL; // staff button held this long or longer: back to Idle

// ---------------------------------------------------------------- fridge LED (D7) and UV (D6)
// When the fridge LED shows the fridge "how it looks normally for 30 seconds before going into the UV show":
#define FRIDGE_LAST_30S_OF_INTRO          1   // (a) the last 30 s of the Introduction; UV timing as before
#define FRIDGE_FIRST_30S_OF_PRESENTATION  2   // (b) the first 30 s of the Presentation; the UV starts 30 s later
#ifndef FRIDGE_SCHEDULE
#define FRIDGE_SCHEDULE FRIDGE_LAST_30S_OF_INTRO
#endif
#if FRIDGE_SCHEDULE != FRIDGE_LAST_30S_OF_INTRO && FRIDGE_SCHEDULE != FRIDGE_FIRST_30S_OF_PRESENTATION
#error "FRIDGE_SCHEDULE must be FRIDGE_LAST_30S_OF_INTRO or FRIDGE_FIRST_30S_OF_PRESENTATION"
#endif

constexpr float FRIDGE_ON_S   = 30.0f;   // how long the fridge is shown, from the start of its fade-in to the start of its fade-out
constexpr float FRIDGE_FADE_S = 2.0f;    // fade in, and fade out, each this long

// UV in the Presentation, in seconds from the start of the Presentation. Up 0 -> full over UV_RAMP_S,
// held, then down to 0 over UV_FADE_S. As B.5: full at 10 s, falling from 80 s, off at 90 s.
constexpr float UV_RAMP_S                  = 10.0f;
constexpr float UV_FADE_AFTER_RAMP_START_S = 80.0f;
constexpr float UV_FADE_S                  = 10.0f;
#if FRIDGE_SCHEDULE == FRIDGE_FIRST_30S_OF_PRESENTATION
constexpr float UV_RAMP_START_S = FRIDGE_ON_S;     // (b): the UV starts as the fridge LED begins to fade out
#else
constexpr float UV_RAMP_START_S = 0.0f;            // (a): as B.5
#endif
constexpr float UV_FADE_START_S = UV_RAMP_START_S + UV_FADE_AFTER_RAMP_START_S;
// (a): the fridge LED comes on this long into the Introduction.
constexpr float FRIDGE_INTRO_ON_AT_S = (float)INTRO_MS / 1000.0f - FRIDGE_ON_S;   // 22 s
static_assert(FRIDGE_INTRO_ON_AT_S >= 0.0f, "the fridge's 30 s must fit in the Introduction");
static_assert(UV_FADE_START_S + UV_FADE_S <= 120.0f, "the UV must be off by 120 s, inside the 121 s Presentation");

// Dimming PWM for BOTH lights (Timer4, one frequency). 25 kHz for now; the circuit step sets the final value.
// TOP and the number of brightness steps follow from it: 25 kHz -> TOP 639 (640 steps), 4 kHz -> 3999, 1 kHz -> 15999.
const uint32_t DIM_PWM_HZ  = 25000UL;
const uint16_t DIM_PWM_TOP = (uint16_t)(F_CPU / DIM_PWM_HZ - 1UL);
static_assert(F_CPU / DIM_PWM_HZ - 1UL >= 99UL, "DIM_PWM_HZ too high: fewer than 100 brightness steps");
static_assert(F_CPU / DIM_PWM_HZ - 1UL <= 65534UL, "DIM_PWM_HZ too low for Timer4 with prescaler 1");

// Brightness in counts. One count = the pin HIGH for one timer clock (62.5 ns) of each period, so n counts is a
// pulse of n x 62.5 ns. (The compare register holds n - 1 for that: see Hal::DimmerSet.)
// The shortest pulse ever given to either light: 0 (off) or at least this, never 1, because the MOSFETs' 1-count
// pulse varies from board to board (b6/design/decisions.md 6.1 and 13; confirmed by the circuit simulation, 17.3).
const uint16_t DUTY_MIN = 2;    // 125 ns
// Where each light first shows. A fade up jumps from off to this count and rises to full; a fade down runs to it
// and then goes off. BENCH: both come from the circuit simulation, which ASSUMES the strip's lead (5 uH for the
// UV). Set them on the bench with the real strips and leads; a measured gamma table has the last word.
const uint16_t UV_FIRST_LIGHT_COUNTS     = 13;
const uint16_t FRIDGE_FIRST_LIGHT_COUNTS = 2;
static_assert(UV_FIRST_LIGHT_COUNTS >= DUTY_MIN && UV_FIRST_LIGHT_COUNTS <= DIM_PWM_TOP, "UV_FIRST_LIGHT_COUNTS: DUTY_MIN..DIM_PWM_TOP");
static_assert(FRIDGE_FIRST_LIGHT_COUNTS >= DUTY_MIN && FRIDGE_FIRST_LIGHT_COUNTS <= DIM_PWM_TOP, "FRIDGE_FIRST_LIGHT_COUNTS: DUTY_MIN..DIM_PWM_TOP");

// ---------------------------------------------------------------- sound board (Adafruit 2217)
#define SOUND_SERIAL 1   // serial (UART) mode: Serial1, 9600 baud. Default.
#define SOUND_PINS   2   // fallback: the board's own trigger and volume pins (GPIO mode)
#ifndef SOUND_MODE
#define SOUND_MODE SOUND_SERIAL
#endif
#if SOUND_MODE != SOUND_SERIAL && SOUND_MODE != SOUND_PINS
#error "SOUND_MODE must be SOUND_SERIAL or SOUND_PINS"
#endif

// The three tracks. In pins mode these are the trigger pins T0, T1, T2 (files T00, T01, T02), as B.5.
// In serial mode "#N" plays the board's N-th file IN THE ORDER THE BOARD LISTS ITS FILES (its "L" command),
// not by name. BENCH: check with "L" that the order is T00, T01, T02 (copy them onto the board in that
// order), or change these three numbers.
const uint8_t TRACK_INTRO        = 0;
const uint8_t TRACK_PRESENTATION = 1;
const uint8_t TRACK_EXIT         = 2;

const uint32_t SFX_BAUD = 9600UL;
// End of a serial command. Adafruit's guide writes "\n"; Adafruit's own Arduino library sends "\r\n".
// BENCH: if the board ignores the commands, make this "\r\n".
#define SFX_EOL "\n"
const uint16_t SFX_RESET_PULSE_MS   = 10;    // RST held low this long (Adafruit's library: 10 ms)
const uint16_t SFX_BOOT_TIMEOUT_MS  = 2000;  // wait this long at most for the "Adafruit FX Sound Board" line
const uint16_t SFX_SETTLE_MS        = 300;   // after that line, the rest of the start-up text is read and dropped for this long
const uint16_t SFX_REPLY_TIMEOUT_MS = 100;   // wait this long at most for the answer to + or -
const uint16_t SFX_ECHO_TIMEOUT_MS  = 50;    // wait this long at most for the echo of = (pause) or > (resume)
const uint16_t SFX_BLIND_STEP_MS    = 10;    // gap between volume commands when the board does not answer
// A new track is asked for while the last one still plays (ACT low): the board is then in "play mode",
// where Adafruit lists only = > q t s, so "#N" may be ignored. The track is stopped first ("q"), waiting
// this long at most for ACT to go high.
const uint16_t SFX_STOP_TIMEOUT_MS  = 200;
// SFX_ACT is read with analogRead, against half of 3.3 V, so the 3.3 V high is no problem (a digitalRead
// needs 3.0 V for HIGH: only 0.3 V of margin). Below this count = a track is playing.
const uint16_t SFX_ACT_PLAYING_BELOW = 338;  // 1.65 V of the 5 V reference

// Pins mode only. BENCH-UNKNOWN: Adafruit states neither the volume step of one press of the board's
// Vol+/Vol- pins nor the board's power-up volume. The code assumes one pulse = one step of 2 (as in
// serial mode) and that SFX_PINS_PULSES_TO_FLOOR pulses on Vol- reach the floor from anywhere.
const uint16_t SFX_PINS_BOOT_MS          = 1000;  // after the reset, wait this long before using the pins
const uint16_t SFX_PINS_TRIGGER_MS       = 125;   // a track: its trigger pin held low this long
const uint16_t SFX_PINS_VOL_PULSE_MS     = 15;    // a volume step: Vol+ or Vol- held low this long
const uint16_t SFX_PINS_VOL_GAP_MS       = 15;    // then let go this long
const uint8_t  SFX_PINS_PULSES_TO_FLOOR  = 102;   // 204 / 2

// ---------------------------------------------------------------- volume (serial mode: 0..204 in steps of 2)
const uint8_t VOLUME_BOARD_TOP = 204;   // the board's loudest
const uint8_t VOLUME_STEP      = 2;     // one + or - on the board
const uint8_t VOLUME_MAX       = 160;   // THE CAP. The code never sets the board louder, whatever is pressed or stored. Set by ear at the exhibit.
const uint8_t VOLUME_MIN       = 0;     // the floor
const uint8_t VOLUME_DEFAULT   = 100;   // used when the EEPROM holds no valid volume (new board, corrupt record)
static_assert(VOLUME_MAX <= VOLUME_BOARD_TOP && VOLUME_MAX % VOLUME_STEP == 0, "VOLUME_MAX: 0..204, even");
static_assert(VOLUME_MIN <= VOLUME_MAX && VOLUME_MIN % VOLUME_STEP == 0, "VOLUME_MIN: 0..VOLUME_MAX, even");
static_assert(VOLUME_DEFAULT >= VOLUME_MIN && VOLUME_DEFAULT <= VOLUME_MAX && VOLUME_DEFAULT % VOLUME_STEP == 0, "VOLUME_DEFAULT: MIN..MAX, even");

// Adafruit lists + and - as idle-mode commands. Whether they work while a track plays is a bench test.
#define VOLUME_STEP_DIRECT        1   // (a) send + or - as they are. Default.
#define VOLUME_PAUSE_STEP_RESUME  2   // (b) while a track plays: pause (=), step, resume (>)
#ifndef VOLUME_WHILE_PLAYING
#define VOLUME_WHILE_PLAYING VOLUME_STEP_DIRECT
#endif
#if VOLUME_WHILE_PLAYING != VOLUME_STEP_DIRECT && VOLUME_WHILE_PLAYING != VOLUME_PAUSE_STEP_RESUME
#error "VOLUME_WHILE_PLAYING must be VOLUME_STEP_DIRECT or VOLUME_PAUSE_STEP_RESUME"
#endif

const uint16_t VOLUME_SAVE_AFTER_MS   = 3000;  // saved to EEPROM once the level has been still this long
const uint16_t VOLUME_REPEAT_DELAY_MS = 500;   // a VOL button held this long starts repeating
const uint16_t VOLUME_REPEAT_EVERY_MS = 150;   // then one step this often (0 -> 160 in about 12 s)

// ---------------------------------------------------------------- EEPROM layout (4 KB on the Mega)
const uint16_t EE_VOLUME_ADDR  = 0;      // 3 bytes: magic, level, check
const uint8_t  EE_VOLUME_MAGIC = 0xB6;
const uint16_t EE_VISITS_ADDR  = 16;     // EE_VISIT_SLOTS records of 5 bytes (count, check), written in turn
const uint8_t  EE_VISIT_SLOTS  = 32;     // spreads the wear: each cell is written once every 32 visits
