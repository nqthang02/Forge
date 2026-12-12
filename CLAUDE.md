# CLAUDE.md – Ngữ cảnh dự án M26

File này giúp Claude Code (và thành viên mới) nắm nhanh ngữ cảnh. Cập nhật mục **Tiến độ** sau mỗi buổi làm.

> **Đọc thêm khi bắt đầu phiên mới (theo thứ tự):** `docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md` (SRS chung) →
> `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-12.md` (hoàn tất Gói A `v13` YOLO26-X + SAM2.1-S + 8-conf + `qc-13` 6 đặc trưng, chấm 150 ảnh VN, đặt làm mặc định toàn hệ thống) →
> `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-10.md` (hoàn tất v12 YOLO26-L 40ep) →
> `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-09.md` (vòng 8–9 BDD+IDD, sửa Cổng B/tiling, chuẩn bị vòng 10 & 200 ảnh Việt Nam) →
> `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-07.md` (sơ đồ chốt MỚI: fine-tune 3 điểm, chạy vòng trên Kaggle) →
> `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-06.md` (sơ đồ chốt, bỏ DINO, PostgreSQL, CVAT 2.76.0) →
> `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-05.md` (phiên đầu). Mỗi nhật ký có mục **những đề xuất đã bị gạt đi (đừng đề xuất lại)**.
> Chỗ nào nhật ký 05/12 mâu thuẫn với 06/12 hoặc SRS thì theo bản mới.

## 1. Dự án là gì
- **Build phase 8 ngày** (bắt đầu 2026-12-05), đề **M26 – SAM/SAM2 Assisted Segmentation** (mức Nâng cao).
- Bài toán: AI tạo mask gợi ý từ box/point, annotator chỉnh trên **CVAT** (`cvat.edufun.ai`).
- Dữ liệu: **BDD100K segmentation**. Đầu ra: demo app / CVAT workflow + so sánh thời gian.
- Chỉ số (Baseline → Pilot): **mIoU, clicks/object, time saved**. Đề bài gốc: `docs/02-dac-ta-thiet-ke/de-bai-M26.md`.
- **Đây là sản phẩm demo.** Trọng tâm là **quy trình và bài toán**, không phải hạ tầng.

## 2. Quy trình (xương sống của dự án)
**Sơ đồ CHỐT 07/12: "Quy trình M26 thêm fine-tune ở 3 điểm, gộp 5 ô"** (thay sơ đồ 06/12). Chi tiết: `docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md` mục 4.1.
File sơ đồ: **`docs/02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf`** (bản 07/12).

```
Kho GT BDD100K 3 phần không trùng ảnh: seed (train.txt 1.500) · pool (pool.txt 1.476) · test vàng (gold_calib+gold_report 200,
                                       chỉ đánh giá, không train, không chỉnh ngưỡng)
GĐ 0 Chuẩn bị:   Chốt phạm vi → Model v0 (YOLO-World + SAM2 gốc) → [mới] Fine-tune v1 (YOLO-World + decoder SAM2 trên seed,
                 box nhiễu ±5–10%; đo v0 và v1 trên test vàng) → [mới] Khởi động QC (v1 trên seed, IoU<0,7 = sai)
                 → Cài CVAT + Nuclio (deploy SAM2 v1, log)
GĐ 1 Nạp dữ liệu: Tạo batch + kiểm tra (ảnh từ pool, loại ảnh lỗi)
GĐ 2 AI:          YOLO-World v1 (ngưỡng thấp + lọc box nhỏ) → SAM2 v1 → Cổng C learned QC → Xanh 5% / Vàng 20% / Đỏ 100%
GĐ 3 Người:       Annotator (CVAT, SAM2 v1 hỗ trợ) → Cổng D duyệt theo rủi ro + mẫu GT · Baseline: polygon tay, không AI
GĐ 4 Đầu ra/học:  Xuất dataset COCO · Kho phản hồi · Báo cáo (mIoU, clicks, bảng 2×2)
                 → Học lại sau batch: YOLO-World + SAM2 + QC, CHỈ nhãn người xác nhận (Đỏ, Vàng, mẫu kiểm tra)
Vòng phản hồi:   QC mới → Cổng C · v2 chỉ khi tốt hơn trên test vàng · vòng tiếp ưu tiên ảnh khó
Code: pipeline/scripts/p6_rounds.py (mỗi vòng = trọn GĐ1→GĐ4, sao lưu mỗi giai đoạn; Kaggle/Colab GPU)
Hướng mở rộng (KHÔNG làm): Grounding DINO, fine-tune encoder SAM2, R2, tự chỉnh ngưỡng
```

