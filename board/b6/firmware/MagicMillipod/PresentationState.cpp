#include "PresentationState.hpp"
#include "StateMachine.hpp"
#include "SoundBoard.hpp"
#include "NeoPixelController.hpp"
#include "DimmedLight.hpp"
#include "Schedule.hpp"
#include "Time.hpp"

void PresentationState::OnStateEnter()
{
    Serial.println(F("[Presentation] Entered"));
    _enterMs    = TimeManager::Instance().NowMs();
    _fridgeFrom = FridgeLight.Brightness();
    NeoPixels.SetAll(255, 0, 0);
    NeoPixels.Ring2Off();
    NeoPixels.Ring3Off();
    UVLight.SetBrightness(0.0f);
#if FRIDGE_SCHEDULE == FRIDGE_FIRST_30S_OF_PRESENTATION
    FridgeLight.SetBrightness(0.0f);
#endif
    Sound.PlayTrack(TRACK_PRESENTATION);
}

void PresentationState::OnStateExit()
{
    Serial.println(F("[Presentation] Exited"));
    UVLight.SetBrightness(0.0f);
    FridgeLight.SetBrightness(0.0f);
}

void PresentationState::OnStateUpdate()
{
    float t = TimeManager::Instance().SecondsSince(_enterMs);

#if FRIDGE_SCHEDULE == FRIDGE_LAST_30S_OF_INTRO
    // (a): the fridge LED fades out over the first FRIDGE_FADE_S, from where the Introduction left it
    float f = 1.0f - t / FRIDGE_FADE_S;
    if (f < 0.0f) f = 0.0f;
    FridgeLight.SetBrightness(_fridgeFrom * f);
#else
    // (b): the fridge for the first 30 s of the Presentation; the UV starts as it fades out
    FridgeLight.SetBrightness(Envelope(t, 0.0f, FRIDGE_FADE_S, FRIDGE_ON_S, FRIDGE_FADE_S));
#endif

    UVLight.SetBrightness(Envelope(t, UV_RAMP_START_S, UV_RAMP_S, UV_FADE_START_S, UV_FADE_S));
}

bool PresentationState::CheckSwitchState()
{
    if (TimeManager::Instance().MsSince(_enterMs) >= PRESENTATION_MS)
        return SwitchState(&context->factory.exitRoomState);

    return false;
}

void PresentationState::InitializeSubState() {}
