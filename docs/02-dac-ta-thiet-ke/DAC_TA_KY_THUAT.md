# SRS – M26 SAM2 Assisted Segmentation

| | |
|---|---|
| Phiên bản | **4.4** · 2026-12-12 |
| Người soạn / giữ tài liệu | Nguyễn Hoài Nam (Leader nhóm) |
| Dùng cho | Pipeline · Backend · Frontend |
| Căn cứ | Đề bài [`de-bai-M26.md`](de-bai-M26.md) · sơ đồ đã chốt [`diagrams/M26_quy_trinh_chot.pdf`](hinh/M26_quy_trinh_chot.pdf) |
| Thay thế | Mọi đặc tả cũ (đã dọn khỏi repo, còn trong lịch sử git) và mọi README cũ nói khác file này |

---

## 0. Cách dùng tài liệu này

**Thứ bậc tài liệu** (mâu thuẫn thì bên trên thắng):
1. `docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md` (file này): yêu cầu, hợp đồng giữa các phần, chia việc.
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
1. **Thí nghiệm Baseline vs Pilot sạch**: cùng bộ ảnh, chia chéo nửa ảnh giữa hai người dùng (mỗi người một batch, chọn ngược nửa làm Baseline – mục 9.2), đo bằng log CVAT → mIoU, clicks/object, giây/object, time saved.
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
Grounding DINO · fine-tune encoder SAM2 (chỉ fine-tune **decoder**, xem 4.1) · Celery/Redis · Alembic · vai quản trị/nhiều vai trên web · **giao job, organization, mời thành viên trong hệ thống** (người dùng tự quản trên CVAT của họ) · đăng nhập Google/GitHub · **công cụ vẽ/sửa mask trên web** · hàng đợi theo object có khóa · tự chỉnh ngưỡng QC · webhook CVAT · xuất YOLO-Seg.

---

## 2. Thuật ngữ

| Từ | Nghĩa |
|---|---|
| Người dùng | Một cá nhân có tài khoản web M26 (email + mật khẩu). Chỉ thấy batch của mình (2.5) |
| Kết nối CVAT | URL CVAT + Personal Access Token của người dùng, lưu mã hóa; Backend dùng để đẩy task và lấy kết quả **trong tài khoản CVAT của chính họ** (2.5) |
| Batch | Một lô ảnh (thí nghiệm: 50 ảnh) đi qua toàn bộ quy trình. Thuộc về đúng một người dùng |
| Batch thí nghiệm | Batch bật `baseline`: nửa `baseline_half` làm Baseline, nửa còn lại làm Pilot, để đo time saved. Batch thường chỉ có Pilot |
| Object | Một vật thể có mask trong ảnh |
| Pilot | Nhánh có AI: người dùng sửa mask gợi ý (được dùng SAM2 trong CVAT) |
| Baseline | Nhánh không AI, **chỉ có ở batch thí nghiệm**: người dùng vẽ polygon tay trên nửa ảnh Baseline. **Không dùng công cụ AI**. Không phải bước của quy trình dùng thường |
| Cổng A | Kiểm tra ảnh đầu vào |
| Cổng B | Kiểm tra box: NMS, bỏ box nhỏ, luật rider, gắn cờ `suspect` |
| Cổng C | Learned QC: P(mask sai) mỗi object → rủi ro ảnh Đỏ/Vàng/Xanh + chọn mẫu duyệt |
| Cổng D | **Người dùng tự duyệt** trên CVAT (stage *validation* của job): xem lại toàn bộ ảnh Đỏ + ảnh mẫu rồi chấp nhận job |
| Đỏ / Vàng / Xanh | Đỏ: sửa kỹ, duyệt 100%. Vàng: xem nhanh, duyệt mẫu 20%. Xanh: tự nhận, duyệt mẫu 5% |
| Mẫu duyệt | Ảnh được chọn để người dùng tự kiểm tra ở Cổng D (cờ `in_review_sample`) |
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
| **Pipeline** | 1 người | `pipeline/`, `cvat/`, `experiments/`; admin CVAT; điều phối thí nghiệm |
| **Backend** | Leader (1 người) | `backend/`, `docker-compose.yml`, `docs/`; soạn & giữ SRS |
| **Frontend** | 1–2 người | `frontend/`. 2 người: FE-A trang Batch + Phân loại; FE-B khung chung + trang So sánh |
| Người dùng web | Bất kỳ ai có tài khoản (cá nhân, không giao việc cho nhau) | Đăng nhập, nối CVAT của mình, tạo batch, sửa và **tự duyệt** trên CVAT, xem số liệu. Thí nghiệm ngày 7: 2 thành viên nhóm, mỗi người một tài khoản (mục 9.2) |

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
| `docs/**`, `README.md`, `CLAUDE.md`, `.env.example`, `.gitignore`, `data/README.md`, `models/README.md` | Leader (Nguyễn Hoài Nam) | Đề xuất qua tin nhắn |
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

