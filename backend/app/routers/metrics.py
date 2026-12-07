"""Endpoint 16: bảng so sánh của một batch (chỉ chủ batch)."""
from __future__ import annotations

from fastapi import APIRouter

from app.auth import CurrentUser
from app.db import repo_batches
from app.db.session import Conn
from app.schemas import Compare
from app.services import measure

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/compare", response_model=Compare)
def compare(batch_id: int, user: CurrentUser, conn: Conn):
    return measure.compare(conn, repo_batches.get_owned(conn, batch_id, user["id"]))
