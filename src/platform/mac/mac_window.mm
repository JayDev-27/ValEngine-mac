// The window of the game on the Mac, and what the person does to it: what src/app/window.cpp is on Windows, with the keys and the mouse of the interface.
#import <AppKit/AppKit.h>
#import <Carbon/Carbon.h>
#import <QuartzCore/CAMetalLayer.h>
#include "app/window.h"
#include "engine/render/renderer.h"
#include "platform/mac/mac_window.h"
#include <imgui.h>
#include <imgui_impl_win32.h>
#include <array>
#include <cmath>
#include <utility>

UiState ui;

@interface GameWindow : NSWindow
@end
@implementation GameWindow
- (bool)canBecomeKeyWindow { return YES; }  // also without a border
- (bool)canBecomeMainWindow { return YES; }
@end

@interface GameView : NSView <NSTextInputClient>
@end

@interface GameDelegate : NSObject <NSWindowDelegate, NSApplicationDelegate>
@end

struct MacWindow {
    GameWindow* window = nil;
    GameView* view = nil;
    CAMetalLayer* layer = nil;
    bool isFull = false;
    double scale() const { return window.backingScaleFactor; }
    CGSize pixels() const { return CGSizeMake(std::round(view.bounds.size.width * scale()), std::round(view.bounds.size.height * scale())); }
};

namespace {
    HWND only = nullptr;
    GameDelegate* delegate = nil;
    std::array<bool, 256> down{};
    std::array<int, 256> keyOf{};  // what each key of the keyboard was when it went down: the language may change before it goes up
    bool isHeld = false;   // the mouse, by the game
    double turns = 0;      // of the wheel, or of two fingers, still without making a step
    double moved[2]{};     // parts of a count

