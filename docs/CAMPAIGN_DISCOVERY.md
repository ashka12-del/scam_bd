# Phase 9 — Candidate Campaigns and Message Clusters

Phase 9 adds evidence-based grouping for investigation and evaluates whether message clustering helps an analyst find recurring wording. Campaigns come from SQLite evidence. Text clusters come from message vectors. A campaign candidate is an investigative lead, and a text cluster is a collection of messages with similar features.

## A. Discover campaign candidates

[discover_campaigns](../src/graph/campaigns.py) accepts the Phase 8 bipartite graph for one data origin. It first keeps edges marked strong that have eligible occurrence evidence. It then removes indicator nodes that connect to fewer than two reports. This means a payment identifier mentioned in a support or victim role cannot connect campaigns through that occurrence. Weak domains and email associations remain available in the Phase 8 graph for investigators. The Phase 9 function uses a filtered view and does not remove evidence from that graph.

NetworkX **Connected Components** visits nodes that can reach each other through the filtered graph. A path of several shared identifiers can put two reports in the same group even if the reports have no indicator directly in common. Each candidate has at least two reports. This uses the existing bipartite graph directly, avoiding the need to create a separate edge for every pair of reports sharing an indicator.

Within a candidate, **degree centrality** for a shared indicator is its distinct connected report count divided by the number of reports in the candidate. A count of 3 out of 6 gives 0.5. Repeated mentions in one report preserve multiple occurrences and count as one connection. Results list context roles, occurrence IDs, source fields, offsets, provenance, and review status so an investigator can verify each link. Popularity and connectivity provide review priorities. They do not establish control of the shared indicator or common criminal ownership.

The `_activity` helper converts timestamps with offsets to UTC and counts reports by UTC date. It returns the first and last observed time, active days, and days with the most observations. It uses `reported_at` for reporting activity and `incident_at` for incident activity, with a separate count of missing or invalid times in each series. A day omitted from the counts had no observation in that series. Peaks describe the local sample. They do not predict an emerging scam or establish when an unobserved incident happened.

### Fictional campaign results

- **7 candidates, 22 grouped reports, and 18 reports outside candidates.** Candidate sizes were 6, 4, 3, 3, 2, 2, and 2. Across them the shared evidence included payment identifiers, full URLs, and platform-scoped handles.
- **8/8 reviewed positive pairs grouped and 0/5 negative controls grouped.** The MFS and temporal annotations matched whole components. The five reports annotated as `CAMP_DEMO_A` were found together in a six-report component. `SYNTH-038` also had an eligible payment identifier shared with `SYNTH-001` and `SYNTH-002`. This is a fixture annotation mismatch supported by stored evidence. The extra member has no recorded incident timestamp.
- **Reporting activity** for the three-report temporal candidate was one report each on December 5, 7, and 9, 2026 UTC. The busiest single day within any candidate was December 6, with four reports in one component.
- Graph construction and campaign aggregation took **3.6 ms** on the recorded local run. This small fixture does not measure archive-scale performance.

## B. Explore text structure with K-Means

[cluster_messages](../src/analysis/message_clustering.py) runs the existing multilingual word and character TF-IDF feature builders separately. Word features capture terms and short word sequences. Character features capture shorter spans and can share evidence across spelling variations. The two representations are fitted independently. Each used 39 distinct nonzero vectors from 40 fictional reports in this run. Blank and zero-feature messages are excluded from fitting. Duplicate normalized text and identical feature vectors are represented once in the fit, with every corresponding report ID retained. The trial range is K=2 through 8 when there are more distinct samples than K, with K=1 included as a reference.

K-Means assigns vectors to their nearest center and recalculates each center from its members. WCSS, also called inertia, is the sum of squared distances from samples to their assigned centers. More centers generally lower WCSS, so the lowest raw number gives little guidance. The **Elbow Method** looks for diminishing returns. Here, the report records each point's normalized distance below a straight line between the first and last WCSS values. The largest bend is descriptive. The **Silhouette Score** measures how much closer each sample is to its own cluster than to its nearest competing cluster, on a scale from −1 to 1. Values near zero suggest overlapping groups. It is undefined for K=1. K-Means uses seed 42, ten initializations per K, and one compute thread. Top-weighted center terms and the nearest fictional report IDs show what the cluster represents.

| K | Word WCSS | Word silhouette | Character WCSS | Character silhouette |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 36.1864 | — | 36.2174 | — |
| 2 | 34.4675 | 0.0239 | 34.6726 | 0.0214 |
| 3 | 32.8344 | 0.0319 | 33.2866 | 0.0225 |
| 4 | 31.5449 | 0.0366 | 31.9284 | 0.0265 |
| 5 | 30.1197 | 0.0342 | 30.7531 | 0.0253 |
| 6 | 28.8453 | 0.0451 | 29.3286 | 0.0370 |
| 7 | 27.7642 | 0.0565 | 27.7084 | 0.0658 |
| 8 | 26.3394 | 0.0538 | 26.3152 | 0.0721 |

The largest bends were shallow and occurred at K=3 for words and K=2 for characters. The highest silhouettes occurred at K=7 and K=8 respectively, and both were low. **No optimal K was selected.** In the K=4 character trial, one center featured fragments such as `job` and `jobs`, with `SYNTH-015` and `SYNTH-016` among its nearest messages. A word center for the same K included `support` and `test`, showing how fixture vocabulary can shape a cluster. The report includes terms and representative messages by report ID for every trial.

