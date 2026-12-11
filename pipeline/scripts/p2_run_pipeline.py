"""Phần 2 (C-05): chạy YOLO-World → Cổng B → SAM2 trên N ảnh, đo thời gian trên CPU.

Chạy từ thư mục pipeline/:
    .venv/Scripts/python scripts/p2_run_pipeline.py                     # 20 ảnh đầu của split experiment
    .venv/Scripts/python scripts/p2_run_pipeline.py --split gold_calib --n 50
    .venv/Scripts/python scripts/p2_run_pipeline.py --dir D:/anh --n 10

Kết quả: data/outputs/scripts/p2/<split hoặc dir>/
    results.json   mỗi ảnh: box sau Cổng B + MaskResult (mask RLE)
    summary.json   số ảnh, số object theo lớp, giây/ảnh, giây/box, số box suspect, số box đổi thành rider
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline import CLASSES, detect, qc_boxes, segment  # noqa: E402
from m26pipeline.config import OUTPUTS_DIR, SPLIT_IMAGE_DIRS, SPLITS_DIR, active_models  # noqa: E402
from m26pipeline.data.split import read_split  # noqa: E402
from m26pipeline.types import to_dict  # noqa: E402


def list_images(args) -> tuple[str, list[Path]]:
    if args.dir:
        d = Path(args.dir)
        files = sorted(p for p in d.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
        return d.name, files[: args.n]
    names = read_split(str(SPLITS_DIR), args.split)[: args.n]
    root = SPLIT_IMAGE_DIRS[args.split]
    return args.split, [root / n for n in names]


def main() -> None:
    default_model, _ = active_models()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", default="experiment")
    ap.add_argument("--dir", help="thư mục ảnh bất kỳ (thay cho --split)")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--model", default=default_model, help=f"phiên bản detector+SAM2 (mặc định: {default_model})")
    args = ap.parse_args()

    tag, files = list_images(args)
    if not files:
        sys.exit("[LỖI] Không có ảnh nào. Đã chạy p1_prepare_data.py chưa?")
    out_dir = OUTPUTS_DIR / "scripts" / "p2" / tag
    out_dir.mkdir(parents=True, exist_ok=True)

    from PIL import Image

    results, per_class = [], Counter()
    t_det = t_seg = 0.0
    n_raw = n_box = n_suspect = n_rider = 0
    for i, path in enumerate(files, 1):
        with Image.open(path) as im:
            w, h = im.size
        t = time.time()
        raw = detect(str(path), args.model, CLASSES)
        boxes = qc_boxes(raw, (h, w))
        t_det += time.time() - t
        t = time.time()
        masks = segment(str(path), boxes, sam_version=args.model)
        t_seg += time.time() - t

        n_raw += len(raw)
        n_box += len(boxes)
        n_suspect += sum(b.flag == "suspect" for b in boxes)
        n_rider += sum(1 for b in boxes if b.label == "rider") - sum(1 for b in raw if b.label == "rider")
        per_class.update(b.label for b in boxes)
        results.append({"image": path.name, "size": [h, w], "objects": to_dict(masks)})
        print(f"[{i:3d}/{len(files)}] {path.name}: {len(raw)} box thô → {len(boxes)} sau Cổng B "
              f"({t_det / i + t_seg / i:.1f}s/ảnh trung bình)")

    n = len(files)
    summary = {
        "source": tag, "model_version": args.model, "images": n,
        "boxes_raw": n_raw, "boxes_after_gate_b": n_box, "suspect": n_suspect, "renamed_to_rider": max(0, n_rider),
        "per_class": {c: per_class.get(c, 0) for c in CLASSES},
        "sec_per_image_detect": round(t_det / n, 3),
        "sec_per_image_segment": round(t_seg / n, 3),
        "sec_per_box_segment": round(t_seg / max(1, n_box), 3),
        "sec_per_image_total": round((t_det + t_seg) / n, 3),
    }
    (out_dir / "results.json").write_text(json.dumps(results), encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nXong. Kết quả ở {out_dir}")


if __name__ == "__main__":
    main()
