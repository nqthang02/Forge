"""CVAT_PUBLIC_URL: CVAT của máy host qua link công khai đổi tên (Cloudflare Quick Tunnel)."""
import json

import pytest

from app.config import get_settings
from app.errors import Invalid
from app.middleware import same_origin
from app.security import check_cvat_url
from app.services import cvat_rehost

OLD = "https://old-name-here.trycloudflare.com"
NEW = "https://new-name-here.trycloudflare.com"
OTHER = "https://another-host.trycloudflare.com"


def _public(monkeypatch, url: str):
    monkeypatch.setenv("CVAT_PUBLIC_URL", url)
    get_settings.cache_clear()


def test_public_url_allowed_and_listed_first(monkeypatch):
    _public(monkeypatch, NEW + "/")
    s = get_settings()
    assert s.cvat_public_url == NEW and s.cvat_public_host == "new-name-here.trycloudflare.com"
    assert s.cvat_servers[0] == NEW and "https://cvat.edufun.ai" in s.cvat_servers
    assert check_cvat_url(NEW + "/tasks") == NEW
    with pytest.raises(Invalid, match="không nằm trong danh sách"):
        check_cvat_url(OTHER)  # chỉ host của máy này, không mở cả *.trycloudflare.com


def test_public_url_unset_keeps_old_rules(monkeypatch):
    _public(monkeypatch, "")  # đặt rỗng (xóa biến thì pydantic lại đọc .env thật của máy host)
    assert get_settings().cvat_public_host == ""
    with pytest.raises(Invalid):
        check_cvat_url(NEW)


@pytest.mark.parametrize("bad", ["http://x.trycloudflare.com", "https://x.trycloudflare.com/path", "x.com"])
def test_public_url_must_be_bare_https(monkeypatch, bad):
    _public(monkeypatch, bad)
    with pytest.raises(ValueError, match="CVAT_PUBLIC_URL"):
        get_settings()


def test_same_origin():
    assert same_origin("https://abc.trycloudflare.com", "abc.trycloudflare.com")
    assert same_origin("http://localhost:8088", "localhost:8088")
    assert not same_origin("https://evil.example", "abc.trycloudflare.com")
    assert not same_origin("https://abc.trycloudflare.com", None)
    assert not same_origin("null", "abc.trycloudflare.com")


def test_write_from_same_origin_passes_origin_check(anon_client):
    host = "some-tunnel.trycloudflare.com"
    body = {"email": "nobody@example.com", "password": "matkhau-sai-1"}
    r = anon_client.post("/auth/login", json=body, headers={"Origin": f"https://{host}", "Host": host})
    assert r.status_code == 401  # qua kiểm tra nguồn, tới bước xác thực
    r = anon_client.post("/auth/login", json=body, headers={"Origin": "https://evil.example", "Host": host})
    assert r.status_code == 403


def _seed(db, base: str) -> tuple[int, int]:
    uid = db.execute("insert into users (email, password_hash) values ('a@x.vn', 'h') returning id").fetchone()["id"]
    db.execute("""insert into cvat_connections (user_id, url, token_enc, token_last4, cvat_user_id, cvat_username,
                  status, verified_at) values (%s, %s, 'enc', '1234', 7, 'ann', 'ok', now())""", (uid, base))
    bid = db.execute(
        """insert into batches (name, image_dir, status, user_id, cvat_project_url, cvat_server)
           values ('b', 'd', 'in_cvat', %s, %s, %s) returning id""",
        (uid, f"{base}/projects/3", json.dumps({"url": base, "version": "2.83.0"}))).fetchone()["id"]
    db.execute("insert into cvat_tasks (batch_id, kind, cvat_task_id, url) values (%s, 'baseline', 9, %s)",
               (bid, f"{base}/tasks/9"))
    return uid, bid


def test_sync_rewrites_old_link_and_leaves_other_hosts(db, tmp_path):
    uid, bid = _seed(db, OLD)
    other = db.execute("insert into users (email, password_hash) values ('b@x.vn', 'h') returning id").fetchone()["id"]
    db.execute("""insert into cvat_connections (user_id, url, token_enc, token_last4, cvat_user_id, cvat_username,
                  status, verified_at) values (%s, %s, 'enc', '5678', 8, 'b', 'ok', now())""", (other, OTHER))

    assert cvat_rehost.sync(db, OLD, tmp_path) is None  # lần đầu: chỉ ghi nhớ link
    assert (tmp_path / cvat_rehost.STATE_FILE).read_text().strip() == OLD

    changed = cvat_rehost.sync(db, NEW, tmp_path)
    assert changed == {"cvat_connections": 1, "cvat_tasks": 1, "batches.cvat_project_url": 1,
                       "batches.cvat_server": 1}
    q = lambda sql, *a: db.execute(sql, a).fetchone()  # noqa: E731
    assert q("select url from cvat_connections where user_id = %s", uid)["url"] == NEW
    assert q("select url from cvat_connections where user_id = %s", other)["url"] == OTHER  # máy host khác
    assert q("select url from cvat_tasks where batch_id = %s", bid)["url"] == f"{NEW}/tasks/9"
    b = q("select cvat_project_url, cvat_server from batches where id = %s", bid)
    assert b["cvat_project_url"] == f"{NEW}/projects/3"
    assert b["cvat_server"] == {"url": NEW, "version": "2.83.0"}
    assert (tmp_path / cvat_rehost.STATE_FILE).read_text().strip() == NEW
    assert cvat_rehost.sync(db, NEW, tmp_path) is None  # không đổi → không làm gì


def test_sync_noop_without_public_url(db, tmp_path):
    assert cvat_rehost.sync(db, "", tmp_path) is None
    assert not (tmp_path / cvat_rehost.STATE_FILE).exists()
