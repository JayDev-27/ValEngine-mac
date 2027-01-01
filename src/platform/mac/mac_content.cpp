#include "platform/mac/mac_content.h"
#include <copyfile.h>
#include <fstream>
#include <sstream>
#include <string>

namespace {
    std::string read(const std::filesystem::path& file) {
        std::ifstream in(file, std::ios::binary);
        std::ostringstream s;
        s << in.rdbuf();
        return s.str();
    }

    // On the disks of today this shares the space with the application, and takes no time.
    bool place(const std::filesystem::path& from, const std::filesystem::path& to) {
        std::error_code e;
        std::filesystem::create_directories(to.parent_path(), e);
        std::filesystem::path part = to;
        part += ".part";
        std::filesystem::remove(part, e);
        if (copyfile(from.c_str(), part.c_str(), nullptr, COPYFILE_CLONE)) return false;
        std::filesystem::rename(part, to, e);
        return !e;
    }

    bool copyAll(const std::filesystem::path& from, const std::filesystem::path& to, const std::string& last, bool replaces) {
        std::error_code e, there;
        bool all = true;
        for (const auto& f : std::filesystem::recursive_directory_iterator(from, e)) {
            if (!f.is_regular_file(there)) continue;
            const auto name = f.path().lexically_relative(from);
            if (name == last || (!replaces && std::filesystem::exists(to / name, there))) continue;
            all = place(f.path(), to / name) && all;
        }
        return all && !e;
    }
}

void placeContent(const std::filesystem::path& resources, const std::filesystem::path& home) {
    const std::string mark = "Original.txt";
    const std::string ours = read(resources / "data" / mark);
    std::error_code e;
    if (ours.empty()) return;
    const auto data = home / "data";
    if (read(data / mark) == ours) return;
    // without the mark, what is there was read from the game by whoever plays
    if (!std::filesystem::exists(data / mark, e) && std::filesystem::exists(data / "WeaponStats.txt", e)
        && !std::filesystem::exists(data / "placing", e)) return;
    std::filesystem::create_directories(data, e);
    std::ofstream(data / "placing") << "The content of the application is being copied.\n";
    // the drills that whoever plays changed stay; the mark goes last, so that a copy left halfway starts again
    const bool all = copyAll(resources / "data", data, mark, true) && copyAll(resources / "drills", home / "drills", "", false);
    if (!all || !place(resources / "data" / mark, data / mark)) return;
    std::filesystem::remove(data / "placing", e);
}
