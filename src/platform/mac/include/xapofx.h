#pragma once
#include <xaudio2.h>
struct FXMASTERINGLIMITER_PARAMETERS { UINT32 Release, Loudness; };
constexpr UINT32 FXMASTERINGLIMITER_DEFAULT_RELEASE = 6, FXMASTERINGLIMITER_MIN_LOUDNESS = 1;
class FXMasteringLimiter : public IUnknown {};
template <class T> struct EffectKind {};
#define __uuidof(T) EffectKind<T>{}
HRESULT CreateFX(EffectKind<FXMasteringLimiter>, IUnknown** to, const void* parameters, UINT32 size);
