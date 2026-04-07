package com.apex.health.model;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import java.time.LocalDateTime;
import java.util.UUID;

@Entity
@Table(name = "health_records", indexes = {
    @Index(name = "idx_hr_patient", columnList = "patient_id"),
    @Index(name = "idx_hr_recorded_at", columnList = "recorded_at")
})
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class HealthRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "patient_id", nullable = false)
    private Patient patient;

    @Column(name = "altitude_m")
    private Integer altitudeM;

    // Vital signs
    @Column(name = "heart_rate_bpm")
    private Integer heartRateBpm;

    @Column(name = "systolic_bp")
    private Integer systolicBp;

    @Column(name = "diastolic_bp")
    private Integer diastolicBp;

    @Column(name = "spo2_percent")
    private Double spo2Percent;

    @Column(name = "respiratory_rate")
    private Integer respiratoryRate;

    @Column(name = "temperature_celsius")
    private Double temperatureCelsius;

    @Column(name = "hemoglobin_g_dl")
    private Double hemoglobinGDl;

    @Column(name = "hematocrit_percent")
    private Double hematocritPercent;

    // AMS Score (Acute Mountain Sickness)
    @Column(name = "ams_score")
    private Integer amsScore;

    @Column(name = "ams_headache")
    private Integer amsHeadache;

    @Column(name = "ams_fatigue")
    private Integer amsFatigue;

    @Column(name = "ams_dizziness")
    private Integer amsDizziness;

    // Omics data
    @Column(name = "hif1a_expression", precision = 10)
    private Double hif1aExpression;

    @Column(name = "epo_level_miu_ml")
    private Double epoLevelMiuMl;

    @Column(name = "vegf_pg_ml")
    private Double vegfPgMl;

    @Column(name = "notes", columnDefinition = "TEXT")
    private String notes;

    @Column(name = "recorded_at")
    private LocalDateTime recordedAt;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private LocalDateTime createdAt;

    @Column(name = "data_source")
    @Enumerated(EnumType.STRING)
    private DataSource dataSource;

    public enum DataSource {
        WEARABLE, CLINICAL, SELF_REPORTED, SIMULATION
    }
}
