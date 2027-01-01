// Direct3D 11 over Metal: see include/d3d11.h. Three differences shape what is here.
// - Memory: what is written to a buffer with DISCARD goes to a new piece of memory, and the old one returns when the card finishes with it.
// - Passes: Metal draws in passes, each with its images. One starts at the first draw after the targets change, and a clear waits for it.
// - Programs: the whole state of the pipeline is one object, made the first time that a combination draws.
#import <Metal/Metal.h>
#import <QuartzCore/CAMetalLayer.h>
#include "platform/mac/mac_window.h"
#include "platform/mac/shader_chain.h"
#include <d3d11.h>
#include <dxgi1_5.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdio>
#include <map>
#include <mutex>
#include <optional>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
    template <class T> using P = Microsoft::WRL::ComPtr<T>;
    constexpr UINT kTextures = 128, kConstants = 14, kSamplers = 16, kVertices = 16, kTargets = 8, kWritten = 8;
    constexpr UINT kVertexFrom = 30;  // the buffers of vertices go down from here, far from those of the constants

    id<MTLDevice> gpu() {
        static const id<MTLDevice> d = MTLCreateSystemDefaultDevice();
        return d;
    }
    id<MTLCommandQueue> queue() {
        static const id<MTLCommandQueue> q = [gpu() newCommandQueue];
        return q;
    }

    void complain(const std::string& what) {
        static std::mutex door;
        static std::map<std::string, int> said;
        const std::lock_guard lock(door);
        if (!said[what]++) std::fprintf(stderr, "Metal: %s\n", what.c_str());
    }

    // ---- memory

    struct Slice {
        id<MTLBuffer> buffer = nil;
        size_t offset = 0, size = 0, kind = 0;
        uint64_t batch = 0;  // the last one that used it
        std::map<std::array<size_t, 3>, id<MTLTexture>> views;  // as a list of numbers: format, first one and how many
        char* data() const { return static_cast<char*>(buffer.contents) + offset; }
    };
    using SliceP = std::shared_ptr<Slice>;

    class Pool {
    public:
        SliceP take(size_t size) {
            const size_t kind = size <= kSmall ? std::bit_ceil(std::max<size_t>(size, 256)) : (size + 16383) & ~size_t(16383);
            Slice* s = nullptr;
            {
                const std::lock_guard lock(door_);
                if (auto& l = free_[kind]; !l.empty()) {
                    s = l.back();
                    l.pop_back();
                } else if (kind <= kSmall) {
                    if (!chunk_ || at_ + kind > kChunk) {
                        chunk_ = [gpu() newBufferWithLength:kChunk options:MTLResourceStorageModeShared];
                        at_ = 0;
                    }
                    if (chunk_) {
                        at_ = (at_ + kind - 1) & ~(kind - 1);
                        if (at_ + kind > kChunk) {
                            chunk_ = [gpu() newBufferWithLength:kChunk options:MTLResourceStorageModeShared];
                            at_ = 0;
                        }
                        s = new Slice{chunk_, at_, kind, kind, 0, {}};
                        at_ += kind;
                    }
                }
            }
            if (!s) {
                const id<MTLBuffer> b = [gpu() newBufferWithLength:kind options:MTLResourceStorageModeShared];
                if (!b) return nullptr;
                s = new Slice{b, 0, kind, kind, 0, {}};
            }
            return {s, [this](Slice* old) { give(old); }};
        }
    private:
        static constexpr size_t kSmall = 65536, kChunk = 4 << 20;
        void give(Slice* s) {
            s->batch = 0;
            if (s->kind > kSmall && s->kind < (16 << 20)) s->views.clear();
            if (s->kind >= (16 << 20)) {
                delete s;  // the large ones are of a place that is closing
                return;
            }
            const std::lock_guard lock(door_);
            auto& l = free_[s->kind];
            if (s->kind > kSmall && l.size() >= 8) delete s;
            else l.push_back(s);
        }
        std::mutex door_;
        std::unordered_map<size_t, std::vector<Slice*>> free_;
        id<MTLBuffer> chunk_ = nil;
        size_t at_ = 0;
    };
    Pool& pool() {
        static Pool* p = new Pool;  // it outlives whatever still gives memory back when the program ends
        return *p;
    }

    // What goes to the card at once, and the memory it uses until it finishes.
    struct Batch {
        uint64_t number = 0;
        id<MTLCommandBuffer> commands = nil;
        std::vector<SliceP> held;
        double start = 0, end = 0;
        bool sent = false;
        std::atomic<bool> done{false};
    };
    using BatchP = std::shared_ptr<Batch>;

    // ---- formats

    struct Format {
        MTLPixelFormat pixel = MTLPixelFormatInvalid;
        UINT bytes = 0, side = 1;  // of each block, and its side in pixels
    };
    Format formatOf(DXGI_FORMAT f) {
        switch (f) {
            case DXGI_FORMAT_R32G32B32A32_FLOAT: return {MTLPixelFormatRGBA32Float, 16};
            case DXGI_FORMAT_R32G32B32A32_UINT: return {MTLPixelFormatRGBA32Uint, 16};
            case DXGI_FORMAT_R32G32B32A32_SINT: return {MTLPixelFormatRGBA32Sint, 16};
            case DXGI_FORMAT_R16G16B16A16_TYPELESS:
            case DXGI_FORMAT_R16G16B16A16_FLOAT: return {MTLPixelFormatRGBA16Float, 8};
            case DXGI_FORMAT_R16G16B16A16_UNORM: return {MTLPixelFormatRGBA16Unorm, 8};
            case DXGI_FORMAT_R16G16B16A16_UINT: return {MTLPixelFormatRGBA16Uint, 8};
            case DXGI_FORMAT_R16G16B16A16_SNORM: return {MTLPixelFormatRGBA16Snorm, 8};
            case DXGI_FORMAT_R32G32_FLOAT: return {MTLPixelFormatRG32Float, 8};
            case DXGI_FORMAT_R32G32_UINT: return {MTLPixelFormatRG32Uint, 8};
            case DXGI_FORMAT_R32G8X24_TYPELESS:
            case DXGI_FORMAT_D32_FLOAT_S8X24_UINT:
            case DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS: return {MTLPixelFormatDepth32Float_Stencil8, 8};
            case DXGI_FORMAT_X32_TYPELESS_G8X24_UINT: return {MTLPixelFormatX32_Stencil8, 8};
            case DXGI_FORMAT_R10G10B10A2_UNORM: return {MTLPixelFormatRGB10A2Unorm, 4};
            case DXGI_FORMAT_R11G11B10_FLOAT: return {MTLPixelFormatRG11B10Float, 4};
            case DXGI_FORMAT_R8G8B8A8_TYPELESS:
            case DXGI_FORMAT_R8G8B8A8_UNORM: return {MTLPixelFormatRGBA8Unorm, 4};
            case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB: return {MTLPixelFormatRGBA8Unorm_sRGB, 4};
            case DXGI_FORMAT_R8G8B8A8_UINT: return {MTLPixelFormatRGBA8Uint, 4};
            case DXGI_FORMAT_R8G8B8A8_SNORM: return {MTLPixelFormatRGBA8Snorm, 4};
            case DXGI_FORMAT_R16G16_FLOAT: return {MTLPixelFormatRG16Float, 4};
            case DXGI_FORMAT_R16G16_UNORM: return {MTLPixelFormatRG16Unorm, 4};
            case DXGI_FORMAT_R16G16_UINT: return {MTLPixelFormatRG16Uint, 4};
            case DXGI_FORMAT_R16G16_SNORM: return {MTLPixelFormatRG16Snorm, 4};
            case DXGI_FORMAT_R32_TYPELESS:
            case DXGI_FORMAT_D32_FLOAT: return {MTLPixelFormatDepth32Float, 4};
            case DXGI_FORMAT_R32_FLOAT: return {MTLPixelFormatR32Float, 4};
            case DXGI_FORMAT_R32_UINT: return {MTLPixelFormatR32Uint, 4};
            case DXGI_FORMAT_R32_SINT: return {MTLPixelFormatR32Sint, 4};
            case DXGI_FORMAT_R8G8_UNORM: return {MTLPixelFormatRG8Unorm, 2};
            case DXGI_FORMAT_R16_TYPELESS:
            case DXGI_FORMAT_D16_UNORM: return {MTLPixelFormatDepth16Unorm, 2};
            case DXGI_FORMAT_R16_FLOAT: return {MTLPixelFormatR16Float, 2};
            case DXGI_FORMAT_R16_UNORM: return {MTLPixelFormatR16Unorm, 2};
            case DXGI_FORMAT_R16_UINT: return {MTLPixelFormatR16Uint, 2};
            case DXGI_FORMAT_R8_UNORM: return {MTLPixelFormatR8Unorm, 1};
            case DXGI_FORMAT_R8_UINT: return {MTLPixelFormatR8Uint, 1};
            case DXGI_FORMAT_A8_UNORM: return {MTLPixelFormatA8Unorm, 1};
            case DXGI_FORMAT_R9G9B9E5_SHAREDEXP: return {MTLPixelFormatRGB9E5Float, 4};
            case DXGI_FORMAT_BC1_TYPELESS:
            case DXGI_FORMAT_BC1_UNORM: return {MTLPixelFormatBC1_RGBA, 8, 4};
            case DXGI_FORMAT_BC1_UNORM_SRGB: return {MTLPixelFormatBC1_RGBA_sRGB, 8, 4};
            case DXGI_FORMAT_BC2_UNORM: return {MTLPixelFormatBC2_RGBA, 16, 4};
            case DXGI_FORMAT_BC2_UNORM_SRGB: return {MTLPixelFormatBC2_RGBA_sRGB, 16, 4};
            case DXGI_FORMAT_BC3_UNORM: return {MTLPixelFormatBC3_RGBA, 16, 4};
            case DXGI_FORMAT_BC3_UNORM_SRGB: return {MTLPixelFormatBC3_RGBA_sRGB, 16, 4};
            case DXGI_FORMAT_BC4_UNORM: return {MTLPixelFormatBC4_RUnorm, 8, 4};
            case DXGI_FORMAT_BC4_SNORM: return {MTLPixelFormatBC4_RSnorm, 8, 4};
            case DXGI_FORMAT_BC5_UNORM: return {MTLPixelFormatBC5_RGUnorm, 16, 4};
            case DXGI_FORMAT_BC5_SNORM: return {MTLPixelFormatBC5_RGSnorm, 16, 4};
            case DXGI_FORMAT_B8G8R8A8_TYPELESS:
            case DXGI_FORMAT_B8G8R8A8_UNORM: return {MTLPixelFormatBGRA8Unorm, 4};
            case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB: return {MTLPixelFormatBGRA8Unorm_sRGB, 4};
            case DXGI_FORMAT_BC6H_UF16: return {MTLPixelFormatBC6H_RGBUfloat, 16, 4};
            case DXGI_FORMAT_BC6H_SF16: return {MTLPixelFormatBC6H_RGBFloat, 16, 4};
            case DXGI_FORMAT_BC7_UNORM: return {MTLPixelFormatBC7_RGBAUnorm, 16, 4};
            case DXGI_FORMAT_BC7_UNORM_SRGB: return {MTLPixelFormatBC7_RGBAUnorm_sRGB, 16, 4};
            default: return {};
        }
    }
    bool hasDepth(MTLPixelFormat f) { return f == MTLPixelFormatDepth32Float_Stencil8 || f == MTLPixelFormatDepth32Float || f == MTLPixelFormatDepth16Unorm; }
    bool hasStencil(MTLPixelFormat f) { return f == MTLPixelFormatDepth32Float_Stencil8; }

    struct VertexFormat { MTLVertexFormat f = MTLVertexFormatInvalid; UINT bytes = 0; };
    VertexFormat vertexFormatOf(DXGI_FORMAT f) {
        switch (f) {
            case DXGI_FORMAT_R32G32B32A32_FLOAT: return {MTLVertexFormatFloat4, 16};
            case DXGI_FORMAT_R32G32B32A32_UINT: return {MTLVertexFormatUInt4, 16};
            case DXGI_FORMAT_R32G32B32A32_SINT: return {MTLVertexFormatInt4, 16};
            case DXGI_FORMAT_R32G32B32_FLOAT: return {MTLVertexFormatFloat3, 12};
            case DXGI_FORMAT_R32G32_FLOAT: return {MTLVertexFormatFloat2, 8};
            case DXGI_FORMAT_R32_FLOAT: return {MTLVertexFormatFloat, 4};
            case DXGI_FORMAT_R32_UINT: return {MTLVertexFormatUInt, 4};
            case DXGI_FORMAT_R32_SINT: return {MTLVertexFormatInt, 4};
            case DXGI_FORMAT_R16G16B16A16_FLOAT: return {MTLVertexFormatHalf4, 8};
            case DXGI_FORMAT_R16G16B16A16_UNORM: return {MTLVertexFormatUShort4Normalized, 8};
            case DXGI_FORMAT_R16G16B16A16_SNORM: return {MTLVertexFormatShort4Normalized, 8};
            case DXGI_FORMAT_R16G16B16A16_UINT: return {MTLVertexFormatUShort4, 8};
            case DXGI_FORMAT_R16G16_FLOAT: return {MTLVertexFormatHalf2, 4};
            case DXGI_FORMAT_R16G16_UNORM: return {MTLVertexFormatUShort2Normalized, 4};
            case DXGI_FORMAT_R8G8B8A8_UNORM: return {MTLVertexFormatUChar4Normalized, 4};
            case DXGI_FORMAT_R8G8B8A8_SNORM: return {MTLVertexFormatChar4Normalized, 4};
            case DXGI_FORMAT_R8G8B8A8_UINT: return {MTLVertexFormatUChar4, 4};
            case DXGI_FORMAT_B8G8R8A8_UNORM: return {MTLVertexFormatUChar4Normalized_BGRA, 4};
            default: return {};
        }
    }

    // ---- objects

    class Buffer : public ID3D11Buffer {
    public:
        D3D11_BUFFER_DESC d{};
        SliceP now;
        BatchP written;  // by the card
        void GetDesc(D3D11_BUFFER_DESC* to) const override { *to = d; }
    };

    struct Clear {
        bool color = false, depth = false, stencil = false;
        float c[4]{}, z = 0;
        UINT8 mark = 0;
        UINT mip = 0, layer = 0;
        explicit operator bool() const { return color || depth || stencil; }
    };

    class Texture : public ID3D11Texture2D {
    public:
        D3D11_TEXTURE2D_DESC d{};
        Format f;
        id<MTLTexture> image = nil;
        Clear clear;  // still to be done
        uint64_t version = 1;  // another one each time it is drawn on
        id<MTLTexture> still = nil;  // a copy of the depth, to read it while it is also the one in use
        uint64_t stillOf = 0;
        // those that only the processor reads have memory instead of an image
        SliceP read;
        UINT row = 0;
        BatchP written;
        void GetDesc(D3D11_TEXTURE2D_DESC* to) const override { *to = d; }
    };

    template <class Base> class View : public Base {
    public:
        P<ID3D11Resource> what;
        void GetResource(ID3D11Resource** r) const override { what.CopyTo(r); }
    };
    class Reads : public View<ID3D11ShaderResourceView> {
    public:
        D3D11_SHADER_RESOURCE_VIEW_DESC d{};
        Buffer* buffer = nullptr;
        Texture* texture = nullptr;
        bool isWhole = true;  // the image as it is, without a view of it
        bool isCube = false, isLayers = false, isMark = false;
        id<MTLTexture> image = nil;
        id<MTLTexture> of(id<MTLTexture> t) const {
            if (isWhole || !t) return t;
            const NSRange mips = NSMakeRange(d.Texture2D.MostDetailedMip, std::min<NSUInteger>(d.Texture2D.MipLevels, t.mipmapLevelCount - d.Texture2D.MostDetailedMip));
            const MTLTextureType type = isCube ? MTLTextureTypeCube : isLayers ? MTLTextureType2DArray : MTLTextureType2D;
            const NSRange layers = NSMakeRange(0, isCube ? 6 : isLayers ? t.arrayLength : 1);
            const MTLPixelFormat f = formatOf(d.Format).pixel;
            // the mark of the depth image comes in green, as in Direct3D
            if (isMark)
                return [t newTextureViewWithPixelFormat:f textureType:type levels:mips slices:layers
                    swizzle:MTLTextureSwizzleChannelsMake(MTLTextureSwizzleZero, MTLTextureSwizzleRed, MTLTextureSwizzleZero, MTLTextureSwizzleOne)];
            return [t newTextureViewWithPixelFormat:f textureType:type levels:mips slices:layers];
        }
        void GetDesc(D3D11_SHADER_RESOURCE_VIEW_DESC* to) const override { *to = d; }
    };
    class Target : public View<ID3D11RenderTargetView> {
    public:
        Texture* texture = nullptr;
        id<MTLTexture> image = nil;
        UINT mip = 0, layer = 0;
    };
    class DepthTarget : public View<ID3D11DepthStencilView> {
    public:
        Texture* texture = nullptr;
        UINT mip = 0;
        bool onlyReads = false;
    };
    class Writes : public View<ID3D11UnorderedAccessView> {
    public:
        Buffer* buffer = nullptr;
    };

    struct Program {
        uint64_t number = 0;
        shaders::Program p;
        id<MTLFunction> f = nil;
        std::string bytes;  // as it came
        mutable std::map<uint64_t, id<MTLFunction>> fits;  // for the programs of vertices that give more than this one takes
        id<MTLComputePipelineState> compute = nil;
    };
    using ProgramP = std::shared_ptr<const Program>;
    template <class Base> class Shader : public Base {
    public:
        ProgramP p;
    };

    // The same content, the same number: a place that opens again finds the pipelines that were already made
    uint64_t numberOf(const std::string& content) {
        static std::mutex door;
        static std::unordered_map<std::string, uint64_t> all;
        const std::lock_guard lock(door);
        return all.try_emplace(content, all.size() + 1).first->second;
    }
    template <class... T> std::string textOf(const T&... all) {
        std::string s;
        ((s += std::to_string(all) + ' '), ...);
        return s;
    }

    class Layout : public ID3D11InputLayout {
    public:
        struct Part { UINT at, slot, offset; VertexFormat f; bool perInstance; UINT rate; };
        std::vector<Part> parts;
        uint64_t number = 0;
    };
    class Blend : public ID3D11BlendState {
    public:
        D3D11_BLEND_DESC d{};
        uint64_t number = 0;
    };
    class DepthState : public ID3D11DepthStencilState {
    public:
        D3D11_DEPTH_STENCIL_DESC d{};
        mutable id<MTLDepthStencilState> made[8]{};
    };
    class Raster : public ID3D11RasterizerState {
    public:
        D3D11_RASTERIZER_DESC d{};
    };
    class Sampler : public ID3D11SamplerState {
    public:
        id<MTLSamplerState> s = nil;
    };
    class Query : public ID3D11Query {
    public:
        D3D11_QUERY_DESC d{};
        BatchP batch;
        bool isStart = false;
    };

    MTLCompareFunction compareOf(D3D11_COMPARISON_FUNC f) { return MTLCompareFunction(std::clamp(int(f) - 1, 0, 7)); }
    MTLStencilOperation stencilOf(D3D11_STENCIL_OP o) {
        switch (o) {
            case D3D11_STENCIL_OP_ZERO: return MTLStencilOperationZero;
            case D3D11_STENCIL_OP_REPLACE: return MTLStencilOperationReplace;
            case D3D11_STENCIL_OP_INCR_SAT: return MTLStencilOperationIncrementClamp;
            case D3D11_STENCIL_OP_DECR_SAT: return MTLStencilOperationDecrementClamp;
            case D3D11_STENCIL_OP_INVERT: return MTLStencilOperationInvert;
            case D3D11_STENCIL_OP_INCR: return MTLStencilOperationIncrementWrap;
            case D3D11_STENCIL_OP_DECR: return MTLStencilOperationDecrementWrap;
            default: return MTLStencilOperationKeep;
        }
    }
    MTLBlendFactor factorOf(D3D11_BLEND b) {
        switch (b) {
            case D3D11_BLEND_ONE: return MTLBlendFactorOne;
            case D3D11_BLEND_SRC_COLOR: return MTLBlendFactorSourceColor;
            case D3D11_BLEND_INV_SRC_COLOR: return MTLBlendFactorOneMinusSourceColor;
            case D3D11_BLEND_SRC_ALPHA: return MTLBlendFactorSourceAlpha;
            case D3D11_BLEND_INV_SRC_ALPHA: return MTLBlendFactorOneMinusSourceAlpha;
            case D3D11_BLEND_DEST_ALPHA: return MTLBlendFactorDestinationAlpha;
            case D3D11_BLEND_INV_DEST_ALPHA: return MTLBlendFactorOneMinusDestinationAlpha;
            case D3D11_BLEND_DEST_COLOR: return MTLBlendFactorDestinationColor;
            case D3D11_BLEND_INV_DEST_COLOR: return MTLBlendFactorOneMinusDestinationColor;
            case D3D11_BLEND_SRC_ALPHA_SAT: return MTLBlendFactorSourceAlphaSaturated;
            default: return MTLBlendFactorZero;
        }
    }
    MTLBlendOperation operationOf(D3D11_BLEND_OP o) { return MTLBlendOperation(std::clamp(int(o) - 1, 0, 4)); }

    // Black images and empty memory, for what a program reads and nobody gave: Direct3D answers zero.
    id<MTLTexture> nothingFor(const shaders::Slot& s) {
        static std::map<std::pair<int, int>, id<MTLTexture>> all;
        static std::mutex door;
        const std::lock_guard lock(door);
        id<MTLTexture> __strong& t = all[{s.kind == shaders::Slot::Buffer ? -1 : int(s.shape), int(s.raw ? shaders::Slot::Unsigned : s.data)}];
        if (t) return t;
        const shaders::Slot::Data data = s.raw ? shaders::Slot::Unsigned : s.data;
        const MTLPixelFormat f = data == shaders::Slot::Depth ? MTLPixelFormatDepth32Float : data == shaders::Slot::Unsigned ? MTLPixelFormatRGBA32Uint
            : data == shaders::Slot::Signed ? MTLPixelFormatRGBA32Sint : MTLPixelFormatRGBA32Float;
        static const SliceP zeros = [] {
            SliceP z = pool().take(65536);
            std::memset(z->data(), 0, 65536);
            return z;
        }();
        if (s.kind == shaders::Slot::Buffer) {
            const MTLPixelFormat lf = s.raw ? MTLPixelFormatR32Uint : f;
            t = [zeros->buffer newTextureWithDescriptor:[MTLTextureDescriptor textureBufferDescriptorWithPixelFormat:lf width:256
                resourceOptions:MTLResourceStorageModeShared usage:MTLTextureUsageShaderRead] offset:zeros->offset bytesPerRow:s.raw ? 1024 : 4096];
            return t;
        }
        MTLTextureDescriptor* d = [MTLTextureDescriptor new];
        d.pixelFormat = f;
        d.width = d.height = 1;
        d.textureType = s.shape == shaders::Slot::Cube ? MTLTextureTypeCube : s.shape == shaders::Slot::Layers ? MTLTextureType2DArray
            : s.shape == shaders::Slot::Volume ? MTLTextureType3D : s.shape == shaders::Slot::Line ? MTLTextureType1D : MTLTextureType2D;
        d.storageMode = MTLStorageModeShared;
        d.usage = MTLTextureUsageShaderRead;
        t = [gpu() newTextureWithDescriptor:d];
        const char none[16]{};
        for (NSUInteger k = 0; k < (s.shape == shaders::Slot::Cube ? 6u : 1u); k++)
            [t replaceRegion:MTLRegionMake2D(0, 0, 1, 1) mipmapLevel:0 slice:k withBytes:none bytesPerRow:16
                bytesPerImage:d.textureType == MTLTextureType3D ? 16 : 0];
        return t;
    }

    id<MTLLibrary> libraryOf(const std::string& source, std::string& why) {
        MTLCompileOptions* o = [MTLCompileOptions new];
        o.languageVersion = MTLLanguageVersion3_0;
        // the materials count on what Direct3D does with what is not a number
        if (@available(macOS 15.0, *)) o.mathMode = MTLMathModeSafe;
        else {
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
            o.fastMathEnabled = NO;
#pragma clang diagnostic pop
        }
        o.preserveInvariance = YES;
        NSError* e = nil;
        const id<MTLLibrary> l = [gpu() newLibraryWithSource:@(source.c_str()) options:o error:&e];
        if (!l) why = e.localizedDescription.UTF8String;
        return l;
    }

    ProgramP programOf(const void* code, size_t size) {
        static std::mutex door;
        static std::unordered_map<std::string, ProgramP> all;
        const std::string bytes(static_cast<const char*>(code), size);
        {
            const std::lock_guard lock(door);
            if (const auto i = all.find(bytes); i != all.end()) return i->second;
        }
        @autoreleasepool {
            auto p = std::make_shared<Program>();
            std::string why;
            if (!shaders::translate(code, size, p->p, why)) {
                complain("a program was refused: " + why);
                return nullptr;
            }
            p->f = [libraryOf(p->p.source, why) newFunctionWithName:@(p->p.entry.c_str())];
            if (!p->f) {
                complain("a program was refused: " + why);
                return nullptr;
            }
            if (p->p.stage == shaders::Stage::Compute) {
                NSError* e = nil;
                p->compute = [gpu() newComputePipelineStateWithFunction:p->f error:&e];
                if (!p->compute) {
                    complain(std::string("a program was refused: ") + e.localizedDescription.UTF8String);
                    return nullptr;
                }
            }
            p->number = numberOf("program " + bytes);
            p->bytes = bytes;
            const std::lock_guard lock(door);
            return all.try_emplace(bytes, std::move(p)).first->second;
        }
    }

    // The program of pixels that takes its values as the one of vertices gives them
    id<MTLFunction> fitting(const Program& p, const Program& v) {
        bool fits = true;
        for (const shaders::Link& a : p.p.links)
            for (const shaders::Link& b : v.p.links)
                fits &= a.at != b.at || a.component != b.component || a.size >= b.size;
        if (fits) return p.f;
        id<MTLFunction> __strong& f = p.fits[v.number];
        if (f) return f;
        shaders::Program other;
        std::string why;
        if (shaders::translate(p.bytes.data(), p.bytes.size(), other, why, &v.p.links)) f = [libraryOf(other.source, why) newFunctionWithName:@(other.entry.c_str())];
        if (!f) complain("a program was refused: " + why);
        return f ? f : p.f;
    }

    id<MTLTexture> listOf(const SliceP& s, MTLPixelFormat f, UINT bytes, size_t from, size_t total, bool writes) {
        id<MTLTexture> __strong& t = s->views[{size_t(f) * 2 + writes, from, total}];
        if (!t && total)
            t = [s->buffer newTextureWithDescriptor:[MTLTextureDescriptor textureBufferDescriptorWithPixelFormat:f width:total
                resourceOptions:MTLResourceStorageModeShared usage:MTLTextureUsageShaderRead | (writes ? MTLTextureUsageShaderWrite : 0)]
                offset:s->offset + from * bytes bytesPerRow:((total * bytes) + 255) & ~size_t(255)];
        return t;
    }

    class Device;
    Device* theDevice();
    ID3D11DeviceContext* theContext();
}

