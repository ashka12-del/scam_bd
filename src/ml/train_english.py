"""Run the frozen English SMS validation comparison from the repository root."""

from dataclasses import dataclass
from importlib.metadata import version
import json
from pathlib import Path
import platform
from time import perf_counter
import warnings

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from threadpoolctl import threadpool_limits

from src.ml.evaluation import evaluate_labels
from src.ml.message_baselines import KEYWORDS, LABELS, keyword_label, majority_label
from src.ml.text_features import make_features
from src.preprocessing.text_preprocessing import sha256_file

SEED = 42
SCHEMA = ["label", "text", "text_normalized", "split"]
PARTITION_FILES = {
    "train": "train.csv",
    "validation": "validation.csv",
    "test": "test.csv",
    "combined": "english_sms_processed.csv",
}


@dataclass(frozen=True)
class Candidate:
    name: str
    features: str
    estimator: object


def candidates() -> list[Candidate]:
    """Declare the entire grid and tie order before evaluating any candidates."""
    return [
        *(Candidate(f"nb_{kind}", kind, MultinomialNB(alpha=1.0))
          for kind in ("word", "char", "combined")),
        *(Candidate(f"lr_{kind}", kind, LogisticRegression(C=1.0, max_iter=300, random_state=SEED))
          for kind in ("word", "char", "combined")),
        Candidate("svm_combined", "combined", LinearSVC(C=1.0, random_state=SEED)),
        Candidate("mlp_word", "word", MLPClassifier(
            hidden_layer_sizes=(24,), max_iter=20, random_state=SEED,
        )),
    ]


def verify_frozen_data(root: Path, dataset_dir: Path) -> dict:
    """Compare source and partition bytes with the reviewed freeze metadata."""
    reference_path = root / "docs/freeze_manifests/english_sms.json"
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    manifest = json.loads((dataset_dir / "manifest.json").read_text(encoding="utf-8"))
    for field in ("input_file", "input_sha256", "output_sha256", "split_counts", "split_label_counts"):
        if reference[field] != manifest[field]:
            raise ValueError(f"Local English manifest differs from the freeze in {field}.")
    if sha256_file(root / reference["input_file"]) != reference["input_sha256"]:
        raise ValueError("English raw input SHA-256 differs from the freeze.")
    for split, filename in PARTITION_FILES.items():
        if sha256_file(dataset_dir / filename) != reference["output_sha256"][split]:
            raise ValueError(f"English {split} SHA-256 differs from the freeze.")
    return reference


def read_development_splits(dataset_dir: Path, reference: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse only the training and validation data, after checking file hashes."""
    frames = []
    for split in ("train", "validation"):
        frame = pd.read_csv(dataset_dir / PARTITION_FILES[split], keep_default_na=False, dtype=str)
        if (
            list(frame.columns) != SCHEMA
            or len(frame) != reference["split_counts"][split]
            or not frame["split"].eq(split).all()
            or frame["label"].value_counts().to_dict() != reference["split_label_counts"][split]
            or frame["text_normalized"].str.strip().eq("").any()
        ):
            raise ValueError(f"English {split} schema, labels or rows do not match the freeze.")
        frames.append(frame)
    return frames[0], frames[1]


def feature_metadata(transformer) -> dict:
    vectorizers = transformer.transformer_list if hasattr(transformer, "transformer_list") else [
        (transformer.analyzer, transformer)
    ]
    return {
        name: {
            "analyzer": vec.analyzer,
            "ngram_range": vec.ngram_range,
            "min_df": vec.min_df,
            "max_features": vec.max_features,
            "sublinear_tf": vec.sublinear_tf,
            "norm": vec.norm,
            "token_pattern": vec.token_pattern if vec.analyzer == "word" else None,
            "vocabulary_size": len(vec.vocabulary_),
        }
        for name, vec in vectorizers
    }


def spam_ranking_scores(pipeline: Pipeline, messages):
    model = pipeline.named_steps["classifier"]
    if hasattr(model, "decision_function"):
        scores = pipeline.decision_function(messages)
        return (scores if model.classes_[1] == "spam" else -scores), "decision_margin"
    spam_index = list(model.classes_).index("spam")
    return pipeline.predict_proba(messages)[:, spam_index], "uncalibrated_spam_probability_output"


def run_validation(root: Path = Path(".")) -> dict:
    dataset_dir = root / "data/processed/english_sms"
    reference = verify_frozen_data(root, dataset_dir)
    train, val = read_development_splits(dataset_dir, reference)
    grid = candidates()
    model_dir = root / "models/english_sms"
    report_dir = root / "reports/evaluation/english_sms"
    model_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    majority = majority_label(train.label)
    majority_seconds = perf_counter() - start
    rows = [
        {"name": "majority", "fit_seconds": majority_seconds, "constant_label": majority,
         **evaluate_labels(val.label, [majority] * len(val))},
        {"name": "keywords", "fit_seconds": 0.0, "keywords": KEYWORDS, "default_label": "ham",
         **evaluate_labels(val.label, [keyword_label(text) for text in val.text_normalized])},
    ]
    for candidate in grid:
        pipeline = Pipeline([
            ("features", make_features(candidate.features)),
            ("classifier", candidate.estimator),
        ])
        with threadpool_limits(limits=1), warnings.catch_warnings(record=True) as observed:
            warnings.simplefilter("always")
            start = perf_counter()
            pipeline.fit(train.text_normalized, train.label)
            fit_seconds = perf_counter() - start
            predicted = pipeline.predict(val.text_normalized)
            scores, score_kind = spam_ranking_scores(pipeline, val.text_normalized)
        artifact = model_dir / f"{candidate.name}.joblib"
        joblib.dump(pipeline, artifact, compress=3)
        rows.append({
            "name": candidate.name,
            "feature_set": candidate.features,
            "features": feature_metadata(pipeline.named_steps["features"]),
            "estimator": type(candidate.estimator).__name__,
            "model_parameters": candidate.estimator.get_params(),
            "fit_seconds": fit_seconds,
            "warnings": [{"category": item.category.__name__, "message": str(item.message)} for item in observed],
            "score_kind": score_kind,
            "artifact": artifact.relative_to(root).as_posix(),
            "artifact_sha256": sha256_file(artifact),
            **evaluate_labels(val.label, predicted, scores),
        })
    # max keeps the first row on an exact tie, using the declared comparison order.
    selected = max(rows, key=lambda row: row["macro_f1"])
    result = {
        "dataset": "uci_sms_spam",
        "dataset_version_sha256": reference["input_sha256"],
        "partition_sha256": reference["output_sha256"],
        "split_counts": reference["split_counts"],
        "label_mapping": {"ham": "legitimate SMS", "spam": "unsolicited SMS"},
        "confusion_matrix_order": LABELS,
        "seed": SEED,
        "numerical_threads": 1,
        "versions": {"python": platform.python_version(), **{
            name: version(name) for name in ("numpy", "scipy", "pandas", "joblib", "scikit-learn", "threadpoolctl")
        }},
        "selection": "Highest validation macro F1; exact ties use the reported row order.",
        "evaluated_split": "validation",
        "validation_candidate": selected["name"],
        "results": rows,
    }
    (report_dir / "validation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    report = run_validation()
    for row in report["results"]:
        print(f"{row['name']:14} macro F1={row['macro_f1']:.4f}  fit={row['fit_seconds']:.3f}s")
    print(f"Validation candidate: {report['validation_candidate']}")
