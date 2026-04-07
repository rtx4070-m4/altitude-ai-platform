-- APEX Migration 004: Federated Learning Tables
BEGIN;
CREATE TABLE federated_nodes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    node_name VARCHAR(200) NOT NULL UNIQUE,
    institution VARCHAR(200) NOT NULL,
    country CHAR(2), node_type VARCHAR(30) DEFAULT 'hospital',
    api_endpoint TEXT, public_key TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    n_patients INTEGER DEFAULT 0,
    last_heartbeat TIMESTAMPTZ,
    registered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'
);

CREATE TABLE federated_rounds (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    round_number INTEGER NOT NULL,
    model_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'initializing',
    algorithm VARCHAR(20) NOT NULL DEFAULT 'fedavg',
    min_clients INTEGER NOT NULL DEFAULT 3,
    max_clients INTEGER NOT NULL DEFAULT 100,
    privacy_epsilon NUMERIC(8,4), privacy_delta NUMERIC(12,10),
    global_model_id UUID REFERENCES ml_models(id),
    aggregated_model_id UUID REFERENCES ml_models(id),
    n_participants INTEGER DEFAULT 0, total_samples INTEGER DEFAULT 0,
    global_loss NUMERIC(10,6), global_auc NUMERIC(6,4), improvement NUMERIC(8,6),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deadline TIMESTAMPTZ, completed_at TIMESTAMPTZ,
    error_message TEXT
);

CREATE TABLE federated_contributions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    round_id UUID NOT NULL REFERENCES federated_rounds(id) ON DELETE CASCADE,
    node_id UUID NOT NULL REFERENCES federated_nodes(id),
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    n_samples INTEGER, n_features INTEGER,
    local_epochs INTEGER DEFAULT 5,
    local_loss NUMERIC(10,6), local_auc NUMERIC(6,4),
    gradient_path TEXT, gradient_hash TEXT,
    gradient_norm NUMERIC(12,6), gradient_size_bytes BIGINT,
    noise_multiplier NUMERIC(8,4),
    submitted_at TIMESTAMPTZ, aggregated_at TIMESTAMPTZ,
    training_time_sec NUMERIC(10,2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (round_id, node_id)
);

CREATE TABLE dp_budget_ledger (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    node_id UUID NOT NULL REFERENCES federated_nodes(id),
    round_id UUID NOT NULL REFERENCES federated_rounds(id),
    epsilon_used NUMERIC(8,4) NOT NULL, delta_used NUMERIC(12,10) NOT NULL,
    mechanism VARCHAR(30) NOT NULL, cumulative_epsilon NUMERIC(10,4),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_fed_rounds_status ON federated_rounds(status);
CREATE INDEX idx_fed_rounds_model ON federated_rounds(model_name, round_number);
CREATE INDEX idx_fed_contributions_round ON federated_contributions(round_id);
CREATE INDEX idx_fed_contributions_node ON federated_contributions(node_id);

CREATE VIEW federated_performance_history AS
SELECT fr.model_name, fr.round_number, fr.algorithm, fr.n_participants,
       fr.total_samples, fr.global_loss, fr.global_auc, fr.improvement,
       fr.privacy_epsilon, fr.started_at
FROM federated_rounds fr WHERE fr.status = 'completed'
ORDER BY fr.model_name, fr.round_number;
COMMIT;
