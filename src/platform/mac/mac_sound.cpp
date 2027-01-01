// The mixer behind include/xaudio2.h. Core Audio asks for the next samples from a thread of its own, which must never wait long: what is done
// with the door closed is short, and nothing is created or released there.
#include <xaudio2.h>
#include <xapofx.h>
#include <xaudio2fx.h>
#include <AudioToolbox/AudioToolbox.h>
#include <os/lock.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <deque>
#include <vector>

bool soundHasNoOutput = false;

namespace {
    constexpr UINT32 kRate = 48000, kMost = 512;  // samples of each step
    using Block = std::array<std::array<float, kMost>, 2>;

    // The thread of the sound comes before everything: with this one, whoever holds the door goes at its pace
    class Door {
    public:
        void lock() { os_unfair_lock_lock(&l_); }
        void unlock() { os_unfair_lock_unlock(&l_); }
    private:
        os_unfair_lock l_ = OS_UNFAIR_LOCK_INIT;
    };

    // Keeps the sum under the maximum. It hears 1.5 ms ahead, so it is already down when the peak comes, and goes back slowly.
    class Limiter : public FXMasteringLimiter {
    public:
        void run(Block& b, UINT32 n) {
            for (UINT32 i = 0; i < n; i++) {
                const float l = b[0][i], r = b[1][i], peak = std::max(std::fabs(l), std::fabs(r)), wants = peak > kTop ? kTop / peak : 1;
                // the lowest of those that are still to come out
                while (!lows_.empty() && lows_.back().gain >= wants) lows_.pop_back();
                lows_.push_back({at_, wants});
                if (lows_.front().at + kAhead < at_) lows_.pop_front();
                held_ = std::min(lows_.front().gain, held_ + (1 - held_) * kBack);
                // the mean of them all: it goes down in a straight line, without a click
                sum_ += held_ - gains_[at_ % kAhead];
                gains_[at_ % kAhead] = held_;
                const float gain = float(std::min(1., sum_ / kAhead));
                auto& old = late_[at_ % kAhead];
                b[0][i] = std::clamp(old[0] * gain, -1.f, 1.f);
                b[1][i] = std::clamp(old[1] * gain, -1.f, 1.f);
                old = {l, r};
                at_++;
            }
        }
        Limiter() { gains_.fill(1); }
    private:
        static constexpr size_t kAhead = 72;
        static constexpr float kTop = .98f, kBack = 1.f / (.06f * kRate);
        struct Low { size_t at; float gain; };
        // never more than kAhead of them: a ring, so that nothing is created while it sounds
        class Ring {
        public:
            bool empty() const { return from_ == to_; }
            Low& front() { return all_[from_ % all_.size()]; }
            Low& back() { return all_[(to_ - 1) % all_.size()]; }
            void push_back(Low l) { all_[to_++ % all_.size()] = l; }
            void pop_back() { to_--; }
            void pop_front() { from_++; }
        private:
            std::array<Low, kAhead + 2> all_{};
            size_t from_ = 0, to_ = 0;
        } lows_;
        std::array<std::array<float, 2>, kAhead> late_{};
        std::array<double, kAhead> gains_{};
        double sum_ = kAhead;
        float held_ = 1;
        size_t at_ = kAhead;
    };

    class Meter : public IUnknown {
    public:
        float peak[2]{};
        void run(const Block& b, UINT32 n) {
            for (size_t c = 0; c < 2; c++) {
                peak[c] = 0;
                for (UINT32 i = 0; i < n; i++) peak[c] = std::max(peak[c], std::fabs(b[c][i]));
            }
        }
    };

    class Engine;

    // A mix: the output, or what goes before it
    struct Mix {
        Mix* to = nullptr;
        UINT32 stage = 0;
        float volume = 1, was = 1;
        Limiter* limiter = nullptr;
        Meter* meter = nullptr;
        Block sum{};
    };

    template <class Base> class MixVoice : public Base {
    public:
        Mix m;
        Engine* e;
        explicit MixVoice(Engine* engine) : e(engine) {}
        ~MixVoice() override {
            if (m.limiter) m.limiter->Release();
            if (m.meter) m.meter->Release();
        }
        void DestroyVoice() override;
        HRESULT SetVolume(float v) override;
        void GetVolume(float* to) override { *to = m.volume; }
        HRESULT SetOutputMatrix(IXAudio2Voice*, UINT32, UINT32, const float*) override { return E_NOTIMPL; }
        HRESULT SetEffectChain(const XAUDIO2_EFFECT_CHAIN* c) override;
        HRESULT GetEffectParameters(UINT32, void* to, UINT32) override;
    };

