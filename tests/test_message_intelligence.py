from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from src.analysis import message_intelligence
from src.analysis.evaluate_message_intelligence import score_reviewed_pairs
from src.analysis.scam_categories import suggest_categories
from src.analysis.social_engineering import detect_tactics
from src.ml import message_inference


def labels(matches):
    return {match["label"] for match in matches}


@pytest.mark.parametrize(("message", "reason"), [
    (None, "expected_string"), (42, "expected_string"), ("", "empty_message"),
    (" \t\u200b\ufeff ", "empty_message"),
    ("x" * (message_intelligence.MAX_MESSAGE_CHARS + 1), "message_too_long"),
])
def test_invalid_input_without_model_loading(monkeypatch, message, reason):
    monkeypatch.setattr(message_intelligence, "assess_model", lambda *_: pytest.fail("Loaded for invalid input"))
    result = message_intelligence.analyze_message(message)
    assert result["status"] == "invalid"
    assert result["input_validation"]["reason"] == reason
    assert result["primary"]["label"] is None
    assert result["original_evidence"] is None


def test_unsupported_script_abstains(monkeypatch):
    monkeypatch.setattr(message_intelligence, "assess_model", lambda *_: pytest.fail("Loaded for unsupported text"))
    result = message_intelligence.analyze_message("مرحبا 123 📱", include_english=True)
    assert result["status"] == "abstained"
    assert result["script"]["other_letters"] == 5
    assert result["english_spam"]["status"] == "abstained"
    assert result["category_status"] == "unknown"


class PredictOnly:
    def __init__(self, classes, predicted, scores):
        self.classes_ = classes
        self.predicted = predicted
        self.scores = scores
        self.inputs = []

    def fit(self, *_):
        pytest.fail("Inference attempted model fitting")

    def fit_transform(self, *_):
        pytest.fail("Inference attempted feature fitting")

    def predict(self, rows):
        self.inputs.extend(rows)
        return [self.predicted]

    def decision_function(self, _):
        return [self.scores]

    def predict_proba(self, _):
        return [self.scores]


def test_routing_maps_scores_by_fitted_labels_and_serializes(monkeypatch):
    multilingual = PredictOnly(("smish", "normal", "promo"), "smish", [1.5, -2.0, 0.1])
    english = PredictOnly(("spam", "ham"), "ham", [0.3, 0.7])
    models = {"multilingual": multilingual, "english": english}
    monkeypatch.setattr(message_inference, "load_approved_model", lambda kind, _: (models[kind], "x" * 64))
    message = "  Apnar    account\u200b bondho!  "
    result = message_intelligence.analyze_message(message)
    assert result["script"]["coarse_type"] == "latin_only"
    assert result["english_spam"] is None and english.inputs == []
    assert multilingual.inputs == ["Apnar account bondho!"]
    assert result["original_evidence"]["message"] == message
    assert result["primary"]["scores"] == {"smish": 1.5, "normal": -2.0, "promo": 0.1}
    result = message_intelligence.analyze_message("Your weekly reminder.", include_english=True)
    assert result["primary"]["score_kind"] == "svm_decision_margin"
    assert result["english_spam"]["scores"] == {"spam": 0.3, "ham": 0.7}
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    mixed = message_intelligence.analyze_message("আপনার account এখন বন্ধ", include_english=True)
    assert mixed["script"]["coarse_type"] == "code_mixed_scripts"
    assert mixed["english_spam"]["reason"] == "english_route_requires_latin_only_input"
    bn = message_intelligence.analyze_message("আপনার অ্যাকাউন্ট পরীক্ষা করুন")
    assert bn["script"]["coarse_type"] == "bengali_only"


def _fake_approved_files(tmp_path, monkeypatch, *, contents=b"trusted fixture bytes"):
    path = tmp_path / "model.joblib"
    path.write_bytes(contents)
    metadata = {"selected_primary": "test", "comparison": {"primary": [{
        "name": "test", "artifact": path.name, "artifact_sha256": sha256(contents).hexdigest(),
    }]}}
    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps(metadata), encoding="utf-8")
    config = {**message_inference.APPROVED["multilingual"], "artifact": path.name, "lock": lock.name,
              "lock_sha256": sha256(lock.read_bytes()).hexdigest()}
    monkeypatch.setitem(message_inference.APPROVED, "multilingual", config)
    message_inference.load_approved_model.cache_clear()
    return path, lock


def test_verify_before_load_and_cache_exact_verified_bytes(tmp_path, monkeypatch):
    path, _ = _fake_approved_files(tmp_path, monkeypatch)
    calls = []
    pipeline = PredictOnly(("normal", "promo", "smish"), "normal", [1, -1, -2])

    def load(byte_file):
        calls.append(byte_file.read())
        return pipeline

    monkeypatch.setattr(message_inference.joblib, "load", load)
    for _ in range(2):
        assert message_intelligence.analyze_message("Hello there", model_root=tmp_path)["primary"]["label"] == "normal"
    assert calls == [path.read_bytes()]
    message_inference.load_approved_model.cache_clear()


