"""Chạy AI ở nền cho một batch (SRS FR-B02, NFR-04).

- Mỗi ảnh một transaction: xóa predictions cũ → ghi mới → cập nhật ảnh + tiến độ. Tắt server giữa chừng
  không làm hỏng DB; chạy lại chỉ chạy ảnh chưa có kết quả (không nhân đôi predictions).
- Lỗi 1 ảnh: ghi images.error, chạy tiếp. Mọi ảnh lỗi hoặc lỗi chung → batch failed.
- Khởi động server: batch còn ai_running (bị cắt ngang) → failed, error = "server_restarted".
- Có biến M26_RUNNING_DIR (script deploy/windows/auto-update.ps1 đặt) → trong lúc chạy ghi file
  batch-<id>.running ở đó, để script tự cập nhật không restart backend giữa chừng.
"""
from __future__ import annotations

import logging
import os
import socket
from contextlib import contextmanager
from pathlib import Path

from app.config import get_settings
from app.db import repo_batches, repo_images
from app.db.session import connect
from app.services import pipeline, states, storage

log = logging.getLogger("m26.runner")

RESTARTED = "server_restarted"
# Tên máy host đang chạy backend này (DB có thể dùng chung nhiều máy). Ghi vào batches.runner_host khi bấm Chạy AI.
HOST = os.environ.get("M26_HOST_ID") or socket.gethostname()
# Batch ai_running của máy KHÁC (hoặc chưa ghi runner_host) chỉ bị coi là chết khi quá lâu không cập nhật tiến độ
# (mỗi ảnh xong runner cập nhật updated_at).
STALE_MINUTES = 30


def _progress(conn, batch_id: int) -> None:
    conn.execute(
        "update batches set progress_done = %s, updated_at = now() where id = %s",
        (repo_images.count_done(conn, batch_id), batch_id),
    )


@contextmanager
def _running_marker(batch_id: int):
    """Đánh dấu batch đang chạy bằng 1 file (chỉ khi có M26_RUNNING_DIR). Lỗi ghi file không chặn việc chạy AI."""
    d = os.environ.get("M26_RUNNING_DIR")
    marker = Path(d) / f"batch-{batch_id}.running" if d else None
    if marker is not None:
        try:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(str(os.getpid()), encoding="ascii")
        except OSError:
            log.warning("Không ghi được %s", marker)
            marker = None
    try:
        yield
    finally:
        if marker is not None:
            marker.unlink(missing_ok=True)


def run_batch(batch_id: int) -> None:
    with _running_marker(batch_id):
        _run_batch(batch_id)


def _run_batch(batch_id: int) -> None:
    with connect(get_settings().database_url) as conn:
        try:
            batch = repo_batches.get_any(conn, batch_id)
            # Chạy lại: xóa lỗi cũ để ảnh lỗi được thử lại
            conn.execute("update images set error = null where batch_id = %s and risk is null", (batch_id,))
            _progress(conn, batch_id)
            conn.commit()
            todo = repo_images.pending(conn, batch_id)
        except Exception as e:  # lỗi chung trước khi chạy ảnh nào
            conn.rollback()
            log.exception("Batch %s: lỗi khi chuẩn bị chạy AI", batch_id)
            states.set_status(conn, batch_id, "failed", f"Lỗi chuẩn bị: {e}"[:500])
            conn.commit()
            return

        for img in todo:
            try:
                overlay = storage.overlay_path(batch_id, img["file_name"])
                pipeline.set_last_gate_b(None)
                src = storage.fetch(img["path"])  # máy này thiếu ảnh → tải từ cloud (M26_STORAGE=s3)
                qc, size = pipeline.process_image(
                    str(src), batch["model_version"], batch["qc_model"],
                    batch["thresholds"], overlay,
                )
                gate_b = pipeline.pop_last_gate_b() or {
                    "detected": len(qc.objects),
                    "kept": len(qc.objects),
                    "suspect": sum(1 for o in qc.objects if o.flag == "suspect"),
                }
                storage.keep(overlay)
                repo_images.save_result(conn, img["id"], qc, size, storage.to_db(overlay), gate_b)
            except Exception as e:  # noqa: BLE001 – lỗi 1 ảnh: ghi lại, chạy tiếp
                conn.rollback()
                log.warning("Batch %s, ảnh %s lỗi: %s", batch_id, img["file_name"], e)
                repo_images.save_error(conn, img["id"], f"{type(e).__name__}: {e}")
            _progress(conn, batch_id)
            conn.commit()

        ok = conn.execute(
            "select count(*) n from images where batch_id = %s and valid and risk is not null", (batch_id,)
        ).fetchone()["n"]
        if ok == 0 and batch["progress_total"] > 0:
            states.set_status(conn, batch_id, "failed", "Mọi ảnh đều lỗi khi chạy AI – xem images.error")
        else:
            repo_images.ensure_min_sample(conn, batch_id)  # mỗi nhóm Vàng/Xanh có ảnh → ít nhất 1 mẫu
            states.set_status(conn, batch_id, "ai_done")
        conn.commit()


def recover_interrupted(conn) -> int:
    """Lúc khởi động: batch ai_running bị cắt ngang → failed (cho phép Chạy AI lại).

    DB có thể dùng chung nhiều máy host → chỉ đánh failed batch do CHÍNH máy này chạy, hoặc batch (máy khác / chưa
    ghi runner_host) đã quá STALE_MINUTES không cập nhật tiến độ. Batch đang chạy thật trên máy khác được giữ nguyên.
    """
    rows = conn.execute(
        """update batches set status = 'failed', error = %s, updated_at = now()
           where status = 'ai_running'
             and (runner_host = %s or updated_at < now() - make_interval(mins => %s))
           returning id""",
        (RESTARTED, HOST, STALE_MINUTES),
    ).fetchall()
    if not conn.autocommit:
        conn.commit()
    return len(rows)
