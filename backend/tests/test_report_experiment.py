"""Kế hoạch giai đoạn cuối DO-07: báo cáo thí nghiệm gộp 2 batch (người A + người B)."""
import json

import pytest

from app.errors import Invalid
from app.services import experiment_report
from tests.test_measure import _coco, _pushed, _upload_numbers, stub_metrics  # noqa: F401 – fixture


@pytest.fixture
def pair(two_users, db, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat, stub_metrics,  # noqa: F811
         tmp_data_dir):
    """Hai người, hai batch thí nghiệm cùng 8 ảnh, nửa Baseline đảo nhau, đều đã Đo."""
    a, b = two_users
    (tmp_data_dir / "processed").mkdir()
    (tmp_data_dir / "processed" / "gt_coco_experiment.json").write_bytes(_coco([f"m{i:02d}.jpg" for i in range(8)], 8))
    ids = []
    for c, half, who in ((a, "H1", "A"), (b, "H2", "B")):
        connect_cvat(c)
        bid = _pushed(c, make_split, baseline_half=half)
        _upload_numbers(c, db, bid, user=who)
        assert c.post(f"/batches/{bid}/measure").status_code == 200
        ids.append(bid)
    return a, b, ids


def test_build_pooled_report(pair, db, tmp_path):
    _, _, ids = pair
    rep = experiment_report.build(db, ids, "exp1")
    assert rep["batches"] == ids and rep["images"] == 8 and len(rep["annotators"]) == 2
    rows = [r for bid in ids for r in experiment_report.repo_metrics.per_image(
        db, db.execute("select * from batches where id = %s", (bid,)).fetchone())]
    for br in ("baseline", "pilot"):
        rr = [r for r in rows if r["branch"] == br]
        secs, objs = sum(r["seconds"] for r in rr), sum(r["objects"] or 0 for r in rr)
        assert rep["pooled"][br]["seconds_per_object"] == round(secs / objs, 1)  # tổng giây ÷ tổng object
        assert rep["pooled"][br]["objects"] == objs
    assert len(rep["paired_images"]) == 8  # mỗi ảnh đủ 2 nhánh, ở 2 người khác nhau
    assert all(p["baseline"]["annotator"] != p["pilot"]["annotator"] for p in rep["paired_images"])
    assert set(rep["by_annotator"]) == set(rep["annotators"])
    assert rep["verdict"]["result"] == "not_ready"  # job giả còn ở annotation → chưa đủ dữ liệu
    files = experiment_report.write(rep, tmp_path)
    assert [f.name for f in files] == ["experiment_exp1.json", "experiment_exp1.md", "experiment_index.json"]
    idx = json.loads((tmp_path / "experiment_index.json").read_text(encoding="utf-8"))
    assert idx == {str(ids[0]): "experiment_exp1", str(ids[1]): "experiment_exp1"}
    assert "Báo cáo thí nghiệm `exp1`" in (tmp_path / "experiment_exp1.md").read_text(encoding="utf-8")


def test_verdict_pass_when_jobs_accepted(pair, db, fake_cvat):
    a, b, ids = pair
    db.execute("""update cvat_tasks set jobs = (select jsonb_agg(j || '{"stage":"acceptance","state":"completed"}')
                  from jsonb_array_elements(jobs) j) where batch_id = any(%s)""", (ids,))
    for c, bid in ((a, ids[0]), (b, ids[1])):  # số chất lượng chụp lúc Đo → đo lại sau khi duyệt xong
        assert c.post(f"/batches/{bid}/measure").status_code == 200
    rep = experiment_report.build(db, ids, "exp2")
    reasons = " ".join(rep["verdict"]["reasons"])
    assert "acceptance" not in reasons  # job đã duyệt → hết cảnh báo này
    # log giả chỉ có frame 0 mỗi task → ảnh Đỏ khác chưa ai mở: vẫn chưa đủ dữ liệu, và nói rõ vì sao
    assert rep["verdict"]["result"] == "not_ready" and "không có thao tác" in reasons
    v = experiment_report._verdict(rep["pooled"], rep["by_annotator"], [])  # dữ liệu đủ → đi tiếp cây quyết định
    assert v["result"] in {"pass_consistent", "pass_partial", "fail_effort", "fail_quality"}


def test_rejects_invalid_pairs(pair, db):
    _, _, ids = pair
    with pytest.raises(Invalid, match="a–z"):
        experiment_report.build(db, ids, "Exp 1")
    with pytest.raises(Invalid, match="2 batch khác nhau"):
        experiment_report.build(db, [ids[0], ids[0]], "x")
    db.execute("update batches set baseline_half = 'H1' where id = any(%s)", (ids,))
    with pytest.raises(Invalid, match="nửa Baseline khác nhau"):
        experiment_report.build(db, ids, "x")
    db.execute("update batches set baseline_half = 'H2', status = 'results_pulled' where id = %s", (ids[1],))
    with pytest.raises(Invalid, match="chưa Đo"):
        experiment_report.build(db, ids, "x")


