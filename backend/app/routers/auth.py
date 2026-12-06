"""Endpoint 19–22: đăng ký, đăng nhập, đăng xuất, thông tin mình (SRS 2.5, SEC-01…04)."""
from __future__ import annotations

from fastapi import APIRouter, Request, Response

from app import auth
from app.auth import CurrentUser
from app.config import get_settings
from app.db import repo_cvat_conn, repo_users
from app.db.session import Conn
from app.errors import Conflict, Forbidden, TooMany, Unauthorized
from app.schemas import LoginIn, RegisterIn, UserOut
from app.security import DUMMY_HASH, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILS = 5
WRONG = "Email hoặc mật khẩu không đúng"


def _user_out(conn, user: dict) -> dict:
    return {**user, "cvat": repo_cvat_conn.status_out(repo_cvat_conn.get(conn, user["id"]))}


def _ip(request: Request) -> str:
    return request.client.host if request.client else "?"


@router.post("/register", status_code=201, response_model=UserOut)
def register(body: RegisterIn, request: Request, response: Response, conn: Conn):
    if not get_settings().allow_signup:
        raise Forbidden("Đăng ký đang tắt – liên hệ người quản lý để được cấp tài khoản")
    if repo_users.by_email(conn, body.email):
        raise Conflict("Email đã được dùng")
    user = repo_users.create(conn, body.email, hash_password(body.password), body.display_name)
    auth.start_session(conn, response, user["id"], request.headers.get("user-agent"))
    return _user_out(conn, user)


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, request: Request, response: Response, conn: Conn):
    ip = _ip(request)
    if repo_users.recent_failures(conn, body.email, ip) >= MAX_FAILS:
        raise TooMany("Đăng nhập sai quá nhiều lần – thử lại sau 15 phút")
    user = repo_users.by_email(conn, body.email)
    ok = verify_password(user["password_hash"] if user else DUMMY_HASH, body.password) and user is not None
    repo_users.record_attempt(conn, body.email, ip, ok)
    if not ok:
        conn.commit()  # giữ lại lần thử sai dù trả lỗi
        raise Unauthorized(WRONG)
    repo_users.touch_login(conn, user["id"])
    auth.start_session(conn, response, user["id"], request.headers.get("user-agent"))
    return _user_out(conn, {"id": user["id"], "email": user["email"], "display_name": user["display_name"]})


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, conn: Conn):
    auth.end_session(conn, request, response)
    response.status_code = 204
    return response


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser, conn: Conn):
    return _user_out(conn, user)
