// MagicMillipod exhibit controller, board B.6: ELEGOO Mega 2560 R3.
// Pins and settings: Config.hpp. What changed from B.5 (Raspberry Pi Pico): ../CHANGES.md.
#include "Config.hpp"
#include "Time.hpp"
#define Time TimeManager::Instance()
#include "Hal.hpp"
#include "Settings.hpp"
#include "VisitCounter.hpp"
#include "DimmedLight.hpp"
#include "NeoPixelController.hpp"
#include "SoundBoard.hpp"
#include "SwitchController.hpp"
#include "ButtonManager.hpp"
#include "VolumeKeys.hpp"
#include "StateMachine.hpp"

StateMachine *stateMachine = nullptr;
static VolumeKeys volumeKeys;

void setup()
{
    // At reset every pin is an input, so the sound board's lines are already let go
    // and the lights are off. Nothing here drives a sound-board line HIGH (SfxLine.hpp).
    Hal::DimmerBegin();                            // UV and fridge LED: off, Timer4 set up
    Serial.begin(115200);
    Serial.println(F("[MagicMillipod] B.6 (Mega 2560) starting"));
    pinMode(LED_BUILTIN, OUTPUT);
    Sound.Begin(Settings::RestoreVolume());        // UG pulled low, Serial1 open; the reset comes in Idle
    Buttons.Begin();                               // starts the 1 ms button tick (Timer2)
    Switches.Begin();                              // DIP switches: read once and logged
    NeoPixels.Begin();
    VisitCount.Begin();
    stateMachine = new StateMachine();             // enters Idle: sound board reset and volume set
    delay(3000);
}

void loop()
{
    uint32_t now = millis();
    Time.Update(now);

    // The buttons are sampled by the 1 ms tick (ButtonManager). loop() only
    // picks up what the tick has seen.

    // Visitor button: looked at only while the white "press me" light is on.
    // One new press starts the show.
    if (stateMachine->WaitingForPress() && Buttons.TakeVisitorPress())
        stateMachine->StartShow();

    // Staff button, acted on when it is let go.
    uint32_t heldMs = 0;
    if (Buttons.TakeStaffRelease(heldMs))
    {
        if (heldMs >= STAFF_LONG_PRESS_MS)
            stateMachine->ResetToIdle();
        else if (stateMachine->currentState == &stateMachine->factory.idleState)
            stateMachine->StartShow();
        else
            stateMachine->AdvanceToNextState();
    }

    // Staff VOL+ / VOL-: one step per press, repeating while held. Capped in SoundBoard.
    bool upPressed = Buttons.TakeVolUpPress();
    bool dnPressed = Buttons.TakeVolDnPress();
    int8_t step = volumeKeys.Update(millis(), upPressed, Buttons.VolUpDown(), dnPressed, Buttons.VolDnDown());
    if (step != 0)
        Sound.StepVolume(step);
    Sound.Poll(millis());

    stateMachine->Update();
}
