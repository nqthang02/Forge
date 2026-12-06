"""Endpoint 2–7: batch."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Query

from app.db import repo_batches, repo_images
from app.auth import CurrentUser
from app.db.session import Conn
from app.schemas import BatchCreate, BatchDetail, BatchSummary, ImagePage, InvalidImage, StatusOut
from app.services import batches, cvat_flow, measure, runner, states

router = APIRouter(prefix="/batches", tags=["batches"])


@router.post("", status_code=201, response_model=BatchDetail)
def create(body: BatchCreate, user: CurrentUser, conn: Conn):
    batch_id = batches.create_batch(conn, body, user["id"])
    return repo_batches.get_detail(conn, batch_id, user["id"])


@router.get("", response_model=list[BatchSummary])
def list_batches(user: CurrentUser, conn: Conn):
    return repo_batches.list_summaries(conn, user["id"])


@router.get("/{batch_id}", response_model=BatchDetail)
def detail(batch_id: int, user: CurrentUser, conn: Conn):
    cvat_flow.refresh_jobs(conn, repo_batches.get_owned(conn, batch_id, user["id"]), user["id"])
    return repo_batches.get_detail(conn, batch_id, user["id"])


@router.get("/{batch_id}/invalid", response_model=list[InvalidImage])
def invalid(batch_id: int, user: CurrentUser, conn: Conn):
    repo_batches.get_owned(conn, batch_id, user["id"])
    return repo_images.list_invalid(conn, batch_id)


@router.post("/{batch_id}/run", status_code=202, response_model=StatusOut)
def run(batch_id: int, background: BackgroundTasks, user: CurrentUser, conn: Conn):
    batch = repo_batches.get_owned(conn, batch_id, user["id"], for_update=True)
    states.require(batch, "run")
    states.set_status(conn, batch_id, "ai_running")
    conn.commit()  # chốt ai_running trước khi chạy nền (bấm 2 lần → lần 2 nhận 409)
    background.add_task(runner.run_batch, batch_id)
    return {"batch_id": batch_id, "status": "ai_running"}


@router.get("/{batch_id}/images", response_model=ImagePage)
def images(
    batch_id: int,
    user: CurrentUser,
    conn: Conn,
    risk: Literal["red", "yellow", "green"] | None = None,
    sample: bool | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(24, ge=1, le=100),
):
    states.require(repo_batches.get_owned(conn, batch_id, user["id"]), "images")
    total, items = repo_images.page(conn, batch_id, risk, sample, page, size)
    return {"total": total, "page": page, "size": size, "items": items}


@router.post("/{batch_id}/measure", response_model=StatusOut)
def measure_batch(batch_id: int, user: CurrentUser, conn: Conn):
    batch = repo_batches.get_owned(conn, batch_id, user["id"], for_update=True)
    measure.run(conn, batch)
    return {"batch_id": batch_id, "status": "measured"}
