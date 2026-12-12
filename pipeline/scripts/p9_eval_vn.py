"""Chấm so sánh các phiên bản model (v0, v12, v13…) trên bộ ảnh đường phố Việt Nam (gán tay CVAT).

Đầu vào:
  - --images : thư mục chứa ảnh Việt Nam (tự quét đệ quy các thư mục con Hiếu/Nam/Thảo/Thắng)
  - --gt     : 1 hoặc nhiều file COCO 1.0 (.json/.zip) hoặc thư mục chứa nhiều file JSON (tự gộp)
  - --models : danh sách phiên bản cần so sánh (mặc định: v0 và active_models())
  - --qc     : model QC đi kèm (tùy chọn, vd qc-12 hoặc qc-13)
  - --imgsz  : độ phân giải suy luận tùy chọn (vd 640, 960, 1280; mặc định theo configs/default.yaml)
  - --class-conf : file JSON chứa ngưỡng conf riêng 8 lớp (tùy chọn)
  - --export-merged-gt : lưu bộ GT đã gộp & kiểm tra khớp ảnh/kích thước ra file JSON (tùy chọn)
  - --merge-rider : chế độ tùy chọn gộp mask `rider` tiếp giáp/chồng lên `motorcycle`/`bicycle`
  - --tiling : bật thử lưới 2×2 chồng mép 20% trong detect()

Ví dụ chạy (từ thư mục pipeline/):
    python scripts/p9_eval_vn.py --images "../data/Test_VietNam/raw" --gt "../data/Test_VietNam/leabed data" --models v0 v12 --imgsz 960
    python scripts/p9_eval_vn.py --images "../data/Test_VietNam/raw" --gt "../data/Test_VietNam/leabed data" --export-merged-gt "../data/Test_VietNam/gt_vn_150_merged.json" --audit-only
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline import CLASSES, compute_miou, detect, load_config, qc_boxes, qc_masks, segment, to_coco  # noqa: E402
from m26pipeline.config import REPO_ROOT, active_models  # noqa: E402
from m26pipeline.export.cvat_io import load_coco_many  # noqa: E402
from m26pipeline.metrics.miou import _decode, is_crowd, per_image_iou  # noqa: E402
from m26pipeline.types import Box, ImageQC  # noqa: E402
from m26pipeline.utils.rle import mask_to_rle_string  # noqa: E402

HARD = ["bicycle", "motorcycle", "rider", "train", "truck"]
IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def index_images_recursive(img_dir: Path) -> tuple[dict[str, Path], list[str]]:
    """Quét đệ quy thư mục ảnh (hỗ trợ chia theo người Hiếu/Nam/Thảo/Thắng), cảnh báo nếu trùng tên file."""
    found: dict[str, Path] = {}
    dups: list[str] = []
    for p in sorted(img_dir.rglob("*")):
        if p.is_file() and p.suffix.lower() in IMG_EXTS:
            if p.name in found:
                dups.append(p.name)
            else:
                found[p.name] = p
    return found, dups


def audit_alignment(gt: dict, img_paths: dict[str, Path]) -> dict:
    """Kiểm tra khớp tên ảnh, kích thước (w, h), EXIF xoay, bbox vượt biên và kích thước RLE."""
    from PIL import Image

    im_by_id = {im["id"]: im for im in gt["images"]}
    size_mismatch, exif_rot, oob_bbox, rle_size_mismatch, crowd_anns, valid_anns = 0, 0, 0, 0, 0, 0
    for im in gt["images"]:
        p = img_paths.get(im["file_name"])
        if not p:
            continue
        with Image.open(p) as pil:
            w, h = pil.size
            exif = pil.getexif()
            if exif and exif.get(274, 1) != 1:
                exif_rot += 1
        if (w, h) != (int(im["width"]), int(im["height"])):
            size_mismatch += 1
    for an in gt["annotations"]:
        im = im_by_id[an["image_id"]]
        h, w = int(im["height"]), int(im["width"])
        if is_crowd(an):
            crowd_anns += 1
        else:
            valid_anns += 1
        x, y, bw, bh = an["bbox"]
        if x < -1 or y < -1 or x + bw > w + 2 or y + bh > h + 2 or bw <= 0 or bh <= 0:
            oob_bbox += 1
        seg = an.get("segmentation")
        if isinstance(seg, dict) and list(seg.get("size", [])) != [h, w]:
            rle_size_mismatch += 1
    return {
        "images_gt": len(gt["images"]),
        "images_matched": sum(1 for im in gt["images"] if im["file_name"] in img_paths),
        "valid_annotations": valid_anns,
        "crowd_annotations": crowd_anns,
        "size_mismatch": size_mismatch,
        "exif_rotated": exif_rot,
        "oob_bbox": oob_bbox,
        "rle_size_mismatch": rle_size_mismatch,
    }


def merge_rider_coco(coco: dict) -> dict:
    """Gộp mỗi mask `rider` chồng/tiếp giáp (giãn 3 px) vào `motorcycle`/`bicycle` gần nhất trong cùng ảnh.

    Nếu một `rider` không chạm xe nào thì giữ nguyên lớp `rider`.
    """
    import cv2
    from pycocotools import mask as mu

    cat_name = {c["id"]: c["name"] for c in coco["categories"]}
    im_hw = {im["id"]: (int(im["height"]), int(im["width"])) for im in coco["images"]}
    by_img: dict[int, list[dict]] = {}
    for an in coco["annotations"]:
        by_img.setdefault(an["image_id"], []).append(an)

    kernel = np.ones((7, 7), np.uint8)
    new_anns = []
    for iid, anns in by_img.items():
        h, w = im_hw[iid]
        riders, vehs, others = [], [], []
        for an in anns:
            lb = cat_name.get(an["category_id"], "")
            if is_crowd(an):
                others.append(an)
            elif lb == "rider":
                riders.append(an)
            elif lb in ("motorcycle", "bicycle"):
                vehs.append(an)
            else:
                others.append(an)
        if not riders or not vehs:
            new_anns.extend(anns)
            continue
        vmasks = [_decode(v["segmentation"], h, w).astype(bool) for v in vehs]
        vdil = [cv2.dilate(m.astype(np.uint8), kernel).astype(bool) for m in vmasks]
        kept_riders = []
        for r in riders:
            rm = _decode(r["segmentation"], h, w).astype(bool)
            best_i, best_ov = -1, 0
            for i, vd in enumerate(vdil):
                ov = int((rm & vd).sum())
                if ov > best_ov:
                    best_i, best_ov = i, ov
            if best_i >= 0:
                vmasks[best_i] = vmasks[best_i] | rm
            else:
                kept_riders.append(r)
        new_anns.extend(others)
        new_anns.extend(kept_riders)
        for v, vm in zip(vehs, vmasks):
            rle = mu.encode(np.asfortranarray(vm.astype(np.uint8)))
            new_anns.append({
                **v,
                "segmentation": {"size": [h, w], "counts": mask_to_rle_string(vm)},
                "area": int(mu.area(rle)),
                "bbox": [float(x) for x in mu.toBbox(rle)],
            })
    for idx, an in enumerate(new_anns, 1):
        an["id"] = idx
    return {**coco, "annotations": new_anns}


def oracle_miou(gt: dict, img_paths: dict[str, Path], ver: str) -> float:
    names = {c["id"]: c["name"] for c in gt["categories"]}
    by: dict[int, list] = {}
    for an in gt["annotations"]:
        if not is_crowd(an):
            by.setdefault(an["image_id"], []).append(an)
    qcs, sizes = [], {}
    for im in gt["images"]:
        fn = im["file_name"]
        p = img_paths.get(fn)
        if not p:
            continue
        boxes = [Box(names[an["category_id"]], list(map(float, an["bbox"])), 1.0)
                 for an in by.get(im["id"], []) if names.get(an["category_id"]) in CLASSES]
        masks = segment(str(p), boxes, sam_version=ver)
        qcs.append(ImageQC(fn, "green", 1.0, masks))
        sizes[fn] = (int(im["height"]), int(im["width"]))
    pred = to_coco(qcs, {q.image_id: q.image_id for q in qcs}, CLASSES, sizes)
    return round(compute_miou(pred, gt).miou, 4)


def eval_version(
    ver: str,
    gt: dict,
    img_paths: dict[str, Path],
    qc_model: str | None,
    merge_rider: bool,
    use_tiling: bool,
    imgsz: int | None = None,
    class_conf: dict[str, float] | None = None,
) -> dict:
    from PIL import Image
    import m26pipeline.config as mcfg

    cfg = load_config()
    old_load = mcfg.load_config
    if use_tiling:
        patched = {**cfg, "detect": {**cfg["detect"], "tiling": True}}
        mcfg.load_config = lambda: patched
    try:
        t0 = time.time()
        qcs, sizes = [], {}
        thr = cfg["qc_masks"]
        for i, im in enumerate(gt["images"], 1):
            fn = im["file_name"]
            p = img_paths.get(fn)
            if not p:
                continue
            with Image.open(p) as pil:
                w, h = pil.size
            boxes = qc_boxes(detect(str(p), ver, CLASSES, imgsz=imgsz, class_conf=class_conf), (h, w))
            masks = segment(str(p), boxes, sam_version=ver)
            if qc_model:
                q = qc_masks(fn, masks, boxes, thr, qc_model=qc_model, image_path=str(p))
            else:
                q = ImageQC(fn, "green", 1.0, masks)
            qcs.append(q)
            sizes[fn] = (h, w)
            if i % 25 == 0 or i == len(gt["images"]):
                print(f"  [{ver}] {i}/{len(gt['images'])} ảnh ({round(time.time() - t0, 1)}s)", flush=True)
        pred = to_coco(qcs, {q.image_id: q.image_id for q in qcs}, CLASSES, sizes)
        gt_eval = merge_rider_coco(gt) if merge_rider else gt
        pred_eval = merge_rider_coco(pred) if merge_rider else pred
        res = compute_miou(pred_eval, gt_eval)
        pc = {c: round(res.per_class.get(c, 0.0), 4) for c in CLASSES}
        hard_cls = [c for c in HARD if not (merge_rider and c == "rider")]
        row = {
            "version": ver,
            "imgsz": imgsz or cfg["detect"].get("imgsz"),
            "class_conf": class_conf or {},
            "images": len(qcs),
            "sec_per_image": round((time.time() - t0) / max(1, len(qcs)), 2),
            "miou": round(res.miou, 4),
            "hard_miou": round(float(np.mean([pc[c] for c in hard_cls])), 4),
            "sam_oracle_miou": oracle_miou(gt, img_paths, ver) if not merge_rider else None,
            "per_class": pc,
        }
        if qc_model:
            im_iou = {n: float(np.mean(list(d.values()))) for n, d in per_image_iou(pred_eval, gt_eval).items() if d}
            risk_stat = {}
            for rk in ("red", "yellow", "green"):
                ns = [q.image_id for q in qcs if q.risk == rk]
                vals = [im_iou[n] for n in ns if n in im_iou]
                risk_stat[rk] = {"images": len(ns), "pct": round(100 * len(ns) / max(1, len(qcs)), 1),
                                 "miou": round(float(np.mean(vals)), 4) if vals else None}
            row["qc_model"] = qc_model
            row["risk"] = risk_stat
        return row
    finally:
        mcfg.load_config = old_load


def main() -> None:
    act_det, act_qc = active_models()
    default_models = ["v0", act_det] if act_det != "v0" else ["v0"]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--images", required=True, help="thư mục ảnh Việt Nam (tự quét đệ quy thư mục con)")
    ap.add_argument("--gt", nargs="+", required=True, help="1+ file COCO (.json/.zip) hoặc thư mục chứa nhiều JSON")
    ap.add_argument("--models", nargs="+", default=default_models, help=f"các phiên bản cần so sánh (mặc định: {' '.join(default_models)})")
    ap.add_argument("--qc", default=act_qc or "", help=f"tên model QC (mặc định: {act_qc or 'không dùng'})")
    ap.add_argument("--imgsz", type=int, default=0, help="độ phân giải suy luận tùy chọn (vd 640, 960, 1280; 0 = theo config)")
    ap.add_argument("--class-conf", default="", help="file JSON ngưỡng conf riêng 8 lớp (tùy chọn)")
    ap.add_argument("--export-merged-gt", default="", help="lưu file COCO đã gộp ra đường dẫn này")
    ap.add_argument("--audit-only", action="store_true", help="chỉ gộp và kiểm tra khớp ảnh/tọa độ, không chạy model")
    ap.add_argument("--merge-rider", action="store_true", help="gộp rider vào motorcycle/bicycle khi chấm")
    ap.add_argument("--tiling", action="store_true", help="bật detect.tiling (lưới 2×2 cho vật nhỏ)")
    ap.add_argument("--out", default="", help="thư mục lưu kết quả (mặc định experiments/results/vn_eval)")
    a = ap.parse_args()

    gt = load_coco_many(a.gt)
    img_dir = Path(a.images)
    all_raw, dups = index_images_recursive(img_dir)
    if dups:
        print(f"Cảnh báo: có {len(dups)} tên file ảnh trùng trong {img_dir}: {dups[:5]}")
    img_paths = {im["file_name"]: all_raw[im["file_name"]] for im in gt["images"] if im["file_name"] in all_raw}
    missing = len(gt["images"]) - len(img_paths)
    if missing:
        print(f"Cảnh báo: thiếu {missing}/{len(gt['images'])} file ảnh trong {img_dir}")
    assert img_paths, f"Không tìm thấy ảnh nào khớp GT trong {img_dir}"

    audit = audit_alignment(gt, img_paths)
    print("Kiểm tra khớp dữ liệu VN:", json.dumps(audit, ensure_ascii=False))
    if audit["size_mismatch"] or audit["rle_size_mismatch"] or audit["oob_bbox"]:
        raise SystemExit(f"LỖI LỆCH TỌA ĐỘ/KÍCH THƯỚC TRONG GT: {audit}")

    if a.export_merged_gt:
        dst = Path(a.export_merged_gt)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(json.dumps(gt, ensure_ascii=False), encoding="utf-8")
        print(f"Đã xuất GT gộp ({len(gt['images'])} ảnh, {audit['valid_annotations']} object + {audit['crowd_annotations']} crowd) → {dst}")
    if a.audit_only:
        return

    class_conf = json.loads(Path(a.class_conf).read_text(encoding="utf-8")) if a.class_conf else None
    use_imgsz = a.imgsz if a.imgsz > 0 else None
    rows = [eval_version(v, gt, img_paths, a.qc or None, a.merge_rider, a.tiling, use_imgsz, class_conf) for v in a.models]
    out_dir = Path(a.out) if a.out else REPO_ROOT / "experiments" / "results" / "vn_eval"
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = ("merged_" if a.merge_rider else "") + ("tiling_" if a.tiling else "") + (f"img{use_imgsz}_" if use_imgsz else "")
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "gt": a.gt,
        "audit": audit,
        "images_matched": len(img_paths),
        "imgsz": use_imgsz,
        "class_conf": class_conf or {},
        "merge_rider": a.merge_rider,
        "tiling": a.tiling,
        "results": rows,
    }
    (out_dir / f"{tag}summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        f"# Đánh giá trên bộ ảnh Việt Nam ({len(img_paths)} ảnh"
        + (f" · imgsz={use_imgsz}" if use_imgsz else "")
        + (" · gộp rider+xe" if a.merge_rider else " · 8 lớp chuẩn")
        + (" · tiling" if a.tiling else "") + ")",
        "",
        "| Model | mIoU | Lớp khó | SAM2 oracle | Giây/ảnh | car | motorcycle | rider | pedestrian | bicycle | truck | bus |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        pc = r["per_class"]
        orc = f"{r['sam_oracle_miou']:.4f}" if r["sam_oracle_miou"] is not None else "–"
        lines.append(
            f"| {r['version']} | **{r['miou']:.4f}** | {r['hard_miou']:.4f} | {orc} | {r['sec_per_image']} "
            f"| {pc['car']:.3f} | {pc['motorcycle']:.3f} | {pc['rider']:.3f} | {pc['pedestrian']:.3f} "
            f"| {pc['bicycle']:.3f} | {pc['truck']:.3f} | {pc['bus']:.3f} |"
        )
    md = "\n".join(lines) + "\n"
    (out_dir / f"{tag}summary.md").write_text(md, encoding="utf-8")
    print("\n" + md)
    print("Đã lưu →", out_dir)


if __name__ == "__main__":
    main()
