package com.apex.health.api;
import lombok.*;
import java.util.*;
import java.time.*;

@Data @Builder @NoArgsConstructor @AllArgsConstructor
class PatientDTO { private UUID id; private String studyId; private LocalDate dateOfBirth; private String gender; private Double altitudeM; private String country; }

@Data @Builder @NoArgsConstructor @AllArgsConstructor
class PatientDetailDTO { private UUID id; private String studyId; private LocalDate dateOfBirth; private String gender; private Double altitudeM; private String country; private List<Object> recentVitals; }

@Data @NoArgsConstructor @AllArgsConstructor
class CreatePatientRequest { private String studyId; private LocalDate dateOfBirth; private String gender; private String ethnicity; private Double altitudeM; private String country; private Double heightCm; private Double weightKg; private String smokingStatus; private Double latitude; private Double longitude; }

@Data @NoArgsConstructor
class UpdatePatientRequest { private String gender; private String ethnicity; private Double altitudeM; private String country; }

@Data @Builder @NoArgsConstructor @AllArgsConstructor
class PatientFilterCriteria { private String studyId; private Double minAltitude; private Double maxAltitude; private String country; private boolean activeOnly; }

@Data @Builder @NoArgsConstructor @AllArgsConstructor
class RiskSummaryDTO { private String riskLevel; private Double amsRisk; private Double hapeRisk; private LocalDateTime predictedAt; }
