"""Nâng cấp Detector sang YOLO26l (`v12`): train trên trọn 9.092 ảnh BDD + IDD đã xác nhận từ sao lưu Vòng 10.

TUYỆT ĐỐI GIỮ NGUYÊN BACKUP YOLO-WORLD:
  - Chỉ ĐỌC `MyDrive/m26_rounds/ckpt/state.pkl` và `Vong10/` (KHÔNG ghi đè `ckpt/` hay `Vong1..Vong10/`).
  - Mọi file mới và mốc sao lưu của v12 lưu riêng vào `<rounds-dir>/Vong11_yolo26/` (`ckpt_v12/state.pkl`).

4 mốc sao lưu độc lập (--resume chạy tiếp ngay khi bị ngắt):
  1. v12_yolo : train yolo26l.pt trên seed (1.500 BDD) + 7.592 ảnh đã xác nhận (BDD+IDD) = 9.092 ảnh
                (imgsz=960, epochs=40, patience=10, batch=16) → lưu ngay Vong11_yolo26/v12.pt
  2. v12_sam  : fine-tune decoder SAM2 (sam_v12, 2 epoch xuất phát từ sam_v11) → lưu ngay Vong11_yolo26/sam_v12__sam2.1_t.pt
  3. v12_eval : chấm v12 trên cả 3 tập test (BDD vàng 200 · lớp khó 160 · IDD 300), đối chứng sòng phẳng
                v12 vs v11 vs v9 vs v0 (bootstrap 90% accept_boot) → lưu ngay
  4. v12_qc   : học lại qc-12 (lỗi v12 trên seed + kho phản hồi tích lũy), đo Cổng C trên BDD vàng & IDD,
                xuất round_11_yolo26.json + summary_compare.md → lưu ngay

    python scripts/p6_v12_yolo26.py --rounds-dir /content/drive/MyDrive/m26_rounds --resume
"""
from __future__ import annotations

