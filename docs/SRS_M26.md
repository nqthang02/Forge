# SRS – M26 SAM2 Assisted Segmentation

| | |
|---|---|
| Phiên bản | **2.4** · 2026-12-06 |
| Người giữ tài liệu | Pipeline (leader nhóm, admin CVAT) |
| Dùng cho | Pipeline · Backend · Frontend |
| Căn cứ | Đề bài [`de-bai-M26.md`](de-bai-M26.md) · sơ đồ đã chốt [`diagrams/M26_quy_trinh_chot.pdf`](diagrams/M26_quy_trinh_chot.pdf) |
| Thay thế | Mọi đặc tả cũ trong [`luu-tru/`](luu-tru/) |

---

## 0. Cách dùng tài liệu này

**Thứ bậc tài liệu** (mâu thuẫn thì bên trên thắng):
1. `docs/SRS_M26.md` (file này): yêu cầu, hợp đồng giữa các phần, chia việc.
2. `pipeline/m26pipeline/types.py` + `pipeline/configs/default.yaml`: hợp đồng dữ liệu và ngưỡng, đúng như mục 5.
3. README của từng thư mục: cách chạy, chi tiết nội bộ.

**Mỗi người đọc gì:**

| Vai | Đọc bắt buộc | Đọc thêm khi cần |
|---|---|---|
| Pipeline | Toàn bộ | – |
| Backend | 1, 2, 3, 4, **6**, 8, 9, **11**, 12 | 5.1–5.3 (hàm Pipeline được gọi) |
| Frontend | 1, 2, 3, 4, **7**, 9, **11**, 12 | 6.3 (API + JSON mẫu) |

**Đổi SRS:** người cần đổi nhắn Pipeline → Pipeline sửa file này, tăng phiên bản, ghi mục 14 → báo cả nhóm. **Không ai làm khác SRS mà chưa sửa SRS.**

**Mã yêu cầu:** `FR-C..` Pipeline · `FR-B..` Backend · `FR-F..` Frontend · `FR-V..` CVAT · `NFR-..` phi chức năng. Mức: **P0** bắt buộc · **P1** nên có · **P2** làm nếu kịp.
**Mã công việc:** `C-..` Pipeline (giữ chữ C từ tên cũ "Core") · `B-..` Backend · `F-..` Frontend · `A-..` việc tay của admin (mục 11).

---

## 1. Mục tiêu, chỉ số, phạm vi

### 1.1 Bài toán
AI tạo mask gợi ý cho 8 lớp đối tượng giao thông trong ảnh BDD100K. AI tự đánh giá rủi ro từng ảnh (Đỏ/Vàng/Xanh) để người chỉ dồn công sức vào chỗ khó. Annotator sửa trên CVAT. Hệ thống phải **chứng minh bằng số** rằng cách này nhanh hơn gán tay mà chất lượng không kém, và có **ít nhất một vòng cải tiến model có số liệu**.

### 1.2 Ba điểm phải làm tốt nhất (đề chấm ở đây)
1. **Thí nghiệm Baseline vs Pilot sạch**: cùng bộ ảnh, chia chéo người làm, đo bằng log CVAT → mIoU, clicks/object, giây/object, time saved.
2. **QC Đỏ/Vàng/Xanh có kiểm chứng bằng GT**: ảnh Đỏ phải có mIoU thấp thật.
3. **Vòng cải tiến có số liệu**: v0 → v1 trên phần báo cáo của test vàng; learned QC so với QC rule-based.

### 1.3 Thành phần sản phẩm

| Phần | Vai trò | Chủ | Thư mục |
|---|---|---|---|
| **Pipeline** (`m26pipeline`) | AI: kiểm tra ảnh, phát hiện, tạo mask, QC, xuất COCO, đo lường, học. Hàm Python thuần | Pipeline | `pipeline/` |
| Backend | API FastAPI, PostgreSQL, chạy Pipeline ở nền, tự động hóa CVAT | Backend | `backend/` |
| Frontend | Web React: Batch, Phân loại, So sánh | Frontend | `frontend/` |
| CVAT | Nơi annotator sửa nhãn, người duyệt chấp nhận job | Pipeline (admin) | `cvat/` (cấu hình) |
| Thí nghiệm | Dữ liệu chia tập, số liệu, biểu đồ báo cáo | Pipeline | `experiments/` |

### 1.4 Ngoài phạm vi (không làm trong 8 ngày)
Grounding DINO · fine-tune SAM2 · lưu trữ R2/S3 · hàng đợi Celery/Redis · Alembic · đăng nhập/phân quyền trên web · **công cụ vẽ/sửa mask trên web** (sửa ở CVAT) · hàng đợi theo object có khóa · tự chỉnh ngưỡng QC tự động · webhook CVAT · xuất YOLO-Seg.

---

## 2. Thuật ngữ

| Từ | Nghĩa |
|---|---|
| Batch | Một lô ảnh (thí nghiệm: 50 ảnh) đi qua toàn bộ quy trình |
| Object | Một vật thể có mask trong ảnh |
| Pilot | Nhánh có AI: annotator sửa mask gợi ý (được dùng SAM2 trong CVAT) |
| Baseline | Nhánh không AI: annotator vẽ polygon tay. Cùng bộ ảnh với Pilot. **Không dùng công cụ AI** |
| Cổng A | Kiểm tra ảnh đầu vào |
| Cổng B | Kiểm tra box: NMS, bỏ box nhỏ, luật rider, gắn cờ `suspect` |
| Cổng C | Learned QC: P(mask sai) mỗi object → rủi ro ảnh Đỏ/Vàng/Xanh |
| Cổng D | Người duyệt trên CVAT (stage *validation* của job) |
| Đỏ / Vàng / Xanh | Đỏ: sửa kỹ 100%. Vàng: xem nhanh, duyệt mẫu 20%. Xanh: tự nhận, duyệt mẫu 5% |
| Mẫu duyệt | Ảnh được chọn để người duyệt kiểm tra ở Cổng D (cờ `in_review_sample`) |
| Tập thí nghiệm | 50 ảnh val dùng cho Baseline vs Pilot |
| Test vàng | 200 ảnh val cố định, có GT, chia **phần hiệu chỉnh** (100, train model chấm nhãn) và **phần báo cáo** (100, chỉ để đánh giá, **cấm dùng để train**) |
| Tập train | 1.500 ảnh train BDD100K, dùng fine-tune |
| v0 / v1 | v0 = YOLO-World gốc zero-shot. v1 = YOLO-World fine-tune. v1 chỉ được dùng khi tốt hơn v0 trên phần báo cáo |
| Model chấm nhãn | Hồi quy logistic của Cổng C (`qc-1`, `qc-2`…) |
| Oracle box | Chạy SAM2 với box lấy từ GT, để biết mức trần của SAM2 |

---

## 3. Nhóm, vai trò và ranh giới

### 3.1 Vai trò

| Vai | Người | Làm gì |
|---|---|---|
| **Pipeline** | Leader (1 người) | Toàn bộ `pipeline/`, `cvat/`, `experiments/`, `docs/`; admin CVAT; điều phối thí nghiệm; giữ SRS |
| **Backend** | 1 người | Toàn bộ `backend/`, `docker-compose.yml` |
| **Frontend** | 1–2 người | Toàn bộ `frontend/`. Nếu 2 người: FE-A làm trang Batch + Phân loại, FE-B làm trang So sánh + khung chung (layout, client API, mock) |
| Annotator | 2 người (ngày 7) | Làm thí nghiệm trên CVAT theo `cvat/huong-dan-annotator.md` |
| Người duyệt | Pipeline hoặc 1 người khác | Duyệt job ở Cổng D |

### 3.2 Ai sở hữu file nào (chỉ chủ được sửa)

