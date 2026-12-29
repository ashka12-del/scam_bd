"""Bounded, redacted adapters over the existing investigation services."""

import re
import sqlite3
from time import monotonic

from src.analysis.message_intelligence import analyze_message
from src.analysis.message_similarity import find_similar_reports
from src.analysis.url_intelligence import analyze_url
from src.graph.campaigns import discover_campaigns
from src.graph.evidence_graph import build_evidence_graph, direct_relationships, explain_path, report_node
from src.services.indicator_search import search_indicator

REPORT_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}", re.ASCII)
MAX_CALLS = 12
MAX_RESULTS = 5
MAX_OCCURRENCES = 40
MAX_ARCHIVE_REPORTS = 2000
MAX_ARCHIVE_OCCURRENCES = 20000
LOOKUP_TYPES = {"phone", "payment_id", "email", "url", "hostname", "registered_domain", "social_handle"}
PRIVATE_ROLES = {"victim_or_reporter_contact", "customer_support_contact"}

TOOL_SPECS = {
    "analyze_message": ("Read the stored case message assessment and contextual observations.", {}),
    "analyze_url": ("Passively analyze the stored case URL.", {}),
    "extract_indicators": ("Read stored extraction occurrences for the case.", {}),
    "lookup_indicator": ("Look up a case indicator by its occurrence reference.", {"occurrence_id": "integer"}),
    "find_similar_reports": ("Find similar stored messages in the same origin.", {"top_k": "integer"}),
    "investigate_path": (
        "Explain a path to a selected report, or list strong direct links if the target is an empty string.",
        {"target_report_id": "string", "include_weak": "boolean"},
    ),
    "inspect_campaign": ("List the candidate group that contains the case report.", {}),
}
ARG_TYPES = {"integer": int, "string": str, "boolean": bool}


class ToolLimit(ValueError):
    """The archive is outside the bounded work available to this tool."""


def evidence_pointer(item: dict, report_id: str) -> dict:
    return {
        "report_id": report_id, "occurrence_id": item.get("occurrence_id"),
        "indicator_type": item.get("indicator_type"), "role": item.get("contextual_role"),
        "source_field": item.get("source_field"), "start": item.get("start_offset"),
        "end": item.get("end_offset"), "rule_id": item.get("matched_rule_id"),
    }


def _case_link(link: dict) -> dict:
    return {
        "reports": link["reports"], "indicator_type": link["indicator_type"],
        "strength": link["strength"], "traversal_cost": link["traversal_cost"],
        "evidence": [
            evidence_pointer({**item, "indicator_type": link["indicator_type"]}, side["report_id"])
            for side in link["evidence_sides"] for item in side["evidence"][:MAX_RESULTS]
        ],
    }


def lookup_options(report: dict) -> list[dict]:
    """Pick one locally usable reference per typed lookup key."""
    references = {}
    for item in report["indicator_occurrences"]:
        if item["indicator_type"] in LOOKUP_TYPES and item["contextual_role"] not in PRIVATE_ROLES:
            key = (item["indicator_type"], item["normalized_value"], item["scope"])
            references.setdefault(key, item)
            if len(references) == MAX_OCCURRENCES:
                break
    return list(references.values())