Ba điểm phải làm tốt nhất:
1. **Cổng C Đỏ/Vàng/Xanh có kiểm chứng bằng GT** (ảnh Đỏ phải có mIoU thấp thật).
2. **Thí nghiệm Baseline vs Pilot sạch**: cùng bộ ảnh, hoán đổi thứ tự người làm, đo bằng log CVAT.
3. **Vòng cải tiến có số liệu**: ít nhất 1 vòng v0 → v1 trên tập test vàng.

## 3. Phân công và ranh giới
| Thư mục | Phụ trách | Ghi chú |
|---|---|---|
| `pipeline/` (package `m26pipeline`) | **Người làm Pipeline** (chủ của phiên Claude này) | AI pipeline, QC, metrics, fine-tune |
| `backend/` | Nhóm Backend | FastAPI + PostgreSQL, 26 API theo SRS 6.3 (có tài khoản web, SRS 2.5/4.1), gọi `m26pipeline` |
| `frontend/` | Nhóm Frontend | React + Vite, 3–4 trang: Batch, Phân loại, So sánh (+ Tổng quan) |
| `cvat/`, `experiments/` | Pipeline | Nhãn CVAT, hướng dẫn annotator, kết quả thí nghiệm |

- Mỗi người chỉ sửa thư mục của mình.
- **Không họp.** Pipeline tự quyết hợp đồng (`pipeline/m26pipeline/types.py`), xong phần nào thì báo backend; ghi thay đổi vào `pipeline/CHANGELOG.md`.
- Backend chỉ import từ `m26pipeline` (11 hàm + tiện ích trong `pipeline/m26pipeline/__init__.py`, hợp đồng 1.1.0).
- **SRS chung của nhóm: `docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md`** (API, bảng DB, quy ước CVAT, chỉ số). Làm khác SRS thì sửa SRS trước, báo nhóm.
- Backend/frontend **giữ đơn giản**: không Alembic, không hàng đợi. Ảnh có thể lưu cloud chuẩn S3 (B2/R2) khi `M26_STORAGE=s3` (SRS 4.4, 12/12). Database: **PostgreSQL 16** (docker compose, `DATABASE_URL` trong `.env`), chỉ Backend ghi DB; Pipeline không đụng DB.
- CVAT server `cvat.edufun.ai` = **v2.76.0** (2026-12-06) → `cvat-sdk==2.76.0`. Mỗi người dùng web tự nối CVAT của mình (token mã hóa trong DB); Backend tạo task qua `cvat-sdk` trong tài khoản đó: `pilot_red/yellow/green` + `baseline` (chỉ batch thí nghiệm, nửa `baseline_half`) – SRS 4.1 mục 8.2; luôn có đường làm tay dự phòng.
- Frontend **không làm công cụ vẽ mask**; sửa nhãn làm trong CVAT, web chỉ mở link.

## 4. Quy ước dữ liệu (đã chốt)
- bbox `[x, y, w, h]` pixel (COCO) · `image_size = (height, width)` · mask = COCO RLE nén · điểm 0..1 · thời gian = giây.
- 8 lớp BDD100K: `pedestrian, rider, car, truck, bus, train, motorcycle, bicycle` (dùng `pedestrian`, không phải `person`; khi tạo prompt cho YOLO-World thì map sang "person").
- Rủi ro: `red | yellow | green`. Lý do loại ảnh: `not_found, corrupt, wrong_format, wrong_size, blurry`.

