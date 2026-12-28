# Phase 5 context-aware indicator extraction

`src.extraction.extract_indicators()` accepts a message, submitted URL and incident description, each retained as a separate source field. It identifies useful text fragments for later investigation. An **indicator** is a structured piece of evidence such as a phone or link. Finding one does not tell us who controls it or whether it belongs to a criminal operation.

**Regular expressions** describe character patterns. For example, a mobile pattern can look for a Bangladesh prefix followed by the expected number of digits. Extracting named entities or indicators turns raw text into fields a search or graph algorithm can use. **Normalization** makes equivalent spellings share a lookup key. **Context-aware roles** describe what a nearby phrase says the identifier was used for. A contact mentioned by a reporter and a contact given as a payment destination can have the same numeric shape but different investigative meaning.

## Public interface and evidence

```python
from src.extraction import extract_indicators

result = extract_indicators(
    "Send 500 BDT to PAYMENT_ID_001. Customer support at TEST-SUPPORT-001.",
    source_platform="SMS",
    synthetic_mode=True,
)
```

The three evidence fields are optional strings, each limited to 10,000 Unicode code points at this layer. The fictional identifier mode is off by default. The result records `canonical_count`, `occurrence_count`, and canonical `indicators`, grouped by type, normalized value and scope. Each normalized group has its own `occurrences` array.

An occurrence records its raw and normalized values, type, optional provider/platform/currency, contextual role, source field, start and end offsets, nearby supporting evidence and offsets, extraction method, rule ID, and warnings. The offsets are zero-based Python character indices into the original source string, with the end excluded. In particular, `source[start:end] == raw_value`. A same-length Bengali-to-ASCII digit translation finds numbers without moving offsets. Normalization of a lookup value or role window happens separately. Repeated mentions, including repeats across separate source fields, are kept as separate evidence occurrences.

## Normalization rules

| Indicator | Canonical treatment | Boundary |
| --- | --- | --- |
| Bangladesh mobile phone | Local `01…`, `+880`, `880` and `00880` variants use the same `+8801…` key. Bengali digits and common spaces, periods and hyphens are accepted. | Checks the `013–019` mobile shape and length, rather than allocation, ownership or dialability. |
| Payment ID | A mobile number in locally supported payment-receiver context becomes a payment identifier. Explicit nearby bKash, Nagad, Rocket or Upay cues provide optional provider scope. | A provider name near a bare phone mention does not turn it into a payment account. |
| Transaction and reference ID | An explicit transaction label introduces an alphanumeric token. Bengali digits are translated and token case is kept. Symbolic reference IDs are fixture-only. | Arbitrary numbers and unlabelled tokens are insufficient. |
| Email | Keep the local part as supplied. Lowercase and IDNA-encode the domain. | A conservative subset of email syntax; no deliverability check. |
| Full URL | Passive parser, lowercase IDNA hostname, retain scheme, explicit port spelling, userinfo, path, query, fragment, and meaningful delimiter differences. | Full URL and domain identities are distinct. The original URL is preserved. |
| Hostname and registered domain | Hostname gets a lowercase IDNA key, with IP literals canonicalized. A recognized public suffix allows a separate registered-domain key. | A hostname with an unknown suffix does not produce a guessed registered domain. |
| Handle | Normalize an `@` username within an explicit platform or a recognized source platform. | Scope separates Facebook, Instagram, Telegram, X and TikTok. Unresolved scope is local to the report when stored. |
| Amount | Normalize supported Bengali or Latin digits and grouped decimal text using Decimal. Keep currency. BDT, Tk, ৳ and টাকা share BDT. | An unqualified dollar symbol stays `$`. A shared amount is weak context. |

For a full URL, `comparison_key` may remove only `utm_source`, `utm_medium`, `utm_campaign`, `utm_term`, `utm_content`, `fbclid` and `gclid`. It is a secondary key. Exact search and canonical grouping use the stricter full normalized URL, with original query order and values. The parser performs no network calls.

Fictional identifiers such as `PAYMENT_ID_001`, `TEST-PHONE-001`, `TEST-SUPPORT-001`, `TEST-VICTIM-001` and test references are recognized only with `synthetic_mode=True`. Their literal values remain visible as fixtures. Roles always come from context, including in this mode.

## Contextual role rules

The bounded local clause window checks reporter and victim cues, customer support cues, caller wording, nearby payment directions, and incidental references. These take precedence over attributing a role based on identifier shape. Email can have support, reporter or reported sender roles. URLs can be incidental or linked to a reported action. Handles may suggest an impersonated support or seller account based on local language. Amount rules distinguish claimed and reported completed transfers, registration fees, deposits, advance fees, promised rewards, and requested or mentioned amounts. Implicit references and contexts outside the cue set can stay `unknown`.

Rule IDs and the original supporting span explain why each role fired. Negation support is local and limited. Context can still be ambiguous in long, multilingual or quoted messages. A reported caller or suspicious link role is an allegation cue and cannot establish ownership or guilt.

## Synthetic development evaluation

