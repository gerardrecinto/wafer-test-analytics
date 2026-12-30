"""REST API. Also serves the web UI from docs/."""
import logging
import os
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, llm, nlq, queries

DOCS = Path(__file__).parent.parent / "docs"
log = logging.getLogger("wafertest")


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=nlq.MAX_LEN)


def create_app(path=None):
    path = Path(path or os.environ.get("WAFER_DB", "wafer.db"))
    if not path.exists():
        db.build(path)
    with closing(db.connect_readonly(path)) as con:
        info = queries.meta(con)
    app = FastAPI(title="wafer-test-analytics (synthetic data)")

    def run(intent, **params):
        # One connection per query. Sharing one across worker threads deadlocks:
        # SQLite holds its mutex while the authorizer callback waits for the GIL.
        try:
            with closing(db.connect_readonly(path)) as con:
                return queries.run(con, intent, params, info)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e

    @app.get("/api/meta")
    def get_meta():
        return info

    @app.get("/api/yield")
    def get_yield(lot: str | None = None, product: str | None = None, tester: str | None = None):
        return run("yield", lot=lot, product=product, tester=tester)

    @app.get("/api/pareto")
    def get_pareto(lot: str | None = None, wafer: int | None = None,
                   product: str | None = None, tester: str | None = None):
        return run("pareto", lot=lot, wafer=wafer, product=product, tester=tester)

    @app.get("/api/drift")
    def get_drift(param: str = "iddq", product: str | None = None, tester: str | None = None):
        return run("drift", param=param, product=product, tester=tester)

    @app.post("/api/ask")
    def ask(q: Question):
        note = None
        source = None
        if llm.configured():
            try:
                intent, params = llm.parse(q.question, info)
                source = "llm:" + os.environ["WAFER_LLM_MODEL"]
            except Exception as e:  # network, bad JSON, failed allowlist
                log.warning("llm adapter rejected: %s", type(e).__name__)
                note = "model reply was unavailable or rejected, used rules"
        if source is None:
            try:
                intent, params = nlq.parse(q.question, info)
            except ValueError as e:
                raise HTTPException(422, str(e)) from e
            source = "rules"
        return {**run(intent, **params), "source": source, "note": note}

    @app.get("/config.js")
    def config():
        return Response("window.WAFER_API = true;\n", media_type="text/javascript")

    app.mount("/", StaticFiles(directory=DOCS, html=True), name="web")
    return app
