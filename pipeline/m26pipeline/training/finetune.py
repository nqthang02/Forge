"""Phần 5 – việc 5.3 (C-12): fine-tune YOLO-World trên tập train (box) → model v1. Chạy trên Kaggle GPU.

Đầu vào: COCO có bbox (vd data/processed/det_100k_train_coco.json lọc theo split train, hoặc COCO nhãn đã sửa).
Chuyển sang định dạng YOLO (labels/*.txt: lớp cx cy w h chuẩn hóa) rồi gọi ultralytics.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from m26pipeline.config import load_config
from m26pipeline.metrics.miou import is_crowd
from m26pipeline.types import CLASSES


def coco_to_yolo(coco: dict, images_dir: str, out_dir: str, val_ratio: float = 0.1, seed: int = 42) -> str:
    """COCO (bbox) → thư mục YOLO {images,labels}/{train,val} + data.yaml. Trả đường dẫn data.yaml."""
    import random

    import yaml

    out = Path(out_dir)
    names = {c["id"]: c["name"] for c in coco["categories"]}
    cls_idx = {c: i for i, c in enumerate(CLASSES)}
    by_img: dict[int, list] = {}
    for a in coco["annotations"]:
        if not is_crowd(a) and names.get(a["category_id"]) in cls_idx:
            by_img.setdefault(a["image_id"], []).append(a)
    imgs = [im for im in coco["images"] if im["id"] in by_img]
    rng = random.Random(seed)
    rng.shuffle(imgs)
    n_val = max(1, int(len(imgs) * val_ratio))
    for part, items in (("val", imgs[:n_val]), ("train", imgs[n_val:])):
        (out / "images" / part).mkdir(parents=True, exist_ok=True)
        (out / "labels" / part).mkdir(parents=True, exist_ok=True)
        for im in items:
            src = Path(images_dir) / im["file_name"]
            dst = out / "images" / part / im["file_name"]
            if not dst.exists():
                try:
                    os.link(src, dst)  # liên kết cứng: không tốn thêm dung lượng
                except OSError:
                    shutil.copy2(src, dst)
            w, h = float(im["width"]), float(im["height"])
            lines = []
            for a in by_img[im["id"]]:
                x, y, bw, bh = a["bbox"]
                lines.append(f"{cls_idx[names[a['category_id']]]} {(x + bw / 2) / w:.6f} {(y + bh / 2) / h:.6f} "
                             f"{bw / w:.6f} {bh / h:.6f}")
            (out / "labels" / part / (Path(im["file_name"]).stem + ".txt")).write_text("\n".join(lines), encoding="utf-8")
    data_yaml = out / "data.yaml"
    data_yaml.write_text(yaml.safe_dump({"path": str(out.resolve()), "train": "images/train", "val": "images/val",
                                         # cùng prompt văn bản với v0 ("person" thay cho "pedestrian") → v0/v1 chỉ khác trọng số
                                         "names": {i: ("person" if c == "pedestrian" else c) for i, c in enumerate(CLASSES)}},
                                        allow_unicode=True),
                         encoding="utf-8")
    return str(data_yaml)


def _atomic_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.copy2(src, tmp)
    tmp.replace(dst)


def finetune(train_coco_path: str, base_version: str, out_dir: str, images_dir: str | None = None,
             epochs: int = 30, imgsz: int = 640, batch: int = 16, backup_dir: str | None = None,
             prev_done: int = 0, total_epochs: int | None = None, **train_kw) -> str:
    """Fine-tune detector từ base_version ("v0"… hoặc tên/đường dẫn file .pt như "yolo26l.pt") → trả đường dẫn best.pt.

    Hỗ trợ cả YOLOWorld (v0–v11) lẫn YOLO chuẩn (yolo26l.pt → v12): chỉ gọi set_classes nếu model là WorldModel.
    backup_dir: nếu truyền (vd thư mục trên Google Drive), tự động sao lưu best.pt, last.pt, results.csv và
    progress.json SAU MỖI EPOCH để lỡ Colab ngắt giữa chừng vẫn khôi phục tiếp đúng epoch đang dở.
    """
    from ultralytics import YOLO, YOLOWorld

    from m26pipeline.config import SPLIT_IMAGE_DIRS
    from m26pipeline.detection.detect import model_path

    coco = json.loads(Path(train_coco_path).read_text(encoding="utf-8"))
    data_yaml = coco_to_yolo(coco, images_dir or str(SPLIT_IMAGE_DIRS["train"]), str(Path(out_dir) / "dataset"))
    if base_version.endswith(".pt"):
        model = YOLO(base_version)
    else:
        src = str(model_path(base_version))
        probe = YOLO(src)
        if type(probe.model).__name__ == "WorldModel":
            model = YOLOWorld(src)
            model.set_classes(["person" if c == "pedestrian" else c for c in CLASSES])
        else:
            model = probe

    bdir = Path(backup_dir) if backup_dir else None
    if bdir:
        bdir.mkdir(parents=True, exist_ok=True)
        prog_file = bdir / "progress.json"
        best_overall = bdir / "best_overall.pt"
        prev_best_fit = -1.0
        if prog_file.is_file():
            try:
                prev_best_fit = float(json.loads(prog_file.read_text(encoding="utf-8")).get("best_fitness", -1.0))
            except (OSError, ValueError):
                prev_best_fit = -1.0
        state_box = {"best_fit": prev_best_fit}
        target_ep = total_epochs if total_epochs is not None else (prev_done + epochs)

        def _on_epoch_end(trainer) -> None:
            wdir = Path(trainer.save_dir) / "weights"
            last_p, best_p = wdir / "last.pt", wdir / "best.pt"
            res_csv = Path(trainer.save_dir) / "results.csv"
            if last_p.is_file():
                _atomic_copy(last_p, bdir / "last.pt")
            if best_p.is_file():
                _atomic_copy(best_p, bdir / "best.pt")
            if res_csv.is_file():
                _atomic_copy(res_csv, bdir / "results.csv")
            fit = float(getattr(trainer, "fitness", None) or 0.0)
            if fit > state_box["best_fit"] and (best_p.is_file() or last_p.is_file()):
                state_box["best_fit"] = fit
                _atomic_copy(best_p if best_p.is_file() else last_p, best_overall)
            done_now = prev_done + int(trainer.epoch) + 1
            info = {"epochs_done": done_now, "epochs_target": target_ep, "best_fitness": round(state_box["best_fit"], 6)}
            tmp = prog_file.with_name(prog_file.name + ".tmp")
            tmp.write_text(json.dumps(info, indent=2), encoding="utf-8")
            tmp.replace(prog_file)
            print(f"    [sao lưu epoch {done_now}/{target_ep}] → {bdir} (best_fit={state_box['best_fit']:.4f})", flush=True)

        model.add_callback("on_fit_epoch_end", _on_epoch_end)

    res = model.train(data=data_yaml, epochs=epochs, imgsz=imgsz, batch=batch,
                      device=load_config()["runtime"]["device"], project=str(Path(out_dir)), name="train",
                      exist_ok=True, seed=42, verbose=False, **train_kw)  # train_kw: optimizer, lr0, patience…
    best = Path(res.save_dir) / "weights" / "best.pt"
    if bdir and (bdir / "best_overall.pt").is_file():
        return str(bdir / "best_overall.pt")
    return str(best)
