"""Thông tin server CVAT của từng batch (DO-00 tự động).

Mỗi người dùng nối CVAT bản nào cũng được: Backend tự ghi server/phiên bản/có SAM2 hay không vào batch
(lúc đẩy task, nhập task tay, lấy kết quả). Báo cáo gộp A + B so hai batch:
- `same`       cùng server, cùng bản                         → gộp bình thường
- `compatible` khác server hoặc khác bản, cùng công cụ SAM2  → gộp, kèm lưu ý trong báo cáo
- `mixed`      một bên có SAM2, một bên không                → chưa kết luận (not_ready) trừ khi cho phép
- `unknown`    thiếu thông tin ở một batch                   → gộp, kèm lưu ý "kiểm tra tay"
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.db import repo_batches

# Các bản CVAT đã chạy thử bộ đọc log (parse_cvat_logs) – bản ngoài danh sách vẫn đo, chỉ thêm lưu ý.
LOG_TESTED = ("2.76", "2.82", "2.84")


def _minor(version: str | None) -> str | None:
    if not version:
        return None
    parts = str(version).lstrip("v").split(".")
    return ".".join(parts[:2]) if len(parts) >= 2 else None


def record(conn, batch: dict, client) -> dict | None:
    """Hỏi server CVAT (best-effort) và ghi vào batch. Bản đổi so với lần trước → giữ `version_first`."""
    fn = getattr(client, "server_info", None)
    if fn is None:
        return None
    info = dict(fn() or {})
    if not info:
        return None
    info["checked_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    old = batch.get("cvat_server") or {}
    first = old.get("version_first") or old.get("version")
    if old and old.get("url") == info.get("url") and first and info.get("version") and first != info["version"]:
        info["version_first"] = first  # server được nâng cấp giữa chừng
    repo_batches.set_cvat_server(conn, batch["id"], info)
    batch["cvat_server"] = info
    return info


def label(info: dict | None) -> str:
    if not info:
        return "chưa rõ server"
    sam = {True: "có SAM2", False: "không có SAM2", None: "chưa rõ SAM2"}[info.get("sam2")]
    return f"{info.get('url') or '?'} · CVAT {info.get('version') or '?'} · {sam}"


def notes_for(info: dict | None) -> list[str]:
    """Lưu ý của MỘT batch (dùng cho trang So sánh và báo cáo)."""
    if not info:
        return []
    out = []
    if info.get("version_first"):
        out.append(f"Server CVAT đổi bản giữa chừng ({info['version_first']} → {info.get('version')}) – log trước/sau có thể ghi khác nhau")
    m = _minor(info.get("version"))
    if m and m not in LOG_TESTED:
        out.append(f"Bộ đọc log chưa được kiểm trên CVAT {info.get('version')} (đã kiểm {', '.join(LOG_TESTED)}) – xem lại vài ảnh bằng tay")
    return out


def compare(a: dict | None, b: dict | None) -> dict:
    """So server của hai batch → {level, notes}."""
    if not a or not b:
        return {"level": "unknown",
                "notes": ["Chưa có thông tin server CVAT của một batch (đẩy task trước khi có tính năng này) – "
                          "bấm Lấy lại kết quả để ghi, hoặc tự xác nhận hai người dùng cùng server"]}
    notes: list[str] = []
    sa, sb = a.get("sam2"), b.get("sam2")
    if sa is not None and sb is not None and sa != sb:
        return {"level": "mixed",
                "notes": [f"Hai server khác công cụ: {label(a)} và {label(b)}. Pilot một bên có SAM2 hỗ trợ sửa mask, "
                          "bên kia không – thời gian không so được với nhau"]}
    same_url = (a.get("url") or "").rstrip("/") == (b.get("url") or "").rstrip("/")
    same_ver = a.get("version") == b.get("version")
    if same_url and same_ver:
        level = "same"
    else:
        level = "compatible"
        if not same_url:
            notes.append(f"Hai người dùng hai server CVAT khác nhau ({a.get('url')} và {b.get('url')}) – độ trễ mạng có thể làm lệch giây/object")
        if not same_ver:
            notes.append(f"Hai bản CVAT khác nhau ({a.get('version')} và {b.get('version')}) – click đếm theo tên thao tác nên vẫn so được")
    if sa is None or sb is None:
        notes.append("Chưa xác định được server có SAM2 hay không – tự xác nhận hai bên dùng cùng công cụ")
    return {"level": level, "notes": notes}
