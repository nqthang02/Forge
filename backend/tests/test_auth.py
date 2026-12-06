"""SRS 2.5 – endpoint 19–22 + SEC-01…04, 10, 12, 13."""
import logging

import pytest

from app.config import get_settings
from app.security import token_hash
from tests.conftest import register


def test_register_login_me_logout(anon_client):
    c = anon_client
    r = c.post("/auth/register", json={"email": " An@Vi.Du ", "password": "matkhau-123", "display_name": "An"})
    body = r.json()
    assert r.status_code == 201 and body["email"] == "an@vi.du" and body["display_name"] == "An"
    assert body["cvat"] == {"connected": False, "url": None, "cvat_username": None, "token_last4": None,
                            "status": None, "verified_at": None}
    assert c.get("/auth/me").json()["email"] == "an@vi.du"
    assert c.post("/auth/logout").status_code == 204
    r = c.get("/auth/me")
    assert r.status_code == 401 and r.json() == {"detail": "Chưa đăng nhập"}
    r = c.post("/auth/login", json={"email": "AN@vi.du", "password": "matkhau-123"})
    assert r.status_code == 200 and c.get("/auth/me").status_code == 200


def test_cookie_flags(anon_client, monkeypatch):
    r = anon_client.post("/auth/register", json={"email": "a@b.vn", "password": "matkhau-123"})
    c = r.headers["set-cookie"].lower()
    assert c.startswith("m26_session=") and "httponly" in c and "samesite=lax" in c and "path=/" in c
    assert "max-age=604800" in c and "secure" not in c
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "1")
    get_settings.cache_clear()
    r = anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "matkhau-123"})
    assert "secure" in r.headers["set-cookie"].lower()


def test_session_hash_only_in_db(anon_client, db):
    anon_client.post("/auth/register", json={"email": "a@b.vn", "password": "matkhau-123"})
    cookie = anon_client.cookies.get("m26_session")
    rows = db.execute("select token_hash from sessions").fetchall()
    assert len(rows) == 1 and rows[0]["token_hash"] == token_hash(cookie)
    assert not db.execute("select 1 from sessions where token_hash = %s", (cookie,)).fetchone()


def test_password_stored_hashed(anon_client, db):
    anon_client.post("/auth/register", json={"email": "a@b.vn", "password": "matkhau-123"})
    h = db.execute("select password_hash from users").fetchone()["password_hash"]
    assert h.startswith("$argon2id$") and "matkhau-123" not in h


def test_login_creates_new_session(anon_client, db):
    register(anon_client, "a@b.vn")
    old = anon_client.cookies.get("m26_session")
    anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "matkhau-123"})
    assert anon_client.cookies.get("m26_session") != old


def test_expired_session_401(client, db):
    db.execute("update sessions set expires_at = now() - interval '1 minute'")
    assert client.get("/auth/me").status_code == 401


def test_login_wrong_same_message(anon_client):
    register(anon_client, "a@b.vn")
    anon_client.post("/auth/logout")
    m1 = anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "sai-sai-sai"})
    m2 = anon_client.post("/auth/login", json={"email": "khong@co.vn", "password": "sai-sai-sai"})
    assert m1.status_code == m2.status_code == 401
    assert m1.json() == m2.json() == {"detail": "Email hoặc mật khẩu không đúng"}


def test_login_rate_limit_429(anon_client, db):
    register(anon_client, "a@b.vn")
    anon_client.post("/auth/logout")
    for _ in range(5):
        assert anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "sai-sai-sai"}).status_code == 401
    r = anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "matkhau-123"})
    assert r.status_code == 429 and "15 phút" in r.json()["detail"]
    db.execute("update login_attempts set at = at - interval '16 minutes'")
    assert anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "matkhau-123"}).status_code == 200


def test_success_resets_failure_count(anon_client):
    register(anon_client, "a@b.vn")
    for _ in range(4):
        anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "sai-sai-sai"})
    assert anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "matkhau-123"}).status_code == 200
    for _ in range(4):
        anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "sai-sai-sai"})
    assert anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "matkhau-123"}).status_code == 200


def test_register_duplicate_409(anon_client):
    register(anon_client, "a@b.vn")
    r = anon_client.post("/auth/register", json={"email": "A@B.vn", "password": "matkhau-456"})
    assert r.status_code == 409 and r.json() == {"detail": "Email đã được dùng"}


def test_register_disabled_403(anon_client, monkeypatch):
    monkeypatch.setenv("ALLOW_SIGNUP", "0")
    get_settings.cache_clear()
    assert anon_client.post("/auth/register", json={"email": "a@b.vn", "password": "matkhau-123"}).status_code == 403


@pytest.mark.parametrize("body", [
    {"email": "a@b.vn", "password": "1234567"},           # < 8
    {"email": "a@b.vn", "password": "x" * 129},           # > 128
    {"email": "khong-phai-email", "password": "matkhau-123"},
    {"email": "a@b.vn"},
])
def test_register_invalid_422(anon_client, body):
    assert anon_client.post("/auth/register", json=body).status_code == 422


def test_csrf_foreign_origin_blocked(anon_client):
    r = anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "x" * 8},
                         headers={"Origin": "https://evil.com"})
    assert r.status_code == 403 and r.json() == {"detail": "Nguồn gửi không hợp lệ"}


def test_csrf_allowed_origin_ok(anon_client):
    r = anon_client.post("/auth/register", json={"email": "a@b.vn", "password": "matkhau-123"},
                         headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 201


def test_write_without_origin_or_header_blocked(db):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as raw:  # không có X-Requested-With, không có Origin
        r = raw.post("/auth/login", json={"email": "a@b.vn", "password": "x" * 8})
        assert r.status_code == 403
        assert raw.get("/health").status_code == 200  # GET không bị chặn


def test_security_headers(anon_client):
    h = anon_client.get("/health").headers
    assert h["x-content-type-options"] == "nosniff" and h["referrer-policy"] == "same-origin"
    assert h["x-frame-options"] == "DENY"
    assert anon_client.get("/khong-co").headers["x-frame-options"] == "DENY"


def test_cors_credentials_and_no_wildcard(anon_client):
    r = anon_client.options("/auth/me", headers={"Origin": "http://localhost:5173",
                                                 "Access-Control-Request-Method": "GET"})
    assert r.headers["access-control-allow-credentials"] == "true"
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    r = anon_client.options("/auth/me", headers={"Origin": "https://evil.com", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers


def test_password_never_in_response_or_log(anon_client, caplog):
    caplog.set_level(logging.DEBUG)
    r = anon_client.post("/auth/register", json={"email": "a@b.vn", "password": "BiMat-XYZ-987"})
    r2 = anon_client.post("/auth/login", json={"email": "a@b.vn", "password": "BiMat-XYZ-987"})
    for text in (r.text, r2.text, caplog.text):
        assert "BiMat-XYZ-987" not in text and "argon2" not in text
