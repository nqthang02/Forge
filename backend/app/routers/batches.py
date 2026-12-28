"""Endpoint 2–7, 15, 26: batch (tạo, tải ảnh lên, danh sách, chi tiết, chạy AI, ảnh, đo)."""
from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, File, Form, Query, Response, UploadFile

from app.auth import CurrentUser
from app.db import repo_batches, repo_images, repo_metrics
from app.db.session import Conn
from app.errors import Invalid, TooLarge
from app.schemas import (
    BatchCreate, BatchDetail, BatchSummary, GatesOut, ImagePage, InvalidImage, PreflightOut, StatusOut,
)
from app.services import batches, cvat_flow, gates, library, measure, measure_quality, runner, states, uploads

router = APIRouter(prefix="/batches", tags=["batches"])


@router.post("", status_code=201, response_model=BatchDetail)
def create(body: BatchCreate, user: CurrentUser, conn: Conn):
    batch_id = batches.create_batch(conn, body, user["id"])
    return repo_batches.get_detail(conn, batch_id, user["id"])


@router.post("/upload", status_code=201, response_model=BatchDetail)
def create_from_upload(
    user: CurrentUser,
    conn: Conn,
    name: Annotated[str, Form(min_length=1, max_length=100)],
    files: Annotated[list[UploadFile], File()],
    baseline: Annotated[bool, Form()] = False,
    baseline_half: Annotated[Literal["H1", "H2"], Form()] = "H1",
):
    """Endpoint 26 (P1): tải ảnh lên rồi tạo batch như endpoint 2."""
    if len(files) > uploads.MAX_FILES:
        raise Invalid(f"Tối đa {uploads.MAX_FILES} ảnh mỗi lần")
    data = []
    for f in files:
        raw = f.file.read(uploads.MAX_FILE + 1)
        if len(raw) > uploads.MAX_FILE:
            raise TooLarge(f"Ảnh {f.filename} quá 15 MB")
        data.append((f.filename or "", raw))
    library.check_quota(conn, user["id"], sum(len(raw) for _, raw in data))
    folder = uploads.save_uploads(user["id"], data)
    body = BatchCreate(name=name, image_dir=str(folder), baseline=baseline, baseline_half=baseline_half)
    batch_id = batches.create_batch(conn, body, user["id"])
    return repo_batches.get_detail(conn, batch_id, user["id"])


@router.get("", response_model=list[BatchSummary])
def list_batches(user: CurrentUser, conn: Conn):
    return repo_batches.list_summaries(conn, user["id"])


@router.get("/{batch_id}", response_model=BatchDetail)
def detail(batch_id: int, user: CurrentUser, conn: Conn):
    cvat_flow.refresh_jobs(conn, repo_batches.get_owned(conn, batch_id, user["id"]), user["id"])
    return repo_batches.get_detail(conn, batch_id, user["id"])


@router.delete("/{batch_id}", status_code=204)
def delete(batch_id: int, user: CurrentUser, conn: Conn):
    """Xóa batch của mình: DB + file trong data/ + trên cloud (ảnh tải lên, overlay, COCO, export CVAT)."""
    library.delete_batch(conn, repo_batches.get_owned(conn, batch_id, user["id"], for_update=True))
    return Response(status_code=204)


@router.get("/{batch_id}/invalid", response_model=list[InvalidImage])
def invalid(batch_id: int, user: CurrentUser, conn: Conn):
    repo_batches.get_owned(conn, batch_id, user["id"])
    return repo_images.list_invalid(conn, batch_id)


@router.post("/{batch_id}/run", status_code=202, response_model=StatusOut)
def run(batch_id: int, background: BackgroundTasks, user: CurrentUser, conn: Conn):
    batch = repo_batches.get_owned(conn, batch_id, user["id"], for_update=True)
    states.require(batch, "run")
    states.set_status(conn, batch_id, "ai_running")
    # ghi máy đang chạy: máy khác khởi động lại không đánh failed oan batch này (runner.recover_interrupted)
    conn.execute("update batches set runner_host = %s where id = %s", (runner.HOST, batch_id))
    conn.commit()  # chốt ai_running trước khi chạy nền (bấm 2 lần → lần 2 nhận 409)
    background.add_task(runner.run_batch, batch_id)
    return {"batch_id": batch_id, "status": "ai_running"}


@router.get("/{batch_id}/gates", response_model=GatesOut)
def batch_gates(batch_id: int, user: CurrentUser, conn: Conn):
    batch = repo_batches.get_owned(conn, batch_id, user["id"])
    cvat_flow.refresh_jobs(conn, batch, user["id"])
    return gates.build(conn, batch)


@router.get("/{batch_id}/images", response_model=ImagePage)
def images(
    batch_id: int,
    user: CurrentUser,
    conn: Conn,
    risk: Literal["red", "yellow", "green"] | None = None,
    sample: bool | None = None,
    changed: bool | None = None,
    branch: Literal["pilot", "baseline"] | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(24, ge=1, le=100),
):
    states.require(repo_batches.get_owned(conn, batch_id, user["id"]), "images")
    total, items = repo_images.page(
        conn, batch_id, risk, sample, page, size, repo_metrics.escalated(conn, batch_id), changed=changed,
        branch=branch,
    )
    return {"total": total, "page": page, "size": size, "items": items}


@router.get("/{batch_id}/measure/preflight", response_model=PreflightOut)
def measure_preflight(batch_id: int, user: CurrentUser, conn: Conn):
    """Kiểm tra trước khi Đo: lỗi chặn Đo (409), cảnh báo vẫn đo và được ghi vào báo cáo."""
    batch = repo_batches.get_owned(conn, batch_id, user["id"])
    states.require(batch, "preflight")
    return measure_quality.preflight(conn, batch)


@router.post("/{batch_id}/measure", response_model=StatusOut)
def measure_batch(batch_id: int, user: CurrentUser, conn: Conn):
    batch = repo_batches.get_owned(conn, batch_id, user["id"], for_update=True)
    measure.run(conn, batch)
    return {"batch_id": batch_id, "status": "measured"}
