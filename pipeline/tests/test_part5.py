"""Test Phần 5: nhãn đúng/sai, train model chấm nhãn, đường công sức, kho phản hồi, COCO→YOLO, gộp COCO."""
import numpy as np
import pytest
from PIL import Image

from m26pipeline import CLASSES
from m26pipeline.export.cvat_io import merge_coco
from m26pipeline.training.finetune import coco_to_yolo
from m26pipeline.training.qc_train import effort_curve, feedback_records, label_objects, train_qc
from m26pipeline.utils.rle import mask_to_rle_string

pytest.importorskip("pycocotools")
H, W = 40, 60
CATS = [{"id": i + 1, "name": c} for i, c in enumerate(CLASSES)]


def rle(box):
    m = np.zeros((H, W), bool)
    x, y, w, h = box
    m[y : y + h, x : x + w] = True
    return {"size": [H, W], "counts": mask_to_rle_string(m)}


def obj(label, box, sam=0.9, iou=0.9):
    return {"label": label, "bbox": list(map(float, box)), "mask": rle(box), "sam_score": sam, "box_mask_iou": iou,
            "prompt": "box", "score": 0.8, "flag": "ok", "source": "detected", "p_wrong": None}


GT = {"images": [{"id": 1, "file_name": "a.jpg", "height": H, "width": W}], "categories": CATS,
      "annotations": [{"id": 1, "image_id": 1, "category_id": 3, "segmentation": rle((0, 0, 20, 20)), "iscrowd": 0},
                      {"id": 2, "image_id": 1, "category_id": 3, "segmentation": rle((20, 0, 20, 20)), "iscrowd": 0}]}


def test_label_objects_robust_to_merged_gt():
    # GT có 2 xe sát nhau (vùng liền nhau khi dùng semantic). Mask AI trúng xe 1 → phải là ĐÚNG.
    items = [{"image": "a.jpg", "objects": [obj("car", (0, 0, 20, 20)), obj("car", (45, 25, 10, 10)), obj("bus", (0, 0, 20, 20))]}]
    info, X, y = label_objects(items, GT, 0.5)
    assert y.tolist() == [0, 1, 1] and X.shape == (3, 4)
    assert info[0]["iou_gt"] > 0.8


def test_train_qc_and_effort_curve(tmp_path, monkeypatch):
    import m26pipeline.training.qc_train as qt

    monkeypatch.setattr(qt, "QC_MODELS_DIR", tmp_path)
    rng = np.random.default_rng(0)
    good = np.c_[rng.uniform(0.85, 1, 60), rng.uniform(0.85, 1, 60), rng.uniform(5, 9, 60), np.zeros(60)]
    bad = np.c_[rng.uniform(0.2, 0.7, 30), rng.uniform(0.3, 0.8, 30), rng.uniform(3, 7, 30), rng.integers(0, 2, 30)]
    X, y = np.r_[good, bad], np.r_[np.zeros(60, int), np.ones(30, int)]
    stats = train_qc(X, y, "qc-test")
    assert (tmp_path / "qc-test.joblib").is_file() and stats["auc_cv"] > 0.9 and stats["objects"] == 90

    curve = effort_curve(np.array(stats["cv_prob"]), y)
    assert curve[0] == {"review_pct": 0.0, "leak_pct": pytest.approx(100 * 30 / 90, abs=0.01), "missed_wrong_pct": 100.0}
    assert curve[-1]["leak_pct"] == 0 and all(a["leak_pct"] >= b["leak_pct"] for a, b in zip(curve, curve[1:]))
    assert curve[4]["missed_wrong_pct"] < 20  # xem 40% object có P(sai) cao nhất đã bắt hầu hết lỗi


def test_feedback_records():
    final = {"images": [{"id": 1, "file_name": "a.jpg", "height": H, "width": W}], "categories": CATS,
             "annotations": [{"id": 1, "image_id": 1, "category_id": 3, "segmentation": rle((0, 0, 20, 20)), "iscrowd": 0},
                             {"id": 2, "image_id": 1, "category_id": 3, "segmentation": rle((20, 0, 18, 20)), "iscrowd": 0},
                             {"id": 3, "image_id": 1, "category_id": 1, "segmentation": rle((50, 30, 5, 5)), "iscrowd": 0}]}
    items = [{"image": "a.jpg", "objects": [obj("car", (0, 0, 20, 20)), obj("car", (20, 0, 20, 20)), obj("bus", (40, 20, 10, 10))]}]
    acts = sorted(r["action"] for r in feedback_records(items, final))
    assert acts == ["added", "deleted", "edited", "kept"]


def test_merge_coco_by_class_name():
    a = {"images": [{"id": 5, "file_name": "x/a.jpg", "height": H, "width": W}],
         "categories": [{"id": 9, "name": "car"}], "annotations": [{"id": 1, "image_id": 5, "category_id": 9}]}
    b = {"images": [{"id": 1, "file_name": "a.jpg", "height": H, "width": W}, {"id": 2, "file_name": "b.jpg", "height": H, "width": W}],
         "categories": [{"id": 1, "name": "bus"}], "annotations": [{"id": 1, "image_id": 2, "category_id": 1}]}
    m = merge_coco([a, b])
    assert [i["file_name"] for i in m["images"]] == ["a.jpg", "b.jpg"]
    assert [(x["image_id"], x["category_id"]) for x in m["annotations"]] == [(1, 3), (2, 5)]


def test_coco_to_yolo(tmp_path):
    (tmp_path / "img").mkdir()
    for n in ("a.jpg", "b.jpg"):
        Image.new("RGB", (W, H)).save(tmp_path / "img" / n)
    coco = {"categories": CATS,
            "images": [{"id": 1, "file_name": "a.jpg", "height": H, "width": W}, {"id": 2, "file_name": "b.jpg", "height": H, "width": W}],
            "annotations": [{"id": 1, "image_id": 1, "category_id": 3, "bbox": [6, 4, 12, 8]},
                            {"id": 2, "image_id": 2, "category_id": 1, "bbox": [0, 0, 60, 40]}]}
    data = coco_to_yolo(coco, str(tmp_path / "img"), str(tmp_path / "ds"), val_ratio=0.5)
    labels = {p.name: p.read_text() for p in (tmp_path / "ds" / "labels").rglob("*.txt")}
    assert labels["a.txt"] == "2 0.200000 0.200000 0.200000 0.200000" and labels["b.txt"].startswith("0 0.5")
    assert "names" in open(data, encoding="utf-8").read()
