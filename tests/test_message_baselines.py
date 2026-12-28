import pytest

from src.ml.message_baselines import keyword_label, majority_label


def test_majority_is_learned_and_ties_are_deterministic():
    assert majority_label(["spam", "spam", "ham"]) == "spam"
    assert majority_label(["spam", "ham"]) == "ham"
    with pytest.raises(ValueError):
        majority_label([])
    with pytest.raises(ValueError):
        majority_label(["scam"])


def test_keyword_matches_case_and_word_boundaries():
    assert keyword_label("  CALL   NOW! ") == "spam"
    assert keyword_label("We are carefree.") == "ham"
    assert keyword_label("") == "ham"
    with pytest.raises(TypeError):
        keyword_label(None)
