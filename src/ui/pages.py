"""Investigation pages. All analysis and relationship decisions come from services."""

from html import escape
from sqlite3 import Error as SQLiteError
from uuid import uuid4

import plotly.graph_objects as go
import streamlit as st

from src.analysis.message_intelligence import MAX_MESSAGE_CHARS
from src.analysis.message_similarity import find_similar_reports
from src.extraction.indicators import MAX_EVIDENCE_CHARS
from src.graph.campaigns import discover_campaigns
from src.graph.evidence_graph import build_evidence_graph, direct_relationships, explain_path, report_node
from src.graph.visualization import investigation_report_labels, render_graph_html
from src.investigation.assistant import investigate_report
from src.ml.url_features import MAX_URL_CHARS
from src.services.indicator_search import pre_payment_check, search_indicator
from src.ui.components import metrics as _metric_cards, observation, section_heading
from src.ui.presentation import date_label, label, navigate
from src.ui.workspace import (
    DEMO_FIELDS, LOOKUP_LABELS, evidence_reference, graph_summary, lookup_choices, lookup_saved_indicator,
    preview_report, save_draft,
)

MINT = "#43CDB5"
BLUE = "#74A9EE"
AMBER = "#E9BA69"
PLATFORMS = ("Unspecified", "SMS", "WhatsApp", "Facebook", "Instagram", "Telegram", "Phone", "Email", "Other")
FICTIONAL_EXAMPLES = {
    "Mixed Bangla and English": DEMO_FIELDS,
    "Bangla": {**DEMO_FIELDS, "original_message": "অর্ডার নিশ্চিত করতে PAYMENT_ID_001 নম্বরে অগ্রিম ফি পাঠান।"},
    "Banglish": {**DEMO_FIELDS, "original_message": "Order confirm korte PAYMENT_ID_001 e advance fee pathan."},
    "English": {**DEMO_FIELDS, "original_message": "Send an advance fee to PAYMENT_ID_001 to confirm your order."},
}


def chart(figure: go.Figure, *, height: int = 290, title: str | None = None,
          legend_above: bool = False) -> None:
    top_margin = 44 if legend_above else 42 if title else 18
    figure.update_layout(
        title=title, height=height, margin=dict(l=16, r=18, t=top_margin, b=25),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#D5E2EC", family="system-ui, Nirmala UI, sans-serif"),
        xaxis=dict(gridcolor="#2A3A48", automargin=True), yaxis=dict(gridcolor="#2A3A48", automargin=True),
        legend=dict(orientation="h", y=1.12),
    )
    if legend_above:
        figure.update_layout(legend=dict(y=1.03, yanchor="bottom", x=0, xanchor="left"))
    st.plotly_chart(figure, width="stretch", config={"displaylogo": False, "displayModeBar": False})


def _activity_lines(report_days: dict, incident_days: dict | None = None, *, height: int = 205) -> None:
    series = [("Reports", report_days, MINT)]
    if incident_days is not None:
        series.append(("Known incidents", incident_days, BLUE))
    dates = sorted({day for _, counts, _ in series for day in counts})
    if not dates:
        st.info("There is no dated activity in this view.")
        return
    figure = go.Figure()
    for name, counts, color in series:
        if counts:
            figure.add_bar(name=name, x=dates, y=[counts.get(day, 0) for day in dates], marker_color=color)
    figure.update_xaxes(title_text="Active days (UTC)", type="category", tickvals=dates,
                        ticktext=[date_label(day + "T00:00:00+00:00")[:11] for day in dates])
    figure.update_yaxes(title_text="Count", rangemode="tozero", dtick=1)
    chart(figure, height=height, legend_above=len(figure.data) > 1)


