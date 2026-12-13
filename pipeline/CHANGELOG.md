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

## 0.7.0 – Ngày 3 (07/12: chốt sơ đồ "thêm fine-tune ở 3 điểm, gộp 5 ô")
**CONTRACT_VERSION = 1.2.0** – chỉ THÊM tham số tùy chọn, code Backend cũ vẫn chạy.
- `segment(image_path, boxes, points=None, sam_version="v0")`: "v1", "v2"… dùng decoder SAM2 đã fine-tune
  (`models/finetuned/sam_<v>/sam2.1_t.pt`). Sửa lỗi: gọi SAM2 với `conf=0` để giữ mọi mask (trước đây ultralytics bỏ mask
  điểm thấp → có thể lệch thứ tự box/mask).
- Mới `m26pipeline/training/sam_finetune.py`: fine-tune **decoder** SAM2 (encoder đóng băng), box GT làm nhiễu ±5–10%,
  loss BCE + Dice + MSE đầu IoU (giữ `sam_score` đúng cho Cổng C).
- `configs/default.yaml`: `qc_masks.wrong_iou` 0,5 → **0,7** (khởi động QC từ seed theo sơ đồ chốt).
- Mới `scripts/p6_rounds.py`: chạy nhiều vòng đúng sơ đồ chốt – kho GT seed / pool / test vàng; GĐ0 fine-tune v1
  (YOLO-World + SAM2) + đo v0/v1 + khởi động QC; mỗi vòng GĐ1→GĐ4, batch sau ưu tiên ảnh khó, học lại CHỈ trên nhãn
  người xác nhận, v(K+1) nhận theo thẻ điểm test vàng; sao lưu sau mỗi giai đoạn (`--resume`). GĐ3 mô phỏng bằng GT.
- `prepare` tạo `data/splits/pool.txt` (1.476 ảnh) + `gt_coco_pool.json`, `det_coco_pool.json`.
- Notebook: `notebooks/rounds_kaggle.ipynb` (Kaggle GPU, tự đẩy qua API), `notebooks/rounds_colab.ipynb` (Colab, sao lưu
  Google Drive + đẩy `m26-ckpt` lên Kaggle sau mỗi vòng). 51 test qua.
- Đồng bộ tài liệu theo sơ đồ 07/12: SRS (FR-C06/C12/C13b/C15, bảng thuật ngữ, nhãn split), checklist (Phần 6),
  README pipeline/data/models, chú thích `split.py`, `default.yaml`, `p5_qc_and_train.py` (đánh dấu luồng cũ). Enum
  `SPLITS` giữ nguyên (`pool` chỉ dùng nội bộ `p6_rounds.py`).

## 0.7.1 – 07/12 (sau vòng 1 trên Colab T4)
Vòng 1 thật: v0 0,529 → v1 0,614 → v2 0,629 mIoU test vàng; SAM2 oracle 0,822 → 0,871; QC AUC 0,87. Lớp khó v1 0,152 → v2 0,132
(rider 0,145 → 0,057) → thêm 2 luật cho vòng ≥ 2 trong `p6_rounds.py`:
- Nhận model: thêm điều kiện **mIoU lớp khó không sụt quá 0,02** so với model đang dùng (chống "quên" ca khó).
- Cổng D: mẫu Xanh lỗi > `review.green_error_alert` → người duyệt (mô phỏng) **duyệt + sửa toàn bộ Xanh** của batch
  (`gd3.gate_d_escalated_all_green`); các ảnh này thành nhãn xác nhận để học lại.
Học lại vẫn từ v0 trên seed + TOÀN BỘ nhãn xác nhận các vòng (không quên dữ liệu cũ). v2 được nhận theo luật cũ.
- GĐ1 vòng ≥ 2: ~60% batch (`HARD_SHARE`) = ảnh AI dự đoán có lớp khó (bicycle/motorcycle/rider/train/truck, không nhìn GT),
  điểm QC thấp trước; phần còn lại = ảnh điểm QC thấp nhất.
- Sửa chậm GĐ3: so mask AI với GT **một lần cho cả batch** (trước gọi từng ảnh → giải nén GT cả batch 300 lần, GĐ3
  ~30–45 phút → ~1 phút). Kết quả không đổi (đã so trên dữ liệu thử).
