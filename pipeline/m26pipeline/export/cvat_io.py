"""Đọc file export COCO 1.0 từ CVAT và gộp nhiều file (dùng chung cho p4_measure, p5 feedback, Backend)."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from m26pipeline.types import CLASSES


def load_coco(folder: Path) -> dict | None:
    """annotations.json hoặc zip export COCO 1.0 của CVAT (annotations/instances_default.json)."""
    for f in sorted(folder.glob("annotations*")):
        if f.suffix == ".json":
            return json.loads(f.read_text(encoding="utf-8"))
        if f.suffix == ".zip":
            with zipfile.ZipFile(f) as z:
                name = next(n for n in z.namelist() if n.endswith(".json"))
                return json.loads(z.read(name))
    return None


def merge_coco(parts: list[dict]) -> dict:
    """Gộp nhiều file COCO; lớp ghép theo TÊN, ảnh trùng tên chỉ lấy lần đầu."""
    out = {"images": [], "annotations": [], "categories": [{"id": i + 1, "name": c} for i, c in enumerate(CLASSES)]}
    cid = {c: i + 1 for i, c in enumerate(CLASSES)}
    seen = set()
    for part in parts:
        names = {c["id"]: c["name"] for c in part.get("categories", [])}
        remap = {}
        for im in part.get("images", []):
            fn = Path(im["file_name"]).name
            if fn in seen:
                continue
            seen.add(fn)
            remap[im["id"]] = len(out["images"]) + 1
            out["images"].append({**im, "id": remap[im["id"]], "file_name": fn})
        for a in part.get("annotations", []):
            if a["image_id"] in remap and names.get(a["category_id"]) in cid:
                out["annotations"].append({**a, "id": len(out["annotations"]) + 1, "image_id": remap[a["image_id"]],
                                           "category_id": cid[names[a["category_id"]]]})
    return out
