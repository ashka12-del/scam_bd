"""Reproduce Phase 9 on approved fictional messages and evidence."""

import argparse
from collections import defaultdict
from contextlib import closing
from importlib.metadata import version
from itertools import combinations
import json
from pathlib import Path
from platform import python_version
import re
import sqlite3
from time import perf_counter

from src.analysis.message_clustering import cluster_messages
from src.analysis.message_similarity import find_similar_reports
from src.extraction.evaluate_indicators import _truth
from src.graph.campaigns import discover_campaigns
from src.graph.evidence_graph import build_evidence_graph
from src.ml.message_inference import PROJECT_ROOT
from src.preprocessing.text_preprocessing import mask_template_skeleton, normalize_text
from src.services.seed_demo import DEFAULT_DATABASE, load_approved_reports

DEFAULT_OUTPUT = PROJECT_ROOT / "reports/evaluation/campaign_discovery/synthetic_development.json"
TOP_K = 5


def _punctuation_variant(message: str) -> str:
    return re.sub(r"([!?])\1+", r"\1", mask_template_skeleton(message))


def _annotated_groups(truth: dict, fields: tuple[str, ...]) -> dict:
    groups = defaultdict(list)
    for row in truth["report_expectations"]:
        for field in fields:
            if row[field]:
                groups[row[field]].append(row["report_id"])
    return {key: sorted(ids) for key, ids in sorted(groups.items()) if len(ids) > 1}


def _relevance_pairs(groups: dict) -> set[tuple[str, str]]:
    return {pair for members in groups.values() for pair in combinations(members, 2)}


def _baseline_rankings(connection, messages: dict, query_ids: set[str]) -> dict:
    rankings = {}
    for query in sorted(query_ids):
        baseline = find_similar_reports(connection, query, data_origin="synthetic", top_k=len(messages))
        scores = defaultdict(float)
        for key in ("word_matches", "character_matches"):
            for row in baseline[key]:
                scores[row["report_id"]] += row["cosine_similarity"] / 2
        alternate = [
            report_id for report_id, candidate in messages.items()
            if candidate != messages[query] and _punctuation_variant(candidate) == _punctuation_variant(messages[query])
        ]
        rankings[query] = {
            **{key: [row["report_id"] for row in baseline[key]] for key in (
                "exact_duplicates", "template_matches", "word_matches", "character_matches",
            )},
            "punctuation_variant": sorted(alternate),
            "combined_matches": sorted(scores, key=lambda report_id: (-scores[report_id], report_id)),
        }
    return rankings


def _review_retrieval(connection, messages: dict, groups: dict, negatives: list[tuple]) -> dict:
    started = perf_counter()
    query_ids = {report_id for ids in groups.values() for report_id in ids}
    query_ids.update(report_id for pair in negatives for report_id in pair if report_id in messages)
    rankings = _baseline_rankings(connection, messages, query_ids)
    methods = ("exact_duplicates", "template_matches", "punctuation_variant",
               "word_matches", "character_matches", "combined_matches")
    checks = []
    for group, members in groups.items():
        for query in members:
            for match in members:
                if query == match:
                    continue
                ranks = {key: order.index(match) + 1 if match in order else None
                         for key, order in rankings[query].items()}
                checks.append({"group": group, "query": query, "expected_match": match, "ranks": ranks})
    eligible_negatives = [
        (a, b) for first, second in negatives for a, b in ((first, second), (second, first))
        if a in messages and b in messages
    ]
    newly_equal = {
        (a, b) for a, b in combinations(sorted(messages), 2)
        if mask_template_skeleton(messages[a]) != mask_template_skeleton(messages[b])
        and _punctuation_variant(messages[a]) == _punctuation_variant(messages[b])
    }
    return {
        "top_k": TOP_K,
        "annotated_ordered_pairs": len(checks),
        "hits": {key: sum(row["ranks"][key] is not None and row["ranks"][key] <= TOP_K for row in checks)
                 for key in methods},
        "pair_details": checks,
        "negative_directions_with_messages": len(eligible_negatives),
        "these_negative_directions_in_top_k": {
            key: sum(b in rankings[a][key][:TOP_K] for a, b in eligible_negatives) for key in methods
        },
        "new_equal_template_pairs": sorted(newly_equal),
        "new_pairs_without_positive_text_annotation": sorted(newly_equal - _relevance_pairs(groups)),
        "elapsed_seconds": round(perf_counter() - started, 6),
    }


