"""Vòng 12 – Gói A (`v13`): YOLO26x (imgsz=1280, hỗ trợ 960/1280) + SAM2.1-S + tối ưu conf 8 lớp + QC-13 (6 đặc trưng).

TUYỆT ĐỐI GIỮ NGUYÊN MỌI BACKUP CŨ:
  - Chỉ ĐỌC `MyDrive/m26_rounds/ckpt/state.pkl`, `Vong10/`, `Vong11_yolo26_40ep/` (KHÔNG ghi đè bất kỳ file cũ nào).
  - Mọi file mới và mốc sao lưu của v13 lưu riêng vào `<rounds-dir>/Vong12_v13_goi_a/`.

Các mốc sao lưu độc lập (--resume nối tiếp ngay khi bị ngắt):
  0. v12_vn_base : (nếu truyền --vn-images & --vn-gt) chấm ngay chuẩn VN của v12 ở 640 vs 960 vs 960+8-conf (tối ưu trên seed)
  1. v13_yolo    : train yolo26x.pt (imgsz=1280, 40ep, patience=10) trên 9.092 ảnh BDD+IDD (+ ảnh VN xác nhận ×5 nếu có)
  2. v13_sam     : fine-tune decoder sam2.1_s.pt (Small, 3ep) → sam_v13__sam2.1_s.pt
  3. v13_conf    : tối ưu 8 ngưỡng conf riêng trên 600 ảnh train-val (300 seed BDD + 300 confirmed IDD, 0 đụng test)
  4. v13_eval    : chấm đối chứng v13 (1280 + 960) vs v12 vs v11 vs v9 vs v0 trên BDD 200 · hard 160 · IDD 300 · VN test
  5. v13_qc      : học qc-13 (6 đặc trưng: 4 cũ + class_id + neighbor_iou), chốt ngưỡng 30/70 từ seed, kiểm chứng Cổng C
"""
from __future__ import annotations

import argparse
import json
import pickle
import random
import shutil
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import p6_rounds as r6  # noqa: E402
import p9_eval_vn as e9  # noqa: E402
from m26pipeline import CLASSES, compute_miou, detect, finetune, load_config, qc_boxes, qc_masks, segment  # noqa: E402
from m26pipeline.config import FINETUNED_DIR, PROCESSED_DIR, QC_MODELS_DIR, SPLITS_DIR  # noqa: E402
from m26pipeline.data.bdd100k import subset_coco  # noqa: E402
from m26pipeline.data.split import read_split  # noqa: E402
from m26pipeline.export.cvat_io import load_coco_many  # noqa: E402
from m26pipeline.training.conf_tune import collect_boxes_for_tuning, tune_class_conf_from_boxes  # noqa: E402
from m26pipeline.training.qc_train import train_qc  # noqa: E402
from m26pipeline.training.sam_finetune import finetune_sam, sam_path, samples_from_coco  # noqa: E402
from m26pipeline.types import to_dict  # noqa: E402


def _atomic_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.copy2(src, tmp)
    tmp.replace(dst)


def _save_state(ck_file: Path, state: dict) -> None:
    ck_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = ck_file.with_name(ck_file.name + ".tmp")
    tmp.write_bytes(pickle.dumps(state))
    tmp.replace(ck_file)


def _restore_file(src: Path, dst: Path) -> bool:
    if dst.is_file():
        return True
    if src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return True
    return False


def run_images_cfg(
    paths: list[Path],
    ver: str,
    tag: str = "",
    *,
    imgsz: int | None = None,
    class_conf: dict[str, float] | None = None,
) -> list[dict]:
    """Chạy detect(imgsz, class_conf) → qc_boxes → segment(sam_version=ver) giống r6.run_images."""
    from PIL import Image

    out, t0 = [], time.time()
    for i, p in enumerate(paths, 1):
        with Image.open(p) as im:
            w, h = im.size
        boxes = qc_boxes(detect(str(p), ver, CLASSES, imgsz=imgsz, class_conf=class_conf), (h, w))
        masks = segment(str(p), boxes, sam_version=ver)
        out.append({"image": p.name, "size": [h, w], "objects": to_dict(masks), "path": str(p)})
        if i % 50 == 0 or i == len(paths):
            print(f"    {tag}{ver} (imgsz={imgsz or 'cfg'}): {i}/{len(paths)} ảnh ({round(time.time() - t0, 1)}s)", flush=True)
    return out