| Đường dẫn | Chủ | Người khác |
|---|---|---|
| `pipeline/**` | Pipeline | Backend **chỉ import** `from m26pipeline import ...` |
| `pipeline/m26pipeline/types.py`, `pipeline/m26pipeline/__init__.py` | Pipeline | Đọc. Muốn đổi → nhắn Pipeline |
| `pipeline/configs/default.yaml` | Pipeline | Đọc. **Nguồn duy nhất của mọi ngưỡng** |
| `backend/**`, `docker-compose.yml` | Backend | Đọc |
| `backend/api-examples/*.json` | Backend | Frontend **copy** sang `frontend/src/mocks/` |
| `frontend/**` | Frontend | Đọc |
| `cvat/**` | Pipeline | Đọc |
| `experiments/**` | Pipeline | Backend đọc `experiments/results/*.json` để trả qua API |
| `docs/**`, `README.md`, `CLAUDE.md`, `.env.example`, `.gitignore` | Pipeline | Đề xuất qua tin nhắn |
| `data/`, `models/`, `.env` | Không commit | Mỗi người có bản riêng trên máy |

### 3.3 Ba hợp đồng giữa các phần (mỗi hợp đồng có đúng một chủ)

| Hợp đồng | Giữa | Chủ | Nằm ở | Đổi thì |
|---|---|---|---|---|
| **H1 – Pipeline API** | Pipeline → Backend | Pipeline | `types.py`, `__init__.py`, mục 5.2 | Tăng `CONTRACT_VERSION`, ghi `pipeline/CHANGELOG.md`, nhắn Backend |
| **H2 – REST API** | Backend → Frontend | Backend | mục 6.3 + `backend/api-examples/` + `/docs` | Sửa SRS 6.3 trước, cập nhật file mẫu, nhắn Frontend |
| **H3 – CVAT** | Pipeline ↔ Backend ↔ CVAT | Pipeline | mục 8 + `cvat/` | Sửa SRS 8, nhắn Backend |

Hệ quả: **Frontend không bao giờ phải đợi Backend** (dùng file mẫu); **Backend không bao giờ phải đợi Pipeline** (hàm chưa xong báo `NotImplementedError` → Backend trả dữ liệu mẫu, mục 6.6).

---

## 4. Quy trình nghiệp vụ

### 4.1 Luồng chính (theo sơ đồ chốt)
```
GĐ0 (1 lần)  Chốt lớp + chia dữ liệu · Model v0 = YOLO-World zero-shot · Cài SAM2 + log trên CVAT
             Test vàng: phần hiệu chỉnh → train Model chấm nhãn (qc-1)
GĐ1  Web: Tạo batch ─► Cổng A ─► ảnh hợp lệ ──┬─► Pilot (GĐ2)
                                             └─► Baseline (cùng bộ ảnh, GĐ3)
GĐ2  [Chạy AI] YOLO-World ─► Cổng B ─► SAM2 ─► Cổng C (P(sai)) ─► Đỏ / Vàng / Xanh + chọn mẫu duyệt
GĐ3  [Đẩy lên CVAT] 3 task Pilot theo màu + 1 task Baseline
     Annotator sửa (Đỏ → Vàng → Xanh) / vẽ tay ─► Cổng D người duyệt chấp nhận job
GĐ4  [Lấy kết quả] export nhãn + log ─► [Đo] so GT → mIoU; log → clicks, thời gian ─► trang So sánh
     Kho phản hồi (AI vs nhãn đã sửa) ─► Học lại QC (1 vòng)                         [vòng 1]
     Tập train + nhãn đã sửa ─► Fine-tune YOLO-World (Kaggle) ─► v1 nếu tốt hơn       [vòng 2]
     Báo cáo lỗi theo lớp/điều kiện ─► chọn batch tiếp (ảnh khó, lớp hiếm)            [vòng 3]
```

### 4.2 Trạng thái batch
```
created ─► validated ─► ai_running ─► ai_done ─► in_cvat ─► results_pulled ─► measured
                             └──► failed (ghi lỗi; cho Chạy AI lại)
```
| Trạng thái | Nghĩa | Nút được bật trên web |
|---|---|---|
| `validated` | Đã qua Cổng A | Chạy AI |
| `ai_running` | Đang chạy nền | – (hiện tiến độ) |
| `ai_done` | Có kết quả AI | Đẩy lên CVAT · Nhập task tay |
| `in_cvat` | Đã có 4 task trên CVAT | Lấy kết quả · Upload tay |
| `results_pulled` | Đã có file export + log | Đo |
| `measured` | Đã có chỉ số | (xem trang So sánh) |
| `failed` | Lỗi khi chạy AI | Chạy AI lại |

### 4.3 Dữ liệu chia tập (Pipeline làm 1 lần, seed 42)

| Tập | Số ảnh | Lấy từ | Dùng cho | Cấm |
|---|---|---|---|---|
| Thí nghiệm | 50 | val | Baseline vs Pilot | – |
| Test vàng · hiệu chỉnh | 100 | val | Train/chốt ngưỡng model chấm nhãn, oracle box | – |
| Test vàng · báo cáo | 100 | val | Đánh giá v0 vs v1, đường công sức | **Train bất cứ thứ gì** |
| Train | 1.500 | train | Fine-tune YOLO-World | – |

Ba tập val không giao nhau. Cổng A từ chối ảnh thuộc test vàng nếu batch không phải batch đánh giá (lý do `test_leak`).

---

## 5. Pipeline (trung tâm)

### 5.1 Các bước pipeline

| Bước | Hàm | Vào | Ra | Tham số (`configs/default.yaml`) | Mức |
|---|---|---|---|---|---|
| Cổng A | `validate_images` | danh sách đường dẫn ảnh | `ValidationResult` | `validate.*` | P0 ✅ |
| Phát hiện | `detect` | 1 ảnh, model version, lớp | `list[Box]` | `detect.conf_threshold=0.10` | P0 |
| Cổng B | `qc_boxes` | box, kích thước ảnh | box đã lọc + cờ | `qc_boxes.nms_iou=0.6`, `min_area_ratio=0.0002`, `suspect_below=0.30`, `rider_iou=0.3` | P0 |
| Tạo mask | `segment` | ảnh, box (+ điểm) | `list[MaskResult]` | `segment.model=sam2.1_t.pt` | P0 |
| Cổng C | `qc_masks` | mask, box, ngưỡng | `ImageQC` | `qc_masks.red_below=0.50`, `green_from=0.85`, `sample_yellow=0.20`, `sample_green=0.05` | P0 |
| Xuất COCO | `to_coco` | danh sách `ImageQC` | dict COCO 1.0, mask RLE | – | P0 |
| Overlay | `render_overlay` | ảnh, mask | PNG | – | P0 |
| mIoU | `compute_miou` | COCO dự đoán, COCO GT | `EvalResult` | – | P0 |
| Log CVAT | `parse_cvat_logs` | danh sách sự kiện CVAT | `list[AnnotStats]` | `metrics.idle_gap_s=60` | P0 |
| Fine-tune | `finetune` | COCO train, version gốc | đường dẫn model mới | – | P1 |
| Đánh giá vàng | `evaluate_gold` | model version | `EvalResult` | – | P1 |

### 5.2 Yêu cầu chức năng Pipeline

