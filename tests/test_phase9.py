from contextlib import closing

import pytest

from src.analysis.evaluate_phase9 import evaluate_phase9
from src.analysis.message_clustering import cluster_messages
from src.graph.campaigns import discover_campaigns
from src.graph.evidence_graph import build_evidence_graph, direct_relationships
from src.services.report_service import submit_report
from src.services.seed_demo import seed_demo_database
from src.storage import open_database


def _submit(db, name, message, date, incident=None, *, origin="synthetic"):
    prefix = "SYNTH" if origin == "synthetic" else "RPT"
    return submit_report(
        db, report_id=f"{prefix}-{name}", incident_description=message,
        data_origin=origin, synthetic_mode=origin == "synthetic", reported_at=date, incident_at=incident,
    )


def test_campaign_updates_utc_activity_and_distinct_report_degree(tmp_path):
    with closing(open_database(tmp_path / "campaign.sqlite3")) as db:
        _submit(db, "A", "Pay a fee to PAYMENT_ID_701. Pay a fee to PAYMENT_ID_701. Pay a fee to PAYMENT_ID_702.",
                "2026-12-02T00:10:00+06:00", "2026-11-30T12:00:00Z")
        _submit(db, "B", "Pay a fee to PAYMENT_ID_701. Pay a fee to PAYMENT_ID_702.",
                "2026-12-01T20:00:00Z")
        _submit(db, "UNKNOWN", "Reference PAYMENT_ID_701.", "2026-12-01T21:00:00Z")
        before = build_evidence_graph(db, data_origin="synthetic")
        assert discover_campaigns(before)[0]["report_count"] == 2
        _submit(db, "NEW", "Pay a fee to PAYMENT_ID_702.", "2026-12-03T01:00:00Z", "2026-11-29T02:00:00Z")
        after = build_evidence_graph(db, data_origin="synthetic")
        assert discover_campaigns(before)[0]["report_count"] == 2
        [campaign] = discover_campaigns(after)
        assert campaign["kind"] == "candidate_campaign"
        assert campaign["report_ids"] == ["SYNTH-A", "SYNTH-B", "SYNTH-NEW"]
        highest, next_indicator = campaign["shared_indicators"]
        assert highest["connected_report_count"] == 3
        assert highest["degree_centrality"] == 1
        assert next_indicator["connected_report_count"] == 2
        assert next_indicator["degree_centrality"] == pytest.approx(2 / 3)
        assert len(next_indicator["evidence_by_report"][0]["occurrences"]) == 2
        assert campaign["shared_evidence_types"] == ["payment_id"]
        reporting = campaign["reporting_activity"]
        assert reporting["first_at"] == "2026-12-01T18:10:00+00:00"
        assert reporting["last_at"] == "2026-12-03T01:00:00+00:00"
        assert reporting["daily_counts_utc"] == {"2026-12-01": 2, "2026-12-03": 1}
        assert reporting["peak_days_utc"] == ["2026-12-01"]
        assert reporting["peak_daily_count"] == 2
        incidents = campaign["incident_activity"]
        assert incidents["daily_counts_utc"] == {"2026-11-29": 1, "2026-11-30": 1}
        assert incidents["missing_or_invalid_count"] == 1


def test_domain_can_help_investigation_without_merging_campaigns_or_origins(tmp_path):
    with closing(open_database(tmp_path / "boundaries.sqlite3")) as db:
        date = "2026-12-01T00:00:00Z"
        first = "Click https://example.org/a."
        for name in ("A", "B"):
            _submit(db, name, first, date)
        for name in ("C", "D"):
            _submit(db, name, "Click https://example.org/b.", date)
        for name in ("SUPPORT-1", "SUPPORT-2"):
            _submit(db, name, "Customer support at TEST-SUPPORT-122.", date)
        _submit(db, "REAL", first, date, origin="real")
        graph = build_evidence_graph(db, data_origin="synthetic")
        campaigns = discover_campaigns(graph)
        assert [row["report_ids"] for row in campaigns] == [
            ["SYNTH-A", "SYNTH-B"], ["SYNTH-C", "SYNTH-D"],
        ]
        assert all(row["data_origin"] == "synthetic" for row in campaigns)
        relationship = direct_relationships(graph, "SYNTH-A", "SYNTH-C", include_weak=True)
        assert relationship and all(item["strength"] == "weak" for item in relationship)
        assert not discover_campaigns(build_evidence_graph(db, data_origin="real"))


