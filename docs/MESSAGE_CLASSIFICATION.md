# English SMS classification

For the separate three-class benchmark, see [Phase 3.2 multilingual SMS classification](MULTILINGUAL_CLASSIFICATION.md).

Phase 3.1 compares models on the frozen UCI SMS Spam Collection validation split. The CSV columns are `label`, `text`, `text_normalized`, and `split`. The pipeline uses normalized message text as its input. It predicts `ham` (legitimate SMS) or `spam` (unsolicited SMS). The corpus includes ordinary promotional spam and provides limited evidence about modern Bangladesh scams.

## How the experiment works

**Supervised learning** learns from examples with answers already attached. In this **binary classification** task there are two possible answers, called labels. Features are the numeric clues computed from each message. Training fits those clues and the model on 3,685 rows. Validation uses 738 separate rows to compare the candidates. Phase 3.1 used the 737-row test file only for checksum verification. Phase 3.1.1 evaluated it after the selection was locked.

**Bag of Words** represents a message with counts of observed terms. Its vocabulary is the set of terms learned from training documents. **TF-IDF** also considers how widespread those terms are. A term that appears in many messages receives less weight than one that is relatively distinctive. An **n-gram** is a sequence of adjacent items. Word unigrams and bigrams capture single words, punctuation tokens and short phrases. Character 3–5-grams capture shorter patterns within and between words, which can help when spelling differs. Combined models concatenate both feature representations using scikit-learn's `FeatureUnion`.

Each branch uses a minimum training-document frequency of two, sublinear term frequency and L2 normalization. Word features are capped at 8,000 and character features at 12,000. Input normalization preserves Unicode and punctuation while standardizing case and whitespace. The resulting **sparse matrix** stores nonzero features only. Scikit-learn's `Pipeline` keeps the learned vocabulary and weights with the classifier. It fits both steps on training rows and applies them to validation rows without updating the vocabulary. This classification vectorizer is independent of Phase 2's grouping audit.

## Comparisons

- **Majority baseline.** Predict the most frequent training label for every SMS. The training counts are 3,227 ham and 458 spam, so it predicts ham. A tie favors ham.
- **Fixed keyword baseline.** Predict spam when whole words or phrases match `free`, `winner`, `claim`, `prize`, `cash`, `urgent`, `call now`, or `text stop` after normalization. Default to ham. The rules were defined before validation scoring. They can flag harmless uses and miss alternate wording.
- **Multinomial Naive Bayes.** Estimates which features are more characteristic of each label. It is a fast baseline for nonnegative sparse inputs. It uses smoothing `alpha=1.0` with each of the three feature sets.
- **Logistic Regression.** Learns how much each feature pushes a message toward spam or ham. It uses `C=1.0`, at most 300 iterations, and each of the three feature sets.
- **Linear SVM.** Learns a boundary with a margin between the labels. It uses `C=1.0` and combined features. Its decision margin can rank examples.
- **Small MLP.** A neural network with 24 hidden units can learn interactions between text features. This run uses word features, a 20-iteration cap, and the default Adam optimizer. The input stays sparse, although the network's learned weights are dense.

The experiment uses seed 42 and limits numerical thread pools to one thread during fitting and scoring. The fixed grid uses one model configuration per feature combination. Validation macro F1 selects the recommendation. Exact ties use the order of the comparison above, with word, character, then combined features for Naive Bayes and Logistic Regression.

## Interpreting the metrics

**Class imbalance** means one label occurs much more often than the other. Accuracy alone can make the majority baseline look strong. Balanced accuracy averages the two labels' recall, and macro F1 averages their F1 scores. **Spam precision** measures how many spam predictions are correct. **Spam recall** measures how many labeled spam messages the model catches. **Spam F1** balances precision and recall. The confusion matrix counts correct and incorrect predictions for each true label. A false positive may send a legitimate SMS into an investigation queue. A false negative may leave unsolicited content unflagged.

Average precision summarizes how well continuous scores rank spam above ham across thresholds. SVM and Logistic Regression provide decision margins for that ranking. Naive Bayes and MLP provide model-estimated probability outputs. Those values were used as ranking scores and have no measured calibration here. Baseline average precision is omitted because these two rules produce only hard labels.

**Overfitting** occurs when a model learns details that work on familiar examples and generalizes poorly. **Data leakage** occurs when training or selection uses information from a split reserved for another purpose. Grouped partitions and training-only feature fitting reduce those risks. Rephrased templates can still cross the frozen partitions, and validation performance may overstate accuracy on new sources or time periods. Selecting a winner on validation makes the later held-out result important.

