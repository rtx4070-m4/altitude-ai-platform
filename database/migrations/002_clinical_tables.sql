-- APEX Migration 002: Clinical Tables
BEGIN;
CREATE TYPE measurement_unit AS ENUM (
    'mmhg','bpm','celsius','fahrenheit','kg','g','mg','mmol_l','mg_dl',
    'percent','iu_l','nmol_l','pmol_l','meu_ml','pg_ml','ng_ml','umol_l','count','ratio'
);

CREATE TABLE vital_signs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    recorded_at TIMESTAMPTZ NOT NULL,
    source VARCHAR(50) DEFAULT 'manual',
    device_id VARCHAR(100),
    systolic_bp SMALLINT, diastolic_bp SMALLINT,
    heart_rate SMALLINT, spo2 NUMERIC(4,1),
    respiratory_rate SMALLINT, peak_flow SMALLINT,
    temperature NUMERIC(4,1), glucose NUMERIC(5,1), weight_kg NUMERIC(6,2),
    ams_score SMALLINT CHECK (ams_score BETWEEN 0 AND 12),
    rmssd NUMERIC(8,3),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE lab_results (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    ordered_by UUID REFERENCES users(id),
    panel_name VARCHAR(100) NOT NULL, test_name VARCHAR(200) NOT NULL,
    result_value NUMERIC(14,4), result_text TEXT,
    unit measurement_unit,
    reference_low NUMERIC(14,4), reference_high NUMERIC(14,4),
    is_critical BOOLEAN NOT NULL DEFAULT FALSE,
    lab_name VARCHAR(100), loinc_code VARCHAR(20),
    specimen_type VARCHAR(50), collected_at TIMESTAMPTZ,
    resulted_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE diagnoses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    icd10_code VARCHAR(10) NOT NULL, icd10_desc TEXT,
    diagnosis_type VARCHAR(20) NOT NULL DEFAULT 'principal',
    diagnosed_at DATE NOT NULL, resolved_at DATE,
    diagnosed_by UUID REFERENCES users(id),
    confidence NUMERIC(4,3) CHECK (confidence BETWEEN 0 AND 1),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE medications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    rxnorm_code VARCHAR(20), generic_name VARCHAR(200) NOT NULL,
    brand_name VARCHAR(200), drug_class VARCHAR(100),
    dose_value NUMERIC(10,3), dose_unit VARCHAR(20),
    frequency VARCHAR(50), route VARCHAR(30),
    prescribed_by UUID REFERENCES users(id),
    start_date DATE NOT NULL, end_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE omics_samples (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    sample_type VARCHAR(50) NOT NULL, omics_type VARCHAR(50) NOT NULL,
    collection_date DATE NOT NULL, processing_date DATE,
    file_path TEXT, file_format VARCHAR(20), platform VARCHAR(100),
    coverage NUMERIC(6,1), quality_score NUMERIC(5,2), n_features INTEGER,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE questionnaire_responses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    questionnaire VARCHAR(50) NOT NULL, version VARCHAR(10),
    responses JSONB NOT NULL, total_score NUMERIC(6,2),
    subscores JSONB DEFAULT '{}', completed_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_vitals_patient_time ON vital_signs(patient_id, recorded_at DESC);
CREATE INDEX idx_vitals_spo2 ON vital_signs(spo2) WHERE spo2 IS NOT NULL;
CREATE INDEX idx_labs_patient ON lab_results(patient_id, resulted_at DESC);
CREATE INDEX idx_labs_loinc ON lab_results(loinc_code);
CREATE INDEX idx_diagnoses_patient ON diagnoses(patient_id);
CREATE INDEX idx_diagnoses_icd10 ON diagnoses(icd10_code);
CREATE INDEX idx_meds_patient ON medications(patient_id);
COMMIT;
