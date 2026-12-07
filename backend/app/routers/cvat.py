"""Endpoint 11–14: đẩy lên CVAT của chủ batch, nhập task tay, lấy kết quả, upload tay."""
from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile

from app.auth import CurrentUser
from app.db import repo_batches
from app.db.session import Conn
from app.errors import TooLarge
from app.schemas import ManualTask, StatusOut, UploadOut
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


@router.post("/pull", response_model=StatusOut)
def pull(batch_id: int, user: CurrentUser, conn: Conn):
    batch = repo_batches.get_owned(conn, batch_id, user["id"], for_update=True)
    cvat_flow.pull(conn, batch, user["id"])
    return {"batch_id": batch_id, "status": repo_batches.get_any(conn, batch_id)["status"]}


def _read_limited(f: UploadFile) -> bytes:
    data = f.file.read(cvat_flow.MAX_UPLOAD + 1)
    if len(data) > cvat_flow.MAX_UPLOAD:
        raise TooLarge("File quá 50 MB")
    return data


@router.post("/upload", response_model=UploadOut)
def upload(
    batch_id: int,
    user: CurrentUser,
    conn: Conn,
    kind: Annotated[Literal["pilot_red", "pilot_yellow", "pilot_green", "baseline"], Form()],
    annotations: Annotated[UploadFile, File()],
    events: Annotated[UploadFile, File()],
):
    batch = repo_batches.get_owned(conn, batch_id, user["id"], for_update=True)
    done = cvat_flow.store_upload(conn, batch, kind, _read_limited(annotations), _read_limited(events))
    return {"batch_id": batch_id, "status": repo_batches.get_any(conn, batch_id)["status"], "uploaded_kinds": done}
