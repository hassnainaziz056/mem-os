import sqlite3
from dataclasses import asdict
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from app.auth.dependencies import get_current_user
from app.db import get_db
from app.models.tags import get_tags, set_tags, task_ids_with_tag
from app.models.task import create_task, delete_task, get_task, list_tasks, update_task
from app.models.user import User

router = APIRouter(prefix="/tasks", tags=["tasks"])


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    due_date: date | None = None
    tags: list[str] = []


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    done: bool | None = None
    due_date: date | None = None
    tags: list[str] | None = None


def _not_found(task_id: int) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"Task {task_id} not found")


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def _out(conn, task) -> dict:
    return {**asdict(task), "tags": get_tags(conn, task.id)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create(body: TaskIn, conn: sqlite3.Connection = Depends(get_db), _user: User = Depends(get_current_user)):
    task = create_task(conn, body.title, _iso(body.due_date))
    set_tags(conn, task.id, body.tags)
    return _out(conn, task)


@router.get("")
def list_all(tag: str | None = None, conn: sqlite3.Connection = Depends(get_db),
             _user: User = Depends(get_current_user)):
    tasks = list_tasks(conn)
    if tag is not None:
        wanted = task_ids_with_tag(conn, tag)
        tasks = [t for t in tasks if t.id in wanted]
    return [_out(conn, t) for t in tasks]


@router.get("/{task_id}")
def get_one(task_id: int, conn: sqlite3.Connection = Depends(get_db), _user: User = Depends(get_current_user)):
    task = get_task(conn, task_id)
    if task is None:
        raise _not_found(task_id)
    return _out(conn, task)


@router.patch("/{task_id}")
def patch(task_id: int, body: TaskPatch, conn: sqlite3.Connection = Depends(get_db),
          _user: User = Depends(get_current_user)):
    changes = body.model_dump(exclude_unset=True)
    if "due_date" in changes:
        changes["due_date"] = _iso(body.due_date)
    tags = changes.pop("tags", None)
    task = update_task(conn, task_id, changes)
    if task is None:
        raise _not_found(task_id)
    if tags is not None:
        set_tags(conn, task_id, tags)
    return _out(conn, task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(task_id: int, conn: sqlite3.Connection = Depends(get_db), _user: User = Depends(get_current_user)):
    if not delete_task(conn, task_id):
        raise _not_found(task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
