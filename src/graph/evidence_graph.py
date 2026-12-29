"""Build a read-only bipartite graph scoped to one SQLite data origin."""

import json
import sqlite3

import networkx as nx

from src.extraction.normalization import SUPPORTED_PLATFORMS
from src.storage.schema import ORIGINS

STRONG_ROLES = {
    "payment_id": {"requested_payment_receiver"},
    "phone": {"reported_caller"},
    "url": {"suspicious_link"},
    "social_handle": {"impersonated_seller_handle", "impersonated_support_handle"},
}
PRIVATE_ROLES = {"customer_support_contact", "victim_or_reporter_contact"}
DOMAIN_TYPES = {"hostname", "registered_domain"}
COSTS = {"strong": 1, "weak": 4, "excluded": None}
LIMITATION = "Shared reported evidence supports investigation, not an attribution of fraud or common ownership."


def report_node(report_id: str) -> tuple:
    return ("report", report_id)


def _classify_edge(kind, scoped, occurrences, url_parents, verification_status) -> dict:
    if verification_status == "rejected":
        strength, reason, eligible = "excluded", "rejected_report", []
    elif any(item["contextual_role"] in PRIVATE_ROLES for item in occurrences):
        strength, reason, eligible = "excluded", "private_or_support_role", []
    elif kind in DOMAIN_TYPES:
        # Existing extraction stores host/domain as inner spans of any full
        # URL it parsed. Use that stored relationship; never resolve a host.
        eligible = [
            {**item, "supporting_url_occurrence_id": parent["occurrence_id"]}
            for item in occurrences
            for parent in url_parents.get(item["source_field"], ())
            if parent["start_offset"] <= item["start_offset"] < item["end_offset"] <= parent["end_offset"]
        ]
        strength, reason = ("weak", "domain_inside_reported_link") if eligible else (
            "excluded", "no_contextual_url_evidence"
        )
    elif kind == "email":
        eligible = [item for item in occurrences if item["contextual_role"] == "reported_sender_email"]
        strength, reason = ("weak", "reported_sender_address") if eligible else ("excluded", "no_eligible_role")
    elif kind in STRONG_ROLES and (kind != "social_handle" or scoped):
        eligible = [item for item in occurrences if item["contextual_role"] in STRONG_ROLES[kind]]
        strength, reason = ("strong", "typed_identifier_and_role") if eligible else ("excluded", "no_eligible_role")
    else:
        strength, reason, eligible = "excluded", "generic_or_unscoped_indicator", []
    return {"strength": strength, "traversal_cost": COSTS[strength], "reason": reason,
            "occurrences": occurrences, "eligible_evidence": eligible}


def build_evidence_graph(connection: sqlite3.Connection, *, data_origin: str) -> nx.Graph:
    """Build report and canonical indicator partitions from one joined SQLite read."""
    if data_origin not in ORIGINS:
        raise ValueError("Choose a single valid data origin.")
    graph = nx.Graph(data_origin=data_origin)
    edges, link_occurrences = {}, {}
    for row in connection.execute(
        """SELECT r.report_id, r.reported_at, r.incident_at, r.verification_status,
                  r.evidence_provenance_json, i.indicator_id, i.indicator_type, i.scope,
                  o.occurrence_id, o.source_field, o.start_offset, o.end_offset,
                  o.context_start, o.context_end, o.contextual_role, o.matched_rule_id, o.extraction_method
           FROM reports r
           LEFT JOIN indicator_occurrences o ON o.report_id = r.report_id
           LEFT JOIN indicators i ON i.indicator_id = o.indicator_id
           WHERE r.data_origin = ?
           ORDER BY r.report_id, i.indicator_id, o.occurrence_id""",
        (data_origin,),
    ):
        (
            rid, reported_at, incident_at, verification, provenance_json, indicator_id, kind, scope,
            occurrence_id, field, start, end, context_start, context_end, role, rule, method,
        ) = row
        report = report_node(rid)
        if report not in graph:
            provenance = json.loads(provenance_json)
            graph.add_node(
                report, bipartite=0, kind="report", data_origin=data_origin,
                reported_at=reported_at, incident_at=incident_at, verification_status=verification,
                provenance={key: provenance[key] for key in ("source_kind", "fixture_sha256") if key in provenance},
            )
        if indicator_id is None:
            continue
        indicator = ("indicator", indicator_id)
        if indicator not in graph:
            graph.add_node(indicator, bipartite=1, kind=kind, scoped_platform=scope in SUPPORTED_PLATFORMS,
                           first_reported_at=reported_at, last_reported_at=reported_at)
        metadata = graph.nodes[indicator]
        metadata["first_reported_at"] = min(metadata["first_reported_at"], reported_at)
        metadata["last_reported_at"] = max(metadata["last_reported_at"], reported_at)
        occurrence = {
            "occurrence_id": occurrence_id, "source_field": field, "start_offset": start, "end_offset": end,
            "context_start": context_start, "context_end": context_end, "contextual_role": role,
            "matched_rule_id": rule, "extraction_method": method,
        }
        edges.setdefault((report, indicator), []).append(occurrence)
        if kind == "url" and role == "suspicious_link":
            link_occurrences.setdefault(report, {}).setdefault(field, []).append(occurrence)
    for (report, indicator), occurrences in edges.items():
        node = graph.nodes[indicator]
        graph.add_edge(
            report, indicator, **_classify_edge(
                node["kind"], node["scoped_platform"], occurrences, link_occurrences.get(report, {}),
                graph.nodes[report]["verification_status"],
            ),
        )
    return graph


