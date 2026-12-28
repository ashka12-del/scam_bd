import json

import pandas as pd
import pytest
from sklearn.naive_bayes import MultinomialNB

from src.ml.evaluation import evaluate_labels
from src.ml import train_english
from src.preprocessing.text_preprocessing import sha256_file


def test_evaluation_label_order_and_metrics():
    result = evaluate_labels(["ham", "ham", "ham", "spam"], ["ham", "ham", "spam", "spam"], [0.1, 0.2, 0.6, 0.9])
    assert result["confusion_matrix"] == [[2, 1], [0, 1]]
    assert result["accuracy"] == 0.75
    assert result["balanced_accuracy"] == pytest.approx(5 / 6)
    assert result["macro_f1"] == pytest.approx((0.8 + 2 / 3) / 2)
    assert result["per_class"]["spam"] == {"precision": 0.5, "recall": 1.0, "f1": pytest.approx(2 / 3), "support": 1}
    assert result["average_precision"] == 1.0
    with pytest.raises(ValueError):
        evaluate_labels(["ham", "spam"], ["safe", "spam"])


def test_validation_runner_hashes_test_without_parsing_or_fitting_it(tmp_path, monkeypatch):
    source = tmp_path / "raw.txt"
    source.write_text("Fictional test input.", encoding="utf-8")
    data = tmp_path / "data/processed/english_sms"
    data.mkdir(parents=True)
    counts, label_counts = {}, {}
    for split, texts in (
        ("train", ["meeting today!"] * 2 + ["winner prize!"] * 2),
        ("validation", ["valonly meeting"] * 2 + ["winner valonly"] * 2),
    ):
        labels = ["ham"] * 2 + ["spam"] * 2
        frame = pd.DataFrame(dict(label=labels, text=texts, text_normalized=texts, split=split))
        frame.to_csv(data / f"{split}.csv", index=False)
        counts[split], label_counts[split] = len(frame), frame.label.value_counts().to_dict()
    # Deliberately invalid UTF-8. A byte hash works, but a CSV read would fail.
    (data / "test.csv").write_bytes(b"\xff\xfetestonly")
    (data / "english_sms_processed.csv").write_bytes(b"\xff\xfecombined")
    reference = {
        "input_file": "raw.txt", "input_sha256": sha256_file(source),
        "output_sha256": {s: sha256_file(data / f) for s, f in train_english.PARTITION_FILES.items()},
        "split_counts": {**counts, "test": 1},
        "split_label_counts": {**label_counts, "test": {"spam": 1}},
    }
    copy_dir = tmp_path / "docs/freeze_manifests"
    copy_dir.mkdir(parents=True)
    for path in (data / "manifest.json", copy_dir / "english_sms.json"):
        path.write_text(json.dumps(reference), encoding="utf-8")

    def limited_grid():
        return [train_english.Candidate("nb_word", "word", MultinomialNB())]

    monkeypatch.setattr(train_english, "candidates", limited_grid)
    result = train_english.run_validation(tmp_path)
    assert result["evaluated_split"] == "validation"
    assert result["results"][0]["constant_label"] == "ham"
    artifact = tmp_path / result["results"][-1]["artifact"]
    assert sha256_file(artifact) == result["results"][-1]["artifact_sha256"]
    pipeline = train_english.joblib.load(artifact)
    assert "meeting" in pipeline.named_steps["features"].vocabulary_
    assert "valonly" not in pipeline.named_steps["features"].vocabulary_

    (data / "test.csv").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="test SHA-256"):
        train_english.run_validation(tmp_path)
