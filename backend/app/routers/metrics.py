"""Endpoint 16: bảng so sánh của một batch; 29: số liệu theo ảnh (+ CSV). Chỉ chủ batch."""
from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Query
from fastapi.responses import Response

from app.auth import CurrentUser
from app.db import repo_batches, repo_metrics
from app.db.session import Conn
from app.schemas import Compare, MetricsHistoryPoint, PerImageRow
from app.services import measure, states

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/compare", response_model=Compare)
def compare(batch_id: int, user: CurrentUser, conn: Conn):
    return measure.compare(conn, repo_batches.get_owned(conn, batch_id, user["id"]))


@router.get("/history", response_model=list[MetricsHistoryPoint])
def history(user: CurrentUser, conn: Conn, limit: int = Query(20, ge=1, le=100)):
    """Endpoint 30: số đo của các batch đã đo của người dùng, cũ → mới (đọc số đã lưu lúc Đo, không tính lại)."""
    rows = conn.execute(
        "select * from batches where user_id = %s and status = 'measured' order by id desc limit %s", (user["id"], limit)
    ).fetchall()
    counts = repo_batches._counts(conn, [r["id"] for r in rows]) if rows else {}
    out = []
    for b in reversed(rows):
        c = measure.compare(conn, b)
        p = c["branches"]["pilot"] or {}
        k = counts.get(b["id"], repo_batches._ZERO)
        pilot_imgs = int(k["p_red"] or 0) + int(k["p_yellow"] or 0) + int(k["p_green"] or 0)
        out.append({
            "batch_id": b["id"], "name": b["name"], "measured_at": c["measured_at"], "baseline": bool(b["baseline"]),
            "time_saved_pct": c["time_saved_pct"], "miou_pilot": p.get("miou"),
            "clicks_per_object_pilot": p.get("clicks_per_object"), "seconds_per_object_pilot": p.get("seconds_per_object"),
            "review_share": round(repo_batches.review_count(conn, b["id"], k) / pilot_imgs, 3) if pilot_imgs else None,
        })
    return out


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
