"""SRS 9.1 (bản 2.5) – endpoint 15, 16: mIoU, clicks/object, giây/object, time saved, ai_vs_final, mốc Baseline."""
import json

import pytest
from m26pipeline.types import AnnotStats, EvalResult

from app.services import ai_final, pipeline
from app.services.measure import merge_coco
from tests.helpers import assert_matches_example

CATS = [{"id": 3, "name": "car"}, {"id": 1, "name": "pedestrian"}]


def _coco(files: list[str], n_ann: int) -> bytes:
    images = [{"id": i + 1, "file_name": f, "height": 720, "width": 1280} for i, f in enumerate(files)]
    anns = [{"id": k + 1, "image_id": 1 + k % max(1, len(files)), "category_id": 3, "bbox": [10, 10, 50, 50],
             "area": 2500, "iscrowd": 0, "segmentation": []} for k in range(n_ann)]
    return json.dumps({"images": images, "annotations": anns, "categories": CATS}).encode()


@pytest.fixture
def stub_metrics(monkeypatch):
    """parse_logs: mỗi event {seconds, clicks, frame, user} → 1 AnnotStats. miou: 392 obj → Pilot 0.74, 380 → 0.71."""
    monkeypatch.setattr(pipeline, "parse_logs", lambda evs: [
        AnnotStats(cvat_job_id=1, frame=e["frame"], annotator=e["user"], seconds=e["seconds"], clicks=e["clicks"],
                   objects=0) for e in evs])
    monkeypatch.setattr(pipeline, "miou", lambda pred, gt: EvalResult(
        miou=0.74 if len(pred["annotations"]) == 392 else 0.71,
        per_class={"car": 0.82 if len(pred["annotations"]) == 392 else 0.80}))


def _pushed(c, make_split, n=8, split="experiment", **body):
    make_split(split, [f"m{i:02d}.jpg" for i in range(n)])
    bid = c.post("/batches", json={"name": f"lo-{split}", "split": split, **body}).json()["id"]
    c.post(f"/batches/{bid}/run")
    assert c.post(f"/batches/{bid}/cvat/push").json()["status"] == "in_cvat"
    return bid


