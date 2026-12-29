"""Display previously saved aggregate results without fitting or scoring models."""

from json import loads

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.ml.message_inference import PROJECT_ROOT
from src.ui.components import metrics, section_heading
from src.ui.pages import AMBER, MINT, chart
from src.ui.presentation import label

EVALUATION_ROOT = PROJECT_ROOT / "reports/evaluation"


def _read(relative: str, *, quiet: bool = False):
    path = EVALUATION_ROOT / relative
    try:
        if path.suffix == ".csv":
            return pd.read_csv(path)
        return loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        if not quiet:
            st.warning(f"Aggregate result unavailable: {relative}")
        return None


def model_name(model: str) -> str:
    plain = {
        "majority": "Majority-class baseline", "keywords": "Keyword rules", "keyword": "Keyword rules",
        "https_rule": "HTTPS-only rule", "rf_no_scheme": "Random Forest · Without scheme",
        "rf_with_scheme": "Random Forest · With scheme",
    }
    if model in plain:
        return plain[model]
    algorithm, _, feature = model.partition("_")
    algorithms = {"nb": "Naive Bayes", "lr": "Logistic Regression", "svm": "Linear SVM", "mlp": "Neural Network"}
    features = {"word": "Word TF-IDF", "char": "Character TF-IDF", "combined": "Word + character TF-IDF"}
    return f"{algorithms[algorithm]} · {features[feature]}" if algorithm in algorithms and feature in features else label(model)


def _selected_english(frame):
    return next(iter(frame.loc[frame["selected_on_validation"].astype(str).str.casefold() == "true", "name"]), None)


def _class_metrics(row, classes: tuple[str, ...]) -> None:
    st.dataframe([{"Class": name.upper() if name == "smish" else label(name),
                   "Precision": row[f"{name}_precision"], "Recall": row[f"{name}_recall"],
                   "F1": row[f"{name}_f1"], "Examples": row[f"{name}_support"]} for name in classes],
                 hide_index=True)


def _comparison_table(frame, model: str, class_f1: str) -> None:
    view = frame[[model, "accuracy", "balanced_accuracy", "macro_f1", class_f1]].copy()
    view[model] = view[model].map(model_name)
    view.columns = ["Model", "Accuracy", "Balanced accuracy", "Macro F1",
                    "Spam F1" if class_f1 == "spam_f1" else "Smishing F1"]
    st.dataframe(view, hide_index=True)


def _comparison(frame, model: str, *, title: str) -> None:
    rows = frame.sort_values("macro_f1")
    figure = go.Figure(go.Bar(x=rows["macro_f1"], y=rows[model].map(model_name), orientation="h", marker_color=MINT,
                              hovertemplate="%{y}: %{x:.4f}<extra></extra>"))
    figure.update_xaxes(title_text="Macro F1", range=[0, 1])
    section_heading(title, "Macro F1")
    chart(figure, height=275)


def _matrix(frame: list, labels: list, *, title: str) -> None:
    figure = go.Figure(go.Heatmap(
        z=frame, x=labels, y=labels, text=frame, texttemplate="%{text}",
        colorscale=[[0, "#263949"], [1, "#247970"]], showscale=False,
        hovertemplate="Actual %{y}<br>Predicted %{x}<br>Count %{z}<extra></extra>",
    ))
    figure.update_xaxes(title_text="Predicted label")
    figure.update_yaxes(title_text="Actual label", autorange="reversed")
    section_heading(title, "Example counts")
    chart(figure, height=221)


def _english() -> None:
    frame = _read("english_sms/model_comparison.csv")
    if frame is None or frame.empty:
        return
    left, right = st.columns((1.2, 1), gap="small")
    with left.container(border=True, key="ops_panel_english_comparison"):
        _comparison(frame, "name", title="Held-out model comparison")
    with right.container(border=True, key="ops_panel_english_matrix"):
        models = frame["name"].tolist()
        approved = _selected_english(frame)
        model = st.selectbox("English model for confusion matrix", models, format_func=model_name,
                             index=models.index(approved) if approved in models else 0)
        row = frame.loc[frame["name"] == model].iloc[0]
        _matrix([[int(row["tn"]), int(row["fp"])], [int(row["fn"]), int(row["tp"])]], ["ham", "spam"],
                title="Confusion matrix")
    with st.expander("Class metrics and full model comparison"):
        _class_metrics(row, ("ham", "spam"))
        _comparison_table(frame, "name", "spam_f1")
    st.caption("Dataset: UCI SMS Spam Collection, grouped holdout. These labels measure spam on this corpus.")


