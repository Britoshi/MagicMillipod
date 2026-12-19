#include "IdleState.hpp"
#include "StateMachine.hpp"
#include "NeoPixelController.hpp"
#include "DimmedLight.hpp"
#include "SoundBoard.hpp"
#include "ButtonManager.hpp"

void IdleState::OnStateEnter()
{
    Serial.println(F("[Idle] Entered"));
    _ready = false;
    UVLight.SetBrightness(0.0f);
    FridgeLight.SetBrightness(0.0f);
    NeoPixels.SetAll(0, 0, 255);
    Sound.Restart();
    // Ring 3 (the white "press me" light by the button) is NOT switched on
    // here: the restart above stops loop() for about 1.5 s, and at power-on
    // setup() waits three more. It comes on in OnStateUpdate(), when loop() is
    // running and can act on a press at once.
}

void IdleState::OnStateExit()
{
    Serial.println(F("[Idle] Exited"));
    _ready = false;
    NeoPixels.Ring2Off();
    NeoPixels.Ring3Off();
}

void IdleState::OnStateUpdate()
{
    if (!_ready)
    {
        // The restart is over and loop() is running. Forget whatever was pressed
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
