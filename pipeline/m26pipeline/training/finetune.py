"""Phần 5 – việc 5.3 (C-12): fine-tune YOLO-World trên tập train (box) → model v1. Chạy trên Kaggle GPU.

Đầu vào: COCO có bbox (vd data/processed/det_100k_train_coco.json lọc theo split train, hoặc COCO nhãn đã sửa).
Chuyển sang định dạng YOLO (labels/*.txt: lớp cx cy w h chuẩn hóa) rồi gọi ultralytics.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from m26pipeline.config import load_config
from m26pipeline.types import CLASSES


def coco_to_yolo(coco: dict, images_dir: str, out_dir: str, val_ratio: float = 0.1, seed: int = 42) -> str:
    """COCO (bbox) → thư mục YOLO {images,labels}/{train,val} + data.yaml. Trả đường dẫn data.yaml."""
    import random

    import yaml

    out = Path(out_dir)
    names = {c["id"]: c["name"] for c in coco["categories"]}
    cls_idx = {c: i for i, c in enumerate(CLASSES)}
    by_img: dict[int, list] = {}
    for a in coco["annotations"]:
        if not a.get("iscrowd") and names.get(a["category_id"]) in cls_idx:
            by_img.setdefault(a["image_id"], []).append(a)
    imgs = [im for im in coco["images"] if im["id"] in by_img]
    rng = random.Random(seed)
    rng.shuffle(imgs)
    n_val = max(1, int(len(imgs) * val_ratio))
    for part, items in (("val", imgs[:n_val]), ("train", imgs[n_val:])):
        (out / "images" / part).mkdir(parents=True, exist_ok=True)
        (out / "labels" / part).mkdir(parents=True, exist_ok=True)
        for im in items:
            src = Path(images_dir) / im["file_name"]
            dst = out / "images" / part / im["file_name"]
            if not dst.exists():
                try:
                    os.link(src, dst)  # liên kết cứng: không tốn thêm dung lượng
                except OSError:
                    shutil.copy2(src, dst)
            w, h = float(im["width"]), float(im["height"])
            lines = []
            for a in by_img[im["id"]]:
                x, y, bw, bh = a["bbox"]
                lines.append(f"{cls_idx[names[a['category_id']]]} {(x + bw / 2) / w:.6f} {(y + bh / 2) / h:.6f} "
                             f"{bw / w:.6f} {bh / h:.6f}")
            (out / "labels" / part / (Path(im["file_name"]).stem + ".txt")).write_text("\n".join(lines), encoding="utf-8")
    data_yaml = out / "data.yaml"
    data_yaml.write_text(yaml.safe_dump({"path": str(out.resolve()), "train": "images/train", "val": "images/val",
                                         # cùng prompt văn bản với v0 ("person" thay cho "pedestrian") → v0/v1 chỉ khác trọng số
                                         "names": {i: ("person" if c == "pedestrian" else c) for i, c in enumerate(CLASSES)}},
                                        allow_unicode=True),
                         encoding="utf-8")
    return str(data_yaml)


def finetune(train_coco_path: str, base_version: str, out_dir: str, images_dir: str | None = None,
             epochs: int = 30, imgsz: int = 640, batch: int = 16, **train_kw) -> str:
    """Fine-tune YOLO-World từ base_version ("v0" …) trên COCO bbox → trả đường dẫn best.pt.

    images_dir: thư mục ảnh của COCO (mặc định ảnh train BDD100K 10K). Nên chạy trên GPU (runtime.device=cuda).
    Sau khi xong: chép best.pt thành models/finetuned/v1.pt rồi đánh giá bằng evaluate_gold("v1").
    """
    from ultralytics import YOLOWorld

    from m26pipeline.config import SPLIT_IMAGE_DIRS
    from m26pipeline.detection.detect import model_path

    coco = json.loads(Path(train_coco_path).read_text(encoding="utf-8"))
    data_yaml = coco_to_yolo(coco, images_dir or str(SPLIT_IMAGE_DIRS["train"]), str(Path(out_dir) / "dataset"))
    model = YOLOWorld(str(model_path(base_version)))
    model.set_classes(["person" if c == "pedestrian" else c for c in CLASSES])
    res = model.train(data=data_yaml, epochs=epochs, imgsz=imgsz, batch=batch,
                      device=load_config()["runtime"]["device"], project=str(Path(out_dir)), name="train",
                      exist_ok=True, seed=42, verbose=False, **train_kw)  # train_kw: optimizer, lr0… (học tiếp)
    best = Path(res.save_dir) / "weights" / "best.pt"
    return str(best)
