"""Phần 4 – việc 4.1 (C-08): mIoU theo định nghĩa SRS 9.1.

Mỗi ảnh: với mỗi lớp có trong GT hoặc dự đoán → IoU giữa HỢP các mask dự đoán và HỢP các mask GT
của lớp đó; trung bình các lớp → mIoU ảnh; trung bình các ảnh → mIoU tập.
Vùng `iscrowd` của GT bị loại khỏi phép tính (không phạt nếu bỏ sót, không thưởng nếu tô).
Ảnh được ghép giữa hai file theo `file_name`; chỉ tính ảnh có mặt ở CẢ HAI file.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from m26pipeline.types import EvalResult


def _decode(seg, h: int, w: int) -> np.ndarray:
    """Polygon / RLE nén / RLE chưa nén (COCO) → mask bool (h, w)."""
    from pycocotools import mask as mu

    if isinstance(seg, list):  # polygon
        if not seg:
            return np.zeros((h, w), bool)
        rle = mu.merge(mu.frPyObjects(seg, h, w))
    elif isinstance(seg, dict) and isinstance(seg.get("counts"), list):  # RLE chưa nén (CVAT hay xuất)
        rle = mu.frPyObjects(seg, h, w)
    elif isinstance(seg, dict):
        rle = {"size": seg["size"], "counts": seg["counts"].encode() if isinstance(seg["counts"], str) else seg["counts"]}
    else:
        return np.zeros((h, w), bool)
    return mu.decode(rle).astype(bool)


def is_crowd(ann: dict) -> bool:
    """Xác định annotation có phải vùng crowd không (tương thích CVAT COCO 1.0 RLE).

    CVAT khi xuất mask RLE tự đặt ``iscrowd: 1`` cho mọi mask và lưu cờ crowd thật ở
    ``attributes.crowd`` (True/False). Nếu có ``attributes.crowd`` thì ưu tiên đọc nó;
    ngược lại (BDD100K/IDD/COCO chuẩn) dùng ``ann.get("iscrowd")``.
    Có ``attributes`` (dấu hiệu xuất từ CVAT) mà không có khóa ``crowd`` (vd. CVAT 2.82 chỉ ghi
    ``{"occluded": False}``) → KHÔNG phải crowd: ``iscrowd: 1`` lúc đó chỉ là cách CVAT ghi mask RLE.
    """
    attrs = ann.get("attributes")
    if isinstance(attrs, dict):
        return bool(attrs.get("crowd", False))
    return bool(ann.get("iscrowd"))


def _class_masks(coco: dict, image: dict, h: int, w: int, use_crowd: bool = True) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """{tên lớp: hợp mask}, mask vùng crowd của một ảnh. use_crowd=False (bên dự đoán): bỏ qua cờ iscrowd."""
    names = {c["id"]: c["name"] for c in coco.get("categories", [])}
    per: dict[str, np.ndarray] = {}
    crowd = np.zeros((h, w), bool)
    for a in coco["_by_img"].get(image["id"], []):
        m = _decode(a.get("segmentation"), h, w)
        if use_crowd and is_crowd(a):
            crowd |= m
            continue
        name = names.get(a["category_id"])
        if name is None:
            continue
        per[name] = per.get(name, np.zeros((h, w), bool)) | m
    return per, crowd


def _index(coco: dict) -> dict:
    by_img = defaultdict(list)
    for a in coco.get("annotations", []):
        by_img[a["image_id"]].append(a)
    return {**coco, "_by_img": by_img, "_by_name": {im["file_name"]: im for im in coco.get("images", [])}}


def per_image_iou(pred_coco: dict, gt_coco: dict) -> dict[str, dict[str, float]]:
    """{file_name: {lớp: IoU}} cho các ảnh có ở cả hai file (dùng cho mIoU theo màu, theo nửa…)."""
    pred, gt = _index(pred_coco), _index(gt_coco)
    out: dict[str, dict[str, float]] = {}
    for name, gimg in gt["_by_name"].items():
        pimg = pred["_by_name"].get(name)
        if pimg is None:
            continue
        h, w = int(gimg["height"]), int(gimg["width"])
        gmask, crowd = _class_masks(gt, gimg, h, w)
        pmask, _ = _class_masks(pred, pimg, h, w, use_crowd=False)  # crowd chỉ lấy từ GT
        keep = ~crowd
        ious = {}
        for cls in set(gmask) | set(pmask):
            g = gmask.get(cls, np.zeros((h, w), bool)) & keep
            p = pmask.get(cls, np.zeros((h, w), bool)) & keep
            union = int((g | p).sum())
            if union:
                ious[cls] = int((g & p).sum()) / union
        out[name] = ious
    return out


def compute_miou(pred_coco: dict, gt_coco: dict) -> EvalResult:
    """mIoU tập ảnh + mIoU theo lớp (trung bình trên các ảnh có lớp đó).

    Ảnh không có lớp nào ở cả GT lẫn dự đoán thì không tính. Không có ảnh chung → miou = 0.
    """
    per_img = per_image_iou(pred_coco, gt_coco)
    img_scores = [float(np.mean(list(d.values()))) for d in per_img.values() if d]
    by_cls: dict[str, list[float]] = defaultdict(list)
    for d in per_img.values():
        for cls, v in d.items():
            by_cls[cls].append(v)
    return EvalResult(
        miou=float(np.mean(img_scores)) if img_scores else 0.0,
        per_class={c: float(np.mean(v)) for c, v in sorted(by_cls.items())},
    )
