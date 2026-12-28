# PROGRESS.md — ScamGraph BD Development Progress Tracker

---

## 1. Project Information

- **Project:** ScamGraph BD
- **Current Root:** ScamGraph-BD repository root.
- **Competition Date:** December 30, 2026
- **Current Phase:** Phases 5 and 6 indicator extraction and evidence database completed. Phases 7 and 8 await approval.

---

## 2. Completed Checkpoints

### Phase 0.1 — Read-Only Workspace Inspection
- **Status:** Completed
- **Reported Environment:**
  - Python: `3.13.15` (Windows `py` launcher unavailable; use `python` directly)
  - pip: `26.2.1`
  - Git: `2.54.0.windows.1`
  - Virtual environment: None
  - Git status: Not initialized
  - Project dependencies: None installed
- **Workspace Relocation & Verification:**
  - The `ScamGraph-BD` folder was moved outside the previous `ProjectName` directory and opened as the active workspace.
  - Verified the ScamGraph-BD workspace was empty before Phase 0.2.1 file creation.

---

### Phase 0.2.1 — Project Documentation Initialization
- **Status:** Completed
- **Files Created:**
  - `AGENTS.md`, `MASTER_BRIEF.md`, `PROGRESS.md`, `README.md`

---

### Phase 0.2.2 — Environment Initialization
- **Status:** Completed
- **Summary:** Initialized local Git on `main`, created `.venv` (Python `3.13.15`), created `.gitignore`, `.env.example`, and initial project directories.

---

### Phase 0.2.3 — Core Dependency Installation and Verification
- **Status:** Completed
- **Summary:** Installed 10 approved direct dependencies (`numpy`, `pandas`, `scikit-learn`, `streamlit`, `plotly`, `networkx`, `pyvis`, `joblib`, `pytest`, `python-dotenv`), verified `pip check` (`No broken requirements found.`), ran 12 environment smoke tests, and created `requirements.txt` and `requirements-lock.txt`.

---

### Phase 1.1 — Dataset Research and Feasibility
- **Status:** Completed
- **Summary:** Researched and verified accessibility/licensing for UCI SMS Spam Collection, `shariul-islam/bengali-sms-smishing-dataset`, BTTC, Bangalabarta, PhiUSIIL Phishing URL Dataset, PhishTank, and URLhaus, and designed the synthetic investigation dataset plan.

---

### Phase 1.2 — Approved Dataset Acquisition and Initial Inspection
- **Status:** Completed
- **Summary:** Downloaded and checksum-verified UCI SMS Spam Collection, `shariul-islam/bengali-sms-smishing-dataset`, and PhiUSIIL Phishing URL Dataset into `data/raw/`, and created `data/raw/PROVENANCE.md`.

---

### Phase 2.1 — Dataset Integrity, Preprocessing and Exploratory Data Analysis
- **Status:** Completed (conditionally approved; leakage items resolved in Phase 2.1.1)

---

### Phase 2.1.1 — Leakage Correction and Engineering Addendum
- **Status:** Completed
- **Summary:** Added Section 18 (Engineering Addendum) to `MASTER_BRIEF.md` and `docs/DATASET_DATASHEETS.md`; removed 9 normalized duplicates from Bengali `train` (`6,996` processed); applied 7-fold `StratifiedGroupKFold` by `template_skeleton` to English SMS (`0/0/0` overlap); regenerated EDA (`11 passed`).

### Phase 2.1.2 — Final Evaluation Integrity Freeze

- **Status:** Completed within the approved recovery scope. Existing external dataset partitions retained.
- **Dependencies:** 11 pinned direct dependencies, including `tldextract 5.4.0`, and 65 matching installed distributions after package-name normalization. Python 3.13.15 and `pip check` verified.
- **English:** Frozen train/validation/test sizes are 3,685/738/737, with zero exact and skeleton overlap.
- **Bengali:** Primary sizes are 4,996/1,000/1,000 with zero detected group overlap. Secondary sizes are 4,894/701/1,401, with original held-out rows intact and 447 of 6,996 records in detected groups that cross splits. This is a rule-based leakage audit, with possible semantic leakage beyond the 0.85 cutoff.
- **URLs:** Registered-domain split sizes are 170,215/32,227/32,928, with zero domain and host overlap. The developer accepted the differences in partition size and label proportions. HTTPS remains a strong dataset shortcut.
- **Verification:** 33 pytest cases passed. Eight raw provenance checksums, 13 processed data-file checksums and both previously approved synthetic SHA-256 hashes matched. Duplicate conflicts were zero across the three source datasets. Ignore checks covered 13 protected paths and 6 eligible paths.
- **Deliverables:** Updated test fixtures, explicit insufficient-group errors, audited manifest metadata, [dataset datasheets](docs/DATASET_DATASHEETS.md) and [evaluation protocol](docs/EVALUATION_PROTOCOL.md). Existing datasets and EDA outputs were retained. Model experiments remain pending.

