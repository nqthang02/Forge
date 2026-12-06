"""Phần 4 – việc 4.2 (C-08): log sự kiện CVAT → thời gian, số click, số object theo (job, frame).

Giả định theo cấu trúc log sự kiện CVAT 2.x (export Analytics/Events, CSV hoặc JSON): mỗi dòng có
`scope` (vd "click:element", "create:shapes", "update:shapes", "change:frame"…), `timestamp` (ISO 8601),
`job_id`, `user_name`, tùy chọn `count`, `obj_val`, `payload` (chuỗi JSON). Thiếu cột nào thì bỏ qua cột đó.
Định dạng thật được xác nhận ở việc A-03; chỉnh tại đây rồi ghi pipeline/CHANGELOG.md.

Quy tắc (tính RIÊNG từng người trong job – người duyệt mở cùng job không lẫn vào annotator):
- Thời gian: khoảng giữa hai sự kiện liên tiếp của cùng người, tính cho frame người đó đang mở;
  bỏ khoảng > idle_gap_s; trước khi biết frame (chưa có sự kiện mang số frame) thì chưa tính.
- Click = số sự kiện có "click" trong scope + tổng `count` của sự kiện tạo/sửa shape. Áp dụng GIỐNG NHAU
  cho Baseline và Pilot (log CVAT không ghi từng đỉnh polygon, nên mỗi lần tạo/sửa shape tính là thao tác).
- Object: tổng `count` của sự kiện "create:shapes"/"create:tracks" trên frame đó (≥ 0).
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from m26pipeline.config import load_config
from m26pipeline.types import AnnotStats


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
            f = _frame(e)
            if frame is not None and prev_t is not None and t - prev_t <= gap:
                sec[frame] += t - prev_t  # thời gian trước sự kiện này thuộc frame đang mở
            prev_t = t
            if f is not None:
                frame = f
            if frame is None:
                continue
            scope = str(e.get("scope", ""))
            n = _int(e.get("count"), 1) or 1
            if "click" in scope:
                clicks[frame] += 1
            elif scope.split(":")[0] in ("create", "update") and "shape" in scope:
                clicks[frame] += n
            if scope in ("create:shapes", "create:tracks"):
                objs[frame] += n
        for f in sorted(set(sec) | set(clicks) | set(objs)):
            out.append(AnnotStats(cvat_job_id=job, frame=f, annotator=user, seconds=round(sec[f], 3),
                                  clicks=clicks[f], objects=objs[f]))
    return out
