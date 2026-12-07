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
