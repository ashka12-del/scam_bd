# ScamGraph BD

**AI-Powered Scam Intelligence and Campaign Discovery Platform for Bangladesh**

> *Detect suspicious content. Discover hidden connections. Investigate potential scam campaigns.*

> **Project status:** The competition release integrates six Streamlit pages, a dynamic evidence graph, and a deterministic offline investigation assistant. The fictional demo runs locally.

---

## Problem Statement

Digital users in Bangladesh face recurring scam risks across mobile financial services (MFS), messaging apps, social media, and the web, including:

- Mobile financial service impersonation
- Fake rewards and lottery messages
- Fake job advertisements and advance-payment scams
- Fake investment opportunities
- Phishing websites and online shopping fraud
- Social media impersonation

Conventional detection tools often evaluate individual messages or URLs in isolation. ScamGraph BD is designed to investigate potential connections *across* reported incidents using shared indicators, similar message templates, historical reports, and graph analytics.

---

## Proposed Solution

ScamGraph BD combines three levels of intelligence:

1. **Detection:** Machine learning and NLP models analyze suspicious messages and URLs.
2. **Discovery:** Indicator extraction, text similarity, clustering, and graph algorithms surface potentially related incidents and candidate scam campaigns.
3. **Investigation:** A deterministic, evidence-grounded offline assistant runs bounded read-only investigation tools and presents structured summaries, uncertainty, and prevention guidance. No external LLM provider is active in the competition release.

---

## Core Investigation Workflow

```text
User Submission
  -> Input Validation
  -> Text & URL Preprocessing
  -> ML Analysis
  -> Automatic Indicator Extraction
  -> SQLite Persistence & Historical Lookup
  -> Similarity Analysis
  -> NetworkX Graph Construction
  -> Possible Campaign Discovery
  -> Evidence-Grounded AI Investigation
  -> Streamlit Presentation
```

---

## Eleven-Feature Design and Competition Scope

The eleven features below are the frozen design. The competition release demonstrates one complete investigation end to end; items marked optional, exploratory, or future work are not presented as fully implemented production capabilities.

1. **Intelligent Scam Submission and Evidence Management** — Validate and store suspicious messages, URLs, descriptions, platform metadata, evidence provenance, and report review status. Screenshot OCR is future work.
2. **Multilingual Scam Detection, Category Identification and Social Engineering Analysis** — Analyze English, Bangla, Banglish, and mixed-language messages (subject to verified dataset availability) with TF-IDF/ML models, contextual category rules, and social engineering tactic identification.
3. **Hybrid URL Intelligence** — Passive URL parsing, lexical feature extraction, Random Forest classification, historical lookup, and optional threat-intelligence checks without visiting suspicious URLs.
4. **Context-Aware Indicator Extraction, Intelligence Explorer and Pre-Payment Safety Checker** — Extract and normalize phone numbers, URLs, domains, emails, payment IDs, amounts, and claimed organizations with context-aware roles, independent indicator lookup, and pre-payment safety checks.
5. **Scam Template, Similarity and Duplicate Discovery** — Identify duplicate and similar historical messages using TF-IDF cosine similarity, K-Means clustering, and optional multilingual embeddings.
6. **Evidence-Aware Interactive Relationship Graph and Investigation Paths** — Dynamically link reports and extracted indicators using NetworkX and PyVis with weighted relationships and explainable direct/indirect investigation paths.
7. **Temporal Scam Campaign and Emerging Pattern Discovery** — Surface candidate incident groups, temporal campaign trends, emerging reporting patterns, and key indicators using connected components, community detection, and centrality metrics.
8. **Evidence-Grounded Investigation Assistant** — Deterministic offline assistant over bounded read-only tools, with visible execution traces, grounded explanations, and uncertainty reporting. An external LLM provider is not active in the competition release.
9. **Scam Intelligence Analytics Dashboard** — Interactive Plotly visualizations separating dataset statistics from application reports.
10. **ML and Investigation Evaluation Laboratory** — Reproducible evaluation of classification, clustering, indicator extraction, and graph logic.
11. **Explainable Scam Assessment, Investigation Reports and Prevention** — Clear separation of model predictions, extracted evidence, graph relationships, uncertainty, structured investigation reports, and practical prevention guidance.

---

## Proposed Technology Stack

- **Core:** Python, Pandas, NumPy, Scikit-learn, Regex (`re`), `urllib.parse`, SQLite (`sqlite3`), NetworkX, PyVis, Streamlit, Plotly, Joblib, Git/GitHub.
- **Optional / future (not required for the competition demo):** Sentence Transformers, PyTorch, LLM API with tool calling, external threat-intelligence APIs (URLhaus, PhishTank, RDAP), screenshot OCR.
- **Experimental code in this repository:** A React/FastAPI overview prototype exists under `frontend/` and `src/api/`; it is not the competition presentation path. The supported competition interface is Streamlit.
- **Deferred (Post-Competition):** Production React/FastAPI deployment, PostgreSQL, Neo4j, Docker, microservices.

---

## Course Alignment

Developed for an AI and Data Science course competition, demonstrating Python programming, data preprocessing, EDA, statistical visualization, supervised and unsupervised ML, MLP, NLP, agentic AI, API integration, model evaluation, and MLOps fundamentals.

---

## Current Development Status