import argparse
import json
import pickle
import shutil
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import p6_rounds as r6  # noqa: E402
from m26pipeline import CLASSES, compute_miou, finetune, load_config  # noqa: E402
from m26pipeline.config import FINETUNED_DIR, PROCESSED_DIR, QC_MODELS_DIR, SPLITS_DIR  # noqa: E402
from m26pipeline.data.bdd100k import subset_coco  # noqa: E402
from m26pipeline.data.split import read_split  # noqa: E402
from m26pipeline.training.qc_train import train_qc  # noqa: E402
from m26pipeline.training.sam_finetune import finetune_sam, sam_path, samples_from_coco  # noqa: E402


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


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rounds-dir", required=True, help="thư mục m26_rounds trên Drive (chứa ckpt/ và Vong10/)")
    ap.add_argument("--out", default="", help="thư mục lưu riêng cho v12 (mặc định <rounds-dir>/Vong11_yolo26)")
    ap.add_argument("--runs", default="/content/runs_v12", help="thư mục tạm cho dữ liệu YOLO + log train")
    ap.add_argument("--base-yolo", default="yolo26l.pt", help="weight pretrained detector (mặc định yolo26l.pt)")
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--patience", type=int, default=10)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr0", type=float, default=0.0,
                    help="learning rate ban đầu khi warm-start tiếp (>0 sẽ bật AdamW + cos_lr + warmup=2)")
    ap.add_argument("--sam-epochs", type=int, default=2, help="epoch decoder SAM2 (0 = tái dùng thẳng sam_v11)")
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()

    rounds_dir = Path(a.rounds_dir)
    out_dir = Path(a.out) if a.out else rounds_dir / "Vong11_yolo26"
    out_dir.mkdir(parents=True, exist_ok=True)
    ck_file = out_dir / "ckpt_v12" / "state.pkl"
    runs = Path(a.runs)
    t0 = time.time()

    # 1. Đọc sao lưu Vòng 10 (CHỈ ĐỌC – không chạm ckpt/state.pkl hay Vong1..Vong10/)
    old_ck = rounds_dir / "ckpt" / "state.pkl"
    assert old_ck.is_file(), f"Thiếu sao lưu Vòng 10 ở {old_ck}"
    S_old = pickle.loads(old_ck.read_bytes())
    assert "r10_report" in S_old.get("done", []), f"Sao lưu chưa xong Vòng 10: {S_old.get('done', [])[-5:]}"
    confirmed: list[str] = list(S_old["confirmed"])
    thr: dict = dict(S_old["thr"])
    print(f"[CHỈ ĐỌC VÒNG 10] active={S_old['active']} · qc={S_old['qc']} · confirmed={len(confirmed)} ảnh · thr={thr}", flush=True)

    # 2. Nạp dữ liệu chuẩn (giống hệt p6_rounds.py)
    seed_names = read_split(str(SPLITS_DIR), "train")
    seed_paths = [r6.TRAIN_DIR / n for n in seed_names]
    seed_det = subset_coco(r6.jload(PROCESSED_DIR / "det_100k_train_coco.json"), seed_names)
    seed_gt = subset_coco(r6.jload(PROCESSED_DIR / "gt_coco_train.json"), seed_names)

    pool_all = read_split(str(SPLITS_DIR), "pool")
    gt_pool, det_pool = r6.jload(PROCESSED_DIR / "gt_coco_pool.json"), r6.jload(PROCESSED_DIR / "det_coco_pool.json")
    idd_parts = ["idd_pool"] + sorted((p.stem for p in SPLITS_DIR.glob("idd_pool[0-9]*.txt")),
                                      key=lambda s: int(s[len("idd_pool"):]))
    idd_pool, gt_idd_pool = [], None
    for part in idd_parts:
        names = read_split(str(SPLITS_DIR), part)
        g = subset_coco(r6.jload(PROCESSED_DIR / f"gt_coco_{part}.json"), names)
        idd_pool += names
        gt_idd_pool = g if gt_idd_pool is None else r6._merge(gt_idd_pool, g)
    gt_pool = r6._merge(gt_pool, gt_idd_pool)
    det_pool = r6._merge(det_pool, r6.det_from_gt(gt_idd_pool))

    test_names = read_split(str(SPLITS_DIR), "gold_calib") + read_split(str(SPLITS_DIR), "gold_report")
    test_paths = [r6.VAL_DIR / n for n in test_names]
    gt_test = subset_coco(r6._merge(r6.jload(PROCESSED_DIR / "gt_coco_gold_calib.json"),
                                    r6.jload(PROCESSED_DIR / "gt_coco_gold_report.json")), test_names)
    hard_names = read_split(str(SPLITS_DIR), "gold_hard")
    hard_paths = [r6.TRAIN_DIR / n for n in hard_names]
    gt_hard = subset_coco(r6.jload(PROCESSED_DIR / "gt_coco_gold_hard.json"), hard_names)
    idd_test_names = read_split(str(SPLITS_DIR), "idd_test")
    idd_test_paths = [r6.IDD_DIR / n for n in idd_test_names]
    gt_idd_test = subset_coco(r6.jload(PROCESSED_DIR / "gt_coco_idd_test.json"), idd_test_names)

    # Chống rò dữ liệu tuyệt đối
    train_set = set(seed_names) | set(confirmed)
    assert not train_set & set(test_names), "RÒ DỮ LIỆU: tập train trùng test vàng BDD"
    assert not train_set & set(hard_names), "RÒ DỮ LIỆU: tập train trùng test lớp khó"
    assert not train_set & set(idd_test_names), "RÒ DỮ LIỆU: tập train trùng test IDD"
    print(f"Dữ liệu sạch (0 rò test): train {len(seed_names)} seed + {len(confirmed)} confirmed = {len(train_set)} ảnh · "
          f"test {len(test_names)} BDD vàng + {len(hard_names)} lớp khó + {len(idd_test_names)} IDD", flush=True)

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

    # 3. Khôi phục tiến độ v12 (nếu --resume)
    V = pickle.loads(ck_file.read_bytes()) if (a.resume and ck_file.is_file()) else {"done": [], "started": r6.now()}
    if V["done"]:
        print(f"[KHÔI PHỤC v12] đã xong: {V['done']}", flush=True)

    def step(key: str) -> bool:
        return key not in V["done"]

    def save(key: str) -> None:
        V["done"].append(key)
        _save_state(ck_file, V)
        print(f"  [sao lưu v12] {key} ({round((time.time() - t0) / 60, 1)} phút)", flush=True)

    v12_pt_drive = out_dir / "v12.pt"
    sam_v12_drive = out_dir / "sam_v12__sam2.1_t.pt"
    qc_12_drive = out_dir / "qc-12.joblib"

    # ================= Mốc 1: Train YOLO26l → v12.pt (sao lưu từng epoch thẳng lên Drive)
    if step("v12_yolo"):
        yolo_bdir = out_dir / "yolo_ep_ckpt"
        prog_file = yolo_bdir / "progress.json"
        done_ep = 0
        if a.resume and prog_file.is_file() and (yolo_bdir / "last.pt").is_file():
            try:
                done_ep = int(json.loads(prog_file.read_text(encoding="utf-8")).get("epochs_done", 0))
            except (OSError, ValueError):
                done_ep = 0
        if done_ep >= a.epochs:
            best = str(next((p for p in (yolo_bdir / "best_overall.pt", yolo_bdir / "best.pt", yolo_bdir / "last.pt") if p.is_file())))
            print(f"\n== MỐC 1 · Khôi phục đủ {done_ep}/{a.epochs} epoch YOLO trên Drive → dùng {best}", flush=True)
        else:
            rem = a.epochs - done_ep
            if done_ep > 0:
                resume_pt = runs / "resume_base.pt"
                _atomic_copy(yolo_bdir / "last.pt", resume_pt)
                base_use = str(resume_pt)
                print(f"\n== MỐC 1 · Khôi phục YOLO26l từ epoch {done_ep}/{a.epochs} → chạy tiếp {rem} epoch còn lại "
                      f"(imgsz={a.imgsz}, batch={a.batch}, patience={a.patience})", flush=True)
            else:
                base_p = Path(a.base_yolo)
                if base_p.is_file():
                    local_base = runs / "base_init.pt"
                    _atomic_copy(base_p, local_base)
                    base_use = str(local_base)
                else:
                    base_use = a.base_yolo
                print(f"\n== MỐC 1 · Train {a.base_yolo} → v12 ({len(train_set)} ảnh, {a.epochs} epoch, patience={a.patience}, "
                      f"imgsz={a.imgsz}, batch={a.batch}, lr0={a.lr0 or 'auto'}, sao lưu Drive sau mỗi epoch)", flush=True)
            train_coco = r6._merge(seed_det, r6.boxes_coco(det_entries(confirmed)))
            tc = runs / "train_v12_coco.json"
            tc.parent.mkdir(parents=True, exist_ok=True)
            tc.write_text(json.dumps(train_coco), encoding="utf-8")
            tr_names = [im["file_name"] for im in train_coco["images"]]
            img_dir = r6.link_images(tr_names, runs / "imgs_v12")
            extra_kw = {"optimizer": "AdamW", "lr0": a.lr0, "lrf": 0.01, "cos_lr": True, "warmup_epochs": 2.0} if a.lr0 > 0 else {}
            best = finetune(str(tc), base_use, str(runs / "yolo_v12"), images_dir=str(img_dir),
                            epochs=rem, imgsz=a.imgsz, batch=a.batch, patience=a.patience,
                            backup_dir=str(yolo_bdir), prev_done=done_ep, total_epochs=a.epochs, **extra_kw)
        FINETUNED_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(best, FINETUNED_DIR / "v12.pt")
        _atomic_copy(FINETUNED_DIR / "v12.pt", v12_pt_drive)
        save("v12_yolo")

    # ================= Mốc 2: SAM2 decoder (sao lưu từng epoch lên Drive; sam_epochs=0 → tái dùng thẳng sam_v11)
    if step("v12_sam"):
        sam_v11_src = rounds_dir / "Vong10" / "sam_v11__sam2.1_t.pt"
        if not _restore_file(sam_v11_src, sam_path("v11")):
            alt = rounds_dir / "ckpt" / "models" / f"sam_{S_old['active']}__sam2.1_t.pt"
            assert _restore_file(alt, sam_path("v11")), f"Không tìm thấy {sam_v11_src} hay {alt}"
            print(f"  (dùng dự phòng {alt.name})", flush=True)
        if a.sam_epochs <= 0:
            print("\n== MỐC 2 · Tái dùng thẳng sam_v11 (oracle 87.8%) làm sam_v12 (sam-epochs=0, tiết kiệm CU)", flush=True)
            _atomic_copy(sam_path("v11"), sam_path("v12"))
        else:
            print(f"\n== MỐC 2 · Fine-tune decoder SAM2 sam_v12 từ sam_v11 ({a.sam_epochs} epoch, sao lưu sau mỗi epoch)", flush=True)
            samples = samples_from_coco(seed_gt, str(r6.TRAIN_DIR)) + r6.sam_samples(subset_coco(gt_pool, confirmed))
            print(f"  SAM2 samples: {len(samples)} ảnh", flush=True)
            finetune_sam(samples, "v12", "v11", epochs=a.sam_epochs, log_every=500,
                         ckpt_dir=str(out_dir / "sam_ep_ckpt"))
        _atomic_copy(sam_path("v12"), sam_v12_drive)
        save("v12_sam")

    # Đảm bảo v12.pt và sam_v12 có mặt trên máy Colab khi resume từ mốc 3/4
    assert _restore_file(v12_pt_drive, FINETUNED_DIR / "v12.pt"), f"Thiếu {v12_pt_drive}"
    assert _restore_file(sam_v12_drive, sam_path("v12")), f"Thiếu {sam_v12_drive}"

    # ================= Mốc 3: Chấm đối chứng v12 vs v11 vs v9 vs v0 trên cả 3 tập test
    if step("v12_eval"):
        print("\n== MỐC 3 · Chấm v12 trên cả 3 tập test (BDD vàng 200 · lớp khó 160 · IDD 300)", flush=True)
        V["test_v12"] = r6.run_images(test_paths, "v12", "test vàng ")
        c_v12 = r6.card(V["test_v12"], gt_test, test_paths, "v12")
        V["hard_v12"] = r6.run_images(hard_paths, "v12", "test lớp khó ")
        rh = compute_miou(r6.ai_coco(V["hard_v12"]), gt_hard)
        pch = {c: round(rh.per_class.get(c, 0.0), 4) for c in r6.HARD}
        c_v12["hard_set"] = {"images": len(hard_names), "hard_miou": round(float(np.mean(list(pch.values()))), 4),
                             "miou": round(rh.miou, 4), "per_class": pch}
        V["idd_v12"] = r6.run_images(idd_test_paths, "v12", "test IDD ")
        ri = compute_miou(r6.ai_coco(V["idd_v12"]), gt_idd_test)
        pci = {c: round(ri.per_class.get(c, 0.0), 4) for c in CLASSES}
        c_v12["idd_set"] = {"images": len(idd_test_names), "miou": round(ri.miou, 4),
                            "hard_miou": round(float(np.mean([pci[c] for c in r6.HARD])), 4), "per_class": pci}
        V["card_v12"] = c_v12

        # Lấy items đối chứng của v9 và v11 (có sẵn trong S_old; nếu thiếu v11 thì chấm bù từ Vong10/)
        if "v11" not in S_old["test_items"]:
            assert _restore_file(rounds_dir / "Vong10" / "v11.pt", FINETUNED_DIR / "v11.pt")
            assert _restore_file(rounds_dir / "Vong10" / "sam_v11__sam2.1_t.pt", sam_path("v11"))
            v11_test = r6.run_images(test_paths, "v11", "chấm bù v11 test vàng ")
            v11_hard = r6.run_images(hard_paths, "v11", "chấm bù v11 lớp khó ")
            v11_idd = r6.run_images(idd_test_paths, "v11", "chấm bù v11 IDD ")
            c_v11 = r6.jload(rounds_dir / "Vong10" / "round_10.json")["learn"]["card"]
        else:
            v11_test, v11_hard, v11_idd, c_v11 = (S_old["test_items"]["v11"], S_old["hard_items"]["v11"],
                                                  S_old["idd_items"]["v11"], S_old["cards"]["v11"])

        ok_v11, why_v11, ci_v11 = r6.accept_boot(
            V["test_v12"], v11_test, gt_test, c_v12, c_v11, S_old["cards"]["v0"],
            hard_pair=(V["hard_v12"], v11_hard, gt_hard),
            idd_pair=(V["idd_v12"], v11_idd, gt_idd_test),
            idd_only=False,
        )
        ok_v9, why_v9, ci_v9 = r6.accept_boot(
            V["test_v12"], S_old["test_items"]["v9"], gt_test, c_v12, S_old["cards"]["v9"], S_old["cards"]["v0"],
            hard_pair=(V["hard_v12"], S_old["hard_items"]["v9"], gt_hard),
            idd_pair=(V["idd_v12"], S_old["idd_items"]["v9"], gt_idd_test),
            idd_only=False,
        )
        V["vs_v11"] = {"accepted": ok_v11, "reason": why_v11, "delta_ci90": ci_v11, "prev_card": c_v11}
        V["vs_v9"] = {"accepted": ok_v9, "reason": why_v9, "delta_ci90": ci_v9, "prev_card": S_old["cards"]["v9"]}
        V["v0_card"] = S_old["cards"]["v0"]
        print(f"  v12 (yolo26l): BDD {c_v12['miou']} (khó {c_v12['hard_miou']}) · hard_set {c_v12['hard_set']['hard_miou']} "
              f"· IDD {c_v12['idd_set']['miou']} (khó {c_v12['idd_set']['hard_miou']}) · SAM {c_v12['sam_oracle_miou']}", flush=True)
        print(f"  v12 vs v11 → {'NHẬN' if ok_v11 else 'KHÔNG NHẬN'} ({why_v11})", flush=True)
        print(f"  v12 vs v9  → {'NHẬN' if ok_v9 else 'KHÔNG NHẬN'} ({why_v9})", flush=True)
        save("v12_eval")

    # ================= Mốc 4: Học lại qc-12 + kiểm chứng Cổng C + xuất báo cáo
    if step("v12_qc"):
        print("\n== MỐC 4 · Học lại qc-12 (lỗi v12 trên seed + kho phản hồi tích lũy) & kiểm chứng Cổng C", flush=True)
        wrong_iou = float(load_config()["qc_masks"]["wrong_iou"])
        seed_items = r6.run_images(seed_paths, "v12", "seed v12 ")
        info_s, Xs, ys = r6.label_chunked(seed_items, seed_gt, wrong_iou)
        fx = [x for x in S_old["fb_X"] if len(x)]
        fy = [y for y in S_old["fb_y"] if len(y)]
        st = train_qc(np.r_[(Xs, *fx)], np.r_[(ys, *fy)], "qc-12")
        _atomic_copy(QC_MODELS_DIR / "qc-12.joblib", qc_12_drive)

        # Kiểm chứng Cổng C trên BDD vàng & IDD bằng ĐÚNG ngưỡng cố định từ seed của quy trình
        risk_bdd = r6.risk_report(V["test_v12"], r6.gate_c(V["test_v12"], "qc-12", thr), gt_test)
        risk_idd = r6.risk_report(V["idd_v12"], r6.gate_c(V["idd_v12"], "qc-12", thr), gt_idd_test)
        V["qc_12"] = {"qc_model": "qc-12", "objects": st["objects"], "v12_seed_objects": int(len(ys)),
                      "feedback_objects": int(sum(map(len, fy))), "auc_cv": st["auc_cv"], "wrong_rate": st["wrong_rate"],
                      "thresholds_used": thr}
        V["test_risk_bdd"] = risk_bdd
        V["test_risk_idd"] = risk_idd

        report = {
            "experiment": "v12_yolo26l",
            "detector_base": a.base_yolo,
            "sam_base": "sam_v11",
            "train_images": len(train_set),
            "train_cfg": {"epochs": a.epochs, "patience": a.patience, "imgsz": a.imgsz, "batch": a.batch,
                          "sam_epochs": a.sam_epochs},
            "started": V["started"],
            "finished": r6.now(),
            "minutes": round((time.time() - t0) / 60, 1),
            "v0_card": V["v0_card"],
            "v9_card": V["vs_v9"]["prev_card"],
            "v11_card": V["vs_v11"]["prev_card"],
            "v12_card": V["card_v12"],
            "vs_v11": {k: V["vs_v11"][k] for k in ("accepted", "reason", "delta_ci90")},
            "vs_v9": {k: V["vs_v9"][k] for k in ("accepted", "reason", "delta_ci90")},
            "qc": V["qc_12"],
            "test_risk_bdd": risk_bdd,
            "test_risk_idd": risk_idd,
        }
        r6.jsave(out_dir / "round_11_yolo26.json", report)

        # Bảng Markdown so sánh trực diện v0 vs v9 vs v11 vs (v12_18ep nếu có) vs v12 mới
        rows = [("v0 (YOLOv8s-World gốc)", V["v0_card"]),
                ("v9 (Vòng 8 – active)", V["vs_v9"]["prev_card"]),
                ("v11 (Vòng 10 – YOLOv8s-World)", V["vs_v11"]["prev_card"])]
        prev18_json = rounds_dir / "Vong11_yolo26" / "round_11_yolo26.json"
        if out_dir.resolve() != (rounds_dir / "Vong11_yolo26").resolve() and prev18_json.is_file():
            try:
                rows.append(("v12 (YOLO26l · 18 epoch)", r6.jload(prev18_json)["v12_card"]))
            except (OSError, KeyError, json.JSONDecodeError):
                pass
        rows.append(("**v12 (YOLO26l · +22ep = 40ep + sam_v12)**" if a.lr0 > 0 else "**v12 (YOLO26l + sam_v12)**", V["card_v12"]))
        lines = [
            f"# Đối chứng nâng cấp Detector: `v12 ({a.base_yolo})` vs `v11` vs `v9` vs `v0`",
            "",
            f"- Dữ liệu train: **{len(train_set)} ảnh** (1.500 seed + 7.592 confirmed BDD+IDD), `imgsz={a.imgsz}`, `epochs={a.epochs}`, `patience={a.patience}`, `batch={a.batch}`.",
            f"- `v12 vs v11`: **{'NHẬN ✅' if V['vs_v11']['accepted'] else 'KHÔNG NHẬN ❌'}** — {V['vs_v11']['reason']}",
            f"- `v12 vs v9`: **{'NHẬN ✅' if V['vs_v9']['accepted'] else 'KHÔNG NHẬN ❌'}** — {V['vs_v9']['reason']}",
            "",
            "| Model | BDD vàng mIoU | BDD lớp khó | Lớp khó 160 (`hard_set`) | IDD 300 mIoU | IDD lớp khó | SAM2 oracle | Gộp 500 (BDD+IDD) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for label, c in rows:
            hs = (c.get("hard_set") or {}).get("hard_miou", 0.0)
            im = (c.get("idd_set") or {}).get("miou", 0.0)
            ih = (c.get("idd_set") or {}).get("hard_miou", 0.0)
            w500 = (200 * c["miou"] + 300 * im) / 500
            lines.append(f"| {label} | {c['miou']:.4f} | {c['hard_miou']:.4f} | {hs:.4f} | {im:.4f} | {ih:.4f} | {c['sam_oracle_miou']:.4f} | {w500:.4f} |")
        lines += [
            "",
            f"- **QC-12:** AUC CV `{st['auc_cv']}` ({st['objects']} object). "
            f"Cổng C test vàng BDD: Đỏ {risk_bdd['red']['pct']}% ({risk_bdd['red']['miou']}) < "
            f"Vàng {risk_bdd['yellow']['pct']}% ({risk_bdd['yellow']['miou']}) < "
            f"Xanh {risk_bdd['green']['pct']}% ({risk_bdd['green']['miou']}) · cần người {risk_bdd['need_human_pct']}%.",
            f"- Cổng C test IDD: Đỏ {risk_idd['red']['pct']}% ({risk_idd['red']['miou']}) < "
            f"Vàng {risk_idd['yellow']['pct']}% ({risk_idd['yellow']['miou']}) < "
            f"Xanh {risk_idd['green']['pct']}% ({risk_idd['green']['miou']}) · cần người {risk_idd['need_human_pct']}%.",
        ]
        md = "\n".join(lines) + "\n"
        (out_dir / "summary_compare.md").write_text(md, encoding="utf-8")
        print("\n" + md, flush=True)
        save("v12_qc")

    print("\nHOÀN TẤT v12 (YOLO26l) →", out_dir, flush=True)


if __name__ == "__main__":
    main()
