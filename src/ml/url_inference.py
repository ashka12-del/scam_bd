"""Verified local loading and inference for the locked deployment forest."""

from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
import math
from pathlib import Path

import joblib
import numpy as np
import tldextract

from src.ml.message_inference import ModelUnavailable, PROJECT_ROOT
from src.ml.url_features import BASE_FEATURES, PassiveURL, feature_vector, schema_sha256
from src.preprocessing.text_preprocessing import sha256_file

LOCK_FILE = Path("reports/evaluation/url_phishing/experiment_lock.json")
MANIFEST = Path("docs/freeze_manifests/phiusiil.json")
MODEL_FILE = Path("models/url_phishing/rf_no_scheme.joblib")
APPROVED_LOCK_SHA256 = "c911b4a3713b64eca94702e519f6b362120b620565b073bc444a7a001b72171b"
MODEL_ID = "url_phishing/rf_no_scheme"


@lru_cache(maxsize=1)
def load_url_model(root: Path = PROJECT_ROOT):
    """Deserialize only the exact locally verified bytes of the approved forest."""
    if not APPROVED_LOCK_SHA256:
        raise ModelUnavailable("url_deployment_not_approved")
    try:
        lock_bytes = (root / LOCK_FILE).read_bytes()
    except OSError as error:
        raise ModelUnavailable("url_model_lock_unavailable") from error
    if sha256(lock_bytes).hexdigest() != APPROVED_LOCK_SHA256:
        raise ModelUnavailable("url_model_lock_integrity_failed")
    lock = json.loads(lock_bytes)
    if lock["selected_deployment"] != "rf_no_scheme":
        raise ModelUnavailable("url_deployment_abstained")
    row = lock["models"]["rf_no_scheme"]
    if row["artifact"] != MODEL_FILE.as_posix() or lock["feature_schema_sha256"] != schema_sha256():
        raise ModelUnavailable("url_feature_schema_or_selection_mismatch")
    try:
        if sha256_file(root / MANIFEST) != lock["dataset_manifest_sha256"]:
            raise ModelUnavailable("url_model_manifest_mismatch")
        for file, digest in lock["feature_code_sha256"].items():
            if sha256_file(root / file) != digest:
                raise ModelUnavailable("url_feature_code_mismatch")
        freeze = json.loads((root / MANIFEST).read_text(encoding="utf-8"))["freeze_audit"]
        snapshot = Path(tldextract.__file__).parent / freeze["bundled_snapshot"]
        if sha256_file(snapshot) != freeze["bundled_snapshot_sha256"] or any(
            version(name) != lock["versions"][name] for name in ("tldextract", "scikit-learn", "joblib", "numpy")
        ):
            raise ModelUnavailable("url_model_environment_mismatch")
        data = (root / MODEL_FILE).read_bytes()
    except OSError as error:
        raise ModelUnavailable("url_model_artifact_or_dependency_unavailable") from error
    digest = sha256(data).hexdigest()
    if digest != row["artifact_sha256"]:
        raise ModelUnavailable("url_model_artifact_integrity_failed")
    try:
        model = joblib.load(BytesIO(data))
        if set(model.classes_) != {0, 1} or model.n_features_in_ != len(BASE_FEATURES):
            raise ValueError("Unexpected fitted classes or feature count.")
    except Exception as error:
        raise ModelUnavailable("url_model_deserialization_failed") from error
    return model, digest


def classify_url(parsed: PassiveURL, root: Path = PROJECT_ROOT) -> dict:
    result = {
        "status": "abstained", "reason": None, "model_id": MODEL_ID, "artifact_sha256": None,
        "label": None, "label_name": None, "scores": None,
        "score_kind": "uncalibrated_random_forest_class_output",
    }
    try:
        model, digest = load_url_model(root)
    except ModelUnavailable as error:
        return {**result, "reason": str(error)}
    try:
        vector = np.asarray([feature_vector(parsed)], dtype=np.float32)
        label = int(model.predict(vector)[0])
        scores = {
            str(int(key)): float(value)
            for key, value in zip(model.classes_, model.predict_proba(vector)[0], strict=True)
        }
        if not all(math.isfinite(value) for value in scores.values()):
            raise ValueError("Invalid score.")
        name = {0: "phishing", 1: "legitimate"}[label]
    except Exception:
        return {**result, "reason": "url_model_inference_failed", "artifact_sha256": digest}
    return {**result, "status": "ok", "label": label, "label_name": name,
            "scores": scores, "artifact_sha256": digest}
