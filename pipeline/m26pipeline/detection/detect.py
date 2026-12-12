"""Phần 2 – việc 2.1 (C-05): YOLO-World phát hiện vật thể (ngưỡng thấp để ít bỏ sót).

Model v0 `yolov8s-worldv2-bdd8.pt` đã gắn sẵn 8 lớp theo đúng thứ tự CLASSES
(prompt `pedestrian` → "person"), nên khi chạy không cần CLIP.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from m26pipeline.config import FINETUNED_DIR, PRETRAINED_DIR, load_config
from m26pipeline.types import CLASSES, Box


def model_path(model_version: str) -> Path:
    """"v0" → models/pretrained/<detect.model>; "v1", "v2"… → models/finetuned/<version>.pt."""
    if model_version == "v0":
        return PRETRAINED_DIR / load_config()["detect"]["model"]
    return FINETUNED_DIR / f"{model_version}.pt"


@lru_cache(maxsize=3)
def _load(model_version: str):
    from ultralytics import YOLO

    path = model_path(model_version)
    if not path.is_file():
        raise FileNotFoundError(f"Không thấy model {path}. Chạy scripts/p1_download_models.py (v0) hoặc tải v1.")
    return YOLO(str(path))


def _parse_boxes(
    res,
    wanted: set[str],
    dx: float = 0.0,
    dy: float = 0.0,
    per_cls: dict[str, float] | None = None,
    base_conf: float = 0.0,
) -> list[Box]:
    boxes: list[Box] = []
    if res.boxes is None:
        return boxes
    xyxy = res.boxes.xyxy.cpu().numpy()
    conf = res.boxes.conf.cpu().numpy()
    cls = res.boxes.cls.cpu().numpy().astype(int)
    for (x1, y1, x2, y2), s, c in zip(xyxy, conf, cls):
        if not 0 <= c < len(CLASSES):
            continue
        label = CLASSES[c]
        if label not in wanted:
            continue
        score = float(s)
        thr = per_cls.get(label, base_conf) if per_cls else base_conf
        if score < thr:
            continue
        boxes.append(Box(label=label, bbox=[float(x1) + dx, float(y1) + dy, float(x2 - x1), float(y2 - y1)], score=score))
    return boxes


def filter_boxes_by_class_conf(
    boxes: list[Box], class_conf: dict[str, float] | None, default_conf: float = 0.0
) -> list[Box]:
    """Lọc danh sách Box theo ngưỡng conf riêng của từng lớp."""
    if not class_conf:
        return [b for b in boxes if b.score >= default_conf]
    return [b for b in boxes if b.score >= float(class_conf.get(b.label, default_conf))]


def _tile_crops(w: int, h: int, overlap: float = 0.20) -> list[tuple[int, int, int, int]]:
    """Chia ảnh thành lưới 2×2 có chồng mép `overlap` để tăng khả năng bắt vật nhỏ (<32px)."""
    tw = int(round(w * (0.5 + overlap / 2)))
    th = int(round(h * (0.5 + overlap / 2)))
    xs = [0, max(0, w - tw)]
    ys = [0, max(0, h - th)]
    return [(x, y, min(w, x + tw), min(h, y + th)) for y in ys for x in xs]


def detect(
    image_path: str,
    model_version: str,
    classes: list[str],
    *,
    imgsz: int | None = None,
    class_conf: dict[str, float] | None = None,
) -> list[Box]:
    """Phát hiện vật thể (Cổng B chưa áp dụng).

    model_version: "v0" → models/pretrained/yolov8s-worldv2-bdd8.pt (đã gắn 8 lớp);
                   "v1", "v2"… → models/finetuned/<version>.pt.
    classes      : thường là CLASSES; chỉ giữ box thuộc các lớp này.
    imgsz        : độ phân giải suy luận tùy chọn (None → đọc `detect.imgsz` trong configs/default.yaml).
    class_conf   : dict {tên_lớp: ngưỡng} tùy chọn (None → đọc `detect.class_conf_thresholds`).
    Trả Box với source="detected".
    Nếu configs/default.yaml đặt detect.tiling=true: chạy thêm lưới 2×2 chồng mép 20% để bắt vật nhỏ (Cổng B sẽ gộp NMS).
    """
    cfg = load_config()
    det_cfg = cfg["detect"]
    wanted = set(classes)
    model = _load(model_version)
    base_conf = float(det_cfg["conf_threshold"])
    raw_per_cls = class_conf if class_conf is not None else (det_cfg.get("class_conf_thresholds") or {})
    per_cls = {str(k): float(v) for k, v in raw_per_cls.items()}
    min_conf = min([base_conf, *per_cls.values()]) if per_cls else base_conf
    use_imgsz = imgsz if imgsz is not None else det_cfg.get("imgsz")
    pred_kw: dict = {"conf": min_conf, "device": cfg["runtime"]["device"], "verbose": False}
    if use_imgsz:
        pred_kw["imgsz"] = int(use_imgsz)

    res = model.predict(image_path, **pred_kw)[0]
    boxes = _parse_boxes(res, wanted, per_cls=per_cls, base_conf=base_conf)
    if det_cfg.get("tiling"):
        import numpy as np
        from PIL import Image

        with Image.open(image_path) as im:
            rgb = np.asarray(im.convert("RGB"))
        h, w = rgb.shape[:2]
        for x1, y1, x2, y2 in _tile_crops(w, h):
            crop_bgr = rgb[y1:y2, x1:x2, ::-1]
            tres = model.predict(crop_bgr, **pred_kw)[0]
            boxes.extend(_parse_boxes(tres, wanted, dx=float(x1), dy=float(y1), per_cls=per_cls, base_conf=base_conf))
    return boxes
