// The names that the C library of Microsoft has and the one of the Mac does not. The Makefile puts it before every file of the game.
#pragma once
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <strings.h>

#define sscanf_s sscanf  // with numbers only, as it is used here, both are the same
inline int _stricmp(const char* a, const char* b) { return strcasecmp(a, b); }
inline double _wtof(const wchar_t* t) { return std::wcstod(t, nullptr); }
inline int _wtoi(const wchar_t* t) { return int(std::wcstol(t, nullptr, 10)); }

// n: with the zero at its end, and 0 when there is no such variable
template <size_t N> int getenv_s(size_t* n, char (&to)[N], const char* name) {
    const char* v = std::getenv(name);
    *n = v ? std::strlen(v) + 1 : 0;
    to[0] = 0;
    if (*n > N) return 34;
    if (v) std::memcpy(to, v, *n);
    return 0;
}
inline unsigned GetEnvironmentVariableA(const char* name, char*, unsigned) {  // only asks for its size
    const char* v = std::getenv(name);
    return v ? unsigned(std::strlen(v)) + 1 : 0;
}
