# Tài liệu kiểm thử – LabelForge (M26)

Tài liệu này mô tả cách nhóm đảm bảo chất lượng sản phẩm: chiến lược, các bộ test tự động, cách chạy, **kết quả lần chạy
gần nhất**, kiểm thử thủ công và đánh giá chất lượng model AI.

---

## 1. Chiến lược kiểm thử

| Tầng | Kiểm tra gì | Công cụ | Vị trí |
|---|---|---|---|
| Unit – AI Pipeline | Chuyển đổi dữ liệu, Cổng B/C, RLE, mIoU, đọc log CVAT, học QC, API công khai | pytest | `pipeline/tests/` |
| Unit + tích hợp – Backend | 30+ API trên **PostgreSQL thật**, máy trạng thái batch, bảo mật, CVAT giả, S3 giả (moto) | pytest, respx, moto | `backend/tests/` |
| Hợp đồng (contract) | JSON mẫu `backend/api-examples/` khớp schema Pydantic của API thật; Pipeline đủ 11 hàm công khai | pytest | `test_contract.py`, `test_public_api.py` |
| Đầu-cuối (luồng) | 2 người dùng đi trọn luồng đăng ký → nối CVAT → batch → AI → CVAT → đo → so sánh | pytest (Pipeline giả + CVAT giả) | `test_flow_users.py` |
| Component – Frontend | Layout, phân trang, trạng thái rỗng/lỗi, hiệu ứng, trang Hướng dẫn, số liệu Tổng quan | Vitest + Testing Library (jsdom) | `frontend/src/**/*.test.ts(x)` |
| Kiểm tra tĩnh – Frontend | Kiểu TypeScript, chỉ dùng token thiết kế, độ tương phản màu ≥ 4,5:1 | `tsc`, `check:tokens`, `check:contrast` | `frontend/scripts/` |
| Thủ công – API | 123 request / ~540 kiểm tra, gồm ca lỗi 401/403/404/409/422/429/502 | Postman / newman | `backend/postman/` |
| Khói (smoke) – model thật | Chạy Pipeline thật qua API Backend | script | `backend/scripts/smoke_pipeline.py` |
| Chất lượng model | mIoU trên test vàng, lớp khó, ngoài miền (IDD, Việt Nam), kiểm chứng Cổng C | script đánh giá | `pipeline/scripts/`, `experiments/results/` |

Nguyên tắc:
- Test Backend **không bao giờ chạy trên DB thật**: `conftest.py` từ chối khi `TEST_DATABASE_URL` trùng `DATABASE_URL` hoặc trỏ tới máy khác.
- Mỗi test bắt đầu với bảng trống và thư mục `data/` tạm; không gọi CVAT thật (`CVAT_URL=http://cvat.invalid`).
- Test cần model/CVAT thật được đánh dấu `@pytest.mark.real` và bỏ qua mặc định.
- Vi phạm quy chuẩn bảo mật SEC-xx là lỗi chặn merge (SRS NFR-10).

## 2. Cách chạy

```bash
# Pipeline (~15 giây)
cd pipeline
pip install -e ".[dev]" pycocotools scikit-learn joblib opencv-python
python -m pytest

# Backend (~3,5 phút) – cần PostgreSQL: docker compose up -d db
cd backend
pip install -r requirements.txt && pip install -e ../pipeline
set TEST_DATABASE_URL=postgresql://m26:m26@localhost:5432/m26_test   # DB test riêng, tự tạo nếu chưa có
python -m pytest                 # mặc định bỏ qua test đánh dấu "real"
python -m pytest -m real         # chỉ khi có model và CVAT thật

# Frontend
cd frontend
npm ci
npm test                         # Vitest
npm run lint                     # tsc kiểm tra kiểu
npm run check:tokens && npm run check:contrast
npm run build

# Postman (thủ công, CVAT giả) – xem backend/postman/README.md
python postman/run_api_mockcvat.py
npx newman run postman/M26-Backend.postman_collection.json -e postman/M26-local-cvat-gia.postman_environment.json
```

## 3. Kết quả lần chạy gần nhất

- **Ngày chạy:** 12/12/2026 · **Mã nguồn:** commit `8fe2a59` (nhánh `nam`, trước khi merge vào `main`)
- **Môi trường:** Linux, Python 3.13, Node 22, PostgreSQL 16 cục bộ; Pipeline và CVAT ở chế độ giả cho Backend.

| Bộ test | Số test | Qua | Lỗi | Bỏ qua | Thời gian |
|---|---|---|---|---|---|
| Pipeline (`pipeline/tests`) | 63 | **62** | 0 | 1 | 16,5 s |
| Backend (`backend/tests`) | 281 | **279** | 2 | 0 | 3 phút 32 s |
| Frontend – Vitest | 30 | **30** | 0 | 0 | 3,1 s |
| Frontend – `tsc` / `check:tokens` / `check:contrast` / `build` | – | ✅ / ✅ (78 file, 0 vi phạm) / ✅ (22 cặp màu) / ✅ | – | – | – |
| **Tổng test tự động** | **374** | **371** | **2** | **1** | |

