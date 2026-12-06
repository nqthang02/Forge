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

## 0.4.0 – Ngày 2 (C-05 Phần 2 + C-06/C-07 Phần 3, chưa chạy trên ảnh thật)
- ✅ `detect` (YOLO-World, `"v0"` → `yolov8s-worldv2-bdd8.pt`), ✅ `qc_boxes` (NMS theo lớp, bỏ box nhỏ, **luật rider**, cờ suspect),
  ✅ `segment` (SAM2; `len(out) == len(boxes)`, cùng thứ tự).
- ✅ `qc_masks` **chế độ rule** (P(sai) = 1 − (0.5·box_mask_iou + 0.5·sam_score) + cộng thêm khi suspect/nhỏ/đêm/recovered),
  mẫu duyệt bằng băm tên ảnh, nhận biết ảnh đêm. Chế độ learned tự bật khi có `models/qc/<qc_model>.joblib` (C-10).
- ✅ `to_coco` (khớp pycocotools), ✅ `render_overlay` (rộng 640 px, ≤ 300 KB).
- **Thêm tham số tùy chọn (không phá code cũ):** `qc_masks(..., image_path=None)` để nhận biết ảnh đêm;
  `to_coco(..., image_sizes=None)` cho ảnh không có object. Backend nên truyền `image_path`.
- `configs/default.yaml` → `qc_masks`: thêm `low_sam_score`, `low_box_mask_iou`, `night_brightness`, `rule_add_*`.
- Script: `p2_run_pipeline.py` (đo giây/ảnh), `p3_export_cvat.py` (chia H1/H2 + COCO từng task + overlay, đường làm tay SRS 8.2).
- 31 test qua (có test chạy thật YOLO-World + SAM2 trên CPU).

## 0.5.0 – Ngày 2 (Phần 4 + Phần 5 code; nguồn GT dự phòng)
**Dữ liệu:** trang tải BDD100K (bdd-data.berkeley.edu) của nhóm KHÔNG có nhãn instance segmentation (`ins_seg`).
Đã tải: `bdd100k_seg_maps.zip` (semantic 8.000 ảnh 10K) + `bdd100k_labels.zip` (box bộ 100K) + 10K Images.
→ Thêm `m26pipeline/data/seg_maps.py`:
- `seg_maps_to_coco`: semantic → COCO, mỗi **vùng liền nhau** của một lớp = 1 object; vùng 255 = crowd.
  **mIoU theo SRS 9.1 chính xác tuyệt đối** (hợp mask theo lớp). Phép theo từng object (oracle, nhãn đúng/sai)
  là xấp xỉ khi hai vật cùng lớp chạm nhau.
- `det100k_to_coco`: box 100K (person→pedestrian, motor→motorcycle, bike→bicycle) cho fine-tune.
- `p1_prepare_data.py` tự chọn: có `ins_seg_*.json` thì dùng; không có thì dùng seg_maps. Tập train = ảnh train có box.
**Phần 4 (C-08):** ✅ `compute_miou` (polygon / RLE nén / RLE chưa nén; loại vùng crowd), `per_image_iou`;
✅ `parse_cvat_logs` (+ `read_events` CSV/JSON; dự phòng click = số thao tác shape) – định dạng chốt sau A-03.
`p4_measure.py` → `experiments/results/compare_<split>.json` đúng dạng SRS #16.
`m26pipeline/export/cvat_io.py`: `load_coco` (zip/json export CVAT), `merge_coco` (gộp theo tên lớp).
**Phần 5:** `m26pipeline/training/qc_train.py` (nhãn đúng/sai = IoU với vùng GT cùng lớp trong box nới 10%;
`train_qc` hồi quy logistic + 5-fold CV; `effort_curve`; `feedback_records`), ✅ `finetune` (COCO→YOLO + ultralytics),
✅ `evaluate_gold` (gold_report). `p5_qc_and_train.py`: train-qc / oracle / effort-curve / qc-by-risk / feedback / gold.
`notebooks/finetune_kaggle.ipynb`. Cài `scikit-learn`, `joblib` (thêm vào extra `[ai]`).

## 0.5.1 – Ngày 2 (chạy thật Phần 1–2 + sửa theo review)
- **Phần 1 chạy thật:** val 1.000 ảnh / 7.243 object, train 7.000 / 50.836 (GT từ semantic); Cổng A loại 7 ảnh mờ.
  Split: experiment 50 (378 obj), gold_calib 100 (718), gold_report 100 (731), train 1.500 (ảnh có box 100K).
  Agent review: 4 split rời nhau, GT khớp PNG semantic (IoU 0,999–1,000), không rò test vàng.
- **Phần 2 chạy thật (20 ảnh):** 2,5 s/ảnh trên CPU (YOLO-World 0,35 s, SAM2 0,27 s/box). mIoU AI v0 = **0,505**
  (car 0,71, pedestrian 0,54, truck 0,16; bus/rider/motorcycle/bicycle 0).
- **Sửa Cổng B theo review** (vẫn trong phạm vi "lọc box" của sơ đồ chốt, ngưỡng trong `default.yaml` → `qc_boxes`):
  - `cross_class_iou: 0.70`: box KHÁC lớp trùng nhau (car/truck, truck/bus, bicycle/motorcycle…) → giữ box điểm cao hơn.
  - Luật nắp capo xe mình: box chạm đáy (≥ 98% chiều cao), rộng ≥ 60%, điểm < 0,30 → bỏ.
