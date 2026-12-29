"""Bound-parameter evidence writes, verification updates, and exact indicator queries."""

from datetime import datetime, timezone
import json
import sqlite3

from src.storage.database import write_transaction
from src.storage.schema import ORIGINS, SYNTHETIC_STATUS, VERIFICATION_STATES

_ROLE_MATCHES = ("reported_caller", "requested_payment_receiver", "suspicious_link",
                 "impersonated_seller_handle", "impersonated_support_handle")
_TRANSITIONS = {
    "unverified": {"under_review", "disputed"},
    "under_review": {"verified", "disputed", "rejected"},
    "verified": {"under_review", "disputed"},
    "disputed": {"under_review"},
    "rejected": {"under_review", "disputed"},
}


class DuplicateReportError(ValueError):
    """A report ID is already assigned to immutable original evidence."""


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True)


def report_exists(connection: sqlite3.Connection, report_id: str) -> bool:
    return connection.execute("SELECT 1 FROM reports WHERE report_id = ?", (report_id,)).fetchone() is not None


def save_report(connection: sqlite3.Connection, report: dict, extraction: dict, analyses: dict) -> None:
    with write_transaction(connection):
        if report_exists(connection, report["report_id"]):
            raise DuplicateReportError("The report ID already exists.")
        connection.execute(
            """INSERT INTO reports (
                report_id, original_message, submitted_url, incident_description, source_platform,
                reported_language, reported_at, incident_at, data_origin, verification_status,
                analysis_version, evidence_provenance_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                report["report_id"], report["original_message"], report["submitted_url"], report["incident_description"],
                report["source_platform"], report["reported_language"], report["reported_at"], report["incident_at"],
                report["data_origin"], report["verification_status"], report["analysis_version"],
                _json(report["evidence_provenance"]),
            ),
        )
        for group in extraction["indicators"]:
            scope = group["scope"]
            if group["indicator_type"] == "social_handle" and not scope:
                scope = "unscoped:" + report["report_id"]
            key = (group["indicator_type"], group["normalized_value"], scope)
            connection.execute(
                """INSERT INTO indicators (indicator_type, normalized_value, scope) VALUES (?, ?, ?)
                   ON CONFLICT(indicator_type, normalized_value, scope) DO NOTHING""", key,
            )
            indicator_id = connection.execute(
                "SELECT indicator_id FROM indicators WHERE indicator_type = ? AND normalized_value = ? AND scope = ?", key,
            ).fetchone()[0]
            for item in group["occurrences"]:
                context = item["supporting_evidence"]
                text = report[item["source_field"]]
                if (
                    not isinstance(text, str)
                    or not 0 <= context["start"] <= item["start"] < item["end"] <= context["end"] <= len(text)
                    or text[item["start"]:item["end"]] != item["raw_value"]
                    or text[context["start"]:context["end"]] != context["text"]
                ):
                    raise ValueError("Indicator occurrence does not match the preserved report.")
                connection.execute(
                    """INSERT INTO indicator_occurrences (
                       report_id, indicator_id, source_field, start_offset, end_offset, context_start, context_end,
                       raw_value, contextual_role, extraction_method, matched_rule_id,
                       provider, platform, currency, comparison_key, warnings_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (report["report_id"], indicator_id, item["source_field"], item["start"], item["end"],
                     context["start"], context["end"], item["raw_value"], item["contextual_role"],
                     item["extraction_method"], item["matched_rule_id"], item["provider"], item["platform"],
                     item["currency"], item["comparison_key"], _json(item["warnings"])),
                )
        for service, result in analyses.items():
            connection.execute(
                "INSERT INTO analysis_results (report_id, service, analysis_version, result_json) VALUES (?, ?, ?, ?)",
                (report["report_id"], service, report["analysis_version"], _json(result)),
            )


def get_report(connection: sqlite3.Connection, report_id: str, *, include_evidence: bool = False) -> dict | None:
    """Retrieve one report; raw originals require explicit local opt-in."""
    row = connection.execute("SELECT * FROM reports WHERE report_id = ?", (report_id,)).fetchone()
    if row is None:
        return None
    report = dict(row)
    provenance = json.loads(report.pop("evidence_provenance_json"))
    history = json.loads(report.pop("verification_history_json"))
    report["evidence_provenance"] = provenance if include_evidence else {
        key: value for key, value in provenance.items() if key in {"source_kind", "fixture_sha256"}
    }
    report["verification_history"] = history if include_evidence else [
        {key: event[key] for key in ("from", "to", "at")} for event in history
    ]
    if include_evidence:
        report["analysis_results"] = {
            record["service"]: json.loads(record["result_json"]) for record in connection.execute(
                "SELECT service, result_json FROM analysis_results WHERE report_id = ?", (report_id,),
            )
        }
        report["indicator_occurrences"] = [dict(record) for record in connection.execute(
            """SELECT o.occurrence_id, i.indicator_type, i.normalized_value, i.scope, o.source_field, o.start_offset,
                      o.end_offset, o.context_start, o.context_end, o.contextual_role, o.raw_value,
                      o.extraction_method, o.matched_rule_id, o.provider, o.platform, o.currency,
                      o.comparison_key, o.warnings_json
               FROM indicator_occurrences o JOIN indicators i USING (indicator_id)
               WHERE o.report_id = ? ORDER BY o.occurrence_id""", (report_id,),
        )]
    else:
        for key in ("original_message", "submitted_url", "incident_description"):
            report.pop(key)
    return report


def update_verification_status(
    connection: sqlite3.Connection, report_id: str, status: str, *, reviewer: str, reason: str,
) -> dict:
    """Local review transition; changes status/history only, never evidence."""
    if status not in VERIFICATION_STATES or not isinstance(reviewer, str) or not isinstance(reason, str):
        raise ValueError("A valid status, reviewer and reason are required.")
    if not (0 < len(reviewer.strip()) <= 100 and 0 < len(reason.strip()) <= 1000):
        raise ValueError("A valid status, reviewer and reason are required.")
    with write_transaction(connection):
        row = connection.execute(
            "SELECT data_origin, verification_status, verification_history_json FROM reports WHERE report_id = ?",
            (report_id,),
        ).fetchone()
        if row is None:
            raise KeyError("Report not found.")
        previous = row["verification_status"]
        if row["data_origin"] == "synthetic" or status not in _TRANSITIONS.get(previous, ()):
            raise ValueError("Verification transition is not allowed.")
        history = json.loads(row["verification_history_json"])
        history.append({"from": previous, "to": status, "reviewer": reviewer.strip(),
                        "reason": reason.strip(), "at": datetime.now(timezone.utc).isoformat()})
        connection.execute(
            "UPDATE reports SET verification_status = ?, verification_history_json = ? WHERE report_id = ?",
            (status, _json(history), report_id),
        )
    return {"report_id": report_id, "previous_status": previous, "verification_status": status}


def lookup_normalized(
    connection: sqlite3.Connection, kinds: tuple[str, ...], value: str, *,
    scope: str | None = None, data_origin: str | None = None,
    verification_status: str | None = None, exclude_synthetic: bool = False, limit: int = 50,
) -> dict:
    """Return exact-match provenance and pointers, omitting raw evidence by default."""
    if data_origin is not None and data_origin not in ORIGINS:
        raise ValueError("Invalid origin filter.")
    if verification_status is not None and verification_status not in (*VERIFICATION_STATES, SYNTHETIC_STATUS):
        raise ValueError("Invalid verification filter.")
    if type(limit) is not int or not 1 <= limit <= 200 or not kinds:
        raise ValueError("limit must be an integer from 1 to 200.")
    placeholders = ",".join("?" for _ in kinds)
    predicates = [f"i.indicator_type IN ({placeholders})", "i.normalized_value = ?"]
    args = [*kinds, value]
    for clause, option in (
        ("i.scope = ?", scope), ("r.data_origin = ?", data_origin),
        ("r.verification_status = ?", verification_status),
        ("r.data_origin <> ?", "synthetic" if exclude_synthetic else None),
    ):
        if option is not None:
            predicates.append(clause)
            args.append(option)
    where = " AND ".join(predicates)
    cte = f"""
        WITH matched AS (
            SELECT r.report_id, r.reported_at, r.incident_at, r.data_origin, r.verification_status,
                   r.source_platform, r.evidence_provenance_json, i.indicator_type, o.contextual_role,
                   o.source_field, o.start_offset, o.end_offset, o.context_start, o.context_end,
                   o.matched_rule_id, o.extraction_method, o.provider, o.platform, o.occurrence_id
            FROM indicators i JOIN indicator_occurrences o USING (indicator_id)
            JOIN reports r USING (report_id)
            WHERE {where}
        )
    """
    role_slots = ",".join("?" for _ in _ROLE_MATCHES)
    stats = dict(connection.execute(
        cte + f"""SELECT COUNT(DISTINCT report_id) AS distinct_report_count,
                         COUNT(*) AS occurrence_count, MIN(reported_at) AS first_reported_at,
                         MAX(reported_at) AS last_reported_at,
                         COUNT(DISTINCT CASE WHEN contextual_role IN ({role_slots}) THEN report_id END)
                            AS suspicious_role_report_count,
                         COUNT(DISTINCT CASE WHEN data_origin = 'synthetic' THEN report_id END)
                            AS synthetic_report_count
                  FROM matched""",
        (*args, *_ROLE_MATCHES),
    ).fetchone())
    result = {}
    for row in connection.execute(
        cte + """, wanted AS (
                      SELECT report_id FROM matched GROUP BY report_id
                      ORDER BY MAX(reported_at) DESC, report_id LIMIT ?
                  )
                  SELECT matched.* FROM matched JOIN wanted USING (report_id)
                  ORDER BY reported_at DESC, report_id, occurrence_id""",
        (*args, limit),
    ):
        entry = dict(row)
        provenance = json.loads(entry.pop("evidence_provenance_json"))
        report_fields = ("report_id", "reported_at", "incident_at", "data_origin", "verification_status", "source_platform")
        report_meta = {key: entry.pop(key) for key in report_fields}
        report_meta["evidence_provenance"] = {
            key: provenance[key] for key in ("source_kind", "fixture_sha256") if key in provenance
        }
        item = result.setdefault(report_meta["report_id"], {**report_meta, "occurrences": []})
        entry["suspicious_role"] = entry["contextual_role"] in _ROLE_MATCHES
        item["occurrences"].append(entry)
    return {**stats, "reports": list(result.values()), "truncated": stats["distinct_report_count"] > len(result)}
