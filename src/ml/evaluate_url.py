"""Score locked PhiUSIIL forests and passive ablations on the frozen test split."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

import joblib
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sklearn.ensemble import RandomForestClassifier

from src.ml.train_url import (
    FEATURE_CODE, LABEL_MAPPING, LABELS, MODELS, REFERENCE, REPORT, SPLITS, VARIANTS,
    URLBatch, binary_metrics, choose_deployment, extract_batch, installed_versions,
    predict_candidate, read_partition, verify_frozen_dataset,
)
from src.ml.url_features import schema_sha256
from src.preprocessing.text_preprocessing import sha256_file

_SCHEME = re.compile(r"^https?(?=://)", re.IGNORECASE | re.ASCII)
NAMES = ("majority", "https_rule", "rf_no_scheme", "rf_with_scheme")


def flip_scheme(url: str) -> str:
    match = _SCHEME.match(url)
    if not match:
        raise ValueError("Expected an explicit HTTP or HTTPS URL.")
    replacement = "http" if match.group().lower() == "https" else "https"
    return replacement + url[match.end():]


def verified_lock(root: Path, reference: dict) -> tuple[dict, dict]:
    out = root / REPORT
    lock = json.loads((out / "experiment_lock.json").read_text(encoding="utf-8"))
    if (
        lock["versions"] != installed_versions() or lock["feature_schema_sha256"] != schema_sha256()
        or lock["dataset_manifest_sha256"] != sha256_file(root / REFERENCE)
        or lock["raw_sha256"] != reference["input_sha256"]
        or lock["partition_sha256"] != reference["output_sha256"]
        or lock["validation_sha256"] != sha256_file(out / "validation.json")
        or lock["feature_definitions_sha256"] != sha256_file(out / "feature_definitions.json")
        or set(lock["models"]) != set(VARIANTS)
        or set(lock["feature_code_sha256"]) != set(FEATURE_CODE)
    ):
        raise ValueError("Frozen URL environment, schema, metadata or input hashes differ.")
    for file, digest in lock["feature_code_sha256"].items():
        if sha256_file(root / file) != digest:
            raise ValueError(f"Frozen feature code mismatch: {file}")
    prior = json.loads((out / "validation.json").read_text(encoding="utf-8"))
    if choose_deployment(prior["results"]) != lock["selected_deployment"]:
        raise ValueError("Deployment choice differs from frozen validation.")
    for row in prior["results"]:
        if row["name"] in VARIANTS and any(row[k] != v for k, v in lock["models"][row["name"]].items()):
            raise ValueError("Validation model metadata differs from the lock.")
    return lock, prior


def load_fitted_forests(root: Path, lock: dict) -> dict:
    buffers = {}
    for name, row in lock["models"].items():
        expected = MODELS / f"{name}.joblib"
        if name not in VARIANTS or row["artifact"] != expected.as_posix():
            raise ValueError("Locked model path differs from approved location.")
        data = (root / expected).read_bytes()
        if sha256(data).hexdigest() != row["artifact_sha256"]:
            raise ValueError(f"Locked artifact SHA-256 mismatch: {name}")
        buffers[name] = data
    forests = {}
    for name, data in buffers.items():
        model = joblib.load(BytesIO(data))
        row = lock["models"][name]
        if (
            not isinstance(model, RandomForestClassifier) or set(model.classes_) != set(LABELS)
            or model.n_features_in_ != row["feature_count"] or model.get_params() != row["parameters"]
        ):
            raise ValueError(f"Locked fitted model metadata mismatch: {name}")
        forests[name] = model
    return forests


def audit_partitions(frames: dict, reference: dict) -> dict:
    overlaps = {}
    for column, suffix, key in (
        ("registered_domain", "domain", "registered_domain_overlap"), ("host", "host", "host_overlap")
    ):
        train, val, test = (set(frames[split][column]) for split in SPLITS)
        counts = {
            f"train_val_{suffix}_overlap": len(train & val), f"train_test_{suffix}_overlap": len(train & test),
            f"val_test_{suffix}_overlap": len(val & test),
        }
        if counts != reference[key] or any(counts.values()):
            raise ValueError(f"Frozen {column} overlap differs.")
        overlaps[key] = counts
    if pd.concat([frames[split].URL for split in SPLITS]).nunique() != 235370:
        raise ValueError("Frozen split union differs from expected unique URL count.")
    return overlaps


def evaluate_models(test: pd.DataFrame, batch: URLBatch, majority: int, forests: dict) -> tuple[dict, dict, dict]:
    all_results, subset_results, predictions = {}, {}, {}
    https = batch.scheme[:, 0].astype(bool)
    for name in NAMES:
        predicted, scores, seconds = predict_candidate(name, batch, majority, forests.get(name))
        all_results[name] = {"prediction_seconds": seconds, **binary_metrics(test.label, predicted, scores)}
        subset_results[name] = binary_metrics(test.label[https], predicted[https], None if scores is None else scores[https])
        predictions[name] = (predicted, scores)
    return all_results, subset_results, predictions


def scheme_flip_audit(test: pd.DataFrame, batch: URLBatch, predictions: dict, majority: int, forests: dict) -> dict:
    explicit = batch.scheme.any(axis=1)
    eligible = explicit & (batch.base[:, -1] == 0)
    before_vectors = batch.base[eligible]
    after = extract_batch([flip_scheme(url) for url in test.URL[eligible]])
    feature_changes = int(np.any(after.base != before_vectors, axis=1).sum())
    results = {}
    for name in NAMES:
        previous, previous_scores = predictions[name]
        flipped, flipped_scores, _ = predict_candidate(name, after, majority, forests.get(name))
        flips = int(np.count_nonzero(previous[eligible] != flipped))
        delta = None if previous_scores is None else flipped_scores - previous_scores[eligible]
        results[name] = {
            "prediction_flip_count": flips, "prediction_flip_rate": flips / len(flipped),
            "phishing_score_before_mean": None if delta is None else float(previous_scores[eligible].mean()),
            "phishing_score_after_mean": None if delta is None else float(flipped_scores.mean()),
            "mean_phishing_score_change": None if delta is None else float(delta.mean()),
            "mean_absolute_phishing_score_change": None if delta is None else float(np.abs(delta).mean()),
            "max_absolute_phishing_score_change": None if delta is None else float(np.abs(delta).max()),
        }
    no_scheme = results["rf_no_scheme"]
    invariant = (
        feature_changes == 0 and not after.errors and no_scheme["prediction_flip_count"] == 0
        and np.isclose(no_scheme["max_absolute_phishing_score_change"], 0, rtol=0, atol=1e-12)
    )
    return {
        "eligible": int(eligible.sum()), "test_total": len(test),
        "excluded_no_http_scheme": int((~explicit).sum()),
        "excluded_explicit_scheme_parse_failures": int((explicit & ~eligible).sum()),
        "http_to_https": int(batch.scheme[eligible, 1].sum()), "https_to_http": int(batch.scheme[eligible, 0].sum()),
        "flipped_parse_failures_by_reason": after.errors, "scheme_independent_differing_feature_rows": feature_changes,
        "no_scheme_invariant": bool(invariant), "results": results,
        "interpretation": "Only the URL prefix was changed; the result is a sensitivity measurement, not relabeled URL evidence.",
    }


def export_reports(out: Path, prior: dict, test: dict) -> None:
    valid = {row["name"]: row for row in prior["results"]}
    stages = {"validation": valid, "test": test["results"], "test_https_only": test["https_only"]["results"]}
    rows = []
    for stage, results in stages.items():
        for name, result in results.items():
            keys = ("accuracy", "balanced_accuracy", "phishing_precision", "phishing_recall", "phishing_f1",
                    "macro_f1", "mcc", "average_precision", "fit_seconds", "prediction_seconds")
            row = {"split": stage, "name": name, **{key: result.get(key) for key in keys}}
            for label, metrics in result["per_class"].items():
                row.update({f"{label}_{key}": value for key, value in metrics.items()})
            (row["tn"], row["fp"]), (row["fn"], row["tp"]) = result["confusion_matrix"]
            rows.append(row)
    pd.DataFrame(rows).to_csv(out / "model_comparison.csv", index=False)
    for key in ("https_only", "scheme_flip"):
        (out / f"{key}.json").write_text(json.dumps(test[key], indent=2, allow_nan=False) + "\n", encoding="utf-8")

    titles = [f"{tag} · {name}" for tag in ("Full test", "HTTPS only") for name in NAMES]
    matrix = make_subplots(rows=2, cols=4, subplot_titles=titles, vertical_spacing=0.15)
    for i, results in enumerate((test["results"], test["https_only"]["results"]), start=1):
        for j, name in enumerate(NAMES, start=1):
            values = results[name]["confusion_matrix"]
            labels = [LABEL_MAPPING[str(label)] for label in LABELS]
            matrix.add_trace(go.Heatmap(z=values, x=labels, y=labels, text=values, texttemplate="%{text}",
                                        coloraxis="coloraxis", showscale=False), row=i, col=j)
            matrix.update_xaxes(title_text="Predicted", row=i, col=j)
            matrix.update_yaxes(title_text="Actual", autorange="reversed", row=i, col=j)
    matrix.update_layout(title="Held-out PhiUSIIL confusion matrices", height=690, coloraxis={"colorscale": "Blues"})
    matrix.write_html(out / "confusion_matrices.html", include_plotlyjs=True)
    importance = [
        {"variant": name, "feature": feature, "importance": value}
        for name in VARIANTS for feature, value in valid[name]["impurity_feature_importance"].items()
    ]
    pd.DataFrame(importance).to_csv(out / "feature_importance.csv", index=False)
    chart = px.bar(pd.DataFrame(importance), x="importance", y="feature", color="variant",
                   barmode="group", title="Global Random Forest impurity-based feature importance")
    chart.update_layout(height=860)
    chart.write_html(out / "feature_importance.html", include_plotlyjs=True)


def run_test_evaluation(root: Path = Path(".")) -> dict:
    out = root / REPORT
    final = out / "test_evaluation.json"
    if final.exists():
        raise FileExistsError("The locked PhiUSIIL test report already exists.")
    reference = verify_frozen_dataset(root)
    lock, prior = verified_lock(root, reference)
    forests = load_fitted_forests(root, lock)
    frames = {split: read_partition(root, reference, split) for split in SPLITS}
    overlap = audit_partitions(frames, reference)
    test = frames["test"]
    del frames
    batch = extract_batch(test.URL)
    results, subset, predictions = evaluate_models(test, batch, lock["majority_label"], forests)
    https_counts = test.label[batch.scheme[:, 0].astype(bool)].value_counts()
    ablation = scheme_flip_audit(test, batch, predictions, lock["majority_label"], forests)
    report = {
        "evaluated_split": "test", "selected_deployment": lock["selected_deployment"],
        "label_mapping": LABEL_MAPPING, "matrix_label_order": LABELS,
        "raw_sha256": lock["raw_sha256"], "partition_sha256": lock["partition_sha256"],
        "artifact_sha256": {name: row["artifact_sha256"] for name, row in lock["models"].items()},
        "feature_schema_sha256": lock["feature_schema_sha256"], "versions": lock["versions"],
        "experiment_lock_sha256": sha256_file(out / "experiment_lock.json"), "overlaps": overlap,
        "row_count": len(test), "parse_failure_count": sum(batch.errors.values()),
        "parse_failures_by_reason": batch.errors, "feature_extraction_seconds": batch.extraction_seconds,
        "timing_note": "Batch predict time excludes parsing and ranking score pass; HTTPS rows reuse full-test predictions.",
        "results": results,
        "https_only": {"count": int(https_counts.sum()),
                       "labels": {str(label): int(https_counts.get(label, 0)) for label in LABELS}, "results": subset},
        "scheme_flip": ablation,
    }
    export_reports(out, prior, report)
    with final.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    return report


if __name__ == "__main__":
    report = run_test_evaluation()
    for name, result in report["results"].items():
        print(f"{name}: test phishing F1 {result['phishing_f1']:.5f}")
    print(f"No-scheme invariance: {report['scheme_flip']['no_scheme_invariant']}")
