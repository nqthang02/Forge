"""SQL cho annot_stats, eval_results."""
from __future__ import annotations

import json


def clear(conn, batch_id: int) -> None:
    conn.execute(
        "delete from image_ai_final where image_id in (select id from images where batch_id = %s)",
        (batch_id,),
    )
    conn.execute("delete from annot_stats where batch_id = %s", (batch_id,))
    conn.execute("delete from eval_results where batch_id = %s", (batch_id,))


def save_image_ai_final(conn, rows: list[tuple[int, int, int, int, int]]) -> None:
    """Lưu bảng image_ai_final theo từng ảnh: (image_id, kept, edited, deleted, added)."""
    if not rows:
        return
    with conn.cursor() as cur:
        cur.executemany(
            """insert into image_ai_final (image_id, kept, edited, deleted, added, measured_at)
               values (%s, %s, %s, %s, %s, now())
               on conflict (image_id) do update set
                 kept = excluded.kept,
                 edited = excluded.edited,
                 deleted = excluded.deleted,
                 added = excluded.added,
                 measured_at = now()""",
            rows,
        )


def add_stats(conn, batch_id: int, rows: list[dict]) -> None:
    with conn.cursor() as cur:
        cur.executemany(
            """insert into annot_stats (batch_id, branch, kind, cvat_job_id, image_id, frame, annotator, seconds,
                                        clicks, objects)
               values (%(batch_id)s, %(branch)s, %(kind)s, %(cvat_job_id)s, %(image_id)s, %(frame)s, %(annotator)s,
                       %(seconds)s, %(clicks)s, %(objects)s)""",
            [{**r, "batch_id": batch_id} for r in rows],
        )


def add_eval(conn, batch_id: int, branch: str, model_version: str, miou: float | None, per_class: dict,
             objects: int, ai_vs_final: dict | None = None) -> None:
    conn.execute(
        """insert into eval_results (batch_id, branch, model_version, miou, per_class, objects, ai_vs_final)
           values (%s, %s, %s, %s, %s, %s, %s)""",
        (batch_id, branch, model_version, miou, json.dumps(per_class), objects, json.dumps(ai_vs_final or {})),
    )


def escalated(conn, batch_id: int) -> bool:
    """Cổng D: lần Đo gần nhất báo động Xanh → duyệt toàn bộ ảnh Xanh (yêu cầu Pipeline 08/12, việc 6)."""
    row = conn.execute(
        """select coalesce((ai_vs_final->>'escalated_all_green')::boolean, false) e from eval_results
           where batch_id = %s and branch = 'pilot' order by id desc limit 1""", (batch_id,)).fetchone()
    return bool(row and row["e"])


def evals(conn, batch_id: int) -> dict[str, dict]:
    rows = conn.execute("select * from eval_results where batch_id = %s", (batch_id,)).fetchall()
    return {r["branch"]: r for r in rows}


def stat_sums(conn, batch_id: int) -> list[dict]:
    return conn.execute(
        """select branch, kind, sum(seconds) seconds, sum(clicks) clicks,
                  array_agg(distinct annotator) annotators
           from annot_stats where batch_id = %s group by branch, kind""",
        (batch_id,),
    ).fetchall()


def latest_reference(conn, user_id: int, exclude_batch: int) -> dict | None:
    """Batch thí nghiệm đã đo gần nhất của CÙNG người dùng (mốc Baseline cho batch thường)."""
    return conn.execute(
        """select b.* from batches b
           where b.user_id = %s and b.id <> %s and b.baseline and b.status = 'measured'
             and exists (select 1 from eval_results e where e.batch_id = b.id and e.branch = 'baseline')
           order by b.id desc limit 1""",
        (user_id, exclude_batch),
    ).fetchone()
