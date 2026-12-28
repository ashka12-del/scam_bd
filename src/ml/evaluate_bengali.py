"""Evaluate both held-out partitions with their own locked fitted pipelines."""

import json
from pathlib import Path

import joblib
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.ml.multilingual import BASELINE_CONFIG, LABELS, score_frame
from src.ml.train_bengali import (
    MODEL_DIR, PROTOCOL_DIRS, REFERENCE, REPORT_DIR, SPLITS, choose_on_validation,
    fitted_feature_metadata, installed_versions, partition_summary, read_partition,
    verify_frozen_bengali,
)
from src.preprocessing.text_preprocessing import check_split_text_overlap, mask_template_skeleton, sha256_file


def as_json(value):
    return json.loads(json.dumps(value))


def load_lock(root: Path) -> tuple[dict, dict]:
    out = root / REPORT_DIR
    lock = json.loads((out / "experiment_lock.json").read_text(encoding="utf-8"))
    prior_file = out / "validation.json"
    if (
        sha256_file(prior_file) != lock["validation_sha256"]
        or sha256_file(root / REFERENCE) != lock["freeze_manifest_sha256"]
        or installed_versions() != lock["versions"]
        or as_json(BASELINE_CONFIG) != lock["baselines"] or tuple(lock["label_order"]) != LABELS
        or lock["seed"] != 42 or lock["numerical_threads"] != 1
    ):
        raise ValueError("Locked Bengali validation, dataset, rules or environment differ.")
    for path, digest in lock["code_sha256"].items():
        if sha256_file(root / path) != digest:
            raise ValueError(f"Locked implementation SHA-256 mismatch: {path}")
    prior = json.loads(prior_file.read_text(encoding="utf-8"))
    if (prior["selected_primary"] != lock["selected_primary"]
            or choose_on_validation(prior["protocols"]["primary"]["results"]) != lock["selected_primary"]):
        raise ValueError("Selected primary model differs from the validation lock.")
    for protocol, record in prior["protocols"].items():
        for locked, row in zip(lock["comparison"][protocol], record["results"], strict=True):
            if any(row.get(key) != value for key, value in locked.items()):
                raise ValueError(f"Locked candidate differs: {protocol}/{locked['name']}")
    return lock, prior


def load_pipelines(root: Path, lock: dict) -> dict:
    """Check every artifact before loading the trusted local Joblib files."""
    by_protocol = {protocol: {} for protocol in PROTOCOL_DIRS}
    artifacts = [
        (protocol, row) for protocol, entries in lock["comparison"].items()
        for row in entries if "artifact" in row
    ]
    for protocol, row in artifacts:
        expected = MODEL_DIR / protocol / f"{row['name']}.joblib"
        if row["artifact"] != expected.as_posix() or sha256_file(root / expected) != row["artifact_sha256"]:
            raise ValueError(f"Locked artifact SHA-256 or path mismatch: {protocol}/{row['name']}")
    for protocol, row in artifacts:
        pipeline = joblib.load(root / row["artifact"])
        model = pipeline.named_steps["classifier"]
        if (
            tuple(pipeline.classes_) != LABELS or type(model).__name__ != row["estimator"]
            or as_json(model.get_params()) != row["model_parameters"]
            or as_json(fitted_feature_metadata(pipeline)) != row["features"]
        ):
            raise ValueError(f"Fitted metadata mismatch: {protocol}/{row['name']}")
        by_protocol[protocol][row["name"]] = pipeline
    return by_protocol


def verify_protocol_rows(root: Path, reference: dict) -> tuple[dict, dict]:
    """Verify assignment, overlap and shared-corpus membership without exporting messages."""
    tests, audits, memberships = {}, {}, {}
    for protocol in PROTOCOL_DIRS:
        frames = [read_partition(root, reference, protocol, split) for split in SPLITS]
        tests[protocol] = frames[2]
        texts = [frame["text_normalized"] for frame in frames]
        overlaps = {"exact_text_overlap": check_split_text_overlap(*texts)}
        overlaps["template_skeleton_overlap"] = check_split_text_overlap(*(
            part.map(mask_template_skeleton) for part in texts
        ))
        if protocol == "primary":
            overlaps["template_group_overlap"] = check_split_text_overlap(*(
                frame["template_group_id"] for frame in frames
            ))
        if any(reference[f"{protocol}_protocol"][kind] != result for kind, result in overlaps.items()):
            raise ValueError(f"Bengali overlap audit differs for {protocol}.")
        combined = pd.concat(frames, ignore_index=True)
        if (len(combined) != 6996 or not combined["text_normalized"].is_unique
                or combined.label.value_counts().to_dict() != {"smish": 2806, "normal": 2485, "promo": 1705}):
            raise ValueError(f"Bengali unique row or label totals differ for {protocol}.")
        memberships[protocol] = combined.set_index("text_normalized")[["label", "source", "script_type"]].sort_index()
        audits[protocol] = overlaps
    if not memberships["primary"].equals(memberships["secondary"]):
        raise ValueError("The two Bengali protocols must partition the same labeled corpus.")
    return tests, audits


def evaluate_protocol(test, entries, pipelines) -> list[dict]:
    rows = []
    for entry in entries:
        name = entry["name"]
        result = score_frame(
            test, pipeline=pipelines.get(name), baseline=name, constant=entry.get("constant_label"),
        )
        if result["score_kind"] != entry["score_kind"]:
            raise ValueError(f"Ranking score type differs from the lock: {name}")
        rows.append({"name": name, "artifact_sha256": entry.get("artifact_sha256"), **result})
    return rows


