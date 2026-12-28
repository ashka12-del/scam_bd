"""Conservative multilingual text normalization and leakage-check helpers."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path
from typing import Iterable

_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
_WHITESPACE_RE = re.compile(r"\s+")
_BENGALI_SCRIPT_RE = re.compile(r"[\u0980-\u09FF]")
_LATIN_SCRIPT_RE = re.compile(r"[A-Za-z]")
_DIGIT_RE = re.compile(r"\d+")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)


def normalize_text(text: str | None) -> str:
    """Apply conservative Unicode NFC and whitespace normalization.

    Preserves Bengali script, Banglish/English letters, URLs, phone numbers,
    punctuation, currency symbols, and scam-related wording.
    """
    if text is None:
        return ""
    cleaned = unicodedata.normalize("NFC", str(text))
    cleaned = _ZERO_WIDTH_RE.sub("", cleaned)
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def mask_template_skeleton(text: str) -> str:
    """Build a coarse template skeleton by masking URLs and digits for leakage auditing."""
    norm = normalize_text(text).lower()
    norm = _URL_RE.sub("<url>", norm)
    norm = _DIGIT_RE.sub("<num>", norm)
    return norm


def classify_script(text: str) -> str:
    """Classify text by Unicode script presence (exploratory, not language ground truth)."""
    has_bn = bool(_BENGALI_SCRIPT_RE.search(text))
    has_lat = bool(_LATIN_SCRIPT_RE.search(text))
    if has_bn and has_lat:
        return "code_mixed_scripts"
    if has_bn:
        return "bengali_only"
    if has_lat:
        return "latin_only"
    return "other"


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file in streaming chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_split_text_overlap(
    train_texts: Iterable[str],
    val_texts: Iterable[str],
    test_texts: Iterable[str],
) -> dict[str, int]:
    """Return exact text overlap counts across train, validation, and test splits."""
    tr = set(train_texts)
    va = set(val_texts)
    te = set(test_texts)
    return {
        "train_val_overlap": len(tr & va),
        "train_test_overlap": len(tr & te),
        "val_test_overlap": len(va & te),
    }
