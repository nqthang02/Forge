"""Endpoint 8–9: chi tiết ảnh, overlay PNG."""
from __future__ import annotations

from typing import Literal

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, RedirectResponse

from app.db import repo_batches, repo_images
from app.auth import CurrentUser
from app.db.session import Conn
from app.errors import NotFound
from app.schemas import CvatUrl, ImageDetail
from app.services import blob, cvat_flow, states, storage

router = APIRouter(prefix="/images", tags=["images"])


def _image_ready(conn, image_id: int, user_id: int) -> dict:
    img = repo_images.get_owned(conn, image_id, user_id)
    states.require(repo_batches.get_owned(conn, img["batch_id"], user_id), "images")
    if not img["valid"] or img["risk"] is None:
        raise NotFound(f"Ảnh {image_id} chưa có kết quả AI")
    return img


@router.get("/{image_id}", response_model=ImageDetail)
def detail(image_id: int, user: CurrentUser, conn: Conn):
    _image_ready(conn, image_id, user["id"])
    return repo_images.detail(conn, image_id, user["id"])


_MEDIA = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def _serve(value: str | None, missing: str):
    """File có trên máy này → trả thẳng. Không có mà đang lưu cloud → 302 tới link ký tạm (bucket riêng tư,
    trình duyệt tải thẳng từ cloud, không đi qua Backend). Quyền xem đã kiểm trước khi gọi."""
    p = storage.from_db(value)
    if p is None:
        raise NotFound(missing)
    if p.is_file():
        return FileResponse(p, media_type=_MEDIA.get(p.suffix.lower(), "application/octet-stream"),
                            headers={"Cache-Control": "private, max-age=300"})
    key = blob.key_of(p) if blob.enabled() else None
    if key is None:
        raise NotFound(missing)
    ttl = storage.get_settings().s3_url_ttl
    return RedirectResponse(blob.presign(key, filename=Path(key).name), status_code=302,
                            headers={"Cache-Control": f"private, max-age={max(ttl - 60, 0)}"})


@router.get("/{image_id}/overlay", response_class=FileResponse)
def overlay(image_id: int, user: CurrentUser, conn: Conn):
    img = _image_ready(conn, image_id, user["id"])
    return _serve(img["overlay_path"], f"Chưa có overlay cho ảnh {image_id}")


@router.get("/{image_id}/original", response_class=FileResponse)
def original(image_id: int, user: CurrentUser, conn: Conn):
    """Ảnh gốc người dùng đã đưa vào batch (xem được cả khi chưa chạy AI)."""
    img = repo_images.get_owned(conn, image_id, user["id"])
    return _serve(img["path"], f"Không có file ảnh {image_id} trên máy này và trên cloud")


@router.get("/{image_id}/cvat-url", response_model=CvatUrl)
def cvat_url(image_id: int, user: CurrentUser, conn: Conn, branch: Literal["pilot", "baseline"] = "pilot"):
    img = repo_images.get_owned(conn, image_id, user["id"])
    batch = repo_batches.get_owned(conn, img["batch_id"], user["id"])
    return {"url": cvat_flow.frame_url(conn, img, batch, branch)}
