"""Shared display labels and origin-scoped navigation for the Streamlit app."""

from datetime import datetime, timezone

import streamlit as st

PAGES = {
    "overview": "Overview",
    "analyze": "Scam Analyzer",
    "verify": "Verify Before Paying",
    "investigate": "Investigation Center",
    "campaign": "Campaign Intelligence",
    "evaluate": "Model Performance",
}

_LABELS = {
    "url": "Full URL", "payment_id": "Payment ID", "reference_id": "Reference ID",
    "requested_payment_receiver": "Requested payment recipient",
    "reported_caller": "Caller named in the report",
    "suspicious_link": "Link in the reported request",
    "victim_or_reporter_contact": "Victim or reporter contact",
    "customer_support_contact": "Customer support contact",
    "unknown": "Role unclear", "original_message": "Message",
    "incident_description": "Incident description", "submitted_url": "Submitted URL",
    "unverified_synthetic_fixture": "Unverified fictional report",
    "url_deployment_abstained": "URL classifier withheld a verdict",
    "sms_phishing": "Phishing by text message",
    "smish": "Possible phishing message", "promo": "Promotional message", "normal": "Ordinary message pattern",
    "otp_harvesting": "Request for a one-time code", "pin_harvesting": "Request for a PIN",
    "authority_impersonation": "Claims to represent an authority",
}


def label(value: str | None) -> str:
    if not value:
        return "Unavailable"
    return _LABELS.get(value, value.replace("_", " ").capitalize())


def date_label(value: str | None) -> str:
    if not value:
        return "Unavailable"
    return datetime.fromisoformat(value).astimezone(timezone.utc).strftime("%d %b %Y, %H:%M UTC")


def navigate(section: str, origin: str | None = None, **context) -> None:
    """Apply a handoff before Streamlit rebuilds the destination widgets."""
    if origin is not None:
        for field, value in context.items():
            st.session_state[f"{origin}_{field}"] = value
    st.session_state["navigation"] = section
