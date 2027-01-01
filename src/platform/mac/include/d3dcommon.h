// What the compiler and the video card of Direct3D share, for the Mac build.
#pragma once
#include "com.h"

class ID3D10Blob : public IUnknown {
public:
    virtual void* GetBufferPointer() = 0;
    virtual SIZE_T GetBufferSize() = 0;
};
using ID3DBlob = ID3D10Blob;

enum D3D_FEATURE_LEVEL { D3D_FEATURE_LEVEL_10_0 = 0xa000, D3D_FEATURE_LEVEL_11_0 = 0xb000 };
enum D3D_DRIVER_TYPE { D3D_DRIVER_TYPE_HARDWARE = 1 };
enum D3D_NAME { D3D_NAME_UNDEFINED = 0, D3D_NAME_POSITION = 1, D3D_NAME_IS_FRONT_FACE = 9 };