def flatten_metrics(metrics: dict) -> dict:
    row = {
        key: value for key, value in metrics.items()
        if key not in ("name", "per_class", "language_groups", "confusion_matrix", "warnings",
                       "features", "model_parameters", "low_support_labels")
    }
    for label, stats in metrics["per_class"].items():
        row.update({f"{label}_{key}": value for key, value in stats.items()})
    row["confusion_matrix_normal_promo_smish"] = json.dumps(metrics["confusion_matrix"])
    if "low_support_labels" in metrics:
        row["low_support_labels"] = ",".join(metrics["low_support_labels"])
    return row


def export_comparison(out: Path, validation: dict, test: dict) -> None:
    model_rows, language_rows = [], []
    for stage, experiment in (("validation", validation), ("test", test)):
        for protocol, record in experiment["protocols"].items():
            for row in record["results"]:
                keys = {"protocol": protocol, "split": stage, "candidate": row["name"]}
                model_rows.append({**keys, **flatten_metrics(row)})
                language_rows.extend(
                    {**keys, "author_language": tag, **flatten_metrics(metrics)}
                    for tag, metrics in row["language_groups"].items()
                )
    summary = pd.DataFrame(model_rows)
    summary.to_csv(out / "model_comparison.csv", index=False)
    pd.DataFrame(language_rows).to_csv(out / "language_group_metrics.csv", index=False)
    keys = ["protocol", "candidate"]
    val = summary[summary.split == "validation"][keys + ["macro_f1"]]
    held_out = summary[summary.split == "test"][keys + ["macro_f1"]]
    delta = val.merge(held_out, on=keys, suffixes=("_validation", "_test"), validate="one_to_one")
    delta["test_minus_validation"] = delta["macro_f1_test"] - delta["macro_f1_validation"]
    matched = delta[delta.protocol == "primary"].drop(columns="protocol").merge(
        delta[delta.protocol == "secondary"].drop(columns="protocol"),
        on="candidate", suffixes=("_primary", "_secondary"), validate="one_to_one",
    )
    for split in ("validation", "test"):
        matched[f"secondary_minus_primary_{split}"] = matched[f"macro_f1_{split}_secondary"] - matched[f"macro_f1_{split}_primary"]
    matched.to_csv(out / "matched_protocols.csv", index=False)
    figure = px.bar(
        summary, x="candidate", y="macro_f1", color="split", facet_row="protocol",
        barmode="group", title="Multilingual SMS · validation and held-out macro F1",
    )
    figure.update_yaxes(range=[0, 1])
    figure.update_layout(height=700)
    figure.write_html(out / "model_comparison.html", include_plotlyjs=True)

    selected = test["selected_primary"]
    matrix = make_subplots(rows=1, cols=2, subplot_titles=("Primary test", "Secondary test"))
    for i, protocol in enumerate(PROTOCOL_DIRS, start=1):
        row = next(row for row in test["protocols"][protocol]["results"] if row["name"] == selected)
        cells = row["confusion_matrix"]
        matrix.add_trace(go.Heatmap(z=cells, x=LABELS, y=LABELS, text=cells,
                                    texttemplate="%{text}", coloraxis="coloraxis"), row=1, col=i)
        matrix.update_xaxes(title_text="Predicted label", row=1, col=i)
        matrix.update_yaxes(title_text="Actual label", autorange="reversed", row=1, col=i)
    matrix.update_layout(title=f"Locked primary configuration: {selected}", coloraxis={"colorscale": "Blues"})
    matrix.write_html(out / "confusion_matrices.html", include_plotlyjs=True)


def run_test_evaluation(root: Path = Path(".")) -> dict:
    out = root / REPORT_DIR
    test_file = out / "test_evaluation.json"
    if test_file.exists():
        raise FileExistsError("The locked Bengali held-out evaluation already exists.")
    lock, validation = load_lock(root)
    reference = verify_frozen_bengali(root)
    if lock["partition_sha256"] != {p: reference[f"{p}_protocol"]["output_sha256"] for p in PROTOCOL_DIRS}:
        raise ValueError("The two frozen partitions differ from the model lock.")
    pipelines = load_pipelines(root, lock)
    tests, audits = verify_protocol_rows(root, reference)
    report = {
        "evaluated_split": "test", "selected_primary": lock["selected_primary"],
        "label_order": LABELS, "label_mapping": lock["label_mapping"], "seed": lock["seed"],
        "versions": lock["versions"], "repository_revision": lock["repository_revision"],
        "input_sha256": lock["input_sha256"], "partition_sha256": lock["partition_sha256"],
        "experiment_lock_sha256": sha256_file(out / "experiment_lock.json"),
        "inference_timing": "One prediction batch including feature transforms, excluding model load and ranking scores.",
        "protocols": {
            p: {"test": partition_summary(tests[p]), "overlaps": audits[p],
                "results": evaluate_protocol(tests[p], lock["comparison"][p], pipelines[p])}
            for p in PROTOCOL_DIRS
        },
    }
    export_comparison(out, validation, report)
    with test_file.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    return report


if __name__ == "__main__":
    report = run_test_evaluation()
    for protocol, record in report["protocols"].items():
        for row in record["results"]:
            print(f"{protocol:9} {row['name']:14} test macro F1={row['macro_f1']:.4f}")
    print(f"Primary selection frozen before test: {report['selected_primary']}")
