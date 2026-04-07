"""
APEX Health AI - Julia Scientific Computing Module
High-performance numerical simulation of altitude physiology
"""

using DifferentialEquations
using Plots
using Statistics
using LinearAlgebra
using Distributions
using DataFrames
using CSV
using JSON
using Dates
using Printf
using Random

Random.seed!(42)

println("=" ^ 60)
println("APEX Health AI - Julia Altitude Physiology Simulator")
println("=" ^ 60)

# =========================================================
# 1. OXYGEN TRANSPORT MODEL (ODEs)
# =========================================================
"""
    oxygen_transport!(du, u, p, t)

Physiological ODE system for oxygen transport at altitude.
State variables:
  u[1] = PaO2 (arterial O2 partial pressure, mmHg)
  u[2] = SaO2 (arterial O2 saturation, fraction)
  u[3] = Hemoglobin (g/dL)
  u[4] = EPO (mIU/mL)
  u[5] = 2,3-DPG (μmol/gHb)
  u[6] = HIF1A (fold change)
"""
function oxygen_transport!(du, u, p, t)
    PaO2, SaO2, Hgb, EPO, DPG, HIF1A = u
    altitude_m, FiO2_supplemental = p
    
    # Barometric pressure at altitude (Haldane equation)
    Pb = 760.0 * exp(-0.0000365 * altitude_m)
    
    # Inspired O2 partial pressure (with supplemental)
    FiO2 = 0.2093 + FiO2_supplemental
    PiO2 = FiO2 * (Pb - 47.0)  # subtract water vapor pressure
    
    # Alveolar PO2 (alveolar gas equation)
    PaCO2 = 40.0 - altitude_m * 0.003  # hyperventilation at altitude
    PAO2 = PiO2 - PaCO2 / 0.8
    
    # Oxygen-hemoglobin dissociation curve (Hill equation with Bohr effect)
    P50 = 26.3 * exp(0.048 * (DPG - 13.0))  # DPG shifts P50
    n_hill = 2.7
    target_SaO2 = (PAO2^n_hill) / (P50^n_hill + PAO2^n_hill)
    
    # HIF1A stabilization at hypoxia
    target_HIF = 1.0 + max(0.0, (40.0 - PaO2) / 40.0) * 4.0
    
    # EPO response to HIF1A
    target_EPO = 12.0 * HIF1A^1.5
    
    # Hemoglobin synthesis driven by EPO
    target_Hgb = 13.5 + (EPO - 12.0) * 0.1
    
    # Time constants (hours)
    τ_SaO2 = 0.05
    τ_HIF  = 2.0
    τ_EPO  = 6.0
    τ_Hgb  = 72.0  # days-scale response
    τ_DPG  = 8.0
    
    # Differential equations
    du[1] = (PAO2 - PaO2) / 0.1
    du[2] = (target_SaO2 - SaO2) / τ_SaO2
    du[3] = (target_Hgb - Hgb) / τ_Hgb
    du[4] = (target_EPO - EPO) / τ_EPO
    du[5] = (15.0 - DPG + PaO2 < 60 ? 3.0 : 0.0) / τ_DPG  # 2,3-DPG increases in hypoxia
    du[6] = (target_HIF - HIF1A) / τ_HIF
end

"""Simulate altitude acclimatization over time"""
function simulate_acclimatization(altitude_m::Float64, duration_hours::Float64 = 168.0)
    # Initial conditions at sea level
    u0 = [98.0, 0.97, 14.5, 12.0, 13.0, 1.0]  # PaO2, SaO2, Hgb, EPO, DPG, HIF1A
    
    p = (altitude_m, 0.0)  # no supplemental O2
    tspan = (0.0, duration_hours)
    
    prob = ODEProblem(oxygen_transport!, u0, tspan, p)
    sol = solve(prob, Tsit5(), saveat=1.0, reltol=1e-8, abstol=1e-8)
    
    return sol
end

println("\n--- Oxygen Transport ODE Simulation ---")
altitudes = [1000.0, 2500.0, 3500.0, 4500.0, 5500.0]

for alt in altitudes
    sol = simulate_acclimatization(alt, 168.0)
    final = sol.u[end]
    @printf("Alt: %5.0f m | PaO2: %5.1f mmHg | SaO2: %5.1f%% | Hgb: %4.1f g/dL | EPO: %5.1f mIU/mL | HIF1A: %.2fx\n",
            alt, final[1], final[2]*100, final[3], final[4], final[6])
end

# =========================================================
# 2. MONTE CARLO AMS RISK SIMULATION
# =========================================================
println("\n--- Monte Carlo AMS Risk Simulation ---")

"""
Monte Carlo simulation for population-level AMS risk estimation
"""
function monte_carlo_ams_risk(
    altitude_m::Float64,
    n_simulations::Int = 10_000;
    age_dist = Normal(38, 15),
    spo2_noise = Normal(0, 2)
)
    ams_count = 0
    total_risk_scores = Float64[]
    
    for _ in 1:n_simulations
        age = clamp(rand(age_dist), 18, 80)
        spo2 = clamp(95 - altitude_m * 0.003 + rand(spo2_noise), 70, 100)
        hemoglobin = clamp(14.5 + altitude_m * 0.001 + randn() * 1.5, 10, 22)
        prev_ams = rand() < 0.25
        birth_alt = rand([0.0, 1500.0, 3000.0, 4000.0])
        
        # Risk model
        altitude_factor = max(0, (altitude_m - 2500) / 6350)
        spo2_factor = max(0, (100 - spo2) / 20)
        age_factor = min(1.0, age / 70)
        
        risk = 0.35 * altitude_factor + 0.30 * spo2_factor + 0.20 * age_factor
        risk *= prev_ams ? 1.4 : 1.0
        risk *= birth_alt > 2500 ? 0.75 : 1.0
        risk = clamp(risk, 0.0, 1.0)
        
        push!(total_risk_scores, risk)
        ams_count += rand() < risk ? 1 : 0
    end
    
    return (
        prevalence = ams_count / n_simulations,
        mean_risk = mean(total_risk_scores),
        std_risk = std(total_risk_scores),
        percentiles = quantile(total_risk_scores, [0.05, 0.25, 0.50, 0.75, 0.95]),
        ci_95 = (
            ams_count/n_simulations - 1.96*sqrt((ams_count/n_simulations)*(1-ams_count/n_simulations)/n_simulations),
            ams_count/n_simulations + 1.96*sqrt((ams_count/n_simulations)*(1-ams_count/n_simulations)/n_simulations)
        )
    )
