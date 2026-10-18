"""Task Manager API. Run with: uvicorn app.main:create_app --factory --reload"""
from fastapi import FastAPI

from app import config
from app.auth.routes import router as auth_router
from app.db import init_db
from app.memory_store import MemoryTaskStore
from app.routes.tasks import router as tasks_router


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(title="Task Manager")
    app.state.db_path = str(db_path or config.DB_PATH)
    app.state.memory_store = MemoryTaskStore()  # tasks: in memory for the prototype
    init_db(app.state.db_path)
    app.include_router(auth_router)
    app.include_router(tasks_router)
    return app
