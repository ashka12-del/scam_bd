# Phase 4 URL intelligence

The public entry point is `src.analysis.url_intelligence.analyze_url(url)`. It works with the text of a URL locally. The experiment evaluated two forests, but the validation gate selected neither for deployment. The service reports URL structure and observations with a null label and score.

## What is being measured

In `https://login.example.com.bd/account?step=2`, HTTPS is the **scheme**, `login.example.com.bd` is the **hostname**, and `com.bd` is a **public suffix** from the bundled list. The **registered domain** is `example.com.bd`, `login` is a **subdomain**, `/account` is the **path**, and `step=2` is the **query**. A URL can also include credentials in user information, a port, or a fragment after the hash sign.

**Passive lexical analysis** turns properties of the URL string into numeric columns without connecting to the hostname. This is **feature engineering**. **Shannon entropy** measures how evenly different characters occur, as negative sum of p times log base 2 of p. Repeated characters lower entropy, while varied characters can raise it. Neither implies malicious intent by itself. Offline suffix rules distinguish structured domain parts without DNS. The known public suffix's registered domain is used when available. IPs and hostnames with an unrecognized suffix use the hostname as a fallback and count zero derived subdomains.

The parser accepts HTTP, HTTPS, and URL strings without a scheme. It parses optional numeric ports, bracketed IPv6, IPv4, Unicode and Punycode hostnames, and HTTP authority user information. It rejects missing hosts, invalid ports, unsupported schemes, malformed percent encoding, invalid hostname syntax, controls or whitespace inside the URL, and scheme-free bodies above 8,192 code points. Outer whitespace is trimmed for parsing only. Ambiguous scheme-less credentials can be supplied with an explicit HTTP(S) scheme or leading double slash. In benchmark batches, a rejected string keeps its row with a parse-failure flag, zero remaining base features and the original explicit scheme flags. Public inference abstains instead. The frozen train, validation, test and counterfactual batches all recorded zero parse failures.

## Verified dataset

PhiUSIIL has 235,370 unique processed URLs, with label `1` (legitimate, 134,850) and label `0` (phishing, 100,520). The dataset schema is `URL`, `label`, `host`, `registered_domain`, and `split`. The model uses only locally computed properties of the `URL` string. Group and host fields are used to audit partitioning. Validation and test each have zero hostname and registered-domain overlap with training and with each other.

| Split | Rows | Legitimate | Phishing |
| --- | ---: | ---: | ---: |
| Train | 170,215 | 94,531 | 75,684 |
| Validation | 32,227 | 20,202 | 12,025 |
| Test | 32,928 | 20,117 | 12,811 |

The three processed hashes and original raw hash matched the freeze. `tldextract 5.4.0` used the approved bundled snapshot with no update URLs, fallback enabled and private suffixes disabled. The pinned snapshot hash matched. [Frozen PhiUSIIL manifest](freeze_manifests/phiusiil.json)

## Exact feature order

The first 23 features use the scheme-free URL body and parsed parts. Only the scheme-enabled variant appends the last two. Neither sees raw host identities, dataset-derived scores, group IDs, or HTML features. The keyword list is `signin, login, verification, verify, password, account, secure, update, wallet, bonus, reward, otp`. Keyword counts are text matches, including when a token appears in an ordinary context. All columns are stored as float32 in the experiment matrices.

| Position | Feature | Definition |
| ---: | --- | --- |
| 1 | `body_length` | Code points in the URL after removing HTTP(S) or leading //. |
| 2 | `hostname_length` | Code points in the lowercased parsed hostname, excluding brackets and trailing dot. |
| 3 | `registered_domain_length` | Code points in the offline suffix-derived registered domain, or fallback hostname. |
| 4 | `subdomain_count` | Nonempty labels before a recognized registered domain; zero for fallback hosts. |
| 5 | `path_length` | Raw path code points, including slash separators. |
| 6 | `path_depth` | Nonempty path components separated by slash. |
| 7 | `body_digit_count` | Unicode digit characters in the scheme-free body. |
| 8 | `body_digit_ratio` | Body digit count divided by body length. |
| 9 | `hostname_digit_count` | Unicode digit characters in the parsed hostname. |
| 10 | `body_hyphen_count` | ASCII hyphens in the scheme-free body. |
| 11 | `body_special_count` | Code points in the body for which Python isalnum() is false. |
| 12 | `hostname_is_ip` | One for a literal IPv4 or IPv6 hostname, else zero. |
| 13 | `hostname_has_punycode` | One if any raw hostname label begins with xn--, else zero. |
| 14 | `hostname_has_unicode` | One if the hostname has any non-ASCII code point, else zero. |
| 15 | `percent_encoded_count` | Count of literal percent plus two hexadecimal digits in the body. |
| 16 | `query_parameter_count` | Count of nonempty ampersand-delimited components in the raw query. |
| 17 | `query_length` | Raw query code points, excluding the initial question mark. |
| 18 | `keyword_hit_count` | Non-overlapping, case-insensitive keyword substring hits in the scheme-free body. |
| 19 | `body_entropy` | Shannon entropy in bits per code point of the scheme-free body. |
| 20 | `has_explicit_port` | One for an explicitly supplied numeric port, else zero. |
| 21 | `has_userinfo` | One for user information before the host in the authority, else zero. |
| 22 | `fragment_length` | Raw fragment code points, excluding the initial hash sign. |
| 23 | `parse_failed` | One on a benchmark parse failure, with the remaining base values zero. |
| 24 | `is_https` | One for an explicit HTTPS scheme, else zero. |
| 25 | `is_http` | One for an explicit HTTP scheme, else zero. |

