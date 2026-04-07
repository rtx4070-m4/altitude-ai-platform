/**
 * APEX Simulation Engine — CLI Entry Point
 *
 * Usage:
 *   apex_sim --mode monte_carlo --altitude 4500 --n 10000
 *   apex_sim --mode runge_kutta --patient patient.json
 *   apex_sim --help
 */

#include "monte_carlo.hpp"
#include "runge_kutta.hpp"
#include "simd_kernels.h"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <fstream>
#include <omp.h>

using namespace apex;
using Clock = std::chrono::high_resolution_clock;

static void print_usage(const char* prog) {
    std::fprintf(stderr,
        "APEX Simulation Engine v1.0.0\n\n"
        "Usage:\n"
        "  %s --mode <mode> [options]\n\n"
        "Modes:\n"
        "  monte_carlo   Monte Carlo AMS risk simulation\n"
        "  runge_kutta   ODE pharmacokinetic simulation\n"
        "  spo2_batch    Batch SpO2 computation\n\n"
        "Options:\n"
        "  --altitude <m>       Altitude in meters (default: 4000)\n"
        "  --n <count>          Number of simulations (default: 10000)\n"
        "  --age-min <years>    Minimum age (default: 18)\n"
        "  --age-max <years>    Maximum age (default: 75)\n"
        "  --threads <n>        Number of OpenMP threads (default: auto)\n"
        "  --output <file>      Output JSON file (default: stdout)\n"
        "  --seed <int>         RNG seed (default: 42)\n"
        "  --aceto-fraction <f> Fraction on acetazolamide prophylaxis (default: 0.45)\n"
        "\n",
        prog
    );
}

struct CliArgs {
    std::string mode       = "monte_carlo";
    float       altitude   = 4000.0f;
    size_t      n          = 10000;
    int         age_min    = 18;
    int         age_max    = 75;
    int         threads    = 0;   // 0 = auto
    std::string output     = "";
    uint32_t    seed       = 42;
    float       aceto_frac = 0.45f;
};

static CliArgs parse_args(int argc, char** argv) {
    CliArgs a;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--help") || !strcmp(argv[i], "-h")) {
            print_usage(argv[0]);
            std::exit(0);
        } else if (!strcmp(argv[i], "--mode")      && i+1 < argc) a.mode       = argv[++i];
        else if   (!strcmp(argv[i], "--altitude")  && i+1 < argc) a.altitude   = std::stof(argv[++i]);
        else if   (!strcmp(argv[i], "--n")         && i+1 < argc) a.n          = (size_t)std::stoul(argv[++i]);
        else if   (!strcmp(argv[i], "--age-min")   && i+1 < argc) a.age_min    = std::stoi(argv[++i]);
        else if   (!strcmp(argv[i], "--age-max")   && i+1 < argc) a.age_max    = std::stoi(argv[++i]);
        else if   (!strcmp(argv[i], "--threads")   && i+1 < argc) a.threads    = std::stoi(argv[++i]);
        else if   (!strcmp(argv[i], "--output")    && i+1 < argc) a.output     = argv[++i];
        else if   (!strcmp(argv[i], "--seed")      && i+1 < argc) a.seed       = (uint32_t)std::stoul(argv[++i]);
        else if   (!strcmp(argv[i], "--aceto-fraction") && i+1 < argc) a.aceto_frac = std::stof(argv[++i]);
        else {
            std::fprintf(stderr, "Unknown argument: %s\n", argv[i]);
            print_usage(argv[0]);
            std::exit(1);
        }
    }
    return a;
}