- **Phases 0–2:** Environment setup, acquisition, preprocessing and evaluation partitioning are complete. See the [dataset datasheets](docs/DATASET_DATASHEETS.md) and [evaluation protocol](docs/EVALUATION_PROTOCOL.md).
- **Phase 2.2:** The developer reviewed and approved the 40-report fictional investigation fixture and its separate ground truth.
- **Phase 3.1:** English ham/spam baselines and eight fitted candidate pipelines are available locally. See the [message classification report](docs/MESSAGE_CLASSIFICATION.md).
- **Phase 3.1.1:** All eight locked pipelines and both frozen baselines were evaluated on the English holdout. See the [held-out report](reports/evaluation/english_sms/test_evaluation.json).
- **Phase 3.2:** The primary and corrected author-split multilingual comparisons used separate fitted pipelines. See the [multilingual classification report](docs/MULTILINGUAL_CLASSIFICATION.md).
- **Phases 3.3–3.4:** The [unified message intelligence service](docs/MESSAGE_INTELLIGENCE.md) is available for local inference and reviewed synthetic development evaluation.
- **Phase 4:** Both URL Random Forest variants, the HTTPS-only subset and the scheme-flip diagnostic were evaluated. See the [URL Intelligence report](docs/URL_INTELLIGENCE.md).
- **Phases 5–6:** [Indicator extraction](docs/INDICATOR_EXTRACTION.md) and [evidence storage and lookup](docs/EVIDENCE_DATABASE.md) are available locally. The fictional demo contains 40 approved cases.
- **Phases 7 and 8** — Historical report retrieval and an evidence graph with contextual roles, explainable paths, and a masked offline PyVis export. See the [implementation guide and demo commands](docs/INVESTIGATION_GRAPH.md).
- **Phase 9** — Evidence-based candidate campaigns, UTC activity summaries, and separate exploratory K-Means and retrieval comparisons. See the [Phase 9 implementation guide and demo commands](docs/CAMPAIGN_DISCOVERY.md).
- **Phase 10 & 10.1** — Deterministic offline investigation over seven bounded read-only tools. See the [investigation assistant guide](docs/INVESTIGATION_ASSISTANT.md).
- **Phases 11A and 11B** — Streamlit competition interface, connected report and evidence navigation, and offline graph and evaluation views. See the [application guide and screenshots](docs/STREAMLIT_MVP.md).
- **Release verification** — See the [competition demonstration checklist](docs/COMPETITION_DEMO_CHECKLIST.md).

### Launch the offline demo

Create an environment and install the pinned competition dependencies first.

Windows PowerShell:

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B -m streamlit run app.py
~~~

Linux/macOS:

~~~bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B -m streamlit run app.py
~~~

Open `http://127.0.0.1:8501` and choose **Open fictional scenario** on **Overview**. The app seeds a separate writable fictional workspace for practice submissions. The walkthrough connects a new report to masked historical matches, a graph path, a candidate campaign, and an evidence-grounded investigation report.

**Local model artifacts:** trained `.joblib` models, raw/processed datasets, and SQLite demo databases are intentionally not stored in Git. A fresh clone can open the fictional workspace and saved evaluation reports, but live message classification will abstain until the approved local artifacts exist at `models/bengali_sms/primary/svm_combined.joblib` and `models/english_sms/nb_combined.joblib`. For the competition, use the prepared presentation machine containing those checksum-verified artifacts; do not retrain or replace them on presentation day. Rebuilding them requires the frozen local datasets and the training modules under `src/ml/`, and any rebuilt artifact must match the experiment-lock hashes before the app will load it.

---

## Ethical and Technical Limitations

- User-submitted reports are treated as **unverified allegations**, not confirmed criminal activity.
- Shared indicators or semantic similarity do **not** prove common criminal ownership; candidate groupings represent *possible* campaigns only.
- Submitted suspicious URLs are **never** automatically visited.
- Spam classification and scam detection are distinct tasks; dataset limitations and local-language scarcity will be explicitly documented.
- Synthetic test reports are clearly labeled and never presented as real Bangladesh scam statistics.
- Bengali benchmark scores describe the supplied corpus only; its real/translated/synthetic proportions are unknown, and semantic near-duplicates below the grouping threshold may remain. They are not real-world field performance.
- The URL model with scheme features is a shortcut diagnostic, not the headline result. The no-scheme model missed its deployment gate, so live URL classification abstains and only passive structural observations are shown.
- Personal information and credentials are protected and masked in demonstrations.

---

## Cross-Cutting Engineering Requirements

ScamGraph BD's implementation is guided by documented engineering requirements (detailed in `MASTER_BRIEF.md` Section 18), including:
- **MVP Prioritization:** Core end-to-end investigation pipeline prioritized ahead of optional extensions.
- **Privacy & Governance:** Clear separation of `data_origin` and `verification_status`, identifier masking, dataset datasheets, and leakage-aware splits.
- **Calibration & Guardrails:** Separation of raw model scores from calibrated probabilities, abstention on insufficient evidence, allowlisted tool calling, and deterministic offline fallbacks for demonstration reliability.

---

## Future Development Direction

Post-competition directions include expanded Bangla/Banglish datasets, advanced multilingual Transformers, production databases (PostgreSQL, Neo4j), React/FastAPI architecture, Graph Neural Networks, temporal graph analytics, and privacy-preserving threat-intelligence sharing.
