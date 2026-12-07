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


def test_fake_off_reraises(monkeypatch, sample_jpg, tmp_path, pipeline_not_ready):
    from app.config import get_settings

    monkeypatch.setenv("M26_FAKE_PIPELINE", "0")
    get_settings.cache_clear()
    with pytest.raises(NotImplementedError):
        pipeline.process_image(sample_jpg, "v0", None, TH, tmp_path / "x.png")


def test_validate_real_rejects_small_and_leak(sample_jpg, small_jpg):
    r = pipeline.validate([sample_jpg, small_jpg], set())
    assert r.valid == [sample_jpg] and r.invalid == [{"path": small_jpg, "reason": "wrong_size"}]
    r = pipeline.validate([sample_jpg], {Path(sample_jpg).name})
    assert r.invalid[0]["reason"] == "test_leak"


def test_thresholds_from_config():
    th = pipeline.thresholds()
    assert th["red_below"] == 0.5 and th["green_from"] == 0.85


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
