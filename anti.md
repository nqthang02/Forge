# `anti.md` — Nhật ký tiến hóa & Sổ tay tổng quan dự án **LabelForge (M26)**

> **Mục đích file này:** Ghi lại trọn vẹn những gì đã thay đổi, lý do của từng quyết định kỹ thuật, và trạng thái mới nhất của dự án **M26 – SAM/SAM2 Assisted Segmentation** (tên hiển thị web: **LabelForge**) từ ngày khởi tạo (`05/12/2026`) đến hiện tại (`12/12/2026`). Bất kỳ thành viên mới, giảng viên hay trợ lý AI nào đọc file này đều nắm được bức tranh tổng thể trong vài phút.

---

## 1. Dự án hiện tại là gì? (Trạng thái 12/12/2026)

- **Bài toán (Đề M26 — mức Nâng cao):** AI tự tạo mask gợi ý cho 8 lớp giao thông đô thị (`pedestrian, rider, car, truck, bus, train, motorcycle, bicycle`), phân luồng rủi ro **Đỏ / Vàng / Xanh** để annotator chỉ tập trung sửa ca khó trên **CVAT**, đo đối chứng **Baseline (vẽ tay) vs Pilot (AI hỗ trợ)** qua 3 chỉ số: **`mIoU`, `clicks/object`, `time saved %`**, và học lại theo vòng phản hồi có kiểm chứng.
- **Sản phẩm đã hoàn thiện (Full-stack chạy AI thật, không mock):**
  - **AI Pipeline (`pipeline/`, package `m26pipeline`, hợp đồng `1.2.0`):** Bộ model mặc định hiện hành là **`v13` (Gói A) = `YOLO26-X` + `SAM2.1-S` (decoder fine-tuned) + `qc-13` (Learned QC 6 đặc trưng)**, chạy suy luận tối ưu ở `imgsz=960` với 8 ngưỡng `conf` riêng theo lớp.
  - **Backend (`backend/`, FastAPI + PostgreSQL 16):** 26+ API theo SRS 4.2, đăng nhập tài khoản web, tự nối CVAT (`app.cvat.ai`, `cvat.edufun.ai`, hoặc CVAT local Docker) bằng token hoặc tài khoản/mật khẩu, lưu ảnh/overlay bền vững trên **Cloud Storage chuẩn S3 (Backblaze B2)** và **Neon PostgreSQL Cloud**, có preflight, đo lại, báo cáo gộp thí nghiệm A+B, lịch sử metrics và quản lý hạn mức dung lượng.
  - **Frontend (`frontend/`, React + Vite + Tailwind + Motion):** Đổi tên hiển thị thành **LabelForge**, giao diện Mercury/Lucian mới với mascot `ForgeMascot`, hiệu ứng chuyển động, 4 Cổng kiểm tra A–D (`/gates`), trang **Ảnh của tôi (`/my-images`)**, trang **So sánh 2 tab** (batch đơn & báo cáo gộp A+B), trang **Version model** và **Cài đặt**.
  - **Vận hành & Deploy Host:** Đóng gói 1 cổng duy nhất qua **Caddy (`:8088`)** (gom `frontend/dist` + `/api/*` → FastAPI `:8000`) và public HTTPS qua **Cloudflare Tunnel (`cloudflared`)** để giữ cookie phiên `SameSite=Lax` ổn định, không lỗi CORS. Hỗ trợ **CVAT local Docker (`v2.82.0` tại `http://localhost:8080`)** song song với 2 server CVAT online (`cvat.edufun.ai`, `app.cvat.ai`), và có cơ chế tự cập nhật máy host **`LabelForge-AutoUpdate`** (Windows Task Scheduler mỗi 2 phút).

---

## 2. Nhật ký tiến hóa theo dòng thời gian (`05/12 → 12/12/2026`)