def _multilingual() -> None:
    st.subheader("Multilingual SMS holdout")
    frame = _read("bengali_sms/model_comparison.csv")
    if frame is None or frame.empty:
        return
    tested = frame.loc[frame["split"] == "test"]
    if tested.empty:
        st.info("The aggregate does not contain a held-out comparison.")
        return
    protocol = st.selectbox("Multilingual evaluation protocol", tested["protocol"].unique().tolist(),
                            format_func=lambda value: {"primary": "Template-disjoint holdout",
                                                      "secondary": "Corrected author split"}.get(value, label(value)))
    rows = tested.loc[tested["protocol"] == protocol]
    left, right = st.columns((1.2, 1), gap="small")
    with left.container(border=True, key="ops_panel_multilingual_comparison"):
        _comparison(rows, "candidate", title="Held-out model comparison")
    with right.container(border=True, key="ops_panel_multilingual_matrix"):
        models = rows["candidate"].tolist()
        held_out = _read("bengali_sms/test_evaluation.json", quiet=True) or {}
        approved = held_out.get("selected_primary")
        model = st.selectbox("Multilingual model for confusion matrix", models, format_func=model_name,
                             index=models.index(approved) if approved in models else 0, key=f"eval_model_{protocol}")
        row = rows.loc[rows["candidate"] == model].iloc[0]
        matrix = loads(row["confusion_matrix_normal_promo_smish"])
        _matrix(matrix, ["normal", "promo", "smish"], title="Confusion matrix")
    with st.expander("Class metrics and full model comparison"):
        _class_metrics(row, ("normal", "promo", "smish"))
        _comparison_table(rows, "candidate", "smish_f1")
    st.subheader("Author-language performance")
    groups = _read("bengali_sms/language_group_metrics.csv")
    if groups is not None:
        view = groups.loc[(groups["protocol"] == protocol) & (groups["split"] == "test") &
                          (groups["candidate"] == model)]
        if view.empty:
            st.info("No language-group rows exist for this selection.")
        else:
            display = view[["author_language", "count", "macro_f1", "smish_f1", "interpret_with_caution"]].copy()
            display.columns = ["Author language", "Examples", "Macro F1", "Smishing F1", "Small-sample caution"]
            st.dataframe(display, hide_index=True)
    st.caption("Dataset: Bengali SMS Smishing Dataset. Small author-language groups carry uncertainty. "
               "The protocols use different holdout sets.")


def _urls() -> None:
    st.subheader("URL shortcut learning")
    lock = _read("url_phishing/experiment_lock.json")
    if lock is not None and lock.get("selected_deployment") is None:
        st.warning("Deployment abstained. The no-scheme model did not pass the locked validation gate.")
    flip = _read("url_phishing/scheme_flip.json")
    if flip is not None:
        rows = [
            {"Model or baseline": model_name(name), "Predictions changed": result["prediction_flip_count"],
             "Eligible URLs": flip["eligible"]}
            for name, result in flip["results"].items()
        ]
        st.dataframe(rows, hide_index=True)
        st.caption("The offline diagnostic changed only the HTTP/HTTPS prefix. It measures sensitivity to a shortcut.")
    comparison = _read("url_phishing/model_comparison.csv")
    if comparison is not None:
        columns = [key for key in ("split", "name", "candidate", "variant", "accuracy", "phishing_precision",
                                   "phishing_recall", "phishing_f1", "mcc")
                   if key in comparison.columns]
        view = comparison[columns].copy()
        for key in ("name", "candidate", "variant"):
            if key in view:
                view[key] = view[key].map(model_name)
        st.dataframe(view.rename(columns={key: label(key) for key in view.columns}), hide_index=True)
    st.caption("Dataset: PhiUSIIL, registered-domain holdout. The scheme diagnostic changes the prefix only.")