The evaluator verifies approved fixture hashes and runs extraction with only the three source fields and platform. It compares observed results with ground truth afterward, without feeding labels or scenario IDs into the extractor. It separately measures raw entity keys, normalized keys, roles and literal offset round-trips. The evaluator reviews negative contact controls and the annotated original-message occurrences for victim and support roles; extra mentions in descriptions remain unreviewed. Unannotated predictions elsewhere, including derived hostnames and domains, are counted separately. The measures are development figures and have no independent holdout.

The expected demo route is read solely for verification. Each annotated shared value must be found in the original evidence and via an exact historical query to the demo database. No path is built by the extraction service. [Saved aggregate evaluation](../reports/evaluation/indicator_extraction/synthetic_development.json)

### Observed results

| Check | Matched positives | Misses | Reviewed false positives | Unreviewed predictions | Known-pair precision | Annotated recall | Known-pair F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw entity key | 65/65 | 0 | 0 | 22 | 1.000 | 1.000 | 1.000 |
| Normalized key | 65/65 | 0 | 0 | 42 | 1.000 | 1.000 | 1.000 |
| Contextual role | 63/65 | 2 | 0 | 48 | 1.000 | .969 | .984 |

All 152 original spans and their context bounds round-tripped. Of 65 literal annotated anchor phrases, 64 overlapped a matching extracted occurrence. There were 65 unknown-role occurrences, including structural hosts and domains. The relational keys are fixture development outputs. Unknown roles remain distinct from suspicious-role matches.

| Annotated type | Matched / expected | Known-pair precision | Recall | Known-pair F1 |
| --- | ---: | ---: | ---: | ---: |
| Payment ID | 21/21 | 1.000 | 1.000 | 1.000 |
| Full URL | 18/18 | 1.000 | 1.000 | 1.000 |
| Amount | 9/9 | — | 1.000 | — |
| Phone | 7/7 | 1.000 | 1.000 | 1.000 |
| Email | 6/6 | 1.000 | 1.000 | 1.000 |
| Social handle | 3/3 | 1.000 | 1.000 | 1.000 |
| Fictional reference | 1/1 | 1.000 | 1.000 | 1.000 |

The fixtures supply no positive standalone hostname, registered-domain, or transaction-ID annotations. Amount lacks a reviewed negative slice, so its precision and F1 are undefined under this review policy. Derived domain rows and additional unannotated amounts are included in the unreviewed normalized counts. Seven reviewed contact-control reports contained zero spurious contacts of the reviewed types. All six reviewed support and reporter occurrences retained their roles. Per-role results are in the aggregate JSON.

The two missed roles were the separately supplied URL for SYNTH-024 and the payment destination mentioned after a completed transfer in SYNTH-040. Both identifiers were extracted. The former retains an unknown full-URL role because the message names only the domain. The latter retains unknown for the identifier because the message reports past action. Its amount was recognized as a reported completed transfer. A development-pass fix distinguished a nearby refund request from a preceding completed-transfer claim. The role review was also scoped to the annotated original-message occurrences so that additional description mentions stayed unreviewed.

### Observed results

| Check | Matched positives | Misses | Reviewed false positives | Unreviewed predictions | Known-pair precision | Annotated recall | Known-pair F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw entity key | 65/65 | 0 | 0 | 22 | 1.000 | 1.000 | 1.000 |
| Normalized key | 65/65 | 0 | 0 | 42 | 1.000 | 1.000 | 1.000 |
| Contextual role | 63/65 | 2 | 0 | 48 | 1.000 | .969 | .984 |

All 152 original spans and their context bounds round-tripped. Of 65 literal annotated anchor phrases, 64 overlapped a matching extracted occurrence. There were 65 unknown-role occurrences, including structural hosts and domains. The relational keys are fixture development outputs. Unknown roles remain distinct from suspicious-role matches.

| Annotated type | Matched / expected | Known-pair precision | Recall | Known-pair F1 |
| --- | ---: | ---: | ---: | ---: |
| Payment ID | 21/21 | 1.000 | 1.000 | 1.000 |
| Full URL | 18/18 | 1.000 | 1.000 | 1.000 |
| Amount | 9/9 | — | 1.000 | — |
| Phone | 7/7 | 1.000 | 1.000 | 1.000 |
| Email | 6/6 | 1.000 | 1.000 | 1.000 |
| Social handle | 3/3 | 1.000 | 1.000 | 1.000 |
| Fictional reference | 1/1 | 1.000 | 1.000 | 1.000 |

The fixtures supply no positive standalone hostname, registered-domain, or transaction-ID annotations. Amount lacks a reviewed negative slice, so its precision and F1 are undefined under this review policy. Derived domain rows and additional unannotated amounts are included in the unreviewed normalized counts. Seven reviewed contact-control reports contained zero spurious contacts of the reviewed types. All six reviewed support and reporter occurrences retained their roles. Per-role results are in the aggregate JSON.

The two missed roles were the separately supplied URL for SYNTH-024 and the payment destination mentioned after a completed transfer in SYNTH-040. Both identifiers were extracted. The former retains an unknown full-URL role because the message names only the domain. The latter retains unknown for the identifier because the message reports past action. Its amount was recognized as a reported completed transfer. A development-pass fix distinguished a nearby refund request from a preceding completed-transfer claim. The role review was also scoped to the annotated original-message occurrences so that additional description mentions stayed unreviewed.
