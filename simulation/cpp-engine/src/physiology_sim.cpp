/**
 * APEX Health AI - Physiology Simulation Engine Implementation
 */

#include "physiology_sim.h"
#include <cmath>
#include <algorithm>
#include <stdexcept>
#include <sstream>
#include <random>
#include <iostream>

namespace apex {

CardiopulmonarySimulator::CardiopulmonarySimulator(const PatientParams& patient)
    : patient_(patient) {
    if (patient.age <= 0 || patient.age > 120) throw std::invalid_argument("Invalid age");
    if (patient.hemoglobin <= 0 || patient.hemoglobin > 25) throw std::invalid_argument("Invalid hemoglobin");
}

double CardiopulmonarySimulator::barometric_pressure(double altitude_m) const {
    return SEA_LEVEL_PRESSURE * std::exp(-0.0000365 * altitude_m);
}

double CardiopulmonarySimulator::inspired_po2(double altitude_m, double fio2_supplement) const {
    double pb = barometric_pressure(altitude_m);
    double fio2 = 0.2093 + fio2_supplement;
    return fio2 * (pb - WATER_VAPOR_PRESSURE);
}

double CardiopulmonarySimulator::alveolar_po2(double altitude_m, double paco2) const {
    double pio2 = inspired_po2(altitude_m);
    return pio2 - paco2 / 0.8;
}

double CardiopulmonarySimulator::o2_saturation(double pao2, double p50) const {
    if (pao2 <= 0) return 0.0;
    double ratio = std::pow(pao2 / p50, HILL_N);
    return ratio / (1.0 + ratio);
}

double CardiopulmonarySimulator::p50_from_conditions(double ph, double temp, double dpg) const {
    // Bohr effect: P50 decreases with alkalosis (hyperventilation at altitude)
    double dp50_ph = -1.2 * (ph - 7.4) * 26.3;
    // Temperature effect
    double dp50_temp = 0 * (temp - 37.0);
    // 2,3-DPG effect
    double dp50_dpg = 0.1 * (dpg - 13.0);
    return 26.3 + dp50_ph + dp50_temp + dp50_dpg;
}

double CardiopulmonarySimulator::hif1a_stabilization(double pao2) const {
    double hypoxia_depth = std::max(0.0, (40.0 - pao2) / 40.0);
    return 1.0 + hypoxia_depth * 4.0;
}

double CardiopulmonarySimulator::epo_response(double pao2, double hours) const {
    double hif = hif1a_stabilization(pao2);
    double time_factor = 1.0 - std::exp(-hours / 24.0);
    return 12.0 * (1.0 + (hif - 1.0) * time_factor * 2.0);
}

int CardiopulmonarySimulator::compute_ams_score(const PhysiologyState& state) const {
    int score = 0;
    // Headache (0-3)
    if (state.pao2 < 60) score += 3;
    else if (state.pao2 < 70) score += 2;
    else if (state.pao2 < 80) score += 1;
    // Fatigue (0-3)
    if (state.svo2 < 0.55) score += 3;
    else if (state.svo2 < 0.65) score += 2;
    else if (state.svo2 < 0.70) score += 1;
    // GI symptoms (0-2)
    if (state.lactate > 3.0) score += 2;
    else if (state.lactate > 2.0) score += 1;
    // Dizziness (0-3)
    if (state.ph < 7.35) score += 2;
    return std::min(score, 15);
}

PhysiologyState CardiopulmonarySimulator::compute_steady_state(double altitude_m) const {
    PhysiologyState state{};
    
    double paco2 = std::max(20.0, 40.0 - altitude_m * 0.003);
    double pao2 = alveolar_po2(altitude_m, paco2);
    double ph = 7.4 + (40.0 - paco2) * 0.008;  // respiratory alkalosis
    double dpg = 13.0 + std::max(0.0, (40.0 - pao2) * 0.15);
    double p50 = p50_from_conditions(ph, 37.0, dpg);
    
    state.pao2 = pao2;
    state.paco2 = paco2;
    state.ph = ph;
    state.sao2 = o2_saturation(pao2, p50);
    state.p50 = p50;
    state.hemoglobin = patient_.hemoglobin;
    state.hif1a = hif1a_stabilization(pao2);
    state.epo = epo_response(pao2, 24.0);
    state.cardiac_output = 5.0 * std::max(0.8, (0.97 - state.sao2) * 5.0 + 0.97);
    state.heart_rate = static_cast<double>(
        std::min(180, static_cast<int>(70 + altitude_m * 0.002)));
    state.stroke_volume = state.cardiac_output * 1000.0 / state.heart_rate;
    state.respiratory_rate = std::min(40.0, 14.0 + altitude_m * 0.002);
    state.tidal_volume = 500.0;
    state.minute_ventilation = state.respiratory_rate * state.tidal_volume / 1000.0;
    
    // O2 delivery and consumption
    double cao2 = state.hemoglobin * 1.34 * state.sao2 + 0.003 * state.pao2;
    state.dpo2 = state.cardiac_output * cao2 * 10.0;  // mL/min
    state.vo2 = std::min(state.dpo2 * 0.25, patient_.vo2_max * patient_.weight_kg);
    
    // Venous saturation
    double cvo2 = cao2 - state.vo2 / (state.cardiac_output * 10.0);
    state.svo2 = std::max(0.0, cvo2 / (state.hemoglobin * 1.34));
    
    // Lactate
    state.lactate = state.sao2 < 0.85 ? 2.0 + (0.85 - state.sao2) * 20.0 : 1.0;
    
    state.ams_score = compute_ams_score(state);
    
    return state;
}

std::vector<SimulationResult> CardiopulmonarySimulator::simulate(
    double altitude_m, double duration_hours, double dt_minutes, double supplemental_fio2)
{
    std::vector<SimulationResult> results;
    PhysiologyState state = compute_steady_state(0.0);  // Start at sea level
    
    double dt_h = dt_minutes / 60.0;
    int steps = static_cast<int>(duration_hours / dt_h);
    
    for (int i = 0; i <= steps; ++i) {
        double t = i * dt_h;
        double current_alt = altitude_m * std::min(1.0, t / 2.0);  // 2-hour ascent
        
        // Update state towards steady state (simplified Euler)
        PhysiologyState target = compute_steady_state(current_alt);
        if (supplemental_fio2 > 0) {
            target = apply_supplemental_oxygen(target, supplemental_fio2);
        }
        
        double tau = 4.0;  // hours
        double k = dt_h / tau;
        state.pao2    = state.pao2    + k * (target.pao2    - state.pao2);
        state.sao2    = state.sao2    + k * (target.sao2    - state.sao2);
        state.paco2   = state.paco2   + k * (target.paco2   - state.paco2);
        state.heart_rate = state.heart_rate + k * (target.heart_rate - state.heart_rate);
        state.hemoglobin = state.hemoglobin + (dt_h / 168.0) * (target.hemoglobin - state.hemoglobin);
        state.epo = epo_response(state.pao2, t);
        state.hif1a = hif1a_stabilization(state.pao2);
        state.ams_score = compute_ams_score(state);
        state.lactate = target.lactate;
        state.ph = target.ph;
        state.cardiac_output = target.cardiac_output;
        state.dpo2 = target.dpo2;
        
        std::string notes = "";
        if (state.ams_score >= 8) notes = "SEVERE AMS - immediate intervention required";
        else if (state.ams_score >= 5) notes = "MODERATE AMS - monitor closely";
        else if (state.ams_score >= 3) notes = "MILD AMS - rest and monitor";
        
        results.push_back({t, state, notes});
    }
    
    return results;
}

PhysiologyState CardiopulmonarySimulator::apply_supplemental_oxygen(
    const PhysiologyState& state, double fio2_supplemental) const
{
    PhysiologyState improved = state;
    double o2_boost = fio2_supplemental * 300.0;  // mmHg equivalent
    improved.pao2 = std::min(120.0, state.pao2 + o2_boost);
    improved.sao2 = o2_saturation(improved.pao2, state.p50);
    improved.ams_score = compute_ams_score(improved);
    return improved;
}

// ============================================================
// STANDALONE SIMULATION MAIN
// ============================================================
}  // namespace apex