// ---- the context

struct ID3D11DeviceContext::State {
    // what was asked
    struct Stage {
        std::array<P<ID3D11Buffer>, kConstants> constants;
        std::array<P<ID3D11ShaderResourceView>, kTextures> reads;
        std::array<P<ID3D11SamplerState>, kSamplers> samplers;
    } vs, ps, cs;
    P<ID3D11VertexShader> vertex;
    P<ID3D11PixelShader> pixel;
    P<ID3D11ComputeShader> compute;
    std::array<P<ID3D11UnorderedAccessView>, kWritten> writes;
    P<ID3D11InputLayout> layout;
    D3D11_PRIMITIVE_TOPOLOGY topology = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED;
    struct Vertices { P<ID3D11Buffer> b; UINT stride = 0, offset = 0; };
    std::array<Vertices, kVertices> vertices;
    P<ID3D11Buffer> indices;
    DXGI_FORMAT indexFormat = DXGI_FORMAT_R16_UINT;
    UINT indexOffset = 0;
    P<ID3D11RasterizerState> raster;
    std::vector<D3D11_VIEWPORT> views;
    std::vector<RECT> cuts;
    std::array<P<ID3D11RenderTargetView>, kTargets> targets;
    P<ID3D11DepthStencilView> depth;
    P<ID3D11BlendState> blend;
    float factor[4]{1, 1, 1, 1};
    UINT mask = ~0u;
    P<ID3D11DepthStencilState> depthState;
    UINT mark = 0;

