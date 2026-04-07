package com.apex.health.controller;

import com.apex.health.model.Patient;
import com.apex.health.service.PatientService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/patients")
@RequiredArgsConstructor
@Slf4j
@Tag(name = "Patient Management", description = "CRUD operations for patient data management")
public class PatientController {

    private final PatientService patientService;

    @GetMapping
    @Operation(summary = "List all patients", description = "Returns paginated list of patients")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN', 'RESEARCHER')")
    public ResponseEntity<Page<Patient>> getAllPatients(
            @PageableDefault(size = 20, sort = "createdAt") Pageable pageable,
            @RequestParam(required = false) Integer minAltitude,
            @RequestParam(required = false) Integer maxAltitude,
            @RequestParam(required = false) String institution) {
        
        log.info("Fetching patients - page: {}, size: {}", pageable.getPageNumber(), pageable.getPageSize());
        return ResponseEntity.ok(patientService.findPatients(pageable, minAltitude, maxAltitude, institution));
    }

    @GetMapping("/{id}")
    @Operation(summary = "Get patient by ID")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN', 'RESEARCHER') or @patientService.isOwnPatient(#id, authentication)")
    public ResponseEntity<Patient> getPatient(@PathVariable UUID id) {
        return patientService.findById(id)
                .map(ResponseEntity::ok)
                .orElse(ResponseEntity.notFound().build());
    }

    @PostMapping
    @Operation(summary = "Register new patient")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN')")
    @ResponseStatus(HttpStatus.CREATED)
    public ResponseEntity<Patient> createPatient(@Valid @RequestBody Patient patient) {
        log.info("Creating new patient: {}", patient.getEmail());
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(patientService.createPatient(patient));
    }

    @PutMapping("/{id}")
    @Operation(summary = "Update patient data")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN')")
    public ResponseEntity<Patient> updatePatient(
            @PathVariable UUID id,
            @Valid @RequestBody Patient patient) {
        return ResponseEntity.ok(patientService.updatePatient(id, patient));
    }

    @DeleteMapping("/{id}")
    @Operation(summary = "Deactivate patient record")
    @PreAuthorize("hasRole('ADMIN')")
    public ResponseEntity<Void> deletePatient(@PathVariable UUID id) {
        patientService.deactivatePatient(id);
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/{id}/risk-score")
    @Operation(summary = "Get patient AMS risk score")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN', 'RESEARCHER')")
    public ResponseEntity<Map<String, Object>> getRiskScore(@PathVariable UUID id) {
        return ResponseEntity.ok(patientService.calculateRiskScore(id));
    }

    @GetMapping("/{id}/health-records")
    @Operation(summary = "Get patient health records")
    public ResponseEntity<?> getHealthRecords(
            @PathVariable UUID id,
            @PageableDefault(size = 50) Pageable pageable) {
        return ResponseEntity.ok(patientService.getHealthRecords(id, pageable));
    }

    @GetMapping("/statistics")
    @Operation(summary = "Get population statistics")
    @PreAuthorize("hasAnyRole('ADMIN', 'RESEARCHER')")
    public ResponseEntity<Map<String, Object>> getStatistics() {
        return ResponseEntity.ok(patientService.getPopulationStatistics());
    }
}