| Mã | Yêu cầu | Tiêu chí xong | Mức |
|---|---|---|---|
| FR-C01 | Cổng A: phát hiện ảnh không tồn tại, hỏng, sai định dạng, nhỏ hơn 640×360, mờ, thuộc test vàng (`test_leak`) | Test với ảnh giả cho mỗi lý do | P0 (✅ trừ `test_leak`) |
| FR-C02 | Chuyển nhãn BDD100K → COCO (8 lớp, RLE nén) và chia 4 tập (mục 4.3) | File GT COCO từng tập + danh sách split | P0 ✅ |
| FR-C03 | `detect`: YOLO-World đã gắn 8 lớp (`pedestrian` → prompt "person"), conf 0.10 | 20 ảnh thật có box hợp lý | P0 |
| FR-C04 | `qc_boxes`: NMS 0.6; bỏ box < 0.02% diện tích ảnh; **luật rider**: pedestrian có IoU > 0.3 với bicycle/motorcycle thì đổi lớp thành rider; gắn `suspect` khi điểm < 0.30 | Test đơn vị cho từng luật | P0 (rider: P1) |
| FR-C05 | `segment`: SAM2 với box làm prompt; trả `sam_score`, `box_mask_iou` | 20 ảnh thật, đo giây/box | P0 |
| FR-C06 | `qc_masks`: P(sai) mỗi object bằng model chấm nhãn đang hoạt động; điểm ảnh = 1 − max P(sai); xếp màu theo ngưỡng; chọn mẫu duyệt bằng băm `image_id` (xác định, không ngẫu nhiên lại) | Đủ trường `ImageQC`; chạy lại ra cùng kết quả | P0 |
| FR-C07 | Khi chưa có model chấm nhãn: dùng điểm rule-based (`box_mask_iou`, `sam_score`) làm dự phòng | Có cờ `qc_mode` trong kết quả | P0 |
| FR-C08 | `to_coco`: COCO 1.0 import được vào CVAT 2.76 (đã thử bằng tay) | Mask hiện đúng chỗ trên CVAT | P0 |
| FR-C09 | `render_overlay`: ảnh gốc + mask màu theo lớp (màu trong `cvat/labels.json`), viền box | PNG ≤ 300 KB, rộng 640 px | P0 |
| FR-C10 | `compute_miou`: định nghĩa ở mục 9.1, kèm theo lớp | Test với mask giả biết trước kết quả | P0 |
| FR-C11 | `parse_cvat_logs`: thời gian, click, số object theo job/ảnh; dự phòng khi không có click: đếm số đỉnh polygon + số lần sửa | Test với file log mẫu | P0 |
| FR-C12 | Train model chấm nhãn 1 lần trên phần hiệu chỉnh: 4 đặc trưng (`box_mask_iou`, `sam_score`, `log` diện tích, `suspect`) + 2 đặc trưng P1 (`night`, `small`); nhãn "sai" = IoU < 0.5 với GT; 5-fold cross-validation; chốt ngưỡng | `models/qc/qc-1.joblib` + `experiments/results/qc_calibration.json` | P0 |
| FR-C13 | Kiểm chứng QC: mIoU mask AI theo màu trên tập thí nghiệm | `experiments/results/qc_by_risk.json`; Đỏ < Xanh rõ rệt | P0 |
| FR-C14 | Script đo chỉ số Baseline vs Pilot từ file export + log (dùng chung hàm với Backend) | `experiments/results/compare_<batch>.json` | P0 |
| FR-C15 | Oracle box | `experiments/results/oracle_box.json` | P1 |
| FR-C16 | Đường công sức – sai sót: rule vs learned QC, trên phần báo cáo | `experiments/results/effort_curve.json` | P1 |
| FR-C17 | Kho phản hồi: so mask AI với nhãn cuối → `kept/edited/deleted/added` mỗi object | `experiments/results/feedback_<batch>.jsonl` | P1 |
| FR-C18 | Fine-tune YOLO-World trên Kaggle (tập train + nhãn đã sửa), notebook chạy lại được | `models/finetuned/v1.pt` | P1 |
| FR-C19 | Đánh giá v0 vs v1 trên phần báo cáo; chỉ đặt v1 là `active` nếu mIoU tăng | `experiments/results/gold_v0_v1.json` | P1 |
| FR-C20 | Tìm lại vật bị bỏ sót: chạy detect lần 2 conf 0.08, tăng sáng ảnh đêm, box mới IoU < 0.5 với box cũ → `source=recovered` | Đếm số object tìm thêm trên 50 ảnh | P2 |

### 5.3 Hợp đồng dữ liệu H1 (`types.py`)

Bản hiện tại `CONTRACT_VERSION = 1.0.0`. **Pipeline sẽ nâng lên 1.1.0 trong việc C-04** với các trường dưới đây (Backend thiết kế DB theo bản 1.1.0 ngay từ đầu):

| Kiểu | Trường | Kiểu dữ liệu | Ghi chú |
|---|---|---|---|
| `Box` | `label`, `bbox`, `score`, `flag` | str, `[x,y,w,h]`, float, `ok\|suspect` | có sẵn |
| `Box` | **`source`** | `detected\|recovered` | mới |
| `MaskResult` | `label`, `bbox`, `mask` (RLE), `sam_score`, `box_mask_iou`, `prompt` | | có sẵn |
| `MaskResult` | **`p_wrong`** | float 0..1 | mới, từ Cổng C |
| `ImageQC` | `image_id`, `risk`, `score`, `objects`, `reasons` | | có sẵn; `score` = 1 − max `p_wrong` |
| `ImageQC` | **`in_review_sample`**, **`qc_mode`**, **`night`** | bool, `learned\|rule`, bool | mới |
| `ValidationResult`, `AnnotStats`, `EvalResult` | | | giữ nguyên |

Quy ước cố định: bbox `[x, y, w, h]` pixel gốc trên-trái · `image_size = (height, width)` · mask COCO RLE nén `{"size":[h,w],"counts":"..."}` · điểm 0..1 · thời gian giây · lớp chữ thường, đúng 8 tên `pedestrian, rider, car, truck, bus, train, motorcycle, bicycle` · rủi ro `red|yellow|green`.

### 5.4 File kết quả Pipeline (Backend đọc, Frontend vẽ)

Thư mục `experiments/results/`. Mỗi file có trường `"generated_at"` và `"model_version"`.

| File | Nội dung chính | Trang web |
|---|---|---|
| `qc_by_risk.json` | `{"red": {"miou":0.52,"images":12}, "yellow": {...}, "green": {...}}` | So sánh |
| `effort_curve.json` | `{"rule": [{"review_pct":10,"leak_pct":8.1}, ...], "learned": [...]}` | So sánh |
| `oracle_box.json` | `{"pipeline_miou":0.61,"oracle_miou":0.83,"per_class":{"car":{"pipeline":0.7,"oracle":0.9}}}` | So sánh |
| `gold_v0_v1.json` | `{"v0":{"miou":0.58,"per_class":{}},"v1":{...},"active":"v1"}` | So sánh |
| `qc_calibration.json` | ngưỡng chốt, AUC cross-validation, số object | (báo cáo) |

### 5.5 Script Pipeline (chạy từ `pipeline/`)

| Script | Việc |
|---|---|
| `p1_download_models.py`, `p1_prepare_data.py` | Tải model v0; BDD100K → COCO; chia tập |
| `p2_run_pipeline.py` | Chạy pipeline trên N ảnh (không cần Backend) |
| `p3_export_cvat.py` | Xuất COCO + overlay cho một batch (dùng khi làm tay) |
| `p4_measure.py` | mIoU, log CVAT, oracle box, `compare_<batch>.json` |
| `p5_qc_and_train.py` | Train model chấm nhãn, `qc_by_risk`, `effort_curve`, kho phản hồi |
| `notebooks/finetune_kaggle.ipynb` | Fine-tune + đánh giá v0 vs v1 |

---

## 6. Backend

### 6.1 Yêu cầu chức năng