class InvestigationTools:
    """Bind all calls to one verified report, connection, and data origin."""

    def __init__(self, connection, report: dict, *, deadline: float):
        self.connection = connection
        self.report = report
        self.report_id = report["report_id"]
        self.origin = report["data_origin"]
        self.deadline = deadline
        self.trace = []
        self.results = []
        self._graph = None
        self._archive_checked = False
        self._handlers = {
            "analyze_message": self._message, "analyze_url": self._url, "extract_indicators": self._indicators,
            "lookup_indicator": self._lookup, "find_similar_reports": self._similar,
            "investigate_path": self._path, "inspect_campaign": self._campaign,
        }

    def expired(self) -> bool:
        return monotonic() >= self.deadline

    def call(self, name, arguments) -> dict:
        if len(self.trace) >= MAX_CALLS:
            return {"ref": None, "tool": "unexecuted", "status": "call_limit", "data": {}}
        start = monotonic()
        valid_tool = isinstance(name, str) and name in TOOL_SPECS
        status, data = "unknown_tool", {}
        if valid_tool:
            schema = TOOL_SPECS[name][1]
            if type(arguments) is not dict or arguments.keys() != schema.keys() or any(
                type(arguments[key]) is not ARG_TYPES[kind] for key, kind in schema.items()
            ):
                status = "invalid_arguments"
            elif self.expired():
                status = "timeout"
            else:
                try:
                    status, data = self._handlers[name](**arguments)
                    if self.expired():
                        status, data = "timeout", {}
                except ToolLimit:
                    status = "archive_limit"
                except ValueError:
                    status = "invalid_arguments"
                except sqlite3.Error:
                    status = "timeout" if self.expired() else "storage_unavailable"
        entry = {
            "ref": f"T{len(self.trace) + 1}", "tool": name if valid_tool else "unrecognized",
            "status": status, "elapsed_ms": round((monotonic() - start) * 1000, 2),
        }
        self.trace.append(entry)
        result = {**entry, "data": data}
        self.results.append(result)
        return result

    def _check_archive_size(self):
        if self._archive_checked:
            return
        report_count = self.connection.execute(
            "SELECT COUNT(*) FROM (SELECT 1 FROM reports WHERE data_origin = ? LIMIT ?)",
            (self.origin, MAX_ARCHIVE_REPORTS + 1),
        ).fetchone()[0]
        occurrence_count = self.connection.execute(
            """SELECT COUNT(*) FROM (SELECT 1 FROM indicator_occurrences o JOIN reports r USING(report_id)
                                     WHERE r.data_origin = ? LIMIT ?)""",
            (self.origin, MAX_ARCHIVE_OCCURRENCES + 1),
        ).fetchone()[0]
        if report_count > MAX_ARCHIVE_REPORTS or occurrence_count > MAX_ARCHIVE_OCCURRENCES:
            raise ToolLimit
        self._archive_checked = True

    def _message(self):
        raw = self.report["original_message"]
        if not raw:
            return "no_message", {}
        result = self.report["analysis_results"].get("message")
        if result is None:
            result = analyze_message(raw)
        primary = result["primary"]
        return "ok", {
            "classification_status": primary["status"], "label": primary["label"], "model_id": primary["model_id"],
            "reason": primary["reason"],
            "categories": self._message_rules(result["category_suggestions"]),
            "tactics": self._message_rules(result["tactics"]),
            "category_status": result["category_status"],
        }

    def _message_rules(self, rows):
        return [
            {"label": item["label"], "rule_id": item["rule_id"], "evidence": [
                {"report_id": self.report_id, "source_field": "original_message",
                 "start": span["start"], "end": span["end"]}
                for span in item["evidence"][:MAX_RESULTS]
            ]}
            for item in rows
        ]

    def _url(self):
        raw = self.report["submitted_url"]
        if not raw:
            return "no_url", {}
        result = analyze_url(raw)
        return "ok", {
            "valid": result["validation"]["valid"], "classification_status": result["prediction"]["status"],
            "reason": result["prediction"]["reason"],
            "observations": [row["kind"] for row in result["observations"]],
            "evidence": {"report_id": self.report_id, "source_field": "submitted_url"},
        }

    def _indicators(self):
        occurrences = self.report["indicator_occurrences"]
        return "ok", {
            "count": len(occurrences), "truncated": len(occurrences) > MAX_OCCURRENCES,
            "evidence": [evidence_pointer(item, self.report_id) for item in occurrences[:MAX_OCCURRENCES]],
            "lookup_options": [evidence_pointer(item, self.report_id) for item in lookup_options(self.report)],
        }

    def _lookup(self, occurrence_id: int):
        item = next((item for item in lookup_options(self.report) if item["occurrence_id"] == occurrence_id), None)
        if item is None:
            return "invalid_arguments", {}
        self._check_archive_size()
        result = search_indicator(
            self.connection, item["indicator_type"], item["normalized_value"], scope=item["scope"] or None,
            data_origin=self.origin, synthetic_mode=self.origin == "synthetic", limit=MAX_RESULTS + 1,
        )
        if result["status"] != "ok":
            return "lookup_unavailable", {}
        history = result["history"]
        included = [row for row in history["reports"] if row["report_id"] != self.report_id]
        return "ok", {
            "indicator": evidence_pointer(item, self.report_id),
            "reports": [
                {"report_id": row["report_id"], "verification_status": row["verification_status"],
                 "evidence": [evidence_pointer(item, row["report_id"]) for item in row["occurrences"][:MAX_RESULTS]]}
                for row in included[:MAX_RESULTS]
            ],
            "truncated": history["truncated"] or len(included) > MAX_RESULTS,
        }

    def _similar(self, top_k: int):
        if not 1 <= top_k <= MAX_RESULTS:
            return "invalid_arguments", {}
        self._check_archive_size()
        result = find_similar_reports(self.connection, self.report_id, data_origin=self.origin, top_k=top_k)
        return result["status"], {
            key: [{"report_id": row["report_id"], **(
                {"cosine_similarity": row["cosine_similarity"]} if "cosine_similarity" in row else {}
            )} for row in result[key]]
            for key in ("exact_duplicates", "template_matches", "word_matches", "character_matches")
        }

    def _evidence_graph(self):
        self._check_archive_size()
        if self._graph is None:
            self._graph = build_evidence_graph(self.connection, data_origin=self.origin)
        return self._graph

    def _path(self, target_report_id: str, include_weak: bool):
        if target_report_id and not REPORT_ID.fullmatch(target_report_id):
            return "invalid_arguments", {}
        if target_report_id == self.report_id:
            return "same_report", {}
        graph = self._evidence_graph()
        if target_report_id:
            result = explain_path(graph, self.report_id, target_report_id, include_weak=include_weak)
            return result["status"], {
                "target_report_id": target_report_id if result["status"] != "report_not_found" else None,
                "relationship": result["relationship"], "strength": result["strength"],
                "traversal_cost": result["traversal_cost"], "hop_count": len(result["hops"]),
                "links": [_case_link(link) for link in result["hops"][:MAX_OCCURRENCES]],
                "truncated": len(result["hops"]) > MAX_OCCURRENCES,
            }
        anchor = report_node(self.report_id)
        candidates = {node[1] for indicator in graph.neighbors(anchor) for node in graph.neighbors(indicator)
                      if node != anchor}
        links = [link for other in sorted(candidates)
                 for link in direct_relationships(graph, self.report_id, other, include_weak=include_weak)]
        links.sort(key=lambda link: (link["traversal_cost"], link["reports"], link["indicator_type"]))
        return "ok", {
            "relationship": "direct" if links else None, "links": [_case_link(link) for link in links[:MAX_RESULTS]],
            "truncated": len(links) > MAX_RESULTS,
        }

    def _campaign(self):
        campaign = next((row for row in discover_campaigns(self._evidence_graph())
                         if self.report_id in row["report_ids"]), None)
        if campaign is None:
            return "no_candidate", {}
        supporting = campaign["shared_indicators"]
        return "ok", {
            "report_count": campaign["report_count"], "reports": campaign["report_ids"][:MAX_OCCURRENCES],
            "evidence_types": campaign["shared_evidence_types"],
            "evidence": [
                evidence_pointer({**item, "indicator_type": indicator["indicator_type"]}, side["report_id"])
                for indicator in supporting[:MAX_RESULTS] for side in indicator["evidence_by_report"][:MAX_RESULTS]
                for item in side["occurrences"][:1]
            ],
            "truncated": campaign["report_count"] > MAX_OCCURRENCES or len(supporting) > MAX_RESULTS
            or any(len(item["evidence_by_report"]) > MAX_RESULTS for item in supporting[:MAX_RESULTS]),
        }
