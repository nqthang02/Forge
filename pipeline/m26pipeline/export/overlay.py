"""Phần 3 – việc 3.4: vẽ box/mask lên ảnh, xuất PNG cho web."""
from __future__ import annotations

from m26pipeline.types import MaskResult


def render_overlay(image_path: str, layers: dict[str, list[MaskResult]], out_path: str) -> str:
    """Vẽ ảnh PNG (rộng 640 px) gồm ảnh gốc + mask tô màu theo lớp (màu trong cvat/labels.json) + viền box.

    layers: {"pred": [...]} cho kết quả AI; có thể thêm {"gt": [...]} (vẽ viền nét đứt) khi so GT.
    Trả out_path. Backend gọi khi chạy AI, lưu vào data/outputs/<batch_id>/overlay/<tên ảnh>.png.
    """
    raise NotImplementedError("Phần 3 – việc 3.4")
