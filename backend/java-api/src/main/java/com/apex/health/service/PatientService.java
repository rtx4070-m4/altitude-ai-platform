package com.apex.health.service;

import com.apex.health.model.Patient;
import com.apex.health.repository.PatientRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.*;

@Service
@RequiredArgsConstructor
@Slf4j
@Transactional
public class PatientService {

    private final PatientRepository patientRepository;

    public Page<Patient> findPatients(Pageable pageable, Integer minAlt, Integer maxAlt, String institution) {
        if (minAlt != null && maxAlt != null) {
            return patientRepository.findByAltitudeRange(minAlt, maxAlt, pageable);
        } else if (institution != null) {
            return patientRepository.findByInstitutionContainingIgnoreCase(institution, pageable);
        }
        return patientRepository.findByIsActiveTrue(pageable);
    }

    public Optional<Patient> findById(UUID id) {
        return patientRepository.findById(id);
    }

    public Patient createPatient(Patient patient) {
        if (patientRepository.existsByEmail(patient.getEmail())) {
            throw new IllegalArgumentException("Patient with email already exists: " + patient.getEmail());
        }
        Patient saved = patientRepository.save(patient);
        log.info("Patient created with ID: {}", saved.getId());
        return saved;
    }

    @CacheEvict(value = "patients", key = "#id")
    public Patient updatePatient(UUID id, Patient updated) {
        return patientRepository.findById(id).map(patient -> {
            patient.setFullName(updated.getFullName());
            patient.setResidenceAltitudeM(updated.getResidenceAltitudeM());
            patient.setChronicConditions(updated.getChronicConditions());
            patient.setCurrentMedications(updated.getCurrentMedications());
            return patientRepository.save(patient);
        }).orElseThrow(() -> new NoSuchElementException("Patient not found: " + id));
    }

    public void deactivatePatient(UUID id) {
        patientRepository.findById(id).ifPresent(p -> {
            p.setActive(false);
            patientRepository.save(p);
            log.info("Patient deactivated: {}", id);
        });
    }

    public Map<String, Object> calculateRiskScore(UUID patientId) {
        Patient patient = patientRepository.findById(patientId)
                .orElseThrow(() -> new NoSuchElementException("Patient not found: " + patientId));

        // Risk calculation based on altitude, age, conditions
        int altitude = patient.getResidenceAltitudeM() != null ? patient.getResidenceAltitudeM() : 0;
        double baseRisk = Math.min(altitude / 8848.0, 1.0);
        double ageRisk = patient.getDateOfBirth() != null ? 
            Math.min((java.time.LocalDate.now().getYear() - patient.getDateOfBirth().getYear()) / 100.0, 1.0) : 0.3;
        
        double compositeRisk = 0.6 * baseRisk + 0.4 * ageRisk;
        String riskCategory = compositeRisk < 0.3 ? "LOW" : compositeRisk < 0.6 ? "MODERATE" : "HIGH";

        return Map.of(
            "patient_id", patientId,
            "altitude_m", altitude,
            "composite_risk_score", Math.round(compositeRisk * 100.0) / 100.0,
            "risk_category", riskCategory,
            "ams_probability", Math.round((compositeRisk * 0.8) * 100.0) / 100.0,
            "recommendations", getRiskRecommendations(riskCategory),
            "calculated_at", java.time.Instant.now().toString()
        );
    }

    private List<String> getRiskRecommendations(String riskCategory) {
        return switch (riskCategory) {
            case "LOW" -> List.of("Standard acclimatization protocol", "Monitor SpO2 daily");
            case "MODERATE" -> List.of("Gradual ascent recommended", "Prophylactic acetazolamide", "Daily SpO2 monitoring");
            case "HIGH" -> List.of("Avoid rapid ascent", "Medical clearance required", "Supplemental oxygen available", "Immediate descent protocol");
            default -> List.of("Consult physician");
        };
    }

    public Object getHealthRecords(UUID patientId, Pageable pageable) {
        return Map.of("patient_id", patientId, "records", List.of(), "total", 0);
    }

    @Cacheable("population-stats")
    public Map<String, Object> getPopulationStatistics() {
        long total = patientRepository.count();
        return Map.of(
            "total_patients", total,
            "active_patients", patientRepository.countByIsActiveTrue(),
            "consented_federated", patientRepository.countByConsentFederatedLearningTrue(),
            "altitude_distribution", Map.of(
                "sea_level", "0-500m",
                "mid_altitude", "500-2500m",
                "high_altitude", "2500-4500m",
                "extreme_altitude", "4500m+"
            )
        );
    }

    public boolean isOwnPatient(UUID patientId, Authentication auth) {
        return false; // Simplified
    }
}
