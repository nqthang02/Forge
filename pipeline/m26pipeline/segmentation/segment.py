"""Phần 2 – việc 2.3 (C-05): SAM2 tạo mask từ box (qua ultralytics)."""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from m26pipeline.config import PRETRAINED_DIR, load_config
from m26pipeline.types import RLE, Box, MaskResult
from m26pipeline.utils.rle import mask_to_rle_string


@lru_cache(maxsize=1)
def _load(name: str):
    from ultralytics import SAM

    path = PRETRAINED_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"Không thấy {path}. Chạy scripts/p1_download_models.py.")
    return SAM(str(path))


def mask_bbox_iou(mask: np.ndarray, bbox: list[float]) -> float:
    """IoU giữa box đầu vào và box bao quanh mask (đo mask có 'lệch' box không)."""
    ys, xs = np.nonzero(mask)
    if xs.size == 0:
        return 0.0
    from m26pipeline.detection.qc_boxes import box_iou

    mb = [float(xs.min()), float(ys.min()), float(xs.max() - xs.min() + 1), float(ys.max() - ys.min() + 1)]
    return box_iou(bbox, mb)


def segment(image_path: str, boxes: list[Box], points: list[dict] | None = None) -> list[MaskResult]:
    """SAM2 tạo mask cho từng box.

    CAM KẾT: len(kết quả) == len(boxes) và cùng thứ tự; MaskResult mang sẵn score/flag/source
    của box tương ứng (p_wrong = None). points: [{"x", "y", "positive"}] tùy chọn, theo pixel
    (bản demo chưa dùng; giữ để mở rộng).
    """
    if not boxes:
        return []
    cfg = load_config()
    xyxy = [[b.bbox[0], b.bbox[1], b.bbox[0] + b.bbox[2], b.bbox[1] + b.bbox[3]] for b in boxes]
    res = _load(cfg["segment"]["model"]).predict(
        image_path, bboxes=xyxy, device=cfg["runtime"]["device"], verbose=False
    )[0]
    masks = res.masks.data.cpu().numpy().astype(bool) if res.masks is not None else np.zeros((0, 1, 1), bool)
    h, w = res.orig_shape
    scores = (
        res.boxes.conf.cpu().numpy().tolist()
        if res.boxes is not None and len(res.boxes) == len(boxes)
        else [0.0] * len(boxes)
    )

    out: list[MaskResult] = []
    for i, b in enumerate(boxes):
        m = masks[i] if i < len(masks) else np.zeros((h, w), bool)
        if m.shape != (h, w):  # an toàn: phóng mask về đúng kích thước ảnh gốc
            from PIL import Image

            m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((w, h))) > 127
        out.append(
            MaskResult(
                label=b.label,
                bbox=list(b.bbox),
                mask=RLE(size=[h, w], counts=mask_to_rle_string(m)),
                sam_score=float(scores[i]),
                box_mask_iou=mask_bbox_iou(m, b.bbox),
                prompt="box",
                score=b.score,
                flag=b.flag,
                source=b.source,
            )
        )
    return out
