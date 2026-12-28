# Dataset Datasheets (`docs/DATASET_DATASHEETS.md`)

> This document provides standardized datasheets for each dataset used in ScamGraph BD. Unavailable details are marked **Unknown**.

---

## 1. UCI SMS Spam Collection (`english_sms`)

- **Source & Maintainers:** UCI Machine Learning Repository (ID: `228`) — Tiago A. Almeida & José María Gómez Hidalgo.
- **Exact Source URL:** `https://archive.ics.uci.edu/dataset/228/sms`
- **Licence:** Creative Commons Attribution 4.0 International (`CC BY 4.0`).
- **Collection Period:** Unknown (published 2011; compiled from earlier public corpora).
- **Original Labels & Definitions:** `ham` (legitimate SMS), `spam` (unsolicited SMS).
- **Language Coverage:** English.
- **Original & Processed Counts:** Raw `5,574` (`ham`: `4,827`, `spam`: `747`) → Processed `5,160` (`ham`: `4,518`, `spam`: `642`).
- **Duplicate Findings:** `403` raw exact duplicate texts; `414` exact duplicates after NFC + whitespace normalization (`0` conflicting labels). Removed from processed data.
- **Split Strategy:** Seven-fold `StratifiedGroupKFold` by `template_skeleton`, seed 42, with five folds for train and one each for validation and test. Sizes are 3,685 / 738 / 737 with zero exact or skeleton overlap between any two splits.
- **Known Biases & Provenance Limitations:** `spam` includes general commercial/ringtone messages rather than exclusively financial scams; UK/Singapore-centric SMS corpus from ~2011; `7.04:1` ham-to-spam class imbalance.
- **Intended Usage:** Baseline English SMS spam vs. ham classification (not comprehensive scam detection).
- **Privacy Considerations:** Contains phone-like (`349`), URL-like (`89`), and email-like (`7`) patterns in raw text; raw files are Git-ignored and masked in public reports.

---

## 2. Bengali SMS Smishing Dataset (`bengali_sms`)

- **Source & Maintainers:** Hugging Face (`shariul-islam/bengali-sms-smishing-dataset`, rev `9d7c131cc63187c54dfd069d8070776c82f0be45`) — Shariul Islam (*SmishDetect-LLM*).
- **Exact Source URL:** `https://huggingface.co/datasets/shariul-islam/bengali-sms-smishing-dataset`
- **Licence:** MIT License.
- **Collection Period:** Unknown (repository last modified `2026-06-11`).
- **Original Labels & Definitions:** `smish` (fraudulent SMS to deceive recipients), `promo` (legitimate marketing/commercial SMS), `normal` (benign SMS).
- **Language Coverage:** Author-tagged `Banglish` (`1,801` raw), `Bengali` (`1,790`), `English` (`1,735`), `CodeMix` (`1,679`). Script verification: `3,567` Latin-only, `2,433` code-mixed scripts, `1,005` Bengali-only.
- **Original & Processed Counts:** Raw `7,005` (`smish`: `2,809`, `normal`: `2,488`, `promo`: `1,708`) → Processed `6,996` after deterministic removal of `9` redundant normalized exact duplicates from `train`.
- **Duplicate Findings:** Zero raw exact duplicates. Normalization exposed 9 redundant records (6 within train, 3 shared by train and validation) and zero conflicting labels. The secondary protocol has zero normalized exact overlap, with 37 / 62 / 17 shared coarse skeletons in train–validation / train–test / validation–test.
- **Split Strategy:** Primary template-group split uses 7-fold `StratifiedGroupKFold` (seed 42) and 4,996 / 1,000 / 1,000 rows. Groups join equal masked skeletons and character 3–5-gram cosine matches at or above 0.85, with transitive links. The corrected secondary author split has 4,894 / 701 / 1,401 rows. Raw validation and test still match their processed counterparts on label, original text and source, in order.
- **Known Biases & Provenance Limitations:** Exact proportions of real vs. translated vs. synthetic messages are **Unknown**; `source` is an author tag, not independently verified language ground truth (must not be used as a predictive feature without approval).
- **Intended Usage:** Multilingual (Bengali, Banglish, Code-Mixed, English) smishing/promo/normal classification and language-group evaluation.
- **Privacy Considerations:** Contains phone/URL patterns; raw/processed files are Git-ignored and masked in public reports.

---

## 3. PhiUSIIL Phishing URL Dataset (`phiusiil`)

