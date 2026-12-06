"""Endpoint 2–5: batch."""
from __future__ import annotations

from fastapi import APIRouter

from app.db import repo_batches, repo_images
from app.db.session import Conn
from app.schemas import BatchCreate, BatchDetail, BatchSummary, InvalidImage
from app.services import batches

router = APIRouter(prefix="/batches", tags=["batches"])


@router.post("", status_code=201, response_model=BatchDetail)
def create(body: BatchCreate, conn: Conn):
    batch_id = batches.create_batch(conn, body)
    return repo_batches.get_detail(conn, batch_id)


@router.get("", response_model=list[BatchSummary])
def list_batches(conn: Conn):
    return repo_batches.list_summaries(conn)


@router.get("/{batch_id}", response_model=BatchDetail)
def detail(batch_id: int, conn: Conn):
    return repo_batches.get_detail(conn, batch_id)


@router.get("/{batch_id}/invalid", response_model=list[InvalidImage])
def invalid(batch_id: int, conn: Conn):
    repo_batches.get(conn, batch_id)
    return repo_images.list_invalid(conn, batch_id)
