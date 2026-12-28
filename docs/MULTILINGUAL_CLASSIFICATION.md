# Phase 3.2 multilingual SMS classification

This experiment predicts three dataset labels. The source defines `smish` as fraudulent SMS designed to deceive, `promo` as marketing or commercial SMS, and `normal` as regular SMS. These labels support a corpus benchmark. They provide no independent assurance about any particular sender or the safety of a message.

## Machine learning and NLP concepts

**Binary classification** chooses between two labels, as with English ham and spam. **Multiclass classification** chooses one of three or more labels. This model sees one text input and produces a single label. The primary and secondary protocols each fit their own vocabulary, IDF weights and classifiers. They partition the same source corpus and should be read as two views of it.

- **Multiclass Logistic Regression** learns feature weights for each class and uses a softmax to turn class scores into outputs that sum to one. This experiment uses L2 regularization via `alpha=1.0` and a 300-iteration cap. Probability outputs require calibration evidence before being interpreted as confidence.
- **One-versus-rest** trains a separator for each label against all the other labels. **Linear SVM** does this with margins, then uses the highest class decision score for prediction. It uses `C=1.0`. A margin is a ranking score.
- **Multinomial Naive Bayes** estimates the importance of nonnegative feature values for each class from training data. Its independence assumption keeps it fast. Smoothing `alpha=1.0` softens extreme estimates for rare features.
- **Multiclass MLP** uses a small hidden layer to learn feature interactions and a three-class output. The experiment uses 24 hidden units, a 20-iteration cap, and sparse word input. The model weights themselves are dense.

**Unicode normalization** makes canonically equivalent spellings use the same character representation. For example, a Bengali letter and its combining mark can have an equivalent composed representation. The shared normalizer applies NFC, lowercases Latin letters, and normalizes whitespace. The multilingual word tokenizer keeps adjacent Unicode letters, digits and combining marks together, preserves punctuation as separate tokens, and handles Bengali, Latin and code-mixed text. Banglish can have multiple Latin spellings for the same Bengali word. Character n-grams help compare fragments across spelling variants and work across scripts.

Both branches reuse sparse TF-IDF. Word unigrams and bigrams have an 8,000 feature cap. Character 3–5-grams have a 12,000 cap. Each branch uses a minimum training document frequency of two, sublinear term frequency, and L2 row normalization. The combined model concatenates the two branches. The classifier receives only the normalized message string. Author language, script, template group, original split and current split are evaluation or partition metadata. English keeps its existing tokenizer.

**Template leakage** happens when a nearly identical message pattern occurs in both training and evaluation and makes a memorizing model appear stronger. The primary protocol holds detected groups together using the previously frozen split. Better performance on previously unseen templates is evidence of **generalization** under that grouping rule. It gives limited evidence about later scam tactics, translated variants, or a new collection source.

## Baselines and evaluation

- **Majority.** Predict the most common training label in that protocol. Exact ties use normal, promo, then smish order.
- **Keywords.** Match whole contiguous tokens after normalization. Smishing matches take priority over promotion matches. Default is `normal`. The fixed rules include `send otp`, `ওটিপি দিন`, `account bondho`, `discount`, `ছাড়`, and `offer`. The full list is in the lock. Benign security notices may contain the same words, and spelling variations or unfamiliar tactics can evade the rules.

Per-class **precision** answers how often a prediction of that label is correct. **Recall** answers how many examples of that label were found. **F1** combines the two. Macro F1 averages the three class F1 values equally, weighted F1 weights them by the class sample counts, and micro F1 pools the individual decisions. In this single-label task, micro F1 equals accuracy. Balanced accuracy averages the recall of represented classes. Multiclass MCC uses the full confusion matrix and measures agreement after accounting for the class marginals.

Smishing average precision treats `smish` as positive and both other labels as negative. It uses continuous scores and is undefined for hard-label baselines or subgroups without both outcomes. Per-language metrics use the observed author-provided `source` tags. Script counts are a separate field. Group macro metrics use the fixed three-label order with zero for undefined class precision or recall. Groups with fewer than 30 messages or a class with fewer than 10 examples are flagged for caution.

## Observed results

Both protocols contain the same 6,996 unique normalized messages and matching labels and author metadata. The corpus has 2,806 smish, 2,485 normal and 1,705 promo rows. The Parquet schema is `label`, `text`, `text_normalized`, `source`, `script_type`, `original_split` and `split`, plus `template_group_id` in the primary protocol. The approved file hashes all match.

