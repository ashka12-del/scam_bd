"""Serve the compiled React page and two read-only routes from a local origin."""

from pathlib import Path
import sqlite3

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from src.api.overview import Overview, build_overview, fictional_snapshot, graph_preview
from src.graph.campaigns import discover_campaigns
from src.graph.visualization import render_graph_html

ROOT = Path(__file__).resolve().parents[2]
DEMO_DATABASE = ROOT / "data/demo/react-overview.sqlite3"


def create_app(database: Path = DEMO_DATABASE, *, serve_frontend: bool = True) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.get("/api/v1/overview")
    def overview(response: Response) -> Overview:
        response.headers["Cache-Control"] = "no-store"
        try:
            with fictional_snapshot(database) as graph:
                return build_overview(graph)
        except (sqlite3.Error, ValueError):
            raise HTTPException(status_code=503, detail="The fictional workspace is unavailable.") from None

    @app.get("/api/v1/overview/graph-preview", response_class=HTMLResponse)
    def overview_graph() -> Response:
        try:
            with fictional_snapshot(database) as graph:
                selection = graph_preview(graph, discover_campaigns(graph))
                if selection is None:
                    return Response(status_code=204, headers={"Cache-Control": "no-store"})
                _, selected_graph, edges, path = selection
                html = render_graph_html(selected_graph, highlighted_edges=edges, compact=True, path=path)
                return HTMLResponse(html, headers={"Cache-Control": "no-store"})
        except (sqlite3.Error, ValueError):
            raise HTTPException(status_code=503, detail="The fictional workspace is unavailable.") from None

    assets = ROOT / "frontend/dist"
    if serve_frontend and assets.is_dir():
        app.mount("/", StaticFiles(directory=assets, html=True), name="frontend")
    return app


app = create_app()
