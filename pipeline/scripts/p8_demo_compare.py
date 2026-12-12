"""Demo: so sánh bộ model GỐC (v0) với bộ model ĐANG DÙNG (mặc định lấy từ gold_v0_v1.json, hiện là v8) trên ảnh.

Chỉ chạy dự đoán (không train) → chạy được trên CPU máy local, khoảng 15–20 giây/ảnh/bộ model.
Mỗi bộ chạy trọn GĐ2: YOLO-World → Cổng B → SAM2 → Cổng C.
    v0     = yolov8s-worldv2-bdd8.pt + SAM2 gốc + Cổng C chế độ rule (chưa train gì)
    active = <v>.pt + sam_<v> + qc-K (từ gold_v0_v1.json)
Ảnh mặc định lấy từ split `experiment` (50 ảnh val, KHÔNG dùng để train) → so sánh công bằng.

Kết quả: experiments/results/demo_<v0>_<active>/
    <ảnh>.jpg      3 khung cạnh nhau: nhãn chuẩn (GT) | v0 | model đang dùng, mỗi khung ghi mIoU ảnh, số vật, màu rủi ro
    summary.md     bảng từng ảnh + trung bình + theo lớp (dán thẳng vào slide/báo cáo)
    summary.json   số liệu gốc

    python scripts/p8_demo_compare.py                    # 8 ảnh đầu (theo tên) của split experiment
    python scripts/p8_demo_compare.py --n 50             # cả 50 ảnh (mất khoảng 30 phút)
    python scripts/p8_demo_compare.py --split gold_hard --n 6   # ảnh có lớp khó (rider/xe máy/xe đạp/tàu)
    python scripts/p8_demo_compare.py --images a.jpg b.jpg      # chọn ảnh cụ thể trong split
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
from m26pipeline.config import PROCESSED_DIR, RAW_BDD_DIR, REPO_ROOT, SPLIT_IMAGE_DIRS, SPLITS_DIR  # noqa: E402
from m26pipeline.data.bdd100k import subset_coco  # noqa: E402
from m26pipeline.data.split import read_split  # noqa: E402
from m26pipeline.export.overlay import class_colors  # noqa: E402
from m26pipeline.metrics.miou import _decode, per_image_iou  # noqa: E402

RISK_RGB = {"red": (220, 38, 38), "yellow": (234, 179, 8), "green": (22, 163, 74)}
RISK_VN = {"red": "Đỏ", "yellow": "Vàng", "green": "Xanh"}
PANEL_W = 640


def image_dir(split: str) -> Path:
    if split in SPLIT_IMAGE_DIRS:
        return Path(SPLIT_IMAGE_DIRS[split])
    return RAW_BDD_DIR / "images" / "10k" / "train"  # gold_hard, pool: ảnh 10K-train


def run_bundle(path: Path, det: str, sam: str, qc: str | None, thr: dict):
    from PIL import Image

    with Image.open(path) as im:
        w, h = im.size
    t = time.time()
    boxes = qc_boxes(detect(str(path), det, CLASSES), (h, w))
    masks = segment(str(path), boxes, sam_version=sam)
    res = qc_masks(path.name, masks, boxes, thr, qc, image_path=str(path))
    return res, (h, w), time.time() - t


def font(size: int, bold: bool = False):
    from PIL import ImageFont

    for f in (("arialbd.ttf" if bold else "arial.ttf"), "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"):
        for base in (Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/dejavu")):
            if (base / f).is_file():
                return ImageFont.truetype(str(base / f), size)
    return ImageFont.load_default()


def panel(path: Path, objs: list[tuple[str, np.ndarray]], title: str, sub: str, risk: str | None):
    """Ảnh + mask tô màu theo lớp (viền đậm), thu về rộng PANEL_W, thêm dải tiêu đề."""
    from PIL import Image, ImageDraw

    base = Image.open(path).convert("RGB")
    arr = np.asarray(base, dtype=np.float32)
    cols = class_colors()
    for label, m in objs:
        c = np.array(cols.get(label, (255, 255, 255)), np.float32)
        arr[m] = arr[m] * 0.45 + c * 0.55
        edge = m & ~np.pad(m, 1)[2:, 1:-1] | m & ~np.pad(m, 1)[:-2, 1:-1] | m & ~np.pad(m, 1)[1:-1, 2:] | m & ~np.pad(m, 1)[1:-1, :-2]
        arr[edge] = c
    img = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    img = img.resize((PANEL_W, round(img.height * PANEL_W / img.width)))
    head = 58
    out = Image.new("RGB", (PANEL_W, img.height + head), (255, 255, 255))
    out.paste(img, (0, head))
    d = ImageDraw.Draw(out)
    d.text((10, 6), title, fill=(17, 24, 39), font=font(20, True))
    d.text((10, 32), sub, fill=(55, 65, 81), font=font(16))
    if risk:
        d.rectangle([PANEL_W - 92, 10, PANEL_W - 10, 44], fill=RISK_RGB[risk])
        d.text((PANEL_W - 82, 16), RISK_VN[risk], fill=(255, 255, 255), font=font(18, True))
    return out


def masks_of(res) -> list[tuple[str, np.ndarray]]:
    from pycocotools import mask as mu

    return [(o.label, mu.decode({"size": o.mask.size, "counts": o.mask.counts.encode()}).astype(bool)) for o in res.objects]


def gt_objects(gt: dict, name: str) -> list[tuple[str, np.ndarray]]:
    cat = {c["id"]: c["name"] for c in gt["categories"]}
    im = next(i for i in gt["images"] if i["file_name"] == name)
    return [(cat[a["category_id"]], _decode(a["segmentation"], im["height"], im["width"]))
            for a in gt["annotations"] if a["image_id"] == im["id"] and not a.get("iscrowd")]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", default="experiment", help="experiment (mặc định) | gold_report | gold_hard …")
    ap.add_argument("--n", type=int, default=8, help="số ảnh (theo tên, xác định)")
    ap.add_argument("--images", nargs="*", default=None, help="tên ảnh cụ thể (thay cho --n)")
    ap.add_argument("--model", default="", help="model so với v0 (mặc định: active trong gold_v0_v1.json)")
    a = ap.parse_args()

    gold = json.loads((REPO_ROOT / "experiments" / "results" / "gold_v0_v1.json").read_text(encoding="utf-8"))
    act = a.model or gold["active"]
    act_qc = gold.get("active_qc") if not a.model or a.model == gold.get("active") else None
    bundles = {"v0": ("v0", "v0", None), act: (act, act, act_qc)}
    cfg = load_config()["qc_masks"]

    names = a.images or sorted(read_split(str(SPLITS_DIR), a.split))[: a.n]
    gt = subset_coco(json.loads((PROCESSED_DIR / f"gt_coco_{a.split}.json").read_text(encoding="utf-8")), names)
    out = REPO_ROOT / "experiments" / "results" / f"demo_v0_{act}" / a.split
    out.mkdir(parents=True, exist_ok=True)
    print(f"So sánh v0 với {act} (SAM sam_{act}, QC {act_qc}) trên {len(names)} ảnh {a.split} → {out}", flush=True)

    rows, res_all = [], {k: [] for k in bundles}
    for i, n in enumerate(names, 1):
        path = image_dir(a.split) / n
        row = {"image": n, "gt_objects": len(gt_objects(gt, n))}
        panels = [panel(path, gt_objects(gt, n), "Nhãn chuẩn (GT)", f"{row['gt_objects']} vật thể", None)]
        for k, (det, sam, qc) in bundles.items():
            res, hw, sec = run_bundle(path, det, sam, qc, cfg)
            res_all[k].append(res)
            iou = per_image_iou(to_coco([res], {n: n}, CLASSES, {n: hw}), gt).get(n, {})
            miou = float(np.mean(list(iou.values()))) if iou else 0.0
            row[k] = {"miou": round(miou, 4), "objects": len(res.objects), "risk": res.risk, "seconds": round(sec, 1)}
            name = "v0 – chưa train" if k == "v0" else f"{k} – model đang dùng"
            panels.append(panel(path, masks_of(res), name, f"mIoU ảnh {miou:.2f} · {len(res.objects)} vật thể", res.risk))
        from PIL import Image

        canvas = Image.new("RGB", (PANEL_W * 3 + 20, max(p.height for p in panels)), (255, 255, 255))
        for j, p in enumerate(panels):
            canvas.paste(p, (j * (PANEL_W + 10), 0))
        canvas.save(out / f"{Path(n).stem}.jpg", quality=88)
        rows.append(row)
        print(f"  [{i}/{len(names)}] {n}: v0 {row['v0']['miou']:.3f} → {act} {row[act]['miou']:.3f}", flush=True)

    # tổng hợp trên chính các ảnh này (cùng định nghĩa mIoU với báo cáo)
    tot = {}
    for k in bundles:
        sizes = {r.image_id: (gt_img["height"], gt_img["width"]) for r in res_all[k]
                 for gt_img in gt["images"] if gt_img["file_name"] == r.image_id}
        ev = compute_miou(to_coco(res_all[k], {n: n for n in names}, CLASSES, sizes), gt)
        risks = [r.risk for r in res_all[k]]
        tot[k] = {"miou": round(ev.miou, 4), "per_class": {c: round(v, 4) for c, v in ev.per_class.items()},
                  "risk": {r: risks.count(r) for r in ("red", "yellow", "green")},
                  "objects": sum(len(r.objects) for r in res_all[k])}
    better = sum(1 for r in rows if r[act]["miou"] > r["v0"]["miou"] + 0.005)
    worse = sum(1 for r in rows if r[act]["miou"] < r["v0"]["miou"] - 0.005)
    summary = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "split": a.split,
               "images": len(names), "models": {k: {"detector": d, "sam": f"sam_{s}" if s != "v0" else "SAM2 gốc",
                                                     "qc": q or "rule"} for k, (d, s, q) in bundles.items()},
               "total": tot, "images_better": better, "images_worse": worse, "rows": rows}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    md = [f"# Demo v0 vs {act} – {len(names)} ảnh `{a.split}`", "",
          f"v0 = YOLO-World gốc + SAM2 gốc + Cổng C rule · {act} = {act}.pt + sam_{act} + {act_qc or 'rule'}. "
          "Chỉ dự đoán; ảnh không dùng để train.", "",
          f"**mIoU: v0 {tot['v0']['miou']:.3f} → {act} {tot[act]['miou']:.3f}** · {better} ảnh tốt hơn, {worse} ảnh kém hơn, "
          f"{len(names) - better - worse} ảnh ngang (±0,005).", "",
          "| Ảnh | Vật GT | v0 mIoU | v0 vật | v0 rủi ro | " + f"{act} mIoU | {act} vật | {act} rủi ro |",
          "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['image']} | {r['gt_objects']} | {r['v0']['miou']:.3f} | {r['v0']['objects']} | "
                  f"{RISK_VN[r['v0']['risk']]} | {r[act]['miou']:.3f} | {r[act]['objects']} | {RISK_VN[r[act]['risk']]} |")
    md += ["", "| Lớp | v0 | " + act + " |", "|---|---|---|"]
    for c in CLASSES:
        a0, a1 = tot["v0"]["per_class"].get(c), tot[act]["per_class"].get(c)
        if a0 is not None or a1 is not None:
            md.append(f"| {c} | {a0 if a0 is not None else '–'} | {a1 if a1 is not None else '–'} |")
    md += ["", f"Rủi ro (Đỏ/Vàng/Xanh): v0 {tot['v0']['risk']} · {act} {tot[act]['risk']}", "",
           "Lưu ý: vài ảnh dao động mạnh; số đáng tin là mIoU trên test vàng 200 ảnh (`experiments/results/gold_v0_v1.json`)."]
    (out / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nmIoU {len(names)} ảnh: v0 {tot['v0']['miou']:.3f} → {act} {tot[act]['miou']:.3f} "
          f"({better} tốt hơn · {worse} kém hơn) → {out / 'summary.md'}")


if __name__ == "__main__":
    main()
