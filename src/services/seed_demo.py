"""Populate a separate, synthetic-only demonstration database through submission."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from src.ml.message_inference import PROJECT_ROOT
from src.services.report_service import _utc, submit_report
from src.storage.database import open_database
from src.storage.repositories import get_report
from src.storage.schema import SYNTHETIC_STATUS

REPORTS_SHA256 = "5e6e1deef9eda2f1c7380cf41b24f4ae4f7371123bd1c9fe08e3148eca5a8c8a"
DEFAULT_DATABASE = PROJECT_ROOT / "data/demo/scamgraph-fictional.sqlite3"


def load_approved_reports(root: Path = PROJECT_ROOT) -> list[dict]:
    raw = (root / "data/synthetic/investigation_reports.json").read_bytes()
    if sha256(raw).hexdigest() != REPORTS_SHA256:
        raise ValueError("Approved synthetic reports SHA-256 mismatch.")
    reports = json.loads(raw)["reports"]
    ids = {item["report_id"] for item in reports}
    if len(reports) != 40 or ids != {f"SYNTH-{i:03}" for i in range(1, 41)}:
        raise ValueError("The 40 approved fixture IDs are required.")
    if any(row["data_origin"] != "synthetic" or row["verification_status"] != SYNTHETIC_STATUS for row in reports):
        raise ValueError("The demonstration accepts only unverified synthetic fixture evidence.")
    return reports


def _inputs(row: dict) -> dict:
    return {
        "report_id": row["report_id"], "original_message": row["original_message"],
        "submitted_url": row["submitted_url"], "incident_description": row["incident_description"],
        "source_platform": row["source_platform"], "reported_language": row["language"],
        "reported_at": _utc(row["reported_at"]), "incident_at": _utc(row["incident_at"]),
        "data_origin": row["data_origin"], "verification_status": row["verification_status"],
    }


def seed_demo_database(path: Path = DEFAULT_DATABASE, *, root: Path = PROJECT_ROOT) -> dict:
    reports = load_approved_reports(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = open_database(path)
    try:
        expected = {row["report_id"]: _inputs(row) for row in reports}
        existing = {row[0] for row in connection.execute("SELECT report_id FROM reports")}
        if not existing <= expected.keys():
            raise ValueError("Use a separate database containing only approved fixture reports.")
        for rid in existing:
            saved = get_report(connection, rid, include_evidence=True)
            if any(saved[key] != value for key, value in expected[rid].items()) or (
                saved["evidence_provenance"].get("fixture_sha256") != REPORTS_SHA256
            ):
                raise ValueError("Existing fixture evidence differs; choose an empty demonstration database.")
        connection.execute(
            """CREATE TRIGGER IF NOT EXISTS demo_synthetic_only
               BEFORE INSERT ON reports WHEN NEW.data_origin <> 'synthetic'
               BEGIN SELECT RAISE(ABORT, 'This demonstration database accepts only synthetic reports'); END"""
        )
        for rid, fields in expected.items():
            if rid not in existing:
                submit_report(
                    connection, **fields, synthetic_mode=True, model_root=root,
                    evidence_provenance={"fixture_sha256": REPORTS_SHA256},
                )
        ids = [row[0] for row in connection.execute("SELECT report_id FROM reports ORDER BY report_id")]
        if set(ids) != expected.keys() or connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("Demonstration database coverage or foreign-key audit failed.")
        return {
            "reports_inserted": len(ids) - len(existing), "already_present": len(existing),
            "report_count": len(ids), "all_expected_ids_present": True,
            "indicator_count": connection.execute("SELECT COUNT(*) FROM indicators").fetchone()[0],
            "occurrence_count": connection.execute("SELECT COUNT(*) FROM indicator_occurrences").fetchone()[0],
            "analysis_count": connection.execute("SELECT COUNT(*) FROM analysis_results").fetchone()[0],
            "synthetic_only": True,
        }
    finally:
        connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed a separate fictional evidence database.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    print(json.dumps(seed_demo_database(args.database), indent=2))
