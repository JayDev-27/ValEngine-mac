#pragma once
#include <windows.h>
#include <filesystem>
// Only to open a folder, a file or a page. More than 32 when it could.
HINSTANCE ShellExecuteW(HWND owner, const wchar_t* verb, const wchar_t* what, const wchar_t* with, const wchar_t* folder, int how);
bool moveToTrash(const std::filesystem::path& file);
// The words of the command line, as main left them. They are not released.
void keepCommandLine(int argc, char** argv);
inline const wchar_t* GetCommandLineW() { return L""; }
wchar_t** CommandLineToArgvW(const wchar_t*, int* argc);
inline void LocalFree(void*) {}