    // by its place on the keyboard
    int placeOf(unsigned short code) {
        switch (code) {
            case kVK_ANSI_A: return 'A'; case kVK_ANSI_B: return 'B'; case kVK_ANSI_C: return 'C'; case kVK_ANSI_D: return 'D';
            case kVK_ANSI_E: return 'E'; case kVK_ANSI_F: return 'F'; case kVK_ANSI_G: return 'G'; case kVK_ANSI_H: return 'H';
            case kVK_ANSI_I: return 'I'; case kVK_ANSI_J: return 'J'; case kVK_ANSI_K: return 'K'; case kVK_ANSI_L: return 'L';
            case kVK_ANSI_M: return 'M'; case kVK_ANSI_N: return 'N'; case kVK_ANSI_O: return 'O'; case kVK_ANSI_P: return 'P';
            case kVK_ANSI_Q: return 'Q'; case kVK_ANSI_R: return 'R'; case kVK_ANSI_S: return 'S'; case kVK_ANSI_T: return 'T';
            case kVK_ANSI_U: return 'U'; case kVK_ANSI_V: return 'V'; case kVK_ANSI_W: return 'W'; case kVK_ANSI_X: return 'X';
            case kVK_ANSI_Y: return 'Y'; case kVK_ANSI_Z: return 'Z';
            case kVK_ANSI_0: return '0'; case kVK_ANSI_1: return '1'; case kVK_ANSI_2: return '2'; case kVK_ANSI_3: return '3';
            case kVK_ANSI_4: return '4'; case kVK_ANSI_5: return '5'; case kVK_ANSI_6: return '6'; case kVK_ANSI_7: return '7';
            case kVK_ANSI_8: return '8'; case kVK_ANSI_9: return '9';
            case kVK_ANSI_Semicolon: return VK_OEM_1; case kVK_ANSI_Equal: return VK_OEM_PLUS; case kVK_ANSI_Comma: return VK_OEM_COMMA;
            case kVK_ANSI_Minus: return VK_OEM_MINUS; case kVK_ANSI_Period: return VK_OEM_PERIOD; case kVK_ANSI_Slash: return VK_OEM_2;
            case kVK_ANSI_Grave: return VK_OEM_3; case kVK_ANSI_LeftBracket: return VK_OEM_4; case kVK_ANSI_Backslash: return VK_OEM_5;
            case kVK_ANSI_RightBracket: return VK_OEM_6; case kVK_ANSI_Quote: return VK_OEM_7; case kVK_ISO_Section: return VK_OEM_102;
            case kVK_ANSI_Keypad0: return VK_NUMPAD0; case kVK_ANSI_Keypad1: return VK_NUMPAD0 + 1; case kVK_ANSI_Keypad2: return VK_NUMPAD0 + 2;
            case kVK_ANSI_Keypad3: return VK_NUMPAD0 + 3; case kVK_ANSI_Keypad4: return VK_NUMPAD0 + 4; case kVK_ANSI_Keypad5: return VK_NUMPAD0 + 5;
            case kVK_ANSI_Keypad6: return VK_NUMPAD0 + 6; case kVK_ANSI_Keypad7: return VK_NUMPAD0 + 7; case kVK_ANSI_Keypad8: return VK_NUMPAD0 + 8;
            case kVK_ANSI_Keypad9: return VK_NUMPAD9; case kVK_ANSI_KeypadMultiply: return VK_MULTIPLY; case kVK_ANSI_KeypadPlus: return VK_ADD;
            case kVK_ANSI_KeypadMinus: return VK_SUBTRACT; case kVK_ANSI_KeypadDecimal: return VK_DECIMAL; case kVK_ANSI_KeypadDivide: return VK_DIVIDE;
            case kVK_ANSI_KeypadEnter: case kVK_Return: return VK_RETURN; case kVK_ANSI_KeypadClear: return VK_NUMLOCK;
            case kVK_Tab: return VK_TAB; case kVK_Space: return VK_SPACE; case kVK_Delete: return VK_BACK; case kVK_Escape: return VK_ESCAPE;
            case kVK_Command: return VK_LWIN; case kVK_RightCommand: return VK_RWIN; case kVK_Shift: return VK_LSHIFT; case kVK_RightShift: return VK_RSHIFT;
            case kVK_Option: return VK_LMENU; case kVK_RightOption: return VK_RMENU; case kVK_Control: return VK_LCONTROL; case kVK_RightControl: return VK_RCONTROL;
            case kVK_CapsLock: return VK_CAPITAL; case kVK_Help: return VK_INSERT; case kVK_Home: return VK_HOME; case kVK_End: return VK_END;
            case kVK_PageUp: return VK_PRIOR; case kVK_PageDown: return VK_NEXT; case kVK_ForwardDelete: return VK_DELETE;
            case kVK_LeftArrow: return VK_LEFT; case kVK_RightArrow: return VK_RIGHT; case kVK_UpArrow: return VK_UP; case kVK_DownArrow: return VK_DOWN;
            case kVK_F1: return VK_F1; case kVK_F2: return VK_F2; case kVK_F3: return VK_F3; case kVK_F4: return VK_F4; case kVK_F5: return VK_F5;
            case kVK_F6: return VK_F6; case kVK_F7: return VK_F7; case kVK_F8: return VK_F8; case kVK_F9: return VK_F9; case kVK_F10: return VK_F10;
            case kVK_F11: return VK_F11; case kVK_F12: return VK_F12; case kVK_F13: return VK_F1 + 12; case kVK_F14: return VK_SCROLL; case kVK_F15: return VK_PAUSE;
            default: return 0;
        }
    }

    // As on Windows, a letter is the one printed on the key, whatever its place; the others go by their place.
    int keyIn(NSEvent* e) {
        const int place = placeOf(e.keyCode);
        if ((place >= 'A' && place <= 'Z') || place >= VK_OEM_1) {
            NSString* t = [e charactersByApplyingModifiers:0].lowercaseString;
            if (t.length == 1 && [t characterAtIndex:0] >= 'a' && [t characterAtIndex:0] <= 'z') return [t characterAtIndex:0] - 'a' + 'A';
        }
        return place;
    }

