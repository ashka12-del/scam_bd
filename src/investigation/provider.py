"""Optional provider contract. This module has no API client or network access."""

import json
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from time import monotonic
from typing import Protocol

from src.services.seed_demo import REPORTS_SHA256, load_approved_reports

MAX_PROVIDER_ROUNDS = 3
PROVIDER_SECONDS = 10
FIXTURE_FIELDS = ("original_message", "submitted_url", "incident_description", "source_platform")


class ToolProvider(Protocol):
    def next_step(self, request: dict, *, timeout_seconds: float) -> dict:
        """Return a single tool call or a list of evidence references."""


def fixture_ids(connection, root: Path) -> frozenset[str]:
    """Require the exact approved fictional corpus before a provider can run."""
    approved = {
        row["report_id"]: tuple(row[key] for key in FIXTURE_FIELDS) for row in load_approved_reports(root)
    }
    records = connection.execute(
        """SELECT report_id, original_message, submitted_url, incident_description, source_platform,
                  data_origin, evidence_provenance_json FROM reports LIMIT 41"""
    ).fetchall()
    actual = {}
    for report_id, message, url, description, platform, origin, provenance in records:
        if origin != "synthetic" or json.loads(provenance).get("fixture_sha256") != REPORTS_SHA256:
            return frozenset()
        actual[report_id] = (message, url, description, platform)
    return frozenset(approved) if actual == approved else frozenset()


def _next_step(provider: ToolProvider, request: dict, deadline: float) -> tuple[str, dict | None]:
    """Limit UI waiting even when a transport fails to honor its requested timeout."""
    remaining = deadline - monotonic()
    if remaining <= 0:
        return "timeout", None
    responses = Queue(maxsize=1)

    def exchange():
        try:
            responses.put(("ok", provider.next_step(request, timeout_seconds=remaining)))
        except TimeoutError:
            responses.put(("timeout", None))
        except Exception:
            responses.put(("provider_error", None))

    Thread(target=exchange, daemon=True).start()
    try:
        return responses.get(timeout=remaining)
    except Empty:
        return "timeout", None


def _safe_result(result: dict, approved_ids: frozenset[str]) -> dict:
    """Project trusted enum values, references, and fixture IDs for tool selection."""
    data = result["data"]
    safe = {key: result[key] for key in ("ref", "tool", "status")}
    rows = []
    for key in ("reports", "word_matches", "character_matches"):
        rows.extend(data.get(key, []))
    ids = [item.get("report_id") if isinstance(item, dict) else item for item in rows]
    safe["related_reports"] = sorted({item for item in ids if isinstance(item, str) and item in approved_ids})
    safe["lookup_occurrences"] = [
        item["occurrence_id"] for item in data.get("lookup_options", [])
        if type(item["occurrence_id"]) is int and item["report_id"] in approved_ids
    ]
    if data.get("label") in {"normal", "promo", "smish"}:
        safe["label"] = data["label"]
    if data.get("strength") in {"strong", "weak"}:
        safe["strength"] = data["strength"]
    if data.get("classification_status") in {"ok", "abstained"}:
        safe["classification_status"] = data["classification_status"]
    return safe


def guided_selection(provider, tools, approved_ids, focus, *, deadline: float) -> dict:
    """Allow bounded selection of existing facts and optional extra read-only calls."""
    from src.investigation.tools import TOOL_SPECS

    deadline = min(deadline, monotonic() + PROVIDER_SECONDS)
    trace = []
    for round_number in range(1, MAX_PROVIDER_ROUNDS + 1):
        status, step = _next_step(provider, {
            "case_report_id": tools.report_id, "question_topic": focus,
            "tools": {name: {"purpose": spec[0], "arguments": spec[1]} for name, spec in TOOL_SPECS.items()},
            "results": [_safe_result(row, approved_ids) for row in tools.results],
        }, deadline)
        entry = {"round": round_number, "status": status}
        trace.append(entry)
        if status != "ok":
            return {"status": status, "trace": trace}
        if type(step) is dict and step.keys() == {"evidence_refs"}:
            refs = step["evidence_refs"]
            known = {row["ref"] for row in tools.results if row["status"] == "ok"}
            if type(refs) is list and 0 < len(refs) <= len(known) and all(
                type(ref) is str and ref in known for ref in refs
            ):
                return {"status": "ok", "evidence_refs": list(dict.fromkeys(refs)), "trace": trace}
        elif type(step) is dict and step.keys() == {"tool", "arguments"}:
            args = step["arguments"]
            if step["tool"] == "investigate_path" and (
                type(args) is not dict or type(args.get("target_report_id")) is not str
                or (args["target_report_id"] and args["target_report_id"] not in approved_ids)
            ):
                entry["status"] = "invalid_response"
                return {"status": "invalid_response", "trace": trace}
            result = tools.call(step["tool"], args)
            entry["status"] = result["status"]
            if result["status"] in {"unknown_tool", "invalid_arguments", "call_limit", "timeout"}:
                return {"status": result["status"], "trace": trace}
            continue
        entry["status"] = "invalid_response"
        return {"status": "invalid_response", "trace": trace}
    return {"status": "round_limit", "trace": trace}
