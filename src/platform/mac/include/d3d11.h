// Direct3D 11 for the Mac build: the part of it that ValEngine and the interface use, drawn by Metal (platform/mac/metal_d3d11.mm).
// The names, the numbers and the default values are those of Microsoft, so that the rest of the code is the same on both systems.
#pragma once
#include "d3dcommon.h"
#include "dxgiformat.h"
#include "dxgi1_5.h"
#include <memory>

#define D3D11_SDK_VERSION 7
#define D3D11_FLOAT32_MAX 3.402823466e+38f
#define D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE 16
enum { D3D11_CREATE_DEVICE_VIDEO_SUPPORT = 0x800, D3D11_CREATE_DEVICE_BGRA_SUPPORT = 0x20 };
enum D3D11_USAGE { D3D11_USAGE_DEFAULT, D3D11_USAGE_IMMUTABLE, D3D11_USAGE_DYNAMIC, D3D11_USAGE_STAGING };
enum {
    D3D11_BIND_VERTEX_BUFFER = 1, D3D11_BIND_INDEX_BUFFER = 2, D3D11_BIND_CONSTANT_BUFFER = 4, D3D11_BIND_SHADER_RESOURCE = 8,
    D3D11_BIND_RENDER_TARGET = 0x20, D3D11_BIND_DEPTH_STENCIL = 0x40, D3D11_BIND_UNORDERED_ACCESS = 0x80
};
enum { D3D11_CPU_ACCESS_WRITE = 0x10000, D3D11_CPU_ACCESS_READ = 0x20000 };
enum { D3D11_RESOURCE_MISC_GENERATE_MIPS = 1, D3D11_RESOURCE_MISC_TEXTURECUBE = 4, D3D11_RESOURCE_MISC_BUFFER_STRUCTURED = 0x40 };
enum D3D11_MAP { D3D11_MAP_READ = 1, D3D11_MAP_WRITE = 2, D3D11_MAP_READ_WRITE = 3, D3D11_MAP_WRITE_DISCARD = 4, D3D11_MAP_WRITE_NO_OVERWRITE = 5 };
enum { D3D11_CLEAR_DEPTH = 1, D3D11_CLEAR_STENCIL = 2 };
enum { D3D11_ASYNC_GETDATA_DONOTFLUSH = 1 };
enum D3D11_PRIMITIVE_TOPOLOGY {
    D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED, D3D11_PRIMITIVE_TOPOLOGY_POINTLIST, D3D11_PRIMITIVE_TOPOLOGY_LINELIST, D3D11_PRIMITIVE_TOPOLOGY_LINESTRIP,
    D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP
};
enum D3D11_COMPARISON_FUNC {
    D3D11_COMPARISON_NEVER = 1, D3D11_COMPARISON_LESS, D3D11_COMPARISON_EQUAL, D3D11_COMPARISON_LESS_EQUAL, D3D11_COMPARISON_GREATER,
    D3D11_COMPARISON_NOT_EQUAL, D3D11_COMPARISON_GREATER_EQUAL, D3D11_COMPARISON_ALWAYS
};
enum D3D11_DEPTH_WRITE_MASK { D3D11_DEPTH_WRITE_MASK_ZERO, D3D11_DEPTH_WRITE_MASK_ALL };
enum D3D11_STENCIL_OP {
    D3D11_STENCIL_OP_KEEP = 1, D3D11_STENCIL_OP_ZERO, D3D11_STENCIL_OP_REPLACE, D3D11_STENCIL_OP_INCR_SAT, D3D11_STENCIL_OP_DECR_SAT,
    D3D11_STENCIL_OP_INVERT, D3D11_STENCIL_OP_INCR, D3D11_STENCIL_OP_DECR
};
enum D3D11_BLEND {
    D3D11_BLEND_ZERO = 1, D3D11_BLEND_ONE, D3D11_BLEND_SRC_COLOR, D3D11_BLEND_INV_SRC_COLOR, D3D11_BLEND_SRC_ALPHA, D3D11_BLEND_INV_SRC_ALPHA,
    D3D11_BLEND_DEST_ALPHA, D3D11_BLEND_INV_DEST_ALPHA, D3D11_BLEND_DEST_COLOR, D3D11_BLEND_INV_DEST_COLOR, D3D11_BLEND_SRC_ALPHA_SAT
};
enum D3D11_BLEND_OP { D3D11_BLEND_OP_ADD = 1, D3D11_BLEND_OP_SUBTRACT, D3D11_BLEND_OP_REV_SUBTRACT, D3D11_BLEND_OP_MIN, D3D11_BLEND_OP_MAX };
enum { D3D11_COLOR_WRITE_ENABLE_RED = 1, D3D11_COLOR_WRITE_ENABLE_GREEN = 2, D3D11_COLOR_WRITE_ENABLE_BLUE = 4, D3D11_COLOR_WRITE_ENABLE_ALPHA = 8,
    D3D11_COLOR_WRITE_ENABLE_ALL = 15 };