    ImGuiKey interfaceKey(int k) {
        if (k >= 'A' && k <= 'Z') return ImGuiKey(ImGuiKey_A + k - 'A');
        if (k >= '0' && k <= '9') return ImGuiKey(ImGuiKey_0 + k - '0');
        if (k >= VK_F1 && k <= VK_F12) return ImGuiKey(ImGuiKey_F1 + k - VK_F1);
        if (k >= VK_NUMPAD0 && k <= VK_NUMPAD9) return ImGuiKey(ImGuiKey_Keypad0 + k - VK_NUMPAD0);
        switch (k) {
            case VK_TAB: return ImGuiKey_Tab; case VK_LEFT: return ImGuiKey_LeftArrow; case VK_RIGHT: return ImGuiKey_RightArrow;
            case VK_UP: return ImGuiKey_UpArrow; case VK_DOWN: return ImGuiKey_DownArrow; case VK_PRIOR: return ImGuiKey_PageUp;
            case VK_NEXT: return ImGuiKey_PageDown; case VK_HOME: return ImGuiKey_Home; case VK_END: return ImGuiKey_End;
            case VK_INSERT: return ImGuiKey_Insert; case VK_DELETE: return ImGuiKey_Delete; case VK_BACK: return ImGuiKey_Backspace;
            case VK_SPACE: return ImGuiKey_Space; case VK_RETURN: return ImGuiKey_Enter; case VK_ESCAPE: return ImGuiKey_Escape;
            case VK_OEM_7: return ImGuiKey_Apostrophe; case VK_OEM_COMMA: return ImGuiKey_Comma; case VK_OEM_MINUS: return ImGuiKey_Minus;
            case VK_OEM_PERIOD: return ImGuiKey_Period; case VK_OEM_2: return ImGuiKey_Slash; case VK_OEM_1: return ImGuiKey_Semicolon;
            case VK_OEM_PLUS: return ImGuiKey_Equal; case VK_OEM_4: return ImGuiKey_LeftBracket; case VK_OEM_5: return ImGuiKey_Backslash;
            case VK_OEM_6: return ImGuiKey_RightBracket; case VK_OEM_3: return ImGuiKey_GraveAccent; case VK_CAPITAL: return ImGuiKey_CapsLock;
            case VK_DECIMAL: return ImGuiKey_KeypadDecimal; case VK_DIVIDE: return ImGuiKey_KeypadDivide; case VK_MULTIPLY: return ImGuiKey_KeypadMultiply;
            case VK_SUBTRACT: return ImGuiKey_KeypadSubtract; case VK_ADD: return ImGuiKey_KeypadAdd; case VK_LSHIFT: return ImGuiKey_LeftShift;
            case VK_LCONTROL: return ImGuiKey_LeftCtrl; case VK_LMENU: return ImGuiKey_LeftAlt; case VK_LWIN: return ImGuiKey_LeftSuper;
            case VK_RSHIFT: return ImGuiKey_RightShift; case VK_RCONTROL: return ImGuiKey_RightCtrl; case VK_RMENU: return ImGuiKey_RightAlt;
            case VK_RWIN: return ImGuiKey_RightSuper;
            default: return ImGuiKey_None;
        }
    }

    bool interfaceIsOpen() { return ui.menuOpen || ui.shopOpen; }
    // What is released always reaches the interface: see windowProc in window.cpp
    bool tells(bool released) { return ui.ready && ImGui::GetCurrentContext() && (interfaceIsOpen() || released); }

    void modifiers(NSEventModifierFlags f) {
        ImGuiIO& io = ImGui::GetIO();
        io.AddKeyEvent(ImGuiMod_Shift, f & NSEventModifierFlagShift);
        io.AddKeyEvent(ImGuiMod_Ctrl, f & NSEventModifierFlagControl);
        io.AddKeyEvent(ImGuiMod_Alt, f & NSEventModifierFlagOption);
        io.AddKeyEvent(ImGuiMod_Super, f & NSEventModifierFlagCommand);
    }