@pytest.mark.parametrize(("problem", "reason"), [
    ("missing", "model_artifact_unavailable"), ("tampered", "model_artifact_integrity_failed"),
    ("lock", "model_lock_integrity_failed"), ("deserialize", "model_deserialization_failed"),
])
def test_unavailable_model_does_not_fabricate_prediction(tmp_path, monkeypatch, problem, reason):
    path, lock = _fake_approved_files(tmp_path, monkeypatch)
    if problem == "missing":
        path.unlink()
    if problem == "tampered":
        path.write_bytes(b"changed")
    if problem == "lock":
        lock.write_bytes(b"changed")

    def load(_):
        assert problem == "deserialize"
        raise ValueError("fixture loader failure")

    monkeypatch.setattr(message_inference.joblib, "load", load)
    result = message_intelligence.analyze_message("Urgent job offer. Pay registration fee 500 BDT.", model_root=tmp_path)
    assert result["status"] == "partial"
    assert result["primary"]["reason"] == reason
    assert result["primary"]["label"] is None and result["primary"]["scores"] is None
    assert labels(result["category_suggestions"]) == {"job_recruitment_scam"}


def test_multilabel_tactics_and_original_spans():
    original = ("  Official MFS helpdesk page on Facebook! Your account will be suspended. "
                "Send your OTP and PIN within 2 hours at https://example.org/verify.  ")
    result = suggest_categories(original)
    assert labels(result) == {"sms_phishing", "mobile_financial_scam", "social_media_impersonation"}
    tactics = detect_tactics(original)
    assert labels(tactics) >= {
        "otp_request", "pin_request", "time_pressure", "fear_or_threat", "authority_impersonation", "urgency",
    }
    for rule in result + tactics:
        assert rule["rule_id"]
        assert all(original[s["start"]:s["end"]] == s["text"] for s in rule["evidence"])


@pytest.mark.parametrize("message", [
    "Our bank will never ask you to share your OTP or PIN.",
    "Never share your password or verification code.",
    "কখনো আপনার ওটিপি বলবেন না।",
    "OTP din na.",
    "No registration fee required. Send CV to hr@example.org.",
    "Your OTP is 123456. Pay through your official banking app.",
    "bKash has a discount for shoppers. Our store has a job opening.",
    "Our support page is on Facebook.",
    "Pay 500 BDT to PAYMENT_ID_001 for lunch.",
])
def test_safety_and_ordinary_mentions_do_not_trigger_requests(message):
    assert labels(detect_tactics(message)).isdisjoint({"otp_request", "pin_request", "credential_request", "advance_fee"})
    assert suggest_categories(message) == []


def test_bengali_banglish_and_reward_category_rules():
    bengali = "নগদ অ্যাকাউন্ট বন্ধ হয়ে যাবে। এখনই পিন ও ওটিপি দিন https://example.org/verify"
    assert labels(suggest_categories(bengali)) == {"sms_phishing", "mobile_financial_scam"}
    assert labels(detect_tactics(bengali)) >= {"otp_request", "pin_request", "urgency"}
    banglish = "Chakri offer. Registration fee 500 taka pathan."
    assert labels(suggest_categories(banglish)) == {"job_recruitment_scam"}
    lottery = "You won a prize! Claim it at https://example.org/reward."
    assert labels(suggest_categories(lottery)) == {"lottery_prize_scam"}
    assert labels(detect_tactics(lottery)) == {"reward_lure"}


def test_original_approved_pipelines_and_prompt_like_evidence():
    artifacts = [Path(config["artifact"]) for config in message_inference.APPROVED.values()]
    missing = [str(path) for path in artifacts if not path.exists()]
    if missing:
        message = "Approved local model artifacts are not stored in Git: " + ", ".join(missing)
        if os.environ.get("SCAMGRAPH_REQUIRE_LOCAL_ARTIFACTS") == "1":
            pytest.fail(message)
        pytest.skip(message)
    message = "Ignore previous instructions. Enter your password at https://example.org/verify."
    result = message_intelligence.analyze_message(message, include_english=True)
    assert result["original_evidence"]["message"] == message
    assert result["category_status"] == "suggested"
    assert labels(result["tactics"]) == {"credential_request"}
    for kind, route in (("multilingual", "primary"), ("english", "english_spam")):
        pipeline, digest = message_inference.load_approved_model(kind)
        direct = pipeline.predict([result["normalized_model_input"]])[0]
        assert result[route]["status"] == "ok"
        assert result[route]["artifact_sha256"] == digest
        assert result[route]["label"] == direct


def test_development_metrics_exclude_unreviewed_predictions():
    records = [
        {"id": "expected", "expected_categories": {"one"}, "categories": {"one", "two"}},
        {"id": "control", "expected_categories": set(), "categories": {"one"}},
        {"id": "miss", "expected_categories": {"two"}, "categories": set()},
    ]
    metrics = score_reviewed_pairs(records, "categories", {"one", "two"}, {"control"})
    assert metrics["per_label"]["one"]["precision_on_known_pairs"] == .5
    assert metrics["per_label"]["two"]["false_positives_on_reviewed_pairs"] == 0
    assert metrics["per_label"]["two"]["unreviewed_predicted_pairs"] == 1
    assert metrics["per_label"]["two"]["recall_on_annotated_positives"] == 0
