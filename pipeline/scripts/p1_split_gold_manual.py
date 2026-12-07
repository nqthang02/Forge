"""Chia 200 ảnh gold_manual cho 4 người gán tay, mỗi người 50 ảnh, cân số object và lớp hiếm.

Cách chia (xác định): xét ảnh theo thứ tự lớp hiếm nhất trước, rồi nhiều object trước; mỗi ảnh giao cho người
còn chỗ (< 50 ảnh) đang có ít lớp đó nhất, hòa thì ít object nhất.
Kết quả: data/outputs/gold_manual/<Tên>/images/ (50 ảnh, liên kết cứng) + <Tên>/annotations/ (để file export COCO 1.0
         từ CVAT: annotations.zip) + data/splits/gold_manual_<tên>.txt + phan_cong.json

    .venv/Scripts/python scripts/p1_split_gold_manual.py --people Thang Thao Hieu Nam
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

from m26pipeline import CLASSES  # noqa: E402
from m26pipeline.config import OUTPUTS_DIR, PROCESSED_DIR, SPLITS_DIR  # noqa: E402
from m26pipeline.data.split import read_split  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--people", nargs="+", default=["Thang", "Thao", "Hieu", "Nam"])
    a = ap.parse_args()

    names = read_split(str(SPLITS_DIR), "gold_manual")
    gt = json.loads((PROCESSED_DIR / "gt_coco_gold_manual.json").read_text(encoding="utf-8"))
    cat = {c["id"]: c["name"] for c in gt["categories"]}
    fid = {im["id"]: im["file_name"] for im in gt["images"]}
    per: dict[str, Counter] = defaultdict(Counter)
    for an in gt["annotations"]:
        if not an.get("iscrowd"):
            per[fid[an["image_id"]]][cat[an["category_id"]]] += 1

    k = len(a.people)
    cap = -(-len(names) // k)
    freq = Counter(c for f in names for c in per[f])
    rarest = {f: min((freq[c] for c in per[f]), default=10**9) for f in names}
    order = sorted(names, key=lambda f: (rarest[f], -sum(per[f].values()), f))
    groups = {p: [] for p in a.people}
    load = {p: Counter() for p in a.people}
    for f in order:
        key_cls = min(per[f], key=lambda c: freq[c]) if per[f] else None
        free = [p for p in a.people if len(groups[p]) < cap]
        p = min(free, key=lambda p: (load[p][key_cls] if key_cls else 0, sum(load[p].values()), a.people.index(p)))
        groups[p].append(f)
        load[p].update(per[f])

    src = OUTPUTS_DIR / "gold_manual" / "Tong_200_anh"
    report = {}
    for p, fs in groups.items():
        d = OUTPUTS_DIR / "gold_manual" / p / "images"
        d.mkdir(parents=True, exist_ok=True)
        (d.parent / "annotations").mkdir(exist_ok=True)
        for f in sorted(fs):
            if not (d / f).exists():
                try:
                    os.link(src / f, d / f)
                except OSError:
                    shutil.copy2(src / f, d / f)
        (SPLITS_DIR / f"gold_manual_{p.lower()}.txt").write_text("".join(f + "\n" for f in sorted(fs)), encoding="utf-8")
        report[p] = {"images": len(fs), "objects": sum(load[p].values()), "per_class": {c: load[p][c] for c in CLASSES}}
    (OUTPUTS_DIR / "gold_manual" / "phan_cong.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
