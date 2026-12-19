#include "ExitRoomState.hpp"
#include "StateMachine.hpp"
#include "AdafruitAudio.hpp"
#include "NeoPixelController.hpp"
#include "UVLightController.hpp"
#include "Time.hpp"

void ExitRoomState::OnStateEnter()
{
    Serial.println("[ExitRoom] Entered");
    _enterTime = TimeManager::Instance().GetTime();
    NeoPixels.Ring1Fade(255, 0, 0, 0.0f);
    NeoPixels.Ring2Fade(255, 255, 255, 0.0f);
    NeoPixels.Ring3Fade(255, 0, 0, 0.0f);
    AdafruitAudio::Instance().PlayTrack(2);
}

void ExitRoomState::OnStateExit()
{
    Serial.println("[ExitRoom] Exited");
    NeoPixels.Off();
    NeoPixels.Ring2Off();
    NeoPixels.Ring3Off();
}

void ExitRoomState::OnStateUpdate()
{
    double now = TimeManager::Instance().GetTime();

    float t = (float)((now - _enterTime) / FADE_DURATION);
    if (t > 1.0f) t = 1.0f;

    NeoPixels.Ring1Fade(255, 0, 0, t);
    NeoPixels.Ring2Fade(255, 255, 255, t);
    NeoPixels.Ring3Fade(255, 0, 0, t);
}

bool ExitRoomState::CheckSwitchState()
{
    double elapsed = TimeManager::Instance().GetTime() - _enterTime;

    if (elapsed >= DURATION)
        return SwitchState(&context->factory.idleState);

    return false;
}

void ExitRoomState::InitializeSubState() {}
