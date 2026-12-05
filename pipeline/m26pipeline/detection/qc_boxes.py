"""Phần 2 – việc 2.2: QC 1 – bỏ box trùng/quá nhỏ, gắn cờ 'suspect' cho box nghi ngờ."""
from __future__ import annotations

from m26pipeline.types import Box


def qc_boxes(boxes: list[Box], image_size: tuple[int, int]) -> list[Box]:
    """Cổng B: NMS, bỏ box quá nhỏ, luật rider, gắn cờ suspect. image_size = (height, width).

    Trả danh sách box giữ lại (có thể ít hơn đầu vào). Ngưỡng: configs/default.yaml → qc_boxes.
    """
    raise NotImplementedError("Phần 2 – việc 2.2")