def _hop(graph: nx.Graph, a: tuple, indicator: tuple, b: tuple) -> dict:
    first, last = graph[a][indicator], graph[b][indicator]
    return {
        "reports": [a[1], b[1]], "indicator_id": indicator[1], "indicator_type": graph.nodes[indicator]["kind"],
        "strength": "strong" if first["strength"] == last["strength"] == "strong" else "weak",
        "traversal_cost": first["traversal_cost"] + last["traversal_cost"],
        "evidence_sides": [
            {"report_id": node[1], "reason": edge["reason"], "evidence": edge["eligible_evidence"],
             "data_origin": graph.nodes[node]["data_origin"],
             "verification_status": graph.nodes[node]["verification_status"],
             "reported_at": graph.nodes[node]["reported_at"],
             "provenance": graph.nodes[node]["provenance"]}
            for node, edge in ((a, first), (b, last))
        ],
    }


def _allowed(edge: dict, include_weak: bool) -> bool:
    return edge["strength"] == "strong" or (include_weak and edge["strength"] == "weak")


def direct_relationships(graph: nx.Graph, first: str, second: str, *, include_weak: bool = False) -> list[dict]:
    """List direct shared indicators only when both reports have eligible roles."""
    a, b = report_node(first), report_node(second)
    if a == b or a not in graph or b not in graph:
        return []
    results = [
        _hop(graph, a, indicator, b)
        for indicator in set(graph[a]) & set(graph[b])
        if _allowed(graph[a][indicator], include_weak) and _allowed(graph[b][indicator], include_weak)
    ]
    return sorted(results, key=lambda row: (row["traversal_cost"], row["indicator_id"]))


def explain_path(graph: nx.Graph, first: str, second: str, *, include_weak: bool = False) -> dict:
    """Find the cheapest eligible path and show exactly what supports every hop."""
    a, b = report_node(first), report_node(second)
    result = {
        "data_origin": graph.graph["data_origin"], "from_report": first, "to_report": second,
        "include_weak": include_weak, "status": "no_path", "relationship": None,
        "strength": None, "traversal_cost": None, "hops": [], "limitation": LIMITATION,
    }
    if a not in graph or b not in graph:
        return {**result, "status": "report_not_found"}
    if a == b:
        return {**result, "status": "same_report"}
    view = nx.subgraph_view(graph, filter_edge=lambda left, right: _allowed(graph[left][right], include_weak))
    try:
        path = nx.dijkstra_path(view, a, b, weight="traversal_cost")
    except nx.NetworkXNoPath:
        return result
    hops = [_hop(graph, path[i], path[i + 1], path[i + 2]) for i in range(0, len(path) - 2, 2)]
    return {
        **result, "status": "ok", "relationship": "direct" if len(hops) == 1 else "indirect",
        "strength": "strong" if all(hop["strength"] == "strong" for hop in hops) else "weak",
        "traversal_cost": sum(hop["traversal_cost"] for hop in hops), "hops": hops,
    }
