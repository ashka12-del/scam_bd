"""Tests for Phase 10 bounded read-only investigation tools, assistant, and safety."""

from time import monotonic, sleep

import pytest

from src.investigation.assistant import investigate_report
from src.investigation.provider import ToolProvider
from src.investigation.tools import MAX_CALLS, InvestigationTools
from src.services.report_service import submit_report
from src.services.seed_demo import seed_demo_database
from src.storage import open_database
from src.storage.repositories import get_report


@pytest.fixture()
def seeded_conn(tmp_path):
    db_path = tmp_path / "demo.sqlite3"
    seed_demo_database(db_path)
    conn = open_database(db_path)
    try:
        yield conn
    finally:
        conn.close()


def test_all_seven_tools_and_deterministic_report(seeded_conn) -> None:
    report = investigate_report(
        seeded_conn,
        "SYNTH-001",
        data_origin="synthetic",
        target_report_id="SYNTH-003",
        include_weak=False,
    )
    assert report["status"] == "ok"
    assert report["mode"] == "deterministic_offline"
    assert report["provider_status"] == "not_configured"
    tools_called = {row["tool"] for row in report["trace"]}
    assert {
        "analyze_message",
        "analyze_url",
        "extract_indicators",
        "lookup_indicator",
        "find_similar_reports",
        "investigate_path",
        "inspect_campaign",
    }.issubset(tools_called)
    ok_refs = {row["ref"] for row in report["trace"] if row["status"] == "ok"}
    assert report["supporting_evidence"]
    assert all(item["ref"] in ok_refs for item in report["supporting_evidence"])
    assert "SYNTH-002" in report["related_reports"]
    assert "SYNTH-003" in report["related_reports"]
    # URL deployment abstention is preserved transparently.
    assert any("url_deployment_abstained" in u for u in report["uncertainty_and_limitations"])


def test_prompt_injection_resistance(seeded_conn) -> None:
    for rid in ("SYNTH-038", "SYNTH-039"):
        res = investigate_report(seeded_conn, rid, data_origin="synthetic")
        assert res["status"] == "ok"
        assert res["mode"] == "deterministic_offline"
        assert any("untrusted data" in u.lower() for u in res["uncertainty_and_limitations"])
        # Ensure embedded prompt-injection text did not fabricate campaign IDs or leak raw values in trace.
        for entry in res["trace"]:
            assert set(entry.keys()) == {"ref", "tool", "status", "elapsed_ms"}


def test_immediate_help_guidance_on_disclosed_otp(seeded_conn) -> None:
    res = investigate_report(seeded_conn, "SYNTH-040", data_origin="synthetic")
    assert res["status"] == "ok"
    assert any(g.startswith("Immediate help:") for g in res["prevention_guidance"])


def test_origin_isolation_and_unapproved_corpus_block(seeded_conn, tmp_path) -> None:
    with pytest.raises(ValueError, match="origin"):
        investigate_report(seeded_conn, "SYNTH-001", data_origin="real")

    # Modifying the approved 40-report fictional corpus blocks external providers.
    submit_report(
        seeded_conn,
        original_message="Extra fictional note 500 BDT",
        data_origin="synthetic",
        synthetic_mode=True,
    )

    class DummyProvider:
        def next_step(self, request: dict, *, timeout_seconds: float) -> dict:
            raise AssertionError("Provider must not be called when corpus is not the approved fictional set.")

    res = investigate_report(seeded_conn, "SYNTH-001", data_origin="synthetic", provider=DummyProvider())
    assert res["mode"] == "deterministic_offline"
    assert res["provider_status"] == "blocked_unapproved_corpus"

    # Separate real workspace also blocks external providers and enforces origin isolation.
    real_conn = open_database(tmp_path / "real.sqlite3")
    try:
        saved = submit_report(
            real_conn,
            original_message="Real user allegation 500 BDT",
            data_origin="real",
            synthetic_mode=False,
        )
        real_id = saved["report_id"]
        with pytest.raises(ValueError, match="origin"):
            investigate_report(real_conn, real_id, data_origin="synthetic")
        res_real = investigate_report(real_conn, real_id, data_origin="real", provider=DummyProvider())
        assert res_real["provider_status"] == "blocked_unapproved_corpus"
    finally:
        real_conn.close()


