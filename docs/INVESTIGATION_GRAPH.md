# Historical Report Retrieval and Evidence Graph

Phases 7 and 8 let an investigator look up related reports and trace shared evidence. SQLite remains the source of report IDs, message text, indicator values, and the exact locations where each indicator was found. Each report keeps its own ID and evidence, including when two reports contain exactly the same message.

## Phase 7 — Retrieve similar messages

In [message_similarity.py](../src/analysis/message_similarity.py), `find_similar_reports` reads the query and historical messages from one requested data origin. It excludes the query ID before matching or fitting features. It returns four separate lists with report IDs, provenance, and scores where applicable. Each list is limited to `top_k` (default 5, maximum 50). Exact and template counts also include matches beyond the returned lists.

1. **Normalized exact matches.** Unicode NFC puts equivalent character sequences into the same form. Whitespace is collapsed so that spacing and line-break differences can match. Case and punctuation remain significant.
2. **Masked-template matches.** The existing message skeleton replaces URLs and digit runs with placeholders and lowercases the text. Equal skeletons can reveal repeated wording with changed numbers or links. Exact duplicates are reported in their own list. Wording and punctuation differences can prevent a template match.
3. **Word TF-IDF and cosine similarity.** The existing multilingual feature builder makes vectors from words and word sequences. TF-IDF gives more weight to terms that help distinguish one historical message from another. Cosine similarity compares the directions of two vectors. A score near 1 means the vectors point in nearly the same direction.
4. **Character TF-IDF and cosine similarity.** A second feature builder compares short character sequences, which can still match when a word has a spelling variation. `_rank` fits each vocabulary on historical candidates, transforms the query with that vocabulary, and sorts positive scores from highest to lowest with report ID as the tie-breaker. The two scores are reported independently. A score measures text resemblance. It carries no probability or ownership interpretation.

## Phase 8 — Build and explain relationships

In [evidence_graph.py](../src/graph/evidence_graph.py), `build_evidence_graph` builds a fresh NetworkX snapshot from one SQLite data origin. The graph has two node types, reports and normalized indicators. Each edge joins a report to an indicator and stores all the matching occurrences with IDs, source fields, offsets, role context, and extraction rules. Report nodes retain provenance and verification status. Rebuilding after a submission makes the newly stored evidence available without a graph schema migration.

The edge policy uses the stored role and indicator type together. Eligible strong evidence includes requested payment identifiers, reported caller numbers, suspicious full URLs, and platform-scoped reported impersonation accounts. Victim and support contacts can block an edge even when it has a conflicting role. Rejected reports and ineligible roles are excluded from traversal. Generic organizations, monetary amounts, and unknown roles cannot form strong links. An email attributed to the reported sender is weak. A URL host or registered domain is weak when its occurrence is within a suspicious full URL in the same report field. This retains the distinction between two people reporting the same full link and two people reporting different links on the same domain.

`direct_relationships` checks for shared indicators that have eligible edges to both reports. A shared indicator is strong only when both sides qualify as strong. `explain_path` uses Dijkstra’s algorithm, which finds the route with the lowest total traversal cost. Each strong edge costs 1 and each weak edge costs 4. Costs help the search prefer stronger evidence and are separate from the role-based strength labels. Strong paths are the default. A caller can explicitly include weak evidence. The result lists each report-to-report hop, the supporting indicator type and occurrences on both sides, and the total cost. A direct relationship has one hop. An indirect relationship has at least two. Either kind is a lead whose evidence should be reviewed.

## Offline visualization

In [visualization.py](../src/graph/visualization.py), `write_graph_html` exports a self-contained HTML page built from PyVis nodes and edges. The page embeds the bundled JavaScript and CSS and uses a browser policy that blocks external connections. It uses generated aliases for report and indicator nodes. Hover details show allowed roles, occurrence counts, strength, and cost. Escaping protects HTML and script boundaries. Strong edges are solid and weak edges are dashed. Excluded edges remain in the internal evidence snapshot for review. Open the file locally to pan, zoom, drag nodes, or inspect a link.

## Fictional development evaluation

[evaluate_demo.py](../src/graph/evaluate_demo.py) opens the fictional SQLite database read-only and builds the graph first. It then loads the hash-checked annotations to evaluate the result. The annotations never supply graph edges. Complete results are in the [development report](../reports/evaluation/investigation_graph/synthetic_development.json).

| Graph check | Observed result |
| --- | --- |
| Snapshot | 40 reports, 63 indicators, 152 occurrences |
| Report-to-indicator edges | 107 total, including 43 strong, 20 weak, and 44 excluded |
| Annotated direct positives | 8/8 recovered |
| Negative controls with a strong path | 0/5 |
| `DEMO_PATH_01` | `SYNTH-001 → SYNTH-002 → SYNTH-004 → SYNTH-003` |
| Path evidence and cost | Payment identifier, full URL, payment identifier. Three strong hops, six graph edges, total cost 6 |

| Annotated group | Ordered pairs | Exact | Masked template | Word top 5 | Character top 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exact duplicates | 2 | 2 | 0 | 2 | 2 |
| Near duplicates | 2 | 0 | 0 | 2 | 2 |
| Job template family | 2 | 0 | 0 | 2 | 2 |
| Lottery template family | 6 | 0 | 0 | 4 | 3 |
| Total | 12 | 2 | 0 | 10 | 9 |

An ordered pair means running retrieval in one direction, with one report as the query and the other as the expected result. The fixture identifies known positives and does not label every unrelated pair. These counts cannot measure precision or real-world performance. The strict template rule missed both annotated families. The targeted suite separately tests positive matching when differences are limited to masked fields.

## Reproduce locally

From the repository root in PowerShell, use the existing project virtual environment.

~~~powershell
.\.venv\Scripts\python.exe -B -m src.services.seed_demo
.\.venv\Scripts\python.exe -B -m src.graph.evaluate_demo
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests/test_message_similarity.py tests/test_investigation_graph.py
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
.\.venv\Scripts\python.exe -B -m pip check
~~~

The evaluator writes the masked interactive demo to `reports/investigations/fictional-evidence.html`. The targeted suite also submits a new fictional report to a temporary database and verifies that rebuilding the graph exposes the new relationship. It checks two-sided role eligibility, weak domain links, origin isolation, traversal costs, and the offline HTML export.

The checkpoint passed 7 targeted tests and 136 full-suite tests. The full suite emitted four existing synthetic subgroup warnings. The dependency check found no broken requirements. Chrome rendered the local graph canvas with DNS resolution blocked and a nonworking local proxy. Integrity checks matched 8 raw data hashes, 13 processed data hashes, 2 synthetic fixture hashes, 21 model artifact hashes, 3 held-out experiment locks, and 4 English evaluation source hashes.

The retrieval index and graph are rebuilt on demand for the competition-sized dataset. Larger databases would need performance measurement. Missing indicators, ambiguous roles, or incomplete reports can hide valid relationships. The demo uses fictional evidence and provides no estimate of campaign prevalence or criminal attribution.