    void tellPlace(NSPoint p) {
        const double s = only->scale();
        float x = float(p.x * s), y = float((only->view.bounds.size.height - p.y) * s);
        if (ui.renderer && ui.renderer->isStretched()) {
            x *= ui.renderer->screenWidth() / ui.renderer->windowWidth();
            y *= ui.renderer->screenHeight() / ui.renderer->windowHeight();
        }
        ImGui::GetIO().AddMousePosEvent(x, y);
    }

    void moveMouse(NSEvent* e) {
        if (isHeld) {
            // what the mouse counted, before the acceleration of macOS, as the raw input of Windows
            const CGEventRef c = e.CGEvent;
            double x = c ? CGEventGetDoubleValueField(c, kCGEventUnacceleratedPointerMovementX) : 0,
                y = c ? CGEventGetDoubleValueField(c, kCGEventUnacceleratedPointerMovementY) : 0;
            if (x == 0 && y == 0) x = e.deltaX, y = e.deltaY;
            const double all[2]{moved[0] + x, moved[1] + y};
            const long whole[2]{std::lround(all[0]), std::lround(all[1])};
            moved[0] = all[0] - double(whole[0]);
            moved[1] = all[1] - double(whole[1]);
            ui.mouseX += whole[0];
            ui.mouseY += whole[1];
        } else if (tells(false)) tellPlace([only->view convertPoint:e.locationInWindow fromView:nil]);
    }

    void button(int k, bool isDown, NSEvent* e) {
        static constexpr int kKeys[]{VK_LBUTTON, VK_RBUTTON, VK_MBUTTON, VK_XBUTTON1, VK_XBUTTON2};
        if (k > 4) return;
        // what was pressed on the bar of the window, or outside, is not of the game
        const bool inside = NSPointInRect([only->view convertPoint:e.locationInWindow fromView:nil], only->view.bounds);
        if (isDown && !isHeld && !inside) return;
        down[size_t(kKeys[k])] = isDown;
        if (!tells(!isDown)) return;
        if (!isHeld) tellPlace([only->view convertPoint:e.locationInWindow fromView:nil]);
        ImGui::GetIO().AddMouseButtonEvent(k, isDown);
    }

    void wheel(NSEvent* e) {
        const bool fine = e.hasPreciseScrollingDeltas;  // two fingers, or a mouse without steps
        const double y = e.scrollingDeltaY;
        if (tells(false)) {
            ImGui::GetIO().AddMouseWheelEvent(float(fine ? e.scrollingDeltaX / 40 : e.scrollingDeltaX), float(fine ? y / 40 : y > 0 ? 1 : y < 0 ? -1 : 0));
            return;
        }
        if (e.momentumPhase != NSEventPhaseNone) return;  // the fingers are no longer there
        // the turn of the wheel itself, and not what the screen would do
        const double turn = e.directionInvertedFromDevice ? -y : y;
        if (!fine) {
            if (turn) ui.wheel[turn < 0]++;
            return;
        }
        constexpr double kStep = 30;
        for (turns += turn; std::fabs(turns) >= kStep; turns -= std::copysign(kStep, turns)) ui.wheel[turns < 0]++;
    }

    void key(int k, bool isDown, bool isAgain, NSEventModifierFlags f) {
        if (!k) return;
        down[size_t(k)] = isDown;
        if (tells(!isDown)) {
            modifiers(f);
            if (const ImGuiKey i = interfaceKey(k); i != ImGuiKey_None) ImGui::GetIO().AddKeyEvent(i, isDown);
        }
        if (k != VK_ESCAPE || !isDown || isAgain) return;
        if (ui.captureAction >= 0) ui.captureAction = -1;
        else if (ui.holdsEscape) return;
        else if (ui.shopOpen) ui.shopOpen = false;
        else ui.menuOpen = !ui.menuOpen;
    }