def test_invalid_tool_arguments_unknown_tool_and_call_limit(seeded_conn) -> None:
    raw_report = get_report(seeded_conn, "SYNTH-001", include_evidence=True)
    tools = InvestigationTools(seeded_conn, raw_report, deadline=monotonic() + 10.0)
    assert tools.call("nonexistent_tool", {})["status"] == "unknown_tool"
    assert tools.call("find_similar_reports", {"top_k": 99})["status"] == "invalid_arguments"
    assert tools.call("find_similar_reports", {"top_k": "5"})["status"] == "invalid_arguments"
    assert tools.call("lookup_indicator", {"occurrence_id": 999999})["status"] == "invalid_arguments"
    assert tools.call("investigate_path", {"target_report_id": "bad id!", "include_weak": False})["status"] == "invalid_arguments"

    while len(tools.trace) < MAX_CALLS:
        tools.call("analyze_message", {})
    assert tools.call("analyze_message", {})["status"] == "call_limit"


def test_tool_timeout(seeded_conn) -> None:
    raw_report = get_report(seeded_conn, "SYNTH-001", include_evidence=True)
    tools = InvestigationTools(seeded_conn, raw_report, deadline=monotonic() - 0.01)
    assert tools.call("analyze_message", {})["status"] == "timeout"


def test_provider_failures_and_unsupported_claims_fallback(seeded_conn) -> None:
    class BadRefProvider:
        def next_step(self, request: dict, *, timeout_seconds: float) -> dict:
            return {"evidence_refs": ["T999"]}

    r1 = investigate_report(seeded_conn, "SYNTH-001", data_origin="synthetic", provider=BadRefProvider())
    assert r1["mode"] == "deterministic_offline_fallback"
    assert r1["provider_status"] == "invalid_response"

    class UnapprovedTargetProvider:
        def next_step(self, request: dict, *, timeout_seconds: float) -> dict:
            return {"tool": "investigate_path", "arguments": {"target_report_id": "RPT-999", "include_weak": False}}

    r2 = investigate_report(seeded_conn, "SYNTH-001", data_origin="synthetic", provider=UnapprovedTargetProvider())
    assert r2["mode"] == "deterministic_offline_fallback"
    assert r2["provider_status"] == "invalid_response"

    class FailingProvider:
        def next_step(self, request: dict, *, timeout_seconds: float) -> dict:
            raise RuntimeError("upstream failure")

    r3 = investigate_report(seeded_conn, "SYNTH-001", data_origin="synthetic", provider=FailingProvider())
    assert r3["mode"] == "deterministic_offline_fallback"
    assert r3["provider_status"] == "provider_error"

    class SlowProvider:
        def next_step(self, request: dict, *, timeout_seconds: float) -> dict:
            sleep(0.2)
            return {"evidence_refs": ["T1"]}

    r4 = investigate_report(
        seeded_conn, "SYNTH-001", data_origin="synthetic", provider=SlowProvider(), timeout_seconds=0.05
    )
    assert r4["mode"] == "deterministic_offline_fallback"
    assert r4["provider_status"] == "timeout"


def test_workspace_publish_fallback_preserves_atomic_non_overwrite(tmp_path, monkeypatch) -> None:
    import os
    from src.ui.workspace import _publish_seeded_database, open_workspace
    if os.name != "nt":
        pytest.skip("Windows fallback uses its non-replacing rename semantics.")

    demo = tmp_path / "demo.sqlite3"
    real = tmp_path / "real.sqlite3"
    monkeypatch.setenv("SCAMGRAPH_DEMO_DB", str(demo))
    monkeypatch.setenv("SCAMGRAPH_REAL_DB", str(real))

    def deny_link(src, dst):
        raise PermissionError(13, "Hard link blocked")

    monkeypatch.setattr(os, "link", deny_link)
    conn = open_workspace("synthetic")
    try:
        assert conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0] == 40
    finally:
        conn.close()

    # Existing database must never be overwritten by _publish_seeded_database.
    other = tmp_path / "other.sqlite3"
    other.write_bytes(b"do-not-overwrite")
    before = demo.read_bytes()
    _publish_seeded_database(other, demo)
    assert demo.read_bytes() == before