---

## 3. Current Checkpoint

### Phases 5 and 6 — Context-Aware Indicators and Evidence Database

- **Status:** Completed local contextual extraction, atomic evidence submission, historical search, a non-verdict pre-payment checker, and an isolated fictional SQLite demo. The URL model's existing deployment abstention is preserved.
- **Development results:** All 65 annotated indicators matched both raw and normalized values. Roles matched 63/65, with 0.969 recall and 0.984 F1 on known pairs. All 152 original spans round-tripped. All six original-message private-contact roles and all three DEMO_PATH_01 shared values and historical lookups verified.
- **Demo database:** First seed inserted 40, second inserted zero. Totals are 40 reports, 63 canonical indicators, 152 occurrences and 58 analysis results. All 18 URL rows had abstained classifier status.
- **Verification:** 129 tests passed with four existing single-label subgroup warnings. Dependency check clean. Eight raw, 13 processed, two synthetic and 21 model hashes matched. SQLite files and sidecars are ignored.
- **Deliverables and limitations:** [Indicator extraction](docs/INDICATOR_EXTRACTION.md) documents positive annotations, reviewed negatives and unknown roles. [Evidence database](docs/EVIDENCE_DATABASE.md) documents the SQLite schema, query privacy and evidence workflow. Real-world deployment requires separate authorization and retention controls.

### Phase 4 — Hybrid URL Intelligence

- **Status:** Completed passive lexical URL parsing, the two Random Forest experiments, held-out ablations and the reusable local URL service. The public service returns structural evidence and abstains from model prediction according to the validation lock.
- **Validation:** No-scheme forest phishing F1 was 0.7873 versus 0.8131 for the frozen HTTPS rule. The scheme-enabled comparator reached 0.9947. The gate selected neither forest for deployment before the holdout.
- **Held-out evaluation:** No-scheme forest phishing F1 was 0.7947 on 32,928 rows and 0.9601 on 24,850 HTTPS rows. The scheme-enabled forest scored 0.9956 and 0.9880. Across all 32,928 scheme flips, the no-scheme model had zero feature or prediction changes and score differences no greater than 3.33e-16. The scheme-enabled forest flipped 25,474 predictions (77.36%). All experiment batches parsed without failures.
- **Verification:** 109 tests passed, with four existing single-label synthetic subgroup warnings. Dependency check clean. Eight raw, 13 processed, two approved synthetic, 19 prior message model and two URL model SHA-256 checks matched. Git ignores all 21 model binaries.
- **Deliverables:** Deterministic 23- and 25-column schemas, two saved forests, a pre-test lock, validation and held-out reports, HTTPS and scheme-flip analysis, two offline charts and the documented [URL service](docs/URL_INTELLIGENCE.md). Frozen datasets and message classifiers were retained.

### Phases 3.3 and 3.4 — Unified Message Intelligence

- **Status:** Completed local message inference, contextual category suggestions, and social engineering tactic analysis. The locked multilingual SVM is the default. Explicit English assessment uses the approved Naive Bayes model and a separate label and score record.
- **Development results:** On 40 approved fictional reports the rules matched 24/38 expected categories and 41/54 expected tactics. Recall was 0.632 and 0.759, and F1 on known pairs was 0.774 and 0.863. Zero false positives occurred on reviewed negative controls. A separate fictional refundable-deposit challenge exposed a shopping-category false positive. All six uncertain cases returned unknown categories.
- **Verification:** 79 tests passed. The four warnings were inherited single-label synthetic subgroup MCC checks. Dependency check clean. All eight raw, 13 processed, two synthetic, and 19 model artifact hashes matched. Both locks match the published held-out reports. Git ignores the artifacts.
- **Deliverables:** Cached verified model loading, 5,000-character input validation, script reporting, uncertainty states, contextual category and tactic rules with original offsets, and the aggregate development report. See the [public interface and limitations](docs/MESSAGE_INTELLIGENCE.md).

