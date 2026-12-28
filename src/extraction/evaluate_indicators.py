"""Measure approved synthetic extraction and check persisted demo evidence."""

from hashlib import sha256
import json
from pathlib import Path

from src.extraction.indicators import extract_indicators
from src.ml.message_inference import PROJECT_ROOT
from src.services.indicator_search import search_indicator
from src.services.seed_demo import DEFAULT_DATABASE, REPORTS_SHA256, load_approved_reports
from src.storage.database import open_database

TRUTH_SHA256 = "0e2ef2a8660e7a8b0f0250465e437b90fbcdc92748f1ac9d3cb481adc56d987f"
# These inspected fixture messages contain no phone, payment ID, URL, email,
# host, domain, social handle, or labeled transaction/reference identifier.
# Amounts are deliberately outside this manual negative review.
CONTACT_CONTROLS = {"SYNTH-025", "SYNTH-026", "SYNTH-028", "SYNTH-029", "SYNTH-030", "SYNTH-031", "SYNTH-033"}
CONTACT_TYPES = {
    "phone", "payment_id", "url", "email", "hostname", "registered_domain",
    "social_handle", "transaction_id", "reference_id",
}
ROLE_CONTROLS = {"SYNTH-021", "SYNTH-022", "SYNTH-023", "SYNTH-024"}
PRIVATE_ROLES = {"customer_support_contact", "victim_or_reporter_contact"}


def _truth(root: Path) -> dict:
    raw = (root / "data/synthetic/investigation_ground_truth.json").read_bytes()
    if sha256(raw).hexdigest() != TRUTH_SHA256:
        raise ValueError("Approved synthetic ground truth SHA-256 mismatch.")
    return json.loads(raw)


def _metrics(tp: int, fp: int, fn: int, unreviewed: int, reviewed_negative: int) -> dict:
    return {
        "tp": tp, "fp_reviewed": fp, "fn_annotated": fn, "unreviewed_predictions": unreviewed,
        "reviewed_negative_observations": reviewed_negative,
        "precision_on_known_pairs": tp / (tp + fp) if tp + fp and reviewed_negative else None,
        "recall_on_annotated_positives": tp / (tp + fn) if tp + fn else None,
        "f1_on_known_pairs": 2 * tp / (2 * tp + fp + fn) if tp + fn and reviewed_negative else None,
    }


def _score(records: list[dict], field: str, *, role: bool = False) -> dict:
    """Score annotated positives and explicitly reviewed negative predictions only."""
    buckets, misses, wrong = {}, [], []
    role_universe = {
        item["contextual_role"] for record in records for item in record["expected"] + record["actual"]
    } if role else set()

    def key(value: dict) -> tuple:
        base = (value["indicator_type"], value[field])
        return (*base, value["contextual_role"]) if role else base

    def count(label, index):
        buckets.setdefault(label, [0, 0, 0, 0, 0])[index] += 1

    for record in records:
        report_id = record["report_id"]
        expected = {key(item) for item in record["expected"]}
        predicted = {key(item) for item in record["actual"]}
        if field != "raw_value":
            predicted |= {key(item) for item in record["derived"]} if not role else set()
        if not role and report_id in CONTACT_CONTROLS:
            for label in CONTACT_TYPES:
                count(label, 4)
        # A human-reviewed contact-role comparison applies only to the
        # annotated contacts in these four explicit role-control messages.
        verified_private = {
            key(item) for item in record["expected"]
            if item["contextual_role"] in PRIVATE_ROLES
        } if role and report_id in ROLE_CONTROLS else set()
        original_predictions = {
            key(item) for item in record["actual"] if item["source_field"] == "original_message"
        }
        for annotation in verified_private:
            for alternate in role_universe - {annotation[-1]}:
                count(alternate, 4)
        for item in expected:
            label = item[-1] if role else item[0]
            count(label, 0 if item in predicted else 2)
            if item not in predicted:
                misses.append({"report_id": report_id, "label": label})
        for item in predicted - expected:
            label = item[-1] if role else item[0]
            reviewed = (
                item in original_predictions and any(item[:-1] == annotated[:-1] for annotated in verified_private)
                if role else report_id in CONTACT_CONTROLS and item[0] in CONTACT_TYPES
            )
            if reviewed:
                count(label, 1)
                wrong.append({"report_id": report_id, "label": label})
            else:
                count(label, 3)
    total = [sum(row[i] for row in buckets.values()) for i in range(5)]
    return {
        "aggregate": _metrics(*total),
        "by_label": {name: _metrics(*values) for name, values in sorted(buckets.items())},
        "misses": sorted(misses, key=lambda x: (x["report_id"], x["label"])),
        "reviewed_false_positives": sorted(wrong, key=lambda x: (x["report_id"], x["label"])),
        "unreviewed_by_label": dict(sorted((name, row[3]) for name, row in buckets.items() if row[3])),
    }


