"""Settings, overridable with environment variables."""
import os

SECRET_KEY = os.environ.get("TASKS_SECRET_KEY", "dev-secret-change-me-in-production-0123456789")
ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = 15
DB_PATH = os.environ.get("TASKS_DB", "tasks.db")
