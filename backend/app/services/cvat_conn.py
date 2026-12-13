"""Kết nối CVAT cá nhân (SRS 2.5 FR-B16, SEC-06, SEC-07, SEC-12).

Token rõ chỉ tồn tại trong bộ nhớ khi: người dùng gửi lên (PUT /me/cvat) và khi services/cvat_client cần gọi CVAT.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import httpx

from app.db import repo_cvat_conn
from app.errors import BadGateway, Conflict, Invalid
from app.security import check_cvat_url, decrypt_token, encrypt_token

log = logging.getLogger("m26.cvat_conn")
TIMEOUT = 30.0
NOT_CONNECTED = "Chưa kết nối CVAT hoặc token đã hỏng – vào trang Kết nối CVAT"


def auth_headers(token: str, scheme: str = "Bearer") -> dict:
    return {"Authorization": f"{scheme} {token}"}


def verify(url: str, token: str) -> dict:
    """Gọi GET {url}/api/users/self. Personal Access Token dùng 'Bearer'; API key kiểu cũ dùng 'Token'.
    Trả {"id", "username"}. Không theo redirect (SEC-07). Không để token lọt vào lỗi (SEC-12)."""
    last = None
    try:
        with httpx.Client(timeout=TIMEOUT, follow_redirects=False) as c:
            for scheme in ("Bearer", "Token"):
                r = c.get(f"{url}/api/users/self", headers=auth_headers(token, scheme))
                last = r.status_code
                if r.status_code == 200:
                    me = r.json()
                    return {"id": int(me["id"]), "username": str(me["username"])}
                if r.status_code not in (401, 403):
                    break
    except httpx.HTTPError as e:
        log.warning("CVAT %s không phản hồi: %s", url, type(e).__name__)
        raise BadGateway("Không kết nối được CVAT – kiểm tra URL hoặc thử lại sau") from None
    except (ValueError, KeyError, TypeError):
        raise BadGateway("CVAT trả dữ liệu không như mong đợi") from None
    if last in (401, 403):
        raise Invalid("CVAT từ chối token – kiểm tra lại token (CVAT → Profile → Access tokens)")
    raise BadGateway(f"CVAT trả lỗi HTTP {last}")


def save(conn, user_id: int, url: str, token: str) -> dict:
    url = check_cvat_url(url)  # SEC-07: kiểm trước khi gọi mạng
    token = token.strip()
    me = verify(url, token)
    repo_cvat_conn.upsert(conn, user_id, url=url, token_enc=encrypt_token(token), token_last4=token[-4:],
                          cvat_user_id=me["id"], cvat_username=me["username"])
    _adopt_local_tasks(conn, user_id, url)
    return status(conn, user_id)


def _adopt_local_tasks(conn, user_id: int, url: str) -> None:
    """Vừa nối CVAT công khai của máy host → task cũ tạo lúc nối bằng localhost được đổi link (services/cvat_rehost)."""
    from app.config import get_settings
    from app.services import cvat_rehost

    s = get_settings()
    if s.cvat_public_url and url == s.cvat_public_url:
        try:
            with conn.transaction():  # savepoint: lỗi ở đây không làm mất kết nối vừa lưu
                cvat_rehost.adopt_local(conn, url, s.cvat_local_url, user_id=user_id)
        except Exception:  # không để việc phụ này làm hỏng việc nối CVAT
            log.exception("Không đổi được link task localhost của user %s", user_id)


TOKEN_NAME = "M26 web"
TOKEN_DAYS = 90


def wrong_login_message(url: str, username: str) -> str:
    """CVAT trả CÙNG một lỗi cho sai tên và sai mật khẩu (chống dò mật khẩu) → nói rõ đã gửi gì và cách tự kiểm tra."""
    kind = "email" if "@" in username else "tên đăng nhập"
    return (f"CVAT {url} không chấp nhận {kind} “{username}” với mật khẩu vừa nhập. CVAT không cho biết sai tên hay "
            f"sai mật khẩu. Kiểm tra: (1) đăng nhập thử {url} bằng đúng tên + mật khẩu này; (2) mật khẩu là của CVAT "
            f"đang chọn (CVAT local khác tài khoản cvat.edufun.ai); (3) bấm “Hiện” để xem mật khẩu, tắt Caps Lock và bộ gõ tiếng Việt.")


def create_token_by_login(url: str, username: str, password: str) -> str:
    """Đăng nhập CVAT bằng tài khoản/mật khẩu rồi tạo Personal Access Token (POST /api/auth/access_tokens).

    Cách 1: HTTP Basic (CVAT bật BasicAuthentication). Cách 2 (dự phòng): POST /api/auth/login → key,
    gọi tiếp bằng 'Token <key>'. Mật khẩu chỉ nằm trong bộ nhớ của hàm này (SEC-06, SEC-12).
    """
    body = {"name": TOKEN_NAME, "read_only": False,
            "expiry_date": (datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)).isoformat()}
    try:
        with httpx.Client(base_url=url, timeout=TIMEOUT, follow_redirects=False) as c:
            r = c.post("/api/auth/access_tokens", json=body, auth=(username, password))
            if r.status_code in (401, 403):
                who = {"email": username} if "@" in username else {"username": username}
                login = c.post("/api/auth/login", json={**who, "password": password})
                if login.status_code in (400, 401, 403):
                    raise Invalid(wrong_login_message(url, username))
                if login.status_code != 200:
                    raise BadGateway(f"CVAT trả lỗi HTTP {login.status_code} khi đăng nhập")
                key = login.json().get("key")
                c.cookies.clear()  # chỉ dùng key, tránh CSRF của phiên cookie
                if not key:
                    raise BadGateway("CVAT không trả khóa đăng nhập – hãy dùng access token")
                r = c.post("/api/auth/access_tokens", json=body, headers=auth_headers(key, "Token"))
                c.post("/api/auth/logout", headers=auth_headers(key, "Token"))
            if r.status_code in (401, 403):
                raise Invalid("CVAT không cho tạo access token bằng tài khoản này – hãy dùng access token")
            if r.status_code not in (200, 201):
                raise BadGateway(f"CVAT trả lỗi HTTP {r.status_code} khi tạo access token")
            return str(r.json()["value"])
    except httpx.HTTPError as e:
        log.warning("CVAT %s không phản hồi: %s", url, type(e).__name__)
        raise BadGateway("Không kết nối được CVAT – kiểm tra URL hoặc thử lại sau") from None
    except (ValueError, KeyError, TypeError):
        raise BadGateway("CVAT trả dữ liệu không như mong đợi") from None


def save_by_login(conn, user_id: int, url: str, username: str, password: str) -> dict:
    url = check_cvat_url(url)  # SEC-07: kiểm trước khi gọi mạng
    token = create_token_by_login(url, username.strip(), password)
    return save(conn, user_id, url, token)


def status(conn, user_id: int) -> dict:
    return repo_cvat_conn.status_out(repo_cvat_conn.get(conn, user_id))


def delete(conn, user_id: int) -> None:
    repo_cvat_conn.delete(conn, user_id)


def mark_invalid(conn, user_id: int) -> None:
    repo_cvat_conn.set_status(conn, user_id, "invalid")


def credentials(conn, user_id: int) -> tuple[str, str]:
    """(url, token rõ) – CHỈ dùng trong services/cvat_client. Chưa nối / invalid → 409."""
    row = repo_cvat_conn.get(conn, user_id)
    if row is None or row["status"] != "ok":
        raise Conflict(NOT_CONNECTED)
    return row["url"], decrypt_token(row["token_enc"])