| Mã | Yêu cầu | Tiêu chí xong | Mức |
|---|---|---|---|
| FR-B01 | Tạo batch từ thư mục ảnh trên server **hoặc** tên tập split (`experiment`, `gold_report`…); gọi `validate_images`; lưu ảnh hợp lệ và bị loại | `POST /batches` trả batch `validated` | P0 |
| FR-B02 | Chạy AI ở nền (`BackgroundTasks` hoặc thread), mỗi ảnh: `detect` → `qc_boxes` → `segment` → `qc_masks` → `render_overlay`; ghi tiến độ sau mỗi ảnh; lỗi một ảnh thì ghi lỗi và chạy tiếp; lỗi toàn cục → `failed` | 50 ảnh chạy xong, tắt server giữa chừng rồi chạy lại không hỏng DB | P0 |
| FR-B03 | Lưu `predictions`, `images.risk/qc_score/reasons/in_review_sample` vào PostgreSQL | Truy vấn lại khớp kết quả Pipeline | P0 |
| FR-B04 | Liệt kê ảnh theo rủi ro, phân trang, sắp theo `qc_score` tăng dần; trả PNG overlay | Mục 6.3 | P0 |
| FR-B05 | Đẩy lên CVAT qua `cvat-sdk==2.76.0`: tạo 4 task (mục 8.2), upload ảnh, import COCO vào 3 task Pilot, lưu id task/job/link | 4 task hiện trên CVAT, Pilot có mask | P0 |
| FR-B06 | Dự phòng làm tay cho FR-B05: nhận id task do admin nhập, tự đọc job id qua API (hoặc nhập tay luôn) | Trạng thái chuyển `in_cvat` | P0 |
| FR-B07 | Lấy kết quả qua API: export COCO 1.0 + log sự kiện từng task, lưu vào `data/cvat_exports/<batch>/` | Có đủ 8 file | P0 |
| FR-B08 | Dự phòng làm tay cho FR-B07: upload file từ web | Trạng thái chuyển `results_pulled` | P0 |
| FR-B09 | Đo: `compute_miou` (Pilot và Baseline so GT), `parse_cvat_logs`; lưu `eval_results`, `annot_stats`; trả bảng so sánh | `GET /metrics/compare` đủ trường | P0 |
| FR-B10 | Link mở đúng ảnh trong job CVAT: `{CVAT_URL}/tasks/{task}/jobs/{job}?frame={n}` | Bấm mở đúng ảnh | P0 |
| FR-B11 | Trả file kết quả Pipeline (`experiments/results/*.json`) qua API | `GET /experiments/{name}` | P1 |
| FR-B12 | Đọc trạng thái job CVAT (stage/state) và hiện trong chi tiết batch | Theo bảng mục 8.4 | P1 |
| FR-B13 | Danh sách phiên bản model và model đang dùng (đọc `model_versions`) | `GET /models` | P2 |

### 6.2 Quy tắc kỹ thuật
- FastAPI, Python 3.12, `pip install -e ../pipeline`. Chỉ import `from m26pipeline import ...`; ngoại lệ được phép: `m26pipeline.types` (kiểu dữ liệu, `to_dict`) và `m26pipeline.config` (đường dẫn `SPLIT_IMAGE_DIRS`, `PROCESSED_DIR`, `SPLITS_DIR`, `PRETRAINED_DIR`, `FINETUNED_DIR`, `QC_MODELS_DIR`).
- PostgreSQL 16 qua `docker compose` (file gốc repo, Backend viết). Kết nối `DATABASE_URL`.
- Bảng tạo bằng `backend/app/db/schema.sql` chạy khi khởi động (`CREATE TABLE IF NOT EXISTS`). **Không Alembic.** Đổi bảng → sửa `schema.sql` + SRS 6.4.
- **Chỉ Backend ghi DB.** Token CVAT chỉ đọc từ `.env`, không log, không lưu DB.
- Phục vụ overlay và ảnh từ `data/outputs/` (không sinh khi xem).
- CORS cho `http://localhost:5173` và các domain trong biến `CORS_ORIGINS` (phân cách dấu phẩy).
- Lỗi trả `{"detail": "..."}`; mã 409 khi gọi sai trạng thái batch; 404 khi không có; 422 khi dữ liệu gửi lên sai; **502 khi CVAT hoặc mạng lỗi** (Frontend gợi ý dùng đường làm tay).

### 6.3 API – hợp đồng H2

Gốc `VITE_API_URL` (mặc định `http://localhost:8000`). JSON `snake_case`, thời gian ISO 8601 UTC. Tài liệu tự sinh `/docs`. File mẫu đầy đủ của **mọi** endpoint nằm ở `backend/api-examples/<số>-<tên>.json` (Backend tạo ngày 1).

| # | Method · Path | Việc | Trạng thái cần | Chuyển sang | FR |
|---|---|---|---|---|---|
| 1 | `GET /health` | `{status, contract_version, cvat_reachable}` | – | – | – |
| 2 | `POST /batches` | Body `{name, image_dir}` hoặc `{name, split}` | – | `validated` | B01 |
| 3 | `GET /batches` | Danh sách batch (mới nhất trước) | – | – | B01 |
| 4 | `GET /batches/{id}` | Chi tiết + tiến độ + đếm màu + task CVAT | – | – | B01 |
| 5 | `GET /batches/{id}/invalid` | Ảnh bị loại + lý do | – | – | B01 |
| 6 | `POST /batches/{id}/run` | Chạy AI ở nền, trả 202 | `validated`, `failed` | `ai_running` | B02 |
| 7 | `GET /batches/{id}/images?risk=&sample=&page=&size=` | Ảnh theo rủi ro | ≥ `ai_done` | – | B04 |
| 8 | `GET /images/{id}` | Chi tiết ảnh + object | ≥ `ai_done` | – | B04 |
| 9 | `GET /images/{id}/overlay` | PNG | ≥ `ai_done` | – | B04 |
| 10 | `GET /images/{id}/cvat-url?branch=pilot\|baseline` | `{url}` | ≥ `in_cvat` | – | B10 |
| 11 | `POST /batches/{id}/cvat/push` | Tạo task + import | `ai_done` | `in_cvat` | B05 |
| 12 | `PUT /batches/{id}/cvat/tasks` | Body `[{kind, cvat_task_id}]` | `ai_done` | `in_cvat` | B06 |
| 13 | `POST /batches/{id}/cvat/pull` | Export nhãn + log | `in_cvat` | `results_pulled` | B07 |
| 14 | `POST /batches/{id}/cvat/upload` | multipart `kind`, `annotations`, `events` | `in_cvat` | `results_pulled` khi đủ 4 kind | B08 |
| 15 | `POST /batches/{id}/measure` | Tính chỉ số | `results_pulled` | `measured` | B09 |
| 16 | `GET /metrics/compare?batch_id=` | Bảng so sánh | `measured` | – | B09 |
| 17 | `GET /experiments/{name}` | Trả `experiments/results/{name}.json` | – | – | B11 |
| 18 | `GET /models` | Phiên bản model | – | – | B13 |

**JSON mẫu chính** (số giả, chỉ để dựng giao diện):

`GET /batches/{id}`
```json
{
  "id": 3, "name": "exp01", "status": "ai_running", "split": "experiment",
  "progress": {"done": 18, "total": 50}, "image_count": 50, "invalid_count": 2,
  "risk_counts": {"red": 12, "yellow": 20, "green": 16},
  "sample_counts": {"yellow": 4, "green": 1},
  "model_version": "v0", "qc_model": "qc-1", "error": null,
  "cvat_tasks": [
    {"kind": "pilot_red", "cvat_task_id": 141, "job_ids": [301], "url": "https://cvat.edufun.ai/tasks/141",
     "stage": "annotation", "state": "in progress"}
  ],
  "created_at": "2026-12-08T09:00:00Z"
}
```

`GET /batches/{id}/images?risk=red`
```json
{
  "total": 12, "page": 1, "size": 24,
  "items": [{
    "id": 501, "file_name": "b1c66a42-6f7d68ca.jpg", "risk": "red", "qc_score": 0.31,
    "reasons": ["suspect_box", "low_box_mask_iou"], "object_count": 9, "night": false,
    "in_review_sample": true, "overlay_url": "/images/501/overlay"
  }]
}
```

`GET /images/{id}`
```json
{
  "id": 501, "batch_id": 3, "file_name": "b1c66a42-6f7d68ca.jpg", "width": 1280, "height": 720,
  "risk": "red", "qc_score": 0.31, "qc_mode": "learned",
  "objects": [{"id": 9001, "label": "rider", "bbox": [412, 300, 38, 90], "score": 0.42, "flag": "suspect",
               "source": "detected", "sam_score": 0.88, "box_mask_iou": 0.61, "p_wrong": 0.69}]
}
```

