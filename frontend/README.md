# Frontend – giao diện bản demo

Phụ trách: **nhóm Frontend**. Chỉ sửa trong thư mục này.

## Khởi tạo project (làm một lần, ngay trong thư mục này)

```bash
cd frontend
npm create vite@latest . -- --template react-ts
npm install
npm run dev        # http://localhost:5173
```

Gợi ý thư viện: Tailwind CSS, TanStack Query (gọi API), Recharts (biểu đồ).
Địa chỉ backend lấy từ biến `VITE_API_URL` (xem `.env.example` ở thư mục gốc).

## Trang cần có (bản demo)

| Trang | Nội dung | API |
|---|---|---|
| **Batch** | Tạo batch, bấm "Chạy AI", xem tiến trình | `POST /batches`, `POST /batches/{id}/run` |
| **Phân loại** | 3 tab Đỏ / Vàng / Xanh, lưới ảnh có mask, nút "Mở trong CVAT ↗" | `GET /batches/{id}/images?risk=`, `GET /images/{id}/overlay`, `GET /images/{id}/cvat-url` |
| **So sánh** ★ | Bảng + biểu đồ Baseline vs Pilot: mIoU, clicks/object, thời gian | `GET /metrics/compare?batch_id=` |
| Tổng quan (nếu kịp) | Thẻ số liệu chính | |

## Quy tắc
- Chỉ gọi API của backend, không gọi thẳng CVAT.
- **Không làm công cụ vẽ/sửa mask**: việc sửa nhãn làm trong CVAT, web chỉ mở link ở tab mới.
- Khi backend chưa xong, dùng dữ liệu giả đặt trong `src/mocks/`.
