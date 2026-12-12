"""Ảnh của tôi: dung lượng, danh sách batch kèm ảnh bìa, xóa batch (kế hoạch lưu ảnh cloud 12/12)."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path, PurePosixPath

from app.config import get_settings
from app.errors import Conflict, TooLarge
from app.services import blob, storage

log = logging.getLogger("m26.library")


def used_bytes(conn, user_id: int) -> int:
    row = conn.execute(
        "select coalesce(sum(i.bytes), 0) as n from images i join batches b on b.id = i.batch_id where b.user_id = %s",
        (user_id,),
    ).fetchone()
    return int(row["n"])


def quota_bytes() -> int:
    return max(get_settings().user_quota_mb, 0) * 1024 * 1024


def check_quota(conn, user_id: int, incoming: int) -> None:
    quota = quota_bytes()
    if not quota:
        return
    used = used_bytes(conn, user_id)
    if used + incoming > quota:
        mb = 1024 * 1024
        raise TooLarge(f"Vượt hạn mức lưu ảnh của tài khoản: đã dùng {used / mb:.0f} MB, thêm {incoming / mb:.0f} MB, "
                       f"hạn mức {quota / mb:.0f} MB – xóa bớt batch cũ trong trang Ảnh của tôi")


def overview(conn, user_id: int) -> dict:
    rows = conn.execute(
        """select b.id, b.name, b.status, b.created_at,
                  count(i.id) filter (where i.valid)  as image_count,
                  coalesce(sum(i.bytes), 0)           as bytes,
                  min(i.id) filter (where i.valid)    as cover_image_id
           from batches b left join images i on i.batch_id = b.id
           where b.user_id = %s
           group by b.id order by b.id desc""",
        (user_id,),
    ).fetchall()
    batches = [{**r, "bytes": int(r["bytes"]),
                "cover_url": f"/images/{r['cover_image_id']}/original" if r["cover_image_id"] else None}
               for r in rows]
    return {
        "storage": get_settings().storage,
        "used_bytes": sum(b["bytes"] for b in batches),
        "quota_bytes": quota_bytes(),
        "batches": batches,
    }


def _own_upload_dir(batch: dict) -> str | None:
    """Thư mục ảnh RIÊNG của batch (do tải lên tạo ra) – chỉ thư mục này mới được xóa cùng batch.
    Batch tạo từ split hoặc thư mục dùng chung: không đụng vào ảnh gốc."""
    value = batch.get("image_dir") or ""
    p = PurePosixPath(value.replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts:
        return None
    up = PurePosixPath(storage.to_db(get_settings().import_dir)) / "uploads" / f"u{batch['user_id']}"
    if up.is_absolute() or len(p.parts) != len(up.parts) + 1 or p.parent != up:
        return None
    return p.as_posix()


def delete_batch(conn, batch: dict) -> None:
    """Xóa batch của chính người dùng: dữ liệu DB, file trong data/ của máy này và trên cloud.
    Không xóa task trên CVAT (người dùng tự quản trong CVAT của họ)."""
    if batch["status"] == "ai_running":
        raise Conflict("Batch đang chạy AI – đợi chạy xong rồi xóa")
    bid = batch["id"]
    conn.execute("delete from annot_stats where batch_id = %s", (bid,))
    conn.execute("delete from eval_results where batch_id = %s", (bid,))
    conn.execute("delete from cvat_tasks where batch_id = %s", (bid,))
    conn.execute("delete from images where batch_id = %s", (bid,))  # predictions, image_ai_final: cascade
    conn.execute("delete from batches where id = %s", (bid,))

    prefixes = [f"outputs/{bid}", f"cvat_exports/{bid}"]
    own = _own_upload_dir(batch)
    if own:
        prefixes.append(own)
    conn.commit()  # DB trước: lỗi xóa file sau đó chỉ để lại file mồ côi, không để lại batch hỏng
    for prefix in prefixes:
        local = storage.data_dir() / Path(prefix)
        shutil.rmtree(local, ignore_errors=True)
        try:
            blob.delete_prefix(prefix)
        except Exception as e:  # noqa: BLE001
            log.warning("Batch %s: chưa xóa được %s trên cloud: %s", bid, prefix, type(e).__name__)
