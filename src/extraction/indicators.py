"""Extract passive indicator candidates and preserve each original occurrence."""

import re

from src.extraction.normalization import (
    AMOUNT_RE, BENGALI_DIGITS, EMAIL_RE, HANDLE_RE, PHONE_RE, SYMBOLIC_PAYMENT, SYMBOLIC_PHONE,
    normalize_amount, normalize_email, normalize_handle, normalize_payment, normalize_phone, normalize_url,
)
from src.extraction.roles import explicit_provider, identify_role, platform_for_handle
from src.preprocessing.text_preprocessing import normalize_text

MAX_EVIDENCE_CHARS = 10000
_URL = re.compile(r"(?<![\w@])(?:https?://|www\.)[^\s<>\"'।]+", re.I)
_DOMAIN = re.compile(r"(?<![\w.@:/-])(?:[^\W_](?:[\w-]*[^\W_])?\.)+[^\W_]{2,}(?![\w@.-])", re.UNICODE)
_TX = re.compile(
    r"(?<!\w)(?:trx\s*id|txn\s*(?:id)?|transaction\s+(?:id|reference)|"
    r"ট্রানজেকশন\s*আইডি|লেনদেন\s*(?:আইডি|নম্বর))\s*[:#=\-]?\s*"
    r"(?P<value>[A-Za-z0-9][A-Za-z0-9_-]{5,31})(?![\w-])", re.I,
)
_REFERENCE = re.compile(r"(?<![\w-])REF-[A-Z]+-[0-9]{3,}(?![\w-])")


def _fixture_matches(pattern: re.Pattern, text: str):
    """Apply boundaries without changing the anchored validators."""
    for match in pattern.finditer(text):
        start, end = match.span()
        if start and (text[start - 1].isalnum() or text[start - 1] in "_-"):
            continue
        if end < len(text) and (text[end].isalnum() or text[end] in "_-"):
            continue
        yield match


def _url_end(text: str, start: int, end: int) -> int:
    while end > start and text[end - 1] in ".,;:!?)]}":
        terminal = text[end - 1]
        opener = {")": "(", "]": "[", "}": "{"}.get(terminal)
        if opener and text[start:end].count(terminal) <= text[start:end].count(opener):
            break
        end -= 1
    return end


