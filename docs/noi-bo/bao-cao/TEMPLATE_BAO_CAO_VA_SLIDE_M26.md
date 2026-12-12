# TEMPLATE BÁO CÁO TỔNG KẾT & SLIDE DEMO — DỰ ÁN M26
> **Tên đề tài:** M26 – SAM/SAM2 Assisted Segmentation (Mức độ: Nâng cao)  
> **Trạng thái file:** Đã điền đủ số liệu thật từ `v0 → v12 → v13` (Gói A) và kiểm chứng trên 150 ảnh Test Vàng Việt Nam. Chỉ còn phần **Thí nghiệm Baseline vs Pilot từ log CVAT** (Mục 6) chờ điền sau khi nhóm gán xong.

---

# PHẦN A — TEMPLATE BÁO CÁO TỔNG KẾT (REPORT)

## 1. Thông tin chung & Đặt vấn đề
- **Nhóm thực hiện:** `[TODO: Họ tên & vai trò từng thành viên – Pipeline / Backend / Frontend / Annotator]`
- **Thời gian thực hiện:** Build Phase 8 ngày (`05/12/2026 – 12/12/2026`)
- **Bài toán:** Gán nhãn phân đoạn (Instance Segmentation) cho ảnh giao thông đô thị theo 8 lớp chuẩn BDD100K (`pedestrian, rider, car, truck, bus, train, motorcycle, bicycle`) bằng polygon tay tốn rất nhiều công sức và dễ sai sót ở cảnh đông xe máy.
- **Mục tiêu M26:** Xây dựng quy trình **AI-assisted Segmentation (Detector → SAM2 → Learned QC → CVAT → Vòng phản hồi học lại)** và chứng minh bằng thực nghiệm có kiểm chứng trên 3 chỉ số đề bài yêu cầu:
  1. **Chất lượng nhãn (`mIoU`)** — cả chất lượng gợi ý AI và chất lượng nhãn cuối sau khi người sửa.
  2. **Số thao tác (`clicks/object`)** — giảm công vẽ tay so với Baseline.
  3. **Thời gian tiết kiệm (`time saved %`)** — tính cả thời gian sửa lẫn thời gian duyệt (review).

---

## 2. Dữ liệu & Kỷ luật chống rò dữ liệu
| Tập dữ liệu | Vai trò | Số lượng ảnh | Nguồn | Ghi chú kỷ luật |
|---|---|---:|---|---|
| **Seed BDD100K** (`train.txt`) | Fine-tune ban đầu + khởi động QC + chốt ngưỡng 30/70 | 1.500 | BDD100K 10K train | Không trùng test |
| **Pool BDD + IDD** (`confirmed`) | Học lại qua các vòng phản hồi | 7.592 *(2.592 BDD + 5.000 IDD)* | BDD100K + IDD (Ấn Độ) | Chỉ học nhãn đã xác nhận |
| **Test Vàng BDD** (`gold_calib + gold_report`) | Đánh giá độc lập | 200 | BDD100K 10K val | **Khóa cứng:** không train, không chỉnh ngưỡng |
| **Test Lớp Khó BDD** (`gold_hard`) | Đánh giá lớp hiếm (`rider, motorcycle, bicycle, train`) | 160 | BDD100K 10K train (tách riêng) | **Khóa cứng** |
| **Test Miền Đông Xe Máy** (`idd_test`) | Đánh giá đường châu Á dày đặc xe máy | 300 | IDD val | **Khóa cứng** |
| **Test Vàng Đường Phố Việt Nam** | Kiểm chứng thực tế tại Việt Nam | 150 *(Hiếu 50 · Nam 50 · Thảo 50; sẵn sàng gộp 200 khi thêm Thắng)* | 18 video 4K POV/dashcam (HN, HCM, ĐN, HP, NB) | **Khóa cứng:** 2.294 object + 6 crowd, 0 lệch tọa độ/EXIF/RLE |
| **Tập Thí Nghiệm Baseline vs Pilot** | Đo thời gian & clicks thật trên CVAT | `[TODO: 50 ảnh (25 H1 + 25 H2)]` | `[TODO: BDD experiment / ảnh VN]` | Hoán đổi thứ tự người làm |

