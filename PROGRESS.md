# PROGRESS.md — ScamGraph BD Development Progress Tracker

---

## 1. Project Information

- **Project:** ScamGraph BD
- **Current Root:** ScamGraph-BD repository root.
- **Competition Date:** December 30, 2026
- **Current Phase:** Phase 11B competition redesign and release verification awaiting final review.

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

### Phase 11B — Competition Interface and Release Verification

#### December 30 presentation corrections

- Treat destinations for an OTP or another secret code as having an unclear role. An OTP destination alone cannot become a payment recipient or an eligible campaign link. Tests retain ordinary payment links and check messages that contain both kinds of request.
- Use recognizable fictional report references with explicit **From** and **To** labels. The Streamlit graph resizes and fits the nodes, and the campaign timeline reserves space above the bars for its legend.
- Prepared `data/demo/competition-2026-12-30.sqlite3` with 40 fictional reports, seven candidate groups, and eight of eight reviewed direct strong pairs. SQLite integrity passed, both approved classifiers loaded, and the three existing database checksums matched.
- The focused evidence run passed 34 tests. The graph and Streamlit workflow run passed 13 tests, including saving one fictional report, finding its historical matches, and opening its investigation and campaign. See the [presentation checklist](docs/COMPETITION_DEMO_CHECKLIST.md).
- The credential follow-up keeps an explicit money transfer linked to its destination when a request for a secret code follows. The six added cases cover payment precedence and broader English and Banglish credential wording. The focused run passed 35 tests. The full run passed 175 tests with four existing scikit-learn warnings. The optional React test module was skipped because FastAPI is absent from the Streamlit environment.
- Reseeded the presentation database as `data/demo/competition-2026-12-30-reseeded.sqlite3`. SQLite integrity passed. The seed contains 40 fictional reports, 63 indicators, and seven candidate groups. It recovered all eight reviewed strong pairs, and none of the five negative controls had a strong path. The four existing database checksums matched.

#### Visual redesign correction

- Reworked the six Streamlit layouts around a 214-pixel desktop navigation rail, an origin-aware workspace header, compact metric cards, and direct handoffs between reports, lookup, the graph, and campaigns.
- Made the graph canvas and clickable evidence inspector share an offline frame. The inspector uses masked node labels, contextual roles, and stored occurrence references. Graph matching and path selection still use the existing evidence services.
- Browser review compares all six pages at 1440 × 900 and 1280 × 720. At 1280 × 720 the overview chart starts at y=306 (previously y=526), and the graph frame starts at y=273 (previously y=396). See the [before-and-after captures](reports/app_review/visual-redesign/README.md).
- Regression checks passed with 22 targeted tests and 159 full-suite tests. The full suite reported four scikit-learn warnings for single-label test cases.

- Redesigned six Streamlit pages with a shared dark theme, readable evidence labels, and origin-scoped handoffs from report submission through lookup, graph, campaign, and deterministic reporting.
- Corrected the campaign evidence type projection. Each occurrence now displays its parent indicator's type. Coverage uses distinct linked reports divided by reports in the candidate.
- The first demo database is published by a hard link or Windows non-replacing rename. Existing files win a concurrent publication race. Regression tests exercise the Windows fallback and preserved evidence.
- The Model Performance page opens with the validation-selected classifiers and distinguishes held-out metrics, URL abstention, and exploratory fictional experiments.
- Release checks passed with 22 targeted tests, 159 full-suite tests, four existing scikit-learn warnings, and no broken requirements. Frozen-file checks matched 8 raw inputs, 13 processed files, 2 fictional fixture files, 21 model artifacts, 3 locks, and 4 locked English evaluation source files.
- The offline Chrome walkthrough covered all six pages at 1440 × 960 and 1280 × 720. One save produced 41 fictional SQLite rows. It rendered the graph and deterministic investigation report with zero off-origin requests and zero JavaScript exceptions.
- See the [application guide](docs/STREAMLIT_MVP.md) and [competition checklist](docs/COMPETITION_DEMO_CHECKLIST.md).

