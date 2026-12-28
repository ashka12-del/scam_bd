"""Load and score only the two approved, fitted message pipelines."""

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path

import joblib


PROJECT_ROOT = Path(__file__).resolve().parents[2]
APPROVED = {
    "multilingual": {
        "id": "bengali_sms/primary/svm_combined",
        "lock": "reports/evaluation/bengali_sms/experiment_lock.json",
        "lock_sha256": "b733a284c5d4ff7e2b7bcbc8d57a86e3cfcffb7af9a2d7dc36d49ea4c4e71f59",
        "artifact": "models/bengali_sms/primary/svm_combined.joblib",
        "labels": ("normal", "promo", "smish"),
        "score_method": "decision_function",
        "score_kind": "svm_decision_margin",
    },
    "english": {
        "id": "english_sms/nb_combined",
        "lock": "docs/freeze_manifests/english_sms_model_lock.json",
        "lock_sha256": "68d46d2a6b956c4109f56ff0e1c8e9051afa0886a5cd37c66ecce0fb91c35c87",
        "artifact": "models/english_sms/nb_combined.joblib",
        "labels": ("ham", "spam"),
        "score_method": "predict_proba",
        "score_kind": "uncalibrated_naive_bayes_output",
    },
}


class ModelUnavailable(Exception):
    """Expected model loading or scoring failure with a safe diagnostic code."""


@lru_cache(maxsize=2)
def load_approved_model(kind: str, root: Path = PROJECT_ROOT):
    """Check lock and model bytes, then load the exact verified bytes once."""
    config = APPROVED[kind]
    try:
        lock_bytes = (root / config["lock"]).read_bytes()
    except OSError as error:
        raise ModelUnavailable("model_lock_unavailable") from error
    if sha256(lock_bytes).hexdigest() != config["lock_sha256"]:
        raise ModelUnavailable("model_lock_integrity_failed")
    lock = json.loads(lock_bytes)
    if kind == "multilingual":
        rows, selected = lock["comparison"]["primary"], lock["selected_primary"]
    else:
        rows, selected = lock["comparison"], lock["selected_model"]
    row = next((row for row in rows if row["name"] == selected), {})
    if row.get("artifact") != config["artifact"]:
        raise ModelUnavailable("model_selection_mismatch")
    try:
        artifact_bytes = (root / config["artifact"]).read_bytes()
    except OSError as error:
        raise ModelUnavailable("model_artifact_unavailable") from error
    digest = sha256(artifact_bytes).hexdigest()
    if digest != row.get("artifact_sha256"):
        raise ModelUnavailable("model_artifact_integrity_failed")
    try:
        pipeline = joblib.load(BytesIO(artifact_bytes))
        if set(pipeline.classes_) != set(config["labels"]):
            raise ValueError("Unexpected fitted classes.")
    except Exception as error:
        raise ModelUnavailable("model_deserialization_failed") from error
    return pipeline, digest


def assess_model(kind: str, normalized_text: str, root: Path = PROJECT_ROOT) -> dict:
    """Keep the trained decision and class-indexed score vector separate."""
    config = APPROVED[kind]
    base = {"model_id": config["id"], "artifact_sha256": None, "label": None,
            "scores": None, "score_kind": config["score_kind"]}
    try:
        pipeline, digest = load_approved_model(kind, root)
    except ModelUnavailable as error:
        return {**base, "status": "abstained", "reason": str(error)}
    base["artifact_sha256"] = digest
    try:
        label = str(pipeline.predict([normalized_text])[0])
        values = getattr(pipeline, config["score_method"])([normalized_text])[0]
        scores = {str(key): float(value) for key, value in zip(pipeline.classes_, values, strict=True)}
        if label not in config["labels"] or not all(math.isfinite(value) for value in scores.values()):
            raise ValueError("Invalid model output.")
    except Exception:
        return {**base, "status": "abstained", "reason": "model_inference_failed"}
    return {**base, "status": "ok", "label": label, "scores": scores, "reason": None}
