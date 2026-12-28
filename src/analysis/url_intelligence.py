"""Public URL intelligence based on passive text and an approved local classifier."""

from pathlib import Path

from src.ml.message_inference import PROJECT_ROOT
from src.ml.url_features import (
    BASE_FEATURES, MAX_URL_CHARS, InvalidURL, PassiveURL, feature_vector, keyword_matches, parse_url,
)
from src.ml.url_inference import MODEL_ID, classify_url

_LIMITATIONS = (
    "Only URL text was analyzed. Website content, ownership, redirects and reputation were not checked.",
    "An HTTPS scheme describes a transport choice, not the legitimacy of a website.",
    "Structural observations are clues. The PhiUSIIL label and uncalibrated model scores do not verify website safety.",
    "Unfamiliar URL patterns, changing phishing tactics and collection differences can reduce accuracy.",
)


def structural_observations(parsed: PassiveURL, features: dict) -> list[dict]:
    """Return evidence about the string, without a risk score or causal claim."""
    result = []
    if parsed.ip_version:
        result.append({"kind": "ip_hostname", "evidence": {"hostname": parsed.hostname, "ip_version": parsed.ip_version}})
    if features["body_length"] > 200:
        result.append({"kind": "long_url_body", "evidence": {"code_points": features["body_length"], "display_cutoff": 200}})
    if parsed.subdomain_count > 3:
        result.append({"kind": "deep_subdomain_nesting", "evidence": {"label_count": parsed.subdomain_count}})
    if features["percent_encoded_count"]:
        result.append({"kind": "percent_encoding", "evidence": {"count": features["percent_encoded_count"]}})
    if parsed.has_userinfo:
        result.append({"kind": "authority_has_userinfo", "evidence": {"present": True, "hostname": parsed.hostname}})
    if terms := keyword_matches(parsed):
        result.append({"kind": "keyword_substrings", "evidence": {"terms": terms}})
    if features["hostname_has_punycode"]:
        result.append({"kind": "punycode_label", "evidence": {"hostname": parsed.hostname}})
    return result


def analyze_url(url: object, *, model_root: Path = PROJECT_ROOT) -> dict:
    """Return JSON-safe validation, passive observations, and optional inference."""
    result = {
        "status": "abstained",
        "validation": {"valid": False, "reason": None, "maximum_scheme_free_code_points": MAX_URL_CHARS},
        "original_url": url if isinstance(url, str) and len(url) <= MAX_URL_CHARS + 8 else None,
        "parsed": None, "features": None, "observations": [], "warnings": [],
        "prediction": {
            "status": "abstained", "reason": "invalid_input", "model_id": MODEL_ID,
            "label": None, "label_name": None, "scores": None, "artifact_sha256": None,
            "score_kind": "uncalibrated_random_forest_class_output",
        },
        "limitations": list(_LIMITATIONS),
    }
    try:
        parsed = parse_url(url)
    except InvalidURL as error:
        result["validation"]["reason"] = str(error)
        return result
    features = dict(zip(BASE_FEATURES, feature_vector(parsed), strict=True))
    prediction = classify_url(parsed, model_root)
    result.update({
        "status": prediction["status"],
        "validation": {**result["validation"], "valid": True},
        "parsed": {
            "scheme": parsed.scheme or None, "hostname": parsed.hostname,
            "registered_domain": parsed.registered_domain, "public_suffix": parsed.public_suffix or None,
            "subdomain_count": parsed.subdomain_count, "port": parsed.port, "ip_version": parsed.ip_version,
        },
        "features": features, "observations": structural_observations(parsed, features),
        "prediction": prediction,
    })
    if not parsed.public_suffix and not parsed.ip_version:
        result["warnings"].append("no_recognized_public_suffix_hostname_used_as_fallback")
    if parsed.has_userinfo:
        result["warnings"].append("original_url_may_contain_credentials_do_not_log")
    if prediction["reason"]:
        result["warnings"].append(prediction["reason"])
    return result
