"""Integration and leakage-verification tests for preprocessed datasets."""

import json
import os
from pathlib import Path

import pandas as pd
import pytest

from src.preprocessing.bengali_sms import assign_template_groups, deduplicate_author_splits, preprocess_bengali_sms
from src.preprocessing.english_sms import preprocess_english_sms
from src.preprocessing.text_preprocessing import check_split_text_overlap, mask_template_skeleton, normalize_text, sha256_file
from src.preprocessing.url_dataset import (
    _OFFLINE_TLD_EXTRACTOR,
    extract_passive_host,
    extract_registered_domain,
    preprocess_phiusiil_urls,
)


def _require_local_files(*paths: Path) -> None:
    """Skip local-artifact checks on a fresh clone unless strict mode is requested."""
    missing = [str(path) for path in paths if not path.exists()]
    if missing:
        message = "Local dataset artifacts are not stored in Git: " + ", ".join(missing)
        if os.environ.get("SCAMGRAPH_REQUIRE_LOCAL_ARTIFACTS") == "1":
            pytest.fail(message)
        pytest.skip(message)


def test_raw_dataset_integrity_checksums() -> None:
    expected = {
        Path("data/raw/uci_sms_spam/SMSSpamCollection"): "7d039a24a6083ed9ef0f806ebad56bbb976e3aeb8de05669173bfdc4996c239d",
        Path("data/raw/phiusiil/data.csv"): "a236549cd369cd80bd478ff8e1779cbf44c58d5c3f79f7a51a1adbed7d06d1c6",
    }
    _require_local_files(*expected)
    for path, digest in expected.items():
        assert sha256_file(path) == digest


def test_synthetic_english_dedup_and_reproducible_splits(tmp_path: Path) -> None:
    raw = tmp_path / "SMSSpamCollection"
    tags = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel",
            "india", "juliet", "kilo", "lima", "mike", "november"]
    rows = [f"ham\tLegitimate message about {t}" for t in tags]
    rows += [f"spam\tSynthetic offer for {t} prize" for t in tags[:7]]
    rows.append("spam\tSynthetic offer for alpha prize")  # exact duplicate
    raw.write_text("\n".join(rows), encoding="utf-8")

    m1 = preprocess_english_sms(raw, tmp_path / "out1", random_state=42)
    m2 = preprocess_english_sms(raw, tmp_path / "out2", random_state=42)
    assert m1["raw_count"] == 22
    assert m1["processed_count"] == 21
    assert m1["exact_text_overlap"] == {"train_val_overlap": 0, "train_test_overlap": 0, "val_test_overlap": 0}
    assert m1["template_skeleton_overlap"] == {"train_val_overlap": 0, "train_test_overlap": 0, "val_test_overlap": 0}
    assert m1["output_sha256"] == m2["output_sha256"]


def test_synthetic_url_registered_domain_isolation(tmp_path: Path) -> None:
    raw_csv = tmp_path / "urls.csv"
    records = []
    for i in range(10):
        records.append({"URL": f"https://one.scamgraph-fixture-{i}.com.bd/a", "label": i % 2, "LineOfCode": 100})
        records.append({"URL": f"https://two.scamgraph-fixture-{i}.com.bd/b", "label": i % 2, "LineOfCode": 200})
    records.append(records[0].copy())
    pd.DataFrame(records).to_csv(raw_csv, index=False)

    manifest = preprocess_phiusiil_urls(raw_csv, tmp_path / "url_out", random_state=42)
    assert manifest["raw_count"] == 21
    assert manifest["exact_duplicate_urls_removed"] == 1
    assert manifest["host_overlap"] == {
        "train_val_host_overlap": 0,
        "train_test_host_overlap": 0,
        "val_test_host_overlap": 0,
    }
    assert not any(manifest["registered_domain_overlap"].values())
    frames = [pd.read_parquet(tmp_path / "url_out" / f"{split}.parquet") for split in ("train", "validation", "test")]
    for frame in frames:
        assert list(frame.columns) == ["URL", "label", "host", "registered_domain", "split"]
    combined = pd.concat(frames)
    by_domain = combined.groupby("registered_domain")
    assert len(by_domain) == 10
    assert by_domain.host.nunique().eq(2).all()
    assert by_domain.split.nunique().eq(1).all()
    assert manifest["output_sha256"] == preprocess_phiusiil_urls(raw_csv, tmp_path / "again")["output_sha256"]
    assert extract_passive_host("https://Sub.Example.COM:8080/path") == "sub.example.com"