## Validation results

Support is 646 ham and 92 spam. Confusion matrices use true-label rows and predicted-label columns, both ordered ham then spam. Fit times are wall-clock seconds and include feature fitting.

| Candidate | Accuracy | Balanced accuracy | Spam precision | Spam recall | Spam F1 | Macro F1 | Avg. precision | Fit s | Confusion matrix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| majority | 0.8753 | 0.5000 | 0.0000 | 0.0000 | 0.0000 | 0.4668 | — | 0.004 | `[[646,0],[92,0]]` |
| keywords | 0.9241 | 0.7329 | 0.8462 | 0.4783 | 0.6111 | 0.7845 | — | 0.000 | `[[638,8],[48,44]]` |
| nb_word | 0.9729 | 0.8913 | 1.0000 | 0.7826 | 0.8780 | 0.9314 | 0.9752 | 0.258 | `[[646,0],[20,72]]` |
| nb_char | 0.9892 | 0.9565 | 1.0000 | 0.9130 | 0.9545 | 0.9742 | 0.9874 | 0.885 | `[[646,0],[8,84]]` |
| nb_combined | 0.9905 | 0.9620 | 1.0000 | 0.9239 | 0.9605 | 0.9775 | 0.9851 | 1.197 | `[[646,0],[7,85]]` |
| lr_word | 0.9756 | 0.9068 | 0.9868 | 0.8152 | 0.8929 | 0.9395 | 0.9713 | 0.261 | `[[645,1],[17,75]]` |
| lr_char | 0.9743 | 0.8967 | 1.0000 | 0.7935 | 0.8848 | 0.9352 | 0.9897 | 0.982 | `[[646,0],[19,73]]` |
| lr_combined | 0.9864 | 0.9457 | 1.0000 | 0.8913 | 0.9425 | 0.9674 | 0.9922 | 1.221 | `[[646,0],[10,82]]` |
| svm_combined | 0.9892 | 0.9612 | 0.9884 | 0.9239 | 0.9551 | 0.9744 | 0.9929 | 1.282 | `[[645,1],[7,85]]` |
| mlp_word | 0.9878 | 0.9557 | 0.9882 | 0.9130 | 0.9492 | 0.9711 | 0.9861 | 3.663 | `[[645,1],[8,84]]` |

Combined Naive Bayes is the validation recommendation. It had the highest macro F1, flagged 85 of 92 labeled spam examples, and produced zero false positives in these 646 validation ham examples. It beat the next-ranked Linear SVM by about 0.0031 macro F1. SVM had higher average precision, so the recommendation depends on the predeclared metric and default decision thresholds. All applicable fits reached 8,000 learned word features or 12,000 learned character features. Each combined model therefore used 20,000 columns.

The pinned scikit-learn emitted a deprecation notice for Logistic Regression's `C` argument. The parameter was retained in the declared experiment. The MLP reached its 20-iteration budget with a convergence warning. The final run recorded both warning types in the validation JSON. An earlier metric-default warning was resolved by explicitly requesting per-class metrics.

## Phase 3.1.1 held-out evaluation

The approved selection was combined word and character Multinomial Naive Bayes (`nb_combined`, `alpha=1.0`, 8,000 word and 12,000 character features). The experiment seed is 42. Naive Bayes itself is deterministic. The selection, feature and model settings, artifact hashes and baseline rules were recorded before prediction. The selected artifact SHA-256 is `04d2739cbdb57e2a8fd58e4d39041ce64c144facc6263eb53da7532c13197104`. [Pre-test lock](freeze_manifests/english_sms_model_lock.json)

The test CSV SHA-256 matched the approved freeze (`382c403b0c5f3dd0747153f4fad91ed3147e6d07404742778666ba1ca3af616b`). The schema and split markers matched and test support was 645 ham and 92 spam. Recomputed normalized exact-text and coarse-skeleton overlap was zero for every split pair.

