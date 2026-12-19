#include "State.hpp"
#include "StateMachine.hpp"
#include "Time.hpp"

bool State::SwitchState(State *state)
{
    Exit();
    if (context->currentState == this)
    {
        context->currentState = state;
        state->Enter();
    }
    else
        superState->SetSubState(state);

    return true;
}

void State::SetSuperState(State *superState)
{
    this->superState = superState;
}

void State::SetSubState(State *subState)
{
    this->subState = subState;
    subState->SetSuperState(this);
    subState->Enter();
}

void State::Enter()
{
    // the first Update() after entering checks at once
    _lastCheckMs = TimeManager::Instance().NowMs() - CHECK_INTERVAL_MS;
    InitializeSubState();
    OnStateEnter();
}

void State::Exit()
{ 
    OnStateExit();

    if (subState != nullptr)
        subState->Exit();
}

void State::Update()
{
    TimeManager &time = TimeManager::Instance();
    if (time.MsSince(_lastCheckMs) >= CHECK_INTERVAL_MS)
    {
        _lastCheckMs = time.NowMs();
        if (CheckSwitchState())
            return;
    }
    OnStateUpdate();

    if (subState != nullptr)
        subState->Update();
} 
