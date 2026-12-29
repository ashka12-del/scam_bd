# ScamGraph BD Streamlit competition release

## Launch locally

From the repository root in PowerShell:

~~~powershell
.\.venv\Scripts\python.exe -B -m streamlit run app.py
~~~

Open `http://127.0.0.1:8501`. The server binds to loopback, so the default app is available on this computer. Streamlit telemetry is disabled. The application uses the existing environment, local models, and saved evaluation files.

On first launch, the app seeds its own writable fictional database at `data/demo/streamlit-fictional.sqlite3`. Subsequent launches reuse that file and its practice submissions. The approved evaluation database is separate. Set `SCAMGRAPH_DEMO_DB` to a new local path to practice from a fresh seed.

For private local work, `SCAMGRAPH_ENABLE_REAL=1` enables **Local real evidence** only when the app listens on loopback. Its default database is `data/private/streamlit-local.sqlite3`. Keep that instance private. Local storage has no app authentication or database encryption.

## Run the fictional demonstration

1. Open **Overview → Open fictional scenario**. A fresh seeded dashboard shows 40 stored reports, 7 candidates, 63 distinct indicators, and 22 reports connected by strong evidence.
2. In **Scam Analyzer**, select a fictional example, then **Load fictional scenario → Preview analysis**. The mixed-language example shows both Bangla and English. Read the message assessment, suggested categories, contextual tactics, and URL abstention. Select **Save report** once.
3. Open **Extracted evidence**, choose a masked indicator reference, and select **Look up this indicator**. **Verify Before Paying** shows linked incidents, contextual roles, and review status. **Open matching report** brings the selected pair to the graph. The separate pre-payment mode gives precautionary guidance for payment identifiers, phones, and URLs.
4. In **Investigation Center**, inspect the selected path or choose another target. With the mixed-language sample, choosing `SYNTH-003` demonstrates an indirect path. Use **Fit graph**, select nodes, and open the supporting occurrence references. Under **Investigation report**, run **Investigate selected report** to see findings, guidance, limitations, and a redacted trace from the deterministic offline tools.
5. From **Evidence graph**, choose **Find campaigns for this report**. **Campaign Intelligence** presents the candidate's distinct indicator coverage and its reporting and incident timelines. Select a member report to return to the graph.
6. Open **Model Performance** to review the saved benchmarks and fictional development results. The dashboard now shows 41 reports after one confirmed save. The saved benchmark results remain reproducible against their original fixtures.

The [competition checklist](COMPETITION_DEMO_CHECKLIST.md) is a condensed presentation script.

## Important functions and data flow

| Function or component | What it does |
| --- | --- |
| `app.py` and `presentation.navigate` | The sidebar labels are separate from internal routes. A button can carry a case reference into the destination before Streamlit creates its widgets. The active origin scopes handoff state, and the graph retains its selection across page visits. |
| `workspace.open_workspace` and `_publish_seeded_database` | The application checks the database origin and the fictional trigger. It builds the seed in a temporary directory on the same volume. A hard link publishes the complete file atomically. When hard links are denied on Windows, a non-replacing rename publishes it instead. If another session already created the destination, its database is kept. |
| `preview_report` and `save_draft` | Preview calls the existing message, passive URL, and indicator services. Saving passes the confirmed draft to the existing SQLite transaction. One opaque ID identifies a draft across save retries. A deliberately new draft gets its own ID. |
| `lookup_saved_indicator` | The handoff carries the report and occurrence references. The destination checks them against the active origin and uses the existing normalized lookup. Matching values and raw message snippets stay out of the result table. |
| `render_graph_html` | PyVis renders the origin-scoped NetworkX graph using bundled local JavaScript and CSS. Existing relationship rules decide which edges appear. The renderer adds a dark canvas, fit controls, masked aliases, selected-path highlighting, and node connection counts. Content Security Policy blocks outbound connections from the graph. |
| Campaign evidence table | The parent indicator supplies the type. Each occurrence supplies a report, role, field, and offsets. Coverage divides the number of distinct reports linked by an indicator by the number of reports in the candidate. Two mentions in one report count once. |
| `evaluation_laboratory` | Reads saved local CSV and JSON aggregates. Validation selections drive the default confusion matrices. The page separates corpus benchmark metrics from fictional development checks and uses readable model names. |