### Phase 10.1 — Reliability Correction and Final Investigation Verification
- **Status:** Completed
- **Workspace `os.link()` Investigation & Fix (`src/ui/workspace.py`):**
  - Confirmed `os.link()` fails with `PermissionError [WinError 5]` inside the Windows agent sandbox (while succeeding outside the sandbox in normal local Windows).
  - Added `_publish_seeded_database()` using `os.link` first and falling back—only on `PermissionError`/`NotImplementedError`—to an exclusive `os.open(..., os.O_CREAT | os.O_EXCL)` init lock + atomic `os.replace`, preserving non-overwrite, concurrent safety, and origin/trigger checks.
- **Investigation Timings:**
  - Cold-start `investigate_report`: `81.31 ms` (bottleneck: `find_similar_reports` `55.89 ms`); warm-start: `64.07 ms` / `66.12 ms`.
- **Integrity & Verification:**
  - Verified `8` raw, `13` processed, `2` synthetic, `21` model artifacts, and `3` experiment lock files (`MISMATCHES: []`).
  - `pip check`: `No broken requirements found.`
  - Targeted & full `pytest` verified after final edits (see verification report); live Chrome DevTools could not connect (`DevToolsActivePort` not enabled), so Streamlit UI was verified via `AppTest`.

---

### Phase 10 — Evidence-Grounded Investigation Assistant
- **Status:** Completed (deterministic offline default; optional Gemini free-tier API evaluated as deferred)
- **Implementation:**
  - Verified all seven bounded, read-only tools in `src/investigation/tools.py` (`analyze_message`, `analyze_url`, `extract_indicators`, `lookup_indicator`, `find_similar_reports`, `investigate_path`, `inspect_campaign`) with strict argument schemas, call/archive limits, deadlines, and redacted traces.
  - Added `src/investigation/assistant.py` (`investigate_report`) to run the deterministic offline tool sequence, enforce `data_origin` isolation, support optional `ToolProvider` selection (`src/investigation/provider.py`) gated to the exact 40-report fictional corpus (`fixture_ids`), fall back deterministically on provider/timeout/validation failures, and build evidence-grounded reports with uncertainty notes (including URL deployment abstention) and immediate-help guidance.
  - Integrated the **Investigation assistant** panel into the Streamlit **Investigation Graph** page (`src/ui/pages.py`).
  - Evaluated Gemini API free-tier feasibility in `docs/INVESTIGATION_ASSISTANT.md` (`gemini-2.5-flash` / `gemini-2.0-flash`, RPM/RPD/privacy limits, fictional-only gating, no external calls or extra dependencies installed).
- **Verification:**
  - `tests/test_investigation_assistant.py`: `7 passed in 51.45s` (covering all 7 tools, prompt-injection resistance on `SYNTH-038`/`SYNTH-039`, immediate-help guidance on `SYNTH-040`, origin isolation, invalid args, timeouts, call limits, and provider failures).
  - `pip check`: `No broken requirements found.`
  - Synthetic fixture integrity preserved (`investigation_reports.json` SHA-256 `5e6e1deef9eda2f1c7380cf41b24f4ae4f7371123bd1c9fe08e3148eca5a8c8a`).

---

### Phase 11A — Local Streamlit Investigation MVP

- The six-page app integrates stored counts and Plotly charts, message and passive URL analysis, report submission, search, evidence paths, candidate campaigns, and saved evaluations.
- The competition opens in a separate writable fictional workspace. A fixed report ID per draft and SQLite uniqueness protect a save across reruns. The real workspace requires explicit loopback opt-in and uses its own file.
- The fictional advance-fee scenario connects a new report to historical SQLite evidence. The graph uses the offline masked PyVis renderer with strong and weak evidence explained separately.
- Six targeted tests and 148 full-suite tests passed. The full suite emitted four existing subgroup warnings. Dependency and frozen-artifact checks passed, including URL deployment abstention.
- The offline Chrome walkthrough rendered all six pages, found a two-hop strong path from the new fictional submission, and verified 41 rows after one save. The [application guide and screenshot gallery](docs/STREAMLIT_MVP.md) document launch, verification, and scope limits.

