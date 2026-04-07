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
