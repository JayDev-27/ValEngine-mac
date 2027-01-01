// The window image of Direct3D, for the Mac build: one that Metal shows in a layer of the window.
#pragma once
#include "d3dcommon.h"
#include "dxgiformat.h"

#ifndef HWND_IS_KNOWN
#define HWND_IS_KNOWN
using HWND = struct MacWindow*;
BOOL GetClientRect(HWND window, RECT* to);  // in pixels of the screen, not in points
#endif

enum { DXGI_USAGE_RENDER_TARGET_OUTPUT = 0x20, DXGI_MWA_NO_ALT_ENTER = 2, DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING = 2048, DXGI_PRESENT_ALLOW_TEARING = 512 };
enum DXGI_SWAP_EFFECT { DXGI_SWAP_EFFECT_FLIP_DISCARD = 4 };
enum DXGI_FEATURE { DXGI_FEATURE_PRESENT_ALLOW_TEARING = 0 };
struct DXGI_SWAP_CHAIN_DESC1 {
    UINT Width, Height;
    DXGI_FORMAT Format;
    BOOL Stereo;
    DXGI_SAMPLE_DESC SampleDesc;
    UINT BufferUsage, BufferCount;
    int Scaling;
    DXGI_SWAP_EFFECT SwapEffect;
    int AlphaMode;
    UINT Flags;
};

class IDXGIObject : public virtual IUnknown {
public:
    virtual HRESULT GetParent(REFIID kind, void** to) = 0;
};
class IDXGIAdapter : public IDXGIObject {};
class IDXGIDevice : public IDXGIObject {
public:
    virtual HRESULT GetAdapter(IDXGIAdapter** to) = 0;
};
class IDXGIDevice1 : public IDXGIDevice {
public:
    virtual HRESULT SetMaximumFrameLatency(UINT n) = 0;
};
class IDXGISwapChain1 : public virtual IUnknown {
public:
    virtual HRESULT GetBuffer(UINT i, REFIID kind, void** to) = 0;
    virtual HRESULT ResizeBuffers(UINT n, UINT w, UINT h, DXGI_FORMAT f, UINT flags) = 0;
    virtual HRESULT Present(UINT sync, UINT flags) = 0;
};
class IDXGIOutput;
struct DXGI_SWAP_CHAIN_FULLSCREEN_DESC;
class IDXGIFactory : public IDXGIObject {};
class IDXGIFactory2 : public IDXGIFactory {
public:
    virtual HRESULT CreateSwapChainForHwnd(IUnknown* device, HWND window, const DXGI_SWAP_CHAIN_DESC1* d, const DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,
        IDXGIOutput*, IDXGISwapChain1** to) = 0;
    virtual HRESULT MakeWindowAssociation(HWND window, UINT flags) = 0;
};
class IDXGIFactory5 : public IDXGIFactory2 {
public:
    virtual HRESULT CheckFeatureSupport(DXGI_FEATURE f, void* to, UINT size) = 0;
};