    class Source : public IXAudio2SourceVoice {
    public:
        Engine* e;
        Mix* to = nullptr;
        UINT32 channels = 1;
        double step = 1, ratio = 1;  // samples of the sound for each one of the output
        struct Piece { const short* s; UINT32 total, from; bool circles; };
        // the ones that were played are taken away by whoever asks for the state
        std::deque<Piece> pieces;
        size_t first = 0;  // of those, the one that is playing
        double at = 0;
        bool plays = false, isNew = true;
        float volume = 1, matrix[4]{1, 0, 0, 1}, was[4]{};

        explicit Source(Engine* engine) : e(engine) {}
        void DestroyVoice() override;
        HRESULT SetVolume(float v) override;
        void GetVolume(float* v) override { *v = volume; }
        HRESULT SetOutputMatrix(IXAudio2Voice*, UINT32 from, UINT32 outputs, const float* l) override;
        HRESULT SetEffectChain(const XAUDIO2_EFFECT_CHAIN*) override { return E_NOTIMPL; }
        HRESULT GetEffectParameters(UINT32, void*, UINT32) override { return E_NOTIMPL; }
        HRESULT Start() override;
        HRESULT SubmitSourceBuffer(const XAUDIO2_BUFFER* b) override;
        HRESULT SetFrequencyRatio(float r) override;
        void GetState(XAUDIO2_VOICE_STATE* s, UINT32) override;

        static float sample(const Piece& p, long i, UINT32 c, UINT32 n) {
            if (p.circles) i = (i % long(p.total) + long(p.total)) % long(p.total);
            else if (i < 0 || i >= long(p.total)) return 0;
            return float(p.s[size_t(i) * n + c]) / 32768;
        }

        void add(UINT32 n) {
            if (!plays || first >= pieces.size()) return;
            // [left of 0, right of 0, left of 1, right of 1]
            float now[4], change[4], g[4];
            for (size_t k = 0; k < 4; k++) {
                now[k] = volume * matrix[k];
                g[k] = isNew ? now[k] : was[k];
                change[k] = (now[k] - g[k]) / float(n);  // no step in the volume: it would be heard
                was[k] = now[k];
            }
            isNew = false;
            const UINT32 heard = std::min(channels, 2u);
            for (UINT32 i = 0; i < n; i++) {
                const Piece* p = &pieces[first];
                while (!p->circles && at >= p->total) {
                    at -= p->total;
                    if (++first >= pieces.size()) return;
                    p = &pieces[first];
                    at += p->from;
                }
                if (p->circles && at >= p->total) at = std::fmod(at, double(p->total));
                const long k = long(at);
                const float t = float(at - double(k));
                for (UINT32 c = 0; c < heard; c++) {
                    float s;
                    if (t == 0) s = sample(*p, k, c, channels);
                    else {
                        // through four points, without the dullness of a straight line
                        const float a = sample(*p, k - 1, c, channels), b = sample(*p, k, c, channels), d = sample(*p, k + 1, c, channels), f = sample(*p, k + 2, c, channels);
                        s = b + .5f * t * (d - a + t * (2 * a - 5 * b + 4 * d - f + t * (3 * (b - d) + f - a)));
                    }
                    to->sum[0][i] += s * g[c * 2];
                    to->sum[1][i] += s * g[c * 2 + 1];
                }
                for (size_t q = 0; q < 4; q++) g[q] += change[q];
                at += step * ratio;
            }
        }
    };

    class Engine : public IXAudio2 {
    public:
        Door door;
        std::vector<Source*> sources;
        std::vector<Mix*> mixes;  // in order: each one after those that go into it
        Mix* output = nullptr;
        AudioUnit unit = nullptr;

        ~Engine() override { close(); }
        void close() {
            if (!unit) return;
            AudioOutputUnitStop(unit);
            AudioComponentInstanceDispose(unit);
            unit = nullptr;
        }

        void addMix(Mix* m) {
            sources.reserve(512);
            const std::lock_guard lock(door);
            mixes.push_back(m);
            std::stable_sort(mixes.begin(), mixes.end(), [](const Mix* a, const Mix* b) { return a->stage < b->stage; });
        }

