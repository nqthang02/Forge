"""SQL cho bảng images và predictions."""
from __future__ import annotations

import json
from pathlib import Path

from m26pipeline.types import ImageQC, to_dict

from app.errors import NotFound


def insert_many(conn, batch_id: int, rows: list[dict]) -> None:
    """rows: {file_name, path, valid, invalid_reason, half, bytes}."""
    with conn.cursor() as cur:
        cur.executemany(
            """insert into images (batch_id, file_name, path, valid, invalid_reason, half, bytes)
               values (%s, %s, %s, %s, %s, %s, %s)""",
            [(batch_id, r["file_name"], r["path"], r["valid"], r.get("invalid_reason"), r.get("half"), r.get("bytes"))
             for r in rows],
        )


def list_invalid(conn, batch_id: int) -> list[dict]:
    return conn.execute(
        "select file_name, invalid_reason as reason from images where batch_id = %s and not valid order by file_name",
        (batch_id,),
    ).fetchall()


def get_owned(conn, image_id: int, user_id: int) -> dict:
    """Ảnh thuộc batch của đúng người dùng; khác → 404 (SRS SEC-05)."""
    row = conn.execute(
        "select i.* from images i join batches b on b.id = i.batch_id where i.id = %s and b.user_id = %s",
        (image_id, user_id),
    ).fetchone()
    if row is None:
        raise NotFound(f"Không có ảnh {image_id}")
    return row


def pending(conn, batch_id: int) -> list[dict]:
    """Ảnh hợp lệ chưa có kết quả AI, sắp theo tên."""
    return conn.execute(
        "select * from images where batch_id = %s and valid and risk is null order by file_name",
        (batch_id,),
    ).fetchall()


def count_done(conn, batch_id: int) -> int:
    return conn.execute(
        "select count(*) n from images where batch_id = %s and valid and (risk is not null or error is not null)",
        (batch_id,),
    ).fetchone()["n"]


