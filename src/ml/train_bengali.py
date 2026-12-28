"""Fit the two Bengali SMS development protocols and freeze the comparison."""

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

from src.ml.multilingual import BASELINE_CONFIG, LABELS, majority_label, make_multilingual_features, score_frame
from src.ml.train_english import Candidate, SEED, feature_metadata
from src.preprocessing.text_preprocessing import sha256_file

REPORT_DIR = Path("reports/evaluation/bengali_sms")
REFERENCE = Path("docs/freeze_manifests/bengali_sms.json")
MODEL_DIR = Path("models/bengali_sms")
RAW_DIR = Path("data/raw/bengali_sms_smishing")
PROCESSED_DIR = Path("data/processed/bengali_sms")
PROTOCOL_DIRS = {"primary": PROCESSED_DIR / "template_disjoint", "secondary": PROCESSED_DIR}
SPLITS = ("train", "validation", "test")
SCHEMA = ["label", "text", "text_normalized", "source", "script_type", "original_split", "split"]
PIPELINE_CODE = (
    "src/ml/multilingual.py", "src/ml/train_bengali.py", "src/ml/text_features.py",
    "src/preprocessing/text_preprocessing.py",
)


def candidate_grid() -> dict[str, Candidate]:
    rows = [
        *(Candidate(f"nb_{kind}", kind, MultinomialNB(alpha=1.0))
          for kind in ("word", "char", "combined")),
        *(Candidate(f"lr_{kind}", kind, LogisticRegression(alpha=1.0, max_iter=300, random_state=SEED))
          for kind in ("word", "char", "combined")),
        Candidate("svm_combined", "combined", LinearSVC(C=1.0, random_state=SEED)),
        Candidate("mlp_word", "word", MLPClassifier(
            hidden_layer_sizes=(24,), max_iter=20, random_state=SEED,
        )),
    ]
    return {row.name: row for row in rows}


def installed_versions() -> dict:
    packages = ("numpy", "scipy", "pandas", "pyarrow", "joblib", "scikit-learn", "threadpoolctl", "plotly")
    return {"python": platform.python_version(), **{name: version(name) for name in packages}}


def verify_frozen_bengali(root: Path) -> dict:
    reference = json.loads((root / REFERENCE).read_text(encoding="utf-8"))
    manifest = json.loads((root / PROCESSED_DIR / "manifest.json").read_text(encoding="utf-8"))
    for key in ("repository_revision", "input_sha256", "primary_protocol", "secondary_protocol"):
        if manifest[key] != reference[key]:
            raise ValueError(f"Bengali local manifest differs from the freeze: {key}")
    for split in SPLITS:
        source = root / RAW_DIR / f"{split}-00000-of-00001.parquet"
        if sha256_file(source) != reference["input_sha256"][split]:
            raise ValueError(f"Bengali raw input SHA-256 mismatch: {split}")
    for protocol, directory in PROTOCOL_DIRS.items():
        metadata = reference[f"{protocol}_protocol"]
        if metadata["directory"] != directory.as_posix():
            raise ValueError(f"Unexpected partition directory: {protocol}")
        for split in SPLITS:
            if sha256_file(root / directory / f"{split}.parquet") != metadata["output_sha256"][split]:
                raise ValueError(f"Bengali partition SHA-256 mismatch: {protocol}/{split}")
    return reference


def read_partition(root: Path, reference: dict, protocol: str, split: str) -> pd.DataFrame:
    frame = pd.read_parquet(root / PROTOCOL_DIRS[protocol] / f"{split}.parquet")
    metadata = reference[f"{protocol}_protocol"]
    schema = SCHEMA + (["template_group_id"] if protocol == "primary" else [])
    if (
        list(frame.columns) != schema or len(frame) != metadata["split_counts"][split]
        or frame["label"].value_counts().to_dict() != metadata["split_label_counts"][split]
        or not frame["split"].eq(split).all() or frame.isna().any().any()
        or frame["text_normalized"].str.strip().eq("").any()
        or not frame["text_normalized"].is_unique
    ):
        raise ValueError(f"Bengali partition schema, labels or rows differ from the freeze: {protocol}/{split}")
    return frame


def partition_summary(frame: pd.DataFrame) -> dict:
    return {
        "count": len(frame), "columns": list(frame.columns),
        "label_counts": frame["label"].value_counts().to_dict(),
        "author_language_counts": frame["source"].value_counts().to_dict(),
        "script_counts": frame["script_type"].value_counts().to_dict(),
    }


def build_pipeline(candidate: Candidate) -> Pipeline:
    return Pipeline([
        ("features", make_multilingual_features(candidate.features)),
        ("classifier", candidate.estimator),
    ])


