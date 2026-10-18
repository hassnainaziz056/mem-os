"""In-memory task storage for the prototype (one store per app instance)."""
from datetime import datetime, timezone

from fastapi import Request


class MemoryTaskStore:
    def __init__(self):
        self._tasks: dict[int, dict] = {}
        self._next_id = 1

    def create(self, title: str) -> dict:
        task = {"id": self._next_id, "title": title, "done": False,
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self._tasks[task["id"]] = task
        self._next_id += 1
        return dict(task)

    def list(self) -> list[dict]:
        return [dict(t) for t in self._tasks.values()]

    def get(self, task_id: int) -> dict | None:
        task = self._tasks.get(task_id)
        return dict(task) if task else None

    def update(self, task_id: int, title: str | None = None, done: bool | None = None) -> dict | None:
        task = self._tasks.get(task_id)
        if task is None:
            return None
        if title is not None:
            task["title"] = title
        if done is not None:
            task["done"] = done
        return dict(task)

    def delete(self, task_id: int) -> bool:
        return self._tasks.pop(task_id, None) is not None


def get_store(request: Request) -> MemoryTaskStore:
    """FastAPI dependency: the app's task store."""
    return request.app.state.memory_store