- **Source & Maintainers:** UCI Machine Learning Repository (ID: `967`) — Arvind Prasad & Shalini Chandra (2023).
- **Exact Source URL:** `https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset`
- **Licence:** Creative Commons Attribution 4.0 International (`CC BY 4.0`).
- **Collection Period:** Unknown (published 2023).
- **Original Labels & Definitions:** Verified against UCI documentation and Prasad & Chandra (2023): `1` = legitimate (`134,850` raw), `0` = phishing (`100,945` raw).
- **Language Coverage:** URL strings (not natural-language prose).
- **Original & Processed Counts:** Raw `235,795` → Processed `235,370` (`134,850` legitimate `1`, `100,520` phishing `0`).
- **Duplicate Findings:** `425` exact duplicate URLs removed (`0` conflicting labels).
- **Split Strategy:** `GroupShuffleSplit` by offline registered domain, seed 42, with a 70/15/15 group target. Actual rows are 170,215 / 32,227 / 32,928 (72.318% / 13.692% / 13.990%). Registered-domain and hostname overlap are zero for each split pair. Legitimate-label rates are 55.54%, 62.69% and 61.09%. Group selection is unstratified and the developer accepted these differences.
- **Known Biases & Provenance Limitations:**
  - **HTTPS Distribution Bias:** `100%` of legitimate (`1`) URLs use `https://`, compared to `48.63%` of phishing (`0`) URLs. Models must be evaluated without relying solely on `IsHTTPS`.
  - **Offline Registered Domains:** `tldextract 5.4.0` uses `suffix_list_urls=()`, snapshot fallback enabled and private suffixes disabled. The installed package ships `.tld_set_snapshot` (SHA-256 `b69315c085d53972724b8f2df111ffc329b0c84fe0a47d62c8c91655cc774a38`). It uses the parsed, lowercased hostname if there is no recognized registered domain, as for IPs, single labels and unknown suffixes. Inputs without a parsed host use `<missing_host>`. Malformed bracketed hosts can raise a parsing error. Unicode and Punycode representations may give different keys. An additional audit of this frozen dataset after IDNA conversion and trailing-dot removal found zero overlap. Related domains, similar paths and repeated campaigns can still cross splits.
  - **Excluded Features:** All 54 precomputed webpage/HTML and dataset-derived columns are excluded; only passive lexical features from raw `URL` strings will be used in Phase 4.
- **Completed Phase 4 Experiments:** Majority and HTTPS-rule baselines, Random Forest with and without scheme-related features, HTTPS-only subset evaluation and scheme-flip sensitivity. The no-scheme variant did not clear the validation deployment gate. See the [URL Intelligence report](URL_INTELLIGENCE.md).
- **Intended Usage:** Passive URL phishing classification using locally computed lexical features (never visiting URLs).
- **Privacy Considerations:** Contains live/historical phishing URLs; raw/processed files are Git-ignored and never visited or displayed as clickable links.

## Phase 2.1.2 duplicate and partition audit

A duplicate group is one key that occurs more than once. Redundant records count the additional rows beyond the first occurrence. A conflict means the same key carries more than one label. Each preprocessor raises on conflicting labels before selecting a duplicate to keep. English and URL preprocessing retain the first record for a nonconflicting key. Bengali removes train copies present in either held-out split, then keeps the first copy within each split. Validation and test had no within-split or mutual exact duplicates in this revision.

| Dataset and duplicate key | Duplicate groups | Redundant records | Conflicting groups |
| --- | ---: | ---: | ---: |
| English original text | 281 | 403 | 0 |
| English normalized text | 289 | 414 | 0 |
| Bengali original text | 0 | 0 | 0 |
| Bengali normalized text | 9 | 9 | 0 |
| PhiUSIIL trimmed URL | 425 | 425 | 0 |

| Protocol and label order | Raw | Train | Validation | Test |
| --- | --- | --- | --- | --- |
| English, ham / spam | 4,827 / 747 | 3,227 / 458 | 646 / 92 | 645 / 92 |
| Bengali primary, smish / normal / promo | 2,809 / 2,488 / 1,708 | 2,004 / 1,775 / 1,217 | 401 / 355 / 244 | 401 / 355 / 244 |
| Bengali secondary, same order | Same source | 1,963 / 1,739 / 1,192 | 282 / 248 / 171 | 561 / 498 / 342 |
| PhiUSIIL, legitimate / phishing | 134,850 / 100,945 | 94,531 / 75,684 | 20,202 / 12,025 | 20,117 / 12,811 |

Raw-to-processed key membership and the saved assignment hashes matched. The primary Bengali protocol has 6,501 groups. Group sizes 1, 2, 3, 4, 5, 6 and 8 occur 6,191, 212, 52, 20, 13, 12 and 1 times respectively. There are 805 rows in multi-record groups. Exact text, skeleton and detected group overlap are all zero across the primary splits.

In the secondary protocol, a record counts once if its group appears in any other split, irrespective of the number of matching rows. Detected groups shared across train–validation, train–test and validation–test number 59 / 104 / 25. The table groups the same records first by label and then by the author-provided language tag.

| Scope | Detected group overlap | Coarse skeleton overlap |
| --- | ---: | ---: |
| All | 447 / 6,996 | 272 / 6,996 |
| smish | 232 / 2,806 | 183 / 2,806 |
| normal | 130 / 2,485 | 43 / 2,485 |
| promo | 85 / 1,705 | 46 / 1,705 |
| Banglish | 52 / 1,799 | 32 / 1,799 |
| Bengali | 124 / 1,787 | 93 / 1,787 |
| CodeMix | 203 / 1,676 | 103 / 1,676 |
| English | 68 / 1,734 | 44 / 1,734 |

The prior workspace contains no record confirming a manual semantic review of representative borderline groups or the largest group. The audit verifies membership and the largest group size statistically. The threshold can miss rephrased and translated templates, and transitive chains can join records that score below 0.85 against each other. These are limits of the frozen split rule.
