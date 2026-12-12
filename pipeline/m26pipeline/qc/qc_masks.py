"""Cổng C (C-07 chế độ rule, C-10 chế độ learned): P(mask sai) → rủi ro ảnh Đỏ/Vàng/Xanh + mẫu duyệt."""
from __future__ import annotations

import hashlib
import math
from dataclasses import replace
from functools import lru_cache

from m26pipeline.config import QC_MODELS_DIR, load_config
from m26pipeline.detection.qc_boxes import box_iou
from m26pipeline.types import CLASSES, Box, ImageQC, MaskResult


def _unit_hash(text: str) -> float:
    """Số trong [0, 1) xác định từ chuỗi – chọn mẫu duyệt chạy lại ra cùng kết quả (NFR-06)."""
    return int(hashlib.md5(text.encode("utf-8")).hexdigest()[:8], 16) / 2**32


def is_night(image_path: str, brightness: float) -> bool:
    """Ảnh đêm: độ sáng trung bình (ảnh xám thu nhỏ) dưới ngưỡng."""
    from PIL import Image, ImageStat

    with Image.open(image_path) as im:
        im.thumbnail((256, 256))
        return ImageStat.Stat(im.convert("L")).mean[0] < brightness


def features(m: MaskResult) -> list[float]:
    """4 đặc trưng cơ bản của model chấm nhãn (qc-1..qc-12)."""
    return [m.box_mask_iou, m.sam_score, math.log1p(max(0.0, m.bbox[2] * m.bbox[3])), 1.0 if m.flag == "suspect" else 0.0]


def neighbor_ious(masks: list[MaskResult]) -> list[float]:
    """Độ chồng lấn tối đa (max IoU box) của từng object với các object KHÁC trong cùng ảnh."""
    n = len(masks)
    if n <= 1:
        return [0.0] * n
    out = [0.0] * n
    for i in range(n):
        bi = masks[i].bbox
        best = 0.0
        for j in range(n):
            if i == j:
                continue
            v = box_iou(bi, masks[j].bbox)
            if v > best:
                best = v
        out[i] = float(best)
    return out


def features_v2(m: MaskResult, neighbor_iou: float = 0.0) -> list[float]:
    """6 đặc trưng nâng cấp (qc-13): 4 đặc trưng cơ bản + class_id (0..7) + neighbor_iou."""
    cid = float(CLASSES.index(m.label)) if m.label in CLASSES else -1.0
    return [*features(m), cid, float(neighbor_iou)]


def extract_features(masks: list[MaskResult], n_features: int = 4) -> list[list[float]]:
    """Trích 4 hoặc 6 đặc trưng tương ứng với số đặc trưng model QC đã train."""
    if n_features >= 6:
        nis = neighbor_ious(masks)
        return [features_v2(m, ni) for m, ni in zip(masks, nis)]
    return [features(m) for m in masks]


@lru_cache(maxsize=2)
def _load_model(name: str):
    path = QC_MODELS_DIR / f"{name}.joblib"
    if not path.is_file():
        return None
    try:
        import joblib
    except ImportError:
        return None
    return joblib.load(path)


def _rule_p_wrong(m: MaskResult, cfg: dict, night: bool) -> float:
    p = 1.0 - (0.5 * m.box_mask_iou + 0.5 * m.sam_score)
    if m.flag == "suspect":
        p += cfg["rule_add_suspect"]
    if max(m.bbox[2], m.bbox[3]) < cfg["small_px"]:
        p += cfg["rule_add_small"]
    if night:
        p += cfg["rule_add_night"]
    if m.source == "recovered":
        p += cfg["rule_add_recovered"]
    return min(1.0, max(0.0, p))


def qc_masks(
    image_id: str,
    masks: list[MaskResult],
    boxes: list[Box],
    thresholds: dict,
    qc_model: str | None = None,
    image_path: str | None = None,
) -> ImageQC:
    """Cổng C: điền p_wrong cho từng mask, tính điểm ảnh, xếp Đỏ/Vàng/Xanh, chọn mẫu duyệt.

    image_id  : tên file ảnh (dùng để băm chọn mẫu duyệt – chạy lại ra cùng kết quả).
    thresholds: load_config()["qc_masks"] (red_below, green_from, sample_yellow, sample_green…).
                Thiếu khóa nào thì lấy từ configs/default.yaml.
    qc_model  : "qc-1"… → models/qc/<tên>.joblib; None hoặc file không có → chế độ rule (qc_mode="rule").
    image_path: (1.1.0, tùy chọn) đường dẫn ảnh để nhận biết ảnh đêm; None → night=False.
    boxes     : giữ để tương thích; thông tin box đã nằm trong MaskResult.
    """
    cfg = {**load_config()["qc_masks"], **(thresholds or {})}
    night = bool(image_path) and is_night(image_path, float(cfg["night_brightness"]))

    model = _load_model(qc_model) if qc_model else None
    if model is not None:
        n_feat = int(getattr(model, "n_features_in_", 4))
        probs = model.predict_proba(extract_features(masks, n_features=n_feat))[:, 1].tolist() if masks else []
        mode = "learned"
    else:
        probs = [_rule_p_wrong(m, cfg, night) for m in masks]
        mode = "rule"
    objects = [replace(m, p_wrong=float(p)) for m, p in zip(masks, probs)]

    reasons: list[str] = []
    if not objects:
        reasons.append("no_objects")
    if any(m.flag == "suspect" for m in objects):
        reasons.append("suspect_box")
    if any(m.sam_score < cfg["low_sam_score"] for m in objects):
        reasons.append("low_sam_score")
    if any(m.box_mask_iou < cfg["low_box_mask_iou"] for m in objects):
        reasons.append("low_box_mask_iou")
    if any(max(m.bbox[2], m.bbox[3]) < cfg["small_px"] for m in objects):
        reasons.append("small_object")
    if night:
        reasons.append("night")
    if any(m.source == "recovered" for m in objects):
        reasons.append("recovered")

    # Điểm ảnh = 1 − TRUNG BÌNH P(sai) (chọn 06/12 trên gold_calib, trước khi gold_calib chuyển thành test vàng: tương quan với mIoU ảnh 0,37 so với 0,26 khi dùng max)
    score = 1.0 - float(sum(probs) / len(probs)) if objects else 0.0
    red_below = cfg["learned_red_below"] if mode == "learned" else cfg["red_below"]
    green_from = cfg["learned_green_from"] if mode == "learned" else cfg["green_from"]
    if score < red_below:
        risk, sample = "red", True
    elif score >= green_from:
        risk, sample = "green", _unit_hash(image_id) < cfg["sample_green"]
    else:
        risk, sample = "yellow", _unit_hash(image_id) < cfg["sample_yellow"]

    return ImageQC(
        image_id=image_id, risk=risk, score=float(score), objects=objects, reasons=reasons,
        in_review_sample=sample, qc_mode=mode, night=night,
    )
