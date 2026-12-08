"""Endpoint 17, 18 + trạng thái job CVAT (SRS FR-B11–B13, bản 2.5: cần đăng nhập)."""
import json

import pytest

from app.config import get_settings


@pytest.fixture
def results_dir(tmp_path, monkeypatch):
    from app import config

    root = tmp_path / "repo"
    (root / "experiments" / "results").mkdir(parents=True)
    monkeypatch.setattr(config, "REPO_ROOT", root)
    get_settings.cache_clear()
    monkeypatch.setattr(get_settings(), "repo_root", root)
    return root / "experiments" / "results"


def test_experiment_ok(client, results_dir):
    (results_dir / "qc_by_risk.json").write_text(json.dumps({"red": {"miou": 0.5}}))
    assert client.get("/experiments/qc_by_risk").json() == {"red": {"miou": 0.5}}


def test_experiment_missing_404(client, results_dir):
    r = client.get("/experiments/oracle_box")
    assert r.status_code == 404 and r.json() == {"detail": "Không có kết quả oracle_box"}


@pytest.mark.parametrize("name", ["..%2F..%2F.env", "secrets", "compare_abc", "compare_1.json", "%2Fetc%2Fpasswd"])
def test_experiment_names_rejected(client, results_dir, name):
    assert client.get(f"/experiments/{name}").status_code == 404


def test_experiment_compare_name(client, results_dir):
    (results_dir / "compare_3.json").write_text("{}")
    assert client.get("/experiments/compare_3").status_code == 200


def test_experiments_require_login_401(anon_client):
    assert anon_client.get("/experiments/qc_by_risk").status_code == 401
    assert anon_client.get("/models").status_code == 401


def test_models_seeded(client, db, tmp_path, monkeypatch):
    from m26pipeline import config as pcfg

    from app.services.models_seed import seed_models

    for d in ("PRETRAINED_DIR", "FINETUNED_DIR", "QC_MODELS_DIR"):
        (tmp_path / d).mkdir()
        monkeypatch.setattr(pcfg, d, tmp_path / d)
    (tmp_path / "FINETUNED_DIR" / "v1.pt").write_bytes(b"x")
    (tmp_path / "QC_MODELS_DIR" / "qc-1.joblib").write_bytes(b"x")
    (tmp_path / "QC_MODELS_DIR" / "qc-2.joblib").write_bytes(b"x")
    seed_models(db)
    m = {x["name"]: x for x in client.get("/models").json()}
    assert m["v0"]["active"] and "v1" not in m  # v1.pt thiếu decoder sam_v1 → không hợp lệ
    assert not m["qc-1"]["active"] and not m["qc-2"]["active"]  # không có active_qc → không lấy "số lớn nhất"


def test_models_follow_gold_active_set(client, db, tmp_path, monkeypatch):
    """Yêu cầu Pipeline 08/12 việc 3: bộ v8 = v8.pt + sam_v8/ + qc-8 theo gold_v0_v1.json."""
    from m26pipeline import config as pcfg

    from app.services import models_seed

    for d in ("PRETRAINED_DIR", "FINETUNED_DIR", "QC_MODELS_DIR"):
        (tmp_path / d).mkdir()
        monkeypatch.setattr(pcfg, d, tmp_path / d)
    fin = tmp_path / "FINETUNED_DIR"
    for v in ("v8", "v1cpu", "smoke_a"):
        (fin / f"{v}.pt").write_bytes(b"x")
    (fin / "sam_v8").mkdir()
    (fin / "sam_v8" / "sam2.1_t.pt").write_bytes(b"x")
    for q in ("qc-8", "qc-9"):
        (tmp_path / "QC_MODELS_DIR" / f"{q}.joblib").write_bytes(b"x")
    gold = {"active": "v8", "active_sam": "sam_v8", "active_qc": "qc-8", "v8": {"miou": 0.658}}
    monkeypatch.setattr(models_seed, "_gold", lambda: gold)
    db.execute("insert into model_versions (name, kind, path, metrics, active) values ('v1cpu','detector','x','{}',true)")
    models_seed.seed_models(db)
    m = {x["name"]: x for x in client.get("/models").json()}
    assert m["v8"]["active"] and m["v8"]["metrics"] == {"miou": 0.658} and not m["v0"]["active"]
    assert m["qc-8"]["active"] and not m["qc-9"]["active"]
    assert "smoke_a" not in m and not m["v1cpu"]["active"]  # dòng cũ không hợp lệ bị tắt active

    monkeypatch.setattr(models_seed, "_gold", lambda: {**gold, "active": "v9", "active_qc": "qc-7"})
    models_seed.seed_models(db)  # chọn model thiếu file → v0, QC theo luật
    m = {x["name"]: x for x in client.get("/models").json()}
    assert m["v0"]["active"] and not m["v8"]["active"] and not any(x["active"] for x in m.values() if x["kind"] == "qc")


def test_models_default_v0(client):
    assert client.get("/models").json()[0]["name"] == "v0"


@pytest.fixture
def in_cvat(client, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat, db):
    tok = connect_cvat(client)
    make_split("experiment", [f"j{i}.jpg" for i in range(6)])
    bid = client.post("/batches", json={"name": "lo", "split": "experiment"}).json()["id"]
    client.post(f"/batches/{bid}/run")
    client.post(f"/batches/{bid}/cvat/push")
    db.execute("update cvat_tasks set jobs_checked_at = now() - interval '1 minute'")
    return bid, tok


def test_batch_detail_shows_job_stage(client, in_cvat, fake_cvat):
    bid, _ = in_cvat
    fake_cvat.job_state = ("validation", "new")
    t = client.get(f"/batches/{bid}").json()["cvat_tasks"][0]
    assert (t["stage"], t["state"]) == ("validation", "new")


def test_job_refresh_cached_30s(client, in_cvat, fake_cvat):
    bid, _ = in_cvat
    client.get(f"/batches/{bid}")
    fake_cvat.job_state = ("acceptance", "completed")
    assert client.get(f"/batches/{bid}").json()["cvat_tasks"][0]["stage"] == "annotation"  # trong 30 s: giữ cũ


def test_batch_detail_survives_cvat_down(client, in_cvat, fake_cvat):
    bid, _ = in_cvat
    fake_cvat.fail_on = {"get_jobs"}
    assert client.get(f"/batches/{bid}").status_code == 200


def test_job_refresh_survives_revoked_token(client, in_cvat, fake_cvat):
    bid, tok = in_cvat
    fake_cvat.revoked.add(tok)
    assert client.get(f"/batches/{bid}").status_code == 200
    assert client.get("/me/cvat").json()["status"] == "ok"  # đường đọc nền không đổi trạng thái kết nối
