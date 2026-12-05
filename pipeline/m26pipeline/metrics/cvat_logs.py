"""Phần 4 – việc 4.2: đọc log sự kiện CVAT → thời gian và số click cho từng ảnh."""
from __future__ import annotations

from m26pipeline.types import AnnotStats


def parse_cvat_logs(events: list[dict]) -> list[AnnotStats]:
    """Từ log sự kiện CVAT → thời gian, số click, số object theo (job, frame).

    events: các dòng log đã đọc từ file export của CVAT 2.76 (định dạng chốt sau việc A-03, ghi
    vào pipeline/CHANGELOG.md). Thời gian bỏ khoảng nghỉ > metrics.idle_gap_s giây.
    """
    raise NotImplementedError("Phần 4 – việc 4.2")
