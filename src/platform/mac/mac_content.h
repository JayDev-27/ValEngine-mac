// The maps, weapons and drills that come inside the application of the Mac, placed where the game reads them.
#pragma once
#include <filesystem>

// Only what is missing or came with another version of the application. Data read from VALORANT stays as it is.
void placeContent(const std::filesystem::path& resources, const std::filesystem::path& home);