def test_same_user_needs_flag(client, db, make_split, fake_on, pipeline_not_ready, fake_cvat, connect_cvat,
                              stub_metrics, tmp_data_dir):  # noqa: F811
    (tmp_data_dir / "processed").mkdir()
    (tmp_data_dir / "processed" / "gt_coco_experiment.json").write_bytes(_coco([f"m{i:02d}.jpg" for i in range(8)], 8))
    connect_cvat(client)
    ids = []
    for half in ("H1", "H2"):
        bid = _pushed(client, make_split, baseline_half=half)
        _upload_numbers(client, db, bid)
        client.post(f"/batches/{bid}/measure")
        ids.append(bid)
    with pytest.raises(Invalid, match="hai người khác nhau"):
        experiment_report.build(db, ids, "x")
    assert experiment_report.build(db, ids, "thu", allow_same_user=True)["images"] == 8


def test_endpoint_serves_experiment_report(client, tmp_path, monkeypatch):
    from app import config
    from app.config import get_settings

    root = tmp_path / "repo"
    (root / "experiments" / "results").mkdir(parents=True)
    (root / "experiments" / "results" / "experiment_exp1.json").write_text('{"name": "exp1"}', encoding="utf-8")
    monkeypatch.setattr(config, "REPO_ROOT", root)
    get_settings.cache_clear()
    monkeypatch.setattr(get_settings(), "repo_root", root)
    assert client.get("/experiments/experiment_exp1").json() == {"name": "exp1"}
    assert client.get("/experiments/experiment_..%2Fx").status_code == 404


def _set_server(db, bid, **info):
    db.execute("update batches set cvat_server = %s where id = %s", (json.dumps(info), bid))


def test_same_server_no_note(pair, db):
    _, _, ids = pair
    rep = experiment_report.build(db, ids, "srv1")
    assert rep["cvat_servers"]["level"] == "same"  # fake: cả hai cùng edufun 2.76 có SAM2 (ghi lúc đẩy)
    assert set(rep["cvat_servers"]["batches"]) == {str(i) for i in ids}
    assert not any("server" in c.lower() for c in rep["caveats"])


def test_different_versions_still_pool_with_note(pair, db):
    _, _, ids = pair
    _set_server(db, ids[1], url="http://localhost:8080", version="2.82.0", sam2=True)
    rep = experiment_report.build(db, ids, "srv2")
    assert rep["cvat_servers"]["level"] == "compatible"
    assert any("hai server CVAT khác nhau" in c for c in rep["caveats"])
    assert any("Hai bản CVAT khác nhau" in c for c in rep["caveats"])
    assert not any("SAM2" in i for i in rep["data_quality"]["issues"])  # không chặn kết luận


def test_mixed_sam2_blocks_unless_allowed(pair, db, tmp_path):
    _, _, ids = pair
    _set_server(db, ids[1], url="http://localhost:8080", version="2.82.0", sam2=False)
    rep = experiment_report.build(db, ids, "srv3")
    assert rep["cvat_servers"]["level"] == "mixed"
    assert rep["verdict"]["result"] == "not_ready" and "SAM2" in " ".join(rep["verdict"]["reasons"])
    ok = experiment_report.build(db, ids, "srv3", allow_mixed_servers=True)
    assert not any("SAM2" in i for i in ok["data_quality"]["issues"])
    assert ok["cvat_servers"]["allowed_mixed"] is True and "tham khảo" in ok["caveats"][0]
    md = experiment_report.to_markdown(ok)
    assert "## Server CVAT (khác công cụ SAM2)" in md


def test_unknown_server_and_untested_version_notes(pair, db):
    from app.services import cvat_server

    _, _, ids = pair
    db.execute("update batches set cvat_server = null where id = %s", (ids[0],))
    rep = experiment_report.build(db, ids, "srv4")
    assert rep["cvat_servers"]["level"] == "unknown" and rep["verdict"]["reasons"] != ["unknown"]
    assert any("Chưa có thông tin server" in c for c in rep["caveats"])
    notes = cvat_server.notes_for({"url": "x", "version": "2.90.1", "sam2": True, "version_first": "2.76.0"})
    assert any("đổi bản giữa chừng" in n for n in notes) and any("chưa được kiểm" in n for n in notes)