`GET /metrics/compare?batch_id=3`
```json
{
  "batch_id": 3, "model_version": "v0", "qc_model": "qc-1",
  "branches": {
    "baseline": {"miou": 0.71, "clicks_per_object": 24.5, "seconds_per_object": 41.2, "objects": 380, "annotators": ["A", "B"]},
    "pilot":    {"miou": 0.74, "clicks_per_object": 6.1,  "seconds_per_object": 14.8, "objects": 392, "annotators": ["A", "B"]}
  },
  "time_saved_pct": 64.1,
  "pilot_by_risk": {"red": {"seconds_per_object": 22.0}, "yellow": {"seconds_per_object": 9.5}, "green": {"seconds_per_object": 3.1}},
  "per_class": {"car": {"baseline": 0.80, "pilot": 0.82}},
  "measured_at": "2026-12-11T15:00:00Z"
}
```

### 6.4 PostgreSQL – bảng

| Bảng | Cột (kiểu) |
|---|---|
| `batches` | `id serial pk`, `name text`, `split text null`, `image_dir text`, `status text`, `model_version text`, `qc_model text`, `thresholds jsonb`, `progress_done int`, `progress_total int`, `error text null`, `created_at timestamptz`, `updated_at timestamptz` |
| `images` | `id serial pk`, `batch_id fk`, `file_name text`, `path text`, `width int`, `height int`, `valid bool`, `invalid_reason text null`, `risk text null`, `qc_score real null`, `qc_mode text null`, `reasons jsonb`, `night bool`, `in_review_sample bool`, `overlay_path text null`, `error text null` (lỗi khi chạy AI ảnh này), `half text null` (`H1\|H2`), `pilot_frame int null`, `baseline_frame int null` |
| `predictions` | `id serial pk`, `image_id fk`, `label text`, `bbox jsonb`, `mask_rle jsonb`, `score real`, `flag text`, `source text`, `sam_score real`, `box_mask_iou real`, `p_wrong real` |
| `cvat_tasks` | `id serial pk`, `batch_id fk`, `kind text` (`pilot_red\|pilot_yellow\|pilot_green\|baseline`), `cvat_task_id int`, `jobs jsonb` (`[{id, start_frame, stop_frame, stage, state}]`), `url text`, `export_path text null`, `events_path text null` |
| `annot_stats` | `id serial pk`, `batch_id fk`, `branch text`, `kind text`, `cvat_job_id int`, `image_id fk null`, `frame int`, `annotator text`, `seconds real`, `clicks int`, `objects int` |
| `eval_results` | `id serial pk`, `batch_id fk`, `branch text`, `model_version text`, `miou real`, `per_class jsonb`, `created_at timestamptz` |
| `model_versions` | `id serial pk`, `name text unique`, `kind text` (`detector\|qc`), `path text`, `metrics jsonb`, `active bool` |

Khóa duy nhất: `images(batch_id, file_name)`, `cvat_tasks(batch_id, kind)`. Xóa batch: không có API xóa (bản demo).

Ghi chú 2.4:
- Một ảnh nằm ở **2 task** (task Pilot theo màu và task Baseline) với thứ tự khác nhau, nên lưu 2 cột `pilot_frame`, `baseline_frame` (thay `frame_index`). Đọc log CVAT (job, frame) → tra ra ảnh bằng cột của đúng nhánh; link "Mở trong CVAT" dùng frame của nhánh được chọn.
- `cvat_tasks.jobs` lưu khoảng frame của từng job để chọn đúng job khi mở link. API vẫn trả `job_ids: [int]` và `stage`/`state` của job đầu như JSON mẫu mục 6.3.
- `images.half` lấy từ `data/splits/experiment_H1.txt`, `experiment_H2.txt` (mục 9.2); batch khác để `null`.

### 6.5 Thư mục `backend/` (Backend tự chi tiết)
```
backend/
├── app/main.py · app/config.py (đọc .env)
├── app/db/schema.sql · app/db/session.py
├── app/routers/   batches.py · images.py · cvat.py · metrics.py · experiments.py
├── app/services/  pipeline.py (gọi m26pipeline) · cvat_client.py (cvat-sdk) · storage.py (data/)
├── api-examples/  01-health.json … 18-models.json   ← hợp đồng H2 cho Frontend
└── tests/
```

### 6.6 Khi Pipeline chưa xong
Hàm Pipeline báo `NotImplementedError` → `services/pipeline.py` bắt lỗi, sinh kết quả giả (box/mask ngẫu nhiên trong ảnh, rủi ro theo băm tên ảnh) để luồng chạy trọn. Tắt chế độ giả bằng `M26_FAKE_PIPELINE=0` khi Pipeline báo xong trong `pipeline/CHANGELOG.md`.

---

## 7. Frontend

### 7.1 Quy tắc
React + Vite + TypeScript. Gợi ý: Tailwind, TanStack Query, Recharts. Chỉ gọi API Backend (`VITE_API_URL`), không gọi CVAT. **Không làm công cụ vẽ/sửa mask.** Giao diện tiếng Việt. Mock: copy `backend/api-examples/*.json` vào `src/mocks/`, bật bằng `VITE_USE_MOCK=1`.

### 7.2 Trang và yêu cầu

| Mã | Trang | Yêu cầu | Mức |
|---|---|---|---|
| FR-F01 | Khung chung | Thanh điều hướng 3 trang; client API có xử lý lỗi `{detail}`; trạng thái tải/rỗng/lỗi dùng chung | P0 |
| FR-F02 | Batch – danh sách | Bảng batch: tên, trạng thái (nhãn màu), số ảnh, đếm Đỏ/Vàng/Xanh, ngày tạo; nút Tạo batch | P0 |
| FR-F03 | Batch – tạo | Form: tên + chọn `split` (danh sách cố định) **hoặc** nhập thư mục ảnh; sau khi tạo hiện số hợp lệ/bị loại, bảng lý do | P0 |
| FR-F04 | Batch – chi tiết | Thanh 6 bước theo mục 4.2; mỗi bước có nút chính và link "Làm tay" mở form dự phòng (nhập id task / upload file); bước đang chạy hiện thanh tiến độ, hỏi lại API mỗi 3 giây | P0 |
| FR-F05 | Batch – chi tiết | Bảng 4 task CVAT: loại, link mở CVAT ↗, stage/state | P0 (stage/state: P1) |
| FR-F06 | Phân loại | 3 tab Đỏ / Vàng / Xanh có số đếm; bộ lọc "chỉ mẫu duyệt"; lưới ảnh overlay 24 ảnh/trang | P0 |
| FR-F07 | Phân loại | Bấm ảnh → khung chi tiết: overlay lớn, điểm QC, lý do, bảng object (lớp, score, `p_wrong`, cờ), nút "Mở trong CVAT ↗" (Pilot / Baseline) mở tab mới | P0 |
| FR-F08 | So sánh ★ | 4 thẻ số: mIoU, clicks/object, giây/object (Baseline vs Pilot), **time saved %**; biểu đồ cột nhóm; bảng mIoU theo lớp; thời gian Pilot theo màu | P0 |
| FR-F09 | So sánh | Biểu đồ mIoU mask AI theo màu (`qc_by_risk`) | P0 |
| FR-F10 | So sánh | Đường công sức – sai sót (2 đường, `effort_curve`); bảng v0 vs v1 (`gold_v0_v1`); oracle box (`oracle_box`). Thiếu file → hiện "Chưa có số liệu" | P1 |
| FR-F11 | Tổng quan | Trang đầu: thẻ số của batch đo gần nhất + link 3 trang | P2 |

### 7.3 Cấu trúc gợi ý
```
frontend/src/
├── api/        client.ts · types.ts (theo JSON mẫu) · hooks.ts
├── mocks/      copy từ backend/api-examples/
├── components/ RiskBadge · StatusStepper · ImageGrid · MetricCard · EmptyState
└── pages/      BatchesPage · BatchDetailPage · ReviewPage (Phân loại) · ComparePage
```

