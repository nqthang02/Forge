"""Phần 4 – việc 4.1: tính mIoU so với ground truth BDD100K (IoU theo lớp trên từng ảnh, rồi lấy trung bình)."""
from __future__ import annotations

from m26pipeline.types import EvalResult


def compute_miou(pred_coco: dict, gt_coco: dict) -> EvalResult:
    raise NotImplementedError("Phần 4 – việc 4.1")
