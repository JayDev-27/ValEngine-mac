// The compiler of shaders, over vkd3d.
#pragma once
#include "d3d11.h"

#define D3D_COMPILER_VERSION 122  // part of the name of what is kept on disk: another compiler, other files
#define D3DCOMPILE_OPTIMIZATION_LEVEL3 (1 << 15)
#define D3DCOMPILE_ENABLE_STRICTNESS (1 << 11)
struct D3D_SHADER_MACRO;
class ID3DInclude;

HRESULT D3DCreateBlob(SIZE_T size, ID3DBlob** blob);
HRESULT D3DCompile(const void* source, SIZE_T size, const char* name, const D3D_SHADER_MACRO* defines, ID3DInclude* include, const char* entry,
    const char* target, UINT flags, UINT effectFlags, ID3DBlob** code, ID3DBlob** why);

struct D3D11_SHADER_DESC { UINT InputParameters, OutputParameters; };
struct D3D11_SIGNATURE_PARAMETER_DESC {
    const char* SemanticName;
    UINT SemanticIndex, Register;
    D3D_NAME SystemValueType;
    BYTE Mask, ReadWriteMask;
};
class ID3D11ShaderReflection : public IUnknown {
public:
    virtual HRESULT GetDesc(D3D11_SHADER_DESC* d) = 0;
    virtual HRESULT GetInputParameterDesc(UINT i, D3D11_SIGNATURE_PARAMETER_DESC* d) = 0;
};
HRESULT D3DReflect(const void* code, SIZE_T size, REFIID, void** reflection);