### Phase 3.2 — Multilingual Smishing Classification

- **Status:** Finished primary template-group-disjoint and secondary corrected author-split validation and held-out evaluation with independently fitted pipelines.
- **Selection:** Combined Unicode-aware word and character TF-IDF with Linear SVM selected and locked on primary validation (0.9937 macro F1). Primary test yielded 0.9948 macro F1, with two smish false positives and one false negative. The matched secondary SVM yielded 0.9935 validation and 0.9954 test macro F1, with five test false positives and zero false negatives.
- **Deliverables:** Two baselines, eight primary and three secondary fitted pipelines, experiment lock, validation/test JSON, candidate and language CSV reports, matched protocol comparison and offline charts. The [multilingual report](docs/MULTILINGUAL_CLASSIFICATION.md) explains dataset limits and reproduction.
- **Verification:** 54 tests passed. Four warnings came from synthetic single-label subgroup MCC checks. Dependency check was clean. Eight raw, 13 processed, two approved synthetic, eight English model and 11 Bengali model SHA-256 checks matched. Git ignores all 19 binaries.
- **Limitations:** Author language tags and script categories measure different properties. The two protocols reuse the same corpus, and its real, translated and synthetic composition is unknown. Held-out results support this benchmark only.

### Phase 3.1.1 — Final Held-Out English SMS Evaluation

- **Status:** English SMS classification complete. The validation-selected combined Multinomial Naive Bayes pipeline and the full comparison were locked before scoring the holdout.
- **Results:** 737 held-out rows with support of 645 ham and 92 spam. Selected model scored 0.9905 accuracy, 0.9620 balanced accuracy, 0.9775 macro F1, and 0.9560 MCC. Its confusion matrix was `[[645, 0], [7, 85]]` in ham/spam order. Each split had seven missed spam messages and zero false positives.
- **Verification:** 45 tests passed, dependency check clean, zero exact or coarse-skeleton overlap, 8 raw + 13 processed + 2 synthetic SHA-256 hashes matched, all 8 model artifact checksums matched, and 16 Git ignore protections passed.
- **Deliverables:** Prediction-only runner, pre-test experiment lock, aggregate JSON and CSV, and two offline Plotly charts. See the [message classification report](docs/MESSAGE_CLASSIFICATION.md).
- **Limitations:** The holdout measures English spam under the UCI corpus conditions. It does not establish fraud detection performance or calibrated probability estimates.

### Phase 3.1 — ML Foundation and English SMS Classification

- **Status:** Completed the authorized validation comparison on the frozen English spam/ham partitions. Fit used 3,685 rows and validation used 738 rows. The 737 held-out rows were verified by their file checksum.
- **Validation recommendation:** Combined word and character Multinomial Naive Bayes, seed 42 for stochastic candidates. Validation macro F1 was 0.9775 and spam F1 was 0.9605, with 85 true positives, 7 false negatives and zero false positives. The MLP reached its 20-iteration cap. Logistic Regression emitted a parameter deprecation notice.
- **Deliverables:** Baselines, sparse feature pipelines, training and metrics code, eight local Joblib artifacts, an aggregate validation report, trackable freeze metadata copies, and a proposed Git allowlist. See the [message classification report](docs/MESSAGE_CLASSIFICATION.md) and [Git baseline](docs/GIT_BASELINE.md).
- **Verification:** 42 tests passed, dependency check clean, 8 raw + 13 processed + 2 approved synthetic SHA-256 checks matched, and all 8 artifact hashes matched the validation report.

### Phase 2.2 — Synthetic Investigation Dataset and Ground-Truth Design
- **Status:** Completed, reviewed and approved by the developer.
- **Files Created:**
  - `src/synthetic/__init__.py`, `src/synthetic/generate_investigation_dataset.py`, `src/synthetic/validate_investigation_dataset.py`
  - `data/synthetic/README.md`, `data/synthetic/investigation_reports.json`, `data/synthetic/investigation_ground_truth.json`, `data/synthetic/manifest.json`
  - `docs/SYNTHETIC_DATASET_DESIGN.md`, `tests/test_synthetic_dataset.py`
