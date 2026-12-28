# MASTER_BRIEF.md — ScamGraph BD Project Specification

---

## Section 1 — Project Identity

- **Project Name:** ScamGraph BD
- **Full Title:** ScamGraph BD — AI-Powered Scam Intelligence and Campaign Discovery Platform for Bangladesh
- **Tagline:** Detect suspicious content. Discover hidden connections. Investigate potential scam campaigns.

---

## Section 2 — Problem Statement

Bangladesh faces growing digital scam risks involving:

- Mobile financial service (MFS) impersonation
- Fake rewards and lottery messages
- Fake job advertisements
- Advance-payment scams
- Fake investment opportunities
- Phishing websites
- Online shopping fraud
- Social media impersonation

Conventional scam detection systems often analyze individual messages or URLs in isolation. ScamGraph BD aims to investigate potential relationships between reported incidents using shared indicators, similar message templates, historical reports, and graph analytics.

> **Note:** Do not claim that existing systems universally lack these capabilities. Research novelty has not yet been established through a formal literature review.

---

## Section 3 — Core Innovation

The platform combines three levels of intelligence:

1. **Level 1 — Detection:** Machine learning and NLP analyze suspicious messages and URLs.
2. **Level 2 — Discovery:** Indicator extraction, similarity analysis, clustering, and graph algorithms discover potentially related incidents.
3. **Level 3 — Investigation:** An AI agent retrieves evidence from available investigation tools and produces understandable findings, limitations, and prevention guidance.

The primary differentiator is **dynamic relationship discovery across reported incidents** rather than isolated classification alone.

---

## Section 4 — Course Alignment

ScamGraph BD is designed to demonstrate core concepts from the AI and Data Science course:

- Python programming
- NumPy and Pandas
- Data cleaning and preprocessing
- Exploratory data analysis (EDA)
- Statistical analysis and data visualization
- Supervised machine learning (classification)
- Unsupervised machine learning (clustering, similarity)
- Neural networks and Multi-Layer Perceptron (MLP)
- Natural language processing (NLP)
- Transformers (where feasible)
- Large language models (LLMs), prompt engineering, and Agentic AI
- API integration
- Model evaluation
- MLOps fundamentals

> **Constraint:** Do not introduce unrelated algorithms merely to claim complete curriculum coverage. Every technique used must serve a real requirement in the pipeline.

---

## Section 5 — Final Feature Specification

### Feature 1: Intelligent Scam Submission and Evidence Management
- **Inputs:** Suspicious message, suspicious URL, incident description, source platform, and optional screenshot.
- **Responsibilities:** Validate inputs, preserve original evidence, assign unique report identifiers, record timestamps, track **evidence provenance** (`data_origin`: real, curated, or synthetic) and **report review status**, and submit data to the investigation pipeline.
- **Optional:** Screenshot OCR (requires feasibility verification and approval).

### Feature 2: Multilingual Scam Detection, Category Identification and Social Engineering Analysis
- **Target Languages:** English, Bangla, Banglish, and mixed-language messages. Actual language support depends on available verified training and evaluation data.
- **Proposed Techniques:** Text normalization, word-level TF-IDF, character-level TF-IDF, Multinomial Naive Bayes baseline, Logistic Regression, Linear SVM comparison, `MLPClassifier` comparison (if feasible), explainable contextual category rules, and **social engineering tactic identification** (e.g., urgency, authority impersonation, reward lure, credential/OTP harvesting).
- **Outputs:** Predicted class, model decision score or probability (where supported), relevant warning indicators, identified social engineering tactics, and model limitations.
- **Constraint:** Spam classification must not be misrepresented as comprehensive scam detection.

### Feature 3: Hybrid URL Intelligence
- **Proposed Techniques:** Passive URL parsing, URL normalization, lexical feature extraction, Random Forest classification, and historical indicator lookup.
- **Potential Features:** URL length, number of subdomains, IP-address usage, HTTPS presence, suspicious keywords, special-character counts, and domain-related features where available.
- **Optional External Intelligence:** URLhaus, PhishTank, and RDAP.
- **Constraints:** Never automatically visit submitted suspicious websites. A missing threat-feed match does not prove that a URL is safe.