enum D3D11_FILL_MODE { D3D11_FILL_WIREFRAME = 2, D3D11_FILL_SOLID = 3 };
enum D3D11_CULL_MODE { D3D11_CULL_NONE = 1, D3D11_CULL_FRONT, D3D11_CULL_BACK };
enum D3D11_FILTER {
    D3D11_FILTER_MIN_MAG_MIP_POINT = 0, D3D11_FILTER_MIN_MAG_LINEAR_MIP_POINT = 0x14, D3D11_FILTER_MIN_MAG_MIP_LINEAR = 0x15,
    D3D11_FILTER_ANISOTROPIC = 0x55, D3D11_FILTER_COMPARISON_MIN_MAG_LINEAR_MIP_POINT = 0x94, D3D11_FILTER_COMPARISON_MIN_MAG_MIP_LINEAR = 0x95
};
enum D3D11_TEXTURE_ADDRESS_MODE { D3D11_TEXTURE_ADDRESS_WRAP = 1, D3D11_TEXTURE_ADDRESS_MIRROR, D3D11_TEXTURE_ADDRESS_CLAMP, D3D11_TEXTURE_ADDRESS_BORDER };
enum D3D11_INPUT_CLASSIFICATION { D3D11_INPUT_PER_VERTEX_DATA, D3D11_INPUT_PER_INSTANCE_DATA };
enum D3D11_SRV_DIMENSION { D3D11_SRV_DIMENSION_UNKNOWN = 0, D3D11_SRV_DIMENSION_BUFFER = 1, D3D11_SRV_DIMENSION_TEXTURE2D = 4,
    D3D11_SRV_DIMENSION_TEXTURE2DARRAY = 5, D3D11_SRV_DIMENSION_TEXTURE2DMS = 6, D3D11_SRV_DIMENSION_TEXTURECUBE = 9 };
enum D3D11_RTV_DIMENSION { D3D11_RTV_DIMENSION_UNKNOWN = 0, D3D11_RTV_DIMENSION_TEXTURE2D = 4, D3D11_RTV_DIMENSION_TEXTURE2DARRAY = 5 };
enum D3D11_DSV_DIMENSION { D3D11_DSV_DIMENSION_UNKNOWN = 0, D3D11_DSV_DIMENSION_TEXTURE2D = 3 };
enum { D3D11_DSV_READ_ONLY_DEPTH = 1, D3D11_DSV_READ_ONLY_STENCIL = 2 };
enum D3D11_QUERY { D3D11_QUERY_EVENT = 0, D3D11_QUERY_TIMESTAMP = 2, D3D11_QUERY_TIMESTAMP_DISJOINT = 3 };
constexpr UINT D3D11_APPEND_ALIGNED_ELEMENT = ~0u;

struct CD3D11_DEFAULT {};
inline constexpr CD3D11_DEFAULT D3D11_DEFAULT{};

struct D3D11_BOX { UINT left, top, front, right, bottom, back; };
struct D3D11_VIEWPORT { FLOAT TopLeftX, TopLeftY, Width, Height, MinDepth, MaxDepth; };
struct CD3D11_VIEWPORT : D3D11_VIEWPORT {
    CD3D11_VIEWPORT(FLOAT x, FLOAT y, FLOAT w, FLOAT h, FLOAT from = 0, FLOAT to = 1) : D3D11_VIEWPORT{x, y, w, h, from, to} {}
};
struct D3D11_SUBRESOURCE_DATA { const void* pSysMem; UINT SysMemPitch, SysMemSlicePitch; };
struct D3D11_MAPPED_SUBRESOURCE { void* pData; UINT RowPitch, DepthPitch; };