### Giai đoạn 1 — Khởi tạo & Chốt xương sống quy trình (`05/12 – 07/12`)
- **05–06/12:** Dựng cấu trúc 3 thư mục độc lập (`pipeline/`, `backend/`, `frontend/`), chốt hợp đồng `types.py` (`1.0.0 → 1.1.0`), bỏ Grounding DINO (chỉ dùng `YOLO-World` + `SAM2` qua `ultralytics` để chạy mượt trên cả Windows CPU lẫn GPU). Chạy thật Phần 1–5 trên BDD100K (`v0` mIoU `0.5286`, SAM2 oracle `0.8218`).
- **07/12:** Chốt sơ đồ quy trình mới **"Fine-tune ở 3 điểm, gộp 5 ô"** (`docs/02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf`, SRS `4.0`, hợp đồng `1.2.0`): fine-tune đồng thời Detector + decoder SAM2 (box nhiễu ±5–10%) + Learned QC (`IoU < 0.70` = sai), chốt ngưỡng Đỏ/Vàng/Xanh từ phân vị 30/70 cross-validation trên tập `seed` (tuyệt đối không chỉnh ngưỡng trên test vàng).
- **07/12 (Vòng 1–7 trên Colab):** Mở rộng pool BDD (+3.864 ảnh), bổ sung tập **`gold_hard` (160 ảnh lớp khó)** → nhận **`v8 + sam_v8 + qc-8`** (`0.6580` BDD vàng, `+24%` vs `v0`).

### Giai đoạn 2 — Ghép Full-stack & Mở rộng miền đường phố đông xe máy (`08/12 – 09/12`)
- **08/12 (Backend & Frontend ghép thật):** Merge Backend 2.5 (tài khoản web, mã hóa token CVAT từng người bằng Fernet `CVAT_TOKEN_KEY`, tách task `pilot_red/yellow/green` + `baseline`), đồng bộ hợp đồng `1.2.0` (`models_seed.py` đọc `gold_v0_v1.json`, `segment` dùng đúng `sam_version`, Cổng A chặn rò `gold_hard`, Cổng D cảnh báo mẫu Xanh > 5%).
- **08–09/12 (Vòng 8–10 — Bơm 5.000 ảnh IDD Ấn Độ):** Chạy thêm **5.000 ảnh IDD** (đường châu Á dày đặc xe máy) + **600 ảnh BDD khó** (tổng **9.092 ảnh** đã xác nhận). Kết quả: `v9` và `v11` đẩy IDD 300 từ `0.3808 → 0.5750`, nhưng `yolov8s-worldv2` (13M) chạm trần.
- **09/12 (Sửa lỗi thực chiến Cổng B & chuẩn bị bộ ảnh VN):**
  - Sửa **Cổng B (`qc_boxes.py`)**: miễn trừ cặp đồng tồn tại `(rider, motorcycle)` và `(rider, bicycle)` khỏi `cross_class_iou` để góc nhìn trước/sau chồng >70% không xóa nhầm 1 trong 2 vật.
  - Thêm tùy chọn `detect.tiling` (lưới 2×2 chồng mép 20%) và script đánh giá ảnh Việt Nam `p9_eval_vn.py`.
  - Bắt đầu thu thập & gán tay CVAT bộ **200 ảnh đường phố Việt Nam** (từ 18 video 4K POV/dashcam 5 khu vực).

### Giai đoạn 3 — Bước nhảy kiến trúc Detector sang `YOLO26` (`10/12`)
- **Vòng 11 (`v12` = `YOLO26-L` 40ep + `sam_v12` + `qc-12`):** Thay ô Detector từ `yolov8s-worldv2` (13M) sang `yolo26l.pt` (26.2M, NMS-free) trên đúng 9.092 ảnh BDD+IDD, giữ nguyên 100% backup YOLO-World (`Vong10/`).
- Phá mốc 60% trên IDD (**`0.6043`**), Gộp 500 đạt **`0.6293`** (`+18.94%` vs `v0`), SAM2 oracle **`0.8787`**, vượt cổng Bootstrap 90% CI (`NHẬN ✅`).
- Phát hiện **lỗi tương thích CVAT RLE `"iscrowd": 1`** khi kiểm tra file JSON mẫu đầu tiên của bộ ảnh Việt Nam.

