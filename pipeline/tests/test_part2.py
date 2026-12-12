"""Test Phần 2 (C-05): Cổng B (thuần Python) + chạy thử detect/segment khi có model."""
import numpy as np
import pytest
from PIL import Image

from m26pipeline import detect, qc_boxes, segment
from m26pipeline.config import PRETRAINED_DIR
from m26pipeline.detection.qc_boxes import box_iou
from m26pipeline.types import CLASSES, Box
from m26pipeline.utils.rle import rle_string_to_mask

HW = (720, 1280)


def test_box_iou():
    assert box_iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    assert box_iou([0, 0, 10, 10], [20, 20, 5, 5]) == 0.0
    assert abs(box_iou([0, 0, 10, 10], [5, 0, 10, 10]) - 50 / 150) < 1e-9


def test_drop_small_boxes():
    tiny = Box("car", [0, 0, 5, 5], 0.9)          # 25 px < 0.0002 * 921600 ≈ 184 px
    big = Box("car", [100, 100, 50, 40], 0.9)
    assert [b.bbox for b in qc_boxes([tiny, big], HW)] == [big.bbox]


def test_nms_per_class():
    a = Box("car", [100, 100, 100, 100], 0.9)
    b = Box("car", [105, 105, 100, 100], 0.5)     # trùng a → bỏ
    c = Box("truck", [150, 105, 100, 100], 0.5)   # khác lớp, chồng một phần (IoU < 0.7) → giữ
    out = qc_boxes([b, a, c], HW)
    assert [(x.label, x.score) for x in out] == [("car", 0.9), ("truck", 0.5)]


def test_cross_class_duplicates_removed():
    car = Box("car", [100, 100, 200, 100], 0.6)
    truck = Box("truck", [105, 102, 200, 100], 0.4)   # cùng một vật, IoU > 0.7 → bỏ box điểm thấp
    near = Box("bus", [250, 100, 200, 100], 0.5)      # chồng một phần (IoU < 0.7) → giữ
    assert sorted(b.label for b in qc_boxes([car, truck, near], HW)) == ["bus", "car"]


def test_ego_hood_removed():
    hood = Box("car", [100, 560, 1000, 160], 0.15)     # chạm đáy, rộng 78%, điểm thấp
    real = Box("car", [100, 560, 1000, 160], 0.9)      # cùng chỗ nhưng điểm cao → giữ
    assert qc_boxes([hood], HW) == [] and len(qc_boxes([real], HW)) == 1


def test_rider_rule():
    ped = Box("pedestrian", [100, 100, 40, 100], 0.6)
    moto = Box("motorcycle", [95, 130, 50, 80], 0.7)
    far = Box("pedestrian", [600, 100, 40, 100], 0.6)
    labels = sorted(b.label for b in qc_boxes([ped, moto, far], HW))
    assert labels == ["motorcycle", "pedestrian", "rider"]


def test_coexisting_rider_vehicle_not_suppressed_by_cross_nms():
    # Góc nhìn sau/trước: rider và motorcycle chồng > 0.70 vẫn là 2 object riêng, Cổng B không được xóa
    rider = Box("rider", [200, 200, 80, 120], 0.75)
    moto = Box("motorcycle", [202, 205, 80, 118], 0.65)
    assert sorted(b.label for b in qc_boxes([rider, moto], HW)) == ["motorcycle", "rider"]


def test_tile_crops_cover_full_image():
    from m26pipeline.detection.detect import _tile_crops

    crops = _tile_crops(1280, 720, overlap=0.20)
    assert len(crops) == 4
    assert min(c[0] for c in crops) == 0 and max(c[2] for c in crops) == 1280
    assert min(c[1] for c in crops) == 0 and max(c[3] for c in crops) == 720


def test_suspect_flag():
    out = {b.score: b.flag for b in qc_boxes([Box("car", [0, 0, 50, 50], 0.2), Box("bus", [300, 0, 50, 50], 0.8)], HW)}
    assert out == {0.2: "suspect", 0.8: "ok"}


HAS_MODELS = (PRETRAINED_DIR / "yolov8s-worldv2-bdd8.pt").is_file() and (PRETRAINED_DIR / "sam2.1_t.pt").is_file()


@pytest.mark.skipif(not HAS_MODELS, reason="chưa tải model v0 (scripts/p1_download_models.py)")
def test_detect_and_segment_smoke(tmp_path):
    img = np.full((360, 640, 3), 90, np.uint8)
    img[150:260, 200:420] = (200, 30, 30)  # một khối màu để SAM2 có thứ để tách
    path = tmp_path / "x.jpg"
    Image.fromarray(img).save(path)

    boxes = detect(str(path), "v0", CLASSES)
    assert all(b.label in CLASSES and b.source == "detected" for b in boxes)

    prompt = [Box("car", [200.0, 150.0, 220.0, 110.0], 0.9)]
    masks = segment(str(path), prompt)
    assert len(masks) == 1
    m = masks[0]
    assert m.mask.size == [360, 640] and m.score == 0.9 and m.p_wrong is None
    area = rle_string_to_mask(m.mask.size, m.mask.counts).sum()
    assert area > 0 and 0.0 <= m.box_mask_iou <= 1.0
    assert segment(str(path), []) == []