def overview(connection, origin: str) -> None:
    st.html(
        '<section class="ops-hero"><div><span class="ops-eyebrow">Evidence-first investigation</span>'
        '<h2>One suspicious message can reveal a wider pattern.</h2>'
        '<p>Analyze the message, extract indicators with their roles, then follow shared evidence '
        'across reports to find candidate campaigns — with uncertainty kept visible.</p></div>'
        '<ol class="ops-flow"><li><b>1</b><span>Analyze</span></li><li><b>2</b><span>Verify</span></li>'
        '<li><b>3</b><span>Investigate</span></li><li><b>4</b><span>Discover</span></li></ol></section>'
    )
    graph = build_evidence_graph(connection, data_origin=origin)
    summary = graph_summary(graph)
    types = summary["indicator_types"]
    campaigns = discover_campaigns(graph)
    _metric_cards([
        ("Stored reports", summary["report_count"]), ("Candidate campaigns", len(campaigns)),
        ("Distinct indicators", sum(types.values())),
        ("Strongly linked reports", sum(group["report_count"] for group in campaigns)),
    ])
    actions = (
        ("Open fictional scenario" if origin == "synthetic" else "Analyze a report", "analyze"),
        ("Verify an identifier", "verify"), ("Open investigation graph", "investigate"),
        ("Explore candidate campaigns", "campaign"),
    )
    for column, (title, section) in zip(st.columns(4, gap="small"), actions, strict=True):
        column.button(title, width="stretch", type="primary" if section == "analyze" else "secondary",
                      on_click=navigate, args=(section,))
    if not summary["report_count"]:
        st.info("This workspace is empty. Use Scam Analyzer to record an incident.")
        return
    activity, queue = st.columns((1.65, 1), gap="small")
    with activity.container(border=True, key="ops_panel_reporting"):
        section_heading("Recent reporting activity", "Last 21 active days")
        _activity_lines(dict(list(summary["daily_counts"].items())[-21:]))
    with queue.container(border=True, key="ops_panel_queue"):
        section_heading("Recent reports", "Newest first")
        recent = sorted(
            ((node[1], attrs.get("reported_at") or "") for node, attrs in graph.nodes(data=True)
             if node[0] == "report"),
            key=lambda item: (item[1], item[0]), reverse=True,
        )[:4]
        for report_id, timestamp in recent:
            entry, action = st.columns((3.5, 1), gap="small", vertical_alignment="center")
            with entry:
                st.html(f'<div class="ops-case-row"><strong title="{escape(report_id)}">{escape(report_id)}</strong>'
                        f'<small>{escape(date_label(timestamp)[:11])}</small></div>')
            action.button("Open", key=f"overview_open_{report_id}", on_click=navigate, args=("investigate", origin),
                          kwargs={"graph_from": report_id, "graph_to": None, "graph_weak": False})
    distribution, grouping = st.columns((1.65, 1), gap="small")
    with distribution.container(border=True, key="ops_panel_distribution"):
        section_heading("Indicator distribution", "Distinct stored values")
        if types:
            rows = sorted(types.items(), key=lambda item: (item[1], item[0]))
            chart(go.Figure(go.Bar(x=[v for _, v in rows], y=[label(k) for k, _ in rows],
                                   orientation="h", marker_color=BLUE)), height=205)
        else:
            st.info("No indicators have been extracted.")
    with grouping.container(border=True, key="ops_panel_grouping"):
        section_heading("Candidate campaigns", "Strong evidence only")
        if not campaigns:
            st.info("No eligible groups in this workspace.")
        for index, campaign in enumerate(campaigns[:3], 1):
            name, action = st.columns((3.5, 1), gap="small", vertical_alignment="center")
            with name:
                kinds = ", ".join(label(kind) for kind in campaign["shared_evidence_types"])
                st.html(f'<div class="ops-campaign-row"><strong>Candidate {index:02d}</strong>'
                        f'<small>{campaign["report_count"]} reports · {escape(kinds)}</small></div>')
            action.button("View", key=f"overview_group_{index}", on_click=navigate, args=("campaign", origin),
                          kwargs={"campaign_handoff": campaign["report_ids"][0]})


