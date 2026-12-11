"""Endpoint 16: bảng so sánh của một batch; 29: số liệu theo ảnh (+ CSV). Chỉ chủ batch."""
from __future__ import annotations

import csv
import io

from fastapi import APIRouter
from fastapi.responses import Response

from app.auth import CurrentUser
from app.db import repo_batches, repo_metrics
from app.db.session import Conn
from app.schemas import Compare, PerImageRow
from app.services import measure, states

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/compare", response_model=Compare)
def compare(batch_id: int, user: CurrentUser, conn: Conn):
    return measure.compare(conn, repo_batches.get_owned(conn, batch_id, user["id"]))


@router.get("/per_image", response_model=list[PerImageRow])
def per_image(batch_id: int, user: CurrentUser, conn: Conn):
    batch = repo_batches.get_owned(conn, batch_id, user["id"])
    states.require(batch, "compare")
    return repo_metrics.per_image(conn, batch)


CSV_COLS = ("file_name", "half", "branch", "risk", "in_review_sample", "touched", "annotators", "objects", "seconds",
            "clicks", "seconds_per_object", "clicks_per_object", "miou", "kept", "edited", "deleted", "added")


@router.get("/per_image.csv")
def per_image_csv(batch_id: int, user: CurrentUser, conn: Conn):
    """CSV cho phụ lục báo cáo (UTF-8 có BOM để Excel đọc đúng tiếng Việt)."""
    batch = repo_batches.get_owned(conn, batch_id, user["id"])
    states.require(batch, "compare")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(CSV_COLS)
    for r in repo_metrics.per_image(conn, batch):
        avf = r["ai_vs_final"] or {}
        row = {**r, "annotators": " ".join(r["annotators"]), **{k: avf.get(k) for k in ("kept", "edited", "deleted", "added")}}
        w.writerow(["" if row.get(c) is None else row.get(c) for c in CSV_COLS])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="batch_{batch_id}_per_image.csv"'})
