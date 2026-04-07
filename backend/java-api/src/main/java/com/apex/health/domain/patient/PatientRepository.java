package com.apex.health.domain.patient;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.stereotype.Repository;
import java.util.Optional;
import java.util.UUID;

@Repository
public interface PatientRepository extends JpaRepository<Patient, UUID> {
    Optional<Patient> findByStudyId(String studyId);
    Optional<Patient> findByExternalId(String externalId);
    long countByIsActive(boolean isActive);

    @Query("SELECT COUNT(p) FROM Patient p WHERE p.altitudeM >= :minAlt AND p.isActive = true")
    long countHighAltitudePatients(double minAlt);
}
