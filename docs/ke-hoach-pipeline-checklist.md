# Checklist phần Pipeline M26: làm gì, theo thứ tự nào

Cách dùng: làm từ trên xuống, xong việc nào thì đánh `[x]`.
Cột **Ai**: 👤 = anh tự làm (tải dữ liệu, thao tác CVAT, Kaggle) · 🤖 = nhờ Claude viết code.
Mỗi phần có **Xong khi**, tức là điều kiện để chuyển sang phần sau.
Bảng chia việc chính thức (mã C-01…C-15, ngày, điểm bàn giao với Backend/Frontend) nằm ở **`docs/SRS_M26.md` mục 11.1**; file này là bản chi tiết để đánh dấu.
Việc mới từ SRS v2.0–2.3: **`make_splits` tách test vàng thành `gold_calib.txt` (100) + `gold_report.txt` (100)** và commit `data/splits/` · **C-04** nâng `types.py` lên 1.1.0 (ngày 1–2) · luật rider trong `qc_boxes` · `test_leak` ở Cổng A · chọn mẫu duyệt trong `qc_masks`.

---

## Phần 1: Dữ liệu (ngày 1)

| | Việc | Ai | Kết quả |
|---|---|---|---|
| [x] | 1.1 Tạo `pipeline/.venv`, cài `pip install -e ".[ai,dev]"` (PyTorch CPU) + tải model v0 (`scripts/p1_download_models.py`) | 🤖 | xong: YOLO-World 0,3 giây/ảnh, SAM2 1,8 giây/box trên CPU |
| [ ] | 1.1b Tải BDD100K **10K Images** + **Instance Segmentation labels** từ bdd-data.berkeley.edu, giải nén vào `data/raw/bdd100k/` | 👤 | có thư mục `images/10k/{train,val}` và file nhãn ins_seg |
| [x] | 1.2 `bdd100k_to_coco`: đổi nhãn BDD100K sang COCO (8 lớp, mask RLE) | 🤖 | `data/processed/bdd_ins_seg_{val,train}_coco.json` + GT từng tập `gt_coco_{experiment,gold,train}.json` |
| [x] | 1.3 `make_splits` seed 42: 50 ảnh thí nghiệm + 200 ảnh test vàng (lấy từ val), 1.000–2.000 ảnh train | 🤖 | `data/splits/experiment.txt`, `gold.txt`, `train.txt` |
| [x] | 1.4 `validate_images`: lọc ảnh hỏng, mờ, sai kích thước | 🤖 | xong, đã có test |
| [ ] | Chạy `.venv/Scripts/python scripts/p1_prepare_data.py` (trong `pipeline/`) khi có dữ liệu | 👤 hoặc 🤖 | in ra số ảnh hợp lệ / bị loại, số object theo lớp |

**Xong khi:** có 3 file split và file GT COCO, mở thử thấy đúng số ảnh.

---

## Phần 2: AI tạo nhãn gợi ý (ngày 2)

| | Việc | Ai | Kết quả |
|---|---|---|---|
| [ ] | 2.1 `detect`: YOLO-World `yolov8s-worldv2.pt`, conf 0.10, map `pedestrian` → "person" | 🤖 | danh sách `Box` |
| [ ] | 2.2 `qc_boxes` (QC 1): NMS 0.6, bỏ box < 0.02% diện tích ảnh, gắn `suspect` nếu điểm < 0.30 | 🤖 | box đã lọc |
| [ ] | 2.3 `segment`: SAM2 `sam2.1_t.pt`, dùng box làm prompt | 🤖 | danh sách `MaskResult` (mask RLE) |
| [ ] | 2.4 Chạy thử 20 ảnh: `python scripts/p2_run_pipeline.py` | 👤 | file kết quả + **thời gian chạy / ảnh trên CPU** |

**Xong khi:** 20 ảnh có mask, xem bằng mắt thấy hợp lý, biết mỗi ảnh mất bao nhiêu giây.

---

## Phần 3: Đưa lên CVAT (ngày 3)

| | Việc | Ai | Kết quả |
|---|---|---|---|
| [ ] | 3.1 `to_coco`: xuất kết quả AI ra COCO 1.0 (mask RLE) | 🤖 | `pilot_coco.json` |
| [ ] | 3.2 Import thử 1 file vào CVAT bằng giao diện web (format COCO 1.0) | 👤 | mask hiện đúng chỗ trên CVAT |
| [ ] | 3.3 Tạo 2 task với nhãn `cvat/labels.json`: `<batch>_pilot` (có nhãn gợi ý) và `<batch>_baseline` (trống) trên **cùng bộ ảnh** | 👤 | 2 task, ghi lại job id |
| [ ] | 3.4 `render_overlay`: ảnh chồng mask để xem nhanh / đưa lên web | 🤖 | ảnh PNG overlay |
| [ ] | ⚠️ Kiểm tra CVAT có bật **ghi log sự kiện** không (cần cho Phần 4) | 👤 | có / không → báo Claude |

