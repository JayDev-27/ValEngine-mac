// The compiler of Direct3D, for the Mac build.
#include "platform/mac/shader_chain.h"
#include <d3dcompiler.h>
#include <string>
#include <vector>

namespace {
    class Blob : public ID3DBlob {
    public:
        explicit Blob(size_t n) : all_(n) {}
        void* GetBufferPointer() override { return all_.data(); }
        SIZE_T GetBufferSize() override { return all_.size(); }
    private:
        std::vector<char> all_;
    };

    class Reflection : public ID3D11ShaderReflection {
    public:
        std::vector<shaders::Input> in;
        HRESULT GetDesc(D3D11_SHADER_DESC* d) override {
            *d = {UINT(in.size()), 0};
            return S_OK;
        }
        HRESULT GetInputParameterDesc(UINT i, D3D11_SIGNATURE_PARAMETER_DESC* d) override {
            if (i >= in.size()) return E_INVALIDARG;
            const shaders::Input& q = in[i];
            *d = {q.name.c_str(), q.index, q.reg, D3D_NAME(q.system), BYTE(q.mask), BYTE(q.used)};
            return S_OK;
        }
    };
}

HRESULT D3DCreateBlob(SIZE_T size, ID3DBlob** blob) {
    *blob = new Blob(size);
    return S_OK;
}

HRESULT D3DCompile(const void* source, SIZE_T size, const char*, const D3D_SHADER_MACRO*, ID3DInclude*, const char* entry, const char* target, UINT, UINT,
    ID3DBlob** code, ID3DBlob** why) {
    std::vector<char> made;
    std::string said;
    if (!shaders::compile(static_cast<const char*>(source), size, entry, target, made, said)) {
        if (why) {
            D3DCreateBlob(said.size() + 1, why);
            std::memcpy((*why)->GetBufferPointer(), said.c_str(), said.size() + 1);
        }
        return E_FAIL;
    }
    D3DCreateBlob(made.size(), code);
    std::memcpy((*code)->GetBufferPointer(), made.data(), made.size());
    return S_OK;
}

HRESULT D3DReflect(const void* code, SIZE_T size, REFIID, void** reflection) {
    auto* r = new Reflection;
    if (!shaders::inputs(code, size, r->in)) {
        r->Release();
        *reflection = nullptr;
        return E_FAIL;
    }
    *reflection = static_cast<ID3D11ShaderReflection*>(r);
    return S_OK;
}