## 5. Môi trường và quyết định kỹ thuật
- Máy local: **không có GPU NVIDIA** (AMD Ryzen 5 PRO 215, 6 nhân, RAM 11.7 GB, Windows 11, Python 3.12).
- Dùng **`ultralytics` cho cả YOLO-World (`yolov8s-worldv2.pt`) và SAM2 (`sam2.1_t.pt`)**, không dùng repo SAM2 gốc (khó cài trên Windows).
- Chạy ở đâu: Phần 1, 3, 4 và pipeline trên 50–100 ảnh → **máy local (CPU)**; fine-tune + đánh giá test vàng → **Kaggle Notebook GPU miễn phí** (đủ dùng, không cần trả phí).
- Dữ liệu: **BDD100K bộ 10K** (Images + Instance Segmentation labels) từ bdd-data.berkeley.edu, giải nén vào `data/raw/bdd100k/`. 50 ảnh thí nghiệm + 200 ảnh test vàng lấy từ val; 1.000–2.000 ảnh train để fine-tune.
- `data/`, `models/`, `.env` không commit. Token CVAT do người dùng tự điền vào `.env`.

## 6. Kế hoạch Pipeline: 5 phần × 5 ngày (sau đó 3 ngày ghép nối, thí nghiệm thật, deploy, sáng tạo)
| Phần | Việc | Hàm / script |
|---|---|---|
| 1. Dữ liệu | 1.1 cài môi trường · 1.2 BDD100K → COCO · 1.3 chia dữ liệu · 1.4 kiểm tra ảnh | `bdd100k_to_coco`, `make_splits`, `validate_images` · `p1_prepare_data.py` |
| 2. AI tạo nhãn | 2.1 YOLO-World · 2.2 Cổng B · 2.3 SAM2 · 2.4 chạy thử 20 ảnh | `detect`, `qc_boxes`, `segment` · `p2_run_pipeline.py` |
| 3. Lên CVAT | 3.1 xuất COCO · 3.2 import CVAT · 3.3 task Baseline · 3.4 overlay | `to_coco`, `render_overlay` · `p3_export_cvat.py` |
| 4. Đo lường ★ | 4.1 mIoU · 4.2 log CVAT · 4.3 thử 5+5 ảnh · 4.4 oracle box (SAM2 + box GT) | `compute_miou`, `parse_cvat_logs` · `p4_measure.py` |
| 5. QC + model | 5.1 learned QC (hồi quy logistic, 4 đặc trưng) · 5.2 train 1 lần trên phần hiệu chỉnh + chốt ngưỡng · 5.2b đường công sức–sai sót (rule vs learned) · 5.3 fine-tune YOLO-World · 5.4 v0 vs v1 trên test vàng | `qc_masks`, `finetune`, `evaluate_gold` · `p5_qc_and_train.py` |

Mốc an toàn: **xong Phần 4 là đủ 3 chỉ số đề yêu cầu**. Phần 5: 5.1–5.2 bắt buộc, 5.2b nên có, 5.3–5.4 có thể dời.
Learned QC: 4 đặc trưng `box_mask_iou`, `sam_score`, kích thước, `suspect`; nhãn "sai" = IoU < 0.5 so với GT; báo số bằng cross-validation.
Rủi ro cần kiểm tra sớm: CVAT đã bật ghi log sự kiện chưa (cần cho clicks/thời gian); đặt lịch annotator cho ngày 7.

