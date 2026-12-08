from pathlib import Path

import pytest
from m26pipeline.types import to_dict
from PIL import Image

from app.services import pipeline

TH = {"red_below": 0.5, "green_from": 0.85, "sample_yellow": 0.2, "sample_green": 0.05}


def test_fake_process_is_deterministic(tmp_path, sample_jpg, fake_on, pipeline_not_ready):
    a, size = pipeline.process_image(sample_jpg, "v0", None, TH, tmp_path / "a.png")
    b, _ = pipeline.process_image(sample_jpg, "v0", None, TH, tmp_path / "b.png")
    assert to_dict(a) == to_dict(b)
    assert size == (720, 1280) and a.risk in ("red", "yellow", "green") and a.image_id == Path(sample_jpg).name
    assert (tmp_path / "a.png").stat().st_size <= 300_000
    assert Image.open(tmp_path / "a.png").width == 640


def test_fake_risk_matches_thresholds_and_red_in_sample(tmp_path, fake_on, pipeline_not_ready):
    from tests.conftest import make_jpg

    for i in range(25):
        p = make_jpg(tmp_path / f"anh-{i}.jpg", size=(640, 360), seed=i)
        qc, _ = pipeline.process_image(p, "v0", None, TH, tmp_path / f"o{i}.png")
        if qc.risk == "red":
            assert qc.score < 0.5 and qc.in_review_sample
        elif qc.risk == "green":
            assert qc.score >= 0.85
        for o in qc.objects:
            assert len(o.bbox) == 4 and o.mask.size == [360, 640] and 0 <= o.p_wrong <= 1


def test_fake_off_uses_real_pipeline_with_model_set(monkeypatch, sample_jpg, tmp_path):
    """Pipeline thật (M26_FAKE_PIPELINE=0): SAM2 cùng bộ với detector, Cổng C nhận ảnh (ảnh đêm) – việc 1, 2."""
    import m26pipeline
    from m26pipeline.types import ImageQC

    from app.config import get_settings

    monkeypatch.setenv("M26_FAKE_PIPELINE", "0")
    get_settings.cache_clear()
    seen = {}
    monkeypatch.setattr(m26pipeline, "detect", lambda path, mv, cls: seen.setdefault("detect", mv) and [])
    monkeypatch.setattr(m26pipeline, "qc_boxes", lambda boxes, size: [])
    monkeypatch.setattr(m26pipeline, "segment", lambda path, kept, **kw: seen.update(segment=kw) or [])
    qc = ImageQC(image_id="a.jpg", risk="red", score=0.0, objects=[], reasons=["no_objects"],
                 in_review_sample=True, qc_mode="learned", night=True)
    monkeypatch.setattr(m26pipeline, "qc_masks", lambda *a, **kw: seen.update(qc=(a[4], kw)) or qc)
    monkeypatch.setattr(m26pipeline, "render_overlay", lambda *a, **kw: None)
    out, size = pipeline.process_image(sample_jpg, "v8", "qc-8", TH, tmp_path / "x.png")
    assert seen["detect"] == "v8" and seen["segment"] == {"sam_version": "v8"}
    assert seen["qc"] == ("qc-8", {"image_path": sample_jpg}) and out.night is True


def test_fake_on_never_calls_real_pipeline(monkeypatch, sample_jpg, tmp_path, fake_on):
    """M26_FAKE_PIPELINE=1 → luôn dùng kết quả giả, kể cả khi Pipeline đã có hàm thật (máy FE không cài model)."""
    import m26pipeline

    def boom(*a, **k):
        raise AssertionError("không được gọi Pipeline thật")

    for fn in ("detect", "segment", "qc_masks", "to_coco", "compute_miou", "parse_cvat_logs", "compare_ai_final"):
        monkeypatch.setattr(m26pipeline, fn, boom)
    qc, _ = pipeline.process_image(sample_jpg, "v8", None, TH, tmp_path / "x.png")
    assert (tmp_path / "x.png").is_file() and pipeline.build_coco([qc], {qc.image_id: qc.image_id})["images"]


def test_validate_real_rejects_small_and_leak(sample_jpg, small_jpg):
    r = pipeline.validate([sample_jpg, small_jpg], set())
    assert r.valid == [sample_jpg] and r.invalid == [{"path": small_jpg, "reason": "wrong_size"}]
    r = pipeline.validate([sample_jpg], {Path(sample_jpg).name})
    assert r.invalid[0]["reason"] == "test_leak"


def test_thresholds_from_config():
    """Ngưỡng Cổng C lấy nguyên từ pipeline/configs/default.yaml (Pipeline là nguồn duy nhất), batch lưu lại lúc tạo."""
    import m26pipeline

    th, cfg = pipeline.thresholds(), m26pipeline.load_config()["qc_masks"]
    assert th == dict(cfg) and {"red_below", "green_from", "sample_yellow", "sample_green"} <= set(th)


def test_fake_coco_and_logs(fake_on, pipeline_not_ready, tmp_path, sample_jpg):
    qc, _ = pipeline.process_image(sample_jpg, "v0", None, TH, tmp_path / "a.png")
    coco = pipeline.build_coco([qc], {qc.image_id: qc.image_id})
    assert coco["images"][0]["file_name"] == qc.image_id and len(coco["annotations"]) == len(qc.objects)
    assert len(coco["categories"]) == 8
    stats = pipeline.parse_logs([
        {"job_id": 1, "frame": 0, "user": "A", "timestamp": 0, "type": "click"},
        {"job_id": 1, "frame": 0, "user": "A", "timestamp": 10, "type": "click"},
        {"job_id": 1, "frame": 0, "user": "A", "timestamp": 100, "type": "save"},  # khoảng 90 s > 60 s bị bỏ
    ])
    assert len(stats) == 1 and stats[0].seconds == 10 and stats[0].clicks == 2