### Feature 4: Context-Aware Indicator Extraction, Intelligence Explorer and Pre-Payment Safety Checker
- **Extract and Normalize:** Phone numbers, URLs, domains, email addresses, payment identifiers, requested monetary amounts, and claimed organizations (where reliably extractable).
- **Proposed Techniques:** Regular expressions, standard URL parsing, Unicode normalization, and contextual extraction rules.
- **Capabilities:** Preserve evidence context, assign **context-aware indicator roles** (e.g., distinguishing a general contact phone number from a payment identifier), support **independent indicator investigation** in an Intelligence Explorer, and provide a **pre-payment safety checker** to look up phone numbers, MFS IDs, or URLs before sending money.
- **Constraint:** Historical indicator matches represent prior allegations, not confirmed criminal ownership.

### Feature 5: Scam Template, Similarity and Duplicate Discovery
- **Goal:** Identify repeated or similar scam messages.
- **Proposed Techniques:** TF-IDF, cosine similarity, K-Means clustering, and optional multilingual Sentence Transformer embeddings.
- **Responsibilities:** Find similar historical messages, distinguish exact duplicates from similar incidents, discover recurring message patterns, and preserve separate incident records.
- **Constraint:** Do not treat semantic similarity as proof of common criminal ownership.

### Feature 6: Evidence-Aware Interactive Relationship Graph and Investigation Paths
- **Central Feature:** Construct graph relationships dynamically from stored reports and extracted indicators.
- **Proposed Node Types:** Report, Phone, URL, Domain, Email, Payment identifier, and Message template.
- **Tools:** NetworkX for graph construction and analysis; PyVis for interactive visualization.
- **Capabilities:** **Weighted graph relationships** (distinguishing strong identifier matches from weaker semantic similarities or generic entities), report-to-indicator relationships, historical report exploration, **explainable direct and indirect investigation paths** between reports, and evidence inspection.
- **Constraints:** Do not hardcode graph connections. Generic shared entities and common domains must not automatically create strong campaign associations.

### Feature 7: Temporal Scam Campaign and Emerging Pattern Discovery
- **Proposed Algorithms:** Connected Components, Louvain community detection (where appropriate), degree centrality, optional betweenness centrality, and **temporal aggregation/windowing**.
- **Responsibilities:** Identify potentially related incident groups, track **temporal campaign activity**, detect **emerging reporting patterns** (e.g., rising indicator or template frequency over time), identify frequently observed indicators, and explain why incidents were grouped.
- **Constraint:** Outputs must be described as **possible campaigns** or **candidate incident groups**, not confirmed criminal networks.

### Feature 8: Agentic AI Investigation Assistant
- **Goal:** Build an evidence-grounded, tool-calling AI assistant rather than a generic chatbot.
- **Potential Investigation Tools:** `analyze_message`, `analyze_url`, `extract_indicators`, `search_indicators`, `find_similar_reports`, `investigate_graph`, `inspect_campaign`, and `query_threat_intelligence`.
- **Outputs:** **Evidence-grounded agent explanations** (citing exact tool outputs), investigation summary, supporting evidence, related historical reports, possible relationships, uncertainty, and recommended verification and prevention actions. Show tool execution traces during demonstration.
- **Constraints:** The agent must not invent evidence or make unsupported accusations. LLM API integration depends on availability, privacy requirements, and feasibility. Treat submitted messages and retrieved evidence as untrusted data, not instructions to the agent.

### Feature 9: Scam Intelligence Analytics Dashboard
- **Proposed Visualizations:** Report counts, report distributions, indicator frequencies, language distributions, scam category distributions (where supported by labels), historical trends, possible campaign statistics, and frequently observed indicators.
- **Tools:** Pandas and Plotly.
- **Constraints:** Clearly distinguish dataset statistics from application report statistics. Synthetic reports must never be represented as real Bangladesh scam statistics.

### Feature 10: ML and Investigation Evaluation Laboratory
- **Deliverable:** Dedicated evaluation page or reproducible evaluation notebook.
- **Required Contents:** Dataset provenance, dataset size and label definitions, class distributions, data cleaning, EDA, training and test methodology, model comparison, accuracy, precision, recall, F1-score, confusion matrices, error analysis, clustering evaluation (where applicable), indicator extraction evaluation, graph relationship evaluation, and model limitations.
- **Constraint:** All results must come from actual experiments.

### Feature 11: Explainable Scam Assessment, Investigation Reports and Prevention
- **Goal:** Provide understandable investigation findings and structured investigation reports.
- **Separation of Evidence:** Machine learning predictions, extracted evidence, historical report matches, external intelligence findings, graph relationships, and uncertainty.
- **Guidance:** Provide practical prevention guidance appropriate to the observed evidence.
- **Constraint:** Do not invent an arbitrary combined scam probability.

