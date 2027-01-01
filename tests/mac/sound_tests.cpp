// The mixer of the Mac build, without an output: what would be heard, sample by sample.
#include <xaudio2.h>
#include <xapofx.h>
#include <xaudio2fx.h>
#include "engine/audio/sound.h"
#include <wrl/client.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

static int failures = 0;
static void check(bool ok, const char* what) {
    std::printf("%s %s\n", ok ? "ok  " : "FAIL", what);
    failures += !ok;
}

struct Rig {
    Microsoft::WRL::ComPtr<IXAudio2> x;
    IXAudio2MasteringVoice* out = nullptr;
    Rig() {
        XAudio2Create(&x);
        x->CreateMasteringVoice(&out, 2, 48000);
    }
    ~Rig() { out->DestroyVoice(); }
    IXAudio2SourceVoice* source(int channels, int rate, IXAudio2Voice* to = nullptr) {
        const WAVEFORMATEX f{WAVE_FORMAT_PCM, WORD(channels), DWORD(rate), DWORD(rate * channels * 2), WORD(channels * 2), 16, 0};
        XAUDIO2_SEND_DESCRIPTOR d{0, to};
        const XAUDIO2_VOICE_SENDS s{1, &d};
        IXAudio2SourceVoice* v = nullptr;
        x->CreateSourceVoice(&v, &f, 0, 2, nullptr, to ? &s : nullptr);
        return v;
    }
    static void give(IXAudio2SourceVoice* v, const std::vector<short>& pcm, UINT32 begin = 0, UINT32 loops = 0) {
        XAUDIO2_BUFFER b{};
        b.AudioBytes = UINT32(pcm.size() * 2);
        b.pAudioData = reinterpret_cast<const BYTE*>(pcm.data());
        b.PlayBegin = begin;
        b.LoopCount = loops;
        v->SubmitSourceBuffer(&b);
    }
    std::vector<float> hear(UINT32 n) {
        std::vector<float> r(n * 2);
        x->render(r.data(), n);
        return r;
    }
};

static bool isNear(float a, float b, float t = 1e-3f) { return std::fabs(a - b) <= t; }
static float wave(size_t k, double period) { return float(16000 * std::sin(double(k) * 6.283185307 / period) / 32768); }