    // what is going to the card
    BatchP batch;
    uint64_t batches = 0;
    id<MTLRenderCommandEncoder> pass = nil;
    std::array<P<ID3D11RenderTargetView>, kTargets> passTargets;
    P<ID3D11DepthStencilView> passDepth;
    int stamps = 0;
    dispatch_semaphore_t frames = dispatch_semaphore_create(2);

    // what the pass already has, so as not to say it again
    struct Given {
        __unsafe_unretained id<MTLTexture> textures[2][kTextures];
        __unsafe_unretained id<MTLSamplerState> samplers[2][kSamplers];
        struct { __unsafe_unretained id<MTLBuffer> b; size_t offset; } buffers[2][31];
        __unsafe_unretained id<MTLRenderPipelineState> pipeline;
        __unsafe_unretained id<MTLDepthStencilState> depth;
        const void* raster;
        UINT mark;
        bool views;
    } given{};
    std::unordered_map<std::string, id<MTLRenderPipelineState>> pipelines;

    Batch& now() {
        if (!batch) {
            batch = std::make_shared<Batch>();
            batch->number = ++batches;
            @autoreleasepool { batch->commands = [queue() commandBuffer]; }
        }
        return *batch;
    }

    void hold(const SliceP& s) {
        Batch& b = now();
        if (s->batch == b.number) return;
        s->batch = b.number;
        b.held.push_back(s);
    }

    void endPass() {
        if (!pass) return;
        [pass endEncoding];
        pass = nil;
        passTargets = {};
        passDepth.Reset();
    }

    // isFrame: it is counted, so that the processor does not get ahead of the card
    void send(bool isFrame = false) {
        endPass();
        if (!batch) {
            if (!isFrame) return;
            now();
        }
        const BatchP b = std::move(batch);
        batch.reset();
        b->sent = true;
        const dispatch_semaphore_t done = isFrame ? frames : nil;
        [b->commands addCompletedHandler:^(id<MTLCommandBuffer> c) {
            if (c.error) complain(std::string("the card refused: ") + c.error.localizedDescription.UTF8String);
            b->start = c.GPUStartTime;
            b->end = c.GPUEndTime;
            b->held.clear();
            b->done = true;
            b->commands = nil;
            if (done) dispatch_semaphore_signal(done);
        }];
        [b->commands commit];
        if (isFrame) dispatch_semaphore_wait(frames, DISPATCH_TIME_FOREVER);
    }

    void waitFor(const BatchP& b) {
        if (!b) return;
        if (b == batch) send();
        if (const id<MTLCommandBuffer> c = b->done ? nil : b->commands) [c waitUntilCompleted];
    }

    template <class F> void copies(F&& work) {
        endPass();
        @autoreleasepool {
            const id<MTLBlitCommandEncoder> e = [now().commands blitCommandEncoder];
            work(e);
            [e endEncoding];
        }
    }

    // ---- images

    void attach(MTLRenderPassDescriptor* d, Texture& t, UINT mip) {
        d.depthAttachment.texture = t.image;
        d.depthAttachment.level = mip;
        d.depthAttachment.storeAction = MTLStoreActionStore;
        d.depthAttachment.loadAction = MTLLoadActionLoad;
        const bool clears = t.clear && t.clear.mip == mip;
        if (clears && t.clear.depth) {
            d.depthAttachment.loadAction = MTLLoadActionClear;
            d.depthAttachment.clearDepth = t.clear.z;
        }
        if (hasStencil(t.f.pixel)) {
            d.stencilAttachment.texture = t.image;
            d.stencilAttachment.level = mip;
            d.stencilAttachment.storeAction = MTLStoreActionStore;
            d.stencilAttachment.loadAction = MTLLoadActionLoad;
            if (clears && t.clear.stencil) {
                d.stencilAttachment.loadAction = MTLLoadActionClear;
                d.stencilAttachment.clearStencil = t.clear.mark;
            }
        }
        if (clears) t.clear = {};
    }

    void attach(MTLRenderPassColorAttachmentDescriptor* a, Texture& t, id<MTLTexture> image, UINT mip, UINT layer) {
        a.texture = image;
        a.level = mip;
        a.slice = layer;
        a.storeAction = MTLStoreActionStore;
        a.loadAction = MTLLoadActionLoad;
        if (t.clear && t.clear.mip == mip && t.clear.layer == layer) {
            a.loadAction = MTLLoadActionClear;
            a.clearColor = MTLClearColorMake(t.clear.c[0], t.clear.c[1], t.clear.c[2], t.clear.c[3]);
            t.clear = {};
        }
    }

