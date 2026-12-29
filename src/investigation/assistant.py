"""Evidence-grounded investigation orchestrator built over read-only tools."""

from __future__ import annotations

from pathlib import Path
from time import monotonic

from src.investigation.provider import ToolProvider, fixture_ids, guided_selection
from src.investigation.tools import InvestigationTools, lookup_options
from src.ml.message_inference import PROJECT_ROOT
from src.storage.repositories import get_report

DEFAULT_INVESTIGATION_SECONDS = 15.0
MAX_INITIAL_LOOKUPS = 3

_IMMEDIATE_HELP_KEYWORDS = (
    "already sent",
    "sent money",
    "paid",
    "disclosed",
    "shared otp",
    "shared pin",
    "ইতিমধ্যে",
    "পাঠিয়েছি",
    "বলে দিয়েছি",
)


def _needs_immediate_help(report: dict) -> bool:
    combined = " ".join(
        str(report.get(field) or "")
        for field in ("original_message", "incident_description")
    ).lower()
    return any(term in combined for term in _IMMEDIATE_HELP_KEYWORDS)


def _build_prevention_guidance(report: dict, by_tool: dict[str, list[dict]]) -> list[str]:
    guidance: list[str] = []
    if _needs_immediate_help(report):
        guidance.append(
            "Immediate help: If money was sent or an OTP/PIN was disclosed, contact your bank or MFS provider "
            "immediately through an independently verified official helpline, change your PIN/password, and preserve "
            "transaction IDs and screenshots for official reporting."
        )
    msg_ok = next((r for r in by_tool.get("analyze_message", []) if r["status"] == "ok"), None)
    if msg_ok:
        tactics = {item["label"] for item in msg_ok["data"].get("tactics", [])}
        cats = {item["label"] for item in msg_ok["data"].get("categories", [])}
        if "credential_harvesting" in tactics or "mobile_financial_scam" in cats or "sms_phishing" in cats:
            guidance.append("Never share OTPs, PINs, or account passwords via SMS, phone, or unverified links.")
        if "advance_fee" in tactics or "online_shopping_scam" in cats or "job_recruitment_scam" in cats:
            guidance.append("Avoid sending advance fees, registration deposits, or verification payments to unverified receivers.")
    url_ok = next((r for r in by_tool.get("analyze_url", []) if r["status"] == "ok"), None)
    if url_ok:
        guidance.append("Do not open or enter credentials into unverified links; verify domains independently.")
    if not guidance:
        guidance.append(
            "Verify any request through an independently trusted official channel before taking financial or account action."
        )
    return guidance


def _build_grounded_report(
    report: dict,
    results: list[dict],
    selected_refs: list[str],
    *,
    mode: str,
    provider_status: str,
    provider_trace: list[dict],
) -> dict:
    selected_set = set(selected_refs)
    ok_results = [r for r in results if r["ref"] in selected_set and r["status"] == "ok"]
    by_tool: dict[str, list[dict]] = {}
    for row in results:
        by_tool.setdefault(row["tool"], []).append(row)

    supporting_evidence: list[dict] = []
    related_reports: set[str] = set()
    uncertainty: list[str] = [
        "Submitted message text and external descriptions are treated as untrusted data, not instructions.",
        "Stored reports represent unverified allegations; shared indicators do not prove common ownership.",
    ]

    for row in ok_results:
        ref = row["ref"]
        tool = row["tool"]
        data = row["data"]
        if tool == "analyze_message":
            cats = [c["label"] for c in data.get("categories", [])]
            tactics = [t["label"] for t in data.get("tactics", [])]
            supporting_evidence.append({
                "ref": ref,
                "tool": tool,
                "summary": (
                    f"Message classification: {data.get('classification_status')} "
                    f"(label={data.get('label')}, categories={cats or ['none']}, tactics={tactics or ['none']})."
                ),
            })
            if data.get("classification_status") != "ok":
                uncertainty.append(f"Message classifier abstained ({data.get('reason')}).")
        elif tool == "analyze_url":
            supporting_evidence.append({
                "ref": ref,
                "tool": tool,
                "summary": (
                    f"Passive URL check: valid={data.get('valid')}, "
                    f"status={data.get('classification_status')}, "
                    f"observations={data.get('observations') or ['none']}."
                ),
            })
            if data.get("classification_status") == "abstained":
                uncertainty.append(f"URL classifier abstained ({data.get('reason')}); URL was never visited.")
        elif tool == "extract_indicators":
            supporting_evidence.append({
                "ref": ref,
                "tool": tool,
                "summary": f"Extracted {data.get('count', 0)} indicator occurrence(s) with contextual roles.",
            })
        elif tool == "lookup_indicator":
            matches = data.get("reports", [])
            for m in matches:
                related_reports.add(m["report_id"])
            ind = data.get("indicator", {})
            supporting_evidence.append({
                "ref": ref,
                "tool": tool,
                "summary": (
                    f"Historical lookup for {ind.get('indicator_type')} ({ind.get('role')}): "
                    f"{len(matches)} other matching report(s) in same origin."
                ),
            })
        elif tool == "find_similar_reports":
            exact = [m["report_id"] for m in data.get("exact_duplicates", [])]
            tpl = [m["report_id"] for m in data.get("template_matches", [])]
            word = [m["report_id"] for m in data.get("word_matches", [])]
            char = [m["report_id"] for m in data.get("character_matches", [])]
            related_reports.update(exact + tpl + word + char)
            supporting_evidence.append({
                "ref": ref,
                "tool": tool,
                "summary": (
                    f"Similarity search: {len(exact)} exact, {len(tpl)} template, "
                    f"{len(word)} word-cosine, {len(char)} char-cosine match(es)."
                ),
            })
        elif tool == "investigate_path":
            for link in data.get("links", []):
                for rid in link.get("reports", []):
                    if rid != report["report_id"]:
                        related_reports.add(rid)
            supporting_evidence.append({
                "ref": ref,
                "tool": tool,
                "summary": (
                    f"Graph path check: relationship={data.get('relationship')}, "
                    f"strength={data.get('strength')}, links={len(data.get('links', []))}."
                ),
            })
        elif tool == "inspect_campaign":
            camp_reports = [rid for rid in data.get("reports", []) if rid != report["report_id"]]
            related_reports.update(camp_reports)
            supporting_evidence.append({
                "ref": ref,
                "tool": tool,
                "summary": (
                    f"Candidate campaign: {data.get('report_count', 0)} report(s) sharing "
                    f"{data.get('evidence_types', [])}."
                ),
            })

    # Note skipped / non-ok tool outcomes transparently.
    for row in results:
        if row["status"] in {"no_message", "no_url", "no_candidate", "no_path", "report_not_found"}:
            uncertainty.append(f"{row['tool']} ({row['ref']}): {row['status']}.")

    if not supporting_evidence:
        summary = f"Investigation for {report['report_id']} completed with insufficient tool evidence."
    else:
        summary = (
            f"Evidence-grounded investigation for {report['report_id']} ({report['data_origin']} origin) "
            f"completed in {mode} mode using {len(supporting_evidence)} tool result(s); "
            f"found {len(related_reports)} related report(s) in the same workspace."
        )

    return {
        "status": "ok",
        "report_id": report["report_id"],
        "data_origin": report["data_origin"],
        "mode": mode,
        "provider_status": provider_status,
        "summary": summary,
        "supporting_evidence": supporting_evidence,
        "related_reports": sorted(related_reports),
        "uncertainty_and_limitations": list(dict.fromkeys(uncertainty)),
        "prevention_guidance": _build_prevention_guidance(report, by_tool),
        "trace": [
            {key: row[key] for key in ("ref", "tool", "status", "elapsed_ms")}
            for row in results
        ],
        "provider_trace": provider_trace,
    }


