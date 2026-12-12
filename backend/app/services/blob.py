"""Lưu file của batch lên cloud (bucket chuẩn S3: Backblaze B2, Cloudflare R2, MinIO…).

Cách làm "data/ là bộ đệm":
- Mọi code cũ vẫn đọc/ghi file trong data/ như trước. Khóa (key) trên bucket = đường dẫn tương đối theo data/,
  đúng giá trị đã lưu trong DB (`storage.to_db`), vd `import/uploads/u3/<lô>/a.jpg`, `outputs/12/overlay/a.png`.
- Ghi xong một file cần giữ lâu dài (ảnh tải lên, overlay, COCO, export CVAT) → `push(path)` đẩy lên bucket.
- Cần đọc mà máy này không có file → `fetch(db_value)` tải từ bucket về data/ rồi trả đường dẫn local.
  Nhờ vậy máy nào dùng chung DB + bucket cũng thấy ảnh của batch, không phụ thuộc máy đã tạo batch.
- Xem ảnh trên web: `presign(key)` → link ký tạm (S3_URL_TTL giây); bucket luôn riêng tư.

M26_STORAGE=local (mặc định) → không làm gì thêm, chạy y như cũ. M26_STORAGE=s3 → cần S3_* trong .env.
"""
from __future__ import annotations

import logging
import threading
from pathlib import Path, PurePosixPath

from app.config import get_settings

log = logging.getLogger("m26.blob")

_client_lock = threading.Lock()
_client = None


def enabled() -> bool:
    return get_settings().storage == "s3"


def _s3():
    global _client
    with _client_lock:
        if _client is None:
            import boto3
            from botocore.config import Config

            s = get_settings()
            _client = boto3.client(
                "s3",
                endpoint_url=s.s3_endpoint or None,
                region_name=s.s3_region or None,
                aws_access_key_id=s.s3_access_key_id or None,
                aws_secret_access_key=s.s3_secret_access_key.get_secret_value() or None,
                # path-style chạy được với cả B2, R2, MinIO
                config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                              retries={"max_attempts": 3, "mode": "standard"}),
            )
        return _client


def reset_client() -> None:
    """Cho test: đổi cấu hình rồi tạo client mới."""
    global _client
    with _client_lock:
        _client = None


def _valid_key(key: str) -> str:
    """Khóa chỉ là đường dẫn tương đối trong data/ – chặn khóa tuyệt đối hoặc có '..'."""
    p = PurePosixPath(key)
    if not key or p.is_absolute() or ".." in p.parts or ":" in p.parts[0]:
        raise ValueError(f"Khóa không hợp lệ: {key!r}")
    return p.as_posix()


def full_key(key: str) -> str:
    prefix = get_settings().s3_prefix.strip("/")
    k = _valid_key(key)
    return f"{prefix}/{k}" if prefix else k


def key_of(path: str | Path) -> str | None:
    """Khóa của một file trong data/ (None nếu file nằm ngoài data/ – không đưa lên cloud)."""
    from app.services import storage

    value = storage.to_db(path)
    return None if Path(value).is_absolute() else value


_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".json": "application/json",
          ".txt": "text/plain; charset=utf-8"}


def push(path: str | Path) -> str | None:
    """Đẩy file local lên bucket (M26_STORAGE=s3). Trả khóa đã đẩy, hoặc None khi tắt / file ngoài data/."""
    if not enabled():
        return None
    key = key_of(path)
    if key is None:
        log.warning("Bỏ qua đẩy file ngoài data/: %s", Path(path).name)
        return None
    ctype = _TYPES.get(Path(path).suffix.lower(), "application/octet-stream")
    _s3().upload_file(str(path), get_settings().s3_bucket, full_key(key), ExtraArgs={"ContentType": ctype})
    return key


def download(key: str, dest: Path) -> bool:
    """Tải khóa về dest. Không có trên bucket → False."""
    from botocore.exceptions import ClientError

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    try:
        _s3().download_file(get_settings().s3_bucket, full_key(key), str(tmp))
    except ClientError as e:
        tmp.unlink(missing_ok=True)
        if e.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
            return False
        raise
    tmp.replace(dest)
    return True


def presign(key: str, *, filename: str | None = None) -> str:
    params = {"Bucket": get_settings().s3_bucket, "Key": full_key(key)}
    if filename:
        params["ResponseContentDisposition"] = f'inline; filename="{filename}"'
    return _s3().generate_presigned_url("get_object", Params=params, ExpiresIn=get_settings().s3_url_ttl)


def exists(key: str) -> bool:
    from botocore.exceptions import ClientError

    try:
        _s3().head_object(Bucket=get_settings().s3_bucket, Key=full_key(key))
        return True
    except ClientError as e:
        if e.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
            return False
        raise


def delete_prefix(prefix: str) -> int:
    """Xóa mọi object dưới một tiền tố (vd `outputs/12/`). Trả số object đã xóa."""
    if not enabled():
        return 0
    s = get_settings()
    full = full_key(prefix.rstrip("/")) + "/"
    n = 0
    for page in _s3().get_paginator("list_objects_v2").paginate(Bucket=s.s3_bucket, Prefix=full):
        objs = [{"Key": o["Key"]} for o in page.get("Contents", [])]
        if objs:
            _s3().delete_objects(Bucket=s.s3_bucket, Delete={"Objects": objs, "Quiet": True})
            n += len(objs)
    return n


def delete_keys(keys: list[str]) -> None:
    if not enabled() or not keys:
        return
    s = get_settings()
    for i in range(0, len(keys), 1000):
        chunk = [{"Key": full_key(k)} for k in keys[i:i + 1000]]
        _s3().delete_objects(Bucket=s.s3_bucket, Delete={"Objects": chunk, "Quiet": True})
