"""Versioned SQLite schema for raw reports, indicators and derived results."""

SCHEMA_VERSION = 1
ORIGINS = ("real", "curated", "synthetic")
VERIFICATION_STATES = ("unverified", "under_review", "verified", "disputed", "rejected")
SYNTHETIC_STATUS = "unverified_synthetic_fixture"

SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    report_id TEXT PRIMARY KEY NOT NULL,
    original_message TEXT,
    submitted_url TEXT,
    incident_description TEXT,
    source_platform TEXT,
    reported_language TEXT,
    reported_at TEXT NOT NULL,
    incident_at TEXT,
    data_origin TEXT NOT NULL CHECK (data_origin IN ('real', 'curated', 'synthetic')),
    verification_status TEXT NOT NULL CHECK (
        (data_origin = 'synthetic' AND verification_status = 'unverified_synthetic_fixture')
        OR (data_origin <> 'synthetic' AND verification_status IN (
            'unverified', 'under_review', 'verified', 'disputed', 'rejected'
        ))
    ),
    analysis_version TEXT NOT NULL,
    evidence_provenance_json TEXT NOT NULL,
    verification_history_json TEXT NOT NULL DEFAULT '[]',
    CHECK (length(trim(coalesce(original_message, '') || coalesce(submitted_url, '') ||
                       coalesce(incident_description, ''))) > 0)
);
CREATE TABLE IF NOT EXISTS indicators (
    indicator_id INTEGER PRIMARY KEY,
    indicator_type TEXT NOT NULL CHECK (indicator_type IN (
        'phone', 'payment_id', 'transaction_id', 'reference_id', 'email', 'url',
        'hostname', 'registered_domain', 'social_handle', 'amount'
    )),
    normalized_value TEXT NOT NULL CHECK (length(normalized_value) > 0),
    scope TEXT NOT NULL DEFAULT '',
    UNIQUE (indicator_type, normalized_value, scope)
);
CREATE TABLE IF NOT EXISTS indicator_occurrences (
    occurrence_id INTEGER PRIMARY KEY,
    report_id TEXT NOT NULL REFERENCES reports(report_id) ON DELETE CASCADE,
    indicator_id INTEGER NOT NULL REFERENCES indicators(indicator_id) ON DELETE RESTRICT,
    source_field TEXT NOT NULL CHECK (source_field IN ('original_message', 'submitted_url', 'incident_description')),
    start_offset INTEGER NOT NULL CHECK (start_offset >= 0),
    end_offset INTEGER NOT NULL CHECK (end_offset > start_offset),
    context_start INTEGER NOT NULL CHECK (context_start >= 0 AND context_start <= start_offset),
    context_end INTEGER NOT NULL CHECK (context_end >= end_offset),
    raw_value TEXT NOT NULL,
    contextual_role TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    matched_rule_id TEXT NOT NULL,
    provider TEXT,
    platform TEXT,
    currency TEXT,
    comparison_key TEXT,
    warnings_json TEXT NOT NULL,
    UNIQUE (report_id, indicator_id, source_field, start_offset, end_offset)
);
CREATE TABLE IF NOT EXISTS analysis_results (
    analysis_id INTEGER PRIMARY KEY,
    report_id TEXT NOT NULL REFERENCES reports(report_id) ON DELETE CASCADE,
    service TEXT NOT NULL CHECK (service IN ('message', 'url')),
    analysis_version TEXT NOT NULL,
    result_json TEXT NOT NULL,
    UNIQUE (report_id, service, analysis_version)
);
CREATE INDEX IF NOT EXISTS ix_occurrence_indicator_report ON indicator_occurrences(indicator_id, report_id);
CREATE INDEX IF NOT EXISTS ix_occurrence_report ON indicator_occurrences(report_id);
CREATE INDEX IF NOT EXISTS ix_report_origin_status_time ON reports(data_origin, verification_status, reported_at);
CREATE TRIGGER IF NOT EXISTS preserve_report_evidence
BEFORE UPDATE OF report_id, original_message, submitted_url, incident_description, source_platform,
                 reported_language, reported_at, incident_at, data_origin, analysis_version, evidence_provenance_json
ON reports
BEGIN
    SELECT RAISE(ABORT, 'Original report evidence is immutable');
END;
"""