---

## 8. CVAT – hợp đồng H3

### 8.1 Máy chủ
- `cvat.edufun.ai` tự host, **phiên bản 2.76.0** (kiểm tra 2026-12-06 qua `GET /api/server/about`). Backend dùng **`cvat-sdk==2.76.0`**. Admin nâng cấp server → sửa dòng này + `backend/requirements.txt` cùng lúc.
- Token: mỗi người tự tạo Personal Access Token trên CVAT, điền `CVAT_TOKEN` trong `.env` của mình. Không gửi token qua chat, không commit.
- SAM2 trong CVAT qua Nuclio (FR-V01, P1). Analytics/log sự kiện bật và export được (FR-V02, **P0, kiểm tra ngày 3**).

### 8.2 Task
Mỗi batch, project `M26`, 4 task:

| Kind | Tên task | Ảnh | Nhãn gợi ý | Ai làm |
|---|---|---|---|---|
| `pilot_red` | `<batch>_pilot_red` | 100% ảnh Đỏ | COCO từ AI | Annotator (sửa kỹ) |
| `pilot_yellow` | `<batch>_pilot_yellow` | 100% ảnh Vàng | COCO từ AI | Annotator (xem nhanh) |
| `pilot_green` | `<batch>_pilot_green` | 100% ảnh Xanh | COCO từ AI | Không ai sửa; người duyệt xem ảnh mẫu |
| `baseline` | `<batch>_baseline` | Toàn bộ ảnh hợp lệ | Không | Annotator (vẽ polygon) |

- Nhãn: `cvat/labels.json`, kiểu **`any`** (Pilot nhận mask, Baseline vẽ polygon).
- Thứ tự frame trong task Pilot: theo `qc_score` tăng dần (ảnh rủi ro nhất trước). Task Baseline: theo tên file.
- **Batch có nửa H1/H2** (mục 9.2): mỗi task chia **2 job theo nửa** (tham số `job_file_mapping` khi tạo task), frame sắp theo (nửa, khóa ở trên). Admin giao job H1/H2 cho đúng annotator theo bảng chéo ở 9.2. Màu không có ảnh thì không tạo task màu đó.
- Import/export: **COCO 1.0**, mask RLE.
- Annotator Baseline **không dùng** công cụ AI; Pipeline kiểm tra sự kiện AI tool trong log và loại job vi phạm.

### 8.3 Cổng D – duyệt
- Người duyệt mở job đã nộp (stage `validation`), xem **toàn bộ ảnh Đỏ** và **ảnh có `in_review_sample`** ở Vàng/Xanh.
- Ảnh đạt: mọi object có IoU so với nhãn đúng ≥ 0.9 (vật nhỏ < 32×32 px hoặc bị che: ≥ 0.8), không thiếu object rõ ràng.
- Job đạt → chuyển `acceptance / completed`. Không đạt → `validation / rejected`, annotator sửa lại.
- Lỗi ở luồng Xanh > 5% số ảnh mẫu → ghi vào báo cáo như **đề xuất siết ngưỡng Xanh** (không tự đổi).

### 8.4 Bảng map trạng thái job (Backend đọc để hiển thị)

| Ý nghĩa | stage | state |
|---|---|---|
| Chưa làm | annotation | new |
| Đang sửa | annotation | in progress |
| Đã nộp, chờ duyệt | validation | new |
| Đang duyệt | validation | in progress |
| Bị trả lại | validation | rejected |
| Đã duyệt | acceptance | completed |

---

## 9. Chỉ số và thí nghiệm

### 9.1 Định nghĩa

| Chỉ số | Cách tính |
|---|---|
| mIoU | Mỗi ảnh: với mỗi lớp có mặt trong GT hoặc dự đoán, IoU giữa **hợp các mask dự đoán** và **hợp các mask GT** của lớp đó; trung bình các lớp → mIoU ảnh; trung bình các ảnh → mIoU tập. Object `iscrowd` của GT tính vào hợp nhưng không phạt nếu bỏ sót. Báo thêm theo lớp |
| clicks/object | Tổng sự kiện click chuột trong các job của nhánh ÷ số object cuối cùng của nhánh |
| giây/object | Tổng thời gian làm việc ÷ số object. Thời gian làm việc = tổng khoảng giữa các sự kiện liên tiếp trong job, **bỏ khoảng > 60 giây** |
| time saved % | (1 − giây/object Pilot ÷ giây/object Baseline) × 100 |
| mIoU theo màu | mIoU của mask AI **trước khi sửa** trên ảnh Đỏ / Vàng / Xanh (so GT) |
| Lỗi lọt % | Tỉ lệ object có IoU < 0.5 với GT mà không nằm trong phần người xem |

Thời gian Pilot gồm cả 3 task Pilot và thời gian người duyệt ở Cổng D (ghi riêng để so).

### 9.2 Quy tắc thí nghiệm (ngày 7)
- 50 ảnh tập thí nghiệm, chia hai nửa H1, H2 (Pipeline chia, cân số object), ghi ra `data/splits/experiment_H1.txt` và `data/splits/experiment_H2.txt` (mỗi dòng một tên ảnh, có commit). Backend đọc 2 file này khi tạo batch `experiment` để chia job (mục 8.2).
- **Annotator A**: Baseline H1 → Pilot H2. **Annotator B**: Pilot H1 → Baseline H2. Không ai làm một ảnh hai lần.
- Trước khi bắt đầu: cả hai làm thử 3 ảnh ngoài tập để quen CVAT (không tính).
- Cùng hướng dẫn `cvat/huong-dan-annotator.md`, cùng máy/màn hình nếu có thể; ghi lại bất thường vào `experiments/results/notes_<batch>.md`.

---

## 10. Yêu cầu phi chức năng

| Mã | Yêu cầu |
|---|---|
| NFR-01 | Chạy trên CPU (không GPU NVIDIA). Pipeline 50 ảnh ≤ 45 phút (đo: YOLO-World ~0,3 s/ảnh, SAM2 ~1,8 s/box) |
| NFR-02 | Fine-tune và đánh giá test vàng chạy trên Kaggle GPU miễn phí |
| NFR-03 | Không bí mật trong repo theo danh mục **mục 11.7**; token không xuất hiện trong log |
| NFR-04 | Tắt và chạy lại Backend không mất trạng thái (PostgreSQL + `data/`) |
| NFR-05 | Trang Phân loại tải 24 ảnh ≤ 2 giây (overlay sinh sẵn) |
| NFR-06 | Kết quả pipeline xác định: cùng ảnh + cùng model + cùng cấu hình → cùng rủi ro và cùng mẫu duyệt |
| NFR-07 | Mọi ngưỡng nằm trong `pipeline/configs/default.yaml`; không viết số cứng trong code Backend/Frontend (Frontend lấy từ API) |
| NFR-08 | `GET /health` trả `contract_version`; lệch phiên bản với Pipeline → Backend ghi cảnh báo khi khởi động |
| NFR-09 | Giao diện tiếng Việt, Chrome bản mới, màn hình ≥ 1280 px |

---

## 11. Chia việc

Mỗi việc có **một chủ duy nhất**. "Cần trước" là việc phải xong (hoặc có mock) trước khi bắt đầu.

### 11.1 Pipeline

