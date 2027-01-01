// What is rolled from a std::mt19937. C++ says what the generator gives, but not what its distributions and its shuffle make of it, and
// each library does its own. Here it is written down, so the same seed gives the same match on every computer. The methods are those of
// the library of Microsoft, which the numbers of the tests come from.
#pragma once
#include <cmath>
#include <cstdint>
#include <iterator>
#include <random>
#include <utility>

namespace dice {
    template <class T = float> class Real {
    public:
        explicit Real(T from = 0, T until = 1) : from_(from), until_(until) {}
        T operator()(std::mt19937& g) const { return T(g()) / T(4294967296.0) * (until_ - from_) + from_; }
    private:
        T from_, until_;
    };

    // from 0 to n - 1, all of them as likely
    inline uint32_t below(std::mt19937& g, uint32_t n) {
        uint64_t p = uint64_t(uint32_t(g())) * n;
        if (uint32_t(p) < n)
            for (const uint32_t least = (0u - n) % n; uint32_t(p) < least;) p = uint64_t(uint32_t(g())) * n;
        return uint32_t(p >> 32);
    }

    // both ends count; no more than 2^32 - 1 numbers
    template <class T = int> class Int {
    public:
        Int(T least, T most) : least_(least), most_(most) {}
        T operator()(std::mt19937& g) const { return T(least_ + T(below(g, uint32_t(most_ - least_) + 1))); }
    private:
        T least_, most_;
    };

    template <class T = float> class Normal {
    public:
        T operator()(std::mt19937& g) {
            if (std::exchange(has_, false)) return kept_;
            const Real<T> one;
            T u, v, s;
            do {
                u = 2 * one(g) - 1;
                v = 2 * one(g) - 1;
                s = u * u + v * v;
            } while (s >= 1 || s == 0);
            const T k = std::sqrt(-2 * std::log(s) / s);
            has_ = true;
            kept_ = v * k;
            return u * k;
        }
    private:
        bool has_ = false;
        T kept_ = 0;
    };

    template <class I> void shuffle(I first, I last, std::mt19937& g) {
        const auto count = std::distance(first, last);
        for (std::ptrdiff_t k = 1; k < count; k++)
            if (const auto other = std::ptrdiff_t(below(g, uint32_t(k + 1))); other != k) std::swap(first[k], first[other]);
    }
}
