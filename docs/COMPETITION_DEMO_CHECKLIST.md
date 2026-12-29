# ScamGraph BD competition demonstration checklist

**December 30, 2026 · Offline fictional workspace**

## Before the presentation

From the repository root in PowerShell:

~~~powershell
.\.venv\Scripts\python.exe -B -m pip check
.\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
$env:SCAMGRAPH_DEMO_DB = "data/demo/competition-$([guid]::NewGuid().ToString('N')).sqlite3"
.\.venv\Scripts\python.exe -B -m streamlit run app.py
~~~

- Open `http://127.0.0.1:8501` and check the **Fictional data only** label. The new filename gives this run its own practice database.
- Check the layout at the projector resolution. Keep the [release screenshots](STREAMLIT_MVP.md#screenshot-gallery) available as a backup.

## Live walkthrough

1. **Overview.** Start with a fresh seed. It contains 40 reports, 63 distinct indicators, 7 candidates, and 22 reports linked by strong evidence. Click **Open fictional scenario**.
2. **Scam Analyzer.** Select **Mixed Bangla and English → Load fictional scenario → Preview analysis**. Show the corpus label, contextual evidence, and why the URL model abstains. Save once. Open **Extracted evidence**, choose the payment ID reference, and click **Look up this indicator**.
3. **Verify Before Paying.** Review masked matches, roles, and evidence locations. Select a linked report and click **Open matching report**. For a separate precautionary check, switch to **Pre-payment check** and use a fictional payment identifier. A missing match cannot establish safety.
4. **Investigation Center.** Show the direct strong link, then select `SYNTH-003` as the target to demonstrate an indirect path from the new report. Click a node or **Fit graph**. In **Investigation report**, run **Investigate selected report** and expand the redacted tool trace. Return to **Evidence graph** and choose **Find campaigns for this report**.
5. **Campaign Intelligence.** Expand a shared indicator. Explain that coverage counts distinct linked reports. The timeline separates reporting dates from incident dates. Open a member report to return to the graph.
6. **Model Performance.** Show the validation-selected models, confusion matrices, and author-language results. Then show the URL scheme diagnostic and exploratory clustering. The no-scheme model missed the deployment gate. The low silhouettes left no supported choice of K.
7. Return to **Overview**. The database count is 41 after the one confirmed save. Navigation and reruns leave that count at 41.

## Judge questions

- **Why does the URL classifier abstain?** Removing the URL scheme removed a dataset shortcut. The no-scheme model missed the locked validation gate. Passive structural observations remain useful as clues.
- **How does the assistant work offline?** It calls the existing bounded read-only tools in a deterministic sequence and reports their evidence references. The competition release has no active external provider.
- **What links the campaigns?** Eligible roles on both sides of a shared indicator can connect reports. Candidate groups help an investigator review possible links. They cannot establish ownership.

