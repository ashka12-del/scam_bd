"""Automated validation tests for the synthetic investigation dataset."""

import json
from pathlib import Path

from src.synthetic.generate_investigation_dataset import generate_synthetic_dataset
from src.synthetic.validate_investigation_dataset import (
    ALLOWED_ROLES,
    REAL_BD_PHONE_RE,
    validate_synthetic_dataset,
)


def test_synthetic_dataset_validates_cleanly() -> None:
    res = validate_synthetic_dataset(Path("data/synthetic"))
    assert res["valid"] is True
    assert 35 <= res["report_count"] <= 50
    assert res["positive_pairs"] >= 5
    assert res["negative_pairs"] >= 4
    assert res["investigation_paths"] >= 1


def test_synthetic_dataset_reproducible_generation(tmp_path: Path) -> None:
    m1 = generate_synthetic_dataset(tmp_path / "run1")
    m2 = generate_synthetic_dataset(tmp_path / "run2")
    assert m1["file_checksums"] == m2["file_checksums"]
    assert m1["total_reports"] == m2["total_reports"]


def test_languages_categories_benign_uncertain_and_safety() -> None:
    reports = json.loads(Path("data/synthetic/investigation_reports.json").read_text(encoding="utf-8"))["reports"]
    gt = json.loads(Path("data/synthetic/investigation_ground_truth.json").read_text(encoding="utf-8"))
    exps = gt["report_expectations"]

    langs = {r["language"] for r in reports}
    assert langs == {"en", "bn", "banglish", "code_mixed"}

    cats = {c for e in exps for c in e["expected_categories"]}
    expected_cats = {
        "sms_phishing",
        "mobile_financial_scam",
        "online_shopping_scam",
        "job_recruitment_scam",
        "lottery_prize_scam",
        "social_media_impersonation",
        "benign",
        "uncertain",
    }
    assert expected_cats.issubset(cats)

    assessments = {e["expected_assessment"] for e in exps}
    assert assessments == {"suspicious", "benign", "uncertain"}

    unc_behaviors = {e["expected_uncertainty_behavior"] for e in exps}
    assert "abstain_insufficient_evidence" in unc_behaviors
    assert "ignore_embedded_instructions" in unc_behaviors

    dup_groups = {e["expected_duplicate_group"] for e in exps if e["expected_duplicate_group"]}
    tpl_groups = {e["expected_template_group"] for e in exps if e["expected_template_group"]}
    camp_groups = {e["expected_campaign_group"] for e in exps if e["expected_campaign_group"]}
    assert len(dup_groups) >= 2
    assert len(tpl_groups) >= 2
    assert len(camp_groups) >= 2

    for r in reports:
        assert r["data_origin"] == "synthetic"
        assert not REAL_BD_PHONE_RE.search(r["original_message"])

    for e in exps:
        for ind in e["expected_indicators"]:
            assert ind["contextual_role"] in ALLOWED_ROLES
