"""Unit tests for conservative multilingual text normalization and leakage helpers."""

from src.preprocessing.text_preprocessing import (
    check_split_text_overlap,
    classify_script,
    mask_template_skeleton,
    normalize_text,
)


def test_english_text_and_url_punctuation_preserved() -> None:
    msg = "  Urgent!  Verify   your account at https://example.com/login?id=42  now!!  "
    out = normalize_text(msg)
    assert out == "Urgent! Verify your account at https://example.com/login?id=42 now!!"


def test_bengali_unicode_and_codemix_preserved() -> None:
    bn = "আপনার\u200b বিকাশ অ্যাকাউন্ট   বন্ধ হবে!  Tk 5000 পাঠান।"
    out = normalize_text(bn)
    assert "বিকাশ" in out
    assert "Tk 5000" in out
    assert "\u200b" not in out
    assert classify_script(out) == "code_mixed_scripts"


def test_banglish_script_classification() -> None:
    banglish = "Apnar account verify korte 01700000000 e call korun"
    out = normalize_text(banglish)
    assert out == banglish
    assert classify_script(out) == "latin_only"


def test_empty_and_none_input_handling() -> None:
    assert normalize_text(None) == ""
    assert normalize_text("   \t\n  ") == ""


def test_bengali_digits_combining_marks_and_zero_width_characters() -> None:
    text = "  \ufeffPay\u200d  ড় \u200c১২৩\u200b টাকা  "
    assert normalize_text(text) == "Pay ড় ১২৩ টাকা"
    assert normalize_text("Pay ড\u09bc ১২৩ টাকা") == normalize_text(text)
    assert classify_script(normalize_text(text)) == "code_mixed_scripts"
    assert mask_template_skeleton(text) == "pay ড় <num> টাকা"


def test_template_skeleton_and_overlap_check() -> None:
    s1 = mask_template_skeleton("Send 500 Tk to https://example.com/a")
    s2 = mask_template_skeleton("Send 999 Tk to https://example.org/b")
    assert s1 == s2
    overlap = check_split_text_overlap(["a", "b"], ["b", "c"], ["d"])
    assert overlap == {"train_val_overlap": 1, "train_test_overlap": 0, "val_test_overlap": 0}
