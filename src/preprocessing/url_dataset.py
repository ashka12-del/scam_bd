"""Leakage-aware preprocessing pipeline for the PhiUSIIL Phishing URL Dataset.

Uses offline tldextract public-suffix extraction for registered-domain grouping.
"""

from __future__ import annotations

import json
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import tldextract
from sklearn.model_selection import GroupShuffleSplit

from src.preprocessing.text_preprocessing import sha256_file

# Offline-only extractor using bundled Public Suffix List snapshot (zero network calls).
_OFFLINE_TLD_EXTRACTOR = tldextract.TLDExtract(suffix_list_urls=())


def extract_passive_host(url: str) -> str:
    """Extract normalized lowercase hostname locally without any network request."""
    parsed = urllib.parse.urlsplit(str(url).strip())
    host = (parsed.hostname or "").strip().lower()
    return host if host else "<missing_host>"


def extract_registered_domain(url: str) -> str:
    """Extract eTLD+1 registered domain offline, falling back to host for IPs/single labels."""
    host = extract_passive_host(url)
    if host == "<missing_host>":
        return "<missing_host>"
    ext = _OFFLINE_TLD_EXTRACTOR(host)
    reg = ext.top_domain_under_public_suffix
    return reg.lower() if reg else host


def preprocess_phiusiil_urls(
    raw_csv_path: Path,
    output_dir: Path,
    random_state: int = 42,
) -> dict:
    """Deduplicate PhiUSIIL URLs, drop precomputed/HTML features, and split by registered domain.

    Target encoding verified against official UCI documentation:
    1 = legitimate (134,850 raw), 0 = phishing (100,945 raw).
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    input_sha256 = sha256_file(raw_csv_path)

    df_raw = pd.read_csv(raw_csv_path, usecols=["URL", "label"])
    raw_count = len(df_raw)
    raw_label_counts = {int(k): int(v) for k, v in df_raw["label"].value_counts().to_dict().items()}
    missing_url = int(df_raw["URL"].isna().sum())
    missing_label = int(df_raw["label"].isna().sum())

    df = df_raw.dropna(subset=["URL", "label"]).copy()
    df["URL"] = df["URL"].astype(str).str.strip()
    df["label"] = df["label"].astype(int)

    exact_dup_urls = int(df.duplicated(subset=["URL"]).sum())
    conflicting_labels = int((df.groupby("URL")["label"].nunique() > 1).sum())
    if conflicting_labels > 0:
        raise ValueError(f"Found {conflicting_labels} conflicting labels for identical URLs.")

    df = df.drop_duplicates(subset=["URL"], keep="first").reset_index(drop=True)
    df["host"] = df["URL"].map(extract_passive_host)
    df["registered_domain"] = df["URL"].map(extract_registered_domain)

    if df["registered_domain"].nunique() < 4:
        raise ValueError("The 70/15/15 split requires at least four registered-domain groups.")

    # Group-aware 70 / 15 / 15 split by offline registered domain so no apex domain spans splits.
    gss1 = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=random_state)
    train_idx, temp_idx = next(gss1.split(df, df["label"], groups=df["registered_domain"]))
    train_df = df.iloc[train_idx].copy()
    temp_df = df.iloc[temp_idx].reset_index(drop=True)

    gss2 = GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=random_state)
    val_idx, test_idx = next(gss2.split(temp_df, temp_df["label"], groups=temp_df["registered_domain"]))
    val_df = temp_df.iloc[val_idx].copy()
    test_df = temp_df.iloc[test_idx].copy()

    train_df = train_df.assign(split="train").reset_index(drop=True)
    val_df = val_df.assign(split="validation").reset_index(drop=True)
    test_df = test_df.assign(split="test").reset_index(drop=True)

    tr_doms = set(train_df["registered_domain"])
    va_doms = set(val_df["registered_domain"])
    te_doms = set(test_df["registered_domain"])
    domain_overlap = {
        "train_val_domain_overlap": len(tr_doms & va_doms),
        "train_test_domain_overlap": len(tr_doms & te_doms),
        "val_test_domain_overlap": len(va_doms & te_doms),
    }

    tr_hosts = set(train_df["host"])
    va_hosts = set(val_df["host"])
    te_hosts = set(test_df["host"])
    host_overlap = {
        "train_val_host_overlap": len(tr_hosts & va_hosts),
        "train_test_host_overlap": len(tr_hosts & te_hosts),
        "val_test_host_overlap": len(va_hosts & te_hosts),
    }

    out_cols = ["URL", "label", "host", "registered_domain", "split"]
    out_files = {
        "train": output_dir / "train.parquet",
        "validation": output_dir / "validation.parquet",
        "test": output_dir / "test.parquet",
    }
    train_df[out_cols].to_parquet(out_files["train"], index=False)
    val_df[out_cols].to_parquet(out_files["validation"], index=False)
    test_df[out_cols].to_parquet(out_files["test"], index=False)

    manifest = {
        "dataset": "phiusiil_phishing_urls",
        "input_file": str(raw_csv_path).replace("\\", "/"),
        "input_sha256": input_sha256,
        "processed_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_state": random_state,
        "split_strategy": "GroupShuffleSplit_by_offline_registered_domain_70_15_15",
        "original_label_definitions": {"1": "legitimate", "0": "phishing"},
        "excluded_columns_note": "All 54 precomputed webpage/HTML and dataset-derived columns excluded; only raw URL and label retained.",
        "raw_count": raw_count,
        "raw_label_counts": raw_label_counts,
        "missing_url": missing_url,
        "missing_label": missing_label,
        "exact_duplicate_urls_removed": exact_dup_urls,
        "conflicting_labels": conflicting_labels,
        "processed_count": len(df),
        "processed_label_counts": {int(k): int(v) for k, v in df["label"].value_counts().to_dict().items()},
        "unique_hosts": int(df["host"].nunique()),
        "unique_registered_domains": int(df["registered_domain"].nunique()),
        "split_counts": {
            "train": len(train_df),
            "validation": len(val_df),
            "test": len(test_df),
        },
        "split_label_counts": {
            "train": {int(k): int(v) for k, v in train_df["label"].value_counts().to_dict().items()},
            "validation": {int(k): int(v) for k, v in val_df["label"].value_counts().to_dict().items()},
            "test": {int(k): int(v) for k, v in test_df["label"].value_counts().to_dict().items()},
        },
        "registered_domain_overlap": domain_overlap,
        "host_overlap": host_overlap,
        "output_sha256": {k: sha256_file(v) for k, v in out_files.items()},
        "limitations": [
            "Bundled offline Public Suffix List snapshot is used without live network updates.",
            "100% of legitimate (1) URLs in PhiUSIIL use HTTPS vs. 48.63% of phishing (0) URLs.",
        ],
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
