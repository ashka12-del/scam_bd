"""Label-explicit aggregate metrics for binary text classification."""

from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

from src.ml.message_baselines import LABELS


def evaluate_labels(actual, predicted, spam_scores=None) -> dict:
    """Summarize predictions in ham/spam order and optionally score ranking."""
    actual, predicted = list(actual), list(predicted)
    if set(actual) != set(LABELS) or set(predicted) - set(LABELS):
        raise ValueError("Expected both ham and spam in reference labels and known predictions.")
    precision, recall, f1, support = precision_recall_fscore_support(
        actual, predicted, labels=LABELS, average=None, zero_division=0
    )
    return {
        "accuracy": float(accuracy_score(actual, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(actual, predicted)),
        "macro_f1": float(f1_score(actual, predicted, labels=LABELS, average="macro", zero_division=0)),
        "per_class": {
            label: {"precision": float(p), "recall": float(r), "f1": float(f), "support": int(n)}
            for label, p, r, f, n in zip(LABELS, precision, recall, f1, support, strict=True)
        },
        "confusion_matrix": confusion_matrix(actual, predicted, labels=LABELS).tolist(),
        "average_precision": (
            None if spam_scores is None else float(average_precision_score(
                [label == "spam" for label in actual], spam_scores
            ))
        ),
    }
