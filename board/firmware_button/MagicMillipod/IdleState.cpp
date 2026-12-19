#include "IdleState.hpp"
#include "StateMachine.hpp"
#include "NeoPixelController.hpp"
#include "UVLightController.hpp"
#include "Time.hpp"
#include "AdafruitAudio.hpp"
#include "ButtonManager.hpp"

void IdleState::OnStateEnter()
{
    Serial.println("[Idle] Entered");
    _ready = false;
    NeoPixels.SetAll(0, 0, 255);
    UVLight.SetBrightness(0.0f);
    AdafruitAudio::Instance().Reset();
    // Ring 3 (the white "press me" light by the button) is NOT switched on
    // here: the reset above stops loop() for a second, and at power-on setup()
    // waits three more. It comes on in OnStateUpdate(), when loop() is running
    // and can act on a press at once.
}

void IdleState::OnStateExit()
{
    Serial.println("[Idle] Exited");
    _ready = false;
    NeoPixels.Ring2Off();
    NeoPixels.Ring3Off();
}

void IdleState::OnStateUpdate()
{
    if (!_ready)
    {
        // The reset is over and loop() is running. Forget whatever was pressed
        // while the light was off, then switch the light on. In this order: a
        // press that begins while the light's data is being sent must count.
        Buttons.ForgetEarlierPresses();
        NeoPixels.Ring3SetAll(255, 255, 255);
        _ready = true;
    }
    NeoPixels.Ring2Rainbow();
}

bool IdleState::CheckSwitchState()
{
    // Idle never leaves by itself: a button press starts the show
    // (StateMachine::StartShow).
    return false;
}

void IdleState::InitializeSubState() {}
