"""Train two bounded forests on the frozen PhiUSIIL development partitions."""

from collections import Counter
from dataclasses import dataclass
from importlib.metadata import version
import json
from pathlib import Path
import platform
from time import perf_counter
import warnings

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, average_precision_score, confusion_matrix, matthews_corrcoef,
    precision_recall_fscore_support,
)
import tldextract

from src.ml.url_features import (
    BASE_FEATURES, SCHEME_FEATURES, InvalidURL, feature_schema, feature_vector,
    lexical_scheme, parse_url, schema_sha256,
)
from src.preprocessing.text_preprocessing import sha256_file
from src.preprocessing.url_dataset import _OFFLINE_TLD_EXTRACTOR

REFERENCE = Path("docs/freeze_manifests/phiusiil.json")
DATA = Path("data/processed/phiusiil")
REPORT = Path("reports/evaluation/url_phishing")
MODELS = Path("models/url_phishing")
SCHEMA = ["URL", "label", "host", "registered_domain", "split"]
SPLITS = ("train", "validation", "test")
LABELS = (1, 0)
LABEL_MAPPING = {"1": "legitimate", "0": "phishing"}
SEED = 42
VARIANTS = {"rf_no_scheme": BASE_FEATURES, "rf_with_scheme": SCHEME_FEATURES}
FIT_PARAMS = {
    "n_estimators": 48, "max_depth": 16, "min_samples_leaf": 8, "max_features": "sqrt",
    "bootstrap": True, "max_samples": 0.65, "n_jobs": 4, "random_state": SEED,
}
SELECTION = (
    "One fixed parameter configuration per variant. Select the no-scheme variant only if its "
    "validation phishing F1 exceeds both frozen baselines and its validation MCC is positive. "
    "Otherwise abstain from deployment."
)
FEATURE_CODE = ("src/ml/url_features.py", "src/preprocessing/url_dataset.py")


def installed_versions() -> dict:
    packages = ("numpy", "pandas", "pyarrow", "joblib", "scikit-learn", "tldextract", "plotly")
    return {"python": platform.python_version(), **{name: version(name) for name in packages}}


def verify_frozen_dataset(root: Path) -> dict:
    reference = json.loads((root / REFERENCE).read_text(encoding="utf-8"))
    manifest = json.loads((root / DATA / "manifest.json").read_text(encoding="utf-8"))
    for key in ("input_file", "input_sha256", "output_sha256", "split_counts",
                "split_label_counts", "original_label_definitions", "freeze_audit"):
        if manifest[key] != reference[key]:
            raise ValueError(f"PhiUSIIL manifest differs from the freeze: {key}")
    if reference["original_label_definitions"] != LABEL_MAPPING:
        raise ValueError("Unexpected original label mapping.")
    if sha256_file(root / reference["input_file"]) != reference["input_sha256"]:
        raise ValueError("PhiUSIIL source SHA-256 mismatch.")
    for split in SPLITS:
        if sha256_file(root / DATA / f"{split}.parquet") != reference["output_sha256"][split]:
            raise ValueError(f"PhiUSIIL partition SHA-256 mismatch: {split}")
    verify_suffix_snapshot(reference)
    return reference


def verify_suffix_snapshot(reference: dict) -> None:
    freeze = reference["freeze_audit"]
    snapshot = Path(tldextract.__file__).parent / freeze["bundled_snapshot"]
    if (
        version("tldextract") != freeze["tldextract_version"]
        or sha256_file(snapshot) != freeze["bundled_snapshot_sha256"]
        or list(_OFFLINE_TLD_EXTRACTOR.suffix_list_urls) != freeze["suffix_list_urls"]
        or _OFFLINE_TLD_EXTRACTOR.fallback_to_snapshot != freeze["fallback_to_snapshot"]
        or _OFFLINE_TLD_EXTRACTOR.include_psl_private_domains != freeze["include_psl_private_domains"]
    ):
        raise ValueError("Offline suffix snapshot or settings differ from the freeze.")


def read_partition(root: Path, reference: dict, split: str) -> pd.DataFrame:
    frame = pd.read_parquet(root / DATA / f"{split}.parquet")
    counts = {str(label): int(count) for label, count in frame["label"].value_counts().items()}
    if (
        list(frame.columns) != SCHEMA or not frame["URL"].is_unique or frame.isna().any().any()
        or len(frame) != reference["split_counts"][split] or not frame["split"].eq(split).all()
        or counts != reference["split_label_counts"][split]
    ):
        raise ValueError(f"PhiUSIIL schema, row count or labels differ: {split}")
    return frame


