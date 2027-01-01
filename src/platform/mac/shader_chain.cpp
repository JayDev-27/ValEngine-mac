#include "platform/mac/shader_chain.h"
#include <spirv_msl.hpp>
#include <vkd3d_shader.h>
#include <cstring>
#include <memory>

namespace {
    // Each kind of register in a set of its own, so that the number in it is the register itself.
    unsigned setOf(vkd3d_shader_descriptor_type t) { return unsigned(t); }

    struct Code {
        vkd3d_shader_code code{};
        ~Code() { if (code.code) vkd3d_shader_free_shader_code(&code); }

        // A program that is refused has already been freed in there, with the pointer to it left behind
        bool from(const vkd3d_shader_compile_info& info, char** said) {
            const bool ok = vkd3d_shader_compile(&info, &code, said) >= 0;
            if (!ok) code = {};
            return ok;
        }
    };

    struct Words {
        char* text = nullptr;
        ~Words() { if (text) vkd3d_shader_free_messages(text); }
        std::string or_(const char* otherwise) const { return text && *text ? text : otherwise; }
    };

    constexpr vkd3d_shader_compile_option kOptions[]{{VKD3D_SHADER_COMPILE_OPTION_API_VERSION, VKD3D_SHADER_API_VERSION_2_2},
        {VKD3D_SHADER_COMPILE_OPTION_TYPED_UAV, VKD3D_SHADER_COMPILE_OPTION_TYPED_UAV_READ_FORMAT_UNKNOWN}};

    vkd3d_shader_compile_info infoOf(const void* code, size_t size, vkd3d_shader_source_type from, vkd3d_shader_target_type to, const void* next) {
        vkd3d_shader_compile_info i{};
        i.type = VKD3D_SHADER_STRUCTURE_TYPE_COMPILE_INFO;
        i.next = next;
        i.source = {code, size};
        i.source_type = from;
        i.target_type = to;
        i.options = kOptions;
        i.option_count = unsigned(std::size(kOptions));
        i.log_level = VKD3D_SHADER_LOG_WARNING;
        return i;
    }

    void swapAll(std::string& text, const std::string& from, const std::string& to) {
        for (size_t i = 0; (i = text.find(from, i)) != std::string::npos; i += to.size()) text.replace(i, from.size(), to);
    }

    struct Scan {
        vkd3d_shader_scan_descriptor_info info{};
        Scan() { info.type = VKD3D_SHADER_STRUCTURE_TYPE_SCAN_DESCRIPTOR_INFO; }
        ~Scan() { vkd3d_shader_free_scan_descriptor_info(&info); }
    };
}

bool shaders::compile(const char* source, size_t size, const char* entry, const char* profile, std::vector<char>& dxbc, std::string& why) {
    vkd3d_shader_hlsl_source_info hlsl{};
    hlsl.type = VKD3D_SHADER_STRUCTURE_TYPE_HLSL_SOURCE_INFO;
    hlsl.entry_point = entry;
    hlsl.profile = profile;
    const auto info = infoOf(source, size, VKD3D_SHADER_SOURCE_HLSL, VKD3D_SHADER_TARGET_DXBC_TPF, &hlsl);
    Code out;
    Words said;
    if (!out.from(info, &said.text)) {
        why = said.or_("the HLSL was refused");
        return false;
    }
    const char* b = static_cast<const char*>(out.code.code);
    dxbc.assign(b, b + out.code.size);
    return true;
}

bool shaders::inputs(const void* dxbc, size_t size, std::vector<Input>& all) {
    const vkd3d_shader_code code{dxbc, size};
    vkd3d_shader_signature s{};
    Words said;
    if (vkd3d_shader_parse_input_signature(&code, &s, &said.text) < 0) return false;
    all.clear();
    for (unsigned i = 0; i < s.element_count; i++) {
        const vkd3d_shader_signature_element& e = s.elements[i];
        all.push_back({e.semantic_name, e.semantic_index, e.register_index, e.mask, e.used_mask, unsigned(e.sysval_semantic)});
    }
    vkd3d_shader_free_shader_signature(&s);
    return true;
}