### Phase 9 — Candidate Campaigns and Message Clusters

- Connected Components groups reports using eligible strong evidence in one data origin. Each candidate records distinct-report indicator centrality, occurrence references, and separate UTC reporting and incident activity.
- The fictional evaluation produced 7 candidates with 22 reports. All 8 reviewed positive pairs grouped and none of the 5 negative controls grouped. Two of three annotated campaigns matched exactly. The third also included `SYNTH-038`, which shares an eligible payment identifier with two annotated reports.
- Word and character K-Means sweeps took 184 ms and 171 ms on the recorded run. The maximum silhouettes were 0.0565 and 0.0721. No optimal K was selected, and K-Means remains an exploratory comparison.
- Repeated-punctuation normalization recovered both job-template directions. The cross-script lottery family still missed under template matching. Combined cosine retrieved 9/12 annotated ordered pairs, compared with 10/12 for word and 9/12 for character retrieval.
- Verification finished with 13 targeted and 142 full-suite tests passing. The full suite emitted four existing subgroup warnings. `pip check` and checksum verification passed. See the [Phase 9 guide](docs/CAMPAIGN_DISCOVERY.md) for details, limitations, and demo commands.

### Phases 7 and 8 — Historical Retrieval and Evidence Graph

- Historical retrieval excludes the query report and stays within its data origin. It returns normalized exact duplicates, masked-template matches, and separate word and character cosine rankings.
- A NetworkX graph is rebuilt from SQLite evidence. Each edge retains its supporting occurrences, and strong relationships require eligible roles on both sides. Path explanations report strength and traversal cost separately.
- The fictional evaluation produced 40 reports, 63 indicators, 152 occurrences, and 107 report-to-indicator edges. All eight annotated direct positives were recovered. None of the five negative controls had a strong path. The three-hop `DEMO_PATH_01` resolved with total cost 6.
- Word and character top-five retrieval recovered 10/12 and 9/12 annotated ordered pairs respectively. The exact rule recovered the two annotated exact matches. The strict masked-template rule missed both annotated template families.
- All 7 targeted tests and 136 full-suite tests passed. The full suite emitted four existing synthetic-subgroup warnings. `pip check` reported no broken requirements.
- Chrome rendered the masked graph with outbound access blocked. Checksums matched for 8 raw files, 13 processed files, 2 synthetic fixtures, 21 model artifacts, 3 held-out locks, and 4 English evaluation source files.
- The offline export, reproduction steps, evaluation limits, and explanations are documented in the [implementation guide](docs/INVESTIGATION_GRAPH.md). K-Means remains deferred.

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
- [x] **Phase 7** — Scam template discovery and historical retrieval
- [x] **Phase 8** — Evidence relationship graph and offline visualization
- [x] **Phase 9** — Possible campaign discovery and exploratory clustering
- [x] **Phase 10** — Deterministic offline investigation and provider feasibility review
- [x] **Phase 11A** — Local Streamlit dashboard and investigation MVP
- [x] **Phase 11B** — Competition interface and connected investigation workflow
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

- Review the competition release before further changes.

## Competition UI polish — 2026-12-29

- Added page subtitles, an evidence-first Overview hero with the four-step investigation flow, and refreshed Streamlit styling for cards, buttons, inputs, tables, alerts, and navigation.
- No model, graph, dataset, or investigation logic was changed.
- Readability follow-up: enlarged presentation typography, widened the sidebar, aligned navigation labels, and prevented brand/report text clipping.