---

## Section 6 — Competition Technology Stack

### Core Technologies
- **Python:** Primary programming language
- **Pandas:** Dataset processing
- **NumPy:** Numerical operations
- **Scikit-learn:** Machine learning, preprocessing, clustering, and evaluation
- **Regex (`re`):** Structured indicator extraction
- **Python standard URL parsing (`urllib.parse`):** Passive URL analysis
- **SQLite (`sqlite3`):** Persistent relational storage
- **NetworkX:** Graph construction and analytics
- **PyVis:** Interactive graph visualization
- **Streamlit:** Application interface
- **Plotly:** Interactive data visualization
- **Joblib:** Trained model persistence
- **Git & GitHub:** Version control

### Optional Technologies (Require Feasibility Verification and Approval)
- Sentence Transformers
- PyTorch (if required by an approved Transformer model)
- LLM API with tool calling
- External threat-intelligence APIs
- Screenshot OCR

### Technologies Excluded from the Competition MVP
- React
- FastAPI
- PostgreSQL
- Neo4j
- Docker
- Microservices
- Complex authentication infrastructure

*(These may be considered after the competition.)*

---

## Section 7 — System Architecture

Proposed end-to-end data flow:

```text
User submission
  -> Input validation
  -> Text and URL preprocessing
  -> ML analysis
  -> Indicator extraction
  -> SQLite persistence
  -> Historical lookup
  -> Similarity analysis
  -> NetworkX graph construction
  -> Possible campaign discovery
  -> Evidence-grounded investigation
  -> Streamlit presentation
```

Keep storage, ML, graph logic, agent tools, and UI responsibilities strictly separated into modular components.

---

## Section 8 — Preliminary Database Design

Use **SQLite** for the competition version. Candidate tables:

- **`reports`:** `report_id`, `original_message`, `submitted_url`, `incident_description`, `source_platform`, `created_at`, `status`, `data_origin`
- **`indicators`:** `indicator_id`, `indicator_type`, `normalized_value`
- **`report_indicators`:** `report_id`, `indicator_id`, `evidence_context`
- **`analysis_results`:** `analysis_id`, `report_id`, `analysis_type`, `predicted_class`, `decision_score`, `model_version`, `created_at`

> **Notes:** This schema is preliminary and must be finalized during Phase 6 (Database and Report Management). Use foreign keys, appropriate constraints, parameterized queries, and transactions. NetworkX will construct graphs from stored relationships. Do not create the database during documentation initialization.

---

## Section 9 — Dataset Strategy

### Candidate Sources
- **Message Classification:** UCI SMS Spam Collection (`https://archive.ics.uci.edu/dataset/228/sms`)
- **URL Intelligence:** PhishTank (`https://phishtank.org/`), URLhaus (`https://urlhaus.abuse.ch/`), plus additional suitable legitimate URL datasets to be identified and verified.
- **Local Language Support:** Verified Bangla and Banglish datasets, if available. Carefully curated examples may supplement evaluation but must be labeled according to their origin.
- **Graph Investigation:** Clearly labeled synthetic incident reports containing known relationships for controlled testing.

### Verification Requirements
Candidate datasets are **not yet verified or approved for training**. Before using any dataset, document:
- Original source, accessibility, license/usage restrictions, and download date
- Original labels, dataset size, class distribution, missing values, and duplicates
- Task suitability and known limitations

### Labeling Constraints
- Spam and scam are **not** interchangeable labels.
- Malicious URLs and phishing URLs are **not** interchangeable labels.
- Synthetic examples must **not** be represented as real incidents.

---

## Section 10 — Evaluation Methodology

- **Classification:** Separate training and test datasets; use validation or cross-validation where appropriate; prevent duplicate and template-related data leakage; fit preprocessing only on training data; compare models using consistent splits; report precision, recall, F1-score, accuracy, and confusion matrices; evaluate language groups separately when sufficient labeled data exists.
- **Similarity & Clustering:** Evaluate known similar and unrelated message pairs; examine false-positive relationships; use silhouette score where appropriate; conduct manual cluster inspection.
- **Indicator Extraction:** Use annotated test examples; measure entity-level precision, recall, and F1-score where feasible.
- **Graph & Campaign Discovery:** Use synthetic test cases with known relationships; verify expected nodes and edges; verify unrelated reports remain separate; test generic indicators that could create misleading relationships; evaluate candidate campaign grouping.
- **Agentic AI:** Verify tool selection, evidence retrieval, unsupported-claim checks, uncertainty handling, failure handling, and resistance to prompt-injection instructions embedded in submitted evidence.
- **Application:** Test input validation, database persistence, end-to-end investigations, and measure actual response times where feasible.