| Protocol | Train / validation / test | Train labels, smish / normal / promo | Train language counts, Bengali / Banglish / English / CodeMix |
| --- | --- | --- | --- |
| Primary | 4,996 / 1,000 / 1,000 | 2,004 / 1,775 / 1,217 | 1,267 / 1,287 / 1,250 / 1,192 |
| Secondary | 4,894 / 701 / 1,401 | 1,963 / 1,739 / 1,192 | 1,250 / 1,259 / 1,213 / 1,172 |

Both protocols had zero normalized exact-text overlap. In the primary protocol, skeleton and detected template group overlaps were zero. The secondary had 37 train–validation, 62 train–test, and 17 validation–test overlapping skeletons. Different training sizes, language mixtures and held-out examples can affect performance alongside this template overlap.

| Protocol | Candidate | Validation macro F1 | Test macro F1 | Test accuracy | Test smish F1 | Fit s | Test batch ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| primary | majority | 0.1908 | 0.1908 | 0.4010 | 0.5724 | 0.007 | 0.0 |
| primary | keywords | 0.4108 | 0.4201 | 0.4860 | 0.0198 | 0.000 | 29.6 |
| primary | nb_word | 0.9713 | 0.9730 | 0.9730 | 0.9729 | 0.366 | 43.4 |
| primary | nb_char | 0.9407 | 0.9521 | 0.9520 | 0.9519 | 1.474 | 122.0 |
| primary | nb_combined | 0.9556 | 0.9672 | 0.9680 | 0.9699 | 1.797 | 170.7 |
| primary | lr_word | 0.9750 | 0.9800 | 0.9810 | 0.9825 | 0.450 | 44.2 |
| primary | lr_char | 0.9681 | 0.9761 | 0.9780 | 0.9801 | 1.973 | 123.2 |
| primary | lr_combined | 0.9823 | 0.9861 | 0.9870 | 0.9888 | 2.100 | 241.3 |
| primary | svm_combined | 0.9937 | 0.9948 | 0.9950 | 0.9963 | 2.017 | 174.6 |
| primary | mlp_word | 0.9897 | 0.9890 | 0.9890 | 0.9900 | 4.733 | 42.8 |
| secondary | majority | 0.1913 | 0.1906 | 0.4004 | 0.5719 | 0.008 | 0.0 |
| secondary | keywords | 0.4260 | 0.4198 | 0.4854 | 0.0106 | 0.000 | 36.5 |
| secondary | svm_combined | 0.9935 | 0.9954 | 0.9957 | 0.9956 | 2.034 | 277.7 |
| secondary | lr_combined | 0.9774 | 0.9878 | 0.9886 | 0.9894 | 2.268 | 247.0 |
| secondary | nb_combined | 0.9576 | 0.9634 | 0.9636 | 0.9651 | 1.756 | 249.3 |

The locked selection was **combined Linear SVM**, which led primary validation by about 0.0040 macro F1 over the MLP. Word, character and combined models used all 8,000, 12,000 and 20,000 available feature columns respectively. The MLP reached the 20-iteration limit with a convergence warning. Other fits recorded no warnings. Primary and secondary fits used independent pipelines and artifact files. Linear SVM test macro F1 was 0.9948 and 0.9954, respectively. Combined logistic regression changed from 0.9861 to 0.9878 and combined Naive Bayes from 0.9672 to 0.9634. Differences were small and direction varied. They cannot be attributed solely to template overlap.

### Locked SVM errors and class results

Rows are actual labels, columns are predicted labels, both in normal, promo, smish order.

| Protocol | Validation matrix | Test matrix |
| --- | --- | --- |
| Primary | `[[354,0,1],[2,240,2],[1,0,400]]` | `[[354,0,1],[2,241,1],[1,0,400]]` |
| Secondary | `[[248,0,0],[2,167,2],[0,0,282]]` | `[[497,0,1],[1,337,4],[0,0,561]]` |

