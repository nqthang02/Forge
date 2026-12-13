"""Test cho Gói A (v13) & sửa lỗi CVAT RLE iscrowd:
- is_crowd ưu tiên attributes.crowd (CVAT RLE đặt iscrowd=1 cho mọi mask)
- load_coco_many gộp nhiều file JSON
- filter_boxes_by_class_conf & tune_class_conf_from_boxes
- sam_path tự nhận diện song song sam2.1_t.pt (v12) và sam2.1_s.pt (v13)
- qc-13 (6 đặc trưng: +class_id +neighbor_iou) tương thích ngược hoàn toàn với qc 4 đặc trưng
"""
import json
import numpy as np
import pytest
from PIL import Image

from m26pipeline import CLASSES, compare_ai_final, compute_miou, qc_masks
from m26pipeline.detection.detect import filter_boxes_by_class_conf
from m26pipeline.export.cvat_io import load_coco_many
from m26pipeline.metrics.miou import is_crowd
from m26pipeline.qc.qc_masks import extract_features, neighbor_ious
from m26pipeline.training.conf_tune import tune_class_conf_from_boxes
from m26pipeline.training.finetune import coco_to_yolo
from m26pipeline.training.qc_train import label_objects, train_qc
from m26pipeline.training.sam_finetune import sam_path, samples_from_coco
from m26pipeline.types import RLE, Box, MaskResult
from m26pipeline.utils.rle import mask_to_rle_string

pytest.importorskip("pycocotools")
H, W = 40, 60
CATS = [{"id": i + 1, "name": c} for i, c in enumerate(CLASSES)]


def _rle(box):
    m = np.zeros((H, W), bool)
    x, y, w, h = box
    m[y : y + h, x : x + w] = True
    return {"size": [H, W], "counts": mask_to_rle_string(m)}


def test_cvat_iscrowd_respected_across_miou_ai_final_finetune_and_sam(tmp_path):
    assert is_crowd({"iscrowd": 1, "attributes": {"crowd": False}}) is False
    assert is_crowd({"iscrowd": 1, "attributes": {"crowd": True}}) is True
    assert is_crowd({"iscrowd": 1}) is True
    assert is_crowd({"iscrowd": 0}) is False
    # CVAT 2.82: mask RLE có iscrowd=1, attributes chỉ có "occluded" (không có "crowd") → KHÔNG phải crowd
    assert is_crowd({"iscrowd": 1, "attributes": {"occluded": False}}) is False

    gt = {
        "images": [{"id": 1, "file_name": "vn.jpg", "height": H, "width": W}],
        "categories": CATS,
        "annotations": [
            # CVAT RLE bình thường: iscrowd=1 nhưng attributes.crowd=False → PHẢI GIỮ
            {"id": 1, "image_id": 1, "category_id": 7, "bbox": [5, 5, 20, 20], "area": 400,
             "segmentation": _rle((5, 5, 20, 20)), "iscrowd": 1, "attributes": {"crowd": False}},
            # CVAT crowd thật: attributes.crowd=True → PHẢI BỎ
            {"id": 2, "image_id": 1, "category_id": 1, "bbox": [35, 5, 20, 20], "area": 400,
             "segmentation": _rle((35, 5, 20, 20)), "iscrowd": 1, "attributes": {"crowd": True}},
        ],
    }
    pred = {
        "images": [{"id": 1, "file_name": "vn.jpg", "height": H, "width": W}],
        "categories": CATS,
        "annotations": [
            {"id": 1, "image_id": 1, "category_id": 7, "bbox": [5, 5, 20, 20], "area": 400,
             "segmentation": _rle((5, 5, 20, 20)), "iscrowd": 0},
        ],
    }
    res = compute_miou(pred, gt)
    assert res.miou == pytest.approx(1.0)
    assert res.per_class == {"motorcycle": 1.0}

    cmp = compare_ai_final(pred, gt, sampled_green=set())
    assert cmp["all"]["kept"] == 1 and cmp["all"]["added"] == 0

    (tmp_path / "imgs").mkdir()
    Image.new("RGB", (W, H)).save(tmp_path / "imgs" / "vn.jpg")
    coco_to_yolo(gt, str(tmp_path / "imgs"), str(tmp_path / "yolo"), val_ratio=0.5)
    lbl = list((tmp_path / "yolo" / "labels").rglob("vn.txt"))[0].read_text(encoding="utf-8").strip().splitlines()
    assert len(lbl) == 1 and lbl[0].startswith("6 ")  # motorcycle = index 6

    # Uncompressed RLE (kiểu CVAT xuất trực tiếp) cũng phải đọc được trong samples_from_coco
    gt_uncomp = {
        **gt,
        "annotations": [
            {**gt["annotations"][0], "segmentation": {"size": [H, W], "counts": [0, 100, H * W - 100]}},
            gt["annotations"][1],
        ],
    }
    samps = samples_from_coco(gt_uncomp, str(tmp_path / "imgs"), min_area=50)
    assert len(samps) == 1 and len(samps[0][3]) == 1 and isinstance(samps[0][3][0][1], str)


def test_load_coco_many_merges_folder(tmp_path):
    for name, fn, cid in (("a.json", "sub1/img1.jpg", 3), ("b.json", "sub2/img2.jpg", 7)):
        d = {
            "images": [{"id": 1, "file_name": fn, "height": H, "width": W}],
            "categories": CATS,
            "annotations": [{"id": 1, "image_id": 1, "category_id": cid, "bbox": [1, 1, 10, 10], "iscrowd": 0}],
        }
        (tmp_path / name).write_text(json.dumps(d), encoding="utf-8")
    merged = load_coco_many([tmp_path])
    assert [im["file_name"] for im in merged["images"]] == ["img1.jpg", "img2.jpg"]
    assert len(merged["annotations"]) == 2