### Giai đoạn 4 — Hoàn thiện UX, Giai đoạn cuối, CVAT Local, Cloud S3 & `v13` Gói A (`11/12 – 12/12`)
- **Nâng cấp lớn Backend & Frontend (PR #7 → #14):**
  - **PR #7–#9:** Hoàn thiện 4 Cổng A–D (`/gates`), `ai_vs_final` từng ảnh, trang Hướng dẫn (`/guide`), hỗ trợ **CVAT local (Docker)** + đăng nhập CVAT bằng **tài khoản/mật khẩu** (Backend tự xin token, không lưu mật khẩu), tự nhận diện server CVAT từng batch, mỗi batch tạo 1 project CVAT riêng.
  - **Giai đoạn cuối (SRS 4.2):** Bổ sung lấy lại/đo lại, preflight kiểm tra trước khi đo, 2 góc nhìn Pilot (toàn bộ vs ảnh đã mở), bảng chi tiết từng ảnh, **báo cáo gộp thí nghiệm A+B** (`Compare` 2 tab), `GET /metrics/history` vẽ sparkline ở trang Tổng quan, tối ưu tốc độ `get_jobs` và pool DB.
  - **PR #11–#14:** Thiết kế lại giao diện hệ thống **Mercury/Lucian** (`DESIGN.md`, `Aurora`, `GlowGroup`, `ForgeMascot`), đổi tên hiển thị thành **LabelForge**, thêm **lưu trữ Cloud chuẩn S3 (Backblaze B2)** (`blob.py`, `library.py`, `migrate_to_cloud.py`) + trang **Ảnh của tôi (`/my-images`)** + tài liệu deploy **Caddy + Cloudflare Tunnel** (`huong-dan-deploy-host-cloudflare.md`, `huong-dan-cap-nhat-cloud-storage-cho-server.md`).
- **Sửa lỗi CVAT RLE & Kiểm chứng 150 ảnh Test Vàng Việt Nam (11/12):**
  - Thêm `is_crowd(ann)` ưu tiên đọc `attributes.crowd` trên toàn pipeline (`miou.py`, `ai_final.py`, `finetune.py`, `sam_finetune.py`, `p6_rounds.py`, `p9_eval_vn.py`) và hỗ trợ RLE chưa nén `list[int]`.
  - Gộp & kiểm chứng 3 file JSON CVAT của nhóm (`Hieu.json`, `Nam.json`, `THAO_instances_default.json`) → `data/Test_VietNam/gt_vn_150_merged.json`: **150/150 ảnh khớp**, **2.294 object + 6 crowd thật**, **0 lệch kích thước/EXIF/bbox/RLE** (đã xác nhận bằng overlay trực quan).
- **Vòng 12 — Gói A (`v13` = `YOLO26-X` + `SAM2.1-S` + 8 ngưỡng `conf` + `qc-13` 6 đặc trưng, 12/12):**
  - Train trên Colab L4 (`yolo26x.pt` 25ep @ `1280` + `sam2.1_s.pt` 3ep + tối ưu 8 ngưỡng `conf` trên 600 ảnh seed+IDD + `qc-13` 6 đặc trưng trên 3.000 ảnh seed+IDD), lưu riêng tại `Vong12_v13/`.
  - **Vượt cổng Bootstrap 90% CI (`NHẬN ✅`)** trước `v12`: phá kỷ lục BDD vàng (**`0.6876`**), IDD 300 (**`0.6181`**, và **`0.6184`** ở `960`), Gộp 500 (**`0.6459`**, **+20.60% vs `v0`**), và đẩy **Test Vàng VN 150 ảnh** từ `0.5053` (`v12 @ 640`) lên **`0.5623`** (lớp khó VN **`0.3768`**, `motorcycle 66.4%`, `rider 66.3%`, `bus 55.8%`).
  - Đặt **`v13 + sam_v13 + qc-13 + imgsz=960 + 8-conf`** làm mặc định toàn hệ thống (Backend `models_seed.py` hỗ trợ song song `sam2.1_t.pt` & `sam2.1_s.pt`; Frontend `ModelsPage.tsx` hiển thị `Detector (YOLO26-X + SAM2.1-S)`).
  - Soạn sẵn bộ mẫu báo cáo & 11 slide bảo vệ tại `docs/noi-bo/bao-cao/TEMPLATE_BAO_CAO_VA_SLIDE_M26.md`.
  - **Vận hành host thật trên máy Windows (12/12 chiều–tối):**
    - Nối chung **Neon PostgreSQL Cloud** + **Backblaze B2 S3** (`forge-m26-images-2026`) + build `frontend/dist` + chạy **Backend (`v13`) + Caddy (`:8088`) + Cloudflare Tunnel (`cloudflared`)** thành công (`200 OK` cả web, API lẫn CORS).
    - Bật song song **CVAT local Docker `v2.82.0` (`http://localhost:8080`)** cùng 2 server online (`cvat.edufun.ai`, `app.cvat.ai`) trong `.env` (`ALLOW_INSECURE_CVAT=1`, `CVAT_LOCAL_URL=http://localhost:8080`) để test & quay video demo không bị giới hạn task.
    - Pull bản cập nhật `70b9965` (logo/favicon mới + cơ chế tự cập nhật máy host `deploy/windows/auto-update.ps1`), cài Windows Task Scheduler **`LabelForge-AutoUpdate`** (mỗi 2 phút).
    - Phát hiện và sửa lỗi đệ quy PowerShell ở dòng 75 `deploy/windows/auto-update.ps1` (`function Git { Run 'git' $a }` tự gọi lại chính mình do PowerShell không phân biệt chữ hoa/thường → `call depth overflow`): đã đẩy bản vá `'git'` → `'git.exe'` lên nhánh **`nop/fix-auto-update-git-exe`** (chờ Merge PR vào `main` để chuyển giao `uvicorn` sang chế độ tự cập nhật hoàn toàn).

---

## 3. Bảng tiến hóa chỉ số AI thật (`v0 → v12 → v13`)

### 3.1. Trên các bộ chuẩn BDD100K & IDD (khóa cứng, 0 rò dữ liệu)
| Phiên bản | Kiến trúc | BDD vàng 200 | BDD lớp khó | Lớp khó 160 | IDD 300 | IDD lớp khó | SAM2 Oracle | Gộp 500 | Cổng C BDD (cần người) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **v0** (gốc) | YOLOv8s-World + SAM2.1-t | 0.5286 | 0.1250 | 0.1924 | 0.3808 | 0.2052 | 0.8218 | 0.4399 | – |
| **v8** (Vòng 7) | YOLOv8s-World + sam_v8 (BDD) | 0.6580 | 0.2130 | 0.2440 | 0.4000 | 0.2110 | 0.8750 | 0.5032 | 48.5% |
| **v9** (Vòng 8) | YOLOv8s-World + sam_v9 (+IDD) | 0.6474 | 0.2733 | 0.2328 | 0.5294 | 0.3213 | 0.8772 | 0.5766 | 53.0% |
| **v11** (Vòng 10) | YOLOv8s-World + sam_v11 (9k ảnh) | 0.6407 | 0.2546 | 0.2569 | 0.5750 | 0.3615 | 0.8777 | 0.6013 | 45.5% |
| **v12** (Vòng 11) | YOLO26-L (960) + SAM2.1-t + qc-12 | 0.6667 | 0.2732 | 0.2740 | 0.6043 | 0.3969 | **0.8787** | 0.6293 | 32.0% |
| **v13 (ACTIVE)** | **YOLO26-X (1280→960) + SAM2.1-S + 8-conf + qc-13** | **0.6876** | **0.2933** | 0.2648 | **0.6181** *(0.6184 @ 960)* | **0.4018** | 0.8779 | **0.6459** | **30.5%** *(69.5% Xanh)* |

### 3.2. Trên tập Test Vàng Đường Phố Việt Nam (`150 ảnh` · Zero-shot 0 ảnh VN trong train)
| Cấu hình | mIoU VN | Lớp khó VN | SAM2 Oracle | car | motorcycle | rider | bus | Giây/ảnh (GPU) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `v12 @ 640` *(mặc định cũ)* | 0.5053 | 0.3229 | 0.8502 | 0.726 | 0.570 | 0.622 | 0.315 | 0.49 |
| `v12 @ 960` | 0.5426 | 0.3634 | 0.8502 | 0.742 | 0.606 | 0.651 | 0.429 | 0.35 |
| `v12 @ 960 + 8-conf` | 0.5619 | 0.3542 | 0.8502 | **0.770** | 0.606 | 0.631 | 0.485 | 0.29 |
| `v13 @ 1280 + 8-conf` | 0.5565 | 0.3643 | **0.8520** | 0.760 | 0.647 | 0.655 | 0.518 | 0.51 |
| **`v13 @ 960 + 8-conf` *(ACTIVE)*** | **0.5623** | **0.3768** | **0.8520** | 0.765 | **0.664** | **0.663** | **0.558** | **0.29** |

---

## 4. Những quyết định kỹ thuật & bài học quan trọng (tránh đạp lại vết xe cũ)

1. **Vì sao `v13` train ở `1280` nhưng chạy mặc định ở `imgsz=960`?**
   - Ở `1280`, `YOLO26-X` quá nhạy với vật rất nhỏ/xa ở đường phố VN mà annotator không gán → tăng False Positive. Suy luận ở `960` kèm 8 ngưỡng `conf` vừa đạt điểm cao nhất trên cả **VN (`0.5623`, lớp khó `0.3768`)** lẫn **IDD (`0.6184`)**, vừa **nhanh gấp ~2× trên CPU**.
2. **Vì sao phải sửa `is_crowd()` cho CVAT?**
   - CVAT COCO 1.0 khi xuất mask RLE tự gán `"iscrowd": 1` cho 100% mask và lưu trạng thái crowd thật trong `attributes.crowd`. Nếu chỉ đọc `ann["iscrowd"]`, toàn bộ 2.300 mask VN sẽ bị bỏ sạch. Hàm `is_crowd()` trong `m26pipeline/metrics/miou.py` đã giải quyết triệt để và tương thích ngược với BDD/IDD.
3. **Cổng C `qc-13` (6 đặc trưng) tương thích ngược ra sao?**
   - `qc-1..qc-12` dùng 4 đặc trưng (`box_mask_iou, sam_score, log_area, is_suspect`). `qc-13` nâng lên **6 đặc trưng** (bổ sung `class_id` qua `OneHotEncoder` + `neighbor_iou` đo chồng lấn box lân cận). `qc_masks()` tự kiểm tra `model.n_features_in_` nên chạy mượt cả model cũ lẫn mới.
   - Trên BDD (`0.4955 < 0.6468 < 0.7164`) và IDD (`0.5637 < 0.6429 < 0.6628`), `qc-13` phân tách chuẩn Đỏ < Vàng < Xanh. Trên VN (zero-shot 0 ảnh VN), Đỏ và Xanh còn sát nhau → cần 1 batch ảnh VN xác nhận ở vòng phản hồi tiếp theo nếu muốn Cổng C tách nét riêng cho VN.
4. **Vì sao không push `models/finetuned/` lên GitHub?**
   - Riêng `v13.pt` nặng **562,3 MB** (vượt trần 100 MB của GitHub), `sam2.1_s.pt` nặng **88 MB**. Trọng số lưu trên Google Drive (`MyDrive/m26_rounds/Vong12_v13_goi_a/`) và bị `.gitignore` bỏ qua. Máy chạy Backend tải 3 file đặt vào:
     - `models/finetuned/v13.pt`
     - `models/finetuned/sam_v13/sam2.1_s.pt`
     - `models/qc/qc-13.joblib`
5. **Vì sao Deploy phải đi qua Caddy (`:8088`)?**
   - Backend dùng cookie phiên `HttpOnly` (`SameSite=Lax`, `SESSION_COOKIE_SECURE=1`). Phục vụ `frontend/dist` và reverse-proxy `/api/*` qua cùng 1 cổng Caddy giúp Frontend & Backend chung 1 origin HTTPS, không mất cookie khi F5 và không bị giới hạn payload upload.
6. **Quy ước Git & Tự cập nhật máy Host:**
   - Nhánh `main` khóa push trực tiếp (`auto-pr.yml`). Mọi thay đổi push lên nhánh phụ (`nop/<tên>-<việc>`) → GitHub Actions tự mở PR → Leader duyệt Merge.
   - Trên máy Host: KHÔNG sửa file tracked trực tiếp và KHÔNG chạy `uvicorn` tay song song khi `LabelForge-AutoUpdate` đã quản lý cổng `8000` (xem `docs/noi-bo/huong-dan/huong-dan-tu-dong-deploy-windows.md`).
   - Lưu ý PowerShell 5.1: trong `deploy/windows/auto-update.ps1`, hàm `Git` phải gọi tường minh `git.exe` (không gọi `'git'`) để tránh đệ quy vô hạn.

---

## 5. Bản đồ nhanh các file quan trọng nhất trong repo

| Khu vực | File trọng yếu | Vai trò |
|---|---|---|
| **Tài liệu & Báo cáo** | `docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md` · `CLAUDE.md` · `anti.md` | Đặc tả chung, ngữ cảnh nhanh & nhật ký tổng hợp |
| | `docs/noi-bo/bao-cao/TEMPLATE_BAO_CAO_VA_SLIDE_M26.md` | Mẫu báo cáo cuối + 11 slide demo (đã điền đủ số tới `v13`) |
| | `docs/noi-bo/huong-dan/huong-dan-deploy-host-cloudflare.md` | Hướng dẫn dựng máy Host (Caddy + Cloudflare Tunnel) |
| | `docs/noi-bo/huong-dan/huong-dan-cap-nhat-cloud-storage-cho-server.md` | Hướng dẫn nối lưu ảnh S3 (Backblaze B2) & migrate ảnh cũ |
| **AI Pipeline** | `pipeline/configs/default.yaml` | Nguồn duy nhất của mọi ngưỡng (`imgsz=960`, 8-conf, ngưỡng `qc-13`) |
| | `pipeline/m26pipeline/types.py` | Hợp đồng H1 (`1.2.0`) giữa Pipeline & Backend |
| | `pipeline/scripts/p6_v13_goi_a.py` + `colab_v13_goi_a.ipynb` | Train & chấm đối chứng trọn gói `v13` Gói A trên Colab GPU |
| | `pipeline/scripts/p9_eval_vn.py` | Gộp nhiều JSON CVAT, kiểm tra khớp tọa độ & chấm bộ ảnh VN |
| | `pipeline/scripts/p4_measure.py` | Đo Baseline vs Pilot từ log CVAT (`events.csv`) |
| **Số liệu & Kết quả** | `experiments/results/gold_v0_v1.json` | Nguồn chân lý model `active` (`v13`, `sam_v13`, `qc-13`) cho toàn web |
| | `experiments/results/rounds/TONG_KET.md` | Bảng tổng kết đủ 12 vòng `v0 → v13` |
| **Web Full-Stack & Host** | `backend/app/main.py` · `services/models_seed.py` · `services/blob.py` | FastAPI API, tự nạp `v13` & lưu ảnh S3 Backblaze B2 |
| | `frontend/src/pages/ModelsPage.tsx` · `MyImagesPage.tsx` · `ComparePage.tsx` | Giao diện LabelForge |
| | `Caddyfile` · `deploy/windows/auto-update.ps1` · `cvat/local/setup-cvat-local.ps1` | Reverse proxy `:8088`, tự cập nhật máy host & CVAT local Docker |

---

## 6. Việc còn lại để chốt 100% dự án

1. **Thí nghiệm người thật Baseline vs Pilot trên CVAT (`clicks/object`, `time_saved_pct`):** Chạy 1 batch thí nghiệm sạch bằng `v13 + qc-13` (2 người làm chéo 2 nửa H1/H2), kéo log `events.csv` + `annotations.zip` để chạy đo đối chứng và điền nốt Mục 6 trong `docs/noi-bo/bao-cao/TEMPLATE_BAO_CAO_VA_SLIDE_M26.md`.
2. **Hoàn thiện bộ 200 ảnh VN *(tùy chọn)*:** Khi Thắng nộp file JSON thứ 4, bỏ vào `data/Test_VietNam/leabed data/` và chạy lại `p9_eval_vn.py --export-merged-gt` để mở rộng tập Test Vàng VN từ 150 → 200 ảnh.
3. **Hoàn tất tự động cập nhật máy Host:** Merge PR `nop/fix-auto-update-git-exe` vào `main` → kéo về máy host và chạy `auto-update.ps1 -Force` để bàn giao hẳn `uvicorn` cho Task Scheduler (`LabelForge-AutoUpdate`), giữ Caddy + Cloudflare Tunnel chạy liên tục (hoặc nâng cấp sang Cloudflare Named Tunnel nếu cần tên miền cố định).
