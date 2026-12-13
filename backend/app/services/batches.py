"""Nghiệp vụ tạo batch (SRS FR-B01): lấy ảnh từ split hoặc thư mục → Cổng A → lưu DB."""
from __future__ import annotations

from pathlib import Path

from app.db import repo_batches, repo_images, repo_models
from app.schemas import BatchCreate
from app.security import safe_import_dir
from app.services import models_seed, pipeline, storage

GOLD_SPLITS = storage.GOLD_SPLITS  # batch tạo từ chính split test được phép dùng ảnh test


def create_batch(conn, body: BatchCreate, user_id: int) -> int:
    if body.split:
        paths = storage.split_files(body.split)
        image_dir = storage.split_image_dir(body.split)
    else:
        image_dir = str(safe_import_dir(body.image_dir))  # chỉ trong M26_IMPORT_ROOT (SEC-08)
        paths = storage.dir_files(image_dir)
    image_dir = storage.to_db(image_dir)

    # Ảnh test vàng chỉ được vào batch tạo từ chính split gold_* (lý do test_leak, SRS 4.3)
    forbidden = set() if body.split in GOLD_SPLITS else storage.gold_names()
    result = pipeline.validate(paths, forbidden)
    baseline = body.baseline if body.baseline is not None else body.split == "experiment"
    half_of = assign_halves([Path(p).name for p in result.valid], body.split) if baseline else {}

    detector = repo_models.active(conn, "detector")
    qc = repo_models.active(conn, "qc")
    # DB dùng chung nhiều máy: máy này thiếu file của model active → batch này dùng bản tốt nhất máy có
    det_name, qc_name = models_seed.local_choice(detector["name"] if detector else None, qc["name"] if qc else None)
    batch_id = repo_batches.insert(
        conn, user_id=user_id, name=body.name, split=body.split, image_dir=image_dir, status="validated",
        model_version=det_name,
        qc_model=qc_name,
        thresholds=pipeline.thresholds(), progress_total=len(result.valid),
        baseline=baseline, baseline_half=body.baseline_half if baseline else None,
    )
    rows = [{"file_name": Path(p).name, "path": storage.to_db(p), "valid": True, "half": half_of.get(Path(p).name),
             "bytes": _size(p)} for p in result.valid]
    rows += [{"file_name": Path(d["path"]).name, "path": storage.to_db(d["path"]), "valid": False,
              "invalid_reason": d["reason"], "bytes": _size(d["path"])} for d in result.invalid]
    repo_images.insert_many(conn, batch_id, rows)
    return batch_id


def _size(path: str) -> int | None:
    try:
        return Path(path).stat().st_size
    except OSError:
        return None


def assign_halves(names: list[str], split: str | None) -> dict[str, str]:
    """Chia nửa H1/H2 cho batch thí nghiệm (SRS 2.5 mục 8.2, 9.2).
    Ưu tiên file experiment_H1/H2.txt của Pipeline (cân số object); ảnh không có trong file → chia xen kẽ
    theo tên đã sắp (H1, H2, H1…) – xác định, chạy lại ra cùng kết quả."""
    known = (storage.halves() or {}) if split == "experiment" else {}
    out: dict[str, str] = {}
    rest = []
    for n in sorted(names):
        if n in known:
            out[n] = known[n]
        else:
            rest.append(n)
    for i, n in enumerate(rest):
        out[n] = "H1" if i % 2 == 0 else "H2"
    return out
