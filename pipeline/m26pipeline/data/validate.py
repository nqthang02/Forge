"""Phần 1 – việc 1.4: kiểm tra tính hợp lệ của ảnh (GĐ 1 – Data Validation)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from m26pipeline.types import ValidationResult

ALLOWED_FORMATS = {"JPEG", "PNG"}
DEFAULT_MIN_SIZE = (360, 640)  # (height, width); ảnh BDD100K là 720x1280
# Phương sai Laplacian dưới ngưỡng này coi là mờ. Đặt thấp để không loại nhầm ảnh ban đêm;
# hiệu chỉnh lại khi có dữ liệu thật.
DEFAULT_BLUR_THRESHOLD = 20.0


def blur_score(gray: Image.Image, work_width: int = 640) -> float:
    """Phương sai Laplacian của ảnh xám (thu nhỏ để chạy nhanh). Càng thấp càng mờ."""
    if gray.width > work_width:
        ratio = work_width / gray.width
        gray = gray.resize((work_width, max(1, int(gray.height * ratio))))
    a = np.asarray(gray, dtype=np.float32)
    if a.shape[0] < 3 or a.shape[1] < 3:
        return 0.0
    lap = a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:] - 4.0 * a[1:-1, 1:-1]
    return float(lap.var())


def validate_images(
    paths: list[str],
    *,
    min_size: tuple[int, int] = DEFAULT_MIN_SIZE,
    blur_threshold: float = DEFAULT_BLUR_THRESHOLD,
    forbidden_names: set[str] | None = None,
) -> ValidationResult:
    """Cổng A. Mỗi ảnh hỏng → một dòng `{"path", "reason"}` với reason trong `INVALID_REASONS`.

    forbidden_names: tên file (không kèm thư mục) bị cấm, thường là ảnh test vàng
    (`gold_calib` + `gold_report`). Ảnh trùng tên → reason `test_leak`. Backend truyền
    danh sách này cho mọi batch, TRỪ batch tạo từ chính split `gold_calib` / `gold_report`.
    """
    forbidden = forbidden_names or set()
    valid: list[str] = []
    invalid: list[dict] = []
    for p in paths:
        reason = "test_leak" if Path(p).name in forbidden else _check_one(Path(p), min_size, blur_threshold)
        if reason is None:
            valid.append(p)
        else:
            invalid.append({"path": p, "reason": reason})
    return ValidationResult(valid=valid, invalid=invalid)


def _check_one(path: Path, min_size: tuple[int, int], blur_threshold: float) -> str | None:
    if not path.is_file():
        return "not_found"
    try:
        with Image.open(path) as im:
            fmt = im.format
            im.verify()
    except Exception:
        return "corrupt"
    if fmt not in ALLOWED_FORMATS:
        return "wrong_format"
    try:
        with Image.open(path) as im:
            im.load()
            width, height = im.size
            gray = im.convert("L")
    except Exception:
        return "corrupt"
    if height < min_size[0] or width < min_size[1]:
        return "wrong_size"
    if blur_score(gray) < blur_threshold:
        return "blurry"
    return None
