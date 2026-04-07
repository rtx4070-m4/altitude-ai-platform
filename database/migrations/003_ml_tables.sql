-- APEX Migration 003: ML & Simulation Tables
BEGIN;
CREATE TABLE ml_models (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(200) NOT NULL, version VARCHAR(20) NOT NULL,
    model_type VARCHAR(50) NOT NULL, architecture VARCHAR(100),
    description TEXT, status model_status NOT NULL DEFAULT 'training',
    artifact_path TEXT, created_by UUID REFERENCES users(id),
    auc_roc NUMERIC(6,4), auprc NUMERIC(6,4), accuracy NUMERIC(6,4),
    f1_score NUMERIC(6,4), calibration_ece NUMERIC(8,6), c_index NUMERIC(6,4),
    training_samples INTEGER, validation_samples INTEGER, test_samples INTEGER,
    training_time_sec NUMERIC(10,2), n_parameters BIGINT,
    hyperparameters JSONB DEFAULT '{}', feature_importance JSONB DEFAULT '{}',
    parent_model_id UUID REFERENCES ml_models(id),
    is_champion BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deployed_at TIMESTAMPTZ, retired_at TIMESTAMPTZ,
    UNIQUE (name, version)
);

CREATE TABLE predictions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_id UUID NOT NULL REFERENCES ml_models(id),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    prediction_type VARCHAR(100) NOT NULL,
    score NUMERIC(8,6) NOT NULL, risk_level risk_level,
    confidence NUMERIC(6,4), shap_values JSONB, input_features JSONB,
    predicted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    outcome_label INTEGER, outcome_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE feature_vectors (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    feature_set VARCHAR(100) NOT NULL,
    features JSONB NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    valid_until TIMESTAMPTZ, n_features INTEGER, missing_ratio NUMERIC(5,4)
);

CREATE TABLE training_jobs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    job_name VARCHAR(200) NOT NULL, model_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'queued',
    config JSONB NOT NULL,
    started_at TIMESTAMPTZ, completed_at TIMESTAMPTZ,
    error_message TEXT, log_path TEXT,
    metrics_history JSONB DEFAULT '{}',
    result_model_id UUID REFERENCES ml_models(id),
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE simulation_runs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    run_name VARCHAR(200), simulation_type VARCHAR(100) NOT NULL,
    status simulation_status NOT NULL DEFAULT 'queued',
    parameters JSONB NOT NULL,
    patient_id UUID REFERENCES patients(id),
    results_path TEXT, summary JSONB DEFAULT '{}',
    started_at TIMESTAMPTZ, completed_at TIMESTAMPTZ,
    duration_sec NUMERIC(10,2), error_message TEXT,
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_models_name ON ml_models(name);
CREATE INDEX idx_models_champion ON ml_models(name) WHERE is_champion = TRUE;
CREATE INDEX idx_predictions_patient ON predictions(patient_id, predicted_at DESC);
CREATE INDEX idx_predictions_model ON predictions(model_id);
CREATE INDEX idx_training_status ON training_jobs(status);
CREATE INDEX idx_simulations_status ON simulation_runs(status);

CREATE MATERIALIZED VIEW patient_risk_summary AS
SELECT
    p.id AS patient_id, p.study_id, p.altitude_m, p.gender,
    EXTRACT(YEAR FROM AGE(NOW(), p.date_of_birth::TIMESTAMP))::INTEGER AS age,
    (SELECT COUNT(*) FROM vital_signs v WHERE v.patient_id = p.id) AS vital_count,
    (SELECT AVG(spo2) FROM vital_signs v WHERE v.patient_id = p.id AND spo2 IS NOT NULL) AS avg_spo2,
    (SELECT MIN(spo2) FROM vital_signs v WHERE v.patient_id = p.id AND spo2 IS NOT NULL) AS min_spo2,
    (SELECT score FROM predictions pr WHERE pr.patient_id = p.id AND pr.prediction_type = 'ams_risk'
     ORDER BY pr.predicted_at DESC LIMIT 1) AS latest_ams_risk,
    (SELECT risk_level FROM predictions pr WHERE pr.patient_id = p.id
     ORDER BY pr.predicted_at DESC LIMIT 1) AS latest_risk_level,
    p.created_at
FROM patients p WHERE p.is_active = TRUE
WITH DATA;
CREATE UNIQUE INDEX ON patient_risk_summary(patient_id);
COMMIT;