int main() {
    soundHasNoOutput = true;
    std::vector<short> ramp(1000), quiet(100);
    for (size_t k = 0; k < ramp.size(); k++) ramp[k] = short(k * 16);
    {
        Rig r;
        auto* v = r.source(1, 48000);
        Rig::give(v, quiet);
        Rig::give(v, ramp);
        v->Start();
        const auto h = r.hear(1200);
        bool same = true;
        for (size_t k = 0; k < 1200; k++) {
            const float e = k < 100 || k >= 1100 ? 0 : float(ramp[k - 100]) / 32768;
            same &= isNear(h[k * 2], e, 1e-6f) && isNear(h[k * 2 + 1], e, 1e-6f);
        }
        check(same, "one sound after the other, exact to the sample, in both ears");
        XAUDIO2_VOICE_STATE s;
        v->GetState(&s);
        check(s.BuffersQueued == 0, "it says that it has ended");
        v->DestroyVoice();
    }
    {
        Rig r;
        auto* v = r.source(1, 48000);
        Rig::give(v, ramp, 500);
        const float left[2]{1, 0};
        v->SetOutputMatrix(nullptr, 1, 2, left);
        v->SetVolume(.5f);
        v->Start();
        const auto h = r.hear(10);
        check(isNear(h[0], 500 * 16 / 32768.f * .5f) && h[1] == 0, "it starts where it is told, on its side and with its volume");
        v->DestroyVoice();
    }
    {
        Rig r;
        std::vector<short> round(480), slow(2400);
        for (size_t k = 0; k < round.size(); k++) round[k] = short(std::lround(wave(k, 48) * 32768));
        for (size_t k = 0; k < slow.size(); k++) slow[k] = short(std::lround(wave(k, 24) * 32768));
        auto* v = r.source(1, 48000);
        Rig::give(v, round, 0, XAUDIO2_LOOP_INFINITE);
        v->Start();
        const auto h = r.hear(4800);
        float worst = 0;
        for (size_t k = 0; k < 4800; k++) worst = std::max(worst, std::fabs(h[k * 2] - wave(k, 48)));
        check(worst < 1e-3f, "what goes around does it without a gap");
        v->SetFrequencyRatio(1.5f);
        r.hear(480);
        const auto up = r.hear(4800);
        int crossings = 0;
        for (size_t k = 1; k < 4800; k++) crossings += up[k * 2 - 2] < 0 && up[k * 2] >= 0;
        check(std::abs(crossings - 150) <= 1, "its pitch goes up");
        v->DestroyVoice();

        v = r.source(1, 24000);
        Rig::give(v, slow);
        v->Start();
        const auto l = r.hear(4700);
        worst = 0;
        for (size_t k = 10; k < 4700; k++) worst = std::max(worst, std::fabs(l[k * 2] - wave(k, 48)));
        check(worst < 6e-3f, "other rates are heard at their pitch");
        v->DestroyVoice();
    }
    {
        Rig r;
        IXAudio2SubmixVoice *level = nullptr, *blend = nullptr;
        r.x->CreateSubmixVoice(&level, 2, 48000, 0, 1);
        XAUDIO2_SEND_DESCRIPTOR d{0, level};
        const XAUDIO2_VOICE_SENDS to{1, &d};
        r.x->CreateSubmixVoice(&blend, 2, 48000, 0, 0, &to);
        Microsoft::WRL::ComPtr<IUnknown> limiter, meter;
        FXMASTERINGLIMITER_PARAMETERS p{FXMASTERINGLIMITER_DEFAULT_RELEASE, FXMASTERINGLIMITER_MIN_LOUDNESS};
        CreateFX(__uuidof(FXMasteringLimiter), &limiter, &p, sizeof p);
        XAudio2CreateVolumeMeter(&meter);
        XAUDIO2_EFFECT_DESCRIPTOR e[2]{{limiter.Get(), TRUE, 2}, {meter.Get(), TRUE, 2}};
        const XAUDIO2_EFFECT_CHAIN c{2, e};
        blend->SetEffectChain(&c);
        std::vector<short> loud(48000);
        for (size_t k = 0; k < loud.size(); k++) loud[k] = short(30000 * std::sin(double(k) * .05));
        std::vector<IXAudio2SourceVoice*> all;
        for (int k = 0; k < 5; k++) {
            all.push_back(r.source(1, 48000, blend));
            Rig::give(all.back(), loud);
            all.back()->Start();
        }
        const auto h = r.hear(9600);
        float most = 0, jump = 0;
        for (size_t k = 1; k < 9600; k++) {
            most = std::max(most, std::fabs(h[k * 2]));
            jump = std::max(jump, std::fabs(h[k * 2] - h[k * 2 - 2]));
        }
        std::printf("     highest %g, widest step %g\n", most, jump);
        check(most > .9f && most <= .9801f, "five loud sounds together stay under the maximum");
        check(jump < .2f, "and without clicks");
        float peaks[2]{}, mean[2]{};
        XAUDIO2FX_VOLUMEMETER_LEVELS l{peaks, mean, 2};
        check(blend->GetEffectParameters(1, &l, sizeof l) == S_OK && peaks[0] > .5f, "the meter sees them");
        level->SetVolume(0);
        r.hear(512);
        const auto none = r.hear(512);
        check(std::all_of(none.begin(), none.end(), [](float s) { return s == 0; }), "the volume of everything");
        for (auto* v : all) v->DestroyVoice();
        blend->DestroyVoice();
        level->DestroyVoice();
    }
    {
        // the engine's own Sound over it
        Sound s;
        std::string error;
        check(s.init(error), "the sound of the game opens");
        SoundEvent shot;
        shot.voices.push_back({});
        shot.voices[0].variations.push_back({1, 48000, ramp});
        s.play(shot);
        check(s.sounding() == 1, "and plays");
        s.muteAll();
        check(s.sounding() == 0, "and goes quiet");
    }
    return failures ? 1 : 0;
}