struct D3D11_BUFFER_DESC { UINT ByteWidth; D3D11_USAGE Usage; UINT BindFlags, CPUAccessFlags, MiscFlags, StructureByteStride; };
struct CD3D11_BUFFER_DESC : D3D11_BUFFER_DESC {
    CD3D11_BUFFER_DESC() = default;
    explicit CD3D11_BUFFER_DESC(UINT size, UINT bind, D3D11_USAGE usage = D3D11_USAGE_DEFAULT, UINT cpu = 0, UINT misc = 0, UINT stride = 0)
        : D3D11_BUFFER_DESC{size, usage, bind, cpu, misc, stride} {}
};
struct D3D11_TEXTURE2D_DESC {
    UINT Width, Height, MipLevels, ArraySize;
    DXGI_FORMAT Format;
    DXGI_SAMPLE_DESC SampleDesc;
    D3D11_USAGE Usage;
    UINT BindFlags, CPUAccessFlags, MiscFlags;
};
struct CD3D11_TEXTURE2D_DESC : D3D11_TEXTURE2D_DESC {
    CD3D11_TEXTURE2D_DESC() = default;
    explicit CD3D11_TEXTURE2D_DESC(const D3D11_TEXTURE2D_DESC& o) : D3D11_TEXTURE2D_DESC(o) {}
    explicit CD3D11_TEXTURE2D_DESC(DXGI_FORMAT format, UINT w, UINT h, UINT slices = 1, UINT mips = 0, UINT bind = D3D11_BIND_SHADER_RESOURCE,
        D3D11_USAGE usage = D3D11_USAGE_DEFAULT, UINT cpu = 0, UINT samples = 1, UINT quality = 0, UINT misc = 0)
        : D3D11_TEXTURE2D_DESC{w, h, mips, slices, format, {samples, quality}, usage, bind, cpu, misc} {}
};