def _report_form(origin: str) -> dict | None:
    prefix = f"{origin}_form_"
    example_key = f"{origin}_example"

    def load_example():
        for field, value in FICTIONAL_EXAMPLES[st.session_state[example_key]].items():
            st.session_state[prefix + field] = value

    if origin == "synthetic":
        example, action = st.columns((1, 1), gap="small", vertical_alignment="bottom")
        example.selectbox("Fictional example", list(FICTIONAL_EXAMPLES), key=example_key)
        action.button("Load fictional scenario", on_click=load_example)
    with st.form("submission_" + origin, border=False):
        message = st.text_area("Suspicious message", key=prefix + "original_message", max_chars=MAX_MESSAGE_CHARS,
                               height=105, placeholder="Paste the message as received")
        url = st.text_input("Suspicious URL", key=prefix + "submitted_url", max_chars=MAX_URL_CHARS + 8,
                            placeholder="URL text for passive analysis")
        description = st.text_area("Incident description", key=prefix + "incident_description",
                                   max_chars=MAX_EVIDENCE_CHARS, height=75)
        platform = st.selectbox("Source platform", PLATFORMS, key=prefix + "source_platform")
        if st.form_submit_button("Preview analysis", type="primary"):
            return {
                "original_message": message or None, "submitted_url": url or None,
                "incident_description": description or None,
                "source_platform": None if platform == "Unspecified" else platform,
            }
    return None


def _similarities(connection, origin: str, report_id: str | None) -> None:
    if not report_id:
        st.info("Save the report to search its workspace history.")
        return
    result = find_similar_reports(connection, report_id, data_origin=origin)
    if result["status"] != "ok":
        st.info("Historical similarity requires a stored message.")
        return
    tabs = st.tabs(("Exact duplicates", "Masked templates", "Word cosine", "Character cosine"))
    keys = ("exact_duplicates", "template_matches", "word_matches", "character_matches")
    for tab, key in zip(tabs, keys, strict=True):
        with tab:
            rows = [
                {"Report": row["report_id"], "Reported": date_label(row["reported_at"]),
                 **({"Cosine similarity": round(row["cosine_similarity"], 4)} if "cosine_similarity" in row else {})}
                for row in result[key]
            ]
            if rows:
                st.dataframe(rows, hide_index=True)
            else:
                st.info("No matches for this view.")
    st.caption("Cosine similarity measures wording resemblance. Related wording alone cannot establish a shared incident.")


def _related(connection, origin: str, report_id: str | None) -> None:
    if not report_id:
        st.info("Save the report to look for shared investigation evidence.")
        return
    graph = build_evidence_graph(connection, data_origin=origin)
    anchor = report_node(report_id)
    neighbors = {
        report[1] for indicator in graph.neighbors(anchor)
        for report in graph.neighbors(indicator) if report != anchor
    }
    matches = [
        (other, link) for other in sorted(neighbors)
        for link in direct_relationships(graph, report_id, other, include_weak=True)
    ]
    if not matches:
        st.info("There is no eligible shared indicator for this report yet.")
        return
    matches.sort(key=lambda pair: (pair[1]["traversal_cost"], pair[0]))
    st.dataframe([
        {"Report": other, "Evidence": label(link["indicator_type"]), "Strength": label(link["strength"]),
         "Evidence occurrences": sum(len(side["evidence"]) for side in link["evidence_sides"])}
        for other, link in matches[:20]
    ], hide_index=True)
    if len(matches) > 20:
        st.caption("Showing the first 20 links by traversal cost.")
    target, link = matches[0]
    st.button("Investigate strongest link", type="primary", on_click=navigate, args=("investigate", origin),
              kwargs={"graph_from": report_id, "graph_to": target, "graph_weak": link["strength"] == "weak"})


