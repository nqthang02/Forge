"""Phần 4 (C-09, FR-C14): đo Baseline vs Pilot → experiments/results/compare_<tag>.json (đúng dạng SRS 6.4 #16).

Cần trước:
    p2_run_pipeline.py + p3_export_cvat.py cho batch đó (biết rủi ro, nửa, thứ tự frame, mask AI)
    File lấy từ CVAT, đặt theo: data/cvat_exports/<tag>/<kind>/annotations.(zip|json) và events.(csv|json)
        kind ∈ pilot_h1, pilot_h2, baseline_h1, baseline_h2, review_green

Chạy từ thư mục pipeline/:
    .venv/Scripts/python scripts/p4_measure.py --split experiment --reviewer leader

Cách tính: SRS 9.1. Nhãn cuối Pilot = export pilot_h1/h2 (ảnh Đỏ, Vàng) + mask AI của ảnh Xanh.
Thời gian duyệt = sự kiện trong review_green + sự kiện của --reviewer trong job Pilot.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline import CLASSES, compute_miou, parse_cvat_logs, to_coco  # noqa: E402
from m26pipeline.config import DATA_DIR, OUTPUTS_DIR, PROCESSED_DIR, REPO_ROOT  # noqa: E402
from m26pipeline.export.cvat_io import load_coco, merge_coco  # noqa: E402
from m26pipeline.metrics.cvat_logs import polygon_vertex_clicks, read_events  # noqa: E402
from m26pipeline.types import RLE, ImageQC, MaskResult  # noqa: E402

KINDS = ("pilot_h1", "pilot_h2", "baseline_h1", "baseline_h2", "review_green")
# Dấu hiệu dùng AI trong log CVAT (interactor SAM, auto-annotation…). Tên chính xác chốt ở A-03.
AI_SCOPES = ("interactor", "call:function", "lambda", "detector", "auto_annotation")


def objects_per_image(coco: dict) -> dict[str, int]:
    names = {im["id"]: im["file_name"] for im in coco["images"]}
    n = defaultdict(int)
    for a in coco["annotations"]:  # nhãn người làm: đếm hết (cờ iscrowd chỉ có nghĩa ở GT)
        n[names[a["image_id"]]] += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", default="experiment", help="tên batch/split (cũng là tên GT gt_coco_<split>.json)")
    ap.add_argument("--reviewer", default="", help="username CVAT của người duyệt (tách thời gian duyệt khỏi job Pilot)")
    ap.add_argument("--model", default="v0")
    args = ap.parse_args()
    tag = args.split

    p2 = OUTPUTS_DIR / "scripts" / "p2" / tag / "results.json"
    p3 = OUTPUTS_DIR / "scripts" / "p3" / tag
    gt_path = PROCESSED_DIR / f"gt_coco_{tag}.json"
    exp = DATA_DIR / "cvat_exports" / tag
    for need in (p2, p3 / "qc.json", gt_path):
        if not need.exists():
            sys.exit(f"[LỖI] Thiếu {need}")
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    qc = {r["image_id"]: r for r in json.loads((p3 / "qc.json").read_text(encoding="utf-8"))}
    frames = {k: (p3 / "tasks" / f"{k}.txt").read_text(encoding="utf-8").split() for k in KINDS
              if (p3 / "tasks" / f"{k}.txt").is_file()}

    # --- nhãn cuối mỗi nhánh
    exports = {k: load_coco(exp / k) for k in frames if (exp / k).is_dir()}
    missing = [k for k in frames if k != "review_green" and not exports.get(k)]
    if missing:
        sys.exit(f"[LỖI] Thiếu file export COCO cho: {missing} (đặt ở {exp}/<kind>/)")
    green_ids = [i for i, r in qc.items() if r["risk"] == "green"]
    ai = {it["image"]: it for it in json.loads(p2.read_text(encoding="utf-8"))}
    green_qc = [ImageQC(i, "green", qc[i]["score"], [MaskResult(**{**o, "mask": RLE(**o["mask"])}) for o in ai[i]["objects"]])
                for i in green_ids if i in ai]
    green_coco = to_coco(green_qc, {q.image_id: q.image_id for q in green_qc}, CLASSES,
                         {i: tuple(ai[i]["size"]) for i in green_ids if i in ai})
    final = {
        "baseline": merge_coco([exports[k] for k in ("baseline_h1", "baseline_h2") if k in exports]),
        "pilot": merge_coco([exports[k] for k in ("pilot_h1", "pilot_h2") if k in exports] + [green_coco]),
    }
    evals = {b: compute_miou(c, gt) for b, c in final.items()}
    n_obj = {b: objects_per_image(c) for b, c in final.items()}

    # Thứ tự frame THẬT lấy từ file export của CVAT (ảnh sắp theo id = frame + 1), không tin file txt:
    # nếu task tạo tay mà CVAT sắp lại theo tên thì frame → ảnh vẫn đúng.
    for k, c in exports.items():
        if c and c.get("images"):
            real = [Path(im["file_name"]).name for im in sorted(c["images"], key=lambda im: im["id"])]
            if set(real) == set(frames[k]):
                if real != frames[k]:
                    print(f"[CHÚ Ý] {k}: thứ tự frame trên CVAT khác file txt → dùng thứ tự của CVAT")
                frames[k] = real

    # --- thời gian, click theo ảnh
    sec = {"baseline": defaultdict(float), "pilot": defaultdict(float)}
    clk = {"baseline": defaultdict(int), "pilot": defaultdict(int)}
    who = {"baseline": set(), "pilot": set()}
    review_sec = 0.0
    excluded: list[str] = []
    for kind, names in frames.items():
        ev_file = next(iter(sorted((exp / kind).glob("events*"))), None) if (exp / kind).is_dir() else None
        if ev_file is None:
            print(f"[CHÚ Ý] {kind}: chưa có file log → thời gian/click = 0")
            continue
        events = read_events(str(ev_file))
        if kind.startswith("baseline"):
            ai_used = sorted({str(e.get("scope")) for e in events
                              if any(w in str(e.get("scope", "")).lower() for w in AI_SCOPES)})
            if ai_used:  # SRS 8.2: Baseline không được dùng công cụ AI → loại job
                print(f"[LOẠI] {kind}: log có công cụ AI {ai_used} → bỏ thời gian/click của task này")
                excluded.append(kind)
                continue
        for s in parse_cvat_logs(events):
            if kind == "review_green" or (args.reviewer and s.annotator == args.reviewer):
                review_sec += s.seconds
                continue
            branch = "baseline" if kind.startswith("baseline") else "pilot"
            img = names[s.frame] if 0 <= s.frame < len(names) else None
            if img:
                sec[branch][img] += s.seconds
                clk[branch][img] += s.clicks
                if s.annotator:
                    who[branch].add(s.annotator)

    # log chỉ ghi 1 sự kiện cho mỗi polygon vẽ tay → cộng số đỉnh từ file export (cả 2 nhánh như nhau)
    for kind, c in exports.items():
        if kind == "review_green" or not c or kind in excluded:
            continue
        branch = "baseline" if kind.startswith("baseline") else "pilot"
        for img, k in polygon_vertex_clicks(c).items():
            clk[branch][img] += k

    def per_obj(v: float, n: int) -> float:
        return round(v / n, 3) if n else 0.0

    branches = {}
    for b in ("baseline", "pilot"):
        n = sum(n_obj[b].values())
        branches[b] = {"miou": round(evals[b].miou, 4), "objects": n,
                       "seconds_per_object": per_obj(sum(sec[b].values()), n),
                       "clicks_per_object": per_obj(sum(clk[b].values()), n), "annotators": sorted(who[b])}
    n_pilot = branches["pilot"]["objects"]
    branches["pilot"]["review_seconds_per_object"] = per_obj(review_sec, n_pilot)
    base_spo = branches["baseline"]["seconds_per_object"]
    pilot_total = branches["pilot"]["seconds_per_object"] + branches["pilot"]["review_seconds_per_object"]
    by_risk = {}
    for risk in ("red", "yellow", "green"):
        ids = [i for i, r in qc.items() if r["risk"] == risk]
        n = sum(n_obj["pilot"].get(i, 0) for i in ids)
        by_risk[risk] = {"seconds_per_object": per_obj(sum(sec["pilot"].get(i, 0) for i in ids), n),
                         "clicks_per_object": per_obj(sum(clk["pilot"].get(i, 0) for i in ids), n), "objects": n}
    result = {
        "batch": tag, "model_version": args.model,
        "qc_model": json.loads((p3 / "summary.json").read_text(encoding="utf-8")).get("qc_model")
        if (p3 / "summary.json").is_file() else next(iter(qc.values()))["qc_mode"],
        "excluded_tasks": excluded,
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "branches": branches,
        "time_saved_pct": round((1 - pilot_total / base_spo) * 100, 1) if base_spo else None,
        "pilot_by_risk": by_risk,
        "per_class": {c: {"baseline": round(evals["baseline"].per_class.get(c, 0.0), 4),
                          "pilot": round(evals["pilot"].per_class.get(c, 0.0), 4)}
                      for c in sorted(set(evals["baseline"].per_class) | set(evals["pilot"].per_class))},
    }
    out = REPO_ROOT / "experiments" / "results" / f"compare_{tag}.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"\nXong → {out}")


if __name__ == "__main__":
    main()
