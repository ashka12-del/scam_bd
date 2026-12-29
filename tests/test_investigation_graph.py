from contextlib import closing
from html.parser import HTMLParser
import json
import re

import networkx as nx

from src.graph.campaigns import discover_campaigns
from src.graph.evaluate_demo import evaluate_demo
from src.graph.evidence_graph import build_evidence_graph, direct_relationships, explain_path, report_node
from src.graph.visualization import investigation_report_labels, render_graph_html, write_graph_html
from src.services.report_service import submit_report
from src.services.seed_demo import seed_demo_database
from src.storage import open_database


def _submit(db, suffix, text):
    return submit_report(db, report_id=f"SYNTH-{suffix}", incident_description=text,
                         data_origin="synthetic", synthetic_mode=True)


def test_new_report_changes_rebuilt_graph_and_roles_are_required_on_both_sides(tmp_path):
    with closing(open_database(tmp_path / "new.sqlite3")) as db:
        first = "Pay a fee to PAYMENT_ID_701."
        _submit(db, "ANCHOR", first)
        _submit(db, "UNKNOWN", "Reference PAYMENT_ID_701.")
        _submit(db, "SUPPORT", "Customer support at TEST-SUPPORT-122.")
        _submit(db, "OTHER-SUPPORT", "Customer support at TEST-SUPPORT-122.")
        before = build_evidence_graph(db, data_origin="synthetic")
        assert not direct_relationships(before, "SYNTH-ANCHOR", "SYNTH-UNKNOWN")
        assert explain_path(before, "SYNTH-SUPPORT", "SYNTH-OTHER-SUPPORT")["status"] == "no_path"
        assert explain_path(before, "SYNTH-ANCHOR", "SYNTH-NEW")["status"] == "report_not_found"
        _submit(db, "NEW", "Please send a deposit to PAYMENT_ID_701.")
        after = build_evidence_graph(db, data_origin="synthetic")
        assert report_node("SYNTH-NEW") not in before
        path = explain_path(after, "SYNTH-ANCHOR", "SYNTH-NEW")
        assert (path["status"], path["relationship"], path["strength"], path["traversal_cost"]) == (
            "ok", "direct", "strong", 2,
        )
        assert nx.is_bipartite(after)
        for side in path["hops"][0]["evidence_sides"]:
            assert side["provenance"]["source_kind"] == "synthetic_fixture"
            evidence = side["evidence"][0]
            assert evidence["contextual_role"] == "requested_payment_receiver"
            original = first if side["report_id"] == "SYNTH-ANCHOR" else "Please send a deposit to PAYMENT_ID_701."
            assert original[evidence["start_offset"]:evidence["end_offset"]] == "PAYMENT_ID_701"


def test_otp_destinations_do_not_join_payment_reports_or_form_a_campaign(tmp_path):
    with closing(open_database(tmp_path / "credential-destinations.sqlite3")) as db:
        _submit(db, "OTP-A", "Send your OTP to 01712345678.")
        _submit(db, "OTP-B", "Send your password to our bKash agent at 01712345678.")
        _submit(db, "PAY-A", "Send 500 BDT to 01712345678 to send your OTP.")
        _submit(db, "PAY-B", "Pay 300 BDT to 01712345678.")
        graph = build_evidence_graph(db, data_origin="synthetic")
    assert not direct_relationships(graph, "SYNTH-OTP-A", "SYNTH-OTP-B", include_weak=True)
    assert explain_path(graph, "SYNTH-OTP-A", "SYNTH-PAY-A", include_weak=True)["status"] == "no_path"
    payment_path = explain_path(graph, "SYNTH-PAY-A", "SYNTH-PAY-B")
    assert (payment_path["relationship"], payment_path["strength"]) == ("direct", "strong")
    assert [group["report_ids"] for group in discover_campaigns(graph)] == [["SYNTH-PAY-A", "SYNTH-PAY-B"]]


def test_weighted_path_prefers_strong_indirect_over_weak_direct(tmp_path):
    with closing(open_database(tmp_path / "weighted.sqlite3")) as db:
        _submit(db, "A", "Pay a fee to PAYMENT_ID_711. Click https://a.example.org/start.")
        _submit(db, "B", "Pay a fee to PAYMENT_ID_711. Pay a fee to PAYMENT_ID_712.")
        _submit(db, "C", "Pay a fee to PAYMENT_ID_712. Click https://b.example.org/finish.")
        _submit(db, "D", "Click https://c.example.org/login.")
        graph = build_evidence_graph(db, data_origin="synthetic")
        direct = direct_relationships(graph, "SYNTH-A", "SYNTH-C", include_weak=True)
        assert [(hop["indicator_type"], hop["strength"], hop["traversal_cost"]) for hop in direct] == [
            ("registered_domain", "weak", 8),
        ]
        for side in direct[0]["evidence_sides"]:
            assert side["evidence"][0]["supporting_url_occurrence_id"]
        best = explain_path(graph, "SYNTH-A", "SYNTH-C", include_weak=True)
        assert (best["relationship"], best["strength"], best["traversal_cost"]) == ("indirect", "strong", 4)
        assert explain_path(graph, "SYNTH-A", "SYNTH-D")["status"] == "no_path"
        weak = explain_path(graph, "SYNTH-A", "SYNTH-D", include_weak=True)
        assert (weak["relationship"], weak["strength"], weak["traversal_cost"]) == ("direct", "weak", 8)


