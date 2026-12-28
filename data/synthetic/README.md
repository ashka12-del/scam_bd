# Synthetic Investigation Dataset (`data/synthetic/`)

> **Important:** All 40 incidents, identifiers, URLs, phone numbers, and relationships in this directory are **100% fictional**. They are synthetic test fixtures for evaluating indicator extraction, duplicate/template discovery, relationship graphs, and agentic safety.

## Files
- `investigation_reports.json` — Synthetic report inputs (`data_origin: "synthetic"`).
- `investigation_ground_truth.json` — Separate expected answers (never passed as application inputs).
- `manifest.json` — Version, deterministic configuration, counts, distributions, and SHA-256 checksums.

## Regenerate & Validate

```powershell
.\.venv\Scripts\python.exe -m src.synthetic.generate_investigation_dataset
.\.venv\Scripts\python.exe -m src.synthetic.validate_investigation_dataset
.\.venv\Scripts\python.exe -m pytest tests/test_synthetic_dataset.py -v
```
