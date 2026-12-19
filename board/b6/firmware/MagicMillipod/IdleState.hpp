#pragma once
#include "State.hpp"

class IdleState : public State
{
public:
    explicit IdleState(StateMachine *context, State *superState = nullptr)
        : State(context, superState) {}

    ~IdleState() = default;

    // True once the white "press me" light (ring 3) is on.
    bool IsReady() const { return _ready; }

protected:
    void OnStateEnter() override;
    void OnStateExit() override;
    void OnStateUpdate() override;

    bool CheckSwitchState() override;
    void InitializeSubState() override;

private:
    bool _ready = false;
};
