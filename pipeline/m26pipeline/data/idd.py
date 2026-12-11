"""IDD Segmentation (India Driving Dataset, idd.insaan.iiit.ac.in) → COCO 8 lớp M26 (mask RLE, ảnh JPEG rộng 1280).

Cấu trúc IDD (kiểu Cityscapes):
    <root>/leftImg8bit/<train|val>/<seq>/<frame>_leftImg8bit.(png|jpg)
    <root>/gtFine/<train|val>/<seq>/<frame>_gtFine_polygons.json
      {"imgHeight", "imgWidth", "objects": [{"label", "polygon": [[x, y], ...], "deleted"?}, ...]}
Polygon vẽ THEO THỨ TỰ: object sau che object trước (như Cityscapes json2instanceImg) → mask một vật = các pixel mà
SAU KHI VẼ HẾT vẫn thuộc nó. Vẽ cả lớp nền (cột, biển…) vì chúng cũng che xe/người.

Ánh xạ lớp: person→pedestrian, rider, car, truck, bus, train, motorcycle, bicycle (giữ nguyên tên). Lớp khác
(autorickshaw, caravan, trailer, vehicle fallback, animal…) BỎ (không ép vào 8 lớp). Nhãn "<lớp>group" → iscrowd=1
(vùng đông không tách được, bị loại khỏi phép tính mIoU như crowd của BDD).
Rider và motorcycle là 2 object riêng (đúng luật nhãn M26).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from m26pipeline.data.bdd100k import rle_area_bbox
from m26pipeline.types import CLASSES, category_id
from m26pipeline.utils.rle import mask_to_rle_string

IDD_TO_CLASS = {"person": "pedestrian", "rider": "rider", "car": "car", "truck": "truck", "bus": "bus",
                "train": "train", "motorcycle": "motorcycle", "bicycle": "bicycle"}
TARGET_W = 1280


def find_root(src: str | Path) -> Path:
    """Thư mục chứa gtFine/ (chấp nhận trỏ vào thư mục cha, ví dụ data/raw/idd → idd/IDD_Segmentation)."""
    src = Path(src)
    for cand in [src, *sorted(p.parent for p in src.glob("*/gtFine")), *sorted(p.parent for p in src.glob("*/*/gtFine"))]:
        if (cand / "gtFine").is_dir() and (cand / "leftImg8bit").is_dir():
            return cand
    raise FileNotFoundError(f"Không thấy gtFine/ + leftImg8bit/ trong {src} – giải nén IDD Segmentation vào đây")


def list_frames(root: Path, split: str) -> list[dict]:
    """[{"seq", "frame", "json", "image"}] của 1 split IDD (train/val), bỏ khung thiếu ảnh. Thứ tự xác định."""
    out = []
    for j in sorted((root / "gtFine" / split).rglob("*_gtFine_polygons.json")):
        frame = j.name.split("_gtFine")[0]
        img = next((p for ext in ("png", "jpg", "jpeg")
                    for p in [root / "leftImg8bit" / split / j.parent.name / f"{frame}_leftImg8bit.{ext}"] if p.is_file()), None)
        if img is not None:
            out.append({"seq": j.parent.name, "frame": frame, "json": j, "image": img})
    return out


def new_name(split: str, seq: str, frame: str) -> str:
    """Tên ảnh M26 (duy nhất, có tiền tố idd_ để p6_rounds biết lấy ảnh ở thư mục IDD)."""
    return f"idd_{'tr' if split == 'train' else split}_{seq}_{frame}.jpg"


def frame_instances(poly: dict, target_w: int = TARGET_W) -> tuple[int, int, list[dict]]:
    """Polygon IDD → (h, w sau khi thu về rộng target_w, [{"label", "rle", "area", "bbox", "iscrowd"}])."""
    from PIL import Image, ImageDraw

    H, W = int(poly["imgHeight"]), int(poly["imgWidth"])
    s = target_w / W if W > target_w else 1.0
    w, h = round(W * s), round(H * s)
    objs = [o for o in poly.get("objects", []) if not o.get("deleted") and len(o.get("polygon") or []) >= 3]
    canvas = Image.new("I", (w, h), 0)
    draw = ImageDraw.Draw(canvas)
    for k, o in enumerate(objs, 1):
        draw.polygon([(float(x) * s, float(y) * s) for x, y in o["polygon"]], fill=k)
    lab = np.asarray(canvas)
    out = []
    for k, o in enumerate(objs, 1):
        name = str(o["label"]).strip().lower()
        crowd = name.endswith("group")
        cls = IDD_TO_CLASS.get(name[:-5] if crowd else name)
        if cls is None:
            continue
        m = lab == k
        if not m.any():
            continue  # bị che hoàn toàn
        rle = mask_to_rle_string(m)
        area, bbox = rle_area_bbox(rle, h)
        out.append({"label": cls, "rle": rle, "area": int(area), "bbox": [float(v) for v in bbox], "iscrowd": int(crowd)})
    return h, w, out


def convert(frames: list[dict], split: str, images_out: Path, target_w: int = TARGET_W) -> dict:
    """Chuyển + ghi ảnh JPEG (rộng ≤ target_w) → COCO 8 lớp (segmentation = RLE nén, giống gt_coco_* của BDD)."""
    from PIL import Image

    images_out.mkdir(parents=True, exist_ok=True)
    images, anns = [], []
    for f in frames:
        h, w, inst = frame_instances(json.loads(Path(f["json"]).read_text(encoding="utf-8")), target_w)
        name = new_name(split, f["seq"], f["frame"])
        dst = images_out / name
        if not dst.exists():
            with Image.open(f["image"]) as im:
                im.convert("RGB").resize((w, h), Image.BILINEAR).save(dst, quality=92)
        iid = len(images) + 1
        images.append({"id": iid, "file_name": name, "height": h, "width": w})
        for o in inst:
            anns.append({"id": len(anns) + 1, "image_id": iid, "category_id": category_id(o["label"]),
                         "segmentation": {"size": [h, w], "counts": o["rle"]}, "area": o["area"], "bbox": o["bbox"],
                         "iscrowd": o["iscrowd"]})
    return {"images": images, "annotations": anns,
            "categories": [{"id": category_id(c), "name": c, "supercategory": ""} for c in CLASSES]}


def has_objects(poly: dict, min_area: float = 100.0) -> bool:
    """Khung có ít nhất 1 vật thuộc 8 lớp (không crowd, polygon đủ lớn) – để chọn ảnh có ích cho train/test."""
    for o in poly.get("objects", []):
        name = str(o.get("label", "")).strip().lower()
        if o.get("deleted") or name not in IDD_TO_CLASS or len(o.get("polygon") or []) < 3:
            continue
        p = np.asarray(o["polygon"], dtype=float)
        if 0.5 * abs(np.dot(p[:, 0], np.roll(p[:, 1], 1)) - np.dot(p[:, 1], np.roll(p[:, 0], 1))) >= min_area:
            return True
    return False
