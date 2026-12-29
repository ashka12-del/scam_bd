from contextlib import closing
from pathlib import Path
import sqlite3

import pytest
from streamlit.testing.v1 import AppTest

from src.graph.evidence_graph import build_evidence_graph, explain_path
from src.services.indicator_search import search_indicator
from src.services.report_service import submit_report
from src.storage import open_database
from src.ui import evaluation
from src.ui.presentation import PAGES
from src.ui.workspace import DEMO_FIELDS, open_workspace, preview_report, save_draft

APP = Path(__file__).resolve().parents[1] / "app.py"


@pytest.fixture
def isolated_paths(tmp_path, monkeypatch):
    demo, real = tmp_path / "demo.sqlite3", tmp_path / "real.sqlite3"
    monkeypatch.setenv("SCAMGRAPH_DEMO_DB", str(demo))
    monkeypatch.setenv("SCAMGRAPH_REAL_DB", str(real))
    monkeypatch.delenv("SCAMGRAPH_ENABLE_REAL", raising=False)
    return demo, real


def _button(app, name):
    return next(button for button in app.button if button.label == name)


def _page(app, name):
    return app.radio(key="navigation").set_value(name).run()


def _count(path):
    with closing(open_database(path)) as db:
        return db.execute("SELECT COUNT(*) FROM reports").fetchone()[0]


def test_every_page_and_evaluation_section_renders(isolated_paths):
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    metrics = {item.label: item.value for item in app.metric}
    assert metrics["Stored reports"] == "40"
    assert metrics["Distinct indicators"] == "63"
    assert metrics["Candidate campaigns"] == "7"
    assert metrics["Strongly linked reports"] == "22"
    assert len(app.get("plotly_chart")) == 2
    for name in ("analyze", "verify", "investigate", "campaign", "evaluate"):
        _page(app, name)
        assert not app.exception, name
        assert app.title[0].value == PAGES[name]
    for name in ("English SMS", "Multilingual SMS", "URL intelligence", "Extraction & graph", "K-Means & retrieval"):
        app.radio(key="navigation").set_value("evaluate")
        next(widget for widget in app.radio if widget.label == "Evaluation area").set_value(name).run()
        assert not app.exception, name
        assert not app.warning or name == "URL intelligence"
        assert app.dataframe, name
        if name == "English SMS":
            assert app.selectbox[0].value == "nb_combined"
        if name == "Multilingual SMS":
            assert app.selectbox(key="eval_model_primary").value == "svm_combined"


def test_complete_demo_submission_reruns_and_dynamic_investigation(isolated_paths):
    demo, real = isolated_paths
    app = AppTest.from_file(APP, default_timeout=30).run()
    _button(app, "Open fictional scenario").click().run()
    _button(app, "Load fictional scenario").click().run()
    assert "অর্ডারের তথ্য।" in app.text_area(key="synthetic_form_original_message").value
    _button(app, "Preview analysis").click().run()
    assert not app.exception and _count(demo) == 40
    assert "Extracted evidence" in [item.label for item in app.tabs]
    assert any(item.label == "URL classification" and item.value == "Abstained" for item in app.metric)
    report_id = app.session_state["synthetic_draft"]["report_id"]
    app.run()
    assert _count(demo) == 40
    _button(app, "Save report").click().run()
    assert not app.exception and app.success[0].value == "Report saved"
    for _ in range(3):
        app.run()
        assert not app.exception
    assert _count(demo) == 41 and not real.exists()
    assert not any(button.label == "Save report" for button in app.button)
    with closing(open_database(demo)) as db:
        assert db.execute("SELECT original_message FROM reports WHERE report_id = ?", (report_id,)).fetchone()[0] == (
            DEMO_FIELDS["original_message"]
        )
        history = search_indicator(db, "payment_id", "PAYMENT_ID_001", data_origin="synthetic", synthetic_mode=True)
        assert report_id in {report["report_id"] for report in history["history"]["reports"]}
        graph = build_evidence_graph(db, data_origin="synthetic")
        assert explain_path(graph, report_id, "SYNTH-001")["strength"] == "strong"
    _button(app, "Investigate strongest link").click().run()
    assert not app.exception and app.title[0].value == "Investigation Center"
    assert app.selectbox(key="synthetic_graph_from").value == report_id
    assert any(item.label == "Evidence strength" and item.value == "Strong" for item in app.metric)
    app.selectbox(key="synthetic_graph_to").select("SYNTH-003").run()
    assert any(item.label == "Relationship" and item.value == "Indirect" for item in app.metric)
    _page(app, "overview")
    _page(app, "investigate")
    assert app.selectbox(key="synthetic_graph_from").value == report_id
    assert app.selectbox(key="synthetic_graph_to").value == "SYNTH-003"
    app.selectbox(key="synthetic_graph_to").select("SYNTH-006").run()
    assert any("No eligible path" in item.value for item in app.info)
    _button(app, "Find campaigns for this report").click().run()
    assert not app.exception and app.title[0].value == "Campaign Intelligence"
    evidence_tables = [table.value for table in app.dataframe if "Type" in table.value.columns]
    assert evidence_tables and all(not table["Type"].isin(["Unavailable", "None"]).any() for table in evidence_tables)
    assert any("4 of 7" in item.value for item in app.caption)
    app.selectbox(key="synthetic_candidate_report_0").select(report_id).run()
    _button(app, "Investigate report").click().run()
    assert not app.exception and app.selectbox(key="synthetic_graph_from").value == report_id
    _page(app, "analyze")
    _button(app, "Look up this indicator").click().run()
    assert not app.exception and app.title[0].value == "Verify Before Paying"
    assert any(item.label == "Matching reports" and int(item.value) >= 2 for item in app.metric)
    _button(app, "Open matching report").click().run()
    assert not app.exception and app.selectbox(key="synthetic_graph_from").value == report_id
    assert _count(demo) == 41


