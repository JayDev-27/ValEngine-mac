// The Direct3D of the Mac build against what the rules of Direct3D say: each check draws in a small image and reads it back.
#include <d3d11.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <cmath>
#include <cstdio>
#include <functional>
#include <string>
#include <vector>

template <class T> using P = Microsoft::WRL::ComPtr<T>;
static int failures = 0;
static void check(bool ok, const std::string& what) {
    std::printf("%s %s\n", ok ? "ok  " : "FAIL", what.c_str());
    failures += !ok;
}

static P<ID3D11Device> d;
static P<ID3D11DeviceContext> x;
constexpr UINT N = 16;

static P<ID3DBlob> compile(const std::string& s, const char* entry, const char* profile) {
    P<ID3DBlob> b, e;
    if (FAILED(D3DCompile(s.data(), s.size(), nullptr, nullptr, nullptr, entry, profile, 0, 0, &b, &e)))
        std::printf("FAIL shader %s: %s\n", entry, e ? static_cast<char*>(e->GetBufferPointer()) : "?"), failures++;
    return b;
}
static P<ID3D11VertexShader> vertexOf(const std::string& s, const char* entry = "vs") {
    P<ID3D11VertexShader> r;
    if (const auto b = compile(s, entry, "vs_5_0")) d->CreateVertexShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &r);
    return r;
}
static P<ID3D11PixelShader> pixelOf(const std::string& s, const char* entry = "ps") {
    P<ID3D11PixelShader> r;
    if (const auto b = compile(s, entry, "ps_5_0")) d->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), nullptr, &r);
    return r;
}
static P<ID3D11Buffer> bufferOf(const void* from, UINT size, UINT bind, UINT misc = 0, UINT stride = 0) {
    const CD3D11_BUFFER_DESC b(size, bind, D3D11_USAGE_DEFAULT, 0, misc, stride);
    const D3D11_SUBRESOURCE_DATA s{from, 0, 0};
    P<ID3D11Buffer> r;
    d->CreateBuffer(&b, from ? &s : nullptr, &r);
    return r;
}

struct Image {
    P<ID3D11Texture2D> t;
    P<ID3D11RenderTargetView> target;
    P<ID3D11ShaderResourceView> reads;
    explicit Image(DXGI_FORMAT f = DXGI_FORMAT_R32G32B32A32_FLOAT, UINT w = N, UINT h = N, UINT mips = 1, UINT misc = 0) {
        const CD3D11_TEXTURE2D_DESC q(f, w, h, misc & D3D11_RESOURCE_MISC_TEXTURECUBE ? 6 : 1, mips, D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE,
            D3D11_USAGE_DEFAULT, 0, 1, 0, misc);
        d->CreateTexture2D(&q, nullptr, &t);
        d->CreateRenderTargetView(t.Get(), nullptr, &target);
        d->CreateShaderResourceView(t.Get(), nullptr, &reads);
    }
    std::vector<float> read() const {  // only of four floats
        D3D11_TEXTURE2D_DESC q;
        t->GetDesc(&q);
        const UINT w = q.Width, h = q.Height;
        q.Usage = D3D11_USAGE_STAGING;
        q.BindFlags = q.MiscFlags = 0;
        q.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
        P<ID3D11Texture2D> to;
        d->CreateTexture2D(&q, nullptr, &to);
        x->CopyResource(to.Get(), t.Get());
        D3D11_MAPPED_SUBRESOURCE m{};
        x->Map(to.Get(), 0, D3D11_MAP_READ, 0, &m);
        std::vector<float> r(w * h * 4);
        for (UINT y = 0; y < h; y++) std::memcpy(&r[y * w * 4], static_cast<char*>(m.pData) + y * m.RowPitch, w * 16);
        x->Unmap(to.Get(), 0);
        return r;
    }
};
struct Pixel { float c[4]; };
static Pixel at(const std::vector<float>& p, UINT px, UINT py, UINT w = N) {
    const float* c = &p[(py * w + px) * 4];
    return {{c[0], c[1], c[2], c[3]}};
}
static bool is(const Pixel& p, float r, float g, float b, float a, float tol = .002f) {
    const float e[4]{r, g, b, a};
    for (int k = 0; k < 4; k++)
        if (!(std::fabs(p.c[k] - e[k]) <= tol)) {
            std::printf("     got %g %g %g %g\n", p.c[0], p.c[1], p.c[2], p.c[3]);
            return false;
        }
    return true;
}

