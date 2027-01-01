// Time in seconds and the frame rate limiter.
#pragma once
#ifdef _WIN32
#include <windows.h>

inline double now() {
    static const double f = [] {
        LARGE_INTEGER q;
        QueryPerformanceFrequency(&q);
        return 1.0 / double(q.QuadPart);
    }();
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return double(t.QuadPart) * f;
}

// Waits on the timer and completes the end with a short busy wait.
class Limiter {
public:
    Limiter() : t_(CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS)) {}
    ~Limiter() { if (t_) CloseHandle(t_); }

    void waitFor(float fps) {
        const double n = now();
        if (fps < 1) {
            next_ = n;
            return;
        }
        next_ += 1.0 / fps;
        if (next_ < n - 0.1 || next_ > n + 1.0) {
            next_ = n;
            return;
        }
        const double sleep = next_ - n - 0.0007;
        if (t_ && sleep > 0) {
            LARGE_INTEGER d;
            d.QuadPart = -LONGLONG(sleep * 1e7);
            if (SetWaitableTimer(t_, &d, 0, nullptr, nullptr, FALSE)) WaitForSingleObject(t_, 1000);
        }
        while (now() < next_) YieldProcessor();
    }

private:
    HANDLE t_;
    double next_ = 0;
};
#else
#include <cerrno>
#include <ctime>

inline double now() { return double(clock_gettime_nsec_np(CLOCK_UPTIME_RAW)) * 1e-9; }

// Sleeps and completes the end with a short busy wait.
class Limiter {
public:
    void waitFor(float fps) {
        const double n = now();
        if (fps < 1) {
            next_ = n;
            return;
        }
        next_ += 1.0 / fps;
        if (next_ < n - 0.1 || next_ > n + 1.0) {
            next_ = n;
            return;
        }
        if (const double sleep = next_ - n - 0.0015; sleep > 0) {
            const timespec t{0, long(sleep * 1e9)};
            nanosleep(&t, nullptr);
        }
        while (now() < next_) __builtin_arm_yield();
    }

private:
    double next_ = 0;
};
#endif