| Test label | Primary precision / recall / F1 / support | Secondary precision / recall / F1 / support |
| --- | --- | --- |
| normal | 0.9916 / 0.9972 / 0.9944 / 355 | 0.9980 / 0.9980 / 0.9980 / 498 |
| promo | 1.0000 / 0.9877 / 0.9938 / 244 | 1.0000 / 0.9854 / 0.9926 / 342 |
| smish | 0.9950 / 0.9975 / 0.9963 / 401 | 0.9912 / 1.0000 / 0.9956 / 561 |

On primary test, two non-smishing messages were flagged (one normal and one promo), and one smish was predicted normal. Two promos were predicted normal, and no normal messages were predicted promo. On secondary test, one normal and four promos were flagged as smish. All 561 smish were detected, and one promo was predicted normal. The keyword baseline found only four of 401 smish on primary test and three of 561 on secondary test, showing how poorly these fixed phrases cover the measured class. The majority baseline simply predicts smish for every message.

### Author-language results

Cell values give sample count / macro F1 for the locked SVM configuration. These tags describe the author's assigned variant. For example, primary test contains 265 Bengali-tagged records and 147 Bengali-only script records. They measure different things. All four SVM validation and test groups exceeded the predefined count thresholds, but a score of 1.0000 on one group is still an observation from a limited sample.

| Author tag | Primary validation | Primary test | Secondary validation | Secondary test |
| --- | ---: | ---: | ---: | ---: |
| Bengali | undefined / 0.9920 | undefined / 1.0000 | undefined / 0.9936 | undefined / 0.9969 |
| Banglish | undefined / 0.9918 | undefined / 0.9922 | undefined / 0.9874 | undefined / 0.9945 |
| English | undefined / 0.9921 | undefined / 0.9913 | undefined / 0.9937 | undefined / 0.9969 |
| CodeMix | undefined / 1.0000 | undefined / 0.9950 | undefined / 1.0000 | undefined / 0.9931 |

The primary scores support generalization to held-out detected template groups in this dataset. Collection, translation and synthetic contributions to the corpus are unknown in proportion. Phrasing, labels and collection artifacts may make this benchmark easier than independent submissions. These results cannot establish fraud rates, production accuracy or calibrated probabilities. No statistical significance is claimed.

[Validation JSON](../reports/evaluation/bengali_sms/validation.json) · [Held-out test JSON](../reports/evaluation/bengali_sms/test_evaluation.json) · [Full model metrics CSV](../reports/evaluation/bengali_sms/model_comparison.csv) · [Language metrics CSV](../reports/evaluation/bengali_sms/language_group_metrics.csv) · [Matched protocol CSV](../reports/evaluation/bengali_sms/matched_protocols.csv) · [Pre-test experiment lock](../reports/evaluation/bengali_sms/experiment_lock.json) · [Offline comparison chart](../reports/evaluation/bengali_sms/model_comparison.html) · [Offline confusion matrices](../reports/evaluation/bengali_sms/confusion_matrices.html)

## Workflow and artifacts

1. Verify the raw and processed files against the approved Bengali manifests. Fit the fixed comparison on each protocol's training data with seed 42 for stochastic models and one numerical thread. Use primary validation macro F1 for selection, with declaration order for exact ties.
2. Save each fitted Pipeline with Joblib. In the secondary protocol fit the selected primary configuration, combined Logistic Regression, combined Linear SVM, and combined Naive Bayes, using each distinct learned configuration once. Record the hashes and results before reading test rows for scoring.
3. In a separate runner, verify the lock, artifact bytes and fitted configuration. Call each pipeline's prediction methods on its own test partition. The feature step applies its saved vocabulary and IDF weights. Measure batch prediction time with text transformation included and artifact loading and ranking-score passes excluded.

Run from the repository root with the pinned environment and approved datasets.

```powershell
.\.venv\Scripts\python.exe -B -m src.ml.train_bengali
.\.venv\Scripts\python.exe -B -m src.ml.evaluate_bengali
.\.venv\Scripts\python.exe -B -m pytest -v
.\.venv\Scripts\python.exe -B -m pip check
```

The first two commands are for a fresh experiment workspace with the same approved data. The runners protect an existing lock and final report from accidental overwrite. Joblib loads executable Python objects. Use only trusted local artifacts and keep their potentially source-derived vocabularies out of shared reports.

This checkpoint connects Python and pandas for data preparation, Unicode and tokenization for NLP, sparse numerical features for machine learning, linear classifiers and a neural network for supervised prediction, and held-out classification metrics for model evaluation.
