package com.apex.health.domain.patient;

import jakarta.persistence.*;
import jakarta.validation.constraints.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.UUID;

/**
 * Patient entity — core clinical subject record.
 * De-identified by default; external_id is stored encrypted.
 */
@Entity
@Table(name = "patients", indexes = {
    @Index(name = "idx_patients_study_id", columnList = "study_id"),
    @Index(name = "idx_patients_altitude", columnList = "altitude_m"),
})
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class Patient {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(updatable = false, nullable = false)
    private UUID id;

    @Column(name = "external_id", unique = true, length = 100)
    private String externalId;

    @Column(name = "study_id", unique = true, length = 50)
    private String studyId;

    @NotNull
    @Column(name = "date_of_birth", nullable = false)
    private LocalDate dateOfBirth;

    @NotNull
    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private Gender gender;

    @Column(length = 100)
    private String ethnicity;

    @DecimalMin("0")
    @DecimalMax("9000")
    @Column(name = "altitude_m", precision = 7, scale = 2)
    private BigDecimal altitudeM;

    @DecimalMin("-90")
    @DecimalMax("90")
    @Column(precision = 9, scale = 6)
    private BigDecimal latitude;

    @DecimalMin("-180")
    @DecimalMax("180")
    @Column(precision = 9, scale = 6)
    private BigDecimal longitude;

    @Column(length = 2)
    private String country;

    @Column(name = "is_active")
    @Builder.Default
    private boolean isActive = true;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at")
    private LocalDateTime updatedAt;

    // ─── Computed Properties ────────────────────────────────────────

    @Transient
    public int getAge() {
        return LocalDate.now().getYear() - dateOfBirth.getYear();
    }

    // ─── Enums ─────────────────────────────────────────────────────

    public enum Gender {
        male, female, non_binary, prefer_not_to_say
    }
}
