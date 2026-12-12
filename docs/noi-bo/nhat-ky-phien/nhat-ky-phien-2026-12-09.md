# Nhật ký phiên làm việc 2026-12-09 (Vòng 8–9 BDD+IDD, sửa Cổng B/tiling, chuẩn bị Vòng 10 & 200 ảnh Việt Nam)

Ghi lại **diễn biến, số liệu thực tế, quyết định kỹ thuật và các thay đổi** ngày 08–09/12 để mọi thành viên pull repo về đều nắm đủ ngữ cảnh.
Đọc theo thứ tự: `CLAUDE.md` → `docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md` → nhật ký này → `nhat-ky-phien-2026-12-07.md`.

---

## 1. Kết quả chạy train Vòng 8 & Vòng 9 (Colab GPU – BDD + IDD)

### Vòng 8 (IDD đợt 1: +3.000 ảnh train IDD, +300 ảnh test IDD chỉ chấm)
- **Dữ liệu:** 1.500 `seed` BDD + 1.992 `pool` BDD đã xác nhận (vòng 1–7) + **3.000 ảnh IDD** xác nhận ở GĐ3 (Cổng D báo động mẫu Xanh sai `52,8%` → duyệt hết Xanh) = **6.492 ảnh train**.
- **Kết quả (`v9` + `sam_v9` + `qc-9` → ĐƯỢC NHẬN):**
  - Test IDD (300 ảnh): `v8` `0,400` → **`v9` `0,529`** (`+0,129`, CI 90% `[+0,114; +0,144]`); lớp khó IDD `0,211 → 0,321`.
  - Test vàng BDD (200 ảnh): `0,658 → 0,647` (trong mức nhiễu), lớp khó BDD `0,213 → 0,273` (`+0,061` thật).
  - SAM2 oracle: **`0,8772`** (v0 gốc `0,8218`).

### Vòng 9 (IDD đợt 2: +2.000 ảnh IDD mới, tổng train 8.492 ảnh – 160 phút trên Colab)
- **Chuẩn bị:** `scripts/colab_idd_prepare_2.py` lọc 2.000 ảnh IDD train mới (không trùng đợt 1; 60% ca khó ≥ 3 xe hai bánh/người lái, 40% ưu tiên ≥ 3 ô tô để kéo lại `car` BDD).
- **Cấu hình chạy:** `WARM_EPOCHS = 30` (kèm `patience=10`), `SAM_EPOCHS = 3`, `IMGSZ = 960`, `BATCH = 16`, tách thêm mốc sao lưu `r9_learn_yolo` giữa YOLO-World và SAM2.
- **Kết quả ứng viên `v10` vs `v9`:**
  - Test IDD (300 ảnh): `0,529 → 0,574` (**`+0,045` thật**); lớp khó IDD `0,321 → 0,351` (**`+0,030` thật**).
  - Test lớp khó BDD (160 ảnh): `0,233 → 0,242` (`motorcycle` tăng thật `+0,056`: `0,205 → 0,260`).
  - Test vàng BDD `car`: `0,840 → 0,854` (hồi phục hoàn toàn về đỉnh `v8`).
  - SAM2 oracle: **`0,8774`** (cao nhất mọi vòng).
  - **Quyết định của Cổng `accept_boot`: KHÔNG NHẬN `v10`** vì duy nhất `hard_miou` trên test vàng BDD 200 ảnh giảm (`0,273 → 0,226`, CI 90% `[-0,097; -0,009]`, do test vàng chỉ có 5 ảnh `rider` / 7 `motorcycle` / 7 `bicycle` và 5.000 ảnh IDD chiếm 59% tập train).
- **QC-10 ĐƯỢC NHẬN** (133.680 object, AUC CV `0,8575`):
  - Bộ **active hiện tại theo đúng quy trình: `v9` + `sam_v9` + `qc-10`** (`experiments/results/gold_v0_v1.json`).
  - Khi ghép `v9 + qc-10`, tỷ lệ ảnh cần người trên test vàng BDD giảm từ **`53,0% → 45,5%`** (Đỏ `13,5%` mIoU `0,533` < Vàng `32,0%` mIoU `0,585` < Xanh `54,5%` mIoU `0,712`); trên test IDD: Đỏ `0,450` < Vàng `0,544` < Xanh `0,632`.

---

## 2. Rà soát nút cổ chai YOLO-World & Cổng B (không chỉnh ngưỡng trên test)

- Chạy đo chẩn đoán `v8` trên **30 ảnh `seed` (`train`)** có lớp khó (không đụng tập test):
  - **`67 / 74` vật bị bỏ sót (90,5%) là vật nhỏ `< 32 px`** (`pedestrian` 19/20, `car` 40/44, `truck` 3/4, `bus` 3/3, `rider` 1/1, `motorcycle` 1/1).
