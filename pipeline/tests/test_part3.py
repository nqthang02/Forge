"""Test Phần 3: Cổng C chế độ rule (C-07), to_coco + render_overlay (C-06)."""
import numpy as np
import pytest
from PIL import Image

from m26pipeline import CLASSES, load_config, qc_masks, render_overlay, to_coco
from m26pipeline.types import RLE, MaskResult
from m26pipeline.utils.rle import mask_to_rle_string

H, W = 72, 128
TH = load_config()["qc_masks"]


def mr(label="car", bbox=(10, 10, 40, 30), sam=0.95, iou=0.95, flag="ok", source="detected"):
    m = np.zeros((H, W), bool)
    x, y, w, h = bbox
    m[y : y + h, x : x + w] = True
    return MaskResult(label, list(map(float, bbox)), RLE([H, W], mask_to_rle_string(m)), sam, iou,
                      score=0.8, flag=flag, source=source)


def test_rule_mode_risk_levels():
    th = {**TH, "red_below": 0.50, "green_from": 0.85}  # ngưỡng cố định, không phụ thuộc kết quả hiệu chỉnh
    good = qc_masks("a.jpg", [mr()], [], th)
    assert good.risk == "green" and good.qc_mode == "rule" and good.objects[0].p_wrong == pytest.approx(0.05)
    mid = qc_masks("b.jpg", [mr(sam=0.75, iou=0.75)], [], th)
    assert mid.risk == "yellow" and {"low_sam_score"} <= set(mid.reasons)
    bad = qc_masks("c.jpg", [mr(sam=0.6, iou=0.5, flag="suspect"), mr(sam=0.5, iou=0.4, flag="suspect")], [], th)
    assert bad.risk == "red" and bad.in_review_sample and "suspect_box" in bad.reasons
    # Điểm ảnh = 1 − trung bình P(sai)
    assert bad.score == pytest.approx(1 - sum(o.p_wrong for o in bad.objects) / len(bad.objects))


def test_learned_thresholds_used_only_in_learned_mode():
    r = qc_masks("a.jpg", [mr()], [], {**TH, "learned_red_below": 0.99, "learned_green_from": 0.999})
    assert r.qc_mode == "rule" and r.risk == "green"  # rule bỏ qua ngưỡng learned


def test_no_objects_is_red():
    r = qc_masks("empty.jpg", [], [], TH)
    assert (r.risk, r.score, r.reasons, r.in_review_sample) == ("red", 0.0, ["no_objects"], True)


def test_review_sample_deterministic_and_rate():
    picks = [qc_masks(f"img{i}.jpg", [mr()], [], TH).in_review_sample for i in range(2000)]
    again = [qc_masks(f"img{i}.jpg", [mr()], [], TH).in_review_sample for i in range(2000)]
    assert picks == again
    assert 0.02 < sum(picks) / len(picks) < 0.08  # Xanh: mẫu ~5%


def test_night_detection(tmp_path):
    dark = tmp_path / "d.jpg"
    Image.new("RGB", (W, H), (10, 10, 10)).save(dark)
    r = qc_masks("d.jpg", [mr()], [], TH, image_path=str(dark))
    assert r.night and "night" in r.reasons


def test_to_coco_matches_pycocotools():
    mask_utils = pytest.importorskip("pycocotools.mask")
    r = qc_masks("a.jpg", [mr("car"), mr("bus", (60, 20, 30, 40))], [], TH)
    coco = to_coco([r, qc_masks("skip.jpg", [], [], TH)], {"a.jpg": "a.jpg"}, CLASSES)
    assert [im["file_name"] for im in coco["images"]] == ["a.jpg"]
    assert [a["category_id"] for a in coco["annotations"]] == [3, 5]
    for a in coco["annotations"]:
        rle = {"size": a["segmentation"]["size"], "counts": a["segmentation"]["counts"].encode()}
        assert int(mask_utils.area(rle)) == a["area"]
        assert mask_utils.toBbox(rle).tolist() == a["bbox"]


def test_render_overlay(tmp_path):
    rng = np.random.default_rng(0)
    img = tmp_path / "x.jpg"
    Image.fromarray(rng.integers(0, 255, (720, 1280, 3), dtype=np.uint8)).save(img)  # ảnh nhiễu: khó nén nhất
    big = MaskResult("car", [100.0, 100.0, 400.0, 300.0],
                     RLE([720, 1280], mask_to_rle_string(np.pad(np.ones((300, 400), bool), ((100, 320), (100, 780))))),
                     0.9, 0.9)
    out = render_overlay(str(img), {"pred": [big]}, str(tmp_path / "o" / "x.png"))
    with Image.open(out) as o:
        assert o.size == (640, 360)
    assert (tmp_path / "o" / "x.png").stat().st_size <= 300_000
