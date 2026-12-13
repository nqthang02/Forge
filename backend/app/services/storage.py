"""Đường dẫn và file trong data/ (SRS 6.2, 9.2). Mọi đường dẫn tính từ Settings.data_dir."""
from __future__ import annotations

import logging
from pathlib import Path

from m26pipeline import config as pcfg
from app.config import get_settings
from app.errors import Invalid, NotFound
from app.services import blob

log = logging.getLogger("m26.storage")

IMAGE_EXTS = {".jpg", ".jpeg", ".png"}


def data_dir() -> Path:
    return get_settings().data_dir


def _read_lines(path: Path) -> list[str]:
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def split_files(split: str) -> list[str]:
    """Đường dẫn tuyệt đối các ảnh của một split (data/splits/<split>.txt + thư mục ảnh của split)."""
    txt = data_dir() / "splits" / f"{split}.txt"
    if not txt.is_file():
        raise NotFound(f"Chưa có danh sách split {split} ({txt.name}) – chạy p1_prepare_data.py của Pipeline")
    image_dir = Path(split_image_dir(split))
    return [str(image_dir / name) for name in _read_lines(txt)]


GOLD_SPLITS = ("gold_calib", "gold_report", "gold_hard")
# Thư mục ảnh của split chưa khai trong m26pipeline.config (gold_hard lấy từ bộ train – yêu cầu Pipeline 08/12)
_EXTRA_SPLIT_DIRS = {"gold_hard": pcfg.RAW_BDD_DIR / "images" / "10k" / "train"}


def split_image_dir(split: str) -> str:
    return str(pcfg.SPLIT_IMAGE_DIRS.get(split) or _EXTRA_SPLIT_DIRS[split])


def dir_files(image_dir: str) -> list[str]:
    """Ảnh .jpg/.jpeg/.png trong thư mục (không đệ quy), sắp theo tên."""
    d = Path(image_dir)
    # SEC-08: thông báo lỗi chỉ nêu tên thư mục, không lộ đường dẫn tuyệt đối trên server
    if not d.is_dir():
        raise Invalid(f"Không có thư mục ảnh: {d.name}")
    files = sorted(str(p) for p in d.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
    if not files:
        raise Invalid(f"Thư mục không có ảnh .jpg/.png: {d.name}")
    return files


def gold_names() -> set[str]:
    """Tên ảnh test (gold_calib + gold_report + gold_hard) – cấm dùng trong batch làm việc (lý do test_leak).
    gold_hard = test lớp khó (rider/xe máy/xe đạp/tàu, từ 07/12): chỉ để chấm điểm."""
    names: set[str] = set()
    for split in GOLD_SPLITS:
        txt = data_dir() / "splits" / f"{split}.txt"
        if txt.is_file():
            names |= set(_read_lines(txt))
    return names


def halves() -> dict[str, str] | None:
    """Tên ảnh → 'H1'/'H2' từ data/splits/experiment_H1.txt, experiment_H2.txt (SRS 9.2). Thiếu file → None."""
    files = {h: data_dir() / "splits" / f"experiment_{h}.txt" for h in ("H1", "H2")}
    if not all(p.is_file() for p in files.values()):
        return None
    return {name: h for h, p in files.items() for name in _read_lines(p)}


def gt_coco_path(split: str | None) -> Path | None:
    """GT COCO của split (data/processed/gt_coco_<split>.json); batch từ thư mục ảnh → None."""
    if not split:
        return None
    p = data_dir() / "processed" / f"gt_coco_{split}.json"
    return p if p.is_file() else None


def gt_coco_by_files(files: set[str]) -> dict | None:
    """Batch không gắn split (ảnh tải lên / thư mục server): tìm GT theo TÊN FILE ảnh trong
    data/processed/gt_coco_*.json (vd. ảnh BDD lấy từ pool). Trả COCO chỉ gồm ảnh tìm thấy (id đánh lại),
    không thấy ảnh nào → None. Ảnh không có GT thì mIoU bỏ qua ảnh đó như cũ."""
    import json

    want = {Path(f).name for f in files}
    out: dict = {"images": [], "annotations": [], "categories": []}
    for p in sorted((data_dir() / "processed").glob("gt_coco_*.json")):
        if not want:
            break
        try:
            coco = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        hit = {im["id"]: im for im in coco.get("images", []) if Path(im["file_name"]).name in want}
        if not hit:
            continue
        out["categories"] = out["categories"] or coco.get("categories", [])
        new_id = {}
        for old, im in hit.items():
            new_id[old] = len(out["images"]) + 1
            out["images"].append({**im, "id": new_id[old]})
            want.discard(Path(im["file_name"]).name)
        for an in coco.get("annotations", []):
            if an["image_id"] in new_id:
                out["annotations"].append({**an, "id": len(out["annotations"]) + 1, "image_id": new_id[an["image_id"]]})
    return out if out["images"] else None


def to_db(path: str | Path) -> str:
    """Đường dẫn để LƯU vào DB: nằm trong data/ → tương đối dạng posix (vd `outputs/3/overlay/a.png`),
    để nhiều máy dùng chung một DB (PostgreSQL cloud) vẫn tìm được file trong data/ của máy mình.
    Ngoài data/ → giữ tuyệt đối."""
    p = Path(path).resolve()
    try:
        return p.relative_to(data_dir().resolve()).as_posix()
    except ValueError:
        return str(p)


def from_db(value: str | None) -> Path | None:
    """Ngược với to_db: tương đối → nằm dưới data/ của máy đang chạy; tuyệt đối (dữ liệu cũ) → giữ nguyên."""
    if not value:
        return None
    p = Path(value)
    return p if p.is_absolute() else data_dir() / p


def fetch(value: str | Path | None) -> Path | None:
    """Như from_db, nhưng máy này thiếu file mà đang lưu cloud (M26_STORAGE=s3) → tải từ bucket về data/.
    Trả đường dẫn local (có thể chưa tồn tại nếu cloud cũng không có – nơi gọi tự kiểm is_file)."""
    p = from_db(str(value) if value is not None else None)
    if p is None or p.is_file() or not blob.enabled():
        return p
    key = blob.key_of(p)
    if key is not None:
        try:
            blob.download(key, p)
        except Exception as e:  # noqa: BLE001 – lỗi mạng: coi như thiếu file, nơi gọi báo lỗi rõ ràng
            log.warning("Không tải được %s từ cloud: %s", key, type(e).__name__)
    return p


def keep(path: str | Path) -> None:
    """File vừa ghi cần giữ lâu dài → đẩy lên cloud (M26_STORAGE=s3; local thì không làm gì)."""
    blob.push(path)


def overlay_path(batch_id: int, file_name: str) -> Path:
    p = data_dir() / "outputs" / str(batch_id) / "overlay" / f"{Path(file_name).stem}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def coco_path(batch_id: int, kind: str) -> Path:
    p = data_dir() / "outputs" / str(batch_id) / f"coco_{kind}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def export_paths(batch_id: int, kind: str) -> tuple[Path, Path]:
    d = data_dir() / "cvat_exports" / str(batch_id)
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{kind}_annotations.json", d / f"{kind}_events.json"
