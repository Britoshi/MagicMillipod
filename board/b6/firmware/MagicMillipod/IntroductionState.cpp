#include "IntroductionState.hpp"
#include "StateMachine.hpp"
#include "SoundBoard.hpp"
#include "NeoPixelController.hpp"
#include "Time.hpp"
#include "DimmedLight.hpp"
#include "Schedule.hpp"
#include "VisitCounter.hpp"

void IntroductionState::OnStateEnter()
{
    Serial.println(F("[Introduction] Entered"));
    VisitCount.Increment();
    _enterMs = TimeManager::Instance().NowMs();
    NeoPixels.SetAll(255, 0, 0);
    NeoPixels.Ring2Rainbow();
    NeoPixels.Ring3Off();
    UVLight.SetBrightness(0.0f);
    FridgeLight.SetBrightness(0.0f);
    Sound.PlayTrack(TRACK_INTRO);
}

void IntroductionState::OnStateExit()
{
    Serial.println(F("[Introduction] Exited"));
    // (a): the fridge LED is left as it is; the Presentation fades it out.
}

void IntroductionState::OnStateUpdate()
{
    float elapsed   = TimeManager::Instance().SecondsSince(_enterMs);
    float remaining = (float)INTRO_MS / 1000.0f - elapsed;

    float fadeProgress = (remaining - FADE_OFFSET) / FADE_DURATION;
    if (fadeProgress > 1.0f)
        fadeProgress = 1.0f;
    if (fadeProgress < 0.0f)
        fadeProgress = 0.0f;

    NeoPixels.Ring2Rainbow(fadeProgress);

#if FRIDGE_SCHEDULE == FRIDGE_LAST_30S_OF_INTRO
    // (a): the fridge as it looks normally, for the last 30 s of the Introduction
    FridgeLight.SetBrightness(Envelope(elapsed, FRIDGE_INTRO_ON_AT_S, FRIDGE_FADE_S, 1.0e9f, FRIDGE_FADE_S));
#endif
}

bool IntroductionState::CheckSwitchState()
{
    if (TimeManager::Instance().MsSince(_enterMs) >= INTRO_MS)
        return SwitchState(&context->factory.presentationState);

    return false;
}

void IntroductionState::InitializeSubState() {}
