# SRS – M26 SAM2 Assisted Segmentation

| | |
|---|---|
| Phiên bản | **4.0** · 2026-12-07 |
| Người giữ tài liệu | Pipeline (leader nhóm, admin CVAT) |
| Dùng cho | Pipeline · Backend · Frontend |
| Căn cứ | Đề bài [`de-bai-M26.md`](de-bai-M26.md) · sơ đồ đã chốt [`diagrams/M26_quy_trinh_chot.pdf`](diagrams/M26_quy_trinh_chot.pdf) |
| Thay thế | Mọi đặc tả cũ trong [`luu-tru/`](luu-tru/) và mọi README cũ nói khác file này |

---

## 0. Cách dùng tài liệu này

**Thứ bậc tài liệu** (mâu thuẫn thì bên trên thắng):
1. `docs/SRS_M26.md` (file này): yêu cầu, hợp đồng giữa các phần, chia việc.
2. `pipeline/m26pipeline/types.py`, `pipeline/m26pipeline/__init__.py`, `pipeline/configs/default.yaml`: hợp đồng dữ liệu, hàm công khai, ngưỡng (mục 5).
3. README của từng thư mục: cách chạy, chi tiết nội bộ.

**Mỗi người đọc gì:**

| Vai | Đọc bắt buộc | Đọc thêm khi cần |
|---|---|---|
| Pipeline | Toàn bộ | – |
| Backend | 1–4, **6**, 8, 9, **11** | 5.1–5.4 (hàm Pipeline được gọi) |
| Frontend | 1–4, **7**, **6.3–6.4** (API + JSON mẫu), 9.1, **11** | 8.4 |

**Đổi SRS:** người cần đổi nhắn Pipeline → Pipeline sửa file này, tăng phiên bản, ghi mục 14 → báo cả nhóm. **Không ai làm khác SRS mà chưa sửa SRS.**

**Mã yêu cầu:** `FR-C..` Pipeline · `FR-B..` Backend · `FR-F..` Frontend · `FR-V..` CVAT · `NFR-..` phi chức năng. Mức: **P0** bắt buộc · **P1** nên có · **P2** làm nếu kịp.
**Mã công việc:** `C-..` Pipeline (chữ C giữ từ tên cũ "Core") · `B-..` Backend · `F-..` Frontend · `A-..` việc tay của admin (mục 11).

---

## 1. Mục tiêu, chỉ số, phạm vi

### 1.1 Bài toán
AI tạo mask gợi ý cho 8 lớp đối tượng giao thông trong ảnh BDD100K, tự đánh giá rủi ro từng ảnh (Đỏ/Vàng/Xanh) để người chỉ dồn công sức vào chỗ khó. Annotator sửa trên CVAT. Hệ thống phải **chứng minh bằng số** rằng cách này nhanh hơn gán tay mà chất lượng không kém, và có **ít nhất một vòng cải tiến model có số liệu**.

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
| Thí nghiệm | Số liệu, file JSON cho biểu đồ | Pipeline | `experiments/` |

### 1.4 Ngoài phạm vi (không làm trong 8 ngày)
Grounding DINO · fine-tune encoder SAM2 (chỉ fine-tune **decoder**, xem 4.1) · lưu trữ R2/S3 · Celery/Redis · Alembic · đăng nhập/phân quyền trên web · **công cụ vẽ/sửa mask trên web** · hàng đợi theo object có khóa · tự chỉnh ngưỡng QC · webhook CVAT · xuất YOLO-Seg · xóa batch.

---

## 2. Thuật ngữ

| Từ | Nghĩa |
|---|---|
| Batch | Một lô ảnh (thí nghiệm: 50 ảnh) đi qua toàn bộ quy trình |
| Object | Một vật thể có mask trong ảnh |
| Pilot | Nhánh có AI: annotator sửa mask gợi ý của ảnh Đỏ và Vàng (được dùng SAM2 trong CVAT). Ảnh Xanh tự nhận |
| Baseline | Nhánh không AI: annotator vẽ polygon tay mọi ảnh. **Không dùng công cụ AI** |
| Cổng A | Kiểm tra ảnh đầu vào |
| Cổng B | Kiểm tra box: NMS, bỏ box nhỏ, luật rider, gắn cờ `suspect` |
| Cổng C | Learned QC: P(mask sai) mỗi object → rủi ro ảnh Đỏ/Vàng/Xanh + chọn mẫu duyệt |
| Cổng D | Người duyệt trên CVAT |
| Đỏ / Vàng / Xanh | Đỏ: sửa kỹ, duyệt 100%. Vàng: xem nhanh, duyệt mẫu 20%. Xanh: tự nhận, duyệt mẫu 5% |
| Mẫu duyệt | Ảnh được chọn để người duyệt kiểm tra ở Cổng D (cờ `in_review_sample`; Đỏ luôn là mẫu) |
| Nửa H1 / H2 | Hai nửa ảnh của batch để chia chéo annotator (mục 9.2) |
| Split | Tập ảnh cố định: `experiment` (50), `gold_calib` (100), `gold_report` (100), `train` = seed (1.500); thêm `pool` (1.476, chỉ dùng trong `p6_rounds.py`) |
| Test vàng | `gold_calib` + `gold_report` (200). **Chỉ đánh giá: cấm train, cấm chỉnh ngưỡng** (từ 07/12 áp cho cả hai) |
| v0 / v1 / v2… | v0 = YOLO-World + SAM2 gốc. v1 = YOLO-World + decoder SAM2 fine-tune trên seed (GĐ0). v(K+1) = học lại sau batch; chỉ dùng khi thẻ điểm test vàng tốt hơn |
| Model chấm nhãn | Hồi quy logistic của Cổng C (`qc-1`, `qc-2`…) |
| Oracle box | Chạy SAM2 với box GT để biết mức trần của SAM2 |

---

## 3. Nhóm, vai trò và ranh giới

### 3.1 Vai trò

| Vai | Người | Làm gì |
|---|---|---|
| **Pipeline** | Leader (1 người) | `pipeline/`, `cvat/`, `experiments/`, `docs/`; admin CVAT; điều phối thí nghiệm; giữ SRS |
| **Backend** | 1 người | `backend/`, `docker-compose.yml` |
| **Frontend** | 1–2 người | `frontend/`. 2 người: FE-A trang Batch + Phân loại; FE-B khung chung + trang So sánh |
| Annotator | 2 người (ngày 7) | Làm trên CVAT theo `cvat/huong-dan-annotator.md` |
| Người duyệt | Pipeline hoặc 1 người khác | Duyệt ở Cổng D |

### 3.2 Ai sở hữu file nào (chỉ chủ được sửa)

| Đường dẫn | Chủ | Người khác |
|---|---|---|
| `pipeline/**` | Pipeline | Backend **chỉ import** `from m26pipeline import ...` |
| `pipeline/m26pipeline/types.py`, `__init__.py` | Pipeline | Đọc. Muốn đổi → nhắn Pipeline |
| `pipeline/configs/default.yaml` | Pipeline | Đọc. **Nguồn duy nhất của mọi ngưỡng** |
| `backend/**`, `docker-compose.yml` | Backend | Đọc |
| `backend/api-examples/*.json` | Backend | Frontend **copy** sang `frontend/src/mocks/` |
| `frontend/**` | Frontend | Đọc |
| `cvat/**`, `experiments/**` | Pipeline | Backend đọc `cvat/labels.json` và `experiments/results/*.json` để trả qua API |
| `docs/**`, `README.md`, `CLAUDE.md`, `.env.example`, `.gitignore`, `data/README.md`, `models/README.md` | Pipeline | Đề xuất qua tin nhắn |
| `data/splits/*.txt` | Pipeline | Đọc (có commit) |
| `data/`, `models/`, `.env` còn lại | Không commit | Mỗi người có bản riêng (mục 11.8) |

### 3.3 Ba hợp đồng (mỗi hợp đồng đúng một chủ)

| Hợp đồng | Giữa | Chủ | Nằm ở | Đổi thì |
|---|---|---|---|---|
| **H1 – Pipeline API** | Pipeline → Backend | Pipeline | `types.py`, `__init__.py`, mục 5 | Tăng `CONTRACT_VERSION`, ghi `pipeline/CHANGELOG.md`, nhắn Backend |
| **H2 – REST API** | Backend → Frontend | Backend | mục 6.3–6.4 + `backend/api-examples/` + `/docs` | Sửa SRS trước, cập nhật file mẫu, nhắn Frontend |
| **H3 – CVAT** | Pipeline ↔ Backend ↔ CVAT | Pipeline | mục 8 + `cvat/` | Sửa SRS 8, nhắn Backend |

Hệ quả: **Frontend không phải đợi Backend** (dùng mock theo JSON mẫu mục 6.4); **Backend không phải đợi Pipeline** (hàm chưa xong → kết quả giả, mục 6.6).

---

## 4. Quy trình nghiệp vụ

