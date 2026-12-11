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


# Ảnh thuộc nhánh Pilot: batch thường = mọi ảnh; batch thí nghiệm = ảnh KHÔNG thuộc nửa Baseline (SRS 8.2).
# Mẫu duyệt Cổng D chỉ có nghĩa ở nhánh Pilot (ảnh Baseline vẽ tay, không có mask AI để duyệt).
PILOT_SQL = "(not b.baseline or i.half is null or i.half <> b.baseline_half)"


def _counts(conn, batch_ids: list[int]) -> dict[int, dict]:
    rows = conn.execute(
        f"""select i.batch_id,
                  count(*) filter (where i.valid)                                   as image_count,
                  count(*) filter (where not i.valid)                               as invalid_count,
                  count(*) filter (where i.risk = 'red')                            as red,
                  count(*) filter (where i.risk = 'yellow')                         as yellow,
                  count(*) filter (where i.risk = 'green')                          as green,
                  count(*) filter (where i.risk = 'red' and {PILOT_SQL})            as p_red,
                  count(*) filter (where i.risk = 'yellow' and {PILOT_SQL})         as p_yellow,
                  count(*) filter (where i.risk = 'green' and {PILOT_SQL})          as p_green,
                  count(*) filter (where i.risk is not null and not {PILOT_SQL})    as baseline_images,
                  count(*) filter (where i.risk = 'yellow' and i.in_review_sample and {PILOT_SQL}) as s_yellow,
                  count(*) filter (where i.risk = 'green' and i.in_review_sample and {PILOT_SQL})  as s_green
           from images i join batches b on b.id = i.batch_id
           where i.batch_id = any(%s) group by i.batch_id""",
        (batch_ids,),
    ).fetchall()
    return {r["batch_id"]: r for r in rows}


_ZERO = {"image_count": 0, "invalid_count": 0, "red": 0, "yellow": 0, "green": 0, "s_yellow": 0, "s_green": 0,
         "p_red": 0, "p_yellow": 0, "p_green": 0, "baseline_images": 0}


def get_detail(conn, batch_id: int, user_id: int) -> dict:
    b = get_owned(conn, batch_id, user_id)
    c = _counts(conn, [batch_id]).get(batch_id, _ZERO)
    esc = repo_metrics.escalated(conn, batch_id)
    return {
        "id": b["id"], "name": b["name"], "status": b["status"], "split": b["split"],
        "progress": {"done": b["progress_done"], "total": b["progress_total"]},
        "image_count": c["image_count"], "invalid_count": c["invalid_count"],
        "risk_counts": {"red": c["red"], "yellow": c["yellow"], "green": c["green"]},
        "risk_counts_pilot": {"red": c["p_red"], "yellow": c["p_yellow"], "green": c["p_green"]},
        "baseline_image_count": c["baseline_images"],
        "sample_counts": {"yellow": c["s_yellow"], "green": c["p_green"] if esc else c["s_green"]},
        "model_version": b["model_version"], "qc_model": b["qc_model"], "error": b["error"],
        "baseline": b["baseline"], "baseline_half": b["baseline_half"], "escalated_all_green": esc,
        "cvat_project_url": b.get("cvat_project_url"),
        "cvat_server": b.get("cvat_server"),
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
            "baseline": b["baseline"], "baseline_half": b["baseline_half"],
            "review_count": review_count(conn, b["id"], c),
        })
    return out


def review_count(conn, batch_id: int, c: dict) -> int:
    """Ảnh người phải xem ở nhánh Pilot: mọi ảnh Đỏ + mẫu Vàng + mẫu Xanh (toàn bộ Xanh khi đã báo động Xanh)."""
    green = c["p_green"] if c["p_green"] and repo_metrics.escalated(conn, batch_id) else c["s_green"]
    return int(c["p_red"] or 0) + int(c["s_yellow"] or 0) + int(green or 0)


def gate_counts(conn, batch_id: int) -> dict:
    """Đếm số liệu cho 4 cổng A, B, C, D của một batch."""
    row = conn.execute(
        f"""select count(*) filter (where i.valid)                                as valid,
                  count(*) filter (where not i.valid)                            as invalid,
                  count(*) filter (where i.valid and i.error is not null)        as errors,
                  sum(i.boxes_detected)                                          as boxes_detected,
                  sum(i.boxes_kept)                                              as boxes_kept,
                  sum(i.boxes_suspect)                                           as boxes_suspect,
                  count(*) filter (where i.risk = 'red')                         as red,
                  count(*) filter (where i.risk = 'yellow')                      as yellow,
                  count(*) filter (where i.risk = 'green')                       as green,
                  count(*) filter (where i.risk = 'red' and {PILOT_SQL})         as p_red,
                  count(*) filter (where i.risk = 'yellow' and {PILOT_SQL})      as p_yellow,
                  count(*) filter (where i.risk = 'green' and {PILOT_SQL})       as p_green,
                  count(*) filter (where i.risk = 'yellow' and i.in_review_sample and {PILOT_SQL}) as s_yellow,
                  count(*) filter (where i.risk = 'green' and i.in_review_sample and {PILOT_SQL})  as s_green,
                  max(i.qc_mode)                                                 as qc_mode
           from images i join batches b on b.id = i.batch_id where i.batch_id = %s""",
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
        "p_red": int(row["p_red"] or 0),
        "p_yellow": int(row["p_yellow"] or 0),
        "p_green": int(row["p_green"] or 0),
        "s_yellow": int(row["s_yellow"] or 0),
        "s_green": int(row["s_green"] or 0),
        "qc_mode": row["qc_mode"],
        "by_reason": {r["reason"]: int(r["n"]) for r in reasons},
    }


def set_cvat_server(conn, batch_id: int, info: dict) -> None:
    conn.execute("update batches set cvat_server = %s where id = %s", (json.dumps(info), batch_id))


def set_cvat_project(conn, batch_id: int, project_id: int, url: str) -> None:
    conn.execute("update batches set cvat_project_id = %s, cvat_project_url = %s where id = %s",
                 (project_id, url, batch_id))