struct D3D11_RENDER_TARGET_BLEND_DESC {
    BOOL BlendEnable;
    D3D11_BLEND SrcBlend, DestBlend;
    D3D11_BLEND_OP BlendOp;
    D3D11_BLEND SrcBlendAlpha, DestBlendAlpha;
    D3D11_BLEND_OP BlendOpAlpha;
    UINT8 RenderTargetWriteMask;
};
struct D3D11_BLEND_DESC { BOOL AlphaToCoverageEnable, IndependentBlendEnable; D3D11_RENDER_TARGET_BLEND_DESC RenderTarget[8]; };
struct CD3D11_BLEND_DESC : D3D11_BLEND_DESC {
    explicit CD3D11_BLEND_DESC(CD3D11_DEFAULT) : D3D11_BLEND_DESC{} {
        for (auto& t : RenderTarget)
            t = {FALSE, D3D11_BLEND_ONE, D3D11_BLEND_ZERO, D3D11_BLEND_OP_ADD, D3D11_BLEND_ONE, D3D11_BLEND_ZERO, D3D11_BLEND_OP_ADD, 15};
    }
};
struct D3D11_DEPTH_STENCILOP_DESC { D3D11_STENCIL_OP StencilFailOp, StencilDepthFailOp, StencilPassOp; D3D11_COMPARISON_FUNC StencilFunc; };
struct D3D11_DEPTH_STENCIL_DESC {
    BOOL DepthEnable;
    D3D11_DEPTH_WRITE_MASK DepthWriteMask;
    D3D11_COMPARISON_FUNC DepthFunc;
    BOOL StencilEnable;
    UINT8 StencilReadMask, StencilWriteMask;
    D3D11_DEPTH_STENCILOP_DESC FrontFace, BackFace;
};
struct CD3D11_DEPTH_STENCIL_DESC : D3D11_DEPTH_STENCIL_DESC {
    explicit CD3D11_DEPTH_STENCIL_DESC(CD3D11_DEFAULT) : D3D11_DEPTH_STENCIL_DESC{TRUE, D3D11_DEPTH_WRITE_MASK_ALL, D3D11_COMPARISON_LESS, FALSE, 0xff, 0xff,
        {D3D11_STENCIL_OP_KEEP, D3D11_STENCIL_OP_KEEP, D3D11_STENCIL_OP_KEEP, D3D11_COMPARISON_ALWAYS},
        {D3D11_STENCIL_OP_KEEP, D3D11_STENCIL_OP_KEEP, D3D11_STENCIL_OP_KEEP, D3D11_COMPARISON_ALWAYS}} {}
};
struct D3D11_RASTERIZER_DESC {
    D3D11_FILL_MODE FillMode;
    D3D11_CULL_MODE CullMode;
    BOOL FrontCounterClockwise;
    INT DepthBias;
    FLOAT DepthBiasClamp, SlopeScaledDepthBias;
    BOOL DepthClipEnable, ScissorEnable, MultisampleEnable, AntialiasedLineEnable;
};
struct CD3D11_RASTERIZER_DESC : D3D11_RASTERIZER_DESC {
    explicit CD3D11_RASTERIZER_DESC(CD3D11_DEFAULT) : D3D11_RASTERIZER_DESC{D3D11_FILL_SOLID, D3D11_CULL_BACK, FALSE, 0, 0, 0, TRUE, FALSE, FALSE, FALSE} {}
};
struct D3D11_SAMPLER_DESC {
    D3D11_FILTER Filter;
    D3D11_TEXTURE_ADDRESS_MODE AddressU, AddressV, AddressW;
    FLOAT MipLODBias;
    UINT MaxAnisotropy;
    D3D11_COMPARISON_FUNC ComparisonFunc;
    FLOAT BorderColor[4], MinLOD, MaxLOD;
};
struct CD3D11_SAMPLER_DESC : D3D11_SAMPLER_DESC {
    explicit CD3D11_SAMPLER_DESC(CD3D11_DEFAULT) : D3D11_SAMPLER_DESC{D3D11_FILTER_MIN_MAG_MIP_LINEAR, D3D11_TEXTURE_ADDRESS_CLAMP, D3D11_TEXTURE_ADDRESS_CLAMP,
        D3D11_TEXTURE_ADDRESS_CLAMP, 0, 1, D3D11_COMPARISON_NEVER, {1, 1, 1, 1}, -D3D11_FLOAT32_MAX, D3D11_FLOAT32_MAX} {}
};
struct D3D11_INPUT_ELEMENT_DESC {
    const char* SemanticName;
    UINT SemanticIndex;
    DXGI_FORMAT Format;
    UINT InputSlot, AlignedByteOffset;
    D3D11_INPUT_CLASSIFICATION InputSlotClass;
    UINT InstanceDataStepRate;
};
struct D3D11_QUERY_DESC { D3D11_QUERY Query; UINT MiscFlags; };
struct D3D11_QUERY_DATA_TIMESTAMP_DISJOINT { UINT64 Frequency; BOOL Disjoint; };

class ID3D11Device;
class ID3D11DeviceContext;
class ID3D11Buffer;

