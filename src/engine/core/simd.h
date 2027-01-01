// Four numbers at a time. On ARM, the few SSE operations the engine uses, made with NEON.
#pragma once
#if defined(__aarch64__) || defined(_M_ARM64)
#include <arm_neon.h>

using __m128 = float32x4_t;
inline __m128 _mm_set1_ps(float v) { return vdupq_n_f32(v); }
inline __m128 _mm_setr_ps(float a, float b, float c, float d) {
    const float v[4]{a, b, c, d};
    return vld1q_f32(v);
}
inline __m128 _mm_loadu_ps(const float* p) { return vld1q_f32(p); }
inline void _mm_storeu_ps(float* p, __m128 v) { vst1q_f32(p, v); }
inline __m128 _mm_add_ps(__m128 a, __m128 b) { return vaddq_f32(a, b); }
inline __m128 _mm_mul_ps(__m128 a, __m128 b) { return vmulq_f32(a, b); }
// as SSE: with something that is not a number, the second one
inline __m128 _mm_min_ps(__m128 a, __m128 b) { return vbslq_f32(vcltq_f32(a, b), a, b); }
inline __m128 _mm_max_ps(__m128 a, __m128 b) { return vbslq_f32(vcgtq_f32(a, b), a, b); }
inline __m128 _mm_cmplt_ps(__m128 a, __m128 b) { return vreinterpretq_f32_u32(vcltq_f32(a, b)); }
inline int _mm_movemask_ps(__m128 v) {
    const uint32_t bits[4]{1, 2, 4, 8};
    return int(vaddvq_u32(vandq_u32(vcltzq_s32(vreinterpretq_s32_f32(v)), vld1q_u32(bits))));
}
#else
#include <emmintrin.h>
#endif
