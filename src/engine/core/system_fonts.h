// The fonts that each system already has, for what is not written with the ones of the game.
#pragma once

namespace fonts {
#ifdef _WIN32
    constexpr const char* kText = "C:\\Windows\\Fonts\\segoeui.ttf";
    constexpr const char* kHeavy = "C:\\Windows\\Fonts\\impact.ttf";
    constexpr const char* kSymbols[]{"C:\\Windows\\Fonts\\segoeui.ttf", "C:\\Windows\\Fonts\\seguisym.ttf", "C:\\Windows\\Fonts\\YuGothM.ttc"};
#else
    constexpr const char* kText = "/System/Library/Fonts/Supplemental/Arial.ttf";
    constexpr const char* kHeavy = "/System/Library/Fonts/Supplemental/Impact.ttf";
    constexpr const char* kSymbols[]{"/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Apple Symbols.ttf", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"};
#endif
}
