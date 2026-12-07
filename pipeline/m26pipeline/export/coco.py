"""Phần 3 – việc 3.1 (C-06): xuất kết quả sang COCO 1.0 (mask RLE) để import vào CVAT."""
from __future__ import annotations

from m26pipeline.data.bdd100k import rle_area_bbox
from m26pipeline.types import ImageQC


def to_coco(
    results: list[ImageQC],
    image_files: dict[str, str],
    classes: list[str],
    image_sizes: dict[str, tuple[int, int]] | None = None,
) -> dict:
    """COCO 1.0 (mask RLE) để import vào CVAT 2.76.

    image_files: {image_id: tên file trong task CVAT}. `file_name` trong COCO phải khớp đúng tên
    ảnh đã upload lên task, nếu không CVAT bỏ qua nhãn. Ảnh không có trong image_files bị bỏ qua.
    image_sizes: (tùy chọn) {image_id: (height, width)} cho ảnh không có object nào.
    Mỗi annotation kèm "score" và "p_wrong" (CVAT bỏ qua, dùng khi phân tích).
    """
    cat_id = {c: i + 1 for i, c in enumerate(classes)}
    coco = {
        "info": {"description": "M26 SAM2 Assisted Segmentation – nhãn gợi ý của AI"},
        "licenses": [],
        "categories": [{"id": i, "name": c, "supercategory": ""} for c, i in cat_id.items()],
        "images": [],
        "annotations": [],
    }
    sizes = image_sizes or {}
    ann_id = 0
    for img_id, r in enumerate(results, 1):
        if r.image_id not in image_files:
            continue
        if r.objects:
            h, w = r.objects[0].mask.size
        else:
            h, w = sizes.get(r.image_id, (0, 0))
        coco["images"].append({"id": img_id, "file_name": image_files[r.image_id], "height": int(h), "width": int(w)})
        for m in r.objects:
            if m.label not in cat_id:
                continue
            area, bbox = rle_area_bbox(m.mask.counts, m.mask.size[0])
            if area == 0:
                continue
            ann_id += 1
            coco["annotations"].append({
                "id": ann_id, "image_id": img_id, "category_id": cat_id[m.label],
                "segmentation": {"size": list(m.mask.size), "counts": m.mask.counts},
                "area": area, "bbox": bbox, "iscrowd": 0,
                "score": round(m.score, 4), "p_wrong": None if m.p_wrong is None else round(m.p_wrong, 4),
            })
    return coco