    // The clear that was waiting, when the image is going to be used for something else
    void settle(Texture& t) {
        if (!t.clear) return;
        endPass();
        @autoreleasepool {
            MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor new];
            if (hasDepth(t.f.pixel)) attach(d, t, t.clear.mip);
            else attach(d.colorAttachments[0], t, t.image, t.clear.mip, t.clear.layer);
            [[now().commands renderCommandEncoderWithDescriptor:d] endEncoding];
        }
        t.version++;
    }

    bool isTarget(const Texture& t) const {
        for (const auto& r : targets)
            if (r && static_cast<Target*>(r.Get())->texture == &t) return true;
        return false;
    }
    bool isDepth(const Texture& t) const { return depth && static_cast<DepthTarget*>(depth.Get())->texture == &t; }

    // Before the pass: what the programs read is ready to be read
    void prepareReads(const Stage& s, const shaders::Program& p, bool draws) {
        for (const shaders::Slot& q : p.slots) {
            if (q.kind != shaders::Slot::Texture || !s.reads[q.reg]) continue;
            Texture* t = static_cast<Reads*>(s.reads[q.reg].Get())->texture;
            if (!t) continue;
            settle(*t);
            if (!draws || !isDepth(*t) || t->stillOf == t->version) continue;
            if (!t->still) {
                MTLTextureDescriptor* d = [MTLTextureDescriptor new];
                d.pixelFormat = t->image.pixelFormat;
                d.width = t->image.width;
                d.height = t->image.height;
                d.storageMode = MTLStorageModePrivate;
                d.usage = t->image.usage;
                t->still = [gpu() newTextureWithDescriptor:d];
            }
            copies([&](id<MTLBlitCommandEncoder> e) { [e copyFromTexture:t->image toTexture:t->still]; });
            t->stillOf = t->version;
        }
    }

    bool beginPass() {
        const DepthTarget* z = static_cast<DepthTarget*>(depth.Get());
        if (pass && passTargets == targets && passDepth == depth) return true;
        endPass();
        @autoreleasepool {
            MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor new];
            bool any = false;
            for (UINT k = 0; k < kTargets; k++)
                if (const auto* r = static_cast<Target*>(targets[k].Get())) {
                    if (r->texture->clear && (r->texture->clear.mip != r->mip || r->texture->clear.layer != r->layer)) settle(*r->texture);
                    attach(d.colorAttachments[k], *r->texture, r->image, r->mip, r->layer);
                    r->texture->version++;
                    any = true;
                }
            if (z) {
                attach(d, *z->texture, z->mip);
                if (!z->onlyReads) z->texture->version++;
                any = true;
            }
            if (!any) return false;
            pass = [now().commands renderCommandEncoderWithDescriptor:d];
        }
        given = {};
        passTargets = targets;
        passDepth = depth;
        return pass != nil;
    }

    // ---- what the programs read

    id<MTLTexture> textureFor(const Stage& s, const shaders::Slot& q, bool draws) {
        const auto* v = static_cast<Reads*>(s.reads[q.reg].Get());
        if (!v) return nothingFor(q);
        if (v->buffer) {
            if (q.kind != shaders::Slot::Buffer) return nothingFor(q);
            Buffer& b = *v->buffer;
            hold(b.now);
            const bool isStructure = !v->d.Format;  // the programs read it as plain numbers
            const Format f = q.raw || isStructure ? Format{MTLPixelFormatR32Uint, 4} : formatOf(v->d.Format);
            if (!f.bytes) return nothingFor(q);
            const UINT each = isStructure && b.d.StructureByteStride ? b.d.StructureByteStride : f.bytes, all = b.d.ByteWidth / each;
            const UINT from = std::min(v->d.Buffer.FirstElement, all), total = std::min(v->d.Buffer.NumElements, all - from);
            const id<MTLTexture> t = listOf(b.now, f.pixel, f.bytes, size_t(from) * each / f.bytes, size_t(total) * each / f.bytes, false);
            return t ? t : nothingFor(q);
        }
        if (q.kind == shaders::Slot::Buffer) return nothingFor(q);
        const shaders::Slot::Shape shape = v->isCube ? shaders::Slot::Cube : v->isLayers ? shaders::Slot::Layers : shaders::Slot::Flat;
        if (shape != q.shape) return nothingFor(q);
        if (draws && isTarget(*v->texture)) return nothingFor(q);  // Direct3D lets go of an image that becomes the target
        if (draws && isDepth(*v->texture)) return v->of(v->texture->still);
        return v->image;
    }

    struct Piece { id<MTLBuffer> b; size_t offset; };
    Piece constantsFor(const Stage& s, const shaders::Slot& q) {
        static const SliceP none = [] {
            SliceP z = pool().take(65536);
            std::memset(z->data(), 0, 65536);
            return z;
        }();
        const auto* b = static_cast<Buffer*>(s.constants[q.reg].Get());
        if (!b) return {none->buffer, none->offset};
        if (b->d.ByteWidth >= q.size) {
            hold(b->now);
            return {b->now->buffer, b->now->offset};
        }
        // shorter than what the program may read: the rest is zero
        const SliceP whole = pool().take(q.size);
        std::memcpy(whole->data(), b->now->data(), b->d.ByteWidth);
        std::memset(whole->data() + b->d.ByteWidth, 0, q.size - b->d.ByteWidth);
        hold(whole);
        return {whole->buffer, whole->offset};
    }

    id<MTLSamplerState> samplerFor(const Stage& s, const shaders::Slot& q) {
        static const id<MTLSamplerState> usual = [] {
            MTLSamplerDescriptor* d = [MTLSamplerDescriptor new];
            d.minFilter = d.magFilter = MTLSamplerMinMagFilterLinear;
            d.mipFilter = MTLSamplerMipFilterLinear;
            return [gpu() newSamplerStateWithDescriptor:d];
        }();
        const auto* a = static_cast<Sampler*>(s.samplers[q.reg].Get());
        return a ? a->s : usual;
    }

    void give(const Stage& s, const shaders::Program& p, int stage) {
        for (const shaders::Slot& q : p.slots) {
            switch (q.kind) {
                case shaders::Slot::Constants: {
                    const Piece c = constantsFor(s, q);
                    auto& g = given.buffers[stage][q.at];
                    if (g.b == c.b && g.offset == c.offset) break;
                    if (g.b == c.b) {
                        if (stage) [pass setFragmentBufferOffset:c.offset atIndex:q.at];
                        else [pass setVertexBufferOffset:c.offset atIndex:q.at];
                    } else if (stage) [pass setFragmentBuffer:c.b offset:c.offset atIndex:q.at];
                    else [pass setVertexBuffer:c.b offset:c.offset atIndex:q.at];
                    g = {c.b, c.offset};
                    break;
                }
                case shaders::Slot::Texture:
                case shaders::Slot::Buffer: {
                    const id<MTLTexture> t = textureFor(s, q, true);
                    if (given.textures[stage][q.at] == t) break;
                    if (stage) [pass setFragmentTexture:t atIndex:q.at];
                    else [pass setVertexTexture:t atIndex:q.at];
                    given.textures[stage][q.at] = t;
                    break;
                }
                case shaders::Slot::Sampler: {
                    const id<MTLSamplerState> a = samplerFor(s, q);
                    if (given.samplers[stage][q.at] == a) break;
                    if (stage) [pass setFragmentSamplerState:a atIndex:q.at];
                    else [pass setVertexSamplerState:a atIndex:q.at];
                    given.samplers[stage][q.at] = a;
                    break;
                }
                default: break;
            }
        }
    }

    // ---- pipelines

    id<MTLRenderPipelineState> pipeline(const Program& v, const Program* p) {
        const auto* l = static_cast<Layout*>(layout.Get());
        const auto* b = static_cast<Blend*>(blend.Get());
        const auto* z = static_cast<DepthTarget*>(depth.Get());
        std::string key = textOf(v.number, p ? p->number : 0, l ? l->number : 0, b ? b->number : 0, z ? UINT(z->texture->f.pixel) : 0u);
        for (const auto& t : targets) key += textOf(t ? UINT(static_cast<Target*>(t.Get())->image.pixelFormat) : 0u);
        if (l)
            for (const Layout::Part& q : l->parts) key += textOf(vertices[q.slot].b ? vertices[q.slot].stride : 0u);
        if (const auto i = pipelines.find(key); i != pipelines.end()) return i->second;
        @autoreleasepool {
            MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
            d.vertexFunction = v.f;
            d.fragmentFunction = p ? fitting(*p, v) : nil;
            if (l && !l->parts.empty()) {
                MTLVertexDescriptor* m = [MTLVertexDescriptor new];
                std::map<UINT, UINT> ends;
                for (const Layout::Part& q : l->parts) {
                    const UINT at = kVertexFrom - q.slot, stride = vertices[q.slot].b ? vertices[q.slot].stride : 0;
                    m.attributes[q.at].format = q.f.f;
                    m.attributes[q.at].offset = q.offset;
                    m.attributes[q.at].bufferIndex = at;
                    UINT& end = ends[q.slot];
                    end = std::max(end, (q.offset + q.f.bytes + 3) & ~3u);
                    MTLVertexBufferLayoutDescriptor* o = m.layouts[at];
                    if (!stride || (q.perInstance && !q.rate)) {  // the same one for all
                        o.stepFunction = MTLVertexStepFunctionConstant;
                        o.stepRate = 0;
                        o.stride = std::max(stride, end);
                    } else {
                        o.stepFunction = q.perInstance ? MTLVertexStepFunctionPerInstance : MTLVertexStepFunctionPerVertex;
                        o.stepRate = q.perInstance ? q.rate : 1;
                        o.stride = stride;
                    }
                }
                d.vertexDescriptor = m;
            }
            for (UINT k = 0; k < kTargets; k++) {
                if (!targets[k]) continue;
                MTLRenderPipelineColorAttachmentDescriptor* a = d.colorAttachments[k];
                a.pixelFormat = static_cast<Target*>(targets[k].Get())->image.pixelFormat;
                if (!b) continue;
                const D3D11_RENDER_TARGET_BLEND_DESC& r = b->d.RenderTarget[b->d.IndependentBlendEnable ? k : 0];
                a.blendingEnabled = r.BlendEnable;
                a.sourceRGBBlendFactor = factorOf(r.SrcBlend);
                a.destinationRGBBlendFactor = factorOf(r.DestBlend);
                a.rgbBlendOperation = operationOf(r.BlendOp);
                a.sourceAlphaBlendFactor = factorOf(r.SrcBlendAlpha);
                a.destinationAlphaBlendFactor = factorOf(r.DestBlendAlpha);
                a.alphaBlendOperation = operationOf(r.BlendOpAlpha);
                const UINT w = r.RenderTargetWriteMask;
                a.writeMask = (w & 1 ? MTLColorWriteMaskRed : 0) | (w & 2 ? MTLColorWriteMaskGreen : 0) | (w & 4 ? MTLColorWriteMaskBlue : 0)
                    | (w & 8 ? MTLColorWriteMaskAlpha : 0);
            }
            if (z) {
                d.depthAttachmentPixelFormat = z->texture->f.pixel;
                if (hasStencil(z->texture->f.pixel)) d.stencilAttachmentPixelFormat = z->texture->f.pixel;
            }
            NSError* e = nil;
            const id<MTLRenderPipelineState> made = [gpu() newRenderPipelineStateWithDescriptor:d error:&e];
            if (!made) complain(std::string("a pipeline was refused: ") + e.localizedDescription.UTF8String);
            return pipelines[key] = made;
        }
    }

    id<MTLDepthStencilState> depthStateNow() {
        static const DepthState* const usual = [] {
            auto* s = new DepthState;
            s->d = CD3D11_DEPTH_STENCIL_DESC(D3D11_DEFAULT);
            return s;
        }();
        const DepthState& s = depthState ? *static_cast<DepthState*>(depthState.Get()) : *usual;
        const auto* z = static_cast<DepthTarget*>(depth.Get());
        const bool has = z && s.d.DepthEnable, writes = has && !z->onlyReads && s.d.DepthWriteMask, marks = z && hasStencil(z->texture->f.pixel) && s.d.StencilEnable;
        id<MTLDepthStencilState> __strong& made = s.made[has | writes << 1 | marks << 2];
        if (made) return made;
        MTLDepthStencilDescriptor* d = [MTLDepthStencilDescriptor new];
        d.depthCompareFunction = has ? compareOf(s.d.DepthFunc) : MTLCompareFunctionAlways;
        d.depthWriteEnabled = writes;
        if (marks) {
            const auto side = [&](const D3D11_DEPTH_STENCILOP_DESC& q) {
                MTLStencilDescriptor* m = [MTLStencilDescriptor new];
                m.stencilCompareFunction = compareOf(q.StencilFunc);
                m.stencilFailureOperation = stencilOf(q.StencilFailOp);
                m.depthFailureOperation = stencilOf(q.StencilDepthFailOp);
                m.depthStencilPassOperation = stencilOf(q.StencilPassOp);
                m.readMask = s.d.StencilReadMask;
                m.writeMask = s.d.StencilWriteMask;
                return m;
            };
            d.frontFaceStencil = side(s.d.FrontFace);
            d.backFaceStencil = side(s.d.BackFace);
        }
        return made = [gpu() newDepthStencilStateWithDescriptor:d];
    }

    bool giveRaster() {
        static const D3D11_RASTERIZER_DESC usual = CD3D11_RASTERIZER_DESC(D3D11_DEFAULT);
        const auto* o = static_cast<Raster*>(raster.Get());
        const D3D11_RASTERIZER_DESC& r = o ? o->d : usual;
        if (given.raster != &r) {
            [pass setCullMode:r.CullMode == D3D11_CULL_NONE ? MTLCullModeNone : r.CullMode == D3D11_CULL_FRONT ? MTLCullModeFront : MTLCullModeBack];
            [pass setFrontFacingWinding:r.FrontCounterClockwise ? MTLWindingCounterClockwise : MTLWindingClockwise];
            [pass setDepthClipMode:r.DepthClipEnable ? MTLDepthClipModeClip : MTLDepthClipModeClamp];
            [pass setDepthBias:float(r.DepthBias) slopeScale:r.SlopeScaledDepthBias clamp:r.DepthBiasClamp];
            [pass setTriangleFillMode:r.FillMode == D3D11_FILL_WIREFRAME ? MTLTriangleFillModeLines : MTLTriangleFillModeFill];
            given.raster = &r;
            given.views = false;
        }
        if (given.views) return true;
        if (views.empty() || views[0].Width <= 0 || views[0].Height <= 0) return false;
        NSUInteger w = ~NSUInteger(0), h = w;
        for (const auto& t : targets)
            if (const auto* q = static_cast<Target*>(t.Get())) {
                w = std::min(w, std::max<NSUInteger>(1, q->image.width >> q->mip));
                h = std::min(h, std::max<NSUInteger>(1, q->image.height >> q->mip));
            }
        if (const auto* z = static_cast<DepthTarget*>(depth.Get())) {
            w = std::min(w, std::max<NSUInteger>(1, z->texture->image.width >> z->mip));
            h = std::min(h, std::max<NSUInteger>(1, z->texture->image.height >> z->mip));
        }
        const D3D11_VIEWPORT& v = views[0];
        MTLScissorRect cut{0, 0, w, h};
        // the viewport also cuts, in Direct3D
        const auto limit = [&](double x0, double y0, double x1, double y1) {
            const double a = std::max(double(cut.x), std::floor(x0)), b = std::max(double(cut.y), std::floor(y0)),
                c = std::min(double(cut.x + cut.width), std::ceil(x1)), e = std::min(double(cut.y + cut.height), std::ceil(y1));
            if (c <= a || e <= b) return false;
            cut = {NSUInteger(a), NSUInteger(b), NSUInteger(c - a), NSUInteger(e - b)};
            return true;
        };
        if (!limit(v.TopLeftX, v.TopLeftY, double(v.TopLeftX) + v.Width, double(v.TopLeftY) + v.Height)) return false;
        if (r.ScissorEnable && (cuts.empty() || !limit(cuts[0].left, cuts[0].top, cuts[0].right, cuts[0].bottom))) return false;
        [pass setViewport:{v.TopLeftX, v.TopLeftY, v.Width, v.Height, v.MinDepth, v.MaxDepth}];
        [pass setScissorRect:cut];
        given.views = true;
        return true;
    }

    // ---- drawing

    std::optional<MTLPrimitiveType> prepare() {
        MTLPrimitiveType type;
        switch (topology) {
            case D3D11_PRIMITIVE_TOPOLOGY_POINTLIST: type = MTLPrimitiveTypePoint; break;
            case D3D11_PRIMITIVE_TOPOLOGY_LINELIST: type = MTLPrimitiveTypeLine; break;
            case D3D11_PRIMITIVE_TOPOLOGY_LINESTRIP: type = MTLPrimitiveTypeLineStrip; break;
            case D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST: type = MTLPrimitiveTypeTriangle; break;
            case D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP: type = MTLPrimitiveTypeTriangleStrip; break;
            default: return {};
        }
        if (!vertex) return {};
        const Program& v = *static_cast<Shader<ID3D11VertexShader>*>(vertex.Get())->p;
        const Program* p = pixel ? static_cast<Shader<ID3D11PixelShader>*>(pixel.Get())->p.get() : nullptr;
        prepareReads(vs, v.p, true);
        if (p) prepareReads(ps, p->p, true);
        if (!beginPass()) return {};
        if (!giveRaster()) return {};
        const id<MTLRenderPipelineState> made = pipeline(v, p);
        if (!made) return {};
        if (given.pipeline != made) {
            [pass setRenderPipelineState:made];
            given.pipeline = made;
        }
        if (const id<MTLDepthStencilState> s = depthStateNow(); given.depth != s) {
            [pass setDepthStencilState:s];
            given.depth = s;
        }
        if (given.mark != mark) {
            [pass setStencilReferenceValue:mark];
            given.mark = mark;
        }
        [pass setBlendColorRed:factor[0] green:factor[1] blue:factor[2] alpha:factor[3]];
        give(vs, v.p, 0);
        if (p) give(ps, p->p, 1);
        if (const auto* l = static_cast<Layout*>(layout.Get())) {
            UINT done = 0;
            for (const Layout::Part& q : l->parts) {
                if (done >> q.slot & 1) continue;
                done |= 1u << q.slot;
                static const SliceP none = [] {
                    SliceP z = pool().take(65536);
                    std::memset(z->data(), 0, 65536);
                    return z;
                }();
                const Vertices& w = vertices[q.slot];
                const SliceP& s = w.b ? static_cast<Buffer*>(w.b.Get())->now : none;
                hold(s);
                const UINT at = kVertexFrom - q.slot;
                const size_t offset = s->offset + (w.b ? w.offset : 0);
                auto& g = given.buffers[0][at];
                if (g.b == s->buffer && g.offset == offset) continue;
                [pass setVertexBuffer:s->buffer offset:offset atIndex:at];
                g = {s->buffer, offset};
            }
        }
        return type;
    }

    void draw(UINT n, UINT times, UINT from, UINT first) {
        if (!n || !times) return;
        @autoreleasepool {
            if (const auto type = prepare())
                [pass drawPrimitives:*type vertexStart:from vertexCount:n instanceCount:times baseInstance:first];
        }
    }

    void drawIndexed(UINT n, UINT times, UINT from, INT base, UINT first) {
        if (!n || !times || !indices) return;
        @autoreleasepool {
            const auto type = prepare();
            if (!type) return;
            const SliceP& s = static_cast<Buffer*>(indices.Get())->now;
            hold(s);
            const UINT bytes = indexFormat == DXGI_FORMAT_R32_UINT ? 4 : 2;
            [pass drawIndexedPrimitives:*type indexCount:n indexType:bytes == 4 ? MTLIndexTypeUInt32 : MTLIndexTypeUInt16 indexBuffer:s->buffer
                indexBufferOffset:s->offset + indexOffset + size_t(from) * bytes instanceCount:times baseVertex:base baseInstance:first];
        }
    }
};

