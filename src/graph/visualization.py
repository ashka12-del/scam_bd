"""Build a masked, self-contained PyVis investigation view."""

from html import escape
from importlib.resources import files
import json
from pathlib import Path
import re

import networkx as nx
from pyvis.network import Network

_TYPES = {
    "payment_id": "Payment ID", "phone": "Phone", "url": "Full URL", "email": "Email address",
    "social_handle": "Social handle", "hostname": "Hostname", "registered_domain": "Registered domain",
}
_ORIGIN = {"real": "Real reports", "curated": "Curated reports", "synthetic": "Fictional reports"}
_VERIFICATION = {
    "unverified": "Unverified", "unverified_synthetic_fixture": "Unverified fictional fixture",
    "under_review": "Under review", "verified": "Evidence reviewed", "disputed": "Disputed", "rejected": "Rejected",
}
_STRENGTH = {"strong": "Strong evidence link", "weak": "Weak evidence link"}
_PALETTE = {
    "report": ("#143846", "#75dcf7"),
    "payment_id": ("#3b3021", "#efc783"),
    "url": ("#143b36", "#5eddbb"),
    "hostname": ("#243447", "#92b5df"),
    "registered_domain": ("#243447", "#92b5df"),
    "phone": ("#302b49", "#c3abea"),
}
_DISPLAY_ROLES = {
    "requested_payment_receiver": "Requested payment receiver",
    "reported_caller": "Reported caller",
    "suspicious_link": "Link in reported action",
    "reported_sender_email": "Reported sender email",
    "impersonated_seller_handle": "Reported seller impersonation",
    "impersonated_support_handle": "Reported support impersonation",
}


def _script_data(value) -> str:
    """Keep JSON text inside its script element, even if a future label changes."""
    return json.dumps(value, ensure_ascii=True).replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e")


def report_aliases(graph: nx.Graph) -> dict:
    reports = (node for node, metadata in graph.nodes(data=True) if metadata["bipartite"] == 0)
    return {node: f"Report {index:02}" for index, node in enumerate(reports, 1)}


def investigation_report_labels(graph: nx.Graph) -> dict:
    """Use recognizable fictional references and workspace-wide aliases for other reports."""
    labels = report_aliases(graph)
    if graph.graph.get("data_origin") == "synthetic":
        for node in labels:
            reference = node[1]
            if re.fullmatch(r"SYNTH-[0-9]{3}", reference):
                labels[node] = reference
            elif re.fullmatch(r"SYNTH-[0-9a-f]{32}", reference):
                labels[node] = f"SYNTH-…{reference[-8:]}"
    return labels


