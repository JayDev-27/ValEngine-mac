// What the application asks of Windows, for the Mac build: the same names, done with what macOS has. The window and its events are in mac_window.mm,
// and the rest in mac_system.mm. Only what is used is here.
#pragma once
#include <com.h>
#include <dxgi1_5.h>
#include <virtual_keys.h>
#include <cstdio>
#include <cstdlib>
#include <string>

#define WINAPI
#define CALLBACK
#define APIENTRY
constexpr int MAX_PATH = 4096;
using HINSTANCE = void*;
using HMODULE = void*;
using PWSTR = wchar_t*;
using LPWSTR = wchar_t*;
using INT_PTR = intptr_t;
using UINT_PTR = uintptr_t;
using WPARAM = uintptr_t;
using LPARAM = intptr_t;
using LRESULT = intptr_t;

// The events of macOS go to the window by themselves: one message stands for all those that were waiting.
struct MSG { int none; };
constexpr UINT PM_REMOVE = 1;
BOOL PeekMessageW(MSG* m, HWND window, UINT from, UINT until, UINT how);
inline void TranslateMessage(const MSG*) {}
inline void DispatchMessageW(const MSG*) {}

constexpr int SW_SHOWNORMAL = 1, SW_SHOWNOACTIVATE = 4, SW_SHOW = 5;
void ShowWindow(HWND window, int how);
void SetForegroundWindow(HWND window);
HWND GetForegroundWindow();
BOOL IsIconic(HWND window);
UINT GetDpiForWindow(HWND window);  // 96 for each pixel of the image that is one point of the window
BOOL GetClientRect(HWND window, RECT* to);
BOOL ClientToScreen(HWND window, POINT* p);
BOOL ScreenToClient(HWND window, POINT* p);
BOOL GetCursorPos(POINT* to);
BOOL SetCursorPos(int x, int y);
BOOL ClipCursor(const RECT* area);  // null lets the mouse go; with an area, it also stops moving, and only its turns count
short GetAsyncKeyState(int key);    // also the mouse. The high bit says that it is down

constexpr UINT MB_ICONERROR = 0x10, MB_ICONWARNING = 0x30, MB_ICONINFORMATION = 0x40;
int MessageBoxA(HWND owner, const char* text, const char* title, UINT icon);
int MessageBoxW(HWND owner, const wchar_t* text, const wchar_t* title, UINT icon);

void Sleep(DWORD milliseconds);
DWORD GetCurrentThreadId();
constexpr int THREAD_PRIORITY_BELOW_NORMAL = -1;
inline HANDLE GetCurrentThread() { return nullptr; }
void SetThreadPriority(HANDLE, int priority);  // only of the one that calls, and only to let the others go first
DWORD GetModuleFileNameW(HMODULE, wchar_t* to, DWORD size);
int MapWindowPoints(HWND from, HWND to, POINT* points, UINT count);  // to: null, the screen
