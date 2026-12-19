#include "StateMachine.hpp"
#include "State.hpp"
#include "AdafruitAudio.hpp"

StateMachine::StateMachine()
    : factory(this),
      currentState(&factory.idleState)
{
    currentState->Enter();
}

StateMachine::~StateMachine() {}

void StateMachine::Update()
{
    currentState->Update();
}

void StateMachine::ResetToIdle()
{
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
        AdafruitAudio::Instance().Reset(); // then the 1 s sound board reset
        currentState = next;
        currentState->Enter();
    }
}