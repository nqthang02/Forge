"""Phiên đăng nhập bằng cookie (SRS 2.5 SEC-02) + dependency CurrentUser."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, Request, Response

from app.config import get_settings
from app.db import repo_users
from app.db.session import Conn
from app.errors import Unauthorized
from app.security import new_session_token, token_hash

COOKIE = "m26_session"


def start_session(conn, response: Response, user_id: int, user_agent: str | None) -> None:
    """Luôn tạo phiên MỚI khi đăng nhập/đăng ký (chống session fixation)."""
    s = get_settings()
    token = new_session_token()
    expires = datetime.now(timezone.utc) + timedelta(days=s.session_days)
    repo_users.create_session(conn, user_id, token_hash(token), expires, user_agent)
    response.set_cookie(
        COOKIE, token, max_age=s.session_days * 86400, path="/", httponly=True,
        secure=s.session_cookie_secure, samesite="lax",
    )


def end_session(conn, request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE)
    if token:
        repo_users.delete_session(conn, token_hash(token))
    response.delete_cookie(COOKIE, path="/", httponly=True, secure=get_settings().session_cookie_secure,
                           samesite="lax")


def current_user(request: Request, conn: Conn) -> dict:
    token = request.cookies.get(COOKIE)
    if not token:
        raise Unauthorized("Chưa đăng nhập")
    user = repo_users.session_user(conn, token_hash(token))
    if user is None:
        raise Unauthorized("Chưa đăng nhập")
    return user


CurrentUser = Annotated[dict, Depends(current_user)]
