# Checklist phần Pipeline M26: làm gì, theo thứ tự nào

Cách dùng: làm từ trên xuống, xong việc nào thì đánh `[x]`.
Cột **Ai**: 👤 = anh tự làm (tải dữ liệu, thao tác CVAT, Kaggle) · 🤖 = nhờ Claude viết code.
Mỗi phần có **Xong khi**, tức là điều kiện để chuyển sang phần sau.
Bảng chia việc chính thức (mã C-01…C-15, ngày, điểm bàn giao với Backend/Frontend) nằm ở **`docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md` mục 11.1**; file này là bản chi tiết để đánh dấu.
**06/12 đêm:** code Phần 2–5 xong (44 test). Chưa chạy trên ảnh thật (chờ 10K Images). GT dùng semantic seg_maps (không có ins_seg) – xem pipeline/CHANGELOG 0.5.0.
Việc mới từ SRS v2.0–2.3: **`make_splits` tách test vàng thành `gold_calib.txt` (100) + `gold_report.txt` (100)** và commit `data/splits/` · ✅ **C-04** `types.py` 1.1.0 + `load_config` + `test_leak` + 4 split (code) · luật rider trong `qc_boxes` · `test_leak` ở Cổng A · chọn mẫu duyệt trong `qc_masks`.

---

## Phần 1: Dữ liệu (ngày 1)

| | Việc | Ai | Kết quả |
|---|---|---|---|
| [x] | 1.1 Tạo `pipeline/.venv`, cài `pip install -e ".[ai,dev]"` (PyTorch CPU) + tải model v0 (`scripts/p1_download_models.py`) | 🤖 | xong: YOLO-World 0,3 giây/ảnh, SAM2 1,8 giây/box trên CPU |
| [x] | 1.1b Tải BDD100K **10K Images** + **Instance Segmentation labels** từ bdd-data.berkeley.edu, giải nén vào `data/raw/bdd100k/` | 👤 | có thư mục `images/10k/{train,val}` và file nhãn ins_seg |
| [x] | 1.2 `bdd100k_to_coco`: đổi nhãn BDD100K sang COCO (8 lớp, mask RLE) | 🤖 | `data/processed/bdd_ins_seg_{val,train}_coco.json` + GT từng tập `gt_coco_{experiment,gold,train}.json` |
| [x] | 1.3 `make_splits` seed 42: 50 ảnh thí nghiệm + 200 ảnh test vàng (100 `gold_calib` + 100 `gold_report`, lấy từ val), 1.000–2.000 ảnh train | 🤖 | `data/splits/experiment.txt`, `gold_calib.txt`, `gold_report.txt`, `train.txt` |
| [x] | 1.4 `validate_images`: lọc ảnh hỏng, mờ, sai kích thước | 🤖 | xong, đã có test |
| [x] | Chạy `.venv/Scripts/python scripts/p1_prepare_data.py` (trong `pipeline/`) khi có dữ liệu | 👤 hoặc 🤖 | in ra số ảnh hợp lệ / bị loại, số object theo lớp |

**Xong khi:** có 3 file split và file GT COCO, mở thử thấy đúng số ảnh.

---

## Phần 2: AI tạo nhãn gợi ý (ngày 2)

| | Việc | Ai | Kết quả |
|---|---|---|---|
| [x] | 2.1 `detect`: YOLO-World `yolov8s-worldv2.pt`, conf 0.10, map `pedestrian` → "person" | 🤖 | danh sách `Box` |
| [x] | 2.2 `qc_boxes` (Cổng B): NMS 0.6, bỏ box < 0.02% diện tích ảnh, gắn `suspect` nếu điểm < 0.30 | 🤖 | box đã lọc |
| [x] | 2.3 `segment`: SAM2 `sam2.1_t.pt`, dùng box làm prompt | 🤖 | danh sách `MaskResult` (mask RLE) |
| [x] | 2.4 Chạy thử 20 ảnh: `python scripts/p2_run_pipeline.py` | 👤 | file kết quả + **thời gian chạy / ảnh trên CPU** |

**Code xong 06/12 (C-05), test với model thật trên ảnh giả.** **Xong khi:** 20 ảnh có mask, xem bằng mắt thấy hợp lý, biết mỗi ảnh mất bao nhiêu giây.

---

## Phần 3: Đưa lên CVAT (ngày 3)

