"""Chất lượng dữ liệu đo + kiểm tra trước khi Đo + hai góc nhìn Pilot (kế hoạch giai đoạn cuối, DO-03/04/05).

- `preflight(conn, batch)`: lỗi (chặn Đo) và cảnh báo (vẫn đo, ghi vào báo cáo).
- `branch_quality(...)`: số liệu kiểm chứng cho một nhánh, lưu ở eval_results.data_quality.
- Góc nhìn "ảnh đã mở": chỉ tính object ở ảnh có ít nhất 1 dòng annot_stats (người làm đã mở ảnh đó);
  ảnh Xanh tự nhận không ai mở thì không vào mẫu số.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from app.db import repo_cvat
from app.services import pipeline, storage

CLICK_RULE = "thao tác sửa nhãn phía client (tạo/sửa/xoá/vẽ/gộp/tách); không tính load/zoom/chuyển ảnh/lưu"
PILOT_KINDS = ("pilot_red", "pilot_yellow", "pilot_green")


def _load(path) -> dict | list:
    return json.loads(storage.from_db(str(path)).read_text(encoding="utf-8"))


def _file_ok(path) -> bool:
    return bool(path) and storage.from_db(str(path)).is_file()


def _client_events(events: list) -> int:
    return sum(1 for e in events if str(e.get("source", "")).lower() != "server")


def idle_gap_s() -> float:
    try:
        return float(pipeline.config()["metrics"]["idle_gap_s"])
    except Exception:  # noqa: BLE001 – Pipeline giả / thiếu cấu hình
        return 60.0


def _issue(code: str, text: str, kind: str | None = None) -> dict:
    return {"code": code, "kind": kind, "text": text}


def required_images(batch: dict, images: list[dict], kind: str) -> list[dict]:
    """Ảnh người làm PHẢI mở trong task `kind`: Baseline = mọi ảnh của task; Đỏ = mọi ảnh;
    Vàng / Xanh = ảnh trong mẫu duyệt Cổng D."""
    if kind == "baseline":
        return [i for i in images if i["baseline_frame"] is not None]
    risk = kind[6:]
    mine = [i for i in images if i["risk"] == risk and i["pilot_frame"] is not None]
    return mine if risk == "red" else [i for i in mine if i["in_review_sample"]]


def preflight(conn, batch: dict) -> dict:
    """Kiểm tra trước khi Đo. Không đọc CVAT (chỉ dữ liệu đã lấy về + trạng thái job đã đồng bộ)."""
    tasks = repo_cvat.list_for_batch(conn, batch["id"])
    errors: list[dict] = []
    warnings: list[dict] = []
    checks: list[dict] = []

    have = [t for t in tasks if _file_ok(t["export_path"]) and _file_ok(t["events_path"])]
    checks.append({"code": "files_present", "passed": len(have) == len(tasks) and bool(tasks),
                   "text": f"{len(have)}/{len(tasks)} task có nhãn + log"})
    for t in tasks:
        if t not in have:
            errors.append(_issue("files_missing", "Chưa có file nhãn hoặc log – bấm Lấy kết quả / Upload tay", t["kind"]))

    total_client = 0
    for t in have:
        try:
            coco = _load(t["export_path"])
            if not isinstance(coco, dict) or "images" not in coco or "annotations" not in coco:
                raise ValueError
        except (ValueError, OSError):
            errors.append(_issue("annotations_invalid", "File nhãn không đúng COCO 1.0", t["kind"]))
        try:
            n = _client_events(_load(t["events_path"]))
        except (ValueError, OSError):
            n = 0
        total_client += n
        if n == 0:
            errors.append(_issue("events_empty", "Log không có thao tác nào của người làm – kiểm tra CVAT đã bật log", t["kind"]))
        for j in t["jobs"] or []:
            if j.get("stage") != "acceptance":
                warnings.append(_issue("job_not_accepted",
                                       f"Job #{j.get('id')} còn ở {j.get('stage')} / {j.get('state')} – chưa duyệt xong",
                                       t["kind"]))
    checks.append({"code": "events_present", "passed": total_client > 0, "text": f"Log: {total_client} sự kiện thao tác"})
    checks.append({"code": "jobs_accepted", "passed": not any(w["code"] == "job_not_accepted" for w in warnings),
                   "text": "Mọi job ở acceptance" if not any(w["code"] == "job_not_accepted" for w in warnings)
                   else "Có job chưa chuyển acceptance"})
    return {"ok": not errors, "errors": errors, "warnings": warnings, "checks": checks}


def branch_quality(batch: dict, images: list[dict], kinds: list[str], tasks: dict, stats_rows: list[dict],
                   final_coco: dict) -> dict:
    """Số liệu kiểm chứng của một nhánh (baseline hoặc pilot) – lưu vào eval_results.data_quality."""
    objs_by_file = Counter()
    files = {im["id"]: im["file_name"] for im in final_coco.get("images", [])}
    for a in final_coco.get("annotations", []):
        f = files.get(a["image_id"])
        if f:
            objs_by_file[f.rsplit("/", 1)[-1]] += 1
    by_id = {i["id"]: i for i in images}
    touched_ids = {r["image_id"] for r in stats_rows if r["image_id"] is not None}
    touched_files = {by_id[i]["file_name"] for i in touched_ids if i in by_id}
    branch_files = set(objs_by_file) | {im["file_name"].rsplit("/", 1)[-1] for im in final_coco.get("images", [])}

    events_total = events_client = 0
    jobs_total = jobs_accepted = 0
    for k in kinds:
        t = tasks.get(k)
        if not t:
            continue
        if _file_ok(t["events_path"]):
            evs = _load(t["events_path"])
            events_total += len(evs)
            events_client += _client_events(evs)
        for j in t["jobs"] or []:
            jobs_total += 1
            jobs_accepted += j.get("stage") == "acceptance"

    required = [i for k in kinds for i in required_images(batch, images, k)]
    missing = sorted(i["file_name"] for i in required if i["id"] not in touched_ids)
    auto_accepted = [i for i in images if "pilot_green" in kinds and i["risk"] == "green"
                     and i["pilot_frame"] is not None and not i["in_review_sample"]]
    annotators = sorted({r["annotator"] for r in stats_rows if r["annotator"]})
    return {
        "tasks": kinds,
        "jobs_total": jobs_total, "jobs_accepted": jobs_accepted,
        "events_total": events_total, "events_client": events_client,
        "annotators": annotators,
        "images": len(branch_files), "images_touched": len(touched_files),
        "images_auto_accepted": len(auto_accepted),
        "objects_touched": sum(objs_by_file[f] for f in touched_files),
        "frames_unmapped": sum(1 for r in stats_rows if r["image_id"] is None),
        "images_without_events": missing[:20], "images_without_events_count": len(missing),
        "idle_gap_s": idle_gap_s(), "click_rule": CLICK_RULE,
    }


def warnings_for(batch: dict, quality: dict[str, dict], scope: str, baseline_batch: int | None) -> list[str]:
    """Câu cảnh báo cho trang So sánh (đọc thẳng, không cần giải mã)."""
    out: list[str] = []
    if scope == "experiment_single":
        out.append("Batch đơn: Baseline và Pilot làm trên hai nửa ảnh khác nhau – số công bằng nằm ở báo cáo thí nghiệm gộp")
    elif scope == "normal_with_reference":
        out.append(f"Batch thường: mốc Baseline lấy từ batch #{baseline_batch} (ảnh khác) – time saved là ước tính")
    elif scope == "normal_no_reference":
        out.append("Chưa có batch thí nghiệm nào đã đo – chưa tính được time saved")
    names = {"baseline": "Baseline", "pilot": "Pilot"}
    for br, q in quality.items():
        if not q:
            continue
        if q.get("jobs_total") and q.get("jobs_accepted", 0) < q["jobs_total"]:
            out.append(f"{names[br]}: {q['jobs_total'] - q['jobs_accepted']}/{q['jobs_total']} job chưa chuyển acceptance")
        if q.get("frames_unmapped"):
            out.append(f"{names[br]}: {q['frames_unmapped']} dòng log không nối được với ảnh")
        if q.get("images_without_events_count"):
            out.append(f"{names[br]}: {q['images_without_events_count']} ảnh cần xem nhưng không có thao tác nào")
        if batch.get("baseline") and len(q.get("annotators") or []) > 1:
            out.append(f"{names[br]}: {len(q['annotators'])} người làm trong cùng một nhánh (thí nghiệm yêu cầu 1 người)")
    return out


def experiment_report_for(batch_id: int) -> str | None:
    """Tên báo cáo gộp chứa batch này (experiments/results/experiment_index.json do report_experiment ghi)."""
    from app.config import get_settings

    p = Path(get_settings().repo_root) / "experiments" / "results" / "experiment_index.json"
    try:
        idx = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return idx.get(str(batch_id))
