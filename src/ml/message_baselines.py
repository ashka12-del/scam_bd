"""Simple references for the English spam/ham benchmark."""

import re
from collections import Counter
from collections.abc import Iterable

from src.ml.text_features import normalize_message

LABELS = ("ham", "spam")

# Frozen before scoring validation. Matches whole words or phrases.
KEYWORDS = ("free", "winner", "claim", "prize", "cash", "urgent", "call now", "text stop")
_KEYWORD_RULE = re.compile(r"\b(?:" + "|".join(map(re.escape, KEYWORDS)) + r")\b")


def majority_label(training_labels: Iterable[str]) -> str:
    counts = Counter(training_labels)
    if not counts or set(counts) - set(LABELS):
        raise ValueError("Training labels must contain ham or spam.")
    return max(LABELS, key=lambda label: counts[label])


def keyword_label(message: str) -> str:
    return "spam" if _KEYWORD_RULE.search(normalize_message(message)) else "ham"