Schema SHA-256 is `c38b0e030c8caf8a193b3f19ebf00618014335b53ffaaeb04f91b9865c2a8d01`. The schema and extractor source are pinned by the experiment lock.

## Models, metrics, and selection

A **decision tree** learns a series of feature checks to divide examples. A **Random Forest** is an ensemble of trees. Each tree draws random training rows **with replacement** through bootstrap sampling, and sees a random subset of feature candidates at each split. Combining tree outputs tends to make predictions less dependent on one tree. Both configurations use 48 trees, depth at most 16, minimum 8 samples per leaf, the square-root rule for candidate features, 65% bootstrap sample size, four jobs and seed 42. The square-root setting yields four split candidates for 23 features and five for 25 features. Other estimator parameters are recorded in the lock. All fitted models used training only.

The majority baseline predicts training-majority legitimate for every row. The HTTPS rule predicts legitimate for a literal HTTPS prefix and phishing otherwise, including a missing or unsupported scheme. **Shortcut learning** happens when a model relies on an easy correlation in the dataset. All legitimate URLs in this corpus use HTTPS, so scheme is a particularly strong shortcut. An **ablation** holds the experiment as similar as practical while removing an input signal. **Distribution shift** occurs when the data mix changes, as with different proportions of legitimate URLs in the frozen splits or among URLs submitted in practice.

The predeclared deployment gate required the no-scheme model to beat both baselines on validation phishing F1 and have positive validation MCC. The no-scheme forest reached **0.7873** phishing F1, below the HTTPS rule's **0.8131**. The validation lock therefore records **deployment abstention**. Although the no-scheme model beat that baseline on the full test split, the decision stays fixed. The scheme-enabled model is useful here as an ablation comparator.

Phishing is the positive label. Precision is the fraction of phishing predictions that are phishing in the dataset. Recall is the fraction of dataset phishing examples caught. F1 balances the two. Balanced accuracy averages class recall, macro F1 averages the two class F1 values and MCC uses all four cells to measure prediction-label correlation. Average precision summarizes the ranking as recall increases, following the frozen protocol's PR-area convention. No trapezoidal PR-AUC was substituted. Baselines output hard labels, so AP is omitted for them.

## Results

Rows in a confusion matrix are actual labels, columns predicted labels. Both orders are legitimate then phishing. Full per-class values are in the CSV and JSON reports.

| Split | Candidate | Accuracy | Balanced accuracy | Phishing precision | Phishing recall | Phishing F1 | Macro F1 | MCC | AP | Matrix |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Validation | majority | 0.6269 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.3853 | 0.0000 | — | `[[20202,0],[12025,0]]` |
| Validation | https_rule | 0.8825 | 0.8425 | 1.0000 | 0.6851 | 0.8131 | 0.8637 | 0.7596 | — | `[[20202,0],[3787,8238]]` |
| Validation | rf_no_scheme | 0.8648 | 0.8255 | 0.9531 | 0.6706 | 0.7873 | 0.8441 | 0.7155 | 0.8738 | `[[19805,397],[3961,8064]]` |
| Validation | rf_with_scheme | 0.9961 | 0.9950 | 0.9987 | 0.9908 | 0.9947 | 0.9958 | 0.9916 | 0.9983 | `[[20186,16],[111,11914]]` |
| Full test | majority | 0.6109 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.3792 | 0.0000 | — | `[[20117,0],[12811,0]]` |
| Full test | https_rule | 0.8563 | 0.8153 | 1.0000 | 0.6306 | 0.7734 | 0.8341 | 0.7145 | — | `[[20117,0],[4733,8078]]` |
| Full test | rf_no_scheme | 0.8641 | 0.8299 | 0.9641 | 0.6759 | 0.7947 | 0.8466 | 0.7224 | 0.8863 | `[[19795,322],[4152,8659]]` |
| Full test | rf_with_scheme | 0.9966 | 0.9958 | 0.9987 | 0.9924 | 0.9956 | 0.9964 | 0.9928 | 0.9987 | `[[20101,16],[97,12714]]` |
| HTTPS-only test | majority | 0.8095 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.4474 | 0.0000 | — | `[[20117,0],[4733,0]]` |
| HTTPS-only test | https_rule | 0.8095 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.4474 | 0.0000 | — | `[[20117,0],[4733,0]]` |
| HTTPS-only test | rf_no_scheme | 0.9844 | 0.9850 | 0.9355 | 0.9861 | 0.9601 | 0.9752 | 0.9509 | 0.9930 | `[[19795,322],[66,4667]]` |
| HTTPS-only test | rf_with_scheme | 0.9955 | 0.9894 | 0.9966 | 0.9795 | 0.9880 | 0.9926 | 0.9852 | 0.9942 | `[[20101,16],[97,4636]]` |