static void begin(const Image& i, ID3D11DepthStencilView* z = nullptr, UINT w = N, UINT h = N) {
    x->ClearState();
    const float none[4]{};
    x->ClearRenderTargetView(i.target.Get(), none);
    x->OMSetRenderTargets(1, i.target.GetAddressOf(), z);
    const CD3D11_VIEWPORT v(0, 0, float(w), float(h));
    x->RSSetViewports(1, &v);
    CD3D11_RASTERIZER_DESC r(D3D11_DEFAULT);
    r.CullMode = D3D11_CULL_NONE;
    P<ID3D11RasterizerState> s;
    d->CreateRasterizerState(&r, &s);
    x->RSSetState(s.Get());
    x->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
}

static const std::string kFull = "float4 vs(uint i : SV_VertexID) : SV_Position { return float4(float2(i & 1, i >> 1) * 4 - 1, .5, 1); }\n";
static const std::string kColor = "cbuffer C : register(b0) { float4 c; }\nfloat4 ps() : SV_Target { return c; }\n";

static void orientation() {
    Image i;
    begin(i);
    const auto vs = vertexOf(kFull);
    const auto ps = pixelOf("float4 ps(float4 p : SV_Position) : SV_Target { return float4(p.xy, 0, 1); }");
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->PSSetShader(ps.Get(), nullptr, 0);
    x->Draw(3, 0);
    const auto r = i.read();
    check(is(at(r, 0, 0), .5f, .5f, 0, 1) && is(at(r, 15, 0), 15.5f, .5f, 0, 1) && is(at(r, 0, 15), .5f, 15.5f, 0, 1), "SV_Position starts at the top left, in the middle of the pixel");
    // a triangle in the top left corner, clockwise on the screen: the front side
    const auto corner = vertexOf("float4 vs(uint i : SV_VertexID) : SV_Position { float2 p[3] = {float2(-1, 1), float2(0, 1), float2(-1, 0)}; return float4(p[i], 0, 1); }");
    const auto side = pixelOf("float4 ps(float4 p : SV_Position, bool f : SV_IsFrontFace) : SV_Target { return f ? float4(1, 0, 0, 1) : float4(0, 1, 0, 1); }");
    for (const auto cull : {D3D11_CULL_BACK, D3D11_CULL_FRONT}) {
        begin(i);
        CD3D11_RASTERIZER_DESC rd(D3D11_DEFAULT);
        rd.CullMode = cull;
        P<ID3D11RasterizerState> rs;
        d->CreateRasterizerState(&rd, &rs);
        x->RSSetState(rs.Get());
        x->VSSetShader(corner.Get(), nullptr, 0);
        x->PSSetShader(side.Get(), nullptr, 0);
        x->Draw(3, 0);
        const auto q = i.read();
        const bool drawn = cull == D3D11_CULL_BACK;
        check(is(at(q, 1, 1), drawn, 0, 0, drawn) && is(at(q, 1, 14), 0, 0, 0, 0) && is(at(q, 14, 1), 0, 0, 0, 0), drawn ? "clockwise is the front, and up is up" : "the front side is cut");
    }
}

static void constants() {
    Image i;
    begin(i);
    const auto vs = vertexOf(kFull);
    const auto ps = pixelOf(kColor);
    const CD3D11_BUFFER_DESC b(16, D3D11_BIND_CONSTANT_BUFFER, D3D11_USAGE_DYNAMIC, D3D11_CPU_ACCESS_WRITE);
    P<ID3D11Buffer> c;
    d->CreateBuffer(&b, nullptr, &c);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->PSSetShader(ps.Get(), nullptr, 0);
    x->PSSetConstantBuffers(0, 1, c.GetAddressOf());
    for (int k = 0; k < 4; k++) {
        const float color[4]{float(k), float(k) * 10, 0, 1};
        D3D11_MAPPED_SUBRESOURCE m;
        x->Map(c.Get(), 0, D3D11_MAP_WRITE_DISCARD, 0, &m);
        std::memcpy(m.pData, color, 16);
        x->Unmap(c.Get(), 0);
        const CD3D11_VIEWPORT v(float(k * 4), 0, 4, 16);
        x->RSSetViewports(1, &v);
        x->Draw(3, 0);
    }
    auto r = i.read();
    bool all = true;
    for (UINT k = 0; k < 4; k++) all &= is(at(r, k * 4 + 1, 8), float(k), float(k) * 10, 0, 1);
    check(all, "each draw sees the constants of its moment (DISCARD), and the viewport cuts");

    const float one[4]{1, 2, 3, 4}, two[4]{5, 6, 7, 8};
    const auto u = bufferOf(one, 16, D3D11_BIND_CONSTANT_BUFFER);
    begin(i);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->PSSetShader(ps.Get(), nullptr, 0);
    x->PSSetConstantBuffers(0, 1, u.GetAddressOf());
    const CD3D11_VIEWPORT left(0, 0, 8, 16), right(8, 0, 8, 16);
    x->RSSetViewports(1, &left);
    x->Draw(3, 0);
    const D3D11_BOX part{4, 0, 0, 12, 1, 1};
    x->UpdateSubresource(u.Get(), 0, &part, two + 1, 0, 0);
    x->RSSetViewports(1, &right);
    x->Draw(3, 0);
    r = i.read();
    check(is(at(r, 2, 2), 1, 2, 3, 4) && is(at(r, 12, 2), 1, 6, 7, 4), "a part of a buffer changes between two draws");

    const auto longer = pixelOf("cbuffer C : register(b0) { float4 c[300]; }\nfloat4 ps() : SV_Target { return c[0] + c[299] + float4(0, 0, 0, c[1].x); }");
    const auto absent = pixelOf("cbuffer C : register(b3) { float4 c; }\nTexture2D t : register(t5); float4 ps() : SV_Target { return c + t.Load(int3(0, 0, 0)) + 9; }");
    begin(i);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->PSSetConstantBuffers(0, 1, u.GetAddressOf());
    x->PSSetShader(longer.Get(), nullptr, 0);
    x->RSSetViewports(1, &left);
    x->Draw(3, 0);
    x->PSSetShader(absent.Get(), nullptr, 0);
    x->RSSetViewports(1, &right);
    x->Draw(3, 0);
    r = i.read();
    check(is(at(r, 2, 2), 1, 6, 7, 4), "past the end of the constants there are zeros");
    check(is(at(r, 12, 2), 9, 9, 9, 9), "what nobody gave is read as zero");
}

