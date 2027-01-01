// The dialog of macOS that chooses a video. It belongs to the thread of the window, and the game goes on being drawn behind it.
#import <AppKit/AppKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>
#include "app/file_picker.h"
#include "app/window.h"
#include <chrono>

void FilePicker::open(HWND) {
    if (ui.unattended || choice_.valid()) return;
    auto answer = std::make_shared<std::promise<std::filesystem::path>>();
    choice_ = answer->get_future();
    NSOpenPanel* panel = [NSOpenPanel openPanel];
    panel.message = @"Choose the video of the song";
    panel.allowedContentTypes = @[UTTypeMovie, UTTypeAudio];
    panel.level = NSModalPanelWindowLevel;
    [panel beginWithCompletionHandler:^(NSModalResponse r) {
        answer->set_value(r == NSModalResponseOK ? std::filesystem::path(panel.URL.fileSystemRepresentation) : std::filesystem::path());
    }];
}

std::filesystem::path FilePicker::poll() {
    if (!choice_.valid() || choice_.wait_for(std::chrono::seconds(0)) != std::future_status::ready) return {};
    return choice_.get();
}
