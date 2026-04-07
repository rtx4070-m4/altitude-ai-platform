# APEX Health AI Platform — Julia ODE Simulation Engine
# Pharmacokinetic and physiological modeling using DifferentialEquations.jl

using DifferentialEquations
using Optim
using Statistics
using JSON3
using Printf
using Dates

# ─── Pharmacokinetic Two-Compartment Model ────────────────────────
"""
Two-compartment PK model for acetazolamide (AMS prophylaxis drug).
dC1/dt = -k12*C1 + k21*C2 - ke*C1 + ka*A
dC2/dt =  k12*C1 - k21*C2
dA/dt  = -ka*A    (absorption compartment)

Parameters:
  ka  = absorption rate constant (h⁻¹)
  k12 = transfer rate central→peripheral (h⁻¹)
  k21 = transfer rate peripheral→central (h⁻¹)
  ke  = elimination rate constant (h⁻¹)
  V1  = central compartment volume (L)
"""
function two_compartment_pk!(du, u, p, t)
    C1, C2, A = u
    ka, k12, k21, ke, V1 = p

    du[1] = ka * A / V1 - (k12 + ke) * C1 + k21 * C2   # Central compartment
    du[2] = k12 * C1 - k21 * C2                           # Peripheral compartment
    du[3] = -ka * A                                        # Absorption depot
end

"""Run a two-compartment PK simulation for acetazolamide."""
function simulate_acetazolamide_pk(;
    dose_mg     = 250.0,
    weight_kg   = 70.0,
    duration_h  = 48.0,
    altitude_m  = 4000.0,
    n_doses     = 2,         # Twice daily
    dosing_interval_h = 12.0,
)
    # Population PK parameters (adjusted for altitude hypoxia)
    altitude_factor = 1.0 + max(0, (altitude_m - 2000) / 20000)  # Modest altitude effect
    ka  = 0.38 * altitude_factor   # h⁻¹ — slightly faster absorption at altitude
    k12 = 0.10
    k21 = 0.07
    ke  = 0.12 / altitude_factor   # Reduced clearance at altitude
    V1  = 0.55 * weight_kg         # L (weight-normalized volume)

    params = [ka, k12, k21, ke, V1]

    # Dose in mg/L (concentration in central compartment after bolus to depot)
    dose_conc = dose_mg / V1  # mg/L

    # Set up dosing events
    dose_times = [i * dosing_interval_h for i in 0:(n_doses - 1)]
    cb_list = []
    for t_dose in dose_times
        cb = PresetTimeCallback([t_dose], (integrator) -> integrator.u[3] += dose_mg)
        push!(cb_list, cb)
    end
    cbs = CallbackSet(cb_list...)

    # Initial conditions: [C1, C2, A]
    u0    = [0.0, 0.0, 0.0]
    tspan = (0.0, duration_h)

    prob  = ODEProblem(two_compartment_pk!, u0, tspan, params, callback=cbs)
    sol   = solve(prob, Tsit5(), saveat=0.25, abstol=1e-8, reltol=1e-6)

    # Extract results
    times       = sol.t
    C_central   = [max(0.0, sol[1, i]) for i in 1:length(times)]
    C_peripheral= [max(0.0, sol[2, i]) for i in 1:length(times)]

    # Therapeutic window: 4–12 mg/L (plasma equivalent)
    plasma_scaling = 0.85  # Plasma-to-blood ratio
    C_plasma    = C_central .* plasma_scaling

    above_mic     = count(x -> x >= 4.0, C_plasma)
    below_toxic   = count(x -> x < 12.0, C_plasma)
    time_in_window = (count(x -> 4.0 <= x < 12.0, C_plasma) / length(C_plasma)) * 100.0

    return Dict(
        "model"             => "two_compartment_pk",
        "drug"              => "acetazolamide",
        "dose_mg"           => dose_mg,
        "weight_kg"         => weight_kg,
        "altitude_m"        => altitude_m,
        "parameters"        => Dict("ka"=>ka, "k12"=>k12, "k21"=>k21, "ke"=>ke, "V1"=>V1),
        "times_h"           => times,
        "C_central_mg_L"    => C_central,
        "C_plasma_mg_L"     => C_plasma,
        "C_peripheral_mg_L" => C_peripheral,
        "Cmax"              => maximum(C_plasma),
        "Cmin"              => minimum(filter(x -> x > 0.01, C_plasma)),
        "AUC_mg_h_L"        => trapz(times, C_plasma),
        "t_half_h"          => log(2) / ke,
        "time_in_window_pct"=> time_in_window,
        "n_timepoints"      => length(times),
    )
end


