"""FastAPI dependencies for authenticated routes."""
import sqlite3

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.security import decode_access_token
from app.db import get_db
from app.models.user import User, get_user_by_id

_bearer = HTTPBearer(auto_error=False)


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
                     conn: sqlite3.Connection = Depends(get_db)) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated",
                                 headers={"WWW-Authenticate": "Bearer"})
    if creds is None:
        raise unauthorized
    try:
        user_id = decode_access_token(creds.credentials)
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized
    user = get_user_by_id(conn, user_id)
    if user is None:
        raise unauthorized
    return user
