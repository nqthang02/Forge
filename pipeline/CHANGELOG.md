# Lịch sử thay đổi của Pipeline

Ghi lại mỗi khi đổi `m26pipeline/types.py` hoặc chữ ký hàm trong `m26pipeline/__init__.py`,
rồi nhắn cho nhóm Backend.

## 0.1.0 – Ngày 1
- Hợp đồng dữ liệu `CONTRACT_VERSION = 1.0.0`: `RLE`, `Box`, `MaskResult`, `ImageQC`,
  `ValidationResult`, `AnnotStats`, `EvalResult`.
- 11 hàm công khai trong `m26pipeline/__init__.py`.
- Lớp theo BDD100K: `pedestrian, rider, car, truck, bus, train, motorcycle, bicycle`.
- `image_size` luôn là `(height, width)`.
- ✅ `validate_images` chạy thật. Các hàm khác báo `NotImplementedError`.

## 0.2.0 – Ngày 1 (Phần 1)
- ✅ `bdd100k_to_coco(labels_path, images_dir, out_path)` (`m26pipeline/data/bdd100k.py`): nhãn BDD100K
  (RLE hoặc polygon) → COCO, mask RLE nén, `iscrowd` theo thuộc tính `crowd`. Thêm `subset_coco`, `rle_area_bbox`.
- ✅ `make_splits(...)` (`m26pipeline/data/split.py`): **thêm 2 tham số tùy chọn** `train_names`, `n_train`
  (experiment + gold lấy từ val, train lấy từ train). Gọi theo chữ ký cũ vẫn chạy như trước.
- `config.py`: đặt `YOLO_CONFIG_DIR = models/ultralytics` (cấu hình ultralytics riêng của dự án).
- Model v0: `models/pretrained/yolov8s-worldv2-bdd8.pt` (YOLO-World đã gắn 8 lớp, prompt `pedestrian` → "person"),
  `sam2.1_t.pt`. Đo trên CPU local: YOLO-World khoảng 0,3 giây/ảnh, SAM2 khoảng 1,8 giây/box.
- Không đổi `types.py` (CONTRACT_VERSION vẫn 1.0.0).

## 0.2.1 – Ngày 2 (đổi tên)
- **Đổi tên thư mục `core/` → `pipeline/`, package `m26core` → `m26pipeline`.**
  Backend sửa import: `from m26pipeline import detect, segment, ...` và cài bằng `pip install -e ../pipeline`.
- Chữ ký hàm và `types.py` không đổi (CONTRACT_VERSION vẫn 1.0.0).

## 0.3.0 – Ngày 2 (việc C-04: hợp đồng 1.1.0)
**CONTRACT_VERSION = 1.1.0.** Chỉ THÊM trường có giá trị mặc định, code cũ vẫn chạy.
- `Box.source` (`detected|recovered`).
- `MaskResult.score`, `flag`, `source` (chép từ box tương ứng), `p_wrong` (Cổng C điền, `None` trước đó).
  `segment()` cam kết `len(out) == len(boxes)`, cùng thứ tự → Backend ghi 1 dòng `predictions` từ 1 `MaskResult`.
- `ImageQC.in_review_sample`, `qc_mode` (`learned|rule`), `night`. `ImageQC.image_id` = **tên file ảnh**.
- `INVALID_REASONS` thêm `test_leak`; `validate_images(..., forbidden_names=set_tên_ảnh_test_vàng)`.
- `QC_REASONS` thêm `night`, `rider_by_rule`, `recovered`. Thêm `SPLITS`, `QC_MODES`, `BOX_SOURCES`.
- `qc_masks(..., qc_model=None)`: tên model chấm nhãn (`"qc-1"`); `None` → chế độ rule.
- API công khai thêm: `load_config()` (đọc `configs/default.yaml`), `SPLITS`, `mask_to_rle_string`, `rle_string_to_mask`.
- `config.SPLIT_IMAGE_DIRS`: thư mục ảnh của từng split.
- Chia tập: `experiment`, **`gold_calib`**, **`gold_report`**, `train` (bỏ `gold`).
- Docstring đầy đủ cho `detect` (map "v0" → `yolov8s-worldv2-bdd8.pt`), `qc_boxes`, `segment`, `render_overlay`, `to_coco`, `parse_cvat_logs`.

## Ghi chú SRS 2.4 – Ngày 2 (không đổi code Pipeline)
- Backend được import thêm `m26pipeline.types` (kiểu, `to_dict`) và `m26pipeline.config` (đường dẫn) – SRS 6.2. Đổi tên/xóa các hằng đường dẫn trong `config.py` thì báo Backend.
- Việc mới của Pipeline: khi chia tập thí nghiệm, ghi `data/splits/experiment_H1.txt`, `experiment_H2.txt` (SRS 9.2, cân số object).
- `CONTRACT_VERSION` giữ 1.1.0.
