"""SRS 2.5 – đẩy lên CVAT của chủ batch, nhập tay, link (endpoint 10–12)."""
from tests.helpers import assert_matches_example


def _batch(c, make_split, n=8, **body):
    make_split("experiment", [f"p{i:02d}.jpg" for i in range(n)])
    bid = c.post("/batches", json={"name": "lo1", "split": "experiment", **body}).json()["id"]
    assert c.post(f"/batches/{bid}/run").status_code == 202
    return bid


def _imgs(db, bid):
    return db.execute("select * from images where batch_id = %s and valid order by file_name", (bid,)).fetchall()


def test_push_creates_tasks_in_owner_account(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat,
                                             connect_cvat):
    tok = connect_cvat(client)
    bid = _batch(client, make_split)
    r = client.post(f"/batches/{bid}/cvat/push")
    assert r.status_code == 200 and r.json() == {"batch_id": bid, "status": "in_cvat"}
    assert all(t.owner == tok for t in fake_cvat.tasks.values())
    assert fake_cvat.project_names(tok) == {"lo1": 900}  # project mang tên batch
    assert all(t.project_id == 900 for t in fake_cvat.tasks.values())
    d = client.get(f"/batches/{bid}").json()
    assert_matches_example(d, "04-batch-detail")
    assert {t["kind"] for t in d["cvat_tasks"]} == {n.split("_", 1)[1] for n in fake_cvat.names()}
    assert all(len(t["job_ids"]) == 1 for t in d["cvat_tasks"])  # 1 job/task, không giao job


