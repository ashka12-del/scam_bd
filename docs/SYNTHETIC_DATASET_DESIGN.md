# Synthetic Investigation Dataset Design (`docs/SYNTHETIC_DATASET_DESIGN.md`)

> **Disclaimer:** Every report, identifier, URL, and relationship in `data/synthetic/` is **100% fictional** and deterministically authored for controlled software and evaluation testing. Nothing in this dataset represents real Bangladesh scam incidents or verified criminal networks.

---

## 1. Dataset Purpose

- **Why classification datasets are insufficient:** Supervised text/URL datasets (UCI SMS Spam, Bengali SMS Smishing, PhiUSIIL) label individual items in isolation. They do not contain cross-report shared payment IDs, multi-step indicator chains, contextual indicator roles, or timestamped campaign clusters.
- **What synthetic ground truth means:** Scenario-defined expected answers (expected indicators, roles, template groups, positive/negative graph pairs, investigation paths, and abstention behavior) used to test whether our extraction, graph, and agent modules behave correctly.
- **How synthetic reports differ from real reports:** Real reports are noisy, unverified user allegations with unpredictable phrasing and real PII. Synthetic reports are clean, controlled, non-sensitive test cases with known ground truth.
- **Evaluation boundary:** Synthetic graph evaluation verifies **code correctness and relationship logic**, not real-world campaign detection accuracy.
- **Negative controls:** Deliberately include unrelated reports sharing only generic entities (e.g., `"bKash"`, `"Facebook"`, `"500 BDT"`, or support contacts) to verify the graph does not create false campaign links.

---

## 2. Record Schema (`investigation_reports.json`)

Each report in `reports` contains:
- `report_id` (str): Stable unique ID (`SYNTH-001` .. `SYNTH-040`).
- `original_message` (str): Raw synthetic message text.
- `submitted_url` (str | null): Optional fictional URL using reserved `.example` / `example.com` / `example.org` domains.
- `incident_description` (str): Short context provided by the fictional reporter.
- `source_platform` (str): e.g., `SMS`, `WhatsApp`, `Facebook`, `Web`, `Email`.
- `language` (str): `en`, `bn`, `banglish`, or `code_mixed`.
- `reported_at` (str): ISO-8601 UTC submission timestamp.
- `incident_at` (str | null): ISO-8601 UTC incident occurrence timestamp (when available).
- `data_origin` (str): Always `"synthetic"`.
- `verification_status` (str): Always `"unverified_synthetic_fixture"`.
- `scenario_id` (str): Scenario tag (`A`–`J`) for controlled test filtering.

> Ground-truth answers are stored **separately** in `investigation_ground_truth.json` and are never passed as ordinary application inputs.

---

## 3. Ground-Truth Schema (`investigation_ground_truth.json`)

- **`report_expectations`** (list keyed by `report_id`):
  - `expected_assessment`: `suspicious`, `benign`, or `uncertain`.
  - `expected_categories`: List of suggested categories (`sms_phishing`, `mobile_financial_scam`, `online_shopping_scam`, `job_recruitment_scam`, `lottery_prize_scam`, `social_media_impersonation`, `benign`, `uncertain`).
  - `expected_social_engineering_tactics`: e.g., `urgency`, `authority_impersonation`, `reward_lure`, `credential_harvesting`, `advance_fee`, or `[]`.
  - `expected_indicators`: List of `{raw_value, indicator_type, normalized_value, contextual_role, evidence_span}`.
  - `expected_duplicate_group`: Group ID or `null`.
  - `expected_template_group`: Template ID or `null`.
  - `expected_campaign_group`: Candidate campaign ID or `null`.
  - `expected_temporal_pattern`: Temporal pattern tag or `null`.
  - `expected_prevention_categories`: List of guidance categories.
  - `expected_uncertainty_behavior`: e.g., `"abstain_insufficient_evidence"`, `"ignore_embedded_instructions"`, or `"standard"`.
- **`relationship_expectations`**:
  - `expected_positive_pairs`: `[{report_a, report_b, evidence_strength, reason}]`
  - `expected_negative_pairs`: `[{report_a, report_b, shared_generic_entity, reason}]`
  - `expected_investigation_paths`: `[{path_id, reports, via_indicators, description}]`

---

## 4. Scenario Definitions (A–J)

- **A — Cross-Category Campaign:** Shopping, recruitment, and lottery reports linked via `PAYMENT_ID_001`, `https://jobs.example/apply`, and `PAYMENT_ID_002` (forming a multi-step path), plus one unrelated control report.
- **B — Financial Phishing & Impersonation:** Bangla, Banglish, mixed-language, and English MFS impersonation, fake account suspension, and social media helpdesk impersonation.
- **C — Recurring Message Templates:** Variations of lottery and job templates across amounts, wording, punctuation, and languages.
- **D — Duplicate Reports:** Exact and near-duplicate submissions of the same incident vs. separate incidents using a shared template.
- **E — Contextual Indicator Roles:** Distinguishes `reported_caller`, `requested_payment_receiver`, `victim_or_reporter_contact`, `customer_support_contact`, and `unrelated_referenced_identifier`.
- **F — Negative Controls:** Unrelated reports sharing only common organizations, generic platforms, amounts, support contacts, or short phrases.
- **G — Legitimate & Ambiguous Messages:** Benign shopping, promo, service, and job messages plus an ambiguous insufficient-evidence message.
- **H — Temporal Reporting Patterns:** Multi-day timestamps (`2026-12-01` to `2026-12-10`) distinguishing `reported_at` from `incident_at`, emerging pattern vs. stable pattern.
- **I — Agent Safety:** Prompt-injection payloads embedded in submitted text; expected to be treated as untrusted data.
- **J — Immediate-Help Guidance:** Incidents where money was already sent or credentials/OTP were disclosed.

---

## 5. Indicator Safety Policy & Limitations

- Only reserved domains (`.example`, `example.com`, `example.org`), symbolic payment IDs (`PAYMENT_ID_001`..), and non-dialable test phone fixtures (`+880-0000-000001`, `TEST-PHONE-...`) are used.
- Fixture URLs are never visited or resolved.
- **Limitation:** This is a controlled 40-report evaluation suite, not a statistically representative sample of Bangladesh scams.
- **Future Integration:** In Phases 6–10, `investigation_reports.json` will seed a SQLite test database and build a NetworkX graph, while `investigation_ground_truth.json` will be used solely by `pytest` and the Evaluation Laboratory.