def calibrate_thresholds_from_cv(info_seed: list[dict], cv_prob_seed: list[float]) -> dict:
    """Chốt ngưỡng Đỏ/Vàng/Xanh từ phân vị 30/70 điểm ảnh cross-validation trên seed (đúng quy trình 07/12)."""
    by_img: dict[str, list[float]] = {}
    for row, p in zip(info_seed, cv_prob_seed):
        by_img.setdefault(row["image"], []).append(float(p))
    scores = [1.0 - float(np.mean(ps)) for ps in by_img.values() if ps]
    if not scores:
        cfg_qc = load_config()["qc_masks"]
        return {"learned_red_below": cfg_qc["learned_red_below"], "learned_green_from": cfg_qc["learned_green_from"]}
    p30, p70 = np.percentile(scores, [30, 70])
    return {"learned_red_below": round(float(p30), 4), "learned_green_from": round(float(p70), 4)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rounds-dir", required=True, help="thư mục m26_rounds trên Drive (chứa ckpt/, Vong10/, Vong11_yolo26_40ep/)")
    ap.add_argument("--out", default="", help="thư mục lưu riêng cho v13 (mặc định <rounds-dir>/Vong12_v13_goi_a)")
    ap.add_argument("--runs", default="/content/runs_v13", help="thư mục tạm cho dữ liệu YOLO + log train")
    ap.add_argument("--base-yolo", default="yolo26x.pt", help="weight pretrained detector (mặc định yolo26x.pt)")
    ap.add_argument("--base-sam", default="sam2.1_s.pt", help="weight pretrained SAM2 (mặc định sam2.1_s.pt)")
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--patience", type=int, default=10)
    ap.add_argument("--imgsz", type=int, default=1280)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--sam-epochs", type=int, default=3)
    ap.add_argument("--vn-images", default="", help="thư mục ảnh test vàng VN (tùy chọn, CHỈ để chấm)")
    ap.add_argument("--vn-gt", nargs="*", default=[], help="file/thư mục GT COCO test vàng VN (CHỈ để chấm)")
    ap.add_argument("--vn-baseline-only", action="store_true", help="chỉ chạy Mốc 0 chấm chuẩn VN cho v12 rồi dừng")
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()

    rounds_dir = Path(a.rounds_dir)
    out_dir = Path(a.out) if a.out else rounds_dir / "Vong12_v13_goi_a"
    out_dir.mkdir(parents=True, exist_ok=True)
    ck_file = out_dir / "ckpt_v13" / "state.pkl"
    runs = Path(a.runs)
    t0 = time.time()

    # 1. Đọc sao lưu Vòng 10 (CHỈ ĐỌC)
    old_ck = rounds_dir / "ckpt" / "state.pkl"
    assert old_ck.is_file(), f"Thiếu sao lưu Vòng 10 ở {old_ck}"
    S_old = pickle.loads(old_ck.read_bytes())
    assert "r10_report" in S_old.get("done", []), f"Sao lưu chưa xong Vòng 10: {S_old.get('done', [])[-5:]}"
    confirmed: list[str] = list(S_old["confirmed"])
    thr_old: dict = dict(S_old["thr"])
    print(f"[CHỈ ĐỌC VÒNG 10] active={S_old['active']} · confirmed={len(confirmed)} ảnh · thr_old={thr_old}", flush=True)

    # 2. Nạp dữ liệu chuẩn (BDD + IDD)
    seed_names = read_split(str(SPLITS_DIR), "train")
    seed_paths = [r6.TRAIN_DIR / n for n in seed_names]
    seed_det = subset_coco(r6.jload(PROCESSED_DIR / "det_100k_train_coco.json"), seed_names)
    seed_gt = subset_coco(r6.jload(PROCESSED_DIR / "gt_coco_train.json"), seed_names)

    gt_pool, det_pool = r6.jload(PROCESSED_DIR / "gt_coco_pool.json"), r6.jload(PROCESSED_DIR / "det_coco_pool.json")
    idd_parts = ["idd_pool"] + sorted(
        (p.stem for p in SPLITS_DIR.glob("idd_pool[0-9]*.txt")),
        key=lambda s: int(s[len("idd_pool"):]),
    )
    gt_idd_pool = None
    for part in idd_parts:
        names = read_split(str(SPLITS_DIR), part)
        g = subset_coco(r6.jload(PROCESSED_DIR / f"gt_coco_{part}.json"), names)
        gt_idd_pool = g if gt_idd_pool is None else r6._merge(gt_idd_pool, g)
    gt_pool = r6._merge(gt_pool, gt_idd_pool)
    det_pool = r6._merge(det_pool, r6.det_from_gt(gt_idd_pool))

    test_names = read_split(str(SPLITS_DIR), "gold_calib") + read_split(str(SPLITS_DIR), "gold_report")
    test_paths = [r6.VAL_DIR / n for n in test_names]
    gt_test = subset_coco(
        r6._merge(r6.jload(PROCESSED_DIR / "gt_coco_gold_calib.json"), r6.jload(PROCESSED_DIR / "gt_coco_gold_report.json")),
        test_names,
    )
    hard_names = read_split(str(SPLITS_DIR), "gold_hard")
    hard_paths = [r6.TRAIN_DIR / n for n in hard_names]
    gt_hard = subset_coco(r6.jload(PROCESSED_DIR / "gt_coco_gold_hard.json"), hard_names)
    idd_test_names = read_split(str(SPLITS_DIR), "idd_test")
    idd_test_paths = [r6.IDD_DIR / n for n in idd_test_names]
    gt_idd_test = subset_coco(r6.jload(PROCESSED_DIR / "gt_coco_idd_test.json"), idd_test_names)

    # Nạp bộ test vàng VN nếu có (CHỈ dùng để chấm)
    vn_gt, vn_img_paths = None, {}
    if a.vn_images and a.vn_gt:
        vn_gt = load_coco_many(a.vn_gt)
        raw_vn, _ = e9.index_images_recursive(Path(a.vn_images))
        vn_img_paths = {im["file_name"]: raw_vn[im["file_name"]] for im in vn_gt["images"] if im["file_name"] in raw_vn}
        audit_vn = e9.audit_alignment(vn_gt, vn_img_paths)
        print(f"[VN TEST VÀNG] {json.dumps(audit_vn, ensure_ascii=False)}", flush=True)
        assert not (audit_vn["size_mismatch"] or audit_vn["rle_size_mismatch"] or audit_vn["oob_bbox"]), f"Lệch GT VN: {audit_vn}"

    # Chống rò dữ liệu tuyệt đối
    train_set = set(seed_names) | set(confirmed)
    assert not train_set & set(test_names), "RÒ DỮ LIỆU: train trùng BDD vàng"
    assert not train_set & set(hard_names), "RÒ DỮ LIỆU: train trùng hard_set"
    assert not train_set & set(idd_test_names), "RÒ DỮ LIỆU: train trùng IDD test"
    if vn_gt is not None:
        assert not train_set & {im["file_name"] for im in vn_gt["images"]}, "RÒ DỮ LIỆU: train trùng VN test vàng"

    # Tập validation cố định để tối ưu 8 ngưỡng conf (300 seed BDD + 300 confirmed IDD, 0 đụng test)
    rng_val = random.Random(42)
    val_bdd = rng_val.sample(seed_names, min(300, len(seed_names)))
    idd_conf_names = sorted(n for n in confirmed if n.startswith("idd_"))
    val_idd = rng_val.sample(idd_conf_names, min(300, len(idd_conf_names)))
    val_conf_paths = [r6.TRAIN_DIR / n for n in val_bdd] + [r6.IDD_DIR / n for n in val_idd]
    val_conf_gt = r6._merge(subset_coco(seed_det, val_bdd), subset_coco(det_pool, val_idd))

    det_by_name = {i["file_name"]: i for i in det_pool["images"]}
    det_by_img: dict[int, list] = {}
    for an in det_pool["annotations"]:
        det_by_img.setdefault(an["image_id"], []).append(an)
    cat_name = {c["id"]: c["name"] for c in det_pool["categories"]}

    def det_entries(file_names: list[str]) -> list:
        ent = []
        for n in file_names:
            im = det_by_name[n]
            ent.append((n, im["height"], im["width"],
                        [(cat_name[x["category_id"]], x["bbox"]) for x in det_by_img.get(im["id"], [])]))
        return ent

    V = pickle.loads(ck_file.read_bytes()) if (a.resume and ck_file.is_file()) else {"done": [], "started": r6.now()}
    if V["done"]:
        print(f"[KHÔI PHỤC v13] đã xong: {V['done']}", flush=True)

    def step(key: str) -> bool:
        return key not in V["done"]

    def save(key: str) -> None:
        V["done"].append(key)
        _save_state(ck_file, V)
        print(f"  [sao lưu v13] {key} ({round((time.time() - t0) / 60, 1)} phút)", flush=True)

    # ================= MỐC 0: Chấm chuẩn VN cho v12 (640 vs 960 vs 960 + 8 ngưỡng conf từ seed)
    v12_dir = rounds_dir / "Vong11_yolo26_40ep"
    if vn_gt is not None and step("v12_vn_base"):
        if (v12_dir / "v12.pt").is_file() and (v12_dir / "sam_v12__sam2.1_t.pt").is_file():
            print("\n== MỐC 0 · Chấm chuẩn VN của v12 (640 vs 960 vs 960 + tối ưu conf 8 lớp trên seed)", flush=True)
            _restore_file(v12_dir / "v12.pt", FINETUNED_DIR / "v12.pt")
            _restore_file(v12_dir / "sam_v12__sam2.1_t.pt", sam_path("v12", "sam2.1_t.pt"))
            _restore_file(v12_dir / "qc-12.joblib", QC_MODELS_DIR / "qc-12.joblib")
            qc12 = "qc-12" if (QC_MODELS_DIR / "qc-12.joblib").is_file() else None

            raw_boxes_v12 = collect_boxes_for_tuning(val_conf_paths, "v12", imgsz=960, min_conf=0.05)
            v12_conf, v12_conf_rep = tune_class_conf_from_boxes(raw_boxes_v12, val_conf_gt)
            r6.jsave(out_dir / "v12_class_conf.json", v12_conf)
            print("  v12 ngưỡng conf 8 lớp (tối ưu trên 600 ảnh seed+IDD):", v12_conf, flush=True)

            r_640 = e9.eval_version("v12", vn_gt, vn_img_paths, qc12, False, False, imgsz=640, class_conf={})
            r_960 = e9.eval_version("v12", vn_gt, vn_img_paths, qc12, False, False, imgsz=960, class_conf={})
            r_960_t = e9.eval_version("v12", vn_gt, vn_img_paths, qc12, False, False, imgsz=960, class_conf=v12_conf)
            V["v12_vn_base"] = {"conf_8cls": v12_conf, "conf_report": v12_conf_rep,
                                "v12_640": r_640, "v12_960": r_960, "v12_960_tuned": r_960_t}
            r6.jsave(out_dir / "v12_vn_baseline.json", V["v12_vn_base"])
            lines = [
                f"# Chuẩn VN thật của `v12` ({len(vn_img_paths)} ảnh VN · sửa iscrowd CVAT)",
                "",
                "| Cấu hình v12 | mIoU VN | Lớp khó VN | SAM2 oracle | Giây/ảnh | car | motorcycle | rider | pedestrian |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
            for nm, row in [("v12 · imgsz=640 · conf=0.10", r_640),
                            ("v12 · imgsz=960 · conf=0.10", r_960),
                            ("v12 · imgsz=960 · 8-conf (seed)", r_960_t)]:
                pc = row["per_class"]
                lines.append(f"| {nm} | **{row['miou']:.4f}** | {row['hard_miou']:.4f} | {row['sam_oracle_miou']:.4f} | "
                             f"{row['sec_per_image']} | {pc['car']:.3f} | {pc['motorcycle']:.3f} | {pc['rider']:.3f} | {pc['pedestrian']:.3f} |")
            md0 = "\n".join(lines) + "\n"
            (out_dir / "v12_vn_baseline.md").write_text(md0, encoding="utf-8")
            print("\n" + md0, flush=True)
            save("v12_vn_base")
        else:
            print("  (bỏ qua Mốc 0: chưa thấy v12.pt trong Vong11_yolo26_40ep/)", flush=True)
    if a.vn_baseline_only:
        print("Đã xong --vn-baseline-only →", out_dir, flush=True)
        return

    v13_pt_drive = out_dir / "v13.pt"
    sam_model_name = Path(a.base_sam).name
    sam_v13_drive = out_dir / f"sam_v13__{sam_model_name}"
    qc_13_drive = out_dir / "qc-13.joblib"

    # ================= MỐC 1: Train YOLO26x @ imgsz=1280 → v13.pt
    if step("v13_yolo"):
        yolo_bdir = out_dir / "yolo_ep_ckpt"
        prog_file = yolo_bdir / "progress.json"
        done_ep = 0
        if a.resume and prog_file.is_file() and (yolo_bdir / "last.pt").is_file():
            try:
                done_ep = int(json.loads(prog_file.read_text(encoding="utf-8")).get("epochs_done", 0))
            except (OSError, ValueError):
                done_ep = 0
        if done_ep >= a.epochs:
            best = str(next(p for p in (yolo_bdir / "best_overall.pt", yolo_bdir / "best.pt", yolo_bdir / "last.pt") if p.is_file()))
            print(f"\n== MỐC 1 · Khôi phục đủ {done_ep}/{a.epochs} epoch YOLO trên Drive → {best}", flush=True)
        else:
            rem = a.epochs - done_ep
            if done_ep > 0:
                resume_pt = runs / "resume_base.pt"
                _atomic_copy(yolo_bdir / "last.pt", resume_pt)
                base_use = str(resume_pt)
                print(f"\n== MỐC 1 · Khôi phục {a.base_yolo} từ epoch {done_ep}/{a.epochs} → chạy tiếp {rem} epoch "
                      f"(imgsz={a.imgsz}, batch={a.batch})", flush=True)
            else:
                base_use = a.base_yolo
                print(f"\n== MỐC 1 · Train {a.base_yolo} → v13 ({len(train_set)} ảnh, {a.epochs}ep, imgsz={a.imgsz}, "
                      f"batch={a.batch}, sao lưu Drive mỗi epoch)", flush=True)
            train_coco = r6._merge(seed_det, r6.boxes_coco(det_entries(confirmed)))
            tc = runs / "train_v13_coco.json"
            tc.parent.mkdir(parents=True, exist_ok=True)
            tc.write_text(json.dumps(train_coco), encoding="utf-8")
            img_dir = r6.link_images([im["file_name"] for im in train_coco["images"]], runs / "imgs_v13")
            best = finetune(
                str(tc), base_use, str(runs / "yolo_v13"), images_dir=str(img_dir),
                epochs=rem, imgsz=a.imgsz, batch=a.batch, patience=a.patience, cos_lr=True,
                backup_dir=str(yolo_bdir), prev_done=done_ep, total_epochs=a.epochs,
            )
        FINETUNED_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(best, FINETUNED_DIR / "v13.pt")
        _atomic_copy(FINETUNED_DIR / "v13.pt", v13_pt_drive)
        save("v13_yolo")

    # ================= MỐC 2: Fine-tune decoder SAM2.1-S → sam_v13/sam2.1_s.pt
    if step("v13_sam"):
        print(f"\n== MỐC 2 · Fine-tune decoder {a.base_sam} → sam_v13 ({a.sam_epochs} epoch, sao lưu mỗi epoch)", flush=True)
        samples = samples_from_coco(seed_gt, str(r6.TRAIN_DIR)) + r6.sam_samples(subset_coco(gt_pool, confirmed))
        print(f"  SAM2 samples: {len(samples)} ảnh", flush=True)
        out_sam = Path(finetune_sam(
            samples, "v13", base_version=a.base_sam, epochs=a.sam_epochs, log_every=500,
            ckpt_dir=str(out_dir / "sam_ep_ckpt"),
        ))
        _atomic_copy(out_sam, sam_v13_drive)
        save("v13_sam")

    assert _restore_file(v13_pt_drive, FINETUNED_DIR / "v13.pt"), f"Thiếu {v13_pt_drive}"
    assert _restore_file(sam_v13_drive, sam_path("v13", sam_model_name)), f"Thiếu {sam_v13_drive}"

    # ================= MỐC 3: Tối ưu 8 ngưỡng conf riêng cho v13 (trên 600 ảnh seed+IDD, 0 đụng test)
    if step("v13_conf"):
        print(f"\n== MỐC 3 · Tối ưu 8 ngưỡng conf cho v13 @ imgsz={a.imgsz} (600 ảnh seed+IDD, KHÔNG đụng test)", flush=True)
        raw_boxes_v13 = collect_boxes_for_tuning(val_conf_paths, "v13", imgsz=a.imgsz, min_conf=0.05)
        v13_conf, v13_conf_rep = tune_class_conf_from_boxes(raw_boxes_v13, val_conf_gt)
        V["v13_class_conf"] = v13_conf
        V["v13_conf_report"] = v13_conf_rep
        r6.jsave(out_dir / "v13_class_conf.json", v13_conf)
        r6.jsave(out_dir / "v13_conf_report.json", v13_conf_rep)
        print("  v13 ngưỡng conf 8 lớp:", v13_conf, flush=True)
        save("v13_conf")

    v13_conf = V["v13_class_conf"]

    # ================= MỐC 4: Chấm đối chứng v13 (1280 + 960) trên BDD 200 · hard 160 · IDD 300 · VN test
    if step("v13_eval"):
        print(f"\n== MỐC 4 · Chấm đối chứng v13 @ imgsz={a.imgsz} (+ bản 960 cho laptop CPU)", flush=True)
        V["test_v13"] = run_images_cfg(test_paths, "v13", "BDD vàng ", imgsz=a.imgsz, class_conf=v13_conf)
        c_v13 = r6.card(V["test_v13"], gt_test, test_paths, "v13")
        V["hard_v13"] = run_images_cfg(hard_paths, "v13", "lớp khó ", imgsz=a.imgsz, class_conf=v13_conf)
        rh = compute_miou(r6.ai_coco(V["hard_v13"]), gt_hard)
        pch = {c: round(rh.per_class.get(c, 0.0), 4) for c in r6.HARD}
        c_v13["hard_set"] = {"images": len(hard_names), "hard_miou": round(float(np.mean(list(pch.values()))), 4),
                             "miou": round(rh.miou, 4), "per_class": pch}
        V["idd_v13"] = run_images_cfg(idd_test_paths, "v13", "IDD 300 ", imgsz=a.imgsz, class_conf=v13_conf)
        ri = compute_miou(r6.ai_coco(V["idd_v13"]), gt_idd_test)
        pci = {c: round(ri.per_class.get(c, 0.0), 4) for c in CLASSES}
        c_v13["idd_set"] = {"images": len(idd_test_names), "miou": round(ri.miou, 4),
                            "hard_miou": round(float(np.mean([pci[c] for c in r6.HARD])), 4), "per_class": pci}
        V["card_v13"] = c_v13

        # Bản imgsz=960 (để biết chính xác tốc độ & độ chính xác khi chạy trên laptop CPU)
        if a.imgsz != 960:
            idd_960 = run_images_cfg(idd_test_paths, "v13", "IDD 960 ", imgsz=960, class_conf=v13_conf)
            ri960 = compute_miou(r6.ai_coco(idd_960), gt_idd_test)
            V["idd_v13_960_miou"] = round(ri960.miou, 4)

        if vn_gt is not None:
            V["vn_v13_1280"] = e9.eval_version("v13", vn_gt, vn_img_paths, None, False, False, imgsz=a.imgsz, class_conf=v13_conf)
            if a.imgsz != 960:
                V["vn_v13_960"] = e9.eval_version("v13", vn_gt, vn_img_paths, None, False, False, imgsz=960, class_conf=v13_conf)

        # So bootstrap với v12 (40ep) nếu có
        v12_ck = v12_dir / "ckpt_v12" / "state.pkl"
        if v12_ck.is_file():
            S12 = pickle.loads(v12_ck.read_bytes())
            ok_v12, why_v12, ci_v12 = r6.accept_boot(
                V["test_v13"], S12["test_v12"], gt_test, c_v13, S12["card_v12"], S_old["cards"]["v0"],
                hard_pair=(V["hard_v13"], S12["hard_v12"], gt_hard),
                idd_pair=(V["idd_v13"], S12["idd_v12"], gt_idd_test),
                idd_only=False,
            )
            V["vs_v12"] = {"accepted": ok_v12, "reason": why_v12, "delta_ci90": ci_v12, "prev_card": S12["card_v12"]}
            print(f"  v13 vs v12 (40ep) → {'NHẬN ✅' if ok_v12 else 'KHÔNG NHẬN ❌'} ({why_v12})", flush=True)
        V["v0_card"] = S_old["cards"]["v0"]
        save("v13_eval")

    # ================= MỐC 5: Học qc-13 (6 đặc trưng: 4 cũ + class_id + neighbor_iou)
    if step("v13_qc"):
        print("\n== MỐC 5 · Học qc-13 (6 đặc trưng) trên seed BDD + mẫu IDD & kiểm chứng Cổng C", flush=True)
        wrong_iou = float(load_config()["qc_masks"]["wrong_iou"])
        seed_items = run_images_cfg(seed_paths, "v13", "seed v13 ", imgsz=a.imgsz, class_conf=v13_conf)
        info_s, Xs, ys = r6.label_chunked(seed_items, seed_gt, wrong_iou, n_features=6)

        # Bổ sung 1.500 ảnh confirmed IDD (đường đông xe máy) để qc-13 học sâu class_id & neighbor_iou
        rng_qc = random.Random(42)
        idd_qc_names = rng_qc.sample(idd_conf_names, min(1500, len(idd_conf_names)))
        idd_qc_items = run_images_cfg([r6.IDD_DIR / n for n in idd_qc_names], "v13", "IDD qc ", imgsz=a.imgsz, class_conf=v13_conf)
        _, Xi, yi = r6.label_chunked(idd_qc_items, subset_coco(gt_pool, idd_qc_names), wrong_iou, n_features=6)

        X_all = np.r_[Xs, Xi] if len(Xi) else Xs
        y_all = np.r_[ys, yi] if len(yi) else ys
        st = train_qc(X_all, y_all, "qc-13")
        _atomic_copy(QC_MODELS_DIR / "qc-13.joblib", qc_13_drive)

        # Chốt ngưỡng Đỏ/Vàng/Xanh từ phân vị 30/70 cross-validation trên ĐÚNG tập seed (0 đụng test)
        cv_seed = st["cv_prob"][:len(ys)] if st.get("cv_prob") else []
        thr_v13 = calibrate_thresholds_from_cv(info_s, cv_seed)

        risk_bdd = r6.risk_report(V["test_v13"], r6.gate_c(V["test_v13"], "qc-13", thr_v13), gt_test)
        risk_idd = r6.risk_report(V["idd_v13"], r6.gate_c(V["idd_v13"], "qc-13", thr_v13), gt_idd_test)
        risk_vn = None
        if vn_gt is not None:
            vn_items = run_images_cfg([vn_img_paths[im["file_name"]] for im in vn_gt["images"] if im["file_name"] in vn_img_paths],
                                      "v13", "VN qc ", imgsz=a.imgsz, class_conf=v13_conf)
            risk_vn = r6.risk_report(vn_items, r6.gate_c(vn_items, "qc-13", thr_v13), vn_gt)

        V["qc_13"] = {
            "qc_model": "qc-13", "n_features": 6, "objects": st["objects"],
            "seed_objects": int(len(ys)), "idd_objects": int(len(yi)),
            "auc_cv": st["auc_cv"], "wrong_rate": st["wrong_rate"], "thresholds_seed_30_70": thr_v13,
        }
        report = {
            "experiment": "v13_goi_a",
            "detector_base": a.base_yolo,
            "sam_base": a.base_sam,
            "train_images": len(train_set),
            "train_cfg": {"epochs": a.epochs, "patience": a.patience, "imgsz": a.imgsz, "batch": a.batch,
                          "sam_epochs": a.sam_epochs},
            "v13_class_conf": v13_conf,
            "started": V["started"],
            "finished": r6.now(),
            "minutes": round((time.time() - t0) / 60, 1),
            "v0_card": V["v0_card"],
            "v12_card": V.get("vs_v12", {}).get("prev_card"),
            "v13_card": V["card_v13"],
            "vs_v12": {k: V["vs_v12"][k] for k in ("accepted", "reason", "delta_ci90")} if "vs_v12" in V else None,
            "v12_vn_base": V.get("v12_vn_base"),
            "vn_v13_1280": V.get("vn_v13_1280"),
            "vn_v13_960": V.get("vn_v13_960"),
            "idd_v13_960_miou": V.get("idd_v13_960_miou"),
            "qc": V["qc_13"],
            "test_risk_bdd": risk_bdd,
            "test_risk_idd": risk_idd,
            "test_risk_vn": risk_vn,
        }
        r6.jsave(out_dir / "round_12_v13.json", report)

        rows = [("v0 (YOLOv8s-World gốc)", V["v0_card"])]
        if report["v12_card"]:
            rows.append(("v12 (YOLO26-L · 40ep + SAM2.1-t)", report["v12_card"]))
        rows.append((f"**v13 Gói A ({a.base_yolo} {a.imgsz} + {a.base_sam} + 8-conf)**", V["card_v13"]))
        lines = [
            f"# Đối chứng Gói A: `v13 ({a.base_yolo} @ {a.imgsz} + {a.base_sam} + qc-13 6 đặc trưng)`",
            "",
            f"- 8 ngưỡng `conf` (tối ưu trên seed+IDD): `{v13_conf}`",
            "| Model | BDD vàng 200 | BDD lớp khó | hard_set 160 | IDD 300 | IDD lớp khó | SAM2 oracle | Gộp 500 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for label, c in rows:
            hs = (c.get("hard_set") or {}).get("hard_miou", 0.0)
            im = (c.get("idd_set") or {}).get("miou", 0.0)
            ih = (c.get("idd_set") or {}).get("hard_miou", 0.0)
            w500 = (200 * c["miou"] + 300 * im) / 500
            lines.append(f"| {label} | {c['miou']:.4f} | {c['hard_miou']:.4f} | {hs:.4f} | {im:.4f} | {ih:.4f} | {c['sam_oracle_miou']:.4f} | {w500:.4f} |")
        if V.get("vn_v13_1280"):
            lines += ["", "## Kết quả trên tập Test Vàng Việt Nam"]
            if V.get("v12_vn_base"):
                for tag_nm, key in [("v12 @ 640", "v12_640"), ("v12 @ 960", "v12_960"), ("v12 @ 960 + 8-conf", "v12_960_tuned")]:
                    rr = V["v12_vn_base"][key]
                    lines.append(f"- **{tag_nm}**: mIoU **{rr['miou']:.4f}** · lớp khó {rr['hard_miou']:.4f} · SAM oracle {rr['sam_oracle_miou']:.4f}")
            rr13 = V["vn_v13_1280"]
            lines.append(f"- **v13 @ {a.imgsz} + 8-conf**: mIoU **{rr13['miou']:.4f}** · lớp khó {rr13['hard_miou']:.4f} · SAM oracle {rr13['sam_oracle_miou']:.4f}")
            if V.get("vn_v13_960"):
                rr960 = V["vn_v13_960"]
                lines.append(f"- **v13 @ 960 + 8-conf (laptop CPU)**: mIoU **{rr960['miou']:.4f}** · lớp khó {rr960['hard_miou']:.4f}")
        lines += [
            "",
            f"- **QC-13 (6 đặc trưng):** AUC CV `{st['auc_cv']}` ({st['objects']} object) · ngưỡng seed 30/70 `{thr_v13}`.",
            f"- Cổng C BDD: Đỏ {risk_bdd['red']['pct']}% ({risk_bdd['red']['miou']}) < Vàng {risk_bdd['yellow']['pct']}% ({risk_bdd['yellow']['miou']}) < Xanh {risk_bdd['green']['pct']}% ({risk_bdd['green']['miou']}) · cần người {risk_bdd['need_human_pct']}%.",
            f"- Cổng C IDD: Đỏ {risk_idd['red']['pct']}% ({risk_idd['red']['miou']}) < Vàng {risk_idd['yellow']['pct']}% ({risk_idd['yellow']['miou']}) < Xanh {risk_idd['green']['pct']}% ({risk_idd['green']['miou']}) · cần người {risk_idd['need_human_pct']}%.",
        ]
        if risk_vn:
            lines.append(
                f"- Cổng C VN: Đỏ {risk_vn['red']['pct']}% ({risk_vn['red']['miou']}) < Vàng {risk_vn['yellow']['pct']}% ({risk_vn['yellow']['miou']}) < Xanh {risk_vn['green']['pct']}% ({risk_vn['green']['miou']}) · cần người {risk_vn['need_human_pct']}%."
            )
        md = "\n".join(lines) + "\n"
        (out_dir / "summary_compare.md").write_text(md, encoding="utf-8")
        print("\n" + md, flush=True)
        save("v13_qc")

    print("\nHOÀN TẤT v13 GÓI A →", out_dir, flush=True)


if __name__ == "__main__":
    main()