        static OSStatus wants(void* self, AudioUnitRenderActionFlags*, const AudioTimeStamp*, UInt32, UInt32 n, AudioBufferList* to) {
            static_cast<Engine*>(self)->render(static_cast<float*>(to->mBuffers[0].mData), n);
            return noErr;
        }

        bool open() {
            if (soundHasNoOutput) return true;
            // the output of the system, and it follows the person when they change it: headphones, for example
            const AudioComponentDescription what{kAudioUnitType_Output, kAudioUnitSubType_DefaultOutput, kAudioUnitManufacturer_Apple, 0, 0};
            const AudioComponent c = AudioComponentFindNext(nullptr, &what);
            if (!c || AudioComponentInstanceNew(c, &unit) != noErr) return false;
            AudioStreamBasicDescription f{};
            f.mSampleRate = kRate;
            f.mFormatID = kAudioFormatLinearPCM;
            f.mFormatFlags = kAudioFormatFlagIsFloat | kAudioFormatFlagIsPacked;
            f.mBytesPerPacket = f.mBytesPerFrame = 8;
            f.mFramesPerPacket = 1;
            f.mChannelsPerFrame = 2;
            f.mBitsPerChannel = 32;
            const AURenderCallbackStruct call{wants, this};
            const UInt32 near = 256;  // samples: what is shot is heard at once
            AudioUnitSetProperty(unit, kAudioDevicePropertyBufferFrameSize, kAudioUnitScope_Global, 0, &near, sizeof near);
            if (AudioUnitSetProperty(unit, kAudioUnitProperty_StreamFormat, kAudioUnitScope_Input, 0, &f, sizeof f) == noErr
                && AudioUnitSetProperty(unit, kAudioUnitProperty_SetRenderCallback, kAudioUnitScope_Input, 0, &call, sizeof call) == noErr
                && AudioUnitInitialize(unit) == noErr && AudioOutputUnitStart(unit) == noErr)
                return true;
            close();
            return false;
        }

        void render(float* to, UINT32 frames) override {
            const std::lock_guard lock(door);
            for (UINT32 done = 0; done < frames;) {
                const UINT32 n = std::min(kMost, frames - done);
                for (Mix* m : mixes)
                    for (auto& c : m->sum) std::fill_n(c.begin(), n, 0.f);
                for (Source* s : sources) s->add(n);
                for (Mix* m : mixes) {
                    if (m->limiter) m->limiter->run(m->sum, n);
                    if (m->meter) m->meter->run(m->sum, n);
                    const float step = (m->volume - m->was) / float(n);
                    for (UINT32 i = 0; i < n; i++) {
                        const float g = m->was + step * float(i + 1);
                        for (size_t c = 0; c < 2; c++) {
                            m->sum[c][i] *= g;
                            if (m->to) m->to->sum[c][i] += m->sum[c][i];
                        }
                    }
                    m->was = m->volume;
                }
                for (UINT32 i = 0; i < n; i++)
                    for (size_t c = 0; c < 2; c++) to[(done + i) * 2 + c] = output ? std::clamp(output->sum[c][i], -1.f, 1.f) : 0;
                done += n;
            }
        }

        HRESULT CreateMasteringVoice(IXAudio2MasteringVoice** to, UINT32, UINT32) override {
            auto* v = new MixVoice<IXAudio2MasteringVoice>(this);
            v->m.stage = ~0u;
            addMix(&v->m);
            output = &v->m;
            if (!open()) {
                v->DestroyVoice();
                return E_FAIL;
            }
            *to = v;
            return S_OK;
        }
        HRESULT CreateSubmixVoice(IXAudio2SubmixVoice** to, UINT32, UINT32, UINT32, UINT32 stage, const XAUDIO2_VOICE_SENDS* sends) override {
            auto* v = new MixVoice<IXAudio2SubmixVoice>(this);
            v->m.stage = stage;
            v->m.to = mixOf(sends);
            addMix(&v->m);
            *to = v;
            return S_OK;
        }
        HRESULT CreateSourceVoice(IXAudio2SourceVoice** to, const WAVEFORMATEX* f, UINT32, float, void*, const XAUDIO2_VOICE_SENDS* sends) override {
            if (!f->nChannels || !f->nSamplesPerSec || f->wBitsPerSample != 16) return E_INVALIDARG;
            auto* s = new Source(this);
            s->channels = f->nChannels;
            s->step = double(f->nSamplesPerSec) / kRate;
            s->to = mixOf(sends);
            if (f->nChannels == 1) s->matrix[0] = s->matrix[1] = 1;
            const std::lock_guard lock(door);
            sources.push_back(s);
            *to = s;
            return S_OK;
        }
        Mix* mixOf(const XAUDIO2_VOICE_SENDS* s) const {
            if (!s || !s->SendCount) return output;
            IXAudio2Voice* v = s->pSends[0].pOutputVoice;
            if (auto* a = dynamic_cast<MixVoice<IXAudio2SubmixVoice>*>(v)) return &a->m;
            if (auto* a = dynamic_cast<MixVoice<IXAudio2MasteringVoice>*>(v)) return &a->m;
            return output;
        }
    };

