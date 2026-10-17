import sqlite3
from dataclasses import asdict
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from app.auth.dependencies import get_current_user
from app.db import get_db
from app.models.task import create_task, delete_task, get_task, list_tasks, update_task
from app.models.user import User

router = APIRouter(prefix="/tasks", tags=["tasks"])


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    due_date: date | None = None


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    done: bool | None = None
    due_date: date | None = None


def _not_found(task_id: int) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"Task {task_id} not found")


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


@router.post("", status_code=status.HTTP_201_CREATED)
def create(body: TaskIn, conn: sqlite3.Connection = Depends(get_db), _user: User = Depends(get_current_user)):
    return asdict(create_task(conn, body.title, _iso(body.due_date)))


@router.get("")
def list_all(conn: sqlite3.Connection = Depends(get_db), _user: User = Depends(get_current_user)):
    return [asdict(t) for t in list_tasks(conn)]


@router.get("/{task_id}")
def get_one(task_id: int, conn: sqlite3.Connection = Depends(get_db), _user: User = Depends(get_current_user)):
    task = get_task(conn, task_id)
    if task is None:
        raise _not_found(task_id)
    return asdict(task)


@router.patch("/{task_id}")
def patch(task_id: int, body: TaskPatch, conn: sqlite3.Connection = Depends(get_db),
          _user: User = Depends(get_current_user)):
    changes = body.model_dump(exclude_unset=True)
    if "due_date" in changes:
        changes["due_date"] = _iso(body.due_date)
    task = update_task(conn, task_id, changes)
    if task is None:
        raise _not_found(task_id)
    return asdict(task)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(task_id: int, conn: sqlite3.Connection = Depends(get_db), _user: User = Depends(get_current_user)):
    if not delete_task(conn, task_id):
        raise _not_found(task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
