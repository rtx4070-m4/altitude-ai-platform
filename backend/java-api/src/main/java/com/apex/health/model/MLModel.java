package com.apex.health.model;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import java.time.LocalDateTime;
import java.util.UUID;

@Entity
@Table(name = "ml_models")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class MLModel {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "version")
    private String version;

    @Enumerated(EnumType.STRING)
    @Column(name = "model_type")
    private ModelType modelType;

    @Column(name = "description", columnDefinition = "TEXT")
    private String description;

    @Column(name = "accuracy")
    private Double accuracy;

    @Column(name = "auc_roc")
    private Double aucRoc;

    @Column(name = "f1_score")
    private Double f1Score;

    @Column(name = "training_samples")
    private Integer trainingSamples;

    @Column(name = "model_path")
    private String modelPath;

    @Column(name = "is_active")
    private boolean isActive;

    @Column(name = "federated_rounds")
    private Integer federatedRounds;

    @CreationTimestamp
    @Column(name = "created_at")
    private LocalDateTime createdAt;

    public enum ModelType {
        AMS_RISK, ALTITUDE_ADAPTATION, OMICS_RISK, HEMOGLOBIN_PREDICT, ECHOCARDIOGRAPHY
    }
}