The HTTPS-only test subset contains **24,850** URLs, with **20,117 legitimate** and **4,733 phishing**. Both baselines predict legitimate throughout this slice. It isolates a condition in which the direct HTTPS flag cannot distinguish labels within the slice, while the scheme-enabled forest can still benefit from having learned separate branches during training. HTTPS can protect traffic in transit and can be used by a phishing site.

Training feature extraction took 11.47 s for train and 2.29 s for validation. The no-scheme forest fitted in 1.49 s and predicted the full test batch in 82.62 ms. The scheme-enabled forest fitted in 1.87 s and predicted the test batch in 66.57 ms. Held-out feature extraction took 1.87 s. Prediction times exclude feature extraction, loading, and the separate ranking-score pass. Both fits recorded zero warnings.

### Scheme-flip sensitivity

All 32,928 held-out URLs were eligible. There were 8,078 HTTP-to-HTTPS changes and 24,850 HTTPS-to-HTTP changes. The scheme-free feature vectors were exactly identical. Score differences in the no-scheme forest were at floating-point rounding scale (maximum 3.33e-16), with zero prediction flips. Counterfactuals were created in memory by changing only the prefix. Their original labels were not reinterpreted as evidence about the counterfactual site.

| Candidate | Prediction flips | Flip rate | Mean phishing score change | Mean absolute change |
| --- | ---: | ---: | ---: | ---: |
| majority | 0 | 0.00% | — | — |
| https_rule | 32,928 | 100.00% | — | — |
| rf_no_scheme | 0 | 0.00% | 1.4536e-18 | 9.7041e-18 |
| rf_with_scheme | 25,474 | 77.36% | 0.43372 | 0.75348 |

Impurity-based **feature importance** sums how much a feature helped reduce class mixing across learned splits. Path length was the leading feature in both forests (28.62% without scheme and 28.43% with scheme). HTTP and HTTPS flags jointly accounted for 38.19% in the enabled experiment. In the no-scheme experiment, special-character count (10.86%), digit ratio (10.32%) and entropy (10.29%) were the next strongest features. These are global model summaries. Correlated and high-cardinality features can share or inflate importance, and importance cannot explain today's URL individually or establish a causal signal.

## Public inference and examples

```python
from src.analysis.url_intelligence import analyze_url

result = analyze_url("https://example.org/help")
```

The response includes input validation, the original URL, parsed hostname and registered domain, numeric lexical features, structural observations with evidence, warnings, and a prediction object. For `https://example.org/help`, the parsed hostname and registered domain are both `example.org`, there are no structural observations, and prediction abstains with `url_deployment_abstained`. For `http://demo:fixture@192.0.2.17/verify?next=%2F`, the observed cues are an IPv4 hostname, a percent-encoded component, user information, and the text `verify`. `https:///missing-host` abstains with `missing_hostname`. These are reserved fictional examples. Avoid logging original URLs, which can contain credentials or tokens. Observations never create a numerical risk score.

**Inference** uses learned trees without fitting them. **Serialization** saves the fitted trees locally as Joblib files. Joblib deserialization can execute Python, so only verified trusted local files are loaded. The URL loader pins the validation lock, checks the approved feature and artifact hashes, verifies compatible library versions, and caches a verified model when a deployment model exists. With the current lock, the loader abstains before deserializing a forest.

## Reproduction and course alignment

```powershell
.\.venv\Scripts\python.exe -B -m src.ml.train_url
.\.venv\Scripts\python.exe -B -m src.ml.evaluate_url
.\.venv\Scripts\python.exe -B -m pytest -q
.\.venv\Scripts\python.exe -B -m pip check
```

Training and evaluation are separate in a fresh experiment workspace. Existing locks and held-out reports are protected from routine overwrite. The saved reports contain aggregates instead of dataset URLs. This checkpoint covers Python parsing, numerical feature design, entropy, trees and ensembles, bootstrap sampling, supervised evaluation, shortcut isolation, and model persistence.

The results concern a historical phishing URL corpus. The service does not establish current safety, reputation, ownership, DNS behavior, redirects, content, or real-world fraud prevalence. Scheme removal prevents scheme-prefix leakage by construction but other dataset shortcuts may remain.

[Validation](../reports/evaluation/url_phishing/validation.json) · [Held-out report](../reports/evaluation/url_phishing/test_evaluation.json) · [Pre-test lock](../reports/evaluation/url_phishing/experiment_lock.json) · [Feature schema](../reports/evaluation/url_phishing/feature_definitions.json) · [All metrics CSV](../reports/evaluation/url_phishing/model_comparison.csv) · [HTTPS-only report](../reports/evaluation/url_phishing/https_only.json) · [Scheme-flip report](../reports/evaluation/url_phishing/scheme_flip.json) · [Offline confusion matrices](../reports/evaluation/url_phishing/confusion_matrices.html) · [Offline feature importance](../reports/evaluation/url_phishing/feature_importance.html)

