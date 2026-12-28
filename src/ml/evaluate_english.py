"""Score the locked Phase 3.1 models on the held-out partition."""

from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import platform
from time import perf_counter

import joblib
import pandas as pd
import plotly.express as px
from sklearn.metrics import matthews_corrcoef
from threadpoolctl import threadpool_limits

from src.ml.evaluation import evaluate_labels
from src.ml.message_baselines import KEYWORDS, LABELS, keyword_label
from src.ml.train_english import (
    PARTITION_FILES, SCHEMA, SEED, feature_metadata, read_development_splits,
    spam_ranking_scores, verify_frozen_data,
)
from src.preprocessing.text_preprocessing import (
    check_split_text_overlap, mask_template_skeleton, sha256_file,
)

LOCK_PATH = Path("docs/freeze_manifests/english_sms_model_lock.json")
REPORT_DIR = Path("reports/evaluation/english_sms")
SELECTED_MODEL = "nb_combined"
COMPARISON_ORDER = (
    "majority", "keywords", "nb_word", "nb_char", "nb_combined",
    "lr_word", "lr_char", "lr_combined", "svm_combined", "mlp_word",
)


def verify_experiment_lock(root: Path) -> tuple[dict, dict, dict]:
    lock = json.loads((root / LOCK_PATH).read_text(encoding="utf-8"))
    if (lock["selected_model"] != SELECTED_MODEL
            or lock["seed"] != SEED
            or lock["numerical_threads"] != 1
            or tuple(lock["confusion_matrix_order"]) != LABELS
            or lock["label_mapping"] != {"ham": "legitimate SMS", "spam": "unsolicited SMS"}
            or tuple(row["name"] for row in lock["comparison"]) != COMPARISON_ORDER):
        raise ValueError("The experiment lock disagrees with the approved comparison.")
    for path, digest in lock["checked_file_sha256"].items():
        if sha256_file(root / path) != digest:
            raise ValueError(f"Frozen experiment input SHA-256 mismatch: {path}")
    validation = json.loads((root / REPORT_DIR / "validation.json").read_text(encoding="utf-8"))
    if (validation["validation_candidate"] != SELECTED_MODEL
            or validation["seed"] != lock["seed"]
            or validation["label_mapping"] != lock["label_mapping"]
            or validation["versions"] != lock["validation_versions"]
            or validation["partition_sha256"] != lock["partition_sha256"]):
        raise ValueError("Validation metadata disagrees with the experiment lock.")
    for locked, prior in zip(lock["comparison"], validation["results"], strict=True):
        if any(prior.get(key) != value for key, value in locked.items()):
            raise ValueError(f"Validation record differs for {locked['name']}.")
    majority, keywords = lock["comparison"][:2]
    if (majority["constant_label"] != "ham" or tuple(keywords["keywords"]) != KEYWORDS
            or keywords["default_label"] != "ham"):
        raise ValueError("Baseline settings differ from the approved rules.")
    versions = {"python": platform.python_version(), **{
        package: version(package) for package in lock["validation_versions"] if package != "python"
    }}
    if versions != lock["validation_versions"]:
        raise ValueError("Use the original pinned training environment to load the pipelines.")
    versions["plotly"] = version("plotly")
    return lock, validation, versions


def load_locked_pipelines(root: Path, entries: list[dict]) -> dict:
    """Authenticate all local artifact bytes before deserializing any pipeline."""
    for row in entries:
        expected = f"models/english_sms/{row['name']}.joblib"
        if row["artifact"] != expected or sha256_file(root / expected) != row["artifact_sha256"]:
            raise ValueError(f"Model artifact SHA-256 or path mismatch: {row['name']}")
    models = {}
    for row in entries:
        pipeline = joblib.load(root / row["artifact"])
        estimator = pipeline.named_steps["classifier"]
        features = feature_metadata(pipeline.named_steps["features"])
        if (tuple(estimator.classes_) != LABELS
                or type(estimator).__name__ != row["estimator"]
                or json.loads(json.dumps(estimator.get_params())) != row["model_parameters"]
                or json.loads(json.dumps(features)) != row["features"]):
            raise ValueError(f"Fitted model metadata mismatch: {row['name']}")
        models[row["name"]] = pipeline
    return models


def read_verified_test(dataset_dir: Path, reference: dict) -> tuple[pd.DataFrame, dict]:
    train, validation = read_development_splits(dataset_dir, reference)
    test = pd.read_csv(dataset_dir / PARTITION_FILES["test"], keep_default_na=False, dtype=str)
    if (list(test.columns) != SCHEMA or len(test) != reference["split_counts"]["test"]
            or not test["split"].eq("test").all()
            or test["label"].value_counts().to_dict() != reference["split_label_counts"]["test"]
            or test["text_normalized"].str.strip().eq("").any()):
        raise ValueError("Held-out CSV schema, labels or row count differ from the freeze.")
    texts = [frame["text_normalized"] for frame in (train, validation, test)]
    overlaps = {
        "exact_text": check_split_text_overlap(*texts),
        "template_skeleton": check_split_text_overlap(*(part.map(mask_template_skeleton) for part in texts)),
    }
    if any(count for audit in overlaps.values() for count in audit.values()):
        raise ValueError("Frozen partition overlap detected.")
    return test, overlaps


