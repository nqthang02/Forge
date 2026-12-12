"""C-16 (SRS 9.1 "AI so với nhãn cuối", FR-C17): so mask AI với nhãn cuối người đã sửa – KHÔNG cần GT.

Mỗi ảnh: ghép object AI với object nhãn cuối CÙNG LỚP theo IoU **mask** giảm dần (tham lam), IoU ≥ match_iou mới ghép.
  kept    = ghép được, IoU ≥ kept_iou (người giữ nguyên)
  edited  = ghép được, IoU < kept_iou (người sửa)
  deleted = object AI không ghép được (người xóa)
  added   = object nhãn cuối không ghép được (người vẽ thêm)
Ngưỡng: configs/default.yaml → feedback.match_iou, feedback.kept_iou; review.green_error_alert.
"""
from __future__ import annotations

import numpy as np

from m26pipeline.config import load_config
from m26pipeline.metrics.miou import _decode, is_crowd

RISKS = ("red", "yellow", "green")
_KEYS = ("kept", "edited", "deleted", "added")


def _objects(coco: dict) -> dict[str, list[tuple[str, np.ndarray]]]:
    """file_name (bỏ thư mục) → [(lớp, mask bool)]; bỏ vùng crowd."""
    names = {c["id"]: c["name"] for c in coco.get("categories", [])}
    imgs = {im["id"]: im for im in coco.get("images", [])}
    out: dict[str, list] = {im["file_name"].rsplit("/", 1)[-1]: [] for im in imgs.values()}
    for an in coco.get("annotations", []):
        im = imgs.get(an["image_id"])
        if im is None or is_crowd(an):
            continue
        h, w = int(im["height"]), int(im["width"])
        seg = an.get("segmentation")
        if seg:
            m = _decode(seg, h, w)
        else:  # chỉ có box → mask hình chữ nhật
            x, y, bw, bh = (int(round(v)) for v in an["bbox"])
            m = np.zeros((h, w), bool)
            m[max(y, 0):y + bh, max(x, 0):x + bw] = True
        out[im["file_name"].rsplit("/", 1)[-1]].append((names.get(an["category_id"], str(an["category_id"])), m))
    return out


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    u = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / u) if u else 0.0


def match_image(ai: list, final: list, match_iou: float, kept_iou: float) -> dict[str, int]:
    pairs = sorted(((_iou(a[1], f[1]), i, j) for i, a in enumerate(ai) for j, f in enumerate(final) if a[0] == f[0]),
                   reverse=True)
    ua, uf, kept, edited = set(), set(), 0, 0
    for iou, i, j in pairs:
        if iou < match_iou:
            break
        if i in ua or j in uf:
            continue
        ua.add(i)
        uf.add(j)
        kept, edited = (kept + 1, edited) if iou >= kept_iou else (kept, edited + 1)
    return {"kept": kept, "edited": edited, "deleted": len(ai) - len(ua), "added": len(final) - len(uf)}


def compare_ai_final(ai_coco: dict, final_coco: dict, sampled_green: set[str] | list[str],
                     risk_of: dict[str, str] | None = None) -> dict:
    """So mask AI (trước khi sửa) với nhãn cuối (export CVAT) của cùng các ảnh.

    ai_coco      : COCO từ to_coco (mask AI). final_coco: COCO export từ CVAT (polygon/RLE đều được).
    sampled_green: tên ảnh Xanh nằm trong mẫu duyệt (in_review_sample).
    risk_of      : tên ảnh → "red|yellow|green" (khuyên truyền). Không truyền → chỉ có khối "all", by_risk rỗng
                   và không tính được lỗi mẫu Xanh.
    Trả {"by_risk": {màu: {objects_ai, kept, edited, deleted, added, edit_rate}}, "all": {...},
         "green_sample_images", "green_sample_error_rate", "green_alert", "per_image": {tên: {kept,…}}}.
    """
    cfg = load_config()
    fb, alert_at = cfg.get("feedback", {}) or {}, float(cfg["review"]["green_error_alert"])
    match_iou, kept_iou = float(fb.get("match_iou", 0.5)), float(fb.get("kept_iou", 0.95))
    ai, final = _objects(ai_coco), _objects(final_coco)
    files = sorted(set(ai) | set(final))
    per = {f: match_image(ai.get(f, []), final.get(f, []), match_iou, kept_iou) for f in files}

    def block(fs: list[str]) -> dict:
        d = {"objects_ai": sum(len(ai.get(f, [])) for f in fs), **{k: sum(per[f][k] for f in fs) for k in _KEYS}}
        d["edit_rate"] = round((d["edited"] + d["deleted"]) / d["objects_ai"], 3) if d["objects_ai"] else None
        return d

    risk_of = risk_of or {}
    by_risk = {r: block([f for f in files if risk_of.get(f) == r]) for r in RISKS} if risk_of else {}
    sample = [f for f in sampled_green if f in per and (not risk_of or risk_of.get(f) == "green")]
    bad = sum(1 for f in sample if per[f]["edited"] + per[f]["deleted"] + per[f]["added"] > 0)
    rate = round(bad / len(sample), 3) if sample else None
    return {"by_risk": by_risk, "all": block(files), "green_sample_images": len(sample),
            "green_sample_error_rate": rate, "green_alert": bool(rate is not None and rate > alert_at),
            "match_iou": match_iou, "kept_iou": kept_iou, "per_image": per}
