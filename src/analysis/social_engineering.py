"""Explainable tactic indicators grounded in literal message evidence."""

from src.analysis.message_rules import contextual_evidence, find_cues


_CONTEXT_RULES = (
    ("SE01", "urgency", (("urgent", "pay"), ("urgent", "request"), ("urgent", "threat"),
                         ("urgent", "fee"), ("urgent", "shop"), ("urgent", "job"), ("deadline", "request"))),
    ("SE02", "fear_or_threat", (("threat",),)),
    ("SE03", "time_pressure", (("deadline", "request"), ("deadline", "pay"), ("deadline", "threat"))),
    ("SE04", "authority_impersonation", (("identity", "request"), ("identity", "fee"), ("identity", "pay"),
                                         ("mfs", "threat", "request"), ("identity", "pin", "link"))),
    ("SE05", "reward_lure", (("reward", "winner"), ("reward", "claim"))),
    ("SE06", "advance_fee", (("fee", "pay"), ("fee", "amount", "beneficiary"))),
)
_CREDENTIAL_RULES = (
    ("SE07", "otp_request", "otp"),
    ("SE08", "pin_request", "pin"),
    ("SE09", "credential_request", "credential"),
)
CREDENTIAL_TACTICS = frozenset(label for _, label, _ in _CREDENTIAL_RULES)


def detect_tactics(message: str, *, cues: dict | None = None) -> list[dict]:
    """Detect cues and context; a detected tactic is evidence of wording only."""
    cues = find_cues(message) if cues is None else cues
    results = []
    for rule_id, label, alternatives in _CONTEXT_RULES:
        for required in alternatives:
            evidence = contextual_evidence(cues, required, window=140)
            if evidence:
                results.append({"label": label, "rule_id": rule_id, "evidence": evidence})
                break
    for rule_id, label, cue in _CREDENTIAL_RULES:
        evidence = contextual_evidence(cues, (cue, "request"), window=48, clause_text=message)
        if evidence:
            results.append({"label": label, "rule_id": rule_id, "evidence": evidence})
    return results