- Cuối mỗi vòng tự lưu `<out>/VongN/` (Drive): `vN+1.pt`, `sam_vN+1__sam2.1_t.pt`, `qc-N+1.joblib` (kể cả khi model không
  được nhận), `round_N.json`, `summary.json`, `labels_roundN_coco.json` (Vong1 thêm `round_0.json`). Khi chạy tiếp, tự bù
  các VongN còn thiếu (chỉ chép file chưa có). Bỏ ô 5 chụp tay trong `colab_1_vong.ipynb`.

## 0.7.2 – 07/12 (sau vòng 2: v3 lớp khó 0,157 cao nhất nhưng tổng 0,616 < v2 0,629, car và motorcycle sụt)
Giảm "hên xui" giữa các lần train, áp từ **vòng 3** (vòng 1–2 giữ nguyên như đã chạy):
- **Học tiếp** (`WARM_FROM = 3`): YOLO-World + decoder SAM2 xuất phát từ model ĐANG DÙNG thay vì v0, vẫn học lại TOÀN BỘ
  seed + nhãn đã xác nhận; YOLO-World AdamW lr0 4e-4, warmup 1, `--warm-epochs` 15.
- **Batch 50/50** (`HARD_SHARE` 0.6 → 0.5): nửa ảnh có lớp khó, nửa ảnh điểm QC thấp nhất.
- **Nhận model có kiểm chứng nhiễu** (`accept_boot`): lấy mẫu lại 200 ảnh test vàng 1.000 lần (ghép cặp) → khoảng tin
  cậy 90% chênh lệch tổng / lớp khó / từng lớp. Nhận khi hơn v0, KHÔNG chỉ số nào kém đi thật (tổng/lớp khó > 0,01,
  từng lớp > 0,05 và cận trên < 0), và tổng HOẶC lớp khó tốt hơn thật (cận dưới > 0) hoặc bắt thêm lớp. Không thì giữ
  model cũ (nhãn mới vẫn giữ cho lần sau). Ghi `learn.base`, `learn.delta_ci90` vào round_N.json.
- `finetune(..., **train_kw)` nhận thêm optimizer/lr0/warmup_epochs.

## 0.7.3 – 07/12 (tối, sau vòng 5: pool hết, v4 tốt nhất 0,6455; test vàng quá ít ảnh lớp hiếm)
Không đổi hợp đồng (`types.py`, 11 hàm giữ nguyên).
- **`p6_rounds.py extend`** (chạy 1 lần, đã chạy): dùng nốt 4.024 ảnh 10K-train chưa dùng.
  - **Test LỚP KHÓ** `data/splits/gold_hard.txt` + `gt_coco_gold_hard.json`: 160 ảnh có rider/motorcycle/bicycle/train
    (số ảnh: rider 72, motorcycle 62, bicycle 87, train 13; test vàng chỉ 5/7/7/3). CHỈ chấm điểm, không train/chỉnh.
  - 3.864 ảnh còn lại **nối vào cuối** `pool.txt` (1.476 → 5.340; thứ tự cũ giữ nguyên nên sao lưu cũ chạy tiếp đúng).
    Ảnh mới không có box 100K → box = khung bao vùng mask GT (bỏ crowd, vùng < 5 px hoặc < 100 px²). Hạn chế: xe sát
    nhau có thể gộp 1 box (GT là semantic); mIoU tính theo lớp nên ít ảnh hưởng, và luật nhận model vẫn chặn nếu kém đi.
- Mỗi lần chấm model: thêm thẻ `hard_set` (mIoU lớp khó trên test lớp khó). Model cũ/v0 chưa có thì tự chấm bù.
- `accept_boot`: thêm khoảng tin cậy trên test lớp khó (`hardset_*`); "kém đi thật" ở đó cũng bị loại; "lớp khó tốt
  hơn thật" tính cả test lớp khó. `summary.json` thêm cột `candidate_hardset_hard_miou`.
- Vòng ≥ 2: chấm sơ bộ tối đa `SCAN_MAX` = 1.200 ảnh pool (mẫu ngẫu nhiên cố định theo vòng) để chọn batch khó.
- **Ảnh 960**: `colab_1_vong.ipynb` truyền `--imgsz 960`. `detect()` không cần sửa: ultralytics tự dự đoán ở imgsz lúc
  train lưu trong `.pt` (v0–v6 = 640, model mới = 960). Notebook mặc định `ROUNDS = 7`.

