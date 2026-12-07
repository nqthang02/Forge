"""SQL cho users, sessions, login_attempts (SRS 2.5 mục 6.4)."""
from __future__ import annotations

from datetime import datetime


def create(conn, email: str, password_hash: str, display_name: str) -> dict:
    return conn.execute(
        """insert into users (email, password_hash, display_name) values (%s, %s, %s)
           returning id, email, display_name""",
        (email, password_hash, display_name),
    ).fetchone()


def by_email(conn, email: str) -> dict | None:
    return conn.execute("select * from users where email = %s", (email,)).fetchone()


def by_id(conn, user_id: int) -> dict | None:
    return conn.execute("select id, email, display_name from users where id = %s", (user_id,)).fetchone()


def touch_login(conn, user_id: int) -> None:
    conn.execute("update users set last_login_at = now() where id = %s", (user_id,))


def create_session(conn, user_id: int, token_hash: str, expires_at: datetime, user_agent: str | None) -> None:
    conn.execute(
        "insert into sessions (user_id, token_hash, expires_at, user_agent) values (%s, %s, %s, %s)",
        (user_id, token_hash, expires_at, (user_agent or "")[:300] or None),
    )


def session_user(conn, token_hash: str) -> dict | None:
    """Người dùng của phiên còn hạn; cập nhật last_seen_at."""
    return conn.execute(
        """update sessions s set last_seen_at = now()
           from users u
           where s.token_hash = %s and s.expires_at > now() and u.id = s.user_id
           returning u.id, u.email, u.display_name""",
        (token_hash,),
    ).fetchone()


def delete_session(conn, token_hash: str) -> None:
    conn.execute("delete from sessions where token_hash = %s", (token_hash,))


def record_attempt(conn, email: str, ip: str, ok: bool) -> None:
    conn.execute("insert into login_attempts (email, ip, ok) values (%s, %s, %s)", (email, ip, ok))


def recent_failures(conn, email: str, ip: str, minutes: int = 15) -> int:
    """Số lần sai liên tiếp gần đây của (email, IP) – tính từ lần đăng nhập đúng gần nhất."""
    return conn.execute(
        """select count(*) n from login_attempts
           where email = %s and ip = %s and not ok and at > now() - make_interval(mins => %s)
             and at > coalesce((select max(at) from login_attempts where email = %s and ip = %s and ok),
                               '-infinity'::timestamptz)""",
        (email, ip, minutes, email, ip),
    ).fetchone()["n"]
