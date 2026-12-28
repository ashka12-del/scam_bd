"""Six transparent contextual category suggestions, independent of ML labels."""

from src.analysis.message_rules import contextual_evidence, find_cues
from src.analysis.social_engineering import CREDENTIAL_TACTICS, detect_tactics


CATEGORY_RULES = (
    ("SC01", "sms_phishing", (("credential_action", "link"), ("threat", "account", "request", "link"))),
    ("SC02", "mobile_financial_scam", (("mfs", "credential_action"), ("mfs", "threat", "link"),
                                      ("mfs", "advance_action"), ("refund", "beneficiary", "credential_action"))),
    ("SC03", "online_shopping_scam", (("shop", "advance_action"),)),
    ("SC04", "job_recruitment_scam", (("job", "advance_action"),)),
    ("SC05", "lottery_prize_scam", (("reward", "advance_action"), ("reward", "winner", "claim", "link"))),
    ("SC06", "social_media_impersonation", (("social", "identity", "advance_action"),
                                          ("social", "identity", "credential_action"),
                                          ("social", "identity", "amount", "pay"))),
)


def suggest_categories(message: str, *, cues: dict | None = None, tactics: list[dict] | None = None) -> list[dict]:
    """Return independent hypotheses, each backed by original-message spans."""
    cues = find_cues(message) if cues is None else cues
    tactics = detect_tactics(message, cues=cues) if tactics is None else tactics
    combined = {**cues, "credential_action": [], "advance_action": []}
    for tactic in tactics:
        if tactic["label"] in CREDENTIAL_TACTICS:
            key = "credential_action"
        elif tactic["label"] == "advance_fee":
            key = "advance_action"
        else:
            continue
        start = min(span["start"] for span in tactic["evidence"])
        end = max(span["end"] for span in tactic["evidence"])
        combined[key].append({"cue": key, "start": start, "end": end, "text": message[start:end]})

    suggestions = []
    for rule_id, label, alternatives in CATEGORY_RULES:
        for required in alternatives:
            evidence = contextual_evidence(combined, required)
            if evidence:
                suggestions.append({"label": label, "rule_id": rule_id, "evidence": evidence})
                break
    return suggestions
