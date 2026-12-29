# Phase 10 — Evidence-Grounded Investigation Assistant (`docs/INVESTIGATION_ASSISTANT.md`)

---

## 1. Overview & Mode Distinction

ScamGraph BD's investigation assistant runs **deterministically offline by default** (`mode: "deterministic_offline"`). It orchestrates seven bounded, read-only local tools over a stored SQLite report and produces an evidence-grounded report with explicit tool references (`T1`, `T2`, ...), uncertainty notes, and practical prevention guidance.

> **Important Distinction:** Deterministic offline orchestration is **not** an autonomous LLM agent. Simulated or deterministic tool calls are never described as LLM-powered agentic reasoning.

---

## 2. Seven Read-Only Investigation Tools (`src/investigation/tools.py`)

All tools are bound to a single `report_id`, SQLite connection, and `data_origin`, with strict argument validation (`TOOL_SPECS`, `ARG_TYPES`), execution caps (`MAX_CALLS = 12`, `MAX_RESULTS = 5`, `MAX_OCCURRENCES = 40`), archive size limits (`MAX_ARCHIVE_REPORTS = 2000`, `MAX_ARCHIVE_OCCURRENCES = 20000`), and wall-clock deadlines:

1. `analyze_message` — Reads stored message classification, contextual category rules, and social engineering tactics.
2. `analyze_url` — Passively analyzes `submitted_url` (never visits URLs; preserves `url_deployment_abstained`).
3. `extract_indicators` — Reads stored indicator occurrences and safe lookup options (excluding private roles).
4. `lookup_indicator` — Looks up a case indicator by `occurrence_id` within the same `data_origin`.
5. `find_similar_reports` — Finds exact duplicates, masked template matches, and word/character cosine neighbors.
6. `investigate_path` — Explains a graph path to `target_report_id` or lists direct links.
7. `inspect_campaign` — Lists the candidate campaign containing the case report (if any).

All traces (`ref`, `tool`, `status`, `elapsed_ms`) are redacted and never expose raw PII, phone numbers, emails, or URLs.

---

## 3. Provider-Independent Contract (`src/investigation/provider.py`)

- `ToolProvider` defines a minimal `next_step(request, *, timeout_seconds) -> dict` protocol.
- `fixture_ids()` requires the exact approved 40-report fictional corpus (`REPORTS_SHA256`) before any external provider can run; real reports or modified corpora block external providers (`blocked_unapproved_corpus`).
- `_safe_result()` projects only trusted enum values, refs, and approved fixture IDs.
- Any invalid ref, unapproved target ID, timeout, or provider error triggers `deterministic_offline_fallback`.

---

## 4. Gemini API Free-Tier Feasibility Evaluation

- **Status:** Evaluated as **optional / deferred**; **no external Gemini API calls** are made and **no extra SDK dependencies** were installed.
- **Candidate Free-Tier Model:** `gemini-2.5-flash` (or `gemini-2.0-flash` via Google AI Studio free tier, subject to current quota availability).
- **Quota & Privacy Requirements:**
  - Free-tier quotas enforce strict requests-per-minute (RPM) and requests-per-day (RPD) limits.
  - Free-tier API usage may be subject to provider logging depending on tier/region; therefore, **only masked fictional evidence** (`data/synthetic/` gated by `fixture_ids`) may ever be sent, and **never** real user submissions.
- **Setup Steps (if separately approved later):**
  1. Generate a free-tier API key in Google AI Studio (without enabling paid billing).
  2. Store `GEMINI_API_KEY=...` in a local, Git-ignored `.env` file.
  3. Implement a lightweight `ToolProvider` adapter using standard `urllib.request` or an approved SDK, and test exclusively on `data/synthetic/`.

---

## 5. Streamlit Integration, Performance & Testing

- Integrated into the **Investigation Graph** page (`src/ui/pages.py`) via the **Investigate selected report** button, displaying the summary, supporting evidence table, related reports, uncertainty/limitations, prevention guidance, and redacted tool trace.
- **Measured Timings (40-report seeded fictional database):**
  - Cold-start `investigate_report("SYNTH-001", target_report_id="SYNTH-003")`: `81.31 ms` (primary bottleneck: `find_similar_reports` at `55.89 ms` due to per-call word/char TF-IDF fitting; `investigate_path` `7.36 ms`; `inspect_campaign` `2.66 ms` reusing cached graph).
  - Subsequent warm calls: `64.07 ms` (same report) and `66.12 ms` (`SYNTH-002`).
- **Verification & Limitations:**
  - Tested in `tests/test_investigation_assistant.py` covering all 7 tools, prompt-injection resistance (`SYNTH-038`, `SYNTH-039`), immediate-help guidance (`SYNTH-040`), origin isolation, invalid arguments, timeouts, call limits, provider failures, atomic workspace publish fallback, and Streamlit `AppTest` click-through of the Investigation Graph assistant.
  - Live Chrome DevTools browser verification could not connect in this environment because Chrome remote debugging (`DevToolsActivePort`) was not enabled; Streamlit UI rendering and button interaction were verified via `AppTest`.
