# Backend – API M26 (SRS 2.5)

Phụ trách: **nhóm Backend**. Chỉ sửa trong thư mục này (và `docker-compose.yml` ở gốc repo).
Yêu cầu: `docs/SRS_M26.md` **bản 2.5** – mục 6 (API, bảng), 8 (CVAT), 9.1 (chỉ số), **10.1 (bảo mật SEC-01…14)**.
Kế hoạch: `docs/superpowers/plans/2026-12-06-backend-db.md` (phần 1) và `…-backend-db-phan2.md` (phần 2).
Bàn giao: `docs/ban-giao-backend.md`.

Backend là lớp **mỏng**: người dùng đăng nhập (email + mật khẩu), nối CVAT của mình bằng access token
(lưu mã hóa), tạo batch → gọi `m26pipeline` chạy AI → đẩy task lên **CVAT của chính họ** → lấy kết quả → đo.
PostgreSQL 16 (hoặc 17), không hàng đợi, không Alembic.

## Cấu trúc

```
backend/
├── app/
│   ├── main.py          tạo app, CORS, middleware bảo mật, khởi động (tạo/nâng cấp bảng, nạp model, khôi phục batch)
│   ├── config.py        đọc .env ở gốc repo
│   ├── errors.py        lỗi → {"detail": "..."}: 401 403 404 409 413 422 429 502
│   ├── security.py      argon2id, token phiên, Fernet cho token CVAT, chống SSRF, giới hạn thư mục, lọc bí mật
│   ├── auth.py          phiên cookie m26_session + dependency CurrentUser
│   ├── middleware.py    chống CSRF (Origin / X-Requested-With) + header bảo mật
│   ├── schemas.py       model Pydantic cho mọi đầu vào/đầu ra (khớp api-examples/)
│   ├── db/              schema.sql · session.py · repo_*.py (SQL thuần, mọi truy vấn lọc theo chủ)
│   ├── routers/         health · auth · me · batches · images · cvat · metrics · experiments
│   └── services/        batches · runner (chạy AI nền) · pipeline (+ fake_pipeline) · storage · uploads
│                        cvat_conn (kết nối CVAT) · cvat_client (cvat-sdk theo người dùng) · cvat_flow
│                        measure · ai_final · models_seed · states
├── api-examples/        00-error … 26-batch-upload.json  ← hợp đồng H2 cho Frontend
├── scripts/             dev_db.py (tạo bảng, dữ liệu mẫu, tạo tài khoản) · check_cvat_events.py (việc A-03)
├── postman/             collection Postman + CVAT giả để test tay (xem postman/README.md)
└── tests/               223 test (xem docs/ban-giao-backend.md)
```

## API (26 endpoint)

Công khai: **1, 19, 20**. Còn lại cần cookie phiên (thiếu → 401). Tài nguyên của người khác → 404.

| # | Endpoint | # | Endpoint |
|---|---|---|---|
| 1 | `GET /health` | 14 | `POST /batches/{id}/cvat/upload` |
| 2 | `POST /batches` | 15 | `POST /batches/{id}/measure` |
| 3 | `GET /batches` | 16 | `GET /metrics/compare?batch_id=` |
| 4 | `GET /batches/{id}` | 17 | `GET /experiments/{name}` |
| 5 | `GET /batches/{id}/invalid` | 18 | `GET /models` |
| 6 | `POST /batches/{id}/run` | 19 | `POST /auth/register` |
| 7 | `GET /batches/{id}/images?risk=&sample=&page=&size=` | 20 | `POST /auth/login` |
| 8 | `GET /images/{id}` | 21 | `POST /auth/logout` |
| 9 | `GET /images/{id}/overlay` | 22 | `GET /auth/me` |
| 10 | `GET /images/{id}/cvat-url?branch=pilot\|baseline` | 23 | `PUT /me/cvat` |
| 11 | `POST /batches/{id}/cvat/push` | 24 | `GET /me/cvat` |
| 12 | `PUT /batches/{id}/cvat/tasks` | 25 | `DELETE /me/cvat` |
| 13 | `POST /batches/{id}/cvat/pull` | 26 | `POST /batches/upload` (P1) |