int main(int argc, char** argv) {
    CliArgs args = parse_args(argc, argv);

    if (args.threads > 0)
        omp_set_num_threads(args.threads);

    std::fprintf(stderr, "APEX Simulation Engine\n");
    std::fprintf(stderr, "  mode=%s  altitude=%.0fm  n=%zu  threads=%d\n\n",
                 args.mode.c_str(), args.altitude, args.n,
                 omp_get_max_threads());

    auto t0 = Clock::now();

    /* ── Monte Carlo ─────────────────────────────────────────── */
    if (args.mode == "monte_carlo") {
        MonteCarloConfig cfg;
        cfg.n_simulations         = args.n;
        cfg.altitude_m            = args.altitude;
        cfg.age_range_min         = args.age_min;
        cfg.age_range_max         = args.age_max;
        cfg.seed                  = args.seed;
        cfg.acetazolamide_fraction = args.aceto_frac;

        MonteCarloResult result = run_monte_carlo(cfg);

        auto dt_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
            Clock::now() - t0).count();

        std::string json =
            "{\n"
            "  \"model\": \"monte_carlo_ams\",\n"
            "  \"altitude_m\": "      + std::to_string((int)args.altitude) + ",\n"
            "  \"n_simulations\": "   + std::to_string(result.n_simulations) + ",\n"
            "  \"mean_risk\": "       + std::to_string(result.mean_risk) + ",\n"
            "  \"median_risk\": "     + std::to_string(result.median_risk) + ",\n"
            "  \"std_risk\": "        + std::to_string(result.std_risk) + ",\n"
            "  \"p5\": "              + std::to_string(result.p5) + ",\n"
            "  \"p25\": "             + std::to_string(result.p25) + ",\n"
            "  \"p75\": "             + std::to_string(result.p75) + ",\n"
            "  \"p95\": "             + std::to_string(result.p95) + ",\n"
            "  \"ci95_low\": "        + std::to_string(result.ci95_low) + ",\n"
            "  \"ci95_high\": "       + std::to_string(result.ci95_high) + ",\n"
            "  \"high_risk_pct\": "   + std::to_string(result.high_risk_pct) + ",\n"
            "  \"elapsed_ms\": "      + std::to_string(dt_ms) + "\n"
            "}\n";

        if (args.output.empty()) {
            std::cout << json;
        } else {
            std::ofstream f(args.output);
            f << json;
            std::fprintf(stderr, "Results written to: %s\n", args.output.c_str());
        }

        std::fprintf(stderr, "Simulation complete in %ldms\n", dt_ms);
        std::fprintf(stderr, "  Mean AMS risk at %.0fm: %.1f%%\n",
                     args.altitude, result.mean_risk * 100.0f);
        std::fprintf(stderr, "  High risk (>50%%): %.1f%% of population\n",
                     result.high_risk_pct);
    }

    /* ── SpO2 batch ──────────────────────────────────────────── */
    else if (args.mode == "spo2_batch") {
        const size_t N = args.n;
        std::vector<float> altitudes(N, args.altitude);
        std::vector<float> ages(N);
        std::vector<int>   adapted(N);
        std::vector<float> spo2_out(N);

        /* Fill with example population */
        for (size_t i = 0; i < N; i++) {
            ages[i]    = 25.0f + (float)(i % 55);
            adapted[i] = (i % 8 == 0) ? 1 : 0;
        }

        apex_compute_spo2_batch(altitudes.data(), ages.data(), adapted.data(), spo2_out.data(), N);

        double sum = 0.0;
        float  mn  = 100.0f, mx = 0.0f;
        for (size_t i = 0; i < N; i++) {
            sum += spo2_out[i];
            if (spo2_out[i] < mn) mn = spo2_out[i];
            if (spo2_out[i] > mx) mx = spo2_out[i];
        }

        auto dt_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
            Clock::now() - t0).count();

        std::fprintf(stdout,
            "{\n  \"mode\": \"spo2_batch\",\n"
            "  \"n\": %zu,\n"
            "  \"altitude_m\": %.0f,\n"
            "  \"mean_spo2\": %.2f,\n"
            "  \"min_spo2\": %.2f,\n"
            "  \"max_spo2\": %.2f,\n"
            "  \"elapsed_ms\": %ld\n}\n",
            N, args.altitude, sum / N, mn, mx, dt_ms);
    }

    else {
        std::fprintf(stderr, "Unknown mode: %s\n", args.mode.c_str());
        print_usage(argv[0]);
        return 1;
    }

    return 0;
}
