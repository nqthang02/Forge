"""Phần 2 – việc 2.1: YOLO-World phát hiện vật thể (ngưỡng thấp, map pedestrian → 'person' khi tạo prompt)."""
from __future__ import annotations

from m26pipeline.types import Box


def detect(image_path: str, model_version: str, classes: list[str]) -> list[Box]:
    """YOLO-World phát hiện vật thể (Cổng B chưa áp dụng).

    model_version: "v0" → models/pretrained/yolov8s-worldv2-bdd8.pt (đã gắn 8 lớp);
                   "v1", "v2"… → models/finetuned/<version>.pt.
    classes      : thường là CLASSES; `pedestrian` được đổi thành prompt "person" bên trong.
    Trả Box với source="detected", ngưỡng conf lấy từ configs/default.yaml (detect.conf_threshold).
    """
    raise NotImplementedError("Phần 2 – việc 2.1")
