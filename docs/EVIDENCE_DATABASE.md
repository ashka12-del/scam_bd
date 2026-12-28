# Phase 6 evidence database and historical lookups

**SQLite** is a local relational database stored in a file. Tables give evidence a consistent shape. A **primary key** identifies each row; a **foreign key** requires that a related row actually exists. The database stores one report separately from canonical indicator keys to avoid copying the same canonical value for every mention. This is **database normalization**, distinct from normalizing a phone or URL string.

## Schema and relationships

| Table | What it stores | Relationships |
| --- | --- | --- |
| `reports` | Opaque report ID, original message, URL and description, submitted platform and language tag, reported and incident UTC timestamps, origin, verification state, analysis version and provenance | One report can have many occurrences and analysis rows |
| `indicators` | Canonical type, normalized value and scope with a uniqueness constraint | One key can occur in many reports |
| `indicator_occurrences` | Report and indicator IDs, original field and offsets, role, method, rule, evidence context bounds and optional provider, platform, currency or comparison key | This linking table gives reports and indicators a many-to-many relationship without erasing repeated mentions |
| `analysis_results` | Separate message and URL assessments keyed by report, service and analysis version | One-to-many from reports. Keeps statuses and derived evidence pointers without repeating the raw input text. |

Indexes speed up exact typed keys, joins from indicators to reports, and metadata filters. An unscoped handle is scoped to its report in the database, preventing unrelated reports from merging around an unknown platform. Repeated amounts, support contacts and generic domains are searchable evidence but provide no automatic campaign links. Future graph construction can use the linking rows and consider the role, evidence and provenance for each edge.

## Submitting and reviewing evidence

```python
from contextlib import closing
from src.storage import open_database
from src.services.report_service import submit_report
from src.services.indicator_search import pre_payment_check, search_indicator

with closing(open_database(":memory:")) as db:
    saved = submit_report(
        db, report_id="SYNTH-LOCAL-DEMO",
        incident_description="A listing requested an advance fee to PAYMENT_ID_001.",
        synthetic_mode=True, data_origin="synthetic",
    )
    history = search_indicator(
        db, "payment_id", "PAYMENT_ID_001", data_origin="synthetic", synthetic_mode=True,
    )
    check = pre_payment_check(db, "payment_id", "PAYMENT_ID_001", include_synthetic=True)
```

`submit_report()` checks types and sizes, uses a supplied opaque ID or generates one, preserves the literal strings, and normalizes supplied timestamps to UTC. It rejects submissions with no content. A report can consist of a description alone. Message and URL analysis run only for their respective inputs. A reported malformed URL can remain evidence, with its analysis abstaining. The deployed URL classification gate still abstains on valid URLs as well.

A **transaction** makes a set of database writes succeed or fail as one unit. Report, indicators, occurrences, and analysis are saved in one write transaction. Failed inserts or invalid span checks roll back that transaction. Duplicate IDs are rejected and a distinct ID can store evidence text identical to another report. The immutable-evidence trigger blocks direct rewrites of originals. **Parameterized SQL** sends user values separately from SQL instructions, so quotes in evidence are stored as text. Foreign-key enforcement is enabled on opening the database.

**Provenance** tracks where evidence came from. `data_origin` is real, curated, or synthetic. It is separate from `verification_status`. Real and curated reports start unverified. A local review workflow can use `update_verification_status()` to move through under-review, verified, disputed or rejected states. A reviewer supplies a reason and their local identifier. The transaction appends the change to status history. Verified refers to an operator's review of the evidence, not a verdict of fraud. The fictional state is fixed as `unverified_synthetic_fixture`.

For corrections, review the original and its provenance, add a new report with a new ID and a `supersedes_report_id` provenance note, and update or dispute the original review status through the local workflow. For an authorized removal, identify the exact report and review affected exports and backups first. In a controlled transaction, remove the report by bound ID, let the foreign keys cascade its occurrences and analysis, and remove canonical identifiers only after confirming they have no other occurrences. Verify the resulting counts and backups. This checkpoint does not provide a public editing, deletion or authentication endpoint.

## Search and privacy

`search_indicator()` normalizes the supplied lookup type and uses an exact key, optionally scoped by provider or social platform. Phone search can also find the same number stored in payment context. Queries can filter by origin and verification status. The response returns linked report IDs, safe provenance fields, occurrence roles and offsets, first/last reported UTC times, occurrence count, and **distinct** report counts, including those with a suspicious-role occurrence. Multiple occurrences in one incident count once toward the distinct-report total. Paging is limited to the requested recent report count while full match totals are retained.

`pre_payment_check()` takes a phone number, payment identifier or full URL. Fictional data is excluded by default. Explicit inclusion retains the synthetic origin label. A historical match is an allegation signal, no match does not establish safety, and the checker never issues a claim about a person's criminal ownership. Verify the request through an independently trusted channel.

Search results omit raw identifiers and message text. They return pointers into evidence. Trusted local callers can opt in with `get_report(db, report_id, include_evidence=True)` when they need original material. The SQLite file and transaction sidecars are Git-ignored. The database is local plaintext and can contain personal information or URL credentials. Limit filesystem access, avoid logging identifiers, and keep generated or shared reports to reviewed aggregates. Directory permissions, backups, encryption and a retention policy are deployment responsibilities.

## Separate fictional demonstration

```powershell
.\.venv\Scripts\python.exe -B -m src.services.seed_demo
.\.venv\Scripts\python.exe -B -m src.services.seed_demo
.\.venv\Scripts\python.exe -B -m src.extraction.evaluate_indicators
.\.venv\Scripts\python.exe -B -m pytest -q
.\.venv\Scripts\python.exe -B -m pip check
```

The default demonstration file is `data/demo/scamgraph-fictional.sqlite3`. The seeder validates the approved reports SHA-256, uses `submit_report()` for every missing fixture, checks original evidence before skipping an existing fixture, and refuses a database containing unrelated reports. A trigger prevents adding a real or curated report to the demo. Ground truth is never passed to submission or stored as extracted evidence. The path audit examines real extraction outputs and exact historical lookups after seeding. Automated tests use temporary databases.

The first seed inserted **40** reports and the second inserted **zero**. All 40 IDs are present with synthetic origin and fixed unverified synthetic status. The database contains **63 canonical keys, 152 evidence occurrences and 58 analysis results**. All **18 URL assessments** retained classifier abstention. The foreign-key check passed.

| DEMO_PATH_01 adjacent reports | Genuinely extracted shared value | Historical lookup found both |
| --- | --- | --- |
| SYNTH-001 and SYNTH-002 | `PAYMENT_ID_001` | Yes |
| SYNTH-002 and SYNTH-004 | `https://jobs.example/apply` | Yes |
| SYNTH-004 and SYNTH-003 | `PAYMENT_ID_002` | Yes |

The synthetic support contact `TEST-SUPPORT-001` and victim contact `TEST-VICTIM-001` each matched two distinct reports, with zero suspicious-role reports for either contact. Multiple textual occurrences did not increase those report counts. The checks confirm the database evidence needed for a later graph. The database contains no graph or inferred campaign links. [Extraction and path audit](../reports/evaluation/indicator_extraction/synthetic_development.json)
