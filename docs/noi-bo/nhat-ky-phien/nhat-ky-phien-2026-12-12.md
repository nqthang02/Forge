# Nhật ký phiên 2026-12-12 – Hoàn tất Gói A (`v13`) & Chấm 150 ảnh Test Vàng Việt Nam

## 1. Sửa lỗi CVAT RLE `iscrowd` & Kiểm chứng 150 ảnh Việt Nam
- Sửa đồng bộ `is_crowd(ann)` ưu tiên đọc `attributes.crowd` trên toàn pipeline (`miou.py`, `ai_final.py`, `finetune.py`, `sam_finetune.py`, `p6_rounds.py`, `p9_eval_vn.py`).
- Gộp 3 file JSON của nhóm (`Hieu.json`, `Nam.json`, `THAO_instances_default.json`) → `data/Test_VietNam/gt_vn_150_merged.json`: **150/150 ảnh khớp**, **2.294 object + 6 crowd thật**, **0 lỗi kích thước/EXIF/bbox/RLE**, đã xác nhận bằng overlay trực quan.

## 2. Kết quả Vòng 12 – Gói A (`v13` + `sam_v13` + `qc-13`, 9.092 ảnh BDD+IDD, Colab L4)
- **Kiến trúc:** `yolo26x.pt` (25 epoch @ `imgsz=1280`, `batch=8`, `cos_lr`) + `sam2.1_s.pt` (3 epoch decoder) + tối ưu 8 ngưỡng `conf` trên 600 ảnh seed+IDD (0 đụng test) + `qc-13` (6 đặc trưng: `+class_id` OneHot + `neighbor_iou`).
- **Kiểm định Bootstrap 90% CI vs `v12 (40ep)`:** **NHẬN ✅** (`idd_miou +0.0138 [+0.0043; +0.0240]`, BDD vàng `+0.0209`, lớp khó BDD `+0.0202`, `hardset_rider +0.0564` thật).
- **Kỷ lục mới:**
  - BDD vàng 200: **0.6876** (lớp khó **0.2933**).
  - IDD 300: **0.6181** (`0.6184` ở `imgsz=960`, lớp khó **0.4018**).
  - Gộp 500 (BDD+IDD): **0.6459** (**+20.60%** vs `v0`, **+1.66%** vs `v12`).
  - Test Vàng VN 150 ảnh (zero-shot): `v12 @ 640` `0.5053` → `v12 @ 960` `0.5426` → `v12 @ 960 + 8-conf` `0.5619` → **`v13 @ 960 + 8-conf` `0.5623`** (lớp khó **0.3768**, `motorcycle 0.6639`, `rider 0.6632`, `bus 0.5577`, SAM2.1-S oracle **0.8520**).
- **Cổng C `qc-13` (6 đặc trưng, AUC CV `0.8504`, ngưỡng seed 30/70 `0.4561 / 0.5996`):**
  - BDD: Đỏ `5.0%` (`0.4955`) < Vàng `25.5%` (`0.6468`) < Xanh `69.5%` (`0.7164`), cần người **30.5%**.
  - IDD: Đỏ `37.7%` (`0.5637`) < Vàng `37.0%` (`0.6429`) < Xanh `25.3%` (`0.6628`), cần người `74.7%`.
  - VN 150 (zero-shot): Đỏ `35.3%` (`0.5632`), Vàng `30.7%` (`0.5370`), Xanh `34.0%` (`0.5674`).

## 3. Tích hợp mặc định toàn hệ thống
- Đặt `v13.pt`, `models/finetuned/sam_v13/sam2.1_s.pt`, `models/qc/qc-13.joblib` làm mặc định toàn hệ thống:
  - `pipeline/configs/default.yaml`: `imgsz: 960`, 8 ngưỡng `class_conf_thresholds`, ngưỡng `qc-13` (`0.4561 / 0.5996`).
  - `experiments/results/gold_v0_v1.json` & `qc_by_risk.json`: `active: "v13"`, `active_sam: "sam_v13"`, `active_qc: "qc-13"`.
  - `backend/app/services/models_seed.py`: `_sam_file()` gọi `sam_path()` hỗ trợ song song `sam2.1_t.pt` (`v12`) và `sam2.1_s.pt` (`v13`).
  - `frontend/src/pages/ModelsPage.tsx`: hiển thị `Detector (YOLO26-X + SAM2.1-S)` cho `v13`.
- Soạn sẵn `docs/noi-bo/bao-cao/TEMPLATE_BAO_CAO_VA_SLIDE_M26.md` đã điền đầy đủ số liệu tới `v13`.

## 4. Triển khai máy Host Windows, CVAT local & Auto-Update (chiều–tối 12/12)
- Pull đầy đủ PR #13 (S3 Backblaze B2 + `MyImagesPage`), PR #14 (đổi tên hiển thị **LabelForge**) và `70b9965` (logo/favicon + bộ script `deploy/windows/auto-update.ps1`).
- Cài `Caddy 2.11.9` + `cloudflared 2026.12.0` + `boto3`, build `frontend/dist` (`VITE_API_URL=/api`), nối chung **Neon PostgreSQL Cloud** + **Backblaze B2 S3** (`forge-m26-images-2026`) và chạy thành công host public qua **Caddy (`:8088`) + Cloudflare Tunnel** bằng bộ model mặc định **`v13 + sam_v13 + qc-13`**.
- Xác nhận **CVAT local Docker `v2.82.0`** chạy sẵn ở `http://localhost:8080`; bật `ALLOW_INSECURE_CVAT=1` + `CVAT_LOCAL_URL=http://localhost:8080` trong `.env` để song song hỗ trợ 3 máy chủ (`http://localhost:8080`, `https://cvat.edufun.ai`, `https://app.cvat.ai`) phục vụ quay video demo & thí nghiệm Baseline vs Pilot.
- Cài Windows Task Scheduler **`LabelForge-AutoUpdate`** (chạy mỗi 2 phút). Khi chạy thử phát hiện lỗi `call depth overflow` trong `deploy/windows/auto-update.ps1` dòng 75 (`function Git { Run 'git' $a }` tự đệ quy trong PowerShell do không phân biệt hoa/thường) → đã tạo bản vá `'git'` → `'git.exe'` trên nhánh **`nop/fix-auto-update-git-exe`** (chờ Merge PR vào `main` để bàn giao `uvicorn` hoàn toàn sang auto-update).
- Viết thêm file **`anti.md`** ở gốc repo tóm lược toàn bộ lịch sử & trạng thái dự án cho các thành viên khác nắm nhanh ngữ cảnh.

## 5. Việc còn lại ưu tiên nhất
- Merge PR `nop/fix-auto-update-git-exe` vào `main` → chạy `auto-update.ps1 -Force` trên máy host để hoàn tất chế độ tự động cập nhật.
- Hoàn tất thí nghiệm **Baseline vs Pilot** trên CVAT local/online để lấy log đo `clicks/object` và `time_saved_pct` (chạy `p4_measure.py` → điền Mục 6 báo cáo `docs/noi-bo/bao-cao/TEMPLATE_BAO_CAO_VA_SLIDE_M26.md`).
