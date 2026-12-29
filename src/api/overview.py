"""Project the fictional evidence workspace into a small, public display contract."""

from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
import sqlite3
from typing import Literal

from pydantic import BaseModel

from src.graph.campaigns import discover_campaigns
from src.graph.evidence_graph import build_evidence_graph, explain_path, report_node
from src.storage.schema import SCHEMA_VERSION
from src.ui.presentation import label
from src.ui.workspace import graph_summary


class Measures(BaseModel):
    reports: int
    indicators: int
    groups: int
    linked_reports: int


class DailyReports(BaseModel):
    day: date
    count: int


class RecentReport(BaseModel):
    reference: str
    reported_at: datetime


class CandidateGroup(BaseModel):
    number: int
    report_count: int
    evidence_types: list[str]


class Preview(BaseModel):
    evidence_type: str
    report_count: int
    references: list[int]


class Overview(BaseModel):
    workspace: Literal["fictional"] = "fictional"
    metrics: Measures
    daily_reports: list[DailyReports]
    recent_reports: list[RecentReport]
    candidate_groups: list[CandidateGroup]
    preview: Preview | None


@contextmanager
def fictional_snapshot(path: Path):
    """Read only, without creating missing files or opening the Streamlit workspace."""
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("BEGIN")
        if connection.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
            raise ValueError("Unsupported overview database.")
        guard = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='demo_synthetic_only'"
        ).fetchone()
        mixed = connection.execute("SELECT 1 FROM reports WHERE data_origin <> 'synthetic' LIMIT 1").fetchone()
        if guard is None or mixed is not None:
            raise ValueError("Expected a fictional overview database.")
        yield build_evidence_graph(connection, data_origin="synthetic")
    finally:
        connection.close()


def graph_preview(graph, campaigns):
    """Show one genuine shared indicator, using the same path policy as Streamlit."""
    if not campaigns:
        return None
    indicator = campaigns[0]["shared_indicators"][0]
    reports = [side["report_id"] for side in indicator["evidence_by_report"]][:2]
    shared = ("indicator", indicator["indicator_id"])
    edges = [(report_node(report), shared) for report in reports]
    selected_graph = graph.edge_subgraph(edges)
    path = explain_path(selected_graph, *reports)
    if path["status"] != "ok":
        return None
    references = sorted({
        occurrence["occurrence_id"]
        for side in path["hops"][0]["evidence_sides"]
        for occurrence in side["evidence"]
    })
    preview = Preview(evidence_type=label(indicator["indicator_type"]), report_count=len(reports),
                      references=references)
    return preview, selected_graph, edges, path


def build_overview(graph) -> Overview:
    summary = graph_summary(graph)
    groups = discover_campaigns(graph)
    preview = graph_preview(graph, groups)
    recent = sorted(
        ((metadata["reported_at"], node[1]) for node, metadata in graph.nodes(data=True) if node[0] == "report"),
        reverse=True,
    )[:4]
    return Overview(
        metrics=Measures(
            reports=summary["report_count"], indicators=sum(summary["indicator_types"].values()),
            groups=len(groups), linked_reports=sum(group["report_count"] for group in groups),
        ),
        daily_reports=[DailyReports(day=day, count=count) for day, count in sorted(summary["daily_counts"].items())[-10:]],
        recent_reports=[RecentReport(reference=reference, reported_at=timestamp) for timestamp, reference in recent],
        candidate_groups=[
            CandidateGroup(number=number, report_count=group["report_count"],
                           evidence_types=[label(kind) for kind in group["shared_evidence_types"]])
            for number, group in enumerate(groups[:3], 1)
        ],
        preview=preview[0] if preview else None,
    )