@dataclass
class URLBatch:
    base: np.ndarray
    scheme: np.ndarray
    errors: dict[str, int]
    extraction_seconds: float

    def matrix(self, name: str) -> np.ndarray:
        if name == "rf_no_scheme":
            return self.base
        if name == "rf_with_scheme":
            return np.concatenate((self.base, self.scheme), axis=1)
        raise ValueError("Unknown forest feature configuration.")


def extract_batch(urls) -> URLBatch:
    """Extract shared features once and keep every invalid row as a marked sentinel."""
    base = np.empty((len(urls), len(BASE_FEATURES)), dtype=np.float32)
    scheme = np.empty((len(urls), 2), dtype=np.float32)
    errors = Counter()
    start = perf_counter()
    for i, url in enumerate(urls):
        try:
            parsed = parse_url(url)
            base[i] = feature_vector(parsed)
            explicit = parsed.scheme
        except InvalidURL as error:
            base[i] = 0
            base[i, -1] = 1  # parse_failed, always the final base column.
            explicit = lexical_scheme(url) if isinstance(url, str) else ""
            errors[str(error)] += 1
        scheme[i] = (explicit == "https", explicit == "http")
    return URLBatch(base, scheme, dict(errors), perf_counter() - start)


def binary_metrics(actual, predicted, scores=None) -> dict:
    actual, predicted = np.asarray(actual), np.asarray(predicted)
    if len(actual) == 0 or (set(actual) | set(predicted)) - set(LABELS):
        raise ValueError("Expected nonempty PhiUSIIL labels 0 and 1.")
    p, r, f, support = precision_recall_fscore_support(
        actual, predicted, labels=LABELS, average=None, zero_division=0,
    )
    per_class = {
        LABEL_MAPPING[str(label)]: {"precision": float(a), "recall": float(b), "f1": float(c), "support": int(n)}
        for label, a, b, c, n in zip(LABELS, p, r, f, support, strict=True)
    }
    return {
        "accuracy": float(accuracy_score(actual, predicted)),
        "balanced_accuracy": float(r[support > 0].mean()),
        "phishing_precision": per_class["phishing"]["precision"],
        "phishing_recall": per_class["phishing"]["recall"],
        "phishing_f1": per_class["phishing"]["f1"],
        "macro_f1": float(f.mean()),
        "mcc": float(matthews_corrcoef(actual, predicted)) if np.count_nonzero(support) == 2 else None,
        "average_precision": (
            float(average_precision_score(actual == 0, scores))
            if scores is not None and np.count_nonzero(support) == 2 else None
        ),
        "per_class": per_class,
        "confusion_matrix": confusion_matrix(actual, predicted, labels=LABELS).tolist(),
    }


def predict_candidate(name: str, batch: URLBatch, majority: int, model=None) -> tuple:
    """Return original predictions and optional phishing scores, with no fit path."""
    matrix = batch.matrix(name) if model is not None else None
    start = perf_counter()
    if name == "majority":
        predicted = np.full(len(batch.base), majority)
    elif name == "https_rule":
        predicted = batch.scheme[:, 0].astype(int)
    else:
        predicted = model.predict(matrix)
    prediction_seconds = perf_counter() - start
    scores = None if model is None else model.predict_proba(matrix)[:, list(model.classes_).index(0)]
    return predicted, scores, prediction_seconds


def choose_deployment(rows: list[dict]) -> str | None:
    by_name = {row["name"]: row for row in rows}
    candidate = by_name["rf_no_scheme"]
    baselines = [by_name[name]["phishing_f1"] for name in ("majority", "https_rule")]
    if candidate["phishing_f1"] > max(baselines) and candidate["mcc"] > 0:
        return "rf_no_scheme"
    return None


