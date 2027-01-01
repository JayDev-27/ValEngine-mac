#pragma once
#include <windows.h>
struct PROCESS_MEMORY_COUNTERS { size_t WorkingSetSize; };
inline HANDLE GetCurrentProcess() { return nullptr; }
BOOL GetProcessMemoryInfo(HANDLE, PROCESS_MEMORY_COUNTERS* to, DWORD size);  // what the Activity Monitor says of this one