---

## 3. Kiến trúc hệ thống & Quy trình 4 Cổng kiểm soát chất lượng
*(Đính kèm sơ đồ chốt: `docs/02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf`)*

1. **Giai đoạn 1 — Nạp dữ liệu (Cổng A):** Tự động loại ảnh lỗi (`not_found, corrupt, wrong_format, wrong_size, blurry, test_leak`).
2. **Giai đoạn 2 — AI tạo nhãn gợi ý + Phân luồng rủi ro:**
   - **Detector (`YOLO26-L / YOLO26-X`):** Phát hiện box 8 lớp (ngưỡng thấp + tùy chỉnh theo lớp).
   - **Cổng B (`qc_boxes`):** NMS theo lớp, lọc box quá nhỏ, khử nắp capo xe mình, luật gắn `rider`, **miễn trừ cặp đồng tồn tại `(rider, motorcycle/bicycle)`** để không xóa nhầm góc nhìn sau/trước.
   - **Segmentation (`SAM2.1-t / SAM2.1-s`):** Sinh mask RLE từ box (encoder giữ nguyên, chỉ fine-tune decoder với box nhiễu ±5–10%).
   - **Cổng C (Learned QC — `qc-12` 4 đặc trưng → `qc-13` 6 đặc trưng):** Dự đoán xác suất mask sai `P(sai)` (nhãn sai khi `IoU < 0.70`) → tính điểm ảnh `1 − mean(P(sai))` → phân 3 luồng:
     - **Đỏ:** 100% annotator sửa.
     - **Vàng:** Sửa + 20% vào mẫu duyệt.
     - **Xanh:** Tự nhận + 5% vào mẫu duyệt Cổng D.
3. **Giai đoạn 3 — Annotator (CVAT) & Cổng D (Duyệt theo rủi ro):**
   - **Nhánh Pilot:** Nhận mask AI gợi ý trên CVAT, tập trung sửa ảnh Đỏ/Vàng.
   - **Nhánh Baseline:** Vẽ polygon tay hoàn toàn, **cấm công cụ AI** (tự kiểm tra qua log CVAT).
   - **Cổng D:** Nếu tỷ lệ lỗi mẫu Xanh > 5% → cảnh báo và duyệt toàn bộ luồng Xanh.
4. **Giai đoạn 4 — Đầu ra, Kho phản hồi & Học lại có kiểm chứng:**
   - Xuất COCO 1.0, đối chiếu `compare_ai_final` (`kept / edited / deleted / added`).
   - Chỉ học lại trên nhãn người xác nhận; chỉ nhận model mới khi vượt kiểm định **Bootstrap 90% CI** trên các tập test khóa cứng.
5. **Ứng dụng Demo Full-Stack:**
   - **Backend:** FastAPI + PostgreSQL 16 (26 API theo SRS 4.1, kết nối CVAT qua `cvat-sdk==2.76.0`).
   - **Frontend:** React + Vite (quản lý Batch, Phân luồng Đỏ/Vàng/Xanh, So sánh Baseline vs Pilot, Quản lý Model).

---

## 4. Kết quả Cải tiến Model qua các Vòng (`v0 → v12 → v13`)