static void vertices() {
    struct V { float p[2]; unsigned char c[4]; };
    const V v[]{{{9, 9}, {}}, {{-1, 1}, {255, 0, 0, 255}}, {{1, 1}, {255, 0, 0, 255}}, {{-1, -1}, {255, 0, 0, 255}}, {{1, -1}, {255, 0, 0, 255}}};
    const float places[][4]{{9, 9, 0, 0}, {0, 0, .25f, 0}, {.5f, 0, .5f, 0}};
    const unsigned short ix[]{7, 0, 1, 2, 2, 1, 3};
    const auto vb = bufferOf(v, sizeof v, D3D11_BIND_VERTEX_BUFFER), ib = bufferOf(ix, sizeof ix, D3D11_BIND_INDEX_BUFFER), inst = bufferOf(places, sizeof places, D3D11_BIND_VERTEX_BUFFER);
    const float always[4]{0, 0, 0, .5f};
    const auto same = bufferOf(always, 16, D3D11_BIND_VERTEX_BUFFER);
    const std::string s = R"(struct V { float2 p : P; float4 c : COLOR; float4 o : O; float4 k : K; uint id : SV_VertexID; uint n : SV_InstanceID; };
        struct I { float4 p : SV_Position; float4 c : COLOR; nointerpolation uint2 n : N; };
        I vs(V v) { I i; i.p = float4((v.p * .5 + .5) * float2(1, 2) - 1 + v.o.xy * 2, 0, 1); i.c = v.c * .5 + float4(0, 0, v.o.z, 0) + v.k; i.n = uint2(v.id, v.n); return i; }
        float4 ps(I i) : SV_Target { return float4(i.c.r, i.n.y, i.c.b, i.c.a + i.n.x * 0); }
        float4 psId(I i) : SV_Target { return float4(i.n, 0, 1); })";
    const auto code = compile(s, "vs", "vs_5_0");
    const auto vs = vertexOf(s);
    const auto ps = pixelOf(s), psId = pixelOf(s, "psId");
    const D3D11_INPUT_ELEMENT_DESC el[]{{"P", 0, DXGI_FORMAT_R32G32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0},
        {"COLOR", 0, DXGI_FORMAT_R8G8B8A8_UNORM, 0, D3D11_APPEND_ALIGNED_ELEMENT, D3D11_INPUT_PER_VERTEX_DATA, 0},
        {"O", 0, DXGI_FORMAT_R32G32B32A32_FLOAT, 1, 0, D3D11_INPUT_PER_INSTANCE_DATA, 1}, {"K", 0, DXGI_FORMAT_R32G32B32A32_FLOAT, 2, 0, D3D11_INPUT_PER_VERTEX_DATA, 0}};
    P<ID3D11InputLayout> il;
    check(SUCCEEDED(d->CreateInputLayout(el, 4, code->GetBufferPointer(), code->GetBufferSize(), &il)), "the vertices match the program by their names");
    Image i;
    const auto set = [&](ID3D11PixelShader* p) {
        begin(i);
        ID3D11Buffer* all[]{vb.Get(), inst.Get(), same.Get()};
        const UINT strides[]{sizeof(V), 16, 0}, offsets[]{0, 0, 0};
        x->IASetInputLayout(il.Get());
        x->IASetVertexBuffers(0, 3, all, strides, offsets);
        x->IASetIndexBuffer(ib.Get(), DXGI_FORMAT_R16_UINT, 0);
        x->VSSetShader(vs.Get(), nullptr, 0);
        x->PSSetShader(p, nullptr, 0);
    };
    set(ps.Get());
    x->DrawIndexedInstanced(6, 2, 1, 1, 1);
    auto r = i.read();
    check(is(at(r, 2, 8), .5f, 0, .25f, 1) && is(at(r, 12, 8), .5f, 1, .5f, 1), "indices, base vertex, first instance and a buffer without a step");
    set(psId.Get());
    x->DrawIndexedInstanced(6, 1, 1, 1, 1);
    r = i.read();
    check(is(at(r, 1, 1), 0, 0, 0, 1), "SV_VertexID of an indexed draw is the index, without the base");
}