namespace {
    // ---- the device

    class Adapter : public IDXGIAdapter {
    public:
        HRESULT GetParent(REFIID kind, void** to) override;
    };

    class Swap : public IDXGISwapChain1 {
    public:
        HWND window = nullptr;
        P<ID3D11Texture2D> back;
        id<MTLRenderPipelineState> copy = nil;

        HRESULT make(UINT w, UINT h);
        HRESULT GetBuffer(UINT, REFIID kind, void** to) override { return back ? back->QueryInterface(kind, to) : E_FAIL; }
        HRESULT ResizeBuffers(UINT, UINT w, UINT h, DXGI_FORMAT, UINT) override { return make(w, h); }
        HRESULT Present(UINT, UINT) override;
    };

    class Factory : public IDXGIFactory5 {
    public:
        HRESULT GetParent(REFIID, void** to) override {
            *to = nullptr;
            return E_NOINTERFACE;
        }
        HRESULT CreateSwapChainForHwnd(IUnknown*, HWND window, const DXGI_SWAP_CHAIN_DESC1* d, const DXGI_SWAP_CHAIN_FULLSCREEN_DESC*, IDXGIOutput*,
            IDXGISwapChain1** to) override {
            auto* s = new Swap;
            s->window = window;
            if (const HRESULT hr = s->make(d->Width, d->Height); FAILED(hr)) {
                s->Release();
                return hr;
            }
            *to = s;
            return S_OK;
        }
        HRESULT MakeWindowAssociation(HWND, UINT) override { return S_OK; }
        HRESULT CheckFeatureSupport(DXGI_FEATURE, void* to, UINT size) override {
            if (size != sizeof(BOOL)) return E_INVALIDARG;
            *static_cast<BOOL*>(to) = TRUE;
            return S_OK;
        }
    };

    HRESULT Adapter::GetParent(REFIID kind, void** to) {
        auto* f = new Factory;
        const HRESULT hr = f->QueryInterface(kind, to);
        f->Release();
        return hr;
    }

    class Device : public ID3D11Device, public IDXGIDevice1 {
    public:
        HRESULT GetParent(REFIID kind, void** to) override {
            P<IDXGIAdapter> a;
            GetAdapter(&a);
            return a->QueryInterface(kind, to);
        }
        HRESULT GetAdapter(IDXGIAdapter** to) override {
            *to = new Adapter;
            return S_OK;
        }
        HRESULT SetMaximumFrameLatency(UINT) override { return S_OK; }
    };

    Device* theDevice() {
        static Device* d = gpu() ? new Device : nullptr;
        return d;
    }
    ID3D11DeviceContext* theContext() {
        static ID3D11DeviceContext* c = new ID3D11DeviceContext;
        return c;
    }

    HRESULT Swap::make(UINT w, UINT h) {
        back.Reset();
        const CD3D11_TEXTURE2D_DESC d(DXGI_FORMAT_R8G8B8A8_UNORM, std::max(w, 1u), std::max(h, 1u), 1, 1, D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE);
        if (CAMetalLayer* l = macLayer(window)) {
            l.device = gpu();
            l.pixelFormat = MTLPixelFormatBGRA8Unorm;
            l.framebufferOnly = YES;
            l.drawableSize = CGSizeMake(d.Width, d.Height);
            l.displaySyncEnabled = NO;
            l.maximumDrawableCount = 3;
        }
        return theDevice()->CreateTexture2D(&d, nullptr, &back);
    }