### 4.1. Tiến bộ trên bộ chuẩn BDD100K & IDD (9.092 ảnh train)
| Phiên bản | Kiến trúc Detector + SAM2 | BDD vàng 200 | BDD lớp khó | Lớp khó 160 | IDD 300 mIoU | IDD lớp khó | SAM2 Oracle | Gộp 500 (BDD+IDD) | Kết luận cổng |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **v0** (gốc) | YOLOv8s-World + SAM2.1-t | 0.5286 | 0.1250 | 0.1924 | 0.3808 | 0.2052 | 0.8218 | 0.4399 | Mốc đầu |
| **v8** (Vòng 7, chỉ BDD) | YOLOv8s-World + sam_v8 | 0.6580 | 0.2130 | 0.2440 | 0.4000 | 0.2110 | 0.8750 | 0.5032 | ✅ Nhận |
| **v9** (Vòng 8, +IDD) | YOLOv8s-World + sam_v9 | 0.6474 | 0.2733 | 0.2328 | 0.5294 | 0.3213 | 0.8772 | 0.5766 | ✅ Nhận |
| **v11** (Vòng 10, 9.092 ảnh) | YOLOv8s-World + sam_v11 | 0.6407 | 0.2546 | 0.2569 | 0.5750 | 0.3615 | 0.8777 | 0.6013 | ❌* (chạm trần 13M) |
| **v12** (Vòng 11 · 40ep) | **YOLO26-L (960) + sam_v12 (t)** | 0.6667 | 0.2732 | 0.2740 | 0.6043 | 0.3969 | **0.8787** | 0.6293 | ✅ Nhận (+18.94% vs v0) |
| **v13** (Gói A · Vòng 12 · 25ep) | **YOLO26-X (1280→960) + sam_v13 (s) + 8-conf** | **0.6876** | **0.2933** | 0.2648 | **0.6181** *(0.6184 @ 960)* | **0.4018** | 0.8779 | **0.6459** | **✅ Nhận (+20.60% vs v0 · +1.66% vs v12)** |

### 4.2. Kiểm chứng thực tế trên tập Test Vàng Đường Phố Việt Nam (`150 ảnh` · 0 ảnh VN trong train)
*(Trích trực tiếp từ `experiments/results/rounds/Vong12_v13/round_12_v13.json` · đã sửa lỗi CVAT RLE `iscrowd`)*

| Model / Cấu hình | mIoU VN | Lớp khó VN | SAM2 Oracle VN | car | motorcycle | rider | pedestrian | bus | Giây/ảnh (GPU) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `v12 @ imgsz=640 (conf=0.10)` *(cũ)* | 0.5053 | 0.3229 | 0.8502 | 0.726 | 0.570 | 0.622 | 0.193 | 0.315 | 0.49 |
| `v12 @ imgsz=960 (conf=0.10)` | 0.5426 | 0.3634 | 0.8502 | 0.742 | 0.606 | 0.651 | 0.220 | 0.429 | 0.35 |
| `v12 @ imgsz=960 + 8-conf` | 0.5619 | 0.3542 | 0.8502 | **0.770** | 0.606 | 0.631 | 0.217 | 0.485 | 0.29 |
| `v13 Gói A @ 1280 + 8-conf` | 0.5565 | 0.3643 | **0.8520** | 0.760 | 0.647 | 0.655 | 0.192 | 0.518 | 0.51 |
| **`v13 Gói A @ 960 + 8-conf` *(chốt mặc định)*** | **0.5623** | **0.3768** | **0.8520** | 0.765 | **0.664** | **0.663** | 0.195 | **0.558** | **0.29** |

> **Nhận xét kỹ thuật nổi bật:** Riêng nâng độ phân giải `640 → 960` + 8 ngưỡng `conf` kéo `v12` tăng ngay **+5.66%** trên ảnh VN; chuyển sang `v13` (YOLO26-X + SAM2.1-S) ở `imgsz=960` tiếp tục đẩy lớp khó VN lên **37.68%** (`motorcycle` +9.4%, `rider` +4.1%, `bus` +24.2%, `bicycle` 0.034 → 0.213 so với `v12 @ 640`) trong khi nhanh gấp đôi `1280`.

---

## 5. Kiểm chứng Cổng C (Learned QC Đỏ / Vàng / Xanh bằng GT)
Tiêu chí cốt lõi: **mIoU Đỏ < mIoU Vàng < mIoU Xanh** (ảnh bị báo Đỏ phải thật sự kém hơn ảnh Xanh).