The annotated pairs co-clustered in full at word K=3 and K=6, and at character K=2, K=3, and K=6. This recovered all six unordered annotated text pairs by placing many other pairs together. Even the smallest such review list contained **124 unordered pairs** at character K=6. The fixture does not label all other pairs. Co-membership does not give the same ranked review budget as top-five retrieval. A pair can share wording and have no evidence-based relationship, so the report includes graph negative controls in a separate diagnostic. The results support keeping K-Means as an exploratory comparison. The word sweep took **184 ms**, and the character sweep took **171 ms**, including feature preparation and summaries. Per-K timings are recorded in the JSON.

## C. Diagnose template and retrieval misses

[evaluate_phase9](../src/analysis/evaluate_phase9.py) checks that only approved fictional messages are in the evaluation archive. It builds the groups and fits the clusters before loading reviewed annotations. It then uses the Phase 7 rankings as baselines. The punctuation variant collapses repeated exclamation and question marks after applying the existing mask. The combined ranking averages the separate cosine scores for each historical candidate, using zero for a missing score. Both variants use the same top-five evaluation budget. The evaluator retains rank details beyond five to show how far a missed result fell.

| Method | Retrieved annotated ordered pairs out of 12 |
| --- | ---: |
| Normalized exact duplicate baseline | 2 |
| Strict masked-template baseline | 0 |
| Repeated-punctuation template variant | 2 |
| Word cosine baseline | 10 |
| Character cosine baseline | 9 |
| Equal-weight combined cosine | 9 |

The job family differs by a repeated exclamation mark after URL and number masking. The punctuation variant recovered both directions for that family. It introduced no other newly equal template pairs on this fixture. The lottery family uses English, Banglish, and Bangla with different wording and scripts. The punctuation variant could not close that gap. Word cosine missed the Banglish-to-Bangla direction at rank 20 and the reverse at rank 6. Character cosine also missed English-to-Bangla at rank 16. The combined score moved that last pair to rank 7 and offered no improvement over word retrieval overall. All ten directions from the graph negative controls appeared in the top five of each lexical ranking. Those controls show why similar phrasing deserves separate treatment from a shared-evidence link. They do not provide a general retrieval precision estimate.

The punctuation result supports a focused follow-up evaluation with additional reviewed examples. The experiment took **346 ms** for the examined query set. The existing Phase 7 matching and retrieval policy remains the baseline.

### Word2Vec and FastText feasibility

- **Word2Vec** learns a vector for each vocabulary word by looking at nearby words. This could bridge some different word choices within one language when trained on a representative corpus. Forty fictional reports provide too little repeated context for a useful local model. Banglish spelling variants can also be split across many rare tokens. An experiment would need a licensed domain-relevant corpus, a documented tokenizer, and reviewed cross-script pairs. [Gensim Word2Vec documentation](https://radimrehurek.com/gensim/models/word2vec.html)
- **FastText** includes character fragments and can build a vector for a word absent from the vocabulary by using those fragments. Official pretrained Bengali vectors make it the more plausible first embedding comparison for Bangla spelling variation. Similar fragments do not align Bengali script with Latin Banglish by themselves. Model size, licensing, Python compatibility, and actual Bangla and Banglish retrieval coverage would need verification before adoption. [FastText pretrained language vectors](https://fasttext.cc/docs/en/crawl-vectors.html)
- Neither option has measured benefit on a reviewed dataset in this project. The results provide no basis for adding an embedding dependency to the competition MVP.

## Verify and reproduce

From the repository root in PowerShell, use the existing project virtual environment.

~~~powershell
.\.venv\Scripts\python.exe -B -m src.services.seed_demo
.\.venv\Scripts\python.exe -B -m src.analysis.evaluate_phase9
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_phase9.py tests/test_investigation_graph.py tests/test_message_similarity.py
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
.\.venv\Scripts\python.exe -B -m pip check
~~~

The [evaluation output](../reports/evaluation/campaign_discovery/synthetic_development.json) contains campaign evidence references, separate time series, all clustering trials, and retrieval ranks. The run used Python 3.13.15, scikit-learn 1.10.0, NetworkX 3.7, and NumPy 2.5.5. Timings vary by machine and workload.

The initial targeted run had one failure because the test tried to edit immutable report evidence. The corrected test submits an extra fictional report and verifies that the evaluator rejects an archive outside the approved fixture. Final targeted results were **13 passed in 5.10 s**. The full suite had **142 passed in 8.06 s** and four existing single-label confusion-matrix warnings. `pip check` found no broken requirements. Checksums matched for 8 raw data files, 13 frozen processed files, 2 synthetic fixture files, 21 model artifacts, 3 experiment locks, and 4 locked English evaluation source files.

### Course alignment and demo talking points

Connected Components and degree centrality cover graph traversal and centrality with direct investigative uses. Daily aggregation is descriptive statistics. TF-IDF, cosine similarity, K-Means, the elbow method, and the silhouette score cover NLP and unsupervised evaluation. If asked why the groups can get bigger after a submission, show the new report's evidence edge and explain transitive connectivity. If asked why the text clusters stay experimental, show the low silhouette scores and the number of unreviewed pairs created by co-membership.