    HRESULT Swap::Present(UINT, UINT) {
        auto& s = theContext()->state();
        auto& t = *static_cast<Texture*>(back.Get());
        s.settle(t);
        s.endPass();
        @autoreleasepool {
            CAMetalLayer* l = macIsSeen(window) ? macLayer(window) : nil;
            if (const id<CAMetalDrawable> d = l ? [l nextDrawable] : nil) {
                if (!copy) {
                    std::string why;
                    const id<MTLLibrary> lib = libraryOf("#include <metal_stdlib>\nusing namespace metal;\n"
                        "vertex float4 v(uint i [[vertex_id]]) { return float4(float2(i & 1, i >> 1) * 4 - 1, 0, 1); }\n"
                        "fragment float4 p(float4 at [[position]], texture2d<float> t [[texture(0)]]) {\n"
                        "    return float4(t.read(min(uint2(at.xy), uint2(t.get_width(), t.get_height()) - 1)).rgb, 1); }\n", why);
                    MTLRenderPipelineDescriptor* q = [MTLRenderPipelineDescriptor new];
                    q.vertexFunction = [lib newFunctionWithName:@"v"];
                    q.fragmentFunction = [lib newFunctionWithName:@"p"];
                    q.colorAttachments[0].pixelFormat = MTLPixelFormatBGRA8Unorm;
                    copy = [gpu() newRenderPipelineStateWithDescriptor:q error:nil];
                }
                MTLRenderPassDescriptor* q = [MTLRenderPassDescriptor new];
                q.colorAttachments[0].texture = d.texture;
                q.colorAttachments[0].loadAction = MTLLoadActionDontCare;
                q.colorAttachments[0].storeAction = MTLStoreActionStore;
                const id<MTLRenderCommandEncoder> e = [s.now().commands renderCommandEncoderWithDescriptor:q];
                [e setRenderPipelineState:copy];
                [e setFragmentTexture:t.image atIndex:0];
                [e drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
                [e endEncoding];
                [s.now().commands presentDrawable:d];
            }
            s.send(true);
        }
        return S_OK;
    }

    size_t rowsOf(const Format& f, UINT h) { return (h + f.side - 1) / f.side; }
    size_t rowBytes(const Format& f, UINT w) { return size_t((w + f.side - 1) / f.side) * f.bytes; }

    // A part of an image, written by the card in the order of everything else
    void write(ID3D11DeviceContext::State& s, Texture& t, UINT mip, UINT layer, const MTLRegion& r, const void* from, size_t pitch) {
        const size_t row = rowBytes(t.f, UINT(r.size.width)), rows = rowsOf(t.f, UINT(r.size.height)), to = (row + 255) & ~size_t(255);
        const SliceP m = pool().take(to * rows);
        for (size_t y = 0; y < rows; y++) std::memcpy(m->data() + y * to, static_cast<const char*>(from) + y * pitch, row);
        s.settle(t);
        s.hold(m);
        s.copies([&](id<MTLBlitCommandEncoder> e) {
            [e copyFromBuffer:m->buffer sourceOffset:m->offset sourceBytesPerRow:to sourceBytesPerImage:to * rows sourceSize:r.size toTexture:t.image
                destinationSlice:layer destinationLevel:mip destinationOrigin:r.origin];
        });
        t.version++;
    }
}

void ID3D11DeviceChild::GetDevice(ID3D11Device** d) const {
    *d = theDevice();
    (*d)->AddRef();
}

HRESULT D3D11CreateDevice(void*, D3D_DRIVER_TYPE, void*, UINT, const D3D_FEATURE_LEVEL*, UINT, UINT, ID3D11Device** device, D3D_FEATURE_LEVEL* level,
    ID3D11DeviceContext** context) {
    if (!theDevice()) return E_FAIL;
    *device = theDevice();
    (*device)->AddRef();
    if (level) *level = D3D_FEATURE_LEVEL_11_0;
    if (context) {
        *context = theContext();
        (*context)->AddRef();
    }
    return S_OK;
}

void ID3D11Device::GetImmediateContext(ID3D11DeviceContext** to) {
    *to = theContext();
    (*to)->AddRef();
}

HRESULT ID3D11Device::CreateBuffer(const D3D11_BUFFER_DESC* d, const D3D11_SUBRESOURCE_DATA* from, ID3D11Buffer** to) {
    if (!d || !d->ByteWidth || (d->Usage == D3D11_USAGE_IMMUTABLE && !from)) return E_INVALIDARG;
    auto* b = new Buffer;
    b->d = *d;
    b->now = pool().take(d->ByteWidth);
    if (!b->now) {
        b->Release();
        return E_OUTOFMEMORY;
    }
    if (from) std::memcpy(b->now->data(), from->pSysMem, d->ByteWidth);
    else std::memset(b->now->data(), 0, d->ByteWidth);
    *to = b;
    return S_OK;
}

HRESULT ID3D11Device::CreateTexture2D(const D3D11_TEXTURE2D_DESC* d, const D3D11_SUBRESOURCE_DATA* from, ID3D11Texture2D** to) {
    const Format f = d ? formatOf(d->Format) : Format{};
    if (!f.bytes || !d->Width || !d->Height || d->SampleDesc.Count > 1) {
        complain("an image of format " + std::to_string(d ? int(d->Format) : -1) + " was refused");
        return E_INVALIDARG;
    }
    const UINT most = UINT(std::bit_width(std::max(d->Width, d->Height)));
    P<Texture> t;
    t.Attach(new Texture);
    t->d = *d;
    t->d.MipLevels = d->MipLevels ? std::min(d->MipLevels, most) : most;
    t->d.ArraySize = std::max(d->ArraySize, 1u);
    t->f = f;
    if (d->Usage == D3D11_USAGE_STAGING) {
        t->row = UINT((rowBytes(f, d->Width) + 255) & ~size_t(255));
        t->read = pool().take(size_t(t->row) * rowsOf(f, d->Height));
        if (!t->read) return E_OUTOFMEMORY;
        *to = t.Detach();
        return S_OK;
    }
    @autoreleasepool {
        const bool isDrawn = d->BindFlags & (D3D11_BIND_RENDER_TARGET | D3D11_BIND_DEPTH_STENCIL), isCube = d->MiscFlags & D3D11_RESOURCE_MISC_TEXTURECUBE;
        MTLTextureDescriptor* q = [MTLTextureDescriptor new];
        q.pixelFormat = f.pixel;
        q.width = d->Width;
        q.height = d->Height;
        q.mipmapLevelCount = t->d.MipLevels;
        q.textureType = isCube ? MTLTextureTypeCube : t->d.ArraySize > 1 ? MTLTextureType2DArray : MTLTextureType2D;
        q.arrayLength = isCube ? 1 : t->d.ArraySize;
        q.storageMode = isDrawn || hasDepth(f.pixel) ? MTLStorageModePrivate : MTLStorageModeShared;
        q.usage = MTLTextureUsageShaderRead | (isDrawn ? MTLTextureUsageRenderTarget : 0);
        if (hasStencil(f.pixel) || d->Format == DXGI_FORMAT_R8G8B8A8_TYPELESS || d->Format == DXGI_FORMAT_B8G8R8A8_TYPELESS) q.usage |= MTLTextureUsagePixelFormatView;
        t->image = [gpu() newTextureWithDescriptor:q];
        if (!t->image) return E_OUTOFMEMORY;
        if (from) {
            // what the card draws on has memory of its own, and is filled by it
            const id<MTLCommandBuffer> c = isDrawn ? [queue() commandBuffer] : nil;
            const id<MTLBlitCommandEncoder> e = [c blitCommandEncoder];
            for (UINT layer = 0; layer < t->d.ArraySize; layer++)
                for (UINT mip = 0; mip < t->d.MipLevels; mip++) {
                    const D3D11_SUBRESOURCE_DATA& s = from[layer * t->d.MipLevels + mip];
                    const UINT w = std::max(1u, d->Width >> mip), h = std::max(1u, d->Height >> mip);
                    if (!e) {
                        [t->image replaceRegion:MTLRegionMake2D(0, 0, w, h) mipmapLevel:mip slice:layer withBytes:s.pSysMem bytesPerRow:s.SysMemPitch bytesPerImage:0];
                        continue;
                    }
                    const size_t row = rowBytes(f, w), rows = rowsOf(f, h);
                    const id<MTLBuffer> m = [gpu() newBufferWithLength:row * rows options:MTLResourceStorageModeShared];
                    for (size_t y = 0; y < rows; y++)
                        std::memcpy(static_cast<char*>(m.contents) + y * row, static_cast<const char*>(s.pSysMem) + y * s.SysMemPitch, row);
                    [e copyFromBuffer:m sourceOffset:0 sourceBytesPerRow:row sourceBytesPerImage:row * rows sourceSize:MTLSizeMake(w, h, 1) toTexture:t->image
                        destinationSlice:layer destinationLevel:mip destinationOrigin:MTLOriginMake(0, 0, 0)];
                }
            [e endEncoding];
            [c commit];
        }
    }
    *to = t.Detach();
    return S_OK;
}

HRESULT ID3D11Device::CreateShaderResourceView(ID3D11Resource* r, const D3D11_SHADER_RESOURCE_VIEW_DESC* d, ID3D11ShaderResourceView** to) {
    P<Reads> v;
    v.Attach(new Reads);
    v->what = P<ID3D11Resource>(r);
    v->buffer = dynamic_cast<Buffer*>(r);
    v->texture = dynamic_cast<Texture*>(r);
    if (v->buffer) {
        const D3D11_BUFFER_DESC& b = v->buffer->d;
        if (d) v->d = *d;
        else {
            if (!b.StructureByteStride) return E_INVALIDARG;
            v->d.ViewDimension = D3D11_SRV_DIMENSION_BUFFER;
            v->d.Buffer = {0, b.ByteWidth / b.StructureByteStride};
        }
    } else if (v->texture && v->texture->image) {
        const Texture& t = *v->texture;
        v->isCube = d && d->ViewDimension != D3D11_SRV_DIMENSION_UNKNOWN ? d->ViewDimension == D3D11_SRV_DIMENSION_TEXTURECUBE : t.d.MiscFlags & D3D11_RESOURCE_MISC_TEXTURECUBE;
        v->isLayers = d && d->ViewDimension != D3D11_SRV_DIMENSION_UNKNOWN ? d->ViewDimension == D3D11_SRV_DIMENSION_TEXTURE2DARRAY : !v->isCube && t.d.ArraySize > 1;
        v->d.Format = d && d->Format ? d->Format : t.d.Format;
        v->d.ViewDimension = v->isCube ? D3D11_SRV_DIMENSION_TEXTURECUBE : v->isLayers ? D3D11_SRV_DIMENSION_TEXTURE2DARRAY : D3D11_SRV_DIMENSION_TEXTURE2D;
        const UINT from = d && d->ViewDimension != D3D11_SRV_DIMENSION_TEXTURE2DMS ? d->Texture2D.MostDetailedMip : 0;
        if (from >= t.d.MipLevels) return E_INVALIDARG;
        v->d.Texture2D = {from, std::min(d ? d->Texture2D.MipLevels : ~0u, t.d.MipLevels - from)};
        v->isMark = v->d.Format == DXGI_FORMAT_X32_TYPELESS_G8X24_UINT;
        const MTLPixelFormat f = formatOf(v->d.Format).pixel;
        const MTLTextureType type = v->isCube ? MTLTextureTypeCube : v->isLayers ? MTLTextureType2DArray : MTLTextureType2D;
        // the depth is read through the image itself, whatever the name of the format of the view
        const bool isDepth = hasDepth(t.f.pixel) && !v->isMark;
        if (isDepth) v->d.Format = d && d->Format ? d->Format : t.d.Format;
        v->isWhole = (isDepth || f == t.f.pixel) && type == t.image.textureType && !from && v->d.Texture2D.MipLevels == t.d.MipLevels;
        @autoreleasepool { v->image = v->of(t.image); }
        if (!v->image) {
            complain("a view of format " + std::to_string(int(v->d.Format)) + " was refused");
            return E_FAIL;
        }
    } else return E_INVALIDARG;
    *to = v.Detach();
    return S_OK;
}

HRESULT ID3D11Device::CreateRenderTargetView(ID3D11Resource* r, const D3D11_RENDER_TARGET_VIEW_DESC* d, ID3D11RenderTargetView** to) {
    auto* t = dynamic_cast<Texture*>(r);
    if (!t || !t->image) return E_INVALIDARG;
    P<Target> v;
    v.Attach(new Target);
    v->what = P<ID3D11Resource>(r);
    v->texture = t;
    v->mip = d ? d->Texture2DArray.MipSlice : 0;
    v->layer = d && d->ViewDimension == D3D11_RTV_DIMENSION_TEXTURE2DARRAY ? d->Texture2DArray.FirstArraySlice : 0;
    const MTLPixelFormat f = d && d->Format ? formatOf(d->Format).pixel : t->f.pixel;
    v->image = f == t->f.pixel ? t->image : [t->image newTextureViewWithPixelFormat:f];
    if (!v->image) return E_INVALIDARG;
    *to = v.Detach();
    return S_OK;
}

HRESULT ID3D11Device::CreateDepthStencilView(ID3D11Resource* r, const D3D11_DEPTH_STENCIL_VIEW_DESC* d, ID3D11DepthStencilView** to) {
    auto* t = dynamic_cast<Texture*>(r);
    if (!t || !t->image || !hasDepth(t->f.pixel)) return E_INVALIDARG;
    auto* v = new DepthTarget;
    v->what = P<ID3D11Resource>(r);
    v->texture = t;
    v->mip = d ? d->Texture2D.MipSlice : 0;
    v->onlyReads = d && d->Flags & D3D11_DSV_READ_ONLY_DEPTH;
    *to = v;
    return S_OK;
}

HRESULT ID3D11Device::CreateUnorderedAccessView(ID3D11Resource* r, const D3D11_UNORDERED_ACCESS_VIEW_DESC*, ID3D11UnorderedAccessView** to) {
    auto* b = dynamic_cast<Buffer*>(r);
    if (!b) return E_INVALIDARG;
    auto* v = new Writes;
    v->what = P<ID3D11Resource>(r);
    v->buffer = b;
    *to = v;
    return S_OK;
}

template <class T> static HRESULT makeShader(const void* code, SIZE_T size, shaders::Stage stage, T** to) {
    const ProgramP p = programOf(code, size);
    if (!p || p->p.stage != stage) return E_INVALIDARG;
    auto* s = new Shader<T>;
    s->p = p;
    *to = s;
    return S_OK;
}
HRESULT ID3D11Device::CreateVertexShader(const void* c, SIZE_T n, ID3D11ClassLinkage*, ID3D11VertexShader** to) { return makeShader(c, n, shaders::Stage::Vertex, to); }
HRESULT ID3D11Device::CreatePixelShader(const void* c, SIZE_T n, ID3D11ClassLinkage*, ID3D11PixelShader** to) { return makeShader(c, n, shaders::Stage::Pixel, to); }
HRESULT ID3D11Device::CreateComputeShader(const void* c, SIZE_T n, ID3D11ClassLinkage*, ID3D11ComputeShader** to) { return makeShader(c, n, shaders::Stage::Compute, to); }

HRESULT ID3D11Device::CreateInputLayout(const D3D11_INPUT_ELEMENT_DESC* d, UINT n, const void* code, SIZE_T size, ID3D11InputLayout** to) {
    std::vector<shaders::Input> in;
    if (!shaders::inputs(code, size, in)) return E_INVALIDARG;
    P<Layout> l;
    l.Attach(new Layout);
    std::map<UINT, UINT> ends;  // of each slot, for those that come right after the previous one
    std::vector<UINT> offsets(n);
    for (UINT k = 0; k < n; k++) {
        const VertexFormat f = vertexFormatOf(d[k].Format);
        if (!f.bytes || d[k].InputSlot >= kVertices) {
            complain("vertices of format " + std::to_string(int(d[k].Format)) + " were refused");
            return E_INVALIDARG;
        }
        offsets[k] = d[k].AlignedByteOffset == D3D11_APPEND_ALIGNED_ELEMENT ? ends[d[k].InputSlot] : d[k].AlignedByteOffset;
        ends[d[k].InputSlot] = offsets[k] + f.bytes;
    }
    std::string content = "layout ";
    for (const shaders::Input& i : in) {
        if (i.system) continue;
        const auto same = [&](const D3D11_INPUT_ELEMENT_DESC& e) { return e.SemanticIndex == i.index && !strcasecmp(e.SemanticName, i.name.c_str()); };
        const auto* e = std::find_if(d, d + n, same);
        if (e == d + n) {
            complain("the vertices do not have the " + i.name + std::to_string(i.index) + " that the program reads");
            return E_INVALIDARG;
        }
        const size_t k = size_t(e - d);
        const Layout::Part p{i.reg, e->InputSlot, offsets[k], vertexFormatOf(e->Format), e->InputSlotClass == D3D11_INPUT_PER_INSTANCE_DATA, e->InstanceDataStepRate};
        l->parts.push_back(p);
        content += textOf(p.at, p.slot, p.offset, UINT(p.f.f), UINT(p.perInstance), p.rate);
    }
    l->number = numberOf(content);
    *to = l.Detach();
    return S_OK;
}

HRESULT ID3D11Device::CreateBlendState(const D3D11_BLEND_DESC* d, ID3D11BlendState** to) {
    auto* b = new Blend;
    b->d = *d;
    std::string content = "blend " + textOf(d->IndependentBlendEnable);
    for (const auto& t : d->RenderTarget)
        content += textOf(t.BlendEnable, int(t.SrcBlend), int(t.DestBlend), int(t.BlendOp), int(t.SrcBlendAlpha), int(t.DestBlendAlpha), int(t.BlendOpAlpha), int(t.RenderTargetWriteMask));
    b->number = numberOf(content);
    *to = b;
    return S_OK;
}

HRESULT ID3D11Device::CreateDepthStencilState(const D3D11_DEPTH_STENCIL_DESC* d, ID3D11DepthStencilState** to) {
    auto* s = new DepthState;
    s->d = *d;
    *to = s;
    return S_OK;
}

HRESULT ID3D11Device::CreateRasterizerState(const D3D11_RASTERIZER_DESC* d, ID3D11RasterizerState** to) {
    auto* s = new Raster;
    s->d = *d;
    *to = s;
    return S_OK;
}

HRESULT ID3D11Device::CreateSamplerState(const D3D11_SAMPLER_DESC* d, ID3D11SamplerState** to) {
    MTLSamplerDescriptor* q = [MTLSamplerDescriptor new];
    const UINT f = d->Filter;
    const bool isAnisotropic = (f & 0x7f) == D3D11_FILTER_ANISOTROPIC;
    q.minFilter = f & 0x10 ? MTLSamplerMinMagFilterLinear : MTLSamplerMinMagFilterNearest;
    q.magFilter = f & 0x04 ? MTLSamplerMinMagFilterLinear : MTLSamplerMinMagFilterNearest;
    q.mipFilter = f & 0x01 ? MTLSamplerMipFilterLinear : MTLSamplerMipFilterNearest;
    if (isAnisotropic) q.maxAnisotropy = std::clamp<NSUInteger>(d->MaxAnisotropy, 1, 16);
    const auto address = [](D3D11_TEXTURE_ADDRESS_MODE m) {
        return m == D3D11_TEXTURE_ADDRESS_WRAP ? MTLSamplerAddressModeRepeat : m == D3D11_TEXTURE_ADDRESS_MIRROR ? MTLSamplerAddressModeMirrorRepeat
            : m == D3D11_TEXTURE_ADDRESS_BORDER ? MTLSamplerAddressModeClampToBorderColor : MTLSamplerAddressModeClampToEdge;
    };
    q.sAddressMode = address(d->AddressU);
    q.tAddressMode = address(d->AddressV);
    q.rAddressMode = address(d->AddressW);
    q.borderColor = d->BorderColor[3] < .5f ? MTLSamplerBorderColorTransparentBlack : d->BorderColor[0] < .5f ? MTLSamplerBorderColorOpaqueBlack : MTLSamplerBorderColorOpaqueWhite;
    q.lodMinClamp = std::clamp(d->MinLOD, 0.f, 1000.f);
    q.lodMaxClamp = std::clamp(d->MaxLOD, 0.f, 1000.f);
    if (f & 0x80) q.compareFunction = compareOf(d->ComparisonFunc);
    auto* s = new Sampler;
    s->s = [gpu() newSamplerStateWithDescriptor:q];
    *to = s;
    return S_OK;
}

HRESULT ID3D11Device::CreateQuery(const D3D11_QUERY_DESC* d, ID3D11Query** to) {
    auto* q = new Query;
    q->d = *d;
    *to = q;
    return S_OK;
}

// ---- the context, one call at a time

ID3D11DeviceContext::ID3D11DeviceContext() : s_(std::make_unique<State>()) {}
ID3D11DeviceContext::~ID3D11DeviceContext() = default;

HRESULT ID3D11DeviceContext::Map(ID3D11Resource* r, UINT, D3D11_MAP kind, UINT, D3D11_MAPPED_SUBRESOURCE* to) {
    if (auto* b = dynamic_cast<Buffer*>(r)) {
        if (kind == D3D11_MAP_WRITE_DISCARD) {
            SliceP fresh = pool().take(b->d.ByteWidth);
            if (!fresh) return E_OUTOFMEMORY;
            b->now = std::move(fresh);
        } else if (kind != D3D11_MAP_WRITE_NO_OVERWRITE) s_->waitFor(b->written);
        *to = {b->now->data(), b->d.ByteWidth, b->d.ByteWidth};
        return S_OK;
    }
    auto* t = dynamic_cast<Texture*>(r);
    if (!t || !t->read) return E_INVALIDARG;
    s_->waitFor(t->written);
    *to = {t->read->data(), t->row, UINT(t->row * rowsOf(t->f, t->d.Height))};
    return S_OK;
}
void ID3D11DeviceContext::Unmap(ID3D11Resource*, UINT) {}

void ID3D11DeviceContext::UpdateSubresource(ID3D11Resource* r, UINT sub, const D3D11_BOX* box, const void* from, UINT row, UINT) {
    if (auto* b = dynamic_cast<Buffer*>(r)) {
        const UINT at = box ? std::min(box->left, b->d.ByteWidth) : 0, end = box ? std::min(box->right, b->d.ByteWidth) : b->d.ByteWidth;
        if (end <= at) return;
        // what was already drawn goes on seeing what it had. Held once: by the buffer, so the card has nothing to do with it.
        if (b->now.use_count() > 1) {
            SliceP fresh = pool().take(b->d.ByteWidth);
            if (!fresh) return;
            if (end - at < b->d.ByteWidth) std::memcpy(fresh->data(), b->now->data(), b->d.ByteWidth);
            b->now = std::move(fresh);
        }
        std::memcpy(b->now->data() + at, from, end - at);
        return;
    }
    auto* t = dynamic_cast<Texture*>(r);
    if (!t || !t->image) return;
    const UINT mip = sub % t->d.MipLevels, layer = sub / t->d.MipLevels;
    const UINT w = std::max(1u, t->d.Width >> mip), h = std::max(1u, t->d.Height >> mip);
    const MTLRegion all = box ? MTLRegionMake2D(box->left, box->top, box->right - box->left, box->bottom - box->top) : MTLRegionMake2D(0, 0, w, h);
    if (all.size.width && all.size.height) write(*s_, *t, mip, layer, all, from, row);
}

void ID3D11DeviceContext::CopyResource(ID3D11Resource* to, ID3D11Resource* from) {
    if (to == from) return;
    if (auto *a = dynamic_cast<Buffer*>(to), *b = dynamic_cast<Buffer*>(from); a && b) {
        s_->hold(a->now);
        s_->hold(b->now);
        s_->copies([&](id<MTLBlitCommandEncoder> e) {
            [e copyFromBuffer:b->now->buffer sourceOffset:b->now->offset toBuffer:a->now->buffer destinationOffset:a->now->offset
                size:(std::min(a->d.ByteWidth, b->d.ByteWidth) + 3) & ~3u];
        });
        a->written = s_->batch;
        return;
    }
    auto *a = dynamic_cast<Texture*>(to), *b = dynamic_cast<Texture*>(from);
    if (!a || !b || !b->image) return;
    s_->settle(*b);
    a->clear = {};
    if (a->read) {
        s_->hold(a->read);
        s_->copies([&](id<MTLBlitCommandEncoder> e) {
            [e copyFromTexture:b->image sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0, 0, 0) sourceSize:MTLSizeMake(a->d.Width, a->d.Height, 1)
                toBuffer:a->read->buffer destinationOffset:a->read->offset destinationBytesPerRow:a->row destinationBytesPerImage:a->row * rowsOf(a->f, a->d.Height)];
        });
        a->written = s_->batch;
        return;
    }
    s_->copies([&](id<MTLBlitCommandEncoder> e) { [e copyFromTexture:b->image toTexture:a->image]; });
    a->version++;
}

