import sqlite3
from contextlib import closing

import pytest

from src.extraction.evaluate_indicators import development_evaluation
from src.services.indicator_search import pre_payment_check, search_indicator
from src.services.report_service import submit_report
from src.services.seed_demo import seed_demo_database
from src.storage import open_database
from src.storage.repositories import DuplicateReportError, get_report, update_verification_status
from src.storage.schema import SCHEMA_VERSION


@pytest.fixture
def db(tmp_path):
    with closing(open_database(tmp_path / "evidence.sqlite3")) as connection:
        yield connection


def test_schema_foreign_keys_and_literal_user_text(db):
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")} == {
        "reports", "indicators", "indicator_occurrences", "analysis_results",
    }
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        db.execute("INSERT INTO analysis_results(report_id,service,analysis_version,result_json) VALUES (?,?,?,?)",
                   ("missing", "url", "v1", "{}"))
    original = "   O'Brien's receipt has a semicolon; leave this evidence exactly as quoted.  "
    submitted = submit_report(db, report_id="RPT-LITERAL", incident_description=original)
    assert submitted["status"] == "saved"
    assert get_report(db, "RPT-LITERAL", include_evidence=True)["incident_description"] == original
    assert get_report(db, "RPT-LITERAL'") is None
    assert "incident_description" not in get_report(db, "RPT-LITERAL")
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        db.execute("UPDATE reports SET incident_description = ? WHERE report_id = ?", ("overwrite", "RPT-LITERAL"))


def test_failed_analysis_write_rolls_back_all_tables(db):
    db.execute("""CREATE TRIGGER refuse_analysis BEFORE INSERT ON analysis_results
                  BEGIN SELECT RAISE(ABORT, 'fictional I/O failure'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="fictional"):
        submit_report(db, report_id="RPT-ATOMIC", submitted_url="https://example.org/login?q=1")
    for table in ("reports", "indicators", "indicator_occurrences", "analysis_results"):
        assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


def test_duplicate_ids_but_separate_incident_records_and_private_history(db):
    msg = "Caller 01712345678 called. Support at 01712345678 helped."
    submit_report(db, report_id="RPT-ONE", original_message=msg, reported_at="2026-12-01T10:00:00+06:00")
    with pytest.raises(DuplicateReportError):
        submit_report(db, report_id="RPT-ONE", incident_description="Different evidence.")
    submit_report(db, report_id="RPT-TWO", original_message=msg, reported_at="2026-12-03T00:00:00Z",
                  data_origin="curated")
    history = search_indicator(db, "phone", "+8801712345678", limit=1)["history"]
    assert history["distinct_report_count"] == 2
    assert history["occurrence_count"] == 4
    assert history["suspicious_role_report_count"] == 2
    assert history["first_reported_at"] == "2026-12-01T04:00:00.000000+00:00"
    assert history["last_reported_at"] == "2026-12-03T00:00:00.000000+00:00"
    assert history["truncated"] and history["reports"][0]["report_id"] == "RPT-TWO"
    assert {row["contextual_role"] for row in history["reports"][0]["occurrences"]} == {
        "reported_caller", "customer_support_contact",
    }
    assert "01712345678" not in str(history)
    update_verification_status(db, "RPT-ONE", "under_review", reviewer="fixture review", reason="Check evidence.")
    update_verification_status(db, "RPT-ONE", "verified", reviewer="fixture review", reason="Evidence reviewed.")
    selected = search_indicator(db, "phone", "01712345678", data_origin="real", verification_status="verified")["history"]
    assert selected["distinct_report_count"] == 1 and selected["reports"][0]["report_id"] == "RPT-ONE"
    assert get_report(db, "RPT-ONE", include_evidence=True)["original_message"] == msg


def test_submission_preserves_url_abstention_and_url_host_separate(db):
    url = "https://Shop.Example.org/pay?invoice=2"
    saved = submit_report(db, report_id="RPT-URL", submitted_url=url)
    assert saved["url_classification_status"] == "abstained"
    full = get_report(db, saved["report_id"], include_evidence=True)
    assert full["submitted_url"] == url
    assert full["analysis_results"]["url"]["prediction"]["reason"] == "url_deployment_abstained"
    assert full["analysis_results"]["url"]["prediction"]["label"] is None
    assert search_indicator(db, "url", "https://shop.example.org/pay?invoice=2")["history"]["distinct_report_count"] == 1
    assert search_indicator(db, "url", "https://shop.example.org/pay?invoice=3")["history"]["distinct_report_count"] == 0
    assert search_indicator(db, "hostname", "shop.example.org")["history"]["distinct_report_count"] == 1
    assert search_indicator(db, "registered_domain", "example.org")["history"]["distinct_report_count"] == 1
    with pytest.raises(ValueError, match="incident evidence"):
        submit_report(db, original_message=" \t\u200b ", incident_description=" ")


def test_pre_payment_origin_isolation_and_scoped_social_search(db):
    submit_report(
        db, report_id="SYNTH-LOCAL", data_origin="synthetic", synthetic_mode=True,
        incident_description="Please send 500 BDT to PAYMENT_ID_001. Facebook page @SameName.",
    )
    assert pre_payment_check(db, "payment_id", "PAYMENT_ID_001")["status"] == "invalid_query"
    checked = pre_payment_check(db, "payment_id", "PAYMENT_ID_001", include_synthetic=True)
    assert checked["history"]["distinct_report_count"] == checked["history"]["synthetic_report_count"] == 1
    assert "not proof of fraud" in checked["guidance"][0]
    submit_report(db, report_id="RPT-SOCIAL", incident_description="Instagram @SameName.")
    assert search_indicator(db, "social_handle", "SameName", scope="instagram")["history"]["distinct_report_count"] == 1
    assert search_indicator(db, "social_handle", "SameName", scope="facebook")["history"]["synthetic_report_count"] == 1
    assert search_indicator(db, "social_handle", "SameName")["status"] == "invalid_query"
    with pytest.raises(ValueError, match="not allowed"):
        update_verification_status(db, "SYNTH-LOCAL", "under_review", reviewer="fixture user", reason="Test transition.")


def test_demonstration_is_idempotent_and_path_links_are_extracted(tmp_path):
    demo = tmp_path / "separate-fictional.sqlite3"
    first, second = seed_demo_database(demo), seed_demo_database(demo)
    assert first["reports_inserted"] == second["already_present"] == 40
    assert second["reports_inserted"] == 0
    assert first["indicator_count"] == second["indicator_count"]
    assert first["occurrence_count"] == second["occurrence_count"]
    recorded = development_evaluation(database=demo)
    assert all(row["extracted_on_both_sides"] and row["historical_lookup_returned_both"]
               for row in recorded["expected_demo_path_pair_checks"])
    assert all(row["passed"] for row in recorded["role_negative_controls"])
    assert recorded["round_trip_valid_spans"] == recorded["observed_occurrences"]
    with closing(open_database(demo)) as connection:
        with pytest.raises(sqlite3.IntegrityError, match="synthetic only|only synthetic"):
            submit_report(connection, report_id="RPT-REAL", incident_description="Local real evidence test.")
