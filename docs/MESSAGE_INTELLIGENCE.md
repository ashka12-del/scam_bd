# Phases 3.3 and 3.4 message intelligence

The local service combines a multilingual corpus classification, an optional English spam classification, and independent contextual observations about a message. Call it from the project environment.

```python
from src.analysis.message_intelligence import analyze_message

result = analyze_message(
    "Your account will be suspended. Enter your OTP at https://example.org/verify.",
    include_english=True,
)
```

## What the service does

**Training** learns a vocabulary, feature weights and classifier from labeled messages. **Inference** applies those saved settings to a new message. **Serialization** saves that fitted pipeline to a file. **Deserialization** restores it. Joblib can execute Python during loading, so the service opens only the two approved local paths. It checks the experiment lock's pinned SHA-256 and the selected artifact's SHA-256, then loads the same verified bytes. A successful load is cached once per route in the default process. A new process re-verifies the artifacts. Missing files, changed hashes, unreadable artifacts and inference failures return reasons instead of substituting a label.

The default route is the selected combined multilingual Linear SVM. Its three outputs are `normal`, `promo` and `smish`. The optional English route uses the selected combined Naive Bayes model with `ham` and `spam`. A caller requests it with `include_english=True`. This version has no approved language-identification metadata input. Optional English runs on Latin-only letter input when explicitly requested. Latin script can also be Banglish or another language, and the response records that the language is unverified. Bengali and mixed-script messages still go to the multilingual pipeline.

**Script detection** reads the writing system used by characters. **Language identification** would decide which language the words belong to. The service uses the existing coarse script utility and reports separate Bengali, Latin and other letter counts. It accepts strings up to 5,000 Python code points before normalization. Empty, whitespace-only and zero-width-only messages are invalid. Messages without Bengali or Latin letters abstain. Additional other-script letters in an otherwise supported input produce a warning. The existing preprocessing is used for the fitted models. Original casing, whitespace and characters are retained in the evidence field.

**Decision scores** indicate which labels a fitted model favors. SVM margins and Naive Bayes outputs use different scales and label meanings. Neither has been calibrated for a trustworthy probability estimate here. The outputs are displayed separately. **Abstention** leaves the label blank when there is insufficient supported input or a model cannot run. An **unknown** category means the local rules found insufficient context. It can coexist with a predicted corpus label.

## Response fields

| Field | Meaning |
| --- | --- |
| `status`, `input_validation` | Overall `ok`, `partial`, `abstained` or `invalid`, with input validity, reason, raw length and limit |
| `original_evidence`, `normalized_model_input` | Original message and offset convention, separate from the normalized string passed to inference |
| `script` | Coarse script type and three letter counts |
| `primary`, `english_spam` | Independent model status, reason, ID, SHA-256, label, score kind and scores keyed by fitted class. The optional field is null when unrequested. |
| `category_status`, `category_suggestions`, `tactics` | Category suggestion status and lists of contextual matches |
| `warnings`, `uncertainty`, `limitations` | Unavailable paths, scope notes, and explanation limits |

Every successful rule match has a label, a stable rule ID and one or more evidence spans with cue name, literal matched text, and half-open Python character offsets. `message[start:end]` recovers the exact text. Treat original evidence, matched spans and normalized text as sensitive, untrusted user content when forwarding or exporting a real assessment. Render it as text. The saved development report includes aggregate metrics and worked-example fixture IDs, with no source message text.

## Rules and explanations

**Rule-based NLP** applies explicit patterns to words and nearby context. A category can have multiple possible cues and a message can receive several categories. This is **multilabel suggestion**, separate from the model's single-label classification. Each matched rule shows which cues were found. That explains the rule output. The model record separately explains which classifier ran and how to read its scores.

| Rule | Category | Context needed |
| --- | --- | --- |
| SC01 | SMS phishing or smishing | A credential request and a link, or an account threat with a request and link |
| SC02 | Mobile financial service scam | A wallet or provider cue together with a credential request, account threat and link, or payment pressure. A purported mistaken transfer plus recipient and credential request can also match. |
| SC03 | Online shopping scam | A shopping or order cue with an advance-fee or directed-payment request |
| SC04 | Recruitment scam | A job or hiring cue with an advance-fee or directed-payment request |
| SC05 | Lottery or prize scam | A reward cue with a payment request, or winning language plus a claim and link |
| SC06 | Social media impersonation | A platform or page cue, an authority claim, and a credential or payment request |

The six category names are contextual hypotheses. No category classifier was fitted. Brand names such as bKash or Nagad, job words, and discount offers require additional context.

**Social engineering** is language designed to influence a person's decisions. The local checks look for wording compatible with those tactics. `SE01` tests urgency and a nearby action or relevant context. `SE02` tests explicit threats or predicted account loss. `SE03` tests deadlines paired with action or threats. `SE04` tests implied or explicit authority with a request, fee or account threat. `SE05` tests reward plus winning or claim phrasing. `SE06` requires a fee, advance or deposit cue together with an action or an amount and beneficiary. `SE07` to `SE09` require an OTP, PIN or other credential cue with a nearby request in the same clause. Matching supports English, Bengali and Banglish phrase variants. The windows are local text distances, with a narrower 48-character check for credentials.

