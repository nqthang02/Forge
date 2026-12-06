"""Nghiệp vụ tạo batch (SRS FR-B01): lấy ảnh từ split hoặc thư mục → Cổng A → lưu DB."""
from __future__ import annotations

from pathlib import Path

from app.db import repo_batches, repo_images, repo_models
from app.schemas import BatchCreate
from app.security import safe_import_dir
from app.services import pipeline, storage

GOLD_SPLITS = ("gold_calib", "gold_report")


def create_batch(conn, body: BatchCreate, user_id: int) -> int:
    if body.split:
        paths = storage.split_files(body.split)
        image_dir = storage.split_image_dir(body.split)
    else:
        image_dir = str(safe_import_dir(body.image_dir))  # chỉ trong M26_IMPORT_ROOT (SEC-08)
        paths = storage.dir_files(image_dir)

    # Ảnh test vàng chỉ được vào batch tạo từ chính split gold_* (lý do test_leak, SRS 4.3)
    forbidden = set() if body.split in GOLD_SPLITS else storage.gold_names()
    result = pipeline.validate(paths, forbidden)
    half_of = storage.halves() if body.split == "experiment" else None
    half_of = half_of or {}

    detector = repo_models.active(conn, "detector")
    qc = repo_models.active(conn, "qc")
    batch_id = repo_batches.insert(
        conn, user_id=user_id, name=body.name, split=body.split, image_dir=image_dir, status="validated",
        model_version=detector["name"] if detector else "v0",
        qc_model=qc["name"] if qc else None,
        thresholds=pipeline.thresholds(), progress_total=len(result.valid),
    )
    rows = [{"file_name": Path(p).name, "path": p, "valid": True, "half": half_of.get(Path(p).name)}
            for p in result.valid]
    rows += [{"file_name": Path(d["path"]).name, "path": d["path"], "valid": False,
              "invalid_reason": d["reason"]} for d in result.invalid]
    repo_images.insert_many(conn, batch_id, rows)
    return batch_id
