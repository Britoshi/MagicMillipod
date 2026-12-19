#ifndef TIME_HPP
#define TIME_HPP

#include <stdint.h>

class TimeManager
{
public:
	static TimeManager& Instance()
	{
		static TimeManager instance;
		return instance;
	}

	TimeManager(const TimeManager&) = delete;
	TimeManager& operator=(const TimeManager&) = delete;

	// Pass millis(). That counter is 32 bits and wraps to 0 after 49.7 days.
	// The difference of two 32-bit readings is right across the wrap, so the
	// running total kept here never jumps back.
	void Update(uint32_t elapsedTimeMs)
	{
		uint32_t deltaMs = elapsedTimeMs - _previousTime;
		_previousTime = elapsedTimeMs;
		_totalMs += deltaMs;
		_time = (double)_totalMs / 1000.0;
		_deltaTime = (double)deltaMs / 1000.0;
	}

	double GetTime() const { return _time; }
	double GetDeltaTime() const { return _deltaTime; }

private:
	TimeManager() = default;

	uint32_t _previousTime = 0;
	uint64_t _totalMs = 0;
	double _time = 0.0;
	double _deltaTime = 0.0;
};

#endif
