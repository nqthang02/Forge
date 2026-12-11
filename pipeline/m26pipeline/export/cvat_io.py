"""Đọc file export COCO 1.0 từ CVAT và gộp nhiều file (dùng chung cho p4_measure, p5 feedback, Backend)."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from m26pipeline.types import CLASSES


def _read_coco_file(f: Path) -> dict:
    if f.suffix.lower() == ".json":
        return json.loads(f.read_text(encoding="utf-8"))
    if f.suffix.lower() == ".zip":
        with zipfile.ZipFile(f) as z:
            name = next(n for n in z.namelist() if n.endswith(".json"))
            return json.loads(z.read(name))
    raise ValueError(f"Định dạng COCO không hỗ trợ: {f}")


def load_coco(folder: Path | str) -> dict | None:
    """Đọc 1 file COCO (.json/.zip) hoặc thư mục chứa annotations*.{json,zip} export từ CVAT."""
    p = Path(folder)
    if p.is_file():
        return _read_coco_file(p)
    if p.is_dir():
        for f in sorted(p.glob("annotations*")):
            if f.suffix.lower() in {".json", ".zip"}:
                return _read_coco_file(f)
    return None


def load_coco_many(paths: list[Path | str]) -> dict:
    """Đọc và gộp nhiều file .json/.zip (hoặc thư mục chứa các file .json/.zip) thành 1 bộ COCO chuẩn 8 lớp."""
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            jsons = sorted(p.glob("*.json"))
            if jsons:
                files.extend(jsons)
            else:
                files.extend(sorted(p.glob("*.zip")))
        else:
            raise FileNotFoundError(f"Không tìm thấy đường dẫn COCO: {p}")
    if not files:
        raise FileNotFoundError(f"Không thấy file .json/.zip nào trong: {paths}")
    parts = [_read_coco_file(f) for f in files]
    return merge_coco(parts)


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