    // Shift, Control, Option and Command, each with its side. The flags tell which are down.
    void sideKey(NSEvent* e) {
        const int k = placeOf(e.keyCode);
        const NSUInteger f = e.modifierFlags;
        static constexpr std::pair<int, NSUInteger> kSides[]{{VK_LCONTROL, 0x1}, {VK_LSHIFT, 0x2}, {VK_RSHIFT, 0x4}, {VK_LWIN, 0x8}, {VK_RWIN, 0x10},
            {VK_LMENU, 0x20}, {VK_RMENU, 0x40}, {VK_RCONTROL, 0x2000}, {VK_CAPITAL, NSEventModifierFlagCapsLock}};
        for (const auto& [side, flag] : kSides)
            if (side == k) key(k, f & flag, false, f);
    }

    void releaseAll() {
        down = {};
        moved[0] = moved[1] = turns = 0;
        if (ui.ready && ImGui::GetCurrentContext()) {
            ImGui::GetIO().ClearInputKeys();
            ImGui::GetIO().ClearInputMouse();
        }
    }

    // True: it was only of the game
    bool take(NSEvent* e) {
        if (!only || e.window != only->window) {
            // the mouse that the game holds is of no window
            if (!isHeld || e.window) return false;
        }
        switch (e.type) {
            case NSEventTypeMouseMoved:
            case NSEventTypeLeftMouseDragged:
            case NSEventTypeRightMouseDragged:
            case NSEventTypeOtherMouseDragged: moveMouse(e); return false;
            case NSEventTypeLeftMouseDown: button(0, true, e); return isHeld;
            case NSEventTypeLeftMouseUp: button(0, false, e); return false;
            case NSEventTypeRightMouseDown: button(1, true, e); return true;
            case NSEventTypeRightMouseUp: button(1, false, e); return true;
            case NSEventTypeOtherMouseDown: button(int(e.buttonNumber), true, e); return true;
            case NSEventTypeOtherMouseUp: button(int(e.buttonNumber), false, e); return true;
            case NSEventTypeScrollWheel: wheel(e); return true;
            case NSEventTypeFlagsChanged: sideKey(e); return true;
            case NSEventTypeKeyDown: {
                if (e.modifierFlags & NSEventModifierFlagCommand && [NSApp.mainMenu performKeyEquivalent:e]) return true;
                const int k = e.isARepeat ? keyOf[e.keyCode & 255] : keyOf[e.keyCode & 255] = keyIn(e);
                const bool writes = ui.ready && interfaceIsOpen() && (!e.isARepeat || ImGui::GetIO().WantTextInput);
                key(k, true, e.isARepeat, e.modifierFlags);
                // the text, with the accents and the other alphabets of the keyboard
                if (writes && !(e.modifierFlags & (NSEventModifierFlagCommand | NSEventModifierFlagControl))) [only->view interpretKeyEvents:@[e]];
                return true;
            }
            case NSEventTypeKeyUp: {
                const int k = std::exchange(keyOf[e.keyCode & 255], 0);
                key(k ? k : placeOf(e.keyCode), false, false, e.modifierFlags);
                return true;
            }
            default: return false;
        }
    }

    void fillScreen() {
        if (!only || !only->isFull) return;
        NSScreen* s = only->window.screen ?: NSScreen.mainScreen;
        [only->window setFrame:s.frame display:YES];
        // on the screens with a notch, the picture begins under it: what is at the top middle would be lost
        NSRect r = only->window.contentView.bounds;
        r.size.height -= s.safeAreaInsets.top;
        only->view.frame = r;
    }

    void resized() {
        if (!only) return;
        const CGSize p = only->pixels();
        only->layer.contentsScale = only->scale();
        if (ui.ready && p.width >= 1 && p.height >= 1) ui.renderer->resize(UINT(p.width), UINT(p.height));
    }

    NSString* textOf(const wchar_t* t) { return [[NSString alloc] initWithBytes:t length:std::wcslen(t) * sizeof *t encoding:NSUTF32LittleEndianStringEncoding]; }

    int ask(NSString* text, NSString* title, UINT icon) {
        ClipCursor(nullptr);
        NSAlert* a = [NSAlert new];
        a.messageText = title;
        a.informativeText = text;
        a.alertStyle = icon == MB_ICONERROR ? NSAlertStyleCritical : NSAlertStyleWarning;
        [a runModal];
        return 1;
    }
}

