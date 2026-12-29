"""Entry point for the locally served Streamlit application."""

from contextlib import closing
import os
from pathlib import Path
from sqlite3 import Error as SQLiteError

import streamlit as st

from src.ui.components import navigation_label, workspace_brand, workspace_header
from src.ui.evaluation import evaluation_laboratory
from src.ui.pages import analyze_and_report, campaign_discovery, intelligence_explorer, investigation_graph, overview
from src.ui.presentation import PAGES
from src.ui.workspace import open_workspace

LIVE_PAGES = {
    "overview": overview,
    "analyze": analyze_and_report,
    "verify": intelligence_explorer,
    "investigate": investigation_graph,
    "campaign": campaign_discovery,
}
LOCAL_ADDRESSES = {"127.0.0.1", "::1", "localhost"}
THEME = Path(__file__).resolve().parent / "src/ui/theme.css"


def main() -> None:
    st.set_page_config(page_title="ScamGraph BD", layout="wide", initial_sidebar_state="expanded")
    st.html(THEME)
    server_local = st.get_option("server.address") in LOCAL_ADDRESSES
    real_enabled = os.environ.get("SCAMGRAPH_ENABLE_REAL") == "1" and server_local
    with st.sidebar:
        workspace_brand()
        if real_enabled:
            workspace = st.selectbox("Workspace", ("Fictional demo", "Local real evidence"))
        else:
            workspace = "Fictional demo"
        page = st.radio("Navigation", list(PAGES), format_func=navigation_label,
                        key="navigation", label_visibility="collapsed")
        st.html('<div class="ops-sidebar-footer"><span aria-hidden="true"></span> Local processing</div>')
    origin = "synthetic" if workspace == "Fictional demo" else "real"
    if page == "evaluate":
        workspace_header(origin, page)
        evaluation_laboratory()
        return
    try:
        with st.spinner("Opening the local workspace…"):
            connection = open_workspace(origin)
    except (OSError, SQLiteError, ValueError):
        workspace_header(origin, page)
        st.error("The local workspace could not be opened. Check that its database is writable and uses the correct origin.")
        return
    with closing(connection):
        workspace_header(origin, page, connected=True)
        LIVE_PAGES[page](connection, origin)


if __name__ == "__main__":
    main()