def test_processed_datasets_zero_leakage_and_labels() -> None:
    _require_local_files(
        Path("data/processed/english_sms/manifest.json"),
        Path("data/processed/bengali_sms/manifest.json"),
        Path("data/processed/phiusiil/manifest.json"),
    )
    en_m = json.loads(Path("data/processed/english_sms/manifest.json").read_text(encoding="utf-8"))
    assert en_m["exact_text_overlap"] == {"train_val_overlap": 0, "train_test_overlap": 0, "val_test_overlap": 0}
    assert set(en_m["processed_label_counts"].keys()) == {"ham", "spam"}

    bn_m = json.loads(Path("data/processed/bengali_sms/manifest.json").read_text(encoding="utf-8"))
    assert set(bn_m["overall_label_counts"].keys()) == {"smish", "normal", "promo"}
    bn_tr = pd.read_parquet("data/processed/bengali_sms/train.parquet")
    bn_te = pd.read_parquet("data/processed/bengali_sms/test.parquet")
    assert check_split_text_overlap(bn_tr["text_normalized"], [], bn_te["text_normalized"])["train_test_overlap"] == 0

    url_m = json.loads(Path("data/processed/phiusiil/manifest.json").read_text(encoding="utf-8"))
    assert url_m["host_overlap"] == {"train_val_host_overlap": 0, "train_test_host_overlap": 0, "val_test_host_overlap": 0}
    assert en_m["template_skeleton_overlap"] == {"train_val_overlap": 0, "train_test_overlap": 0, "val_test_overlap": 0}
    assert bn_m["exact_text_overlap"] == {"train_val_overlap": 0, "train_test_overlap": 0, "val_test_overlap": 0}
    assert en_m["split_counts"] == {"train": 3685, "validation": 738, "test": 737}
    primary = [pd.read_parquet(f"data/processed/bengali_sms/template_disjoint/{s}.parquet") for s in SPLITS]
    assert [len(f) for f in primary] == [4996, 1000, 1000]
    assert not any(check_split_text_overlap(*(f.template_group_id for f in primary)).values())
    urls = [pd.read_parquet(f"data/processed/phiusiil/{s}.parquet", columns=["registered_domain"]) for s in SPLITS]
    assert [len(f) for f in urls] == [170215, 32227, 32928]
    assert not any(check_split_text_overlap(*(f.registered_domain for f in urls)).values())


def test_conflicting_labels_raise_error(tmp_path: Path) -> None:
    raw = tmp_path / "SMSSpamCollection"
    raw.write_text("ham\tDuplicate message\nspam\tDuplicate message\n", encoding="utf-8")
    with pytest.raises(ValueError, match="conflicting labels"):
        preprocess_english_sms(raw, tmp_path / "out", random_state=42)


def _bengali_fixture(tmp_path: Path) -> Path:
    raw_dir = tmp_path / "bn_raw"
    raw_dir.mkdir()
    pd.DataFrame([
        {"label": "smish", "text": "ফ্রি  টাকা   নিন", "source": "Bengali"},
        {"label": "smish", "text": "ফ্রি টাকা নিন", "source": "Bengali"},  # within-train norm dup
        {"label": "promo", "text": "অফার  দেখুন", "source": "Bengali"},  # overlaps val
        {"label": "normal", "text": "ভালো আছি", "source": "Bengali"},
    ]).to_parquet(raw_dir / "train-00000-of-00001.parquet", index=False)
    pd.DataFrame([
        {"label": "promo", "text": "অফার দেখুন", "source": "Bengali"},
    ]).to_parquet(raw_dir / "validation-00000-of-00001.parquet", index=False)
    pd.DataFrame([
        {"label": "normal", "text": "ধন্যবাদ", "source": "Bengali"},
    ]).to_parquet(raw_dir / "test-00000-of-00001.parquet", index=False)

    return raw_dir


SPLITS = ("train", "validation", "test")


def test_synthetic_bengali_normalized_dedup_keeps_heldout_intact(tmp_path: Path) -> None:
    raw_dir = _bengali_fixture(tmp_path)
    original = {s: pd.read_parquet(raw_dir / f"{s}-00000-of-00001.parquet") for s in SPLITS}
    for frame in original.values():
        frame["text_normalized"] = frame.text.map(normalize_text)
    clean = deduplicate_author_splits(original)
    assert {s: len(f) for s, f in clean.items()} == {"train": 2, "validation": 1, "test": 1}
    for split in ("validation", "test"):
        pd.testing.assert_frame_equal(clean[split], original[split])
    assert clean["train"].text.tolist() == original["train"].text.iloc[[0, 3]].tolist()
    assert not any(check_split_text_overlap(*(clean[s].text_normalized for s in SPLITS)).values())
    assert set(pd.concat(clean.values()).label) == {"smish", "normal", "promo"}


def test_bengali_insufficient_groups(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="seven independent template groups"):
        preprocess_bengali_sms(_bengali_fixture(tmp_path), tmp_path / "out")
    assert not list((tmp_path / "out").rglob("*.parquet"))