| Mã | Việc | Cần trước | Đầu ra | Ngày | FR |
|---|---|---|---|---|---|
| C-01 | Môi trường, model v0 | – | `pipeline/.venv`, `models/pretrained/` | 1 ✅ | – |
| C-02 | BDD100K → COCO, chia 4 tập | A-01 | `data/processed/`, `data/splits/` | 1 | C02 |
| C-03 | Cổng A + `test_leak` | C-02 | `validate_images` | 1 | C01 |
| C-04 | Nâng hợp đồng `types.py` lên 1.1.0 (mục 5.3), báo Backend | – | `CHANGELOG` 0.3.0 | **1–2** | – |
| C-05 | `detect`, `qc_boxes` (+ luật rider), `segment`; chạy 20 ảnh | C-02 | `p2_run_pipeline.py`, số giây/ảnh | 2 | C03–C05 |
| C-06 | `to_coco`, `render_overlay`; thử import tay vào CVAT | C-05, A-02 | COCO import được | 3 | C08, C09 |
| C-07 | `qc_masks` chế độ rule (dự phòng) + chọn mẫu duyệt | C-05 | `ImageQC` đủ trường | 3 | C06, C07 |
| C-08 | `compute_miou`, `parse_cvat_logs` (+ dự phòng đếm đỉnh) | A-03 | test với log mẫu | 4 | C10, C11 |
| C-09 | Thử 5+5 ảnh trên CVAT, `p4_measure.py` → `compare_*.json` | C-06, C-08 | **đủ 3 chỉ số** | 4 | C14 |
| C-10 | Train model chấm nhãn (qc-1), `qc_by_risk`, oracle box | C-05, C-08 | `qc-1.joblib`, 3 file JSON | 5 | C12, C13, C15 |
| C-11 | Đường công sức – sai sót | C-10 | `effort_curve.json` | 5 | C16 |
| C-12 | Notebook fine-tune Kaggle + đánh giá v0 vs v1 | C-02 | `v1.pt`, `gold_v0_v1.json` | 5–6 | C18, C19 |
| C-13 | Kho phản hồi từ kết quả thí nghiệm | thí nghiệm ngày 7 | `feedback_*.jsonl` | 7–8 | C17 |
| C-14 | Báo cáo cuối + slide | tất cả | `docs/report/` | 8 | – |
| C-15 | Tìm lại vật bị bỏ sót | C-05 | `source=recovered` | nếu kịp | C20 |

### 11.2 Backend

| Mã | Việc | Cần trước | Đầu ra | Ngày | FR |
|---|---|---|---|---|---|
| B-01 | `docker-compose.yml` (Postgres 16), `schema.sql`, kết nối | – | DB chạy được | 1 | – |
| B-02 | **`backend/api-examples/` đủ 18 file JSON mẫu** theo mục 6.3 | – | hợp đồng cho Frontend | **1** | – |
| B-03 | Endpoint 1–5, 7–9 với Pipeline giả (mục 6.6) | B-01 | API chạy | 1–2 | B01, B04 |
| B-04 | Endpoint 6: chạy nền, tiến độ, `failed` | B-03 | luồng AI chạy trọn với Pipeline giả | 2 | B02, B03 |
| B-05 | `cvat_client.py`: đẩy lên CVAT (11) + nhập tay (12) + link (10) | A-02, C-06 | 4 task trên CVAT | 3 | B05, B06, B10 |
| B-06 | Lấy kết quả (13) + upload tay (14) | B-05, A-03 | file export + log | 4 | B07, B08 |
| B-07 | Đo (15, 16) | B-06, C-08 | bảng so sánh | 4–5 | B09 |
| B-08 | Nối Pipeline thật (tắt `M26_FAKE_PIPELINE`), chạy 50 ảnh | C-05, C-07 | batch `ai_done` thật | 5 | – |
| B-09 | Endpoint 17, 18; stage/state job | – | – | 5–6 | B11–B13 |
| B-10 | Deploy demo (máy/server chạy được cả Backend + Postgres) | B-08 | URL demo | 6–7 | – |

### 11.3 Frontend

| Mã | Việc | Cần trước | Đầu ra | Ngày | FR |
|---|---|---|---|---|---|
| F-01 | Khởi tạo Vite, khung chung, client API, chế độ mock | B-02 (hoặc copy JSON mẫu trong SRS) | app chạy với mock | 1 | F01 |
| F-02 | Trang Batch: danh sách, tạo, chi tiết + thanh bước + form làm tay | F-01 | 3 màn hình | 2–3 | F02–F05 |
| F-03 | Trang Phân loại: tab màu, lưới, khung chi tiết | F-01 | – | 3 | F06, F07 |
| F-04 | Trang So sánh: thẻ số, biểu đồ, bảng lớp, theo màu | F-01 | – | 4 | F08, F09 |
| F-05 | Nối API thật từng trang | B-03, B-04 | tắt mock | 4–5 | – |
| F-06 | Biểu đồ đường công sức, v0 vs v1, oracle | B-09 | – | 5–6 | F10 |
| F-07 | Deploy demo, kiểm tra trên Chrome | B-10 | – | 6–7 | – |
| F-08 | Trang Tổng quan | – | – | nếu kịp | F11 |

Chia 2 người Frontend: **FE-A**: F-02, F-03, F-05 (2 trang đầu). **FE-B**: F-01, F-04, F-06, F-07.

### 11.4 Việc tay của admin (Pipeline)

| Mã | Việc | Hạn |
|---|---|---|
| A-01 | Tải BDD100K 10K (Images + Instance Segmentation) vào `data/raw/bdd100k/` | Ngày 1 |
| A-02 | Tạo project `M26` trên CVAT với `cvat/labels.json`; tạo tài khoản cho Backend + annotator | Ngày 2 |
| A-03 | **Kiểm tra export log sự kiện** trên CVAT 2.76; gửi file log mẫu cho C-08 | **Ngày 3** |
| A-04 | Kiểm tra SAM2/Nuclio trong CVAT | Ngày 3 |
| A-05 | **Đặt lịch 2 annotator cho ngày 7** | Ngày 2 |
| A-06 | Gửi gói 10 ảnh mẫu cho Backend/Frontend thử (không qua repo) | Sau A-01 |
| A-07 | Chốt Postgres dùng chung (server) hay mỗi người một bản | Ngày 1 |

### 11.5 Điểm bàn giao (ai đợi ai)
```
Ngày 1: B-02 JSON mẫu ──► Frontend làm độc lập
Ngày 2: C-04 types 1.1.0 ──► Backend chốt bảng predictions/images
Ngày 2: C-05 pipeline thật ──► (B-08 ngày 5 nối thật)
Ngày 3: C-06 COCO import được + A-02 ──► B-05 đẩy CVAT
Ngày 3: A-03 log mẫu ──► C-08 parse log ──► B-07 đo (ngày 4–5)
Ngày 5: C-10/C-11/C-12 file JSON ──► B-09 endpoint 17 ──► F-06
Ngày 7: thí nghiệm thật ──► C-13, C-14
```

### 11.6 Làm việc chung (không họp)
- Mỗi người chỉ sửa thư mục của mình (mục 3.2). Cần sửa chỗ người khác → nhắn chủ.
- Báo xong việc: nhắn nhóm theo mẫu `[mã việc] xong – đầu ra – ghi chú`; Pipeline ghi `pipeline/CHANGELOG.md`.
- Git (khi repo lên GitHub): mỗi người một nhánh `<tên>/<thư mục>-<việc>`, commit `type(thư-mục): mô tả`, gộp vào `main` qua pull request; `main` luôn chạy được.
- Câu hỏi về yêu cầu → hỏi Pipeline; quyết định mới → Pipeline cập nhật SRS.

---

### 11.7 ⛔ File bảo mật CẤM push lên repo

Luật cứng, không ngoại lệ. Tất cả đã được chặn trong `.gitignore` (đã kiểm thử từng mẫu).

| Cấm push | Ví dụ |
|---|---|
| Biến môi trường thật | `.env`, `backend/.env`, `frontend/.env.local`, `.env.production`… (**chỉ `.env.example` được commit**) |
| Khoá / token dịch vụ | `kaggle.json`, `credentials*.json`, `service-account*.json`, token Hugging Face, Cloudflare (`.dev.vars`, `.wrangler/`), `.netrc`, `.npmrc`, `.pypirc` |
| Khoá mật mã | `*.pem`, `*.key`, `*.p12`, `id_rsa*`, `id_ed25519*` |
| Cấu hình agent/IDE cá nhân | `CLAUDE.local.md`, `.claude/settings.local.json`, `.cursor/mcp.json`, `.vscode/` |
| Dữ liệu | dump DB (`*.sql`, `*.dump`), ảnh BDD100K (`data/`, `*.zip`), model (`*.pt`, `*.onnx`, `*.joblib`), embedding (`*.npy`), `shards/`, `*.log` |

