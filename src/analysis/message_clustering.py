"""Exploratory K-Means over word or character TF-IDF, independent of evidence."""

from collections.abc import Mapping
from time import perf_counter

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from threadpoolctl import threadpool_limits

from src.ml.multilingual import make_multilingual_features
from src.preprocessing.text_preprocessing import normalize_text

SEED = 42
DEFAULT_K = (2, 3, 4, 5, 6, 7, 8)


def _elbow(points: list[dict]) -> dict:
    """Measure the bend relative to a straight line joining the WCSS endpoints."""
    if len(points) < 4 or points[0]["wcss"] <= points[-1]["wcss"]:
        return {"status": "insufficient_curve", "distances": []}
    first, last = points[0], points[-1]
    distances = []
    for row in points[1:-1]:
        x = (row["k"] - first["k"]) / (last["k"] - first["k"])
        y = (row["wcss"] - last["wcss"]) / (first["wcss"] - last["wcss"])
        distances.append({"k": row["k"], "distance": float((1 - x - y) / np.sqrt(2))})
    largest = max(distances, key=lambda row: row["distance"])
    return {
        "status": "exploratory",
        "distances": distances,
        "largest_bend_k": largest["k"] if largest["distance"] > 0 else None,
    }


def _summarize_clusters(model, vectors, report_groups: list[list[str]], terms) -> list[dict]:
    distances = model.transform(vectors)
    summaries = []
    for label, center in enumerate(model.cluster_centers_):
        indices = np.flatnonzero(model.labels_ == label)
        nearest = sorted(indices, key=lambda i: (distances[i, label], report_groups[i][0]))
        top_terms = sorted(np.flatnonzero(center > 0), key=lambda i: (-center[i], terms[i]))[:6]
        summaries.append({
            "cluster": label,
            "distinct_samples": len(indices),
            "report_ids": sorted(report_id for i in indices for report_id in report_groups[i]),
            "representative_report_ids": [report_groups[i][0] for i in nearest[:3]],
            "representative_terms": [str(terms[i]) for i in top_terms],
        })
    return summaries


def cluster_messages(messages: Mapping[str, str | None], *, feature: str, candidate_k=DEFAULT_K) -> dict:
    """Fit on distinct nonzero vectors. Keep all incident IDs in the resulting clusters."""
    started = perf_counter()
    if feature not in ("word", "char"):
        raise ValueError("Choose word or char TF-IDF.")
    try:
        candidates = tuple(candidate_k)
    except TypeError:
        raise ValueError("Provide integer candidate K values of at least 2.") from None
    if not candidates or any(type(k) is not int or k < 2 for k in candidates):
        raise ValueError("Provide integer candidate K values of at least 2.")
    candidates = sorted(set(candidates))
    if not isinstance(messages, Mapping) or any(
        not isinstance(report_id, str) or not report_id.strip() or
        (message is not None and not isinstance(message, str))
        for report_id, message in messages.items()
    ):
        raise ValueError("Provide report IDs mapped to text or None.")

    normalized = {}
    for report_id, message in sorted(messages.items()):
        text = normalize_text(message)
        if text:
            normalized.setdefault(text, []).append(report_id)
    vectorizer = make_multilingual_features(feature).set_params(min_df=1)
    distinct = {}
    if normalized:
        try:
            all_vectors = vectorizer.fit_transform(normalized).tocsr()
        except ValueError as error:
            if "empty vocabulary" not in str(error):
                raise
        else:
            all_vectors.sort_indices()
            for i, report_ids in enumerate(normalized.values()):
                start, end = all_vectors.indptr[i:i + 2]
                if start < end:
                    key = (all_vectors.indices[start:end].tobytes(), all_vectors.data[start:end].tobytes())
                    _, members = distinct.setdefault(key, (i, []))
                    members.extend(report_ids)

    options = [k for k in candidates if k < len(distinct)]
    covered = sum(len(ids) for _, ids in distinct.values())
    result = {
        "feature": feature,
        "seed": SEED,
        "n_init": 10,
        "input_reports": len(messages),
        "blank_reports": len(messages) - sum(map(len, normalized.values())),
        "unrepresented_nonblank_reports": sum(map(len, normalized.values())) - covered,
        "distinct_feature_samples": len(distinct),
        "unavailable_k": sorted(set(candidates) - set(options)),
        "status": "ok" if options else "insufficient_distinct_samples",
        "trials": [],
    }
    if options:
        vectors = all_vectors[[i for i, _ in distinct.values()]]
        report_groups = [sorted(ids) for _, ids in distinct.values()]
        terms = vectorizer.get_feature_names_out()
        # Avoid excess thread startup for this small exploratory workload.
        with threadpool_limits(limits=1):
            for k in [1, *options]:
                tick = perf_counter()
                model = KMeans(n_clusters=k, random_state=SEED, n_init=10).fit(vectors)
                labels_found = len(np.unique(model.labels_))
                silhouette = silhouette_score(vectors, model.labels_) if 1 < labels_found < len(distinct) else None
                result["trials"].append({
                    "k": k,
                    "wcss": float(model.inertia_),
                    "silhouette": None if silhouette is None else float(silhouette),
                    "labels_found": labels_found,
                    "elapsed_seconds": round(perf_counter() - tick, 6),
                    "clusters": _summarize_clusters(model, vectors, report_groups, terms) if k > 1 else [],
                })
    result["elbow"] = _elbow(result["trials"])
    result["elapsed_seconds"] = round(perf_counter() - started, 6)
    return result
