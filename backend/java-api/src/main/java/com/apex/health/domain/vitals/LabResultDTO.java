package com.apex.health.domain.vitals;

import lombok.*;
import java.time.LocalDateTime;
import java.util.UUID;

@Data @Builder @NoArgsConstructor @AllArgsConstructor
public class LabResultDTO {
    private UUID id;
    private String testName;
    private Double resultValue;
    private String unit;
    private Boolean isAbnormal;
    private LocalDateTime resultedAt;
}
