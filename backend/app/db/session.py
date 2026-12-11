"""Kết nối PostgreSQL (psycopg 3) và tạo bảng từ schema.sql."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import Depends
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

_pool: ConnectionPool | None = None


def init_schema(conn: psycopg.Connection) -> None:
    """Tạo bảng nếu chưa có (CREATE ... IF NOT EXISTS), chạy lại an toàn."""
    conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
    if not conn.autocommit:
        conn.commit()


def connect(url: str) -> psycopg.Connection:
    """Kết nối riêng (dùng cho thread chạy nền và script), trả hàng dạng dict."""
    return psycopg.connect(url, row_factory=dict_row)


def init_pool(url: str) -> None:
    global _pool
    if _pool is None:
        # check_connection + min_size=1 + max_idle=180s: giữ 1 kết nối ấm để phản hồi nhanh,
        # đồng thời tự đóng trước ngưỡng idle 5 phút của Neon và tự hồi phục nếu AdminShutdown.
        _pool = ConnectionPool(
            url,
            min_size=1,
            max_size=10,
            max_idle=180,
            check=ConnectionPool.check_connection,
            kwargs={"row_factory": dict_row},
            open=True,
        )


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def get_conn() -> Iterator[psycopg.Connection]:
    """Dependency FastAPI: một kết nối cho mỗi request, commit khi xong, rollback khi lỗi."""
    if _pool is None:
        raise RuntimeError("Chưa mở pool kết nối (init_pool)")
    with _pool.connection() as conn:  # context của pool tự commit/rollback
        yield conn


# Dùng trong endpoint: `conn: Conn`. scope="function" → commit TRƯỚC khi gửi phản hồi, nên request
# ngay sau đó (vd POST /batches rồi POST /batches/{id}/run) luôn thấy dữ liệu vừa ghi.
Conn = Annotated[psycopg.Connection, Depends(get_conn, scope="function")]
