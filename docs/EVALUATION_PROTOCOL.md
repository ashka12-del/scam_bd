# Phase 2.1.2 evaluation protocol

This freeze fixes the data and evaluation rules before classifier training. The version of each external dataset is identified by the SHA-256 of its local source files in [provenance](../data/raw/PROVENANCE.md). The Bengali source also has a pinned repository revision. The manifests in `data/processed/{english_sms,bengali_sms,phiusiil}/` record input hashes, data-file hashes and split counts. Keep these exact file assignments for all runs within a protocol. Partition seed is 42. Use seed 42 for stochastic estimators and any shuffled training-only folds, and record actual versions, parameters and fold assignments with results. Changes to dataset membership or split rules require a new protocol version.

| Task | Labels in original encoding | Train / validation / test |
| --- | --- | --- |
| English SMS | `ham` legitimate, `spam` unsolicited SMS | 3,685 / 738 / 737 |
| Bengali primary | `smish` fraudulent SMS, `promo` legitimate promotions, `normal` benign SMS | 4,996 / 1,000 / 1,000 |
| Bengali secondary | Same three Bengali labels | 4,894 / 701 / 1,401 |
| PhiUSIIL URL | `0` phishing, `1` legitimate | 170,215 / 32,227 / 32,928 |

## English SMS

Compare a training-majority baseline, fixed keyword rules, TF-IDF with Multinomial Naive Bayes and TF-IDF with Logistic Regression. Linear SVM and MLP are optional. Freeze the keyword list, matching rules and default label before running evaluation. Report spam precision, recall, F1, accuracy, macro F1 and a labeled confusion matrix. Select by validation macro F1 and predeclare tie-breaking. The group split keeps normalized exact matches and equal coarse skeletons together.

## Bengali multilingual SMS

Use the template-group-disjoint split as the primary protocol. Report the corrected author-supplied split as a separate secondary comparison. These two splits share a corpus and rearrange rows, so they are separate experimental runs, never independent replications. Keep their tuning, trained artifacts, scores and test results separate. Do not use observations from either test split to guide changes to either run.

Compare training-majority and fixed keyword baselines against TF-IDF with Logistic Regression and Linear SVM. Naive Bayes and MLP are optional. Predeclare the keyword rules, priority among overlapping matches and default label. Use validation macro F1 for model selection. Report macro F1, class-wise precision, recall, F1 and support, accuracy, labeled confusion matrices, and these metrics by author-provided language tag when sample sizes permit. Report counts and flag sparse classes within each language. Use `source` and script metadata for slicing results only.

The split audit used equal masked skeletons and connected components of character 3–5-gram cosine matches at or above 0.85. The unsupervised TF-IDF used to construct those groups is part of partition design only. Its vocabulary, weights and group IDs are excluded from predictive features. Similar meanings, paraphrases, translations and variants below the threshold can still cross splits. See the [dataset datasheets](DATASET_DATASHEETS.md) for measured overlap.

## URL classification

Compare a training-majority baseline, a rule that predicts legitimate for HTTPS and phishing otherwise, Random Forest with scheme-related features, and Random Forest without them. The no-scheme model is the primary deployment candidate, subject to validation performance. Use phishing F1 on validation to select parameters separately for each candidate. For the no-scheme variant, exclude explicit scheme fields and accidental proxies caused solely by the scheme prefix, such as full-string length computed before stripping it. Keep feature lists fixed. Use locally computed lexical features only. Exclude dataset-provided HTML, aggregate probabilities, labels and split/group metadata from features.

Report phishing precision, recall, F1, balanced accuracy, MCC, confusion matrices and PR-AUC, using average precision as the stated PR summary convention. Map original label `0` to the positive phishing event and use the corresponding model score for ranking. Report the same metrics and support on the HTTPS-only held-out subset where defined. For counterfactual sensitivity, flip only the HTTP/HTTPS scheme of eligible test strings in memory, keep the remaining characters and labels fixed, and report eligible coverage, prediction flip rate and change in phishing score per model. These paired edits assess shortcut sensitivity. They do not establish that a changed URL exists or has the same behavior. Perform all URL analysis passively.

## Safeguards

- Freeze feature definitions, rule baselines, metrics, search ranges, selection criteria and tie-breakers before looking at held-out outcomes. Fit classification vectorizers and any learned preprocessing inside the training pipeline, including separately inside each training-only fold. Apply the fitted transformations to validation and test.
- Select models, thresholds and abstention on validation. Evaluate the locked comparison on held-out test at the end and report every predeclared result, exclusions, failures and undefined metrics. Do not retune from test results or present selective runs as final. Preserve run configurations and separate exploratory diagnostics from final estimates.
- Report scores as scores. Support uncertainty and abstention, with coverage and error rates on accepted predictions. Any calibrated probability requires a separate validation strategy, measured calibration and an explicit target. Do not combine scores into an unsupported scam probability.
- Spam means unsolicited SMS, smishing means fraudulent SMS, and phishing here is the URL dataset’s label. Scam categories and social engineering tactics are a separate task. Evaluate category rules independently on annotated examples, including uncertain and benign controls, and report per-category errors and abstentions.
- UCI English is an older, geographically limited spam corpus. The Bengali corpus has unknown real, translated and synthetic proportions and author language tags. PhiUSIIL has a strong HTTPS shortcut, a fixed public-suffix snapshot and unequal label proportions across splits. Report limitations before making deployment claims.
- Phase 2.2 fixtures are separate controlled software evaluations for indicators, relationships, uncertainty and agent behavior. Keep their ground truth out of application and classifier inputs. Never report synthetic results as real-world model performance or Bangladesh scam prevalence.
