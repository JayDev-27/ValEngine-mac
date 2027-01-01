// VideoPlayer on the Mac: AVFoundation decodes, plays the sound and keeps both together, as Media Foundation does on Windows (engine/video/video_player.cpp).
#import <AVFoundation/AVFoundation.h>
#import <CoreVideo/CoreVideo.h>
#include "engine/video/video_player.h"
#include <wrl/client.h>
#include <algorithm>
#include <cmath>

template <class T> using P = Microsoft::WRL::ComPtr<T>;

struct VideoPlayer::Data {
    P<ID3D11Device> device;
    P<ID3D11DeviceContext> context;
    AVPlayer* player = nil;
    AVPlayerItem* item = nil;
    AVPlayerItemVideoOutput* output = nil;
    P<ID3D11Texture2D> texture;
    P<ID3D11ShaderResourceView> view;
    UINT width = 0, height = 0;
    bool hasImage = false, onlySound = false, hasSound = false, plays = false, prepared = false;
    double rate = 1, wanted = 0;
    float volume = 1;
    std::shared_ptr<int> seeking = std::make_shared<int>(0);  // how many are still being looked for
    std::string error;

    bool ended() const {
        const double d = CMTimeGetSeconds(item.duration);
        return item && std::isfinite(d) && d > 0 && CMTimeGetSeconds(player.currentTime) >= d - .02;
    }

    void take(CVPixelBufferRef image) {
        const UINT w = UINT(CVPixelBufferGetWidth(image)), h = UINT(CVPixelBufferGetHeight(image));
        if (!texture || w != width || h != height) {
            view.Reset();
            texture.Reset();
            const CD3D11_TEXTURE2D_DESC t(DXGI_FORMAT_B8G8R8A8_UNORM, w, h, 1, 1, D3D11_BIND_SHADER_RESOURCE);
            if (FAILED(device->CreateTexture2D(&t, nullptr, &texture)) || FAILED(device->CreateShaderResourceView(texture.Get(), nullptr, &view))) {
                error = "The video image could not be created";
                return;
            }
            width = w;
            height = h;
        }
        if (CVPixelBufferLockBaseAddress(image, kCVPixelBufferLock_ReadOnly) != kCVReturnSuccess) return;
        context->UpdateSubresource(texture.Get(), 0, nullptr, CVPixelBufferGetBaseAddress(image), UINT(CVPixelBufferGetBytesPerRow(image)), 0);
        CVPixelBufferUnlockBaseAddress(image, kCVPixelBufferLock_ReadOnly);
        hasImage = true;
    }
};

VideoPlayer::VideoPlayer() : d_(std::make_unique<Data>()) {}
VideoPlayer::~VideoPlayer() { close(); }

bool VideoPlayer::init(ID3D11Device* device, std::string&) {
    d_->device = P<ID3D11Device>(device);
    device->GetImmediateContext(&d_->context);
    return true;
}

void VideoPlayer::open(const std::filesystem::path& file, bool onlySound) {
    close();
    d_->onlySound = onlySound;
    std::error_code e;
    if (!std::filesystem::exists(file, e)) {
        d_->error = "Video file not found";
        return;
    }
    @autoreleasepool {
        AVURLAsset* asset = [AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:@(file.c_str())] options:@{AVURLAssetPreferPreciseDurationAndTimingKey: @YES}];
        d_->item = [AVPlayerItem playerItemWithAsset:asset];
        d_->item.audioTimePitchAlgorithm = AVAudioTimePitchAlgorithmTimeDomain;
        if (!onlySound) {
            d_->output = [[AVPlayerItemVideoOutput alloc] initWithPixelBufferAttributes:@{(id)kCVPixelBufferPixelFormatTypeKey: @(kCVPixelFormatType_32BGRA)}];
            [d_->item addOutput:d_->output];
        }
        d_->player = [AVPlayer playerWithPlayerItem:d_->item];
        d_->player.actionAtItemEnd = AVPlayerActionAtItemEndPause;
        d_->player.automaticallyWaitsToMinimizeStalling = NO;
        d_->player.preventsDisplaySleepDuringVideoPlayback = NO;
        d_->player.volume = d_->volume;
    }
}

void VideoPlayer::close() {
    [d_->player pause];
    d_->player = nil;
    d_->item = nil;
    d_->output = nil;
    d_->view.Reset();
    d_->texture.Reset();
    d_->hasImage = d_->hasSound = d_->onlySound = d_->plays = d_->prepared = false;
    d_->seeking = std::make_shared<int>(0);
    d_->wanted = 0;
    d_->rate = 1;
    d_->width = d_->height = 0;
    d_->error.clear();
}

