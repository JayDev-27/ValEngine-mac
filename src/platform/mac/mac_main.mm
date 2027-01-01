// Where the program starts on the Mac: then it goes on as on Windows, in src/app/main.cpp
#import <AppKit/AppKit.h>
#include <windows.h>
#include <shellapi.h>

int WINAPI wWinMain(HINSTANCE, HINSTANCE, PWSTR, int);

int main(int argc, char** argv) {
    keepCommandLine(argc, argv);
    @autoreleasepool {
        [NSApplication sharedApplication];
        // nothing may slow the game down or put the screen to sleep while it is open
        const id<NSObject> awake = [NSProcessInfo.processInfo beginActivityWithOptions:NSActivityUserInitiated | NSActivityLatencyCritical reason:@"Playing"];
        const int result = wWinMain(nullptr, nullptr, nullptr, 0);
        [NSProcessInfo.processInfo endActivity:awake];
        return result;
    }
}
