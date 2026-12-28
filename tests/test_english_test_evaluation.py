import json

import numpy as np
import pandas as pd
import pytest

from src.ml import evaluate_english
from src.ml.evaluation import evaluate_labels
from src.preprocessing.text_preprocessing import sha256_file


class PredictionOnly:
    """Deterministic substitute for an already-fitted pipeline."""

    classes_ = ("ham", "spam")

    def __init__(self, scores):
        self.scores = scores
        self.named_steps = {"features": self, "classifier": self}

    def fit(self, *_):
        pytest.fail("Evaluation attempted to fit.")

    def fit_transform(self, *_):
        pytest.fail("Evaluation attempted to fit the feature transformer.")

    def transform(self, messages):
        assert len(messages) == len(self.scores)
        return np.asarray(self.scores)

    def decision_function(self, messages):
        return self.transform(messages)

    def predict(self, messages):
        return np.where(self.transform(messages) > 0, "spam", "ham")


def test_test_comparison_preserves_selection_and_writes_aggregates(tmp_path):
    test = pd.DataFrame({
        "text_normalized": ["private fixture apple", "private fixture berry", "private fixture cherry"],
        "label": ["ham", "ham", "spam"],
    })
    lock = {
        "selected_model": "nb_combined",
        "numerical_threads": 1,
        "comparison": [{"name": name, "score_kind": "decision_margin"}
                       for name in ("nb_combined", "svm_combined")],
    }
    validation = {"results": [evaluate_labels(test.label, test.label)] * 2}
    models = {"nb_combined": PredictionOnly([-1, 1, 2]), "svm_combined": PredictionOnly([-1, -2, 2])}
    rows = evaluate_english.score_comparison(test, lock, validation, models)
    repeated = evaluate_english.score_comparison(test, lock, validation, models)
    assert [r["confusion_matrix"] for r in rows] == [r["confusion_matrix"] for r in repeated]
    assert rows[0]["confusion_matrix"] == [[1, 1], [0, 1]]
    assert rows[0]["mcc"] == pytest.approx(0.5)
    assert rows[0]["average_precision"] == 1.0
    assert rows[0]["per_class"]["spam"]["support"] == 1
    assert [r["selected_on_validation"] for r in rows] == [True, False]
    assert rows[1]["macro_f1"] > rows[0]["macro_f1"]
    assert lock["selected_model"] == "nb_combined"

    evaluate_english.save_aggregate_reports(tmp_path, {"evaluated_split": "test", "results": rows})
    saved = json.loads((tmp_path / "test_evaluation.json").read_text(encoding="utf-8"))
    assert saved["evaluated_split"] == "test"
    assert saved["results"][0]["selected_on_validation"]
    assert set(pd.read_csv(tmp_path / "model_comparison.csv").columns) >= {
        "name", "tn", "fp", "fn", "tp", "ham_support", "spam_support", "mcc",
    }
    assert {p.name for p in tmp_path.iterdir()} == {
        "test_evaluation.json", "model_comparison.csv", "model_comparison.html",
        "selected_model_confusion_matrix.html",
    }
    for path in tmp_path.iterdir():
        assert "private fixture" not in path.read_text(encoding="utf-8")


def test_wrong_artifact_hash_rejected_before_any_joblib_load(tmp_path, monkeypatch):
    first = tmp_path / "models/english_sms/nb_word.joblib"
    first.parent.mkdir(parents=True)
    first.write_bytes(b"first fake model")
    second = first.with_name("nb_char.joblib")
    second.write_bytes(b"second fake model")
    entries = [
        {"name": "nb_word", "artifact": first.relative_to(tmp_path).as_posix(),
         "artifact_sha256": sha256_file(first)},
        {"name": "nb_char", "artifact": second.relative_to(tmp_path).as_posix(),
         "artifact_sha256": "0" * 64},
    ]

    def unexpected_load(*_):
        pytest.fail("Deserialized a pipeline before verifying all hashes.")

    monkeypatch.setattr(evaluate_english.joblib, "load", unexpected_load)
    with pytest.raises(ValueError, match="mismatch: nb_char"):
        evaluate_english.load_locked_pipelines(tmp_path, entries)


def test_existing_held_out_report_is_protected(tmp_path):
    report = tmp_path / evaluate_english.REPORT_DIR / "test_evaluation.json"
    report.parent.mkdir(parents=True)
    report.write_text("{}", encoding="utf-8")
    with pytest.raises(FileExistsError, match="already exists"):
        evaluate_english.run_test_evaluation(tmp_path)