void VideoPlayer::update(bool wantsImage) {
    Data& d = *d_;
    if (!d.player || !d.error.empty()) return;
    @autoreleasepool {
        if (d.item.status == AVPlayerItemStatusFailed) {
            d.error = std::string("macOS cannot play this video (") + (d.item.error.localizedDescription.UTF8String ?: "unknown format") + ")";
            return;
        }
        if (d.item.status != AVPlayerItemStatusReadyToPlay) return;
        if (!std::exchange(d.prepared, true)) {
            bool image = false, sound = false;
            for (AVPlayerItemTrack* t in d.item.tracks) {
                image |= [t.assetTrack.mediaType isEqualToString:AVMediaTypeVideo];
                sound |= [t.assetTrack.mediaType isEqualToString:AVMediaTypeAudio];
                if (d.onlySound && [t.assetTrack.mediaType isEqualToString:AVMediaTypeVideo]) t.enabled = NO;
            }
            if (!d.onlySound && !image) {
                d.error = "This file has no image";
                return;
            }
            // a silent one still counts the time, which is all that is asked
            d.hasSound = d.onlySound;
            (void)sound;
            if (d.plays) play();
        }
        if (d.plays && d.ended()) d.plays = false;
        if (d.onlySound || (d.hasImage && !wantsImage)) return;
        const CMTime at = d.player.rate != 0 ? [d.output itemTimeForHostTime:CACurrentMediaTime()] : d.player.currentTime;
        if (d.hasImage && ![d.output hasNewPixelBufferForItemTime:at]) return;
        if (const CVPixelBufferRef image = [d.output copyPixelBufferForItemTime:at itemTimeForDisplay:nil]) {
            d.take(image);
            CVPixelBufferRelease(image);
        }
    }
}

void VideoPlayer::play() {
    if (!d_->player) return;
    if (d_->ended()) seek(0);
    d_->plays = true;
    if (d_->prepared) [d_->player playImmediatelyAtRate:float(d_->rate)];
}
void VideoPlayer::pause() {
    d_->plays = false;
    [d_->player pause];
}
void VideoPlayer::seek(double seconds) {
    d_->wanted = std::max(0., seconds);
    if (!d_->player) return;
    const auto seeking = d_->seeking;
    ++*seeking;
    // the answer comes to the thread of the window, which is also the one that reads the count
    [d_->item seekToTime:CMTimeMakeWithSeconds(d_->wanted, 90000) toleranceBefore:kCMTimeZero toleranceAfter:kCMTimeZero completionHandler:^(bool) {
        dispatch_async(dispatch_get_main_queue(), ^{ --*seeking; });
    }];
}
void VideoPlayer::setRate(double rate) {
    d_->rate = rate;
    if (d_->plays && d_->prepared) d_->player.rate = float(rate);
}
void VideoPlayer::setVolume(float volume) {
    d_->volume = std::clamp(volume, 0.f, 1.f);
    d_->player.volume = d_->volume;
}
bool VideoPlayer::isReady() const { return d_->hasImage || d_->hasSound; }
bool VideoPlayer::isOnlySound() const { return d_->onlySound; }
bool VideoPlayer::isPlaying() const { return d_->player && d_->plays && !d_->ended(); }
bool VideoPlayer::isSeeking() const { return *d_->seeking > 0; }
bool VideoPlayer::hasEnded() const { return d_->player && !isSeeking() && d_->ended(); }
double VideoPlayer::time() const {
    if (!d_->player) return 0;
    const double t = isSeeking() ? d_->wanted : CMTimeGetSeconds(d_->player.currentTime);
    return std::isfinite(t) ? t : 0;
}
double VideoPlayer::duration() const {
    const double s = d_->item ? CMTimeGetSeconds(d_->item.duration) : 0;
    return std::isfinite(s) ? s : 0;
}
float VideoPlayer::aspect() const { return d_->height ? float(d_->width) / float(d_->height) : 16.f / 9; }
ID3D11ShaderResourceView* VideoPlayer::image() const { return d_->hasImage ? d_->view.Get() : nullptr; }
const std::string& VideoPlayer::error() const { return d_->error; }

// Decodes the sound of a file. take: second where the piece starts, samples, how many of each channel, channels, rate.
template <class Take> static void readSound(const std::filesystem::path& file, Take take) {
    @autoreleasepool {
        AVURLAsset* asset = [AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:@(file.c_str())] options:nil];
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
        AVAssetTrack* track = [asset tracksWithMediaType:AVMediaTypeAudio].firstObject;  // it is already away from the main thread
#pragma clang diagnostic pop
        AVAssetReader* reader = track ? [AVAssetReader assetReaderWithAsset:asset error:nil] : nil;
        if (!reader) return;
        AVAssetReaderTrackOutput* output = [AVAssetReaderTrackOutput assetReaderTrackOutputWithTrack:track outputSettings:@{AVFormatIDKey: @(kAudioFormatLinearPCM),
            AVLinearPCMBitDepthKey: @32, AVLinearPCMIsFloatKey: @YES, AVLinearPCMIsBigEndianKey: @NO, AVLinearPCMIsNonInterleaved: @NO}];
        if (![reader canAddOutput:output]) return;
        [reader addOutput:output];
        if (![reader startReading]) return;
        std::vector<float> samples;
        while (const CMSampleBufferRef b = [output copyNextSampleBuffer]) {
            const auto* f = CMAudioFormatDescriptionGetStreamBasicDescription(CMSampleBufferGetFormatDescription(b));
            const CMBlockBufferRef data = CMSampleBufferGetDataBuffer(b);
            if (f && data && f->mChannelsPerFrame) {
                const size_t size = CMBlockBufferGetDataLength(data);
                samples.resize(size / 4);
                if (CMBlockBufferCopyDataBytes(data, 0, samples.size() * 4, samples.data()) == noErr)
                    take(std::max(0., CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(b))), samples.data(), samples.size() / f->mChannelsPerFrame,
                        size_t(f->mChannelsPerFrame), unsigned(f->mSampleRate));
            }
            CFRelease(b);
        }
    }
}

#include "engine/video/sound_reading.h"