bool shaders::translate(const void* dxbc, size_t size, Program& program, std::string& why, const std::vector<Link>* gives) {
    Scan scan;
    {
        const auto info = infoOf(dxbc, size, VKD3D_SHADER_SOURCE_DXBC_TPF, VKD3D_SHADER_TARGET_NONE, &scan.info);
        Words said;
        if (vkd3d_shader_scan(&info, &said.text) < 0) {
            why = said.or_("the program could not be read");
            return false;
        }
    }
    program.slots.clear();
    std::vector<vkd3d_shader_resource_binding> bindings;
    for (unsigned i = 0; i < scan.info.descriptor_count; i++) {
        const vkd3d_shader_descriptor_info& d = scan.info.descriptors[i];
        const bool isBuffer = d.type == VKD3D_SHADER_DESCRIPTOR_TYPE_CBV
            || (d.type != VKD3D_SHADER_DESCRIPTOR_TYPE_SAMPLER && d.resource_type == VKD3D_SHADER_RESOURCE_BUFFER);
        vkd3d_shader_resource_binding b{};
        b.type = d.type;
        b.register_space = d.register_space;
        b.register_index = d.register_index;
        b.shader_visibility = VKD3D_SHADER_VISIBILITY_ALL;
        b.flags = isBuffer ? VKD3D_SHADER_BINDING_FLAG_BUFFER : VKD3D_SHADER_BINDING_FLAG_IMAGE;
        b.binding = {setOf(d.type), d.register_index, 1};
        bindings.push_back(b);
        Slot s{};
        s.reg = s.at = d.register_index;
        s.raw = isBuffer && (d.flags & VKD3D_SHADER_DESCRIPTOR_INFO_FLAG_RAW_BUFFER || d.resource_data_type == VKD3D_SHADER_RESOURCE_DATA_MIXED);
        switch (d.type) {
            case VKD3D_SHADER_DESCRIPTOR_TYPE_CBV: s.kind = Slot::Constants; break;
            case VKD3D_SHADER_DESCRIPTOR_TYPE_SAMPLER: s.kind = Slot::Sampler; break;
            case VKD3D_SHADER_DESCRIPTOR_TYPE_SRV: s.kind = isBuffer ? Slot::Buffer : Slot::Texture; break;
            default:
                s.kind = isBuffer ? Slot::WrittenBuffer : Slot::WrittenTexture;
                s.at += kWrittenFrom;
        }
        switch (d.resource_type) {
            case VKD3D_SHADER_RESOURCE_TEXTURE_CUBE: s.shape = Slot::Cube; break;
            case VKD3D_SHADER_RESOURCE_TEXTURE_2DARRAY: s.shape = Slot::Layers; break;
            case VKD3D_SHADER_RESOURCE_TEXTURE_3D: s.shape = Slot::Volume; break;
            case VKD3D_SHADER_RESOURCE_TEXTURE_1D: s.shape = Slot::Line; break;
            default: break;
        }
        if (d.resource_data_type == VKD3D_SHADER_RESOURCE_DATA_UINT) s.data = Slot::Unsigned;
        if (d.resource_data_type == VKD3D_SHADER_RESOURCE_DATA_INT) s.data = Slot::Signed;
        if (d.flags & VKD3D_SHADER_DESCRIPTOR_INFO_FLAG_SAMPLER_COMPARISON_MODE && d.type == VKD3D_SHADER_DESCRIPTOR_TYPE_SRV) s.data = Slot::Depth;
        program.slots.push_back(s);
    }

    vkd3d_shader_spirv_target_info target{};
    target.type = VKD3D_SHADER_STRUCTURE_TYPE_SPIRV_TARGET_INFO;
    target.environment = VKD3D_SHADER_SPIRV_ENVIRONMENT_VULKAN_1_1;
    constexpr vkd3d_shader_spirv_extension kKnown[]{VKD3D_SHADER_SPIRV_EXTENSION_EXT_DEMOTE_TO_HELPER_INVOCATION, VKD3D_SHADER_SPIRV_EXTENSION_KHR_FLOAT_CONTROLS};
    target.extensions = kKnown;
    target.extension_count = unsigned(std::size(kKnown));
    vkd3d_shader_interface_info interface{};
    interface.type = VKD3D_SHADER_STRUCTURE_TYPE_INTERFACE_INFO;
    interface.next = &target;
    interface.bindings = bindings.data();
    interface.binding_count = unsigned(bindings.size());
    const auto info = infoOf(dxbc, size, VKD3D_SHADER_SOURCE_DXBC_TPF, VKD3D_SHADER_TARGET_SPIRV_BINARY, &interface);
    Code spirv;
    Words said;
    if (!spirv.from(info, &said.text)) {
        why = said.or_("the program could not be translated");
        return false;
    }

    try {
        spirv_cross::CompilerMSL msl(static_cast<const uint32_t*>(spirv.code.code), spirv.code.size / 4);
        const auto points = msl.get_entry_points_and_stages();
        if (points.empty()) throw std::runtime_error("a program without a beginning");
        const spv::ExecutionModel model = points[0].execution_model;
        program.stage = model == spv::ExecutionModelVertex ? Stage::Vertex : model == spv::ExecutionModelFragment ? Stage::Pixel : Stage::Compute;
        spirv_cross::CompilerMSL::Options o;
        o.platform = spirv_cross::CompilerMSL::Options::macOS;
        o.set_msl_version(3, 0);
        o.texture_buffer_native = true;
        o.enable_point_size_builtin = false;
        o.enable_decoration_binding = false;
        msl.set_msl_options(o);
        for (size_t i = 0; i < bindings.size(); i++) {
            spirv_cross::MSLResourceBinding b;
            b.stage = model;
            b.desc_set = bindings[i].binding.set;
            b.binding = bindings[i].binding.binding;
            b.count = 1;
            b.msl_buffer = b.msl_texture = b.msl_sampler = program.slots[i].at;
            msl.add_msl_resource_binding(b);
        }
        if (program.stage != Stage::Compute) {
            const bool isVertex = program.stage == Stage::Vertex;
            program.links.clear();
            const spirv_cross::ShaderResources all = msl.get_shader_resources();
            for (const spirv_cross::Resource& r : isVertex ? all.stage_outputs : all.stage_inputs)
                program.links.push_back({msl.get_decoration(r.id, spv::DecorationLocation), msl.get_decoration(r.id, spv::DecorationComponent), msl.get_type(r.base_type_id).vecsize});
            if (gives && !isVertex)
                for (const Link& l : *gives) {
                    spirv_cross::MSLShaderInterfaceVariable v;
                    v.location = l.at;
                    v.component = l.component;
                    v.vecsize = l.size;
                    msl.add_msl_shader_input(v);
                }
        }
        program.source = msl.compile();
        for (const spirv_cross::Resource& r : msl.get_shader_resources().uniform_buffers)
            for (Slot& s : program.slots)
                if (s.kind == Slot::Constants && s.reg == msl.get_decoration(r.id, spv::DecorationBinding))
                    s.size = unsigned(msl.get_declared_struct_size(msl.get_type(r.base_type_id)));
        // Images of several samples per pixel: the engine makes none, and looks that way only at the marks of the depth image, which has one
        swapAll(program.source, "texture2d_ms<", "texture2d<");
        swapAll(program.source, "get_num_samples()", "get_num_mip_levels()");
        for (Slot& s : program.slots)
            if (s.kind == Slot::Texture) {
                const size_t at = program.source.find("[[texture(" + std::to_string(s.at) + ")]]");
                const size_t line = at == std::string::npos ? at : program.source.rfind("depth2d<", at), other = at == std::string::npos ? at : program.source.rfind("texture", at);
                s.data = line != std::string::npos && (other == std::string::npos || other < line) ? Slot::Depth : s.data == Slot::Depth ? Slot::Float : s.data;
            }
        program.entry = msl.get_cleansed_entry_point_name(points[0].name, model);
        if (program.stage == Stage::Compute)
            for (unsigned k = 0; k < 3; k++) program.group[k] = msl.get_execution_mode_argument(spv::ExecutionModeLocalSize, k);
    } catch (const std::exception& e) {
        why = e.what();
        return false;
    }
    return true;
}