def fitted_feature_metadata(pipeline: Pipeline) -> dict:
    metadata = feature_metadata(pipeline.named_steps["features"])
    if "word" in metadata:
        metadata["word"]["tokenizer"] = "src.ml.multilingual.multilingual_tokens"
    return metadata


def fit_protocol(root: Path, reference: dict, protocol: str, names) -> dict:
    train = read_partition(root, reference, protocol, "train")
    validation = read_partition(root, reference, protocol, "validation")
    models = root / MODEL_DIR / protocol
    models.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    majority = majority_label(train["label"])
    baseline_time = perf_counter() - start
    rows = [
        {"name": "majority", "constant_label": majority, "fit_seconds": baseline_time,
         **score_frame(validation, baseline="majority", constant=majority)},
        {"name": "keywords", "fit_seconds": 0.0, **score_frame(validation, baseline="keywords")},
    ]
    grid = candidate_grid()  # Fresh estimators for this protocol.
    for name in names:
        candidate = grid[name]
        pipeline = build_pipeline(candidate)
        with threadpool_limits(limits=1), warnings.catch_warnings(record=True) as observed:
            warnings.simplefilter("always")
            start = perf_counter()
            pipeline.fit(train["text_normalized"], train["label"])
            fit_seconds = perf_counter() - start
        artifact = models / f"{name}.joblib"
        joblib.dump(pipeline, artifact, compress=3)
        rows.append({
            "name": name, "feature_set": candidate.features,
            "estimator": type(candidate.estimator).__name__,
            "model_parameters": candidate.estimator.get_params(),
            "features": fitted_feature_metadata(pipeline),
            "fit_seconds": fit_seconds,
            "warnings": [{"category": item.category.__name__, "message": str(item.message)} for item in observed],
            "artifact": artifact.relative_to(root).as_posix(), "artifact_sha256": sha256_file(artifact),
            **score_frame(validation, pipeline=pipeline),
        })
    return {
        "train": partition_summary(train), "validation": partition_summary(validation),
        "training_partition_sha256": reference[f"{protocol}_protocol"]["output_sha256"]["train"],
        "results": rows,
    }


def choose_on_validation(rows: list[dict]) -> str:
    """Keep declaration order for exact ties, including the baselines."""
    return max(rows, key=lambda row: row["macro_f1"])["name"]


def run_validation(root: Path = Path(".")) -> dict:
    out = root / REPORT_DIR
    out.mkdir(parents=True, exist_ok=True)
    lock_file = out / "experiment_lock.json"
    if lock_file.exists() or (out / "test_evaluation.json").exists():
        raise FileExistsError("A locked Bengali experiment already exists.")
    reference = verify_frozen_bengali(root)
    primary = fit_protocol(root, reference, "primary", candidate_grid())
    selected = choose_on_validation(primary["results"])
    matched = list(dict.fromkeys([selected, "lr_combined", "svm_combined", "nb_combined"]))
    secondary = fit_protocol(root, reference, "secondary", [name for name in matched if name in candidate_grid()])
    result = {
        "evaluated_split": "validation", "selected_primary": selected,
        "selection": "Primary validation macro F1, then declaration order.",
        "seed": SEED, "numerical_threads": 1, "versions": installed_versions(),
        "label_order": LABELS, "label_mapping": reference["original_label_definitions"],
        "repository_revision": reference["repository_revision"], "input_sha256": reference["input_sha256"],
        "partition_sha256": {p: reference[f"{p}_protocol"]["output_sha256"] for p in PROTOCOL_DIRS},
        "baselines": BASELINE_CONFIG,
        "protocols": {"primary": primary, "secondary": secondary},
    }
    validation_file = out / "validation.json"
    validation_file.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    fields = ("name", "constant_label", "feature_set", "estimator", "model_parameters",
              "features", "artifact", "artifact_sha256", "score_kind")
    lock = {
        key: value for key, value in result.items() if key not in ("protocols", "evaluated_split")
    }
    lock.update({
        "validation_sha256": sha256_file(validation_file),
        "freeze_manifest_sha256": sha256_file(root / REFERENCE),
        "code_sha256": {path: sha256_file(root / path) for path in PIPELINE_CODE},
        "comparison": {
            protocol: [{key: row[key] for key in fields if key in row} for row in record["results"]]
            for protocol, record in result["protocols"].items()
        },
    })
    with lock_file.open("x", encoding="utf-8") as handle:
        json.dump(lock, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    return result


if __name__ == "__main__":
    report = run_validation()
    for protocol, record in report["protocols"].items():
        for row in record["results"]:
            print(f"{protocol:9} {row['name']:14} macro F1={row['macro_f1']:.4f} fit={row['fit_seconds']:.3f}s")
    print(f"Locked primary selection: {report['selected_primary']}")
