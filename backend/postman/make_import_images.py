"""Tạo thư mục ảnh mẫu data/import/manual5 cho collection Postman (6 ảnh hợp lệ + 3 ảnh bị Cổng A loại).

Chạy trong thư mục backend:   .venv/Scripts/python postman/make_import_images.py
"""
from pathlib import Path

import numpy as np
from PIL import Image

out = Path(__file__).resolve().parents[2] / "data" / "import" / "manual5"
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(1)
for i in range(6):  # 1280x720 như BDD100K, tên trùng fixtures/coco_*.json
    Image.fromarray((rng.random((720, 1280, 3)) * 255).astype("uint8")).save(out / f"img_{i:02d}.jpg", quality=90)
Image.fromarray((rng.random((200, 300, 3)) * 255).astype("uint8")).save(out / "small.jpg")      # wrong_size
Image.new("RGB", (1280, 720), (128, 128, 128)).save(out / "flat_blurry.jpg")                  # blurry
(out / "corrupt.jpg").write_bytes(b"\xff\xd8\xff\xe0garbage")                                  # corrupt
(out / "notes.txt").write_text("không phải ảnh – bị bỏ qua", encoding="utf-8")
print("Đã tạo", out)