- SRS 9.1: ghi đúng cách xử lý vùng crowd (loại khỏi cả GT lẫn dự đoán).

## 0.6.0 – Ngày 2 (hiệu chỉnh Cổng C trên gold_calib)
- `qc_masks`: **điểm ảnh = 1 − trung bình `p_wrong`** (trước: 1 − max). Trên gold_calib, trung bình tương quan với
  mIoU ảnh 0,37, max chỉ 0,26 (gần như ảnh nào cũng có ít nhất 1 object sai → max làm hầu hết ảnh thành Đỏ).
- Ngưỡng theo **từng chế độ** (`default.yaml` → `qc_masks`), chọn theo phân vị 30/70 điểm ảnh trên gold_calib:
  rule `red_below 0.803 / green_from 0.86`; learned (qc-1) `learned_red_below 0.524 / learned_green_from 0.643`.
  Khi API trả `thresholds` cho web: dùng cặp của chế độ đang chạy.
- Kiểm chứng trên gold_report (không dùng để hiệu chỉnh), qc-1: mIoU Đỏ 0,463 < Vàng 0,542 < Xanh 0,573.
- Chữ ký hàm, `types.py` không đổi (CONTRACT_VERSION vẫn 1.1.0). 47 test qua.

## 0.6.1 – Ngày 2 (sửa theo review Phần 3–5)
- `parse_cvat_logs`: tính **theo từng người** trong job (người duyệt không lẫn vào annotator); chưa biết frame thì
  chưa tính giờ; đọc thêm `payload.to` của `change:frame`; click = sự kiện click + số lần tạo/sửa shape, áp dụng
  giống nhau cho Baseline và Pilot (bỏ cơ chế "dự phòng chỉ khi không có click"). Mỗi `AnnotStats` = 1 người.
- `compute_miou`: cờ `iscrowd` chỉ dùng ở GT; mask dự đoán/nhãn người làm luôn được tính. `feedback_records` tương tự.
- p3: bảo đảm ≥ 1 ảnh Xanh trong mẫu duyệt (băm nhỏ nhất); `summary.json` có `qc_model`. Hướng dẫn: Sorting = Predefined.
- p4: thứ tự frame lấy từ file export CVAT; job Baseline có dấu hiệu AI (`interactor`, `call:function`…) bị loại
  (`excluded_tasks`); `qc_model` ghi tên model.
- p5: `train-qc` chỉ cho gold_calib và tự tính ngưỡng (phân vị 30/70) → `qc_calibration.json` có `red_below/green_from`
  ở gốc (SRS 5.4); `effort-curve` dùng p_wrong THẬT của Cổng C rule; lệnh mới **`retrain-qc`** (vòng V1);
  `qc_by_risk_<split>.json` cho split khác experiment; `effort_curve_<tên>.json` cho model khác qc-1.
- `finetune`: `data.yaml` dùng "person" cho pedestrian (cùng prompt v0).
- Kết quả: oracle box gold_calib 0,822 vs pipeline 0,535 (lỗi chủ yếu ở box → fine-tune YOLO-World đúng hướng);
  effort curve gold_report: xem 30% object, learned còn lọt 45% lỗi, rule 55%. 49 test qua.

## 0.6.2 – Ngày 2 (chọn 200 ảnh gán tay)
- `scripts/p1_select_gold_manual.py`: 200 ảnh val đủ 8 lớp, ngoài mọi split cũ, đã qua Cổng A → `data/splits/gold_manual.txt`,
  `gt_coco_gold_manual.json`, ảnh ở `data/outputs/gold_manual/Tong_200_anh/`. 1.627 object (train 12, rider 36, motorcycle 38, bicycle 72…).
  Không thay gold_calib/gold_report (tránh phải hiệu chỉnh lại Cổng C).

## 0.6.3 – Ngày 2 (v1 = YOLO-World fine-tune)
- `scripts/p5_finetune_cpu.py 1500 10 v1` (CPU local, 2 giờ 5 phút) → `models/finetuned/v1.pt`.
- gold_report: **v0 0,522 → v1 0,614** (+0,092) → `gold_v0_v1.json` `active = v1`. Theo lớp: car 0,75→0,83, pedestrian 0,35→0,39,
  rider 0→0,15, motorcycle 0,20→0,26, bus 0,35→0,38, truck 0,22→0,26; bicycle 0,03→0 và train 0→0 (quá ít mẫu).
- Backend: batch mới gọi `detect(..., "v1", ...)`. qc-1 và ngưỡng Cổng C hiệu chỉnh trên đầu ra v0 → khi chuyển sang v1 nên chạy
  lại `p2 --split gold_calib` với v1 rồi `train-qc` (đúng vòng V2 → Cổng C).
- Chia 4 người (`scripts/p1_split_gold_manual.py`): `data/outputs/gold_manual/<Tên>/images/` (50 ảnh) +
  `<Tên>/annotations/annotations.zip` (export COCO 1.0 từ CVAT, không kèm ảnh).