def test_bengali_partition_reproducibility(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    words = [
        ("orchard", "violin", "quartz", "harbor", "saffron", "nebula", "jigsaw", "tulip"),
        ("canyon", "velvet", "bamboo", "frost", "guitar", "pixel", "waffle", "thunder"),
        ("apricot", "mosaic", "whistle", "cedar", "rhythm", "lantern", "pebble", "squid"),
    ]
    rows = [
        {"label": label, "text": word, "source": "English"}
        for label, group in zip(("smish", "normal", "promo"), words, strict=True)
        for word in group
    ]
    rows.append({"label": "promo", "text": "Offer ১০০ at https://example.com/a", "source": "CodeMix"})
    rows.append({"label": "promo", "text": "Offer ২০০ at https://example.org/b", "source": "CodeMix"})
    for i, split in enumerate(SPLITS):
        pd.DataFrame(rows[i::3]).to_parquet(raw / f"{split}-00000-of-00001.parquet", index=False)
    first = preprocess_bengali_sms(raw, tmp_path / "first")
    second = preprocess_bengali_sms(raw, tmp_path / "second")
    for protocol in ("primary_protocol", "secondary_protocol"):
        assert first[protocol]["output_sha256"] == second[protocol]["output_sha256"]
        assert sum(first[protocol]["split_counts"].values()) == len(rows)
    primary = first["primary_protocol"]
    for field in ("exact_text_overlap", "template_skeleton_overlap", "template_group_overlap"):
        assert not any(primary[field].values())
    for split in SPLITS:
        assert set(primary["split_label_counts"][split]) == {"smish", "normal", "promo"}
    frames = [pd.read_parquet(tmp_path / "first" / "template_disjoint" / f"{s}.parquet") for s in SPLITS]
    assert not any(check_split_text_overlap(*(f.template_group_id for f in frames)).values())
    offers = pd.concat(frames).query("source == 'CodeMix'")
    assert len(offers) == 2
    assert offers.template_group_id.nunique() == offers.split.nunique() == 1


def test_bengali_character_similarity_grouping() -> None:
    core = "আপনার নিবন্ধন নিশ্চিত করতে অফিসিয়াল অ্যাপের বার্তা বিভাগে যাচাই করুন"
    texts = pd.Series([core + "!", core + "।", "Unrelated lunch appointment"])
    skeletons = texts.map(mask_template_skeleton)
    assert skeletons.iloc[0] != skeletons.iloc[1]
    groups = assign_template_groups(texts, skeletons)
    assert groups.iloc[0] == groups.iloc[1] != groups.iloc[2]


@pytest.mark.parametrize(("url", "expected"), [
    ("https://ONE.example.com:443/a", "example.com"),
    ("https://two.example.com.bd/a", "example.com.bd"),
    ("http://192.0.2.1/", "192.0.2.1"),
    ("http://[2001:db8::1]/", "2001:db8::1"),
    ("https://a.xn--bcher-kva.de/", "xn--bcher-kva.de"),
    ("https://a.bücher.de/", "bücher.de"),
    ("https://a.example.invalid/", "a.example.invalid"),
    ("http://localhost/", "localhost"),
    ("not a URL", "<missing_host>"),
    ("https:///no-host", "<missing_host>"),
])
def test_registered_domain_extraction(url: str, expected: str) -> None:
    assert extract_registered_domain(url) == expected


def test_malformed_bracketed_host_rejected() -> None:
    with pytest.raises(ValueError):
        extract_registered_domain("http://[missing-bracket")


def test_offline_extractor_settings() -> None:
    assert _OFFLINE_TLD_EXTRACTOR.suffix_list_urls == ()
    assert _OFFLINE_TLD_EXTRACTOR.fallback_to_snapshot is True
    assert _OFFLINE_TLD_EXTRACTOR.include_psl_private_domains is False


def test_url_split_rejects_insufficient_domain_groups(tmp_path: Path) -> None:
    raw = tmp_path / "urls.csv"
    pd.DataFrame({"URL": ["https://one.example.com/a", "https://two.example.com/b"], "label": [0, 1]}).to_csv(raw, index=False)
    with pytest.raises(ValueError, match="at least four registered-domain groups"):
        preprocess_phiusiil_urls(raw, tmp_path / "out")


def test_url_conflicting_labels_rejected(tmp_path: Path) -> None:
    raw = tmp_path / "urls.csv"
    pd.DataFrame({"URL": ["https://example.com/a"] * 2, "label": [0, 1]}).to_csv(raw, index=False)
    with pytest.raises(ValueError, match="conflicting labels"):
        preprocess_phiusiil_urls(raw, tmp_path / "out")


def test_bengali_conflicting_normalized_labels_rejected(tmp_path: Path) -> None:
    raw = _bengali_fixture(tmp_path)
    train = raw / "train-00000-of-00001.parquet"
    frame = pd.read_parquet(train)
    frame.loc[1, "label"] = "normal"
    frame.to_parquet(train, index=False)
    with pytest.raises(ValueError, match="conflicting labels"):
        preprocess_bengali_sms(raw, tmp_path / "out")
