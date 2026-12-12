"""Tải ảnh lên để tạo batch (SRS 2.5 FR-B21, endpoint 26; SEC-08, SEC-09)."""
from __future__ import annotations

import io
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

from app.config import get_settings
from app.errors import Invalid, TooLarge
from app.services import storage

MAX_FILE = 15 * 1024 * 1024
MAX_FILES = 200
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def safe_name(raw: str) -> str:
    """Chỉ giữ tên file (bỏ thư mục), ký tự an toàn; đuôi phải .jpg/.jpeg/.png."""
    base = Path((raw or "").replace("\\", "/")).name
    stem, ext = Path(base).stem, Path(base).suffix.lower()
    if ext not in (".jpg", ".jpeg", ".png"):
        raise Invalid(f"File {base or '(không tên)'} không phải ảnh .jpg/.png")
    stem = _SAFE.sub("_", stem).strip("._") or "anh"
    return f"{stem[:100]}{ext}"


def save_uploads(user_id: int, files: list[tuple[str, bytes]]) -> Path:
    """Lưu vào <M26_IMPORT_ROOT>/uploads/u<id>/<thời điểm>-<ngẫu nhiên>/ và trả thư mục (nằm trong gốc)."""
    if not files:
        raise Invalid("Chưa chọn ảnh nào")
    if len(files) > MAX_FILES:
        raise Invalid(f"Tối đa {MAX_FILES} ảnh mỗi lần")
    names: list[str] = []
    for raw_name, data in files:
        if len(data) > MAX_FILE:
            raise TooLarge(f"Ảnh {Path(raw_name).name} quá 15 MB")
        name = safe_name(raw_name)
        if name in names:
            raise Invalid(f"Trùng tên ảnh {name}")
        try:
            with Image.open(io.BytesIO(data)) as im:
                im.verify()
        except Exception:
            raise Invalid(f"File {name} không đọc được như ảnh") from None
        names.append(name)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    d = get_settings().import_dir / "uploads" / f"u{user_id}" / f"{stamp}-{secrets.token_hex(3)}"
    d.mkdir(parents=True)
    for name, (_, data) in zip(names, files):
        (d / name).write_bytes(data)
        storage.keep(d / name)  # M26_STORAGE=s3 → đẩy lên cloud, máy khác dùng chung DB vẫn thấy ảnh
    return d
