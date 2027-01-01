// The shape of the letters of a text, for the sign on the wall: closed lines, with y going down.
#pragma once
#include <string>
#include <utility>
#include <vector>
struct MacLetters {
    std::vector<std::vector<std::pair<float, float>>> shapes;
    float first = 0;  // width of the first letter
};
MacLetters lettersOf(const std::wstring& text);  // 1000 units high
