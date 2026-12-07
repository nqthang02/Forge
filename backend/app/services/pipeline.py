"""Adapter gọi m26pipeline (hợp đồng H1). Hàm Pipeline chưa xong (NotImplementedError) → kết quả giả
khi M26_FAKE_PIPELINE=1 (SRS 6.6); ngược lại ném lỗi lên.
"""
from __future__ import annotations

from pathlib import Path

import m26pipeline
from m26pipeline.types import AnnotStats, EvalResult, ImageQC, ValidationResult
from PIL import Image

from app.config import get_settings
from app.services import fake_pipeline


def _fake_on() -> bool:
    return get_settings().fake_pipeline


def config() -> dict:
    return m26pipeline.load_config()


def thresholds() -> dict:
    return dict(config()["qc_masks"])


def validate(paths: list[str], forbidden: set[str]) -> ValidationResult:
    v = config()["validate"]
    return m26pipeline.validate_images(
        paths,
        min_size=(int(v["min_height"]), int(v["min_width"])),
        blur_threshold=float(v["blur_threshold"]),
        forbidden_names=forbidden,
    )


def process_image(
    path: str, model_version: str, qc_model: str | None, thresholds: dict, overlay_out: Path
) -> tuple[ImageQC, tuple[int, int]]:
    """detect → qc_boxes → segment → qc_masks → render_overlay cho 1 ảnh. Trả (ImageQC, (height, width))."""
    try:
        with Image.open(path) as im:
            w, h = im.size
        boxes = m26pipeline.detect(path, model_version, list(m26pipeline.CLASSES))
        kept = m26pipeline.qc_boxes(boxes, (h, w))
        masks = m26pipeline.segment(path, kept)
        qc = m26pipeline.qc_masks(Path(path).name, masks, kept, thresholds, qc_model)
        m26pipeline.render_overlay(path, {"pred": qc.objects}, str(overlay_out))
        return qc, (h, w)
    except NotImplementedError:
        if not _fake_on():
            raise
        return fake_pipeline.process_image(path, thresholds, overlay_out)


def build_coco(results: list[ImageQC], image_files: dict[str, str]) -> dict:
    try:
        return m26pipeline.to_coco(results, image_files, list(m26pipeline.CLASSES))
    except NotImplementedError:
        if not _fake_on():
            raise
        return fake_pipeline.build_coco(results, image_files)


def miou(pred: dict, gt: dict) -> EvalResult:
    try:
        return m26pipeline.compute_miou(pred, gt)
    except NotImplementedError:
        if not _fake_on():
            raise
        return fake_pipeline.miou(pred, gt)


def parse_logs(events: list[dict]) -> list[AnnotStats]:
    try:
        return m26pipeline.parse_cvat_logs(events)
    except NotImplementedError:
        if not _fake_on():
            raise
        return fake_pipeline.parse_logs(events, float(config()["metrics"]["idle_gap_s"]))