    template <class Base> void MixVoice<Base>::DestroyVoice() {
        if (e->output == &m) e->close();
        {
            const std::lock_guard lock(e->door);
            std::erase(e->mixes, &m);
            if (e->output == &m) e->output = nullptr;
        }
        delete this;
    }
    template <class Base> HRESULT MixVoice<Base>::SetVolume(float v) {
        const std::lock_guard lock(e->door);
        m.volume = v;
        return S_OK;
    }
    template <class Base> HRESULT MixVoice<Base>::SetEffectChain(const XAUDIO2_EFFECT_CHAIN* c) {
        const std::lock_guard lock(e->door);
        for (UINT32 k = 0; k < c->EffectCount; k++) {
            IUnknown* u = c->pEffectDescriptors[k].pEffect;
            u->AddRef();
            if (auto* l = dynamic_cast<Limiter*>(u)) m.limiter = l;
            else if (auto* q = dynamic_cast<Meter*>(u)) m.meter = q;
            else u->Release();
        }
        return S_OK;
    }
    template <class Base> HRESULT MixVoice<Base>::GetEffectParameters(UINT32, void* to, UINT32 size) {
        if (!m.meter || size != sizeof(XAUDIO2FX_VOLUMEMETER_LEVELS)) return E_INVALIDARG;
        auto& l = *static_cast<XAUDIO2FX_VOLUMEMETER_LEVELS*>(to);
        const std::lock_guard lock(e->door);
        for (UINT32 c = 0; c < std::min(l.ChannelCount, 2u); c++) l.pPeakLevels[c] = m.meter->peak[c];
        return S_OK;
    }

    void Source::DestroyVoice() {
        {
            const std::lock_guard lock(e->door);
            std::erase(e->sources, this);
        }
        delete this;
    }
    HRESULT Source::SetVolume(float v) {
        const std::lock_guard lock(e->door);
        volume = v;
        return S_OK;
    }
    HRESULT Source::SetOutputMatrix(IXAudio2Voice*, UINT32 from, UINT32 outputs, const float* l) {
        if (outputs != 2 || from != channels) return E_INVALIDARG;
        const std::lock_guard lock(e->door);
        // given by outputs, and kept by what goes into them
        for (UINT32 c = 0; c < std::min(from, 2u); c++) {
            matrix[c * 2] = l[c];
            matrix[c * 2 + 1] = l[from + c];
        }
        return S_OK;
    }
    HRESULT Source::Start() {
        const std::lock_guard lock(e->door);
        plays = true;
        return S_OK;
    }
    HRESULT Source::SubmitSourceBuffer(const XAUDIO2_BUFFER* b) {
        const Piece p{reinterpret_cast<const short*>(b->pAudioData), b->AudioBytes / 2 / channels, b->PlayBegin, b->LoopCount == XAUDIO2_LOOP_INFINITE};
        if (!p.total) return E_INVALIDARG;
        const std::lock_guard lock(e->door);
        if (pieces.empty()) at = p.from;
        pieces.push_back(p);
        return S_OK;
    }
    HRESULT Source::SetFrequencyRatio(float r) {
        const std::lock_guard lock(e->door);
        ratio = r;
        return S_OK;
    }
    void Source::GetState(XAUDIO2_VOICE_STATE* s, UINT32) {
        const std::lock_guard lock(e->door);
        *s = {nullptr, UINT32(pieces.size() - std::min(first, pieces.size())), 0};
    }
}

HRESULT XAudio2Create(IXAudio2** to) {
    *to = new Engine;
    return S_OK;
}
HRESULT CreateFX(EffectKind<FXMasteringLimiter>, IUnknown** to, const void*, UINT32) {
    *to = new Limiter;
    return S_OK;
}
HRESULT XAudio2CreateVolumeMeter(IUnknown** to) {
    *to = new Meter;
    return S_OK;
}