| Model QC | AUC CV | Tập đo | Đỏ (% ảnh · mIoU) | Vàng (% ảnh · mIoU) | Xanh (% ảnh · mIoU) | Tỷ lệ cần người | Đạt thứ tự Đỏ < Vàng < Xanh? |
|---|---:|---|---|---|---|---:|---|
| **qc-12** (4 đặc trưng) | `0.8571` | BDD vàng 200 | 4.5% (`0.4819`) | 27.5% (`0.5876`) | 68.0% (`0.7109`) | 32.0% | ✅ Đạt |
| **qc-12** (4 đặc trưng) | `0.8571` | IDD 300 | 33.0% (`0.5393`) | 36.0% (`0.6176`) | 31.0% (`0.6580`) | **69.0%** | ✅ Đạt |
| **qc-13** (6 đặc trưng: `+class_id`, `+neighbor_iou`) | `0.8504` | BDD vàng 200 | 5.0% (`0.4955`) | 25.5% (`0.6468`) | **69.5% (`0.7164`)** | **30.5%** | ✅ Đạt *(tách nét nhất)* |
| **qc-13** (6 đặc trưng) | `0.8504` | IDD 300 | 37.7% (`0.5637`) | 37.0% (`0.6429`) | 25.3% (`0.6628`) | 74.7% | ✅ Đạt |
| **qc-13** (6 đặc trưng, zero-shot VN) | `0.8504` | Test Vàng VN 150 | 35.3% (`0.5632`) | 30.7% (`0.5370`) | 34.0% (`0.5674`) | 66.0% | ⚠️ Sát nhau *(domain shift 0 ảnh VN)* |

---

## 6. Kết quả Thí nghiệm Người Thật: Baseline vs Pilot (Đo từ Log CVAT)
*(Điền trực tiếp từ `experiments/results/compare_<tag>.json` xuất bởi `p4_measure.py`)*

- **Thiết kế thí nghiệm:** Cùng bộ ảnh chia 2 nửa H1 / H2, hoán đổi thứ tự giữa các annotator để khử hiệu ứng quen tay; bỏ khoảng nghỉ > 60s (`idle_gap_s`); cộng đầy đủ số đỉnh polygon cho thao tác vẽ tay; kiểm tra log đảm bảo nhánh Baseline không dùng công cụ AI.

| Chỉ số | Baseline (Vẽ tay CVAT) | Pilot (AI + QC + CVAT) | Chênh lệch / Tiết kiệm |
|---|---:|---:|---:|
| **mIoU nhãn cuối** | `[TODO]` | `[TODO]` | `[TODO]` |
| **Thời gian sửa / object (giây)** | `[TODO]` | `[TODO]` | `[TODO]` |
| **Thời gian duyệt Cổng D / object (giây)** | `0.0` | `[TODO]` | *(đã tính gộp vào tổng Pilot)* |
| **Tổng thời gian / object (giây)** | `[TODO]` | `[TODO]` | **`Time saved: [TODO] %`** |
| **Số click / object** | `[TODO]` | `[TODO]` | **`Giảm [TODO] %`** |

**Phân rã theo màu Cổng C (nhánh Pilot):**
- **Luồng Đỏ:** `[TODO]` giây/object · `[TODO]` clicks/object
- **Luồng Vàng:** `[TODO]` giây/object · `[TODO]` clicks/object
- **Luồng Xanh:** `[TODO]` giây/object · `[TODO]` clicks/object (tự nhận, chỉ duyệt mẫu 5%)

---

## 7. Hạn chế, Bài học kỹ thuật & Hướng phát triển
- **Các lỗi thực chiến đã phát hiện & xử lý:**
  1. Cổng B xóa nhầm `rider` chồng `motorcycle` ở góc nhìn sau/trước → miễn trừ cặp đồng tồn tại.
  2. CVAT xuất RLE mask tự đặt `"iscrowd": 1` cho 100% mask → cập nhật ưu tiên `attributes.crowd` toàn pipeline.
  3. Độ phân giải suy luận `640` làm mờ xe máy xa trên ảnh `1280×720` → nâng lên `960`/`1280` + tối ưu 8 ngưỡng `conf` theo lớp.
  4. Mô hình QC 4 đặc trưng báo Đỏ oan trên cảnh xe máy dày đặc VN → nâng lên 6 đặc trưng (`+class_id` OneHot, `+neighbor_iou`).
