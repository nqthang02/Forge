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
    assert m["v0"]["active"] and not m["v1"]["active"] and m["v1"]["kind"] == "detector"
    assert m["qc-2"]["active"] and not m["qc-1"]["active"]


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
