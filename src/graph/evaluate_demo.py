"""Evaluate retrieval and graph behavior against approved fictional cases."""

import argparse
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3

import networkx as nx

from src.analysis.message_similarity import find_similar_reports
from src.extraction.evaluate_indicators import _truth
from src.graph.evidence_graph import build_evidence_graph, direct_relationships, explain_path
from src.graph.visualization import write_graph_html
from src.ml.message_inference import PROJECT_ROOT
from src.services.seed_demo import DEFAULT_DATABASE

DEFAULT_HTML = PROJECT_ROOT / "reports/investigations/fictional-evidence.html"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports/evaluation/investigation_graph/synthetic_development.json"


def _evaluate_retrieval(connection: sqlite3.Connection, expectations: list[dict], top_k: int) -> dict:
    groups = defaultdict(list)
    for record in expectations:
        for field in ("expected_duplicate_group", "expected_template_group"):
            if record[field]:
                groups[record[field]].append(record["report_id"])
    summary = []
    for group, members in sorted(groups.items()):
        hits = dict.fromkeys(("exact_duplicates", "template_matches", "word_matches", "character_matches"), 0)
        for query in members:
            related = set(members) - {query}
            result = find_similar_reports(connection, query, data_origin="synthetic", top_k=top_k)
            for key in hits:
                returned = {row["report_id"] for row in result[key]}
                if query in returned:
                    raise ValueError("A query report leaked into its retrieval list.")
                hits[key] += len(related & returned)
        summary.append({
            "group": group, "query_count": len(members),
            "annotated_ordered_pairs": len(members) * (len(members) - 1),
            "matched_ordered_pairs": hits,
        })
    return {"top_k": top_k, "groups": summary,
            "annotation_policy": "Known positive pairs only. Other retrieved reports were not counted as errors."}


def evaluate_demo(connection: sqlite3.Connection, *, root: Path = PROJECT_ROOT) -> tuple[dict, nx.Graph]:
    graph = build_evidence_graph(connection, data_origin="synthetic")
    # Only evaluation reads the approved answers, after graph construction.
    truth = _truth(root)
    relationships = truth["relationship_expectations"]
    positive, negative, paths = [], [], []
    for example in relationships["expected_positive_pairs"]:
        a, b = example["report_a"], example["report_b"]
        direct = direct_relationships(graph, a, b)
        positive.append({"reports": [a, b], "strong_direct_found": bool(direct),
                         "shared_eligible_types": sorted({hop["indicator_type"] for hop in direct})})
    for example in relationships["expected_negative_pairs"]:
        a, b = example["report_a"], example["report_b"]
        negative.append({"reports": [a, b], "strong_direct_found": bool(direct_relationships(graph, a, b)),
                         "strong_path_found": explain_path(graph, a, b)["status"] == "ok"})
    for expected in relationships["expected_investigation_paths"]:
        start, end = expected["reports"][0], expected["reports"][-1]
        result = explain_path(graph, start, end)
        hops = result["hops"]
        actual_reports = [hops[0]["reports"][0], *(hop["reports"][1] for hop in hops)] if hops else []
        actual_values = [
            connection.execute("SELECT normalized_value FROM indicators WHERE indicator_id = ?",
                               (hop["indicator_id"],)).fetchone()[0]
            for hop in hops
        ]
        paths.append({
            "path_id": expected["path_id"], "status": result["status"], "reports": actual_reports,
            "indicator_types": [hop["indicator_type"] for hop in hops], "strength": result["strength"],
            "traversal_cost": result["traversal_cost"], "hop_count": len(hops),
            "matched_annotated_route": (
                actual_reports == expected["reports"] and actual_values == expected["via_indicators"]
            ),
        })
    stats = {strength: 0 for strength in ("strong", "weak", "excluded")}
    for _, _, edge in graph.edges(data=True):
        stats[edge["strength"]] += 1
    return ({
        "evaluation": "synthetic_development_only",
        "graph": {
            "reports": sum(row["bipartite"] == 0 for _, row in graph.nodes(data=True)),
            "indicators": sum(row["bipartite"] == 1 for _, row in graph.nodes(data=True)),
            "bipartite": nx.is_bipartite(graph), "edges_by_strength": stats,
            "evidence_occurrences": sum(len(edge["occurrences"]) for _, _, edge in graph.edges(data=True)),
        },
        "retrieval": _evaluate_retrieval(connection, truth["report_expectations"], top_k=5),
        "positive_pairs": positive, "negative_controls": negative, "path_checks": paths,
    }, graph)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate and draw the approved fictional evidence demo.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--html", type=Path, default=DEFAULT_HTML)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error("Seed the fictional demonstration database first.")
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        output, graph = evaluate_demo(connection)
    write_graph_html(graph, args.html)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "graph": output["graph"],
        "positive_direct_matches": sum(pair["strong_direct_found"] for pair in output["positive_pairs"]),
        "negative_strong_paths": sum(pair["strong_path_found"] for pair in output["negative_controls"]),
        "path_checks": output["path_checks"],
    }, indent=2))


if __name__ == "__main__":
    main()
