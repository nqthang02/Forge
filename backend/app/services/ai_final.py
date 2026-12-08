"""So mask AI với nhãn cuối của người (SRS 9.1 – khối `ai_vs_final`, không cần GT) + Cổng D báo động Xanh.

- M26_FAKE_PIPELINE=0 → hàm Pipeline `m26pipeline.compare_ai_final(..., risk_of=)` (so MASK, H1 1.2.0, C-16).
- M26_FAKE_PIPELINE=1 → tính xấp xỉ ở đây bằng IoU **box** (đủ để luồng web chạy; `approx = true`).
Kết quả luôn có `escalated_all_green` (= green_alert): lỗi mẫu Xanh vượt ngưỡng → người duyệt TOÀN BỘ ảnh Xanh
(yêu cầu Pipeline 08/12, việc 6). `per_image` của Pipeline (có thể lớn) không lưu.
"""
from __future__ import annotations

import threading

import m26pipeline

from app.config import get_settings
from app.services import pipeline

RISKS = ("red", "yellow", "green")
_PER_IMAGE_TLS = threading.local()


def pop_per_image() -> dict[str, dict]:
    val = getattr(_PER_IMAGE_TLS, "per_image", None) or {}
    _PER_IMAGE_TLS.per_image = {}
    return val


def thresholds() -> tuple[float, float, float]:
    cfg = pipeline.config()
    fb = cfg.get("feedback", {}) or {}
    return (float(fb.get("match_iou", 0.5)), float(fb.get("kept_iou", 0.95)),
            float(cfg.get("review", {}).get("green_error_alert", 0.05)))


def _by_image(coco: dict) -> dict[str, list[tuple[str, list[float]]]]:
    names = {c["id"]: c["name"] for c in coco.get("categories", [])}
    files = {im["id"]: im["file_name"].rsplit("/", 1)[-1] for im in coco.get("images", [])}
    out: dict[str, list] = {f: [] for f in files.values()}
    for a in coco.get("annotations", []):
        f = files.get(a["image_id"])
        if f is not None:
            out[f].append((names.get(a["category_id"], str(a["category_id"])), [float(v) for v in a["bbox"]]))
    return out


def box_iou(a: list[float], b: list[float]) -> float:
    ax2, ay2, bx2, by2 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw, ih = max(0.0, min(ax2, bx2) - max(a[0], b[0])), max(0.0, min(ay2, by2) - max(a[1], b[1]))
    inter = iw * ih
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union > 0 else 0.0


def match_image(ai: list, final: list, match_iou: float, kept_iou: float) -> dict[str, int]:
    """Ghép tham lam theo IoU giảm dần, cùng lớp. Trả số kept/edited/deleted/added."""
    pairs = sorted(((box_iou(a[1], f[1]), i, j) for i, a in enumerate(ai) for j, f in enumerate(final)
                    if a[0] == f[0]), reverse=True)
    used_a, used_f, kept, edited = set(), set(), 0, 0
    for iou, i, j in pairs:
        if iou < match_iou:
            break
        if i in used_a or j in used_f:
            continue
        used_a.add(i)
        used_f.add(j)
        if iou >= kept_iou:
            kept += 1
        else:
            edited += 1
    return {"kept": kept, "edited": edited, "deleted": len(ai) - len(used_a), "added": len(final) - len(used_f)}


def summarize(per_image: dict[str, dict], ai_counts: dict[str, int], risk_of: dict[str, str],
              sampled_green: set[str], alert_at: float) -> dict:
    by_risk = {r: {"objects_ai": 0, "kept": 0, "edited": 0, "deleted": 0, "added": 0} for r in RISKS}
    for f, c in per_image.items():
        r = risk_of.get(f)
        if r is None:
            continue
        by_risk[r]["objects_ai"] += ai_counts.get(f, 0)
        for k in ("kept", "edited", "deleted", "added"):
            by_risk[r][k] += c[k]
    for r in RISKS:
        n = by_risk[r]["objects_ai"]
        by_risk[r]["edit_rate"] = round((by_risk[r]["edited"] + by_risk[r]["deleted"]) / n, 3) if n else None
    sample = [f for f in sampled_green if f in per_image]
    bad = sum(1 for f in sample if per_image[f]["edited"] + per_image[f]["deleted"] + per_image[f]["added"] > 0)
    rate = round(bad / len(sample), 3) if sample else None
    return {"by_risk": by_risk, "green_sample_images": len(sample), "green_sample_error_rate": rate,
            "green_alert": bool(rate is not None and rate > alert_at)}


def compute(ai_coco: dict, final_coco: dict, risk_of: dict[str, str], sampled_green: set[str]) -> dict | None:
    if not get_settings().fake_pipeline:
        fn = getattr(m26pipeline, "compare_ai_final", None)
        if fn is None:
            _PER_IMAGE_TLS.per_image = {}
            return None
        res = fn(ai_coco, final_coco, sampled_green, risk_of=risk_of)
        out = {k: res[k] for k in ("by_risk", "green_sample_images", "green_sample_error_rate", "green_alert")}
        out["by_risk"] = {r: out["by_risk"].get(r) or _empty() for r in RISKS}
        out["approx"] = False
        _PER_IMAGE_TLS.per_image = res.get("per_image") or {}
    else:
        match_iou, kept_iou, alert = thresholds()
        ai, final = _by_image(ai_coco), _by_image(final_coco)
        per_image = {f: match_image(ai.get(f, []), final.get(f, []), match_iou, kept_iou) for f in set(ai) | set(final)}
        out = summarize(per_image, {f: len(v) for f, v in ai.items()}, risk_of, sampled_green, alert)
        out["approx"] = True
        _PER_IMAGE_TLS.per_image = per_image
    out["escalated_all_green"] = bool(out["green_alert"])
    return out


def _empty() -> dict:
    return {"objects_ai": 0, "kept": 0, "edited": 0, "deleted": 0, "added": 0, "edit_rate": None}
