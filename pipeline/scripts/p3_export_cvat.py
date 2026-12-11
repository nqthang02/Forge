"""Phần 3 (C-06, C-07): Cổng C + chia nửa H1/H2 + xuất COCO cho từng task CVAT + overlay.

Đường dự phòng làm tay (SRS 8.2) khi Backend chưa tự đẩy được lên CVAT. Đọc kết quả của p2.

Chạy từ thư mục pipeline/:
    .venv/Scripts/python scripts/p2_run_pipeline.py --split experiment --n 50
    .venv/Scripts/python scripts/p3_export_cvat.py --split experiment

Kết quả: data/outputs/scripts/p3/<tag>/
    qc.json                    ImageQC từng ảnh (rủi ro, điểm, lý do, mẫu duyệt, nửa)
    tasks/<kind>.txt           danh sách ảnh của từng task, ĐÚNG THỨ TỰ frame cần upload lên CVAT
                               (khi tạo task chọn "Sorting method: Predefined" + upload theo thứ tự này)
    tasks/<kind>_coco.json     COCO 1.0 để "Upload annotations" vào task (pilot_h1, pilot_h2, review_green)
    overlay/<tên ảnh>.png      ảnh có mask cho web
    summary.json               đếm Đỏ/Vàng/Xanh, mẫu duyệt, số ảnh mỗi task
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline import CLASSES, load_config, qc_masks, render_overlay, to_coco  # noqa: E402
from m26pipeline.config import OUTPUTS_DIR, SPLIT_IMAGE_DIRS, active_models  # noqa: E402
from m26pipeline.qc.qc_masks import _unit_hash  # noqa: E402
from m26pipeline.types import RLE, MaskResult, to_dict  # noqa: E402


def split_halves(qcs: list) -> dict[str, str]:
    """SRS 8.2: sắp qc_score tăng dần, gán xen kẽ h1, h2, h1… (cân tỉ lệ rủi ro)."""
    order = sorted(qcs, key=lambda q: (q.score, q.image_id))
    return {q.image_id: ("h1" if i % 2 == 0 else "h2") for i, q in enumerate(order)}


def main() -> None:
    _, default_qc = active_models()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", default="experiment")
    ap.add_argument("--dir", help="thư mục ảnh đã chạy p2 bằng --dir")
    ap.add_argument("--qc-model", default=default_qc, help=f'mặc định: {default_qc or "rule"}; truyền "" để chạy chế độ rule')
    args = ap.parse_args()
    qc_model = args.qc_model or None

    tag = Path(args.dir).name if args.dir else args.split
    img_root = Path(args.dir) if args.dir else SPLIT_IMAGE_DIRS[args.split]
    src = OUTPUTS_DIR / "scripts" / "p2" / tag / "results.json"
    if not src.is_file():
        sys.exit(f"[LỖI] Chưa có {src}. Chạy p2_run_pipeline.py trước.")
    out = OUTPUTS_DIR / "scripts" / "p3" / tag
    (out / "tasks").mkdir(parents=True, exist_ok=True)

    th = load_config()["qc_masks"]
    qcs, sizes = [], {}
    for item in json.loads(src.read_text(encoding="utf-8")):
        masks = [MaskResult(**{**o, "mask": RLE(**o["mask"])}) for o in item["objects"]]
        path = img_root / item["image"]
        q = qc_masks(item["image"], masks, [], th, qc_model=qc_model, image_path=str(path))
        qcs.append(q)
        sizes[item["image"]] = tuple(item["size"])
        render_overlay(str(path), {"pred": q.objects}, str(out / "overlay" / f"{Path(item['image']).stem}.png"))

    # Có ảnh Xanh mà mẫu 5% rơi vào 0 ảnh → lấy 1 ảnh (băm nhỏ nhất, vẫn xác định) để còn đo "lỗi Xanh"
    greens = [q for q in qcs if q.risk == "green"]
    if greens and not any(q.in_review_sample for q in greens):
        pick = min(greens, key=lambda q: _unit_hash(q.image_id)).image_id
        qcs = [replace(q, in_review_sample=True) if q.image_id == pick else q for q in qcs]

    half = split_halves(qcs)
    by_score = sorted(qcs, key=lambda q: (q.score, q.image_id))
    tasks = {
        "pilot_h1": [q for q in by_score if half[q.image_id] == "h1" and q.risk in ("red", "yellow")],
        "pilot_h2": [q for q in by_score if half[q.image_id] == "h2" and q.risk in ("red", "yellow")],
        "baseline_h1": sorted((q for q in qcs if half[q.image_id] == "h1"), key=lambda q: q.image_id),
        "baseline_h2": sorted((q for q in qcs if half[q.image_id] == "h2"), key=lambda q: q.image_id),
        "review_green": [q for q in by_score if q.risk == "green" and q.in_review_sample],
    }
    for kind, items in tasks.items():
        if not items:  # SRS 8.2: task rỗng thì không tạo
            continue
        (out / "tasks" / f"{kind}.txt").write_text("".join(q.image_id + "\n" for q in items), encoding="utf-8")
        if not kind.startswith("baseline"):
            coco = to_coco(items, {q.image_id: q.image_id for q in items}, CLASSES, sizes)
            (out / "tasks" / f"{kind}_coco.json").write_text(json.dumps(coco), encoding="utf-8")

    rows = [{**to_dict(q), "half": half[q.image_id]} for q in qcs]
    for r in rows:
        r.pop("objects")
    (out / "qc.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    risk = Counter(q.risk for q in qcs)
    summary = {
        "source": tag, "qc_mode": qcs[0].qc_mode if qcs else None,
        "qc_model": args.qc_model if qcs and qcs[0].qc_mode == "learned" else "rule", "images": len(qcs),
        "risk_counts": {k: risk.get(k, 0) for k in ("red", "yellow", "green")},
        "sample_counts": {k: sum(q.risk == k and q.in_review_sample for q in qcs) for k in ("red", "yellow", "green")},
        "night": sum(q.night for q in qcs),
        "tasks": {k: len(v) for k, v in tasks.items() if v},
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nXong. Kết quả ở {out}")


if __name__ == "__main__":
    main()
