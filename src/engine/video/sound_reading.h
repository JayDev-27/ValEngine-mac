// What is measured of the sound of a file, over the readSound of each system: video_player.cpp and platform/mac/mac_video_player.mm include it at their end.
#pragma once

std::vector<float> readAudioPeaks(const std::filesystem::path& file, int slicesPerSecond) {
    std::vector<float> peaks;
    readSound(file, [&](double start, const float* s, size_t count, size_t channels, unsigned rate) {
        for (size_t i = 0; i < count * channels; i++) {
            const size_t k = size_t((start + double(i / channels) / rate) * slicesPerSecond);
            if (k >= peaks.size()) peaks.resize(k + 1);
            peaks[k] = std::max(peaks[k], std::min(1.f, std::fabs(s[i])));
        }
    });
    return peaks;
}

SoundTrack readSoundTrack(const std::filesystem::path& file) {
    SoundTrack t;
    readSound(file, [&](double start, const float* s, size_t count, size_t channels, unsigned rate) {
        const size_t together = std::max(1u, (rate + 12000) / 24000);
        t.rate = int(rate / together);
        const size_t first = size_t(std::llround(start * rate));
        if (const size_t end = (first + count) / together + 1; end > t.middle.size()) {
            t.middle.resize(end);
            t.side.resize(end);
        }
        for (size_t i = 0; i < count; i++) {
            const float left = s[i * channels], right = channels > 1 ? s[i * channels + 1] : left;
            t.middle[(first + i) / together] += (left + right) / float(2 * together);
            t.side[(first + i) / together] += (left - right) / float(2 * together);
        }
    });
    return t;
}
