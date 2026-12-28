"""Historical indicator search and a conservative pre-payment checker."""

import sqlite3

from src.extraction.normalization import (
    PROVIDERS, SUPPORTED_PLATFORMS, normalize_email, normalize_handle, normalize_payment,
    normalize_phone, normalize_url,
)
from src.storage.repositories import lookup_normalized


def _lookup_key(
    kind: str, value: str, *, scope: str | None, synthetic_mode: bool,
) -> tuple[str | None, str | None]:
    if not isinstance(value, str) or not value.strip() or len(value) > 8200:
        return None, None
    if scope is not None and not isinstance(scope, str):
        return None, None
    if kind == "phone":
        return normalize_phone(value, synthetic_mode=synthetic_mode), None
    if kind == "payment_id":
        provider = PROVIDERS.get(scope.strip().casefold()) if scope is not None else None
        if scope is not None and provider is None:
            return None, None
        return normalize_payment(value, synthetic_mode=synthetic_mode), provider
    if kind in {"url", "hostname", "registered_domain"}:
        parsed = normalize_url(value)
        key = "normalized_value" if kind == "url" else kind
        return parsed[key] if parsed else None, None
    if kind == "email":
        return normalize_email(value), None
    if kind == "social_handle":
        platform = scope.strip().casefold() if scope else ""
        platform = "x" if platform == "twitter" else platform
        return (normalize_handle(value), platform) if platform in SUPPORTED_PLATFORMS else (None, None)
    raise ValueError("Unsupported historical indicator type.")


def search_indicator(
    connection: sqlite3.Connection, kind: str, value: str, *, scope: str | None = None,
    data_origin: str | None = None, verification_status: str | None = None,
    synthetic_mode: bool = False, limit: int = 50,
) -> dict:
    """Find exact normalized matches without returning the searched identifier."""
    if type(synthetic_mode) is not bool:
        raise TypeError("synthetic_mode must be a boolean.")
    normalized, normalized_scope = _lookup_key(kind, value, scope=scope, synthetic_mode=synthetic_mode)
    if normalized is None:
        return {"status": "invalid_query", "indicator_type": kind, "history": None}
    kinds = ("phone", "payment_id") if kind == "phone" else (kind,)
    history = lookup_normalized(
        connection, kinds, normalized, scope=normalized_scope, data_origin=data_origin,
        verification_status=verification_status, limit=limit,
    )
    return {"status": "ok", "indicator_type": kind, "history": history}


def pre_payment_check(
    connection: sqlite3.Connection, kind: str, value: str, *,
    include_synthetic: bool = False, limit: int = 50,
) -> dict:
    """Look up prior allegations without interpreting matches as a payment verdict."""
    if kind not in {"phone", "payment_id", "url"}:
        raise ValueError("Pre-payment lookup accepts phone, payment_id or url.")
    if type(include_synthetic) is not bool:
        raise TypeError("include_synthetic must be a boolean.")
    normalized, _ = _lookup_key(kind, value, scope=None, synthetic_mode=include_synthetic)
    notes = [
        "A historical match is not proof of fraud or criminal ownership.",
        "No match does not establish safety.",
        "Synthetic matches are fictional test records, not real-world reports.",
        "Confirm payment instructions through an independently trusted contact before sending money.",
    ]
    if normalized is None:
        return {"status": "invalid_query", "history": None, "guidance": notes}
    kinds = ("phone", "payment_id") if kind in {"phone", "payment_id"} else ("url",)
    history = lookup_normalized(connection, kinds, normalized, exclude_synthetic=not include_synthetic, limit=limit)
    return {"status": "match_found" if history["distinct_report_count"] else "no_match",
            "history": history, "guidance": notes}
