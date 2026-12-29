from contextlib import closing
import json

import pytest

from src.analysis.message_similarity import find_similar_reports
from src.services.report_service import submit_report
from src.storage import open_database


def _submit(db, report_id, message, origin="synthetic"):
    return submit_report(db, report_id=report_id, original_message=message, data_origin=origin,
                         synthetic_mode=origin == "synthetic")


def test_duplicate_template_and_separate_rankings(tmp_path):
    with closing(open_database(tmp_path / "archive.sqlite3")) as db:
        _submit(db, "SYNTH-QUERY", "  Claim your reward ১২৩ at https://example.org/a ")
        _submit(db, "SYNTH-DUP", "Claim your reward ১২৩ at https://example.org/a")
        _submit(db, "SYNTH-TEMPLATE", "Claim your reward 789 at https://example.net/b")
        _submit(db, "SYNTH-PARTIAL", "Your reward is ready. Please claim it.")
        _submit(db, "RPT-REAL", "Claim your reward ১২৩ at https://example.org/a", origin="real")
        result = find_similar_reports(db, "SYNTH-QUERY", data_origin="synthetic", top_k=3)
        assert result["candidate_count"] == 3
        assert result["exact_duplicate_count"] == result["template_match_count"] == 1
        assert [row["report_id"] for row in result["exact_duplicates"]] == ["SYNTH-DUP"]
        assert [row["report_id"] for row in result["template_matches"]] == ["SYNTH-TEMPLATE"]
        for key in ("word_matches", "character_matches"):
            ids = [row["report_id"] for row in result[key]]
            assert ids[0] == "SYNTH-DUP"
            assert result[key][0]["cosine_similarity"] == pytest.approx(1)
            assert "SYNTH-QUERY" not in ids and "RPT-REAL" not in ids
        word = {row["report_id"]: row["cosine_similarity"] for row in result["word_matches"]}
        char = {row["report_id"]: row["cosine_similarity"] for row in result["character_matches"]}
        assert word["SYNTH-PARTIAL"] != pytest.approx(char["SYNTH-PARTIAL"])
        assert "https://example.org/a" not in json.dumps(result)
        assert db.execute("SELECT COUNT(*) FROM reports").fetchone()[0] == 5


def test_limits_empty_and_origin_validation(tmp_path):
    with closing(open_database(tmp_path / "archive.sqlite3")) as db:
        submit_report(db, report_id="RPT-DESC", incident_description="Description only.")
        assert find_similar_reports(db, "RPT-DESC", data_origin="real")["status"] == "no_message"
        assert find_similar_reports(db, "RPT-DESC", data_origin="synthetic")["status"] == "not_found"
        _submit(db, "RPT-A", ".", origin="real")
        _submit(db, "RPT-B", ".", origin="real")
        result = find_similar_reports(db, "RPT-A", data_origin="real", top_k=1)
        assert len(result["exact_duplicates"]) == 1
        assert result["character_matches"] == []
        with pytest.raises(ValueError, match="data origin"):
            find_similar_reports(db, "RPT-A", data_origin=None)
        with pytest.raises(ValueError, match="top_k"):
            find_similar_reports(db, "RPT-A", data_origin="real", top_k=True)