def _verify_saved_evidence(connection, origin: str, report_id: str) -> None:
    choices = lookup_choices(connection, origin, report_id)
    if choices:
        occurrence = st.selectbox("Indicator to verify", list(choices), format_func=choices.__getitem__,
                                  key=f"{origin}_analyzer_occurrence_{report_id}")
        st.button("Look up this indicator", on_click=navigate, args=("verify", origin),
                  kwargs={"lookup_handoff": (report_id, occurrence), "lookup_mode": "Historical lookup"})


def analyze_and_report(connection, origin: str) -> None:
    inputs, findings = st.columns((0.95, 1.65), gap="small")
    state_key = f"{origin}_draft"
    with inputs.container(border=True, key="ops_panel_intake"):
        section_heading("Add evidence", "Step 1")
        draft = st.session_state.get(state_key)
        fields = None if draft and "fields" not in draft else _report_form(origin)
        if fields is not None:
            st.session_state.pop(state_key, None)
            try:
                with st.spinner("Analyzing locally…"):
                    preview = preview_report(fields, origin)
                prefix = "SYNTH-" if origin == "synthetic" else "RPT-"
                st.session_state[state_key] = {"report_id": prefix + uuid4().hex, "fields": fields, "preview": preview}
            except (TypeError, ValueError):
                st.error("Enter at least one valid evidence field and keep the input within the displayed limits.")
        draft = st.session_state.get(state_key)
        if draft and "fields" in draft and st.button("Save report", type="primary"):
            try:
                with st.spinner("Saving this incident…"):
                    save_draft(connection, draft["fields"], origin, draft["report_id"])
                del draft["fields"]
                st.rerun()
            except (TypeError, ValueError, SQLiteError):
                st.error("The report could not be saved. Check the evidence and retry this draft.")
        if draft and "fields" not in draft:
            st.success("Report saved")
            st.text(draft["report_id"])
            st.button("Analyze another incident", on_click=st.session_state.pop, args=(state_key, None))
    with findings.container(border=True, key="ops_panel_findings"):
        section_heading("Review findings", "Step 2")
        if not draft:
            st.info("Preview a report to see classification, contextual observations, and indicators.")
            return
        report_id = draft["report_id"] if "fields" not in draft else None
        result = draft["preview"]
        sections = st.tabs(("Assessment", "Extracted evidence", "History & links"))
        with sections[0]:
            assessment = result["message"]
            message_card, url_card = st.columns(2, gap="small")
            with message_card:
                if not assessment:
                    observation("Message classification", "No message provided")
                elif assessment["status"] == "ok":
                    observation("Message classification", label(assessment["label"]), "Corpus label")
                    st.caption("This label does not estimate the probability of a scam.")
                else:
                    observation("Message classification", "Abstained",
                                label(assessment["reason"] or "Model unavailable"), tone="caution")
                    st.warning("Message classifier abstained. Contextual observations may still be available.")
            url = result["url"]
            with url_card:
                if not url:
                    observation("URL intelligence", "No URL provided")
                elif not url["valid"]:
                    observation("URL intelligence", "Could not parse URL", "Classifier abstained", tone="caution")
                else:
                    with st.container(key="ops_url_status"):
                        st.metric("URL classification", label(url["status"]))
                    if url["reason"] == "url_deployment_abstained":
                        st.caption("The locked validation gate did not approve a model for deployment.")
            assessment = result["message"] or {"categories": [], "tactics": []}
            section_heading("Social engineering observations")
            for heading, key in (("Category", "categories"), ("Tactic", "tactics")):
                if assessment[key]:
                    for item in assessment[key]:
                        observation(heading, item["Observation"], f"{item['Rule']} · Chars {item['Message spans']}")
                else:
                    st.caption(f"No {heading.lower()} rule matched.")
            if assessment.get("scores"):
                with st.expander("Technical model details"):
                    st.text(assessment["model_id"])
                    st.caption("Uncalibrated model outputs for corpus labels.")
                    st.dataframe([{"Class": label(key), "Raw model score": score}
                                  for key, score in assessment["scores"].items()], hide_index=True)
            if url and url["valid"]:
                section_heading("URL intelligence", "Passive parsing")
                st.caption(f"Scheme: {url['scheme'] or 'Unspecified'} · Subdomains: {url['subdomains']}")
                if url["observations"]:
                    for item in url["observations"]:
                        observation("Structural observation", label(item))
                else:
                    st.caption("No structural observation matched.")
                st.caption("Passive parsing only. The address was never opened.")
        with sections[1]:
            st.markdown("**Extracted indicators**")
            if result["indicators"]:
                st.dataframe(result["indicators"], hide_index=True)
                st.caption("Identifier values are masked. Field and character offsets locate the stored evidence.")
            else:
                st.info("No indicator was extracted.")
            if report_id:
                _verify_saved_evidence(connection, origin, report_id)
        with sections[2]:
            st.markdown("**Related investigation evidence**")
            _related(connection, origin, report_id)
            st.markdown("**Historical similarities**")
            _similarities(connection, origin, report_id)


