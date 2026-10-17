# Task Manager API

A small FastAPI service: user accounts with JWT login, and tasks stored in SQLite.

## Setup
```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

## Run
```bash
uvicorn app.main:create_app --factory --reload
```
Interactive docs: http://127.0.0.1:8000/docs

## Layout
| Path | What |
|------|------|
| `app/main.py` | `create_app()`: wires the routers |
| `app/db.py` | SQLite connection and schema |
| `app/models/` | data access (users, tasks) |
| `app/auth/` | password hashing, JWT, `get_current_user`, `/auth` routes |
| `app/routes/tasks.py` | `/tasks` routes |

## API
| Method | Path | |
|--------|------|-|
| POST | `/auth/register` | `{username, password}` |
| POST | `/auth/login` | returns `{access_token, token_type}` |
| GET | `/auth/me` | current user |
| GET/POST | `/tasks` | list / create `{title}` |
| GET/PATCH/DELETE | `/tasks/{id}` | read / update `{title?, done?}` / delete |
