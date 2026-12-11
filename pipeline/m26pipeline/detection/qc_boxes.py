"""Phần 2 – việc 2.2 (C-05): Cổng B – NMS, bỏ box quá nhỏ, luật rider, gắn cờ 'suspect'."""
from __future__ import annotations

from dataclasses import replace

from m26pipeline.config import load_config
from m26pipeline.types import Box

RIDER_VEHICLES = ("bicycle", "motorcycle")
COEXISTING_PAIRS = {frozenset(("rider", "motorcycle")), frozenset(("rider", "bicycle"))}


def box_iou(a: list[float], b: list[float]) -> float:
    """IoU của hai box [x, y, w, h]."""
    ax2, ay2 = a[0] + a[2], a[1] + a[3]
    bx2, by2 = b[0] + b[2], b[1] + b[3]
    iw = max(0.0, min(ax2, bx2) - max(a[0], b[0]))
    ih = max(0.0, min(ay2, by2) - max(a[1], b[1]))
    inter = iw * ih
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def _nms(boxes: list[Box], iou_thr: float, cross_iou: float) -> list[Box]:
    """NMS: cùng lớp dùng iou_thr, khác lớp dùng cross_iou (một vật bị gán 2 lớp, vd car/truck).

    Cặp đồng tồn tại (rider + motorcycle/bicycle) KHÔNG bị cross_iou xóa nhau khi chồng lớn (góc nhìn sau/trước).
    Giữ box điểm cao hơn. Thứ tự kết quả: điểm giảm dần.
    """
    kept: list[Box] = []
    for b in sorted(boxes, key=lambda x: x.score, reverse=True):
        ok = True
        for k in kept:
            if k.label != b.label and frozenset((k.label, b.label)) in COEXISTING_PAIRS:
                continue
            if box_iou(k.bbox, b.bbox) > (iou_thr if k.label == b.label else cross_iou):
                ok = False
                break
        if ok:
            kept.append(b)
    return kept


def _is_ego_hood(b: Box, h: float, w: float, cfg: dict) -> bool:
    """Box chạm đáy ảnh, rất rộng, điểm thấp → nắp capo xe mình (BDD100K quay từ trong xe)."""
    x, y, bw, bh = b.bbox
    return (y + bh >= float(cfg["ego_bottom_ratio"]) * h and bw >= float(cfg["ego_min_width"]) * w
            and b.score < float(cfg["ego_max_score"]))


def qc_boxes(boxes: list[Box], image_size: tuple[int, int]) -> list[Box]:
    """Cổng B: NMS, bỏ box quá nhỏ, luật rider, gắn cờ suspect. image_size = (height, width).

    Trả danh sách box giữ lại (có thể ít hơn đầu vào), sắp theo điểm giảm dần.
    Ngưỡng: configs/default.yaml → qc_boxes (nms_iou, min_area_ratio, suspect_below, rider_iou).
    Luật rider: pedestrian chồng bicycle/motorcycle với IoU > rider_iou → đổi lớp thành rider.
    Box khác lớp trùng nhau (IoU > cross_class_iou) → giữ box điểm cao hơn.
    Box nắp capo xe mình (chạm đáy, rộng, điểm thấp) → bỏ.
    """
    cfg = load_config()["qc_boxes"]
    h, w = image_size
    min_area = float(cfg["min_area_ratio"]) * h * w

    big = [b for b in boxes if b.bbox[2] > 0 and b.bbox[3] > 0 and b.bbox[2] * b.bbox[3] >= min_area
           and not _is_ego_hood(b, h, w, cfg)]

    vehicles = [b for b in big if b.label in RIDER_VEHICLES]
    ruled = []
    for b in big:
        if b.label == "pedestrian" and any(box_iou(b.bbox, v.bbox) > float(cfg["rider_iou"]) for v in vehicles):
            b = replace(b, label="rider")
        ruled.append(b)

    kept = _nms(ruled, float(cfg["nms_iou"]), float(cfg["cross_class_iou"]))
    thr = float(cfg["suspect_below"])
    return [replace(b, flag="suspect" if b.score < thr else "ok") for b in kept]