def test_full_url_is_distinct_and_origin_does_not_bridge(tmp_path):
    with closing(open_database(tmp_path / "origins.sqlite3")) as db:
        text = "Click https://example.net/shared?a=1."
        _submit(db, "URL-ONE", text)
        _submit(db, "URL-TWO", text)
        _submit(db, "URL-OTHER-QUERY", "Click https://example.net/shared?a=2.")
        submit_report(db, report_id="RPT-CURATED", incident_description=text, data_origin="curated")
        graph = build_evidence_graph(db, data_origin="synthetic")
        assert report_node("RPT-CURATED") not in graph
        assert direct_relationships(graph, "SYNTH-URL-ONE", "SYNTH-URL-TWO")[0]["indicator_type"] == "url"
        assert direct_relationships(graph, "SYNTH-URL-ONE", "SYNTH-URL-OTHER-QUERY") == []
        assert explain_path(graph, "SYNTH-URL-ONE", "RPT-CURATED")["status"] == "report_not_found"


class ResourceTags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.external = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in {"src", "href", "srcset", "action"}:
                self.external.append((tag, key, value))


def test_offline_html_uses_aliases_and_does_not_emit_untrusted_markup(tmp_path):
    with closing(open_database(tmp_path / "export.sqlite3")) as db:
        _submit(db, "PRIVATE-ID", "Click https://sensitive.example.org/login.")
        graph = build_evidence_graph(db, data_origin="synthetic")
    injected = '</script><img src="https://example.net/unsafe">'
    graph.graph["data_origin"] = injected
    graph.nodes[report_node("SYNTH-PRIVATE-ID")]["verification_status"] = injected
    page = render_graph_html(graph)
    assert "sensitive.example.org" not in page and "SYNTH-PRIVATE-ID" not in page and injected not in page
    investigation = render_graph_html(
        graph, compact=True, display_labels=investigation_report_labels(graph),
        endpoints=("SYNTH-PRIVATE-ID", "SYNTH-PRIVATE-ID"),
    )
    assert "SYNTH-PRIVATE-ID" not in investigation and injected not in investigation
    parser = ResourceTags()
    parser.feed(page)
    assert parser.external == []
    assert "connect-src 'none'" in page and "new vis.Network" in page
    match = re.search(r'id="graph-data">([^<]+)<', page)
    payload = json.loads(match[1])
    assert len(payload["edges"]) >= 1
    assert {node["id"].split("-")[0] for node in payload["nodes"]} == {"report", "indicator"}
    for node in payload["nodes"]:
        assert "<" not in node["title"]
    path = write_graph_html(graph, tmp_path / "offline.html")
    assert path.read_text(encoding="utf-8") == page


def test_investigation_labels_follow_selected_direction_instead_of_report_order(tmp_path):
    with closing(open_database(tmp_path / "labels.sqlite3")) as db:
        _submit(db, "001", "Pay a fee to PAYMENT_ID_701.")
        _submit(db, "003", "Pay a fee to PAYMENT_ID_701.")
        graph = build_evidence_graph(db, data_origin="synthetic")
    source, destination = "SYNTH-003", "SYNTH-001"
    page = render_graph_html(
        graph, compact=True, display_labels=investigation_report_labels(graph),
        endpoints=(source, destination), path=explain_path(graph, source, destination),
    )
    match = re.search(r'id="graph-data">([^<]+)<', page)
    payload = json.loads(match[1])
    assert {node["label"] for node in payload["nodes"] if node["id"].startswith("report-")} == {
        "From\nSYNTH-003", "To\nSYNTH-001",
    }
    assert payload["steps"][0]["reports"] == [source, destination]
    assert "PAYMENT_ID_701" not in page


def test_approved_fixture_path_and_negative_controls(tmp_path):
    database = tmp_path / "fictional.sqlite3"
    seed_demo_database(database)
    with closing(open_database(database)) as db:
        audit, graph = evaluate_demo(db)
    assert audit["graph"]["bipartite"]
    assert audit["graph"]["evidence_occurrences"] == sum(
        len(edge["occurrences"]) for _, _, edge in graph.edges(data=True)
    )
    assert audit["positive_pairs"] and all(row["strong_direct_found"] for row in audit["positive_pairs"])
    assert audit["negative_controls"] and not any(
        row["strong_direct_found"] or row["strong_path_found"] for row in audit["negative_controls"]
    )
    demo = next(row for row in audit["path_checks"] if row["path_id"] == "DEMO_PATH_01")
    assert demo["matched_annotated_route"] and demo["strength"] == "strong"