**Test bỏ qua:** `test_part2.py` – chạy thử detect/segment với model thật, cần tải trọng số về `models/` (không commit).

**2 test Backend đang lỗi (cần nhóm Backend xử lý trước khi nộp):**

| Test | Hiện tượng | Nguyên nhân dự đoán |
|---|---|---|
| `test_batches.py::test_create_from_split` | Kết quả `POST /batches` có thêm trường `baseline_image_count`, `cvat_project_url`, `cvat_server`, `risk_counts_pilot` không có trong `api-examples/02-batch-create.json` | API đã thêm trường nhưng file JSON mẫu (hợp đồng H2) chưa cập nhật |
| `test_measure.py::test_confirmed_images_and_green_escalation` | `confirmed_images.txt` có nhiều ảnh hơn quy tắc “Đỏ + Vàng + Xanh trong mẫu + nửa Baseline” | Cách chọn ảnh xác nhận trong code và trong test đang lệch nhau, cần xem lại |

`[Team cập nhật bảng này sau khi sửa và chạy lại.]`

### Phân bổ test Backend theo chức năng

| Nhóm | File | Số test |
|---|---|---|
| Tài khoản, phiên, CSRF, giới hạn đăng nhập | `test_auth.py` | 21 |
| Tiện ích bảo mật SEC-01/02/06/07/08/12 | `test_security.py` | 19 |
| Phân quyền theo chủ, chống IDOR | `test_ownership.py` | 13 |
| Kết nối CVAT (mã hoá token, chống SSRF) | `test_cvat_connection.py`, `test_cvat_client.py` | 28 |
| Đẩy/lấy kết quả CVAT, upload tay | `test_cvat_push.py`, `test_cvat_pull.py` | 32 |
| Batch, tải ảnh lên, trạng thái, chạy AI nền | `test_batches.py`, `test_upload.py`, `test_states.py`, `test_runner.py`, `test_pipeline_adapter.py` | 41 |
| Ảnh, overlay, 4 cổng | `test_images.py`, `test_gates_ux.py` | 13 |
| Đo lường, so sánh, báo cáo gộp A+B | `test_measure.py`, `test_report_experiment.py` | 26 |
| Model, thí nghiệm | `test_experiments.py` | 16 |
| Hợp đồng H2 (JSON mẫu ↔ schema) | `test_contract.py` | 35 |
| Lưu trữ local và cloud S3 | `test_storage.py`, `test_cloud_storage.py` | 17 |
| CSDL, health, dữ liệu mẫu, luồng 2 người dùng | `test_schema.py`, `test_health.py`, `test_dev_db.py`, `test_seed_demo.py`, `test_flow_users.py` | 20 |

### Phân bổ test Pipeline

| Phần | File | Số test |
|---|---|---|
| Dữ liệu: BDD100K/IDD → COCO, chia tập, kiểm tra ảnh, RLE | `test_data_prep.py`, `test_idd.py`, `test_seg_maps.py`, `test_validate.py`, `test_rle.py` | 20 |
| Cổng B, detect/segment | `test_part2.py` | 10 |
| Cổng C (rule), xuất COCO, overlay | `test_part3.py` | 7 |
| mIoU, log CVAT | `test_part4.py` | 10 |
| Học QC, đường công sức, kho phản hồi | `test_part5.py` | 5 |
| AI so với nhãn cuối | `test_ai_final.py` | 2 |
| Gói A `v13`, lỗi CVAT RLE `iscrowd` | `test_goi_a.py` | 5 |
| API công khai (hợp đồng H1) | `test_public_api.py` | 4 |

## 4. Kiểm thử bảo mật (SRS mục 10.1)

