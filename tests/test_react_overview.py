"""Focused tests for the optional React Overview API."""

from contextlib import closing
import sqlite3

import pytest

pytest.importorskip("fastapi")

from fastapi import HTTPException, Response

from src.api.app import create_app
from src.api.overview import build_overview, fictional_snapshot
from src.services.report_service import submit_report
from src.services.seed_demo import seed_demo_database
from src.storage.database import open_database


@pytest.fixture
def seeded_database(tmp_path):
    path = tmp_path / "overview.sqlite3"
    seed_demo_database(path)
    return path


def endpoint(database, suffix):
    app = create_app(database, serve_frontend=False)
    return next(route.endpoint for route in app.routes if route.path == "/api/v1/overview" + suffix)


def test_overview_uses_stored_data_and_safe_fields(seeded_database):
    get = endpoint(seeded_database, "")
    headers = Response()
    result = get(headers)
    assert headers.headers["cache-control"] == "no-store"
    assert result.workspace == "fictional"
    assert result.metrics.model_dump() == {"reports": 40, "indicators": 63, "groups": 7, "linked_reports": 22}
    assert sum(row.count for row in result.daily_reports) == 40
    assert result.preview is not None and result.preview.references
    payload = result.model_dump_json()
    assert all(text not in payload for text in ("PAYMENT_ID_", "original_message", "submitted_url", "TEST-PHONE"))

    with closing(open_database(seeded_database)) as db:
        submit_report(db, original_message="A fictional follow-up with no shared identifier.",
                      data_origin="synthetic", synthetic_mode=True, report_id="SYNTH-OVERVIEW-TEST")
    updated = get(Response())
    assert updated.metrics.reports == 41
    assert updated.recent_reports[0].reference == "SYNTH-OVERVIEW-TEST"


def test_graph_preview_is_offline_and_masked(seeded_database):
    response = endpoint(seeded_database, "/graph-preview")()
    html = response.body.decode()
    assert "new vis.Network" in html
    assert "connect-src 'none'" in html
    assert "Strong evidence link" in html
    assert not any(value in html for value in ("PAYMENT_ID_", "SYNTH-", "https://jobs.example"))


def test_missing_database_is_not_created(tmp_path):
    missing = tmp_path / "missing.sqlite3"
    with pytest.raises(HTTPException, match="fictional workspace") as exc:
        endpoint(missing, "")(Response())
    assert exc.value.status_code == 503
    assert not missing.exists()


def test_wrong_origin_is_rejected_and_empty_is_distinct(seeded_database):
    with closing(sqlite3.connect(seeded_database)) as connection, connection:
        connection.execute(
            "UPDATE reports SET data_origin='real', verification_status='unverified' WHERE report_id='SYNTH-001'"
        )
    with pytest.raises(HTTPException) as exc:
        endpoint(seeded_database, "")(Response())
    assert exc.value.status_code == 503
    with closing(sqlite3.connect(seeded_database)) as connection, connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("DELETE FROM reports")
    with fictional_snapshot(seeded_database) as graph:
        empty = build_overview(graph)
    assert empty.metrics.reports == 0 and empty.preview is None
    assert endpoint(seeded_database, "/graph-preview")().status_code == 204
