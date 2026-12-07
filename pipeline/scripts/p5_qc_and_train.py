"""Phần 5: model chấm nhãn, kiểm chứng QC, oracle box, đường công sức, kho phản hồi, v0 vs v1.

LƯU Ý (sơ đồ chốt 07/12): luồng chính giờ là `p6_rounds.py` (QC khởi động từ seed với IoU < 0,7, học lại
sau mỗi vòng, test vàng chỉ đánh giá). Script này giữ làm công cụ đo lẻ (qc-by-risk, feedback, effort-curve)
và là bản ghi số liệu 06/12; các lệnh train-qc/oracle trên gold_calib dưới đây thuộc luồng cũ.

Chạy từ thư mục pipeline/ (trước đó chạy p2 cho split tương ứng, ví dụ `p2_run_pipeline.py --split gold_calib --n 100`):

    python scripts/p5_qc_and_train.py train-qc      --split gold_calib    # C-10 → models/qc/qc-1.joblib + qc_calibration.json
    python scripts/p5_qc_and_train.py oracle        --split gold_calib    # C-10 → oracle_box.json
    python scripts/p5_qc_and_train.py effort-curve  --split gold_report   # C-11 → effort_curve.json (rule vs learned)
    python scripts/p5_qc_and_train.py qc-by-risk    --split experiment    # C-10 → qc_by_risk.json (split khác: qc_by_risk_<split>.json) (cần p3 cho split đó)
    python scripts/p5_qc_and_train.py feedback      --split experiment    # C-13 → feedback_<split>.jsonl (cần export CVAT)
    python scripts/p5_qc_and_train.py retrain-qc    --feedback experiment # V1 học lại QC → models/qc/qc-2.joblib
    python scripts/p5_qc_and_train.py effort-curve  --split gold_report --name qc-2   # so qc-2 với rule (và qc-1)
    python scripts/p5_qc_and_train.py gold          --models v0 v1        # C-12 → gold_v0_v1.json

Mọi file kết quả ghi vào experiments/results/ (định dạng SRS 5.4).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline import CLASSES, compute_miou, evaluate_gold, load_config, segment, to_coco  # noqa: E402
from m26pipeline.config import DATA_DIR, OUTPUTS_DIR, PROCESSED_DIR, QC_MODELS_DIR, REPO_ROOT, SPLIT_IMAGE_DIRS  # noqa: E402
from m26pipeline.export.cvat_io import load_coco, merge_coco  # noqa: E402
from m26pipeline.metrics.miou import per_image_iou  # noqa: E402
from m26pipeline.training.qc_train import effort_curve, feedback_records, label_objects, rule_p_wrong, train_qc, write_json  # noqa: E402
from m26pipeline.types import RLE, Box, ImageQC, MaskResult, to_dict  # noqa: E402

RESULTS = REPO_ROOT / "experiments" / "results"


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load(split: str) -> tuple[list[dict], dict]:
    p2 = OUTPUTS_DIR / "scripts" / "p2" / split / "results.json"
    gt = PROCESSED_DIR / f"gt_coco_{split}.json"
    for need in (p2, gt):
        if not need.is_file():
            sys.exit(f"[LỖI] Thiếu {need}. Chạy p1_prepare_data.py / p2_run_pipeline.py --split {split} trước.")
    return json.loads(p2.read_text(encoding="utf-8")), json.loads(gt.read_text(encoding="utf-8"))


def ai_coco(items: list[dict]) -> dict:
    qcs = [ImageQC(it["image"], "green", 1.0, [MaskResult(**{**o, "mask": RLE(**o["mask"])}) for o in it["objects"]])
           for it in items]
    return to_coco(qcs, {q.image_id: q.image_id for q in qcs}, CLASSES, {it["image"]: tuple(it["size"]) for it in items})


def cmd_train_qc(a) -> None:
    if a.split != "gold_calib":  # experiment dùng để kiểm chứng Cổng C, gold_report chỉ để đánh giá
        sys.exit("[CẤM] model chấm nhãn chỉ train trên gold_calib (SRS 4.3); học lại dùng lệnh retrain-qc")
    items, gt = load(a.split)
    cfg = load_config()["qc_masks"]
    _, X, y = label_objects(items, gt, float(cfg["wrong_iou"]))
    stats = train_qc(X, y, a.name)
    stats.pop("cv_prob", None)
    out = {"generated_at": now(), "model_version": "v0", "split": a.split, **stats,
           "features": ["box_mask_iou", "sam_score", "log_area", "suspect"]}
    # Hiệu chỉnh ngưỡng Đỏ/Xanh (bước "hiệu chỉnh" của test vàng): phân vị 30/70 của điểm ảnh
    # (1 − trung bình P(sai)) trên chính split hiệu chỉnh, mỗi chế độ một cặp → chép vào default.yaml.
    from m26pipeline import qc_masks
    root = SPLIT_IMAGE_DIRS.get(a.split)
    for mode, qc_model, keys in (("rule", None, ("red_below", "green_from")),
                                 ("learned", a.name, ("learned_red_below", "learned_green_from"))):
        scores = []
        for it in items:
            ms = [MaskResult(**{**o, "mask": RLE(**o["mask"])}) for o in it["objects"]]
            path = str(root / it["image"]) if root and (root / it["image"]).is_file() else None
            scores.append(qc_masks(it["image"], ms, [], cfg, qc_model=qc_model, image_path=path).score)
        lo, hi = np.percentile(scores, [30, 70])
        out[f"suggested_{mode}"] = {keys[0]: round(float(lo), 3), keys[1]: round(float(hi), 3)}
        out[f"config_{mode}"] = {k: cfg[k] for k in keys}
    # Khóa gốc theo SRS 5.4: ngưỡng ĐANG DÙNG của chế độ learned (Cổng C chạy learned)
    out["red_below"], out["green_from"] = cfg["learned_red_below"], cfg["learned_green_from"]
    out["note"] = ("Điểm ảnh = 1 − trung bình P(sai). suggested_* = phân vị 30/70 trên split hiệu chỉnh; "
                   "config_* = ngưỡng đang dùng trong configs/default.yaml.")
    write_json(RESULTS / "qc_calibration.json", out)
    print(json.dumps(out, indent=2, ensure_ascii=False))


def cmd_oracle(a) -> None:
    items, gt = load(a.split)
    names = {c["id"]: c["name"] for c in gt["categories"]}
    by_img: dict[int, list] = {}
    for an in gt["annotations"]:
        if not an.get("iscrowd"):
            by_img.setdefault(an["image_id"], []).append(an)
    wanted = {it["image"] for it in items}
    root = SPLIT_IMAGE_DIRS.get(a.split)
    oracle_items = []
    for im in gt["images"]:
        if im["file_name"] not in wanted:
            continue
        boxes = [Box(names[an["category_id"]], list(map(float, an["bbox"])), 1.0) for an in by_img.get(im["id"], [])]
        masks = segment(str(root / im["file_name"]), boxes)
        oracle_items.append({"image": im["file_name"], "size": [im["height"], im["width"]],
                             "objects": to_dict(masks)})
        print(f"oracle {len(oracle_items)}/{len(wanted)}")
    pipe, orac = compute_miou(ai_coco(items), gt), compute_miou(ai_coco(oracle_items), gt)
    out = {"generated_at": now(), "model_version": "v0", "split": a.split,
           "pipeline_miou": round(pipe.miou, 4), "oracle_miou": round(orac.miou, 4),
           "per_class": {c: {"pipeline": round(pipe.per_class.get(c, 0.0), 4), "oracle": round(orac.per_class.get(c, 0.0), 4)}
                         for c in CLASSES if c in pipe.per_class or c in orac.per_class},
           "note": "Box GT = vùng liền nhau cùng lớp khi dùng nhãn semantic (xấp xỉ khi hai vật chạm nhau)."}
    write_json(RESULTS / "oracle_box.json", out)
    print(json.dumps(out, indent=2, ensure_ascii=False))


def cmd_effort(a) -> None:
    import joblib

    from m26pipeline import qc_masks

    items, gt = load(a.split)
    cfg = load_config()["qc_masks"]
    _, X, y = label_objects(items, gt, float(cfg["wrong_iou"]))
    # Đường rule = p_wrong THẬT của Cổng C chế độ rule (có small/night/recovered), cùng thứ tự label_objects
    gt_names, root, rule = {im["file_name"] for im in gt["images"]}, SPLIT_IMAGE_DIRS.get(a.split), []
    for it in items:
        if it["image"] in gt_names:
            ms = [MaskResult(**{**o, "mask": RLE(**o["mask"])}) for o in it["objects"]]
            path = str(root / it["image"]) if root and (root / it["image"]).is_file() else None
            rule += [o.p_wrong for o in qc_masks(it["image"], ms, [], cfg, image_path=path).objects]
    out = {"generated_at": now(), "model_version": "v0", "split": a.split, "objects": int(len(y)),
           "wrong_rate": round(float(y.mean()), 4) if len(y) else None,
           "rule": effort_curve(np.array(rule, float), y)}
    model_file = QC_MODELS_DIR / f"{a.name}.joblib"
    if model_file.is_file():
        out["learned"] = effort_curve(joblib.load(model_file).predict_proba(X)[:, 1], y)
        out["qc_model"] = a.name
    else:
        out["learned"] = None
        print(f"[CHÚ Ý] Chưa có {model_file} → chỉ có đường rule")
    write_json(RESULTS / ("effort_curve.json" if a.name == "qc-1" else f"effort_curve_{a.name}.json"), out)
    print(json.dumps({k: v for k, v in out.items() if k not in ("rule", "learned")}, indent=2, ensure_ascii=False))


def cmd_qc_by_risk(a) -> None:
    items, gt = load(a.split)
    qc_file = OUTPUTS_DIR / "scripts" / "p3" / a.split / "qc.json"
    if not qc_file.is_file():
        sys.exit(f"[LỖI] Thiếu {qc_file}. Chạy p3_export_cvat.py --split {a.split} trước.")
    qc = {r["image_id"]: r for r in json.loads(qc_file.read_text(encoding="utf-8"))}
    per_img = per_image_iou(ai_coco(items), gt)
    summ = qc_file.parent / "summary.json"
    qc_name = json.loads(summ.read_text(encoding="utf-8")).get("qc_model") if summ.is_file() else None
    out = {"generated_at": now(), "model_version": "v0", "qc_model": qc_name or next(iter(qc.values()))["qc_mode"],
           "batch": a.split}
    for risk in ("red", "yellow", "green"):
        vals = [float(np.mean(list(d.values()))) for n, d in per_img.items() if d and qc.get(n, {}).get("risk") == risk]
        out[risk] = {"miou": round(float(np.mean(vals)), 4) if vals else None, "images": len(vals)}
    write_json(RESULTS / ("qc_by_risk.json" if a.split == "experiment" else f"qc_by_risk_{a.split}.json"), out)  # SRS 5.4: tên gốc = batch thí nghiệm
    print(json.dumps(out, indent=2, ensure_ascii=False))


def cmd_feedback(a) -> None:
    items, _ = load(a.split)
    exp = DATA_DIR / "cvat_exports" / a.split
    parts = [c for k in ("pilot_h1", "pilot_h2") if (exp / k).is_dir() and (c := load_coco(exp / k))]
    if not parts:
        sys.exit(f"[LỖI] Chưa có export Pilot trong {exp}")
    rows = feedback_records(items, merge_coco(parts))
    out = RESULTS / f"feedback_{a.split}.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    from collections import Counter
    print(dict(Counter(r["action"] for r in rows)), "→", out)


def cmd_retrain_qc(a) -> None:
    """Vòng V1 (Học lại QC): gộp gold_calib + kho phản hồi (feedback_<split>.jsonl) → model chấm nhãn mới.

    Nhãn "sai" của phản hồi: object AI bị xóa, hoặc IoU (AI vs nhãn cuối) < wrong_iou. Object "added" không có
    đặc trưng AI nên bỏ. So sánh với model cũ: chạy `effort-curve --name <tên mới>` trên gold_report.
    """
    if "gold_report" in a.feedback:
        sys.exit("[CẤM] phản hồi từ gold_report không được dùng để train (SRS 4.3)")
    cfg = load_config()["qc_masks"]
    wrong_iou = float(cfg["wrong_iou"])
    items, gt = load("gold_calib")
    _, X0, y0 = label_objects(items, gt, wrong_iou)
    Xf, yf = [], []
    for split in a.feedback:
        f = RESULTS / f"feedback_{split}.jsonl"
        if not f.is_file():
            sys.exit(f"[LỖI] Thiếu {f}. Chạy lệnh feedback --split {split} trước (cần export Pilot từ CVAT).")
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("features"):
                Xf.append(r["features"])
                yf.append(1 if r["action"] == "deleted" or r["iou_ai_vs_final"] < wrong_iou else 0)
    X = np.r_[X0, np.array(Xf, float).reshape(-1, 4)]
    y = np.r_[y0, np.array(yf, int)]
    stats = train_qc(X, y, a.name)
    stats.pop("cv_prob", None)
    out = {"generated_at": now(), "model_version": "v0", "base": "gold_calib", "feedback": a.feedback,
           "feedback_objects": len(yf), "feedback_wrong_rate": round(float(np.mean(yf)), 4) if yf else None, **stats,
           "next": f"effort-curve --split gold_report --name {a.name} để so với qc-1 (cùng tập báo cáo)"}
    write_json(RESULTS / f"qc_retrain_{a.name}.json", out)
    print(json.dumps(out, indent=2, ensure_ascii=False))


def cmd_gold(a) -> None:
    res = {}
    for v in a.models:
        r = evaluate_gold(v, limit=a.limit)
        res[v] = {"miou": round(r.miou, 4), "per_class": {k: round(x, 4) for k, x in r.per_class.items()}}
        print(v, res[v]["miou"])
    v0, v1 = res.get("v0"), res.get("v1")
    out = {"generated_at": now(), "model_version": a.models[-1], "split": "gold_report", "v0": v0, "v1": v1,
           "active": "v1" if v0 and v1 and v1["miou"] > v0["miou"] else "v0"}
    write_json(RESULTS / "gold_v0_v1.json", out)
    print(json.dumps(out, indent=2, ensure_ascii=False))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn, split in (("train-qc", cmd_train_qc, "gold_calib"), ("oracle", cmd_oracle, "gold_calib"),
                            ("effort-curve", cmd_effort, "gold_report"), ("qc-by-risk", cmd_qc_by_risk, "experiment"),
                            ("feedback", cmd_feedback, "experiment")):
        p = sub.add_parser(name)
        p.add_argument("--split", default=split)
        p.add_argument("--name", default="qc-1", help="tên model chấm nhãn")
        p.set_defaults(fn=fn)
    r = sub.add_parser("retrain-qc", help="vòng V1: gold_calib + kho phản hồi → model chấm nhãn mới")
    r.add_argument("--feedback", nargs="+", default=["experiment"], help="các batch đã có feedback_<batch>.jsonl")
    r.add_argument("--name", default="qc-2")
    r.set_defaults(fn=cmd_retrain_qc)
    g = sub.add_parser("gold")
    g.add_argument("--models", nargs="+", default=["v0"])
    g.add_argument("--limit", type=int, default=None)
    g.set_defaults(fn=cmd_gold)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
