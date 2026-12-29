"""Local database selection and display-safe adapters for the existing services."""

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import os
from tempfile import TemporaryDirectory

from src.analysis.message_intelligence import analyze_message
from src.analysis.url_intelligence import analyze_url
from src.extraction.indicators import extract_indicators
from src.ml.message_inference import PROJECT_ROOT
from src.preprocessing.text_preprocessing import normalize_text
from src.services.indicator_search import search_indicator
from src.services.report_service import submit_report
from src.services.seed_demo import DEFAULT_DATABASE, seed_demo_database
from src.storage import open_database
from src.storage.repositories import DuplicateReportError
from src.ui.presentation import label

DEMO_FIELDS = {
    "original_message": "অর্ডারের তথ্য। Your order is ready. Pay an advance fee to PAYMENT_ID_001. "
    "Click https://jobs.example/apply.",
    "submitted_url": "https://jobs.example/apply",
    "incident_description": "A seller asked for an advance payment before delivery.",
    "source_platform": "SMS",
}
EVIDENCE_FIELDS = ("original_message", "submitted_url", "incident_description")
INPUT_FIELDS = (*EVIDENCE_FIELDS, "source_platform")
LOOKUP_LABELS = {
    "phone": "Phone", "payment_id": "Payment identifier", "url": "Full URL",
    "email": "Email", "hostname": "Hostname", "registered_domain": "Registered domain",
}


def _publish_seeded_database(complete: Path, path: Path) -> None:
    """Atomically publish a freshly seeded database without overwriting an existing file."""
    try:
        os.link(complete, path)
        return
    except FileExistsError:
        return
    except (PermissionError, NotImplementedError):
        if os.name != "nt":
            raise
    # Windows rename fails if the destination already exists. A check followed
    # by replace would leave a race in which another session could lose its file.
    try:
        os.rename(complete, path)
    except FileExistsError:
        return


def open_workspace(origin: str):
    """Open a physically separate local workspace and check every stored origin."""
    if origin not in {"synthetic", "real"}:
        raise ValueError("Unknown workspace.")
    demo = origin == "synthetic"
    demo_path = Path(os.environ.get("SCAMGRAPH_DEMO_DB", PROJECT_ROOT / "data/demo/streamlit-fictional.sqlite3")).resolve()
    real_path = Path(os.environ.get("SCAMGRAPH_REAL_DB", PROJECT_ROOT / "data/private/streamlit-local.sqlite3")).resolve()
    if demo_path == real_path or DEFAULT_DATABASE.resolve() in (demo_path, real_path):
        raise ValueError("Choose separate application database paths.")
    path = demo_path if demo else real_path
    path.parent.mkdir(parents=True, exist_ok=True)
    if demo and path.exists() and path.is_file() and path.stat().st_size == 0:
        # A zero-byte leftover is not a database; remove only that empty file so
        # the fictional workspace can be seeded. Non-empty files are never replaced.
        path.unlink()
    if demo and not path.exists():
        # Publish a complete seed so a second browser session never sees a partial fixture.
        with TemporaryDirectory(dir=path.parent) as temporary:
            complete = Path(temporary) / "seed.sqlite3"
            seed_demo_database(complete)
            _publish_seeded_database(complete, path)
    connection = open_database(path)
    try:
        if connection.execute("SELECT 1 FROM reports WHERE data_origin <> ? LIMIT 1", (origin,)).fetchone():
            raise ValueError("The database contains reports for another workspace.")
        if demo and not connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'trigger' AND name = 'demo_synthetic_only'"
        ).fetchone():
            raise ValueError("This file is not an initialized competition database.")
    except BaseException:
        connection.close()
        raise
    return connection


def evidence_reference(
    occurrence: dict, report_id: str | None = None, *, indicator_type: str | None = None,
) -> dict:
    """Return pointers for display, deliberately omitting source and context text."""
    return {
        "Report": report_id,
        "Occurrence": occurrence.get("occurrence_id"),
        "Type": label(indicator_type or occurrence.get("indicator_type")),
        "Role": label(occurrence.get("contextual_role")),
        "Field": label(occurrence.get("source_field")),
        "Start": occurrence.get("start_offset", occurrence.get("start")),
        "End": occurrence.get("end_offset", occurrence.get("end")),
        "Rule": occurrence.get("matched_rule_id"),
    }


