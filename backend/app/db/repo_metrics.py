"""SQL cho annot_stats, eval_results."""
from __future__ import annotations

import json


def clear(conn, batch_id: int) -> None:
    conn.execute(
        "delete from image_ai_final where image_id in (select id from images where batch_id = %s)",
        (batch_id,),
    )
    conn.execute("delete from annot_stats where batch_id = %s", (batch_id,))
    conn.execute("update images set miou_final = null, objects_final = null where batch_id = %s", (batch_id,))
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
             objects: int, ai_vs_final: dict | None = None, data_quality: dict | None = None) -> None:
    conn.execute(
        """insert into eval_results (batch_id, branch, model_version, miou, per_class, objects, ai_vs_final,
                                     data_quality)
           values (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (batch_id, branch, model_version, miou, json.dumps(per_class), objects, json.dumps(ai_vs_final or {}),
         json.dumps(data_quality or {})),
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


def per_image(conn, batch: dict) -> list[dict]:
    """Số liệu theo từng ảnh của batch (kế hoạch giai đoạn cuối DO-06): nhánh, màu, giây, click, object, mIoU, AI vs cuối."""
    rows = conn.execute(
        """select i.id as image_id, i.file_name, i.half, i.risk, i.in_review_sample, i.miou_final as miou,
                  i.objects_final as objects, s.image_id is not null as touched,
                  coalesce(s.seconds, 0) as seconds, coalesce(s.clicks, 0) as clicks, s.annotators,
                  f.kept, f.edited, f.deleted, f.added
           from images i
           left join (select image_id, sum(seconds) seconds, sum(clicks) clicks,
                             array_agg(distinct annotator) annotators
                      from annot_stats where batch_id = %s and image_id is not null group by image_id) s
                  on s.image_id = i.id
           left join image_ai_final f on f.image_id = i.id
           where i.batch_id = %s and i.valid and i.risk is not null
           order by i.file_name""",
        (batch["id"], batch["id"]),
    ).fetchall()
    out = []
    for r in rows:
        branch = "baseline" if batch["baseline"] and r["half"] == batch["baseline_half"] else "pilot"
        n = r["objects"]
        out.append({
            "image_id": r["image_id"], "file_name": r["file_name"], "half": r["half"], "branch": branch,
            "risk": r["risk"] if branch == "pilot" else None,
            "in_review_sample": bool(r["in_review_sample"]) if branch == "pilot" else None,
            "touched": bool(r["touched"]), "annotators": [a for a in (r["annotators"] or []) if a],
            "seconds": round(float(r["seconds"]), 1), "clicks": int(r["clicks"]), "objects": n,
            "seconds_per_object": round(float(r["seconds"]) / n, 1) if n and r["touched"] else None,
            "clicks_per_object": round(int(r["clicks"]) / n, 1) if n and r["touched"] else None,
            "miou": round(r["miou"], 3) if r["miou"] is not None else None,
            "ai_vs_final": None if r["kept"] is None or branch == "baseline" else
            {"kept": r["kept"], "edited": r["edited"], "deleted": r["deleted"], "added": r["added"]},
        })
    return out
