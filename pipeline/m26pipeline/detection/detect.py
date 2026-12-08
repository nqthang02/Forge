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
    from ultralytics import YOLOWorld

    path = model_path(model_version)
    if not path.is_file():
        raise FileNotFoundError(f"Không thấy model {path}. Chạy scripts/p1_download_models.py (v0) hoặc tải v1.")
    return YOLOWorld(str(path))


def detect(image_path: str, model_version: str, classes: list[str]) -> list[Box]:
    """YOLO-World phát hiện vật thể (Cổng B chưa áp dụng).

    model_version: "v0" → models/pretrained/yolov8s-worldv2-bdd8.pt (đã gắn 8 lớp);
                   "v1", "v2"… → models/finetuned/<version>.pt.
    classes      : thường là CLASSES; chỉ giữ box thuộc các lớp này.
    Trả Box với source="detected", ngưỡng conf lấy từ configs/default.yaml (detect.conf_threshold).
    """
    cfg = load_config()
    wanted = set(classes)
    res = _load(model_version).predict(
        image_path,
        conf=float(cfg["detect"]["conf_threshold"]),
        device=cfg["runtime"]["device"],
        verbose=False,
    )[0]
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
        boxes.append(Box(label=label, bbox=[float(x1), float(y1), float(x2 - x1), float(y2 - y1)], score=float(s)))
    return boxes
