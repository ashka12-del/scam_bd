"""Validation checks for the ScamGraph BD synthetic investigation dataset."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

REQUIRED_REPORT_FIELDS = {
    "report_id",
    "original_message",
    "submitted_url",
    "incident_description",
    "source_platform",
    "language",
    "reported_at",
    "incident_at",
    "data_origin",
    "verification_status",
    "scenario_id",
}

ALLOWED_ROLES = {
    "reported_caller",
    "requested_payment_receiver",
    "victim_or_reporter_contact",
    "customer_support_contact",
    "unrelated_referenced_identifier",
    "suspicious_link",
    "requested_advance_fee",
    "requested_registration_fee",
    "requested_deposit",
    "requested_amount",
    "mentioned_amount",
    "promised_prize_amount",
    "claimed_transfer_amount",
    "transferred_amount",
    "reported_sender_email",
    "impersonated_support_handle",
    "impersonated_seller_handle",
}

ALLOWED_DOMAINS_SUFFIXES = (".example", "example.com", "example.org", "example.net")
REAL_BD_PHONE_RE = re.compile(r"(?:\+?8801[3-9]\d{8}|\b01[3-9]\d{8}\b)")


def validate_synthetic_dataset(synthetic_dir: Path) -> dict:
    """Validate structure, IDs, timestamps, ground-truth consistency, and fictional safety."""
    reports_data = json.loads((synthetic_dir / "investigation_reports.json").read_text(encoding="utf-8"))
    gt_data = json.loads((synthetic_dir / "investigation_ground_truth.json").read_text(encoding="utf-8"))
    reports = reports_data["reports"]
    expectations = gt_data["report_expectations"]
    rels = gt_data["relationship_expectations"]

    report_ids = [r["report_id"] for r in reports]
    assert len(report_ids) == len(set(report_ids)), "Duplicate report_id found."
    report_id_set = set(report_ids)

    for r in reports:
        assert REQUIRED_REPORT_FIELDS.issubset(r.keys()), f"Missing fields in {r.get('report_id')}"
        assert r["data_origin"] == "synthetic"
        assert r["verification_status"] == "unverified_synthetic_fixture"
        datetime.fromisoformat(r["reported_at"].replace("Z", "+00:00"))
        if r["incident_at"] is not None:
            datetime.fromisoformat(r["incident_at"].replace("Z", "+00:00"))
        assert not REAL_BD_PHONE_RE.search(r["original_message"]), f"Real-looking BD phone in {r['report_id']}"
        if r["submitted_url"]:
            assert any(dom in r["submitted_url"] for dom in ALLOWED_DOMAINS_SUFFIXES), f"Non-reserved URL in {r['report_id']}"

    exp_ids = [e["report_id"] for e in expectations]
    assert set(exp_ids) == report_id_set, "Ground-truth report_ids do not match reports."

    for e in expectations:
        for ind in e["expected_indicators"]:
            assert ind["contextual_role"] in ALLOWED_ROLES, f"Invalid role: {ind['contextual_role']}"

    for pair in rels["expected_positive_pairs"] + rels["expected_negative_pairs"]:
        assert pair["report_a"] in report_id_set and pair["report_b"] in report_id_set

    for path in rels["expected_investigation_paths"]:
        assert len(path["reports"]) >= 3
        for rid in path["reports"]:
            assert rid in report_id_set

    return {
        "valid": True,
        "report_count": len(reports),
        "positive_pairs": len(rels["expected_positive_pairs"]),
        "negative_pairs": len(rels["expected_negative_pairs"]),
        "investigation_paths": len(rels["expected_investigation_paths"]),
    }


if __name__ == "__main__":
    res = validate_synthetic_dataset(Path("data/synthetic"))
    print(json.dumps(res, indent=2))
