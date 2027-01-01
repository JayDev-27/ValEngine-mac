// The same work for each number from 0 to count, in several threads; it returns when all of it is done.
#pragma once
#ifdef __APPLE__
#include <dispatch/dispatch.h>
#include <cstddef>

template <class Work> void inParallel(int count, const Work& work) {
    dispatch_apply_f(size_t(count), DISPATCH_APPLY_AUTO, const_cast<Work*>(&work),
        [](void* w, size_t i) { (*static_cast<const Work*>(w))(int(i)); });
}
#else
#include <algorithm>
#include <execution>
#include <numeric>
#include <vector>

template <class Work> void inParallel(int count, const Work& work) {
    std::vector<int> parts(static_cast<size_t>(count));
    std::iota(parts.begin(), parts.end(), 0);
    std::for_each(std::execution::par, parts.begin(), parts.end(), work);
}
#endif