def intelligence_explorer(connection, origin: str) -> None:
    mode_key = f"{origin}_lookup_mode"
    type_key = f"{origin}_lookup_type"
    value_key = f"{origin}_lookup_value"
    form_key = f"{origin}_lookup_result"
    handoff = st.session_state.pop(f"{origin}_lookup_handoff", None)
    if handoff:
        linked = lookup_saved_indicator(connection, origin, *handoff)
        if linked is not None:
            indicator, result = linked
            st.session_state[type_key] = indicator
            st.session_state[form_key] = ("Historical lookup", indicator, result, handoff[0])
    previous = st.session_state.get(form_key)
    if previous and mode_key not in st.session_state:
        st.session_state[mode_key] = previous[0]
    inputs, results = st.columns((1, 1.85), gap="small")
    with inputs.container(border=True, key="ops_panel_lookup"):
        section_heading("Identifier lookup")
        method = st.radio("Lookup mode", ("Historical lookup", "Pre-payment check"), horizontal=False, key=mode_key)
        kinds = {name: kind for kind, name in LOOKUP_LABELS.items()
                 if method == "Historical lookup" or kind in {"phone", "payment_id", "url"}}
        if st.session_state.get(type_key) not in kinds:
            st.session_state[type_key] = previous[1] if previous and previous[1] in kinds else next(iter(kinds))
        indicator = st.selectbox("Identifier type", list(kinds), key=type_key)
        if origin == "synthetic":
            samples = {"phone": "TEST-SUPPORT-001", "payment_id": "PAYMENT_ID_001",
                       "url": "https://jobs.example/apply", "email": "support@example.org",
                       "hostname": "jobs.example", "registered_domain": "example.org"}

            def load_sample():
                st.session_state[value_key] = samples[kinds[indicator]]

            st.button("Load fictional identifier", on_click=load_sample)
        with st.form(f"{origin}_{method}", clear_on_submit=True, border=False):
            value = st.text_input("Identifier value", max_chars=8200, type="password", key=value_key)
            checked = st.form_submit_button("Search evidence", type="primary")
    if checked:
        with st.spinner("Searching the local workspace…"):
            lookup = (pre_payment_check(connection, kinds[indicator], value, include_synthetic=origin == "synthetic")
                      if method == "Pre-payment check"
                      else search_indicator(connection, kinds[indicator], value, data_origin=origin,
                                            synthetic_mode=origin == "synthetic"))
        st.session_state[form_key] = (method, indicator, lookup, None)
    with results.container(border=True, key="ops_panel_lookup_results"):
        section_heading("Evidence results", "Current workspace")
        st.caption("Matches reflect past allegations. An identifier with no recorded match can still be unsafe.")
        saved = st.session_state.get(form_key)
        if not saved or saved[0] != method:
            st.info("Search for an identifier to review matching reports and evidence.")
            return
        _, searched_type, lookup, source_report = saved
        history = lookup["history"]
        if method == "Pre-payment check":
            st.info("Before paying, confirm the recipient and payment instructions through an independently trusted channel.")
        if history is None:
            st.warning("Enter a valid identifier for the selected type.")
        elif not history["distinct_report_count"]:
            st.info("No historical matches in this workspace.")
        else:
            _metric_cards([
                ("Matching reports", history["distinct_report_count"]), ("Occurrences", history["occurrence_count"]),
                ("Reports with flagged roles", history["suspicious_role_report_count"]),
            ])
            if source_report:
                st.caption("Results include the report used to start this lookup.")
            st.subheader(f"{searched_type} matches")
            evidence = [
                {**evidence_reference(item, report["report_id"]), "Review status": label(report["verification_status"])}
                for report in history["reports"] for item in report["occurrences"]
            ]
            options = [row["report_id"] for row in history["reports"]]
            if source_report in options and len(options) > 1:
                options.remove(source_report)
            report, action = st.columns((1.6, 1), gap="small", vertical_alignment="bottom")
            selected = report.selectbox("Matching report to open", options, key=f"{origin}_lookup_report")
            action.button("Open matching report", on_click=navigate, args=("investigate", origin),
                          kwargs={"graph_from": source_report or selected,
                                  "graph_to": selected if source_report else None, "graph_weak": False})
            st.dataframe([{key: row[key] for key in ("Report", "Occurrence", "Type", "Role", "Review status")}
                          for row in evidence], hide_index=True)
            with st.expander("Evidence locations and rules"):
                st.dataframe(evidence, hide_index=True)
            if history["truncated"]:
                st.caption("The evidence table shows the most recent matching reports.")


