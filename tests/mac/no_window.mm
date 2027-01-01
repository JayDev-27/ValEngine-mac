// The graphics alone, without the window of the game
#import <QuartzCore/CAMetalLayer.h>
#include "platform/mac/mac_window.h"
CAMetalLayer* macLayer(HWND) { return nil; }
bool macIsSeen(HWND) { return false; }