def _upload_numbers(c, db, bid, base=(380, 15656.0, 9310), pilot=(392, 5801.6, 2391), user="A"):
    """Chia đều số liệu Pilot cho các task Pilot có thật; Baseline cho task baseline (nếu có)."""
    tasks = {t["kind"] for t in c.get(f"/batches/{bid}").json()["cvat_tasks"]}
    pk = sorted(k for k in tasks if k.startswith("pilot"))
    files = lambda kind: [r["file_name"] for r in db.execute(  # noqa: E731
        "select file_name from images where batch_id = %s and valid and "
        + ("half = (select baseline_half from batches where id = %s)" if kind == "baseline" else
           "risk = %s and (half is null or half <> coalesce((select baseline_half from batches where id = %s), ''))"),
        (bid, bid) if kind == "baseline" else (bid, kind[6:], bid)).fetchall()]
    plan = {"baseline": base} if "baseline" in tasks else {}
    for i, k in enumerate(pk):  # chia số liệu Pilot cho các task, phần dư vào task cuối
        n, s, cl = pilot
        share = (n // len(pk), s / len(pk), cl // len(pk))
        if i == len(pk) - 1:
            share = (n - share[0] * (len(pk) - 1), s - share[1] * (len(pk) - 1), cl - share[2] * (len(pk) - 1))
        plan[k] = share
    for kind, (n, s, cl) in plan.items():
        ev = [{"frame": 0, "user": user, "seconds": s, "clicks": cl}]
        r = c.post(f"/batches/{bid}/cvat/upload", data={"kind": kind},
                   files={"annotations": ("a.json", _coco(files(kind), n)), "events": ("e.json", json.dumps(ev).encode())})
        assert r.status_code == 200, r.text
    assert c.get(f"/batches/{bid}").json()["status"] == "results_pulled"


@pytest.fixture
def ready(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat, stub_metrics, tmp_data_dir):
    connect_cvat(client)
    (tmp_data_dir / "processed").mkdir()
    (tmp_data_dir / "processed" / "gt_coco_experiment.json").write_bytes(_coco([f"m{i:02d}.jpg" for i in range(8)], 8))
    return client


def test_measure_and_compare_experiment_batch(ready, db, make_split):
    c = ready
    bid = _pushed(c, make_split)
    _upload_numbers(c, db, bid)
    assert c.post(f"/batches/{bid}/measure").json() == {"batch_id": bid, "status": "measured"}
    r = c.get(f"/metrics/compare?batch_id={bid}").json()
    assert_matches_example(r, "16-metrics-compare", ignore={"per_class.", "pilot_by_risk.", "data_quality."})
    b, p = r["branches"]["baseline"], r["branches"]["pilot"]
    # góc nhìn "ảnh đã mở": log giả chỉ có frame 0 mỗi task → mỗi task 1 ảnh đã mở
    assert p["images_touched"] == len([k for k in r["data_quality"]["pilot"]["tasks"]])
    assert p["objects_touched"] <= p["objects"] and p["seconds_per_object_touched"] >= p["seconds_per_object"]
    assert r["time_saved_pct_touched"] <= r["time_saved_pct"]
    assert r["scope"] == "experiment_single" and "hai nửa ảnh khác nhau" in r["warnings"][0]
    assert any("chưa chuyển acceptance" in w for w in r["warnings"])  # job giả còn annotation
    assert r["data_quality"]["pilot"]["events_client"] > 0 and r["experiment_report"] is None
    assert (b["seconds_per_object"], b["clicks_per_object"], b["objects"], b["miou"]) == (41.2, 24.5, 380, 0.71)
    assert (p["seconds_per_object"], p["clicks_per_object"], p["objects"], p["miou"]) == (14.8, 6.1, 392, 0.74)
    assert r["time_saved_pct"] == pytest.approx(64.1, abs=0.05)
    assert r["baseline_source"] == {"kind": "this_batch", "batch_id": bid}
    assert r["per_class"]["car"] == {"baseline": 0.8, "pilot": 0.82}
    assert b["annotators"] == p["annotators"] == ["A"] and r["measured_at"].endswith("Z")
    assert set(r["ai_vs_final"]["by_risk"]) == {"red", "yellow", "green"}
    assert db.execute("select count(*) n from annot_stats where image_id is null").fetchone()["n"] == 0


def test_confirmed_images_and_green_escalation(ready, db, make_split, tmp_data_dir, monkeypatch):
    """Việc 7: confirmed_images.txt = Đỏ + Vàng + Xanh trong mẫu (+ mọi Xanh khi báo động) + nửa Baseline.
    Việc 6: báo động Xanh → BatchDetail.escalated_all_green, lọc sample=true gồm mọi ảnh Xanh."""
    from app.services import ai_final

    c = ready
    bid = _pushed(c, make_split, n=16)
    _upload_numbers(c, db, bid)
    imgs = db.execute("select * from images where batch_id = %s and valid", (bid,)).fetchall()
    half = db.execute("select baseline_half from batches where id = %s", (bid,)).fetchone()["baseline_half"]

    def expected(esc):
        return sorted(i["file_name"] for i in imgs if i["half"] == half or i["risk"] in ("red", "yellow")
                      or i["in_review_sample"] or esc)

    c.post(f"/batches/{bid}/measure")
    txt = tmp_data_dir / "cvat_exports" / str(bid) / "confirmed_images.txt"
    assert txt.read_text(encoding="utf-8").split() == expected(False)
    assert c.get(f"/batches/{bid}").json()["escalated_all_green"] is False

    real = ai_final.compute
    monkeypatch.setattr(ai_final, "compute", lambda *a: {**real(*a), "green_alert": True, "escalated_all_green": True})
    db.execute("update batches set status = 'results_pulled' where id = %s", (bid,))
    c.post(f"/batches/{bid}/measure")
    assert txt.read_text(encoding="utf-8").split() == expected(True)
    d = c.get(f"/batches/{bid}").json()
    greens = [i["file_name"] for i in imgs if i["risk"] == "green" and i["half"] != half]
    assert d["escalated_all_green"] is True and d["sample_counts"]["green"] == d["risk_counts"]["green"]
    page = c.get(f"/batches/{bid}/images?risk=green&sample=true&size=100").json()
    assert page["total"] == d["risk_counts"]["green"] and all(i["in_review_sample"] for i in page["items"])
    assert c.get(f"/metrics/compare?batch_id={bid}").json()["ai_vs_final"]["escalated_all_green"] is True
    assert set(greens) <= set(txt.read_text(encoding="utf-8").split())


def test_measure_without_gt(ready, db, make_split, tmp_data_dir):
    (tmp_data_dir / "processed" / "gt_coco_experiment.json").unlink()
    bid = _pushed(ready, make_split)
    _upload_numbers(ready, db, bid)
    ready.post(f"/batches/{bid}/measure")
    r = ready.get(f"/metrics/compare?batch_id={bid}").json()
    assert r["branches"]["pilot"]["miou"] is None and r["branches"]["baseline"]["miou"] is None
    assert r["time_saved_pct"] is not None


def test_zero_objects_no_division_error(ready, db, make_split):
    bid = _pushed(ready, make_split)
    _upload_numbers(ready, db, bid, base=(0, 10.0, 3), pilot=(0, 5.0, 1))
    ready.post(f"/batches/{bid}/measure")
    r = ready.get(f"/metrics/compare?batch_id={bid}").json()
    assert r["branches"]["pilot"]["seconds_per_object"] is None and r["time_saved_pct"] is None


def test_no_event_log_gives_null_not_zero(ready, db, make_split):
    """Log sự kiện rỗng → clicks/giây/object = null (chưa đo được), không phải 0; time saved = null."""
    bid = _pushed(ready, make_split)
    for t in ready.get(f"/batches/{bid}").json()["cvat_tasks"]:
        r = ready.post(f"/batches/{bid}/cvat/upload", data={"kind": t["kind"]},
                       files={"annotations": ("a.json", _coco([], 0)), "events": ("e.json", b"[]")})
        assert r.status_code == 200, r.text
    r = ready.post(f"/batches/{bid}/measure")  # kiểm tra trước khi Đo: log rỗng là LỖI, không đo ra số 0
    assert r.status_code == 409 and "Log không có thao tác" in r.json()["detail"]
    assert ready.get(f"/batches/{bid}").json()["status"] == "results_pulled"
    pf = ready.get(f"/batches/{bid}/measure/preflight").json()
    assert pf["ok"] is False and {e["code"] for e in pf["errors"]} == {"events_empty"}


def test_compare_and_measure_state_409(ready, db, make_split):
    bid = _pushed(ready, make_split)
    assert ready.get(f"/metrics/compare?batch_id={bid}").status_code == 409
    assert ready.post(f"/batches/{bid}/measure").status_code == 409  # mới in_cvat
    _upload_numbers(ready, db, bid)
    assert ready.post(f"/batches/{bid}/measure").status_code == 200
    assert ready.post(f"/batches/{bid}/measure").status_code == 200  # đo lại được (SRS 4.2)


def test_reupload_after_measure_clears_numbers(ready, db, make_split):
    bid = _pushed(ready, make_split)
    _upload_numbers(ready, db, bid)
    ready.post(f"/batches/{bid}/measure")
    assert ready.get(f"/metrics/compare?batch_id={bid}").status_code == 200
    kind = ready.get(f"/batches/{bid}").json()["cvat_tasks"][0]["kind"]
    r = ready.post(f"/batches/{bid}/cvat/upload", data={"kind": kind},
                   files={"annotations": ("a.json", _coco([], 0)), "events": ("e.json", b"[]")})
    assert r.status_code == 200 and r.json()["status"] == "results_pulled"  # số đo cũ không còn khớp
    assert db.execute("select count(*) n from eval_results where batch_id = %s", (bid,)).fetchone()["n"] == 0
    assert ready.get(f"/metrics/compare?batch_id={bid}").status_code == 409


def test_normal_batch_uses_reference_baseline(ready, db, make_split, import_root):
    from tests.conftest import make_jpg

    exp = _pushed(ready, make_split)
    _upload_numbers(ready, db, exp)
    ready.post(f"/batches/{exp}/measure")
    for i in range(4):
        make_jpg(import_root / "lo" / f"n{i}.jpg", seed=i)
    bid = ready.post("/batches", json={"name": "thuong", "image_dir": "lo"}).json()["id"]
    ready.post(f"/batches/{bid}/run")
    ready.post(f"/batches/{bid}/cvat/push")
    _upload_numbers(ready, db, bid, pilot=(392, 5801.6, 2391))
    ready.post(f"/batches/{bid}/measure")
    r = ready.get(f"/metrics/compare?batch_id={bid}").json()
    assert r["baseline_source"] == {"kind": "reference", "batch_id": exp}
    assert r["branches"]["baseline"]["seconds_per_object"] == 41.2
    assert r["time_saved_pct"] == pytest.approx(64.1, abs=0.05)


def test_reference_never_from_other_user(two_users, db, make_split, import_root, fake_on, pipeline_not_ready,
                                         fake_cvat, connect_cvat, stub_metrics, tmp_data_dir):
    from tests.conftest import make_jpg

    a, b = two_users
    connect_cvat(a)
    connect_cvat(b)
    exp = _pushed(a, make_split)
    _upload_numbers(a, db, exp)
    a.post(f"/batches/{exp}/measure")
    for i in range(3):
        make_jpg(import_root / "lob" / f"n{i}.jpg", seed=i)
    bid = b.post("/batches", json={"name": "cua-B", "image_dir": "lob"}).json()["id"]
    b.post(f"/batches/{bid}/run")
    b.post(f"/batches/{bid}/cvat/push")
    _upload_numbers(b, db, bid, user="B")
    b.post(f"/batches/{bid}/measure")
    r = b.get(f"/metrics/compare?batch_id={bid}").json()
    assert r["baseline_source"] is None and r["branches"]["baseline"] is None and r["time_saved_pct"] is None


# ----------------------------------------------------------------- ai_vs_final (định nghĩa SRS 9.1)
def test_ai_vs_final_definition():
    ai = [("car", [0, 0, 100, 100]), ("car", [200, 0, 100, 100]), ("pedestrian", [400, 0, 50, 100])]
    final = [("car", [1, 1, 100, 100]),                 # IoU ≈ 0.96 → kept
             ("car", [200, 0, 100, 60]),                # IoU 0.6 → edited
             ("bus", [600, 0, 80, 80])]                 # không ghép → added; pedestrian → deleted
    c = ai_final.match_image(ai, final, 0.5, 0.95)
    assert c == {"kept": 1, "edited": 1, "deleted": 1, "added": 1}
    s = ai_final.summarize({"a.jpg": c}, {"a.jpg": 3}, {"a.jpg": "red"}, set(), 0.05)
    assert s["by_risk"]["red"] == {"objects_ai": 3, "kept": 1, "edited": 1, "deleted": 1, "added": 1,
                                   "edit_rate": 0.667}
    assert s["by_risk"]["green"]["edit_rate"] is None


def test_green_alert():
    per = {"g1.jpg": {"kept": 3, "edited": 0, "deleted": 0, "added": 0},
           "g2.jpg": {"kept": 2, "edited": 1, "deleted": 0, "added": 0}}
    s = ai_final.summarize(per, {"g1.jpg": 3, "g2.jpg": 3}, {"g1.jpg": "green", "g2.jpg": "green"},
                           {"g1.jpg", "g2.jpg"}, 0.05)
    assert s["green_sample_images"] == 2 and s["green_sample_error_rate"] == 0.5 and s["green_alert"] is True
    s = ai_final.summarize(per, {}, {}, {"g1.jpg"}, 0.05)
    assert s["green_sample_error_rate"] == 0.0 and s["green_alert"] is False


def test_ai_vs_final_none_when_pipeline_missing_and_fake_off(monkeypatch):
    import m26pipeline

    from app.config import get_settings

    monkeypatch.setenv("M26_FAKE_PIPELINE", "0")
    get_settings.cache_clear()
    monkeypatch.delattr(m26pipeline, "compare_ai_final", raising=False)
    assert ai_final.compute({"images": []}, {"images": []}, {}, set()) is None


def test_ai_vs_final_real_pipeline_gets_risk_of_and_escalates(monkeypatch):
    """Việc 5: truyền risk_of; bỏ per_image/all; việc 6: green_alert → escalated_all_green."""
    import m26pipeline

    from app.config import get_settings

    monkeypatch.setenv("M26_FAKE_PIPELINE", "0")
    get_settings.cache_clear()
    got = {}
    row = {"objects_ai": 3, "kept": 1, "edited": 1, "deleted": 1, "added": 0, "edit_rate": 0.667}

    def fake_fn(ai, final, sampled, risk_of=None):
        got.update(sampled=sampled, risk_of=risk_of)
        return {"by_risk": {"red": row, "green": row}, "all": row, "green_sample_images": 1,
                "green_sample_error_rate": 1.0, "green_alert": True, "per_image": {"a.jpg": {}}}

    monkeypatch.setattr(m26pipeline, "compare_ai_final", fake_fn, raising=False)
    out = ai_final.compute({}, {}, {"a.jpg": "green"}, {"a.jpg"})
    assert got == {"sampled": {"a.jpg"}, "risk_of": {"a.jpg": "green"}}
    assert "per_image" not in out and "all" not in out and out["approx"] is False
    assert out["by_risk"]["yellow"]["objects_ai"] == 0 and out["escalated_all_green"] is True


def test_merge_coco_unique_ids():
    a = json.loads(_coco(["x.jpg"], 2))
    b = json.loads(_coco(["y.jpg"], 3))
    m = merge_coco([a, b])
    assert [im["id"] for im in m["images"]] == [1, 2] and [x["id"] for x in m["annotations"]] == [1, 2, 3, 4, 5]
    assert {x["image_id"] for x in m["annotations"][2:]} == {2}


# ---------------------------------------------------------------- 11/12: preflight, số liệu theo ảnh


def test_preflight_ok_with_warnings(ready, db, make_split):
    bid = _pushed(ready, make_split)
    assert ready.get(f"/batches/{bid}/measure/preflight").status_code == 409  # mới in_cvat
    _upload_numbers(ready, db, bid)
    pf = ready.get(f"/batches/{bid}/measure/preflight").json()
    assert_matches_example(pf, "28-measure-preflight")
    assert pf["ok"] and not pf["errors"] and {w["code"] for w in pf["warnings"]} == {"job_not_accepted"}


def test_per_image_rows_and_csv(ready, db, make_split):
    bid = _pushed(ready, make_split)
    _upload_numbers(ready, db, bid)
    assert ready.get(f"/metrics/per_image?batch_id={bid}").status_code == 409  # chưa đo
    ready.post(f"/batches/{bid}/measure")
    rows = ready.get(f"/metrics/per_image?batch_id={bid}").json()
    assert_matches_example(rows[:1], "29-metrics-per-image", ignore={"[].ai_vs_final."})
    imgs = {r["file_name"]: r for r in db.execute("select * from images where batch_id = %s and valid", (bid,)).fetchall()}
    assert {r["file_name"] for r in rows} == set(imgs)
    base_half = db.execute("select baseline_half from batches where id = %s", (bid,)).fetchone()["baseline_half"]
    for r in rows:
        assert r["branch"] == ("baseline" if imgs[r["file_name"]]["half"] == base_half else "pilot")
        assert (r["risk"] is None) == (r["branch"] == "baseline")
        if not r["touched"]:
            assert r["seconds_per_object"] is None
    assert sum(r["objects"] or 0 for r in rows if r["branch"] == "pilot") == 392  # khớp số object nhãn cuối
    csv = ready.get(f"/metrics/per_image.csv?batch_id={bid}")
    assert csv.status_code == 200 and csv.text.startswith("\ufefffile_name,half,branch")
    assert len(csv.text.strip().splitlines()) == len(rows) + 1


def test_metrics_history_and_summary_review_count(ready, db, make_split):
    """12/12: GET /metrics/history (#30) – một điểm mỗi batch đã đo; GET /batches có baseline + review_count."""
    c = ready
    assert c.get("/metrics/history").json() == []
    bid = _pushed(c, make_split)
    _upload_numbers(c, db, bid)
    c.post(f"/batches/{bid}/measure")
    h = c.get("/metrics/history").json()
    assert_matches_example(h, "30-metrics-history")
    assert [p["batch_id"] for p in h] == [bid]
    p = h[0]
    assert p["baseline"] is True and p["time_saved_pct"] == pytest.approx(64.1, abs=0.05)
    assert (p["miou_pilot"], p["clicks_per_object_pilot"], p["seconds_per_object_pilot"]) == (0.74, 6.1, 14.8)
    assert 0 < p["review_share"] <= 1
    s = next(x for x in c.get("/batches").json() if x["id"] == bid)
    assert s["baseline"] is True and s["baseline_half"] in ("H1", "H2")
    d = c.get(f"/batches/{bid}").json()  # chi tiết đã tính mẫu duyệt (kể cả khi báo động Xanh → duyệt mọi ảnh Xanh)
    assert s["review_count"] == d["risk_counts_pilot"]["red"] + d["sample_counts"]["yellow"] + d["sample_counts"]["green"]
    assert c.get("/metrics/history?limit=0").status_code == 422
