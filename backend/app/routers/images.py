"""Endpoint 8–9: chi tiết ảnh, overlay PNG."""
from __future__ import annotations

from pathlib import Path

from typing import Literal

from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.db import repo_batches, repo_images
from app.auth import CurrentUser
from app.db.session import Conn
from app.errors import NotFound
from app.schemas import CvatUrl, ImageDetail
from app.services import cvat_flow, states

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


@router.get("/{image_id}/overlay", response_class=FileResponse)
def overlay(image_id: int, user: CurrentUser, conn: Conn):
    img = _image_ready(conn, image_id, user["id"])
    p = Path(img["overlay_path"] or "")
    if not img["overlay_path"] or not p.is_file():
        raise NotFound(f"Chưa có overlay cho ảnh {image_id}")
    return FileResponse(p, media_type="image/png")


@router.get("/{image_id}/cvat-url", response_model=CvatUrl)
def cvat_url(image_id: int, user: CurrentUser, conn: Conn, branch: Literal["pilot", "baseline"] = "pilot"):
    img = repo_images.get_owned(conn, image_id, user["id"])
    batch = repo_batches.get_owned(conn, img["batch_id"], user["id"])
    return {"url": cvat_flow.frame_url(conn, img, batch, branch)}
