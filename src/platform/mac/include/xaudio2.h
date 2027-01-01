// The part of XAudio2 that the sound of the game uses, for the Mac build: voices that go to a mix, with its effects, and from there to the output.
// The mixing is in mac_sound.cpp, over Core Audio.
#pragma once
#include <com.h>

constexpr WORD WAVE_FORMAT_PCM = 1;
struct WAVEFORMATEX { WORD wFormatTag, nChannels; DWORD nSamplesPerSec, nAvgBytesPerSec; WORD nBlockAlign, wBitsPerSample, cbSize; };

constexpr UINT32 XAUDIO2_END_OF_STREAM = 0x40, XAUDIO2_LOOP_INFINITE = 255, XAUDIO2_VOICE_NOSAMPLESPLAYED = 0x100;
struct XAUDIO2_BUFFER {
    UINT32 Flags, AudioBytes;
    const BYTE* pAudioData;  // stays there until it has been played
    UINT32 PlayBegin, PlayLength, LoopBegin, LoopLength, LoopCount;
    void* pContext;
};
struct XAUDIO2_VOICE_STATE { void* pCurrentBufferContext; UINT32 BuffersQueued; UINT64 SamplesPlayed; };

class IXAudio2Voice;
struct XAUDIO2_SEND_DESCRIPTOR { UINT32 Flags; IXAudio2Voice* pOutputVoice; };
struct XAUDIO2_VOICE_SENDS { UINT32 SendCount; XAUDIO2_SEND_DESCRIPTOR* pSends; };
struct XAUDIO2_EFFECT_DESCRIPTOR { IUnknown* pEffect; BOOL InitialState; UINT32 OutputChannels; };
struct XAUDIO2_EFFECT_CHAIN { UINT32 EffectCount; XAUDIO2_EFFECT_DESCRIPTOR* pEffectDescriptors; };

class IXAudio2Voice {
public:
    virtual ~IXAudio2Voice() = default;
    virtual void DestroyVoice() = 0;
    virtual HRESULT SetVolume(float volume) = 0;
    virtual void GetVolume(float* to) = 0;
    virtual HRESULT SetOutputMatrix(IXAudio2Voice* to, UINT32 from, UINT32 outputs, const float* levels) = 0;
    virtual HRESULT SetEffectChain(const XAUDIO2_EFFECT_CHAIN* chain) = 0;
    virtual HRESULT GetEffectParameters(UINT32 effect, void* to, UINT32 size) = 0;
};
class IXAudio2MasteringVoice : public IXAudio2Voice {};
class IXAudio2SubmixVoice : public IXAudio2Voice {};
class IXAudio2SourceVoice : public IXAudio2Voice {
public:
    virtual HRESULT Start() = 0;
    virtual HRESULT SubmitSourceBuffer(const XAUDIO2_BUFFER* b) = 0;
    virtual HRESULT SetFrequencyRatio(float ratio) = 0;
    virtual void GetState(XAUDIO2_VOICE_STATE* to, UINT32 flags = 0) = 0;
};

class IXAudio2 : public IUnknown {
public:
    virtual HRESULT CreateMasteringVoice(IXAudio2MasteringVoice** to, UINT32 channels, UINT32 rate) = 0;  // fails without an output
    virtual HRESULT CreateSubmixVoice(IXAudio2SubmixVoice** to, UINT32 channels, UINT32 rate, UINT32 flags = 0, UINT32 stage = 0, const XAUDIO2_VOICE_SENDS* sends = nullptr) = 0;
    virtual HRESULT CreateSourceVoice(IXAudio2SourceVoice** to, const WAVEFORMATEX* f, UINT32 flags = 0, float mostRatio = 2, void* callback = nullptr,
        const XAUDIO2_VOICE_SENDS* sends = nullptr) = 0;
    // For the tests: the next samples, left and right, as the output would take them. Without an output at all, they are the only ones who ask.
    virtual void render(float* to, UINT32 frames) = 0;
};
HRESULT XAudio2Create(IXAudio2** to);
extern bool soundHasNoOutput;  // set it before creating: nothing is heard, and it does not fail

constexpr int COINIT_MULTITHREADED = 0;
inline HRESULT CoInitializeEx(void*, int) { return S_OK; }
inline void CoUninitialize() {}