def score_comparison(test: pd.DataFrame, lock: dict, validation: dict, models: dict) -> list[dict]:
    """Use fitted pipelines for inference and return only aggregate results."""
    messages, labels = test["text_normalized"], test["label"]
    rows = []
    for entry, prior in zip(lock["comparison"], validation["results"], strict=True):
        name = entry["name"]
        score_kind, scores = None, None
        with threadpool_limits(limits=lock["numerical_threads"]):
            start = perf_counter()
            if name == "majority":
                predicted = [entry["constant_label"]] * len(test)
            elif name == "keywords":
                predicted = [keyword_label(message) for message in messages]
            else:
                predicted = models[name].predict(messages)
            inference_seconds = perf_counter() - start
            if name in models:
                scores, score_kind = spam_ranking_scores(models[name], messages)
                if score_kind != entry["score_kind"]:
                    raise ValueError(f"Ranking score method differs for {name}.")
        metrics = evaluate_labels(labels, predicted, scores)
        rows.append({
            "name": name,
            "selected_on_validation": name == lock["selected_model"],
            "artifact_sha256": entry.get("artifact_sha256"),
            "validation": {key: prior[key] for key in metrics},
            "macro_f1_change": metrics["macro_f1"] - prior["macro_f1"],
            "score_kind": score_kind,
            "prediction_seconds": inference_seconds,
            "prediction_ms_per_message": 1000 * inference_seconds / len(test),
            "mcc": float(matthews_corrcoef(labels, predicted)),
            **metrics,
        })
    return rows


def save_aggregate_reports(report_dir: Path, report: dict) -> None:
    rows = []
    for result in report["results"]:
        row = {
            key: result[key] for key in (
                "name", "selected_on_validation", "accuracy", "balanced_accuracy", "macro_f1",
                "average_precision", "mcc", "prediction_seconds", "prediction_ms_per_message",
                "macro_f1_change",
            )
        }
        row["validation_macro_f1"] = result["validation"]["macro_f1"]
        for label, metrics in result["per_class"].items():
            row.update({f"{label}_{key}": value for key, value in metrics.items()})
        (row["tn"], row["fp"]), (row["fn"], row["tp"]) = result["confusion_matrix"]
        rows.append(row)
    table = pd.DataFrame(rows)
    table.to_csv(report_dir / "model_comparison.csv", index=False)
    comparison = px.bar(
        table, x="name", y=["validation_macro_f1", "macro_f1"], barmode="group",
        labels={"name": "Locked candidate", "value": "Macro F1", "variable": "Split"},
        title="English SMS classification · validation and held-out test",
    )
    comparison.update_yaxes(range=[0, 1])
    comparison.write_html(report_dir / "model_comparison.html", include_plotlyjs=True)
    selected = next(row for row in report["results"] if row["selected_on_validation"])
    matrix = px.imshow(
        selected["confusion_matrix"], x=LABELS, y=LABELS, text_auto=True,
        labels={"x": "Predicted label", "y": "Actual label", "color": "Messages"},
        title="Held-out confusion matrix · combined TF-IDF Naive Bayes",
    )
    matrix.write_html(report_dir / "selected_model_confusion_matrix.html", include_plotlyjs=True)
    with (report_dir / "test_evaluation.json").open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")


def run_test_evaluation(root: Path = Path(".")) -> dict:
    report_dir = root / REPORT_DIR
    if (report_dir / "test_evaluation.json").exists():
        raise FileExistsError("The held-out evaluation already exists.")
    lock, validation, versions = verify_experiment_lock(root)
    dataset_dir = root / "data/processed/english_sms"
    reference = verify_frozen_data(root, dataset_dir)
    if (reference["input_sha256"] != lock["dataset_version_sha256"]
            or reference["output_sha256"] != lock["partition_sha256"]):
        raise ValueError("The verified dataset is different from the locked model dataset.")
    models = load_locked_pipelines(root, lock["comparison"][2:])
    test, overlaps = read_verified_test(dataset_dir, reference)
    report = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluated_split": "test",
        "experiment_lock_sha256": sha256_file(root / LOCK_PATH),
        "experiment": lock,
        "versions": versions,
        "schema": SCHEMA,
        "split_counts": reference["split_counts"],
        "test_support": reference["split_label_counts"]["test"],
        "overlaps": overlaps,
        "inference_timing": "Single batch; predict includes text transformation, excludes load, metrics and ranking scores.",
        "results": score_comparison(test, lock, validation, models),
    }
    save_aggregate_reports(report_dir, report)
    return report


if __name__ == "__main__":
    report = run_test_evaluation()
    for result in report["results"]:
        print(f"{result['name']:14} test macro F1={result['macro_f1']:.4f}")
    print(f"Locked before test: {report['experiment']['selected_model']}")