---

## Section 11 — MLOps and Reproducibility

- Reproducible training scripts with documented random seeds
- Dependency version records
- Saved fitted preprocessing and model pipelines (Joblib)
- Model metadata and dataset provenance
- Evaluation outputs
- Version control (Git) and deployment instructions
- Basic automated tests

*(Advanced MLOps infrastructure is optional.)*

---

## Section 12 — Proposed Project Structure

```text
ScamGraph-BD/
    AGENTS.md
    MASTER_BRIEF.md
    PROGRESS.md
    README.md
    .gitignore
    .env.example
    requirements.txt
    app.py
    data/
        raw/
        processed/
        synthetic/
    notebooks/
    src/
    models/
    tests/
    docs/
    reports/
```

Create implementation submodules incrementally. This is a proposed structure only; do not create these directories or additional files during Phase 0.2.1.

---

## Section 13 — Implementation Roadmap

- **Phase 0: Project Initialization**
  - `0.1` Workspace inspection
  - `0.2.1` Project documentation
  - `0.2.2` Git, virtual environment, and initial directory structure
  - `0.2.3` Core dependency installation and verification
- **Phase 1: Dataset Collection and Verification** — Verify sources, licensing, labels, accessibility, and task suitability.
- **Phase 2: Preprocessing and EDA** — Clean datasets, inspect distributions, visualize patterns, and prepare reproducible data splits.
- **Phase 3: Message Classification** — Implement, train, compare, evaluate, and save message classifiers.
- **Phase 4: URL Intelligence** — Implement URL feature extraction, train and evaluate a URL classifier, and save the model.
- **Phase 5: Indicator Extraction** — Implement and test structured indicator extraction and normalization.
- **Phase 6: Database and Report Management** — Implement SQLite schema, persistence, retrieval, and report-indicator relationships.
- **Phase 7: Scam Template Discovery** — Implement similarity retrieval, duplicate detection, and clustering.
- **Phase 8: Relationship Graph** — Construct dynamic graphs from stored reports and indicators.
- **Phase 9: Possible Campaign Discovery** — Implement connected components, appropriate community detection, and graph analytics.
- **Phase 10: Agentic AI Investigation** — Implement approved investigation tools and evidence-grounded tool calling.
- **Phase 11: Dashboard and Integration** — Integrate the working modules into Streamlit.
- **Phase 12: Evaluation and MLOps** — Verify reproducibility, model persistence, application testing, and deployment readiness.
- **Phase 13: Competition Preparation** — Prepare demonstration scenarios, presentation, evaluation results, and technical explanations.

> Evaluate each feature during its implementation phase rather than postponing all testing until Phase 12.

---

## Section 14 — Competition Priorities

### Priority 1 — Essential Deliverables
- Verified datasets, data cleaning, and EDA
- Genuine trained message classifier
- URL intelligence (where suitable data is available)
- Automatic indicator extraction
- SQLite persistence
- Dynamic relationship graph and basic candidate campaign discovery
- Functional Streamlit application
- Actual evaluation results and explainable findings

### Priority 2 — Competitive Advantages
- Model comparisons (including MLP comparison)
- Similar message retrieval and K-Means clustering
- Agentic AI tool calling
- Interactive intelligence dashboard

### Priority 3 — Optional Extensions
- Multilingual Sentence Transformers
- Live external threat-intelligence APIs
- Screenshot OCR
- PDF investigation reports
- Cloud deployment

*(Priorities may be revised after feasibility testing and explicit approval.)*

---

## Section 15 — Future Scope

- Improved Bangla and Banglish scam datasets and advanced multilingual Transformers
- PostgreSQL, Neo4j, React, and FastAPI
- Graph Neural Networks and temporal graph analytics
- Advanced campaign correlation
- Browser extension and mobile application
- Authorized financial institution intelligence sharing
- Privacy-preserving investigation infrastructure and professional threat intelligence API

*(Research novelty must be established through literature review and comparison with existing systems.)*

---

