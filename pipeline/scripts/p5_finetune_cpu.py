"""Phần 5.3 trên CPU local (khi chưa dùng Kaggle): fine-tune YOLO-World từ v0 → models/finetuned/<tag>.pt,
rồi so v0 với <tag> trên gold_report → experiments/results/gold_v0_<tag>.json. <tag> chỉ "active" khi tốt hơn v0.

    .venv/Scripts/python scripts/p5_finetune_cpu.py 1500 10 v1     # ~2 giờ trên CPU 6 nhân
    .venv/Scripts/python scripts/p5_finetune_cpu.py 300 3 v1cpu    # chạy thử ~15 phút
"""
import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json, shutil, time

from m26pipeline import evaluate_gold, finetune
from m26pipeline.config import PROCESSED_DIR, SPLITS_DIR, REPO_ROOT
from m26pipeline.data.split import read_split
N, EP, TAG = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]

train = set(read_split(str(SPLITS_DIR), "train"))
coco = json.loads((PROCESSED_DIR / "det_100k_train_coco.json").read_text(encoding="utf-8"))
imgs = sorted([im for im in coco["images"] if im["file_name"] in train], key=lambda im: im["file_name"])[:N]
ids = {im["id"] for im in imgs}
sub = {**coco, "images": imgs, "annotations": [a for a in coco["annotations"] if a["image_id"] in ids]}
out = REPO_ROOT / "models" / "finetuned"
out.mkdir(parents=True, exist_ok=True)
p = out / f"train_coco_{TAG}.json"; p.write_text(json.dumps(sub), encoding="utf-8")
print(len(imgs), "ảnh,", len(sub["annotations"]), "box", flush=True)
t = time.time()
best = finetune(str(p), "v0", str(out / f"runs_{TAG}"), epochs=EP, imgsz=640, batch=8)
shutil.copy(best, out / f"{TAG}.pt")
print("train xong", round(time.time() - t), "s", flush=True)
res = {}
for v in ("v0", TAG):
    r = evaluate_gold(v)
    res[v] = {"miou": round(r.miou, 4), "per_class": {k: round(x, 4) for k, x in r.per_class.items()}}
    print(v, res[v]["miou"], flush=True)
res["note"] = f"Fine-tune trên CPU local: {N} ảnh train, {EP} epoch, imgsz 640"
res["active"] = TAG if res[TAG]["miou"] > res["v0"]["miou"] else "v0"
res["generated_at"], res["split"], res["model_version"] = time.strftime("%Y-%m-%dT%H:%M:%S"), "gold_report", TAG
(REPO_ROOT / "experiments" / "results" / f"gold_v0_{TAG}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(res, indent=2, ensure_ascii=False))