## 0.8.0 – 08/12 (chuẩn bị thí nghiệm thật; gộp main có Backend 2.5)
Hợp đồng vẫn `1.2.0`, chỉ THÊM (gọi như cũ vẫn chạy):
- ✅ **`compare_ai_final(ai_coco, final_coco, sampled_green, risk_of=None)`** (C-16, SRS 9.1): ghép object AI ↔ nhãn cuối
  cùng lớp theo IoU **mask** (bản tạm của Backend dùng IoU box); trả `by_risk` (khi có `risk_of`), `all`,
  `green_sample_error_rate`, `green_alert`, `per_image`. Ngưỡng mới `feedback.match_iou` 0.50, `feedback.kept_iou` 0.95.
  **Backend nên truyền `risk_of`** (tên ảnh → màu), không thì không có `by_risk`.
- `default.yaml`: ngưỡng Cổng C chế độ learned = ngưỡng chốt từ seed của quy trình 07/12 (`learned_red_below` 0.3729,
  `learned_green_from` 0.5076; số cũ 0.524/0.643). Chế độ rule giữ nguyên.
- `scripts/p7_prepare_pilot.py`: ghi `experiments/results/gold_v0_v1.json` (active **v8**, `active_sam` sam_v8,
  `active_qc` qc-8, thẻ điểm v0 và v8 trên test vàng) + `data/splits/experiment_H1.txt`, `experiment_H2.txt` (25/25 ảnh,
  164/164 object) + kiểm tra đủ bộ 3 file model.
- Backend cần sửa để dùng đúng bộ model: `segment(..., sam_version=model_version)`, `qc_masks(..., image_path=path)`,
  chọn model theo `gold_v0_v1.json` – chi tiết `docs/ban-giao/yeu-cau-sua-backend-2026-12-08.docx`.

## 0.8.1 – 08/12 (chuẩn bị thí nghiệm Baseline vs Pilot)
- `scripts/p8_demo_compare.py`: demo **v0 vs model đang dùng** (mặc định từ `gold_v0_v1.json` = v8) trên ảnh không dùng để
  train (mặc định split `experiment`). Mỗi bộ chạy trọn GĐ2 (YOLO-World → Cổng B → SAM2 → Cổng C); ra ảnh 3 khung
  GT | v0 | v8 (mIoU ảnh, số vật, màu rủi ro) + `summary.md/json` (bảng từng ảnh, theo lớp, Đỏ/Vàng/Xanh). Chỉ dự đoán, CPU.
  Ảnh `.jpg` không commit (`.gitignore`).
- `cvat/huong-dan-annotator.md` viết lại theo mô hình 4.1: mỗi người tài khoản web + CVAT riêng, batch `experiment`
  (A vẽ tay H1, B vẽ tay H2), thứ tự A Baseline trước / B Pilot trước, task `pilot_red/yellow/green` + `baseline`,
  tự duyệt Cổng D (mọi ảnh Đỏ + ảnh mẫu; toàn bộ Xanh khi báo động). `cvat/README.md` cập nhật bảng task.


## 0.9.0 – 08/12 (vòng 8: BDD + IDD)
- `m26pipeline/data/idd.py`: IDD Segmentation (polygon kiểu Cityscapes) → COCO 8 lớp, mask RLE theo đúng thứ tự che
  khuất, `…group` → crowd, lớp ngoài 8 lớp (autorickshaw, vehicle fallback…) bỏ, ảnh thu về rộng 1280. 3 test mới.
- `p6_rounds.py idd --src <IDD>`: pool IDD 3.000 ảnh (split train IDD) + test IDD 300 ảnh (split val IDD, chỉ chấm).
- `p6_rounds.py run --idd-from 8 --idd-batch 3000`: vòng ≥ 8 lấy batch từ pool IDD, đi đủ GĐ1→GĐ4 (Cổng A chặn mọi
  ảnh test, người sửa mô phỏng bằng GT IDD, chỉ học nhãn đã xác nhận, học lại seed + mọi nhãn xác nhận BDD + IDD).
  Chấm thêm test IDD (`card.idd_set`, `test_risk_idd` = Cổng C trên IDD). Luật nhận vòng IDD: test vàng BDD không kém
  đi thật VÀ test IDD tốt hơn thật (bootstrap 90%). Không đổi hợp đồng.
