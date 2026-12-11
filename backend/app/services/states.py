"""Máy trạng thái batch (SRS 4.2, bảng "Trạng thái cần" của 6.3)."""
from __future__ import annotations

from app.errors import Conflict

STATUSES: tuple[str, ...] = (
    "created", "validated", "ai_running", "ai_done", "in_cvat", "results_pulled", "measured", "failed",
)

# hành động → các trạng thái batch được phép
ALLOWED: dict[str, set[str]] = {
    "run": {"validated", "failed"},
    "images": {"ai_done", "in_cvat", "results_pulled", "measured"},
    "cvat_url": {"in_cvat", "results_pulled", "measured"},
    "push": {"ai_done"},
    "manual_tasks": {"ai_done"},
    # SRS 4.2: lấy lại / upload lại / đo lại được (ghi đè); lấy lại khi đã đo → xoá số đo, về results_pulled
    "pull": {"in_cvat", "results_pulled", "measured"},
    "upload": {"in_cvat", "results_pulled", "measured"},
    "measure": {"results_pulled", "measured"},
    "preflight": {"results_pulled", "measured"},
    "compare": {"measured"},
}


def require(batch: dict, action: str) -> None:
    """Ném Conflict (409) nếu batch không ở trạng thái cho phép làm `action`."""
    ok = ALLOWED[action]
    if batch["status"] not in ok:
        raise Conflict(
            f"Batch {batch['id']} đang ở trạng thái {batch['status']}, cần {' hoặc '.join(sorted(ok))}"
        )


def set_status(conn, batch_id: int, status: str, error: str | None = None) -> None:
    if status not in STATUSES:
        raise ValueError(status)
    conn.execute(
        "update batches set status = %s, error = %s, updated_at = now() where id = %s",
        (status, error, batch_id),
    )
