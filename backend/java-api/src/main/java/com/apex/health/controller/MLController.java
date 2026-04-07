package com.apex.health.controller;

import com.apex.health.model.MLModel;
import com.apex.health.service.MLService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/ml")
@RequiredArgsConstructor
@Slf4j
@Tag(name = "Machine Learning", description = "ML model management and inference endpoints")
public class MLController {

    private final MLService mlService;

    @GetMapping("/models")
    @Operation(summary = "List available ML models")
    public ResponseEntity<List<MLModel>> listModels() {
        return ResponseEntity.ok(mlService.getAllModels());
    }

    @PostMapping("/predict/ams-risk")
    @Operation(summary = "Predict AMS risk for a patient")
    @PreAuthorize("hasAnyRole('ADMIN', 'CLINICIAN', 'RESEARCHER')")
    public ResponseEntity<Map<String, Object>> predictAmsRisk(
            @RequestBody Map<String, Object> patientData) {
        log.info("AMS risk prediction request for altitude: {}", patientData.get("altitude"));
        return ResponseEntity.ok(mlService.predictAmsRisk(patientData));
    }

    @PostMapping("/predict/altitude-adaptation")
    @Operation(summary = "Predict altitude adaptation capability")
    public ResponseEntity<Map<String, Object>> predictAltitudeAdaptation(
            @RequestBody Map<String, Object> omicsData) {
        return ResponseEntity.ok(mlService.predictAltitudeAdaptation(omicsData));
    }

    @PostMapping("/federated/submit-update")
    @Operation(summary = "Submit local model update for federated learning")
    @PreAuthorize("hasAnyRole('ADMIN', 'RESEARCHER')")
    public ResponseEntity<Map<String, Object>> submitFederatedUpdate(
            @RequestBody Map<String, Object> modelUpdate) {
        log.info("Federated learning update received from node: {}", modelUpdate.get("node_id"));
        return ResponseEntity.ok(mlService.processFederatedUpdate(modelUpdate));
    }

    @GetMapping("/federated/status")
    @Operation(summary = "Get federated learning training status")
    public ResponseEntity<Map<String, Object>> getFederatedStatus() {
        return ResponseEntity.ok(mlService.getFederatedLearningStatus());
    }

    @PostMapping("/omics/analyze")
    @Operation(summary = "Run multi-omics risk analysis")
    @PreAuthorize("hasAnyRole('ADMIN', 'RESEARCHER')")
    public ResponseEntity<Map<String, Object>> analyzeOmics(
            @RequestBody Map<String, Object> omicsData) {
        return ResponseEntity.ok(mlService.analyzeMultiOmics(omicsData));
    }

    @GetMapping("/training/jobs")
    @Operation(summary = "List active training jobs")
    @PreAuthorize("hasAnyRole('ADMIN', 'RESEARCHER')")
    public ResponseEntity<List<Map<String, Object>>> getTrainingJobs() {
        return ResponseEntity.ok(mlService.getTrainingJobs());
    }
}
