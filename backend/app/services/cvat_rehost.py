"""CVAT của máy host đổi link công khai (Cloudflare Quick Tunnel mỗi lần mở lại ra tên mới).

Máy host ghi link đang dùng vào `<M26_DATA_DIR>/.cvat_public_url`. Lúc Backend khởi động, nếu `CVAT_PUBLIC_URL`
khác link đã ghi → đổi mọi link cũ trong DB sang link mới: kết nối CVAT của người dùng, link task, link project,
server CVAT của batch. Token vẫn dùng được vì vẫn là cùng một CVAT, chỉ khác tên miền.

Chỉ đổi những dòng bắt đầu bằng ĐÚNG link cũ của máy này → máy host khác (CVAT khác, link khác) dùng chung DB
không bị ảnh hưởng.
"""
from __future__ import annotations

import logging
from pathlib import Path

log = logging.getLogger("m26.cvat_rehost")
STATE_FILE = ".cvat_public_url"


def state_path(data_dir: Path) -> Path:
    return Path(data_dir) / STATE_FILE


def rewrite(conn, old: str, new: str) -> dict[str, int]:
    """Đổi tiền tố `old` → `new` trong 4 chỗ lưu link CVAT. Trả số dòng đã đổi mỗi chỗ."""
    old, new = old.rstrip("/"), new.rstrip("/")
    n = len(old)
    like = old.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "/%"
    out = {}
    out["cvat_connections"] = conn.execute(
        "update cvat_connections set url = %s, updated_at = now() where url = %s", (new, old)).rowcount
    out["cvat_tasks"] = conn.execute(
        "update cvat_tasks set url = %s || substr(url, %s) where url like %s", (new, n + 1, like)).rowcount
    out["batches.cvat_project_url"] = conn.execute(
        "update batches set cvat_project_url = %s || substr(cvat_project_url, %s) where cvat_project_url like %s",
        (new, n + 1, like)).rowcount
    out["batches.cvat_server"] = conn.execute(
        "update batches set cvat_server = jsonb_set(cvat_server, '{url}', to_jsonb(%s::text)) "
        "where cvat_server->>'url' = %s", (new, old)).rowcount
    return out


def sync(conn, public_url: str, data_dir: Path) -> dict[str, int] | None:
    """Gọi lúc khởi động. Không đặt CVAT_PUBLIC_URL → không làm gì. Trả số dòng đã đổi (None nếu không đổi)."""
    public_url = (public_url or "").rstrip("/")
    if not public_url:
        return None
    path = state_path(data_dir)
    old = path.read_text(encoding="utf-8").strip().rstrip("/") if path.is_file() else ""
    changed = None
    if old and old != public_url:
        changed = rewrite(conn, old, public_url)
        conn.commit()
        log.warning("Link CVAT đổi %s → %s: đã cập nhật %s", old, public_url,
                    ", ".join(f"{k} {v}" for k, v in changed.items()))
    if old != public_url:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(public_url + "\n", encoding="utf-8")
    return changed
