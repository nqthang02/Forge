"""Chuẩn bị thí nghiệm thật (08/12): chạy 1 lần trên máy local, không train gì.

1. experiments/results/gold_v0_v1.json – model ĐANG DÙNG sau các vòng (Backend đọc "active"/"active_qc"/"active_sam"
   để chọn model, Frontend vẽ bảng v0 vs model đang dùng). Số liệu lấy từ summary.json của p6_rounds (test vàng 200 ảnh).
2. data/splits/experiment_H1.txt, experiment_H2.txt – chia 50 ảnh thí nghiệm thành 2 nửa 25 ảnh, cân TỔNG số object GT
   (tham lam: ảnh nhiều object trước, vào nửa đang ít object hơn). Xác định, chạy lại ra cùng kết quả.
3. Kiểm tra bộ model đang dùng có đủ 3 file trên đĩa (YOLO-World, decoder SAM2, QC).

    python scripts/p7_prepare_pilot.py [--summary ../experiments/results/rounds/vong_7/summary.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline.config import FINETUNED_DIR, PROCESSED_DIR, QC_MODELS_DIR, REPO_ROOT, SPLITS_DIR  # noqa: E402
from m26pipeline.data.split import read_split  # noqa: E402
from m26pipeline.training.sam_finetune import sam_path  # noqa: E402


def latest_summary() -> Path:
    base = REPO_ROOT / "experiments" / "results" / "rounds"
    cands = sorted(base.glob("vong_*/summary.json"), key=lambda p: int(p.parent.name.split("_")[1]))
    if not cands:
        raise SystemExit("Không thấy experiments/results/rounds/vong_*/summary.json")
    return cands[-1]


def write_gold(summary_path: Path) -> dict:
    s = json.loads(summary_path.read_text(encoding="utf-8"))
    act, qc = s["active_model"], s["active_qc"]
    card = next((r for r in s["table"] if r["candidate"] == act), None)
    rnd = None
    if card and card["round"] > 0:
        rnum = card["round"]
        for cand_path in (summary_path.parent / f"round_{rnum}.json",
                          summary_path.parent.parent / f"vong_{rnum}" / f"round_{rnum}.json"):
            if cand_path.is_file():
                rnd = json.loads(cand_path.read_text(encoding="utf-8"))
                break
    full = (rnd or {}).get("learn", {}).get("card") if rnd else None
    if full is None:
        raise SystemExit(f"Không tìm thấy thẻ điểm đầy đủ của {act} (round_N.json cùng thư mục với summary)")
    pick = lambda c: {k: c[k] for k in ("miou", "hard_miou", "classes_found", "sam_oracle_miou", "per_class") if k in c}  # noqa: E731
    out = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model_version": act,
           "split": "gold_calib+gold_report (test vàng 200 ảnh, chỉ chấm)",
           "v0": pick(s["v0_card"]), act: {**pick(full), "hard_set": full.get("hard_set")},
           "active": act, "active_sam": f"sam_{act}", "active_qc": qc,
           "thresholds": s.get("thresholds_from_seed"),
           "note": f"Bộ model = {act}.pt + sam_{act}/sam2.1_t.pt + {qc}.joblib (p6_rounds, {s['rounds_done']} vòng). "
                   "Backend: detect(model_version=active), segment(sam_version=active), qc_masks(qc_model=active_qc)."}
    dst = REPO_ROOT / "experiments" / "results" / "gold_v0_v1.json"
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[1] {dst.relative_to(REPO_ROOT)}: active {act} (mIoU {out[act]['miou']}) · v0 {out['v0']['miou']} · QC {qc}")
    return out


def split_halves() -> None:
    names = read_split(str(SPLITS_DIR), "experiment")
    gt = json.loads((PROCESSED_DIR / "gt_coco_experiment.json").read_text(encoding="utf-8"))
    cat = {c["id"]: c["name"] for c in gt["categories"]}
    fid = {im["id"]: im["file_name"] for im in gt["images"]}
    n_obj, cls = Counter(), {n: Counter() for n in names}
    for an in gt["annotations"]:
        f = fid.get(an["image_id"])
        if f in cls and not an.get("iscrowd"):
            n_obj[f] += 1
            cls[f][cat[an["category_id"]]] += 1
    half = len(names) // 2
    h = {"H1": [], "H2": []}
    tot = {"H1": 0, "H2": 0}
    for f in sorted(names, key=lambda x: (-n_obj[x], x)):
        k = min((k for k in h if len(h[k]) < (half if k == "H1" else len(names) - half)), key=lambda k: (tot[k], k))
        h[k].append(f)
        tot[k] += n_obj[f]
    for k, fs in h.items():
        (SPLITS_DIR / f"experiment_{k}.txt").write_text("\n".join(sorted(fs)) + "\n", encoding="utf-8")
        c = sum((cls[f] for f in fs), Counter())
        print(f"[2] experiment_{k}.txt: {len(fs)} ảnh · {tot[k]} object · {dict(sorted(c.items()))}")
    assert not set(h["H1"]) & set(h["H2"]) and len(h["H1"]) + len(h["H2"]) == len(names)


def check_bundle(g: dict) -> None:
    act, qc = g["active"], g["active_qc"]
    files = {"YOLO-World": FINETUNED_DIR / f"{act}.pt", "SAM2 decoder": sam_path(act), "QC": QC_MODELS_DIR / f"{qc}.joblib"}
    miss = [f"{k}: {p}" for k, p in files.items() if not p.is_file()]
    if miss:
        mv = int(act[1:]) - 1
        qv = int(qc.split("-")[1]) - 1 if "-" in qc else mv
        hint = f"Vong{mv}/ (model) & Vong{qv}/ (QC)" if qv != mv else f"Vong{mv}/"
        print(f"[3] CHƯA ĐỦ bộ model trên máy này – tải từ Drive m26_rounds/{hint}:\n    " + "\n    ".join(miss))
    else:
        print(f"[3] Đủ bộ model {act} + sam_{act} + {qc}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--summary", default="", help="summary.json của p6_rounds (mặc định: vong_N mới nhất)")
    a = ap.parse_args()
    g = write_gold(Path(a.summary) if a.summary else latest_summary())
    split_halves()
    check_bundle(g)


if __name__ == "__main__":
    main()