def _link_evidence(links: list[dict]) -> None:
    for link in links:
        left, right = link["reports"]
        # Report IDs are opaque references, not user-authored evidence text.
        with st.expander(f"{left} → {right} · {label(link['indicator_type'])} · {label(link['strength'])}"):
            st.dataframe([
                evidence_reference(item, side["report_id"], indicator_type=link["indicator_type"])
                for side in link["evidence_sides"]
                for item in side["evidence"]
            ], hide_index=True)
            st.caption("The role and field offsets refer to the stored occurrence on each side.")


def investigation_graph(connection, origin: str) -> None:
    with st.spinner("Building the evidence graph from SQLite…"):
        graph = build_evidence_graph(connection, data_origin=origin)
    ids = [node[1] for node in graph if node[0] == "report"]
    if not ids:
        st.info("Save a report to start an investigation graph.")
        return
    context_key = f"{origin}_graph_context"
    defaults = (ids[0], ids[min(1, len(ids) - 1)], False)
    remembered = st.session_state.get(context_key, defaults)
    for setting, stored, default in zip(("graph_from", "graph_to"), remembered, defaults):
        key = f"{origin}_{setting}"
        current = st.session_state.get(key, stored)
        if key not in st.session_state or current not in ids:
            st.session_state[key] = current if current in ids else default
    weak_key = f"{origin}_graph_weak"
    if weak_key not in st.session_state:
        st.session_state[weak_key] = remembered[2]
    display_labels = investigation_report_labels(graph)

    def display_report(report_id: str) -> str:
        return display_labels[report_node(report_id)]

    fields = st.columns((1, 1, 0.8), gap="small", vertical_alignment="bottom")
    with fields[0]:
        source = st.selectbox("From report", ids, key=f"{origin}_graph_from", format_func=display_report)
    with fields[1]:
        end = st.selectbox("To report", ids, key=f"{origin}_graph_to", format_func=display_report)
    with fields[2]:
        include_weak = st.checkbox("Allow weak evidence in path", key=f"{origin}_graph_weak")
    st.session_state[context_key] = (source, end, include_weak)
    canvas, assistant = st.tabs(("Evidence graph", "Investigation report"))
    with canvas:
        _graph_panel(graph, origin, source, end, include_weak, display_labels)
    with assistant:
        _assistant_panel(connection, origin, source, end, include_weak)


