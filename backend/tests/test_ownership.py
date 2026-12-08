"""SRS 2.5 SEC-05 – phân quyền theo chủ (chống IDOR) + bắt buộc đăng nhập."""
import pytest

# Mọi endpoint có {id}. Endpoint chưa làm (GĐ4–6) trả 404 vì chưa có route – test vẫn giữ nguyên đến cuối
OWNED = [
    "get /batches/{b}", "get /batches/{b}/invalid", "get /batches/{b}/gates", "post /batches/{b}/run",
    "get /batches/{b}/images", "get /images/{i}", "get /images/{i}/overlay", "get /images/{i}/cvat-url",
    "post /batches/{b}/cvat/push", "put /batches/{b}/cvat/tasks", "post /batches/{b}/cvat/pull",
    "post /batches/{b}/cvat/upload", "post /batches/{b}/measure", "get /metrics/compare?batch_id={b}",
]

PROTECTED = [
    ("get", "/batches"), ("post", "/batches"), ("get", "/batches/1"), ("get", "/batches/1/images"),
    ("post", "/batches/1/run"), ("get", "/images/1"), ("get", "/images/1/overlay"), ("get", "/auth/me"),
]


def _call(c, spec, **fmt):
    """Gửi request HỢP LỆ về dữ liệu, để chắc 404 là do kiểm chủ chứ không phải do lỗi định dạng."""
    m, p = spec.split(" ")
    kw = {}
    if m == "put":
        kw = {"json": [{"kind": "baseline", "cvat_task_id": 1}]}
    elif p.endswith("/cvat/upload"):
        coco = b'{"images": [], "annotations": []}'
        kw = {"data": {"kind": "baseline"}, "files": {"annotations": ("a.json", coco), "events": ("e.json", b"[]")}}
    return getattr(c, m)(p.format(**fmt), **kw)


def test_idor_all_endpoints(two_users, make_split, fake_on, pipeline_not_ready):
    a, b = two_users
    make_split("experiment", ["x1.jpg", "x2.jpg"])
    bid = a.post("/batches", json={"name": "cua-A", "split": "experiment"}).json()["id"]
    assert a.post(f"/batches/{bid}/run").status_code == 202
    img = a.get(f"/batches/{bid}/images").json()["items"][0]["id"]
    assert a.get(f"/images/{img}").status_code == 200  # chủ vẫn xem được
    for spec in OWNED:
        r = _call(b, spec, b=bid, i=img)
        assert r.status_code == 404, f"{spec} → {r.status_code}"
        assert "cua-A" not in r.text and "x1.jpg" not in r.text
    assert b.get("/batches").json() == []
    assert [x["id"] for x in a.get("/batches").json()] == [bid]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_protected_endpoints_401(anon_client, method, path):
    r = getattr(anon_client, method)(path, **({"json": {}} if method == "post" else {}))
    assert r.status_code == 401 and r.json() == {"detail": "Chưa đăng nhập"}


def test_public_endpoints(anon_client):
    assert anon_client.get("/health").status_code == 200


def test_orphan_batches_hidden(client, db):
    db.execute("insert into batches(name, image_dir, status) values ('mo-coi', 'd', 'validated')")
    bid = db.execute("select id from batches where name = 'mo-coi'").fetchone()["id"]
    assert client.get("/batches").json() == []
    assert client.get(f"/batches/{bid}").status_code == 404


def test_batch_owner_recorded(client, db, make_split, fake_on):
    make_split("experiment", ["x1.jpg"])
    bid = client.post("/batches", json={"name": "b", "split": "experiment"}).json()["id"]
    assert db.execute("select user_id from batches where id = %s", (bid,)).fetchone()["user_id"] == client.user["id"]


def test_no_server_paths_in_responses(client, make_split, fake_on, pipeline_not_ready, tmp_path):
    make_split("experiment", ["x1.jpg"])
    bid = client.post("/batches", json={"name": "b", "split": "experiment"}).json()["id"]
    client.post(f"/batches/{bid}/run")
    img = client.get(f"/batches/{bid}/images").json()["items"][0]["id"]
    for path in (f"/batches/{bid}", f"/batches/{bid}/images", f"/images/{img}", "/batches"):
        assert str(tmp_path) not in client.get(path).text, path
