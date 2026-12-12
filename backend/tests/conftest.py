"""Fixture dùng chung cho test Backend.

- Database test: TEST_DATABASE_URL (mặc định postgresql://m26:m26@localhost:5432/m26_test), tự tạo nếu chưa có.
- Mỗi test bắt đầu với bảng trống (TRUNCATE ... RESTART IDENTITY).
- `tmp_data_dir`: thư mục data/ tạm, đặt vào M26_DATA_DIR – **tự bật cho mọi test** (DB test đánh lại id từ 1,
  nếu ghi vào data/ thật sẽ đè data/outputs/<id>/ của batch thật).
"""
from __future__ import annotations

import os
from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

_REPO_ENV = Path(__file__).resolve().parents[2] / ".env"
TEST_DB_URL = (
    os.getenv("TEST_DATABASE_URL")
    or (dotenv_values(_REPO_ENV).get("TEST_DATABASE_URL") if _REPO_ENV.is_file() else None)
    or "postgresql://m26:m26@localhost:5432/m26_test"
)
# Test TRUNCATE mọi bảng → chặn trỏ nhầm vào DB thật (nhất là DB cloud dùng chung cả nhóm)
_REAL_DB_URL = os.getenv("DATABASE_URL") or (dotenv_values(_REPO_ENV).get("DATABASE_URL") if _REPO_ENV.is_file() else None)
if _REAL_DB_URL and TEST_DB_URL.split("?")[0] == _REAL_DB_URL.split("?")[0]:
    raise RuntimeError("TEST_DATABASE_URL trùng DATABASE_URL – test sẽ XÓA dữ liệu thật. Đặt DB test riêng trong .env")
_TEST_HOST = (__import__("urllib.parse", fromlist=["urlsplit"]).urlsplit(TEST_DB_URL).hostname or "").lower()
if _TEST_HOST not in ("localhost", "127.0.0.1", "::1") and os.getenv("M26_ALLOW_REMOTE_TEST_DB") != "1":
    raise RuntimeError(f"TEST_DATABASE_URL trỏ tới máy khác ({_TEST_HOST}) – test sẽ XÓA dữ liệu ở đó. "
                       "Dùng PostgreSQL trên máy mình (hoặc đặt M26_ALLOW_REMOTE_TEST_DB=1 nếu chắc chắn)")
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ.setdefault("M26_FAKE_PIPELINE", "1")
os.environ["CVAT_URL"] = "http://cvat.invalid"  # test không gọi CVAT thật
os.environ.setdefault("CVAT_TOKEN", "")
# SRS 2.5: khóa Fernet riêng cho phiên test, đăng ký mở
os.environ["CVAT_TOKEN_KEY"] = __import__("cryptography.fernet", fromlist=["Fernet"]).Fernet.generate_key().decode()
os.environ["ALLOW_SIGNUP"] = "1"
os.environ["SESSION_COOKIE_SECURE"] = "0"
os.environ["ALLOW_INSECURE_CVAT"] = "0"
os.environ["CVAT_ALLOWED_HOSTS"] = "cvat.edufun.ai,app.cvat.ai"
os.environ["CVAT_PUBLIC_URL"] = ""

from app.config import get_settings  # noqa: E402
from app.db.session import init_schema  # noqa: E402

TABLES = ("batches, images, predictions, cvat_tasks, annot_stats, eval_results, model_versions, "
          "users, sessions, cvat_connections, login_attempts")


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


@pytest.fixture(autouse=True)
def tmp_data_dir(tmp_path: Path, monkeypatch) -> Path:
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setenv("M26_DATA_DIR", str(data))
    get_settings.cache_clear()
    return data


@pytest.fixture
def import_root(tmp_path: Path, monkeypatch) -> Path:
    """Gốc M26_IMPORT_ROOT tạm (SEC-08)."""
    root = tmp_path / "import"
    root.mkdir()
    monkeypatch.setenv("M26_IMPORT_ROOT", str(root))
    get_settings.cache_clear()
    return root


CSRF = {"X-Requested-With": "m26-web"}  # web thật gửi header này hoặc Origin hợp lệ (SEC-03)


def _new_client():
    from fastapi.testclient import TestClient

    from app.main import create_app

    return TestClient(create_app(), headers=CSRF)


def register(c, email: str, password: str = "matkhau-123") -> dict:
    r = c.post("/auth/register", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture
def anon_client(db):
    """Client chưa đăng nhập."""
    with _new_client() as c:
        yield c


@pytest.fixture
def client(db):
    """Client đã đăng nhập bằng người dùng nguoi1@m26.vn."""
    with _new_client() as c:
        c.user = register(c, "nguoi1@m26.vn")
        yield c


@pytest.fixture
def two_users(db):
    """(A, B): hai client đăng nhập hai tài khoản khác nhau."""
    with _new_client() as a, _new_client() as b:
        a.user = register(a, "a@m26.vn")
        b.user = register(b, "b@m26.vn")
        yield a, b


# ---------------------------------------------------------------- ảnh và split giả
def make_jpg(path: Path, size: tuple[int, int] = (1280, 720), seed: int = 0) -> str:
    """Ảnh JPEG có nhiễu (không bị coi là mờ). size = (width, height)."""
    import numpy as np
    from PIL import Image

    rng = np.random.default_rng(seed)
    arr = rng.integers(0, 255, (size[1], size[0], 3), dtype=np.uint8)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr).save(path, "JPEG", quality=85)
    return str(path)