- `notebooks/colab_1_vong.ipynb`: `ROUNDS = 8`, tải thêm dataset Kaggle `m26-idd` (private), kiểm tra không rò test IDD.
- Sửa (08/12): GĐ3 so nhãn AI với GT theo từng phần 200 ảnh (`label_chunked`) – batch 3.000 ảnh IDD giải nén GT một
  lần cần ≈20 GB RAM, Colab giết tiến trình ngay sau `r8_gd2`. Kết quả y hệt cách cũ (đã kiểm tra).

## 0.9.1 – 08/12 (vòng 9: IDD đợt 2)
- Vòng 8 xong: **v9 được nhận** (test IDD 0,400 → 0,529; test vàng BDD 0,658 → 0,647 trong mức nhiễu; lớp khó BDD
  0,213 → 0,273). `gold_v0_v1.json` → active v9 / qc-9. `p7_prepare_pilot.py` nhắc đúng thư mục Drive `VongN`.
- `p6_rounds.py`: pool IDD nạp nhiều đợt (`idd_pool.txt` + `idd_pool2.txt` + …, GT `gt_coco_idd_pool2.json`); ảnh đã
  dùng nằm trong `used` → vòng 9 tự lấy 2.000 ảnh mới. Test IDD giữ nguyên.
- `scripts/colab_idd_prepare_2.py` (+ `.ipynb`): 2.000 ảnh IDD train mới, không trùng đợt 1; 60% ca khó, 40% ưu tiên
  ≥ 3 ô tô → `MyDrive/m26_rounds/idd/m26-idd-2.zip`. Notebook vòng: `ROUNDS = 9`, ô 2b nạp cả 2 đợt.

## 0.9.2 – 09/12 (kết quả vòng 9, sửa Cổng B + tiling, chuẩn bị vòng 10 cân bằng BDD+IDD)
Không đổi hợp đồng (`CONTRACT_VERSION` giữ `1.2.0`, 11 hàm + tiện ích giữ nguyên chữ ký).
- **Kết quả Vòng 9 (`v10`):** test IDD tăng mạnh **0,529 → 0,574** (+0,045), lớp khó IDD 0,321 → 0,351, `car` BDD hồi phục
  0,840 → 0,854, `hard_set` 160 ảnh tăng 0,233 → 0,242 (motorcycle +0,056 thật), SAM2 oracle 0,8774. Tuy nhiên `accept_boot`
  **từ chối v10** do `hard_miou` trên test vàng BDD 200 ảnh giảm (0,273 → 0,226) → giữ active **`v9` + `sam_v9`**, nhận **`qc-10`**
  (AUC 0,858; tỷ lệ cần người test vàng BDD giảm 53,0% → 45,5%). Cập nhật `gold_v0_v1.json` và `TONG_KET.md`.
- **Cổng B (`qc_boxes.py`):** miễn trừ cặp đồng tồn tại `(rider, motorcycle)` và `(rider, bicycle)` khỏi `cross_class_iou`
  để góc nhìn sau/trước (chồng > 70%) không xóa nhầm 1 trong 2 object.
- **Vật nhỏ (`detect.py`):** cài đặt tùy chọn `detect.tiling` (lưới 2×2 chồng mép 20%, mặc định vẫn `false` trong `default.yaml`)
  sau khi đo 30 ảnh seed thấy 67/74 vật bị bỏ sót đều `< 32 px`. Thêm 2 unit test ở `test_part2.py` (58 test qua).
- **Sao lưu & Vòng 10 (`p6_rounds.py`, `colab_1_vong.ipynb`):**
  - Tách mốc sao lưu `r{R}_learn_yolo` ngay giữa YOLO-World và SAM2 (không mất công YOLO nếu Colab ngắt lúc train SAM2).
  - Thêm `patience=10` cho YOLO-World warm-start; thêm `--idd-to` và `--bdd-batch` để Vòng 10 quay lại pool BDD lấy 600 ảnh
    khó (cân bằng ~4.092 BDD + 5.000 IDD ≈ 9.092 ảnh). `accept_boot` kiểm chống sụt cả 3 tập test (BDD vàng, lớp khó 160, IDD 300).