def render_graph_html(graph: nx.Graph, *, highlighted_edges=(), compact: bool = False,
                      path: dict | None = None, display_labels: dict | None = None,
                      endpoints: tuple[str, str] | None = None) -> str:
    """Draw eligible evidence using display aliases rather than report IDs or values."""
    network = Network(height="680px", width="100%", cdn_resources="in_line")
    aliases = {}
    counts = {"report": 0, "indicator": 0}
    labels = report_aliases(graph) if display_labels is None else display_labels
    markers = {}
    if endpoints:
        source, destination = endpoints
        markers = {source: "From", destination: "To"} if source != destination else {source: "Selected"}
    selected = {frozenset(pair) for pair in highlighted_edges}
    visible = [
        (left, right, edge) for left, right, edge in graph.edges(data=True)
        if edge["strength"] in _STRENGTH
    ]
    drawn_indicators = {node for a, b, _ in visible for node in (a, b) if graph.nodes[node]["bipartite"] == 1}
    for node, metadata in graph.nodes(data=True):
        is_report = metadata["bipartite"] == 0
        if not is_report and node not in drawn_indicators:
            continue
        group = "report" if is_report else "indicator"
        counts[group] += 1
        alias = f"{group}-{counts[group]}"
        aliases[node] = alias
        if is_report:
            label = labels[node]
            detail = _VERIFICATION.get(metadata.get("verification_status"), "Review status unavailable")
            marker = markers.get(node[1])
            if marker:
                label = f"{marker}\n{label}"
                detail = f"{marker} report · {detail}"
        else:
            label = f"{_TYPES.get(metadata['kind'], 'Indicator')} {counts[group]}"
            detail = "Masked indicator"
        fill, border = _PALETTE.get("report" if is_report else metadata["kind"], ("#2e2b40", "#bbabe2"))
        if is_report and node[1] in markers:
            fill, border = "#17473f", "#9ef2cd"
        network.add_node(alias, label=label, title=escape(detail), detail=detail,
                         shape="box" if is_report else "ellipse", borderWidth=2,
                         color={"background": fill, "border": border,
                                "highlight": {"background": fill, "border": "#eef8ff"}},
                         font={"color": "#f2f7ff", "size": 18 if display_labels is not None else 16,
                               "face": "system-ui"}, margin=9)
    for left, right, edge in visible:
        roles = {
            _DISPLAY_ROLES.get(item["contextual_role"], "URL-backed domain observation")
            for item in edge["eligible_evidence"]
        }
        detail = "<br>".join(escape(line) for line in [
            _STRENGTH[edge["strength"]], f"Traversal cost: {int(edge['traversal_cost'])}",
            f"Supporting occurrences: {len(edge['eligible_evidence'])}", *sorted(roles),
        ])
        strong = edge["strength"] == "strong"
        on_path = frozenset((left, right)) in selected
        references = sorted({int(item["occurrence_id"]) for item in edge["eligible_evidence"]})
        network.add_edge(aliases[left], aliases[right], title=detail, dashes=not strong,
                         evidence={"strength": _STRENGTH[edge["strength"]], "roles": sorted(roles),
                                   "references": references},
                         width=(4 if on_path else 2) if strong else (3 if on_path else 1),
                         color={"color": "#66e9fb" if on_path else ("#53bda8" if strong else "#8292a8"),
                                "highlight": "#f0fbff"})

    # The default PyVis template includes external Bootstrap assets even in
    # inline mode. Embed only the installed PyVis visualization assets.
    assets = files("pyvis").joinpath("templates", "lib", "vis-9.1.2")
    script = assets.joinpath("vis-network.min.js").read_text(encoding="utf-8")
    style = assets.joinpath("vis-network.css").read_text(encoding="utf-8")
    if re.search(r"</script", script, re.I) or re.search(r"</style", style, re.I):
        raise ValueError("Installed PyVis assets cannot be embedded safely.")
    origin = escape(_ORIGIN.get(graph.graph.get("data_origin"), "Origin unavailable"))
    heading = "" if compact else (
        f"<h1>ScamGraph BD evidence view</h1><p>{origin} · Masked indicators · "
        "Solid lines are strong and dashed lines are weak.</p>"
    )
    compact_class = "compact" if compact else "standalone"
    if compact and display_labels is not None:
        compact_class += " investigation"
    steps = []
    if path and path["status"] == "ok":
        for step in path["hops"]:
            steps.append({
                "reports": [labels[("report", rid)] for rid in step["reports"]],
                "kind": _TYPES.get(step["indicator_type"], "Indicator"),
                "strength": _STRENGTH[step["strength"]],
                "references": sorted({int(item["occurrence_id"]) for side in step["evidence_sides"]
                                      for item in side["evidence"]}),
            })
    payload = _script_data({"nodes": network.nodes, "edges": network.edges, "steps": steps,
                            "pathStrength": _STRENGTH.get(path["strength"], "") if steps else "",
                            "relationship": {"direct": "Direct", "indirect": "Indirect"}.get(
                                path["relationship"], "") if steps else ""})
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
  <title>ScamGraph BD evidence view</title>
  <style>{style}</style>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 1rem; color: #dbe6f3; background: #101e2e; }}
    body.compact {{ margin: 0; }}
    .tools {{ display: flex; align-items: center; gap: .4rem; min-height: 38px; padding: .2rem .65rem; font-size: .75rem; background: #111e2c; }}
    .tools strong {{ margin-right: auto; font-size: .8rem; }}
    button {{ color: #ecfbff; background: #172838; border: 1px solid #365168; border-radius: .3rem; padding: .3rem .6rem; cursor: pointer; }}
    button:hover {{ border-color: #72eaff; }}
    button:focus-visible {{ outline: 2px solid #72eaff; outline-offset: 2px; }}
    .workbench {{ display: grid; grid-template-columns: minmax(0, 1fr) clamp(185px, 29%, 320px);
      border: 1px solid #26394c; border-radius: 8px; overflow: hidden; }}
    #evidence-network {{ height: 65vh; background-color: #0a1420;
      background-image: radial-gradient(#24384a 1px, transparent 1px); background-size: 21px 21px; }}
    .compact #evidence-network {{ height: calc(100vh - 82px); box-sizing: border-box; }}
    .canvas {{ min-width: 0; }}
    .legend {{ display: flex; flex-wrap: wrap; gap: .38rem .72rem; padding: .5rem .65rem;
      background: #111e2c; color: #b5c6d7; font-size: .67rem; }}
    .legend span::before {{ content: ""; display: inline-block; vertical-align: .15em;
      margin-right: .3rem; width: .68rem; border-top: 2px solid var(--key, #75dcf7); }}
    .legend .weak::before {{ border-top-style: dashed; }}
    .inspector {{ border-left: 1px solid #26394c; padding: .76rem; color: #d9e6f1; background: #142131; overflow: auto; }}
    .compact .inspector {{ max-height: calc(100vh - 29px); box-sizing: border-box; }}
    .investigation .workbench {{ box-sizing: border-box; height: 100vh; }}
    .investigation .canvas {{ display: grid; grid-template-rows: auto minmax(0, 1fr) auto; min-height: 0; }}
    .investigation #evidence-network {{ min-height: 0; height: 100%; }}
    .investigation .inspector {{ min-height: 0; max-height: none; }}
    .inspector h2 {{ margin: 0 0 .64rem; font-size: .91rem; }}
    .inspector h3 {{ margin: 0 0 .3rem; font-size: .78rem; color: #9be7f5; }}
    .inspector p {{ margin: .28rem 0; font-size: .72rem; line-height: 1.45; overflow-wrap: anywhere; }}
    .inspector article {{ background: #0f1a28; border: 1px solid #2a3e52; border-radius: 6px;
      padding: .5rem .57rem; margin-top: .45rem; }}
    .inspector .refs {{ color: #a5bbd1; }}
    .inspector button {{ margin-top: .56rem; }}
    @media (max-width: 530px) {{
      .workbench {{ grid-template-columns: minmax(0, 1fr); }}
      .compact #evidence-network {{ height: 55vh; }}
      .compact .inspector {{ max-height: 28vh; border-top: 1px solid #26394c; }}
      .investigation .workbench {{ grid-template-rows: minmax(0, 1fr) minmax(0, .44fr); }}
      .investigation #evidence-network {{ height: 100%; }}
    }}
  </style>
</head>
<body class="{compact_class}">
  {heading}
  <div class="workbench">
    <div class="canvas">
      <div class="tools"><strong>Evidence network</strong>
        <span>{counts["report"]} report{"s" if counts["report"] != 1 else ""} ·
          {counts["indicator"]} indicator{"s" if counts["indicator"] != 1 else ""}</span>
        <button id="fit" type="button">Fit graph</button>
        <button id="zoom-in" type="button" aria-label="Zoom in">+</button>
        <button id="zoom-out" type="button" aria-label="Zoom out">−</button>
      </div>
      <div id="evidence-network" aria-label="Interactive report and indicator graph"></div>
      <div class="legend" aria-label="Graph legend">
        <span>Report</span><span style="--key:#efc783">Payment ID</span><span style="--key:#5eddbb">Full URL</span>
        <span style="--key:#92b5df">Domain / hostname</span><span style="--key:#c3abea">Other indicator</span>
        <span style="--key:#53bda8">Strong</span><span class="weak" style="--key:#8292a8">Weak</span>
        <span style="--key:#66e9fb">Highlighted path</span>
      </div>
    </div>
    <aside class="inspector" aria-label="Evidence details">
      <h2>Evidence details</h2><div id="selection" aria-live="polite"></div>
      <button id="path-details" type="button" hidden>Back to path</button>
    </aside>
  </div>
  <script>{script}</script>
  <script type="application/json" id="graph-data">{payload}</script>
  <script>
    const graph = JSON.parse(document.getElementById('graph-data').textContent);
    const nodes = new vis.DataSet(graph.nodes);
    const edges = new vis.DataSet(graph.edges);
    const canvas = document.getElementById('evidence-network');
    const investigation = document.body.classList.contains('investigation');
    const network = new vis.Network(canvas, {{
      nodes, edges
    }}, {{ layout: {{ randomSeed: 42 }}, interaction: {{ hover: true, keyboard: {{enabled: true, bindToWindow: false}} }},
      physics: {{ stabilization: {{ iterations: 160, fit: true }},
        ...(investigation ? {{ barnesHut: {{ springLength: 175, avoidOverlap: .7 }} }} : {{}}) }} }});
    const status = document.getElementById('selection');
    const back = document.getElementById('path-details');
    function append(parent, tag, value, className = '') {{
      const element = document.createElement(tag);
      element.textContent = value;
      element.className = className;
      parent.appendChild(element);
      return element;
    }}
    function card(title, lines, references = []) {{
      const item = append(status, 'article', '');
      append(item, 'h3', title);
      lines.forEach(line => append(item, 'p', line));
      if (references.length) {{
        append(item, 'p', 'Occurrences ' + references.map(ref => '#' + ref).join(', '), 'refs');
      }}
    }}
    function showPath() {{
      status.replaceChildren();
      back.hidden = true;
      if (!graph.steps.length) {{
        append(status, 'p', 'Select a report, indicator, or edge to inspect its evidence.');
        return;
      }}
      append(status, 'p', graph.relationship + ' relationship · ' + graph.pathStrength);
      graph.steps.forEach((step, index) => card(
        (index + 1) + '. ' + step.kind, [step.reports.join(' → '), step.strength], step.references
      ));
    }}
    showPath();
    const fit = () => {{
      if (nodes.length && canvas.clientWidth && canvas.clientHeight) network.fit({{animation: false}});
    }};
    if (investigation) {{
      let fitFrame = 0;
      const scheduleFit = () => {{
        cancelAnimationFrame(fitFrame);
        fitFrame = requestAnimationFrame(fit);
      }};
      new ResizeObserver(scheduleFit).observe(canvas);
      network.once('stabilized', scheduleFit);
      scheduleFit();
    }} else {{
      network.once('stabilized', fit);
    }}
    document.getElementById('fit').addEventListener('click', fit);
    for (const [id, factor] of [['zoom-in', 1.25], ['zoom-out', .8]]) {{
      document.getElementById(id).addEventListener('click', () => network.moveTo({{
        scale: Math.max(.12, Math.min(3, network.getScale() * factor))
      }}));
    }}
    back.addEventListener('click', () => {{ network.unselectAll(); showPath(); }});
    network.on('click', (event) => {{
      status.replaceChildren();
      back.hidden = false;
      if (event.nodes.length) {{
        const node = nodes.get(event.nodes[0]);
        const count = network.getConnectedNodes(node.id).length;
        card(node.label, [node.detail, count + (count === 1 ? ' connection' : ' connections')]);
        return;
      }}
      if (event.edges.length) {{
        const edge = edges.get(event.edges[0]);
        card(edge.evidence.strength, [nodes.get(edge.from).label + ' · ' + nodes.get(edge.to).label,
             ...edge.evidence.roles], edge.evidence.references);
        return;
      }}
      showPath();
    }});
  </script>
</body>
</html>
"""


def write_graph_html(graph: nx.Graph, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(render_graph_html(graph), encoding="utf-8")
    return destination