def test_push_experiment_split_halves(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    connect_cvat(client)
    bid = _batch(client, make_split, baseline_half="H2")
    client.post(f"/batches/{bid}/cvat/push")
    imgs = {i["file_name"]: i for i in _imgs(db, bid)}
    base = set(fake_cvat.by_name("lo1_baseline").images)
    pilot = {n for t in fake_cvat.tasks.values() if "pilot" in t.name for n in t.images}
    assert base == {n for n, i in imgs.items() if i["half"] == "H2"}
    assert pilot == {n for n, i in imgs.items() if i["half"] == "H1"} and not base & pilot
    assert fake_cvat.by_name("lo1_baseline").coco is None  # Baseline không có nhãn gợi ý
    for t in fake_cvat.tasks.values():
        if "pilot" in t.name:
            scores = [imgs[n]["qc_score"] for n in t.images]
            assert scores == sorted(scores) and t.coco is not None  # rủi ro cao trước, có mask gợi ý
            assert [c["file_name"] for c in t.coco["images"]] == t.images


def test_push_normal_batch_no_baseline_task(client, db, import_root, fake_on, pipeline_not_ready, fake_cvat,
                                            connect_cvat):
    from tests.conftest import make_jpg

    connect_cvat(client)
    for i in range(5):
        make_jpg(import_root / "lo" / f"t{i}.jpg", seed=i)
    bid = client.post("/batches", json={"name": "thuong", "image_dir": "lo"}).json()["id"]
    client.post(f"/batches/{bid}/run")
    client.post(f"/batches/{bid}/cvat/push")
    assert not any(n.endswith("_baseline") for n in fake_cvat.names())
    assert sum(len(t.images) for t in fake_cvat.tasks.values()) == 5


def test_push_requires_connection_409(client, make_split, fake_on, pipeline_not_ready, fake_cvat):
    bid = _batch(client, make_split)
    r = client.post(f"/batches/{bid}/cvat/push")
    assert r.status_code == 409 and "Kết nối CVAT" in r.json()["detail"] and not fake_cvat.tasks


def test_push_twice_409(client, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    connect_cvat(client)
    bid = _batch(client, make_split)
    client.post(f"/batches/{bid}/cvat/push")
    n = len(fake_cvat.tasks)
    assert client.post(f"/batches/{bid}/cvat/push").status_code == 409 and len(fake_cvat.tasks) == n


def test_push_before_ai_done_409(client, make_split, fake_on, fake_cvat, connect_cvat):
    connect_cvat(client)
    make_split("experiment", ["a.jpg"])
    bid = client.post("/batches", json={"name": "x", "split": "experiment"}).json()["id"]
    assert client.post(f"/batches/{bid}/cvat/push").status_code == 409


def test_push_partial_failure_resumes(client, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    connect_cvat(client)
    bid = _batch(client, make_split)
    fake_cvat.fail_on = {"lo1_baseline"}
    r = client.post(f"/batches/{bid}/cvat/push")
    assert r.status_code == 502 and client.get(f"/batches/{bid}").json()["status"] == "ai_done"
    created = len(fake_cvat.tasks)
    fake_cvat.fail_on = set()
    assert client.post(f"/batches/{bid}/cvat/push").json()["status"] == "in_cvat"
    assert len(fake_cvat.tasks) == created + 1 and len(set(fake_cvat.names())) == len(fake_cvat.names())


def test_push_with_revoked_token(client, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    tok = connect_cvat(client)
    bid = _batch(client, make_split)
    fake_cvat.revoked.add(tok)
    r = client.post(f"/batches/{bid}/cvat/push")
    assert r.status_code == 409 and "nối lại" in r.json()["detail"]
    assert client.get("/me/cvat").json()["status"] == "invalid"
    assert client.get(f"/batches/{bid}").json()["status"] == "ai_done"
    assert tok not in r.text


def test_cvat_url_by_branch(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    connect_cvat(client)
    bid = _batch(client, make_split)
    assert client.get(f"/images/{_imgs(db, bid)[0]['id']}/cvat-url").status_code == 409  # chưa đẩy
    client.post(f"/batches/{bid}/cvat/push")
    for img in _imgs(db, bid):
        if img["half"] == "H1":  # nửa Baseline (mặc định H1)
            t = fake_cvat.by_name("lo1_baseline")
            url = client.get(f"/images/{img['id']}/cvat-url?branch=baseline").json()["url"]
            assert url == f"https://cvat.edufun.ai/tasks/{t.id}/jobs/{t.id * 10}?frame={t.images.index(img['file_name'])}"
            assert client.get(f"/images/{img['id']}/cvat-url?branch=pilot").status_code == 404
        else:
            t = fake_cvat.by_name(f"lo1_pilot_{img['risk']}")
            url = client.get(f"/images/{img['id']}/cvat-url").json()["url"]
            assert url.endswith(f"/tasks/{t.id}/jobs/{t.id * 10}?frame={t.images.index(img['file_name'])}")
    assert client.get(f"/images/{img['id']}/cvat-url?branch=khac").status_code == 422


def test_manual_tasks(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    tok = connect_cvat(client)
    bid = _batch(client, make_split)
    from app.services.cvat_flow import plan_tasks

    batch = db.execute("select * from batches where id = %s", (bid,)).fetchone()
    imgs = db.execute("select * from images where batch_id = %s and valid", (bid,)).fetchall()
    plan = plan_tasks(batch, imgs)
    me = fake_cvat.factory("https://cvat.edufun.ai", tok)
    ids = {k: me.create_task(f"tay_{k}", 1, [i["path"] for i in reversed(v)]) for k, v in plan.items()}
    body = [{"kind": k, "cvat_task_id": t} for k, t in ids.items()]
    r = client.put(f"/batches/{bid}/cvat/tasks", json=body)
    assert r.status_code == 200 and r.json()["status"] == "in_cvat"
    first = plan["baseline"][0]
    url = client.get(f"/images/{first['id']}/cvat-url?branch=baseline").json()["url"]
    assert url.endswith(f"frame={len(plan['baseline']) - 1}")  # thứ tự frame lấy theo task thật trên CVAT


def test_manual_tasks_validation(client, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    connect_cvat(client)
    bid = _batch(client, make_split)
    other = fake_cvat.factory("https://cvat.edufun.ai", "token-nguoi-khac").create_task("x", 1, ["a.jpg"])
    dup = [{"kind": "baseline", "cvat_task_id": 5}, {"kind": "baseline", "cvat_task_id": 6}]
    assert client.put(f"/batches/{bid}/cvat/tasks", json=dup).status_code == 422
    r = client.put(f"/batches/{bid}/cvat/tasks", json=[{"kind": "baseline", "cvat_task_id": other}])
    assert r.status_code == 422 and "không thuộc tài khoản" in r.json()["detail"]
    assert client.put(f"/batches/{bid}/cvat/tasks", json=[{"kind": "pilot", "cvat_task_id": 1}]).status_code == 422


# ---------------------------------------------------------------- 10/12: project theo batch, frame, import lại


def test_project_named_after_batch_and_detail_link(client, make_split, fake_on, pipeline_not_ready, fake_cvat,
                                                   connect_cvat):
    tok = connect_cvat(client)
    bid = _batch(client, make_split)
    client.post(f"/batches/{bid}/cvat/push")
    d = client.get(f"/batches/{bid}").json()
    pid = fake_cvat.project_names(tok)["lo1"]
    assert d["cvat_project_url"] == f"https://cvat.edufun.ai/projects/{pid}"
    # DO-00 tự động: ghi server CVAT của batch lúc đẩy
    assert d["cvat_server"]["url"] == "https://cvat.edufun.ai"
    assert d["cvat_server"]["version"] == "2.76.0" and d["cvat_server"]["sam2"] is True
    # mỗi kind đúng 1 task, cùng nằm trong project của batch
    kinds = sorted(t.name for t in fake_cvat.tasks.values() if t.project_id == pid)
    assert kinds == sorted(f"lo1_{t['kind']}" for t in d["cvat_tasks"])


def test_same_batch_name_gets_own_project(client, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    tok = connect_cvat(client)
    b1 = _batch(client, make_split)
    client.post(f"/batches/{b1}/cvat/push")
    b2 = client.post("/batches", json={"name": "lo1", "split": "experiment"}).json()["id"]
    client.post(f"/batches/{b2}/run")
    client.post(f"/batches/{b2}/cvat/push")
    projects = fake_cvat.project_names(tok)
    assert set(projects) == {"lo1", f"lo1 (batch #{b2})"}
    p1, p2 = projects["lo1"], projects[f"lo1 (batch #{b2})"]
    t1 = {t.id for t in fake_cvat.tasks.values() if t.project_id == p1}
    t2 = {t.id for t in fake_cvat.tasks.values() if t.project_id == p2}
    assert t1 and t2 and not t1 & t2  # task hai batch không trộn


def test_project_deleted_on_cvat_is_recreated(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat,
                                              connect_cvat):
    tok = connect_cvat(client)
    bid = _batch(client, make_split)
    fake_cvat.fail_on = {"lo1_baseline"}
    client.post(f"/batches/{bid}/cvat/push")  # project + vài task đã tạo, baseline lỗi
    old = fake_cvat.project_names(tok)["lo1"]
    del fake_cvat.projects[old]  # người dùng xoá project trên CVAT
    fake_cvat.fail_on = set()
    client.post(f"/batches/{bid}/cvat/push")
    assert old not in fake_cvat.project_names(tok).values() and "lo1" in fake_cvat.project_names(tok)


def test_frames_follow_cvat_order(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    connect_cvat(client)
    bid = _batch(client, make_split)
    fake_cvat.reverse_frames = True  # CVAT xếp ảnh khác thứ tự đã gửi
    client.post(f"/batches/{bid}/cvat/push")
    for img in _imgs(db, bid):
        kind = "baseline" if img["half"] == "H1" else f"pilot_{img['risk']}"
        t = fake_cvat.by_name(f"lo1_{kind}")
        frame = img["baseline_frame"] if kind == "baseline" else img["pilot_frame"]
        assert frame == t.images.index(img["file_name"])


def test_import_failure_is_retried_without_duplicate_task(client, db, make_split, fake_on, pipeline_not_ready,
                                                          fake_cvat, connect_cvat):
    connect_cvat(client)
    bid = _batch(client, make_split)
    fake_cvat.fail_on = {"import_coco"}
    assert client.post(f"/batches/{bid}/cvat/push").status_code == 502
    n = len(fake_cvat.tasks)
    assert n == 1 and next(iter(fake_cvat.tasks.values())).coco is None  # task đầu tạo xong, import hỏng
    fake_cvat.fail_on = set()
    assert client.post(f"/batches/{bid}/cvat/push").json()["status"] == "in_cvat"
    pilot = [t for t in fake_cvat.tasks.values() if "pilot" in t.name]
    assert all(t.coco is not None for t in pilot)  # task cũ được import tiếp
    assert len(set(fake_cvat.names())) == len(fake_cvat.names())  # không tạo trùng


# ---------- Đẩy lên CVAT ĐANG NỐI (local hay online) ----------
LOCAL = "http://localhost:8080"


def test_push_goes_to_connected_local_cvat(client, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    connect_cvat(client, url=LOCAL)
    bid = _batch(client, make_split)
    assert client.post(f"/batches/{bid}/cvat/push").json()["status"] == "in_cvat"
    tasks = client.get(f"/batches/{bid}").json()["cvat_tasks"]
    assert tasks and all(t["url"].startswith(f"{LOCAL}/tasks/") for t in tasks)


def test_push_after_switching_server_recreates_tasks(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat,
                                                     connect_cvat):
    connect_cvat(client)  # cvat.edufun.ai
    bid = _batch(client, make_split)
    fake_cvat.fail_on = {"lo1_baseline"}
    assert client.post(f"/batches/{bid}/cvat/push").status_code == 502  # đẩy dở trên server online
    fake_cvat.fail_on = set()
    connect_cvat(client, token="tok-local-abcdefgh", url=LOCAL)  # đổi sang CVAT local
    assert client.post(f"/batches/{bid}/cvat/push").json()["status"] == "in_cvat"
    rows = db.execute("select url from cvat_tasks where batch_id = %s", (bid,)).fetchall()
    assert rows and all(r["url"].startswith(f"{LOCAL}/tasks/") for r in rows)  # không giữ task của server cũ


def test_push_missing_image_files_409_before_cvat(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat,
                                                  connect_cvat):
    from app.services import storage
    connect_cvat(client, url=LOCAL)
    bid = _batch(client, make_split)
    storage.from_db(_imgs(db, bid)[0]["path"]).unlink()  # ảnh nằm trên máy khác
    r = client.post(f"/batches/{bid}/cvat/push")
    assert r.status_code == 409 and "không có 1 file ảnh" in r.json()["detail"]
    assert fake_cvat.tasks == {} and client.get(f"/batches/{bid}").json()["status"] == "ai_done"


def test_pull_from_other_server_409(client, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    connect_cvat(client)
    bid = _batch(client, make_split)
    assert client.post(f"/batches/{bid}/cvat/push").json()["status"] == "in_cvat"
    connect_cvat(client, token="tok-local-abcdefgh", url=LOCAL)
    r = client.post(f"/batches/{bid}/cvat/pull")
    assert r.status_code == 409 and "https://cvat.edufun.ai" in r.json()["detail"] and LOCAL in r.json()["detail"]
    assert client.get(f"/batches/{bid}").status_code == 200  # trang batch không hỏng khi đổi server