def _graph_panel(graph, origin: str, source: str, end: str, include_weak: bool, display_labels: dict) -> None:
    path = explain_path(graph, source, end, include_weak=include_weak)
    direct = direct_relationships(graph, source, end, include_weak=include_weak)
    focus = st.toggle("Show selected path only", value=path["status"] == "ok", disabled=path["status"] != "ok")
    visible = graph
    route_edges = []
    for step in path["hops"]:
        indicator = ("indicator", step["indicator_id"])
        left, right = map(report_node, step["reports"])
        route_edges.extend(((left, indicator), (indicator, right)))
    if focus and route_edges:
        visible = graph.edge_subgraph(route_edges)
    if path["status"] == "same_report":
        st.info("Choose two different reports to investigate a relationship.")
    elif path["status"] != "ok":
        st.info("No eligible path connects these reports under the current evidence filter.")
    with st.container(key="ops_investigation_canvas"):
        st.iframe(render_graph_html(visible, highlighted_edges=route_edges, compact=True, path=path,
                                   display_labels=display_labels, endpoints=(source, end)), height=480,
                  alt="Offline interactive report and indicator graph with evidence details")
    if path["hops"]:
        _metric_cards([
            ("Relationship", label(path["relationship"])), ("Evidence strength", label(path["strength"])),
            ("Hops", len(path["hops"])), ("Traversal cost", path["traversal_cost"]),
        ])
        st.subheader("Supporting path evidence")
        st.text(f"From {display_labels[report_node(source)]} → To {display_labels[report_node(end)]}")
        _link_evidence(path["hops"])
        if direct and path["relationship"] == "indirect":
            st.markdown("**Other direct evidence**")
            _link_evidence(direct)
        elif len(direct) > 1:
            st.markdown("**Other direct evidence**")
            _link_evidence([link for link in direct if link["indicator_id"] != path["hops"][0]["indicator_id"]])
    st.button("Find campaigns for this report", on_click=navigate, args=("campaign", origin),
              kwargs={"campaign_handoff": source})


def _assistant_panel(connection, origin: str, source: str, end: str, include_weak: bool) -> None:
    st.subheader("Investigation assistant")
    st.caption("Deterministic offline mode · Read-only evidence tools")
    assistant_key = f"{origin}_assistant_report"
    if st.button("Investigate selected report", type="primary", key=f"{origin}_run_assistant"):
        try:
            with st.spinner("Running bounded read-only investigation tools…"):
                st.session_state[assistant_key] = (
                    (source, end, include_weak),
                    investigate_report(
                        connection,
                        source,
                        data_origin=origin,
                        target_report_id=end if end != source else "",
                        include_weak=include_weak,
                    ),
                )
        except (ValueError, SQLiteError):
            st.error("The investigation assistant could not complete for this report.")
    saved_assistant = st.session_state.get(assistant_key)
    if saved_assistant and saved_assistant[0] == (source, end, include_weak):
        finding = saved_assistant[1]
        st.markdown("**Case summary**")
        st.text(finding["summary"])
        st.markdown("**Prevention guidance**")
        for item in finding["prevention_guidance"]:
            st.text(item)
        if finding["supporting_evidence"]:
            st.markdown("**Supporting evidence**")
            tools = {
                "analyze_message": "Message assessment", "analyze_url": "Passive URL observations",
                "extract_indicators": "Extracted indicators", "lookup_indicator": "Historical matches",
                "find_similar_reports": "Similar wording", "investigate_path": "Graph relationship",
                "inspect_campaign": "Candidate campaign",
            }
            for row in finding["supporting_evidence"]:
                with st.expander(f"{row['ref']} · {tools.get(row['tool'], label(row['tool']))}"):
                    st.text(row["summary"])
        if finding["related_reports"]:
            st.markdown("**Related reports in workspace**")
            st.text(", ".join(finding["related_reports"]))
        with st.expander("Uncertainty and limitations"):
            for item in finding["uncertainty_and_limitations"]:
                st.text(item)
        with st.expander("Tool execution trace (redacted)"):
            st.dataframe(finding["trace"], hide_index=True)