- **Actual Synthetic Counts & Coverage:**
  - `40` deterministic reports (`SYNTH-001`–`SYNTH-040`) across Scenarios `A`–`J` (`A:6, B:5, C:5, D:4, E:4, F:4, G:5, H:4, I:2, J:1`).
  - Languages: `en: 23`, `banglish: 8`, `bn: 5`, `code_mixed: 4`.
  - Categories: `online_shopping_scam: 10`, `mobile_financial_scam: 8`, `lottery_prize_scam: 8`, `uncertain: 6`, `social_media_impersonation: 5`, `job_recruitment_scam: 4`, `benign: 4`, `sms_phishing: 3`.
  - Ground truth includes `8` positive relationship pairs, `5` negative control pairs, `1` multi-step investigation path (`DEMO_PATH_01`), `2` duplicate groups, `2` template groups, `2` candidate campaigns, temporal patterns (`2026-12-01`–`2026-12-10`), agent safety (prompt-injection), and immediate-help guidance.
  - All identifiers are strictly fictional (`.example` / `example.com` / `example.org`, `PAYMENT_ID_*`, non-dialable `TEST-PHONE-*` / `TEST-SUPPORT-*` / `TEST-VICTIM-*`).
- **Validation & Reproducibility:**
  - `validate_investigation_dataset.py` passed (`valid: True`, `report_count: 40`).
  - Repeated generation produces identical SHA-256 checksums.
- **Phase 3 Evaluation Requirements (Documented for Next Checkpoint):**
  - English SMS classification using the corrected template-group partitions.
  - Multilingual three-class classification using the template-group-disjoint primary protocol and a separate corrected author-supplied secondary protocol.
  - Majority-class and keyword-rule baselines.
  - Training-only TF-IDF fitting.
  - Validation-based model selection and final held-out test evaluation.
  - Language-group performance reporting, clear model-score interpretation, and no invented or unsupported scam probabilities.

---

## 4. Pending Checkpoints

- [x] **Phase 0.2.2** — Git, virtual environment, and initial project structure
- [x] **Phase 0.2.3** — Core dependency installation and verification
- [x] **Phase 1.1** — Dataset research and feasibility
- [x] **Phase 1.2** — Approved dataset acquisition and initial inspection
- [x] **Phase 2** — Preprocessing and EDA (Phase 2.1 completed)
- [x] **Phase 3** — Message classification and intelligence (through Phase 3.4)
- [x] **Phase 4** — URL intelligence (validation deployment abstention)
- [x] **Phase 5** — Indicator extraction
- [x] **Phase 6** — Database and report management
- [ ] **Phase 7** — Scam template discovery
- [ ] **Phase 8** — Relationship graph
- [ ] **Phase 9** — Possible campaign discovery
- [ ] **Phase 10** — Agentic AI investigation
- [ ] **Phase 11** — Dashboard and integration
- **Phase 12** — Evaluation and MLOps:
  - [ ] Phase 12 — Evaluation and MLOps
- [ ] **Phase 13** — Competition preparation

---

## 5. Decision Log

- **Python 3.13.15** retained provisionally (compatibility with optional ML dependencies remains to be verified).
- **Streamlit** selected for the competition application interface for rapid end-to-end feasibility.
- **SQLite** selected for persistent relational storage in the competition MVP.
- **NetworkX** selected for dynamic graph construction and analytics.
- **PyVis** selected for interactive graph visualization.
- **Optional dependencies** (e.g., Sentence Transformers, PyTorch, LLM APIs, OCR, external threat-intel APIs) require compatibility and feasibility verification before adoption.
- **Production architecture** (React, FastAPI, PostgreSQL, Neo4j, Docker, microservices, complex auth) deferred until after the competition.

---

## 6. Blockers and Open Questions

- **Dataset limitations:** Verified local datasets have provenance and coverage limits documented in the datasheets. Optional external feeds and future dataset additions require separate review.
- **Optional dependency compatibility:** Python 3.13 compatibility with optional ML/NLP packages (e.g., PyTorch, Sentence Transformers) is unverified.
- **External API availability:** LLM tool-calling APIs and external threat-intelligence APIs (URLhaus, PhishTank, RDAP) have unverified availability, quotas, and privacy constraints.
- **Limited competition timeline:** Presentation is scheduled for December 30, 2026, requiring strict prioritization of the core end-to-end pipeline.
- **Unknown judging rubric:** Specific competition evaluation criteria have not been confirmed.

---

## 7. Next Checkpoint

- Review Phases 5 and 6 and approve Phases 7 and 8 before implementation.
