"""Phần 2 – việc 2.3: SAM2 tạo mask (box → vật thể, point → vùng nền)."""
from __future__ import annotations

from m26pipeline.types import Box, MaskResult


def segment(image_path: str, boxes: list[Box], points: list[dict] | None = None) -> list[MaskResult]:
    """SAM2 tạo mask cho từng box.

    CAM KẾT: len(kết quả) == len(boxes) và cùng thứ tự; MaskResult mang sẵn score/flag/source
    của box tương ứng (p_wrong = None). points: [{"x", "y", "positive"}] tùy chọn, theo pixel.
    """
    raise NotImplementedError("Phần 2 – việc 2.3")
