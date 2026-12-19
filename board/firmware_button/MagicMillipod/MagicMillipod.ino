#include "Time.hpp"
#define Time TimeManager::Instance()
#include "VisitCounter.hpp"
#include "UVLightController.hpp"
#include "NeoPixelController.hpp"
#include "pico/multicore.h"
#include "AdafruitAudio.hpp"
#include "SwitchController.hpp"
#include "ButtonManager.hpp"
#include "StateMachine.hpp"

#define SFX_TRIGGER_0       4
#define SFX_TRIGGER_1       2
#define SFX_TRIGGER_2       3
#define SFX_RESET           5
#define NEOPIXEL3_PIN      16
#define VISITOR_BUTTON     14
#define RESET_BUTTON       15

StateMachine *stateMachine    = nullptr;

void setup()
{
    pinMode(SFX_RESET, OUTPUT);     digitalWrite(SFX_RESET, HIGH);
    pinMode(SFX_TRIGGER_0, OUTPUT); digitalWrite(SFX_TRIGGER_0, HIGH);
    pinMode(SFX_TRIGGER_1, OUTPUT); digitalWrite(SFX_TRIGGER_1, HIGH);
    pinMode(SFX_TRIGGER_2, OUTPUT); digitalWrite(SFX_TRIGGER_2, HIGH);

    Serial.begin(115200);
    pinMode(LED_BUILTIN, OUTPUT);
    Buttons.Begin(VISITOR_BUTTON, RESET_BUTTON);    // starts the 1 ms button timer
    Switches.Begin();
    UVLight.Begin();
    AdafruitAudio::Instance().Begin(SFX_TRIGGER_0, SFX_TRIGGER_1, SFX_TRIGGER_2, SFX_RESET);
    NeoPixels.Begin();
    VisitCount.Begin();
    stateMachine = new StateMachine();
    delay(3000);
}

void loop()
{
    uint32_t now = millis();
    Time.Update(now);

    // The buttons are sampled by a timer (ButtonManager). loop() only picks
    // up what the timer has seen. Poll() does nothing unless that timer could
    // not be started.
    Buttons.Poll();

    // Visitor button: looked at only while the white "press me" light is on.
    // One new press starts the show.
    if (stateMachine->WaitingForPress() && Buttons.TakeVisitorPress())
        stateMachine->StartShow();

    // Staff button, acted on when it is let go.
    uint32_t heldMs = 0;
    if (Buttons.TakeStaffRelease(heldMs))
    {
        if (heldMs >= 1000)
            stateMachine->ResetToIdle();
        else if (stateMachine->currentState == &stateMachine->factory.idleState)
            stateMachine->StartShow();
        else
            stateMachine->AdvanceToNextState();
    }

    stateMachine->Update();
}
