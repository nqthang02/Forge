"""Endpoint 23–25: kết nối CVAT của người đăng nhập (SRS 2.5). Không bao giờ trả token."""
from __future__ import annotations

from fastapi import APIRouter, Response

from app.auth import CurrentUser
from app.db.session import Conn
from app.schemas import CvatConnectIn, CvatStatusOut, StorageOut
from app.services import cvat_conn, library

router = APIRouter(prefix="/me", tags=["me"])


@router.put("/cvat", response_model=CvatStatusOut)
def connect(body: CvatConnectIn, user: CurrentUser, conn: Conn):
    if body.token is not None:
        return cvat_conn.save(conn, user["id"], body.url, body.token.get_secret_value())
    return cvat_conn.save_by_login(conn, user["id"], body.url, body.username, body.password.get_secret_value())


@router.get("/cvat", response_model=CvatStatusOut)
def get_status(user: CurrentUser, conn: Conn):
    return cvat_conn.status(conn, user["id"])


@router.delete("/cvat", status_code=204)
def disconnect(user: CurrentUser, conn: Conn):
    cvat_conn.delete(conn, user["id"])
    return Response(status_code=204)


@router.get("/storage", response_model=StorageOut)
def storage_overview(user: CurrentUser, conn: Conn):
    """Ảnh của tôi: dung lượng đã dùng / hạn mức, các batch kèm ảnh bìa."""
    return library.overview(conn, user["id"])