- Các sửa đổi kỹ thuật đã thực hiện (hợp đồng `CONTRACT_VERSION` giữ `1.2.0`, không phá Backend):
  1. **Cổng B (`pipeline/m26pipeline/detection/qc_boxes.py`):** miễn trừ cặp đồng tồn tại `(rider, motorcycle)` và `(rider, bicycle)` khỏi `cross_class_iou` (`0,70`), tránh xóa nhầm người lái hoặc xe khi nhìn thẳng từ phía sau/trước (chồng > 70%). Các cặp loại trừ nhau (`car/truck`, `truck/bus`, `bicycle/motorcycle`…) vẫn bị lọc như cũ.
  2. **Vật nhỏ (`pipeline/m26pipeline/detection/detect.py`):** cài đặt tùy chọn `detect.tiling` (chạy thêm lưới 2×2 chồng mép 20%, tự cộng offset tọa độ; mặc định `tiling: false` trong `configs/default.yaml` để không làm chậm luồng chuẩn).
  3. **Sửa lỗi `pipeline/scripts/p7_prepare_pilot.py`:** tự tìm `round_N.json` ở thư mục `vong_N/` khi model active đến từ vòng trước vòng `summary.json`, và báo đúng 2 thư mục Drive (`Vong8/` cho `v9` + `Vong9/` cho `qc-10`).
  4. **Thêm 2 unit test** trong `pipeline/tests/test_part2.py` → **58/58 test pipeline qua**.

---

## 3. Chuẩn bị Vòng 10 (cân bằng lại BDD + IDD để `v11` vượt cổng)

- **Lý do:** Toàn bộ 5.000 ảnh IDD đã nằm sẵn trong `S["confirmed"]` (không mất sau vòng 9), trong khi pool BDD vẫn còn dư ~3.264 ảnh.
- **Thay đổi trong `pipeline/scripts/p6_rounds.py` và `pipeline/notebooks/colab_1_vong.ipynb`:**
  - Tách mốc sao lưu **`r{R}_learn_yolo`** ngay giữa YOLO-World và SAM2 (8 mốc/vòng: `gd1 → gd2 → gd3 → learn_yolo → learn → eval → qc → report`) để không mất công YOLO nếu Colab ngắt lúc train SAM2.
  - Thêm `patience=10` khi warm-start YOLO-World (`WARM_EPOCHS = 30`, `SAM_EPOCHS = 3`, `IMGSZ = 960`, `BATCH = 16`).
  - Thêm `--idd-to 9` và `--bdd-batch 600`: Vòng 10 tự động quay lại pool BDD lấy **600 ảnh BDD khó** (50% lớp khó + 50% điểm QC thấp nhất), học tiếp từ `v9` trên `~4.092 BDD + 5.000 IDD ≈ 9.092 ảnh`.
  - `accept_boot`: ở vòng cân bằng (`idd_only=False`), kiểm **chống sụt trên cả 3 tập test** (test vàng BDD 200, lớp khó 160, test IDD 300) và nhận khi có tiến bộ thật ngoài nhiễu (CI 90% > 0) ở BDD hoặc IDD.
- Đã đóng gói lại `data/kaggle/rounds/m26-rounds.zip` (5.685 file, 740 MB) và đẩy lên Kaggle dataset `mrquocthang9112/m26-rounds`.

---

## 4. Bộ 200 ảnh đường phố Việt Nam (nhóm đang gán tay)

- **Nguồn ảnh:** Trích xuất từ **18 video YouTube 4K POV / dashcam ô tô** phủ 5 khu vực (TP.HCM + QL1A, Hà Nội + Vành đai 3 + mưa, Đà Nẵng ngày/đêm, Ninh Bình–Hà Nội, Hải Phòng).
- **Quy tắc cắt & chọn frame:** KHÔNG cắt cứng 3s/frame (dễ trùng lúc đèn đỏ/kẹt xe và dính ảnh mờ). Dùng cửa sổ trượt 5–8s chọn frame nét nhất (Laplacian variance), khử trùng `dHash`, resize rộng 1280, gắn `video_id` vào tên file để **chia train/test theo video** (không rò dữ liệu). Tỷ lệ chọn: ~40% dễ/vừa, ~40% khó vừa, ~20% rất khó (đêm/mưa/đông).
- **Quy ước gán tay trên CVAT (`cvat/labels.json`):**
  - Gán **segmentation (polygon/mask)**, export `COCO 1.0`.
  - Giữ đúng **8 lớp chuẩn** và **tách riêng 2 mask `rider` và `motorcycle`/`bicycle`** (khớp toàn bộ 8.492 ảnh BDD+IDD đã train và SRS).
