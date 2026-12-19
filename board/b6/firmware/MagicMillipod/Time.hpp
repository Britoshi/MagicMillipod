#ifndef TIME_HPP
#define TIME_HPP

#include <stdint.h>

// The show clock, in whole milliseconds.
//
// On the Mega `double` is a 32-bit float, so seconds since power-on kept as a
// float lose precision after weeks of running (at 30 days a float second has
// steps of 0.25 s). So time is kept as millis() itself, a uint32_t, and states
// only ever look at DIFFERENCES of two readings: (now - since) in uint32_t is
// right across the 49.7-day wrap of millis(). Only such short differences are
// turned into float seconds.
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

	// Pass millis(), once at the start of every loop() pass.
	void Update(uint32_t nowMs) { _nowMs = nowMs; }

	uint32_t NowMs() const { return _nowMs; }

	// Milliseconds from sinceMs (an earlier NowMs()) to now, right across the
	// wrap: unsigned subtraction.
	uint32_t MsSince(uint32_t sinceMs) const { return _nowMs - sinceMs; }

	// The same in seconds, for spans of minutes (a state's age): 121 s is
	// 121000 ms, which a float holds exactly.
	float SecondsSince(uint32_t sinceMs) const { return (float)MsSince(sinceMs) / 1000.0f; }

private:
	TimeManager() = default;
	uint32_t _nowMs = 0;
};

#endif