# ─── Altitude Acclimatization ODE Model ──────────────────────────
"""
Three-compartment model for high-altitude acclimatization dynamics.

State variables:
  V  = ventilation rate (relative to sea level = 1.0)
  H  = hematocrit / hemoglobin adaptation (relative)
  S  = SpO2 (fraction)
  E  = erythropoietin (EPO) signal (relative units)

dV/dt = α_V * (S_target - S) - β_V * (V - V_base)
dH/dt = α_H * max(0, E - E_base) - β_H * (H - H_base)
dS/dt = f_SpO2(V, H, altitude) — instantaneous (quasi-static)
dE/dt = α_E * max(0, S_target - S) - β_E * (E - E_base)
"""
function acclimatization_ode!(du, u, p, t)
    V, H, E = u  # ventilation, hematocrit factor, EPO
    altitude_m, V_base, H_base, E_base, S_target = p

    # Rate constants (empirically calibrated to altitude physiology)
    α_V = 0.8
    β_V = 0.3
    α_H = 0.02
    β_H = 0.005
    α_E = 1.2
    β_E = 0.4

    # SpO2 model (Fick + altitude)
    pO2_inspired = 0.2095 * (101.325 - 0.0065 * altitude_m)^5.256 / 101.325  # fraction
    SpO2         = 1.0 / (1.0 + exp(-(pO2_inspired * V * H * 50 - 25)))
    SpO2         = clamp(SpO2, 0.60, 1.0)

    error_S = S_target - SpO2

    du[1] = α_V * max(0.0, error_S) - β_V * (V - V_base)  # Ventilation compensates hypoxia
    du[2] = α_H * max(0.0, E - E_base) - β_H * (H - H_base)  # Hematocrit adapts to EPO
    du[3] = α_E * max(0.0, error_S) - β_E * (E - E_base)     # EPO responds to hypoxia
end

function simulate_acclimatization(;
    altitude_m    = 4500.0,
    duration_days = 30,
    adapted       = false,   # Tibetan/Andean genetic adaptation
)
    V_base  = adapted ? 1.05 : 1.0
    H_base  = adapted ? 1.10 : 1.0
    E_base  = adapted ? 1.20 : 1.0
    S_target = 0.92  # Target SpO2

    params = [altitude_m, V_base, H_base, E_base, S_target]
    u0     = [V_base, H_base, E_base]
    tspan  = (0.0, Float64(duration_days))

    prob = ODEProblem(acclimatization_ode!, u0, tspan, params)
    sol  = solve(prob, Tsit5(), saveat=0.5, abstol=1e-8, reltol=1e-6)

    times = sol.t
    V_traj = [sol[1, i] for i in 1:length(times)]
    H_traj = [sol[2, i] for i in 1:length(times)]
    E_traj = [sol[3, i] for i in 1:length(times)]

    # Compute SpO2 trajectory
    SpO2_traj = Float64[]
    for (i, t) in enumerate(times)
        pO2 = 0.2095 * (101.325 - 0.0065 * altitude_m)^5.256 / 101.325
        S   = clamp(1.0 / (1.0 + exp(-(pO2 * V_traj[i] * H_traj[i] * 50 - 25))), 0.60, 1.0)
        push!(SpO2_traj, S)
    end

    return Dict(
        "model"              => "acclimatization_ode",
        "altitude_m"         => altitude_m,
        "duration_days"      => duration_days,
        "adapted"            => adapted,
        "days"               => times,
        "ventilation"        => V_traj,
        "hematocrit_factor"  => H_traj,
        "epo_factor"         => E_traj,
        "SpO2"               => SpO2_traj,
        "SpO2_initial"       => SpO2_traj[1],
        "SpO2_final"         => SpO2_traj[end],
        "acclimatization_time_days" => findfirst(x -> x >= 0.90, SpO2_traj),
        "steady_state_SpO2"  => mean(SpO2_traj[max(1,end-10):end]),
    )
end


# ─── Monte Carlo Simulation ───────────────────────────────────────
"""
Monte Carlo population simulation for altitude sickness risk.
Runs N individual patient trajectories with parameter uncertainty.
"""
function monte_carlo_ams_risk(;
    n_simulations = 1000,
    altitude_m    = 4000.0,
    age_range     = (25, 65),
    seed          = 42,
)
    results = Float64[]

    for i in 1:n_simulations
        # Random patient parameters
        age         = rand(age_range[1]:age_range[2])
        adapted     = rand() < 0.15  # 15% genetically adapted
        smoking     = rand() < 0.20
        prior_ams   = rand() < 0.25

        # Logistic model for AMS
        logit = -4.0 + 0.0008 * max(0, altitude_m - 2500) +
                0.015 * max(0, age - 40) +
                (smoking ? 0.8 : 0.0) +
                (prior_ams ? 1.2 : 0.0) +
                (adapted ? -1.5 : 0.0) +
                randn() * 0.3

        prob = 1.0 / (1.0 + exp(-logit))
        push!(results, prob)
    end

    # Bootstrap confidence intervals
    bootstrap_means = [mean(sample(results, length(results), replace=true)) for _ in 1:2000]
    sort!(bootstrap_means)

    return Dict(
        "model"         => "monte_carlo_ams",
        "n_simulations" => n_simulations,
        "altitude_m"    => altitude_m,
        "mean_risk"     => mean(results),
        "median_risk"   => median(results),
        "std_risk"      => std(results),
        "p5"            => quantile(results, 0.05),
        "p25"           => quantile(results, 0.25),
        "p75"           => quantile(results, 0.75),
        "p95"           => quantile(results, 0.95),
        "ci95_low"      => bootstrap_means[50],
        "ci95_high"     => bootstrap_means[1950],
        "high_risk_pct" => 100.0 * count(x -> x > 0.5, results) / n_simulations,
    )
