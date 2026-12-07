"""Chọn 200 ảnh ĐỦ 8 LỚP để gán tay làm test vàng (gold_manual).

Nguồn: ảnh val CHƯA thuộc experiment / gold_calib / gold_report / train (không rò, không đụng tập đã hiệu chỉnh),
đã qua Cổng A, có ≥ 1 object. Cách chọn (xác định, seed cố định):
  1. Lấy mọi ảnh có lớp hiếm (train, rider, motorcycle, bicycle) – tối đa max_objects object/ảnh trừ khi có lớp hiếm.
  2. Thêm tham lam: mỗi lượt chọn ảnh bù nhiều nhất cho lớp còn thiếu so với chỉ tiêu (số ảnh có lớp đó).
  3. Giữ tỉ lệ ảnh đêm gần tỉ lệ của val.
Kết quả: data/splits/gold_manual.txt, data/processed/gt_coco_gold_manual.json (GT BDD để so với nhãn gán tay),
         data/outputs/gold_manual/Tong_200_anh/ (liên kết cứng, upload thẳng lên CVAT), data/outputs/gold_manual/summary.json

    .venv/Scripts/python scripts/p1_select_gold_manual.py --n 200
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline import CLASSES, load_config  # noqa: E402
from m26pipeline.config import OUTPUTS_DIR, PROCESSED_DIR, SPLIT_IMAGE_DIRS, SPLITS_DIR  # noqa: E402
from m26pipeline.data.split import read_split  # noqa: E402
from m26pipeline.qc.qc_masks import _unit_hash, is_night  # noqa: E402

RARE = ("train", "rider", "motorcycle", "bicycle")
# chỉ tiêu số ẢNH có lớp đó (lớp hiếm: lấy hết những gì có)
TARGET = {"pedestrian": 110, "truck": 90, "bus": 70, "car": 150}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--max-objects", type=int, default=20, help="bỏ ảnh quá đông (khó gán tay), trừ ảnh có lớp hiếm")
    a = ap.parse_args()

    used = set()
    for s in ("experiment", "gold_calib", "gold_report", "train"):
        used |= set(read_split(str(SPLITS_DIR), s))
    val = json.loads((PROCESSED_DIR / "bdd_ins_seg_val_coco.json").read_text(encoding="utf-8"))
    valid = set(json.loads((PROCESSED_DIR / "validation_val.json").read_text(encoding="utf-8"))["valid"])
    names = {c["id"]: c["name"] for c in val["categories"]}
    per: dict[int, Counter] = defaultdict(Counter)
    for an in val["annotations"]:
        if not an.get("iscrowd"):
            per[an["image_id"]][names[an["category_id"]]] += 1
    root = SPLIT_IMAGE_DIRS["gold_report"]
    bright = float(load_config()["qc_masks"]["night_brightness"])

    pool = {}
    for im in val["images"]:
        f, cnt = im["file_name"], per[im["id"]]
        if f in used or f not in valid or not cnt:
            continue
        if sum(cnt.values()) > a.max_objects and not any(cnt[r] for r in RARE):
            continue
        pool[f] = cnt
    night = {f: is_night(str(root / f), bright) for f in pool}
    night_ratio = sum(night.values()) / max(1, len(night))

    chosen = [f for f in sorted(pool, key=_unit_hash) if any(pool[f][r] for r in RARE)][: a.n]
    have = Counter(c for f in chosen for c in pool[f])
    while len(chosen) < a.n:
        n_night = sum(night[f] for f in chosen)
        want_night = n_night < night_ratio * (len(chosen) + 1)
        best, best_gain = None, -1.0
        for f in sorted(set(pool) - set(chosen), key=_unit_hash):
            gain = sum(1 for c in pool[f] if have[c] < TARGET.get(c, 0)) + (0.5 if night[f] == want_night else 0)
            if gain > best_gain:
                best, best_gain = f, gain
        if best is None:
            break
        chosen.append(best)
        have.update(pool[best].keys())
    chosen.sort()

    (SPLITS_DIR / "gold_manual.txt").write_text("".join(f + "\n" for f in chosen), encoding="utf-8")
    keep = {im["id"] for im in val["images"] if im["file_name"] in set(chosen)}
    gt = {**val, "images": [im for im in val["images"] if im["id"] in keep],
          "annotations": [x for x in val["annotations"] if x["image_id"] in keep]}
    (PROCESSED_DIR / "gt_coco_gold_manual.json").write_text(json.dumps(gt), encoding="utf-8")
    out = OUTPUTS_DIR / "gold_manual" / "Tong_200_anh"
    out.mkdir(parents=True, exist_ok=True)
    for f in chosen:
        if not (out / f).exists():
            try:
                os.link(root / f, out / f)
            except OSError:
                shutil.copy2(root / f, out / f)
    objs = sum((pool[f] for f in chosen), Counter())
    summary = {"images": len(chosen), "night_images": sum(night[f] for f in chosen),
               "images_with_class": {c: sum(1 for f in chosen if pool[f][c]) for c in CLASSES},
               "objects": {c: objs[c] for c in CLASSES}, "total_objects": sum(objs.values()),
               "source": "val, ngoài experiment/gold_calib/gold_report/train, đã qua Cổng A"}
    (OUTPUTS_DIR / "gold_manual" / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nẢnh để upload CVAT: {out}")


if __name__ == "__main__":
    main()
