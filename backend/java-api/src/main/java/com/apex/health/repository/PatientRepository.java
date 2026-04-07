package com.apex.health.repository;

import com.apex.health.model.Patient;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;
import java.util.UUID;

@Repository
public interface PatientRepository extends JpaRepository<Patient, UUID> {
    Page<Patient> findByIsActiveTrue(Pageable pageable);
    boolean existsByEmail(String email);
    long countByIsActiveTrue();
    long countByConsentFederatedLearningTrue();
    Page<Patient> findByInstitutionContainingIgnoreCase(String institution, Pageable pageable);

    @Query("SELECT p FROM Patient p WHERE p.residenceAltitudeM >= :min AND p.residenceAltitudeM <= :max AND p.isActive = true")
    Page<Patient> findByAltitudeRange(@Param("min") int min, @Param("max") int max, Pageable pageable);
}
