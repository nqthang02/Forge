"""SRS 2.5 – endpoint 23–25, SEC-06 (token mã hóa, không lộ), SEC-07 (chống SSRF)."""
import json
import logging
from unittest.mock import ANY

import httpx

from app.security import decrypt_token
from tests.conftest import CVAT_TOKEN as TOKEN


def test_connect_ok(client, fake_cvat_http, db):
    r = client.put("/me/cvat", json={"url": "https://cvat.edufun.ai/", "token": TOKEN})
    assert r.status_code == 200
    assert r.json() == {"connected": True, "url": "https://cvat.edufun.ai", "cvat_username": "nam",
                        "token_last4": "wxyz", "status": "ok", "verified_at": ANY}
    assert r.json()["verified_at"].endswith("Z")
    row = db.execute("select * from cvat_connections").fetchone()
    assert TOKEN not in json.dumps(row, default=str)
    assert decrypt_token(row["token_enc"]) == TOKEN and row["cvat_user_id"] == 7
    me = client.get("/auth/me").json()
    assert me["cvat"]["connected"] is True and me["cvat"]["cvat_username"] == "nam"


def test_token_never_leaks(client, fake_cvat_http, caplog):
    caplog.set_level(logging.DEBUG)
    client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN})
    for p in ("/me/cvat", "/auth/me"):
        assert TOKEN not in client.get(p).text
    fake_cvat_http.fail_with(500, body=f"loi noi bo, token {TOKEN}")
    r = client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN})
    assert r.status_code == 502 and TOKEN not in r.text and TOKEN not in caplog.text


def test_connect_rejected_token_422(client, fake_cvat_http, db):
    r = client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": "sai-token-1234567"})
    assert r.status_code == 422 and "từ chối token" in r.json()["detail"]
    assert db.execute("select count(*) n from cvat_connections").fetchone()["n"] == 0


def test_connect_bad_url_422_without_network(client, fake_cvat_http):
    for url in ("https://evil.com", "http://cvat.edufun.ai", "https://10.0.0.5", "https://cvat.edufun.ai.evil.com"):
        r = client.put("/me/cvat", json={"url": url, "token": TOKEN})
        assert r.status_code == 422, url
    assert fake_cvat_http.router.calls.call_count == 0  # bị chặn trước khi gọi mạng


def test_no_redirect_follow(client, fake_cvat_http):
    fake_cvat_http.router.get("https://cvat.edufun.ai/api/users/self").mock(
        return_value=httpx.Response(302, headers={"location": "http://169.254.169.254/latest"}))
    r = client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN})
    assert r.status_code == 502 and fake_cvat_http.router.calls.call_count == 1


def test_network_error_502(client, fake_cvat_http):
    fake_cvat_http.router.get("https://cvat.edufun.ai/api/users/self").mock(side_effect=httpx.ConnectError("x"))
    r = client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN})
    assert r.status_code == 502 and r.json()["detail"].startswith("Không kết nối được CVAT")


def test_status_and_delete(client, fake_cvat_http, db):
    assert client.get("/me/cvat").json()["connected"] is False
    client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN})
    assert client.delete("/me/cvat").status_code == 204
    assert db.execute("select count(*) n from cvat_connections").fetchone()["n"] == 0
    assert client.get("/me/cvat").json() == {"connected": False, "url": None, "cvat_username": None,
                                             "token_last4": None, "status": None, "verified_at": None}


def test_reconnect_replaces(client, fake_cvat_http, db):
    client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN})
    db.execute("update cvat_connections set status = 'invalid'")
    assert client.get("/me/cvat").json()["connected"] is False
    client.put("/me/cvat", json={"url": "https://app.cvat.ai", "token": TOKEN})
    s = client.get("/me/cvat").json()
    assert s["connected"] is True and s["url"] == "https://app.cvat.ai"
    assert db.execute("select count(*) n from cvat_connections").fetchone()["n"] == 1


def test_connection_per_user(two_users, fake_cvat_http):
    a, b = two_users
    a.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN})
    assert a.get("/me/cvat").json()["connected"] is True
    assert b.get("/me/cvat").json()["connected"] is False
    assert b.delete("/me/cvat").status_code == 204 and a.get("/me/cvat").json()["connected"] is True


def test_requires_login(anon_client):
    assert anon_client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN}).status_code == 401
    assert anon_client.get("/me/cvat").status_code == 401


