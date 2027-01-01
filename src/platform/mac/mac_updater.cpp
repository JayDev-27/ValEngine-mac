// The Mac build does not update itself: the packages of the repository are for Windows. App never creates an Updater here, and these only complete the program.
#include "update/install.h"
#include "update/updater.h"

namespace update {
    struct Updater::State {};
    Updater::Updater(std::filesystem::path, const std::string&, Source) {}
    Updater::~Updater() = default;
    void Updater::check() {}
    void Updater::start() {}
    void Updater::cancel() {}
    Updater::View Updater::view() const { return {}; }
    std::string opened(const std::filesystem::path&) { return {}; }
}
