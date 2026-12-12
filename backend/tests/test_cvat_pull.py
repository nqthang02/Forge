"""SRS 2.5 – endpoint 13 (lấy kết quả từ CVAT của chủ batch), 14 (upload tay, SEC-09)."""
import json

import pytest

COCO_EMPTY = b'{"images": [], "annotations": [], "categories": []}'


@pytest.fixture
def in_cvat(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    tok = connect_cvat(client)
    make_split("experiment", [f"p{i:02d}.jpg" for i in range(8)])
    bid = client.post("/batches", json={"name": "lo1", "split": "experiment"}).json()["id"]
    client.post(f"/batches/{bid}/run")
    assert client.post(f"/batches/{bid}/cvat/push").json()["status"] == "in_cvat"
    kinds = [t["kind"] for t in client.get(f"/batches/{bid}").json()["cvat_tasks"]]
    return {"bid": bid, "kinds": kinds, "token": tok}


def test_pull_writes_files(client, in_cvat, tmp_data_dir, db):
    bid = in_cvat["bid"]
    r = client.post(f"/batches/{bid}/cvat/pull")
    assert r.status_code == 200 and r.json()["status"] == "results_pulled"
    files = sorted(p.name for p in (tmp_data_dir / "cvat_exports" / str(bid)).glob("*.json"))
    assert len(files) == 2 * len(in_cvat["kinds"])
    for k in in_cvat["kinds"]:
        coco = json.loads((tmp_data_dir / "cvat_exports" / str(bid) / f"{k}_annotations.json").read_text())
        assert "images" in coco and "annotations" in coco


def test_pull_failure_keeps_in_cvat(client, in_cvat, fake_cvat):
    fake_cvat.fail_on = {"export_events"}
    r = client.post(f"/batches/{in_cvat['bid']}/cvat/pull")
    assert r.status_code == 502 and "detail" in r.json()
    assert client.get(f"/batches/{in_cvat['bid']}").json()["status"] == "in_cvat"


def test_pull_revoked_token_409(client, in_cvat, fake_cvat):
    fake_cvat.revoked.add(in_cvat["token"])
    r = client.post(f"/batches/{in_cvat['bid']}/cvat/pull")
    assert r.status_code == 409 and client.get("/me/cvat").json()["status"] == "invalid"


def test_pull_again_overwrites(client, in_cvat, tmp_data_dir):
    bid = in_cvat["bid"]
    client.post(f"/batches/{bid}/cvat/pull")
    r = client.post(f"/batches/{bid}/cvat/pull")  # lấy lại (SRS 4.2) – ghi đè, vẫn results_pulled
    assert r.status_code == 200 and r.json()["status"] == "results_pulled"


def test_pull_wrong_state_409(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat):
    connect_cvat(client)
    make_split("experiment", ["a.jpg", "b.jpg"])
    bid = client.post("/batches", json={"name": "x", "split": "experiment"}).json()["id"]
    assert client.post(f"/batches/{bid}/cvat/pull").status_code == 409  # chưa lên CVAT


def _up(client, bid, kind, ann=COCO_EMPTY, ev=b"[]"):
    return client.post(f"/batches/{bid}/cvat/upload", data={"kind": kind},
                       files={"annotations": ("a.json", ann, "application/json"), "events": ("e.json", ev)})


def test_upload_partial_then_complete(client, in_cvat):
    bid, kinds = in_cvat["bid"], in_cvat["kinds"]
    for i, k in enumerate(kinds):
        r = _up(client, bid, k)
        assert r.status_code == 200
        assert r.json()["status"] == ("results_pulled" if i == len(kinds) - 1 else "in_cvat")
        assert r.json()["uploaded_kinds"] == sorted(kinds[: i + 1])


def test_upload_jsonlines_events(client, in_cvat, tmp_data_dir):
    k = in_cvat["kinds"][0]
    assert _up(client, in_cvat["bid"], k, ev=b'{"a": 1}\n{"a": 2}\n').status_code == 200
    saved = json.loads((tmp_data_dir / "cvat_exports" / str(in_cvat["bid"]) / f"{k}_events.json").read_text())
    assert saved == [{"a": 1}, {"a": 2}]


@pytest.mark.parametrize("ann,ev", [(b"{", b"[]"), (b'{"images": []}', b"[]"), (COCO_EMPTY, b"khong-json")])
def test_upload_invalid_json_422(client, in_cvat, ann, ev):
    r = _up(client, in_cvat["bid"], in_cvat["kinds"][0], ann, ev)
    assert r.status_code == 422 and client.get(f"/batches/{in_cvat['bid']}").json()["status"] == "in_cvat"


def test_upload_unknown_kind_422(client, in_cvat, db):
    db.execute("delete from cvat_tasks where kind = 'baseline' and batch_id = %s", (in_cvat["bid"],))
    assert _up(client, in_cvat["bid"], "baseline").status_code == 422
    assert _up(client, in_cvat["bid"], "pilot").status_code == 422


def test_upload_too_large_413(client, in_cvat, monkeypatch):
    from app.services import cvat_flow

    monkeypatch.setattr(cvat_flow, "MAX_UPLOAD", 100)
    r = _up(client, in_cvat["bid"], in_cvat["kinds"][0], ann=b'{"images": [], "annotations": [], "x": "' + b"a" * 200 + b'"}')
    assert r.status_code == 413 and r.json() == {"detail": "File quá 50 MB"}