def test_token_length_validation(client):
    assert client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": "ngan"}).status_code == 422


def test_credentials_helper(client, fake_cvat_http, db):
    import pytest

    from app.errors import Conflict
    from app.services import cvat_conn

    uid = client.user["id"]
    with pytest.raises(Conflict):
        cvat_conn.credentials(db, uid)
    client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN})
    assert cvat_conn.credentials(db, uid) == ("https://cvat.edufun.ai", TOKEN)
    cvat_conn.mark_invalid(db, uid)
    with pytest.raises(Conflict):
        cvat_conn.credentials(db, uid)


# ---------- Nối bằng tài khoản + mật khẩu (Backend tự tạo access token, không lưu mật khẩu) ----------
PASSWORD = "mat-khau-bi-mat-9876"


def _mock_token_create(fake_cvat_http, url="https://cvat.edufun.ai"):
    def handler(request: httpx.Request):
        if request.headers.get("authorization", "") == "Basic " + __import__("base64").b64encode(
                f"nam:{PASSWORD}".encode()).decode():
            body = json.loads(request.content)
            assert body["name"] == "M26 web" and body["read_only"] is False and body["expiry_date"]
            return httpx.Response(201, json={"id": 1, "name": "M26 web", "value": TOKEN})
        return httpx.Response(401, json={"detail": "Invalid username/password."})

    fake_cvat_http.router.post(f"{url}/api/auth/access_tokens").mock(side_effect=handler)
    fake_cvat_http.router.post(f"{url}/api/auth/login").mock(return_value=httpx.Response(400, json={}))


def test_connect_by_login_ok(client, fake_cvat_http, db, caplog):
    caplog.set_level(logging.DEBUG)
    _mock_token_create(fake_cvat_http)
    r = client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "username": "nam", "password": PASSWORD})
    assert r.status_code == 200 and r.json()["cvat_username"] == "nam" and r.json()["token_last4"] == "wxyz"
    row = db.execute("select * from cvat_connections").fetchone()
    assert decrypt_token(row["token_enc"]) == TOKEN
    assert PASSWORD not in json.dumps(row, default=str) and PASSWORD not in caplog.text and PASSWORD not in r.text


def test_connect_by_login_wrong_password_422(client, fake_cvat_http, db):
    _mock_token_create(fake_cvat_http)
    r = client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "username": "nam", "password": "SaiMatKhau#42"})
    detail = r.json()["detail"]
    assert r.status_code == 422 and "tên đăng nhập “nam”" in detail and "https://cvat.edufun.ai" in detail
    assert "SaiMatKhau#42" not in r.text  # không lộ mật khẩu
    assert db.execute("select count(*) n from cvat_connections").fetchone()["n"] == 0


def test_connect_by_login_email_uses_email_field(client, fake_cvat_http):
    _mock_token_create(fake_cvat_http)
    route = fake_cvat_http.router.routes[-1]  # POST /api/auth/login (trả 400)
    r = client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "username": "nam@vi.du", "password": "sai"})
    assert r.status_code == 422 and "email “nam@vi.du”" in r.json()["detail"]
    assert json.loads(route.calls.last.request.content) == {"email": "nam@vi.du", "password": "sai"}


def test_connect_body_needs_exactly_one_way(client, fake_cvat_http):
    for body in ({"url": "https://cvat.edufun.ai"},
                 {"url": "https://cvat.edufun.ai", "token": TOKEN, "username": "nam", "password": PASSWORD},
                 {"url": "https://cvat.edufun.ai", "username": "nam"}):
        assert client.put("/me/cvat", json=body).status_code == 422, body
    assert fake_cvat_http.router.calls.call_count == 0


def test_connect_by_login_bad_url_without_network(client, fake_cvat_http):
    r = client.put("/me/cvat", json={"url": "https://evil.com", "username": "nam", "password": PASSWORD})
    assert r.status_code == 422 and fake_cvat_http.router.calls.call_count == 0


def test_health_lists_local_cvat_when_enabled(client, monkeypatch):
    from app.config import get_settings
    assert "http://localhost:8080" not in client.get("/health").json()["cvat_servers"]
    monkeypatch.setattr(get_settings(), "allow_insecure_cvat", True)
    servers = client.get("/health").json()["cvat_servers"]
    assert servers[0] == "http://localhost:8080" and "https://cvat.edufun.ai" in servers