def _review_clusters(experiments: list[dict], positives: set[tuple], negatives: list[tuple], messages: dict) -> None:
    for experiment in experiments:
        for trial in experiment["trials"]:
            if not trial["clusters"]:
                continue
            membership = {
                report_id: cluster["cluster"] for cluster in trial["clusters"] for report_id in cluster["report_ids"]
            }
            annotated = [pair for pair in sorted(positives) if all(rid in messages for rid in pair)]
            controls = [pair for pair in negatives if all(rid in messages for rid in pair)]

            def same_cluster(a, b):
                return a in membership and b in membership and membership[a] == membership[b]

            trial["annotation_review"] = {
                "positive_text_pairs": len(annotated),
                "same_cluster_positive_pairs": [pair for pair in annotated if same_cluster(*pair)],
                "graph_negative_controls_with_messages": len(controls),
                "same_cluster_graph_negative_pairs": [pair for pair in controls if same_cluster(*pair)],
                "implied_unordered_pairs": sum(
                    len(cluster["report_ids"]) * (len(cluster["report_ids"]) - 1) // 2
                    for cluster in trial["clusters"]
                ),
            }


def evaluate_phase9(connection: sqlite3.Connection, *, root: Path = PROJECT_ROOT) -> dict:
    approved = {row["report_id"]: normalize_text(row["original_message"]) for row in load_approved_reports(root)}
    rows = list(connection.execute("SELECT report_id, original_message, data_origin FROM reports ORDER BY report_id"))
    if any(origin != "synthetic" for _, _, origin in rows) or {
        report_id: normalize_text(text) for report_id, text, _ in rows
    } != approved:
        raise ValueError("Use only the approved fictional reports for the Phase 9 evaluation.")
    messages = {report_id: text for report_id, text in approved.items() if text}
    started = perf_counter()
    graph = build_evidence_graph(connection, data_origin="synthetic")
    campaigns = discover_campaigns(graph)
    campaign_seconds = round(perf_counter() - started, 6)
    experiments = [cluster_messages(approved, feature=feature) for feature in ("word", "char")]
    # Labels are read only once evidence grouping and unsupervised fitting have finished.
    truth = _truth(root)
    text_groups = _annotated_groups(truth, ("expected_duplicate_group", "expected_template_group"))
    campaign_groups = _annotated_groups(truth, ("expected_campaign_group",))
    relationships = truth["relationship_expectations"]
    controls = [tuple(sorted((row["report_a"], row["report_b"]))) for row in relationships["expected_negative_pairs"]]
    positives = [tuple(sorted((row["report_a"], row["report_b"]))) for row in relationships["expected_positive_pairs"]]
    membership = {report_id: i for i, campaign in enumerate(campaigns) for report_id in campaign["report_ids"]}
    _review_clusters(experiments, _relevance_pairs(text_groups), controls, messages)
    return {
        "evaluation": "synthetic_development_only",
        "versions": {"python": python_version(), "scikit-learn": version("scikit-learn"),
                     "networkx": version("networkx"), "numpy": version("numpy")},
        "campaign_discovery": {
            "elapsed_seconds": campaign_seconds,
            "campaigns": campaigns,
            "reports_outside_candidates": len(approved) - len(membership),
            "reviewed_groups": {
                key: {"expected_reports": report_ids, "exact_component_found": any(
                    report_ids == item["report_ids"] for item in campaigns
                )}
                for key, report_ids in campaign_groups.items()
            },
            "positive_pairs_grouped": sum(a in membership and membership[a] == membership.get(b) for a, b in positives),
            "positive_pairs_reviewed": len(positives),
            "negative_controls_grouped": [pair for pair in controls if pair[0] in membership
                                          and membership[pair[0]] == membership.get(pair[1])],
            "negative_controls_reviewed": len(controls),
        },
        "clustering": experiments,
        "retrieval_comparison": _review_retrieval(connection, messages, text_groups, controls),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Phase 9 on the approved fictional database.")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if not args.database.is_file():
        parser.error("Seed the fictional demonstration database first.")
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        results = evaluate_phase9(connection)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote fictional Phase 9 evaluation to {args.output}")


if __name__ == "__main__":
    main()
