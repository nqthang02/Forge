# M26 – SAM2 Assisted Segmentation

Quy trình gán nhãn segmentation **bán tự động** trên BDD100K: AI (YOLO-World + SAM2) tạo mask gợi ý,
tự đánh giá rủi ro **Đỏ / Vàng / Xanh** (learned QC), annotator sửa trên **CVAT**, rồi so sánh với gán tay
(**Baseline vs Pilot**) và cải tiến model qua một vòng v0 → v1.

| Đề bài | Nội dung |
|---|---|
| Mã đề | M26 – AI-assisted Annotation (Nâng cao) |
| Dữ liệu | BDD100K segmentation (bộ 10K) |
| Đầu ra | Demo app / CVAT workflow + so sánh thời gian |
| Chỉ số (Baseline → Pilot) | **mIoU**, **clicks/object**, **time saved** |

**Đọc đầu tiên:** [docs/SRS_M26.md](docs/SRS_M26.md) – yêu cầu, hợp đồng giữa các phần, **chia việc từng người**.
Sơ đồ quy trình đã chốt: [docs/diagrams/M26_quy_trinh_chot.pdf](docs/diagrams/M26_quy_trinh_chot.pdf).

---

## Cấu trúc thư mục và người phụ trách

```
M26-SAM2-Assisted-Segmentation/
├── pipeline/              ← AI pipeline, package m26pipeline          – Pipeline
│   ├── m26pipeline/types.py         hợp đồng dữ liệu H1 (Pipeline giữ)
│   └── configs/default.yaml     nguồn duy nhất của mọi ngưỡng
├── backend/           ← FastAPI + PostgreSQL + CVAT           – Backend
│   └── api-examples/            JSON mẫu = hợp đồng H2 cho Frontend
├── frontend/          ← React + Vite                          – Frontend
├── cvat/              ← nhãn, quy ước task, hướng dẫn annotator – Pipeline
├── experiments/       ← số liệu thí nghiệm, file JSON cho biểu đồ – Pipeline
├── docs/              ← SRS, sơ đồ, đề bài, nhật ký, báo cáo  – Pipeline
├── docker-compose.yml ← PostgreSQL 16                         – Backend
├── data/              ← dữ liệu (KHÔNG commit)
└── models/            ← trọng số (KHÔNG commit)
```

**Quy tắc:** mỗi người chỉ sửa thư mục của mình (bảng đầy đủ: SRS mục 3.2). Cần đổi chỗ khác → nhắn chủ thư mục.

⛔ **Cấm push file bảo mật** (`.env`, token, khoá, `kaggle.json`, dữ liệu, model…): danh mục đầy đủ ở **SRS mục 11.7**, đã chặn trong `.gitignore`. Lỡ push token → đổi token ngay và báo nhóm.

## Luồng giữa các phần

```
frontend ──REST (H2)──▶ backend ──import m26pipeline (H1)──▶ pipeline
                          │  └──▶ PostgreSQL (chỉ backend ghi)
                          └──cvat-sdk 2.76.0 (H3)──▶ CVAT cvat.edufun.ai ◀── annotator, người duyệt
```

## Bắt đầu nhanh

```bash
copy .env.example .env               # tự điền token CVAT, DATABASE_URL (KHÔNG commit .env)

# Pipeline
cd pipeline && python -m venv .venv && .venv\Scripts\activate
pip install -e ".[ai,dev]" && pytest

# Backend + PostgreSQL (xem backend/README.md)
docker compose up -d db
cd backend && uvicorn app.main:app --reload --port 8000

# Frontend (xem frontend/README.md)
cd frontend && npm install && npm run dev
```
