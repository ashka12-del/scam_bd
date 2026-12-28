"""Aggregate, privacy-safe Exploratory Data Analysis (EDA) and Plotly charts."""

from __future__ import annotations

import json
import urllib.parse
from pathlib import Path

import pandas as pd
import plotly.express as px


def _load_processed_splits(processed_dir: Path, ext: str) -> pd.DataFrame:
    frames = []
    for sp in ("train", "validation", "test"):
        fp = processed_dir / f"{sp}.{ext}"
        frames.append(pd.read_parquet(fp) if ext == "parquet" else pd.read_csv(fp))
    return pd.concat(frames, ignore_index=True)


def run_dataset_eda(processed_root: Path, reports_eda_dir: Path) -> dict:
    """Compute aggregate EDA statistics and save Plotly HTML charts without PII or raw URLs."""
    reports_eda_dir.mkdir(parents=True, exist_ok=True)

    # 1. English SMS EDA
    en_manifest = json.loads((processed_root / "english_sms" / "manifest.json").read_text(encoding="utf-8"))
    df_en = _load_processed_splits(processed_root / "english_sms", "csv")
    en_lens = df_en["text_normalized"].astype(str).str.len()
    en_eda = {
        "raw_count": en_manifest["raw_count"],
        "processed_count": en_manifest["processed_count"],
        "class_distribution": en_manifest["processed_label_counts"],
        "imbalance_ratio_ham_to_spam": round(
            en_manifest["processed_label_counts"]["ham"] / en_manifest["processed_label_counts"]["spam"], 2
        ),
        "length_summary": en_lens.describe().round(2).to_dict(),
        "url_pattern_count": int(df_en["text_normalized"].str.contains(r"https?://|www\.", case=False, regex=True).sum()),
        "phone_pattern_count": int(df_en["text_normalized"].str.contains(r"\b(?:\+?\d[\d\-\s]{7,}\d)\b", regex=True).sum()),
        "amount_pattern_count": int(df_en["text_normalized"].str.contains(r"(?:\$|£|€|USD|BDT|Tk)\s*\d+|\d+\s*(?:USD|BDT|Tk|tk)", case=False, regex=True).sum()),
        "duplicates_removed": en_manifest["normalized_exact_duplicate_texts"],
        "split_counts": en_manifest["split_counts"],
    }

    fig_en_cls = px.bar(
        x=list(en_eda["class_distribution"].keys()),
        y=list(en_eda["class_distribution"].values()),
        labels={"x": "Label", "y": "Message Count"},
        title="English SMS (Processed) — Class Distribution",
    )
    fig_en_cls.write_html(reports_eda_dir / "english_sms_class_distribution.html", include_plotlyjs="cdn")

    fig_en_len = px.histogram(
        df_en.assign(char_length=en_lens),
        x="char_length",
        color="label",
        nbins=50,
        barmode="overlay",
        title="English SMS (Processed) — Message Length Distribution",
    )
    fig_en_len.write_html(reports_eda_dir / "english_sms_length_distribution.html", include_plotlyjs="cdn")

    # 2. Bengali SMS EDA
    bn_manifest = json.loads((processed_root / "bengali_sms" / "manifest.json").read_text(encoding="utf-8"))
    df_bn = _load_processed_splits(processed_root / "bengali_sms", "parquet")
    bn_lens = df_bn["text_normalized"].astype(str).str.len()
    cross_tab = pd.crosstab(df_bn["source"], df_bn["label"]).to_dict()
    bn_eda = {
        "raw_count": bn_manifest["total_raw_count"],
        "processed_count": bn_manifest["total_processed_count"],
        "class_distribution": bn_manifest["overall_label_counts"],
        "source_metadata_distribution": bn_manifest["source_metadata_counts"],
        "script_distribution": bn_manifest["script_distribution"],
        "class_by_source_metadata": cross_tab,
        "length_summary": bn_lens.describe().round(2).to_dict(),
        "split_counts": bn_manifest["processed_counts"],
        "primary_template_disjoint_splits": bn_manifest["primary_protocol"]["split_counts"],
        "primary_template_group_overlap": bn_manifest["primary_protocol"]["template_group_overlap"],
        "exact_text_overlap": bn_manifest["exact_text_overlap"],
        "template_skeleton_overlap": bn_manifest["secondary_protocol"]["template_skeleton_overlap"],
    }

    ct_df = df_bn.groupby(["source", "label"]).size().reset_index(name="count")
    fig_bn_src = px.bar(
        ct_df,
        x="source",
        y="count",
        color="label",
        barmode="group",
        title="Bengali SMS — Class Distribution by Source Language Tag",
    )
    fig_bn_src.write_html(reports_eda_dir / "bengali_sms_class_by_source.html", include_plotlyjs="cdn")

    # 3. PhiUSIIL URL EDA (aggregate only, no raw URLs printed)
    url_manifest = json.loads((processed_root / "phiusiil" / "manifest.json").read_text(encoding="utf-8"))
    df_url = _load_processed_splits(processed_root / "phiusiil", "parquet")
    url_lens = df_url["URL"].astype(str).str.len()
    is_https = df_url["URL"].astype(str).map(lambda u: urllib.parse.urlsplit(u).scheme.lower() == "https")
    host_counts = df_url["host"].value_counts()
    url_eda = {
        "raw_count": url_manifest["raw_count"],
        "processed_count": url_manifest["processed_count"],
        "class_distribution_encoded": url_manifest["processed_label_counts"],
        "url_length_summary": url_lens.describe().round(2).to_dict(),
        "https_rate_overall": round(float(is_https.mean()), 4),
        "https_rate_by_label": {
            str(k): round(float(v), 4) for k, v in is_https.groupby(df_url["label"]).mean().to_dict().items()
        },
        "unique_hosts": url_manifest["unique_hosts"],
        "unique_registered_domains": url_manifest["unique_registered_domains"],
        "hosts_with_multiple_urls": int((host_counts > 1).sum()),
        "duplicates_removed": url_manifest["exact_duplicate_urls_removed"],
        "split_counts": url_manifest["split_counts"],
        "registered_domain_overlap": url_manifest["registered_domain_overlap"],
        "host_overlap": url_manifest["host_overlap"],
    }

    url_label_df = pd.DataFrame({
        "Label": ["Phishing (0)", "Legitimate (1)"],
        "Count": [
            url_manifest["processed_label_counts"].get("0", url_manifest["processed_label_counts"].get(0, 0)),
            url_manifest["processed_label_counts"].get("1", url_manifest["processed_label_counts"].get(1, 0)),
        ],
    })
    fig_url_cls = px.bar(
        url_label_df,
        x="Label",
        y="Count",
        title="PhiUSIIL URL Dataset (Processed) — Class Distribution",
    )
    fig_url_cls.write_html(reports_eda_dir / "phiusiil_class_distribution.html", include_plotlyjs="cdn")

    summary = {"english_sms": en_eda, "bengali_sms": bn_eda, "phiusiil": url_eda}
    (reports_eda_dir / "eda_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