static void blending() {
    Image i;
    const float c[4]{.5f, .25f, 1, .5f};
    const auto cb = bufferOf(c, 16, D3D11_BIND_CONSTANT_BUFFER);
    const auto vs = vertexOf(kFull);
    const auto ps = pixelOf(kColor);
    begin(i);
    const float back[4]{1, 1, 0, 1};
    x->ClearRenderTargetView(i.target.Get(), back);
    CD3D11_BLEND_DESC b(D3D11_DEFAULT);
    b.RenderTarget[0].BlendEnable = TRUE;
    b.RenderTarget[0].SrcBlend = D3D11_BLEND_SRC_ALPHA;
    b.RenderTarget[0].DestBlend = D3D11_BLEND_INV_SRC_ALPHA;
    b.RenderTarget[0].RenderTargetWriteMask = 7;
    P<ID3D11BlendState> bs;
    d->CreateBlendState(&b, &bs);
    x->OMSetBlendState(bs.Get(), nullptr, ~0u);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->PSSetShader(ps.Get(), nullptr, 0);
    x->PSSetConstantBuffers(0, 1, cb.GetAddressOf());
    x->Draw(3, 0);
    check(is(at(i.read(), 3, 3), .75f, .625f, .5f, 1), "a clear inside the frame, then a translucent color, without touching the alpha");
}