- **Hạn chế còn lại:** `[TODO: lớp cực hiếm như train/bicycle, ảnh đêm/mưa nặng, tốc độ chạy CPU laptop nếu dùng imgsz=1280]`
- **Hướng mở rộng:** Bổ sung ảnh VN thật đã xác nhận (oversample ×5) vào vòng học kế tiếp; triển khai Nuclio SAM2 interactive trên server GPU; mở rộng sang video tracking bằng SAM2 Memory Bank.

---

# PHẦN B — TEMPLATE DÀN Ý SLIDE DEMO & BẢO VỆ (11 SLIDES)

| Slide | Tiêu đề gợi ý | Nội dung trọng tâm (ngắn gọn, ưu tiên biểu đồ & ảnh) |
|---|---|---|
| **1** | **Trang bìa** | M26 – SAM2-Assisted Segmentation · Tên nhóm · 1 câu tóm tắt kết quả nổi bật (`+XX% mIoU`, tiết kiệm `YY%` thời gian) |
| **2** | **Bài toán & Nỗi đau thực tế** | Ảnh đường phố VN đông xe máy: vẽ polygon tay mất bao nhiêu phút/ảnh? Tại sao dùng AI gốc (`v0`) thôi vẫn chưa đủ? |
| **3** | **Quy trình M26 & 4 Cổng A/B/C/D** | Chèn thẳng sơ đồ `M26_quy_trinh_chot.pdf`; nhấn mạnh **Fine-tune 3 điểm** + **Cổng C chia Đỏ/Vàng/Xanh** |
| **4** | **Kiến trúc AI & Kỹ thuật đặc thù VN** | `YOLO26 → Cổng B (miễn trừ rider+moto) → SAM2.1-S → Cổng C (qc-13 6 đặc trưng)` + xử lý `imgsz=1280` & lỗi CVAT `iscrowd` |
| **5** | **Kỷ luật dữ liệu (0 rò test)** | Sơ đồ chia tách Seed (1.500) · Pool (7.592 BDD+IDD) · 4 tập Test khóa cứng (BDD 200 · Hard 160 · IDD 300 · VN 150/200) |
| **6** | **Kết quả cải tiến `v0 → v12 → v13`** | Biểu đồ đường/cột mIoU từ `0.440 → 0.629 → [v13]` (Gộp 500) + bảng tăng điểm trên **150/200 ảnh VN** |
| **7** | **Ảnh Before / After trực quan** | Ghép song song 2–3 ảnh đường phố VN: `v0` (bỏ sót xe máy/lem mask) vs `v12/v13` (tách nét `rider + motorcycle`) |
| **8** | **Kiểm chứng Cổng C (Đỏ < Vàng < Xanh)** | Bảng/biểu đồ mIoU Đỏ < Vàng < Xanh + `AUC ~0.86+` + tỷ lệ ảnh giảm cần người sửa (`68%` Xanh trên BDD, kết quả `qc-13` trên VN) |
| **9** | **Thí nghiệm Baseline vs Pilot (Log CVAT)** | 3 con số đinh to rõ: **mIoU** · **Clicks/object** · **Time Saved %** (tính cả thời gian review) |
| **10** | **Live Demo Web + CVAT (3 phút)** | *(Xem kịch bản demo bên dưới)* |
| **11** | **Tổng kết, Bài học & Q&A** | 3 điểm làm tốt nhất · Hạn chế trung thực · Cảm ơn & Hỏi đáp |

### Kịch bản Live Demo gợi ý (3 phút)
1. **Phút 1 (Web App):** Tạo batch ảnh đường phố Việt Nam → chạy AI pipeline → hiện bảng phân luồng **Đỏ / Vàng / Xanh** + xem nhanh overlay mask gợi ý.
2. **Phút 2 (CVAT):** Bấm link mở thẳng task **Đỏ** trên CVAT → cho hội đồng thấy mask RLE AI đã ôm sát xe máy/ô tô → chỉnh nhanh 1–2 điểm và lưu.
3. **Phút 3 (So sánh & Quản lý Model):** Quay lại trang **So sánh** & **Models** trên web → chỉ rõ biểu đồ tiến bộ `v0 → v12 → v13` và số đo Baseline vs Pilot từ log CVAT.
