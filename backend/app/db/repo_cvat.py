"""SQL cho bảng cvat_tasks."""
from __future__ import annotations

import json

KIND_ORDER = ("pilot_red", "pilot_yellow", "pilot_green", "baseline")


def list_for_batch(conn, batch_id: int) -> list[dict]:
    rows = conn.execute("select * from cvat_tasks where batch_id = %s", (batch_id,)).fetchall()
    return sorted(rows, key=lambda r: KIND_ORDER.index(r["kind"]))


def get(conn, batch_id: int, kind: str) -> dict | None:
    return conn.execute(
        "select * from cvat_tasks where batch_id = %s and kind = %s", (batch_id, kind)
    ).fetchone()


def upsert(conn, batch_id: int, kind: str, cvat_task_id: int, jobs: list[dict], url: str) -> None:
    conn.execute(
        """insert into cvat_tasks (batch_id, kind, cvat_task_id, jobs, url, jobs_checked_at)
           values (%s, %s, %s, %s, %s, now())
           on conflict (batch_id, kind) do update
             set cvat_task_id = excluded.cvat_task_id, jobs = excluded.jobs, url = excluded.url,
                 jobs_checked_at = now()""",
        (batch_id, kind, cvat_task_id, json.dumps(jobs), url),
    )


def to_out(row: dict) -> dict:
    """Dòng DB → CvatTaskOut (API giữ job_ids + stage/state của job đầu, SRS 6.4 ghi chú 2.4)."""
    jobs = row["jobs"] or []
    first = jobs[0] if jobs else {}
    return {
        "kind": row["kind"], "cvat_task_id": row["cvat_task_id"], "job_ids": [j["id"] for j in jobs],
        "url": row["url"], "stage": first.get("stage"), "state": first.get("state"),
    }


def set_export(conn, batch_id: int, kind: str, export_path: str, events_path: str) -> None:
    conn.execute(
        "update cvat_tasks set export_path = %s, events_path = %s where batch_id = %s and kind = %s",
        (export_path, events_path, batch_id, kind),
    )


def mark_imported(conn, batch_id: int, kind: str) -> None:
    conn.execute("update cvat_tasks set annotations_imported = true where batch_id = %s and kind = %s", (batch_id, kind))
