// Shaders on a Mac. The engine writes them in HLSL, and the materials of the game come as programs already compiled for Direct3D (DXBC).
// Both take the same way: HLSL -> DXBC -> SPIR-V (vkd3d-shader) -> Metal (SPIRV-Cross).
#pragma once
#include <string>
#include <vector>

namespace shaders {
    enum class Stage { Vertex, Pixel, Compute };

    // Where each thing the program reads goes. reg: the number it has in Direct3D; at: the one it has in Metal, among those of its kind.
    struct Slot {
        enum Kind { Constants, Texture, Buffer, Sampler, WrittenTexture, WrittenBuffer } kind;
        unsigned reg, at;
        bool raw = false;  // of a buffer: read as plain 32 bit numbers, whatever it has inside
        unsigned size = 0;  // of the constants, in bytes: as many as the program may read
        enum Shape { Flat, Cube, Layers, Volume, Line } shape = Flat;  // of a texture
        enum Data { Float, Unsigned, Signed, Depth } data = Float;  // Depth: compared, not read
    };

    // The numbers of Metal: constants b0.. are the buffers 0.., textures and buffers t0.. the textures 0.., and what is written comes after
    inline constexpr unsigned kWrittenFrom = 64;

    // A value that goes from the program of the vertices to the one of the pixels
    struct Link { unsigned at, component, size; };

    struct Program {
        Stage stage = Stage::Vertex;
        std::string source, entry;
        std::vector<Slot> slots;
        std::vector<Link> links;     // those that the one of vertices gives, or that the one of pixels takes
        unsigned group[3]{1, 1, 1};  // of a compute program: threads in each group
    };

    // What a program receives. system: the number of the system value in Direct3D, or 0
    struct Input {
        std::string name;
        unsigned index, reg, mask, used, system;
    };

    bool inputs(const void* dxbc, size_t size, std::vector<Input>& all);
    bool compile(const char* source, size_t size, const char* entry, const char* profile, std::vector<char>& dxbc, std::string& why);
    // gives: what the program of the vertices has in its links. Direct3D lets the one of the pixels take less of each, and Metal does not.
    bool translate(const void* dxbc, size_t size, Program& program, std::string& why, const std::vector<Link>* gives = nullptr);
}
