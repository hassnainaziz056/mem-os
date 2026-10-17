from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from app.auth.dependencies import get_current_user
from app.memory_store import MemoryTaskStore, get_store
from app.models.user import User

router = APIRouter(prefix="/tasks", tags=["tasks"])


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    done: bool | None = None


def _not_found(task_id: int) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"Task {task_id} not found")


@router.post("", status_code=status.HTTP_201_CREATED)
def create(body: TaskIn, store: MemoryTaskStore = Depends(get_store), _user: User = Depends(get_current_user)):
    return store.create(body.title)


@router.get("")
def list_all(store: MemoryTaskStore = Depends(get_store), _user: User = Depends(get_current_user)):
    return store.list()


@router.get("/{task_id}")
def get_one(task_id: int, store: MemoryTaskStore = Depends(get_store), _user: User = Depends(get_current_user)):
    task = store.get(task_id)
    if task is None:
        raise _not_found(task_id)
    return task


@router.patch("/{task_id}")
def patch(task_id: int, body: TaskPatch, store: MemoryTaskStore = Depends(get_store),
          _user: User = Depends(get_current_user)):
    task = store.update(task_id, body.title, body.done)
    if task is None:
        raise _not_found(task_id)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(task_id: int, store: MemoryTaskStore = Depends(get_store), _user: User = Depends(get_current_user)):
    if not store.delete(task_id):
        raise _not_found(task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
