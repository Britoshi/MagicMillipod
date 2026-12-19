#pragma once
#include "State.hpp"

class PresentationState : public State
{
public:
    explicit PresentationState(StateMachine *context, State *superState = nullptr)
        : State(context, superState) {}

    ~PresentationState() = default;

protected:
    void OnStateEnter() override;
    void OnStateExit() override;
    void OnStateUpdate() override;

    bool CheckSwitchState() override;
    void InitializeSubState() override;

private:
    uint32_t _enterMs    = 0;
    float    _fridgeFrom = 0.0f;   // (a): the fridge LED's level as the Presentation began
};
