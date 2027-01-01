// The window, the keys and the mouse of the interface, for the Mac build: mac_window.mm
#pragma once
#include <imgui.h>
bool ImGui_ImplWin32_Init(void* window);
void ImGui_ImplWin32_Shutdown();
void ImGui_ImplWin32_NewFrame();
