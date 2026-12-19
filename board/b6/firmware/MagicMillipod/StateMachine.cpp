#include "StateMachine.hpp"
#include "State.hpp"
#include "SoundBoard.hpp"
#include "Time.hpp"
#include "DimmedLight.hpp"

StateMachine::StateMachine()
    : factory(this)
{
    currentState = &factory.idleState;   // set here, once factory is built (B.5 named it in the
    currentState->Enter();               // initializer list, out of declaration order: -Wreorder)
}

StateMachine::~StateMachine() {}

void StateMachine::Update()
{
    currentState->Update();
}

void StateMachine::ResetToIdle()
{
    // Staff reset: UV and fridge LED off before anything else (the Introduction
    // leaves the fridge LED on when it ends, for the Presentation to fade out).
    UVLight.SetBrightness(0.0f);
    FridgeLight.SetBrightness(0.0f);
    currentState->Exit();
    currentState = &factory.idleState;
    currentState->Enter();
}

// True while the exhibit waits in Idle with the white "press me" light on.
bool StateMachine::WaitingForPress() const
{
    return currentState == &factory.idleState && factory.idleState.IsReady();
}

void StateMachine::StartShow()
{
    if (!WaitingForPress())
        return; // a press does nothing outside Idle, or before the light is on

    currentState->Exit();
    currentState = &factory.introductionState;
    currentState->Enter();
}

void StateMachine::AdvanceToNextState()
{
    State *next = nullptr;
    if      (currentState == &factory.introductionState)  next = &factory.presentationState;
    else if (currentState == &factory.presentationState)  next = &factory.exitRoomState;
    else if (currentState == &factory.exitRoomState)      next = &factory.idleState;

    if (next)
    {
        currentState->Exit();              // old state's lights and UV go off first
        Sound.Restart();                   // then the sound board reset (stops the track), about 1.5 s
        TimeManager::Instance().Update(millis());   // the next state's clock starts now, not before the reset
        currentState = next;
        currentState->Enter();
    }
}