JSON mẫu từng endpoint: `api-examples/` (Frontend copy sang `frontend/src/mocks/`). Tài liệu tự sinh: `/docs`.

**Frontend cần biết** (đầy đủ: `docs/ban-giao-frontend.md`): gọi API với `credentials: "include"`; mọi request ghi gửi kèm header
`X-Requested-With: m26-web` (hoặc chạy đúng origin trong `CORS_ORIGINS`); 401 → trang Đăng nhập;
409 có chữ "Kết nối CVAT" → dẫn sang trang Kết nối CVAT.

## Chạy (Windows, Git Bash, trong thư mục `backend`)

```bash
# 1. PostgreSQL: docker compose up -d db (ở gốc repo) HOẶC PostgreSQL cài sẵn (xem DATABASE_URL)
# 2. Môi trường (1 lần)
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt -e ../pipeline
# 3. Kiểm tra
.venv/Scripts/python -m pytest -q                       # 223 passed
# 4. Chạy API → http://localhost:8000/docs
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Thiếu `CVAT_TOKEN_KEY` trong `.env` → backend **dừng ngay khi khởi động** kèm lệnh tạo khóa (SEC-06).

## Biến `.env` (copy `.env.example` ở gốc repo → `.env`)

| Biến | Dùng cho |
|---|---|
| `DATABASE_URL`, `TEST_DATABASE_URL` | PostgreSQL chính / cho pytest (pytest tự tạo DB test) |
| `CVAT_TOKEN_KEY` | **Bắt buộc.** Khóa Fernet mã hóa token CVAT của người dùng. Mất/đổi → mọi người nối lại CVAT |
| `CVAT_ALLOWED_HOSTS` | Server CVAT được phép nối (mặc định `cvat.edufun.ai,app.cvat.ai`) |
| `ALLOW_INSECURE_CVAT` | `1` = cho phép `http://localhost` (CVAT cài trên máy, chỉ dev) |
| `SESSION_COOKIE_SECURE` | `1` khi chạy HTTPS (deploy) |
| `ALLOW_SIGNUP` | `0` = tắt tự đăng ký (tạo tài khoản bằng `scripts.dev_db --create-user`) |
| `M26_IMPORT_ROOT` | Gốc duy nhất cho `image_dir` và ảnh tải lên (mặc định `data/import`) |
| `CORS_ORIGINS` | Domain web demo (phân cách dấu phẩy) |
| `M26_FAKE_PIPELINE` | `1` = hàm Pipeline chưa xong thì dùng kết quả giả; `0` khi Pipeline báo xong |
| `CVAT_URL`, `CVAT_TOKEN` | Chỉ cho `scripts/check_cvat_events.py` (A-03). API không dùng |

## Dữ liệu và tài khoản

```bash
.venv/Scripts/python -m scripts.dev_db                       # tạo/nâng cấp bảng (an toàn, chạy lại được)
.venv/Scripts/python -m scripts.dev_db --seed                # 4 batch mẫu demo-… của demo@m26.vn (mật khẩu in 1 lần)
.venv/Scripts/python -m scripts.dev_db --clear-demo          # xóa dữ liệu mẫu, giữ dữ liệu thật
.venv/Scripts/python -m scripts.dev_db --create-user a@b.vn  # tạo tài khoản (mật khẩu ngẫu nhiên in 1 lần)
.venv/Scripts/python -m scripts.check_cvat_events            # A-03: token có tải được log sự kiện CVAT không
```

Xem/sửa dữ liệu bằng pgAdmin: database `m26`, user `m26`. Bảng `cvat_connections.token_enc` là bản mã –
token gốc không bao giờ nằm trong DB.

## Quy tắc

- Chỉ `from m26pipeline import ...`; ngoại lệ `m26pipeline.types`, `m26pipeline.config` (SRS 6.2).
- Mọi truy vấn batch/ảnh/task/chỉ số dùng `get_owned(…, user_id)`; `get_any` chỉ cho việc chạy nền.
- Endpoint dùng DB qua `conn: Conn` (commit trước khi trả phản hồi) và người dùng qua `user: CurrentUser`.
- Đổi bảng → sửa `app/db/schema.sql` (thêm cột bằng `ADD COLUMN IF NOT EXISTS`) **và** SRS 6.4.
- Không log/trả mật khẩu, cookie, token. Lỗi từ CVAT đi qua `redact`.