void ID3D11DeviceContext::GenerateMips(ID3D11ShaderResourceView* v) {
    Texture* t = v ? static_cast<Reads*>(v)->texture : nullptr;
    if (!t || t->d.MipLevels < 2) return;
    s_->settle(*t);
    s_->copies([&](id<MTLBlitCommandEncoder> e) { [e generateMipmapsForTexture:t->image]; });
}

void ID3D11DeviceContext::ClearRenderTargetView(ID3D11RenderTargetView* v, const FLOAT color[4]) {
    if (!v) return;
    const auto& r = *static_cast<Target*>(v);
    Texture& t = *r.texture;
    s_->endPass();
    if (t.clear && (t.clear.mip != r.mip || t.clear.layer != r.layer)) s_->settle(t);
    t.clear = {.color = true, .c = {color[0], color[1], color[2], color[3]}, .mip = r.mip, .layer = r.layer};
}

void ID3D11DeviceContext::ClearDepthStencilView(ID3D11DepthStencilView* v, UINT flags, FLOAT depth, UINT8 stencil) {
    if (!v) return;
    const auto& z = *static_cast<DepthTarget*>(v);
    Texture& t = *z.texture;
    s_->endPass();
    if (t.clear && t.clear.mip != z.mip) s_->settle(t);
    t.clear.mip = z.mip;
    if (flags & D3D11_CLEAR_DEPTH) {
        t.clear.depth = true;
        t.clear.z = depth;
    }
    if (flags & D3D11_CLEAR_STENCIL && hasStencil(t.f.pixel)) {
        t.clear.stencil = true;
        t.clear.mark = stencil;
    }
}

void ID3D11DeviceContext::ClearState() {
    State& s = *s_;
    s.endPass();
    s.vs = s.ps = s.cs = {};
    s.vertex.Reset();
    s.pixel.Reset();
    s.compute.Reset();
    s.writes = {};
    s.layout.Reset();
    s.vertices = {};
    s.indices.Reset();
    s.raster.Reset();
    s.views.clear();
    s.cuts.clear();
    s.targets = {};
    s.depth.Reset();
    s.blend.Reset();
    s.depthState.Reset();
}
void ID3D11DeviceContext::Flush() { s_->send(); }