def lookup_choices(connection, origin: str, report_id: str) -> dict:
    """Offer masked evidence references belonging to the saved case."""
    rows = connection.execute(
        """SELECT o.occurrence_id, i.indicator_type, o.contextual_role
           FROM reports r JOIN indicator_occurrences o USING (report_id)
           JOIN indicators i USING (indicator_id)
           WHERE r.data_origin = ? AND r.report_id = ? ORDER BY o.occurrence_id""", (origin, report_id),
    )
    return {row[0]: f"{label(row[1])} · {label(row[2])} · Evidence #{row[0]}"
            for row in rows if row[1] in LOOKUP_LABELS}


def lookup_saved_indicator(connection, origin: str, report_id: str, occurrence_id: int) -> tuple | None:
    """Resolve an opaque occurrence only in the source report's active origin."""
    row = connection.execute(
        """SELECT i.indicator_type, i.normalized_value, i.scope
           FROM reports r JOIN indicator_occurrences o USING (report_id)
           JOIN indicators i USING (indicator_id)
           WHERE r.data_origin = ? AND r.report_id = ? AND o.occurrence_id = ?""",
        (origin, report_id, occurrence_id),
    ).fetchone()
    if row is None or row[0] not in LOOKUP_LABELS:
        return None
    kind, value, scope = row
    result = search_indicator(connection, kind, value, scope=scope or None, data_origin=origin,
                              synthetic_mode=origin == "synthetic")
    return LOOKUP_LABELS[kind], result


def _text_observations(entries: list[dict]) -> list[dict]:
    return [
        {"Observation": label(entry["label"]), "Rule": entry["rule_id"], "Message spans": ", ".join(
            f"{span['start']}–{span['end']}" for span in entry["evidence"]
        )}
        for entry in entries
    ]


def preview_report(fields: dict, origin: str) -> dict:
    """Call the existing analyzers and retain only safe fields for display."""
    if not any(normalize_text(fields[key]) for key in EVIDENCE_FIELDS):
        raise ValueError("Enter a message, URL, or incident description.")
    if any("\x00" in (value or "") for value in fields.values()):
        raise ValueError("Remove unsupported null characters.")
    message = analyze_message(fields["original_message"]) if normalize_text(fields["original_message"]) else None
    url = analyze_url(fields["submitted_url"]) if normalize_text(fields["submitted_url"]) else None
    indicators = extract_indicators(**fields, synthetic_mode=origin == "synthetic")
    message_view = None if message is None else {
        "status": message["primary"]["status"],
        "label": message["primary"]["label"],
        "reason": message["primary"]["reason"],
        "category_status": message["category_status"],
        "categories": _text_observations(message["category_suggestions"]),
        "tactics": _text_observations(message["tactics"]),
        "scores": message["primary"].get("scores"),
        "score_kind": message["primary"].get("score_kind"),
        "model_id": message["primary"].get("model_id"),
    }
    url_view = None if url is None else {
        "valid": url["validation"]["valid"],
        "status": url["prediction"]["status"],
        "reason": url["prediction"]["reason"],
        "scheme": (url["parsed"] or {}).get("scheme"),
        "subdomains": (url["parsed"] or {}).get("subdomain_count"),
        "observations": [item["kind"] for item in url["observations"]],
    }
    return {
        "message": message_view,
        "url": url_view,
        "indicators": [
            evidence_reference({**item, "indicator_type": group["indicator_type"]})
            for group in indicators["indicators"] for item in group["occurrences"]
        ],
    }


def save_draft(connection, fields: dict, origin: str, report_id: str) -> None:
    """Retry the same submission ID safely, including after an interrupted UI response."""
    try:
        submit_report(
            connection, **fields, data_origin=origin, synthetic_mode=origin == "synthetic",
            report_id=report_id, evidence_provenance={"source_note": "Local Streamlit submission"},
        )
    except DuplicateReportError:
        existing = connection.execute(
            """SELECT original_message, submitted_url, incident_description, source_platform, data_origin
               FROM reports WHERE report_id = ?""", (report_id,)
        ).fetchone()
        if existing is None or tuple(existing) != (*[fields[key] for key in INPUT_FIELDS], origin):
            raise


def graph_summary(graph) -> dict:
    """Count only metadata from the already origin-filtered graph."""
    reports = [row for _, row in graph.nodes(data=True) if row["bipartite"] == 0]
    days = Counter(
        datetime.fromisoformat(row["reported_at"]).astimezone(timezone.utc).date().isoformat()
        for row in reports
    )
    return {
        "report_count": len(reports),
        "occurrence_count": sum(len(edge["occurrences"]) for _, _, edge in graph.edges(data=True)),
        "indicator_types": Counter(row["kind"] for _, row in graph.nodes(data=True) if row["bipartite"] == 1),
        "daily_counts": dict(sorted(days.items())),
    }
