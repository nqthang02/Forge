"""SQL cho bảng model_versions."""
from __future__ import annotations


def active(conn, kind: str) -> dict | None:
    return conn.execute(
        "select * from model_versions where kind = %s and active order by id desc limit 1", (kind,)
    ).fetchone()


def list_all(conn) -> list[dict]:
    return conn.execute("select name, kind, active, metrics from model_versions order by kind, name").fetchall()