- **Sửa lỗi `p7_prepare_pilot.py`:** tự tìm `round_N.json` ở thư mục `vong_N/` khi `active_model` đến từ vòng trước vòng `summary.json`,
  và in đúng thư mục Drive cho từng file khi model và QC thuộc 2 vòng khác nhau (`Vong8/` + `Vong9/`).
- **Mới `scripts/p9_eval_vn.py`:** chấm so sánh nhiều phiên bản model (`v0`, `v8`, `v9`, `v11`…) trên bộ 200 ảnh Việt Nam
  (export COCO 1.0 từ CVAT), có tùy chọn `--merge-rider` để đo thêm chế độ gộp `rider` + `motorcycle`/`bicycle`.

## 0.9.3 – 09/12 (kết quả vòng 10 & nâng cấp Detector sang `yolo26l` → `v12`)
Không đổi hợp đồng (`CONTRACT_VERSION` giữ `1.2.0`, 11 hàm công khai giữ nguyên chữ ký).
- **Kết quả Vòng 10 (`v11`, 9.092 ảnh):** phá kỷ lục trên toàn bộ các tập đo lớn — Test IDD **0,5750** (+0,0456 thật; lớp khó **0,3615**),
  Test lớp khó BDD 160 ảnh **0,2569** (+0,0241 thật: motorcycle +0,071, rider +0,040 trên 72 ảnh), SAM2 oracle **0,8777**;
  Test vàng BDD 0,6407 (trong nhiễu), `hard_miou` hồi phục 0,226 → 0,255 (`bicycle` 0,211 → 0,386). `accept_boot` chặn duy nhất
  do 5 ảnh `rider` trên test vàng (`-0,007` cận trên). `qc-11` được nhận (142.814 object, AUC 0,8576).
- **Hỗ trợ `YOLO26` (`detect.py`, `finetune.py`):** `_load()` chuyển sang `ultralytics.YOLO(path)` (tự nạp mượt cả `WorldModel`
  `v0`–`v11` lẫn `yolo26l` `v12`); `finetune()` nhận `base_version="yolo26l.pt"` (chỉ gọi `set_classes` cho `WorldModel`).
- **Mới `scripts/p6_v12_yolo26.py` + `notebooks/colab_v12_yolo26.ipynb`:** train `yolo26l.pt` trên trọn 9.092 ảnh từ sao lưu Vòng 10
  (`imgsz=960`, `40 epoch`, `patience=10`, `batch=16`) + `sam_v12` (2 epoch từ `sam_v11`) + `qc-12`, chấm đối chứng `v12` vs `v11` vs `v9` vs `v0`.
  Chỉ đọc `ckpt/state.pkl` và lưu riêng vào `Vong11_yolo26/` để giữ nguyên 100% backup YOLO-World.

## 0.9.4 – 11/12 (sửa lỗi CVAT RLE `iscrowd`, gộp 150 ảnh VN, chuẩn bị Gói A `v13`)
Không đổi hợp đồng (`CONTRACT_VERSION` giữ `1.2.0`, 11 hàm công khai giữ nguyên chữ ký; chỉ thêm tham số tùy chọn).
- **Sửa lỗi CVAT RLE `"iscrowd": 1`:** thêm `is_crowd(ann)` trong `m26pipeline/metrics/miou.py` (ưu tiên đọc `attributes.crowd`
  khi có, giữ nguyên `iscrowd` cho BDD100K/IDD chuẩn) và áp dụng đồng bộ cho `miou.py`, `ai_final.py`, `finetune.py`,
  `sam_finetune.py` (hỗ trợ cả RLE chưa nén `list[int]`), `p6_rounds.py`, `p9_eval_vn.py`.