### 4.1 Luồng chính (theo sơ đồ chốt 07/12 – "thêm fine-tune ở 3 điểm, gộp 5 ô")
Giữ 5 giai đoạn và cách chia luồng theo rủi ro. **Mới:** fine-tune cả YOLO-World và decoder SAM2 ngay ở GĐ0 trên seed;
model chấm nhãn có dữ liệu từ đầu (khởi động QC từ seed); kho GT chia 3 phần tách biệt (mục 4.3).
```
Kho GT BDD100K (3 phần, không trùng ảnh):  seed (fine-tune v1, khởi động QC) · pool (ảnh vào batch, GT chỉ để chấm)
                                          · test vàng (chỉ đánh giá: không train, không chỉnh ngưỡng)
GĐ0 (1 lần)  Chốt phạm vi (lớp, chia seed/pool/test) ─► Model v0 = YOLO-World + SAM2 gốc
             ─► Fine-tune v1 [mới]: YOLO-World + decoder SAM2 trên seed GT (box làm nhiễu ±5–10%); đo v0 và v1
                trên test vàng, dùng v1 chỉ khi tốt hơn
             ─► Khởi động QC [mới]: chạy v1 trên seed, so GT, IoU < 0,7 = "sai" → model chấm nhãn (qc-1)
             ─► Cài CVAT + Nuclio [gộp]: deploy đúng trọng số SAM2 v1 · bật log
GĐ1  Tạo batch + kiểm tra [gộp, = Admin tạo batch + Cổng A]: ảnh từ pool, loại ảnh lỗi
GĐ2  YOLO-World v1 [gộp, = YOLO-World + Cổng B: ngưỡng thấp + lọc box nhỏ] ─► SAM2 v1 tạo mask (box → vật thể)
     ─► Cổng C: learned QC P(mask sai) (model chấm nhãn) ─► Xanh (tự nhận · mẫu 5%) / Vàng (xem nhanh · mẫu 20%) / Đỏ (sửa kỹ 100%)
GĐ3  Annotator (CVAT, SAM2 v1 hỗ trợ) ─► Cổng D (duyệt theo rủi ro + mẫu GT) · Baseline: cùng ảnh, polygon tay, không AI
GĐ4  Xuất dataset (COCO, mask RLE) · Kho phản hồi (nhãn đã duyệt, log sửa) · Báo cáo (mIoU, clicks, bảng 2×2)
     ─► Học lại sau batch [gộp, = Học lại QC + Fine-tune vN+1]: YOLO-World + SAM2 + QC, CHỈ trên nhãn người đã xác nhận
        (luồng Đỏ, Vàng, mẫu kiểm tra; Xanh tự nhận KHÔNG dùng để train)
Vòng phản hồi (nét đứt tím): QC mới → Cổng C · v2 → YOLO-World/SAM2 chỉ khi tốt hơn trên test vàng
                             · vòng tiếp: tạo batch ƯU TIÊN ẢNH KHÓ
```
Cài đặt trong code: `pipeline/scripts/p6_rounds.py` (mỗi vòng = trọn GĐ1→GĐ4, sao lưu sau mỗi giai đoạn, chạy trên
Kaggle/Colab GPU). Khi chạy mô phỏng không có người, GĐ3 dùng GT BDD100K thay annotator (không đo được thời gian/click).
Ngưỡng Đỏ/Xanh lấy từ seed (phân vị 30/70 điểm ảnh cross-validation) và giữ cố định qua các vòng.
Nhận model mới theo "thẻ điểm" trên test vàng: mIoU tổng, mIoU lớp khó (bicycle, motorcycle, rider, train, truck),
số lớp bắt được, SAM2 oracle (box GT → mask); không sụt quá 0,02 tổng VÀ (tổng tăng HOẶC ca khó tốt hơn).

### 4.2 Trạng thái batch và chuyển trạng thái

```
created ─► validated ─► ai_running ─► ai_done ─► in_cvat ─► results_pulled ─► measured
                             └──► failed ──(Chạy AI lại)──► ai_running
```

