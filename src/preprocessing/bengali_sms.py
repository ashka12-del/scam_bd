"""Preprocessing pipeline for the Bengali SMS Smishing Dataset.

Produces:
1. Primary evaluation protocol: template-disjoint 7-fold StratifiedGroupKFold
   using template skeletons + character 3-5-gram similarity components.
2. Secondary evaluation protocol: corrected author-supplied stratified splits
   with deterministic train-side normalized deduplication.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import StratifiedGroupKFold

from src.preprocessing.text_preprocessing import (
    check_split_text_overlap,
    classify_script,
    mask_template_skeleton,
    normalize_text,
    sha256_file,
)


def assign_template_groups(
    texts: pd.Series,
    skeletons: pd.Series,
    similarity_threshold: float = 0.85,
) -> pd.Series:
    """Group texts sharing a template skeleton or char 3-5-gram cosine >= threshold."""
    n = len(texts)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    # 1. Union identical template skeletons.
    skel_first: dict[str, int] = {}
    for idx, sk in enumerate(skeletons):
        if sk in skel_first:
            union(idx, skel_first[sk])
        else:
            skel_first[sk] = idx

    # 2. Union high char 3-5-gram similarity pairs (unlabeled similarity clustering only).
    if n > 1:
        vec = TfidfVectorizer(analyzer="char", ngram_range=(3, 5), min_df=1)
        mat = vec.fit_transform(texts.astype(str).tolist())
        sim = (mat @ mat.T).tocoo()
        for r, c, v in zip(sim.row, sim.col, sim.data):
            if r < c and v >= similarity_threshold:
                union(int(r), int(c))

    return pd.Series([f"BN_TPL_{find(i)}" for i in range(n)], index=texts.index)


def deduplicate_author_splits(splits: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Keep the first normalized copy within each split and prioritize held-out rows."""
    heldout = set(splits["validation"]["text_normalized"]) | set(splits["test"]["text_normalized"])
    train = splits["train"]
    return {
        "train": train[~train["text_normalized"].isin(heldout)]
        .drop_duplicates(subset=["text_normalized"], keep="first").reset_index(drop=True),
        "validation": splits["validation"]
        .drop_duplicates(subset=["text_normalized"], keep="first").reset_index(drop=True),
        "test": splits["test"]
        .drop_duplicates(subset=["text_normalized"], keep="first").reset_index(drop=True),
    }


