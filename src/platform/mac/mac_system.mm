// What the application asks of the system and is not of its window: see include/windows.h
#import <AppKit/AppKit.h>
#import <CoreText/CoreText.h>
#include "platform/mac/mac_letters.h"
#include <mach-o/dyld.h>
#include <mach/mach.h>
#include <pthread.h>
#include <time.h>
#include <windows.h>
#include <psapi.h>
#include <shellapi.h>
#include <vector>

static NSString* textOf(const wchar_t* t) {
    return t ? [[NSString alloc] initWithBytes:t length:std::wcslen(t) * sizeof *t encoding:NSUTF32LittleEndianStringEncoding] : @"";
}

void Sleep(DWORD milliseconds) {
    const timespec t{time_t(milliseconds / 1000), long(milliseconds % 1000) * 1000000};
    nanosleep(&t, nullptr);
}

void SetThreadPriority(HANDLE, int) { pthread_set_qos_class_self_np(QOS_CLASS_UTILITY, 0); }

DWORD GetCurrentThreadId() {
    uint64_t id = 0;
    pthread_threadid_np(nullptr, &id);
    return DWORD(id);
}

DWORD GetModuleFileNameW(HMODULE, wchar_t* to, DWORD size) {
    char b[4096];
    uint32_t n = sizeof b;
    std::error_code e;
    std::wstring name;
    if (!_NSGetExecutablePath(b, &n)) name = std::filesystem::canonical(b, e).wstring();
    if (name.empty() || name.size() >= size) return 0;
    std::wmemcpy(to, name.c_str(), name.size() + 1);
    return DWORD(name.size());
}

BOOL GetProcessMemoryInfo(HANDLE, PROCESS_MEMORY_COUNTERS* to, DWORD) {
    task_vm_info_data_t v{};
    mach_msg_type_number_t n = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, reinterpret_cast<task_info_t>(&v), &n) != KERN_SUCCESS) return FALSE;
    to->WorkingSetSize = size_t(v.phys_footprint);
    return TRUE;
}

static std::vector<std::wstring> words;
void keepCommandLine(int argc, char** argv) {
    for (int k = 0; k < argc; k++) words.push_back(std::filesystem::path(argv[k]).wstring());
}
wchar_t** CommandLineToArgvW(const wchar_t*, int* argc) {
    static std::vector<wchar_t*> all;
    all.clear();
    for (std::wstring& w : words) all.push_back(w.data());
    *argc = int(all.size());
    all.push_back(nullptr);
    return all.data();
}

HINSTANCE ShellExecuteW(HWND, const wchar_t*, const wchar_t* what, const wchar_t*, const wchar_t*, int) {
    @autoreleasepool {
        NSString* t = textOf(what);
        NSURL* url = [t hasPrefix:@"/"] ? [NSURL fileURLWithPath:t] : [NSURL URLWithString:t];
        return reinterpret_cast<HINSTANCE>(intptr_t(url && [NSWorkspace.sharedWorkspace openURL:url] ? 33 : 0));
    }
}

bool moveToTrash(const std::filesystem::path& file) {
    @autoreleasepool {
        return [NSFileManager.defaultManager trashItemAtURL:[NSURL fileURLWithPath:@(file.c_str())] resultingItemURL:nil error:nil];
    }
}

// ---- letters

namespace {
    struct Drawing {
        MacLetters* to;
        CGPoint at, last;
        void line(CGPoint p) {
            to->shapes.back().push_back({float(at.x + p.x), float(at.y - p.y)});
            last = p;
        }
    };
    CGPoint mixed(CGPoint a, CGPoint b, double t) { return {a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t}; }
}

MacLetters lettersOf(const std::wstring& text) {
    MacLetters r;
    @autoreleasepool {
        NSFont* font = [NSFont fontWithName:@"HelveticaNeue-Bold" size:1000] ?: [NSFont boldSystemFontOfSize:1000];
        NSAttributedString* s = [[NSAttributedString alloc] initWithString:textOf(text.c_str()) attributes:@{NSFontAttributeName: font}];
        const CTLineRef line = CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)s);
        Drawing d{&r, {0, font.ascender}, {}};
        bool isFirst = true;
        for (id run in (__bridge NSArray*)CTLineGetGlyphRuns(line)) {
            const CTRunRef q = (__bridge CTRunRef)run;
            const CTFontRef f = (__bridge CTFontRef)((__bridge NSDictionary*)CTRunGetAttributes(q))[NSFontAttributeName];
            const CFIndex n = CTRunGetGlyphCount(q);
            std::vector<CGGlyph> glyphs(static_cast<size_t>(n));
            std::vector<CGPoint> places(glyphs.size());
            CTRunGetGlyphs(q, {0, 0}, glyphs.data());
            CTRunGetPositions(q, {0, 0}, places.data());
            for (size_t k = 0; k < glyphs.size(); k++) {
                if (std::exchange(isFirst, false)) r.first = float(CTFontGetAdvancesForGlyphs(f, kCTFontOrientationHorizontal, &glyphs[k], nullptr, 1));
                d.at.x = places[k].x;
                const CGPathRef path = CTFontCreatePathForGlyph(f, glyphs[k], nullptr);
                if (!path) continue;  // a space
                CGPathApply(path, &d, [](void* to, const CGPathElement* e) {
                    Drawing& w = *static_cast<Drawing*>(to);
                    const CGPoint *p = e->points, a = w.last;
                    constexpr int kSteps = 12;
                    switch (e->type) {
                        case kCGPathElementMoveToPoint: w.to->shapes.emplace_back(); w.line(p[0]); break;
                        case kCGPathElementAddLineToPoint: w.line(p[0]); break;
                        case kCGPathElementAddQuadCurveToPoint:
                            for (int i = 1; i <= kSteps; i++) {
                                const double t = double(i) / kSteps;
                                w.line(mixed(mixed(a, p[0], t), mixed(p[0], p[1], t), t));
                            }
                            break;
                        case kCGPathElementAddCurveToPoint:
                            for (int i = 1; i <= kSteps; i++) {
                                const double t = double(i) / kSteps;
                                const CGPoint b = mixed(p[0], p[1], t);
                                w.line(mixed(mixed(mixed(a, p[0], t), b, t), mixed(b, mixed(p[1], p[2], t), t), t));
                            }
                            break;
                        case kCGPathElementCloseSubpath: break;
                    }
                });
                CGPathRelease(path);
            }
        }
        CFRelease(line);
    }
    return r;
}
