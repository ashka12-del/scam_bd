"""Preprocessing pipeline for the UCI SMS Spam Collection (English SMS)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from src.preprocessing.text_preprocessing import (
    check_split_text_overlap,
    mask_template_skeleton,
    normalize_text,
    sha256_file,
)


def preprocess_english_sms(
    raw_path: Path,
    output_dir: Path,
    random_state: int = 42,
) -> dict:
    """Load, deduplicate, split (70/15/15 stratified), and save UCI SMS Spam Collection.

    Preserves original 'ham' and 'spam' labels without relabeling spam as scam.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    input_sha256 = sha256_file(raw_path)

    df_raw = pd.read_csv(
        raw_path,
        sep="\t",
        header=None,
        names=["label", "text"],
        quoting=3,
        encoding="utf-8",
    )

    raw_count = len(df_raw)
    raw_label_counts = df_raw["label"].value_counts().to_dict()
    raw_exact_dups = int(df_raw.duplicated(subset=["text"]).sum())

    df = df_raw.copy()
    df["text_normalized"] = df["text"].map(normalize_text)
    df = df[df["text_normalized"] != ""].copy()

    norm_exact_dups = int(df.duplicated(subset=["text_normalized"]).sum())
    conflicting_labels = int((df.groupby("text_normalized")["label"].nunique() > 1).sum())
    if conflicting_labels > 0:
        raise ValueError(f"Found {conflicting_labels} conflicting labels after normalization.")

    df = df.drop_duplicates(subset=["text_normalized"], keep="first").reset_index(drop=True)
    df["template_skeleton"] = df["text_normalized"].map(mask_template_skeleton)
    unique_skeletons = int(df["template_skeleton"].nunique())
    near_dup_count = int(len(df) - unique_skeletons)

    # Stratified group-aware ~71.4 / 14.3 / 14.3 split (7 folds: 5 train, 1 val, 1 test)
    # grouped by template_skeleton so near-duplicate spam templates do not leak across splits.
    sgkf = StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=random_state)
    folds = list(sgkf.split(df, df["label"], groups=df["template_skeleton"]))
    val_idx = folds[0][1]
    test_idx = folds[1][1]
    train_idx = [i for f in folds[2:] for i in f[1]]

    train_df = df.iloc[train_idx].assign(split="train").reset_index(drop=True)
    val_df = df.iloc[val_idx].assign(split="validation").reset_index(drop=True)
    test_df = df.iloc[test_idx].assign(split="test").reset_index(drop=True)

    overlap = check_split_text_overlap(
        train_df["text_normalized"],
        val_df["text_normalized"],
        test_df["text_normalized"],
    )
    skel_overlap = check_split_text_overlap(
        train_df["template_skeleton"],
        val_df["template_skeleton"],
        test_df["template_skeleton"],
    )

    cols = ["label", "text", "text_normalized", "split"]
    out_files = {
        "train": output_dir / "train.csv",
        "validation": output_dir / "validation.csv",
        "test": output_dir / "test.csv",
        "combined": output_dir / "english_sms_processed.csv",
    }
    train_df[cols].to_csv(out_files["train"], index=False, encoding="utf-8")
    val_df[cols].to_csv(out_files["validation"], index=False, encoding="utf-8")
    test_df[cols].to_csv(out_files["test"], index=False, encoding="utf-8")
    pd.concat([train_df[cols], val_df[cols], test_df[cols]], ignore_index=True).to_csv(
        out_files["combined"], index=False, encoding="utf-8"
    )

    manifest = {
        "dataset": "uci_sms_spam",
        "input_file": str(raw_path).replace("\\", "/"),
        "input_sha256": input_sha256,
        "processed_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_state": random_state,
        "split_strategy": "StratifiedGroupKFold_7fold_5_1_1_by_template_skeleton_after_exact_dedup",
        "original_label_definitions": {"ham": "legitimate SMS", "spam": "unsolicited SMS (not strictly scam)"},
        "raw_count": raw_count,
        "raw_label_counts": raw_label_counts,
        "raw_exact_duplicate_texts": raw_exact_dups,
        "normalized_exact_duplicate_texts": norm_exact_dups,
        "conflicting_labels": conflicting_labels,
        "processed_count": len(df),
        "processed_label_counts": df["label"].value_counts().to_dict(),
        "near_duplicate_skeletons_remaining": near_dup_count,
        "split_counts": {
            "train": len(train_df),
            "validation": len(val_df),
            "test": len(test_df),
        },
        "split_label_counts": {
            "train": train_df["label"].value_counts().to_dict(),
            "validation": val_df["label"].value_counts().to_dict(),
            "test": test_df["label"].value_counts().to_dict(),
        },
        "exact_text_overlap": overlap,
        "template_skeleton_overlap": skel_overlap,
        "output_sha256": {k: sha256_file(v) for k, v in out_files.items()},
        "limitations": [
            "Spam label covers general unsolicited messages, not exclusively financial scams.",
            "7-fold StratifiedGroupKFold yields ~71.4%/14.3%/14.3% proportions while eliminating coarse template_skeleton overlap across splits.",
        ],
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
