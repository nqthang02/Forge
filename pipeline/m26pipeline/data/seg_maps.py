"""Phần 1 – nguồn GT dự phòng khi KHÔNG có nhãn instance segmentation (ins_seg) của BDD100K.

Dữ liệu tải được từ bdd-data.berkeley.edu (nút "Segmentation" và "Labels"):
- `bdd100k_seg_maps.zip`: semantic segmentation 8.000 ảnh của bộ 10K (labels/{train,val}/<tên>_train_id.png),
  giá trị pixel theo Cityscapes: 11 person, 12 rider, 13 car, 14 truck, 15 bus, 16 train, 17 motorcycle,
  18 bicycle, 255 = không gán nhãn.
- `bdd100k_labels.zip`: box phát hiện vật thể bộ 100K (định dạng 2018, mỗi ảnh 1 file JSON).

Cách dựng GT (quyết định 06/12, ghi trong pipeline/CHANGELOG.md 0.5.0):
- `seg_maps_to_coco`: mỗi VÙNG LIỀN NHAU (8-liên thông) của một lớp = 1 object "giả instance".
  mIoU theo SRS 9.1 (hợp mask theo lớp) vì vậy CHÍNH XÁC tuyệt đối; chỉ các phép theo từng object
  (oracle box, nhãn đúng/sai của model chấm nhãn) là xấp xỉ khi hai vật cùng lớp chạm nhau.
  Vùng 255 → 1 annotation iscrowd=1 (bị loại khỏi phép tính mIoU).
- `det100k_to_coco`: box của bộ 100K → COCO chỉ có bbox (dùng fine-tune YOLO-World, C-12).
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

from m26pipeline.data.bdd100k import rle_area_bbox
from m26pipeline.types import CLASSES, category_id
from m26pipeline.utils.rle import mask_to_rle_string

TRAIN_ID_TO_CLASS = {11: "pedestrian", 12: "rider", 13: "car", 14: "truck", 15: "bus", 16: "train",
                     17: "motorcycle", 18: "bicycle"}
IGNORE_ID = 255
DET2018_TO_CLASS = {"person": "pedestrian", "rider": "rider", "car": "car", "truck": "truck", "bus": "bus",
                    "train": "train", "motor": "motorcycle", "bike": "bicycle"}
MIN_COMPONENT_PX = 20  # vùng nhỏ hơn bỏ qua (nhiễu viền)


def _components(mask: np.ndarray) -> list[np.ndarray]:
    import cv2

    n, lab = cv2.connectedComponents(mask.astype(np.uint8), connectivity=8)
    return [lab == i for i in range(1, n) if (lab == i).sum() >= MIN_COMPONENT_PX]


def seg_maps_to_coco(labels_dir: str, images_dir: str, out_path: str) -> str:
    """labels/<part>/*_train_id.png + images/10k/<part>/*.jpg → COCO (mask RLE nén, category theo CLASSES)."""
    labels_p, images_p = Path(labels_dir), Path(images_dir)
    images, annotations = [], []
    missing, per_class = 0, Counter()
    for png in sorted(labels_p.glob("*_train_id.png")):
        name = png.name.split("_train_id")[0] + ".jpg"
        if not (images_p / name).is_file():
            missing += 1
            continue
        lab = np.array(Image.open(png))
        h, w = lab.shape
        img_id = len(images) + 1
        images.append({"id": img_id, "file_name": name, "height": h, "width": w})

        def add(mask: np.ndarray, cls: str, crowd: int) -> None:
            counts = mask_to_rle_string(mask)
            area, bbox = rle_area_bbox(counts, h)
            if area:
                annotations.append({"id": len(annotations) + 1, "image_id": img_id, "category_id": category_id(cls),
                                    "segmentation": {"size": [h, w], "counts": counts}, "area": area,
                                    "bbox": bbox, "iscrowd": crowd})

        for tid, cls in TRAIN_ID_TO_CLASS.items():
            for comp in _components(lab == tid):
                add(comp, cls, 0)
                per_class[cls] += 1
        if (lab == IGNORE_ID).any():
            add(lab == IGNORE_ID, "car", 1)  # vùng không gán nhãn: loại khỏi phép tính (lớp không quan trọng)

    coco = {
        "info": {"source": "bdd100k_seg_maps (semantic → vùng liền nhau)", "missing_images": missing,
                 "objects_per_class": dict(per_class)},
        "licenses": [],
        "categories": [{"id": category_id(c), "name": c, "supercategory": ""} for c in CLASSES],
        "images": images, "annotations": annotations,
    }
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(coco), encoding="utf-8")
    return out_path


def det100k_to_coco(labels_dir: str, images_dir: str, out_path: str) -> str:
    """Box bộ 100K (mỗi ảnh 1 JSON, định dạng 2018) → COCO chỉ có bbox, cho ảnh có trong images_dir."""
    labels_p, images_p = Path(labels_dir), Path(images_dir)
    images, annotations = [], []
    for js in sorted(labels_p.glob("*.json")):
        name = js.stem + ".jpg"
        img = images_p / name
        if not img.is_file():
            continue
        with Image.open(img) as im:
            w, h = im.size
        img_id = len(images) + 1
        images.append({"id": img_id, "file_name": name, "height": h, "width": w})
        frame = (json.loads(js.read_text(encoding="utf-8")).get("frames") or [{}])[0]
        for o in frame.get("objects", []):
            cls, b = DET2018_TO_CLASS.get(o.get("category")), o.get("box2d")
            if cls is None or not b:
                continue
            bw, bh = b["x2"] - b["x1"], b["y2"] - b["y1"]
            if bw <= 1 or bh <= 1:
                continue
            annotations.append({"id": len(annotations) + 1, "image_id": img_id, "category_id": category_id(cls),
                                "bbox": [b["x1"], b["y1"], bw, bh], "area": bw * bh, "iscrowd": 0,
                                "segmentation": []})
    coco = {"info": {"source": "bdd100k_labels 100K (box 2018)"}, "licenses": [],
            "categories": [{"id": category_id(c), "name": c, "supercategory": ""} for c in CLASSES],
            "images": images, "annotations": annotations}
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(coco), encoding="utf-8")
    return out_path