## Deploy demo (HTTPS bắt buộc – NFR-11)

1. Máy demo: Python 3.12, PostgreSQL, repo + `.env` riêng (tự điền, không gửi qua chat); sao lưu `CVAT_TOKEN_KEY` an toàn.
2. Copy `data/outputs/`, `data/splits/`, `data/processed/gt_coco_*.json`, `models/` nếu cần.
3. `.env`: `SESSION_COOKIE_SECURE=1`, `CORS_ORIGINS=https://<web demo>`, `ALLOW_SIGNUP=0` nếu demo công khai.
4. Chạy `uvicorn app.main:app --host 127.0.0.1 --port 8000` sau một reverse proxy HTTPS (Caddy, hoặc Cloudflare Tunnel cho domain demo).
5. Kiểm tra từ máy khác: `GET https://<api>/health` → 200; đăng nhập → cookie có `Secure`.

## API Frontend đề xuất thêm (theo Figma, chưa bắt buộc)

Frontend (`frontend/README.md` mục "Khác với bản vẽ Figma") **đã chạy đủ với 26 API hiện có**. Các phần dưới đây của Figma
đang bị bỏ vì thiếu API; Backend thêm cái nào thì Frontend bật phần đó. Mọi API mới vẫn theo quy tắc trên: `get_owned`,
lỗi `{detail}`, không trả token.

| Ưu tiên | API đề xuất | Trả về | Dùng cho (Figma) |
|---|---|---|---|
| P1 | `GET /batches/{id}/events?after=<id>` | `[{id, at, level: info\|warn\|error, step, message}]` – nhật ký chạy batch (bắt đầu/xong từng bước, số ảnh, lỗi đã `redact`) | Khung log ở Trang 3 "Tiến trình batch" |
| P1 | Thêm `step` vào `StatusOut`/`BatchDetail` khi `ai_running`: `detect \| qc_boxes \| segment \| qc_masks` | chuỗi | Thanh bước chi tiết Validation · YOLO · QC1 · SAM2 · QC2 |
| P2 | `GET /images/{id}/overlay?layers=box,ai,fixed,gt` | PNG như #9, chỉ vẽ các lớp được chọn (`fixed` = mask cuối sau CVAT, có từ `results_pulled`; `gt` nếu có GT) | Nút bật/tắt lớp ở Trang 5 và trang "So sánh trượt" AI ↔ đã sửa |
| P2 | `GET /batches/{id}/images` nhận thêm `cls=<lớp>`, `order=qc_score\|n_objects`, `reviewed=true\|false` | như #7 | Bộ lọc Lớp / Sắp xếp / Trạng thái duyệt ở Trang 4 |
| P2 | Thêm vào `#16`: `per_class[].clicks_per_object` (Pilot, Baseline) và `per_annotator: [{user, branch, objects, sec_per_object, clicks_per_object}]` (tên người làm lấy từ log CVAT) | số, `null` khi chưa có log | Biểu đồ clicks theo lớp, bảng theo annotator ở Trang 6 |
| P3 | `GET /stats/overview` | `{batches_by_status, images_total, objects_total, last_measured_batch_id}` | Tổng quan: thay vì Frontend tự gộp từ `/batches` + `#16` |
| P3 | `invalid_count` trong `BatchSummary` | số | Cột "ảnh loại" ở danh sách batch mà không gọi #5 cho từng batch |
| P3 | `POST /models/{name}/activate` | 409 nếu model không tốt hơn model đang dùng trên test vàng (`gold_v0_v1`) | Nút "Triển khai" ở Trang 7 – **chỉ làm nếu nhóm đồng ý**; hiện model do Pipeline chốt |

Không đề xuất API sửa ngưỡng Cổng C hay tỉ lệ mẫu duyệt: theo quy trình, ngưỡng chốt từ seed và giữ cố định.