@pytest.fixture
def sample_jpg(tmp_path) -> str:
    return make_jpg(tmp_path / "img" / "b1c66a42-6f7d68ca.jpg")


@pytest.fixture
def small_jpg(tmp_path) -> str:
    return make_jpg(tmp_path / "img" / "nho-320x200.jpg", size=(320, 200), seed=1)


@pytest.fixture
def make_split(tmp_data_dir, tmp_path, monkeypatch):
    """make_split(split, names, small=set()) → tạo ảnh + data/splits/<split>.txt, trỏ SPLIT_IMAGE_DIRS về thư mục tạm."""
    from m26pipeline import config as pcfg

    img_dir = tmp_path / "split_images"
    dirs = dict(pcfg.SPLIT_IMAGE_DIRS)
    for s in dirs:
        dirs[s] = img_dir
    monkeypatch.setattr(pcfg, "SPLIT_IMAGE_DIRS", dirs)
    from app.services import storage

    monkeypatch.setattr(storage, "_EXTRA_SPLIT_DIRS", {s: img_dir for s in storage._EXTRA_SPLIT_DIRS})

    def _make(split: str, names: list[str], small: set[str] = frozenset(), create: bool = True) -> list[str]:
        if create:
            for i, n in enumerate(names):
                make_jpg(img_dir / n, size=(320, 200) if n in small else (1280, 720), seed=i)
        (tmp_data_dir / "splits").mkdir(exist_ok=True)
        (tmp_data_dir / "splits" / f"{split}.txt").write_text("\n".join(names) + "\n\n", encoding="utf-8")
        return [str(img_dir / n) for n in names]

    return _make


@pytest.fixture
def fake_on(monkeypatch):
    monkeypatch.setenv("M26_FAKE_PIPELINE", "1")
    get_settings.cache_clear()


@pytest.fixture
def pipeline_not_ready(monkeypatch):
    """Giả lập các hàm Pipeline chưa xong → Backend dùng kết quả giả (không phụ thuộc tiến độ Pipeline)."""
    import m26pipeline

    def _not_impl(*a, **k):
        raise NotImplementedError

    for fn in ("detect", "to_coco", "compute_miou", "parse_cvat_logs"):
        monkeypatch.setattr(m26pipeline, fn, _not_impl)


@pytest.fixture
def new_batch(client, make_split, fake_on, pipeline_not_ready):
    """new_batch(n=6, run=False, split='experiment', small=()) → id batch đã tạo (và chạy AI nếu run=True)."""
    counter = {"i": 0}

    def _make(n: int = 6, run: bool = False, split: str = "experiment", small: tuple[str, ...] = ()) -> int:
        counter["i"] += 1
        names = [f"b{counter['i']}-{k:04d}.jpg" for k in range(n)]
        make_split(split, names, small=set(small))
        r = client.post("/batches", json={"name": f"lo-{counter['i']}", "split": split})
        assert r.status_code == 201, r.text
        bid = r.json()["id"]
        if run:
            assert client.post(f"/batches/{bid}/run").status_code == 202
        return bid

    return _make


# ---------------------------------------------------------------- CVAT giả qua HTTP (respx)
CVAT_TOKEN = "cvat_pat_ABCDEFGH12345678wxyz"


@pytest.fixture
def fake_cvat_http():
    """Giả server CVAT ở https://cvat.edufun.ai: token đúng = CVAT_TOKEN, user 'nam' (id 7)."""
    import httpx
    import respx

    class Ctl:
        fail = None  # (status, body) → mọi lời gọi trả lỗi này

        def fail_with(self, status, body=""):
            self.fail = (status, body)

    ctl = Ctl()

    def handler(request: httpx.Request):
        if ctl.fail:
            return httpx.Response(ctl.fail[0], text=ctl.fail[1])
        auth = request.headers.get("authorization", "")
        if auth in (f"Bearer {CVAT_TOKEN}", f"Token {CVAT_TOKEN}"):
            return httpx.Response(200, json={"id": 7, "username": "nam", "is_superuser": False})
        return httpx.Response(401, json={"detail": "Invalid token."})

    with respx.mock(assert_all_called=False) as router:
        router.get("https://cvat.edufun.ai/api/users/self").mock(side_effect=handler)
        router.get("https://app.cvat.ai/api/users/self").mock(side_effect=handler)
        ctl.router = router
        yield ctl


@pytest.fixture
def fake_cvat(monkeypatch):
    """Server CVAT giả (thay cvat-sdk). Mỗi người dùng gọi bằng token của mình."""
    from app.services import cvat_client
    from tests.fakes import FakeCvat

    srv = FakeCvat()
    monkeypatch.setattr(cvat_client, "FACTORY", srv.factory)
    return srv


@pytest.fixture
def connect_cvat(db):
    """connect_cvat(client, token=...) → ghi kết nối CVAT 'ok' thẳng vào DB (bỏ qua bước gọi mạng)."""
    from app.db import repo_cvat_conn
    from app.security import encrypt_token

    def _do(c, token: str | None = None, url: str = "https://cvat.edufun.ai") -> str:
        token = token or f"tok-{c.user['id']}-abcdefgh"
        repo_cvat_conn.upsert(db, c.user["id"], url=url, token_enc=encrypt_token(token),
                              token_last4=token[-4:], cvat_user_id=c.user["id"], cvat_username=c.user["email"])
        return token

    return _do
