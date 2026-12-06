"""REST API over the same rules as the MCP tools, for the dashboard.

Local only: it has no login, so `memos api` binds to 127.0.0.1 and must never
be exposed to a network. Requests whose Host is not 127.0.0.1 or localhost are refused
(400), which blocks DNS-rebinding pages. Interactive docs are served at /docs.

Errors are JSON {"error": "..."}:
    400  bad input (wrong type, too long, unknown action, malformed body)
    404  memory or task does not exist
    422  blocked: the text contains a private key

Several projects: every route takes an optional `?project=<id>` (ids from GET /api/projects, the
projects listed by `memos projects`). Without it the route uses the project `memos api` was
started for. Only listed projects can be opened; the API never opens an arbitrary folder.
"""
from dataclasses import asdict
from pathlib import Path

from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from memos import projects as registry
from memos import service
from memos.handoff.builder import build_handoff_report
from memos.observer.git_watch import commit_files, online_commits, uncommitted_files
from memos.security import validation as v
from memos.storage.db import Store


LOCAL_HOSTS = ["127.0.0.1", "localhost"]  # Host header names accepted (the port is ignored)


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


def create_app(repo: str | Path | None = None) -> FastAPI:
    """repo: the default project (also added to the project list). None: only listed projects."""
    default = registry.register(repo) if repo is not None else None
    stores: dict[str, Store] = {}

    def open_store(project: dict) -> Store:
        if project["id"] not in stores:
            stores[project["id"]] = Store(project["path"])
        return stores[project["id"]]

    def current(project: str | None = None) -> Store:
        """The Store for ?project=<id>, or the default project."""
        if project is None:
            if default is None:
                raise v.ValidationError("No project selected: add ?project=<id> (see /api/projects).")
            return open_store(default)
        entry = registry.find(project)
        if entry is None or entry["id"] != project:
            raise v.NotFoundError(f"Unknown project '{project}'. Add it with: memos projects add <folder>")
        if not Path(entry["path"]).is_dir():
            raise v.NotFoundError(f"The folder of project '{project}' no longer exists: {entry['path']}")
        return open_store(entry)

    app = FastAPI(title="MEM-OS API", version="0.2.0",
                  description="Project memory shared across AI coding assistants.")
    app.add_middleware(  # the dashboard may run on its own local dev port
        CORSMiddleware,
        allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_methods=["*"], allow_headers=["*"],
    )
    # DNS rebinding: a web page can point its own domain at 127.0.0.1 and then call this API as
    # "same origin", which CORS does not stop. The Host header still carries that domain, so only
    # requests addressed to the loopback names are served (any other Host gets 400).
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=LOCAL_HOSTS)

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

    # ---- projects -----------------------------------------------------------
    @app.get("/api/projects")
    def list_projects():
        """Every listed project with a few counts, for the dashboard's Projects page."""
        out = []
        for p in registry.list_projects():
            item = {**p, "default": default is not None and p["id"] == default["id"],
                    "exists": Path(p["path"]).is_dir()}
            if item["exists"]:
                s = open_store(p)
                active = s.list_memories(status="active")
                times = [m["created_at"] for m in active[:1]] + [e["created_at"] for e in s.recent_events(1)]
                item.update(memories=len(active), open_tasks=sum(1 for m in active if m["type"] == "task"),
                            to_check=len(service.list_review(s)), last_activity=max(times, default=None))
            out.append(item)
        return out

    removed: dict[str, dict] = {}  # projects taken off the list while this API runs, so Undo can bring them back

    @app.delete("/api/projects/{id}")
    def remove_project(id: str):
        """Take a project off the list. Its memory (<project>/.memos) is not touched."""
        entry = registry.find(id)
        if entry is None or entry["id"] != id:
            raise v.NotFoundError(f"Unknown project '{id}'.")
        registry.unregister(id)
        store = stores.pop(id, None)
        if store is not None:
            store.conn.close()
        removed[id] = entry
        return {"removed": entry}

    @app.post("/api/projects/{id}/restore")
    def restore_project(id: str):
        """Undo a removal made by this API. Only those projects can come back this way; the API
        never lists an arbitrary folder (use `memos projects add <folder>` for that)."""
        entry = removed.pop(id, None)
        if entry is None:
            raise v.NotFoundError(f"Project '{id}' was not removed here, so it cannot be restored.")
        return {"restored": registry.register(entry["path"])}

    @app.get("/api/health")
    def health(store: Store = Depends(current)):
        entry = registry.find(str(store.repo))
        return {"status": "ok", "project": store.repo.name, "repo": str(store.repo),
                "id": entry["id"] if entry else None}

    # ---- memories -----------------------------------------------------------
    @app.get("/api/memories")
    def list_memories(type: str | None = None, status: str = "active", confidence: str | None = None,
                      store: Store = Depends(current)):
        """status=all returns every status (active, superseded, rejected, done)."""
        rows = store.list_memories(type=type, status=None if status == "all" else status, confidence=confidence)
        return [_row(r) for r in rows]

    @app.get("/api/memories/{id}")
    def get_memory(id: int, store: Store = Depends(current)):
        return _row(service.get_memory(store, id))

    @app.post("/api/memories", status_code=201)
    def save_memory(body: MemoryIn, response: Response, store: Store = Depends(current)):
        r = service.save_memory(store, body.type, body.content, body.source, body.confidence, body.supersedes)
        return _saved(r, response)

    @app.post("/api/memories/{old_id}/supersede")
    def supersede(old_id: int, body: SupersedeIn, store: Store = Depends(current)):
        service.supersede(store, old_id, body.new_id)
        return _row(service.get_memory(store, old_id))

    # ---- tasks --------------------------------------------------------------
    @app.post("/api/tasks", status_code=201)
    def add_task(body: TaskIn, response: Response, store: Store = Depends(current)):
        return _saved(service.add_task(store, body.content, body.source), response)

    @app.patch("/api/tasks/{id}")
    def update_task(id: int, body: TaskPatch, store: Store = Depends(current)):
        redacted = service.update_task(store, id, body.status, body.content)
        return {**_row(service.get_memory(store, id)), "redacted": redacted}

    # ---- review queue ---------------------------------------------------------
    @app.get("/api/review")
    def list_review(store: Store = Depends(current)):
        return [_row(r) for r in service.list_review(store)]

    @app.post("/api/review/{id}")
    def resolve_review(id: int, body: ReviewIn, store: Store = Depends(current)):
        redacted = service.resolve_review(store, id, body.action, body.content)
        return {**_row(service.get_memory(store, id)), "redacted": redacted}

    # ---- read-only ------------------------------------------------------------
    @app.get("/api/search")
    def search(q: str, limit: int = 10, store: Store = Depends(current)):
        return [_row(r) for r in store.search(q, limit)]

    @app.get("/api/events")
    def events(limit: int = 50, store: Store = Depends(current)):
        """Commit events also get `online`: true when the commit is on the branch's online copy
        (e.g. origin/main, so pushed to GitHub), false when not yet, null when that branch has
        no online copy (no remote, or never pushed).

        They also get `files` (the paths the commit changed) and `committed_at` (when it was made),
        read from Git, so the dashboard can show which file edits went into a commit. Both are null
        when Git no longer has the commit.

        File changes get `uncommitted`: true when `git status` lists that file right now (changes not
        committed yet), false when it does not, null when the project is not a Git repo."""
        rows = [_row(e) for e in store.recent_events(limit)]
        files = [r for r in rows if r["kind"] == "file_change" and r["path"]]
        if files:
            pending = uncommitted_files(store.repo)
            for r in files:
                r["uncommitted"] = None if pending is None else r["path"] in pending
        commits = [r for r in rows if r["kind"] == "commit" and r["commit_hash"]]
        if commits:
            online = online_commits(store.repo, {r["branch"] for r in commits if r["branch"]})
            details = commit_files(store.repo, [r["commit_hash"] for r in commits])
            for r in commits:
                pushed = online.get(r["branch"])
                r["online"] = None if pushed is None else r["commit_hash"] in pushed
                d = details.get(r["commit_hash"], {})
                r["files"], r["committed_at"] = d.get("files"), d.get("committed_at")
        return rows

    @app.get("/api/handoff")
    def handoff(task: str | None = None, max_tokens: int | None = None, store: Store = Depends(current)):
        """The brief plus its size stats (chars, est_tokens, included / candidates memories).
        Without max_tokens the size is automatic: 1500, 3000, 4500 or 6000 (auto, step, ceiling say which)."""
        return asdict(build_handoff_report(store, task, None if max_tokens is None else max(200, max_tokens)))

    return app