@implementation GameView {
    NSMutableAttributedString* marked;
}
- (bool)acceptsFirstResponder { return YES; }
- (bool)acceptsFirstMouse:(NSEvent*)e { return YES; }
- (bool)isFlipped { return NO; }
- (void)keyDown:(NSEvent*)e {}  // without it, macOS beeps
- (void)viewDidChangeBackingProperties { resized(); }
- (void)insertText:(id)s replacementRange:(NSRange)r {
    NSString* t = [s isKindOfClass:NSAttributedString.class] ? [s string] : s;
    marked = nil;
    if (ui.ready && interfaceIsOpen()) ImGui::GetIO().AddInputCharactersUTF8(t.UTF8String);
}
- (void)doCommandBySelector:(SEL)s {}  // the arrows and the others arrive as keys
- (void)setMarkedText:(id)s selectedRange:(NSRange)a replacementRange:(NSRange)b {
    marked = [s isKindOfClass:NSAttributedString.class] ? [s mutableCopy] : [[NSMutableAttributedString alloc] initWithString:s];
}
- (void)unmarkText { marked = nil; }
- (NSRange)selectedRange { return NSMakeRange(0, 0); }
- (NSRange)markedRange { return marked.length ? NSMakeRange(0, marked.length) : NSMakeRange(NSNotFound, 0); }
- (bool)hasMarkedText { return marked.length > 0; }
- (NSAttributedString*)attributedSubstringForProposedRange:(NSRange)r actualRange:(NSRangePointer)a { return nil; }
- (NSArray<NSAttributedStringKey>*)validAttributesForMarkedText { return @[]; }
- (NSUInteger)characterIndexForPoint:(NSPoint)p { return 0; }
- (NSRect)firstRectForCharacterRange:(NSRange)r actualRange:(NSRangePointer)a { return [self.window convertRectToScreen:[self convertRect:self.bounds toView:nil]]; }
@end

@implementation GameDelegate
- (void)windowDidBecomeKey:(NSNotification*)n { ui.focused = true; }
- (void)windowDidResignKey:(NSNotification*)n {
    releaseAll();
    if (!ui.unattended) ClipCursor(nullptr);
    ui.focused = false;
    ui.menuOpen = true;
    ui.shopOpen = ui.holdsEscape = false;
}
- (void)windowDidResize:(NSNotification*)n { resized(); }
- (void)windowDidChangeScreen:(NSNotification*)n { fillScreen(); }
- (void)applicationDidChangeScreenParameters:(NSNotification*)n { fillScreen(); }
- (bool)windowShouldClose:(NSWindow*)w {
    ui.quit = true;
    return NO;
}
- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication*)a {
    ui.quit = true;  // the game closes by itself, and saves
    return NSTerminateCancel;
}
- (void)hideWindow:(id)from { [only->window miniaturize:nil]; }
@end

// ---- what the rest of the application calls

