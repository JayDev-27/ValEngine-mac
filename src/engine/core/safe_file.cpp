#include "engine/core/safe_file.h"
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

bool settleFile(const std::filesystem::path& fresh, const std::filesystem::path& file) {
    const HANDLE h = CreateFileW(fresh.c_str(), GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;
    const bool written = FlushFileBuffers(h) != 0;
    CloseHandle(h);
    return written && MoveFileExW(fresh.c_str(), file.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH);
}
#else
#include <fcntl.h>
#include <unistd.h>

bool settleFile(const std::filesystem::path& fresh, const std::filesystem::path& file) {
    const int f = open(fresh.c_str(), O_RDWR | O_CLOEXEC);
    if (f < 0) return false;
    const bool written = fsync(f) == 0;
    close(f);
    std::error_code e;
    if (written) std::filesystem::rename(fresh, file, e);
    return written && !e;
}
#endif
