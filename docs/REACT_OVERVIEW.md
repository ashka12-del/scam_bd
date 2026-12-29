# React Overview prototype

The December 31, 2026 presentation still has the complete six-page Streamlit application as its backup. This checkpoint adds a separate Overview for visual review. The two starting actions explain which Streamlit page to open while the new frontend is limited to Overview.

## Run locally

From the repository root in PowerShell, prepare a separate environment and build the browser assets once. Installation needs package access. The built app can run offline.

```powershell
.\.venv\Scripts\python.exe -m venv .venv-frontend
.\.venv-frontend\Scripts\python.exe -m pip install -r requirements-frontend-api.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv-frontend\Scripts\python.exe -B -m src.services.seed_demo --database data/demo/react-overview.sqlite3
```

Launch the prototype at [127.0.0.1:8766](http://127.0.0.1:8766). In another terminal, use the existing Streamlit environment if you want to follow the full workflow.

```powershell
.\.venv-frontend\Scripts\python.exe -B -m uvicorn src.api.app:app --host 127.0.0.1 --port 8766
.\.venv\Scripts\python.exe -B -m streamlit run app.py
```

For frontend development, run `npm.cmd --prefix frontend run dev` with the API process on port 8766. Vite forwards the two API requests locally. For a presentation, prefer the compiled build so that only the Python process is needed for the React page.

## How the pieces work

1. **Separate fictional storage.** The existing seeder verifies the approved fixture and populates `data/demo/react-overview.sqlite3`. The API opens that file with SQLite's read-only mode. `fictional_snapshot` rejects a missing, wrong-schema, or mixed-origin database. The API does not accept a database path or data origin from the browser.
2. **Existing relationship rules.** `build_overview` reuses the origin-filtered NetworkX graph, the existing dashboard counts, and the existing strong-evidence connected components. A connected component is a group that can be reached through shared qualifying evidence. The frontend never decides whether a relationship is strong.
3. **Two small responses.** The JSON route provides totals, reported dates, the four most recent report references, and up to three candidate groups. Pydantic defines the display fields, so raw report content and identifiers never reach the Overview. The graph route selects the most widely shared indicator in the largest candidate group, shows two of its reports, and asks the original path service to verify the connection. The existing PyVis renderer uses aliases, local assets, and a restrictive content security policy. React gives its frame script permission only.
4. **Presentation state.** React renders the figures the API returned. Tailwind utilities and local CSS define the layout. Lucide icons are bundled. The height of each bar is the observed daily count divided by the observed peak count. Dates use UTC, and the chart uses up to ten days with activity. A workspace with no reports has counts of zero and an explicit empty state.
5. **Plain-language next steps.** The action buttons explain how to continue in Streamlit. The graph leads with what the two reports share. Occurrence references are expandable, and the screen explains that shared evidence alone cannot establish ownership.

## Targeted checks

```powershell
.\.venv-frontend\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_react_overview.py
.\.venv-frontend\Scripts\python.exe -B -m pip check
npm.cmd --prefix frontend run build
```

The API tests cover stored counts, an added fictional report, masking, the offline graph, missing databases, and rejection of another origin. The Overview intentionally displays no raw messages, and the existing Streamlit analyzer remains the place to demonstrate Bangla message input and findings.