struct D3D11_TEX2D_SRV { UINT MostDetailedMip, MipLevels; };
struct D3D11_BUFFER_SRV { UINT FirstElement, NumElements; };
struct D3D11_SHADER_RESOURCE_VIEW_DESC {
    DXGI_FORMAT Format;
    D3D11_SRV_DIMENSION ViewDimension;
    union { D3D11_BUFFER_SRV Buffer; D3D11_TEX2D_SRV Texture2D, TextureCube; };
};
struct CD3D11_SHADER_RESOURCE_VIEW_DESC : D3D11_SHADER_RESOURCE_VIEW_DESC {
    // of a texture: the mips; of a buffer: the elements
    explicit CD3D11_SHADER_RESOURCE_VIEW_DESC(D3D11_SRV_DIMENSION kind, DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN, UINT from = 0, UINT total = ~0u) {
        Format = format;
        ViewDimension = kind;
        Texture2D = {from, total};
    }
    explicit CD3D11_SHADER_RESOURCE_VIEW_DESC(ID3D11Buffer*, DXGI_FORMAT format, UINT from, UINT total) {
        Format = format;
        ViewDimension = D3D11_SRV_DIMENSION_BUFFER;
        Buffer = {from, total};
    }
};
struct D3D11_RENDER_TARGET_VIEW_DESC {
    DXGI_FORMAT Format;
    D3D11_RTV_DIMENSION ViewDimension;
    struct { UINT MipSlice, FirstArraySlice, ArraySize; } Texture2DArray;
};
struct CD3D11_RENDER_TARGET_VIEW_DESC : D3D11_RENDER_TARGET_VIEW_DESC {
    explicit CD3D11_RENDER_TARGET_VIEW_DESC(D3D11_RTV_DIMENSION kind, DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN, UINT mip = 0, UINT first = 0, UINT total = 1)
        : D3D11_RENDER_TARGET_VIEW_DESC{format, kind, {mip, first, total}} {}
};
struct D3D11_DEPTH_STENCIL_VIEW_DESC {
    DXGI_FORMAT Format;
    D3D11_DSV_DIMENSION ViewDimension;
    UINT Flags;
    struct { UINT MipSlice; } Texture2D;
};
struct CD3D11_DEPTH_STENCIL_VIEW_DESC : D3D11_DEPTH_STENCIL_VIEW_DESC {
    explicit CD3D11_DEPTH_STENCIL_VIEW_DESC(D3D11_DSV_DIMENSION kind, DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN, UINT mip = 0, UINT = 0, UINT = 1, UINT flags = 0)
        : D3D11_DEPTH_STENCIL_VIEW_DESC{format, kind, flags, {mip}} {}
};
struct D3D11_UNORDERED_ACCESS_VIEW_DESC;

// The objects. What is behind each one is in metal_d3d11.mm, which is the only one that makes them.
class ID3D11DeviceChild : public IUnknown {
public:
    void GetDevice(ID3D11Device** d) const;
};
class ID3D11Resource : public ID3D11DeviceChild {};
class ID3D11Buffer : public ID3D11Resource {
public:
    virtual void GetDesc(D3D11_BUFFER_DESC* d) const = 0;
};
class ID3D11Texture2D : public ID3D11Resource {
public:
    virtual void GetDesc(D3D11_TEXTURE2D_DESC* d) const = 0;
};
class ID3D11View : public ID3D11DeviceChild {
public:
    virtual void GetResource(ID3D11Resource** r) const = 0;
};
class ID3D11ShaderResourceView : public ID3D11View {
public:
    virtual void GetDesc(D3D11_SHADER_RESOURCE_VIEW_DESC* d) const = 0;
};
class ID3D11RenderTargetView : public ID3D11View {};
class ID3D11DepthStencilView : public ID3D11View {};
class ID3D11UnorderedAccessView : public ID3D11View {};
class ID3D11VertexShader : public ID3D11DeviceChild {};
class ID3D11PixelShader : public ID3D11DeviceChild {};
class ID3D11ComputeShader : public ID3D11DeviceChild {};
class ID3D11GeometryShader : public ID3D11DeviceChild {};
class ID3D11HullShader : public ID3D11DeviceChild {};
class ID3D11DomainShader : public ID3D11DeviceChild {};
class ID3D11InputLayout : public ID3D11DeviceChild {};
class ID3D11BlendState : public ID3D11DeviceChild {};
class ID3D11DepthStencilState : public ID3D11DeviceChild {};
class ID3D11RasterizerState : public ID3D11DeviceChild {};
class ID3D11SamplerState : public ID3D11DeviceChild {};
class ID3D11Asynchronous : public ID3D11DeviceChild {};
class ID3D11Query : public ID3D11Asynchronous {};
using D3D11_RECT = RECT;
constexpr int D3D11_REQ_TEXTURE2D_U_OR_V_DIMENSION = 16384;

class ID3D11ClassInstance : public virtual IUnknown {};
class ID3D11ClassLinkage;