def save_result(conn, image_id: int, qc: ImageQC, size: tuple[int, int], overlay: str | Path,
                gate_b: dict[str, int] | None = None) -> None:
    """Ghi kết quả AI của 1 ảnh. Gọi trong 1 transaction: xóa predictions cũ rồi ghi lại (chạy lại không nhân đôi)."""
    conn.execute("delete from predictions where image_id = %s", (image_id,))
    with conn.cursor() as cur:
        cur.executemany(
            """insert into predictions (image_id, label, bbox, mask_rle, score, flag, source, sam_score,
                                        box_mask_iou, p_wrong)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            [(image_id, o.label, json.dumps(o.bbox), json.dumps(to_dict(o.mask)), o.score, o.flag, o.source,
              o.sam_score, o.box_mask_iou, o.p_wrong) for o in qc.objects],
        )
    gb = gate_b or {
        "detected": len(qc.objects),
        "kept": len(qc.objects),
        "suspect": sum(1 for o in qc.objects if o.flag == "suspect"),
    }
    conn.execute(
        """update images set risk = %s, qc_score = %s, qc_mode = %s, reasons = %s, night = %s,
                  in_review_sample = %s, overlay_path = %s, height = %s, width = %s, error = null,
                  boxes_detected = %s, boxes_kept = %s, boxes_suspect = %s
           where id = %s""",
        (qc.risk, qc.score, qc.qc_mode, json.dumps(qc.reasons), qc.night, qc.in_review_sample,
         str(overlay), size[0], size[1], gb["detected"], gb["kept"], gb["suspect"], image_id),
    )


def ensure_min_sample(conn, batch_id: int) -> int:
    """Cổng D: nhóm Vàng/Xanh (nhánh Pilot) có ảnh mà mẫu 20%/5% (chọn theo hash từng ảnh) ra 0 ảnh →
    lấy 1 ảnh điểm QC thấp nhất (rủi ro nhất) của nhóm đó vào mẫu duyệt. Trả số ảnh được thêm."""
    from app.db.repo_batches import PILOT_SQL

    added = 0
    for risk in ("yellow", "green"):
        row = conn.execute(
            f"""update images set in_review_sample = true
                where id = (select i.id from images i join batches b on b.id = i.batch_id
                            where i.batch_id = %s and i.valid and i.risk = %s and {PILOT_SQL}
                              and not exists (select 1 from images i2 join batches b2 on b2.id = i2.batch_id
                                              where i2.batch_id = %s and i2.risk = %s and i2.in_review_sample
                                                and (not b2.baseline or i2.half is distinct from b2.baseline_half))
                            order by i.qc_score asc nulls first, i.id limit 1)
                returning id""",
            (batch_id, risk, batch_id, risk),
        ).fetchone()
        added += 1 if row else 0
    return added


def save_error(conn, image_id: int, msg: str) -> None:
    conn.execute("update images set error = %s where id = %s", (msg[:500], image_id))


def page(conn, batch_id: int, risk: str | None, sample: bool | None, page_no: int, size: int,
         escalated: bool = False, changed: bool | None = None, branch: str | None = None) -> tuple[int, list[dict]]:
    """escalated (Cổng D báo động Xanh): mọi ảnh Xanh tính là "cần duyệt" (in_review_sample = true).
    Mẫu duyệt chỉ có ở nhánh Pilot: ảnh nửa Baseline (batch thí nghiệm) không bao giờ là "cần duyệt"."""
    from app.db.repo_batches import PILOT_SQL

    review = (f"({PILOT_SQL} and (i.in_review_sample or i.risk = 'green'))" if escalated
              else f"({PILOT_SQL} and i.in_review_sample)")
    branch_expr = f"case when {PILOT_SQL} then 'pilot' else 'baseline' end"
    changed_expr = "case when f.image_id is null then null else (f.edited + f.deleted + f.added > 0) end"
    where = ["i.batch_id = %s", "i.valid", "i.risk is not null"]
    params: list = [batch_id]
    if risk:
        where.append("i.risk = %s")
        params.append(risk)
    if sample is not None:
        where.append(f"{review} = %s")
        params.append(sample)
    if changed is not None:
        where.append("f.image_id is not null and (f.edited + f.deleted + f.added > 0) = %s")
        params.append(changed)
    if branch is not None:
        where.append(f"{branch_expr} = %s")
        params.append(branch)
    w = " and ".join(where)
    total = conn.execute(
        f"""select count(*) n from images i join batches b on b.id = i.batch_id
            left join image_ai_final f on f.image_id = i.id where {w}""",
        params,
    ).fetchone()["n"]
    rows = conn.execute(
        f"""select i.id, i.file_name, i.risk, i.qc_score, i.reasons, i.night, {review} as in_review_sample,
                   {changed_expr} as changed, {branch_expr} as branch,
                   (select count(*) from predictions p where p.image_id = i.id) as object_count
            from images i
            join batches b on b.id = i.batch_id
            left join image_ai_final f on f.image_id = i.id
            where {w}
            order by i.qc_score asc, i.id asc limit %s offset %s""",
        [*params, size, (page_no - 1) * size],
    ).fetchall()
    for r in rows:
        r["overlay_url"] = f"/images/{r['id']}/overlay"
    return total, rows


def detail(conn, image_id: int, user_id: int) -> dict:
    img = get_owned(conn, image_id, user_id)
    objs = conn.execute(
        """select id, label, bbox, score, flag, source, sam_score, box_mask_iou, p_wrong
           from predictions where image_id = %s order by p_wrong desc nulls last, id""",
        (image_id,),
    ).fetchall()
    f = conn.execute("select kept, edited, deleted, added from image_ai_final where image_id = %s", (image_id,)).fetchone()
    avf = (
        {
            "kept": f["kept"],
            "edited": f["edited"],
            "deleted": f["deleted"],
            "added": f["added"],
            "changed": (f["edited"] + f["deleted"] + f["added"]) > 0,
        }
        if f is not None
        else None
    )
    return {
        "id": img["id"], "batch_id": img["batch_id"], "file_name": img["file_name"],
        "width": img["width"], "height": img["height"], "risk": img["risk"], "qc_score": img["qc_score"],
        "qc_mode": img["qc_mode"], "objects": objs, "ai_vs_final": avf,
    }