def development_evaluation(root: Path = PROJECT_ROOT, *, database: Path | None = None) -> dict:
    if database is not None and not database.is_file():
        raise FileNotFoundError("Seed the fictional demonstration before the historical lookup audit.")
    reports = load_approved_reports(root)
    truth = _truth(root)
    expectations = {item["report_id"]: item for item in truth["report_expectations"]}
    records, by_id = [], {}
    valid_spans, total, unknown, span_anchors, expected_anchors = 0, 0, 0, 0, 0
    for report in reports:
        rid = report["report_id"]
        result = extract_indicators(
            report["original_message"], submitted_url=report["submitted_url"],
            incident_description=report["incident_description"], source_platform=report["source_platform"],
            synthetic_mode=True,
        )
        rows = [occurrence for group in result["indicators"] for occurrence in group["occurrences"]]
        by_id[rid] = rows
        expected = expectations[rid]["expected_indicators"]
        for row in rows:
            original = report[row["source_field"]]
            context = row["supporting_evidence"]
            total += 1
            valid_spans += (
                original[row["start"]:row["end"]] == row["raw_value"]
                and original[context["start"]:context["end"]] == context["text"]
                and context["start"] <= row["start"] < row["end"] <= context["end"]
            )
            unknown += row["contextual_role"] == "unknown"
        for annotation in expected:
            phrase = annotation["evidence_span"]
            # Some annotations describe a mention rather than giving an exact
            # substring; only literal anchors can check overlap against offsets.
            candidates = [
                (field, text.find(phrase), text.find(phrase) + len(phrase))
                for field, text in (("original_message", report["original_message"]),
                                    ("submitted_url", report["submitted_url"]),
                                    ("incident_description", report["incident_description"]))
                if text and phrase in text
            ]
            if candidates:
                expected_anchors += 1
                span_anchors += any(
                    row["indicator_type"] == annotation["indicator_type"]
                    and row["source_field"] == field and row["start"] < right and row["end"] > left
                    and row["normalized_value"] == annotation["normalized_value"]
                    for row in rows for field, left, right in candidates
                )
        records.append({
            "report_id": rid, "expected": expected,
            "actual": [row for row in rows if row["indicator_type"] not in {"hostname", "registered_domain"}],
            "derived": [row for row in rows if row["indicator_type"] in {"hostname", "registered_domain"}],
        })
    pairs, private_checks = [], []
    connection = open_database(database) if database is not None else None
    try:
        for path in truth["relationship_expectations"]["expected_investigation_paths"]:
            for a, b, value in zip(path["reports"][:-1], path["reports"][1:], path["via_indicators"], strict=True):
                kind = "url" if value.startswith(("https://", "http://")) else "payment_id"
                extracted = all(
                    any(row["indicator_type"] == kind and row["normalized_value"] == value for row in by_id[rid])
                    for rid in (a, b)
                )
                linked = None
                if connection is not None:
                    found = search_indicator(connection, kind, value, data_origin="synthetic", synthetic_mode=True)
                    linked = {a, b} <= {row["report_id"] for row in found["history"]["reports"]}
                pairs.append({"path_id": path["path_id"], "reports": [a, b], "indicator_type": kind,
                              "synthetic_value": value, "extracted_on_both_sides": extracted,
                              "historical_lookup_returned_both": linked})
        for rid in sorted(ROLE_CONTROLS):
            for item in expectations[rid]["expected_indicators"]:
                role = item["contextual_role"]
                if role not in PRIVATE_ROLES:
                    continue
                matches = {
                    row["contextual_role"] for row in by_id[rid]
                    if row["indicator_type"] == item["indicator_type"]
                    and row["normalized_value"] == item["normalized_value"]
                    and row["source_field"] == "original_message"
                }
                private_checks.append({
                    "report_id": rid, "indicator_type": item["indicator_type"], "expected_role": role,
                    "roles_found": sorted(matches), "passed": matches == {role},
                })
    finally:
        if connection is not None:
            connection.close()

    return {
        "evaluation": "synthetic_development_only", "reports": len(records),
        "fixture_sha256": {"reports": REPORTS_SHA256, "ground_truth": TRUTH_SHA256},
        "annotation_policy": "Positive annotations and separately reviewed fixture negatives; other predictions unreviewed.",
        "entity_raw_matching": _score(records, "raw_value"),
        "normalized_matching": _score(records, "normalized_value"),
        "role_matching": _score(records, "normalized_value", role=True),
        "observed_occurrences": total, "round_trip_valid_spans": valid_spans, "unknown_role_occurrences": unknown,
        "literal_expected_span_anchors": expected_anchors, "detected_literal_span_anchors": span_anchors,
        "reviewed_contact_negative_report_ids": sorted(CONTACT_CONTROLS),
        "role_negative_controls": private_checks, "expected_demo_path_pair_checks": pairs,
    }


if __name__ == "__main__":
    result = development_evaluation(database=DEFAULT_DATABASE if DEFAULT_DATABASE.is_file() else None)
    destination = PROJECT_ROOT / "reports/evaluation/indicator_extraction/synthetic_development.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for key in ("entity_raw_matching", "normalized_matching", "role_matching"):
        print(key, result[key]["aggregate"])
    print("Original spans:", result["round_trip_valid_spans"], "/", result["observed_occurrences"])
    print("Demo pair checks:", sum(row["extracted_on_both_sides"] for row in result["expected_demo_path_pair_checks"]))
    print("Private-role checks:", sum(row["passed"] for row in result["role_negative_controls"]), "/", len(result["role_negative_controls"]))
