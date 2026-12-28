"""Text-only features, frozen rule baselines and three-class metrics."""

from collections import Counter
import unicodedata

import numpy as np
from sklearn.metrics import (
    accuracy_score, average_precision_score, confusion_matrix, matthews_corrcoef,
    precision_recall_fscore_support,
)
from threadpoolctl import threadpool_limits
from time import perf_counter

from src.ml.text_features import make_features, normalize_message

LABELS = ("normal", "promo", "smish")
KEYWORDS = {
    "smish": (
        "share otp", "send otp", "verify your account", "account suspended",
        "ওটিপি দিন", "পিন দিন", "অ্যাকাউন্ট বন্ধ", "otp din", "pin din", "account bondho", "verify korun",
    ),
    "promo": ("discount", "cashback", "special offer", "ছাড়", "অফার", "ক্যাশব্যাক", "chhar", "offer"),
}
BASELINE_CONFIG = {
    "keywords": KEYWORDS, "priority": ("smish", "promo"), "default_label": "normal",
    "matching": "Contiguous whole tokens after shared Unicode NFC, whitespace cleanup and lowercase.",
    "majority_tie_order": LABELS,
}


def multilingual_tokens(text: str) -> list[str]:
    """Keep Unicode letters, numbers and marks together, keeping punctuation as tokens."""
    tokens, word = [], []
    for char in text:
        if unicodedata.category(char)[0] in "LMN" or char == "_":
            word.append(char)
            continue
        if word:
            tokens.append("".join(word))
            word.clear()
        if not char.isspace():
            tokens.append(char)
    if word:
        tokens.append("".join(word))
    return tokens


def make_multilingual_features(kind: str):
    features = make_features(kind)
    if kind == "word":
        features.set_params(tokenizer=multilingual_tokens, token_pattern=None)
    elif kind == "combined":
        features.set_params(word__tokenizer=multilingual_tokens, word__token_pattern=None)
    return features


def majority_label(training_labels) -> str:
    counts = Counter(training_labels)
    if not counts or set(counts) - set(LABELS):
        raise ValueError("Expected known multilingual labels in training.")
    return max(LABELS, key=counts.__getitem__)


_RULES = {
    label: tuple(" ".join(multilingual_tokens(normalize_message(phrase))) for phrase in phrases)
    for label, phrases in KEYWORDS.items()
}


def keyword_label(message: str) -> str:
    tokens = " " + " ".join(multilingual_tokens(normalize_message(message))) + " "
    for label in BASELINE_CONFIG["priority"]:
        if any(f" {phrase} " in tokens for phrase in _RULES[label]):
            return label
    return BASELINE_CONFIG["default_label"]


def multilingual_metrics(actual, predicted, scores=None) -> dict:
    """Use fixed label order, including zero-support labels in subgroup tables."""
    actual, predicted = np.asarray(actual), np.asarray(predicted)
    if not len(actual) or (set(actual) | set(predicted)) - set(LABELS):
        raise ValueError("Expected nonempty reference and known multilingual labels.")
    precision, recall, f1, support = precision_recall_fscore_support(
        actual, predicted, labels=LABELS, average=None, zero_division=0,
    )
    matrix = confusion_matrix(actual, predicted, labels=LABELS)
    accuracy = float(accuracy_score(actual, predicted))
    positive = actual == "smish"
    return {
        "count": len(actual),
        "accuracy": accuracy,
        "balanced_accuracy": float(np.mean(recall[support > 0])),
        "macro_precision": float(precision.mean()),
        "macro_recall": float(recall.mean()),
        "macro_f1": float(f1.mean()),
        "micro_f1": accuracy,
        "weighted_f1": float(np.average(f1, weights=support)),
        "mcc": float(matthews_corrcoef(actual, predicted)),
        "smish_average_precision": (
            None if scores is None or not positive.any() or positive.all()
            else float(average_precision_score(positive, scores))
        ),
        "per_class": {
            label: {"precision": float(p), "recall": float(r), "f1": float(f), "support": int(n)}
            for label, p, r, f, n in zip(LABELS, precision, recall, f1, support, strict=True)
        },
        "confusion_matrix": matrix.tolist(),
        "smish_false_positives": int(matrix[:2, 2].sum()),
        "smish_false_negatives": int(matrix[2, :2].sum()),
    }


def language_metrics(frame, predicted, scores=None) -> dict:
    predicted = np.asarray(predicted)
    return {
        tag: _language_slice(frame, predicted, scores, tag)
        for tag in sorted(frame["source"].unique())
    }


def _language_slice(frame, predicted, scores, tag) -> dict:
    mask = frame["source"].eq(tag).to_numpy(dtype=bool)
    result = multilingual_metrics(frame.loc[mask, "label"], predicted[mask], None if scores is None else np.asarray(scores)[mask])
    result["low_support_labels"] = [label for label, stats in result["per_class"].items() if stats["support"] < 10]
    result["interpret_with_caution"] = result["count"] < 30 or bool(result["low_support_labels"])
    return result


def score_frame(frame, *, pipeline=None, baseline=None, constant=None) -> dict:
    """Evaluate text only. Metadata becomes available to metrics after prediction."""
    text = frame["text_normalized"]
    scores, score_kind = None, None
    with threadpool_limits(limits=1):
        start = perf_counter()
        if pipeline is not None:
            predicted = pipeline.predict(text)
        elif baseline == "majority" and constant in LABELS:
            predicted = [constant] * len(text)
        elif baseline == "keywords":
            predicted = [keyword_label(message) for message in text]
        else:
            raise ValueError("Expected a fitted pipeline or frozen baseline.")
        elapsed = perf_counter() - start
        if pipeline is not None:
            smish_index = list(pipeline.classes_).index("smish")
            if hasattr(pipeline, "predict_proba"):
                scores = pipeline.predict_proba(text)[:, smish_index]
                score_kind = "uncalibrated_smish_probability_output"
            elif hasattr(pipeline, "decision_function"):
                scores = pipeline.decision_function(text)[:, smish_index]
                score_kind = "smish_one_vs_rest_decision_margin"
    return {
        **multilingual_metrics(frame["label"], predicted, scores),
        "language_groups": language_metrics(frame, predicted, scores),
        "prediction_seconds": elapsed,
        "prediction_ms_per_message": 1000 * elapsed / len(text),
        "score_kind": score_kind,
    }