| Hành động (endpoint) | Được gọi khi trạng thái là | Kết quả |
|---|---|---|
| Tạo batch (#2) | – | `validated` (Cổng A chạy ngay trong request) |
| Chạy AI (#6) | `validated`, `failed` | `ai_running` → `ai_done` hoặc `failed` |
| Đẩy lên CVAT (#11) hoặc nhập task tay (#12) | `ai_done` | `in_cvat` khi đủ **các task cần tạo** (mục 8.2) |
| Lấy kết quả (#13) hoặc upload tay (#14) | `in_cvat`, `results_pulled`, `measured` | `results_pulled` khi mọi task đã có file export + log (lấy lại được, ghi đè) |
| Đo (#15) | `results_pulled`, `measured` | `measured` (đo lại được, ghi đè) |
| Khởi động lại Backend | batch đang `ai_running` | chuyển `failed`, `error = "Backend khởi động lại giữa chừng"` |
| Gọi sai trạng thái | – | **409** |

Chạy AI lại: **bỏ qua ảnh đã có `risk`**, chỉ chạy ảnh chưa xong. Lỗi một ảnh: ghi `images.error`, ảnh đó vẫn tính vào tiến độ, không có `risk`, không lên CVAT.

### 4.3 Split (Pipeline làm 1 lần, seed 42, có commit `data/splits/*.txt`)

Kho GT chia 3 phần theo sơ đồ chốt 07/12 (cộng tập thí nghiệm người):

| Phần kho GT | File split | Số ảnh | Thư mục ảnh | Dùng cho | Cấm |
|---|---|---|---|---|---|
| **seed** | `train.txt` | 1.500 | `.../10k/train` | Fine-tune v1 (YOLO-World + decoder SAM2), khởi động QC, ngưỡng Đỏ/Xanh | – |
| **pool** | `pool.txt` | 1.476 | `.../10k/train` | Ảnh đưa vào batch các vòng; GT chỉ để chấm / mô phỏng người sửa | Train khi chưa có người xác nhận |
| **test vàng** | `gold_calib.txt` + `gold_report.txt` | 200 | `.../10k/val` | **Chỉ đánh giá** (thẻ điểm v0, v1, v2…) | **Train, chỉnh ngưỡng** |
| thí nghiệm | `experiment.txt` | 50 | `.../10k/val` | Baseline vs Pilot với người thật (CVAT) | – |

Từ 07/12 `gold_calib` không còn dùng để hiệu chỉnh (QC khởi động từ seed) mà gộp vào test vàng; tên file giữ nguyên
để không phá Backend. pool = ảnh 10K-train có cả box instance (bộ 100K) lẫn mask GT, ngoài seed (`p6_rounds.py prepare`).

**Nguồn GT (cập nhật 3.1):** trang tải BDD100K của nhóm không có nhãn instance segmentation. GT dựng từ **semantic segmentation** (`bdd100k_seg_maps.zip`, 8.000 ảnh 10K): mỗi vùng liền nhau của một lớp = 1 object. mIoU (mục 9.1, hợp mask theo lớp) **chính xác**; các phép theo từng object (oracle box, nhãn đúng/sai của model chấm nhãn) là xấp xỉ khi hai vật cùng lớp chạm nhau. Tập train lấy ảnh train có **box** trong `bdd100k_labels.zip` (bộ 100K). Có nhãn `ins_seg` thật thì `p1_prepare_data.py` tự ưu tiên.

4 split không giao nhau. Cổng A từ chối ảnh thuộc test vàng (`test_leak`) cho mọi batch, **trừ** batch tạo từ chính `gold_calib` / `gold_report`.

---

## 5. Pipeline (trung tâm)

### 5.1 Các bước và hàm công khai (`from m26pipeline import ...`)

| Bước | Hàm | Vào → Ra | Tham số (`configs/default.yaml`) | Trạng thái |
|---|---|---|---|---|
| Cổng A | `validate_images(paths, forbidden_names=None)` | đường dẫn → `ValidationResult` | `validate.*` | ✅ |
| Phát hiện | `detect(image_path, model_version, classes)` | → `list[Box]` | `detect.*`; `"v0"` = `models/pretrained/yolov8s-worldv2-bdd8.pt`, `"v1"` = `models/finetuned/v1.pt` | ⏳ C-05 |
| Cổng B | `qc_boxes(boxes, image_size)` | → box đã lọc | `qc_boxes.*` | ⏳ C-05 |
| Tạo mask | `segment(image_path, boxes, points=None)` | → `list[MaskResult]`, **cùng số lượng và thứ tự với `boxes`** | `segment.model` | ⏳ C-05 |
| Cổng C | `qc_masks(image_id, masks, boxes, thresholds, qc_model=None)` | → `ImageQC` | `qc_masks.*`; `qc_model=None` → chế độ rule | ⏳ C-07 |
| Xuất COCO | `to_coco(results, image_files, classes)` | → dict COCO 1.0 | `file_name` = tên ảnh trên task CVAT | ⏳ C-06 |
| Overlay | `render_overlay(image_path, {"pred": masks}, out_path)` | → PNG | – | ⏳ C-06 |
| mIoU | `compute_miou(pred_coco, gt_coco)` | → `EvalResult` | – | ⏳ C-08 |
| Log CVAT | `parse_cvat_logs(events)` | → `list[AnnotStats]` | `metrics.idle_gap_s` | ⏳ C-08 |
| Fine-tune | `finetune(train_coco_path, base_version, out_dir)` | → đường dẫn model | – | ⏳ C-12 |
| Đánh giá vàng | `evaluate_gold(model_version)` | → `EvalResult` | – | ⏳ C-12 |
| Tiện ích | `load_config()`, `CLASSES`, `SPLITS`, `CONTRACT_VERSION`, `DEFAULT_THRESHOLDS`, `mask_to_rle_string`, `rle_string_to_mask` | | | ✅ |

Ngưỡng truyền cho `qc_masks` = `load_config()["qc_masks"]`. Backend lưu đúng dict này vào `batches.thresholds`.

### 5.2 Yêu cầu chức năng Pipeline

| Mã | Yêu cầu | Tiêu chí xong | Mức |
|---|---|---|---|
| FR-C01 | Cổng A: không tồn tại, hỏng, sai định dạng, nhỏ hơn 640×360, mờ, `test_leak` | Test với ảnh giả mỗi lý do | P0 ✅ |
| FR-C02 | BDD100K → COCO (8 lớp, RLE nén); chia 4 split (mục 4.3), commit `data/splits/` | GT COCO từng split + 4 file txt | P0 (code ✅, chờ dữ liệu) |
| FR-C03 | `detect`: YOLO-World 8 lớp (`pedestrian` → "person"), conf 0.10 | 20 ảnh thật có box hợp lý | P0 |
| FR-C04 | `qc_boxes`: NMS 0.6; bỏ box < 0.02% diện tích; **luật rider** (pedestrian IoU > 0.3 với bicycle/motorcycle → rider, lý do `rider_by_rule`); `suspect` khi điểm < 0.30 | Test đơn vị từng luật | P0 (rider P1) |
| FR-C05 | `segment`: SAM2 với box làm prompt; điền `sam_score`, `box_mask_iou`, chép `score/flag/source` từ box | 20 ảnh thật, đo giây/box | P0 |
| FR-C06 | `qc_masks`: `p_wrong` mỗi object; `score` ảnh = 1 − **trung bình** `p_wrong` (không có object → 0, Đỏ, lý do `no_objects`); màu theo ngưỡng của đúng chế độ (`red_below/green_from` khi rule, `learned_red_below/learned_green_from` khi learned; hiệu chỉnh trên **seed** theo phân vị 30/70 điểm ảnh cross-validation, giữ cố định qua các vòng); mẫu duyệt bằng băm tên ảnh (xác định); `night` theo độ sáng ảnh | Chạy lại ra cùng kết quả | P0 |
| FR-C07 | Chưa có model chấm nhãn → chế độ rule (`box_mask_iou`, `sam_score`), `qc_mode="rule"` | Có cờ `qc_mode` | P0 |
| FR-C08 | `to_coco` import được vào CVAT 2.76 | Mask hiện đúng chỗ trên CVAT | P0 |
| FR-C09 | `render_overlay`: ảnh gốc + mask màu theo lớp (`cvat/labels.json`) + viền box, rộng 640 px, ≤ 300 KB | PNG đúng | P0 |
| FR-C10 | `compute_miou` theo mục 9.1, kèm theo lớp | Test với mask giả biết trước kết quả | P0 |
| FR-C11 | `parse_cvat_logs`: thời gian, click, số object theo (job, **người**, frame) – người duyệt mở cùng job không lẫn vào annotator; click = sự kiện click + số lần tạo/sửa shape, **cùng một cách cho Baseline và Pilot**; chưa biết frame thì chưa tính giờ. p4 lấy thứ tự frame từ file export CVAT; job Baseline có dấu hiệu dùng AI bị loại. Định dạng `events` chốt sau A-03, ghi CHANGELOG | Test với log mẫu | P0 |
| FR-C12 | Khởi động QC (GĐ0) trên **seed**: chạy model v1 trên seed, đặc trưng `box_mask_iou`, `sam_score`, log diện tích, `suspect` (+ `night`, `small` P1); nhãn sai = **IoU < 0,7** với GT; 5-fold CV; chốt ngưỡng | `models/qc/qc-1.joblib` + `qc_calibration.json` | P0 |
| FR-C13 | Kiểm chứng QC: mIoU mask AI theo màu trên batch thí nghiệm (+ trên gold_report) | `qc_by_risk.json` (+ `qc_by_risk_gold_report.json`); Đỏ < Xanh rõ rệt | P0 |
| FR-C13b | Học lại QC sau mỗi batch (`p6_rounds.py`): seed + phản hồi các vòng (chỉ nhãn người xác nhận: Đỏ, Vàng, mẫu kiểm tra; cấm test vàng) → `qc-(K+1)` | `qc_retrain_qc-2.json`, `effort_curve_qc-2.json` | P1 |
| FR-C14 | Script đo Baseline vs Pilot từ file export + log (dùng chung hàm với Backend) | `experiments/results/compare_<batch>.json` | P0 |
| FR-C15 | Oracle box trên test vàng (chỉ đo, trong thẻ điểm) | `oracle_box.json` | P1 |
| FR-C16 | Đường công sức – sai sót, rule vs learned, trên `gold_report` | `effort_curve.json` | P1 |
| FR-C17 | Kho phản hồi: AI vs nhãn cuối → `kept/edited/deleted/added` | `feedback_<batch>.jsonl` | P1 |
| FR-C18 | Fine-tune YOLO-World trên Kaggle (train; nhãn đã sửa chỉ là box, gộp khi có export Pilot – bản demo có thể chỉ dùng train). Prompt lớp giống v0 ("person") để v0/v1 chỉ khác trọng số | `models/finetuned/v1.pt` | P1 |
| FR-C19 | v0 vs v1 trên `gold_report`; `active` = v1 chỉ khi mIoU tăng | `gold_v0_v1.json` | P1 |
| FR-C20 | Tìm lại vật bị bỏ sót (conf 0.08, tăng sáng ảnh đêm, `source=recovered`) | Đếm object tìm thêm | P2 |

### 5.3 Hợp đồng dữ liệu H1 – `CONTRACT_VERSION = "1.2.0"` (✅ đã có trong code)

1.2.0 (07/12) chỉ THÊM tham số tùy chọn `segment(..., sam_version="v0")`: "v0" = SAM2 gốc, "v1"… = decoder đã fine-tune (`models/finetuned/sam_<v>/sam2.1_t.pt`). Gọi như cũ vẫn chạy.

| Kiểu | Trường |
|---|---|
| `Box` | `label`, `bbox [x,y,w,h]`, `score`, `flag` (`ok\|suspect`), `source` (`detected\|recovered`) |
| `MaskResult` | `label`, `bbox`, `mask {size,counts}`, `sam_score`, `box_mask_iou`, `prompt`, `score`, `flag`, `source`, `p_wrong` (float hoặc `null` trước Cổng C) |
| `ImageQC` | `image_id` (= **tên file ảnh**), `risk`, `score`, `objects`, `reasons`, `in_review_sample`, `qc_mode` (`learned\|rule`), `night` |
| `ValidationResult` | `valid: list[path]`, `invalid: [{path, reason}]` |
| `AnnotStats` | `cvat_job_id`, `frame`, `annotator`, `seconds`, `clicks`, `objects` |
| `EvalResult` | `miou`, `per_class {lớp: iou}` |

**Enum:**
- `INVALID_REASONS` = `not_found, corrupt, wrong_format, wrong_size, blurry, test_leak`.
- `QC_REASONS` = `no_objects, suspect_box, low_sam_score, low_box_mask_iou, small_object, night, rider_by_rule, recovered`.
- `RISKS` = `red, yellow, green`.
- `SPLITS` = `experiment, gold_calib, gold_report, train`.

**Quy ước:**
- bbox là pixel, gốc trên-trái.
- `image_size = (height, width)`.
- Mask dạng COCO RLE nén.
- Điểm số trong khoảng 0..1, thời gian tính bằng giây.
- Tên lớp viết thường, đúng 8 tên: `pedestrian, rider, car, truck, bus, train, motorcycle, bicycle`.

`types.to_dict()` chuyển sang JSON.

### 5.4 File kết quả Pipeline → `experiments/results/` (Backend trả qua #17, Frontend vẽ)

Mọi file có `generated_at` (ISO 8601) và `model_version`. Tên hợp lệ cho #17: `qc_by_risk`, `effort_curve`, `oracle_box`, `gold_v0_v1`, `qc_calibration`.

```json
// qc_by_risk.json – mIoU mask AI (trước khi sửa) theo màu, batch thí nghiệm
{"generated_at":"2026-12-10T10:00:00Z","model_version":"v0","qc_model":"qc-1","batch":"exp01",
 "red":{"miou":0.52,"images":12},"yellow":{"miou":0.71,"images":20},"green":{"miou":0.86,"images":16}}
```
```json
// effort_curve.json – trên gold_report; mỗi điểm: % object người xem, % lỗi lọt; ~10 điểm mỗi đường
{"generated_at":"…","model_version":"v0","split":"gold_report",
 "rule":[{"review_pct":0,"leak_pct":31.0},{"review_pct":10,"leak_pct":24.5},{"review_pct":100,"leak_pct":0}],
 "learned":[{"review_pct":0,"leak_pct":31.0},{"review_pct":10,"leak_pct":15.2},{"review_pct":100,"leak_pct":0}]}
```
```json
// oracle_box.json – trên test vàng
{"generated_at":"…","model_version":"v0","split":"gold_report","pipeline_miou":0.61,"oracle_miou":0.83,
 "per_class":{"car":{"pipeline":0.70,"oracle":0.90},"rider":{"pipeline":0.35,"oracle":0.62}}}
```
```json
// gold_v0_v1.json – trên gold_report; "v1" = null khi chưa fine-tune
{"generated_at":"…","model_version":"v1","split":"gold_report",
 "v0":{"miou":0.58,"per_class":{"car":0.71}},"v1":{"miou":0.63,"per_class":{"car":0.75}},"active":"v1"}
```
```json
// qc_calibration.json
{"generated_at":"…","model_version":"v0","qc_model":"qc-1","split":"seed","objects":812,
 "auc_cv":0.79,"red_below":0.524,"green_from":0.643,"features":["box_mask_iou","sam_score","log_area","suspect"]}
```

### 5.5 Script Pipeline (chạy từ `pipeline/`)

| Script | Việc |
|---|---|
| `p1_download_models.py`, `p1_prepare_data.py` | Tải model v0; BDD100K → COCO; chia 4 split |
| `p2_run_pipeline.py` | Chạy pipeline trên N ảnh, ghi `data/outputs/scripts/p2/` |
| `p3_export_cvat.py` | Xuất COCO + overlay cho batch (dự phòng làm tay) |
| `p4_measure.py` | mIoU, log CVAT, oracle box, `compare_<batch>.json` |
| `p5_qc_and_train.py` | Train model chấm nhãn, `qc_by_risk`, `effort_curve`, kho phản hồi |
| `notebooks/finetune_kaggle.ipynb` | Fine-tune + v0 vs v1 |

---

## 6. Backend

### 6.1 Yêu cầu chức năng

| Mã | Yêu cầu | Mức |
|---|---|---|
| FR-B01 | Tạo batch từ `split` (ảnh lấy theo `config.SPLIT_IMAGE_DIRS`) **hoặc** `image_dir` (thư mục trên máy chạy Backend, `*.jpg/*.png`). Gọi `validate_images(forbidden_names=ảnh test vàng)` (trừ batch từ `gold_calib`/`gold_report`). Lưu `images.valid/invalid_reason` | P0 |
| FR-B02 | Chạy AI ở nền (`BackgroundTasks`/thread), mỗi ảnh hợp lệ chưa có `risk`: `detect` → `qc_boxes` → `segment` → `qc_masks` → `render_overlay`; cập nhật `progress_done` sau mỗi ảnh; xử lý lỗi theo mục 4.2 | P0 |
| FR-B03 | Lưu `predictions` (1 dòng/`MaskResult`) và `images.risk/qc_score/qc_mode/reasons/in_review_sample/night/overlay_path` | P0 |
| FR-B04 | Endpoint #7–#9 theo mục 6.3 | P0 |
| FR-B05 | **Đẩy lên CVAT** (#11): chia nửa H1/H2, gọi `to_coco`, tạo task theo mục 8.2 qua `cvat-sdk==2.76.0`, upload ảnh đúng thứ tự frame, import COCO vào task Pilot, gán annotator, lưu `cvat_tasks` + `task_frames` | P0 |
| FR-B06 | Dự phòng (#12): admin tự tạo task, nhập `cvat_task_id`; Backend đọc job qua API, ghép frame theo **tên ảnh** | P0 |
| FR-B07 | **Lấy kết quả** (#13): mỗi task export COCO 1.0 + log sự kiện → `data/cvat_exports/<batch_id>/<kind>/` | P0 |
| FR-B08 | Dự phòng (#14): upload file từng task | P0 |
| FR-B09 | **Đo** (#15) theo mục 9.1; ghi `eval_results` (ghi đè theo `batch_id, branch`), `annot_stats` (xóa rồi ghi theo batch) | P0 |
| FR-B10 | #10: link `{CVAT_URL}/tasks/{task}/jobs/{job}?frame={n}` | P0 |
| FR-B11 | #17: trả `experiments/results/{name}.json`; không có → 404 | P1 |
| FR-B12 | Đọc stage/state job CVAT khi gọi #4 (cache 30 giây) | P1 |
| FR-B13 | #18 `/models`, #19 `/meta` | #19 P0 · #18 P2 |

### 6.2 Quy tắc kỹ thuật
- FastAPI, Python 3.12. Cài Pipeline bằng `pip install -e ../pipeline` (từ B-08 chạy thật: `pip install -e "../pipeline[ai]"`). Chỉ import `from m26pipeline import ...`.
- `.env` ở **gốc repo**; Backend đọc `../.env` (tính từ `backend/`). Đường dẫn tương đối trong `.env` tính từ gốc repo.
- PostgreSQL 16 qua `docker-compose.yml` ở gốc repo: service **`db`**, image `postgres:16`, user/mật khẩu/db `m26/m26/m26`, cổng 5432, volume tên `m26_pg`. Khớp `DATABASE_URL` mặc định trong `.env.example`.
- Bảng tạo bằng `backend/app/db/schema.sql` chạy khi khởi động (`CREATE TABLE IF NOT EXISTS`). **Không Alembic.** Đổi bảng → sửa `schema.sql` + SRS 6.5.
- **Chỉ Backend ghi DB.** Token CVAT chỉ đọc từ `.env`, không log, không lưu DB.
- Phục vụ ảnh overlay từ `data/outputs/` (sinh khi chạy AI, không sinh khi xem).
- CORS lấy từ `CORS_ORIGINS` (phân tách bằng dấu phẩy).
- #11, #13, #15 chạy **đồng bộ** (có thể 1–3 phút), trả **200** + batch như #4. Frontend chờ, timeout 10 phút.

### 6.3 Danh sách API – hợp đồng H2

Gốc `VITE_API_URL` (mặc định `http://localhost:8000`). JSON `snake_case`, thời gian ISO 8601 UTC. Tài liệu tự sinh `/docs`.

**Mã lỗi chung:**

| Mã HTTP | Khi nào |
|---|---|
| 400 | Dữ liệu vào sai, ví dụ thư mục không tồn tại hoặc rỗng, split lạ |
| 404 | Không có tài nguyên, hoặc file kết quả chưa có |
| 409 | Sai trạng thái batch |
| 422 | Batch không có GT để đo, hoặc lỗi kiểm tra dữ liệu của FastAPI (trường `detail` là **mảng**) |
| 502 | CVAT lỗi |

Ngoài lỗi 422 của FastAPI, `detail` luôn là **chuỗi tiếng Việt** hiển thị được cho người dùng.

| # | Method · Path | Việc | Trạng thái cần | Trả | File mẫu |
|---|---|---|---|---|---|
| 1 | `GET /health` | tình trạng | – | 200 | `01-health.json` |
| 2 | `POST /batches` | tạo + Cổng A | – | **201** batch | `02-batch-create.request.json`, `02-batch-create.json` |
| 3 | `GET /batches` | danh sách, mới nhất trước, **không phân trang** | – | 200 | `03-batches.json` |
| 4 | `GET /batches/{id}` | chi tiết | – | 200 | `04-batch-ai_running.json`, `04-batch-in_cvat.json` |
| 5 | `GET /batches/{id}/invalid` | ảnh bị loại | – | 200 | `05-invalid.json` |
| 6 | `POST /batches/{id}/run` | chạy AI ở nền | `validated`,`failed` | **202** `{id,status}` | `06-run.json` |
| 7 | `GET /batches/{id}/images` | danh sách ảnh | ≥ `ai_done` | 200 | `07-images-red.json` |
| 8 | `GET /images/{id}` | chi tiết ảnh | ≥ `ai_done` | 200 | `08-image.json` |
| 9 | `GET /images/{id}/overlay` | PNG | ≥ `ai_done` | 200 `image/png` | (ảnh) |
| 10 | `GET /images/{id}/cvat-url?branch=pilot\|baseline` | link | ≥ `in_cvat` | 200 `{url}`; 404 nếu ảnh không có trong task nhánh đó | `10-cvat-url.json` |
| 11 | `POST /batches/{id}/cvat/push` | tạo task + import | `ai_done` | 200 batch | `11-push.request.json` |
| 12 | `PUT /batches/{id}/cvat/tasks` | nhập task tay | `ai_done` | 200 batch | `12-tasks.request.json` |
| 13 | `POST /batches/{id}/cvat/pull` | export + log | `in_cvat`… | 200 batch | – |
| 14 | `POST /batches/{id}/cvat/upload` | upload tay 1 task | `in_cvat`… | 200 batch | `14-upload.md` |
| 15 | `POST /batches/{id}/measure` | đo | `results_pulled`,`measured` | 200 batch | – |
| 16 | `GET /metrics/compare?batch_id=` | so sánh | `measured` (khác → 409) | 200 | `16-compare.json` |
| 17 | `GET /experiments/{name}` | file kết quả Pipeline | – | 200 / 404 | `17-qc_by_risk.json` … (mục 5.4) |
| 18 | `GET /models` | phiên bản model | – | 200 | `18-models.json` |
| 19 | `GET /meta` | danh mục dùng chung | – | 200 | `19-meta.json` |

**Tham số #7:** `risk=red|yellow|green` (bỏ trống = tất cả) · `sample=true|false` (bỏ trống = tất cả) · `page` từ 1 · `size` mặc định 24, tối đa 100 · sắp `qc_score` tăng dần (rủi ro nhất trước). Ảnh lỗi (`error`) không có trong danh sách.

### 6.4 JSON mẫu (số giả, để dựng giao diện)

`#1 GET /health`
```json
{"status":"ok","contract_version":"1.1.0","cvat_reachable":true,"db":"ok"}
```

`#2 POST /batches` – request (chọn **một** trong hai)
```json
{"name":"exp01","split":"experiment"}
```
```json
{"name":"anh-dem-01","image_dir":"D:/data/anh-dem"}
```
Response 201 = dạng #4 với `status:"validated"`.

`#3 GET /batches`
```json
[{"id":3,"name":"exp01","status":"measured","split":"experiment","image_count":50,"valid_count":48,
  "risk_counts":{"red":12,"yellow":20,"green":16},"created_at":"2026-12-08T09:00:00Z","measured_at":"2026-12-11T15:00:00Z"}]
```

`#4 GET /batches/{id}`
```json
{
  "id": 3, "name": "exp01", "status": "in_cvat", "split": "experiment", "image_dir": "D:/…/10k/val",
  "image_count": 50, "valid_count": 48, "invalid_count": 2, "error_count": 0,
  "progress": {"done": 48, "total": 48},
  "risk_counts": {"red": 12, "yellow": 20, "green": 16},
  "sample_counts": {"red": 12, "yellow": 4, "green": 1},
  "model_version": "v0", "qc_model": "qc-1",
  "thresholds": {"red_below": 0.524, "green_from": 0.643, "sample_yellow": 0.2, "sample_green": 0.05},
  "error": null,
  "cvat_tasks": [
    {"kind": "pilot_h1", "cvat_task_id": 141, "url": "https://cvat.edufun.ai/tasks/141", "frames": 16,
     "has_annotations": false, "has_events": false,
     "jobs": [{"id": 301, "assignee": "annotator_b", "stage": "annotation", "state": "in progress"}]}
  ],
  "created_at": "2026-12-08T09:00:00Z", "measured_at": null
}
```
Khi `ai_running`: `progress.done < progress.total`, `cvat_tasks: []`. `progress.total` = số ảnh hợp lệ.

`#5 GET /batches/{id}/invalid`
```json
[{"file_name":"x1.jpg","reason":"blurry"},{"file_name":"b2c.jpg","reason":"test_leak"}]
```

`#6 POST /batches/{id}/run` → 202
```json
{"id":3,"status":"ai_running"}
```

`#7 GET /batches/{id}/images?risk=red`
```json
{"total":12,"page":1,"size":24,"items":[
 {"id":501,"file_name":"b1c66a42-6f7d68ca.jpg","risk":"red","qc_score":0.31,"qc_mode":"learned",
  "reasons":["suspect_box","low_box_mask_iou"],"object_count":9,"night":false,"half":"h1",
  "in_review_sample":true,"overlay_url":"/images/501/overlay"}]}
```

`#8 GET /images/{id}` = một item của #7 cộng thêm:
```json
{"batch_id":3,"width":1280,"height":720,
 "objects":[{"id":9001,"label":"rider","bbox":[412,300,38,90],"score":0.42,"flag":"suspect","source":"detected",
             "sam_score":0.88,"box_mask_iou":0.61,"p_wrong":0.69}],
 "cvat":{"pilot":{"task_id":141,"job_id":301,"frame":0},"baseline":{"task_id":143,"job_id":303,"frame":5}}}
```
`cvat` = `null` khi batch chưa `in_cvat`; `cvat.pilot` = `null` với ảnh Xanh (không nằm trong task Pilot).

`#10` → `{"url":"https://cvat.edufun.ai/tasks/141/jobs/301?frame=0"}`

`#11 POST /batches/{id}/cvat/push` – request (mọi trường tùy chọn: username CVAT để gán job)
```json
{"annotator_a":"an.nguyen","annotator_b":"binh.tran","reviewer":"leader"}
```

`#12 PUT /batches/{id}/cvat/tasks` – request (gửi **đủ các kind cần tạo** trong một lần)
```json
[{"kind":"pilot_h1","cvat_task_id":141},{"kind":"pilot_h2","cvat_task_id":142},
 {"kind":"baseline_h1","cvat_task_id":143},{"kind":"baseline_h2","cvat_task_id":144},
 {"kind":"review_green","cvat_task_id":145}]
```

`#14 POST /batches/{id}/cvat/upload` – `multipart/form-data`, **mỗi request một task**:
- `kind`: một trong mục 8.2.
- `annotations`: file `.zip` hoặc `.json`, xuất bằng *Export task dataset → COCO 1.0* trên CVAT.
- `events`: file log (`.csv` hoặc `.json`, định dạng chốt ở A-03).
- Mỗi file tối đa 200 MB.

Gửi được 1 hoặc cả 2 file. Khi mọi task đều có cả 2 file thì batch chuyển sang `results_pulled`.

`#16 GET /metrics/compare?batch_id=3`
```json
{
  "batch_id": 3, "model_version": "v0", "qc_model": "qc-1", "measured_at": "2026-12-11T15:00:00Z",
  "branches": {
    "baseline": {"miou": 0.71, "clicks_per_object": 24.5, "seconds_per_object": 41.2, "objects": 380, "annotators": ["an.nguyen","binh.tran"]},
    "pilot":    {"miou": 0.74, "clicks_per_object": 6.1,  "seconds_per_object": 12.3, "objects": 392, "annotators": ["an.nguyen","binh.tran"],
                 "review_seconds_per_object": 2.5}
  },
  "time_saved_pct": 64.1,
  "pilot_by_risk": {
    "red":    {"seconds_per_object": 22.0, "clicks_per_object": 11.2, "objects": 120},
    "yellow": {"seconds_per_object": 9.5,  "clicks_per_object": 4.0,  "objects": 160},
    "green":  {"seconds_per_object": 0.0,  "clicks_per_object": 0.0,  "objects": 112}
  },
  "per_class": {"car": {"baseline": 0.80, "pilot": 0.82}, "rider": {"baseline": 0.55, "pilot": 0.58}}
}
```
`per_class` chỉ có lớp xuất hiện trong GT của batch.

`#18 GET /models`
```json
[{"name":"v0","kind":"detector","active":true,"metrics":{"gold_report_miou":0.58}},
 {"name":"qc-1","kind":"qc","active":true,"metrics":{"auc_cv":0.81}}]
```

`#19 GET /meta`
```json
{
  "classes": [{"name":"pedestrian","color":"#e6194b"},{"name":"rider","color":"#f58231"},{"name":"car","color":"#4363d8"},
              {"name":"truck","color":"#911eb4"},{"name":"bus","color":"#ffe119"},{"name":"train","color":"#46f0f0"},
              {"name":"motorcycle","color":"#f032e6"},{"name":"bicycle","color":"#3cb44b"}],
  "splits": ["experiment","gold_calib","gold_report","train"],
  "risks": ["red","yellow","green"],
  "batch_statuses": ["created","validated","ai_running","ai_done","in_cvat","results_pulled","measured","failed"],
  "invalid_reasons": ["not_found","corrupt","wrong_format","wrong_size","blurry","test_leak"],
  "qc_reasons": ["no_objects","suspect_box","low_sam_score","low_box_mask_iou","small_object","night","rider_by_rule","recovered"],
  "task_kinds": ["pilot_h1","pilot_h2","baseline_h1","baseline_h2","review_green"],
  "thresholds": {"red_below":0.524,"green_from":0.643,"sample_yellow":0.2,"sample_green":0.05},
  "page_size": 24, "cvat_url": "https://cvat.edufun.ai", "contract_version": "1.1.0"
}
```

### 6.5 PostgreSQL – bảng (`backend/app/db/schema.sql`)

| Bảng | Cột |
|---|---|
| `batches` | `id serial pk`, `name text`, `split text null`, `image_dir text`, `status text`, `model_version text`, `qc_model text null`, `thresholds jsonb`, `progress_done int`, `progress_total int`, `error text null`, `created_at timestamptz`, `measured_at timestamptz null` |
| `images` | `id serial pk`, `batch_id fk`, `file_name text`, `path text`, `width int`, `height int`, `valid bool`, `invalid_reason text null`, `error text null`, `risk text null`, `qc_score real null`, `qc_mode text null`, `reasons jsonb`, `night bool`, `in_review_sample bool`, `half text null` (`h1\|h2`), `overlay_path text null` · **unique** `(batch_id, file_name)` |
| `predictions` | `id serial pk`, `image_id fk`, `label text`, `bbox jsonb`, `mask_rle jsonb`, `score real`, `flag text`, `source text`, `sam_score real`, `box_mask_iou real`, `p_wrong real null` |
| `cvat_tasks` | `id serial pk`, `batch_id fk`, `kind text`, `cvat_task_id int`, `job_ids jsonb`, `url text`, `export_path text null`, `events_path text null` · **unique** `(batch_id, kind)` |
| `task_frames` | `batch_id fk`, `kind text`, `frame int`, `image_id fk` · **pk** `(batch_id, kind, frame)` |
| `annot_stats` | `id serial pk`, `batch_id fk`, `branch text` (`pilot\|baseline\|review`), `kind text`, `cvat_job_id int`, `image_id fk null`, `frame int`, `annotator text`, `seconds real`, `clicks int`, `objects int`, `created_at timestamptz` |
| `eval_results` | `id serial pk`, `batch_id fk`, `branch text`, `model_version text`, `miou real`, `per_class jsonb`, `created_at timestamptz` · **unique** `(batch_id, branch)` |
| `model_versions` | `id serial pk`, `name text unique`, `kind text` (`detector\|qc`), `path text`, `metrics jsonb`, `active bool` |

Khi khởi động, nếu bảng `model_versions` còn rỗng thì Backend ghi sẵn 2 dòng:
- `v0` (`detector`, active).
- `qc-1` (`qc`), chỉ active nếu file `models/qc/qc-1.joblib` tồn tại. Không có file thì `qc_model = null`, Cổng C chạy chế độ rule.

### 6.6 Khi Pipeline chưa xong (chế độ giả)
`M26_FAKE_PIPELINE=1`: **chỉ khi** một hàm báo `NotImplementedError` thì `services/pipeline.py` thay bằng kết quả giả. Hàm đã làm xong thì luôn chạy thật. Dữ liệu giả như sau:
- `detect`: 3–8 box ngẫu nhiên, seed theo tên ảnh.
- `segment`: mask hình chữ nhật trong box, mã hóa bằng `mask_to_rle_string`.
- `qc_masks`: rủi ro theo băm tên ảnh, tỉ lệ khoảng 25% Đỏ, 40% Vàng, 35% Xanh.
- `render_overlay`: ảnh gốc thu nhỏ, vẽ viền box bằng Pillow.
- `compute_miou` và `parse_cvat_logs`: số giả cố định.

Đặt `M26_FAKE_PIPELINE=0` thì không dùng dữ liệu giả nữa: hàm nào chưa xong sẽ báo lỗi luôn.

### 6.7 Thư mục `backend/` (Backend tự chi tiết)
```
backend/
├── app/main.py · app/config.py (đọc ../.env)
├── app/db/schema.sql · app/db/session.py
├── app/routers/   batches.py · images.py · cvat.py · metrics.py · experiments.py · meta.py
├── app/services/  pipeline.py (gọi m26pipeline + chế độ giả) · cvat_client.py · storage.py
├── api-examples/  file mẫu theo bảng 6.3 (hợp đồng H2)
└── tests/         fixtures/ (tối đa 5 ảnh BDD100K nhỏ để test)
```

---

## 7. Frontend

### 7.1 Quy tắc
- React + Vite + TypeScript. Gợi ý: Tailwind, TanStack Query, Recharts. Giao diện tiếng Việt, Chrome bản mới, màn hình ≥ 1280 px.
- Chỉ gọi API Backend, không gọi CVAT. **Không làm công cụ vẽ/sửa mask.**
- `.env` ở **gốc repo**; `vite.config.ts` đặt `envDir: '..'`. Biến: `VITE_API_URL`, `VITE_USE_MOCK`.
- Ảnh overlay: `VITE_API_URL + overlay_url`. Khi mock: hiện ô xám kèm tên file.
- **Mock** (`VITE_USE_MOCK=1`): đọc `src/mocks/` (copy từ `backend/api-examples/`). Các thao tác ghi (tạo, chạy AI, push, pull, đo) **giả lập đổi trạng thái trong bộ nhớ**, ví dụ chạy AI thì `progress` tăng dần qua mỗi lần hỏi lại. Có thể dùng MSW.
- Danh mục (lớp + màu, split, enum, ngưỡng, `page_size`) lấy từ `GET /meta` (#19), **không viết cứng**. Nhãn tiếng Việt hiển thị do Frontend giữ (mục 7.4).
- Lỗi: hiện `detail` (chuỗi). Nếu `detail` là mảng (lỗi 422 của FastAPI) thì hiện "Dữ liệu gửi lên không hợp lệ". Lỗi 502 hiện "CVAT đang lỗi, thử lại hoặc dùng cách làm tay".

### 7.2 Hiển thị số và màu

| Thứ | Quy ước |
|---|---|
| mIoU, `qc_score`, `p_wrong` | 2 chữ số thập phân, dấu phẩy: `0,74` |
| Giây/object | 1 chữ số: `41,2 giây` |
| Phần trăm (`time_saved_pct`, `review_pct`, `leak_pct`) | Đã là %, 1 chữ số: `64,1%` |
| Clicks/object | 1 chữ số |
| Thời gian | Đổi sang giờ Việt Nam, dạng `08/12 16:00` |
| Màu rủi ro | Đỏ `#dc2626`, Vàng `#d97706`, Xanh `#16a34a`, **luôn kèm chữ** (ví dụ huy hiệu "Đỏ") vì màu lớp trong overlay có thể trùng |
| Màu lớp | Lấy từ `/meta.classes[].color` (chú thích dưới overlay) |

### 7.3 Trang và yêu cầu

| Mã | Trang | Yêu cầu | Mức |
|---|---|---|---|
| FR-F01 | Khung chung | Thanh điều hướng 3 trang; client API; trạng thái tải/rỗng/lỗi dùng chung; tải `/meta` một lần | P0 |
| FR-F02 | Batch – danh sách | Bảng: tên, trạng thái (nhãn màu mục 7.4), số hợp lệ/tổng, Đỏ/Vàng/Xanh, ngày tạo; nút Tạo batch | P0 |
| FR-F03 | Batch – tạo | Form: tên + **chọn split** (từ `/meta.splits`) **hoặc** nhập thư mục trên máy chạy Backend (ví dụ `D:/data/anh-dem`). Sau khi tạo: số hợp lệ/bị loại + bảng lý do (#5) | P0 |
| FR-F04 | Batch – chi tiết | Thanh 6 bước (bảng 7.5); nút chính + link "Làm tay"; bước chạy AI hỏi lại #4 mỗi 3 giây; bước push/pull/đo hiện "đang xử lý" tới khi API trả | P0 |
| FR-F05 | Batch – chi tiết | Bảng task CVAT: loại (nhãn VN), số frame, người làm, stage/state (nhãn theo 8.4), đã có file export/log, link mở CVAT ↗ | P0 (stage/state P1) |
| FR-F06 | Phân loại | 3 tab Đỏ / Vàng / Xanh có số đếm (`risk_counts`); công tắc "chỉ mẫu duyệt" (`sample=true`, số đếm lấy `sample_counts`); lưới overlay theo `page_size` | P0 |
| FR-F07 | Phân loại | Bấm ảnh → khung chi tiết (#8): overlay lớn + chú thích màu lớp, điểm QC, chế độ QC, lý do (nhãn VN), bảng object (lớp, score, `p_wrong`, cờ, nguồn); nút "Mở trong CVAT ↗" Pilot / Baseline (#10), ẩn khi `cvat` hoặc nhánh đó là `null` | P0 |
| FR-F08 | So sánh ★ | Chọn batch đã `measured`. 4 thẻ: mIoU, clicks/object, giây/object (Baseline vs Pilot), **time saved %**; biểu đồ cột nhóm; bảng mIoU theo lớp; thời gian Pilot theo màu; dòng nhỏ "thời gian duyệt" | P0 |
| FR-F09 | So sánh | Biểu đồ mIoU mask AI theo màu (#17 `qc_by_risk`) | P0 |
| FR-F10 | So sánh | Đường công sức – sai sót (2 đường), bảng v0 vs v1, oracle box. 404 → "Chưa có số liệu" | P1 |
| FR-F11 | Tổng quan | Thẻ số của batch có `measured_at` mới nhất (#3) + link 3 trang | P2 |

### 7.4 Nhãn tiếng Việt (Frontend giữ trong `src/labels.ts`)

| Nhóm | Mã → nhãn |
|---|---|
| Trạng thái batch | `created` Mới tạo · `validated` Đã kiểm tra · `ai_running` Đang chạy AI · `ai_done` AI xong · `in_cvat` Đang gán nhãn · `results_pulled` Đã lấy kết quả · `measured` Đã đo · `failed` Lỗi |
| Rủi ro | `red` Đỏ · `yellow` Vàng · `green` Xanh |
| Lý do loại ảnh | `not_found` Không tìm thấy · `corrupt` File hỏng · `wrong_format` Sai định dạng · `wrong_size` Ảnh quá nhỏ · `blurry` Ảnh mờ · `test_leak` Thuộc test vàng |
| Lý do QC | `no_objects` Không có vật thể · `suspect_box` Box đáng ngờ · `low_sam_score` SAM2 kém tự tin · `low_box_mask_iou` Mask lệch box · `small_object` Vật nhỏ · `night` Ảnh đêm · `rider_by_rule` Đổi thành rider · `recovered` Vật tìm lại |
| Loại task | `pilot_h1` Pilot – nửa 1 · `pilot_h2` Pilot – nửa 2 · `baseline_h1` Baseline – nửa 1 · `baseline_h2` Baseline – nửa 2 · `review_green` Duyệt mẫu Xanh |
| Split | `experiment` Thí nghiệm · `gold_calib` Test vàng (1) · `gold_report` Test vàng (2) · `train` Seed (train) |
| Chế độ QC / nguồn / cờ | `learned` Học máy · `rule` Luật · `detected` Phát hiện · `recovered` Tìm lại · `suspect` Đáng ngờ |

### 7.5 Thanh 6 bước

| Bước | Sáng khi trạng thái là | Nút chính → endpoint | "Làm tay" |
|---|---|---|---|
| 1. Kiểm tra ảnh | `validated` trở đi | (đã chạy lúc tạo) | – |
| 2. Chạy AI | `validated`, `ai_running`, `failed` | Chạy AI → #6 (lỗi: Chạy lại) | – |
| 3. Lên CVAT | `ai_done` | Đẩy lên CVAT → #11 (form username tùy chọn) | Form nhập id task theo từng kind → #12 |
| 4. Gán nhãn & duyệt | `in_cvat` | (làm trên CVAT) – hiện bảng task + stage/state | – |
| 5. Lấy kết quả | `in_cvat`, `results_pulled`, `measured` | Lấy kết quả → #13 | Form upload theo từng kind → #14 |
| 6. Đo | `results_pulled`, `measured` | Đo → #15 → mở trang So sánh | – |

---

## 8. CVAT – hợp đồng H3

### 8.1 Máy chủ
- `cvat.edufun.ai` tự host, **phiên bản 2.76.0** (kiểm tra 2026-12-06 qua `GET /api/server/about`). Backend dùng **`cvat-sdk==2.76.0`**. Admin nâng cấp server → sửa dòng này + `backend/requirements.txt` cùng lúc.
- Project `M26` tạo sẵn với nhãn `cvat/labels.json` (kiểu **`any`**). Id project để trong `.env`: `CVAT_PROJECT_ID`.
- Token: mỗi người tự tạo Personal Access Token, điền `CVAT_TOKEN` trong `.env`. Không gửi qua chat, không commit.
- SAM2 trong CVAT qua Nuclio (FR-V01, P1). Log sự kiện export được (FR-V02, **P0, kiểm tra ngày 3 – việc A-03**).

### 8.2 Task mỗi batch (tạo bởi #11 hoặc tay)
**Chia nửa:** sắp ảnh hợp lệ theo `qc_score` tăng dần, gán lần lượt H1, H2, H1, H2…, lưu vào `images.half`. Hai nửa có tỉ lệ rủi ro gần bằng nhau.

| Kind | Tên task | Ảnh (thứ tự frame) | Nhãn gợi ý | Gán cho |
|---|---|---|---|---|
| `pilot_h1` | `<batch>_pilot_h1` | Ảnh **Đỏ + Vàng** của H1, `qc_score` tăng dần | COCO từ AI | Annotator B |
| `pilot_h2` | `<batch>_pilot_h2` | Ảnh Đỏ + Vàng của H2, `qc_score` tăng dần | COCO từ AI | Annotator A |
| `baseline_h1` | `<batch>_baseline_h1` | **Mọi** ảnh hợp lệ của H1, theo tên file | Không | Annotator A |
| `baseline_h2` | `<batch>_baseline_h2` | Mọi ảnh hợp lệ của H2, theo tên file | Không | Annotator B |
| `review_green` | `<batch>_review_green` | Ảnh **Xanh có `in_review_sample`** (cả 2 nửa) | COCO từ AI | Người duyệt |

- **Ảnh Xanh tự nhận:** không nằm trong task Pilot, thời gian người = 0, nhãn cuối = mask AI.
- Có ảnh Xanh mà mẫu 5% rơi vào 0 ảnh → lấy 1 ảnh Xanh có băm tên nhỏ nhất (`_unit_hash`, vẫn xác định) để `review_green` không rỗng.
- Tạo task: chọn **Sorting method = Predefined** và upload ảnh đúng thứ tự trong `tasks/<kind>.txt`.
- Task không có ảnh nào thì **không tạo**. Batch chuyển `in_cvat` khi mọi task cần tạo đã có.
- Mỗi task đúng **1 job** (segment size = số frame). Upload ảnh từ máy chạy Backend qua `cvat-sdk`, **đúng thứ tự frame**. `file_name` trong COCO = tên ảnh. Ghi `task_frames`.
- Import/export: **COCO 1.0**, mask RLE.
- Annotator Baseline **không dùng** công cụ AI. Pipeline kiểm tra sự kiện AI tool trong log và loại job vi phạm khỏi số liệu.

### 8.3 Cổng D – duyệt
- Người duyệt mở job Pilot đã nộp (stage `validation`), xem **mọi ảnh Đỏ** và ảnh Vàng có `in_review_sample`. Trên web, công tắc "chỉ mẫu duyệt" cho danh sách ảnh cần xem.
- Mở task `review_green`, xem từng ảnh. Ảnh sai thì tạo **Issue** trên frame đó.
- **Ảnh đạt** khi mọi object có IoU so với nhãn đúng ≥ 0.9 (vật nhỏ < 32×32 px hoặc bị che: ≥ 0.8) và không thiếu object rõ ràng.
- **Job đạt** thì chuyển `acceptance / completed`. Job không đạt thì chuyển `validation / rejected`, annotator sửa lại.
- **Lỗi Xanh** = số ảnh có Issue ÷ số ảnh trong `review_green`. Nếu lớn hơn 5% thì báo cáo ghi **đề xuất siết ngưỡng Xanh** (không tự đổi ngưỡng).
- Thời gian người duyệt tính riêng (nhánh `review`).

### 8.4 Map trạng thái job (Backend trả `stage/state`, Frontend hiển thị nhãn)

| Nhãn hiển thị | stage | state |
|---|---|---|
| Chưa làm | annotation | new |
| Đang sửa | annotation | in progress |
| Đã nộp, chờ duyệt | validation | new |
| Đang duyệt | validation | in progress |
| Bị trả lại | validation | rejected |
| Đã duyệt | acceptance | completed |

### 8.5 Log sự kiện
Backend lấy log của từng task qua API events của CVAT 2.76 (cách gọi chính xác Backend xác minh cùng admin ở A-03, ghi vào `backend/README.md`). Nếu API không dùng được thì admin export log từ giao diện CVAT rồi upload qua #14. Định dạng file log mà `parse_cvat_logs` nhận được Pipeline chốt sau A-03 và ghi trong `pipeline/CHANGELOG.md`.

---

## 9. Chỉ số và thí nghiệm

### 9.1 Định nghĩa

| Chỉ số | Cách tính |
|---|---|
| mIoU | Mỗi ảnh: với mỗi lớp có trong GT hoặc dự đoán, IoU giữa **hợp các mask dự đoán** và **hợp các mask GT** của lớp đó; trung bình các lớp → mIoU ảnh; trung bình các ảnh → mIoU tập. Vùng `iscrowd` của GT (với nhãn semantic: pixel 255 "không gán nhãn", gồm cả nắp capo xe mình) **bị loại khỏi cả GT lẫn dự đoán** trước khi tính IoU – không phạt, không thưởng |
| GT | `data/processed/gt_coco_<split>.json` lọc theo ảnh của batch. Batch tạo từ `image_dir`: tra tên ảnh trong `data/processed/bdd_ins_seg_val_coco.json`; không ảnh nào có GT → **422** |
| Nhãn cuối Baseline | Export `baseline_h1` + `baseline_h2` |
| Nhãn cuối Pilot | Export `pilot_h1` + `pilot_h2` (ảnh Đỏ, Vàng) **cộng** mask AI của ảnh Xanh |
| clicks/object | Tổng click trong các job của nhánh ÷ số object trong nhãn cuối của nhánh |
| giây/object | Tổng thời gian làm việc ÷ số object. Thời gian làm việc = tổng khoảng giữa các sự kiện liên tiếp trong job, **bỏ khoảng > 60 giây** |
| `review_seconds_per_object` | Thời gian người duyệt (stage validation của job Pilot + task `review_green`) ÷ số object nhánh Pilot |
| time saved % | (1 − (giây/object Pilot + `review_seconds_per_object`) ÷ giây/object Baseline) × 100 |
| `pilot_by_risk` | Như trên nhưng chỉ tính ảnh của từng màu; Xanh = 0 giây, 0 click |
| mIoU theo màu | mIoU mask AI **trước khi sửa** trên ảnh từng màu (so GT) |
| Lỗi lọt % | Tỉ lệ object có IoU < 0.5 với GT mà không nằm trong phần người xem |

### 9.2 Quy tắc thí nghiệm (ngày 7)
- Batch tạo từ split `experiment` (50 ảnh). Backend chia H1/H2 khi đẩy lên CVAT (mục 8.2).
- **Annotator A**: `baseline_h1` trước, rồi `pilot_h2`. **Annotator B**: `pilot_h1` trước, rồi `baseline_h2`. Không ai làm một ảnh hai lần.
- Trước khi bắt đầu: cả hai làm thử 3 ảnh ngoài tập để quen CVAT (không tính).
- Cùng hướng dẫn `cvat/huong-dan-annotator.md`; ghi bất thường vào `experiments/results/notes_<batch>.md`.

---

## 10. Yêu cầu phi chức năng

| Mã | Yêu cầu |
|---|---|
| NFR-01 | Chạy trên CPU. Pipeline 50 ảnh ≤ 45 phút (YOLO-World ~0,3 s/ảnh, SAM2 ~1,8 s/box) |
| NFR-02 | Fine-tune và đánh giá test vàng chạy trên Kaggle GPU miễn phí |
| NFR-03 | Không bí mật trong repo theo **mục 11.7**; token không xuất hiện trong log |
| NFR-04 | Tắt và chạy lại Backend không mất trạng thái (PostgreSQL + `data/`); xử lý batch dở dang theo mục 4.2 |
| NFR-05 | Trang Phân loại tải 24 ảnh ≤ 2 giây (overlay sinh sẵn) |
| NFR-06 | Kết quả xác định: cùng ảnh + model + cấu hình → cùng rủi ro, cùng mẫu duyệt, cùng chia nửa |
| NFR-07 | Mọi ngưỡng trong `pipeline/configs/default.yaml`; Backend đọc qua `load_config()`, Frontend qua `/meta` |
| NFR-08 | `/health` trả `contract_version`; Backend so với `m26pipeline.CONTRACT_VERSION` lúc khởi động, lệch thì ghi cảnh báo |

---

## 11. Chia việc

Mỗi việc có **một chủ duy nhất**. "Cần trước" = việc phải xong (hoặc có mock).

### 11.1 Pipeline

| Mã | Việc | Cần trước | Đầu ra | Ngày | FR |
|---|---|---|---|---|---|
| C-01 | Môi trường, model v0 | – | `.venv`, `models/pretrained/` | 1 ✅ | – |
| C-02 | BDD100K → COCO, chia 4 split, **commit `data/splits/`** | A-01 | `data/processed/`, `data/splits/` | 1 (code ✅) | C02 |
| C-03 | Cổng A + `test_leak` | – | `validate_images` | ✅ | C01 |
| C-04 | Hợp đồng `types.py` 1.1.0, `load_config`, docstring | – | CHANGELOG 0.3.0 | ✅ | – |
| C-05 | `detect`, `qc_boxes` (+ rider), `segment`; chạy 20 ảnh | C-02 | `p2_run_pipeline.py`, giây/ảnh | 2 | C03–C05 |
| C-06 | `to_coco`, `render_overlay`; thử import tay vào CVAT | C-05, A-02 | COCO import được | 3 | C08, C09 |
| C-07 | `qc_masks` chế độ rule + mẫu duyệt + `night` | C-05 | `ImageQC` đủ trường | 3 | C06, C07 |
| C-08 | `compute_miou`, `parse_cvat_logs` (+ dự phòng) | A-03 | test với log mẫu | 4 | C10, C11 |
| C-09 | Thử 5+5 ảnh trên CVAT, `p4_measure.py` | C-06, C-08 | **đủ 3 chỉ số** | 4 | C14 |
| C-10 | Model chấm nhãn qc-1, `qc_by_risk`, oracle box | C-05, C-08 | `qc-1.joblib`, 3 JSON | 5 | C12, C13, C15 |
| C-11 | Đường công sức – sai sót | C-10 | `effort_curve.json` | 5 | C16 |
| C-12 | Notebook fine-tune Kaggle + v0 vs v1 | C-02 | `v1.pt`, `gold_v0_v1.json` | 5–6 | C18, C19 |
| C-13 | Kho phản hồi | thí nghiệm ngày 7 | `feedback_*.jsonl` | 7–8 | C17 |
| C-14 | Báo cáo cuối + slide | tất cả | `docs/report/` | 8 | – |
| C-15 | Tìm lại vật bị bỏ sót | C-05 | `source=recovered` | nếu kịp | C20 |

### 11.2 Backend

| Mã | Việc | Cần trước | Đầu ra | Ngày | FR |
|---|---|---|---|---|---|
| B-01 | `docker-compose.yml`, `schema.sql` (mục 6.5), kết nối, khởi động xử lý `ai_running` | – | DB chạy | 1 | – |
| B-02 | **`backend/api-examples/`** đủ file theo bảng 6.3 (lấy từ mục 6.4) | – | hợp đồng cho Frontend | **1** | – |
| B-03 | #1–#5, #7–#9, #19 với Pipeline giả (mục 6.6) | B-01 | API chạy | 1–2 | B01, B04, B13 |
| B-04 | #6 chạy nền, tiến độ, lỗi, chạy lại | B-03 | luồng AI trọn với Pipeline giả | 2 | B02, B03 |
| B-05 | `cvat_client.py`: #11, #12, #10; chia nửa; `task_frames` | A-02, C-06 | task trên CVAT | 3 | B05, B06, B10 |
| B-06 | #13 + #14; xác minh API log cùng admin | B-05, A-03 | file export + log | 4 | B07, B08 |
| B-07 | #15, #16 | B-06, C-08 | bảng so sánh | 4–5 | B09 |
| B-08 | Nối Pipeline thật (`pip install -e "../pipeline[ai]"`), chạy 50 ảnh | C-05, C-07 | batch thật | 5 | – |
| B-09 | #17, #18; stage/state job | – | – | 5–6 | B11–B13 |
| B-10 | Deploy demo | B-08 | URL demo | 6–7 | – |

### 11.3 Frontend

| Mã | Việc | Cần trước | Đầu ra | Ngày | FR |
|---|---|---|---|---|---|
| F-01 | Vite, khung chung, client API, mock có đổi trạng thái, `labels.ts` | mục 6.4 (không cần chờ B-02) | app chạy với mock | 1 | F01 |
| F-02 | Trang Batch: danh sách, tạo, chi tiết + 6 bước + form làm tay | F-01 | – | 2–3 | F02–F05 |
| F-03 | Trang Phân loại | F-01 | – | 3 | F06, F07 |
| F-04 | Trang So sánh | F-01 | – | 4 | F08, F09 |
| F-05 | Nối API thật | B-03, B-04 | tắt mock | 4–5 | – |
| F-06 | Biểu đồ đường công sức, v0 vs v1, oracle | B-09 | – | 5–6 | F10 |
| F-07 | Deploy demo | B-10 | – | 6–7 | – |
| F-08 | Trang Tổng quan | – | – | nếu kịp | F11 |

Chia 2 người: **FE-A**: F-02, F-03, F-05. **FE-B**: F-01, F-04, F-06, F-07.

### 11.4 Việc tay của admin (Pipeline)

| Mã | Việc | Hạn |
|---|---|---|
| A-01 | Tải BDD100K 10K (Images + Instance Segmentation) vào `data/raw/bdd100k/` | Ngày 1 |
| A-02 | Tạo project `M26` trên CVAT với `cvat/labels.json`, gửi `CVAT_PROJECT_ID`; tạo tài khoản Backend + 2 annotator | Ngày 2 |
| A-03 | **Kiểm tra export log sự kiện** trên CVAT 2.76 cùng Backend; gửi file log mẫu cho C-08 | **Ngày 3** |
| A-04 | Kiểm tra SAM2/Nuclio trong CVAT | Ngày 3 |
| A-05 | **Đặt lịch 2 annotator cho ngày 7** | Ngày 2 |
| A-06 | Gửi gói 10 ảnh mẫu cho Backend/Frontend (ngoài repo) | Sau A-01 |
| A-07 | Chốt Postgres dùng chung (server) hay mỗi người một bản | Ngày 1 |

### 11.5 Điểm bàn giao
```
Ngày 1: SRS 6.4 JSON mẫu ──► Frontend làm độc lập (B-02 copy thành file)
Ngày 1: Hợp đồng 1.1.0 ✅ ──► Backend viết schema.sql
Ngày 2: C-05 pipeline thật ──► (B-08 ngày 5 nối thật)
Ngày 3: C-06 + A-02 ──► B-05 đẩy CVAT
Ngày 3: A-03 log mẫu ──► C-08 ──► B-07 (ngày 4–5)
Ngày 5: C-10/C-11/C-12 JSON ──► B-09 #17 ──► F-06
Ngày 7: thí nghiệm thật ──► C-13, C-14
```

### 11.6 Làm việc chung (không họp)
- Mỗi người chỉ sửa thư mục của mình (mục 3.2). Cần sửa chỗ khác → nhắn chủ.
- Báo xong: nhắn nhóm `[mã việc] xong – đầu ra – ghi chú`. Pipeline ghi `pipeline/CHANGELOG.md`.
- Git (leader chốt 06/12): **không chia nhánh cố định theo người**. `main` **bị khóa** (branch protection: bắt buộc pull request + 1 duyệt, cấm force push/xóa). Mỗi PR mở từ một nhánh **ngắn hạn** `<thư-mục>/<việc>` (vd `backend/batch-api`), merge xong xóa nhánh. **Leader duyệt mọi PR**: đúng thư mục mình phụ trách, không có file cấm push (11.7), test chạy qua. Commit `type(thư-mục): mô tả`; `main` luôn chạy được.
- Câu hỏi về yêu cầu → hỏi Pipeline; quyết định mới → Pipeline cập nhật SRS.

### 11.7 ⛔ File bảo mật CẤM push lên repo

Luật cứng, không ngoại lệ. Đã chặn trong `.gitignore` (đã kiểm thử từng mẫu).

| Cấm push | Ví dụ |
|---|---|
| Biến môi trường thật | `.env`, `backend/.env`, `frontend/.env.local`, `.env.production`… (**chỉ `.env.example` được commit**) |
| Khoá / token dịch vụ | `kaggle.json`, `credentials*.json`, `service-account*.json`, token Hugging Face, Cloudflare (`.dev.vars`, `.wrangler/`), `.netrc`, `.npmrc`, `.pypirc` |
| Khoá mật mã | `*.pem`, `*.key`, `*.p12`, `id_rsa*`, `id_ed25519*` |
| Cấu hình agent/IDE cá nhân | `CLAUDE.local.md`, `.claude/settings.local.json`, `.cursor/mcp.json`, `.vscode/` |
| Dữ liệu | dump DB (`*.sql`, `*.dump`), ảnh BDD100K (`data/`, `*.zip`), model (`*.pt`, `*.onnx`, `*.joblib`), embedding (`*.npy`), `shards/`, `*.log` |

Được commit dù nằm trong mẫu bị chặn: `backend/app/db/schema.sql`, `data/splits/*.txt`, `data/README.md`, `models/README.md`, các `.gitkeep`.

Quy tắc đi kèm:
1. Cần file chứa bí mật mới → **thêm mẫu chặn vào `.gitignore` trước** khi tạo file, rồi bổ sung bảng này.
2. Trước mỗi commit chạy `git status`; không dùng `git add -f` với file bị chặn.
3. Lỡ push bí mật: **thu hồi/đổi token ngay**, báo nhóm. Xoá file ở commit sau không đủ vì lịch sử Git vẫn còn.
4. Token, mật khẩu không gửi qua chat nhóm, không ghi vào code, log, database hay tài liệu.

### 11.8 Thứ không lên repo thì lấy ở đâu

| Thứ bị chặn | Ai cần | Lấy ở đâu |
|---|---|---|
| `.env` | Mọi người | Copy `.env.example` → `.env` ở gốc repo, tự điền |
| Token CVAT | Backend, Pipeline | Tự tạo Personal Access Token trên `cvat.edufun.ai` (tài khoản do admin cấp, A-02) |
| `CVAT_PROJECT_ID` | Backend | Admin gửi (A-02) |
| `DATABASE_URL` server chung | Backend | Admin nhắn riêng (A-07); chạy local thì giữ mặc định |
| Ảnh BDD100K | Pipeline | Theo `data/README.md`. Backend/Frontend: gói 10 ảnh mẫu (A-06) |
| Danh sách split | Mọi người | **Có trong repo** (`data/splits/`, sau C-02) |
| Model v0 | Pipeline, Backend | `pipeline/scripts/p1_download_models.py` |
| `qc-1.joblib`, `v1.pt` | Backend | Link trong `models/README.md` |
| Export/log CVAT thô | Pipeline | `data/cvat_exports/` trên máy chạy Backend; **số liệu cuối ở `experiments/results/` (có commit)** |
| `CLAUDE.local.md` | Không ai | Ghi chú cách làm việc cá nhân. Quyết định của nhóm nằm trong SRS, `CLAUDE.md`, `docs/context/` |

---

## 12. Nghiệm thu và kịch bản demo

### 12.1 Bắt buộc
1. Tạo batch từ split `experiment` trên web → Chạy AI → 3 tab Đỏ/Vàng/Xanh có overlay.
2. Đẩy lên CVAT (tự động hoặc tay) → đủ các task mục 8.2; task Pilot có mask gợi ý.
3. Sau thí nghiệm: Lấy kết quả → Đo → trang So sánh đủ mIoU, clicks/object, giây/object, time saved.
4. mIoU mask AI của ảnh Đỏ thấp hơn ảnh Xanh rõ rệt.

### 12.2 Nên có
Đường công sức – sai sót · oracle box · bảng v0 vs v1 trên `gold_report`.
Time saved là **kết quả đo**, không phải cam kết. Pilot không nhanh hơn thì vẫn báo số thật và phân tích lý do.

### 12.3 Kịch bản demo (khoảng 8 phút)
1. Sơ đồ quy trình (1 phút).
2. Web: batch thí nghiệm → tab Đỏ, mở một ảnh, giải thích lý do → "Mở trong CVAT" (2 phút).
3. CVAT: task Pilot có mask, sửa thử một object bằng SAM2 (1 phút).
4. Trang So sánh: 4 thẻ số, mIoU theo màu (2 phút).
5. Vòng học: đường công sức, v0 vs v1, oracle box (1 phút).
6. Hướng mở rộng (1 phút).

---

## 13. Rủi ro

| Rủi ro | Dấu hiệu | Xử lý |
|---|---|---|
| CVAT không export được log click | A-03 ngày 3 không ra click | Dự phòng FR-C11 (đếm đỉnh polygon + số lần sửa); báo cáo ghi rõ cách đo |
| `cvat-sdk` lỗi với server | #11/#13 lỗi | Đường làm tay #12, #14 |
| BDD100K tải chậm | A-01 trễ | Pipeline dùng dữ liệu giả; Backend dùng chế độ giả |
| Pipeline CPU chậm | > 45 phút/50 ảnh | Chạy trước qua đêm; giảm batch còn 30 ảnh |
| Thiếu annotator ngày 7 | A-05 chưa chốt | Đặt lịch ngày 2; tối thiểu 2 người |
| Model chấm nhãn không hơn rule | AUC thấp | Giữ chế độ rule, báo cáo trung thực |
| v1 không tốt hơn v0 | `gold_v0_v1` | Giữ v0 active; phân tích |
| Postgres chung không truy cập được | B-01 | Mỗi người chạy local bằng docker compose |

---

## 14. Lịch sử thay đổi

| Phiên bản | Ngày | Thay đổi |
|---|---|---|
| 1.0 | 2026-12-06 | Bản đầu theo sơ đồ chốt; chọn PostgreSQL |
| 1.1 | 2026-12-06 | Ghi phiên bản CVAT 2.76.0 → `cvat-sdk==2.76.0` |
| 2.0 | 2026-12-06 | Viết lại đầy đủ: ranh giới, hợp đồng H1–H3, chia việc, kịch bản demo; thêm ý từ Labelpilot |
| 2.1 | 2026-12-06 | `core/` → `pipeline/`, `m26core` → `m26pipeline`, vai trò "Core" → "Pipeline" |
| 2.2 | 2026-12-06 | Mục 11.7 file bảo mật cấm push |
| 2.3 | 2026-12-06 | Commit `data/splits/*.txt`; mục 11.8; biến `M26_FAKE_PIPELINE`, `VITE_USE_MOCK` |
| **3.0** | 2026-12-06 | Sửa theo review góc nhìn Backend + Frontend (~75 góp ý): **task CVAT mới** (`pilot_h1/h2`, `baseline_h1/h2`, `review_green`; Xanh tự nhận) để chia chéo H1/H2 được; hợp đồng **1.1.0 đã có trong code**; split `gold_calib/gold_report`; bảng chuyển trạng thái + xử lý khởi động lại; mã HTTP; **JSON mẫu đủ 19 endpoint**; thêm `GET /meta`; bảng `task_frames`, `images.half/error`, khóa duy nhất; cách tính Pilot/GT/thời gian duyệt; chế độ giả rõ ràng; Frontend: `envDir`, màu, định dạng số, nhãn VN, thanh 6 bước, mock đổi trạng thái |
| 3.1 | 2026-12-06 | Nguồn GT: semantic seg_maps (không có ins_seg trên trang tải), box 100K cho tập train (mục 4.3) |
| 3.2 | 2026-12-06 | Cổng C: điểm ảnh = 1 − trung bình P(sai), ngưỡng theo chế độ (hiệu chỉnh gold_calib); FR-C11 đo theo người; FR-C13b học lại QC; mẫu Xanh tối thiểu 1 ảnh; Sorting Predefined |
| **4.0** | 2026-12-07 | **Chốt sơ đồ mới "thêm fine-tune ở 3 điểm, gộp 5 ô"**: fine-tune YOLO-World + decoder SAM2 ở GĐ0 trên seed; khởi động QC từ seed (IoU < 0,7 = sai); học lại YOLO-World + SAM2 + QC chỉ trên nhãn người xác nhận; batch sau ưu tiên ảnh khó; kho GT 3 phần seed / pool / test vàng (gold_calib + gold_report). Hợp đồng 1.2.0: `segment(..., sam_version)`; `p6_rounds.py` |