| Locked candidate | Validation macro F1 | Test macro F1 | Test balanced accuracy | Test MCC | Test average precision | Batch predict ms | Test confusion matrix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| majority | 0.4668 | 0.4667 | 0.5000 | 0.0000 | — | 0.011 | `[[645,0],[92,0]]` |
| keywords | 0.7845 | 0.8353 | 0.8044 | 0.6777 | — | 7.191 | `[[631,14],[34,58]]` |
| nb_word | 0.9314 | 0.9198 | 0.8750 | 0.8510 | 0.9858 | 26.040 | `[[645,0],[23,69]]` |
| nb_char | 0.9742 | 0.9570 | 0.9293 | 0.9175 | 0.9814 | 81.060 | `[[645,0],[13,79]]` |
| nb_combined | 0.9775 | 0.9775 | 0.9620 | 0.9560 | 0.9868 | 106.591 | `[[645,0],[7,85]]` |
| lr_word | 0.9395 | 0.9389 | 0.9022 | 0.8846 | 0.9961 | 23.519 | `[[645,0],[18,74]]` |
| lr_char | 0.9352 | 0.9237 | 0.8804 | 0.8578 | 0.9964 | 75.828 | `[[645,0],[22,70]]` |
| lr_combined | 0.9674 | 0.9605 | 0.9348 | 0.9239 | 0.9986 | 129.475 | `[[645,0],[12,80]]` |
| svm_combined | 0.9744 | 0.9775 | 0.9620 | 0.9560 | 0.9987 | 102.828 | `[[645,0],[7,85]]` |
| mlp_word | 0.9711 | 0.9808 | 0.9674 | 0.9624 | 0.9943 | 26.628 | `[[645,0],[6,86]]` |

The selected pipeline achieved **99.05% accuracy, 100.00% spam precision, 92.39% spam recall, and 0.9605 spam F1**. In validation it had 0 false positives and 7 false negatives. Test had the same error counts, one fewer ham example, and a macro F1 difference of about −0.000004. Average precision rose from 0.9851 to 0.9868. Ham precision, recall and F1 were 0.9893, 1.0000 and 0.9946. The majority baseline's 87.52% accuracy came with zero spam recall. This is why balanced accuracy, macro F1 and MCC matter for an imbalanced corpus.

Performance was stable on this grouped holdout, giving evidence of generalization to held-out messages from the same source. It provides no estimate for current Bangladeshi messages or fraud detection. Related templates undetected by the skeleton rule may still cross splits. Seven labeled spam messages were missed, and zero observed false positives among 645 ham messages leaves uncertainty about the false-positive rate on future inputs. The MLP caught one more spam message on this split. The validation-selected model remains the approved one. No statistical significance is claimed.

Joblib restores the fitted feature and estimator state from a trusted local file. The runner verifies hashes before loading, then calls `predict`. The pipeline's intermediate feature step calls `transform` using the training vocabulary and IDF weights it already learned. Calling `fit` on test text would let test words or frequencies influence the model and would leak information. Validation guided the choice of model. Test measures that choice on reserved data. This links supervised labels, NLP features, prediction and evaluation in one experiment.

The confusion matrix counts actual labels by row and predicted labels by column, ordered ham then spam. Spam precision is TP / (TP + FP), recall is TP / (TP + FN), and F1 is their harmonic mean. MCC uses all four cells as a correlation between predicted and actual labels. Average precision ranks using decision margins or uncalibrated model outputs. Batch prediction time includes text transformation and classification and excludes loading, metric calculations and the separate ranking-score pass.

The one-time run used `.\.venv\Scripts\python.exe -B -m src.ml.evaluate_english`. The runner protects the saved result against accidental repeat evaluation. The reports retain only aggregates, configuration and integrity metadata. [Test JSON](../reports/evaluation/english_sms/test_evaluation.json) · [Comparison CSV](../reports/evaluation/english_sms/model_comparison.csv) · [Offline comparison chart](../reports/evaluation/english_sms/model_comparison.html) · [Offline confusion matrix](../reports/evaluation/english_sms/selected_model_confusion_matrix.html)

## Reproduction and artifacts

Run these commands at the repository root with the approved local data and existing virtual environment.

```powershell
.\.venv\Scripts\python.exe -m src.ml.train_english
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m pip check
```

The runner checks the original English data and all four processed file hashes against the metadata copy before parsing train and validation. It writes a fitted Joblib pipeline for each learned candidate under `models/english_sms/`. The aggregate JSON records input and artifact checksums, versions, model parameters, vocabulary sizes, timings, warnings and validation metrics. Load Joblib artifacts only from trusted sources. Fitted vocabularies may retain text fragments, so treat these binaries as local artifacts. [Machine-readable validation report](../reports/evaluation/english_sms/validation.json)