@pytest.mark.parametrize("feature", ["word", "char"])
def test_clustering_reproducible_with_duplicate_reports(feature):
    texts = {
        "r1": "You won a cash reward", "r2": "  You won a cash reward  ", "r3": "Win a reward today",
        "r4": "Pay a deposit for delivery", "r5": "Pay delivery deposit now", "r6": "", "r7": None,
    }
    first = cluster_messages(texts, feature=feature, candidate_k=(8, 3, 2))
    second = cluster_messages(dict(reversed(list(texts.items()))), feature=feature, candidate_k=(2, 3, 8))
    for result in (first, second):
        assert result.pop("elapsed_seconds") >= 0
        for trial in result["trials"]:
            assert trial.pop("elapsed_seconds") >= 0
    assert first == second
    assert first["distinct_feature_samples"] == 4
    assert first["blank_reports"] == 2
    assert first["unavailable_k"] == [8]
    baseline, two, three = first["trials"]
    assert [trial["k"] for trial in first["trials"]] == [1, 2, 3]
    assert baseline["silhouette"] is None and two["silhouette"] is not None
    assert baseline["wcss"] >= two["wcss"] >= three["wcss"]
    for trial in (two, three):
        members = next(row["report_ids"] for row in trial["clusters"] if "r1" in row["report_ids"])
        assert "r2" in members
        assert all(row["representative_terms"] and row["representative_report_ids"] for row in trial["clusters"])


def test_invalid_and_degenerate_clustering_inputs():
    for bad in [(True,), (1,), (), ("2",), None]:
        with pytest.raises(ValueError, match="candidate K"):
            cluster_messages({}, feature="char", candidate_k=bad)
    with pytest.raises(ValueError, match="word or char"):
        cluster_messages({}, feature="both")
    with pytest.raises(ValueError, match="report IDs"):
        cluster_messages({"r1": 27}, feature="word")
    empty = cluster_messages({"r1": ".", "r2": None}, feature="char")
    assert empty["unrepresented_nonblank_reports"] == 1 and empty["trials"] == []
    too_small = cluster_messages({"r1": "fake prize", "r2": "SAMPLE", "r3": "FAKE PRIZE"}, feature="word")
    assert too_small["distinct_feature_samples"] == 2
    assert too_small["status"] == "insufficient_distinct_samples"


def test_phase9_approved_fixture_annotations_and_no_unapproved_export(tmp_path):
    path = tmp_path / "fixture.sqlite3"
    seed_demo_database(path)
    with closing(open_database(path)) as db:
        audit = evaluate_phase9(db)
        _submit(db, "UNAPPROVED", "This is a new fictional test report.", "2026-12-11T00:00:00Z")
        with pytest.raises(ValueError, match="approved fictional reports"):
            evaluate_phase9(db)
    result = audit["campaign_discovery"]
    assert result["positive_pairs_grouped"] == result["positive_pairs_reviewed"] == 8
    assert result["reviewed_groups"] and not result["negative_controls_grouped"]
    for group in result["reviewed_groups"].values():
        assert any(set(group["expected_reports"]) <= set(row["report_ids"]) for row in result["campaigns"])
    assert audit["retrieval_comparison"]["hits"]["punctuation_variant"] >= (
        audit["retrieval_comparison"]["hits"]["template_matches"]
    )
    assert {item["feature"] for item in audit["clustering"]} == {"word", "char"}