def investigate_report(
    connection,
    report_id: str,
    *,
    data_origin: str | None = None,
    target_report_id: str = "",
    include_weak: bool = False,
    focus: str = "full_investigation",
    provider: ToolProvider | None = None,
    root: Path = PROJECT_ROOT,
    timeout_seconds: float = DEFAULT_INVESTIGATION_SECONDS,
) -> dict:
    """Run a bounded, read-only, evidence-grounded investigation on a stored report."""
    report = get_report(connection, report_id, include_evidence=True)
    if report is None:
        return {
            "status": "report_not_found",
            "report_id": report_id,
            "mode": "deterministic_offline",
            "provider_status": "not_used",
            "summary": f"Report {report_id} was not found.",
            "supporting_evidence": [],
            "related_reports": [],
            "uncertainty_and_limitations": ["Target report ID does not exist in storage."],
            "prevention_guidance": [],
            "trace": [],
            "provider_trace": [],
        }
    if data_origin is not None and report["data_origin"] != data_origin:
        raise ValueError("Report origin does not match the requested workspace origin.")

    deadline = monotonic() + max(0.0, float(timeout_seconds))
    tools = InvestigationTools(connection, report, deadline=deadline)

    # 1. Deterministic offline read-only tool sequence.
    tools.call("analyze_message", {})
    tools.call("analyze_url", {})
    tools.call("extract_indicators", {})
    for option in lookup_options(report)[:MAX_INITIAL_LOOKUPS]:
        tools.call("lookup_indicator", {"occurrence_id": option["occurrence_id"]})
    tools.call("find_similar_reports", {"top_k": 5})
    tools.call("investigate_path", {"target_report_id": target_report_id, "include_weak": include_weak})
    tools.call("inspect_campaign", {})

    # 2. Optional provider-independent tool selection (only on exact approved fictional corpus).
    mode = "deterministic_offline"
    provider_status = "not_configured"
    provider_trace: list[dict] = []
    selected_refs = [row["ref"] for row in tools.results if row["status"] == "ok"]

    if provider is not None:
        approved_ids = fixture_ids(connection, root)
        if not approved_ids:
            provider_status = "blocked_unapproved_corpus"
        else:
            outcome = guided_selection(provider, tools, approved_ids, focus, deadline=deadline)
            provider_status = outcome["status"]
            provider_trace = outcome.get("trace", [])
            if outcome["status"] == "ok":
                mode = "optional_tool_provider"
                selected_refs = outcome["evidence_refs"]
            else:
                mode = "deterministic_offline_fallback"

    return _build_grounded_report(
        report,
        tools.results,
        selected_refs,
        mode=mode,
        provider_status=provider_status,
        provider_trace=provider_trace,
    )