def test_class_conf_filter_and_tuner():
    boxes = [Box("car", [0, 0, 20, 20], 0.45), Box("car", [30, 0, 20, 20], 0.12), Box("motorcycle", [0, 20, 15, 15], 0.15)]
    kept = filter_boxes_by_class_conf(boxes, {"car": 0.30, "motorcycle": 0.10})
    assert [(b.label, b.score) for b in kept] == [("car", 0.45), ("motorcycle", 0.15)]

    # Tạo 6 ảnh validation có car (box đúng điểm 0.6, box rác điểm 0.12) → tuner phải đẩy ngưỡng car lên > 0.12
    imgs, anns, preds = [], [], {}
    for i in range(1, 7):
        fn = f"v{i}.jpg"
        imgs.append({"id": i, "file_name": fn, "height": H, "width": W})
        anns.append({"id": i, "image_id": i, "category_id": 3, "bbox": [2, 2, 16, 16], "iscrowd": 0})
        preds[fn] = [Box("car", [2, 2, 16, 16], 0.60), Box("car", [30, 15, 25, 20], 0.12)]
    gt = {"images": imgs, "categories": CATS, "annotations": anns}
    best_conf, rep = tune_class_conf_from_boxes(preds, gt, default_conf=0.10, min_gt_images=5)
    assert best_conf["car"] >= 0.15 and rep["car"]["best_iou"] > rep["car"]["default_iou"]
    assert best_conf["train"] == 0.10  # lớp ít hơn min_gt_images giữ mặc định


def test_sam_path_coexists_tiny_and_small(tmp_path, monkeypatch):
    import m26pipeline.training.sam_finetune as sf

    monkeypatch.setattr(sf, "FINETUNED_DIR", tmp_path)
    (tmp_path / "sam_v12").mkdir()
    (tmp_path / "sam_v12" / "sam2.1_t.pt").write_bytes(b"t")
    (tmp_path / "sam_v13").mkdir()
    (tmp_path / "sam_v13" / "sam2.1_s.pt").write_bytes(b"s")

    assert sam_path("v12").name == "sam2.1_t.pt"
    assert sam_path("v13").name == "sam2.1_s.pt"


def test_qc13_6_features_and_backward_compat(tmp_path, monkeypatch):
    import m26pipeline.qc.qc_masks as qm
    import m26pipeline.training.qc_train as qt

    monkeypatch.setattr(qt, "QC_MODELS_DIR", tmp_path)
    monkeypatch.setattr(qm, "QC_MODELS_DIR", tmp_path)
    qm._load_model.cache_clear()

    m1 = MaskResult("motorcycle", [10, 10, 20, 20], RLE(**_rle((10, 10, 20, 20))), 0.85, 0.78, score=0.7)
    m2 = MaskResult("rider", [12, 8, 18, 22], RLE(**_rle((12, 8, 18, 22))), 0.82, 0.75, score=0.6)
    m3 = MaskResult("car", [45, 20, 12, 12], RLE(**_rle((45, 20, 12, 12))), 0.95, 0.94, score=0.9)
    nis = neighbor_ious([m1, m2, m3])
    assert nis[0] > 0.5 and nis[1] > 0.5 and nis[2] == 0.0
    feats6 = extract_features([m1, m2, m3], n_features=6)
    assert len(feats6) == 3 and len(feats6[0]) == 6 and feats6[0][4] == 6.0  # motorcycle = 6

    # label_objects n_features=6
    gt = {
        "images": [{"id": 1, "file_name": "a.jpg", "height": H, "width": W}],
        "categories": CATS,
        "annotations": [{"id": 1, "image_id": 1, "category_id": 7, "segmentation": _rle((10, 10, 20, 20)), "iscrowd": 0}],
    }
    item = {"image": "a.jpg", "objects": [
        {"label": "motorcycle", "bbox": [10.0, 10.0, 20.0, 20.0], "mask": _rle((10, 10, 20, 20)),
         "sam_score": 0.9, "box_mask_iou": 0.9, "prompt": "box", "score": 0.8, "flag": "ok", "source": "detected", "p_wrong": None},
    ]}
    _, X_lab, y_lab = label_objects([item], gt, 0.7, n_features=6)
    assert X_lab.shape == (1, 6) and y_lab.tolist() == [0]

    # Train qc-13 (6 đặc trưng) & gọi qc_masks tự nhận diện 6 đặc trưng
    rng = np.random.default_rng(1)
    good = np.c_[rng.uniform(0.85, 1, 60), rng.uniform(0.85, 1, 60), rng.uniform(5, 9, 60),
                 np.zeros(60), rng.integers(0, len(CLASSES), 60), rng.uniform(0, 0.3, 60)]
    bad = np.c_[rng.uniform(0.2, 0.65, 30), rng.uniform(0.3, 0.75, 30), rng.uniform(3, 6, 30),
                rng.integers(0, 2, 30), rng.integers(0, len(CLASSES), 30), rng.uniform(0.4, 0.9, 30)]
    st = train_qc(np.r_[good, bad], np.r_[np.zeros(60, int), np.ones(30, int)], "qc-13-test")
    assert st["n_features"] == 6 and st["auc_cv"] > 0.9

    res_qc = qc_masks("a.jpg", [m1, m2, m3], [], {}, qc_model="qc-13-test")
    assert res_qc.qc_mode == "learned" and all(0.0 <= o.p_wrong <= 1.0 for o in res_qc.objects)
