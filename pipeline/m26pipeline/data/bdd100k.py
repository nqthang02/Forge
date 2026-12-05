"""Phần 1 – việc 1.2: chuyển nhãn instance segmentation BDD100K sang COCO (gt_coco.json).

Đầu vào: file nhãn BDD100K định dạng Scalabel, vd `labels/ins_seg/rles/ins_seg_val.json`
(mỗi object có `rle`) hoặc `labels/ins_seg/polygons/ins_seg_val.json` (mỗi object có `poly2d`).
Đầu ra: COCO chuẩn, mask là RLE nén `{"size": [h, w], "counts": "..."}`, category_id theo CLASSES.

- Chỉ giữ 8 lớp trong CLASSES; lớp khác bị bỏ và được đếm trong `info.skipped_labels`.
- Ảnh không có trong `images_dir` bị bỏ, đếm trong `info.missing_images`.
- Ảnh không có object nào vẫn được giữ (annotations rỗng).
- object có thuộc tính `crowd` → `iscrowd = 1`.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from m26pipeline.types import CLASSES, category_id
from m26pipeline.utils.rle import counts_to_string, mask_to_rle_string, string_to_counts


def bdd100k_to_coco(labels_path: str, images_dir: str, out_path: str) -> str:
    """Chuyển 1 file nhãn BDD100K → 1 file COCO. Trả về đường dẫn file COCO."""
    frames = _load_frames(Path(labels_path))
    images_dir_p = Path(images_dir)

    images: list[dict] = []
    annotations: list[dict] = []
    skipped = Counter()
    missing = 0
    ann_id = 1

    for frame in sorted(frames, key=lambda f: f["name"]):
        name = frame["name"]
        img_path = images_dir_p / name
        if not img_path.is_file():
            missing += 1
            continue
        with Image.open(img_path) as im:  # chỉ đọc header, nhanh
            width, height = im.size
        image_id = len(images) + 1
        images.append({"id": image_id, "file_name": name, "height": height, "width": width})

        for lab in frame.get("labels") or []:
            cat = lab.get("category")
            if cat not in CLASSES:
                skipped[str(cat)] += 1
                continue
            seg = _label_to_rle(lab, height, width)
            if seg is None:
                skipped["no_mask"] += 1
                continue
            area, bbox = rle_area_bbox(seg["counts"], height)
            if area == 0:
                skipped["empty_mask"] += 1
                continue
            attrs = lab.get("attributes") or {}
            annotations.append({
                "id": ann_id,
                "image_id": image_id,
                "category_id": category_id(cat),
                "segmentation": seg,
                "area": area,
                "bbox": bbox,
                "iscrowd": 1 if attrs.get("crowd") else 0,
                "bdd_id": str(lab.get("id", "")),
            })
            ann_id += 1

    coco = {
        "info": {
            "description": "BDD100K instance segmentation → COCO (M26)",
            "source_labels": Path(labels_path).name,
            "missing_images": missing,
            "skipped_labels": dict(skipped),
        },
        "images": images,
        "annotations": annotations,
        "categories": [{"id": category_id(c), "name": c, "supercategory": "object"} for c in CLASSES],
    }
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(coco), encoding="utf-8")
    return str(out)


def subset_coco(coco: dict, file_names: list[str]) -> dict:
    """Lấy tập con COCO theo danh sách tên ảnh (giữ nguyên id ảnh và id nhãn)."""
    keep = set(file_names)
    images = [im for im in coco["images"] if im["file_name"] in keep]
    ids = {im["id"] for im in images}
    return {
        **coco,
        "images": images,
        "annotations": [a for a in coco["annotations"] if a["image_id"] in ids],
    }


def rle_area_bbox(counts_str: str, height: int) -> tuple[int, list[float]]:
    """Diện tích và bbox [x, y, w, h] từ chuỗi RLE, không cần giải nén cả mask.

    RLE duyệt theo cột: pixel thứ i nằm ở cột i // h, hàng i % h. Kết quả giống pycocotools.toBbox.
    """
    counts = string_to_counts(counts_str)
    pos = 0
    area = 0
    xmin = ymin = 10**9
    xmax = ymax = -1
    for i, n in enumerate(counts):
        if i % 2 == 1 and n > 0:
            s, e = pos, pos + n - 1  # đoạn pixel 1, gồm cả 2 đầu
            area += n
            c0, c1 = s // height, e // height
            xmin, xmax = min(xmin, c0), max(xmax, c1)
            if c0 == c1:
                ymin, ymax = min(ymin, s % height), max(ymax, e % height)
            else:  # đoạn tràn qua cột kế tiếp → phủ đủ chiều cao
                ymin, ymax = 0, height - 1
        pos += n
    if area == 0:
        return 0, [0.0, 0.0, 0.0, 0.0]
    return area, [float(xmin), float(ymin), float(xmax - xmin + 1), float(ymax - ymin + 1)]


def _load_frames(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):  # Scalabel dạng {"frames": [...], "config": ...}
        data = data.get("frames", [])
    return data


def _label_to_rle(lab: dict, height: int, width: int) -> dict | None:
    rle = lab.get("rle")
    if rle and rle.get("counts"):
        size = [int(v) for v in rle.get("size", [height, width])]
        if size != [height, width]:
            raise ValueError(f"Kích thước RLE {size} khác kích thước ảnh {[height, width]}")
        counts = rle["counts"]
        if isinstance(counts, list):  # RLE chưa nén → nén lại
            counts = counts_to_string(counts)
        return {"size": size, "counts": counts}
    polys = lab.get("poly2d")
    if polys:
        mask = Image.new("L", (width, height), 0)
        draw = ImageDraw.Draw(mask)
        for poly in polys:
            pts = [(float(x), float(y)) for x, y in poly["vertices"]]
            if len(pts) >= 3:
                draw.polygon(pts, fill=1)  # điểm Bezier (C) xấp xỉ bằng đường thẳng
        return {"size": [height, width], "counts": mask_to_rle_string(np.asarray(mask, dtype=bool))}
    return None