static void depth() {
    Image i;
    const CD3D11_TEXTURE2D_DESC q(DXGI_FORMAT_R32G8X24_TYPELESS, N, N, 1, 1, D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE);
    P<ID3D11Texture2D> t, copy;
    d->CreateTexture2D(&q, nullptr, &t);
    d->CreateTexture2D(&q, nullptr, &copy);
    const CD3D11_DEPTH_STENCIL_VIEW_DESC vd(D3D11_DSV_DIMENSION_TEXTURE2D, DXGI_FORMAT_D32_FLOAT_S8X24_UINT),
        vr(D3D11_DSV_DIMENSION_TEXTURE2D, DXGI_FORMAT_D32_FLOAT_S8X24_UINT, 0, 0, 0, D3D11_DSV_READ_ONLY_DEPTH);
    const CD3D11_SHADER_RESOURCE_VIEW_DESC sd(D3D11_SRV_DIMENSION_TEXTURE2D, DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS), sm(D3D11_SRV_DIMENSION_TEXTURE2DMS, DXGI_FORMAT_X32_TYPELESS_G8X24_UINT);
    P<ID3D11DepthStencilView> z, zr;
    P<ID3D11ShaderResourceView> s, mark;
    check(SUCCEEDED(d->CreateDepthStencilView(t.Get(), &vd, &z)) && SUCCEEDED(d->CreateDepthStencilView(t.Get(), &vr, &zr)) && SUCCEEDED(d->CreateShaderResourceView(t.Get(), &sd, &s))
        && SUCCEEDED(d->CreateShaderResourceView(copy.Get(), &sm, &mark)), "the views of a depth image");
    const auto vs = vertexOf("cbuffer C : register(b0) { float4 c; }\nfloat4 vs(uint i : SV_VertexID) : SV_Position { return float4(float2(i & 1, i >> 1) * 4 - 1, c.w, 1); }");
    const auto ps = pixelOf(kColor);
    begin(i, z.Get());
    x->ClearDepthStencilView(z.Get(), D3D11_CLEAR_DEPTH | D3D11_CLEAR_STENCIL, 0, 0);
    CD3D11_DEPTH_STENCIL_DESC dd(D3D11_DEFAULT);
    dd.DepthFunc = D3D11_COMPARISON_GREATER;
    dd.StencilEnable = TRUE;
    dd.FrontFace.StencilPassOp = dd.BackFace.StencilPassOp = D3D11_STENCIL_OP_REPLACE;
    P<ID3D11DepthStencilState> ds;
    d->CreateDepthStencilState(&dd, &ds);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->PSSetShader(ps.Get(), nullptr, 0);
    const float near_[4]{1, 0, 0, .75f}, far_[4]{0, 1, 0, .25f};
    const auto a = bufferOf(near_, 16, D3D11_BIND_CONSTANT_BUFFER), b = bufferOf(far_, 16, D3D11_BIND_CONSTANT_BUFFER);
    const auto draw = [&](const P<ID3D11Buffer>& c, float from, float width, UINT stencil) {
        x->OMSetDepthStencilState(ds.Get(), stencil);
        x->VSSetConstantBuffers(0, 1, c.GetAddressOf());
        x->PSSetConstantBuffers(0, 1, c.GetAddressOf());
        const CD3D11_VIEWPORT v(from, 0, width, 16);
        x->RSSetViewports(1, &v);
        x->Draw(3, 0);
    };
    draw(a, 0, 8, 3);
    draw(b, 0, 16, 5);
    auto r = i.read();
    check(is(at(r, 2, 2), 1, 0, 0, .75f) && is(at(r, 12, 2), 0, 1, 0, .25f), "with reversed depth, the nearest one stays");

    // as the effects do: the depth is read while it still hides what is behind it
    const auto reads = pixelOf("Texture2D<float> z : register(t0);\nfloat4 ps(float4 p : SV_Position) : SV_Target { return float4(z.Load(int3(p.xy, 0)), 7, 0, 1); }");
    Image j;
    begin(j, zr.Get());
    CD3D11_DEPTH_STENCIL_DESC only(D3D11_DEFAULT);
    only.DepthFunc = D3D11_COMPARISON_GREATER_EQUAL;
    only.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO;
    P<ID3D11DepthStencilState> dr;
    d->CreateDepthStencilState(&only, &dr);
    x->OMSetDepthStencilState(dr.Get(), 0);
    const float middle[4]{0, 0, 0, .5f};
    const auto m = bufferOf(middle, 16, D3D11_BIND_CONSTANT_BUFFER);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->VSSetConstantBuffers(0, 1, m.GetAddressOf());
    x->PSSetShader(reads.Get(), nullptr, 0);
    x->PSSetShaderResources(0, 1, s.GetAddressOf());
    x->Draw(3, 0);
    r = j.read();
    check(is(at(r, 2, 2), 0, 0, 0, 0) && is(at(r, 12, 2), .25f, 7, 0, 1), "the depth is read while it is the one in use");

    x->CopyResource(copy.Get(), t.Get());
    const auto marks = pixelOf("Texture2DMS<uint2> m : register(t1);\nfloat4 ps(float4 p : SV_Position) : SV_Target { uint2 v = m.Load(int2(p.xy), 0); return float4(v.y, 0, 0, 1); }");
    begin(j);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->VSSetConstantBuffers(0, 1, m.GetAddressOf());
    x->PSSetShader(marks.Get(), nullptr, 0);
    x->PSSetShaderResources(1, 1, mark.GetAddressOf());
    x->Draw(3, 0);
    r = j.read();
    check(is(at(r, 2, 2), 3, 0, 0, 1) && is(at(r, 12, 2), 5, 0, 0, 1), "the mark of the weapon comes out of a copy of the depth");
}