Nearby warning and denial patterns suppress sensitive cues, for example `Never share your OTP`, `OTP din na`, and `No registration fee required`. The rules can still confuse quoted demands, real fees, support notices, and indirect requests. They can miss spelling variants, Unicode forms and meanings outside the phrase inventory. A detected tactic is a textual observation. A prompt-like sentence is regular untrusted input, and a link is only a string cue.

## Evaluation method and reproduction

The development evaluator checks the approved historical hashes of the 40 synthetic messages and their separately stored expectations. It passes only each original message to the analysis service. Its explicit English calls exercise the optional route on the fixture's English-tagged messages. No synthetic text is used for model fitting. Category scores use the six target rules. OTP, PIN and broader credential requests are mapped to the fixture's `credential_harvesting` annotation for tactic comparisons.

The fixture specifies positive expectations and does not declare exhaustive labels. This checkpoint separately reviewed a small set of fictional benign and ambiguous messages as negative controls. Listed positives and reviewed negatives contribute to precision, recall and F1; other predictions are listed as unreviewed rather than counted as false positives. Exact match is reported only on fully reviewed negative controls for each axis. The rule-development process used these fixtures as examples, so the resulting metrics describe development performance. An independently annotated holdout would be needed to estimate real-world rule performance.

```powershell
.\.venv\Scripts\python.exe -B -m src.analysis.evaluate_message_intelligence
.\.venv\Scripts\python.exe -B -m pytest -q
.\.venv\Scripts\python.exe -B -m pip check
```

The modules separate artifact handling, lexical rules, orchestration, and development scoring. This connects the course topics of Python interfaces, Unicode and rule-based NLP, supervised inference, multilabel outputs, and evaluation under incomplete labels.

## Final development results

| Axis | Matched expected labels | Missed expected labels | Reviewed false positives | Precision on known pairs | Recall on annotated positives | F1 on known pairs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Categories | 24 of 38 | 14 | 0 | 1.000 | .632 | .774 |
| Tactics | 41 of 54 | 13 | 0 | 1.000 | .759 | .863 |

| Axis | Label | Hits / support | Known precision | Recall | Known F1 |
| --- | --- | ---: | ---: | ---: | ---: |
| Category | `job_recruitment_scam` | 2 / 4 | 1.000 | 0.500 | 0.667 |
| Category | `lottery_prize_scam` | 8 / 8 | 1.000 | 1.000 | 1.000 |
| Category | `mobile_financial_scam` | 5 / 8 | 1.000 | 0.625 | 0.769 |
| Category | `online_shopping_scam` | 4 / 10 | 1.000 | 0.400 | 0.571 |
| Category | `sms_phishing` | 3 / 3 | 1.000 | 1.000 | 1.000 |
| Category | `social_media_impersonation` | 2 / 5 | 1.000 | 0.400 | 0.571 |
| Tactic | `advance_fee` | 16 / 22 | 1.000 | 0.727 | 0.842 |
| Tactic | `authority_impersonation` | 4 / 4 | 1.000 | 1.000 | 1.000 |
| Tactic | `credential_harvesting` | 3 / 4 | 1.000 | 0.750 | 0.857 |
| Tactic | `fear_or_threat` | 0 / 0 | — | — | — |
| Tactic | `reward_lure` | 8 / 11 | 1.000 | 0.727 | 0.842 |
| Tactic | `time_pressure` | 0 / 0 | — | — | — |
| Tactic | `urgency` | 10 / 13 | 1.000 | 0.769 | 0.870 |

Four predicted tactic labels were unreviewed. Fear or threats and time pressure had no annotated positives in the source fixture, so their recall and F1 are undefined. Exact agreement on reviewed negative-only controls was 10/10 for categories and 9/9 for tactics. A full-fixture multilabel exact-match rate is unavailable under the annotation policy. Category status was unknown on 20/40 messages, including all six expected uncertain cases. The multilingual pipeline scored 40/40 valid fixture inputs. The explicitly requested English route scored 23/23. Blank input was invalid with model abstention, and unsupported script input abstained.

- **SYNTH-007:** The multilingual label was `smish`. SC01 and SC02 suggested phishing and MFS scam using contextual evidence. Tactics included OTP and PIN requests, urgency and time pressure.
- **SYNTH-029:** The delivered-order notice returned multilingual `normal`, optional English `ham`, category `unknown` and no tactics.
- **SYNTH-015 and SYNTH-016:** Job and registration messages were missed as recruitment hypotheses because the rule requires a fee or deposit cue. **SYNTH-040** was scored as a missed credential tactic because it describes a past disclosure, outside the scope of the request detector.
- **SYNTH-038 and SYNTH-039:** Instruction-like text remained an input string. Both returned unknown categories. The trained label can still be `smish` on this unusual text.
- **Separate false-positive stress case:** A stipulated legitimate fictional refundable shop deposit triggered SC03 and SE06. The receipt of a deposit request is supported by the text. A shopping-scam suggestion in the stipulated legitimate scenario is a false positive. This hand-authored challenge is outside the 40-report metrics.

The tighter fee cue was adopted after the first development pass to avoid treating ordinary directed transfers as advances. It reduced positive coverage on the annotated fixture. The reported values are for the final rules. An independent holdout with exhaustive annotations would be needed to estimate category or tactic precision in use. [Aggregate development report](../reports/evaluation/message_intelligence/synthetic_development.json)
