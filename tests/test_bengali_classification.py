import pandas as pd
import joblib
import numpy as np
import pytest
from scipy.sparse import issparse

from src.ml import evaluate_bengali
from src.ml.multilingual import (
    LABELS, keyword_label, language_metrics, majority_label, make_multilingual_features,
    multilingual_metrics, multilingual_tokens,
)
from src.ml.text_features import make_features, normalize_message
from src.ml.train_bengali import build_pipeline, candidate_grid, choose_on_validation


@pytest.mark.parametrize(("text", "tokens"), [
    ("কি খবর?", ["কি", "খবর", "?"]),
    ("Apnar account bondho!", ["apnar", "account", "bondho", "!"]),
    ("Check আপনার OTP!", ["check", "আপনার", "otp", "!"]),
    ("কি\u200b ১২৩", ["কি", "১২৩"]),
])
def test_multilingual_tokenization(text, tokens):
    assert multilingual_tokens(normalize_message(text)) == tokens
    assert make_features("word").tokenizer is None


def test_frozen_multilingual_baselines():
    assert keyword_label("ছাড় offer, OTP din!") == "smish"
    assert keyword_label("ক্যাশব্যাক!") == "promo"
    assert keyword_label("আপনার খাবার রেডি") == "normal"
    assert keyword_label("Pinoffering") == "normal"
    assert majority_label(["normal", "smish", "smish"]) == "smish"
    assert majority_label(["normal", "smish", "promo"]) == "normal"
    with pytest.raises(ValueError):
        majority_label(["spam"])


def test_multiclass_metrics_and_small_author_groups():
    frame = pd.DataFrame({
        "label": ["normal", "promo", "smish"], "source": ["English", "English", "CodeMix"],
    })
    predicted = ["normal", "normal", "smish"]
    report = multilingual_metrics(frame.label, predicted, [0.1, 0.2, 0.9])
    assert report["confusion_matrix"] == [[1, 0, 0], [1, 0, 0], [0, 0, 1]]
    assert report["accuracy"] == report["micro_f1"] == pytest.approx(2 / 3)
    assert report["macro_f1"] == pytest.approx((2 / 3 + 1) / 3)
    assert report["smish_average_precision"] == 1.0
    groups = language_metrics(frame, predicted, np.asarray([0.1, 0.2, 0.9]))
    assert groups["English"]["count"] == 2
    assert groups["CodeMix"]["interpret_with_caution"]
    assert groups["CodeMix"]["per_class"]["promo"]["support"] == 0
    assert groups["CodeMix"]["smish_average_precision"] is None
    with pytest.raises(ValueError, match="known multilingual labels"):
        multilingual_metrics(["ham"], ["normal"])


def test_sparse_training_only_vocabulary_and_independent_saved_pipelines(tmp_path):
    labels = [label for label in LABELS for _ in range(2)]
    first = ["তোমার খবর?", "তোমার খবর!", "ছাড় offer!", "ছাড় offer?", "pin din!", "pin din?"]
    second = ["meeting later", "meeting later!", "কম দামে", "কম দামে!", "send otp!", "send otp?"]
    primary = build_pipeline(candidate_grid()["nb_combined"]).fit(first, labels)
    secondary = build_pipeline(candidate_grid()["nb_combined"]).fit(second, labels)
    assert tuple(primary.classes_) == LABELS
    primary_features = primary.named_steps["features"]
    primary_vocab = primary_features.named_transformers["word"].vocabulary_
    secondary_vocab = secondary.named_steps["features"].named_transformers["word"].vocabulary_
    assert "খবর" in primary_vocab and "খবর" not in secondary_vocab
    assert "meeting" in secondary_vocab and "meeting" not in primary_vocab
    assert issparse(primary_features.transform(["validationonly"]))
    assert "validationonly" not in primary_vocab
    assert "validationonly" not in make_multilingual_features("word").fit(first).vocabulary_
    for name, pipeline in (("primary", primary), ("secondary", secondary)):
        path = tmp_path / f"{name}.joblib"
        joblib.dump(pipeline, path)
        restored = joblib.load(path)
        np.testing.assert_array_equal(restored.predict(first), pipeline.predict(first))
        np.testing.assert_allclose(restored.predict_proba(first), pipeline.predict_proba(first))


def test_evaluation_uses_only_text_and_keeps_validation_selection():
    frame = pd.DataFrame({
        "label": list(LABELS), "text_normalized": ["one", "two", "three"],
        "source": ["English", "Bengali", "CodeMix"], "template_group_id": ["x", "y", "z"],
    })

    class PredictionOnly:
        classes_ = LABELS

        def fit(self, *_):
            pytest.fail("Evaluation attempted to fit.")

        def fit_transform(self, *_):
            pytest.fail("Evaluation attempted to refit features.")

        def predict(self, messages):
            assert list(messages) == ["one", "two", "three"]
            return np.array(LABELS)

        def predict_proba(self, messages):
            assert list(messages) == ["one", "two", "three"]
            return np.eye(3)

    prior = [{"name": "nb_combined", "macro_f1": .8}, {"name": "keywords", "macro_f1": .7}]
    selected = choose_on_validation(prior)
    assert choose_on_validation([dict(name="first", macro_f1=.8), dict(name="second", macro_f1=.8)]) == "first"
    entries = [{"name": "nb_combined", "score_kind": "uncalibrated_smish_probability_output"}]
    rows = evaluate_bengali.evaluate_protocol(frame, entries, {"nb_combined": PredictionOnly()})
    assert rows[0]["macro_f1"] == 1.0
    assert rows[0]["name"] == selected
    assert choose_on_validation(prior) == selected


def test_wrong_bengali_artifact_hash_blocks_loading(tmp_path, monkeypatch):
    relative = "models/bengali_sms/primary/nb_word.joblib"
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    path.write_bytes(b"fictional invalid artifact")
    lock = {"comparison": {"primary": [{"name": "nb_word", "artifact": relative, "artifact_sha256": "0" * 64}]}}

    def unexpected_load(*_):
        pytest.fail("Loaded an artifact before hashing it.")

    monkeypatch.setattr(evaluate_bengali.joblib, "load", unexpected_load)
    with pytest.raises(ValueError, match="Locked artifact"):
        evaluate_bengali.load_pipelines(tmp_path, lock)
