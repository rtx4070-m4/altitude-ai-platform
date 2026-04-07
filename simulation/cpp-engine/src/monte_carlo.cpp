/**
 * APEX Simulation Engine — Monte Carlo Altitude Health Simulation
 * 
 * High-performance SIMD-accelerated Monte Carlo simulation for
 * population-level altitude sickness risk estimation.
 * 
 * Compiled with: g++ -O3 -march=native -fopenmp -mavx2 -std=c++20
 */

#include "monte_carlo.hpp"
#include "simd_kernels.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <immintrin.h>   // AVX2 intrinsics
#include <numeric>
#include <omp.h>
#include <random>
#include <vector>
#include <cassert>

namespace apex {

// ─── AMS Logistic Risk Model ──────────────────────────────────────

/**
 * Compute AMS probability vector for N patients.
 * Uses AVX2 SIMD for 8-float-wide parallelism.
 *
 * Model: P(AMS) = sigmoid(β₀ + β₁*altitude + β₂*age + β₃*smoking + ...)
 */
void compute_ams_risk_batch(
    const PatientBatch& patients,
    float* __restrict__ probs_out,
    size_t n
) {
    // Model coefficients (from logistic regression on training data)
    static constexpr float INTERCEPT      = -4.0f;
    static constexpr float COEF_ALTITUDE  =  0.0008f;  // per meter above 2500m
    static constexpr float ALT_THRESHOLD  =  2500.0f;
    static constexpr float COEF_AGE       =  0.015f;   // per year above 40
    static constexpr float AGE_THRESHOLD  =  40.0f;
    static constexpr float COEF_SMOKING   =  0.80f;
    static constexpr float COEF_PRIOR_AMS =  1.20f;
    static constexpr float COEF_ADAPTED   = -1.50f;
    static constexpr float COEF_ACETO     = -0.60f;

#ifdef __AVX2__
    // ── AVX2 SIMD path (8 patients per cycle) ────────────────────
    const __m256 v_intercept    = _mm256_set1_ps(INTERCEPT);
    const __m256 v_coef_alt     = _mm256_set1_ps(COEF_ALTITUDE);
    const __m256 v_alt_thresh   = _mm256_set1_ps(ALT_THRESHOLD);
    const __m256 v_coef_age     = _mm256_set1_ps(COEF_AGE);
    const __m256 v_age_thresh   = _mm256_set1_ps(AGE_THRESHOLD);
    const __m256 v_coef_smoking = _mm256_set1_ps(COEF_SMOKING);
    const __m256 v_coef_prior   = _mm256_set1_ps(COEF_PRIOR_AMS);
    const __m256 v_coef_adapted = _mm256_set1_ps(COEF_ADAPTED);
    const __m256 v_coef_aceto   = _mm256_set1_ps(COEF_ACETO);
    const __m256 v_zero         = _mm256_setzero_ps();
    const __m256 v_one          = _mm256_set1_ps(1.0f);

    const size_t simd_end = (n / 8) * 8;

    for (size_t i = 0; i < simd_end; i += 8) {
        // Load patient data
        __m256 v_alt     = _mm256_loadu_ps(&patients.altitude[i]);
        __m256 v_age     = _mm256_loadu_ps(&patients.age[i]);
        __m256 v_smoking = _mm256_loadu_ps(&patients.smoking[i]);
        __m256 v_prior   = _mm256_loadu_ps(&patients.prior_ams[i]);
        __m256 v_adapted = _mm256_loadu_ps(&patients.adapted[i]);
        __m256 v_aceto   = _mm256_loadu_ps(&patients.acetazolamide[i]);

        // max(0, altitude - 2500)
        __m256 v_alt_excess = _mm256_max_ps(v_zero, _mm256_sub_ps(v_alt, v_alt_thresh));
        // max(0, age - 40)
        __m256 v_age_excess = _mm256_max_ps(v_zero, _mm256_sub_ps(v_age, v_age_thresh));

        // Compute logit
        __m256 logit = v_intercept;
        logit = _mm256_fmadd_ps(v_coef_alt,     v_alt_excess, logit);
        logit = _mm256_fmadd_ps(v_coef_age,     v_age_excess, logit);
        logit = _mm256_fmadd_ps(v_coef_smoking, v_smoking,    logit);
        logit = _mm256_fmadd_ps(v_coef_prior,   v_prior,      logit);
        logit = _mm256_fmadd_ps(v_coef_adapted, v_adapted,    logit);
        logit = _mm256_fmadd_ps(v_coef_aceto,   v_aceto,      logit);

        // sigmoid(x) = 1 / (1 + exp(-x))
        __m256 neg_logit = _mm256_sub_ps(v_zero, logit);
        // Approximate exp with polynomial (Cephes method)
        __m256 exp_neg   = simd_exp_ps(neg_logit);
        __m256 sigmoid   = _mm256_div_ps(v_one, _mm256_add_ps(v_one, exp_neg));

        _mm256_storeu_ps(&probs_out[i], sigmoid);
    }

    // Scalar tail
    for (size_t i = simd_end; i < n; i++) {
        float logit = INTERCEPT
            + COEF_ALTITUDE  * std::max(0.0f, patients.altitude[i] - ALT_THRESHOLD)
            + COEF_AGE       * std::max(0.0f, patients.age[i]      - AGE_THRESHOLD)
            + COEF_SMOKING   * patients.smoking[i]
            + COEF_PRIOR_AMS * patients.prior_ams[i]
            + COEF_ADAPTED   * patients.adapted[i]
            + COEF_ACETO     * patients.acetazolamide[i];
        probs_out[i] = 1.0f / (1.0f + std::exp(-logit));
    }

#else
    // ── Scalar fallback ──────────────────────────────────────────
    for (size_t i = 0; i < n; i++) {
        float logit = INTERCEPT
            + COEF_ALTITUDE  * std::max(0.0f, patients.altitude[i] - ALT_THRESHOLD)
            + COEF_AGE       * std::max(0.0f, patients.age[i]      - AGE_THRESHOLD)
            + COEF_SMOKING   * patients.smoking[i]
            + COEF_PRIOR_AMS * patients.prior_ams[i]
            + COEF_ADAPTED   * patients.adapted[i]
            + COEF_ACETO     * patients.acetazolamide[i];
        probs_out[i] = 1.0f / (1.0f + std::expf(-logit));
    }
#endif
}


// ─── Monte Carlo Simulation ───────────────────────────────────────

MonteCarloResult run_monte_carlo(const MonteCarloConfig& config) {
    const size_t N        = config.n_simulations;
    const float  alt      = config.altitude_m;
    const float  age_min  = static_cast<float>(config.age_range_min);
    const float  age_max  = static_cast<float>(config.age_range_max);

    // Allocate aligned patient batch
    PatientBatch patients;
    patients.altitude.resize(N, alt);
    patients.age.resize(N);
    patients.smoking.resize(N);
    patients.prior_ams.resize(N);
    patients.adapted.resize(N);
    patients.acetazolamide.resize(N);

    // ── Parallel random patient generation ───────────────────────
    #pragma omp parallel
    {
        const int   tid  = omp_get_thread_num();
        const int   nt   = omp_get_num_threads();
        const size_t lo  = static_cast<size_t>(tid)       * N / nt;
        const size_t hi  = static_cast<size_t>(tid + 1)   * N / nt;

        std::mt19937 rng(config.seed + static_cast<uint32_t>(tid));
        std::uniform_real_distribution<float> uni(0.0f, 1.0f);
        std::uniform_real_distribution<float> age_dist(age_min, age_max);

        for (size_t i = lo; i < hi; i++) {
            patients.age[i]            = age_dist(rng);
            patients.smoking[i]        = (uni(rng) < 0.20f) ? 1.0f : 0.0f;
            patients.prior_ams[i]      = (uni(rng) < 0.25f) ? 1.0f : 0.0f;
            patients.adapted[i]        = (uni(rng) < 0.12f) ? 1.0f : 0.0f;  // Tibetan/Andean freq
            patients.acetazolamide[i]  = (uni(rng) < config.acetazolamide_fraction) ? 1.0f : 0.0f;
        }
    }

    // ── SIMD risk computation ─────────────────────────────────────
    std::vector<float> probs(N);
    compute_ams_risk_batch(patients, probs.data(), N);

    // ── Add noise (parameter uncertainty) ────────────────────────
    #pragma omp parallel
    {
        const int tid = omp_get_thread_num();
        const int nt  = omp_get_num_threads();
        std::mt19937 rng(config.seed + 10000u + static_cast<uint32_t>(tid));
        std::normal_distribution<float> noise(0.0f, 0.1f);

        const size_t lo = static_cast<size_t>(tid)     * N / nt;
        const size_t hi = static_cast<size_t>(tid + 1) * N / nt;
        for (size_t i = lo; i < hi; i++) {
            float noisy = probs[i] + noise(rng);
            probs[i] = std::clamp(noisy, 0.0f, 1.0f);
        }
    }

    // ── Compute statistics ────────────────────────────────────────
    std::vector<float> sorted_probs = probs;
    std::sort(sorted_probs.begin(), sorted_probs.end());

    const double mean = std::reduce(sorted_probs.begin(), sorted_probs.end(), 0.0f) / static_cast<float>(N);
    const float median = sorted_probs[N / 2];
    const float p5    = sorted_probs[static_cast<size_t>(N * 0.05)];
    const float p25   = sorted_probs[static_cast<size_t>(N * 0.25)];
    const float p75   = sorted_probs[static_cast<size_t>(N * 0.75)];
    const float p95   = sorted_probs[static_cast<size_t>(N * 0.95)];

    float variance = 0.0f;
    for (auto p : probs) variance += (p - mean) * (p - mean);
    variance /= static_cast<float>(N);
    const float stddev = std::sqrt(variance);

    const float high_risk_pct = 100.0f *
        static_cast<float>(std::count_if(probs.begin(), probs.end(), [](float p) { return p > 0.5f; })) / N;

    // Bootstrap CI (2000 resamples)
    std::vector<float> boot_means(2000);
    {
        std::mt19937 rng(config.seed + 99999u);
        std::uniform_int_distribution<size_t> idx_dist(0, N - 1);
        for (auto& bm : boot_means) {
            double sum = 0.0;
            for (size_t k = 0; k < N; k++) sum += sorted_probs[idx_dist(rng)];
            bm = static_cast<float>(sum / N);
        }
        std::sort(boot_means.begin(), boot_means.end());
    }

    MonteCarloResult result;
    result.n_simulations    = N;
    result.altitude_m       = alt;
    result.mean_risk        = static_cast<float>(mean);
    result.median_risk      = median;
    result.std_risk         = stddev;
    result.p5               = p5;
    result.p25              = p25;
    result.p75              = p75;
    result.p95              = p95;
    result.ci95_low         = boot_means[50];
    result.ci95_high        = boot_means[1950];
    result.high_risk_pct    = high_risk_pct;
    result.probs            = std::move(probs);

    return result;
}

} // namespace apex
