# Backend – API cho bản demo M26

Phụ trách: **nhóm Backend**. Chỉ sửa trong thư mục này (và `docker-compose.yml` ở gốc repo).
Yêu cầu đầy đủ: `docs/SRS_M26.md` mục 6 (API, bảng DB), 8 (CVAT), 9.1 (chỉ số).
Kế hoạch triển khai: `docs/superpowers/plans/2026-12-06-backend-db.md`.

Backend là lớp **mỏng**: nhận yêu cầu từ Frontend, gọi các hàm của `m26pipeline`, tự động hóa CVAT
qua `cvat-sdk==2.76.0`, lưu trạng thái vào **PostgreSQL 16**. Không hàng đợi, không Alembic, không R2.

## Cấu trúc

```
backend/
├── app/
│   ├── main.py        tạo app, CORS, xử lý lỗi, khởi động (tạo bảng, khôi phục batch đang chạy dở)
│   ├── config.py      đọc .env ở gốc repo
│   ├── errors.py      lỗi → {"detail": "..."} với mã 404 / 409 / 422 / 502
│   ├── schemas.py     model Pydantic cho mọi phản hồi (khớp api-examples/)
│   ├── db/            schema.sql (tạo bảng khi khởi động) · session.py · repo_*.py (SQL thuần)
│   ├── routers/       health · batches · images · cvat · metrics · experiments
│   └── services/      states (máy trạng thái batch) · pipeline (gọi m26pipeline + chế độ giả)
│                      runner (chạy AI nền) · cvat_client / cvat_flow · measure · storage
├── api-examples/      01-health.json … 18-models.json  ← hợp đồng H2 cho Frontend
└── tests/
```

## API (18 endpoint, SRS 6.3)

| # | Endpoint | # | Endpoint |
|---|---|---|---|
| 1 | `GET /health` | 10 | `GET /images/{id}/cvat-url?branch=pilot\|baseline` |
| 2 | `POST /batches` | 11 | `POST /batches/{id}/cvat/push` |
| 3 | `GET /batches` | 12 | `PUT /batches/{id}/cvat/tasks` |
| 4 | `GET /batches/{id}` | 13 | `POST /batches/{id}/cvat/pull` |
| 5 | `GET /batches/{id}/invalid` | 14 | `POST /batches/{id}/cvat/upload` |
| 6 | `POST /batches/{id}/run` | 15 | `POST /batches/{id}/measure` |
| 7 | `GET /batches/{id}/images?risk=&sample=&page=&size=` | 16 | `GET /metrics/compare?batch_id=` |
| 8 | `GET /images/{id}` | 17 | `GET /experiments/{name}` |
| 9 | `GET /images/{id}/overlay` | 18 | `GET /models` |

JSON mẫu của từng endpoint: `api-examples/`. Frontend copy sang `frontend/src/mocks/`.

## Chạy (Windows, Git Bash)

```bash
# 1. Database (ở gốc repo, cần Docker Desktop)
docker compose up -d db
docker compose ps                     # db phải "healthy"

# 2. Môi trường Python 3.12
cd backend
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt -e ../pipeline

# 3. Chạy API  → tài liệu tự sinh: http://localhost:8000/docs
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# 4. Test (tự tạo database m26_test)
.venv/Scripts/python -m pytest -q
```

## Xem / sửa dữ liệu bằng IDE (pgAdmin, DBeaver, DataGrip, VS Code)

Kết nối: host `localhost` · port `5432` · database `m26` · user/mật khẩu `m26` / `m26`
(`m26_test` là database của pytest, bị xóa sạch mỗi lần chạy test – đừng sửa ở đó).

```bash
.venv/Scripts/python -m scripts.dev_db              # tạo 7 bảng (không cần bật API)
.venv/Scripts/python -m scripts.dev_db --seed       # thêm dữ liệu mẫu: 4 batch "demo-..." ở 4 trạng thái
.venv/Scripts/python -m scripts.dev_db --clear-demo # xóa dữ liệu mẫu, giữ dữ liệu thật
.venv/Scripts/python -m scripts.dev_db --status     # đếm số dòng mỗi bảng
```
Dữ liệu mẫu chỉ có trong DB: ảnh/overlay không có file thật, nên `GET /images/{id}/overlay` của batch mẫu trả 404.

## Biến `.env` (copy `.env.example` ở gốc repo → `.env`)

| Biến | Dùng cho |
|---|---|
| `DATABASE_URL` | PostgreSQL chính |
| `TEST_DATABASE_URL` | PostgreSQL cho pytest (mặc định `.../m26_test`) |
| `CVAT_URL`, `CVAT_TOKEN` | Tự động hóa CVAT. Token tự tạo trên CVAT, **không commit, không log** |
| `M26_FAKE_PIPELINE` | `1` = hàm Pipeline chưa xong thì dùng kết quả giả (SRS 6.6); `0` khi Pipeline báo xong |
| `CORS_ORIGINS` | Domain web demo được gọi API (phân cách dấu phẩy) |
| `M26_DATA_DIR`, `M26_MODELS_DIR` | Thư mục dữ liệu, model (mặc định `data/`, `models/` ở gốc repo) |

## Quy tắc

- Chỉ `from m26pipeline import ...`; ngoại lệ: `m26pipeline.types` (kiểu, `to_dict`) và `m26pipeline.config` (đường dẫn) – SRS 6.2.
- Chỉ Backend ghi DB. Đổi bảng → sửa `app/db/schema.sql` **và** SRS 6.4.
- Lỗi luôn `{"detail": "..."}`: 404 không có · 409 sai trạng thái batch · 422 dữ liệu sai · 502 CVAT lỗi.
- Ngưỡng lấy từ `m26pipeline.load_config()`, không viết số cứng.