| Quy chuẩn | Nội dung | Được kiểm bởi |
|---|---|---|
| SEC-01 | Mật khẩu băm argon2id, độ dài 8–128, không trả hash qua API | `test_security.py`, `test_auth.py` |
| SEC-02 | Phiên: token 32 byte, DB chỉ lưu SHA-256, cookie HttpOnly + SameSite=Lax | `test_security.py`, `test_auth.py` |
| SEC-03 | Chống CSRF: request ghi phải có `Origin` hợp lệ hoặc header riêng, sai → 403 | `test_auth.py` |
| SEC-04 | Chống dò mật khẩu: sai 5 lần/15 phút → 429, thông báo lỗi chung | `test_auth.py` |
| SEC-05 | Phân quyền theo chủ (chống IDOR): tài nguyên người khác trả 404 | `test_ownership.py` |
| SEC-06 | Token CVAT mã hoá Fernet, chỉ lưu 4 ký tự cuối, không trả qua API, không log | `test_cvat_connection.py`, `test_security.py` |
| SEC-07 | Chống SSRF: chỉ `https` và host cho phép, không theo redirect | `test_cvat_connection.py`, `test_security.py` |
| SEC-08 | Đường dẫn file nằm trong thư mục cho phép, không lộ đường dẫn tuyệt đối | `test_batches.py`, `test_storage.py`, `test_upload.py` |
| SEC-09 | Giới hạn tải lên (ảnh ≤ 15 MB, ≤ 200 ảnh/lần; file nhãn ≤ 50 MB), file hỏng → 413/422 | `test_upload.py`, `test_cvat_pull.py` |
| SEC-10 | CORS chỉ origin khai báo, không dùng `*` | `test_auth.py`, `test_health.py` |
| SEC-11 | Bí mật chỉ trong `.env`, không commit | `.gitignore` + rà `git diff` trước khi push (thủ công) |
| SEC-12 | Không ghi mật khẩu, cookie, token vào log/phản hồi | `test_auth.py`, `test_cvat_client.py`, `test_cvat_connection.py` |
| SEC-13 | Header bảo mật `nosniff`, `Referrer-Policy`, `X-Frame-Options` | `test_auth.py` |
| SEC-14 | Bật/tắt đăng ký bằng `ALLOW_SIGNUP`, tắt → 403 | `test_auth.py`, `test_health.py` |

## 5. Đánh giá chất lượng model AI

Model được “kiểm thử” bằng **tập test vàng 200 ảnh BDD100K** chỉ dùng để chấm (không train, không chỉnh ngưỡng), cộng
các tập ngoài miền. Model mới chỉ được nhận khi tốt hơn có ý nghĩa thống kê (bootstrap CI 90%).

| Tập đánh giá | v0 | v13 (đang dùng) | Nguồn |
|---|---|---|---|
| Test vàng BDD 200 ảnh – mIoU | 0,529 | **0,688** | `experiments/results/gold_v0_v1.json` |
| Test vàng BDD – lớp khó | 0,125 | **0,293** | như trên |
| SAM2 oracle (box GT → mask) | 0,822 | 0,878 | như trên |
| IDD 300 ảnh – mIoU | – | **0,618** | như trên |
| Đường phố Việt Nam 150 ảnh (không có trong train) | – | **0,562** | như trên |

**Kiểm chứng Cổng C bằng GT** (`experiments/results/qc_by_risk.json`, 200 ảnh test vàng):

| Rủi ro | Số ảnh | mIoU mask AI |
|---|---|---|
| Đỏ | 10 | 0,496 |
| Vàng | 51 | 0,647 |
| Xanh | 139 | 0,716 |

Thứ tự Đỏ < Vàng < Xanh đúng như yêu cầu nghiệm thu số 4 (SRS 12.1). Lịch sử 12 vòng:
[`experiments/results/rounds/TONG_KET.md`](../../experiments/results/rounds/TONG_KET.md).

## 6. Nghiệm thu (SRS mục 12.1)

| # | Tiêu chí | Kiểm chứng | Trạng thái |
|---|---|---|---|
| 0 | Đăng ký/đăng nhập, nối CVAT, người khác không thấy batch | `test_auth.py`, `test_cvat_connection.py`, `test_ownership.py` | ✅ test tự động qua |
| 1 | Tạo batch → Chạy AI → 3 tab Đỏ/Vàng/Xanh có overlay | `test_flow_users.py`, `test_images.py` | ✅ test tự động qua · `[demo tay: team xác nhận]` |
| 2 | Đẩy lên CVAT, task Pilot có mask gợi ý | `test_cvat_push.py` (CVAT giả) | ✅ test tự động qua · `[chạy với CVAT thật: team xác nhận]` |
| 3 | Lấy kết quả → Đo → So sánh đủ 4 chỉ số + AI so với nhãn cuối | `test_measure.py`, `test_cvat_pull.py` | ⚠️ 1 test lỗi (mục 3) · `[thí nghiệm người thật: team cập nhật]` |
| 4 | mIoU ảnh Đỏ thấp hơn ảnh Xanh rõ rệt | `qc_by_risk.json` | ✅ 0,496 so với 0,716 |

## 7. Kiểm thử thủ công và kiểm thử với người dùng

| Ngày | Người thực hiện | Nội dung | Kết quả |
|---|---|---|---|
| `[dd/12]` | `[…]` | Chạy Postman collection với CVAT giả | `[…]` |
| `[dd/12]` | `[…]` | Thí nghiệm Baseline vs Pilot trên CVAT (2 người, chéo H1/H2) | `[clicks/object, time saved…]` |
| `[dd/12]` | `[…]` | Kiểm tra web trên máy host qua Cloudflare Tunnel | `[…]` |