static void buffers() {
    struct Row { float a[3]; unsigned n; float b[4]; };
    const Row rows[]{{{1, 2, 3}, 4, {5, 6, 7, 8}}, {{10, 20, 30}, 40, {50, 60, 70, 80}}};
    const unsigned char colors[]{255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255};
    const auto sb = bufferOf(rows, sizeof rows, D3D11_BIND_SHADER_RESOURCE, D3D11_RESOURCE_MISC_BUFFER_STRUCTURED, sizeof(Row)), tb = bufferOf(colors, sizeof colors, D3D11_BIND_SHADER_RESOURCE);
    P<ID3D11ShaderResourceView> s, t;
    d->CreateShaderResourceView(sb.Get(), nullptr, &s);
    const CD3D11_SHADER_RESOURCE_VIEW_DESC td(D3D11_SRV_DIMENSION_BUFFER, DXGI_FORMAT_R8G8B8A8_UNORM, 0, 3);
    d->CreateShaderResourceView(tb.Get(), &td, &t);
    const auto vs = vertexOf(kFull);
    const auto ps = pixelOf(R"(struct Row { float3 a; uint n; float4 b; }; StructuredBuffer<Row> s : register(t8); Buffer<float4> t : register(t9);
        float4 ps(float4 p : SV_Position) : SV_Target { Row r = s[p.x < 8 ? 0 : 1]; return float4(r.a.y, r.n, r.b.z, t[2].b + t[1].g * 2 + t[0].g * 9); })");
    Image i;
    begin(i);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->PSSetShader(ps.Get(), nullptr, 0);
    x->PSSetShaderResources(8, 1, s.GetAddressOf());
    x->PSSetShaderResources(9, 1, t.GetAddressOf());
    x->Draw(3, 0);
    auto r = i.read();
    check(is(at(r, 2, 2), 2, 4, 7, 3) && is(at(r, 12, 2), 20, 40, 70, 3), "buffers of structures and of colors");

    const auto code = compile(R"(cbuffer C : register(b0) { int4 at[4]; } Texture2D<float4> t : register(t0); RWStructuredBuffer<float> o : register(u0);
        [numthreads(4, 1, 1)] void cs(uint3 i : SV_DispatchThreadID) { o[i.x] = t.Load(int3(at[i.x].xy, 0)).x + i.x * .5; })", "cs", "cs_5_0");
    P<ID3D11ComputeShader> cs;
    d->CreateComputeShader(code->GetBufferPointer(), code->GetBufferSize(), nullptr, &cs);
    const int points[4][4]{{0, 0}, {12, 0}, {3, 3}, {15, 15}};
    const auto cb = bufferOf(points, sizeof points, D3D11_BIND_CONSTANT_BUFFER), out = bufferOf(nullptr, 16, D3D11_BIND_UNORDERED_ACCESS, D3D11_RESOURCE_MISC_BUFFER_STRUCTURED, 4);
    P<ID3D11UnorderedAccessView> u;
    d->CreateUnorderedAccessView(out.Get(), nullptr, &u);
    x->CSSetShader(cs.Get(), nullptr, 0);
    x->CSSetConstantBuffers(0, 1, cb.GetAddressOf());
    x->CSSetShaderResources(0, 1, i.reads.GetAddressOf());
    x->CSSetUnorderedAccessViews(0, 1, u.GetAddressOf(), nullptr);
    x->Dispatch(1, 1, 1);
    const CD3D11_BUFFER_DESC back(16, 0, D3D11_USAGE_STAGING, D3D11_CPU_ACCESS_READ);
    P<ID3D11Buffer> to;
    d->CreateBuffer(&back, nullptr, &to);
    x->CopyResource(to.Get(), out.Get());
    D3D11_MAPPED_SUBRESOURCE m{};
    x->Map(to.Get(), 0, D3D11_MAP_READ, 0, &m);
    const float* f = static_cast<float*>(m.pData);
    check(f[0] == 2 && f[1] == 20.5f && f[2] == 3 && f[3] == 21.5f, "a compute program reads what was drawn, and the answer comes back");
}

