/**
 * APEX Simulation — SIMD Kernels (C interface)
 * SSE/AVX2-accelerated math primitives for the simulation engine.
 */

#ifndef APEX_SIMD_KERNELS_H
#define APEX_SIMD_KERNELS_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stddef.h>
#include <stdint.h>

/* Check for AVX2 support */
#if defined(__AVX2__) && defined(__FMA__)
#  include <immintrin.h>
#  define APEX_HAVE_AVX2 1
#endif

/* ─── Vectorized math ─────────────────────────────────────────── */

/**
 * Fast approximate exp(x) using Cephes polynomial approximation.
 * Accurate to ~1e-5 for x in [-88, 88].
 * Returns a 256-bit AVX vector of 8 floats.
 */
#ifdef APEX_HAVE_AVX2
static inline __m256 simd_exp_ps(__m256 x) {
    /* Cephes single-precision exp: exp(x) = 2^k * exp(r)
     * where k = floor(x / log(2)) and r = x - k*log(2)
     */
    const __m256 log2e = _mm256_set1_ps(1.44269504f);
    const __m256 ln2   = _mm256_set1_ps(0.69314718f);
    const __m256 half  = _mm256_set1_ps(0.5f);
    const __m256 bias  = _mm256_set1_ps(127.0f);

    /* k = round(x / log(2)) */
    __m256 k = _mm256_round_ps(_mm256_mul_ps(x, log2e), _MM_FROUND_TO_NEAREST_INT | _MM_FROUND_NO_EXC);
    /* r = x - k * log(2) */
    __m256 r = _mm256_fnmadd_ps(k, ln2, x);

    /* Polynomial for exp(r) - 1 in [0, 0.5*log(2)] */
    __m256 r2  = _mm256_mul_ps(r, r);
    __m256 p   = _mm256_set1_ps(1.9875691500e-4f);
    p = _mm256_fmadd_ps(p, r, _mm256_set1_ps(1.3981999507e-3f));
    p = _mm256_fmadd_ps(p, r, _mm256_set1_ps(8.3334519073e-3f));
    p = _mm256_fmadd_ps(p, r, _mm256_set1_ps(4.1665795894e-2f));
    p = _mm256_fmadd_ps(p, r, _mm256_set1_ps(1.6666665459e-1f));
    p = _mm256_fmadd_ps(p, r, _mm256_set1_ps(5.0000001201e-1f));
    p = _mm256_fmadd_ps(p, r2, r);
    p = _mm256_add_ps(p, _mm256_set1_ps(1.0f));

    /* Scale by 2^k */
    __m256i ki = _mm256_cvtps_epi32(k);
    ki = _mm256_add_epi32(ki, _mm256_cvtps_epi32(bias));
    ki = _mm256_slli_epi32(ki, 23);
    __m256 pow2k = _mm256_castsi256_ps(ki);

    return _mm256_mul_ps(p, pow2k);
}

/**
 * Vectorized sigmoid: σ(x) = 1 / (1 + exp(-x))
 */
static inline __m256 simd_sigmoid_ps(__m256 x) {
    const __m256 one   = _mm256_set1_ps(1.0f);
    const __m256 neg_x = _mm256_sub_ps(_mm256_setzero_ps(), x);
    __m256 exp_neg = simd_exp_ps(neg_x);
    return _mm256_div_ps(one, _mm256_add_ps(one, exp_neg));
}
#endif /* APEX_HAVE_AVX2 */

/* ─── Scalar math utilities ──────────────────────────────────────── */

/**
 * Numerically stable log-sum-exp for computing log-probabilities.
 */
float apex_log_sum_exp(const float* x, size_t n);

/**
 * Clip float array to [lo, hi] in-place.
 */
void apex_clip_f32(float* arr, size_t n, float lo, float hi);

/**
 * Compute dot product of two float vectors.
 */
float apex_dot_product(const float* a, const float* b, size_t n);

/**
 * Fast approximation of erfinv(x) for normal quantile computation.
 */
float apex_erfinv(float x);

/* ─── SpO2 Model ──────────────────────────────────────────────────── */

/**
 * Compute expected SpO2 at a given altitude using the
 * West 2004 altitude-SpO2 regression model.
 *
 * @param altitude_m  Altitude in meters
 * @param age         Age in years
 * @param adapted     1 if patient has altitude adaptation genotype
 * @return Expected SpO2 (%)
 */
float apex_compute_spo2(float altitude_m, float age, int adapted);

/**
 * Batch SpO2 computation for N patients.
 */
void apex_compute_spo2_batch(
    const float* altitudes,
    const float* ages,
    const int*   adapted,
    float*       spo2_out,
    size_t       n
);

#ifdef __cplusplus
}
#endif

#endif /* APEX_SIMD_KERNELS_H */
