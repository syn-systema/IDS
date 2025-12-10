-- S(ID) Intuitive Decision System - Initial Database Schema
-- PostgreSQL with TimescaleDB

-- Enable TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- Enable UUID generation
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- =============================================================================
-- Data Points
-- =============================================================================

CREATE TABLE data_points (
    id VARCHAR(64) PRIMARY KEY,
    content JSONB NOT NULL,
    source VARCHAR(255) NOT NULL,
    source_reliability DECIMAL(3,2) NOT NULL CHECK (source_reliability >= 0 AND source_reliability <= 1),
    collection_method VARCHAR(50) NOT NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_data_points_source ON data_points(source);
CREATE INDEX idx_data_points_created_at ON data_points(created_at DESC);
CREATE INDEX idx_data_points_collection_method ON data_points(collection_method);

-- =============================================================================
-- Processed Data Points
-- =============================================================================

CREATE TABLE processed_data_points (
    id VARCHAR(64) PRIMARY KEY REFERENCES data_points(id) ON DELETE CASCADE,
    normalized_content TEXT NOT NULL,
    entities JSONB DEFAULT '[]',
    entity_types JSONB DEFAULT '{}',
    dedup_hash VARCHAR(64) NOT NULL,
    language VARCHAR(10) DEFAULT 'en',
    word_count INTEGER DEFAULT 0,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_processed_data_points_dedup_hash ON processed_data_points(dedup_hash);

-- =============================================================================
-- Truth Scores
-- =============================================================================

CREATE TABLE truth_scores (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    data_point_id VARCHAR(64) NOT NULL REFERENCES data_points(id) ON DELETE CASCADE,
    score DECIMAL(4,3) NOT NULL CHECK (score >= 0 AND score <= 1),
    source_score DECIMAL(4,3) NOT NULL,
    corroboration_score DECIMAL(4,3) NOT NULL,
    recency_score DECIMAL(4,3) NOT NULL,
    consistency_score DECIMAL(4,3) NOT NULL,
    weights_used JSONB NOT NULL,
    passes_threshold BOOLEAN NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_truth_scores_data_point ON truth_scores(data_point_id);
CREATE INDEX idx_truth_scores_created_at ON truth_scores(created_at DESC);

-- =============================================================================
-- AI Scores
-- =============================================================================

CREATE TABLE ai_scores (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    data_point_id VARCHAR(64) NOT NULL REFERENCES data_points(id) ON DELETE CASCADE,
    score DECIMAL(4,3) NOT NULL CHECK (score >= -1 AND score <= 1),
    confidence DECIMAL(4,3) NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    reasoning TEXT,
    embedding_similarity DECIMAL(4,3),
    classification_label VARCHAR(50),
    model_used VARCHAR(100) NOT NULL,
    hypothesis TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_ai_scores_data_point ON ai_scores(data_point_id);
CREATE INDEX idx_ai_scores_created_at ON ai_scores(created_at DESC);

-- =============================================================================
-- Analyst Scores
-- =============================================================================

CREATE TABLE analyst_scores (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    data_point_id VARCHAR(64) NOT NULL REFERENCES data_points(id) ON DELETE CASCADE,
    analyst_id VARCHAR(64) NOT NULL,
    score DECIMAL(4,3) NOT NULL CHECK (score >= -1 AND score <= 1),
    confidence DECIMAL(4,3) NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    notes TEXT,
    time_spent_seconds INTEGER,
    biometric_session_id VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_analyst_scores_data_point ON analyst_scores(data_point_id);
CREATE INDEX idx_analyst_scores_analyst ON analyst_scores(analyst_id);
CREATE INDEX idx_analyst_scores_created_at ON analyst_scores(created_at DESC);

-- =============================================================================
-- Biometric States (TimescaleDB hypertable for time-series)
-- =============================================================================

CREATE TABLE biometric_states (
    id UUID DEFAULT uuid_generate_v4(),
    session_id VARCHAR(64) NOT NULL,
    analyst_id VARCHAR(64) NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    p300_amplitude DECIMAL(6,2) NOT NULL,
    alpha_power DECIMAL(4,3) NOT NULL,
    theta_power DECIMAL(4,3) NOT NULL,
    ern_detected BOOLEAN NOT NULL DEFAULT FALSE,
    confidence_implicit DECIMAL(4,3) NOT NULL,
    signal_quality DECIMAL(4,3) DEFAULT 1.0,
    artifact_ratio DECIMAL(4,3) DEFAULT 0.0,
    raw_data_reference TEXT,
    PRIMARY KEY (id, timestamp)
);

-- Convert to TimescaleDB hypertable for efficient time-series queries
SELECT create_hypertable('biometric_states', 'timestamp', if_not_exists => TRUE);

CREATE INDEX idx_biometric_states_session ON biometric_states(session_id, timestamp DESC);
CREATE INDEX idx_biometric_states_analyst ON biometric_states(analyst_id, timestamp DESC);

-- =============================================================================
-- Biometric Calibrations
-- =============================================================================

CREATE TABLE biometric_calibrations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    analyst_id VARCHAR(64) NOT NULL UNIQUE,
    calibrated_at TIMESTAMPTZ NOT NULL,
    p300_baseline DECIMAL(6,2) NOT NULL,
    p300_std DECIMAL(6,2) NOT NULL,
    alpha_baseline DECIMAL(4,3) NOT NULL,
    theta_baseline DECIMAL(4,3) NOT NULL,
    ern_threshold DECIMAL(6,2) NOT NULL,
    confidence_threshold_low DECIMAL(4,3) DEFAULT 0.3,
    confidence_threshold_high DECIMAL(4,3) DEFAULT 0.7,
    sigmoid_weights JSONB NOT NULL,
    sigmoid_k DECIMAL(4,2) DEFAULT 1.0,
    sigmoid_x0 DECIMAL(4,2) DEFAULT 0.0,
    calibration_quality DECIMAL(4,3) NOT NULL,
    needs_recalibration BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_biometric_calibrations_analyst ON biometric_calibrations(analyst_id);

-- =============================================================================
-- Fused Decisions
-- =============================================================================

CREATE TABLE fused_decisions (
    id VARCHAR(64) PRIMARY KEY,
    data_point_id VARCHAR(64) NOT NULL REFERENCES data_points(id) ON DELETE CASCADE,
    score DECIMAL(4,3) NOT NULL CHECK (score >= -1 AND score <= 1),
    agreement DECIMAL(4,3) NOT NULL CHECK (agreement >= 0 AND agreement <= 1),
    divergence DECIMAL(4,3) NOT NULL CHECK (divergence >= 0 AND divergence <= 2),
    requires_review BOOLEAN NOT NULL,
    biometric_override BOOLEAN NOT NULL DEFAULT FALSE,
    ai_contribution DECIMAL(4,3) NOT NULL,
    analyst_contribution DECIMAL(4,3) NOT NULL,
    category VARCHAR(50) NOT NULL,
    ai_score_id UUID REFERENCES ai_scores(id),
    analyst_score_id UUID REFERENCES analyst_scores(id),
    truth_score_id UUID REFERENCES truth_scores(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_fused_decisions_data_point ON fused_decisions(data_point_id);
CREATE INDEX idx_fused_decisions_category ON fused_decisions(category);
CREATE INDEX idx_fused_decisions_requires_review ON fused_decisions(requires_review) WHERE requires_review = TRUE;
CREATE INDEX idx_fused_decisions_created_at ON fused_decisions(created_at DESC);

-- =============================================================================
-- Decision Traces (Full audit log)
-- =============================================================================

CREATE TABLE decision_traces (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    decision_id VARCHAR(64) NOT NULL REFERENCES fused_decisions(id) ON DELETE CASCADE,
    truth_score JSONB,
    ai_score JSONB,
    analyst_score JSONB,
    biometric_state JSONB,
    adjusted_analyst_confidence DECIMAL(4,3),
    raw_ai_score DECIMAL(4,3),
    raw_analyst_score DECIMAL(4,3),
    raw_ai_confidence DECIMAL(4,3),
    raw_analyst_confidence DECIMAL(4,3),
    implicit_confidence DECIMAL(4,3),
    divergence_threshold DECIMAL(4,3) DEFAULT 0.3,
    truth_threshold DECIMAL(4,3) DEFAULT 0.70,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_decision_traces_decision ON decision_traces(decision_id);

-- =============================================================================
-- Analysts
-- =============================================================================

CREATE TABLE analysts (
    id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE,
    role VARCHAR(50) DEFAULT 'analyst',
    is_active BOOLEAN DEFAULT TRUE,
    last_calibration_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =============================================================================
-- Sources (for reliability tracking)
-- =============================================================================

CREATE TABLE sources (
    id VARCHAR(255) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    type VARCHAR(50) NOT NULL,
    base_reliability DECIMAL(4,3) NOT NULL DEFAULT 0.5,
    total_data_points INTEGER DEFAULT 0,
    validated_data_points INTEGER DEFAULT 0,
    last_seen_at TIMESTAMPTZ,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =============================================================================
-- Functions
-- =============================================================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply trigger to tables with updated_at
CREATE TRIGGER update_data_points_updated_at
    BEFORE UPDATE ON data_points
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_biometric_calibrations_updated_at
    BEFORE UPDATE ON biometric_calibrations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_analysts_updated_at
    BEFORE UPDATE ON analysts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_sources_updated_at
    BEFORE UPDATE ON sources
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