static void textures() {
    const auto vs = vertexOf("struct I { float4 p : SV_Position; float2 uv : UV; }; I vs(uint i : SV_VertexID) { I o; o.uv = float2(i & 1, i >> 1) * 2; o.p = float4(o.uv.x * 2 - 1, 1 - o.uv.y * 2, 0, 1); return o; }");
    Image i;
    const auto draw = [&](const P<ID3D11PixelShader>& p, ID3D11ShaderResourceView* v, ID3D11SamplerState* s) {
        begin(i);
        x->VSSetShader(vs.Get(), nullptr, 0);
        x->PSSetShader(p.Get(), nullptr, 0);
        x->PSSetShaderResources(0, 1, &v);
        x->PSSetSamplers(0, 1, &s);
        x->Draw(3, 0);
        return i.read();
    };
    CD3D11_SAMPLER_DESC sd(D3D11_DEFAULT);
    sd.Filter = D3D11_FILTER_MIN_MAG_MIP_POINT;
    P<ID3D11SamplerState> point, compares;
    d->CreateSamplerState(&sd, &point);
    const unsigned char px[]{255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255}, small[]{128, 128, 128, 255};
    const CD3D11_TEXTURE2D_DESC td(DXGI_FORMAT_R8G8B8A8_UNORM, 2, 2, 1, 2, D3D11_BIND_SHADER_RESOURCE, D3D11_USAGE_IMMUTABLE);
    const D3D11_SUBRESOURCE_DATA from[]{{px, 8, 0}, {small, 4, 0}};
    P<ID3D11Texture2D> t;
    P<ID3D11ShaderResourceView> v;
    d->CreateTexture2D(&td, from, &t);
    d->CreateShaderResourceView(t.Get(), nullptr, &v);
    const auto plain = pixelOf("Texture2D t : register(t0); SamplerState s : register(s0); struct I { float4 p : SV_Position; float2 uv : UV; };\nfloat4 ps(I i) : SV_Target { return t.SampleLevel(s, i.uv, 0); }"),
        second = pixelOf("Texture2D t : register(t0); SamplerState s : register(s0); struct I { float4 p : SV_Position; float2 uv : UV; };\nfloat4 ps(I i) : SV_Target { return t.SampleLevel(s, i.uv, 1); }");
    auto r = draw(plain, v.Get(), point.Get());
    check(is(at(r, 2, 2), 1, 0, 0, 1) && is(at(r, 12, 2), 0, 1, 0, 1) && is(at(r, 2, 12), 0, 0, 1, 1) && is(at(r, 12, 12), 1, 1, 1, 1), "the first row of an image is the one on top");
    r = draw(second, v.Get(), point.Get());
    check(is(at(r, 2, 2), .502f, .502f, .502f, 1), "the second level of an image");

    // BC1: the four first pixels of each row are red, green, a third of the way and two thirds
    const unsigned char block[8]{0x00, 0xf8, 0xe0, 0x07, 0xe4, 0xe4, 0xe4, 0xe4};
    const CD3D11_TEXTURE2D_DESC bd(DXGI_FORMAT_BC1_UNORM, 4, 4, 1, 1, D3D11_BIND_SHADER_RESOURCE, D3D11_USAGE_IMMUTABLE);
    const D3D11_SUBRESOURCE_DATA bs{block, 8, 0};
    d->CreateTexture2D(&bd, &bs, &t);
    d->CreateShaderResourceView(t.Get(), nullptr, &v);
    r = draw(plain, v.Get(), point.Get());
    check(is(at(r, 1, 1), 1, 0, 0, 1) && is(at(r, 5, 1), 0, 1, 0, 1) && is(at(r, 9, 1), .667f, .333f, 0, 1, .01f), "compressed images");

    Image many(DXGI_FORMAT_R8G8B8A8_UNORM, 8, 8, 0, D3D11_RESOURCE_MISC_GENERATE_MIPS);
    const float half[4]{.5f, 1, 0, 1};
    x->ClearRenderTargetView(many.target.Get(), half);
    x->GenerateMips(many.reads.Get());
    r = draw(second, many.reads.Get(), point.Get());
    check(is(at(r, 2, 2), .5f, 1, 0, 1, .004f), "levels made from what was drawn");

    const CD3D11_TEXTURE2D_DESC cd(DXGI_FORMAT_R16G16B16A16_FLOAT, 4, 4, 6, 1, D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE, D3D11_USAGE_DEFAULT, 0, 1, 0, D3D11_RESOURCE_MISC_TEXTURECUBE);
    const CD3D11_SHADER_RESOURCE_VIEW_DESC cs(D3D11_SRV_DIMENSION_TEXTURECUBE, cd.Format);
    d->CreateTexture2D(&cd, nullptr, &t);
    check(SUCCEEDED(d->CreateShaderResourceView(t.Get(), &cs, &v)), "a cube");
    for (UINT face = 0; face < 6; face++) {
        const CD3D11_RENDER_TARGET_VIEW_DESC f(D3D11_RTV_DIMENSION_TEXTURE2DARRAY, cd.Format, 0, face, 1);
        P<ID3D11RenderTargetView> target;
        d->CreateRenderTargetView(t.Get(), &f, &target);
        const float c[4]{float(face), 0, 0, 1};
        x->ClearRenderTargetView(target.Get(), c);
    }
    const auto cube = pixelOf("TextureCube t : register(t0); SamplerState s : register(s0); struct I { float4 p : SV_Position; float2 uv : UV; };\nfloat4 ps(I i) : SV_Target { return float4(t.SampleLevel(s, float3(1, 0, 0), 0).x, t.SampleLevel(s, float3(0, -1, 0), 0).x, t.SampleLevel(s, float3(0, 0, -1), 0).x, 1); }");
    check(is(at(draw(cube, v.Get(), point.Get()), 3, 3), 0, 3, 5, 1), "each face of the cube in its place");

    // the shadow: an image of depth, compared
    const CD3D11_TEXTURE2D_DESC zd(DXGI_FORMAT_R16_TYPELESS, 4, 4, 1, 1, D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE);
    const CD3D11_DEPTH_STENCIL_VIEW_DESC dv(D3D11_DSV_DIMENSION_TEXTURE2D, DXGI_FORMAT_D16_UNORM);
    const CD3D11_SHADER_RESOURCE_VIEW_DESC sv(D3D11_SRV_DIMENSION_TEXTURE2D, DXGI_FORMAT_R16_UNORM);
    P<ID3D11DepthStencilView> z;
    d->CreateTexture2D(&zd, nullptr, &t);
    d->CreateDepthStencilView(t.Get(), &dv, &z);
    d->CreateShaderResourceView(t.Get(), &sv, &v);
    x->ClearDepthStencilView(z.Get(), D3D11_CLEAR_DEPTH, .5f, 0);
    CD3D11_SAMPLER_DESC sq(D3D11_DEFAULT);
    sq.Filter = D3D11_FILTER_COMPARISON_MIN_MAG_LINEAR_MIP_POINT;
    sq.ComparisonFunc = D3D11_COMPARISON_LESS_EQUAL;
    d->CreateSamplerState(&sq, &compares);
    const auto shadow = pixelOf("Texture2D t : register(t0); SamplerComparisonState s : register(s0); struct I { float4 p : SV_Position; float2 uv : UV; };\nfloat4 ps(I i) : SV_Target { return float4(t.SampleCmpLevelZero(s, i.uv, .4, int2(1, 0)), t.SampleCmpLevelZero(s, i.uv, .6), 0, 1); }");
    check(is(at(draw(shadow, v.Get(), compares.Get()), 3, 3), 1, 0, 0, 1), "the shadow compares the depth");

    // a part of an image changes, as the letters of the interface do
    const CD3D11_TEXTURE2D_DESC ud(DXGI_FORMAT_R8G8B8A8_UNORM, 2, 2, 1, 1);
    d->CreateTexture2D(&ud, from, &t);
    d->CreateShaderResourceView(t.Get(), nullptr, &v);
    const unsigned char fresh[]{0, 255, 255, 255};
    const D3D11_BOX box{1, 1, 0, 2, 2, 1};
    x->UpdateSubresource(t.Get(), 0, &box, fresh, 4, 0);
    r = draw(plain, v.Get(), point.Get());
    check(is(at(r, 2, 2), 1, 0, 0, 1) && is(at(r, 12, 12), 0, 1, 1, 1), "a part of an image changes");
}