def fit_models(training: URLBatch, train_labels, validation: URLBatch, val_labels, root: Path) -> list[dict]:
    majority = int(Counter(train_labels).most_common(1)[0][0])
    rows = []
    for name in ("majority", "https_rule"):
        predicted, scores, seconds = predict_candidate(name, validation, majority)
        rows.append({"name": name, "fit_seconds": 0.0, "prediction_seconds": seconds,
                     **binary_metrics(val_labels, predicted, scores)})
    rows[0]["constant_label"] = majority
    for name, columns in VARIANTS.items():
        model = RandomForestClassifier(**FIT_PARAMS)
        train_matrix = training.matrix(name)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            start = perf_counter()
            model.fit(train_matrix, train_labels)
            fit_seconds = perf_counter() - start
        del train_matrix
        predicted, scores, seconds = predict_candidate(name, validation, majority, model)
        artifact = root / MODELS / f"{name}.joblib"
        joblib.dump(model, artifact, compress=3)
        rows.append({
            "name": name, "fit_seconds": fit_seconds, "prediction_seconds": seconds,
            "feature_count": len(columns), "parameters": model.get_params(),
            "warnings": [{"category": row.category.__name__, "message": str(row.message)} for row in caught],
            "artifact": artifact.relative_to(root).as_posix(), "artifact_sha256": sha256_file(artifact),
            "impurity_feature_importance": dict(zip(columns, model.feature_importances_.tolist(), strict=True)),
            **binary_metrics(val_labels, predicted, scores),
        })
        print(f"{name}: fit {fit_seconds:.2f}s; validation phishing F1 {rows[-1]['phishing_f1']:.5f}", flush=True)
    return rows


def run_validation(root: Path = Path(".")) -> dict:
    out = root / REPORT
    lock_path = out / "experiment_lock.json"
    if lock_path.exists() or (out / "test_evaluation.json").exists():
        raise FileExistsError("The locked PhiUSIIL experiment already exists.")
    reference = verify_frozen_dataset(root)
    train = read_partition(root, reference, "train")
    validation = read_partition(root, reference, "validation")
    out.mkdir(parents=True, exist_ok=True)
    (root / MODELS).mkdir(parents=True, exist_ok=True)
    training_batch, validation_batch = extract_batch(train.URL), extract_batch(validation.URL)
    rows = fit_models(training_batch, train.label, validation_batch, validation.label, root)
    metadata = {
        "dataset": reference["dataset"], "label_mapping": LABEL_MAPPING, "matrix_label_order": LABELS,
        "raw_sha256": reference["input_sha256"], "partition_sha256": reference["output_sha256"],
        "split_counts": reference["split_counts"], "split_label_counts": reference["split_label_counts"],
        "feature_schema_sha256": schema_sha256(), "seed": SEED, "versions": installed_versions(),
        "selected_deployment": choose_deployment(rows), "selection_rule": SELECTION,
        "https_rule": "Literal HTTPS prefix => legitimate (1); missing or other scheme => phishing (0).",
        "majority_label": rows[0]["constant_label"],
        "benchmark_treatment": feature_schema()["benchmark_parse_failure"],
        "ap_convention": "Phishing positive; average precision is the protocol's PR-area summary.",
    }
    result = {
        **metadata, "evaluated_split": "validation", "schema": SCHEMA, "results": rows,
        "feature_extraction": {
            split: {"seconds": batch.extraction_seconds, "parse_failures_by_reason": batch.errors,
                    "parse_failure_count": sum(batch.errors.values())}
            for split, batch in (("train", training_batch), ("validation", validation_batch))
        },
    }
    schema_file = out / "feature_definitions.json"
    schema_file.write_text(json.dumps(feature_schema(), indent=2) + "\n", encoding="utf-8")
    validation_file = out / "validation.json"
    validation_file.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    lock = {
        **metadata, "validation_sha256": sha256_file(validation_file),
        "feature_definitions_sha256": sha256_file(schema_file),
        "dataset_manifest_sha256": sha256_file(root / REFERENCE),
        "feature_code_sha256": {file: sha256_file(root / file) for file in FEATURE_CODE},
        "models": {row["name"]: {key: row[key] for key in ("feature_count", "parameters", "artifact", "artifact_sha256")}
                   for row in rows if row["name"] in VARIANTS},
    }
    with lock_path.open("x", encoding="utf-8") as handle:
        json.dump(lock, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return result


if __name__ == "__main__":
    report = run_validation()
    print(f"Frozen deployment candidate: {report['selected_deployment']}", flush=True)