- **Script chấm sẵn sàng:** `pipeline/scripts/p9_eval_vn.py` — so sánh `v0` → `v8` (chỉ BDD) → `v9`/`v11` (BDD+IDD) trên bộ 200 ảnh VN khi nhóm gán xong, hỗ trợ thêm cờ **`--merge-rider`** (hậu xử lý gộp mask `rider` tiếp giáp `motorcycle`/`bicycle` thành 1 cụm khi cần) và **`--tiling`**.

---

## 5. Những đề xuất đã gạt đi (đừng đề xuất lại)
- **YOLO-World 100 epoch + SAM2 10 epoch:** quá lâu trên Colab T4 (~10–13h), SAM2 không có validation/LR scheduler nên 10 epoch dễ overfit và làm lệch `sam_score` của Cổng C (chốt `WARM_EPOCHS=30`, `patience=10`, `SAM_EPOCHS=3`, `BATCH=16`).
- **Gộp `rider` và `motorcycle`/`bicycle` ngay lúc gán tay trên CVAT:** làm lệch toàn bộ 8.492 ảnh train cũ và kéo tụt mIoU `motorcycle` & `rider`. Thay vào đó gán tách 8 lớp chuẩn, khi cần gộp dùng hậu xử lý `--merge-rider`.
- **Sửa luật `accept_boot` sau khi thấy kết quả để ép nhận `v10`:** không làm để giữ tính trung thực khoa học của quy trình.
- **Train trên CPU máy local.**

---

## 6. Cập nhật chiều tối 09/12: Kết quả Vòng 10 (`v11`), chạy Web Full thật & chốt nâng cấp `v12 (yolo26l)`
- **Kết quả Vòng 10 (`experiments/results/rounds/vong_10/`, 286 phút, 9.092 ảnh = 4.092 BDD + 5.000 IDD):**
  - `v11` đạt đỉnh mọi vòng trên toàn bộ tập đo cỡ mẫu lớn: **Test IDD `0,5750`** (`+0,0456` thật; lớp khó `0,3615`), **Test lớp khó BDD 160 ảnh `0,2569`** (`+0,0241` thật: `motorcycle +0,071`, `rider +0,040` trên 72 ảnh), **SAM2 oracle `0,8777`**, gộp 500 ảnh BDD+IDD đạt **`60,1%`** (v0 `44,0%`).
  - Cổng tự động `accept_boot` chặn `v11` chỉ vì 5 ảnh `rider` trên test vàng (`CI [-0,381; -0,007]`). `qc-11` được nhận (`142.814` object, AUC `0,8576`).
- **Dựng & chạy thử Web Full thật trên máy local:** PostgreSQL 16 (Docker), `backend/.venv` (đủ AI + `scikit-learn 1.6.1`), `.env` (`M26_FAKE_PIPELINE=0`, `VITE_USE_MOCK=0`), chạy Backend (`:8000`) + Frontend (`:5173`), kiểm chứng end-to-end (kể cả PR #7 `/gates` của Nam) đều PASS.
- **Chốt nhánh nâng cấp Detector sang `yolo26l.pt` (`v12` + `sam_v12` + `qc-12`, giữ nguyên 100% backup YOLO-World):**
  - Đường cong 10 vòng cho thấy `yolov8s-worldv2` (13M) đã bão hòa (~64% BDD / 57,5% IDD). Không kết hợp chạy song song 2 detector (gây nhiễu FP và lệch sơ đồ 3 model); thay thế trong đúng 1 ô Detector bằng **`yolo26l.pt`** (26,3M, end-to-end NMS-free, không cần CLIP).
  - Đã cập nhật `detect.py` (`YOLO(path)` tự đọc cả `WorldModel` lẫn `YOLO26`), `finetune.py`, viết `scripts/p6_v12_yolo26.py` + `notebooks/colab_v12_yolo26.ipynb` (4 mốc sao lưu độc lập `v12_yolo → v12_sam → v12_eval → v12_qc` vào `Vong11_yolo26/`, không chạm `ckpt/` hay `Vong1..Vong10/`).

## 7. Việc tiếp theo
1. Anh mở `pipeline/notebooks/colab_v12_yolo26.ipynb` trên Colab GPU → **Run all** để train **`v12 (yolo26l)` + `sam_v12` + `qc-12`** và xem bảng đối chứng `v12` vs `v11` vs `v9` vs `v0`.
2. Khi nhóm gán xong 200 ảnh Việt Nam (export COCO 1.0 từ CVAT), chạy `pipeline/scripts/p9_eval_vn.py` chấm so sánh `v0` vs `v8` vs `v9` vs `v11` vs `v12`.
3. Tải bộ weight chốt cuối từ Drive về `models/` trên máy local để chạy web demo (`M26_FAKE_PIPELINE=0`) và thí nghiệm Baseline vs Pilot trên CVAT.
4. Commit + push các thay đổi Vòng 8–10 + `v12` lên Git để đồng bộ nhóm.