static void linking() {
    // the pixel program receives less than the vertex one gives
    const auto vs = vertexOf("struct I { float4 p : SV_Position; float4 a : A; float2 b : B; float2 c : C; float3 e : E; }; I vs(uint i : SV_VertexID) { I o; o.p = float4(float2(i & 1, i >> 1) * 4 - 1, 0, 1); o.a = float4(1, 2, 3, 4); o.b = float2(5, 6); o.c = float2(7, 8); o.e = 9; return o; }");
    const auto ps = pixelOf("struct I { float4 p : SV_Position; float2 a : A; }; float4 ps(I i) : SV_Target { return float4(i.a, 0, 1); }"),
        packed = pixelOf("struct I { float4 p : SV_Position; float4 a : A; float2 b : B; float2 c : C; }; float4 ps(I i) : SV_Target { return float4(i.a.w, i.b.y, i.c.x, 1); }");
    Image i;
    begin(i);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->PSSetShader(ps.Get(), nullptr, 0);
    x->Draw(3, 0);
    check(is(at(i.read(), 3, 3), 1, 2, 0, 1), "a pixel program that takes two of four numbers");
    begin(i);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->PSSetShader(packed.Get(), nullptr, 0);
    x->Draw(3, 0);
    check(is(at(i.read(), 3, 3), 4, 6, 7, 1), "two values that share a register");
}

static void numbers() {
    // what Direct3D says of numbers that are not numbers
    const auto vs = vertexOf(kFull);
    const auto ps = pixelOf("cbuffer C : register(b0) { float4 c; }\nfloat4 ps() : SV_Target { float n = c.x / c.y; return float4(max(n, 0), saturate(n), n != n ? 1 : 0, 1); }");
    const float zero[4]{};
    const auto cb = bufferOf(zero, 16, D3D11_BIND_CONSTANT_BUFFER);
    Image i;
    begin(i);
    x->VSSetShader(vs.Get(), nullptr, 0);
    x->PSSetShader(ps.Get(), nullptr, 0);
    x->PSSetConstantBuffers(0, 1, cb.GetAddressOf());
    x->Draw(3, 0);
    check(is(at(i.read(), 3, 3), 0, 0, 1, 1), "0 / 0 is not a number, and max and saturate take it to zero");
}

int main() {
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    const D3D_FEATURE_LEVEL level = D3D_FEATURE_LEVEL_11_0;
    if (FAILED(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, 0, &level, 1, D3D11_SDK_VERSION, &d, nullptr, &x))) {
        std::puts("FAIL no device");
        return 1;
    }
    for (const auto& f : {orientation, constants, vertices, blending, depth, buffers, textures, linking, numbers}) f();
    return failures ? 1 : 0;
}