def campaign_discovery(connection, origin: str) -> None:
    st.caption("Candidate groups share eligible strong evidence. Shared evidence alone cannot establish common ownership.")
    graph = build_evidence_graph(connection, data_origin=origin)
    campaigns = discover_campaigns(graph)
    if not campaigns:
        st.info("No reports in this workspace share eligible strong evidence.")
        return
    _metric_cards([("Candidate campaigns", len(campaigns)), ("Reports in candidates", sum(
        item["report_count"] for item in campaigns
    ))])
    candidate_key = f"{origin}_candidate"
    handoff = st.session_state.pop(f"{origin}_campaign_handoff", None)
    if handoff:
        match = next((i for i, group in enumerate(campaigns) if handoff in group["report_ids"]), None)
        if match is None:
            st.info("The selected report does not belong to an eligible candidate group.")
        else:
            st.session_state[candidate_key] = match
    index = st.session_state.get(candidate_key, 0)
    if index not in range(len(campaigns)):
        index = 0
    candidate = campaigns[index]
    directory, detail = st.columns((1, 2.25), gap="small")
    with directory.container(border=True, key="ops_panel_candidate_list"):
        section_heading("Candidate groups")
        for position, group in enumerate(campaigns):
            with st.container(key=f"ops_candidate_{position}"):
                st.button(f"Candidate {position + 1:02d} · {group['report_count']} reports",
                          type="primary" if position == index else "secondary", width="stretch",
                          on_click=st.session_state.update, kwargs={candidate_key: position},
                          key=f"{origin}_campaign_card_{position}")
                st.caption(", ".join(label(kind) for kind in group["shared_evidence_types"]))
    reports, incidents = candidate["reporting_activity"], candidate["incident_activity"]
    with detail.container(border=True, key="ops_panel_candidate_detail"):
        section_heading(f"Candidate {index + 1:02d}", f"{candidate['report_count']} reports")
        st.caption(candidate["explanation"])
        members, action = st.columns((2, 1), vertical_alignment="bottom")
        selected = members.selectbox("Report in this candidate", candidate["report_ids"],
                                     key=f"{origin}_candidate_report_{index}")
        other = next(report_id for report_id in candidate["report_ids"] if report_id != selected)
        action.button("Investigate report", on_click=navigate, args=("investigate", origin),
                      kwargs={"graph_from": selected, "graph_to": other, "graph_weak": False})
        section_heading("Temporal activity")
        st.caption(f"Reported {date_label(reports['first_at'])} to {date_label(reports['last_at'])} · "
                   f"Missing or invalid incident dates: {incidents['missing_or_invalid_count']}")
        _activity_lines(reports["daily_counts_utc"], incidents["daily_counts_utc"], height=220)
        section_heading("Connected indicators")
        st.caption("Coverage counts distinct linked reports. Text clusters are shown in Model Performance.")
        for indicator in candidate["shared_indicators"]:
            with st.expander(f"{label(indicator['indicator_type'])} · #{indicator['indicator_id']} · "
                             f"{indicator['connected_report_count']} reports"):
                st.caption(f"Report coverage: {indicator['connected_report_count']} of {candidate['report_count']} "
                           f"({indicator['degree_centrality']:.0%}).")
                st.dataframe([
                    evidence_reference(item, side["report_id"], indicator_type=indicator["indicator_type"])
                    for side in indicator["evidence_by_report"]
                    for item in side["occurrences"]
                ], hide_index=True)
