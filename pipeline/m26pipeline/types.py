"""Kiểu dữ liệu dùng chung giữa Pipeline và Backend (hợp đồng H1, SRS mục 5.3).

Pipeline quản lý file này. Backend chỉ đọc, không tự sửa.
Mọi thay đổi ghi vào pipeline/CHANGELOG.md và tăng CONTRACT_VERSION.

Quy ước:
- bbox      : [x, y, w, h] theo pixel, gốc trên-trái (chuẩn COCO).
- image_size: (height, width).
- mask      : COCO RLE nén {"size": [height, width], "counts": "<chuỗi>"}.
- điểm số   : số thực 0..1.
- thời lượng: giây.
- tên lớp   : chữ thường, đúng tên BDD100K (xem CLASSES).
- image_id  : tên file ảnh (vd "b1c66a42-6f7d68ca.jpg"), KHÔNG phải id trong database.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from typing import Any, Literal

CONTRACT_VERSION = "1.1.0"

# Lớp instance segmentation của BDD100K. category_id = vị trí + 1.
CLASSES: list[str] = [
    "pedestrian",
    "rider",
    "car",
    "truck",
    "bus",
    "train",
    "motorcycle",
    "bicycle",
]

Risk = Literal["red", "yellow", "green"]
RISKS: tuple[str, ...] = ("red", "yellow", "green")

INVALID_REASONS: tuple[str, ...] = ("not_found", "corrupt", "wrong_format", "wrong_size", "blurry", "test_leak")

SPLITS: tuple[str, ...] = ("experiment", "gold_calib", "gold_report", "train")

QC_REASONS: tuple[str, ...] = (
    "no_objects",
    "suspect_box",
    "low_sam_score",
    "low_box_mask_iou",
    "small_object",
    "night",
    "rider_by_rule",
    "recovered",
)

QC_MODES: tuple[str, ...] = ("learned", "rule")
BOX_SOURCES: tuple[str, ...] = ("detected", "recovered")

# Giá trị mặc định khi không đọc được configs/default.yaml. Bình thường dùng m26pipeline.load_config()["qc_masks"].
DEFAULT_THRESHOLDS: dict[str, float] = {
    "red_below": 0.50,
    "green_from": 0.85,
    "sample_yellow": 0.20,
    "sample_green": 0.05,
}


@dataclass
class RLE:
    size: list[int]  # [height, width]
    counts: str  # chuỗi COCO RLE nén


@dataclass
class Box:
    label: str  # một tên trong CLASSES
    bbox: list[float]  # [x, y, w, h]
    score: float  # 0..1
    flag: Literal["ok", "suspect"] = "ok"  # Cổng B gắn "suspect" khi điểm thấp
    source: Literal["detected", "recovered"] = "detected"  # 1.1.0


@dataclass
class MaskResult:
    label: str
    bbox: list[float]  # [x, y, w, h]
    mask: RLE
    sam_score: float  # 0..1
    box_mask_iou: float  # 0..1
    prompt: Literal["box", "point"] = "box"
    # 1.1.0 – chép từ Box tương ứng để Backend ghi một dòng `predictions` không cần ghép lại
    score: float = 0.0  # điểm detect
    flag: Literal["ok", "suspect"] = "ok"
    source: Literal["detected", "recovered"] = "detected"
    p_wrong: float | None = None  # Cổng C điền; None khi chưa qua qc_masks


@dataclass
class ImageQC:
    image_id: str
    risk: Risk
    score: float  # 0..1; = 1 − TRUNG BÌNH p_wrong của các object (từ 0.6.0) (ảnh không có object: 0.0 → đỏ)
    objects: list[MaskResult]
    reasons: list[str] = field(default_factory=list)  # giá trị trong QC_REASONS
    # 1.1.0
    in_review_sample: bool = False  # vào mẫu duyệt Cổng D (đỏ luôn True)
    qc_mode: Literal["learned", "rule"] = "rule"
    night: bool = False


@dataclass
class ValidationResult:
    valid: list[str]
    invalid: list[dict]  # [{"path": "...", "reason": <INVALID_REASONS>}]


@dataclass
class AnnotStats:
    """Số đo cho 1 ảnh (1 frame) trong 1 job CVAT."""

    cvat_job_id: int
    frame: int
    annotator: str
    seconds: float
    clicks: int
    objects: int


@dataclass
class EvalResult:
    miou: float
    per_class: dict[str, float]


def category_id(label: str) -> int:
    """category_id COCO (bắt đầu từ 1) của một tên lớp."""
    return CLASSES.index(label) + 1


def to_dict(obj: Any) -> Any:
    """Dataclass (hoặc list dataclass) → dict, để trả JSON."""
    if is_dataclass(obj) and not isinstance(obj, type):
        return asdict(obj)
    if isinstance(obj, list):
        return [to_dict(o) for o in obj]
    return obj