**Xong khi:** mở task Pilot trên CVAT thấy mask gợi ý; task Baseline trống.

---

## Phần 4: Đo lường ★ (ngày 4) ← xong phần này là đủ 3 chỉ số đề yêu cầu

| | Việc | Ai | Kết quả |
|---|---|---|---|
| [ ] | 4.1 `compute_miou`: IoU theo lớp trên từng ảnh, rồi lấy trung bình, có bảng theo lớp | 🤖 | `EvalResult` |
| [ ] | 4.2 `parse_cvat_logs`: thời gian + số click theo job/ảnh. **Dự phòng** nếu CVAT không có log click: đếm số đỉnh polygon / số lần sửa | 🤖 | danh sách `AnnotStats` |
| [ ] | 4.3 Tự làm thử 5 ảnh Baseline + 5 ảnh Pilot trên CVAT, export nhãn + log | 👤 | file export từ CVAT |
| [ ] | Chạy `python scripts/p4_measure.py` → bảng so sánh | 👤 | mIoU, clicks/object, giây/object của 2 nhánh |
| [ ] | 4.4 Oracle box: chạy SAM2 với box GT trên phần hiệu chỉnh của test vàng, so với mIoU pipeline | 🤖 | biết lỗi nằm ở box hay ở mask → lý do chọn fine-tune YOLO-World |

**Xong khi:** có bảng nhỏ Baseline vs Pilot (dù mới 5+5 ảnh) với đủ 3 chỉ số.

---

## Phần 5: QC 2 + cải tiến model (ngày 5)

| | Việc | Ai | Kết quả |
|---|---|---|---|
| [ ] | 5.1 `qc_masks` (Cổng C, learned QC): hồi quy logistic trên 4 đặc trưng `box_mask_iou`, `sam_score`, kích thước, cờ `suspect` → P(mask sai) → Đỏ / Vàng / Xanh | 🤖 | `ImageQC` cho từng ảnh |
| [ ] | 5.2 Train model chấm nhãn 1 lần trên **phần hiệu chỉnh** của test vàng (nhãn "sai" = IoU < 0.5 so với GT), báo bằng cross-validation, chốt ngưỡng: **ảnh Đỏ phải có mIoU thấp thật** | 🤖 + 👤 xem kết quả | model QC + ngưỡng + biểu đồ mIoU theo màu |
| [ ] | 5.2b Đường công sức – sai sót: % object người phải xem vs % lỗi lọt, so QC rule-based với learned QC | 🤖 | 1 biểu đồ cho báo cáo |
| [ ] | 5.3 Fine-tune **chỉ YOLO-World** trên Kaggle GPU (tập train + nhãn đã sửa), v0 zero-shot → v1 *(có thể dời)* | 👤 chạy notebook, 🤖 viết | file model v1 |
| [ ] | 5.4 `evaluate_gold`: v0 vs v1 trên **phần báo cáo** của test vàng; v1 chỉ dùng khi tốt hơn *(có thể dời)* | 🤖 | bảng v0 vs v1 |

**Xong khi:** 5.1 và 5.2 xong là đạt; 5.3 và 5.4 làm thêm nếu còn thời gian.

---

## Ngày 6–8: ghép nối và thí nghiệm thật
- [ ] Báo backend các hàm đã chạy (ghi vào `pipeline/CHANGELOG.md`).
- [ ] **Đặt lịch annotator cho ngày 7** (👤, làm sớm).
- [ ] Thí nghiệm thật: cùng bộ ảnh, **hoán đổi thứ tự** người làm (người A làm Baseline trước, người B làm Pilot trước).
- [ ] Báo cáo cuối: Baseline vs Pilot + QC Đỏ/Vàng/Xanh + v0 vs v1.

## Hướng mở rộng (không làm trong 8 ngày)
Grounding DINO song song YOLO-World (bất đồng → gắn cờ, thêm đặc trưng `disagree`) · fine-tune SAM2 (rider, bicycle) · lưu trữ R2 · tự chỉnh ngưỡng QC sau mỗi batch.

## Việc 👤 anh nên làm ngay hôm nay
1. Tải BDD100K 10K (Images + Instance Segmentation).
2. Kiểm tra CVAT có ghi log sự kiện không.
3. ~~Đồng ý cho Claude cài venv~~ (đã xong).
