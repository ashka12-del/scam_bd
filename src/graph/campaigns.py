"""Candidate incident groups based on the existing strong evidence policy."""

from collections import Counter
from datetime import datetime, timezone

import networkx as nx


def _activity(graph: nx.Graph, reports: list[tuple], field: str) -> dict:
    timestamps = []
    for report in reports:
        raw = graph.nodes[report][field]
        if raw is None:
            continue
        try:
            timestamp = datetime.fromisoformat(raw)
            if timestamp.utcoffset() is not None:
                timestamps.append(timestamp.astimezone(timezone.utc))
        except (ValueError, TypeError, OverflowError):
            continue
    dates = Counter(timestamp.date().isoformat() for timestamp in timestamps)
    peak = max(dates.values(), default=0)
    return {
        "first_at": min(timestamps).isoformat() if timestamps else None,
        "last_at": max(timestamps).isoformat() if timestamps else None,
        "missing_or_invalid_count": len(reports) - len(timestamps),
        "active_days": len(dates),
        "daily_counts_utc": dict(sorted(dates.items())),
        "peak_daily_count": peak,
        "peak_days_utc": sorted(day for day, count in dates.items() if count == peak),
    }


def discover_campaigns(graph: nx.Graph) -> list[dict]:
    """Group reports connected through shared strong indicators in one graph snapshot."""
    strong = graph.edge_subgraph([
        (left, right) for left, right, edge in graph.edges(data=True)
        if edge["strength"] == "strong" and edge["eligible_evidence"]
    ])
    # A leaf indicator documents an incident but cannot explain a shared link.
    shared = strong.subgraph([
        node for node in strong
        if node[0] == "report" or strong.degree(node) >= 2
    ])
    campaigns = []
    for component in nx.connected_components(shared):
        reports = sorted(node for node in component if node[0] == "report")
        if len(reports) < 2:
            continue
        indicators = []
        for indicator in sorted(node for node in component if node[0] == "indicator"):
            neighbors = sorted(shared.neighbors(indicator))
            indicators.append({
                "indicator_id": indicator[1],
                "indicator_type": shared.nodes[indicator]["kind"],
                "connected_report_count": len(neighbors),
                "degree_centrality": len(neighbors) / len(reports),
                "evidence_by_report": [
                    {
                        "report_id": report[1],
                        "verification_status": shared.nodes[report]["verification_status"],
                        "provenance": shared.nodes[report]["provenance"],
                        "eligibility_reason": shared[report][indicator]["reason"],
                        "occurrences": shared[report][indicator]["eligible_evidence"],
                    }
                    for report in neighbors
                ],
            })
        indicators.sort(key=lambda item: (-item["connected_report_count"], item["indicator_id"]))
        campaigns.append({
            "kind": "candidate_campaign",
            "data_origin": graph.graph["data_origin"],
            "report_ids": [report[1] for report in reports],
            "report_count": len(reports),
            "shared_evidence_types": sorted({item["indicator_type"] for item in indicators}),
            "shared_indicators": indicators,
            "reporting_activity": _activity(graph, reports, "reported_at"),
            "incident_activity": _activity(graph, reports, "incident_at"),
            "explanation": (
                "Each report connects to another through one or more shared indicators "
                "with eligible strong evidence on both sides. Review the listed occurrences "
                "before drawing conclusions about who was involved."
            ),
        })
    return sorted(campaigns, key=lambda item: (-item["report_count"], item["report_ids"]))
