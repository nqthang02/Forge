"""SQL cho bảng batches (+ đếm từ images, cvat_tasks để dựng BatchDetail)."""
from __future__ import annotations

import json

from app.db import repo_cvat, repo_metrics
from app.errors import NotFound


def insert(conn, *, user_id: int, name: str, split: str | None, image_dir: str, status: str, model_version: str,
           qc_model: str | None, thresholds: dict, progress_total: int, baseline: bool = False,
           baseline_half: str | None = None) -> int:
    row = conn.execute(
        """insert into batches (user_id, name, split, image_dir, status, model_version, qc_model, thresholds,
                                progress_total, baseline, baseline_half)
           values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id""",
        (user_id, name, split, image_dir, status, model_version, qc_model, json.dumps(thresholds), progress_total,
         baseline, baseline_half),
    ).fetchone()
    return row["id"]


def get_any(conn, batch_id: int) -> dict:
    """KHÔNG kiểm chủ – chỉ dùng cho việc nội bộ (chạy nền). Endpoint phải dùng get_owned."""
    row = conn.execute("select * from batches where id = %s", (batch_id,)).fetchone()
    if row is None:
        raise NotFound(f"Không có batch {batch_id}")
    return row


def get_owned(conn, batch_id: int, user_id: int, *, for_update: bool = False) -> dict:
    """Batch của đúng người dùng; của người khác hoặc không có → 404 (SRS SEC-05)."""
    sql = "select * from batches where id = %s and user_id = %s" + (" for update" if for_update else "")
    row = conn.execute(sql, (batch_id, user_id)).fetchone()
    if row is None:
        raise NotFound(f"Không có batch {batch_id}")
    return row


def _counts(conn, batch_ids: list[int]) -> dict[int, dict]:
    rows = conn.execute(
        """select batch_id,
                  count(*) filter (where valid)                                   as image_count,
                  count(*) filter (where not valid)                               as invalid_count,
                  count(*) filter (where risk = 'red')                            as red,
                  count(*) filter (where risk = 'yellow')                         as yellow,
                  count(*) filter (where risk = 'green')                          as green,
                  count(*) filter (where risk = 'yellow' and in_review_sample)    as s_yellow,
                  count(*) filter (where risk = 'green' and in_review_sample)     as s_green
           from images where batch_id = any(%s) group by batch_id""",
        (batch_ids,),
    ).fetchall()
    return {r["batch_id"]: r for r in rows}


_ZERO = {"image_count": 0, "invalid_count": 0, "red": 0, "yellow": 0, "green": 0, "s_yellow": 0, "s_green": 0}


def get_detail(conn, batch_id: int, user_id: int) -> dict:
    b = get_owned(conn, batch_id, user_id)
    c = _counts(conn, [batch_id]).get(batch_id, _ZERO)
    esc = repo_metrics.escalated(conn, batch_id)
    return {
        "id": b["id"], "name": b["name"], "status": b["status"], "split": b["split"],
        "progress": {"done": b["progress_done"], "total": b["progress_total"]},
        "image_count": c["image_count"], "invalid_count": c["invalid_count"],
        "risk_counts": {"red": c["red"], "yellow": c["yellow"], "green": c["green"]},
        "sample_counts": {"yellow": c["s_yellow"], "green": c["green"] if esc else c["s_green"]},
        "model_version": b["model_version"], "qc_model": b["qc_model"], "error": b["error"],
        "baseline": b["baseline"], "baseline_half": b["baseline_half"], "escalated_all_green": esc,
        "cvat_project_url": b.get("cvat_project_url"),
        "cvat_tasks": [repo_cvat.to_out(t) for t in repo_cvat.list_for_batch(conn, batch_id)],
        "created_at": b["created_at"],
    }


def list_summaries(conn, user_id: int) -> list[dict]:
    rows = conn.execute("select * from batches where user_id = %s order by id desc", (user_id,)).fetchall()
    counts = _counts(conn, [r["id"] for r in rows])
    out = []
    for b in rows:
        c = counts.get(b["id"], _ZERO)
        out.append({
            "id": b["id"], "name": b["name"], "status": b["status"], "split": b["split"],
            "image_count": c["image_count"],
            "risk_counts": {"red": c["red"], "yellow": c["yellow"], "green": c["green"]},
            "created_at": b["created_at"],
        })
    return out


def gate_counts(conn, batch_id: int) -> dict:
    """Đếm số liệu cho 4 cổng A, B, C, D của một batch."""
    row = conn.execute(
        """select count(*) filter (where valid)                                as valid,
                  count(*) filter (where not valid)                            as invalid,
                  count(*) filter (where valid and error is not null)          as errors,
                  sum(boxes_detected)                                          as boxes_detected,
                  sum(boxes_kept)                                              as boxes_kept,
                  sum(boxes_suspect)                                           as boxes_suspect,
                  count(*) filter (where risk = 'red')                         as red,
                  count(*) filter (where risk = 'yellow')                      as yellow,
                  count(*) filter (where risk = 'green')                       as green,
                  count(*) filter (where risk = 'yellow' and in_review_sample) as s_yellow,
                  count(*) filter (where risk = 'green' and in_review_sample)  as s_green,
                  max(qc_mode)                                                 as qc_mode
           from images where batch_id = %s""",
        (batch_id,),
    ).fetchone()
    reasons = conn.execute(
        """select coalesce(invalid_reason, 'unknown') as reason, count(*) as n
           from images where batch_id = %s and not valid
           group by invalid_reason order by invalid_reason""",
        (batch_id,),
    ).fetchall()
    return {
        "valid": int(row["valid"] or 0),
        "invalid": int(row["invalid"] or 0),
        "errors": int(row["errors"] or 0),
        "boxes_detected": int(row["boxes_detected"]) if row["boxes_detected"] is not None else None,
        "boxes_kept": int(row["boxes_kept"]) if row["boxes_kept"] is not None else None,
        "boxes_suspect": int(row["boxes_suspect"]) if row["boxes_suspect"] is not None else None,
        "red": int(row["red"] or 0),
        "yellow": int(row["yellow"] or 0),
        "green": int(row["green"] or 0),
        "s_yellow": int(row["s_yellow"] or 0),
        "s_green": int(row["s_green"] or 0),
        "qc_mode": row["qc_mode"],
        "by_reason": {r["reason"]: int(r["n"]) for r in reasons},
    }


def set_cvat_project(conn, batch_id: int, project_id: int, url: str) -> None:
    conn.execute("update batches set cvat_project_id = %s, cvat_project_url = %s where id = %s",
                 (project_id, url, batch_id))
