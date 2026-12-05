"""Phần 3 – việc 3.1: xuất kết quả sang COCO 1.0 (mask RLE) để import vào CVAT."""
from __future__ import annotations

from m26pipeline.types import ImageQC


def to_coco(results: list[ImageQC], image_files: dict[str, str], classes: list[str]) -> dict:
    """COCO 1.0 (mask RLE) để import vào CVAT 2.76.

    image_files: {image_id: tên file trong task CVAT}. `file_name` trong COCO phải khớp đúng tên
    ảnh đã upload lên task, nếu không CVAT bỏ qua nhãn.
    """
    raise NotImplementedError("Phần 3 – việc 3.1")