| | Việc | Ai | Kết quả |
|---|---|---|---|
| [x] | 3.1 `to_coco`: xuất kết quả AI ra COCO 1.0 (mask RLE) | 🤖 | `pilot_coco.json` |
| [ ] | 3.2 Import thử 1 file vào CVAT bằng giao diện web (format COCO 1.0) | 👤 | mask hiện đúng chỗ trên CVAT |
| [ ] | 3.3 Tạo 2 task với nhãn `cvat/labels.json`: `<batch>_pilot` (có nhãn gợi ý) và `<batch>_baseline` (trống) trên **cùng bộ ảnh** | 👤 | 2 task, ghi lại job id |
| [x] | 3.4 `render_overlay`: ảnh chồng mask để xem nhanh / đưa lên web | 🤖 | ảnh PNG overlay |
| [ ] | ⚠️ Kiểm tra CVAT có bật **ghi log sự kiện** không (cần cho Phần 4) | 👤 | có / không → báo Claude |

**Xong khi:** mở task Pilot trên CVAT thấy mask gợi ý; task Baseline trống.

---

## Phần 4: Đo lường ★ (ngày 4) ← xong phần này là đủ 3 chỉ số đề yêu cầu

| | Việc | Ai | Kết quả |
|---|---|---|---|
| [x] | 4.1 `compute_miou`: IoU theo lớp trên từng ảnh, rồi lấy trung bình, có bảng theo lớp | 🤖 | `EvalResult` |
| [x] | 4.2 `parse_cvat_logs`: thời gian + số click theo job/ảnh. **Dự phòng** nếu CVAT không có log click: đếm số đỉnh polygon / số lần sửa | 🤖 | danh sách `AnnotStats` |
| [ ] | 4.3 Tự làm thử 5 ảnh Baseline + 5 ảnh Pilot trên CVAT, export nhãn + log | 👤 | file export từ CVAT |
| [ ] | Chạy `python scripts/p4_measure.py` → bảng so sánh | 👤 | mIoU, clicks/object, giây/object của 2 nhánh |
| [x] | 4.4 Oracle box: chạy SAM2 với box GT trên phần hiệu chỉnh của test vàng, so với mIoU pipeline | 🤖 | biết lỗi nằm ở box hay ở mask → lý do chọn fine-tune YOLO-World |

**Xong khi:** có bảng nhỏ Baseline vs Pilot (dù mới 5+5 ảnh) với đủ 3 chỉ số.

---

## Phần 5: Cổng C + cải tiến model (ngày 5)

| | Việc | Ai | Kết quả |
|---|---|---|---|
| [x] | 5.1 `qc_masks` (Cổng C, learned QC): hồi quy logistic trên 4 đặc trưng `box_mask_iou`, `sam_score`, kích thước, cờ `suspect` → P(mask sai) → Đỏ / Vàng / Xanh | 🤖 | `ImageQC` cho từng ảnh |
| [x] | 5.2 Train model chấm nhãn 1 lần trên **phần hiệu chỉnh** của test vàng (nhãn "sai" = IoU < 0.5 so với GT), báo bằng cross-validation, chốt ngưỡng: **ảnh Đỏ phải có mIoU thấp thật** | 🤖 + 👤 xem kết quả | model QC + ngưỡng + biểu đồ mIoU theo màu |
| [x] | 5.2b Đường công sức – sai sót: % object người phải xem vs % lỗi lọt, so QC rule-based với learned QC | 🤖 | 1 biểu đồ cho báo cáo |
| [x] | 5.3 Fine-tune **chỉ YOLO-World** trên Kaggle GPU (tập train + nhãn đã sửa), v0 zero-shot → v1 *(có thể dời)* | 👤 chạy notebook, 🤖 viết | file model v1 |
| [x] | 5.4 `evaluate_gold`: v0 vs v1 trên **phần báo cáo** của test vàng; v1 chỉ dùng khi tốt hơn *(có thể dời)* | 🤖 | bảng v0 vs v1 |

**Xong khi:** 5.1 và 5.2 xong là đạt; 5.3 và 5.4 làm thêm nếu còn thời gian.

---