## 7. Tiến độ
- ✅ Dựng cấu trúc repo; hợp đồng `types.py`; 11 hàm công khai (chưa làm thì báo `NotImplementedError`).
- ✅ 1.4 `validate_images` + bộ mã hóa RLE (`m26pipeline/utils/rle.py`). Chạy test: `cd pipeline && .venv/Scripts/python -m pytest`.
- ✅ 1.1 `pipeline/.venv` (torch 2.15 CPU, ultralytics 8.4, pycocotools); cache pip ở `.cache/` (ổ D). Model v0 trong `models/pretrained/` (`scripts/p1_download_models.py`).
- ✅ 1.2 `bdd100k_to_coco`, 1.3 `make_splits`, script `p1_prepare_data.py` (đã chạy thử trên dữ liệu giả); 16 test qua.
- ✅ 2026-12-06: chốt sơ đồ quy trình (bỏ Grounding DINO; v0 = YOLO-World zero-shot; chỉ fine-tune YOLO-World).
- ✅ 2026-12-06: SRS **3.0** (đã review góc nhìn Backend/Frontend), hợp đồng Pipeline **1.1.0** (C-04 ✅). Kế tiếp: C-05 (Phần 2), chờ BDD100K.
- ✅ 2026-12-06: **thư mục này là repo bài làm** (không dùng repo Labelpilot của nhóm). SRS v2.0 + dọn cấu trúc.
- ✅ 2026-12-06 (đêm): **chạy thật Phần 1–5** trên BDD100K (GT từ semantic seg_maps). v0 gold_report mIoU 0,522; oracle box 0,822;
  qc-1 AUC 0,79; Cổng C kiểm chứng Đỏ < Vàng < Xanh trên gold_report; SRS **3.2**, CHANGELOG **0.6.1**, 49 test qua.
  Chi tiết + việc còn chờ người: `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-06.md` mục 9.
- ✅ 2026-12-07: **chốt sơ đồ mới "fine-tune ở 3 điểm"** (SRS 4.0, hợp đồng 1.2.0, CHANGELOG 0.7.0). `p6_rounds.py` chạy nhiều vòng
  trên Kaggle GPU (Kaggle CLI, token ở `~/.kaggle/access_token`), sao lưu mỗi giai đoạn. Xem `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-07.md`.
- ✅ 2026-12-07 (tối): vòng 6–7 trên Colab (pool +3.864 ảnh, test lớp khó 160 ảnh, ảnh 960) → **v8 được nhận**: mIoU test vàng
  0,658 (v0 0,529), lớp khó trên test lớp khó 0,202 → 0,244. **Bộ dùng cho test thật: v8 + sam_v8 + qc-8** (Drive `Vong7/`,
  không commit model). Tổng kết: `experiments/results/rounds/TONG_KET.md`.
- ✅ 2026-12-08: merge main (Backend 2.5 của Nam: tài khoản web, mỗi người nối CVAT, task `pilot_red/yellow/green` + `baseline`)
  → **SRS 4.1**. Pipeline: `compare_ai_final` (C-16), ngưỡng Cổng C chốt từ seed, `p7_prepare_pilot.py` (`gold_v0_v1.json`
  active v8, `experiment_H1/H2.txt`). 53 test qua. **Chờ Nam sửa 7 lỗi**: `docs/ban-giao/yeu-cau-sua-backend-2026-12-08.docx`
  (chặn: `segment` thiếu `sam_version`, chọn model theo `gold_v0_v1.json`). Kế tiếp: thí nghiệm Baseline vs Pilot trên CVAT.
- ✅ 2026-12-09: hoàn tất **Vòng 8–10 (9.092 ảnh = 4.092 BDD + 5.000 IDD)**. `v11` đạt kỷ lục trên toàn bộ tập đo lớn
  (Test IDD **0,575**, `gold_hard` 160 ảnh **0,257**, SAM2 oracle **0,8777**, gộp 500 BDD+IDD **60,1%** vs v0 44,0%),
  nhưng `accept_boot` chặn duy nhất do 5 ảnh `rider` test vàng → active tự động `v9 + qc-11`. Đã sửa Cổng B (miễn trừ cặp
  đồng tồn tại `rider` + xe hai bánh), cài `tiling` tùy chọn, thêm `p9_eval_vn.py` chấm 200 ảnh VN, và chuẩn bị nhánh nâng cấp
  Detector **`v12 (yolo26l.pt)` + `sam_v12` + `qc-12`** (`p6_v12_yolo26.py`, `colab_v12_yolo26.ipynb`, giữ nguyên backup YOLO-World).
  Chi tiết: `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-09.md`.
