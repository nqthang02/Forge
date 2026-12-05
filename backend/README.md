# Backend – API cho bản demo

Phụ trách: **nhóm Backend**. Chỉ sửa trong thư mục này.

Backend là lớp **mỏng**: nhận yêu cầu từ frontend, gọi các hàm của `m26pipeline`, kết nối CVAT.
Đây là bản demo nên giữ đơn giản: không cần hàng đợi, không cần migration, lưu trạng thái bằng
file JSON hoặc một file SQLite trong `data/`.

## Cấu trúc

```
backend/
├── app/
│   ├── main.py          ← khởi tạo FastAPI, khai báo router
│   ├── routers/         ← mỗi nhóm API một file: batches.py, images.py, metrics.py
│   └── services/        ← pipeline.py (gọi m26pipeline), cvat_client.py (gọi CVAT)
├── tests/
└── requirements.txt
```

## API cần có (khoảng 6)

| Endpoint | Việc | Gọi |
|---|---|---|
| `POST /batches` | Tạo batch từ thư mục ảnh | `m26pipeline.validate_images` |
| `POST /batches/{id}/run` | Chạy AI | `detect → qc_boxes → segment → qc_masks → to_coco` |
| `GET /batches/{id}/images?risk=red\|yellow\|green` | Danh sách ảnh theo mức rủi ro | dữ liệu đã lưu |
| `GET /images/{id}/overlay` | Ảnh PNG có mask | `m26pipeline.render_overlay` |
| `GET /images/{id}/cvat-url` | Link mở job trên CVAT | CVAT |
| `GET /metrics/compare?batch_id=` | Bảng Baseline vs Pilot | `compute_miou`, `parse_cvat_logs` |

## Quy tắc
- Chỉ import từ `m26pipeline` (ví dụ `from m26pipeline import detect`), không import module con.
- Kiểu dữ liệu xem ở `pipeline/m26pipeline/types.py`; chuyển sang JSON bằng `m26pipeline.types.to_dict`.
- Hàm pipeline nào chưa xong sẽ báo `NotImplementedError`: tạm trả dữ liệu mẫu, xem `pipeline/README.md` để biết tiến độ.
- Token CVAT đọc từ `.env` (`CVAT_URL`, `CVAT_TOKEN`), không ghi vào code.

## Chạy

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e ../pipeline
uvicorn app.main:app --reload --port 8000
# Tài liệu API tự sinh: http://localhost:8000/docs
```