HWND createWindow(HINSTANCE, bool full) {
    @autoreleasepool {
        delegate = [GameDelegate new];
        NSApp.delegate = delegate;
        NSApp.activationPolicy = NSApplicationActivationPolicyRegular;
        NSMenu *bar = [NSMenu new], *game = [NSMenu new];
        [game addItemWithTitle:@"Hide ValEngine" action:@selector(hide:) keyEquivalent:@"h"];
        [game addItemWithTitle:@"Quit ValEngine" action:@selector(terminate:) keyEquivalent:@"q"];
        [bar addItemWithTitle:@"" action:nil keyEquivalent:@""].submenu = game;
        NSApp.mainMenu = bar;
        NSEvent.mouseCoalescingEnabled = NO;  // every count, not one for each frame of the screen

        auto* w = new MacWindow;
        w->isFull = full;
        NSScreen* s = NSScreen.mainScreen;
        const double scale = s ? s.backingScaleFactor : 1;
        const NSRect r = full && s ? s.frame : NSMakeRect(80, 60, 1280 / scale, 720 / scale);
        w->window = [[GameWindow alloc] initWithContentRect:r styleMask:full ? NSWindowStyleMaskBorderless | NSWindowStyleMaskMiniaturizable
            : NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable backing:NSBackingStoreBuffered defer:NO];
        w->window.releasedWhenClosed = NO;
        w->window.title = @"ValEngine";
        w->window.backgroundColor = NSColor.blackColor;
        w->window.acceptsMouseMovedEvents = YES;
        w->window.delegate = delegate;
        NSView* back = [[NSView alloc] initWithFrame:NSMakeRect(0, 0, r.size.width, r.size.height)];
        w->view = [[GameView alloc] initWithFrame:back.bounds];
        w->layer = [CAMetalLayer layer];
        w->layer.opaque = YES;
        // the colors of the game are those of an ordinary screen
        const CGColorSpaceRef colors = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        w->layer.colorspace = colors;
        CGColorSpaceRelease(colors);
        w->view.layer = w->layer;
        w->view.wantsLayer = YES;
        w->view.autoresizingMask = NSViewWidthSizable | NSViewHeightSizable;
        [back addSubview:w->view];
        w->window.contentView = back;
        [w->window makeFirstResponder:w->view];
        only = w;
        if (full) {
            NSApp.presentationOptions = NSApplicationPresentationHideDock | NSApplicationPresentationHideMenuBar;
            fillScreen();
        }
        w->layer.contentsScale = w->scale();
        return w;
    }
}

CAMetalLayer* macLayer(HWND w) { return w ? w->layer : nil; }
bool macIsSeen(HWND w) { return w && w->window.visible && (w->window.occlusionState & NSWindowOcclusionStateVisible); }

BOOL PeekMessageW(MSG*, HWND, UINT, UINT, UINT) {
    static bool isLaunched = false;
    @autoreleasepool {
        if (!std::exchange(isLaunched, true)) [NSApp finishLaunching];
        while (NSEvent* e = [NSApp nextEventMatchingMask:NSEventMaskAny untilDate:nil inMode:NSDefaultRunLoopMode dequeue:YES])
            if (!take(e)) [NSApp sendEvent:e];
    }
    return FALSE;
}

void ShowWindow(HWND w, int how) {
    if (how == SW_SHOWNOACTIVATE) [w->window orderFrontRegardless];
    else [w->window makeKeyAndOrderFront:nil];
}
void SetForegroundWindow(HWND w) {
    [w->window makeKeyAndOrderFront:nil];
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
    [NSApp activateIgnoringOtherApps:YES];
#pragma clang diagnostic pop
}
HWND GetForegroundWindow() { return only && NSApp.isActive && only->window.keyWindow ? only : nullptr; }
BOOL IsIconic(HWND w) { return w->window.miniaturized; }
UINT GetDpiForWindow(HWND w) { return UINT(std::lround(96 * w->scale())); }
BOOL GetClientRect(HWND w, RECT* to) {
    const CGSize p = w ? w->pixels() : CGSizeMake(1280, 720);
    *to = {0, 0, LONG(p.width), LONG(p.height)};
    return TRUE;
}
int MapWindowPoints(HWND, HWND, POINT*, UINT) { return 1; }  // the one who asks only wants to hold the mouse, which needs no place
BOOL GetCursorPos(POINT* to) {
    // already of the window: ScreenToClient leaves it
    if (!only) return FALSE;
    const NSPoint p = [only->view convertPoint:[only->window convertPointFromScreen:NSEvent.mouseLocation] fromView:nil];
    *to = {LONG(p.x * only->scale()), LONG((only->view.bounds.size.height - p.y) * only->scale())};
    return TRUE;
}
BOOL ScreenToClient(HWND, POINT*) { return TRUE; }
BOOL ClientToScreen(HWND, POINT*) { return TRUE; }
short GetAsyncKeyState(int k) {
    const auto is = [](int q) { return down[size_t(q)]; };
    const bool d = k == VK_SHIFT ? is(VK_LSHIFT) || is(VK_RSHIFT) : k == VK_CONTROL ? is(VK_LCONTROL) || is(VK_RCONTROL) : k == VK_MENU ? is(VK_LMENU) || is(VK_RMENU)
        : k > 0 && k < 256 && is(k);
    return d ? short(0x8000) : short(0);
}

