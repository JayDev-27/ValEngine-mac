// The basic types of Windows and the base of its objects, for the Mac build. HRESULT and LONG have 32 bits here too.
#pragma once
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstring>

#ifdef __OBJC__
// Objective-C has a BOOL of one byte. The headers of Apple come before this one, and from here on it is the one of Windows, of four.
#import <Foundation/Foundation.h>
#define BOOL int
#else
using BOOL = int;
#endif
using BYTE = unsigned char;
using UCHAR = unsigned char;
using WORD = uint16_t;
using DWORD = uint32_t;
using UINT = unsigned int;
using UINT8 = uint8_t;
using UINT16 = uint16_t;
using UINT32 = uint32_t;
using UINT64 = uint64_t;
using INT = int;
using LONG = int32_t;
using ULONG = uint32_t;
using LONGLONG = long long;
using ULONGLONG = unsigned long long;
using FLOAT = float;
using SIZE_T = size_t;
using HRESULT = int32_t;
using HANDLE = void*;
using LPCSTR = const char*;
using LPCWSTR = const wchar_t*;
#ifndef TRUE
#define TRUE 1
#define FALSE 0
#endif

#define SUCCEEDED(hr) (HRESULT(hr) >= 0)
#define FAILED(hr) (HRESULT(hr) < 0)
constexpr HRESULT S_OK = 0, S_FALSE = 1;
constexpr HRESULT E_FAIL = HRESULT(0x80004005), E_INVALIDARG = HRESULT(0x80070057), E_OUTOFMEMORY = HRESULT(0x8007000E),
    E_NOINTERFACE = HRESULT(0x80004002), E_NOTIMPL = HRESULT(0x80004001), E_POINTER = HRESULT(0x80004003);

#define ZeroMemory(p, n) std::memset((p), 0, (n))

struct RECT { LONG left, top, right, bottom; };
struct POINT { LONG x, y; };

// What a .bmp file has before its pixels
#pragma pack(push, 2)
struct BITMAPFILEHEADER { WORD bfType; DWORD bfSize; WORD bfReserved1, bfReserved2; DWORD bfOffBits; };
struct BITMAPINFOHEADER { DWORD biSize; LONG biWidth, biHeight; WORD biPlanes, biBitCount; DWORD biCompression, biSizeImage; LONG biXPelsPerMeter, biYPelsPerMeter; DWORD biClrUsed, biClrImportant; };
#pragma pack(pop)

// Objects that count who holds them. What is asked of one goes through dynamic_cast, so there are no identifiers.
class IUnknown;
struct Iid { void* (*as)(IUnknown*); };
using REFIID = const Iid&;

class IUnknown {
public:
    virtual ~IUnknown() = default;
    ULONG AddRef() { return ++held_; }
    ULONG Release() {
        const ULONG n = --held_;
        if (!n) delete this;
        return n;
    }
    HRESULT QueryInterface(REFIID kind, void** to) {
        *to = kind.as(this);
        if (!*to) return E_NOINTERFACE;
        AddRef();
        return S_OK;
    }
protected:
    IUnknown() = default;
    IUnknown(const IUnknown&) = delete;
    IUnknown& operator=(const IUnknown&) = delete;
private:
    std::atomic<ULONG> held_{1};  // born held by the one who asked for it
};

// What is filled says its own kind, by the type of its address.
template <class T> Iid iidOf(T**) { return {[](IUnknown* u) -> void* { return dynamic_cast<T*>(u); }}; }
template <class P, class T = typename P::Type> Iid iidOf(const P&) { return iidOf(static_cast<T**>(nullptr)); }
template <class T> void** anyAddress(T** p) { return reinterpret_cast<void**>(p); }
template <class P, class = typename P::Type> void** anyAddress(const P& p) { return static_cast<void**>(p); }
#define IID_PPV_ARGS(p) iidOf(p), anyAddress(p)
