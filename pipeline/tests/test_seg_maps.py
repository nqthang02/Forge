"""Test nguồn GT dự phòng: semantic seg_maps → COCO (vùng liền nhau), box 100K → COCO."""
import json

import numpy as np
import pytest
from PIL import Image

from m26pipeline import compute_miou
from m26pipeline.data.seg_maps import det100k_to_coco, seg_maps_to_coco

pytest.importorskip("cv2")
pytest.importorskip("pycocotools")
H, W = 40, 60


def test_seg_maps_components_and_miou_exact(tmp_path):
    lab = np.zeros((H, W), np.uint8)
    lab[2:10, 2:12] = 13    # xe 1
    lab[20:30, 30:45] = 13  # xe 2 (tách rời) → 2 object car
    lab[5:15, 40:50] = 11   # người
    lab[35:40, 0:60] = 255  # vùng không gán nhãn
    (tmp_path / "labels").mkdir()
    (tmp_path / "images").mkdir()
    Image.fromarray(lab).save(tmp_path / "labels" / "abc_train_id.png")
    Image.new("RGB", (W, H)).save(tmp_path / "images" / "abc.jpg")

    out = seg_maps_to_coco(str(tmp_path / "labels"), str(tmp_path / "images"), str(tmp_path / "gt.json"))
    coco = json.loads(open(out, encoding="utf-8").read())
    names = {c["id"]: c["name"] for c in coco["categories"]}
    objs = [(names[a["category_id"]], a["iscrowd"], a["area"]) for a in coco["annotations"]]
    assert sorted(objs) == [("car", 0, 80), ("car", 0, 150), ("car", 1, 300), ("pedestrian", 0, 100)]
    assert compute_miou(coco, coco).miou == 1.0

    # Dự đoán chỉ trúng xe 1 → IoU lớp car = 80/230, pedestrian = 0 (bỏ sót) → mIoU = (80/230 + 0)/2
    pred = json.loads(json.dumps(coco))
    pred["annotations"] = [a for a in pred["annotations"] if a["area"] == 80]
    assert compute_miou(pred, coco).miou == pytest.approx((80 / 230) / 2)


def test_det100k_to_coco(tmp_path):
    (tmp_path / "lab").mkdir()
    (tmp_path / "img").mkdir()
    Image.new("RGB", (W, H)).save(tmp_path / "img" / "x.jpg")
    frame = {"frames": [{"objects": [
        {"category": "car", "box2d": {"x1": 1, "y1": 2, "x2": 11, "y2": 22}},
        {"category": "motor", "box2d": {"x1": 5, "y1": 5, "x2": 15, "y2": 15}},
        {"category": "traffic sign", "box2d": {"x1": 0, "y1": 0, "x2": 5, "y2": 5}},
        {"category": "area/drivable", "poly2d": []}]}]}
    (tmp_path / "lab" / "x.json").write_text(json.dumps(frame))
    (tmp_path / "lab" / "no_image.json").write_text(json.dumps(frame))
    coco = json.loads(open(det100k_to_coco(str(tmp_path / "lab"), str(tmp_path / "img"), str(tmp_path / "d.json")),
                           encoding="utf-8").read())
    names = {c["id"]: c["name"] for c in coco["categories"]}
    assert len(coco["images"]) == 1
    assert [(names[a["category_id"]], a["bbox"]) for a in coco["annotations"]] == [
        ("car", [1, 2, 10, 20]), ("motorcycle", [5, 5, 10, 10])]
