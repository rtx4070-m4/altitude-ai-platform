/**
 * APEX Simulation — SIMD Scalar Kernel Implementations (C99)
 */

#include "simd_kernels.h"

#include <math.h>
#include <float.h>
#include <string.h>
#include <stdlib.h>

/* ─── Log-sum-exp ─────────────────────────────────────────────── */

float apex_log_sum_exp(const float* x, size_t n) {
    if (n == 0) return -FLT_MAX;

    /* Find max for numerical stability */
    float xmax = x[0];
    for (size_t i = 1; i < n; i++)
        if (x[i] > xmax) xmax = x[i];

    float sum = 0.0f;
    for (size_t i = 0; i < n; i++)
        sum += expf(x[i] - xmax);

    return xmax + logf(sum);
}

/* ─── Clip ────────────────────────────────────────────────────── */

void apex_clip_f32(float* arr, size_t n, float lo, float hi) {
    for (size_t i = 0; i < n; i++) {
        if      (arr[i] < lo) arr[i] = lo;
        else if (arr[i] > hi) arr[i] = hi;
    }
}

/* ─── Dot product ─────────────────────────────────────────────── */

float apex_dot_product(const float* a, const float* b, size_t n) {
    double sum = 0.0;
    for (size_t i = 0; i < n; i++)
        sum += (double)a[i] * (double)b[i];
    return (float)sum;
}

/* ─── erfinv approximation (Winitzki 2008) ───────────────────── */

float apex_erfinv(float x) {
    const float a = 0.147f;
    float ln1mx2  = logf(1.0f - x * x);
    float c       = 2.0f / (3.14159265f * a) + ln1mx2 / 2.0f;
    float result  = sqrtf(sqrtf(c * c - ln1mx2 / a) - c);
    return (x < 0.0f) ? -result : result;
}

/* ─── SpO2 Model ──────────────────────────────────────────────── */

float apex_compute_spo2(float altitude_m, float age, int adapted) {
    /* West (2004) empirical model, modified for age and adaptation */
    float base = 99.0f - altitude_m * 0.0018f;

    /* Age correction: SpO2 decreases ~0.03% per year above 30 */
    if (age > 30.0f)
        base -= (age - 30.0f) * 0.03f;

    /* Adaptation bonus: Tibetan/Andean EPAS1 variant */
    if (adapted)
        base += 2.5f;

    if (base > 100.0f) base = 100.0f;
    if (base <  60.0f) base =  60.0f;

    return base;
}

void apex_compute_spo2_batch(
    const float* altitudes,
    const float* ages,
    const int*   adapted,
    float*       spo2_out,
    size_t       n
) {
    for (size_t i = 0; i < n; i++)
        spo2_out[i] = apex_compute_spo2(altitudes[i], ages[i], adapted[i]);
}
