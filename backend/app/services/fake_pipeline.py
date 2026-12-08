"""Kết quả Pipeline GIẢ khi hàm m26pipeline chưa xong (SRS 6.6, M26_FAKE_PIPELINE=1).

Xác định: cùng tên ảnh → cùng box, mask, rủi ro (theo md5 tên file). Chỉ để luồng web chạy trọn.
"""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from m26pipeline import CLASSES, mask_to_rle_string
from m26pipeline.types import RLE, AnnotStats, EvalResult, ImageQC, MaskResult, category_id

_LABELS_JSON = Path(__file__).resolve().parents[3] / "cvat" / "labels.json"


def _seed(name: str) -> int:
    return int(hashlib.md5(name.encode("utf-8")).hexdigest(), 16)


def _colors() -> dict[str, str]:
    try:
        return {d["name"]: d["color"] for d in json.loads(_LABELS_JSON.read_text(encoding="utf-8"))}
    except Exception:
        return {}


def process_image_with_gate_b(
    path: str, thresholds: dict, overlay_out: Path
) -> tuple[ImageQC, tuple[int, int], dict[str, int]]:
    name = Path(path).name
    with Image.open(path) as im:
        im = im.convert("RGB")
        w, h = im.size
        rng = random.Random(_seed(name))
        objects: list[MaskResult] = []
        quality = rng.uniform(0.35, 1.0)  # chất lượng chung của ảnh → đủ cả Đỏ / Vàng / Xanh
        for _ in range(rng.randint(0, 6)):
            bw, bh = rng.randint(30, max(31, w // 4)), rng.randint(30, max(31, h // 3))
            x, y = rng.randint(0, w - bw), rng.randint(0, h - bh)
            mask = np.zeros((h, w), dtype=np.uint8)
            mask[y:y + bh, x:x + bw] = 1
            iou = round(min(0.99, quality + rng.uniform(0.0, 0.08)), 3)
            score = round(rng.uniform(0.2, 0.99), 3)
            objects.append(MaskResult(
                label=rng.choice(CLASSES), bbox=[float(x), float(y), float(bw), float(bh)],
                mask=RLE(size=[h, w], counts=mask_to_rle_string(mask)),
                sam_score=round(rng.uniform(0.5, 0.99), 3), box_mask_iou=iou, prompt="box",
                score=score, flag="suspect" if score < 0.3 else "ok", source="detected",
                p_wrong=round(1 - iou, 3),
            ))
        qscore = round(1 - max(o.p_wrong for o in objects), 3) if objects else 0.0
        if qscore < thresholds.get("red_below", 0.5):
            risk = "red"
        elif qscore >= thresholds.get("green_from", 0.85):
            risk = "green"
        else:
            risk = "yellow"
        reasons = []
        if not objects:
            reasons.append("no_objects")
        if any(o.flag == "suspect" for o in objects):
            reasons.append("suspect_box")
        if any(o.box_mask_iou < 0.5 for o in objects):
            reasons.append("low_box_mask_iou")
        pct = _seed(name) % 100
        sample = risk == "red" or (
            pct < thresholds.get("sample_yellow" if risk == "yellow" else "sample_green", 0) * 100
        )
        qc = ImageQC(image_id=name, risk=risk, score=qscore, objects=objects, reasons=reasons,
                     in_review_sample=sample, qc_mode="rule", night=False)

        # overlay: rộng 640 px, viền box màu theo lớp
        scale = 640 / w
        ov = im.resize((640, max(1, round(h * scale))))
        draw = ImageDraw.Draw(ov)
        colors = _colors()
        for o in objects:
            x, y, bw, bh = (v * scale for v in o.bbox)
            draw.rectangle([x, y, x + bw, y + bh], outline=colors.get(o.label, "#ff0000"), width=2)
        overlay_out.parent.mkdir(parents=True, exist_ok=True)
        ov.quantize(64).save(overlay_out, "PNG", optimize=True)  # bảng màu 64 → PNG nhỏ (≤ 300 KB)
        dropped = rng.randint(0, 2) if objects else 0
        gate_b = {
            "detected": len(objects) + dropped,
            "kept": len(objects),
            "suspect": sum(1 for o in objects if o.flag == "suspect"),
        }
    return qc, (h, w), gate_b


def process_image(path: str, thresholds: dict, overlay_out: Path) -> tuple[ImageQC, tuple[int, int]]:
    qc, size, _ = process_image_with_gate_b(path, thresholds, overlay_out)
    return qc, size


def build_coco(results: list[ImageQC], image_files: dict[str, str]) -> dict:
    images, anns = [], []
    for i, r in enumerate(results, start=1):
        size = r.objects[0].mask.size if r.objects else [0, 0]
        images.append({"id": i, "file_name": image_files.get(r.image_id, r.image_id), "height": size[0], "width": size[1]})
        for o in r.objects:
            anns.append({"id": len(anns) + 1, "image_id": i, "category_id": category_id(o.label),
                         "bbox": o.bbox, "area": o.bbox[2] * o.bbox[3], "iscrowd": 0,
                         "segmentation": {"size": o.mask.size, "counts": o.mask.counts}})
    return {"images": images, "annotations": anns,
            "categories": [{"id": i + 1, "name": c} for i, c in enumerate(CLASSES)]}


def miou(pred: dict, gt: dict) -> EvalResult:
    """Giả: so số annotation theo ảnh chung (chỉ để luồng chạy, không phải mIoU thật)."""
    gt_names = {im["file_name"] for im in gt.get("images", [])}
    common = [im for im in pred.get("images", []) if im["file_name"] in gt_names]
    if not common:
        return EvalResult(miou=0.0, per_class={})
    return EvalResult(miou=0.5, per_class={})


def parse_logs(events: list[dict], idle_gap_s: float = 60.0) -> list[AnnotStats]:
    """Giả: sự kiện có job_id, frame, user, timestamp (giây), type → gom theo (job, frame)."""
    groups: dict[tuple[int, int], list[dict]] = {}
    for e in events:
        if "job_id" in e and "frame" in e:
            groups.setdefault((int(e["job_id"]), int(e["frame"])), []).append(e)
    out = []
    for (job, frame), evs in sorted(groups.items()):
        ts = sorted(float(e.get("timestamp", 0)) for e in evs)
        secs = sum(b - a for a, b in zip(ts, ts[1:]) if b - a <= idle_gap_s)
        out.append(AnnotStats(cvat_job_id=job, frame=frame, annotator=str(evs[0].get("user", "?")),
                              seconds=round(secs, 1), clicks=sum(1 for e in evs if e.get("type") == "click"),
                              objects=0))
    return out
