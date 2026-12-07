"""SQL cho cvat_connections (SRS 2.5). token_enc chỉ được đọc bởi services/cvat_conn.py."""
from __future__ import annotations


def get(conn, user_id: int) -> dict | None:
    return conn.execute("select * from cvat_connections where user_id = %s", (user_id,)).fetchone()


def upsert(conn, user_id: int, *, url: str, token_enc: str, token_last4: str, cvat_user_id: int,
           cvat_username: str) -> None:
    conn.execute(
        """insert into cvat_connections (user_id, url, token_enc, token_last4, cvat_user_id, cvat_username,
                                         status, verified_at, updated_at)
           values (%s, %s, %s, %s, %s, %s, 'ok', now(), now())
           on conflict (user_id) do update set url = excluded.url, token_enc = excluded.token_enc,
             token_last4 = excluded.token_last4, cvat_user_id = excluded.cvat_user_id,
             cvat_username = excluded.cvat_username, status = 'ok', verified_at = now(), updated_at = now()""",
        (user_id, url, token_enc, token_last4, cvat_user_id, cvat_username),
    )


def set_status(conn, user_id: int, status: str) -> None:
    conn.execute("update cvat_connections set status = %s, updated_at = now() where user_id = %s", (status, user_id))


def delete(conn, user_id: int) -> None:
    conn.execute("delete from cvat_connections where user_id = %s", (user_id,))


def status_out(row: dict | None) -> dict:
    """Dòng DB → CvatStatusOut (KHÔNG có token)."""
    if row is None:
        return {"connected": False, "url": None, "cvat_username": None, "token_last4": None,
                "status": None, "verified_at": None}
    return {"connected": row["status"] == "ok", "url": row["url"], "cvat_username": row["cvat_username"],
            "token_last4": row["token_last4"], "status": row["status"], "verified_at": row["verified_at"]}
