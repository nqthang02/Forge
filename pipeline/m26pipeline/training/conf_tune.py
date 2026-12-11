"""Tối ưu ngưỡng conf riêng cho từng lớp trong 8 lớp BDD100K (chỉ chạy trên tập seed/val, KHÔNG đụng tập test).

Mục tiêu: cực đại hóa union-per-class box IoU (bản tương đương cấp box của chỉ số mIoU theo lớp trong SRS 9.1)
cho từng lớp độc lập bằng cách quét lưới ngưỡng trên các box đã detect sẵn một lần ở ngưỡng thấp (vd 0.05).
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import numpy as np

from m26pipeline.detection.detect import detect, filter_boxes_by_class_conf
from m26pipeline.detection.qc_boxes import qc_boxes
from m26pipeline.metrics.miou import is_crowd
from m26pipeline.types import CLASSES, Box

DEFAULT_GRID = (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55)


def _raster_boxes(boxes: list[list[float]], h: int, w: int, scale: float) -> np.ndarray:
    sh, sw = max(1, int(round(h * scale))), max(1, int(round(w * scale)))
    canvas = np.zeros((sh, sw), dtype=bool)
    for x, y, bw, bh in boxes:
        x0 = max(0, min(sw, int(round(x * scale))))
        y0 = max(0, min(sh, int(round(y * scale))))
        x1 = max(0, min(sw, int(round((x + bw) * scale))))
        y1 = max(0, min(sh, int(round((y + bh) * scale))))
        if x1 > x0 and y1 > y0:
            canvas[y0:y1, x0:x1] = True
    return canvas


def tune_class_conf_from_boxes(
    pred_boxes_by_img: dict[str, list[Box]],
    gt_coco: dict,
    *,
    grid: tuple[float, ...] = DEFAULT_GRID,
    default_conf: float = 0.10,
    min_gt_images: int = 5,
    max_side: int = 320,
) -> tuple[dict[str, float], dict[str, dict]]:
    """Tìm ngưỡng conf tối ưu cho từng lớp trong CLASSES từ box đã detect sẵn trên tập validation/seed.

    Trả về:
      - best_conf: {tên_lớp: ngưỡng_tối_ưu}
      - report   : {tên_lớp: {"best_conf", "best_iou", "default_iou", "gt_images"}}
    """
    names = {c["id"]: c["name"] for c in gt_coco.get("categories", [])}
    im_by_name = {Path(im["file_name"]).name: im for im in gt_coco.get("images", [])}
    gt_by_img_cls: dict[str, dict[str, list[list[float]]]] = defaultdict(lambda: defaultdict(list))
    crowd_by_img: dict[str, list[list[float]]] = defaultdict(list)

    im_id_to_name = {im["id"]: Path(im["file_name"]).name for im in gt_coco.get("images", [])}
    for an in gt_coco.get("annotations", []):
        fn = im_id_to_name.get(an["image_id"])
        if fn is None or fn not in pred_boxes_by_img:
            continue
        bbox = list(map(float, an["bbox"]))
        if is_crowd(an):
            crowd_by_img[fn].append(bbox)
            continue
        cls = names.get(an["category_id"])
        if cls in CLASSES:
            gt_by_img_cls[fn][cls].append(bbox)

    common = sorted(fn for fn in pred_boxes_by_img if fn in im_by_name)
    hw_scale = {}
    crowd_masks = {}
    for fn in common:
        h, w = int(im_by_name[fn]["height"]), int(im_by_name[fn]["width"])
        scale = min(1.0, max_side / max(h, w))
        hw_scale[fn] = (h, w, scale)
        crowd_masks[fn] = _raster_boxes(crowd_by_img.get(fn, []), h, w, scale) if crowd_by_img.get(fn) else None

    best_conf: dict[str, float] = {}
    report: dict[str, dict] = {}

    for cls in CLASSES:
        gt_imgs = [fn for fn in common if gt_by_img_cls[fn].get(cls)]
        if len(gt_imgs) < min_gt_images:
            best_conf[cls] = round(float(default_conf), 3)
            report[cls] = {"best_conf": best_conf[cls], "best_iou": None, "default_iou": None, "gt_images": len(gt_imgs)}
            continue

        # Dựng sẵn raster GT của lớp cls trên các ảnh có mặt
        gt_raster = {}
        for fn in gt_imgs:
            h, w, scale = hw_scale[fn]
            gt_raster[fn] = _raster_boxes(gt_by_img_cls[fn][cls], h, w, scale)

        def eval_thr(thr: float) -> float:
            ious = []
            for fn in common:
                g = gt_raster.get(fn)
                pboxes = [b.bbox for b in pred_boxes_by_img[fn] if b.label == cls and b.score >= thr]
                if g is None and not pboxes:
                    continue
                h, w, scale = hw_scale[fn]
                p = _raster_boxes(pboxes, h, w, scale) if pboxes else np.zeros((max(1, int(round(h * scale))), max(1, int(round(w * scale)))), bool)
                g_arr = g if g is not None else np.zeros_like(p)
                cm = crowd_masks[fn]
                if cm is not None:
                    keep = ~cm
                    g_arr = g_arr & keep
                    p = p & keep
                union = int((g_arr | p).sum())
                if union:
                    ious.append(int((g_arr & p).sum()) / union)
            return float(np.mean(ious)) if ious else 0.0

        def_iou = eval_thr(default_conf)
        best_t, best_v = float(default_conf), def_iou
        for thr in grid:
            v = eval_thr(thr)
            if v > best_v + 1e-6:
                best_t, best_v = float(thr), v
        best_conf[cls] = round(best_t, 3)
        report[cls] = {
            "best_conf": best_conf[cls],
            "best_iou": round(best_v, 4),
            "default_iou": round(def_iou, 4),
            "gt_images": len(gt_imgs),
        }

    return best_conf, report


def collect_boxes_for_tuning(
    img_paths: list[Path],
    model_version: str,
    *,
    imgsz: int | None = None,
    min_conf: float = 0.05,
    apply_gate_b: bool = True,
) -> dict[str, list[Box]]:
    """Chạy detect một lần ở ngưỡng thấp `min_conf` (+ Cổng B tùy chọn) để phục vụ quét ngưỡng 8 lớp."""
    from PIL import Image

    low_conf = {c: min_conf for c in CLASSES}
    out: dict[str, list[Box]] = {}
    for p in img_paths:
        boxes = detect(str(p), model_version, CLASSES, imgsz=imgsz, class_conf=low_conf)
        if apply_gate_b:
            with Image.open(p) as im:
                w, h = im.size
            boxes = qc_boxes(boxes, (h, w))
        out[p.name] = boxes
    return out


__all__ = ["DEFAULT_GRID", "collect_boxes_for_tuning", "filter_boxes_by_class_conf", "tune_class_conf_from_boxes"]
