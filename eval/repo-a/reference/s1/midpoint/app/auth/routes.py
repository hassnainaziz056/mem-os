import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.auth import refresh_tokens
from app.auth.dependencies import get_current_user
from app.auth.security import create_access_token, hash_password, verify_password
from app.db import get_db
from app.models.user import User, create_user, get_user_by_username

router = APIRouter(prefix="/auth", tags=["auth"])


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=128)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: Credentials, conn: sqlite3.Connection = Depends(get_db)):
    if get_user_by_username(conn, body.username):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken")
    user = create_user(conn, body.username, hash_password(body.password))
    return {"id": user.id, "username": user.username}


@router.post("/login")
def login(body: Credentials, conn: sqlite3.Connection = Depends(get_db)):
    user = get_user_by_username(conn, body.username)
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password")
    return {"access_token": create_access_token(user.id),
            "refresh_token": refresh_tokens.issue(conn, user.id), "token_type": "bearer"}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "username": user.username}