def _investigation() -> None:
    st.subheader("Extraction and graph verification")
    st.caption("Development results on the approved fictional fixture, separate from live workspace activity.")
    extraction = _read("indicator_extraction/synthetic_development.json")
    if extraction is not None:
        st.dataframe([
            {"Check": title, "Matched": result["aggregate"]["tp"],
             "Missed": result["aggregate"]["fn_annotated"], "Reviewed false positives": result["aggregate"]["fp_reviewed"]}
            for title, result in (
                ("Raw entity", extraction["entity_raw_matching"]),
                ("Normalized entity", extraction["normalized_matching"]),
                ("Contextual role", extraction["role_matching"]),
            )
        ], hide_index=True)
    graph = _read("investigation_graph/synthetic_development.json")
    if graph is not None:
        positive, negative = graph["positive_pairs"], graph["negative_controls"]
        left, right = st.columns(2)
        left.metric("Direct positives recovered", f"{sum(row['strong_direct_found'] for row in positive)}/{len(positive)}")
        right.metric("Negative controls with a strong path",
                     f"{sum(row['strong_path_found'] for row in negative)}/{len(negative)}")
        st.dataframe([
            {"Path": row["path_id"], "Hops": row["hop_count"], "Strength": row["strength"],
             "Matched annotated route": row["matched_annotated_route"]}
            for row in graph["path_checks"]
        ], hide_index=True)
    audit = _read("campaign_discovery/synthetic_development.json")
    if audit is not None:
        review = audit["campaign_discovery"]
        exact = sum(group["exact_component_found"] for group in review["reviewed_groups"].values())
        st.write(f"**Campaign review:** {exact} of {len(review['reviewed_groups'])} annotated groups matched exactly. "
                 f"{review['positive_pairs_grouped']} of {review['positive_pairs_reviewed']} reviewed positive pairs "
                 f"grouped and {len(review['negative_controls_grouped'])} of {review['negative_controls_reviewed']} "
                 "negative controls grouped.")
    st.caption("The fixture has reviewed positives and controls. It cannot estimate real-world campaign discovery accuracy.")


def _clustering() -> None:
    st.subheader("K-Means on fictional messages")
    audit = _read("campaign_discovery/synthetic_development.json")
    if audit is None:
        return
    wcss, silhouette = go.Figure(), go.Figure()
    summaries = []
    for experiment, color in zip(audit["clustering"], (MINT, AMBER), strict=True):
        name = "Character" if experiment["feature"] == "char" else "Word"
        trials = experiment["trials"]
        best = max((trial["silhouette"] for trial in trials if trial["silhouette"] is not None), default=None)
        for figure, metric in ((wcss, "wcss"), (silhouette, "silhouette")):
            series = [trial for trial in trials if trial[metric] is not None]
            figure.add_scatter(name=name, x=[trial["k"] for trial in series], y=[trial[metric] for trial in series],
                               mode="lines+markers", line=dict(color=color))
            figure.update_xaxes(title_text="Number of clusters (K)", dtick=1)
        summaries.append({
            "TF-IDF": name, "Largest bend K": experiment["elbow"].get("largest_bend_k"),
            "Peak silhouette": round(best, 4) if best is not None else None,
            "Sweep time (s)": experiment["elapsed_seconds"],
        })
    left, right = st.columns(2)
    with left:
        chart(wcss, title="WCSS · Elbow analysis")
    with right:
        chart(silhouette, title="Silhouette score")
    st.dataframe(summaries, hide_index=True)
    st.caption("Shallow bends and low silhouettes leave no clear K. Text clusters are exploratory and feed no campaign links.")
    retrieval = audit["retrieval_comparison"]
    st.subheader("Retrieval comparisons")
    st.dataframe([
        {"Method": label(name), "Annotated pairs recovered": hits,
         "Reviewed ordered pairs": retrieval["annotated_ordered_pairs"]}
        for name, hits in retrieval["hits"].items()
    ], hide_index=True)
    st.caption("The combined ranking fell short of word cosine. Punctuation normalization recovered the job template, "
               "while cross-script lottery texts remained difficult to match.")


def evaluation_laboratory() -> None:
    english = _read("english_sms/model_comparison.csv", quiet=True)
    bengali = _read("bengali_sms/model_comparison.csv", quiet=True)
    lock = _read("bengali_sms/test_evaluation.json", quiet=True) or {}
    url_lock = _read("url_phishing/experiment_lock.json", quiet=True)
    cards = []
    if english is not None:
        row = english.loc[english["name"] == _selected_english(english)]
        if not row.empty:
            cards.append(("English holdout · Macro F1", f"{row['macro_f1'].iloc[0]:.4f}"))
    if bengali is not None:
        row = bengali.loc[(bengali["candidate"] == lock.get("selected_primary")) &
                          (bengali["protocol"] == "primary") & (bengali["split"] == "test")]
        if not row.empty:
            cards.append(("Multilingual holdout · Macro F1", f"{row['macro_f1'].iloc[0]:.4f}"))
    if url_lock is not None and url_lock.get("selected_deployment") is None:
        cards.append(("URL classifier deployment", "Abstained"))
    if cards:
        metrics(cards)
    options = {
        "English SMS": _english, "Multilingual SMS": _multilingual, "URL intelligence": _urls,
        "Extraction & graph": _investigation, "K-Means & retrieval": _clustering,
    }
    with st.container(key="ops_benchmarks"):
        choice = st.radio("Evaluation area", list(options), horizontal=True, label_visibility="collapsed")
    options[choice]()
