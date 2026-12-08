"""m26pipeline – API công khai của phần Pipeline (hợp đồng H1, SRS mục 5).

Backend CHỈ import từ đây:  `from m26pipeline import detect, segment, ...`

Trạng thái:
    validate_images                        ✅ Phần 1 (bdd100k_to_coco, make_splits ở m26pipeline.data, dùng nội bộ)
    detect, qc_boxes, segment              ⏳ Phần 2
    to_coco, render_overlay                ⏳ Phần 3
    compute_miou, parse_cvat_logs          ⏳ Phần 4
    qc_masks, finetune, evaluate_gold      ⏳ Phần 5
Hàm chưa xong sẽ báo NotImplementedError (Backend dùng kết quả giả, SRS 6.6).
compare_ai_final (C-16, 08/12): so mask AI với nhãn cuối (SRS 9.1) – Backend gọi khi Đo.
Tiện ích: load_config() đọc ngưỡng; mask_to_rle_string / rle_string_to_mask mã hóa mask (dùng cho kết quả giả).
"""
from m26pipeline.config import load_config
from m26pipeline.data.validate import validate_images
from m26pipeline.detection.detect import detect
from m26pipeline.detection.qc_boxes import qc_boxes
from m26pipeline.export.coco import to_coco
from m26pipeline.export.overlay import render_overlay
from m26pipeline.metrics.ai_final import compare_ai_final
from m26pipeline.metrics.cvat_logs import parse_cvat_logs
from m26pipeline.metrics.miou import compute_miou
from m26pipeline.qc.qc_masks import qc_masks
from m26pipeline.segmentation.segment import segment
from m26pipeline.training.evaluate import evaluate_gold
from m26pipeline.training.finetune import finetune
from m26pipeline.types import CLASSES, CONTRACT_VERSION, DEFAULT_THRESHOLDS, SPLITS
from m26pipeline.utils.rle import mask_to_rle_string, rle_string_to_mask

__version__ = "0.1.0"

__all__ = [
    "CLASSES",
    "CONTRACT_VERSION",
    "DEFAULT_THRESHOLDS",
    "SPLITS",
    "load_config",
    "mask_to_rle_string",
    "rle_string_to_mask",
    "validate_images",
    "detect",
    "qc_boxes",
    "segment",
    "qc_masks",
    "to_coco",
    "render_overlay",
    "compute_miou",
    "parse_cvat_logs",
    "compare_ai_final",
    "finetune",
    "evaluate_gold",
]