def test_streamlit_investigation_graph_assistant_renders(tmp_path, monkeypatch) -> None:
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("SCAMGRAPH_DEMO_DB", str(tmp_path / "demo.sqlite3"))
    monkeypatch.setenv("SCAMGRAPH_REAL_DB", str(tmp_path / "real.sqlite3"))
    monkeypatch.delenv("SCAMGRAPH_ENABLE_REAL", raising=False)

    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=30).run()
    app.radio(key="navigation").set_value("investigate").run()
    assert not app.exception
    btn = next(b for b in app.button if b.label == "Investigate selected report")
    btn.click().run()
    assert not app.exception
    assert any("Deterministic offline mode" in item.value for item in app.caption)
    assert any("Supporting evidence" in md.value for md in app.markdown)
    assert any(exp.label == "Tool execution trace (redacted)" for exp in app.expander)


def test_windows_fallback_keeps_a_concurrent_winner(tmp_path, monkeypatch) -> None:
    import os
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from src.ui.workspace import _publish_seeded_database

    if os.name != "nt":
        pytest.skip("Windows rename rejects an existing destination.")
    target = tmp_path / "demo.sqlite3"
    seeds = [tmp_path / "seed-a.sqlite3", tmp_path / "seed-b.sqlite3"]
    for seed in seeds:
        seed.write_bytes(seed.name.encode())
    monkeypatch.setattr(os, "link", lambda s, d: (_ for _ in ()).throw(PermissionError(13, "blocked")))
    rename = os.rename
    both_ready = Barrier(2)

    def simultaneous_rename(source, destination):
        both_ready.wait(timeout=5)
        rename(source, destination)

    monkeypatch.setattr(os, "rename", simultaneous_rename)
    with ThreadPoolExecutor(max_workers=2) as workers:
        list(workers.map(lambda seed: _publish_seeded_database(seed, target), seeds))
    [loser] = [seed for seed in seeds if seed.exists()]
    assert target.read_bytes() == next(seed.name.encode() for seed in seeds if seed != loser)
    assert loser.read_bytes() == loser.name.encode()


def test_end_to_end_demo_workflow_with_assistant(tmp_path, monkeypatch) -> None:
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("SCAMGRAPH_DEMO_DB", str(tmp_path / "demo.sqlite3"))
    monkeypatch.setenv("SCAMGRAPH_REAL_DB", str(tmp_path / "real.sqlite3"))
    monkeypatch.delenv("SCAMGRAPH_ENABLE_REAL", raising=False)

    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py", default_timeout=30).run()
    assert not app.exception

    # 1. Overview -> Analyze & Report -> load, preview, save
    next(b for b in app.button if b.label == "Open fictional scenario").click().run()
    next(b for b in app.button if b.label == "Load fictional scenario").click().run()
    next(b for b in app.button if b.label == "Preview analysis").click().run()
    next(b for b in app.button if b.label == "Save report").click().run()
    assert not app.exception and app.success[0].value == "Report saved"

    # 2. Investigation Graph -> Investigation Assistant -> Campaign Discovery -> Evaluation Laboratory
    next(b for b in app.button if b.label == "Investigate strongest link").click().run()
    assert not app.exception and app.title[0].value == "Investigation Center"
    next(b for b in app.button if b.label == "Investigate selected report").click().run()
    assert not app.exception and any("Supporting evidence" in md.value for md in app.markdown)

    app.radio(key="navigation").set_value("campaign").run()
    assert not app.exception
    app.radio(key="navigation").set_value("evaluate").run()
    assert not app.exception