## Phần 6 (sơ đồ chốt 07/12 "fine-tune ở 3 điểm"): chạy vòng trên Kaggle/Colab GPU
Từ 07/12 các mục 5.2/5.3 ở trên (QC trên gold_calib, IoU < 0.5, chỉ fine-tune YOLO-World) là **luồng cũ**; luồng chính như sau.
| ✓ | Việc | Ai | Kết quả |
|---|---|---|---|
| [x] | 6.1 Kho GT 3 phần: seed `train.txt` (1.500) · pool `pool.txt` (1.476) · test vàng gold_calib + gold_report (200, chỉ đánh giá) | 🤖 | `p6_rounds.py prepare` |
| [x] | 6.2 GĐ0: fine-tune v1 = YOLO-World + **decoder SAM2** trên seed (box nhiễu ±5–10%); đo v0 và v1 trên test vàng | 🤖 | `finetune`, `sam_finetune.py` |
| [x] | 6.3 GĐ0: khởi động QC từ seed (IoU < 0,7 = sai), ngưỡng Đỏ/Xanh phân vị 30/70, giữ cố định | 🤖 | qc-1 + ngưỡng trong `summary.json` |
| [x] | 6.4 Vòng = GĐ1→GĐ4: batch từ pool (vòng ≥ 2 ưu tiên ảnh khó) → AI → Cổng C → GĐ3 (mô phỏng bằng GT) → học lại YOLO-World + SAM2 + QC chỉ trên nhãn người xác nhận → thẻ điểm test vàng → báo cáo; sao lưu mỗi giai đoạn, `--resume` | 🤖 | `p6_rounds.py run` |
| [ ] | 6.5 Chạy 4 vòng trên GPU (Colab Pro bấm Run all 1 lần; Kaggle tiếp quản khi Colab dừng) | 👤 bấm, 🤖 theo dõi | `experiments/results/rounds/` |
| [ ] | 6.6 Cập nhật ngưỡng `learned_*` trong `configs/default.yaml` từ seed + bật model tốt nhất (v_K) cho Backend | 🤖 | config + CHANGELOG |
| [ ] | 6.7 CVAT + Nuclio deploy SAM2 v1 (log sự kiện bật) | 👤 admin | SAM2 v1 trong CVAT |
| [ ] | 6.8 QC bằng người thật trên batch sau các vòng + Baseline (lấy thời gian/click) | 👤 | báo cáo |

## Ngày 6–8: ghép nối và thí nghiệm thật
- [x] Báo backend các hàm đã chạy (ghi vào `pipeline/CHANGELOG.md`).
- [ ] **Đặt lịch annotator cho ngày 7** (👤, làm sớm).
- [ ] Thí nghiệm thật: cùng bộ ảnh, **hoán đổi thứ tự** người làm (người A làm Baseline trước, người B làm Pilot trước).
- [ ] Báo cáo cuối: Baseline vs Pilot + QC Đỏ/Vàng/Xanh + v0 vs v1.

## Hướng mở rộng (không làm trong 8 ngày)
Grounding DINO · fine-tune **encoder** SAM2 · lưu trữ R2 · tự chỉnh ngưỡng QC sau mỗi batch (theo sơ đồ 07/12; decoder SAM2 thì đã fine-tune).

## Việc 👤 anh nên làm ngay hôm nay
1. Tải BDD100K 10K (Images + Instance Segmentation).
2. Kiểm tra CVAT có ghi log sự kiện không.
3. ~~Đồng ý cho Claude cài venv~~ (đã xong).

## Ghi chú kết quả (06/12)
- 1.1b: không có ins_seg trên trang tải → GT lấy từ `bdd100k_seg_maps.zip` (semantic, mỗi vùng liền = 1 object), box train từ `bdd100k_labels.zip` (SRS 4.3).
- 2.4: chạy cả experiment 50, gold_calib 100, gold_report 100; ~2,1–2,5 s/ảnh CPU; mIoU v0: 0,555 / 0,535 / **0,522**.
- 5.2: qc-1 (710 object, sai 24,4%, AUC CV 0,79). Điểm ảnh = 1 − trung bình P(sai); ngưỡng learned 0,524 / 0,643.
  Kiểm chứng trên gold_report: mIoU Đỏ 0,463 < Vàng 0,542 < Xanh 0,573 (`experiments/results/qc_by_risk_gold_report.json`).
- 4.4 oracle: 0,822 vs pipeline 0,535 (gold_calib). 5.2b: `effort_curve.json` (learned tốt hơn rule ở mọi mức xem).
- 5.3/5.4: fine-tune chạy được trên CPU (`scripts/p5_finetune_cpu.py`); bản thử 300 ảnh/3 epoch: 0,550 > v0 0,522.
- Vòng V1 học lại QC: lệnh `retrain-qc` sẵn sàng, chờ export Pilot từ CVAT (`feedback`).
