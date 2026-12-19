#include "ExitRoomState.hpp"
#include "StateMachine.hpp"
#include "SoundBoard.hpp"
#include "NeoPixelController.hpp"
#include "DimmedLight.hpp"
#include "Time.hpp"

void ExitRoomState::OnStateEnter()
{
    Serial.println(F("[ExitRoom] Entered"));
    _enterMs = TimeManager::Instance().NowMs();
    UVLight.SetBrightness(0.0f);
    FridgeLight.SetBrightness(0.0f);
    NeoPixels.Ring1Fade(255, 0, 0, 0.0f);
    NeoPixels.Ring2Fade(255, 255, 255, 0.0f);
    NeoPixels.Ring3Fade(255, 0, 0, 0.0f);
    Sound.PlayTrack(TRACK_EXIT);
}

void ExitRoomState::OnStateExit()
{
    Serial.println(F("[ExitRoom] Exited"));
    NeoPixels.Off();
    NeoPixels.Ring2Off();
    NeoPixels.Ring3Off();
}

void ExitRoomState::OnStateUpdate()
{
    float t = TimeManager::Instance().SecondsSince(_enterMs) / FADE_DURATION;
    if (t > 1.0f) t = 1.0f;

    NeoPixels.Ring1Fade(255, 0, 0, t);
    NeoPixels.Ring2Fade(255, 255, 255, t);
    NeoPixels.Ring3Fade(255, 0, 0, t);
}

bool ExitRoomState::CheckSwitchState()
{
    if (TimeManager::Instance().MsSince(_enterMs) >= EXIT_MS)
        return SwitchState(&context->factory.idleState);

    return false;
}

void ExitRoomState::InitializeSubState() {}