- ✅ 2026-12-10: hoàn tất **Vòng 11 (`v12` YOLO26-L · 18ep & 40ep + `sam_v12` + `qc-12`)** trên 9.092 ảnh BDD+IDD — cả 2 mốc đều **NHẬN ✅** trước cả `v11` và `v9`. Bản `v12 (40ep)` phá mốc 60% IDD (**60,43%**), kỷ lục Gộp 500 (**62,93%**, +18,94% vs v0), SAM2 oracle **87,87%**, BDD vàng **66,67%** (cần người 32,0%, IDD cần người 69,0%). Chi tiết: `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-10.md`.
- ✅ 2026-12-12: hoàn tất **Vòng 12 – Gói A (`v13` YOLO26-X · 25ep @ 1280 + `sam_v13/sam2.1_s.pt` 3ep + 8 ngưỡng `conf` + `qc-13` 6 đặc trưng)**, sửa triệt để lỗi CVAT RLE `"iscrowd": 1`, gộp kiểm chứng 150 ảnh Test Vàng Việt Nam (0 lệch tọa độ). **`v13` NHẬN ✅** trước `v12`: BDD vàng **68,76%** (lớp khó **29,33%**), IDD 300 **61,81%** (**61,84%** @ 960, lớp khó **40,18%**), Gộp 500 **64,59%** (+20,60% vs v0), Test Vàng VN 150 ảnh **56,23%** (lớp khó **37,68%**, `motorcycle 66,4%`, `rider 66,3%`, +5,70% vs `v12 @ 640`), Cổng C BDD cần người **30,5%** (`69,5%` Xanh). Đã đặt **`v13 + sam_v13 + qc-13 + imgsz=960 + 8-conf`** làm mặc định toàn hệ thống (`default.yaml`, `gold_v0_v1.json`, `qc_by_risk.json`, `models_seed.py`, `ModelsPage.tsx`) và soạn `docs/noi-bo/bao-cao/TEMPLATE_BAO_CAO_VA_SLIDE_M26.md`. Chi tiết: `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-12.md`.

## 8. Tài liệu liên quan
- `docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md`: **SRS chung v2.0** – yêu cầu, ranh giới file, hợp đồng H1–H3, **chia việc C/B/F/A theo ngày** (mục 11).
- `docs/02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf`: **sơ đồ đã chốt 07/12** (fine-tune 3 điểm).
- `docs/noi-bo/ke-hoach/ke-hoach-pipeline-checklist.md`: checklist chi tiết việc của Pipeline; đánh dấu khi xong.
- Repo nhóm `github.com/NamhocFPT/Labelpilot` (clone ở `../Labelpilot`, không sửa): SRS khác (31 FR, 3 tuần, editor web). Đã lấy vài ý vào SRS v2.0; người dùng chọn **không** theo repo đó.
- Project cũ `../m26-sam-annotator` là **dự án riêng, không trộn chung, không sửa**.
- Bản nháp gốc của sơ đồ và đặc tả nằm ở `D:\Vin AI Thực Chiến Khóa 5\Lab\`.

## 9. Lệnh thường dùng
```bash
cd pipeline && .venv/Scripts/python -m pytest          # chạy test pipeline (venv ở pipeline/.venv)
cd backend && uvicorn app.main:app --reload       # chạy backend
cd frontend && npm run dev                        # chạy frontend
```

## 10
Phải đảm bảo là bám vào quy trình và model sau khi train phải thông mình và chính xác hơn nha. Đảm bảo cho tôi 2 điều này để tránh làm lạc luồng

Lưu ý là không train trên cpu của máy anh, chỉ train với kaggle trực tiếp(hoặc call API)
