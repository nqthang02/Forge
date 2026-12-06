"""Fixture dùng chung cho test Backend.

- Database test: TEST_DATABASE_URL (mặc định postgresql://m26:m26@localhost:5432/m26_test), tự tạo nếu chưa có.
- Mỗi test bắt đầu với bảng trống (TRUNCATE ... RESTART IDENTITY).
- `tmp_data_dir`: thư mục data/ tạm, đặt vào M26_DATA_DIR.
"""
from __future__ import annotations

import os
from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

TEST_DB_URL = os.getenv("TEST_DATABASE_URL", "postgresql://m26:m26@localhost:5432/m26_test")
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ.setdefault("M26_FAKE_PIPELINE", "1")
os.environ["CVAT_URL"] = "http://cvat.invalid"  # test không gọi CVAT thật
os.environ.setdefault("CVAT_TOKEN", "")

from app.config import get_settings  # noqa: E402
from app.db.session import init_schema  # noqa: E402

TABLES = "batches, images, predictions, cvat_tasks, annot_stats, eval_results, model_versions"


def _ensure_test_database() -> None:
    params = conninfo_to_dict(TEST_DB_URL)
    name = params["dbname"]
    admin = make_conninfo(TEST_DB_URL, dbname="postgres")
    try:
        conn = psycopg.connect(admin, autocommit=True)
    except psycopg.OperationalError:
        admin = make_conninfo(TEST_DB_URL, dbname="m26")
        conn = psycopg.connect(admin, autocommit=True)
    with conn:
        exists = conn.execute("select 1 from pg_database where datname = %s", (name,)).fetchone()
        if not exists:
            conn.execute(f'create database "{name}"')


@pytest.fixture(scope="session", autouse=True)
def _test_database():
    _ensure_test_database()
    with psycopg.connect(TEST_DB_URL, autocommit=True) as conn:
        init_schema(conn)
    yield


@pytest.fixture
def db():
    """Kết nối autocommit tới DB test, bảng đã trống."""
    with psycopg.connect(TEST_DB_URL, autocommit=True, row_factory=dict_row) as conn:
        init_schema(conn)
        conn.execute(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE")
        yield conn


@pytest.fixture(autouse=True)
def _fresh_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def tmp_data_dir(tmp_path: Path, monkeypatch) -> Path:
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setenv("M26_DATA_DIR", str(data))
    get_settings.cache_clear()
    return data


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c