class ID3D11Device : public virtual IUnknown {
public:
    ID3D11Device() = default;
    HRESULT CreateBuffer(const D3D11_BUFFER_DESC* d, const D3D11_SUBRESOURCE_DATA* from, ID3D11Buffer** to);
    HRESULT CreateTexture2D(const D3D11_TEXTURE2D_DESC* d, const D3D11_SUBRESOURCE_DATA* from, ID3D11Texture2D** to);
    HRESULT CreateShaderResourceView(ID3D11Resource* r, const D3D11_SHADER_RESOURCE_VIEW_DESC* d, ID3D11ShaderResourceView** to);
    HRESULT CreateRenderTargetView(ID3D11Resource* r, const D3D11_RENDER_TARGET_VIEW_DESC* d, ID3D11RenderTargetView** to);
    HRESULT CreateDepthStencilView(ID3D11Resource* r, const D3D11_DEPTH_STENCIL_VIEW_DESC* d, ID3D11DepthStencilView** to);
    HRESULT CreateUnorderedAccessView(ID3D11Resource* r, const D3D11_UNORDERED_ACCESS_VIEW_DESC* d, ID3D11UnorderedAccessView** to);
    HRESULT CreateVertexShader(const void* code, SIZE_T size, ID3D11ClassLinkage*, ID3D11VertexShader** to);
    HRESULT CreatePixelShader(const void* code, SIZE_T size, ID3D11ClassLinkage*, ID3D11PixelShader** to);
    HRESULT CreateComputeShader(const void* code, SIZE_T size, ID3D11ClassLinkage*, ID3D11ComputeShader** to);
    HRESULT CreateInputLayout(const D3D11_INPUT_ELEMENT_DESC* d, UINT n, const void* code, SIZE_T size, ID3D11InputLayout** to);
    HRESULT CreateBlendState(const D3D11_BLEND_DESC* d, ID3D11BlendState** to);
    HRESULT CreateDepthStencilState(const D3D11_DEPTH_STENCIL_DESC* d, ID3D11DepthStencilState** to);
    HRESULT CreateRasterizerState(const D3D11_RASTERIZER_DESC* d, ID3D11RasterizerState** to);
    HRESULT CreateSamplerState(const D3D11_SAMPLER_DESC* d, ID3D11SamplerState** to);
    HRESULT CreateQuery(const D3D11_QUERY_DESC* d, ID3D11Query** to);
    void GetImmediateContext(ID3D11DeviceContext** to);
};

class ID3D11DeviceContext : public ID3D11DeviceChild {
public:
    ID3D11DeviceContext();
    ~ID3D11DeviceContext() override;

    HRESULT Map(ID3D11Resource* r, UINT sub, D3D11_MAP kind, UINT flags, D3D11_MAPPED_SUBRESOURCE* to);
    void Unmap(ID3D11Resource* r, UINT sub);
    void UpdateSubresource(ID3D11Resource* r, UINT sub, const D3D11_BOX* box, const void* from, UINT row, UINT slice);
    void CopyResource(ID3D11Resource* to, ID3D11Resource* from);
    void GenerateMips(ID3D11ShaderResourceView* v);
    void ClearRenderTargetView(ID3D11RenderTargetView* v, const FLOAT color[4]);
    void ClearDepthStencilView(ID3D11DepthStencilView* v, UINT flags, FLOAT depth, UINT8 stencil);
    void ClearState();
    void Flush();

    void Draw(UINT vertices, UINT from);
    void DrawIndexed(UINT indices, UINT from, INT base);
    void DrawInstanced(UINT vertices, UINT instances, UINT from, UINT firstInstance);
    void DrawIndexedInstanced(UINT indices, UINT instances, UINT from, INT base, UINT firstInstance);
    void Dispatch(UINT x, UINT y, UINT z);

