"""Read-only duplicate, template and lexical retrieval over historical reports."""

import sqlite3

from sklearn.metrics.pairwise import cosine_similarity

from src.ml.multilingual import make_multilingual_features
from src.preprocessing.text_preprocessing import mask_template_skeleton, normalize_text
from src.storage.schema import ORIGINS

_LIMITATION = "Text similarity helps prioritize review. It does not measure fraud probability or common ownership."


def _rank(query: str, reports: list[dict], texts: list[str], kind: str, top_k: int) -> list[dict]:
    if not texts:
        return []
    # The archive is the reference collection. Its terms need not occur twice
    # in a small case history; do not change the fitted classifier features.
    vectorizer = make_multilingual_features(kind).set_params(min_df=1)
    try:
        archive = vectorizer.fit_transform(texts)
    except ValueError as error:
        if "empty vocabulary" not in str(error):
            raise
        return []
    vector = vectorizer.transform([query])
    if vector.nnz == 0:
        return []
    scores = cosine_similarity(vector, archive)[0]
    ranked = sorted(
        ((float(score), report) for score, report in zip(scores, reports, strict=True) if score > 0),
        key=lambda item: (-item[0], item[1]["report_id"]),
    )
    return [{**report, "cosine_similarity": min(1.0, score)} for score, report in ranked[:top_k]]


def find_similar_reports(
    connection: sqlite3.Connection, report_id: str, *, data_origin: str, top_k: int = 5,
) -> dict:
    """Compare one stored message to other reports of the same explicit origin."""
    if data_origin not in ORIGINS:
        raise ValueError("Choose a single valid data origin.")
    if type(top_k) is not int or not 1 <= top_k <= 50:
        raise ValueError("top_k must be an integer from 1 to 50.")
    if not isinstance(report_id, str) or not report_id.strip():
        raise ValueError("A query report ID is required.")
    query_row = connection.execute(
        "SELECT original_message FROM reports WHERE report_id = ? AND data_origin = ?",
        (report_id, data_origin),
    ).fetchone()
    query = normalize_text(query_row[0]) if query_row is not None else ""
    result = {
        "report_id": report_id, "data_origin": data_origin, "top_k": top_k,
        "status": "not_found" if query_row is None else "no_message" if not query else "ok",
        "candidate_count": 0,
        "exact_duplicate_count": 0, "exact_duplicates": [],
        "template_match_count": 0, "template_matches": [],
        "word_matches": [], "character_matches": [], "limitation": _LIMITATION,
    }
    if not query:
        return result
    reports, texts = [], []
    for candidate_id, reported_at, verification, message in connection.execute(
        """SELECT report_id, reported_at, verification_status, original_message
           FROM reports
           WHERE data_origin = ? AND report_id <> ? AND original_message IS NOT NULL
           ORDER BY report_id""", (data_origin, report_id),
    ):
        normalized = normalize_text(message)
        if normalized:
            reports.append({"report_id": candidate_id, "reported_at": reported_at,
                            "verification_status": verification, "data_origin": data_origin})
            texts.append(normalized)
    template = mask_template_skeleton(query)
    matches = list(zip(reports, texts, strict=True))
    exact = [report for report, text in matches if text == query]
    # Show non-identical matches here so duplicates have their own explanation.
    masked = [report for report, text in matches if text != query and mask_template_skeleton(text) == template]
    return {
        **result, "candidate_count": len(reports),
        "exact_duplicate_count": len(exact), "exact_duplicates": exact[:top_k],
        "template_match_count": len(masked), "template_matches": masked[:top_k],
        "word_matches": _rank(query, reports, texts, "word", top_k),
        "character_matches": _rank(query, reports, texts, "char", top_k),
    }
