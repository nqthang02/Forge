"""Mã hóa / giải mã COCO RLE nén, thuần Python (tương thích pycocotools).

Mask duyệt theo cột (column-major); đoạn đầu tiên luôn là số pixel 0.
"""
from __future__ import annotations

import numpy as np


def counts_to_string(counts: list[int]) -> str:
    """Danh sách độ dài các đoạn → chuỗi RLE nén."""
    out: list[str] = []
    for i, x in enumerate(counts):
        x = int(x)
        if i > 2:
            x -= int(counts[i - 2])
        more = True
        while more:
            c = x & 0x1F
            x >>= 5
            more = (x != -1) if (c & 0x10) else (x != 0)
            if more:
                c |= 0x20
            out.append(chr(c + 48))
    return "".join(out)


def string_to_counts(s: str) -> list[int]:
    """Chuỗi RLE nén → danh sách độ dài các đoạn."""
    counts: list[int] = []
    p = 0
    while p < len(s):
        x = 0
        k = 0
        more = True
        while more:
            c = ord(s[p]) - 48
            x |= (c & 0x1F) << (5 * k)
            more = bool(c & 0x20)
            p += 1
            k += 1
            if not more and (c & 0x10):
                x |= -1 << (5 * k)
        if len(counts) > 2:
            x += counts[-2]
        counts.append(x)
    return counts


def mask_to_rle_string(mask: np.ndarray) -> str:
    """Mask nhị phân (H, W) → chuỗi RLE nén."""
    flat = np.asarray(mask, dtype=bool).flatten(order="F").astype(np.int8)
    if flat.size == 0:
        return counts_to_string([0])
    changes = np.flatnonzero(np.diff(flat)) + 1
    bounds = np.concatenate([[0], changes, [flat.size]])
    lengths = np.diff(bounds).tolist()
    if flat[0] == 1:
        lengths = [0] + lengths
    return counts_to_string(lengths)


def rle_string_to_mask(size: list[int], s: str) -> np.ndarray:
    """Chuỗi RLE nén → mask nhị phân (H, W)."""
    h, w = int(size[0]), int(size[1])
    flat = np.zeros(h * w, dtype=bool)
    pos = 0
    val = False
    for n in string_to_counts(s):
        if val:
            flat[pos : pos + n] = True
        pos += n
        val = not val
    return flat.reshape((h, w), order="F")


def rle_area(s: str) -> int:
    """Số pixel thuộc mask."""
    return int(sum(string_to_counts(s)[1::2]))
