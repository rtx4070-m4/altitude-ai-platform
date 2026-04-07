package com.apex.health.domain.vitals;

import lombok.*;
import java.time.LocalDateTime;

@Data @NoArgsConstructor @AllArgsConstructor
public class RecordVitalsRequest {
    private LocalDateTime recordedAt;
    private Double spo2;
    private Integer heartRate;
    private Integer systolicBp;
    private Integer diastolicBp;
    private Double temperature;
    private Integer amsScore;
    private Double rmssd;
}
