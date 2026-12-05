"""Phần 1 – việc 1.1: tải trọng số model gốc (v0) về models/pretrained/ và chạy thử trên CPU.

Chạy từ thư mục pipeline/:
    .venv/Scripts/python scripts/p1_download_models.py

Tạo ra:
    models/pretrained/yolov8s-worldv2.pt        YOLO-World gốc
    models/pretrained/yolov8s-worldv2-bdd8.pt   YOLO-World đã gắn sẵn 8 lớp BDD100K (không cần CLIP khi chạy)
    models/pretrained/sam2.1_t.pt               SAM2 tiny
    models/pretrained/clip/                     mô hình chữ CLIP (chỉ dùng lúc gắn lớp), để trên ổ D
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline.config import PRETRAINED_DIR  # noqa: E402
from m26pipeline.types import CLASSES  # noqa: E402

# Tên lớp dùng làm prompt cho YOLO-World (BDD100K "pedestrian" → "person"). Thứ tự = CLASSES.
PROMPTS = ["person" if c == "pedestrian" else c for c in CLASSES]


def main() -> None:
    PRETRAINED_DIR.mkdir(parents=True, exist_ok=True)
    # YOLO_CONFIG_DIR đã được m26pipeline.config đặt sang models/ultralytics (cấu hình riêng dự án).
    # Trỏ thư mục trọng số của ultralytics vào models/pretrained → CLIP lưu ở models/pretrained/clip.
    import numpy as np
    from ultralytics import SAM, YOLOWorld, settings

    settings.update(weights_dir=str(PRETRAINED_DIR))

    img = (np.random.default_rng(0).random((720, 1280, 3)) * 255).astype("uint8")

    world_path = PRETRAINED_DIR / "yolov8s-worldv2.pt"
    print(f"== YOLO-World → {world_path}")
    world = YOLOWorld(str(world_path))  # tự tải nếu chưa có
    world.set_classes(PROMPTS)
    baked = PRETRAINED_DIR / "yolov8s-worldv2-bdd8.pt"
    world.save(str(baked))
    print(f"   Đã gắn lớp {PROMPTS} → {baked.name}")

    t = time.time()
    YOLOWorld(str(baked)).predict(img, conf=0.10, device="cpu", verbose=False)
    print(f"   Chạy thử 1 ảnh 720x1280 trên CPU: {time.time() - t:.2f}s")

    sam_path = PRETRAINED_DIR / "sam2.1_t.pt"
    print(f"== SAM2 → {sam_path}")
    sam = SAM(str(sam_path))
    t = time.time()
    res = sam.predict(img, bboxes=[[100, 100, 400, 400]], device="cpu", verbose=False)
    print(f"   Chạy thử 1 box trên CPU: {time.time() - t:.2f}s, mask {tuple(res[0].masks.data.shape)}")

    print("\nXong. Các file trong models/pretrained:")
    for p in sorted(PRETRAINED_DIR.glob("*.pt")):
        print(f"   {p.name:32s} {p.stat().st_size / 1e6:7.1f} MB")


if __name__ == "__main__":
    main()