    void IASetInputLayout(ID3D11InputLayout* l);
    void IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY t);
    void IASetVertexBuffers(UINT from, UINT n, ID3D11Buffer* const* b, const UINT* strides, const UINT* offsets);
    void IASetIndexBuffer(ID3D11Buffer* b, DXGI_FORMAT f, UINT offset);
    void VSSetShader(ID3D11VertexShader* s, ID3D11ClassInstance* const*, UINT);
    void PSSetShader(ID3D11PixelShader* s, ID3D11ClassInstance* const*, UINT);
    void CSSetShader(ID3D11ComputeShader* s, ID3D11ClassInstance* const*, UINT);
    void GSSetShader(ID3D11GeometryShader*, ID3D11ClassInstance* const*, UINT) {}
    void HSSetShader(ID3D11HullShader*, ID3D11ClassInstance* const*, UINT) {}
    void DSSetShader(ID3D11DomainShader*, ID3D11ClassInstance* const*, UINT) {}
    void VSSetConstantBuffers(UINT from, UINT n, ID3D11Buffer* const* b);
    void PSSetConstantBuffers(UINT from, UINT n, ID3D11Buffer* const* b);
    void CSSetConstantBuffers(UINT from, UINT n, ID3D11Buffer* const* b);
    void VSSetShaderResources(UINT from, UINT n, ID3D11ShaderResourceView* const* v);
    void PSSetShaderResources(UINT from, UINT n, ID3D11ShaderResourceView* const* v);
    void CSSetShaderResources(UINT from, UINT n, ID3D11ShaderResourceView* const* v);
    void VSSetSamplers(UINT from, UINT n, ID3D11SamplerState* const* s);
    void PSSetSamplers(UINT from, UINT n, ID3D11SamplerState* const* s);
    void CSSetSamplers(UINT from, UINT n, ID3D11SamplerState* const* s);
    void CSSetUnorderedAccessViews(UINT from, UINT n, ID3D11UnorderedAccessView* const* v, const UINT* counts);
    void RSSetState(ID3D11RasterizerState* s);
    void RSSetViewports(UINT n, const D3D11_VIEWPORT* v);
    void RSSetScissorRects(UINT n, const RECT* r);
    void OMSetRenderTargets(UINT n, ID3D11RenderTargetView* const* v, ID3D11DepthStencilView* z);
    void OMSetBlendState(ID3D11BlendState* s, const FLOAT factor[4], UINT mask);
    void OMSetDepthStencilState(ID3D11DepthStencilState* s, UINT mark);

    void OMGetRenderTargets(UINT n, ID3D11RenderTargetView** v, ID3D11DepthStencilView** z);
    void OMGetBlendState(ID3D11BlendState** s, FLOAT factor[4], UINT* mask);
    void OMGetDepthStencilState(ID3D11DepthStencilState** s, UINT* mark);
    void RSGetScissorRects(UINT* n, RECT* r);
    void RSGetViewports(UINT* n, D3D11_VIEWPORT* v);
    void RSGetState(ID3D11RasterizerState** s);
    void PSGetShaderResources(UINT from, UINT n, ID3D11ShaderResourceView** v);
    void PSGetSamplers(UINT from, UINT n, ID3D11SamplerState** s);
    void PSGetShader(ID3D11PixelShader** s, ID3D11ClassInstance**, UINT* n);
    void VSGetShader(ID3D11VertexShader** s, ID3D11ClassInstance**, UINT* n);
    void GSGetShader(ID3D11GeometryShader** s, ID3D11ClassInstance**, UINT* n) { *s = nullptr, *n = 0; }
    void VSGetConstantBuffers(UINT from, UINT n, ID3D11Buffer** b);
    void IAGetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY* t);
    void IAGetIndexBuffer(ID3D11Buffer** b, DXGI_FORMAT* f, UINT* offset);
    void IAGetVertexBuffers(UINT from, UINT n, ID3D11Buffer** b, UINT* strides, UINT* offsets);
    void IAGetInputLayout(ID3D11InputLayout** l);

    void Begin(ID3D11Asynchronous* q);
    void End(ID3D11Asynchronous* q);
    HRESULT GetData(ID3D11Asynchronous* q, void* to, UINT size, UINT flags);

    struct State;
    State& state() { return *s_; }
private:
    std::unique_ptr<State> s_;
};

// The same device every time: a Mac has the one of its chip.
HRESULT D3D11CreateDevice(void* adapter, D3D_DRIVER_TYPE kind, void* software, UINT flags, const D3D_FEATURE_LEVEL* levels, UINT n, UINT version,
    ID3D11Device** device, D3D_FEATURE_LEVEL* level, ID3D11DeviceContext** context);
