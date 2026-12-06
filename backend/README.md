# Backend – API cho bản demo

Phụ trách: **Backend**. Chỉ sửa trong thư mục này (và `docker-compose.yml` ở gốc repo).

> **Yêu cầu đầy đủ nằm ở [`docs/SRS_M26.md`](../docs/SRS_M26.md) mục 6** (API, JSON mẫu, bảng DB, chế độ giả)
> và mục 8 (CVAT). Chỗ nào file này khác SRS thì **làm theo SRS**. Việc của bạn: mã **B-01 … B-10** (SRS 11.2).

## Tóm tắt
- FastAPI + **PostgreSQL 16** (docker compose, service `db`). Bảng tạo bằng `app/db/schema.sql` khi khởi động, **không Alembic**.
- Gọi Pipeline: **chỉ** `from m26pipeline import ...` (hợp đồng 1.1.0, xem `pipeline/CHANGELOG.md`).
  Ngưỡng lấy bằng `load_config()`, không viết số cứng.
- CVAT qua **`cvat-sdk==2.76.0`** (server `cvat.edufun.ai` 2.76.0). Luôn có đường làm tay (#12, #14).
- 19 endpoint (SRS 6.3), JSON mẫu (SRS 6.4) → copy thành file trong `api-examples/` ngày 1 (việc B-02) để Frontend làm mock.
- Hàm Pipeline chưa xong → `M26_FAKE_PIPELINE=1` dùng kết quả giả (SRS 6.6).
- `.env` đặt ở **gốc repo**; app đọc `../.env`. Đường dẫn tương đối tính từ gốc repo.

## Cấu trúc
```
backend/
├── app/main.py · app/config.py
├── app/db/schema.sql · app/db/session.py
├── app/routers/   batches.py · images.py · cvat.py · metrics.py · experiments.py · meta.py
├── app/services/  pipeline.py · cvat_client.py · storage.py
├── api-examples/  JSON mẫu (hợp đồng với Frontend)
└── tests/         fixtures/ (tối đa 5 ảnh nhỏ)
```

## Chạy
```bash
# ở gốc repo
copy .env.example .env               # điền CVAT_TOKEN, CVAT_PROJECT_ID (KHÔNG commit .env)
docker compose up -d db

cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e ../pipeline            # từ việc B-08 (chạy AI thật): pip install -e "../pipeline[ai]"
uvicorn app.main:app --reload --port 8000
# Tài liệu API tự sinh: http://localhost:8000/docs
```

## Ghi chú cần bổ sung khi làm
- Cách gọi API log sự kiện của CVAT 2.76 (xác minh cùng admin ở việc A-03, SRS 8.5).
