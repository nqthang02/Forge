"""Kết nối CVAT cá nhân (SRS 2.5 FR-B16, SEC-06, SEC-07, SEC-12).

Token rõ chỉ tồn tại trong bộ nhớ khi: người dùng gửi lên (PUT /me/cvat) và khi services/cvat_client cần gọi CVAT.
"""
from __future__ import annotations

import logging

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
    return status(conn, user_id)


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
