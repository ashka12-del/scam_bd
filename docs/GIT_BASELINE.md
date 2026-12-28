# Proposed first Git baseline

Use the following allowlist after separate approval. Review the staged diff before creating the first commit.

```text
.env.example
.gitignore
AGENTS.md
MASTER_BRIEF.md
PROGRESS.md
README.md
requirements.txt
requirements-lock.txt
data/raw/PROVENANCE.md
data/synthetic/README.md
data/synthetic/investigation_ground_truth.json
data/synthetic/investigation_reports.json
data/synthetic/manifest.json
docs/DATASET_DATASHEETS.md
docs/EVALUATION_PROTOCOL.md
docs/GIT_BASELINE.md
docs/MESSAGE_CLASSIFICATION.md
docs/SYNTHETIC_DATASET_DESIGN.md
docs/freeze_manifests/bengali_sms.json
docs/freeze_manifests/english_sms.json
docs/freeze_manifests/phiusiil.json
reports/eda/eda_summary.json
reports/evaluation/english_sms/validation.json
src/__init__.py
src/analysis/__init__.py
src/analysis/dataset_eda.py
src/ml/__init__.py
src/ml/evaluation.py
src/ml/message_baselines.py
src/ml/text_features.py
src/ml/train_english.py
src/preprocessing/__init__.py
src/preprocessing/bengali_sms.py
src/preprocessing/english_sms.py
src/preprocessing/text_preprocessing.py
src/preprocessing/url_dataset.py
src/synthetic/__init__.py
src/synthetic/generate_investigation_dataset.py
src/synthetic/validate_investigation_dataset.py
tests/test_dataset_preprocessing.py
tests/test_message_baselines.py
tests/test_ml_evaluation.py
tests/test_synthetic_dataset.py
tests/test_text_features.py
tests/test_text_preprocessing.py
```

The three metadata copies contain hashes, counts, labels and split settings. The matching source manifests under `data/processed/` remain local alongside dataset payloads. The synthetic JSON artifacts belong in the baseline as approved fixtures.

The EDA JSON contains aggregate statistics. The four EDA HTML charts contain aggregate chart inputs, reference an external Plotly script, and are outside this allowlist. A local scan of the EDA files found zero matches for the checked phone, email and raw evidence field patterns. A filename-only secret-pattern scan found zero credential-like matches in the checked project files. Treat both scans as screening and review the eventual staged content. Keep actual environment files, real dataset payloads, private reports and generated model binaries outside the baseline. Fitted vectorizers can contain terms taken directly from the source SMS corpus.
