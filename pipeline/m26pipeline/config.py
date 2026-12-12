"""Đường dẫn và cấu hình chung của Pipeline.

Mặc định dữ liệu và model nằm trong repo (data/, models/). Có thể đổi bằng biến môi trường
M26_DATA_DIR, M26_MODELS_DIR.
"""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]



def _repo_path(env: str, default: str) -> Path:
    """Đường dẫn từ biến môi trường; đường dẫn tương đối luôn tính từ GỐC REPO (không theo thư mục đang chạy)."""
    p = Path(os.getenv(env, default))
    return (p if p.is_absolute() else REPO_ROOT / p).resolve()


DATA_DIR = _repo_path("M26_DATA_DIR", "data")
MODELS_DIR = _repo_path("M26_MODELS_DIR", "models")

RAW_BDD_DIR = DATA_DIR / "raw" / "bdd100k"  # dữ liệu BDD100K tải về, giữ nguyên
PROCESSED_DIR = DATA_DIR / "processed"  # nhãn đã chuyển sang COCO
SPLITS_DIR = DATA_DIR / "splits"  # danh sách ảnh: experiment / gold_calib / gold_report / train
OUTPUTS_DIR = DATA_DIR / "outputs"  # kết quả pipeline: mask, overlay, COCO cho CVAT

PRETRAINED_DIR = MODELS_DIR / "pretrained"  # trọng số gốc YOLO-World, SAM2
FINETUNED_DIR = MODELS_DIR / "finetuned"  # model sau fine-tune: v1.pt, v2.pt, ...
QC_MODELS_DIR = MODELS_DIR / "qc"  # model chấm nhãn Cổng C: qc-1.joblib, ...
CONFIG_PATH = REPO_ROOT / "pipeline" / "configs" / "default.yaml"

# Thư mục ảnh gốc của từng split (Backend dùng khi tạo batch từ split).
SPLIT_IMAGE_DIRS = {
    "experiment": RAW_BDD_DIR / "images" / "10k" / "val",
    "gold_calib": RAW_BDD_DIR / "images" / "10k" / "val",
    "gold_report": RAW_BDD_DIR / "images" / "10k" / "val",
    "train": RAW_BDD_DIR / "images" / "10k" / "train",
}

SEED = 42

# Ultralytics dùng thư mục cấu hình riêng của dự án (không đụng cấu hình chung của máy),
# nhờ vậy trọng số tải thêm (vd CLIP) nằm trong models/pretrained/ thay vì ổ C.
# Phải đặt trước khi import ultralytics; m26pipeline luôn import config trước.
ULTRALYTICS_DIR = MODELS_DIR / "ultralytics"
os.environ.setdefault("YOLO_CONFIG_DIR", str(ULTRALYTICS_DIR))


def load_config() -> dict:
    """Đọc `pipeline/configs/default.yaml` – nguồn duy nhất của mọi ngưỡng (SRS NFR-07)."""
    import yaml

    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def active_models() -> tuple[str, str | None]:
    """Đọc bộ model mặc định (detector+sam, qc) từ experiments/results/gold_v0_v1.json nếu đủ file trên đĩa."""
    import json

    gold_path = REPO_ROOT / "experiments" / "results" / "gold_v0_v1.json"
    try:
        gold = json.loads(gold_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "v0", None

    det = str(gold.get("active") or "v0")
    if det != "v0":
        sam_dir = FINETUNED_DIR / f"sam_{det}"
        has_sam = sam_dir.is_dir() and any(sam_dir.glob("sam2*.pt"))
        if not ((FINETUNED_DIR / f"{det}.pt").is_file() and has_sam):
            det = "v0"

    qc = gold.get("active_qc")
    if qc and not (QC_MODELS_DIR / f"{qc}.joblib").is_file():
        qc = None
    return det, qc

