# Dataset Provenance Documentation (`data/raw/PROVENANCE.md`)

> **Note:** This document distinguishes **source-documented facts** (from official repositories and papers) from **locally measured statistics** (observed from read-only inspection on December 28, 2026). No raw dataset files were modified, cleaned, or merged during acquisition.

---

## 1. Dataset A — UCI SMS Spam Collection

- **Dataset Name:** SMS Spam Collection (UCI Dataset ID: `228`)
- **Original Authors / Maintainers:** Tiago A. Almeida and José María Gómez Hidalgo
- **Official Source:** `https://archive.ics.uci.edu/dataset/228/sms`
- **Exact Download URL:** `https://archive.ics.uci.edu/static/public/228/sms+spam+collection.zip`
- **Research Publication / DOI:** Almeida, T. A., Gómez Hidalgo, J. M., & Yamakami, A. (2011). *Contributions to the Study of SMS Spam Filtering: New Collection and Results*. DOI: `10.24432/C5CC84`
- **License & Attribution:** Creative Commons Attribution 4.0 International (`CC BY 4.0`). Requires attribution to the original authors/UCI repository.
- **Acquisition Timestamp (UTC):** `2026-12-27T23:23:00.582640+00:00` (HTTP `200`)
- **Original File Names, Sizes, and SHA-256 Checksums:**
  - `sms+spam+collection.zip`: `203,415` bytes | SHA-256: `1587ea43e58e82b14ff1f5425c88e17f8496bfcdb67a583dbff9eefaf9963ce3`
  - `SMSSpamCollection` (extracted): `477,907` bytes | SHA-256: `7d039a24a6083ed9ef0f806ebad56bbb976e3aeb8de05669173bfdc4996c239d`
  - `readme` (extracted): `5,868` bytes | SHA-256: `8753cd2d3cab68f80c8257851b8c2037778c267f55accb6fd1b5a2e32d36a84e`
- **Original Label Definitions (Documented):** `ham` (legitimate SMS) and `spam` (unsolicited SMS).
- **Locally Measured Statistics:**
  - Encoding: valid `utf-8`, tab-separated (`\t`), no header row (`label`, `text`).
  - Total rows: `5,574` (`ham`: `4,827`, `spam`: `747`).
  - Missing values: `0`; empty messages: `0`.
  - Exact duplicate rows/texts: `403`; conflicting labels for identical text: `0`.
- **Data Origin (Documented):** Real public SMS messages compiled from Grumbletext (UK spam reports), NUS SMS Corpus (Singapore), Caroline Tagg's PhD thesis, and SMS Spam Corpus v.0.1 Big.
- **Intended Project Usage:** Baseline English SMS spam vs. ham classification (Phase 3), with explicit separation between spam detection and scam detection.
- **Known Limitations:** `spam` includes general marketing/promotions rather than exclusively financial scams; 403 exact duplicates must be handled before train/test splitting to prevent leakage; contains 410 phone-like, 108 URL-like, and 7 email-like patterns (must not be exposed unmasked).

---

## 2. Dataset B — Bengali SMS Smishing Dataset

- **Dataset Name:** Bengali SMS Smishing Dataset (`shariul-islam/bengali-sms-smishing-dataset`)
- **Original Authors / Maintainers:** Shariul Islam (*SmishDetect-LLM* research framework)
- **Official Source:** `https://huggingface.co/datasets/shariul-islam/bengali-sms-smishing-dataset`
- **Repository Revision (SHA):** `9d7c131cc63187c54dfd069d8070776c82f0be45`
- **Exact Download URLs:**
  - `https://huggingface.co/datasets/shariul-islam/bengali-sms-smishing-dataset/resolve/9d7c131cc63187c54dfd069d8070776c82f0be45/README.md`
  - `https://huggingface.co/datasets/shariul-islam/bengali-sms-smishing-dataset/resolve/9d7c131cc63187c54dfd069d8070776c82f0be45/data/train-00000-of-00001.parquet`
  - `https://huggingface.co/datasets/shariul-islam/bengali-sms-smishing-dataset/resolve/9d7c131cc63187c54dfd069d8070776c82f0be45/data/validation-00000-of-00001.parquet`
  - `https://huggingface.co/datasets/shariul-islam/bengali-sms-smishing-dataset/resolve/9d7c131cc63187c54dfd069d8070776c82f0be45/data/test-00000-of-00001.parquet`