**Bản 2.5 – mô hình người dùng cá nhân:** trước GĐ1 người dùng đăng nhập web và nối CVAT (URL + access token). GĐ3 dùng kết nối của **chủ batch**: task tạo trong tài khoản CVAT của họ, họ tự sửa và tự duyệt (Cổng D), hệ thống không giao job. Nhánh Baseline chỉ có ở batch thí nghiệm (`baseline=true`); batch thường chỉ chạy Pilot. Sau Đo có thêm khối **AI so với nhãn cuối** (`ai_vs_final`, mục 9.1) – tính được cả khi không có GT.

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
| Kiểm tra trước khi đo (#28) | `results_pulled`, `measured` | – (chỉ đọc) |
| Đo (#15) | `results_pulled`, `measured` | `measured` (đo lại được, ghi đè). Kiểm tra #28 có **lỗi** → **409** "Chưa đo được: …" |
| Lấy lại / upload lại khi đang `measured` | `measured` | xoá số đo cũ (`eval_results`, `images.miou_final/objects_final`) → `results_pulled`, phải Đo lại |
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
// gold_v0_v1.json – (4.1, 08/12) scripts/p7_prepare_pilot.py ghi từ kết quả các vòng; khóa = tên model (v0 + model đang dùng)
{"generated_at":"…","model_version":"v8","split":"gold_calib+gold_report (test vàng 200 ảnh, chỉ chấm)",
 "v0":{"miou":0.529,"hard_miou":0.125,"sam_oracle_miou":0.822,"per_class":{"car":0.74}},
 "v8":{"miou":0.658,"hard_miou":0.213,"sam_oracle_miou":0.875,"per_class":{"car":0.854},"hard_set":{"hard_miou":0.244}},
 "active":"v8","active_sam":"sam_v8","active_qc":"qc-8","thresholds":{"learned_red_below":0.3729,"learned_green_from":0.5076}}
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
| FR-B14 | **Tài khoản**: đăng ký, đăng nhập, đăng xuất, xem mình (email + mật khẩu), phiên bằng cookie – theo mục 10.1 | Endpoint 19–22; test SEC-01…05 | P0 |
| FR-B15 | **Phân quyền theo chủ**: mọi endpoint trừ 1, 19, 20 cần đăng nhập (401); batch, ảnh, task, chỉ số chỉ chủ batch thấy (của người khác → 404) | Test IDOR cho từng endpoint | P0 |
| FR-B16 | **Kết nối CVAT**: lưu URL + token (mã hóa), kiểm tra token với CVAT khi lưu, xem trạng thái, xóa – không bao giờ trả token | Endpoint 23–25; test SEC-06, SEC-07 | P0 |
| FR-B17 | FR-B05/B07/B12 dùng **kết nối CVAT của chủ batch** (không còn token hệ thống). Chưa nối hoặc token hỏng → 409 kèm hướng dẫn | Test với CVAT giả theo người | P0 |
| FR-B18 | **Batch thí nghiệm**: tham số `baseline` (mặc định bật khi `split=experiment`), `baseline_half` (`H1`/`H2`). Nửa Baseline chỉ vào task `baseline`, nửa còn lại vào task Pilot; batch thường không có task `baseline` | Endpoint 2, 11 | P0 |
| FR-B19 | Đo thêm **`ai_vs_final`** (mục 9.1) bằng hàm Pipeline `compare_ai_final`; batch không có Baseline lấy mốc Baseline từ batch thí nghiệm gần nhất của cùng người dùng | `GET /metrics/compare` có khối `ai_vs_final`, `baseline_source` | P0 |
| FR-B20 | `image_dir` chỉ nhận thư mục nằm trong `M26_IMPORT_ROOT` (SEC-08) | 422 khi ngoài gốc | P0 |
| FR-B21 | Tải ảnh lên qua web (multipart, giới hạn SEC-09) để tạo batch | Endpoint 26 | P1 |

### 6.2 Quy tắc kỹ thuật
- FastAPI, Python 3.12, `pip install -e ../pipeline`. Chỉ import `from m26pipeline import ...`; ngoại lệ được phép: `m26pipeline.types` (kiểu dữ liệu, `to_dict`) và `m26pipeline.config` (đường dẫn `SPLIT_IMAGE_DIRS`, `PROCESSED_DIR`, `SPLITS_DIR`, `PRETRAINED_DIR`, `FINETUNED_DIR`, `QC_MODELS_DIR`).
- PostgreSQL 16 qua `docker compose` (file gốc repo, Backend viết). Kết nối `DATABASE_URL`.
- Bảng tạo bằng `backend/app/db/schema.sql` chạy khi khởi động (`CREATE TABLE IF NOT EXISTS`). **Không Alembic.** Đổi bảng → sửa `schema.sql` + SRS 6.4.
- **Chỉ Backend ghi DB.** Token CVAT của người dùng lưu trong bảng `cvat_connections` **ở dạng mã hóa** (SEC-06), không log, không trả qua API. `.env` không còn token CVAT dùng chung (`CVAT_TOKEN` chỉ còn cho script kiểm tra A-03).
- Mọi quy tắc bảo mật: **mục 10.1** (bắt buộc, có test).
- Phục vụ overlay và ảnh từ `data/outputs/` (không sinh khi xem).
- **Lưu ảnh cloud (4.4, `M26_STORAGE=s3`)**: bucket chuẩn S3 riêng tư (Backblaze B2 / Cloudflare R2). `data/` là bộ đệm: khóa trên bucket = đường dẫn tương đối theo `data/` (đúng giá trị lưu DB). Ghi xong ảnh tải lên, overlay, COCO, export/log CVAT → đẩy lên bucket; máy nào thiếu file → tải từ bucket về `data/` khi cần (chạy AI, đẩy CVAT, đo). Xem ảnh: kiểm quyền rồi 302 tới link ký tạm `S3_URL_TTL` giây. Hạn mức mỗi tài khoản `M26_USER_QUOTA_MB` (tính theo `images.bytes`). `M26_IMPORT_ROOT` phải nằm trong `data/`. Ảnh batch cũ: `scripts.migrate_to_cloud`. `M26_STORAGE=local` = như trước.
- CORS cho `http://localhost:5173` và các domain trong biến `CORS_ORIGINS` (phân cách dấu phẩy), `allow_credentials=True` (cookie phiên).
- Lỗi trả `{"detail": "..."}`; mã 401 khi chưa đăng nhập; 409 khi gọi sai trạng thái batch hoặc chưa nối CVAT; 404 khi không có (kể cả tài nguyên của người khác); 422 khi dữ liệu gửi lên sai; 429 khi đăng nhập sai quá nhiều; **502 khi CVAT hoặc mạng lỗi** (Frontend gợi ý dùng đường làm tay).

### 6.3 API – hợp đồng H2

Gốc `VITE_API_URL` (mặc định `http://localhost:8000`). JSON `snake_case`, thời gian ISO 8601 UTC. Tài liệu tự sinh `/docs`. File mẫu đầy đủ của **mọi** endpoint nằm ở `backend/api-examples/<số>-<tên>.json` (Backend tạo ngày 1).

| # | Method · Path | Việc | Trạng thái cần | Chuyển sang | FR |
|---|---|---|---|---|---|
| 1 | `GET /health` | `{status, contract_version, allow_signup, cvat_allowed_hosts}` (2.5: bỏ `cvat_reachable`) | – | – | – |
| 2 | `POST /batches` | Body `{name, image_dir}` hoặc `{name, split}`; thêm `baseline?`, `baseline_half?` (2.5) | – | `validated` | B01, B18 |
| 3 | `GET /batches` | Danh sách batch **của người đăng nhập** (mới nhất trước); 4.3: thêm `baseline`, `baseline_half`, `review_count` (ảnh người phải xem: mọi Đỏ + mẫu Vàng/Xanh nhánh Pilot) | – | – | B01, B15 |
| 4 | `GET /batches/{id}` | Chi tiết + tiến độ + đếm màu + task CVAT | – | – | B01 |
| 5 | `GET /batches/{id}/invalid` | Ảnh bị loại + lý do | – | – | B01 |
| 6 | `POST /batches/{id}/run` | Chạy AI ở nền, trả 202 | `validated`, `failed` | `ai_running` | B02 |
| 7 | `GET /batches/{id}/images?risk=&sample=&branch=&page=&size=` | Ảnh theo rủi ro; mỗi ảnh có `branch` (`pilot`\|`baseline`). `sample=true` chỉ trả ảnh nhánh Pilot | ≥ `ai_done` | – | B04 |
| 8 | `GET /images/{id}` | Chi tiết ảnh + object | ≥ `ai_done` | – | B04 |
| 9 | `GET /images/{id}/overlay` | PNG | ≥ `ai_done` | – | B04 |
| 10 | `GET /images/{id}/cvat-url?branch=pilot\|baseline` | `{url}` | ≥ `in_cvat` | – | B10 |
| 11 | `POST /batches/{id}/cvat/push` | Tạo task + import **trong CVAT của chủ batch** | `ai_done` + đã nối CVAT | `in_cvat` | B05, B17 |
| 12 | `PUT /batches/{id}/cvat/tasks` | Body `[{kind, cvat_task_id}]`; task phải đọc được bằng kết nối CVAT của chủ batch | `ai_done` + đã nối CVAT | `in_cvat` | B06, B17 |
| 13 | `POST /batches/{id}/cvat/pull` | Export nhãn + log (lấy lại được, ghi đè) | `in_cvat`, `results_pulled`, `measured` | `results_pulled` | B07 |
| 14 | `POST /batches/{id}/cvat/upload` | multipart `kind`, `annotations`, `events` | `in_cvat`, `results_pulled`, `measured` | `results_pulled` khi đủ các kind | B08 |
| 15 | `POST /batches/{id}/measure` | Chạy kiểm tra #28 rồi tính chỉ số; lưu `data_quality` từng nhánh, mIoU + số object từng ảnh | `results_pulled`, `measured` | `measured` | B09 |
| 16 | `GET /metrics/compare?batch_id=` | Bảng so sánh; thêm (4.2) `time_saved_pct_touched`, `scope`, `warnings`, `data_quality`, `experiment_report`; mỗi nhánh thêm góc nhìn "ảnh đã mở" (`*_touched`) | `measured` | – | B09 |
| 17 | `GET /experiments/{name}` | Trả `experiments/results/{name}.json`; `name` thuộc danh sách cố định hoặc `experiment_<tên>` (báo cáo gộp, mục 9.3) | – | – | B11 |
| 18 | `GET /models` | Phiên bản model | – | – | B13 |
| 19 | `POST /auth/register` | Body `{email, password, display_name?}` → 201 người dùng + đặt cookie phiên. `ALLOW_SIGNUP=0` → 403 | – | – | B14 |
| 20 | `POST /auth/login` | Body `{email, password}` → 200 người dùng + cookie. Sai → 401 thông báo chung; quá 5 lần/15 phút → 429 | – | – | B14 |
| 21 | `POST /auth/logout` | Xóa phiên → 204 | – | – | B14 |
| 22 | `GET /auth/me` | `{id, email, display_name, cvat: {connected, url, cvat_username, token_last4, status, verified_at}}` | – | – | B14 |
| 23 | `PUT /me/cvat` | Body `{url, token}` → kiểm tra với CVAT → lưu mã hóa → trạng thái kết nối (không có token) | – | – | B16 |
| 24 | `GET /me/cvat` | Trạng thái kết nối (`connected=false` nếu chưa nối) | – | – | B16 |
| 25 | `DELETE /me/cvat` | Xóa kết nối → 204 | – | – | B16 |
| 26 | `POST /batches/upload` | multipart `name` + nhiều file ảnh (SEC-09) → như endpoint 2 | – | `validated` | B21 (P1) |
| 28 | `GET /batches/{id}/measure/preflight` | `{ok, errors[], warnings[], checks[]}`. Lỗi (chặn Đo): `files_missing`, `annotations_invalid`, `events_empty` (log không có thao tác client). Cảnh báo: `job_not_accepted` | `results_pulled`, `measured` | – | B09 |
| 29 | `GET /metrics/per_image?batch_id=` · `GET /metrics/per_image.csv?batch_id=` | Số liệu từng ảnh: `branch, risk, touched, annotators, seconds, clicks, objects, seconds_per_object, clicks_per_object, miou, ai_vs_final`. CSV UTF-8 có BOM (mở thẳng bằng Excel) | `measured` | – | B09 |
| 31 | `DELETE /batches/{id}` | Xóa batch của mình → 204: DB + overlay/COCO/export + ảnh tải lên riêng của batch (local và cloud). Không xóa task trên CVAT, không xóa ảnh của split/thư mục dùng chung. Đang `ai_running` → 409 | mọi trạng thái trừ `ai_running` | – | B22 |
| 32 | `GET /me/storage` | `{storage: "local"\|"s3", used_bytes, quota_bytes, batches: [{id, name, status, created_at, image_count, bytes, cover_url}]}` – trang Ảnh của tôi | – | – | B22 |
| 33 | `GET /images/{id}/original` | Ảnh gốc (xem được cả trước khi chạy AI). File có trên máy → trả thẳng; không có mà lưu cloud → **302** tới link ký tạm | – | – | B22 |
| 30 | `GET /metrics/history?limit=20` | Một điểm cho mỗi batch **đã đo** của người dùng, cũ → mới: `time_saved_pct`, `miou_pilot`, `clicks_per_object_pilot`, `seconds_per_object_pilot`, `review_share` (đọc số đã lưu lúc Đo) – sparkline trang Tổng quan | – | – | F11 |

**2.5 – xác thực:** mọi endpoint **trừ 1, 19, 20** cần cookie phiên `m26_session`; thiếu/hết hạn → 401 `{"detail": "Chưa đăng nhập"}`. Frontend gọi API với `credentials: "include"`; request ghi phải đi từ origin hợp lệ (SEC-03). `GET /metrics/compare` thêm khối `ai_vs_final` và `baseline_source` (mục 9.1). File mẫu mới: `19-auth-register.json` … `26-batch-upload.json`; sửa `01`, `02`, `16`.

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

**Bảng mới 2.5** (tạo bằng `CREATE TABLE IF NOT EXISTS`; cột mới của bảng cũ thêm bằng `ALTER TABLE … ADD COLUMN IF NOT EXISTS` trong cùng `schema.sql` – chạy lại an toàn, không Alembic):

| Bảng / cột | Kiểu |
|---|---|
| `users` | `id serial pk`, `email text unique` (chữ thường), `password_hash text` (argon2id), `display_name text`, `created_at timestamptz`, `last_login_at timestamptz null` |
| `sessions` | `id serial pk`, `user_id fk → users on delete cascade`, `token_hash text unique` (SHA-256 của token phiên, **không lưu token gốc**), `created_at`, `expires_at`, `last_seen_at timestamptz`, `user_agent text null` |
| `cvat_connections` | `user_id pk fk → users on delete cascade`, `url text`, `token_enc text` (Fernet), `token_last4 text`, `cvat_user_id int`, `cvat_username text`, `status text` (`ok\|invalid`), `verified_at timestamptz`, `updated_at timestamptz` |
| `login_attempts` | `id serial pk`, `email text`, `ip text`, `at timestamptz`, `ok bool` – đếm sai để chặn 5 lần/15 phút (SEC-04) |
| `batches` + | `user_id int fk → users` (chủ batch; dòng cũ không có chủ thì không ai thấy), `baseline bool default false`, `baseline_half text null` (`H1\|H2`) |
| `eval_results` + | `ai_vs_final jsonb default '{}'` (chỉ ghi ở dòng `branch='pilot'`) |

Index: `batches(user_id, id desc)`, `sessions(token_hash)`, `login_attempts(email, at)`.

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
| FR-F01 | Khung chung | Thanh điều hướng 3 trang + tên người dùng, nút Đăng xuất, chấm trạng thái CVAT; client API gửi `credentials: "include"`, xử lý lỗi `{detail}`, **401 → chuyển trang Đăng nhập**; trạng thái tải/rỗng/lỗi dùng chung | P0 |
| FR-F02 | Batch – danh sách | Bảng batch: tên, trạng thái (nhãn màu), số ảnh, đếm Đỏ/Vàng/Xanh, ngày tạo; nút Tạo batch | P0 |
| FR-F03 | Batch – tạo | Form: tên + chọn `split` (danh sách cố định) **hoặc** nhập thư mục ảnh; ô chọn **"Batch thí nghiệm (có Baseline)"** + chọn nửa Baseline H1/H2 (2.5); sau khi tạo hiện số hợp lệ/bị loại, bảng lý do | P0 |
| FR-F04 | Batch – chi tiết | Thanh 6 bước theo mục 4.2; mỗi bước có nút chính và link "Làm tay" mở form dự phòng (nhập id task / upload file); bước đang chạy hiện thanh tiến độ, hỏi lại API mỗi 3 giây | P0 |
| FR-F05 | Batch – chi tiết | Bảng 4 task CVAT: loại, link mở CVAT ↗, stage/state | P0 (stage/state: P1) |
| FR-F06 | Phân loại | 3 tab Đỏ / Vàng / Xanh có số đếm; bộ lọc "chỉ mẫu duyệt"; lưới ảnh overlay 24 ảnh/trang | P0 |
| FR-F07 | Phân loại | Bấm ảnh → khung chi tiết: overlay lớn, điểm QC, lý do, bảng object (lớp, score, `p_wrong`, cờ), nút "Mở trong CVAT ↗" (Pilot / Baseline) mở tab mới | P0 |
| FR-F08 | So sánh ★ | 4 thẻ số: mIoU, clicks/object, giây/object (Baseline vs Pilot), **time saved %** (ghi rõ mốc Baseline lấy từ batch nào – `baseline_source`); biểu đồ cột nhóm; bảng mIoU theo lớp; thời gian Pilot theo màu; **khối "AI so với nhãn cuối"**: tỉ lệ giữ/sửa/xóa/thêm theo màu + cảnh báo Xanh (2.5) | P0 |
| FR-F09 | So sánh | Biểu đồ mIoU mask AI theo màu (`qc_by_risk`) | P0 |
| FR-F10 | So sánh | Đường công sức – sai sót (2 đường, `effort_curve`); bảng v0 vs v1 (`gold_v0_v1`); oracle box (`oracle_box`). Thiếu file → hiện "Chưa có số liệu" | P1 |
| FR-F11 | Tổng quan | Trang đầu: thẻ số của batch đo gần nhất + link 3 trang | P2 |
| FR-F12 | Đăng ký / Đăng nhập | 2 form email + mật khẩu (≥ 8 ký tự); lỗi chung "Email hoặc mật khẩu không đúng"; ẩn Đăng ký khi `allow_signup=false` (lấy từ `/health`) | P0 |
| FR-F13 | Kết nối CVAT | Chọn URL (danh sách `cvat_allowed_hosts`), ô token kiểu mật khẩu, hướng dẫn tạo token (CVAT → Profile → Access tokens); hiện trạng thái, tên tài khoản CVAT, `••••` + 4 ký tự cuối; nút Kiểm tra lại / Xóa kết nối. **Không bao giờ hiện lại token** | P0 |
| FR-F14 | Chặn khi chưa nối CVAT | Nút "Đẩy lên CVAT" bị khóa kèm link sang trang Kết nối CVAT khi `cvat.connected=false` hoặc `status=invalid` | P0 |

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
- **2.5:** mỗi người dùng tự tạo Personal Access Token trên CVAT của mình rồi dán vào trang **Kết nối CVAT** trên web (endpoint 23). Backend lưu mã hóa, dùng token đó cho mọi thao tác CVAT của batch họ sở hữu. Server CVAT được phép: `CVAT_ALLOWED_HOSTS` (mặc định `cvat.edufun.ai`, `app.cvat.ai`). Không gửi token qua chat, không commit. `CVAT_TOKEN` trong `.env` chỉ còn dùng cho script kiểm tra `scripts/check_cvat_events.py`.
- **4.2 – server CVAT tự nhận diện:** mỗi người dùng nối CVAT bản nào cũng được. Lúc đẩy task / nhập task tay / lấy kết quả, Backend gọi `GET /api/server/about` + `GET /api/lambda/functions` và ghi `batches.cvat_server` = `{url, version, sam2, checked_at, version_first?}` (best-effort: không hỏi được thì để `null`, không chặn). Hiện ở `GET /batches/{id}` và `GET /metrics/compare`. Báo cáo gộp (9.3) so server hai batch: `same` · `compatible` (khác server/bản, cùng công cụ SAM2 → gộp + lưu ý) · `mixed` (một bên có SAM2, một bên không → `not_ready`, trừ khi `--allow-mixed-servers`, khi đó ghi "chỉ tham khảo") · `unknown` (thiếu thông tin → gộp + lưu ý kiểm tra tay). Bộ đọc log đã kiểm trên 2.76 / 2.82 / 2.84; bản khác vẫn đo, kèm lưu ý.
- Quyền tải log sự kiện (`POST /api/events/export`) bằng token **người dùng thường** phải được xác nhận ở A-03 – điều kiện để đo clicks/thời gian.
- SAM2 trong CVAT qua Nuclio (FR-V01, P1). Analytics/log sự kiện bật và export được (FR-V02, **P0, kiểm tra ngày 3**).

### 8.2 Task
Mỗi batch **một project CVAT riêng, tên = tên batch** (10/12; trước đây dùng chung project `M26`), chứa tối đa 4 task:
- Tên đã có project khác trong CVAT của người dùng (batch cũ trùng tên, project tạo tay) → thêm hậu tố ` (batch #<id>)`.
- Id project lưu ở `batches.cvat_project_id`; bấm "Đẩy lên CVAT" lại dùng đúng project đó (bị xoá trên CVAT thì tạo lại).
- Link project trả trong `GET /batches/{id}` → `cvat_project_url`.

| Kind | Tên task | Ảnh | Nhãn gợi ý | Ai làm |
|---|---|---|---|---|
| `pilot_red` | `<batch>_pilot_red` | 100% ảnh Đỏ (của nửa Pilot nếu batch thí nghiệm) | COCO từ AI | Người dùng (sửa kỹ) |
| `pilot_yellow` | `<batch>_pilot_yellow` | 100% ảnh Vàng (như trên) | COCO từ AI | Người dùng (xem nhanh) |
| `pilot_green` | `<batch>_pilot_green` | 100% ảnh Xanh (như trên) | COCO từ AI | Tự nhận; người dùng xem ảnh mẫu |
| `baseline` | `<batch>_baseline` | **Chỉ batch thí nghiệm**: ảnh của nửa `baseline_half` | Không | Người dùng (vẽ polygon) |

- Nhãn: `cvat/labels.json`, kiểu **`any`** (Pilot nhận mask, Baseline vẽ polygon).
- Thứ tự frame trong task Pilot: theo `qc_score` tăng dần (ảnh rủi ro nhất trước). Task Baseline: theo tên file.
- Sau khi tạo task, Backend **đọc lại danh sách ảnh của task từ CVAT** để ghi `pilot_frame` / `baseline_frame` (không giả định
  CVAT giữ thứ tự upload); số ảnh lệch → báo lỗi, không ghi. Mỗi task đặt `segment_size` = số ảnh → đúng 1 job.
- Đẩy lại sau lỗi: task đã tạo không tạo lại; task Pilot đã tạo nhưng import nhãn lỗi (`cvat_tasks.annotations_imported = false`)
  → lần bấm sau import tiếp vào task cũ.
- **2.5 (thay quy tắc 2.4):** task tạo trong tài khoản CVAT của chủ batch, **mỗi task 1 job**, hệ thống không giao job. Batch thí nghiệm: ảnh có `half = baseline_half` chỉ vào task `baseline`, ảnh còn lại chỉ vào 3 task Pilot (không ai làm một ảnh hai lần). Batch thường: không có task `baseline`. Màu không có ảnh thì không tạo task màu đó. Người dùng có thể tự chia sẻ task trong CVAT của họ – ngoài phạm vi hệ thống.
- Import/export: **COCO 1.0**, mask RLE.
- Annotator Baseline **không dùng** công cụ AI; Pipeline kiểm tra sự kiện AI tool trong log và loại job vi phạm.

### 8.3 Cổng D – duyệt
- **Người dùng tự duyệt** (2.5): chuyển job sang stage `validation`, xem **toàn bộ ảnh Đỏ** và **ảnh có `in_review_sample`** ở Vàng/Xanh (danh sách lấy từ trang Phân loại, lọc "chỉ mẫu duyệt").
- Ảnh đạt: mọi object có IoU so với nhãn đúng ≥ 0.9 (vật nhỏ < 32×32 px hoặc bị che: ≥ 0.8), không thiếu object rõ ràng.
- Job đạt → chuyển `acceptance / completed`. Không đạt → tự sửa tiếp rồi duyệt lại.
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

### 8.5 Log sự kiện
Backend lấy log của từng task qua API events của CVAT 2.76 (cách gọi chính xác Backend xác minh cùng admin ở A-03, ghi vào `backend/README.md`). Nếu API không dùng được thì admin export log từ giao diện CVAT rồi upload qua #14. Định dạng file log mà `parse_cvat_logs` nhận được Pipeline chốt sau A-03 và ghi trong `pipeline/CHANGELOG.md`.

---

## 9. Chỉ số và thí nghiệm

### 9.1 Định nghĩa

| Chỉ số | Cách tính |
|---|---|
| mIoU | Mỗi ảnh: với mỗi lớp có trong GT hoặc dự đoán, IoU giữa **hợp các mask dự đoán** và **hợp các mask GT** của lớp đó; trung bình các lớp → mIoU ảnh; trung bình các ảnh → mIoU tập. Vùng `iscrowd` của GT (với nhãn semantic: pixel 255 "không gán nhãn", gồm cả nắp capo xe mình) **bị loại khỏi cả GT lẫn dự đoán** trước khi tính IoU – không phạt, không thưởng |
| GT | `data/processed/gt_coco_<split>.json` lọc theo ảnh của batch. Batch tạo từ `image_dir`: tra tên ảnh trong `data/processed/bdd_ins_seg_val_coco.json`; không ảnh nào có GT → **422** |
| clicks/object | Tổng sự kiện click chuột trong các job của nhánh ÷ số object cuối cùng của nhánh |
| giây/object | Tổng thời gian làm việc ÷ số object. Thời gian làm việc = tổng khoảng giữa các sự kiện liên tiếp trong job, **bỏ khoảng > 60 giây** |
| time saved % | (1 − giây/object Pilot ÷ giây/object Baseline) × 100 |
| mIoU theo màu | mIoU của mask AI **trước khi sửa** trên ảnh Đỏ / Vàng / Xanh (so GT) |
| Lỗi lọt % | Tỉ lệ object có IoU < 0.5 với GT mà không nằm trong phần người xem |

| **AI so với nhãn cuối** (`ai_vs_final`, 2.5) | Ghép mỗi object AI với object nhãn cuối cùng lớp, IoU ≥ `feedback.match_iou` (0.5), ghép tham lam theo IoU giảm dần. `kept`: IoU ≥ `feedback.kept_iou` (0.95) · `edited`: ghép được nhưng IoU < 0.95 · `deleted`: AI không ghép được · `added`: nhãn cuối không ghép được. Theo màu: `objects_ai, kept, edited, deleted, added, edit_rate = (edited + deleted) / objects_ai`. **Không cần GT** |
| Lỗi mẫu Xanh % (2.5) | Tỉ lệ ảnh Xanh có `in_review_sample` mà có ít nhất 1 object `edited/deleted/added`. Vượt `review.green_error_alert` (5%) → `green_alert=true` (đề xuất siết ngưỡng, không tự đổi) |
| Mốc Baseline (2.5) | Batch thí nghiệm: lấy từ chính batch. Batch thường: lấy giây/object và clicks/object Baseline của **batch thí nghiệm đã đo gần nhất của cùng người dùng** (`baseline_source.batch_id`); không có → `time_saved_pct = null` |

Thời gian Pilot gồm cả 3 task Pilot và thời gian tự duyệt ở Cổng D (tách theo stage `validation` khi log cho phép).

**4.2 – bổ sung cho giai đoạn đo** (kế hoạch `docs/ke-hoach-giai-doan-do-2026-12-10.md`):

| Khái niệm | Cách tính |
|---|---|
| Click | Chỉ thao tác sửa nhãn phía client (tạo/sửa/xoá/vẽ object); không tính chuyển ảnh, zoom, lưu, sự kiện server |
| Góc nhìn "ảnh đã mở" (`*_touched`) | Chỉ object ở ảnh có ít nhất một sự kiện của người làm. Ảnh Xanh tự nhận không ai mở thì không vào mẫu số. Báo cáo cả hai góc nhìn; con số chính vẫn là góc nhìn toàn bộ |
| Phạm vi so sánh (`scope`) | `experiment_single`: batch thí nghiệm của một người (hai nửa ảnh khác nhau → chỉ để theo dõi) · `normal_with_reference`: Baseline mượn batch khác · `normal_no_reference`: không có Baseline |
| `data_quality` (theo nhánh) | task, job đã duyệt / tổng, sự kiện client / tổng, người làm, ảnh đã mở, ảnh Xanh tự nhận, frame không khớp ảnh, ảnh cần làm mà không có log (Đỏ: mọi ảnh; Vàng/Xanh: ảnh mẫu; Baseline: mọi ảnh) |

### 9.3 Báo cáo thí nghiệm gộp A + B (4.2)

Mỗi batch thí nghiệm chỉ có một người, Baseline và Pilot nằm trên hai nửa ảnh khác nhau, nên **con số báo cáo chính là bản gộp hai batch** (A: Baseline H1, B: Baseline H2): mỗi ảnh có đúng một lần Baseline và một lần Pilot, mỗi người làm cả hai cách.

- Chạy ở `backend/`: `python -m scripts.report_experiment --batches <A> <B> --name exp1 [--allow-same-user]`. Ghi `experiments/results/experiment_exp1.json` + `.md` và cập nhật `experiment_index.json` (batch → tên báo cáo; `compare.experiment_report` đọc từ đây).
- Server CVAT của hai người không bắt buộc giống nhau – xem 8.1 (chỉ chặn khi khác công cụ SAM2). Báo cáo có khối `cvat_servers` và mục "Server CVAT" trong file `.md`.
- Điều kiện: đúng 2 batch, cả hai `measured`, đều `split=experiment` + `baseline`, hai nửa Baseline khác nhau, hai người khác nhau (trừ khi có cờ), cùng tập ảnh.
- Số gộp = **tổng giây ÷ tổng object** (không lấy trung bình các tỉ lệ). Kèm: theo từng người, cặp ảnh (Baseline vs Pilot cùng ảnh), tỉ lệ ảnh Pilot nhanh hơn, phân bố (min/25%/trung vị/75%/max), Pilot theo màu, cảnh báo dữ liệu.
- Kết luận (`verdict`): `not_ready` (thiếu log / ảnh cần làm không có log / job chưa duyệt) → `fail_quality` (mIoU Pilot thấp hơn Baseline quá 0,02) → `fail_effort` (Pilot không nhanh hơn) → `pass_partial` (gộp nhanh hơn nhưng có người không) → `pass_consistent` (cả hai người cùng nhanh hơn).
- Ba mức con số: (1) batch đơn – theo dõi · (2) batch thường + mốc Baseline mượn – tham khảo · (3) **báo cáo gộp – con số chính** trên trang So sánh (tab "Thí nghiệm gộp").

### 9.2 Quy tắc thí nghiệm (ngày 7)
- 50 ảnh tập thí nghiệm, chia hai nửa H1, H2 (Pipeline chia, cân số object), ghi ra `data/splits/experiment_H1.txt` và `data/splits/experiment_H2.txt` (mỗi dòng một tên ảnh, có commit). Backend đọc 2 file này khi tạo batch `experiment` để chia job (mục 8.2).
- **2.5:** 2 thành viên, **mỗi người một tài khoản web + CVAT riêng**, mỗi người tạo một batch thí nghiệm từ split `experiment`: **người A** `baseline_half=H1` (Baseline H1, Pilot H2), **người B** `baseline_half=H2` (Pilot H1, Baseline H2). Không ai làm một ảnh hai lần, không ai giao việc cho ai. Báo cáo gộp 2 file `compare_<batch>.json`.
- Thứ tự làm trong batch: người A làm Baseline trước rồi Pilot; người B làm Pilot trước rồi Baseline (cân hiệu ứng quen tay).
- Trước khi bắt đầu: cả hai làm thử 3 ảnh ngoài tập để quen CVAT (không tính).
- Cùng hướng dẫn `cvat/huong-dan-annotator.md`, cùng máy/màn hình nếu có thể; ghi lại bất thường vào `experiments/results/notes_<batch>.md`.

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
| NFR-07 | Mọi ngưỡng trong `pipeline/configs/default.yaml`; Backend đọc qua `load_config()`, Frontend lấy từ API |
| NFR-08 | `/health` trả `contract_version`; Backend so với `m26pipeline.CONTRACT_VERSION` lúc khởi động, lệch thì ghi cảnh báo |
| NFR-10 | Mọi quy chuẩn mục 10.1 có test tự động; vi phạm SEC = lỗi chặn merge |
| NFR-11 | Deploy demo chạy qua **HTTPS** (cookie `Secure`); máy dev dùng http://localhost với `SESSION_COOKIE_SECURE=0` |

### 10.1 Quy chuẩn bảo mật (bắt buộc, 2.5)

| Mã | Quy chuẩn | Kiểm bằng |
|---|---|---|
| SEC-01 | **Mật khẩu**: băm **argon2id** (`argon2-cffi`, tham số mặc định); độ dài 8–128; email chuẩn hóa chữ thường, bỏ khoảng trắng. Không log, không trả mật khẩu/hash qua API | Test: hash ≠ mật khẩu, verify đúng/sai |
| SEC-02 | **Phiên**: token ngẫu nhiên 32 byte (`secrets.token_urlsafe`), DB chỉ lưu SHA-256; cookie `m26_session` **HttpOnly, SameSite=Lax, Path=/, Secure** (theo `SESSION_COOKIE_SECURE`), hạn 7 ngày; đăng nhập luôn tạo phiên mới; đăng xuất xóa phiên; phiên hết hạn bị từ chối | Test cờ cookie, hết hạn, đăng xuất |
| SEC-03 | **Chống CSRF**: request ghi (POST/PUT/PATCH/DELETE) phải có `Origin` thuộc danh sách CORS; không có `Origin` thì phải có header `X-Requested-With: m26-web`; sai → 403 | Test origin lạ bị chặn |
| SEC-04 | **Chống dò mật khẩu**: sai 5 lần/15 phút theo (email, IP) → 429; thông báo đăng nhập sai luôn chung một câu; thời gian phản hồi không lộ email có tồn tại hay không (vẫn chạy verify giả) | Test 429, cùng thông báo |
| SEC-05 | **Phân quyền theo chủ (chống IDOR)**: mọi truy vấn batch/ảnh/task/chỉ số/file kèm `user_id` của phiên; tài nguyên của người khác trả **404** | Test 2 người dùng cho mọi endpoint có `{id}` |
| SEC-06 | **Token CVAT**: mã hóa **Fernet** bằng `CVAT_TOKEN_KEY` (khóa 32 byte base64, chỉ trong `.env`); DB lưu bản mã + 4 ký tự cuối; không bao giờ trả qua API, không log, không đưa vào thông báo lỗi; kiểm tra bằng `GET /api/users/self` trước khi lưu; CVAT trả 401 khi dùng → `status=invalid`; xóa kết nối = xóa bản mã. Thiếu `CVAT_TOKEN_KEY` → Backend không khởi động | Test: DB không chứa token rõ, API không trả token |
| SEC-07 | **Chống SSRF**: URL CVAT chỉ `https://` và host thuộc `CVAT_ALLOWED_HOSTS`; `http://localhost`/`127.0.0.1` chỉ khi `ALLOW_INSECURE_CVAT=1` (dev); không theo redirect; timeout 30 s | Test URL lạ/IP nội bộ bị từ chối |
| SEC-08 | **Đường dẫn file**: `image_dir` sau khi resolve phải nằm trong `M26_IMPORT_ROOT`; API không trả đường dẫn tuyệt đối trên server; overlay/export chỉ phục vụ qua endpoint đã kiểm chủ; tên file tải lên được làm sạch | Test `../`, thư mục ngoài gốc |
| SEC-09 | **Giới hạn tải lên**: annotations/events ≤ 50 MB/file; ảnh ≤ 15 MB/file, ≤ 200 ảnh/lần, phải qua `PIL.Image.verify`; JSON phải parse được | Test file quá lớn/hỏng → 413/422 |
| SEC-10 | **CORS**: chỉ origin khai báo, `allow_credentials=True`, không dùng `*` | Test |
| SEC-11 | **Bí mật**: `CVAT_TOKEN_KEY`, mật khẩu DB chỉ trong `.env` (không commit, mục 11.7); đổi khóa → mọi người dùng nối lại CVAT | Rà `git diff` trước push |
| SEC-12 | **Log**: không ghi mật khẩu, cookie, header `Authorization`, token; lỗi từ CVAT được lọc trước khi trả/ghi | Test chuỗi token không xuất hiện trong log/phản hồi |
| SEC-13 | **Header**: `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `X-Frame-Options: DENY` cho mọi phản hồi | Test |
| SEC-14 | **Đăng ký**: bật/tắt bằng `ALLOW_SIGNUP` (dev 1; demo công khai có thể 0 và tạo sẵn tài khoản bằng script) | Test 403 khi tắt |

Biến `.env` mới: `CVAT_TOKEN_KEY`, `CVAT_ALLOWED_HOSTS`, `ALLOW_INSECURE_CVAT`, `SESSION_COOKIE_SECURE`, `ALLOW_SIGNUP`, `M26_IMPORT_ROOT`.

---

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
| C-14 | Báo cáo cuối + slide | tất cả | `docs/noi-bo/bao-cao/` | 8 | – |
| C-15 | Tìm lại vật bị bỏ sót | C-05 | `source=recovered` | nếu kịp | C20 |
| C-16 | ✅ 08/12 **2.5:** hàm `compare_ai_final` (H1 1.2.0) + ngưỡng `feedback.*` trong `default.yaml`; file `experiment_H1/H2.txt` | C-02 | hàm cho Backend | 3–4 | C17 |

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
| B-10 | Deploy demo (máy/server chạy được cả Backend + Postgres), **HTTPS** | B-08 | URL demo | 6–7 | – |
| B-11 | **2.5** Tài khoản + phiên + CSRF + chống dò (19–22), quy chuẩn SEC-01…04, 10, 12–14 | B-01 | đăng nhập chạy | 3 | B14 |
| B-12 | **2.5** Gắn chủ cho batch, lọc mọi endpoint theo người (SEC-05), `image_dir` trong gốc (SEC-08) | B-11 | test IDOR | 3 | B15, B20 |
| B-13 | **2.5** Kết nối CVAT (23–25): mã hóa, kiểm token, chống SSRF (SEC-06, 07) | B-11 | nối được CVAT | 3 | B16 |
| B-14 | **2.5** Batch thí nghiệm `baseline`/`baseline_half` (endpoint 2) | B-12 | – | 3 | B18 |
| B-15 | **2.5** `ai_vs_final`, mốc Baseline (16) | B-07, C-16 | khối mới trong compare | 5 | B19 |
| B-16 | **2.5** Tải ảnh lên (26) | B-12 | – | nếu kịp | B21 |

**2.5 – dời lịch:** B-05 (đẩy CVAT, nay dùng kết nối người dùng) sang ngày 4; B-06, B-07 ngày 4–5. File mẫu 19–26 + sửa 01, 02, 16 giao Frontend **ngày 3** (cùng B-11).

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
| F-09 | **2.5** Trang Đăng ký/Đăng nhập, xử lý 401, `credentials: "include"` | file mẫu 19–22 | – | 3–4 | F01, F12 |
| F-10 | **2.5** Trang Kết nối CVAT + khóa nút Đẩy khi chưa nối | file mẫu 22–25 | – | 4 | F13, F14 |
| F-11 | **2.5** Ô Batch thí nghiệm trong form tạo; khối "AI so với nhãn cuối" ở trang So sánh | file mẫu 02, 16 | – | 4–5 | F03, F08 |

Chia 2 người Frontend: **FE-A**: F-02, F-03, F-05 (2 trang đầu). **FE-B**: F-01, F-04, F-06, F-07.

### 11.4 Việc tay của admin (Pipeline)

| Mã | Việc | Hạn |
|---|---|---|
| A-01 | Tải BDD100K 10K (Images + Instance Segmentation) vào `data/raw/bdd100k/` | Ngày 1 |
| A-02 | **2.5:** mỗi thành viên làm thí nghiệm có tài khoản CVAT riêng (người dùng thường). Project và nhãn do Backend tự tạo trong tài khoản người dùng theo `cvat/labels.json` | Ngày 2 |
| A-03 | **Kiểm tra export log sự kiện** trên CVAT 2.76 bằng token **người dùng thường** (`backend/scripts/check_cvat_events.py`); gửi file log mẫu cho C-08 | **Ngày 3** |
| A-04 | Kiểm tra SAM2/Nuclio trong CVAT | Ngày 3 |
| A-05 | **Đặt lịch 2 thành viên làm thí nghiệm ngày 7** (mỗi người tự làm batch của mình) | Ngày 2 |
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
| `CLAUDE.local.md` | Không ai | Ghi chú cách làm việc cá nhân. Quyết định của nhóm nằm trong SRS, `CLAUDE.md`, `docs/noi-bo/nhat-ky-phien/` |

---

## 12. Nghiệm thu và kịch bản demo

### 12.1 Bắt buộc
0. Đăng ký/đăng nhập → Kết nối CVAT bằng access token (trạng thái "đã kết nối", không hiện lại token); người dùng khác không thấy batch của mình.
1. Tạo batch từ split `experiment` trên web → Chạy AI → 3 tab Đỏ/Vàng/Xanh có overlay.
2. Đẩy lên CVAT (tự động hoặc tay) → các task mục 8.2; task Pilot có mask gợi ý.
3. Sau thí nghiệm: Lấy kết quả → Đo → trang So sánh đủ mIoU, clicks/object, giây/object, time saved + khối AI so với nhãn cuối.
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
| Token người dùng thường không tải được log CVAT | A-03 trả 403 | Đo dự phòng FR-C11; hoặc người dùng tự export log trên CVAT rồi upload (endpoint 14) |
| Lộ token CVAT / tài khoản | Token xuất hiện trong log, DB rõ | SEC-06, 12 + test; lộ thật → người dùng thu hồi token trên CVAT, xóa kết nối |
| Phần đăng nhập ăn thời gian của 3 điểm chấm | B-11…14 trễ quá ngày 3 | Giữ phạm vi tối thiểu mục 10.1; không thêm quên mật khẩu, xác thực email, OAuth |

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
| 2.4 | 2026-12-06 | Theo kế hoạch Backend (`docs/superpowers/plans/2026-12-06-backend-db.md`): `images.frame_index` → `pilot_frame` + `baseline_frame`; thêm `images.half`, `images.error`, `batches.updated_at`; `cvat_tasks.job_ids/stage/state` → `jobs jsonb` (API giữ nguyên); job theo nửa H1/H2 (8.2, 9.2, file `experiment_H1/H2.txt`); CORS qua `CORS_ORIGINS`; mã lỗi 422/502; Backend được import `m26pipeline.types`, `m26pipeline.config` |
| 2.5 | 2026-12-06 | **Mô hình người dùng cá nhân**: đăng nhập web (email + mật khẩu), mỗi người nối CVAT của mình bằng access token (mã hóa), batch thuộc về người tạo; bỏ giao job/organization/token hệ thống; Cổng D tự duyệt; Baseline chỉ ở batch thí nghiệm (`baseline`, `baseline_half`), thí nghiệm chéo = 2 người dùng chọn ngược nửa; khối `ai_vs_final` + mốc Baseline; **mục 10.1 Quy chuẩn bảo mật SEC-01…14**; endpoint 19–26; bảng `users`, `sessions`, `cvat_connections`, `login_attempts`; FR-B14…21, F12…14, C-16, B-11…16, F-09…11 |
| **3.0** | 2026-12-06 | Sửa theo review góc nhìn Backend + Frontend (~75 góp ý): **task CVAT mới** (`pilot_h1/h2`, `baseline_h1/h2`, `review_green`; Xanh tự nhận) để chia chéo H1/H2 được; hợp đồng **1.1.0 đã có trong code**; split `gold_calib/gold_report`; bảng chuyển trạng thái + xử lý khởi động lại; mã HTTP; **JSON mẫu đủ 19 endpoint**; thêm `GET /meta`; bảng `task_frames`, `images.half/error`, khóa duy nhất; cách tính Pilot/GT/thời gian duyệt; chế độ giả rõ ràng; Frontend: `envDir`, màu, định dạng số, nhãn VN, thanh 6 bước, mock đổi trạng thái |
| 3.1 | 2026-12-06 | Nguồn GT: semantic seg_maps (không có ins_seg trên trang tải), box 100K cho tập train (mục 4.3) |
| 3.2 | 2026-12-06 | Cổng C: điểm ảnh = 1 − trung bình P(sai), ngưỡng theo chế độ (hiệu chỉnh gold_calib); FR-C11 đo theo người; FR-C13b học lại QC; mẫu Xanh tối thiểu 1 ảnh; Sorting Predefined |
| **4.0** | 2026-12-07 | **Chốt sơ đồ mới "thêm fine-tune ở 3 điểm, gộp 5 ô"**: fine-tune YOLO-World + decoder SAM2 ở GĐ0 trên seed; khởi động QC từ seed (IoU < 0,7 = sai); học lại YOLO-World + SAM2 + QC chỉ trên nhãn người xác nhận; batch sau ưu tiên ảnh khó; kho GT 3 phần seed / pool / test vàng (gold_calib + gold_report). Hợp đồng 1.2.0: `segment(..., sam_version)`; `p6_rounds.py` |
| **4.1** | 2026-12-07 | Gộp với SRS **2.4/2.5** của Backend (PR #2, code đã merge): mục 6, 7, 8, 9.2, 10.1, 11.2, 11.3 theo 2.5 – tài khoản web, mỗi người nối CVAT của mình, task `pilot_red/yellow/green` + `baseline` (`baseline_half`), Cổng D tự duyệt, `ai_vs_final`, SEC-01…14; **bỏ** thiết kế task `pilot_h1/h2`, `baseline_h1/h2`, `review_green` của 3.0. Pipeline (mục 0–5, 4.1) giữ 4.0; định nghĩa mIoU/GT giữ 4.0; thêm C-16 |
| **4.2** | 2026-12-11 | Giai đoạn đo (Backend): lấy lại/upload lại/đo lại khi đã `measured` (xoá số cũ); endpoint **#28** kiểm tra trước khi đo, **#29** số liệu theo ảnh (+ CSV); `compare` thêm góc nhìn "ảnh đã mở", `scope`, `warnings`, `data_quality`, `experiment_report`; ảnh có `branch`, mẫu duyệt chỉ ở nhánh Pilot; **9.3 báo cáo gộp A + B** (`scripts/report_experiment.py`, `verdict`); 8.1 server CVAT tự nhận diện (`batches.cvat_server`), báo cáo gộp chỉ chặn khi khác công cụ SAM2 |
| **4.4** | 2026-12-12 | **Lưu ảnh lên cloud** (kế hoạch 12/12): bỏ "lưu trữ R2/S3" và "xóa batch" khỏi ngoài phạm vi; `M26_STORAGE=s3` + biến `S3_*`; cột `images.bytes`; endpoint **#31** xóa batch, **#32** Ảnh của tôi, **#33** ảnh gốc; trang web "Ảnh của tôi"; `scripts.migrate_to_cloud` |
| **4.3** | 2026-12-12 | Trang Tổng quan kiểu dashboard (kế hoạch `docs/noi-bo/ke-hoach/ke-hoach-tong-the-giao-dien-2026-12-12.md`): `GET /batches` thêm `baseline`, `baseline_half`, `review_count`; endpoint **#30** `GET /metrics/history` |
