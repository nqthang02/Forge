"""Endpoint 11–12 (đẩy lên CVAT của chủ batch, nhập task tay). 13–14 ở GĐ5."""
from __future__ import annotations

from fastapi import APIRouter

from app.auth import CurrentUser
from app.db import repo_batches
from app.db.session import Conn
from app.schemas import ManualTask, StatusOut
from app.services import cvat_flow

router = APIRouter(prefix="/batches/{batch_id}/cvat", tags=["cvat"])


@router.post("/push", response_model=StatusOut)
def push(batch_id: int, user: CurrentUser, conn: Conn):
    batch = repo_batches.get_owned(conn, batch_id, user["id"], for_update=True)
    cvat_flow.push(conn, batch, user["id"])
    return {"batch_id": batch_id, "status": repo_batches.get_any(conn, batch_id)["status"]}


@router.put("/tasks", response_model=StatusOut)
def manual_tasks(batch_id: int, items: list[ManualTask], user: CurrentUser, conn: Conn):
    batch = repo_batches.get_owned(conn, batch_id, user["id"], for_update=True)
    cvat_flow.attach_manual(conn, batch, user["id"], items)
    return {"batch_id": batch_id, "status": repo_batches.get_any(conn, batch_id)["status"]}