int main(int argc, char* argv[]) {
    std::cout << "APEX Health AI - Physiology Simulation Engine v1.0\n";
    std::cout << std::string(60, '=') << "\n\n";
    
    apex::PatientParams patient{
        .age = 35.0,
        .weight_kg = 70.0,
        .height_m = 1.75,
        .hemoglobin = 14.5,
        .vo2_max = 45.0,
        .has_copd = false,
        .high_altitude_native = false,
        .birth_altitude_m = 0.0
    };
    
    apex::CardiopulmonarySimulator sim(patient);
    
    std::cout << "--- Steady-State Physiology at Various Altitudes ---\n";
    std::cout << "Altitude |  PaO2   |  SaO2   |   HR   |  DO2   | AMS\n";
    std::cout << std::string(60, '-') << "\n";
    
    for (int alt : {0, 1000, 2000, 3000, 3500, 4000, 4500, 5000, 5500}) {
        auto state = sim.compute_steady_state(static_cast<double>(alt));
        std::printf("%7dm | %5.1fmm | %5.1f%% | %5.0f  | %6.0f | %d\n",
                    alt, state.pao2, state.sao2 * 100,
                    state.heart_rate, state.dpo2, state.ams_score);
    }
    
    std::cout << "\n--- 24-Hour Simulation at 4000m ---\n";
    auto timeline = sim.simulate(4000.0, 24.0, 30.0, 0.0);
    
    std::cout << "Time (h) | PaO2  | SaO2  | HR  | AMS | Notes\n";
    std::cout << std::string(70, '-') << "\n";
    for (size_t i = 0; i < timeline.size(); i += 6) {
        auto& r = timeline[i];
        std::printf("%8.1f | %5.1f | %5.1f%% | %3.0f | %3d | %s\n",
                    r.time_hours, r.state.pao2, r.state.sao2 * 100,
                    r.state.heart_rate, r.state.ams_score,
                    r.event_notes.c_str());
    }
    
    std::cout << "\n--- Supplemental O2 Effect at 5000m ---\n";
    auto state_5000 = sim.compute_steady_state(5000.0);
    auto state_o2 = sim.apply_supplemental_oxygen(state_5000, 0.2);
    std::printf("Without O2: PaO2=%.1f, SaO2=%.1f%%, AMS=%d\n",
                state_5000.pao2, state_5000.sao2 * 100, state_5000.ams_score);
    std::printf("With O2:    PaO2=%.1f, SaO2=%.1f%%, AMS=%d\n",
                state_o2.pao2, state_o2.sao2 * 100, state_o2.ams_score);
    
    std::cout << "\nSimulation complete!\n";
    return 0;
}
