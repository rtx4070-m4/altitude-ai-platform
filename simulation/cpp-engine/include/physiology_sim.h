#pragma once
/**
 * APEX Health AI - C++ Physiology Simulation Engine
 * High-performance cardiopulmonary simulation at altitude
 */

#include <array>
#include <vector>
#include <functional>
#include <memory>
#include <string>
#include <cmath>

namespace apex {

constexpr double MMHG_PER_KPA = 7.50062;
constexpr double SEA_LEVEL_PRESSURE = 760.0;  // mmHg
constexpr double BODY_TEMP_K = 310.15;         // 37°C
constexpr double WATER_VAPOR_PRESSURE = 47.0;  // mmHg at 37°C
constexpr double HILL_N = 2.7;                 // Hill coefficient

struct PatientParams {
    double age;               // years
    double weight_kg;
    double height_m;
    double hemoglobin;        // g/dL
    double vo2_max;           // mL/kg/min
    bool   has_copd;
    bool   high_altitude_native;
    double birth_altitude_m;
};

struct PhysiologyState {
    double pao2;              // Arterial PO2, mmHg
    double paco2;             // Arterial PCO2, mmHg
    double sao2;              // O2 saturation, fraction
    double cardiac_output;    // L/min
    double heart_rate;        // bpm
    double stroke_volume;     // mL
    double respiratory_rate;  // breaths/min
    double tidal_volume;      // mL
    double minute_ventilation;// L/min
    double hemoglobin;        // g/dL
    double p50;               // P50 of O2-Hb curve
    double dpo2;              // O2 delivery, mL/min
    double vo2;               // O2 consumption, mL/min
    double svo2;              // Venous O2 saturation
    double hif1a;             // HIF-1α fold change
    double epo;               // EPO mIU/mL
    double lactate;           // mMol/L
    double ph;                // arterial pH
    int    ams_score;         // 0-15 AMS score
};

struct SimulationResult {
    double time_hours;
    PhysiologyState state;
    std::string event_notes;
};

/**
 * CardiopulmonarySimulator: Real-time simulation of cardiopulmonary
 * physiology during altitude exposure.
 */
class CardiopulmonarySimulator {
public:
    explicit CardiopulmonarySimulator(const PatientParams& patient);
    ~CardiopulmonarySimulator() = default;

    // Run simulation
    std::vector<SimulationResult> simulate(
        double altitude_m,
        double duration_hours,
        double dt_minutes = 5.0,
        double supplemental_fio2 = 0.0
    );

    // Compute steady state at altitude
    PhysiologyState compute_steady_state(double altitude_m) const;

    // Acclimatization simulation (multi-day)
    std::vector<SimulationResult> simulate_acclimatization(
        const std::vector<std::pair<double, double>>& ascent_profile  // (altitude, duration_hours)
    );

    // Supplemental oxygen effect
    PhysiologyState apply_supplemental_oxygen(
        const PhysiologyState& state,
        double fio2_supplemental
    ) const;

    // Get patient parameters
    const PatientParams& get_patient() const { return patient_; }

private:
    PatientParams patient_;

    // Physiological equations
    double barometric_pressure(double altitude_m) const;
    double inspired_po2(double altitude_m, double fio2_supplement = 0.0) const;
    double alveolar_po2(double altitude_m, double paco2) const;
    double o2_saturation(double pao2, double p50) const;
    double p50_from_conditions(double ph, double temp, double dpg) const;
    double cardiac_output(double sao2, double vo2) const;
    double epo_response(double pao2, double hours) const;
    double hif1a_stabilization(double pao2) const;
    double ams_probability(const PhysiologyState& state) const;
    int compute_ams_score(const PhysiologyState& state) const;
    PhysiologyState runge_kutta_step(
        const PhysiologyState& state,
        double altitude_m,
        double dt_hours,
        double fio2_supplement
    ) const;
};

/**
 * MedicalSimulationEngine: High-level simulation orchestrator
 * for scenario-based medical training and research.
 */
class MedicalSimulationEngine {
public:
    MedicalSimulationEngine() = default;

    // Run a complete ascent scenario
    std::string run_ascent_scenario(
        const PatientParams& patient,
        const std::string& scenario_name,
        double target_altitude_m,
        double ascent_rate_m_per_day
    );

    // Emergency scenario: HACE/HAPE
    std::string run_emergency_scenario(
        const PatientParams& patient,
        const std::string& emergency_type
    );

    // Treatment effectiveness simulation
    std::string simulate_treatment(
        const PhysiologyState& initial_state,
        const std::string& treatment,
        double altitude_m
    );
};

}  // namespace apex