void ID3D11DeviceContext::Draw(UINT n, UINT from) { s_->draw(n, 1, from, 0); }
void ID3D11DeviceContext::DrawInstanced(UINT n, UINT times, UINT from, UINT first) { s_->draw(n, times, from, first); }
void ID3D11DeviceContext::DrawIndexed(UINT n, UINT from, INT base) { s_->drawIndexed(n, 1, from, base, 0); }
void ID3D11DeviceContext::DrawIndexedInstanced(UINT n, UINT times, UINT from, INT base, UINT first) { s_->drawIndexed(n, times, from, base, first); }

void ID3D11DeviceContext::Dispatch(UINT x, UINT y, UINT z) {
    State& s = *s_;
    if (!s.compute) return;
    const Program& p = *static_cast<Shader<ID3D11ComputeShader>*>(s.compute.Get())->p;
    @autoreleasepool {
        s.endPass();
        s.prepareReads(s.cs, p.p, false);
        const id<MTLComputeCommandEncoder> e = [s.now().commands computeCommandEncoder];
        [e setComputePipelineState:p.compute];
        for (const shaders::Slot& q : p.p.slots) {
            switch (q.kind) {
                case shaders::Slot::Constants: {
                    const auto c = s.constantsFor(s.cs, q);
                    [e setBuffer:c.b offset:c.offset atIndex:q.at];
                    break;
                }
                case shaders::Slot::Texture:
                case shaders::Slot::Buffer: [e setTexture:s.textureFor(s.cs, q, false) atIndex:q.at]; break;
                case shaders::Slot::Sampler: [e setSamplerState:s.samplerFor(s.cs, q) atIndex:q.at]; break;
                case shaders::Slot::WrittenBuffer: {
                    const auto* w = q.reg < kWritten ? static_cast<Writes*>(s.writes[q.reg].Get()) : nullptr;
                    if (!w) break;
                    s.hold(w->buffer->now);
                    [e setTexture:listOf(w->buffer->now, MTLPixelFormatR32Uint, 4, 0, w->buffer->d.ByteWidth / 4, true) atIndex:q.at];
                    w->buffer->written = s.batch;
                    break;
                }
                case shaders::Slot::WrittenTexture: complain("a program writes on an image, which is not done here"); break;
            }
        }
        [e dispatchThreadgroups:MTLSizeMake(x, y, z) threadsPerThreadgroup:MTLSizeMake(p.p.group[0], p.p.group[1], p.p.group[2])];
        [e endEncoding];
    }
}

void ID3D11DeviceContext::IASetInputLayout(ID3D11InputLayout* l) { s_->layout = P<ID3D11InputLayout>(l); }
void ID3D11DeviceContext::IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY t) { s_->topology = t; }
void ID3D11DeviceContext::IASetVertexBuffers(UINT from, UINT n, ID3D11Buffer* const* b, const UINT* strides, const UINT* offsets) {
    for (UINT k = 0; k < n && from + k < kVertices; k++) s_->vertices[from + k] = {P<ID3D11Buffer>(b[k]), strides[k], offsets[k]};
}
void ID3D11DeviceContext::IASetIndexBuffer(ID3D11Buffer* b, DXGI_FORMAT f, UINT offset) {
    s_->indices = P<ID3D11Buffer>(b);
    s_->indexFormat = f;
    s_->indexOffset = offset;
}
void ID3D11DeviceContext::VSSetShader(ID3D11VertexShader* s, ID3D11ClassInstance* const*, UINT) { s_->vertex = P<ID3D11VertexShader>(s); }
void ID3D11DeviceContext::PSSetShader(ID3D11PixelShader* s, ID3D11ClassInstance* const*, UINT) { s_->pixel = P<ID3D11PixelShader>(s); }
void ID3D11DeviceContext::CSSetShader(ID3D11ComputeShader* s, ID3D11ClassInstance* const*, UINT) { s_->compute = P<ID3D11ComputeShader>(s); }

template <class T, size_t N> static void put(std::array<P<T>, N>& all, UINT from, UINT n, T* const* v) {
    for (UINT k = 0; k < n && from + k < N; k++)
        if (T* fresh = v ? v[k] : nullptr; all[from + k].Get() != fresh) all[from + k] = P<T>(fresh);
}
void ID3D11DeviceContext::VSSetConstantBuffers(UINT from, UINT n, ID3D11Buffer* const* b) { put(s_->vs.constants, from, n, b); }
void ID3D11DeviceContext::PSSetConstantBuffers(UINT from, UINT n, ID3D11Buffer* const* b) { put(s_->ps.constants, from, n, b); }
void ID3D11DeviceContext::CSSetConstantBuffers(UINT from, UINT n, ID3D11Buffer* const* b) { put(s_->cs.constants, from, n, b); }
void ID3D11DeviceContext::VSSetShaderResources(UINT from, UINT n, ID3D11ShaderResourceView* const* v) { put(s_->vs.reads, from, n, v); }
void ID3D11DeviceContext::PSSetShaderResources(UINT from, UINT n, ID3D11ShaderResourceView* const* v) { put(s_->ps.reads, from, n, v); }
void ID3D11DeviceContext::CSSetShaderResources(UINT from, UINT n, ID3D11ShaderResourceView* const* v) { put(s_->cs.reads, from, n, v); }
void ID3D11DeviceContext::VSSetSamplers(UINT from, UINT n, ID3D11SamplerState* const* s) { put(s_->vs.samplers, from, n, s); }
void ID3D11DeviceContext::PSSetSamplers(UINT from, UINT n, ID3D11SamplerState* const* s) { put(s_->ps.samplers, from, n, s); }
void ID3D11DeviceContext::CSSetSamplers(UINT from, UINT n, ID3D11SamplerState* const* s) { put(s_->cs.samplers, from, n, s); }
void ID3D11DeviceContext::CSSetUnorderedAccessViews(UINT from, UINT n, ID3D11UnorderedAccessView* const* v, const UINT*) { put(s_->writes, from, n, v); }

void ID3D11DeviceContext::RSSetState(ID3D11RasterizerState* s) {
    if (s_->raster.Get() == s) return;
    s_->raster = P<ID3D11RasterizerState>(s);
    s_->given.raster = nullptr;
}
void ID3D11DeviceContext::RSSetViewports(UINT n, const D3D11_VIEWPORT* v) {
    s_->views.assign(v, v + n);
    s_->given.views = false;
}
void ID3D11DeviceContext::RSSetScissorRects(UINT n, const RECT* r) {
    s_->cuts.assign(r, r + n);
    s_->given.views = false;
}
void ID3D11DeviceContext::OMSetRenderTargets(UINT n, ID3D11RenderTargetView* const* v, ID3D11DepthStencilView* z) {
    for (UINT k = 0; k < kTargets; k++) s_->targets[k] = P<ID3D11RenderTargetView>(k < n && v ? v[k] : nullptr);
    s_->depth = P<ID3D11DepthStencilView>(z);
}
void ID3D11DeviceContext::OMSetBlendState(ID3D11BlendState* s, const FLOAT factor[4], UINT mask) {
    s_->blend = P<ID3D11BlendState>(s);
    for (int k = 0; k < 4; k++) s_->factor[k] = factor ? factor[k] : 1;
    s_->mask = mask;
}
void ID3D11DeviceContext::OMSetDepthStencilState(ID3D11DepthStencilState* s, UINT mark) {
    s_->depthState = P<ID3D11DepthStencilState>(s);
    s_->mark = mark;
}

void ID3D11DeviceContext::OMGetRenderTargets(UINT n, ID3D11RenderTargetView** v, ID3D11DepthStencilView** z) {
    for (UINT k = 0; v && k < n; k++) s_->targets[k].CopyTo(&v[k]);
    if (z) s_->depth.CopyTo(z);
}
void ID3D11DeviceContext::OMGetBlendState(ID3D11BlendState** s, FLOAT factor[4], UINT* mask) {
    s_->blend.CopyTo(s);
    std::copy_n(s_->factor, 4, factor);
    *mask = s_->mask;
}
void ID3D11DeviceContext::OMGetDepthStencilState(ID3D11DepthStencilState** s, UINT* mark) {
    s_->depthState.CopyTo(s);
    *mark = s_->mark;
}
void ID3D11DeviceContext::RSGetScissorRects(UINT* n, RECT* r) {
    *n = std::min(*n, UINT(s_->cuts.size()));
    if (r) std::copy_n(s_->cuts.begin(), *n, r);
}
void ID3D11DeviceContext::RSGetViewports(UINT* n, D3D11_VIEWPORT* v) {
    *n = std::min(*n, UINT(s_->views.size()));
    if (v) std::copy_n(s_->views.begin(), *n, v);
}
void ID3D11DeviceContext::RSGetState(ID3D11RasterizerState** s) { s_->raster.CopyTo(s); }
void ID3D11DeviceContext::PSGetShaderResources(UINT from, UINT n, ID3D11ShaderResourceView** v) { for (UINT k = 0; k < n; k++) s_->ps.reads[from + k].CopyTo(&v[k]); }
void ID3D11DeviceContext::PSGetSamplers(UINT from, UINT n, ID3D11SamplerState** s) { for (UINT k = 0; k < n; k++) s_->ps.samplers[from + k].CopyTo(&s[k]); }
void ID3D11DeviceContext::PSGetShader(ID3D11PixelShader** s, ID3D11ClassInstance**, UINT* n) { s_->pixel.CopyTo(s), *n = 0; }
void ID3D11DeviceContext::VSGetShader(ID3D11VertexShader** s, ID3D11ClassInstance**, UINT* n) { s_->vertex.CopyTo(s), *n = 0; }
void ID3D11DeviceContext::VSGetConstantBuffers(UINT from, UINT n, ID3D11Buffer** b) { for (UINT k = 0; k < n; k++) s_->vs.constants[from + k].CopyTo(&b[k]); }
void ID3D11DeviceContext::IAGetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY* t) { *t = s_->topology; }
void ID3D11DeviceContext::IAGetIndexBuffer(ID3D11Buffer** b, DXGI_FORMAT* f, UINT* offset) {
    s_->indices.CopyTo(b);
    *f = s_->indexFormat;
    *offset = s_->indexOffset;
}
void ID3D11DeviceContext::IAGetVertexBuffers(UINT from, UINT n, ID3D11Buffer** b, UINT* strides, UINT* offsets) {
    for (UINT k = 0; k < n; k++) {
        const State::Vertices& v = s_->vertices[from + k];
        v.b.CopyTo(&b[k]);
        strides[k] = v.stride;
        offsets[k] = v.offset;
    }
}
void ID3D11DeviceContext::IAGetInputLayout(ID3D11InputLayout** l) { s_->layout.CopyTo(l); }

// The time of the card is the one of the whole batch: the first mark of a frame is its start, and the other one its end
void ID3D11DeviceContext::Begin(ID3D11Asynchronous*) { s_->stamps = 0; }
void ID3D11DeviceContext::End(ID3D11Asynchronous* a) {
    auto& q = *static_cast<Query*>(a);
    s_->now();
    q.batch = s_->batch;
    if (q.d.Query == D3D11_QUERY_TIMESTAMP) q.isStart = !s_->stamps++;
}
HRESULT ID3D11DeviceContext::GetData(ID3D11Asynchronous* a, void* to, UINT, UINT flags) {
    const auto& q = *static_cast<Query*>(a);
    if (!q.batch) return E_INVALIDARG;
    if (q.batch == s_->batch && !(flags & D3D11_ASYNC_GETDATA_DONOTFLUSH)) s_->send();
    if (!q.batch->done) return S_FALSE;
    if (q.d.Query == D3D11_QUERY_TIMESTAMP_DISJOINT) *static_cast<D3D11_QUERY_DATA_TIMESTAMP_DISJOINT*>(to) = {1000000000, FALSE};
    else if (q.d.Query == D3D11_QUERY_TIMESTAMP) *static_cast<UINT64*>(to) = UINT64((q.isStart ? q.batch->start : q.batch->end) * 1e9);
    else *static_cast<BOOL*>(to) = TRUE;
    return S_OK;
}
