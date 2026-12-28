"""Development-only evaluation against the approved fictional investigation fixtures."""

from hashlib import sha256
import json
from pathlib import Path

from src.analysis.message_intelligence import analyze_message
from src.analysis.scam_categories import CATEGORY_RULES
from src.analysis.social_engineering import CREDENTIAL_TACTICS
from src.ml.message_inference import PROJECT_ROOT


APPROVED_FIXTURES = {
    "investigation_reports.json": "5e6e1deef9eda2f1c7380cf41b24f4ae4f7371123bd1c9fe08e3148eca5a8c8a",
    "investigation_ground_truth.json": "0e2ef2a8660e7a8b0f0250465e437b90fbcdc92748f1ac9d3cb481adc56d987f",
}
CATEGORIES = {row[1] for row in CATEGORY_RULES}
TACTICS = {
    "urgency", "fear_or_threat", "time_pressure", "authority_impersonation",
    "reward_lure", "advance_fee", "credential_harvesting",
}
# Reviewed for the supplied message text only. These are extra development
# control judgments, separate from the fixture author's positive annotations.
CATEGORY_CONTROLS = {
    "SYNTH-023", "SYNTH-024", "SYNTH-027", "SYNTH-028", "SYNTH-029",
    "SYNTH-030", "SYNTH-031", "SYNTH-032", "SYNTH-033", "SYNTH-039",
}
TACTIC_CONTROLS = CATEGORY_CONTROLS - {"SYNTH-028"}
REFUNDABLE_DEPOSIT_EXAMPLE = (
    "Your shop order deposit is refundable. Pay advance 500 BDT under your signed agreement."
)


def _metrics(tp: int, fp: int, fn: int) -> dict:
    return {
        "true_positives": tp, "false_positives_on_reviewed_pairs": fp, "false_negatives": fn,
        "precision_on_known_pairs": tp / (tp + fp) if tp + fp else None,
        "recall_on_annotated_positives": tp / (tp + fn) if tp + fn else None,
        "f1_on_known_pairs": 2 * tp / (2 * tp + fp + fn) if tp + fn else None,
    }


def score_reviewed_pairs(records: list[dict], axis: str, labels: set[str], controls: set[str]) -> dict:
    """Count unreviewed label pairs separately instead of converting them to negatives."""
    fields = dict(categories="expected_categories", tactics="expected_social_engineering_tactics")
    counts, diagnostics = {}, {"missed_annotated_labels": [], "false_positives": [], "unreviewed_predictions": []}
    for label in sorted(labels):
        tp = fp = fn = unknown = 0
        negative_support = 0
        for record in records:
            report_id = record["id"]
            expected, predicted = record[fields[axis]], record[axis]
            reviewed_negative = report_id in controls
            detail = {"report_id": report_id, "label": label}
            if label in expected:
                if label in predicted:
                    tp += 1
                else:
                    fn += 1
                    diagnostics["missed_annotated_labels"].append(detail)
            elif reviewed_negative:
                negative_support += 1
                if label in predicted:
                    fp += 1
                    diagnostics["false_positives"].append(detail)
            elif label in predicted:
                unknown += 1
                diagnostics["unreviewed_predictions"].append(detail)
        counts[label] = {
            **_metrics(tp, fp, fn),
            "annotated_positive_support": tp + fn,
            "reviewed_negative_support": negative_support, "unreviewed_predicted_pairs": unknown,
        }
    aggregate = _metrics(
        sum(row["true_positives"] for row in counts.values()),
        sum(row["false_positives_on_reviewed_pairs"] for row in counts.values()),
        sum(row["false_negatives"] for row in counts.values()),
    )
    reviewed_correct = sum(
        not (record[axis] & labels) for record in records if record["id"] in controls
    )
    return {
        "per_label": counts, "micro_on_known_pairs": aggregate,
        "reviewed_negative_control_exact_match": {"correct": reviewed_correct, "total": len(controls)},
        "unreviewed_predicted_pairs": sum(row["unreviewed_predicted_pairs"] for row in counts.values()),
        **diagnostics,
    }


def _read_fixtures(root: Path) -> tuple[list[dict], dict]:
    payloads = {}
    for filename, expected in APPROVED_FIXTURES.items():
        data = (root / "data/synthetic" / filename).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Approved fixture SHA-256 mismatch: {filename}")
        payloads[filename] = json.loads(data)
    reports = payloads["investigation_reports.json"]["reports"]
    truth = {row["report_id"]: row for row in payloads["investigation_ground_truth.json"]["report_expectations"]}
    if len(reports) != 40 or len(truth) != 40 or {r["report_id"] for r in reports} != set(truth):
        raise ValueError("The approved fixture must contain 40 paired scenarios.")
    return reports, truth