- **Research Publication / DOI:** Associated with *SmishDetect-LLM* (DOI unverified in repository metadata).
- **License & Attribution:** MIT License.
- **Acquisition Timestamps (UTC):** `2026-12-27T23:23:01Z` to `2026-12-27T23:23:04Z` (all HTTP `200`).
- **Original File Names, Sizes, and SHA-256 Checksums:**
  - `README.md`: `3,030` bytes | SHA-256: `96ef40f0466dbd2a40f2e0ce7da8d4a2650257f4dee7d6f656c4d63952b47abc`
  - `train-00000-of-00001.parquet`: `403,979` bytes | SHA-256: `9fb92ea7e185297f4dd66442a7ed5f11ffc82d501c1ca2ea38385f430b9fe18e`
  - `validation-00000-of-00001.parquet`: `60,552` bytes | SHA-256: `a6a652087bbc328618cc39720a3ec66be53e106d9184dcf83791bc4da705a1fc`
  - `test-00000-of-00001.parquet`: `117,557` bytes | SHA-256: `2719d61aaf82b4b38e256e7e0d5ecee4a19588a7f522b863c713a435d0dffa31`
- **Original Label Definitions (Documented):** `smish` (fraudulent SMS to deceive recipients), `promo` (legitimate marketing/commercial SMS), `normal` (benign SMS).
- **Locally Measured Statistics:**
  - Columns: `label`, `text`, `source` (all `str`).
  - Split counts: `train` (`4,903`), `validation` (`701`), `test` (`1,401`); Total: `7,005`.
  - Overall labels: `smish` (`2,809`), `normal` (`2,488`), `promo` (`1,708`).
  - `source` variety tags: `Banglish` (`1,801`), `Bengali` (`1,790`), `English` (`1,735`), `CodeMix` (`1,679`).
  - Script evidence: `bengali_only` (`1,005`), `latin_only` (`3,567`), `code_mixed_scripts` (`2,433`), `neither` (`0`).
  - Missing values: `0`; empty messages: `0`; duplicates within splits: `0`; cross-split exact text overlaps: `0`; conflicting labels: `0`.
- **Data Origin:** Curated multilingual SMS dataset from the *SmishDetect-LLM* framework; exact underlying collection vs. synthetic/translated breakdown is **unverified** in the dataset card.
- **Intended Project Usage:** Multilingual (Bangla, Banglish, Code-Mixed, English) smishing/promo/normal classification and language-group evaluation (Phase 3).
- **Known Limitations & Unresolved Questions:** Exact provenance of individual messages (real vs. translated vs. synthetic) is not detailed in the HF `README.md`; no explicit scam-subcategory labels (e.g., bKash vs. job scam).

---

## 3. Dataset C — PhiUSIIL Phishing URL Dataset

- **Dataset Name:** PhiUSIIL Phishing URL (Website) (UCI Dataset ID: `967`)
- **Original Authors / Maintainers:** Arvind Prasad and Shalini Chandra
- **Official Source:** `https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset`
- **Exact Download URL:** `https://archive.ics.uci.edu/static/public/967/data.csv`
- **Research Publication / DOI:** Prasad, A., & Chandra, S. (2023). *PhiUSIIL: A diverse security profile empowered phishing URL detection framework based on similarity index and incremental learning*. *Computers & Security*, 103545. DOI: `10.1016/j.cose.2023.103545`
- **License & Attribution:** Creative Commons Attribution 4.0 International (`CC BY 4.0`).
- **Acquisition Timestamp (UTC):** `2026-12-27T23:23:24.150987+00:00` (HTTP `200`)
- **Original File Name, Size, and SHA-256 Checksum:**
  - `data.csv`: `56,854,345` bytes (~54.2 MB) | SHA-256: `a236549cd369cd80bd478ff8e1779cbf44c58d5c3f79f7a51a1adbed7d06d1c6`
- **Original Label Definitions (Verified Against Official UCI Counts):** `1` = legitimate URL (`134,850` rows), `0` = phishing URL (`100,945` rows).
- **Locally Measured Statistics:**
  - Shape: `235,795` rows × `56` columns (`FILENAME`, `URL`, 53 feature columns, `label`).
  - Missing `URL` or `label`: `0`.
  - Exact duplicate `URL` strings: `425`; conflicting labels: `0`.
  - Unique hosts: `220,077`; hosts appearing >1 time: `5,531` (max `1,197` rows for a single host).
- **Data Origin (Documented):** Real legitimate and phishing URLs and their corresponding webpages.
- **Intended Project Usage:** Passive URL phishing classification (Phase 4) using **only** locally computed lexical features derived from the raw `URL` column.
- **Known Limitations:** Includes webpage HTML/source-code features (`LineOfCode`, `URLTitleMatchScore`, `HasPasswordField`, etc.) and dataset-derived probability features (`TLDLegitimateProb`, `URLSimilarityIndex`) that **must be excluded** because ScamGraph BD never visits suspicious URLs. Repeated hosts require domain-grouped splitting to prevent data leakage.