def preprocess_bengali_sms(
    raw_dir: Path,
    output_dir: Path,
    random_state: int = 42,
    similarity_threshold: float = 0.85,
) -> dict:
    """Build primary template-disjoint splits and secondary corrected author splits."""
    output_dir.mkdir(parents=True, exist_ok=True)
    td_dir = output_dir / "template_disjoint"
    td_dir.mkdir(parents=True, exist_ok=True)

    split_files = {
        "train": raw_dir / "train-00000-of-00001.parquet",
        "validation": raw_dir / "validation-00000-of-00001.parquet",
        "test": raw_dir / "test-00000-of-00001.parquet",
    }
    input_sha256 = {k: sha256_file(v) for k, v in split_files.items()}

    dfs: dict[str, pd.DataFrame] = {}
    raw_counts: dict[str, int] = {}
    for split_name, path in split_files.items():
        df = pd.read_parquet(path)
        raw_counts[split_name] = len(df)
        df = df.copy()
        df["text_normalized"] = df["text"].map(normalize_text)
        df["script_type"] = df["text_normalized"].map(classify_script)
        df["template_skeleton"] = df["text_normalized"].map(mask_template_skeleton)
        df["original_split"] = split_name
        df["split"] = split_name
        dfs[split_name] = df

    combined_raw = pd.concat(dfs.values(), ignore_index=True)
    missing_counts = combined_raw[["label", "text", "source"]].isna().sum().to_dict()
    empty_after_norm = int((combined_raw["text_normalized"] == "").sum())
    norm_dups_total = int(combined_raw.duplicated(subset=["text_normalized"]).sum())
    conflicting_labels = int((combined_raw.groupby("text_normalized")["label"].nunique() > 1).sum())
    if conflicting_labels > 0:
        raise ValueError(f"Found {conflicting_labels} conflicting labels after normalization.")

    within_split_dups = {
        k: int(v.duplicated(subset=["text_normalized"]).sum()) for k, v in dfs.items()
    }
    raw_exact_overlap = check_split_text_overlap(
        dfs["train"]["text_normalized"],
        dfs["validation"]["text_normalized"],
        dfs["test"]["text_normalized"],
    )

    # Secondary protocol: corrected author-supplied splits (test & validation intact).
    dfs_clean = deduplicate_author_splits(dfs)
    combined = pd.concat(dfs_clean.values(), ignore_index=True).reset_index(drop=True)

    sec_exact_overlap = check_split_text_overlap(
        dfs_clean["train"]["text_normalized"],
        dfs_clean["validation"]["text_normalized"],
        dfs_clean["test"]["text_normalized"],
    )
    sec_skel_overlap = check_split_text_overlap(
        dfs_clean["train"]["template_skeleton"],
        dfs_clean["validation"]["template_skeleton"],
        dfs_clean["test"]["template_skeleton"],
    )

    out_cols = ["label", "text", "text_normalized", "source", "script_type", "original_split", "split"]
    sec_files = {
        "train": output_dir / "train.parquet",
        "validation": output_dir / "validation.parquet",
        "test": output_dir / "test.parquet",
    }
    # Primary protocol: template-disjoint 7-fold StratifiedGroupKFold (5 train / 1 val / 1 test).
    combined["template_group_id"] = assign_template_groups(
        combined["text_normalized"],
        combined["template_skeleton"],
        similarity_threshold=similarity_threshold,
    )
    if combined["template_group_id"].nunique() < 7:
        raise ValueError("Seven-fold partitioning requires at least seven independent template groups.")
    sgkf = StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=random_state)
    folds = list(sgkf.split(combined, combined["label"], groups=combined["template_group_id"]))
    td_val_df = combined.iloc[folds[0][1]].assign(split="validation").reset_index(drop=True)
    td_test_df = combined.iloc[folds[1][1]].assign(split="test").reset_index(drop=True)
    td_train_idx = [i for f in folds[2:] for i in f[1]]
    td_train_df = combined.iloc[td_train_idx].assign(split="train").reset_index(drop=True)

    td_dfs = {"train": td_train_df, "validation": td_val_df, "test": td_test_df}
    td_cols = out_cols + ["template_group_id"]
    td_files = {
        "train": td_dir / "train.parquet",
        "validation": td_dir / "validation.parquet",
        "test": td_dir / "test.parquet",
    }
    for split_name, out_path in sec_files.items():
        dfs_clean[split_name][out_cols].to_parquet(out_path, index=False)
    for split_name, out_path in td_files.items():
        td_dfs[split_name][td_cols].to_parquet(out_path, index=False)

    pri_exact_overlap = check_split_text_overlap(
        td_train_df["text_normalized"], td_val_df["text_normalized"], td_test_df["text_normalized"]
    )
    pri_skel_overlap = check_split_text_overlap(
        td_train_df["template_skeleton"], td_val_df["template_skeleton"], td_test_df["template_skeleton"]
    )
    pri_group_overlap = check_split_text_overlap(
        td_train_df["template_group_id"], td_val_df["template_group_id"], td_test_df["template_group_id"]
    )

    manifest = {
        "dataset": "bengali_sms_smishing",
        "repository_revision": "9d7c131cc63187c54dfd069d8070776c82f0be45",
        "input_sha256": input_sha256,
        "processed_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_state": random_state,
        "similarity_threshold": similarity_threshold,
        "primary_protocol": {
            "name": "template_disjoint_StratifiedGroupKFold_7fold_5_1_1",
            "directory": "data/processed/bengali_sms/template_disjoint",
            "unique_template_groups": int(combined["template_group_id"].nunique()),
            "split_counts": {k: len(v) for k, v in td_dfs.items()},
            "split_label_counts": {k: v["label"].value_counts().to_dict() for k, v in td_dfs.items()},
            "exact_text_overlap": pri_exact_overlap,
            "template_skeleton_overlap": pri_skel_overlap,
            "template_group_overlap": pri_group_overlap,
            "output_sha256": {k: sha256_file(v) for k, v in td_files.items()},
        },
        "secondary_protocol": {
            "name": "corrected_author_supplied_stratified_splits",
            "directory": "data/processed/bengali_sms",
            "dedup_policy": "Keep validation and test intact; remove within-train normalized duplicates and train rows overlapping validation/test.",
            "split_counts": {k: len(v) for k, v in dfs_clean.items()},
            "split_label_counts": {k: v["label"].value_counts().to_dict() for k, v in dfs_clean.items()},
            "exact_text_overlap": sec_exact_overlap,
            "template_skeleton_overlap": sec_skel_overlap,
            "output_sha256": {k: sha256_file(v) for k, v in sec_files.items()},
        },
        "original_label_definitions": {
            "smish": "fraudulent SMS designed to deceive recipients",
            "promo": "legitimate marketing or commercial SMS",
            "normal": "regular benign SMS",
        },
        "raw_counts": raw_counts,
        "total_raw_count": sum(raw_counts.values()),
        "within_split_normalized_duplicates_raw": within_split_dups,
        "raw_normalized_exact_overlap": raw_exact_overlap,
        "processed_counts": {k: len(v) for k, v in dfs_clean.items()},
        "total_processed_count": len(combined),
        "redundant_rows_removed": int(len(combined_raw) - len(combined)),
        "missing_values": missing_counts,
        "empty_after_normalization": empty_after_norm,
        "normalized_exact_duplicates_raw_total": norm_dups_total,
        "conflicting_labels": conflicting_labels,
        "overall_label_counts": combined["label"].value_counts().to_dict(),
        "source_metadata_counts": combined["source"].value_counts().to_dict(),
        "script_distribution": combined["script_type"].value_counts().to_dict(),
        "exact_text_overlap": sec_exact_overlap,
        "output_sha256": {k: sha256_file(v) for k, v in sec_files.items()},
        "limitations": [
            "'source' metadata is treated as author-provided variety tag, not independently verified language ground truth.",
            "Exact proportions of real, translated, and synthetic messages in the corpus are unknown.",
            "Do not use 'source' as a predictive feature without separate approval.",
        ],
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