- **Gộp & kiểm chứng bộ VN (`cvat_io.py`, `p9_eval_vn.py`):** `load_coco()` nhận cả file lẫn thư mục, thêm `load_coco_many()`
  gộp nhiều file JSON/thư mục; `p9_eval_vn.py` tự quét đệ quy ảnh, kiểm tra khớp kích thước/EXIF/bbox/RLE và hỗ trợ `--imgsz`,
  `--class-conf`, `--export-merged-gt`, `--audit-only`. Đã kiểm chứng và xuất `data/Test_VietNam/gt_vn_150_merged.json`
  (150/150 ảnh, 2.294 object + 6 crowd, 0 lệch kích thước/tọa độ).
- **Nâng cấp cho Gói A (`v13`):**
  - `detect.py` + `configs/default.yaml`: hỗ trợ `detect.imgsz` (`960` / `1280` tùy chỉnh) và `detect.class_conf_thresholds`
    (ngưỡng conf riêng cho 8 lớp); thêm `m26pipeline/training/conf_tune.py` tối ưu 8 ngưỡng trên tập seed/val.
  - `sam_finetune.py` + `config.py`: `sam_path()` tự nhận diện song song `sam2.1_t.pt` (`v12`) và `sam2.1_s.pt` (`v13`);
    `finetune_sam()` hỗ trợ `base_version="sam2.1_s.pt"`.
  - `qc_masks.py` + `qc_train.py`: hỗ trợ **`qc-13` (6 đặc trưng: 4 đặc trưng cũ + `class_id` OneHot + `neighbor_iou`)**,
    tự tương thích ngược với `qc-1..qc-12` (4 đặc trưng).
  - Mới `scripts/p6_v13_goi_a.py` + `notebooks/colab_v13_goi_a.ipynb` (Mốc 0 chấm chuẩn VN `v12` 640/960/8-conf + Mốc 1..5
    train & chấm đối chứng `v13` Gói A, sao lưu Drive sau mỗi epoch).
- 63/63 unit test qua (`test_goi_a.py` + 58 test cũ).

## 0.9.5 – 13/12 (sửa `is_crowd` cho CVAT 2.82, GT theo tên file cho batch tải ảnh lên)
- 🐛 `is_crowd` (`metrics/miou.py`): CVAT 2.82 xuất mask RLE với `iscrowd: 1` nhưng `attributes` chỉ có `occluded`
  (không có `crowd`) → trước đây mọi mask bị coi là crowd và bị bỏ, khiến `compare_ai_final` báo AI "bị xoá 100%",
  bật nhầm báo động mẫu Xanh (`green_alert`). Nay: có `attributes` (xuất từ CVAT) thì chỉ là crowd khi `attributes.crowd = True`.
  Kiểm chứng lô demo 22: Vàng 25/25 + Xanh 31/31 vật AI được giữ, hết báo động. Thêm test trong `tests/test_goi_a.py`; 63 test qua.
- Backend (chỉ thêm, báo nhóm Backend): `storage.gt_coco_by_files()` + `measure.run` dùng khi batch không có split
  (ảnh tải lên) → tìm GT theo tên file trong `data/processed/gt_coco_*.json`, nhờ vậy lô tải ảnh BDD vẫn có mIoU
  (lô 22: Baseline 0,497 → Pilot 0,587).
- Không đổi `types.py` / chữ ký hàm công khai.
- Backend (báo nhóm Backend): DB Postgres cloud **dùng chung** nhiều máy host → trước đây máy nào khởi động backend mà
  thiếu `v13.pt`/`sam_v13`/`qc-13.joblib` thì `seed_models` hạ model active của CẢ NHÓM về v0 (nguyên nhân web báo
  "đang chạy Model v0", và qc-13 tự tắt). Nay `seed_models` giữ nguyên model active trong DB khi máy thiếu file;
  `models_seed.local_choice()` cho batch mới trên máy thiếu file tự dùng bản tốt nhất máy có (không ghi DB).
- Backend (báo nhóm Backend): khởi động lại backend ở MỘT máy từng đánh `failed` (`server_restarted`) MỌI batch đang
  chạy AI trong DB chung, kể cả batch đang chạy trên máy khác. Nay thêm cột `batches.runner_host` (ghi lúc bấm Chạy AI,
  mặc định tên máy, đặt riêng bằng `M26_HOST_ID`); `recover_interrupted` chỉ đánh failed batch của chính máy đó, hoặc
  batch đã quá 30 phút không cập nhật tiến độ (máy chạy nó đã chết).