end


# ─── Utility: Trapezoidal Integration ─────────────────────────────
function trapz(x::AbstractVector, y::AbstractVector)
    n = length(x)
    @assert n == length(y) "Vectors must be same length"
    area = 0.0
    for i in 2:n
        area += 0.5 * (y[i] + y[i-1]) * (x[i] - x[i-1])
    end
    return area
end

function sample(v::AbstractVector, n::Int; replace=true)
    if replace
        return [v[rand(1:length(v))] for _ in 1:n]
    else
        return v[randperm(length(v))[1:n]]
    end
end


# ─── Main: Run all simulations and output JSON ────────────────────
function run_all_simulations(; output_file="simulation_results.json")
    println("APEX Julia Simulation Engine v1.0")
    println("=" ^ 50)

    results = Dict{String, Any}()

    # 1. PK Simulation
    println("\n[1/3] Running acetazolamide PK simulation...")
    t1 = time()
    pk_result = simulate_acetazolamide_pk(
        dose_mg    = 250.0,
        weight_kg  = 70.0,
        altitude_m = 4200.0,
        n_doses    = 4,
    )
    elapsed1 = time() - t1
    @printf "    Cmax = %.2f mg/L | AUC = %.1f mg·h/L | t½ = %.1f h | Time in window = %.1f%% [%.3fs]\n" pk_result["Cmax"] pk_result["AUC_mg_h_L"] pk_result["t_half_h"] pk_result["time_in_window_pct"] elapsed1
    results["pk_simulation"] = pk_result

    # 2. Acclimatization ODE
    println("\n[2/3] Simulating high-altitude acclimatization...")
    t2 = time()
    accl_adapted = simulate_acclimatization(altitude_m=4500.0, duration_days=30, adapted=true)
    accl_naive   = simulate_acclimatization(altitude_m=4500.0, duration_days=30, adapted=false)
    elapsed2 = time() - t2
    @printf "    Naive: SpO2 %.1f%% → %.1f%% | Adapted: SpO2 %.1f%% → %.1f%% [%.3fs]\n" (accl_naive["SpO2_initial"]*100) (accl_naive["SpO2_final"]*100) (accl_adapted["SpO2_initial"]*100) (accl_adapted["SpO2_final"]*100) elapsed2
    results["acclimatization_naive"]   = accl_naive
    results["acclimatization_adapted"] = accl_adapted

    # 3. Monte Carlo
    println("\n[3/3] Monte Carlo AMS risk simulation (n=1000)...")
    t3 = time()
    mc_4000 = monte_carlo_ams_risk(altitude_m=4000.0, n_simulations=1000)
    mc_5500 = monte_carlo_ams_risk(altitude_m=5500.0, n_simulations=1000)
    elapsed3 = time() - t3
    @printf "    4000m: mean risk = %.1f%% (95CI: %.1f-%.1f%%) [%.3fs]\n" (mc_4000["mean_risk"]*100) (mc_4000["ci95_low"]*100) (mc_4000["ci95_high"]*100) elapsed3
    @printf "    5500m: mean risk = %.1f%% (95CI: %.1f-%.1f%%)\n" (mc_5500["mean_risk"]*100) (mc_5500["ci95_low"]*100) (mc_5500["ci95_high"]*100)
    results["monte_carlo_4000m"] = mc_4000
    results["monte_carlo_5500m"] = mc_5500

    # Save results
    results["metadata"] = Dict(
        "generated_at" => string(now()),
        "julia_version" => string(VERSION),
        "engine_version" => "1.0.0",
    )

    open(output_file, "w") do f
        JSON3.pretty(f, results)
    end
    println("\n✓ Results saved to: $output_file")

    return results
end

# Run if executed directly
if abspath(PROGRAM_FILE) == @__FILE__
    run_all_simulations(output_file="simulation_results.json")
end