def _scan_field(text: str, field: str, platform: str | None, synthetic_mode: bool) -> list[dict]:
    rows, occupied = [], []

    def free(start, end):
        return all(end <= a or start >= b for a, b in occupied)

    def emit(kind, value, start, end, method, *, comparison_key=None, currency=None,
             userinfo=False, claim=True):
        if not value or end <= start:
            return None
        role, rule, left, right = identify_role(kind, text, start, end)
        context = normalize_text(text[left:right]).casefold()
        if kind == "phone" and role == "requested_payment_receiver":
            kind = "payment_id"
        provider = explicit_provider(context) if kind == "payment_id" else None
        resolved_platform = platform_for_handle(context, platform) if kind == "social_handle" else None
        scope = (provider or "") if kind == "payment_id" else (resolved_platform or "")
        warnings = []
        if role == "unknown":
            warnings.append("role_uncertain")
        if kind == "social_handle" and resolved_platform is None:
            warnings.append("platform_uncertain")
        if userinfo:
            warnings.append("url_may_contain_sensitive_values")
        row = {
            "indicator_type": kind, "raw_value": text[start:end], "normalized_value": value,
            "scope": scope, "provider": provider, "platform": resolved_platform, "currency": currency,
            "comparison_key": comparison_key, "contextual_role": role, "source_field": field,
            "start": start, "end": end, "supporting_evidence": {"start": left, "end": right, "text": text[left:right]},
            "extraction_method": method, "matched_rule_id": rule, "warnings": warnings,
        }
        rows.append(row)
        if claim:
            occupied.append((start, end))
        return row

    def add_url(start, end):
        if not free(start, end):
            return
        parsed = normalize_url(text[start:end])
        if not parsed:
            return
        emit("url", parsed["normalized_value"], start, end, "passive_url",
             comparison_key=parsed["comparison_key"], userinfo=parsed["has_userinfo"])
        host_port = parsed["authority"].rsplit("@", 1)[-1]
        authority_offset = len(parsed["authority"]) - len(host_port)
        host_start = start + parsed["authority_start"] + authority_offset
        if host_port.startswith("["):
            host_start += 1
            raw_host = host_port[1:host_port.index("]")]
        else:
            raw_host = host_port.split(":", 1)[0].removesuffix(".")
        host_end = host_start + len(raw_host)
        emit("hostname", parsed["hostname"], host_start, host_end, "url_authority", claim=False)
        if parsed["registered_domain"]:
            # A suffix-derived domain is a suffix of the raw hostname's labels.
            label_count = parsed["registered_domain"].count(".") + 1
            domain_tail = ".".join(raw_host.split(".")[-label_count:])
            emit("registered_domain", parsed["registered_domain"], host_end - len(domain_tail), host_end,
                 "offline_public_suffix", claim=False)

    if field == "submitted_url" and text.strip():
        add_url(len(text) - len(text.lstrip()), len(text.rstrip()))
        return rows

    for match in _URL.finditer(text):
        add_url(match.start(), _url_end(text, match.start(), match.end()))
    for match in EMAIL_RE.finditer(text):
        if free(*match.span()):
            emit("email", normalize_email(match.group()), *match.span(), "email_pattern")
    digits_text = text.translate(BENGALI_DIGITS)  # One code point in, one out.
    for match in _TX.finditer(digits_text):
        if free(*match.span("value")):
            emit("transaction_id", match["value"], *match.span("value"), "transaction_label_pattern")
    if synthetic_mode:
        for kind, pattern in (("payment_id", SYMBOLIC_PAYMENT), ("phone", SYMBOLIC_PHONE), ("reference_id", _REFERENCE)):
            for match in _fixture_matches(pattern, text):
                if free(*match.span()):
                    emit(kind, match.group().upper(), *match.span(), "synthetic_fixture_pattern")
    for match in PHONE_RE.finditer(digits_text):
        if free(*match.span()):
            emit("phone", normalize_phone(match.group()), *match.span(), "bangladesh_mobile_pattern")
    for match in AMOUNT_RE.finditer(digits_text):
        if free(*match.span()) and (amount := normalize_amount(match.group())):
            emit("amount", amount[0], *match.span(), "currency_amount_pattern", currency=amount[1])
    for match in HANDLE_RE.finditer(text):
        if free(*match.span()):
            emit("social_handle", normalize_handle(match.group()), *match.span(), "handle_pattern")
    for match in _DOMAIN.finditer(text):
        if free(*match.span()):
            parsed = normalize_url(match.group())
            if not parsed:
                continue
            registered = parsed["registered_domain"]
            if registered or (synthetic_mode and parsed["hostname"].endswith(".example")):
                emit("hostname", parsed["hostname"], *match.span(), "text_hostname")
                if registered:
                    tail = ".".join(match.group().split(".")[-(registered.count(".") + 1):])
                    emit("registered_domain", registered, match.end() - len(tail), match.end(),
                         "offline_public_suffix", claim=False)
    return rows


def extract_indicators(
    original_message: str | None = None, *, submitted_url: str | None = None,
    incident_description: str | None = None, source_platform: str | None = None,
    synthetic_mode: bool = False,
) -> dict:
    """Group exact canonical keys while preserving distinct original spans."""
    if not isinstance(synthetic_mode, bool):
        raise TypeError("synthetic_mode must be a boolean.")
    if source_platform is not None and not isinstance(source_platform, str):
        raise TypeError("source_platform must be text or None.")
    fields = {"original_message": original_message, "submitted_url": submitted_url,
              "incident_description": incident_description}
    canonical = {}
    total = 0
    for field, text in fields.items():
        if text is None:
            continue
        if not isinstance(text, str):
            raise TypeError(f"{field} must be text or None.")
        if len(text) > MAX_EVIDENCE_CHARS:
            raise ValueError(f"{field} exceeds the evidence length limit.")
        rows = _scan_field(text, field, source_platform, synthetic_mode)
        for row in sorted(rows, key=lambda r: (r["start"], r["end"], r["indicator_type"])):
            key = tuple(row[name] for name in ("indicator_type", "normalized_value", "scope"))
            grouped = canonical.setdefault(key, {
                "indicator_type": key[0], "normalized_value": key[1], "scope": key[2],
                "provider": row["provider"], "platform": row["platform"], "occurrences": [],
            })
            grouped["occurrences"].append(row)
            total += 1
    return {"synthetic_mode": synthetic_mode, "canonical_count": len(canonical),
            "occurrence_count": total, "indicators": list(canonical.values())}
