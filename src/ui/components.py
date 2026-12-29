"""Shared, offline presentation components for the investigation workspace."""

from html import escape

import streamlit as st

from src.ui.presentation import PAGES


PAGE_ICONS = {
    "overview": "space_dashboard",
    "analyze": "document_scanner",
    "verify": "verified_user",
    "investigate": "hub",
    "campaign": "workspaces",
    "evaluate": "monitoring",
}

PAGE_SUBTITLES = {
    "overview": "See the whole investigation picture before you open a case.",
    "analyze": "Paste a suspicious message and preview evidence before saving it.",
    "verify": "Check a payment number, link, or identifier before you send money.",
    "investigate": "Follow shared evidence between reports without overstating what it proves.",
    "campaign": "Review candidate groups formed only from strong shared evidence.",
    "evaluate": "Inspect saved model results, limits, and deployment decisions.",
}


def navigation_label(section: str) -> str:
    return f":material/{PAGE_ICONS[section]}: {PAGES[section]}"


def workspace_brand() -> None:
    st.html(
        '<div class="ops-brand"><span class="ops-brand-mark" aria-hidden="true">'
        '<i></i><i></i><i></i></span><span><strong>ScamGraph<span class="ops-brand-bd"> BD</span></strong>'
        '<small>Scam intelligence for Bangladesh</small></span></div>'
    )


def workspace_header(origin: str, page: str, *, connected: bool = False) -> None:
    workspace = "Fictional workspace" if origin == "synthetic" else "Private local workspace"
    health = "Saved evaluations" if page == "evaluate" else ("Workspace open" if connected else "Workspace unavailable")
    tone = "available" if connected or page == "evaluate" else "unavailable"
    st.html(
        f'<div class="ops-topbar"><span class="ops-topbar-context">Workspace <b>/</b> {escape(PAGES[page])}</span>'
        f'<div class="ops-topbar-status"><span class="ops-workspace-tag">{workspace}</span>'
        f'<span class="ops-health {tone}"><i aria-hidden="true"></i>{health}</span></div></div>'
    )
    st.title(PAGES[page])
    st.html(f'<p class="ops-page-subtitle">{escape(PAGE_SUBTITLES[page])}</p>')


def section_heading(title: str, detail: str | None = None) -> None:
    extra = f"<span>{escape(detail)}</span>" if detail else ""
    st.html(f'<div class="ops-panel-heading"><h2>{escape(title)}</h2>{extra}</div>')


METRIC_ICONS = {
    "Stored reports": "description", "Candidate campaigns": "workspaces",
    "Distinct indicators": "fingerprint", "Strongly linked reports": "account_tree",
    "Matching reports": "find_in_page", "Occurrences": "tag", "Reports with flagged roles": "flag",
    "Relationship": "alt_route", "Evidence strength": "link", "Hops": "conversion_path",
    "Traversal cost": "route", "Reports in candidates": "group",
    "English holdout · Macro F1": "analytics", "Multilingual holdout · Macro F1": "translate",
    "URL classifier deployment": "policy",
}


def metrics(items: list[tuple[str, object]]) -> None:
    for column, (title, value) in zip(st.columns(len(items), gap="small"), items, strict=True):
        with column.container(border=True, key="ops_metric_" + METRIC_ICONS[title]):
            st.markdown(f":material/{METRIC_ICONS[title]}:")
            st.metric(title, value)


def observation(title: str, value: str, detail: str | None = None, *, tone: str = "neutral") -> None:
    status = tone if tone in {"neutral", "caution", "positive", "critical"} else "neutral"
    metadata = f"<small>{escape(detail)}</small>" if detail else ""
    st.html(
        f'<div class="ops-observation {status}"><div><span>{escape(title)}</span>'
        f'<strong>{escape(value)}</strong></div>{metadata}</div>'
    )
