"""Reusable message analysis entry point for local callers."""

from pathlib import Path
import unicodedata

from src.analysis.message_rules import find_cues
from src.analysis.scam_categories import suggest_categories
from src.analysis.social_engineering import detect_tactics
from src.ml.message_inference import APPROVED, PROJECT_ROOT, assess_model
from src.preprocessing.text_preprocessing import classify_script, normalize_text

MAX_MESSAGE_CHARS = 5000
LIMITATIONS = (
    "The primary model predicts corpus labels: normal, promo, or smish.",
    "Script composition describes characters. English and Banglish can both use Latin script.",
    "SVM margins and Naive Bayes outputs are uncalibrated outputs for separate label systems.",
    "Category and tactic matches describe message wording and cannot establish fraud, identity, or ownership.",
    "A missing rule match can reflect unseen wording, an unsupported language, or incomplete evidence.",
)


def script_composition(message: str) -> dict:
    counts = {"bengali_letters": 0, "latin_letters": 0, "other_letters": 0}
    for char in message:
        if not char.isalpha():
            continue
        name = unicodedata.name(char, "")
        if name.startswith("BENGALI "):
            counts["bengali_letters"] += 1
        elif name.startswith("LATIN "):
            counts["latin_letters"] += 1
        else:
            counts["other_letters"] += 1
    return {"coarse_type": classify_script(message), **counts}


def _not_scored(kind: str, reason: str) -> dict:
    return {
        "status": "abstained", "reason": reason, "model_id": APPROVED[kind]["id"],
        "artifact_sha256": None, "label": None, "scores": None,
        "score_kind": APPROVED[kind]["score_kind"],
    }


def analyze_message(
    message: object, *, include_english: bool = False, model_root: Path = PROJECT_ROOT,
) -> dict:
    """Return local JSON-compatible analysis; treat message content as untrusted text."""
    size = len(message) if isinstance(message, str) else None
    result = {
        "status": "invalid", "input_validation": {"valid": False, "reason": None,
                                                  "character_count": size, "limit": MAX_MESSAGE_CHARS},
        "original_evidence": None, "normalized_model_input": None, "script": None,
        "primary": _not_scored("multilingual", "invalid_input"), "english_spam": None,
        "category_status": "unknown", "category_suggestions": [], "tactics": [],
        "warnings": [], "limitations": list(LIMITATIONS),
        "uncertainty": {"label_assessment": "abstained", "category_assessment": "unknown"},
    }
    reason = None
    if not isinstance(message, str):
        reason = "expected_string"
    elif size > MAX_MESSAGE_CHARS:
        reason = "message_too_long"
    elif not isinstance(include_english, bool):
        reason = "expected_boolean_routing_option"
    if reason is None:
        normalized = normalize_text(message)
        if not normalized:
            reason = "empty_message"
    if reason is not None:
        result["input_validation"]["reason"] = reason
        return result

    script = script_composition(normalized)
    result.update({
        "input_validation": {**result["input_validation"], "valid": True},
        "original_evidence": {"message": message, "span_offsets": "Python code points, end exclusive"},
        "normalized_model_input": normalized, "script": script,
    })
    if not (script["bengali_letters"] or script["latin_letters"]):
        result.update(status="abstained", primary=_not_scored("multilingual", "unsupported_or_no_letter_script"))
        if include_english:
            result["english_spam"] = _not_scored("english", "unsupported_or_no_letter_script")
        return result
    if script["other_letters"]:
        result["warnings"].append("additional_script_outside_target_corpus")

    primary = assess_model("multilingual", normalized, model_root)
    result["primary"] = primary
    if include_english:
        if script["bengali_letters"] or script["other_letters"]:
            result["english_spam"] = _not_scored("english", "english_route_requires_latin_only_input")
        else:
            result["english_spam"] = assess_model("english", normalized, model_root)
            result["warnings"].append("english_route_explicitly_requested_language_unverified")
    cues = find_cues(message)
    tactics = detect_tactics(message, cues=cues)
    categories = suggest_categories(message, cues=cues, tactics=tactics)
    requested = [primary, result["english_spam"]] if include_english else [primary]
    result["warnings"].extend(route["reason"] for route in requested if route["status"] != "ok")
    result.update(
        status="partial" if any(route["status"] != "ok" for route in requested) else "ok",
        category_status="suggested" if categories else "unknown",
        category_suggestions=categories,
        tactics=tactics,
        uncertainty={
            "label_assessment": "uncalibrated_model_output" if primary["status"] == "ok" else "abstained",
            "category_assessment": "rule_hypotheses" if categories else "unknown",
        },
    )
    return result
