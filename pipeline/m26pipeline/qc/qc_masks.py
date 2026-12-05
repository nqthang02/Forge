"""Phần 5 – việc 5.1–5.2: QC 2 – chấm điểm rủi ro → red/yellow/green, hiệu chỉnh ngưỡng bằng GT."""
from __future__ import annotations

from m26pipeline.types import Box, ImageQC, MaskResult


def qc_masks(
    image_id: str,
    masks: list[MaskResult],
    boxes: list[Box],
    thresholds: dict,
    qc_model: str | None = None,
) -> ImageQC:
    """Cổng C: điền p_wrong cho từng mask, tính điểm ảnh, xếp Đỏ/Vàng/Xanh, chọn mẫu duyệt.

    image_id  : tên file ảnh (dùng để băm chọn mẫu duyệt – chạy lại ra cùng kết quả).
    thresholds: load_config()["qc_masks"] (red_below, green_from, sample_yellow, sample_green…).
    qc_model  : "qc-1"… → models/qc/<tên>.joblib; None hoặc file không có → chế độ rule (qc_mode="rule").
    """
    raise NotImplementedError("Phần 5 – việc 5.1–5.2")