The app has no combined scam probability. A corpus label, a contextual rule, a historical match, and a graph link each answer a different question. Technical scores stay in an expandable section. URL parsing is passive, and deployment abstention is preserved. An empty lookup gives no safety verdict. Shared evidence supports investigation and cannot establish criminal ownership.

## Reading the saved evaluations

- English SMS and multilingual SMS show held-out comparisons, confusion matrices, class precision and recall, and author-language results where available. These benchmarks reflect their source corpora. Small language groups carry uncertainty.
- The URL panel shows the HTTP/HTTPS shortcut diagnostic and the validation gate. The no-scheme model had zero scheme-induced prediction flips, yet it still failed the deployment gate.
- Extraction, similarity, graph, and campaign results describe the approved fictional fixture. The K-Means panel shows within-cluster sum of squares, elbow and silhouette results. Low silhouette values and broad clusters supported keeping it exploratory. The equal-weight combined retrieval experiment also fell short of the word-only baseline.

## Verify the release

~~~powershell
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_streamlit_mvp.py tests/test_investigation_assistant.py tests/test_investigation_graph.py
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
.\.venv\Scripts\python.exe -B -m pip check
~~~

Tests cover all pages, case handoffs, direct and indirect paths, no-path behavior, missing inputs and models, origin isolation, rerun-safe submission, the read-only assistant, and the Windows database publication race. The browser walkthrough used a fresh fictional database and blocked off-origin requests. It checked the laptop and projector layouts and captured the screenshots below.

- Targeted and full test counts depend on whether local datasets/models are present. On a fresh clone, local-artifact checks skip explicitly; on the prepared competition machine, run with `SCAMGRAPH_REQUIRE_LOCAL_ARTIFACTS=1` so missing datasets or models fail instead of skipping.
- `pip check` found no broken requirements. SHA-256 checks matched 8 raw inputs, 13 processed files, 2 fictional fixture files, 21 model artifacts, 3 experiment locks, and 4 locked English evaluation source files. The URL deployment selection remains abstained.
- Chrome visited all six pages at laptop and projector sizes (1440 × 960 and 1280 × 720). The walkthrough rendered Bangla text and the offline PyVis canvas, followed the saved report to a strong indirect path and an offline investigation report, and verified **41 fictional SQLite rows after one save**. It recorded zero off-origin requests and zero JavaScript exceptions.

### Screenshot gallery

| Page | Fictional capture |
| --- | --- |
| Overview | [Dashboard](../reports/app_review/release/01-overview.png) |
| Scam Analyzer | [Analysis preview](../reports/app_review/release/02-scam-analyzer.png) |
| Verify Before Paying | [Masked historical results](../reports/app_review/release/03-verify-before-paying.png) |
| Investigation Center | [Evidence path](../reports/app_review/release/04-investigation-center.png) · [Offline investigation report](../reports/app_review/release/04a-offline-investigation-report.png) |
| Campaign Intelligence | [Candidate timeline and indicators](../reports/app_review/release/05-campaign-intelligence.png) |
| Model Performance | [Held-out comparison and confusion matrix](../reports/app_review/release/06-model-performance.png) |
| Projector | [Overview at 1280 × 720](../reports/app_review/release/projector-overview.png) · [Graph at 1280 × 720](../reports/app_review/release/projector-investigation.png) |

## Limitations and course alignment

The interface targets a local operator and the competition archive. Larger archives need performance evaluation, particularly graph layout and retrieval. Evidence tables keep technical fields available even when a projector-sized window requires scrolling. A non-Windows filesystem that denies hard links needs an existing initialized workspace or a filesystem that supports atomic hard-link publication. Verification covers the Windows competition setup.

The demo combines Python service composition, SQL transactions, descriptive statistics, Plotly charts, supervised classification, contextual NLP rules, NetworkX paths and components, and unsupervised clustering evaluation. The deterministic assistant demonstrates how to build a report from actual tool evidence. No external provider is active in this release.

