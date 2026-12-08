"""Adapter gọi m26pipeline (hợp đồng H1 1.2.0).

M26_FAKE_PIPELINE=1 → LUÔN dùng kết quả giả (fake_pipeline, xác định theo tên ảnh): cho máy Frontend/dev không cài
`pipeline[ai]` + model, và cho dữ liệu mẫu. M26_FAKE_PIPELINE=0 → LUÔN chạy Pipeline thật; thiếu thư viện/model thì
lỗi hiện ra (không lặng lẽ thay bằng số giả). Máy chạy thí nghiệm/demo phải đặt 0.
Cổng A (validate_images) luôn chạy thật (chỉ cần Pillow).
"""
from __future__ import annotations

import threading
from pathlib import Path

import m26pipeline
from m26pipeline.types import AnnotStats, EvalResult, ImageQC, ValidationResult
from PIL import Image

from app.config import get_settings
from app.services import fake_pipeline

_GATE_B_TLS = threading.local()


def set_last_gate_b(gate_b: dict[str, int] | None) -> None:
    _GATE_B_TLS.gate_b = gate_b


def pop_last_gate_b() -> dict[str, int] | None:
    val = getattr(_GATE_B_TLS, "gate_b", None)
    _GATE_B_TLS.gate_b = None
    return val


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
    """detect → qc_boxes → segment → qc_masks → render_overlay cho 1 ảnh. Trả (ImageQC, (height, width)).

    Bộ model đi cùng nhau (yêu cầu Pipeline 08/12): YOLO-World `model_version` + decoder SAM2 cùng tên
    (`sam_version=model_version`; v0 = SAM2 gốc) + model chấm rủi ro `qc_model`.
    """
    if _fake_on():
        qc, size, gate_b = fake_pipeline.process_image_with_gate_b(path, thresholds, overlay_out)
        set_last_gate_b(gate_b)
        return qc, size
    with Image.open(path) as im:
        w, h = im.size
    boxes = m26pipeline.detect(path, model_version, list(m26pipeline.CLASSES))
    kept = m26pipeline.qc_boxes(boxes, (h, w))
    set_last_gate_b({
        "detected": len(boxes),
        "kept": len(kept),
        "suspect": sum(1 for b in kept if b.flag == "suspect"),
    })
    masks = m26pipeline.segment(path, kept, sam_version=model_version)
    qc = m26pipeline.qc_masks(Path(path).name, masks, kept, thresholds, qc_model, image_path=path)
    m26pipeline.render_overlay(path, {"pred": qc.objects}, str(overlay_out))
    return qc, (h, w)


def build_coco(results: list[ImageQC], image_files: dict[str, str]) -> dict:
    if _fake_on():
        return fake_pipeline.build_coco(results, image_files)
    return m26pipeline.to_coco(results, image_files, list(m26pipeline.CLASSES))


def miou(pred: dict, gt: dict) -> EvalResult:
    if _fake_on():
        return fake_pipeline.miou(pred, gt)
    return m26pipeline.compute_miou(pred, gt)


def parse_logs(events: list[dict]) -> list[AnnotStats]:
    if _fake_on():
        return fake_pipeline.parse_logs(events, float(config()["metrics"]["idle_gap_s"]))
    return m26pipeline.parse_cvat_logs(events)