Được commit dù nằm trong thư mục bị chặn: `backend/app/db/schema.sql`, `data/splits/*.txt`, `data/README.md`, `models/README.md`, các `.gitkeep`.

Quy tắc đi kèm:
1. Ngoại lệ: **`backend/app/db/schema.sql`** (định nghĩa bảng, không có dữ liệu) và **`data/splits/*.txt`** (danh sách tên ảnh, cả nhóm phải dùng cùng một bản) được commit.
2. Cần file chứa bí mật mới → **thêm mẫu chặn vào `.gitignore` trước** khi tạo file, rồi bổ sung bảng này (nhắn Pipeline).
3. Trước mỗi commit chạy `git status` kiểm tra; không dùng `git add -f` với file bị chặn.
4. Lỡ push bí mật: **thu hồi/đổi token ngay** (CVAT, Kaggle…), báo nhóm. Xoá file khỏi commit mới không đủ vì lịch sử Git vẫn còn.
5. Token, mật khẩu không gửi qua chat nhóm, không ghi vào code, log, database hay tài liệu.

### 11.8 Thứ không lên repo thì lấy ở đâu (để ai cũng đủ ngữ cảnh)

| Thứ bị chặn | Ai cần | Lấy ở đâu |
|---|---|---|
| `.env` | Mọi người | Copy `.env.example` → `.env`, tự điền. Mọi biến đều có trong `.env.example` kèm giải thích |
| Token CVAT | Backend, Pipeline | Tự tạo Personal Access Token trên `cvat.edufun.ai` bằng tài khoản của mình (admin cấp tài khoản, việc A-02) |
| `DATABASE_URL` server chung | Backend | Admin nhắn riêng (việc A-07); dùng local thì giữ giá trị mặc định |
| Ảnh BDD100K | Pipeline | Tải theo `data/README.md`. Backend/Frontend: xin gói 10 ảnh mẫu (A-06) |
| Danh sách split | Mọi người | **Có trong repo** (`data/splits/`) |
| Model v0 | Pipeline, Backend | `pipeline/scripts/p1_download_models.py` |
| `qc-1.joblib`, `v1.pt` | Backend | Link trong `models/README.md` |
| Log/export CVAT thô | Pipeline | `data/cvat_exports/` trên máy chạy Backend; **số liệu cuối nằm trong `experiments/results/` (có commit)** |
| Ghi chú cá nhân (`CLAUDE.local.md`) | Không ai | Chỉ là cách người đó làm việc với agent. Mọi quyết định của nhóm nằm trong SRS, `CLAUDE.md`, `docs/context/` (có commit) |

---

## 12. Nghiệm thu và kịch bản demo

### 12.1 Bắt buộc
1. Tạo batch 50 ảnh trên web → Chạy AI → 3 tab Đỏ/Vàng/Xanh có overlay.
2. Đẩy lên CVAT (tự động hoặc làm tay) → 4 task; task Pilot có mask gợi ý.
3. Sau thí nghiệm: Lấy kết quả → Đo → trang So sánh đủ mIoU, clicks/object, giây/object, time saved.
4. mIoU mask AI của ảnh Đỏ thấp hơn ảnh Xanh rõ rệt.

### 12.2 Nên có
Đường công sức – sai sót (rule vs learned) · oracle box · bảng v0 vs v1 trên phần báo cáo test vàng.

Time saved là **kết quả đo**, không phải con số cam kết. Nếu Pilot không nhanh hơn, báo cáo vẫn trình bày số thật và phân tích lý do.

### 12.3 Kịch bản demo (khoảng 8 phút)
1. Sơ đồ quy trình (1 phút).
2. Web: batch thí nghiệm → tab Đỏ, mở một ảnh, giải thích lý do Đỏ → "Mở trong CVAT" (2 phút).
3. CVAT: task Pilot có mask, sửa thử một object bằng SAM2 (1 phút).
4. Trang So sánh: 4 thẻ số, mIoU theo màu (2 phút).
5. Vòng học: đường công sức, v0 vs v1, oracle box (1 phút).
6. Hướng mở rộng (1 phút).

---

## 13. Rủi ro

| Rủi ro | Dấu hiệu | Xử lý |
|---|---|---|
| CVAT không export được log click | A-03 ngày 3 không ra click | Dự phòng FR-C11 (đếm đỉnh polygon + số lần sửa); báo cáo ghi rõ cách đo |
| `cvat-sdk` lỗi với server | B-05 lỗi API | Dùng đường làm tay (12, 14) |
| BDD100K tải chậm | A-01 trễ | Pipeline dùng dữ liệu giả; Backend dùng Pipeline giả |
| Pipeline CPU chậm | > 45 phút/50 ảnh | Chạy trước qua đêm; giảm batch còn 30 ảnh |
| Thiếu annotator ngày 7 | A-05 chưa chốt | Đặt lịch ngày 2; tối thiểu 2 người |
| Model chấm nhãn không hơn rule | AUC thấp | Giữ chế độ rule (FR-C07), báo cáo trung thực |
| v1 không tốt hơn v0 | `gold_v0_v1` | Giữ v0 active; báo cáo phân tích |
| Postgres chung không truy cập được | B-01 | Mỗi người chạy Postgres local bằng docker compose |

---

## 14. Lịch sử thay đổi

| Phiên bản | Ngày | Thay đổi |
|---|---|---|
| 1.0 | 2026-12-06 | Bản đầu theo sơ đồ chốt; chọn PostgreSQL |
| 1.1 | 2026-12-06 | Ghi phiên bản CVAT 2.76.0 → `cvat-sdk==2.76.0` |
| 2.0 | 2026-12-06 | Viết lại đầy đủ: thứ bậc tài liệu, ranh giới file, 3 hợp đồng H1–H3, đặc tả Pipeline chi tiết (hợp đồng 1.1.0, file kết quả), 18 API + JSON mẫu, schema DB có kiểu, trang Frontend chi tiết, Cổng D + map trạng thái job, định nghĩa chỉ số, quy tắc thí nghiệm, **bảng chia việc C/B/F/A theo ngày + điểm bàn giao**, kịch bản demo. Thêm từ phân tích repo Labelpilot: luật rider, `test_leak`, tiêu chí duyệt IoU 0.9/0.8, map trạng thái job, đề xuất siết ngưỡng Xanh, tìm lại vật bỏ sót (P2) |
| 2.1 | 2026-12-06 | Đổi tên thư mục `core/` → **`pipeline/`**, package `m26core` → **`m26pipeline`**, vai trò "Core" → "Pipeline". Backend import `from m26pipeline import ...`. Mã việc vẫn là `C-..` |
| 2.2 | 2026-12-06 | Thêm mục 11.7 **File bảo mật cấm push** (danh mục + quy tắc); `.gitignore` chặn đủ danh mục, chừa `backend/app/db/schema.sql` |
| 2.3 | 2026-12-06 | Commit `data/splits/*.txt`; thêm mục 11.8 "thứ không lên repo lấy ở đâu"; `.env.example` thêm `M26_FAKE_PIPELINE`, `VITE_USE_MOCK`; tên split `gold_calib`/`gold_report` |
| 2.4 | 2026-12-06 | Theo kế hoạch Backend (`docs/superpowers/plans/2026-12-06-backend-db.md`): `images.frame_index` → `pilot_frame` + `baseline_frame`; thêm `images.half`, `images.error`, `batches.updated_at`; `cvat_tasks.job_ids/stage/state` → `jobs jsonb` (API giữ nguyên); job theo nửa H1/H2 (8.2, 9.2, file `experiment_H1/H2.txt`); CORS qua `CORS_ORIGINS`; mã lỗi 422/502; Backend được import `m26pipeline.types`, `m26pipeline.config` |
