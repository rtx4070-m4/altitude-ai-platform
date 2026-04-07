package com.apex.health.api;

import com.apex.health.domain.patient.*;
import com.apex.health.domain.vitals.*;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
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

import java.util.UUID;

/**
 * FHIR-inspired REST API for patient data management.
 */
@RestController
@RequestMapping("/api/v1/patients")
@RequiredArgsConstructor
@Slf4j
@Tag(name = "Patients", description = "Patient data management (FHIR R4 compatible)")
@SecurityRequirement(name = "bearerAuth")
public class PatientController {

    private final PatientService patientService;

    // ─── GET /patients ────────────────────────────────────────────

    @GetMapping
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN', 'RESEARCHER')")
    @Operation(
        summary     = "List patients",
        description = "Returns a paginated list of patients with optional filtering."
    )
    public ResponseEntity<Page<PatientDTO>> listPatients(
        @RequestParam(required = false) String studyId,
        @RequestParam(required = false) Double minAltitude,
        @RequestParam(required = false) Double maxAltitude,
        @RequestParam(required = false) String country,
        @RequestParam(required = false) Boolean activeOnly,
        @PageableDefault(size = 20, sort = "createdAt") Pageable pageable
    ) {
        log.debug("GET /patients: filters=[studyId={}, altitude=[{},{}], country={}]",
                  studyId, minAltitude, maxAltitude, country);

        PatientFilterCriteria criteria = PatientFilterCriteria.builder()
            .studyId(studyId)
            .minAltitude(minAltitude)
            .maxAltitude(maxAltitude)
            .country(country)
            .activeOnly(activeOnly != null ? activeOnly : true)
            .build();

        return ResponseEntity.ok(patientService.findAll(criteria, pageable));
    }

    // ─── GET /patients/{id} ───────────────────────────────────────

    @GetMapping("/{id}")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN', 'RESEARCHER')")
    @Operation(summary = "Get patient by ID")
    @ApiResponse(responseCode = "200", description = "Patient found")
    @ApiResponse(responseCode = "404", description = "Patient not found")
    public ResponseEntity<PatientDetailDTO> getPatient(
        @PathVariable @Parameter(description = "Patient UUID") UUID id
    ) {
        return patientService.findById(id)
            .map(ResponseEntity::ok)
            .orElse(ResponseEntity.notFound().build());
    }

    // ─── POST /patients ───────────────────────────────────────────

    @PostMapping
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN')")
    @ResponseStatus(HttpStatus.CREATED)
    @Operation(summary = "Create patient record")
    public ResponseEntity<PatientDTO> createPatient(
        @Valid @RequestBody CreatePatientRequest request
    ) {
        log.info("Creating new patient: study_id={}", request.getStudyId());
        PatientDTO created = patientService.create(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }

    // ─── PUT /patients/{id} ───────────────────────────────────────

    @PutMapping("/{id}")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN')")
    @Operation(summary = "Update patient record")
    public ResponseEntity<PatientDTO> updatePatient(
        @PathVariable UUID id,
        @Valid @RequestBody UpdatePatientRequest request
    ) {
        return patientService.update(id, request)
            .map(ResponseEntity::ok)
            .orElse(ResponseEntity.notFound().build());
    }

    // ─── DELETE /patients/{id} ────────────────────────────────────

    @DeleteMapping("/{id}")
    @PreAuthorize("hasRole('ADMIN')")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    @Operation(summary = "Deactivate patient (soft delete)")
    public ResponseEntity<Void> deactivatePatient(@PathVariable UUID id) {
        boolean deactivated = patientService.deactivate(id);
        return deactivated ? ResponseEntity.noContent().build() : ResponseEntity.notFound().build();
    }

    // ─── GET /patients/{id}/vitals ────────────────────────────────

    @GetMapping("/{id}/vitals")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN', 'RESEARCHER')")
    @Operation(summary = "Get patient vital signs history")
    public ResponseEntity<Page<VitalSignDTO>> getVitals(
        @PathVariable UUID id,
        @RequestParam(required = false) String from,
        @RequestParam(required = false) String to,
        @RequestParam(defaultValue = "20") int limit,
        @PageableDefault(size = 20, sort = "recordedAt") Pageable pageable
    ) {
        return ResponseEntity.ok(patientService.getVitals(id, pageable));
    }

    // ─── POST /patients/{id}/vitals ───────────────────────────────

    @PostMapping("/{id}/vitals")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN')")
    @ResponseStatus(HttpStatus.CREATED)
    @Operation(summary = "Record new vital signs")
    public ResponseEntity<VitalSignDTO> recordVitals(
        @PathVariable UUID id,
        @Valid @RequestBody RecordVitalsRequest request
    ) {
        log.info("Recording vitals for patient {}: spo2={}", id, request.getSpo2());
        VitalSignDTO vitals = patientService.recordVitals(id, request);
        return ResponseEntity.status(HttpStatus.CREATED).body(vitals);
    }

    // ─── GET /patients/{id}/labs ──────────────────────────────────

    @GetMapping("/{id}/labs")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN', 'RESEARCHER')")
    @Operation(summary = "Get patient lab results")
    public ResponseEntity<Page<LabResultDTO>> getLabResults(
        @PathVariable UUID id,
        @RequestParam(required = false) String panel,
        @RequestParam(required = false) Boolean abnormalOnly,
        @PageableDefault(size = 20, sort = "resultedAt") Pageable pageable
    ) {
        return ResponseEntity.ok(patientService.getLabResults(id, panel, abnormalOnly, pageable));
    }

    // ─── GET /patients/{id}/risk ──────────────────────────────────

    @GetMapping("/{id}/risk")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN', 'RESEARCHER')")
    @Operation(summary = "Get patient latest risk scores")
    public ResponseEntity<RiskSummaryDTO> getRiskSummary(@PathVariable UUID id) {
        return patientService.getRiskSummary(id)
            .map(ResponseEntity::ok)
            .orElse(ResponseEntity.notFound().build());
    }

    // ─── GET /patients/{id}/fhir ──────────────────────────────────

    @GetMapping(value = "/{id}/fhir", produces = "application/fhir+json")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN')")
    @Operation(summary = "Export patient as FHIR R4 Patient resource")
    public ResponseEntity<String> getFhirPatient(@PathVariable UUID id) {
        return patientService.toFhir(id)
            .map(fhir -> ResponseEntity.ok()
                .header("Content-Type", "application/fhir+json")
                .body(fhir))
            .orElse(ResponseEntity.notFound().build());
    }
}