def evaluate_development(root: Path = PROJECT_ROOT) -> dict:
    reports, truth = _read_fixtures(root)
    records, examples = [], {}
    invalid = analyze_message("  ​ ", model_root=root)
    unsupported = analyze_message("۱۲۳ 📱", model_root=root)
    primary_success = 0
    english_cases, english_success = 0, 0
    for fixture in reports:
        report_id = fixture["report_id"]
        original = fixture["original_message"]
        expected = truth[report_id]
        english_requested = fixture["language"] == "en"
        result = analyze_message(original, include_english=english_requested, model_root=root)
        primary_success += result["primary"]["status"] == "ok"
        if english_requested:
            english_cases += 1
            english_success += result["english_spam"]["status"] == "ok"
        for match in result["category_suggestions"] + result["tactics"]:
            if any(original[span["start"]:span["end"]] != span["text"] for span in match["evidence"]):
                raise ValueError(f"Evidence span mismatch in {report_id}.")
        tactics = {t["label"] for t in result["tactics"]}
        caught_credentials = bool(tactics & CREDENTIAL_TACTICS)
        tactics -= CREDENTIAL_TACTICS
        if caught_credentials:
            tactics.add("credential_harvesting")
        records.append({
            "id": report_id, "categories": {c["label"] for c in result["category_suggestions"]},
            "tactics": tactics, "category_status": result["category_status"],
            "expected_categories": set(expected["expected_categories"]),
            "expected_social_engineering_tactics": set(expected["expected_social_engineering_tactics"]),
        })
        if report_id in {"SYNTH-007", "SYNTH-029", "SYNTH-038", "SYNTH-039"}:
            examples[report_id] = {
                "status": result["status"], "script": result["script"]["coarse_type"],
                "multilingual_label": result["primary"]["label"],
                "english_label": result["english_spam"]["label"] if english_requested else None,
                "categories": sorted(records[-1]["categories"]), "category_status": result["category_status"],
                "tactics": sorted(t["label"] for t in result["tactics"]),
                "category_rules": sorted(c["rule_id"] for c in result["category_suggestions"]),
            }

    uncertain = [record for record in records if "uncertain" in record["expected_categories"]]
    deposit = analyze_message(REFUNDABLE_DEPOSIT_EXAMPLE, model_root=root)
    return {
        "evaluation": "development_fixture", "report_count": len(records),
        "fixture_sha256": APPROVED_FIXTURES,
        "scope": "Original message text only. Ground truth and report context were not passed to the service.",
        "annotation_policy": "Listed positives plus explicitly reviewed negative pairs; all other absent labels are unknown.",
        "reviewed_controls": {"categories": sorted(CATEGORY_CONTROLS), "tactics": sorted(TACTIC_CONTROLS)},
        "category_metrics": score_reviewed_pairs(records, "categories", CATEGORIES, CATEGORY_CONTROLS),
        "tactic_metrics": score_reviewed_pairs(records, "tactics", TACTICS, TACTIC_CONTROLS),
        "unknown_categories": {
            "actual_total": sum(r["category_status"] == "unknown" for r in records),
            "expected_uncertain_cases": len(uncertain),
            "expected_uncertain_returned_unknown": sum(r["category_status"] == "unknown" for r in uncertain),
        },
        "model_execution_only": {"multilingual_ok": primary_success, "english_requested": english_cases,
                                 "english_ok": english_success},
        "abstention_checks": {"blank": invalid["status"], "blank_model": invalid["primary"]["status"],
                              "unsupported": unsupported["status"], "unsupported_model": unsupported["primary"]["status"]},
        "examples": examples,
        "supplemental_fictional_stress_case": {
            "id": "routine_refundable_shop_deposit",
            "stipulated_context": "An ordinary, agreed refundable deposit from a legitimate fictional merchant.",
            "category_labels": [row["label"] for row in deposit["category_suggestions"]],
            "tactic_labels": [row["label"] for row in deposit["tactics"]],
            "included_in_40_report_metrics": False,
        },
    }


if __name__ == "__main__":
    result = evaluate_development()
    output = PROJECT_ROOT / "reports/evaluation/message_intelligence/synthetic_development.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(result, indent=2, ensure_ascii=False, default=sorted) + "\n", encoding="utf-8",
    )
    for axis in ("category_metrics", "tactic_metrics"):
        print(axis, result[axis]["micro_on_known_pairs"])
    print("Unknown categories:", result["unknown_categories"])
