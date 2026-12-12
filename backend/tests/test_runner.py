import pytest
from m26pipeline.types import ImageQC

from app.services import pipeline as pl
from app.services.runner import recover_interrupted, run_batch


def status(client, bid):
    return client.get(f"/batches/{bid}").json()


def test_run_returns_202_and_finishes(client, new_batch):
    bid = new_batch(6)
    r = client.post(f"/batches/{bid}/run")
    assert r.status_code == 202 and r.json() == {"batch_id": bid, "status": "ai_running"}
    d = status(client, bid)  # TestClient chạy BackgroundTasks xong trước khi trả
    assert d["status"] == "ai_done" and d["error"] is None
    assert d["progress"] == {"done": 6, "total": 6}
    assert sum(d["risk_counts"].values()) == 6
    assert d["sample_counts"]["yellow"] <= d["risk_counts"]["yellow"]


def test_run_wrong_state_409(client, new_batch, db):
    bid = new_batch(2, run=True)
    assert client.post(f"/batches/{bid}/run").status_code == 409  # ai_done
    db.execute("update batches set status = 'ai_running' where id = %s", (bid,))
    r = client.post(f"/batches/{bid}/run")
    assert r.status_code == 409 and "ai_running" in r.json()["detail"]


def test_one_image_error_continues(client, new_batch, monkeypatch, db):
    bid = new_batch(3)
    real = pl.process_image

    def flaky(path, *a, **k):
        if path.endswith("0001.jpg"):
            raise RuntimeError("SAM2 hết bộ nhớ")
        return real(path, *a, **k)

    monkeypatch.setattr(pl, "process_image", flaky)
    client.post(f"/batches/{bid}/run")
    d = status(client, bid)
    assert d["status"] == "ai_done" and d["progress"]["done"] == 3 and sum(d["risk_counts"].values()) == 2
    err = db.execute("select error from images where file_name like '%%0001.jpg'").fetchone()["error"]
    assert "SAM2 hết bộ nhớ" in err


def test_all_images_error_failed_then_retry(client, new_batch, monkeypatch):
    bid = new_batch(2)
    real = pl.process_image
    monkeypatch.setattr(pl, "process_image", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hỏng")))
    client.post(f"/batches/{bid}/run")
    d = status(client, bid)
    assert d["status"] == "failed" and "Mọi ảnh đều lỗi" in d["error"]
    monkeypatch.setattr(pl, "process_image", real)
    assert client.post(f"/batches/{bid}/run").status_code == 202
    assert status(client, bid)["status"] == "ai_done"


def test_restart_marks_failed_and_resume_no_duplicates(client, new_batch, monkeypatch, db):
    bid = new_batch(3)
    real = pl.process_image
    calls = []

    def die_on_second(path, *a, **k):
        calls.append(path)
        if len(calls) == 2:
            raise SystemExit("server tắt")  # không phải Exception → cắt ngang như tắt server
        return real(path, *a, **k)

    monkeypatch.setattr(pl, "process_image", die_on_second)
    db.execute("update batches set status = 'ai_running' where id = %s", (bid,))
    with pytest.raises(SystemExit):
        run_batch(bid)
    n_first = db.execute("select count(*) n from predictions").fetchone()["n"]
    assert db.execute("select count(*) n from images where risk is not null").fetchone()["n"] == 1

    assert recover_interrupted(db) == 1
    d = status(client, bid)
    assert d["status"] == "failed" and d["error"] == "server_restarted"

    monkeypatch.setattr(pl, "process_image", real)
    assert client.post(f"/batches/{bid}/run").status_code == 202
    d = status(client, bid)
    assert d["status"] == "ai_done" and d["progress"]["done"] == 3
    first_img = db.execute("select id from images order by file_name limit 1").fetchone()["id"]
    assert db.execute("select count(*) n from predictions where image_id = %s", (first_img,)).fetchone()["n"] \
        <= n_first  # ảnh đã chạy không bị chạy lại / nhân đôi
    assert len(calls) == 2  # lần 2 không gọi lại die_on_second


def test_image_without_objects(client, new_batch, monkeypatch, db):
    bid = new_batch(1)

    def empty(path, model, qc_model, th, overlay):
        overlay.write_bytes(b"\x89PNG\r\n\x1a\n")
        return ImageQC(image_id="x", risk="red", score=0.0, objects=[], reasons=["no_objects"],
                       in_review_sample=True), (720, 1280)

    monkeypatch.setattr(pl, "process_image", empty)
    client.post(f"/batches/{bid}/run")
    img = db.execute("select * from images where valid").fetchone()
    assert img["risk"] == "red" and img["overlay_path"] and img["reasons"] == ["no_objects"]
    assert db.execute("select count(*) n from predictions").fetchone()["n"] == 0


def test_min_one_sample_per_nonempty_group(client, new_batch, monkeypatch):
    """Nhóm Vàng/Xanh có ảnh thì Cổng D luôn có ít nhất 1 ảnh mẫu (lấy mẫu theo hash có thể ra 0)."""
    real = pl.process_image

    def no_sample(*a, **k):
        qc, size = real(*a, **k)
        if qc.risk != "red":
            qc.in_review_sample = False
        return qc, size

    monkeypatch.setattr(pl, "process_image", no_sample)
    bid = new_batch(12)
    client.post(f"/batches/{bid}/run")
    d = status(client, bid)
    for risk in ("yellow", "green"):
        expected = 1 if d["risk_counts"][risk] > 0 else 0
        assert d["sample_counts"][risk] == expected


def test_min_one_sample_per_nonempty_group(client, new_batch, monkeypatch):
    """Nhóm Vàng/Xanh có ảnh thì Cổng D luôn có ít nhất 1 ảnh mẫu (lấy mẫu theo hash có thể ra 0)."""
    real = pl.process_image

    def no_sample(*a, **k):
        qc, size = real(*a, **k)
        if qc.risk != "red":
            qc.in_review_sample = False
        return qc, size

    monkeypatch.setattr(pl, "process_image", no_sample)
    bid = new_batch(12)
    client.post(f"/batches/{bid}/run")
    d = status(client, bid)
    for risk in ("yellow", "green"):
        expected = 1 if d["risk_counts"][risk] > 0 else 0
        assert d["sample_counts"][risk] == expected


def test_running_marker_file(monkeypatch, tmp_path):
    """Có M26_RUNNING_DIR → file batch-<id>.running tồn tại khi đang chạy, mất khi xong (kể cả khi lỗi)."""
    from app.services import runner

    d = tmp_path / "running"
    seen = []
    monkeypatch.setenv("M26_RUNNING_DIR", str(d))
    monkeypatch.setattr(runner, "_run_batch", lambda bid: seen.append((d / f"batch-{bid}.running").exists()))
    runner.run_batch(7)
    assert seen == [True] and not list(d.iterdir())

    def boom(bid):
        raise RuntimeError("x")
    monkeypatch.setattr(runner, "_run_batch", boom)
    with pytest.raises(RuntimeError):
        runner.run_batch(8)
    assert not list(d.iterdir())


def test_no_marker_without_env(monkeypatch, tmp_path):
    from app.services import runner

    monkeypatch.delenv("M26_RUNNING_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runner, "_run_batch", lambda bid: None)
    runner.run_batch(1)
    assert not list(tmp_path.rglob("*.running"))
