"""Phần 1: chuyển nhãn BDD100K → COCO, kiểm tra ảnh, chia dữ liệu.

Chạy từ thư mục pipeline/:
    .venv/Scripts/python scripts/p1_prepare_data.py

Cần trước: giải nén BDD100K 10K vào data/raw/bdd100k/ (script tự dò thư mục con):
    .../images/10k/val/*.jpg, .../images/10k/train/*.jpg
    .../labels/ins_seg/rles/ins_seg_{val,train}.json   (hoặc .../polygons/...)

Kết quả:
    data/processed/bdd_ins_seg_{val,train}_coco.json   toàn bộ nhãn đã chuyển sang COCO
    data/processed/validation_{val,train}.json         ảnh hợp lệ / bị loại + lý do
    data/splits/{experiment,gold_calib,gold_report,train}.txt            danh sách ảnh đã chia (seed cố định)
    data/processed/gt_coco_{experiment,gold_calib,gold_report,train}.json  GT COCO của từng tập
    data/splits/summary.json                           thống kê số ảnh, số object theo lớp
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline import validate_images  # noqa: E402
from m26pipeline.config import PROCESSED_DIR, RAW_BDD_DIR, REPO_ROOT, SPLITS_DIR  # noqa: E402
from m26pipeline.data.bdd100k import bdd100k_to_coco, subset_coco  # noqa: E402
from m26pipeline.data.seg_maps import det100k_to_coco, seg_maps_to_coco  # noqa: E402
from m26pipeline.data.split import SPLIT_NAMES, make_splits  # noqa: E402
from m26pipeline.types import CLASSES  # noqa: E402

CONFIG = REPO_ROOT / "pipeline" / "configs" / "default.yaml"


def find_labels(raw: Path, part: str) -> Path | None:
    """Tìm ins_seg_<part>.json; ưu tiên bản RLE. Không có → None (dùng seg_maps dự phòng)."""
    hits = sorted(raw.rglob(f"ins_seg_{part}.json"))
    if not hits:
        return None
    for key in ("rles", "polygons"):
        for h in hits:
            if key in h.parts:
                return h
    return hits[0]


def find_images(raw: Path, part: str) -> Path:
    hits = [p for p in raw.rglob(part) if p.is_dir() and p.parent.name == "10k"]
    if not hits:
        sys.exit(f"[LỖI] Không thấy thư mục images/10k/{part} trong {raw}. Đã giải nén ảnh 10K chưa?")
    return sorted(hits)[0]


def convert_and_validate(part: str, raw: Path, cfg: dict) -> tuple[dict, list[str]]:
    labels = find_labels(raw, part)
    images = find_images(raw, part)
    t = time.time()
    out = PROCESSED_DIR / f"bdd_ins_seg_{part}_coco.json"
    if labels is not None:
        print(f"\n== {part}: nhãn ins_seg {labels.relative_to(raw)} | ảnh {images.relative_to(raw)}")
        bdd100k_to_coco(str(labels), str(images), str(out))
    else:
        seg_dir = next(iter(sorted(p for p in raw.rglob(part) if p.is_dir() and p.parent.name == "labels"
                                   and any(p.glob("*_train_id.png")))), None)
        if seg_dir is None:
            sys.exit(f"[LỖI] Không thấy ins_seg_{part}.json lẫn seg_maps labels/{part}/*_train_id.png trong {raw}")
        print(f"\n== {part}: KHÔNG có ins_seg → dùng semantic {seg_dir.relative_to(raw)} (vùng liền nhau = object)"
              f" | ảnh {images.relative_to(raw)}")
        seg_maps_to_coco(str(seg_dir), str(images), str(out))
    coco = json.loads(out.read_text(encoding="utf-8"))
    info = coco["info"]
    print(f"   COCO: {len(coco['images'])} ảnh, {len(coco['annotations'])} object ({time.time() - t:.1f}s)")
    if info.get("missing_images"):
        print(f"   [CHÚ Ý] {info['missing_images']} ảnh có nhãn nhưng không thấy file ảnh")
    if info.get("skipped_labels"):
        print(f"   Bỏ qua nhãn: {info['skipped_labels']}")

    t = time.time()
    v = cfg["validate"]
    paths = [str(images / im["file_name"]) for im in coco["images"]]
    res = validate_images(paths, min_size=(v["min_height"], v["min_width"]), blur_threshold=v["blur_threshold"])
    reasons = Counter(x["reason"] for x in res.invalid)
    print(f"   Kiểm tra ảnh: {len(res.valid)} hợp lệ, {len(res.invalid)} bị loại {dict(reasons)} ({time.time() - t:.1f}s)")
    (PROCESSED_DIR / f"validation_{part}.json").write_text(
        json.dumps({"valid": [Path(p).name for p in res.valid], "invalid": res.invalid}, indent=1),
        encoding="utf-8",
    )

    # Chỉ dùng ảnh hợp lệ VÀ có ít nhất 1 object (ảnh không có xe/người thì vô ích cho thí nghiệm)
    has_obj = {a["image_id"] for a in coco["annotations"] if not a["iscrowd"]}
    valid = {Path(p).name for p in res.valid}
    candidates = [im["file_name"] for im in coco["images"] if im["id"] in has_obj and im["file_name"] in valid]
    print(f"   Ứng viên (hợp lệ + có object): {len(candidates)}")
    return coco, candidates


def class_counts(coco: dict) -> dict[str, int]:
    c = Counter(a["category_id"] for a in coco["annotations"])
    return {name: c.get(i + 1, 0) for i, name in enumerate(CLASSES)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", default=str(RAW_BDD_DIR), help="thư mục BDD100K đã giải nén")
    args = ap.parse_args()
    raw = Path(args.raw)
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    d = cfg["data"]
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    coco_val, cand_val = convert_and_validate("val", raw, cfg)
    coco_train, cand_train = convert_and_validate("train", raw, cfg)

    # Box bộ 100K (fine-tune YOLO-World): chỉ ảnh train có box mới vào tập train
    det_dir = next(iter(sorted(p for p in raw.rglob("train") if p.is_dir() and p.parent.name == "100k")), None)
    if det_dir is not None:
        det_out = PROCESSED_DIR / "det_100k_train_coco.json"
        det100k_to_coco(str(det_dir), str(find_images(raw, "train")), str(det_out))
        det = json.loads(det_out.read_text(encoding="utf-8"))
        with_box = {im["file_name"] for im in det["images"]}
        cand_train = [n for n in cand_train if n in with_box]
        print(f"   Box 100K: {len(det['images'])} ảnh train có box, {len(det['annotations'])} box"
              f" → ứng viên train {len(cand_train)}")

    print("\n== Chia dữ liệu")
    splits = make_splits(
        cand_val, str(SPLITS_DIR), n_experiment=d["n_experiment"], n_gold=d["n_gold"], seed=d["seed"],
        train_names=cand_train, n_train=min(d["n_train"], len(cand_train)),
    )
    summary: dict = {"seed": d["seed"], "splits": {}}
    for name in SPLIT_NAMES:
        src = coco_train if name == "train" else coco_val
        sub = subset_coco(src, splits[name])
        (PROCESSED_DIR / f"gt_coco_{name}.json").write_text(json.dumps(sub), encoding="utf-8")
        counts = class_counts(sub)
        summary["splits"][name] = {"images": len(sub["images"]), "objects": len(sub["annotations"]), "per_class": counts}
        print(f"   {name:10s} {len(sub['images']):5d} ảnh  {len(sub['annotations']):6d} object  {counts}")

    # Kiểm tra an toàn: 4 tập không trùng ảnh
    sets = [set(splits[n]) for n in SPLIT_NAMES]
    assert sum(map(len, sets)) == len(set().union(*sets)), "Các tập bị trùng ảnh!"
    (SPLITS_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nXong. Danh sách ảnh ở {SPLITS_DIR}, GT COCO ở {PROCESSED_DIR}")


if __name__ == "__main__":
    main()
