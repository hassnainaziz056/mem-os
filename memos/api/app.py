"""REST API over the same rules as the MCP tools, for the dashboard.

Local only: it has no login, so `memos api` binds to 127.0.0.1 and must never
be exposed to a network. Interactive docs are served at /docs.

Errors are JSON {"error": "..."}:
    400  bad input (wrong type, too long, unknown action, malformed body)
    404  memory or task does not exist
    422  blocked: the text contains a private key
"""
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from memos import service
from memos.handoff.builder import DEFAULT_MAX_TOKENS, build_handoff_report
from memos.security import validation as v
from memos.storage.db import Store


class MemoryIn(BaseModel):
    type: str
    content: str
    source: str = "dashboard"
    confidence: str = "confirmed"
    supersedes: int | None = None


class TaskIn(BaseModel):
    content: str
    source: str = "dashboard"


class TaskPatch(BaseModel):
    status: str = "done"
    content: str | None = None


class SupersedeIn(BaseModel):
    new_id: int


class ReviewIn(BaseModel):
    action: str
    content: str | None = None


def _row(r) -> dict:
    return dict(r)


def _saved(r: service.SaveResult, response: Response) -> dict:
    response.status_code = 200 if r.duplicate else 201
    return {"id": r.id, "duplicate": r.duplicate, "redacted": r.redacted, "superseded": r.superseded}


def create_app(repo: str | Path) -> FastAPI:
    store = Store(repo)
    app = FastAPI(title="MEM-OS API", version="0.1.0",
                  description="Project memory shared across AI coding assistants.")
    app.add_middleware(  # the dashboard may run on its own local dev port
        CORSMiddleware,
        allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_methods=["*"], allow_headers=["*"],
    )

    @app.exception_handler(v.BlockedError)
    async def blocked(_: Request, e: v.BlockedError):
        return JSONResponse({"error": str(e)}, status_code=422)

    @app.exception_handler(v.NotFoundError)
    async def not_found(_: Request, e: v.NotFoundError):
        return JSONResponse({"error": str(e)}, status_code=404)

    @app.exception_handler(v.ValidationError)
    async def invalid(_: Request, e: v.ValidationError):
        return JSONResponse({"error": str(e)}, status_code=400)

    @app.exception_handler(RequestValidationError)
    async def malformed(_: Request, e: RequestValidationError):
        problems = "; ".join(f"{'.'.join(map(str, err['loc'][1:]))}: {err['msg']}" for err in e.errors())
        return JSONResponse({"error": f"Malformed request: {problems}"}, status_code=400)

    # ---- project ----------------------------------------------------------
    @app.get("/api/health")
    def health():
        return {"status": "ok", "project": store.repo.name, "repo": str(store.repo)}

    # ---- memories -----------------------------------------------------------
    @app.get("/api/memories")
    def list_memories(type: str | None = None, status: str = "active", confidence: str | None = None):
        """status=all returns every status (active, superseded, rejected, done)."""
        rows = store.list_memories(type=type, status=None if status == "all" else status, confidence=confidence)
        return [_row(r) for r in rows]

    @app.get("/api/memories/{id}")
    def get_memory(id: int):
        return _row(service.get_memory(store, id))

    @app.post("/api/memories", status_code=201)
    def save_memory(body: MemoryIn, response: Response):
        r = service.save_memory(store, body.type, body.content, body.source, body.confidence, body.supersedes)
        return _saved(r, response)

    @app.post("/api/memories/{old_id}/supersede")
    def supersede(old_id: int, body: SupersedeIn):
        service.supersede(store, old_id, body.new_id)
        return _row(service.get_memory(store, old_id))

    # ---- tasks --------------------------------------------------------------
    @app.post("/api/tasks", status_code=201)
    def add_task(body: TaskIn, response: Response):
        return _saved(service.add_task(store, body.content, body.source), response)

    @app.patch("/api/tasks/{id}")
    def update_task(id: int, body: TaskPatch):
        redacted = service.update_task(store, id, body.status, body.content)
        return {**_row(service.get_memory(store, id)), "redacted": redacted}

    # ---- review queue ---------------------------------------------------------
    @app.get("/api/review")
    def list_review():
        return [_row(r) for r in service.list_review(store)]

    @app.post("/api/review/{id}")
    def resolve_review(id: int, body: ReviewIn):
        redacted = service.resolve_review(store, id, body.action, body.content)
        return {**_row(service.get_memory(store, id)), "redacted": redacted}

    # ---- read-only ------------------------------------------------------------
    @app.get("/api/search")
    def search(q: str, limit: int = 10):
        return [_row(r) for r in store.search(q, limit)]

    @app.get("/api/events")
    def events(limit: int = 50):
        return [_row(e) for e in store.recent_events(limit)]

    @app.get("/api/handoff")
    def handoff(task: str | None = None, max_tokens: int = DEFAULT_MAX_TOKENS):
        """The brief plus its size stats (chars, est_tokens, included / candidates memories)."""
        return asdict(build_handoff_report(store, task, max(200, max_tokens)))

    return app
