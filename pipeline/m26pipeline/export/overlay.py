"""Phần 3 – việc 3.4 (C-06): vẽ mask/box lên ảnh, xuất PNG cho web."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from m26pipeline.config import REPO_ROOT
from m26pipeline.types import MaskResult
from m26pipeline.utils.rle import rle_string_to_mask

OUT_WIDTH = 640
ALPHA = 0.45


@lru_cache(maxsize=1)
def class_colors() -> dict[str, tuple[int, int, int]]:
    """Màu từng lớp lấy từ cvat/labels.json (giống màu trên CVAT)."""
    labels = json.loads((REPO_ROOT / "cvat" / "labels.json").read_text(encoding="utf-8"))
    return {lb["name"]: tuple(int(lb["color"][i : i + 2], 16) for i in (1, 3, 5)) for lb in labels}


def render_overlay(image_path: str, layers: dict[str, list[MaskResult]], out_path: str) -> str:
    """Vẽ ảnh PNG (rộng 640 px) gồm ảnh gốc + mask tô màu theo lớp (màu trong cvat/labels.json) + viền box.

    layers: {"pred": [...]} cho kết quả AI; có thể thêm {"gt": [...]} (chỉ vẽ viền trắng) khi so GT.
    Trả out_path. Backend gọi khi chạy AI, lưu vào data/outputs/<batch_id>/overlay/<tên ảnh>.png.
    """
    from PIL import Image, ImageDraw

    colors = class_colors()
    with Image.open(image_path) as im:
        base = im.convert("RGB")
    W, H = base.size
    scale = OUT_WIDTH / W if W > OUT_WIDTH else 1.0
    size = (round(W * scale), round(H * scale))
    canvas = np.asarray(base.resize(size), dtype=np.float32)

    def small(m: MaskResult) -> np.ndarray:
        full = rle_string_to_mask(m.mask.size, m.mask.counts)
        return np.asarray(Image.fromarray(full.astype(np.uint8) * 255).resize(size, Image.NEAREST)) > 127

    for m in layers.get("pred", []):
        mk = small(m)
        color = np.array(colors.get(m.label, (255, 255, 255)), dtype=np.float32)
        canvas[mk] = canvas[mk] * (1 - ALPHA) + color * ALPHA

    out = Image.fromarray(canvas.clip(0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(out)
    for m in layers.get("pred", []):
        x, y, w, h = (v * scale for v in m.bbox)
        draw.rectangle([x, y, x + w, y + h], outline=colors.get(m.label, (255, 255, 255)), width=2)
    for m in layers.get("gt", []):
        x, y, w, h = (v * scale for v in m.bbox)
        draw.rectangle([x, y, x + w, y + h], outline=(255, 255, 255), width=1)

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    out.quantize(colors=256, method=Image.Quantize.MEDIANCUT).save(out_path, optimize=True)
    return out_path
