"""Đo chỉ số (SRS 9.1, bản 2.5): mIoU (nếu có GT), clicks/object, giây/object, time saved, ai_vs_final.

Cách tính chi tiết nằm ở Pipeline (compute_miou, parse_cvat_logs, compare_ai_final); Backend chỉ ghép dữ liệu.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.db import repo_cvat, repo_metrics
from app.errors import Conflict
from app.services import ai_final, pipeline, states, storage

PILOT_KINDS = ("pilot_red", "pilot_yellow", "pilot_green")


def _load(path: str | Path | None) -> dict | list:
    """Đọc JSON; đường dẫn từ DB có thể tương đối theo data/ (storage.to_db)."""
    return json.loads(storage.from_db(str(path)).read_text(encoding="utf-8"))


def _name(f: str) -> str:
    return f.rsplit("/", 1)[-1]


def merge_coco(parts: list[dict]) -> dict:
    """Gộp nhiều COCO, đánh lại id ảnh/annotation cho khỏi trùng; categories theo tên."""
    out = {"images": [], "annotations": [], "categories": []}
    cat_id: dict[str, int] = {}
    for part in parts:
        names = {c["id"]: c["name"] for c in part.get("categories", [])}
        for c in part.get("categories", []):
            if c["name"] not in cat_id:
                cat_id[c["name"]] = len(cat_id) + 1
                out["categories"].append({"id": cat_id[c["name"]], "name": c["name"]})
        img_map = {}
        for im in part.get("images", []):
            img_map[im["id"]] = len(out["images"]) + 1
            out["images"].append({**im, "id": img_map[im["id"]], "file_name": _name(im["file_name"])})
        for a in part.get("annotations", []):
            if a["image_id"] not in img_map:
                continue
            cname = names.get(a["category_id"])
            out["annotations"].append({**a, "id": len(out["annotations"]) + 1, "image_id": img_map[a["image_id"]],
                                       "category_id": cat_id.get(cname, a["category_id"])})
    return out


def filter_gt(gt: dict, file_names: set[str]) -> dict:
    keep = {im["id"] for im in gt.get("images", []) if _name(im["file_name"]) in file_names}
    return {"images": [im for im in gt["images"] if im["id"] in keep],
            "annotations": [a for a in gt.get("annotations", []) if a["image_id"] in keep],
            "categories": gt.get("categories", [])}


def run(conn, batch: dict) -> None:
    states.require(batch, "measure")
    tasks = {t["kind"]: t for t in repo_cvat.list_for_batch(conn, batch["id"])}
    images = conn.execute("select * from images where batch_id = %s and valid", (batch["id"],)).fetchall()
    repo_metrics.clear(conn, batch["id"])
    gt_path = storage.gt_coco_path(batch["split"])
    gt = _load(str(gt_path)) if gt_path else None

    finals: dict[str, dict] = {}
    for kind, t in tasks.items():
        finals[kind] = _load(t["export_path"])
        # thời gian, click theo (job, frame) từ log CVAT
        frame_col = "baseline_frame" if kind == "baseline" else "pilot_frame"
        risk = None if kind == "baseline" else kind[6:]
        by_frame = {i[frame_col]: i["id"] for i in images
                    if i[frame_col] is not None and (kind == "baseline" or i["risk"] == risk)}
        stats = pipeline.parse_logs(_load(t["events_path"]))
        repo_metrics.add_stats(conn, batch["id"], [
            {"branch": "baseline" if kind == "baseline" else "pilot", "kind": kind, "cvat_job_id": s.cvat_job_id,
             "image_id": by_frame.get(s.frame), "frame": s.frame, "annotator": s.annotator, "seconds": s.seconds,
             "clicks": s.clicks, "objects": s.objects} for s in stats])

    escalated = False
    branches = {"pilot": [k for k in PILOT_KINDS if k in finals]}
    if "baseline" in finals:
        branches["baseline"] = ["baseline"]
    for branch, kinds in branches.items():
        if not kinds:
            continue
        final = merge_coco([finals[k] for k in kinds])
        files = {im["file_name"] for im in final["images"]}
        miou, per_class = None, {}
        if gt is not None:
            ev = pipeline.miou(final, filter_gt(gt, files))
            miou, per_class = ev.miou, ev.per_class
        avf = None
        if branch == "pilot":
            ai_parts = [_load(str(storage.coco_path(batch["id"], k))) for k in kinds
                        if storage.coco_path(batch["id"], k).is_file()]
            risk_of = {i["file_name"]: i["risk"] for i in images if i["file_name"] in files}
            sampled = {i["file_name"] for i in images if i["risk"] == "green" and i["in_review_sample"]}
            avf = ai_final.compute(merge_coco(ai_parts), final, risk_of, sampled)
            per_image = ai_final.pop_per_image()
            id_of = {i["file_name"]: i["id"] for i in images}
            repo_metrics.save_image_ai_final(
                conn,
                [
                    (id_of[fname], int(c["kept"]), int(c["edited"]), int(c["deleted"]), int(c["added"]))
                    for fname, c in per_image.items()
                    if fname in id_of
                ],
            )
        repo_metrics.add_eval(conn, batch["id"], branch, batch["model_version"], miou, per_class,
                              len(final["annotations"]), avf)
        if branch == "pilot":
            escalated = bool(avf and avf.get("escalated_all_green"))
    write_confirmed(batch, images, tasks, escalated if "pilot" in branches else False)
    states.set_status(conn, batch["id"], "measured")


def confirmed_names(batch: dict, images: list[dict], kinds: set[str], escalated: bool) -> list[str]:
    """Ảnh có nhãn do NGƯỜI xác nhận – chỉ những ảnh này được dùng để học lại (yêu cầu Pipeline 08/12, việc 7):
    Pilot: Đỏ + Vàng + Xanh trong mẫu duyệt (+ mọi Xanh khi báo động); Baseline: mọi ảnh nửa vẽ tay.
    Chỉ tính ảnh thuộc task đã có kết quả."""
    out = []
    for i in images:
        if not i["valid"] or i["risk"] is None:
            continue
        in_base = batch["baseline"] and i["half"] == batch["baseline_half"]
        if in_base:
            ok = "baseline" in kinds
        else:
            ok = f"pilot_{i['risk']}" in kinds and (i["risk"] != "green" or i["in_review_sample"] or escalated)
        if ok:
            out.append(i["file_name"])
    return sorted(out)


def write_confirmed(batch: dict, images: list[dict], tasks: dict, escalated: bool) -> None:
    ann, _ = storage.export_paths(batch["id"], "baseline")  # cùng thư mục data/cvat_exports/<batch_id>/
    names = confirmed_names(batch, images, set(tasks), escalated)
    (ann.parent / "confirmed_images.txt").write_text("".join(f"{n}\n" for n in names), encoding="utf-8")


def _branch_metrics(ev: dict | None, sums: list[dict]) -> dict | None:
    if ev is None:
        return None
    secs = sum(float(s["seconds"] or 0) for s in sums)
    clicks = sum(int(s["clicks"] or 0) for s in sums)
    n = ev["objects"]
    annotators = sorted({a for s in sums for a in (s["annotators"] or []) if a})
    has_log = bool(sums)  # không có dòng log nào → chưa đo được (null), không phải 0 giây/0 click
    return {
        "miou": round(ev["miou"], 3) if ev["miou"] is not None else None,
        "clicks_per_object": round(clicks / n, 1) if n and has_log else None,
        "seconds_per_object": round(secs / n, 1) if n and has_log else None,
        "objects": n, "annotators": annotators,
        "_spo": secs / n if n and has_log else None,  # chưa làm tròn, để tính time saved
    }


def _kind_objects(conn, batch_id: int) -> dict[str, int]:
    out = {}
    for t in repo_cvat.list_for_batch(conn, batch_id):
        if t["export_path"] and storage.from_db(t["export_path"]).is_file():
            out[t["kind"]] = len(_load(t["export_path"]).get("annotations", []))
    return out


def compare(conn, batch: dict) -> dict:
    states.require(batch, "compare")
    evs = repo_metrics.evals(conn, batch["id"])
    if "pilot" not in evs:
        raise Conflict("Batch chưa có số liệu nhánh Pilot")
    sums = repo_metrics.stat_sums(conn, batch["id"])
    pilot = _branch_metrics(evs["pilot"], [s for s in sums if s["branch"] == "pilot"])

    base, source = None, None
    if batch["baseline"] and "baseline" in evs:
        base = _branch_metrics(evs["baseline"], [s for s in sums if s["branch"] == "baseline"])
        source = {"kind": "this_batch", "batch_id": batch["id"]}
    elif not batch["baseline"]:
        ref = repo_metrics.latest_reference(conn, batch["user_id"], batch["id"])
        if ref:
            ref_sums = [s for s in repo_metrics.stat_sums(conn, ref["id"]) if s["branch"] == "baseline"]
            base = _branch_metrics(repo_metrics.evals(conn, ref["id"])["baseline"], ref_sums)
            source = {"kind": "reference", "batch_id": ref["id"]}

    saved = None
    if base and pilot and base["_spo"] and pilot["_spo"] is not None:
        saved = round((1 - pilot["_spo"] / base["_spo"]) * 100, 1)

    kind_objs = _kind_objects(conn, batch["id"])
    by_risk = {}
    for r in ("red", "yellow", "green"):
        k = f"pilot_{r}"
        rows = [s for s in sums if s["kind"] == k]
        secs = sum(float(s["seconds"] or 0) for s in rows)
        n = kind_objs.get(k, 0)
        by_risk[r] = {"seconds_per_object": round(secs / n, 1) if n and rows else None}

    per_class: dict[str, dict] = {}
    for branch, ev in (("pilot", evs.get("pilot")), ("baseline", evs.get("baseline") if source and source["kind"] == "this_batch" else None)):
        for cls, v in ((ev or {}).get("per_class") or {}).items():
            per_class.setdefault(cls, {"baseline": None, "pilot": None})[branch] = round(v, 3)

    avf = evs["pilot"]["ai_vs_final"] or None
    for m in (pilot, base):
        if m:
            m.pop("_spo", None)
    return {
        "batch_id": batch["id"], "model_version": batch["model_version"], "qc_model": batch["qc_model"],
        "baseline_source": source, "branches": {"baseline": base, "pilot": pilot}, "time_saved_pct": saved,
        "pilot_by_risk": by_risk, "per_class": per_class, "ai_vs_final": avf,
        "measured_at": evs["pilot"]["created_at"],
    }
