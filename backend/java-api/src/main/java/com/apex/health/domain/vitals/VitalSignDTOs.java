package com.apex.health.domain.vitals;
import lombok.*;
import java.time.LocalDateTime;
import java.util.UUID;

@Data @Builder @NoArgsConstructor @AllArgsConstructor
public class VitalSignDTO {
    private UUID id;
    private UUID patientId;
    private LocalDateTime recordedAt;
    private Double spo2;
    private Integer heartRate;
    private Integer systolicBp;
    private Integer diastolicBp;
    private Double temperature;
    private Integer amsScore;
}

@Data @NoArgsConstructor @AllArgsConstructor
class RecordVitalsRequest {
    private LocalDateTime recordedAt;
    private Double spo2;
    private Integer heartRate;
    private Integer systolicBp;
    private Integer diastolicBp;
    private Double temperature;
    private Integer amsScore;
    private Double rmssd;
    public Double getSpo2() { return spo2; }
}

@Data @Builder @NoArgsConstructor @AllArgsConstructor
class LabResultDTO {
    private UUID id;
    private String testName;
    private Double resultValue;
    private String unit;
    private Boolean isAbnormal;
}