## Section 16 — Ethical and Security Requirements

- Protect personal information and mask sensitive identifiers in public demonstrations.
- Avoid exposing real victims' information.
- Do not automatically visit suspicious URLs.
- Do not publish unsupported criminal accusations; treat reports as unverified allegations.
- Clearly label synthetic data.
- Keep API credentials outside source code.
- Use parameterized database queries.
- Treat LLM inputs and retrieved evidence as untrusted.
- Do not send unnecessary personal information to external AI services.
- Communicate uncertainty clearly.

---

## Section 17 — Risks and Open Questions

- Dataset availability and licensing
- Local language (Bangla/Banglish) data scarcity
- Spam versus scam label mismatch
- URL dataset suitability
- Python 3.13 package compatibility
- External API availability and quotas
- LLM hallucinations and false-positive predictions
- Misleading graph relationships
- Privacy concerns
- Limited development time (presentation: December 30, 2026)
- Unknown competition judging rubric

> No experimental results or dataset availability have been independently verified yet.

---

## Section 18 — Cross-Cutting Engineering Requirements (Addendum)

> **Note:** The requirements below define engineering guardrails, scope priorities, and operational standards for ScamGraph BD. They are **requirements**, not implemented capabilities.

### A. Competition MVP Cut Line
- **Must Complete:** Scam submission and evidence storage; message classification and measured evaluation; social engineering analysis; context-aware indicator extraction; historical indicator search; dynamic relationship graph; explainable investigation paths; evidence-grounded investigation report; offline demonstration fallback.
- **Should Complete:** Passive URL classification; template similarity and duplicate discovery; basic candidate campaign grouping; analytics dashboard; pre-payment safety checker; LLM tool-calling investigation assistant.
- **Defer if Necessary:** Louvain community detection; advanced clustering; Transformers; external threat intelligence; OCR; PDF export; advanced temporal pattern detection; production-grade moderation and access control.

### B. Privacy and Correction Process
- Reports represent allegations, not proof of criminal activity.
- Mask sensitive identifiers in public interfaces and logs; store full identifiers only where necessary.
- Separate `data_origin` from `verification_status`.
- Support future correction, dispute, and removal processes; redact unnecessary personal information.
- Define evidence retention requirements before real public deployment.
- Use fictional identifiers throughout the competition demonstration.

### C. Dataset Governance
- Maintain a datasheet for each dataset recording origin, licence, collection period (where available), label definitions, language coverage, class distribution, provenance, and limitations.
- Keep original label systems separate; prevent exact duplicate and meaningful template leakage.
- Fit future preprocessing transformations only on training data.
- Include majority-class and simple keyword-rule baselines; evaluate language groups separately.
- Consider time-based evaluation only if reliable timestamps exist.

### D. Calibration and Abstention
- Distinguish model scores from calibrated probabilities.
- Support uncertain or insufficient-evidence outcomes.
- Keep classification, category suggestions, social engineering tactics, evidence strength, and verification status separate; do not invent confidence values.

### E. Indicator Normalization
- Normalize Bangladesh phone formats consistently; distinguish caller, receiver, and support contact roles.
- Distinguish full URLs from domains; preserve original URL evidence; remove only recognized tracking parameters for matching.
- Apply platform-aware social handle normalization.
- Preserve amount, currency, and contextual role.
- Store raw evidence, normalized value, extraction method, contextual role, and uncertainty; support correction of contextual roles.

### F. Graph Safeguards
- Preserve evidence provenance on every edge; suppress or down-weight generic indicators.
- Explain every investigation path; track first and last observed dates.
- Test unrelated reports sharing only generic indicators; avoid interpreting graph communities as proven criminal campaigns.

### G. Agent Guardrails
- Fixed allowlist of investigation tools; enforce maximum tool steps and timeouts.
- Treat submitted evidence as untrusted data; ground factual claims in report IDs or tool results.
- Never automatically visit suspicious URLs; redact sensitive tool traces.
- Provide a deterministic fallback investigation report; do not describe a fixed deterministic pipeline as an autonomous agent.

### H. Demo Resilience
- Seeded fictional demonstration database, locally stored versioned models, and offline fallback.
- Scripted investigation with expected results, plus backup screenshots or recorded demonstration.
- Locked dependencies and reproducible seeds.
- Clear distinction between measured results, synthetic examples, and planned capabilities.
- Immediate-help guidance for users who already sent money or disclosed credentials.