def test_explorer_lookup_validation_and_masking(isolated_paths):
    app = AppTest.from_file(APP, default_timeout=30).run()
    _page(app, "verify")
    app.selectbox(key="synthetic_lookup_type").select("Payment identifier").run()
    app.text_input[0].input("PAYMENT_ID_001")
    _button(app, "Search evidence").click().run()
    assert not app.exception
    assert int(next(metric for metric in app.metric if metric.label == "Matching reports").value) >= 2
    assert "PAYMENT_ID_001" not in app.dataframe[0].value.to_string()
    next(widget for widget in app.radio if widget.label == "Lookup mode").set_value("Pre-payment check").run()
    app.text_input[0].input("not a number")
    _button(app, "Search evidence").click().run()
    assert any("valid identifier" in item.value for item in app.warning)


def test_empty_demo_database_file_is_reseeded(isolated_paths):
    demo_path, _ = isolated_paths
    demo_path.write_bytes(b"")
    with closing(open_workspace("synthetic")) as demo:
        assert demo.execute("SELECT COUNT(*) FROM reports").fetchone()[0] == 40


def test_database_isolation_and_idempotent_retry(isolated_paths):
    demo_path, real_path = isolated_paths
    with closing(open_workspace("synthetic")) as demo, closing(open_workspace("real")) as real:
        save_draft(demo, DEMO_FIELDS, "synthetic", "SYNTH-RETRY")
        save_draft(demo, DEMO_FIELDS, "synthetic", "SYNTH-RETRY")
        save_draft(demo, DEMO_FIELDS, "synthetic", "SYNTH-NEW-INCIDENT")
        save_draft(real, DEMO_FIELDS, "real", "RPT-LOCAL")
        with pytest.raises(sqlite3.IntegrityError, match="fictional|synthetic"):
            submit_report(demo, incident_description="Real mode does not write into the demo.")
        assert build_evidence_graph(real, data_origin="synthetic").number_of_nodes() == 0
    assert _count(demo_path) == 42
    assert _count(real_path) == 1
    with closing(open_workspace("synthetic")) as demo:
        assert demo.execute("SELECT COUNT(*) FROM reports").fetchone()[0] == 42


def test_validation_missing_results_and_models(isolated_paths, tmp_path, monkeypatch):
    app = AppTest.from_file(APP, default_timeout=30).run()
    _page(app, "analyze")
    _button(app, "Preview analysis").click().run()
    assert any("valid evidence" in item.value for item in app.error)
    from src.analysis import message_intelligence

    monkeypatch.setattr(message_intelligence, "assess_model",
                        lambda *args: {"status": "abstained", "label": None, "reason": "model_missing"})
    app.text_area(key="synthetic_form_original_message").set_value(DEMO_FIELDS["original_message"])
    _button(app, "Preview analysis").click().run()
    assert not app.exception
    assert any("classifier abstained" in item.value for item in app.warning)
    assert preview_report(DEMO_FIELDS, "synthetic")["indicators"]
    monkeypatch.setattr(evaluation, "EVALUATION_ROOT", tmp_path / "missing")
    _page(app, "evaluate")
    assert not app.exception
    assert any("Aggregate result unavailable" in item.value for item in app.warning)


def test_real_mode_requires_loopback(isolated_paths, monkeypatch):
    monkeypatch.setenv("SCAMGRAPH_ENABLE_REAL", "1")
    import streamlit as st

    get_option = st.get_option
    monkeypatch.setattr(st, "get_option", lambda key: "127.0.0.1" if key == "server.address" else get_option(key))
    local = AppTest.from_file(APP, default_timeout=30).run()
    next(widget for widget in local.selectbox if widget.label == "Workspace").select("Local real evidence").run()
    assert not local.exception
    assert next(item for item in local.metric if item.label == "Stored reports").value == "0"
    monkeypatch.setattr(st, "get_option", lambda key: "0.0.0.0" if key == "server.address" else get_option(key))
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert not any(widget.label == "Workspace" for widget in app.selectbox)
