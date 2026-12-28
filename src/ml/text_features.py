"""Training-only TF-IDF feature builders for English SMS."""

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion

from src.preprocessing.text_preprocessing import normalize_text


def normalize_message(message: str) -> str:
    """Accept text, including blank text, and reject non-string input."""
    if not isinstance(message, str):
        raise TypeError("SMS input must be a string.")
    return normalize_text(message).lower()


def make_features(kind: str) -> TfidfVectorizer | FeatureUnion:
    """Return an unfitted word, character, or combined sparse transformer."""
    word = TfidfVectorizer(
        preprocessor=normalize_message,
        token_pattern=r"(?u)\b\w+\b|[^\w\s]",
        ngram_range=(1, 2),
        min_df=2,
        max_features=8000,
        sublinear_tf=True,
    )
    char = TfidfVectorizer(
        preprocessor=normalize_message,
        analyzer="char",
        ngram_range=(3, 5),
        min_df=2,
        max_features=12000,
        sublinear_tf=True,
    )
    if kind == "word":
        return word
    if kind == "char":
        return char
    if kind == "combined":
        return FeatureUnion([("word", word), ("char", char)])
    raise ValueError(f"Unknown feature configuration: {kind}")
