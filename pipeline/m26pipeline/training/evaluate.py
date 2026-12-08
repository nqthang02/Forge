"""Phần 5 – việc 5.4 (C-12): đánh giá một phiên bản detector trên phần BÁO CÁO của test vàng.

Chạy đủ chuỗi detect → Cổng B → SAM2 trên mọi ảnh gold_report, xuất COCO, so với GT bằng compute_miou.
gold_report CHỈ dùng để đánh giá – không bao giờ train trên tập này.
"""
from __future__ import annotations

import json

from m26pipeline.config import PROCESSED_DIR, SPLIT_IMAGE_DIRS, SPLITS_DIR
from m26pipeline.types import CLASSES, EvalResult, ImageQC


def evaluate_gold(model_version: str, limit: int | None = None) -> EvalResult:
    """mIoU (và theo lớp) của pipeline dùng detector `model_version` trên gold_report."""
    from PIL import Image

    from m26pipeline.data.split import read_split
    from m26pipeline.detection.detect import detect
    from m26pipeline.detection.qc_boxes import qc_boxes
    from m26pipeline.export.coco import to_coco
    from m26pipeline.metrics.miou import compute_miou
    from m26pipeline.segmentation.segment import segment

    gt = json.loads((PROCESSED_DIR / "gt_coco_gold_report.json").read_text(encoding="utf-8"))
    names = read_split(str(SPLITS_DIR), "gold_report")[:limit]
    root = SPLIT_IMAGE_DIRS["gold_report"]
    results, sizes = [], {}
    for n in names:
        path = root / n
        with Image.open(path) as im:
            w, h = im.size
        sizes[n] = (h, w)
        masks = segment(str(path), qc_boxes(detect(str(path), model_version, CLASSES), (h, w)))
        results.append(ImageQC(n, "green", 1.0, masks))
    pred = to_coco(results, {n: n for n in names}, CLASSES, sizes)
    return compute_miou(pred, gt)
