#pragma once
/**
 * APEX Simulation Engine — Monte Carlo Declarations
 */

#include <cstdint>
#include <vector>

namespace apex {

struct PatientBatch {
    std::vector<float> altitude;
    std::vector<float> age;
    std::vector<float> smoking;
    std::vector<float> prior_ams;
    std::vector<float> adapted;
    std::vector<float> acetazolamide;
};

struct MonteCarloConfig {
    size_t   n_simulations          = 10000;
    float    altitude_m             = 4000.0f;
    int      age_range_min          = 18;
    int      age_range_max          = 75;
    uint32_t seed                   = 42;
    float    acetazolamide_fraction = 0.45f;
};

struct MonteCarloResult {
    size_t            n_simulations;
    float             altitude_m;
    float             mean_risk;
    float             median_risk;
    float             std_risk;
    float             p5, p25, p75, p95;
    float             ci95_low, ci95_high;
    float             high_risk_pct;
    std::vector<float> probs;
};

void compute_ams_risk_batch(
    const PatientBatch& patients,
    float* __restrict__ probs_out,
    size_t n
);

MonteCarloResult run_monte_carlo(const MonteCarloConfig& config);

} // namespace apex
