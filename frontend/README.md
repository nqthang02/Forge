# Frontend – giao diện bản demo

Phụ trách: **Frontend**. Chỉ sửa trong thư mục này.

> **Yêu cầu đầy đủ nằm ở [`docs/SRS_M26.md`](../docs/SRS_M26.md) mục 7** (trang, nhãn tiếng Việt, màu, định dạng số,
> thanh 6 bước) và **mục 6.3–6.4** (API + JSON mẫu). Chỗ nào file này khác SRS thì **làm theo SRS**.
> Việc của bạn: mã **F-01 … F-08** (SRS 11.3).

## Tóm tắt
- React + Vite + TypeScript. Gợi ý: Tailwind CSS, TanStack Query, Recharts.
- 3 trang: **Batch** (danh sách, tạo, chi tiết + thanh 6 bước), **Phân loại** (Đỏ/Vàng/Xanh), **So sánh** ★ (+ Tổng quan nếu kịp).
- Chỉ gọi API Backend, **không** gọi CVAT, **không** làm công cụ vẽ/sửa mask (sửa ở CVAT, web chỉ mở link tab mới).
- Danh mục (lớp + màu, split, enum, ngưỡng, số ảnh/trang) lấy từ `GET /meta`, không viết cứng.
- Làm ngay ngày 1 bằng **mock**: dựng từ JSON mẫu SRS 6.4 (Backend sẽ đặt bản file ở `backend/api-examples/`),
  copy vào `src/mocks/`; thao tác ghi giả lập đổi trạng thái trong bộ nhớ.

## Khởi tạo (một lần, trong thư mục này)
```bash
cd frontend
npm create vite@latest . -- --template react-ts
npm install
npm run dev        # http://localhost:5173
```
Trong `vite.config.ts` đặt `envDir: '..'` để đọc `.env` ở gốc repo. Biến dùng: `VITE_API_URL`, `VITE_USE_MOCK`.

## Cấu trúc gợi ý
```
src/
├── api/        client.ts · types.ts (theo JSON mẫu) · hooks.ts
├── mocks/      copy từ backend/api-examples/ + bộ giả lập trạng thái
├── labels.ts   nhãn tiếng Việt cho mọi mã (SRS 7.4)
├── components/ RiskBadge · StatusStepper · ImageGrid · MetricCard · EmptyState
└── pages/      BatchesPage · BatchDetailPage · ReviewPage (Phân loại) · ComparePage
```
