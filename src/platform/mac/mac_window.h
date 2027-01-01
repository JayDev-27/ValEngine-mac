// What the graphics need to know of the window. Only for Objective-C++.
#pragma once
#include <dxgi1_5.h>

@class CAMetalLayer;
CAMetalLayer* macLayer(HWND window);  // null without a window: then the frames are only drawn in memory
bool macIsSeen(HWND window);          // false when it is covered or minimized: then the frames are not shown
