"""Validate, analyze and atomically record submitted evidence."""

from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from src.analysis.message_intelligence import MAX_MESSAGE_CHARS, analyze_message
from src.analysis.url_intelligence import analyze_url
from src.extraction.indicators import MAX_EVIDENCE_CHARS, extract_indicators
from src.ml.message_inference import PROJECT_ROOT
from src.ml.url_features import MAX_URL_CHARS
from src.preprocessing.text_preprocessing import normalize_text
from src.storage.repositories import DuplicateReportError, report_exists, save_report
from src.storage.schema import ORIGINS, SYNTHETIC_STATUS

ANALYSIS_VERSION = "phase5-6-v1"
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}", re.ASCII)


def _checked_text(value: str | None, field: str, limit: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"{field} must be text or None.")
    if len(value) > limit or "\x00" in value:
        raise ValueError(f"{field} exceeds its size limit or contains a NUL.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"{field} must contain valid Unicode.") from error
    return value


def _utc(value: str | None, *, default_now: bool = False) -> str | None:
    if value is None:
        return datetime.now(timezone.utc).isoformat(timespec="microseconds") if default_now else None
    if not isinstance(value, str):
        raise TypeError("Timestamps must be ISO-8601 strings with a UTC offset.")
    try:
        timestamp = datetime.fromisoformat(value)
        if timestamp.utcoffset() is None:
            raise ValueError
        return timestamp.astimezone(timezone.utc).isoformat(timespec="microseconds")
    except (ValueError, OverflowError):
        raise ValueError("Timestamps must be ISO-8601 strings with a UTC offset.") from None


def _message_projection(result: dict) -> dict:
    """Keep derived results and offsets while avoiding another copy of raw text."""
    projected = {key: result[key] for key in (
        "status", "input_validation", "script", "primary", "english_spam",
        "category_status", "uncertainty", "warnings", "limitations",
    )}
    for field in ("category_suggestions", "tactics"):
        projected[field] = [
            {"label": entry["label"], "rule_id": entry["rule_id"], "evidence": [
                {key: value for key, value in span.items() if key != "text"} for span in entry["evidence"]
            ]} for entry in result[field]
        ]
    return projected


def submit_report(
    connection: sqlite3.Connection, *,
    original_message: str | None = None, submitted_url: str | None = None,
    incident_description: str | None = None, source_platform: str | None = None,
    reported_language: str | None = None, reported_at: str | None = None,
    incident_at: str | None = None, report_id: str | None = None, data_origin: str = "real",
    verification_status: str | None = None, evidence_provenance: dict | None = None,
    synthetic_mode: bool = False, model_root: Path = PROJECT_ROOT,
) -> dict:
    """Preserve one incident even if its text duplicates another report."""
    if data_origin not in ORIGINS or type(synthetic_mode) is not bool or synthetic_mode != (data_origin == "synthetic"):
        raise ValueError("Synthetic fixture mode requires an explicit synthetic origin, and vice versa.")
    initial = SYNTHETIC_STATUS if synthetic_mode else "unverified"
    if verification_status is not None and verification_status != initial:
        raise ValueError("New reports must enter in their origin's initial unverified state.")
    original_message = _checked_text(original_message, "original_message", MAX_MESSAGE_CHARS)
    submitted_url = _checked_text(submitted_url, "submitted_url", MAX_URL_CHARS + 8)
    incident_description = _checked_text(incident_description, "incident_description", MAX_EVIDENCE_CHARS)
    source_platform = _checked_text(source_platform, "source_platform", 60)
    reported_language = _checked_text(reported_language, "reported_language", 32)
    if not any(normalize_text(field) for field in (original_message, submitted_url, incident_description)):
        raise ValueError("Provide some incident evidence.")
    if report_id is None:
        report_id = ("SYNTH-" if synthetic_mode else "RPT-") + uuid4().hex
    if not isinstance(report_id, str) or not _ID.fullmatch(report_id):
        raise ValueError("Report ID must be an opaque 1–64 character identifier starting with a letter.")
    if not synthetic_mode and report_id.upper().startswith("SYNTH-"):
        raise ValueError("The SYNTH- prefix is reserved for fictional reports.")
    if report_exists(connection, report_id):
        raise DuplicateReportError("The report ID already exists.")
    recorded_at, happened_at = _utc(reported_at, default_now=True), _utc(incident_at)
    if evidence_provenance is not None and (
        not isinstance(evidence_provenance, dict)
        or set(evidence_provenance) - {"fixture_sha256", "supersedes_report_id", "source_note"}
        or any(not isinstance(value, str) or len(value) > 200 for value in evidence_provenance.values())
    ):
        raise ValueError("Unknown or invalid provenance metadata.")
    provenance = {"source_kind": "synthetic_fixture" if synthetic_mode else "local_submission",
                  **(evidence_provenance or {})}
    report = {
        "report_id": report_id, "original_message": original_message, "submitted_url": submitted_url,
        "incident_description": incident_description, "source_platform": source_platform,
        "reported_language": reported_language, "reported_at": recorded_at, "incident_at": happened_at,
        "data_origin": data_origin, "verification_status": initial,
        "analysis_version": ANALYSIS_VERSION, "evidence_provenance": provenance,
    }
    analyses = {}
    if normalize_text(original_message):
        analyses["message"] = _message_projection(analyze_message(original_message, model_root=model_root))
    if normalize_text(submitted_url):
        url_result = analyze_url(submitted_url, model_root=model_root)
        analyses["url"] = {key: value for key, value in url_result.items() if key != "original_url"}
    extraction = extract_indicators(
        original_message, submitted_url=submitted_url, incident_description=incident_description,
        source_platform=source_platform, synthetic_mode=synthetic_mode,
    )
    save_report(connection, report, extraction, analyses)
    return {
        "status": "saved", "report_id": report_id, "data_origin": data_origin,
        "verification_status": initial, "reported_at": recorded_at, "analysis_version": ANALYSIS_VERSION,
        "canonical_indicator_count": extraction["canonical_count"], "occurrence_count": extraction["occurrence_count"],
        "analysis_status": {key: value["status"] for key, value in analyses.items()},
        "url_classification_status": analyses.get("url", {}).get("prediction", {}).get("status"),
    }
