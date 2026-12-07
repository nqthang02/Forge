"""Phần 4 – việc 4.2 (C-08): log sự kiện CVAT → thời gian, số click, số object theo (job, frame).

Định dạng đã xác nhận trên CVAT 2.84 (app.cvat.ai, 06/12): export /api/events/export → CSV, cột
scope, obj_name, obj_id, obj_val, source (client|server), timestamp ("2026-12-06 14:29:23.923000+00:00"),
count, duration (ms), project_id, task_id, job_id, user_id, user_name, user_email, org_id, payload (JSON)…
Bản này KHÔNG có "click:element"; thao tác ghi theo loại: delete:object, change:frame {"from","to"},
zoom:image, load:job… Sự kiện server (import, lưu, send:working_time) mang tên người gọi API → bỏ qua.

Quy tắc (tính RIÊNG từng người trong job – người duyệt mở cùng job không lẫn vào annotator):
- Chỉ dùng sự kiện client. Mở job (load:job) = frame 0; change:frame: khoảng trước đó thuộc frame "from".
- Thời gian: khoảng giữa hai sự kiện liên tiếp của cùng người, tính cho frame đang mở; bỏ khoảng > idle_gap_s.
- Click = mọi thao tác SỬA nhãn (tạo/sửa/xóa/vẽ/gộp/tách…, theo `count`), không tính xem (chuyển ảnh,
  zoom, tải). Áp dụng GIỐNG NHAU cho Baseline và Pilot.
- Object: tổng `count` của sự kiện tạo/vẽ shape/object trên frame đó (p4 đếm object từ file export).
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from m26pipeline.config import load_config
from m26pipeline.types import AnnotStats

# động từ của thao tác chỉ XEM, không tính là click sửa nhãn
PASSIVE_VERBS = ("load", "zoom", "change", "fit", "send", "debug", "rotate", "save", "upload", "export")


def read_events(path: str) -> list[dict]:
    """Đọc file log CVAT (.csv hoặc .json/.jsonl) → list[dict]."""
    p = Path(path)
    text = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() == ".csv":
        return list(csv.DictReader(text.splitlines()))
    text = text.strip()
    if text.startswith("["):
        return json.loads(text)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _ts(v) -> float | None:
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return float(v) / (1000.0 if v > 1e11 else 1.0)
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _payload(e: dict) -> dict:
    p = e.get("payload")
    if isinstance(p, dict):
        return p
    try:
        return json.loads(p) if p else {}
    except (TypeError, ValueError):
        return {}


def _int(v, default=None):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def _frame(e: dict) -> int | None:
    pl = _payload(e)
    for v in (pl.get("frame"), pl.get("frame_id"), e.get("frame"), pl.get("to")):
        f = _int(v)
        if f is not None:
            return f
    if "change:frame" in str(e.get("scope", "")):
        return _int(e.get("obj_val"))
    return None


def parse_cvat_logs(events: list[dict]) -> list[AnnotStats]:
    """Từ log sự kiện CVAT → thời gian, số click, số object theo (job, frame).

    events: các dòng log đã đọc từ file export của CVAT 2.76 (dùng read_events). Thời gian bỏ khoảng nghỉ
    > metrics.idle_gap_s giây. Sự kiện không có job_id hoặc timestamp bị bỏ qua.
    """
    gap = float(load_config()["metrics"]["idle_gap_s"])
    groups: dict[tuple[int, str], list[tuple[float, dict]]] = defaultdict(list)
    for e in events:
        job, t = _int(e.get("job_id")), _ts(e.get("timestamp"))
        if job is not None and t is not None:
            groups[(job, str(e.get("user_name") or ""))].append((t, e))

    out: list[AnnotStats] = []
    for (job, user), rows in sorted(groups.items()):
        rows.sort(key=lambda r: r[0])
        sec = defaultdict(float)
        clicks = defaultdict(int)
        objs = defaultdict(int)
        frame: int | None = None
        prev_t = None
        for t, e in rows:
            scope = str(e.get("scope", ""))
            if str(e.get("source", "")).lower() == "server":
                continue  # import, lưu, working_time… của server: không phải thao tác tay của người
            if scope == "load:job" and frame is None:
                frame = 0  # mở job → CVAT hiện frame đầu
            pl = _payload(e)
            if scope == "change:frame" and _int(pl.get("from")) is not None:
                frame = _int(pl.get("from"))  # khoảng trước sự kiện này thuộc frame vừa rời
            if frame is not None and prev_t is not None and t - prev_t <= gap:
                sec[frame] += t - prev_t
            prev_t = t
            f = _frame(e)
            if f is not None:
                frame = f
            if frame is None:
                continue
            verb = scope.split(":")[0]
            n = _int(e.get("count"), 1) or 1
            if "click" in scope:
                clicks[frame] += 1
            elif verb not in PASSIVE_VERBS:
                clicks[frame] += n  # tạo / sửa / xóa / vẽ / gộp / tách… = thao tác sửa nhãn
            if verb in ("create", "draw") and any(w in scope for w in ("shape", "track", "object")):
                objs[frame] += n
        for f in sorted(set(sec) | set(clicks) | set(objs)):
            out.append(AnnotStats(cvat_job_id=job, frame=f, annotator=user, seconds=round(sec[f], 3),
                                  clicks=clicks[f], objects=objs[f]))
    return out


def polygon_vertex_clicks(coco: dict) -> dict[str, int]:
    """Click bị log bỏ sót: mỗi polygon NGƯỜI VẼ (segmentation dạng danh sách điểm) có k đỉnh = k click,
    log chỉ ghi 1 sự kiện draw:object → cộng thêm (k − 1). Mask nhập từ AI (RLE) không tính.

    Trả {tên file ảnh: số click cộng thêm}. Áp dụng giống nhau cho Baseline và Pilot.
    """
    names = {im["id"]: Path(im["file_name"]).name for im in coco.get("images", [])}
    extra: dict[str, int] = defaultdict(int)
    for a in coco.get("annotations", []):
        seg = a.get("segmentation")
        if isinstance(seg, list):
            k = sum(len(p) // 2 for p in seg if isinstance(p, list))
            if k:
                extra[names.get(a["image_id"], "")] += k - 1
    return dict(extra)