end

results_mc = Dict()
for alt in [1500.0, 2500.0, 3500.0, 4500.0, 5500.0]
    r = monte_carlo_ams_risk(alt, 100_000)
    results_mc[alt] = r
    @printf("Alt: %5.0f m | AMS prevalence: %5.1f%% [%.1f%%-%.1f%%] | Mean risk: %.3f ± %.3f\n",
            alt, r.prevalence*100, r.ci_95[1]*100, r.ci_95[2]*100, r.mean_risk, r.std_risk)
end

# =========================================================
# 3. HEMOGLOBIN-ALTITUDE OPTIMIZATION 
# =========================================================
println("\n--- Hemoglobin Optimization Model ---")

"""
Compute optimal hemoglobin for given altitude using DO2 maximization
"""
function optimal_hemoglobin(altitude_m::Float64)
    # O2 delivery: DO2 = CO * CaO2 = CO * (Hgb * 1.34 * SaO2 + 0.003*PaO2)
    # CO decreases with high viscosity (high Hgb)
    
    Pb = 760.0 * exp(-0.0000365 * altitude_m)
    PaO2 = max(35.0, 0.2093 * (Pb - 47.0) * 0.9)
    SaO2 = PaO2^2.7 / (26.3^2.7 + PaO2^2.7)
    
    best_hgb = 14.5
    best_do2 = -Inf
    
    for hgb in 10.0:0.1:22.0
        viscosity_factor = 1.0 - (hgb - 14.5) * 0.02
        CO = 5.0 * max(0.5, viscosity_factor)  # cardiac output L/min
        CaO2 = hgb * 1.34 * SaO2 + 0.003 * PaO2
        DO2 = CO * CaO2 * 10  # mL/min
        if DO2 > best_do2
            best_do2 = DO2
            best_hgb = hgb
        end
    end
    
    return (optimal_hgb = best_hgb, max_do2 = best_do2, sao2 = SaO2 * 100, pao2 = PaO2)
end

println("Altitude | Optimal Hgb | Max DO2 | SaO2 | PaO2")
println("-" ^ 55)
for alt in 0:500:5500
    opt = optimal_hemoglobin(Float64(alt))
    @printf("%7d m | %10.1f | %7.1f | %5.1f%% | %5.1f mmHg\n",
            alt, opt.optimal_hgb, opt.max_do2, opt.sao2, opt.pao2)
end

# =========================================================
# 4. BAYESIAN RISK MODEL
# =========================================================
println("\n--- Bayesian AMS Risk Estimation ---")

"""
Bayesian update of AMS risk with streaming observations
"""
mutable struct BayesianAMSModel
    alpha::Float64  # Beta distribution alpha parameter
    beta::Float64   # Beta distribution beta parameter
    n_obs::Int
end

function update_bayes!(model::BayesianAMSModel, ams_positive::Bool)
    if ams_positive
        model.alpha += 1
    else
        model.beta += 1
    end
    model.n_obs += 1
end

function posterior_mean(model::BayesianAMSModel)
    model.alpha / (model.alpha + model.beta)
end

function posterior_ci(model::BayesianAMSModel, level::Float64 = 0.95)
    d = Beta(model.alpha, model.beta)
    α = (1 - level) / 2
    (quantile(d, α), quantile(d, 1 - α))
end

# Simulate sequential data collection at 4000m
model = BayesianAMSModel(2.0, 8.0, 0)  # Prior: ~20% base rate
observations = rand(Bernoulli(0.45), 50)  # True rate at 4000m is ~45%

println("Bayesian AMS Risk Estimation at 4000m:")
println("Obs | P(AMS) | 95% CI")
for (i, obs) in enumerate(observations)
    update_bayes!(model, obs)
    if i % 10 == 0
        ci = posterior_ci(model)
        @printf("%3d | %.3f  | (%.3f, %.3f)\n", i, posterior_mean(model), ci[1], ci[2])
    end
end

# =========================================================
# 5. EXPORT RESULTS
# =========================================================
results_df = DataFrame(
    altitude_m = Int[],
    ams_prevalence = Float64[],
    mean_risk = Float64[],
    optimal_hgb = Float64[],
    max_do2 = Float64[],
)

for alt in [500, 1000, 1500, 2000, 2500, 3000, 3500, 4000, 4500, 5000, 5500]
    r = monte_carlo_ams_risk(Float64(alt), 10_000)
    opt = optimal_hemoglobin(Float64(alt))
    push!(results_df, (alt, r.prevalence, r.mean_risk, opt.optimal_hgb, opt.max_do2))
end

mkpath("results")
CSV.write("results/altitude_physiology_results.csv", results_df)
println("\nResults exported to results/altitude_physiology_results.csv")

println("\n" * "=" ^ 60)
println("Julia simulation complete!")
println("=" ^ 60)