// The mouse of a game: it is not seen and does not leave, and what counts is how much it moves.
BOOL ClipCursor(const RECT* area) {
    const bool holds = area && only && GetForegroundWindow();
    if (holds == isHeld) return TRUE;
    isHeld = holds;
    moved[0] = moved[1] = turns = 0;
    if (holds) {
        // in the middle, so that no click goes to another window
        const NSRect r = [only->window convertRectToScreen:[only->view convertRect:only->view.bounds toView:nil]];
        CGWarpMouseCursorPosition(CGPointMake(NSMidX(r), NSMaxY(NSScreen.screens.firstObject.frame) - NSMidY(r)));
        [NSCursor hide];
    } else [NSCursor unhide];
    CGAssociateMouseAndMouseCursorPosition(!holds);
    return TRUE;
}

int MessageBoxA(HWND, const char* text, const char* title, UINT icon) { return ask(@(text) ?: @"", @(title) ?: @"", icon); }
int MessageBoxW(HWND, const wchar_t* text, const wchar_t* title, UINT icon) { return ask(textOf(text), textOf(title), icon); }

// ---- the window of the interface

static CFAbsoluteTime frameAt;

bool ImGui_ImplWin32_Init(void*) {
    ImGuiIO& io = ImGui::GetIO();
    io.BackendPlatformName = "mac_window";
    io.BackendFlags |= ImGuiBackendFlags_HasMouseCursors;
    ImGuiPlatformIO& p = ImGui::GetPlatformIO();
    p.Platform_SetClipboardTextFn = [](ImGuiContext*, const char* text) {
        [NSPasteboard.generalPasteboard clearContents];
        [NSPasteboard.generalPasteboard setString:@(text) ?: @"" forType:NSPasteboardTypeString];
    };
    p.Platform_GetClipboardTextFn = [](ImGuiContext*) -> const char* {
        static std::string text;
        NSString* s = [NSPasteboard.generalPasteboard stringForType:NSPasteboardTypeString];
        text = s ? s.UTF8String : "";
        return text.c_str();
    };
    p.Platform_OpenInShellFn = [](ImGuiContext*, const char*) { return false; };
    frameAt = CFAbsoluteTimeGetCurrent();
    return true;
}

void ImGui_ImplWin32_Shutdown() {
    ImGuiIO& io = ImGui::GetIO();
    io.BackendPlatformName = nullptr;
    io.BackendFlags &= ~ImGuiBackendFlags_HasMouseCursors;
}

void ImGui_ImplWin32_NewFrame() {
    ImGuiIO& io = ImGui::GetIO();
    const CGSize p = only->pixels();
    io.DisplaySize = {float(p.width), float(p.height)};
    const CFAbsoluteTime t = CFAbsoluteTimeGetCurrent();
    io.DeltaTime = float(std::max(1e-5, t - std::exchange(frameAt, t)));
    if (ui.unattended || isHeld || !interfaceIsOpen() || !only->window.keyWindow) return;
    static ImGuiMouseCursor shown = -1;
    const ImGuiMouseCursor c = ImGui::GetMouseCursor();
    if (c == shown) return;
    shown = c;
    NSCursor* k = c == ImGuiMouseCursor_TextInput ? NSCursor.IBeamCursor : c == ImGuiMouseCursor_Hand ? NSCursor.pointingHandCursor
        : c == ImGuiMouseCursor_ResizeEW ? NSCursor.resizeLeftRightCursor : c == ImGuiMouseCursor_ResizeNS ? NSCursor.resizeUpDownCursor
        : c == ImGuiMouseCursor_NotAllowed ? NSCursor.operationNotAllowedCursor : NSCursor.arrowCursor;
    [k set];
}
