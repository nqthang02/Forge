# Frontend – LabelForge (web demo M26)

Phụ trách: **Frontend**. Chỉ sửa trong thư mục này.

- Yêu cầu: [`docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md`](../docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md) mục 7 (FR-F01…F14) và 6.3 (API). Hợp đồng API chi tiết, mã lỗi:
  [`docs/noi-bo/ban-giao/ban-giao-frontend.md`](../docs/noi-bo/ban-giao/ban-giao-frontend.md) + JSON mẫu [`backend/api-examples/`](../backend/api-examples/).
- Giao diện: Figma **"Labelpilot — UI/UX phác thảo"**, trang `LabelPilotUI` (hệ thành phần v3, bản Sáng + Tối).
- Web là lớp **điều phối và báo cáo**: chỉ gọi API Backend, **không gọi CVAT**, **không vẽ/sửa mask**
  (sửa trong CVAT – web chỉ mở link tab mới).

## Chạy

```bash
cd frontend
npm install
npm run dev:mock     # chạy không cần Backend: dữ liệu giả trong bộ nhớ, chạy trọn luồng
npm run dev          # gọi Backend thật ở VITE_API_URL (mặc định http://localhost:8000)
npm run lint         # kiểm tra kiểu TypeScript (strict)
npm run build        # bản build vào dist/ (đã loại hẳn code mock)
```

Biến môi trường đọc từ `.env` **ở gốc repo** (`envDir: '..'`):

| Biến | Ý nghĩa |
|---|---|
| `VITE_API_URL` | Gốc API Backend, mặc định `http://localhost:8000` |
| `VITE_USE_MOCK` | `1` = dùng bộ giả lập (giống `npm run dev:mock`) |

Chạy với Backend thật: mở web ở **`http://localhost:5173`** (đúng `localhost`, đừng dùng `127.0.0.1`) – cookie phiên
`SameSite=Lax` chỉ gửi khi web và API cùng site. Deploy thì web + API phải cùng tên miền gốc và domain web nằm trong
`CORS_ORIGINS` của Backend.

Ở chế độ mock: đã đăng nhập sẵn (`an@vi.du`), CVAT đã nối; đăng nhập lại bằng email/mật khẩu bất kỳ; token CVAT ≥ 10 ký tự
là hợp lệ. Tải lại trang thì dữ liệu giả về trạng thái đầu.

## Công nghệ

React 19 + Vite + TypeScript (strict) · Tailwind CSS 4 (token màu Figma trong `src/index.css`) · TanStack Query 5
(cache, polling, hủy request) · React Router 7. Không dùng thư viện biểu đồ: các biểu đồ là div/SVG nhỏ theo đúng bản vẽ.

## Cấu trúc

```
src/
├── main.tsx              QueryClient (401 ở bất kỳ đâu → về /login), Router, Toast
├── App.tsx               định tuyến + RequireAuth
├── index.css             token màu Sáng/Tối, font, kiểu chữ v3 (t-display, t-title, t-h3, t-label, t-small, t-code…)
├── labels.ts             nhãn tiếng Việt cho mọi mã (trạng thái, rủi ro, lý do loại ảnh, lý do QC, job CVAT)
├── api/
│   ├── client.ts         api(): credentials include, X-Requested-With cho request ghi, lỗi → ApiError(status, detail)
│   ├── types.ts          kiểu theo backend/app/schemas.py
│   └── hooks.ts          một hook cho mỗi endpoint (đọc + ghi); trang không gọi api() trực tiếp
├── mocks/server.ts       bộ giả lập Backend (chỉ nạp khi bật mock)
├── lib/                  format.ts (số/ngày kiểu VN, null ≠ 0) · useSelectedBatch.ts (?batch= trên URL)
├── assets/               icon v3 + logo tải từ Figma (icon tô màu bằng CSS mask → đổi màu theo theme)
├── components/
│   ├── Layout.tsx        Sidebar v3 (menu, số batch, thẻ CVAT, Sáng/Tối) · TopBar (breadcrumb, người dùng, Đăng xuất) · Page
│   ├── ui.tsx            Button, Chip, Card, Meter, StatCell/StatStrip, Field, Segmented
│   ├── domain.tsx        StatusChip, RiskChip, RiskMix, BatchStepper (6 bước), MiniStepper, OpenCvatButton, BatchPicker
│   ├── StatePanel.tsx    đang tải · chưa có dữ liệu · lỗi (+ QueryState)
│   └── Toast.tsx         thông báo + useErrorToast (rẽ nhánh theo mã lỗi)
└── pages/                xem bảng dưới
```

## Các trang

| Route | Trang (Figma) | SRS | Endpoint |
|---|---|---|---|
| `/login`, `/register` | Đăng nhập / Đăng ký | F12 | `GET /health` (ẩn Đăng ký khi `allow_signup=false`), 19, 20 |
| `/` | Tổng quan (Trang 1) | F11 | 3, 4 (batch đang chạy), 16 (batch đã đo mới nhất) |
| `/batches` | Quản lý batch (Trang 2) | F02, F03 | 3, 2, 26, 5 |
| `/batches/:id` | Tiến trình batch (Trang 3) | F04, F05, F14 | 4 (hỏi lại 3 s / 30 s), 5, 6, 11, 12, 13, 14, 15 |
| `/review?batch=&tab=` | Phân loại QC (Trang 4) | F06 | 4, 7, 9, 10 |
| `/review/images/:id` | Chi tiết ảnh (Trang 5) | F07 | 8, 9, 10 |
| `/compare?batch=` | Baseline vs Pilot (Trang 6) | F08–F10 | 16, 17 (`qc_by_risk`, `effort_curve`, `oracle_box`) |
| `/models` | Version model (Trang 7) | – | 18, 17 (`gold_v0_v1`) |
| `/settings` | Cài đặt (Trang 8) | F13 | `GET /health`, 22, 23, 25, 17 (`qc_calibration`, `gold_v0_v1`) |

## Luồng người dùng

```
Đăng nhập ─► Cài đặt: nối CVAT (URL + access token) ─► Batch: Tạo (split | tải ảnh | thư mục) ─► Kiểm tra ảnh (Cổng A)
   ─► Chạy AI (thanh tiến độ, hỏi lại 3 s) ─► Phân loại QC Đỏ/Vàng/Xanh + mẫu duyệt ─► Đẩy lên CVAT (hoặc Làm tay: nhập id task)
   ─► người dùng sửa + duyệt trong CVAT (nút "Mở trong CVAT ↗" mở đúng job/frame) ─► Lấy kết quả (hoặc Làm tay: tải file)
   ─► Đo chỉ số ─► So sánh Baseline vs Pilot (+ xuất CSV)
```

### 1. Đăng nhập và phiên

- Mở web → `GET /auth/me`: 200 vào app, 401 → `/login?next=<trang đang mở>`; đăng nhập xong quay lại `next`.
- 401 ở **bất kỳ** request nào (phiên hết hạn) → `QueryCache/MutationCache.onError` đặt người dùng = `null` → tự về `/login`.
- 429 (sai 5 lần/15 phút) → khóa nút Đăng nhập, hiện `detail`. Đăng xuất → `POST /auth/logout`, xóa toàn bộ cache.

### 2. Kết nối CVAT (Cài đặt)

- Chọn máy chủ từ `cvat_allowed_hosts` (`/health`), nhập token (ô mật khẩu) → `PUT /me/cvat`. Gửi xong xóa token khỏi state,
  **không bao giờ hiện lại token** – chỉ `•••• token_last4`.
- `status = invalid` → cảnh báo đỏ + nút "Nối lại". Thẻ CVAT ở sidebar: xanh (ok) · đỏ (invalid) · xám (chưa nối), bấm để vào Cài đặt.

### 3. Batch – thanh 6 bước

| `status` | Bước đang ở | Nút chính | Làm tay |
|---|---|---|---|
| `validated` | Chạy AI | **Chạy AI** (#6) | – |
| `ai_running` | Chạy AI (quay) | – (thanh tiến độ, hỏi lại mỗi 3 s) | – |
| `failed` | Chạy AI (lỗi, hiện `error`) | **Chạy AI lại** (#6) | – |
| `ai_done` | Đẩy lên CVAT | **Đẩy lên CVAT** (#11) – khóa + link Cài đặt khi chưa nối CVAT (F14) | Nhập id task (#12) |
| `in_cvat` | Sửa trên CVAT (quay; hỏi lại 30 s để cập nhật stage/state job) | **Lấy kết quả** (#13) | Tải `annotations` + `events` từng task (#14) |
| `results_pulled` | Đo chỉ số | **Đo chỉ số** (#15) | – |
| `measured` | xong | **Xem so sánh** | – |

- Danh sách task cần có (bảng task, form làm tay) lấy từ batch thực tế: màu có ảnh trong `risk_counts`, thêm `baseline`
  khi `baseline=true` – không giả định luôn đủ 4 task.
- Mọi lỗi của nút: toast `detail`, rồi **luôn nạp lại batch**. 409 có chữ "Kết nối CVAT" → toast có link sang Cài đặt;
  502 → toast gợi ý dùng "Làm tay".

### 4. Phân loại QC

- Chọn batch đã chạy AI xong (`?batch=`), 4 thẻ: **Đỏ / Vàng / Xanh** (số đếm từ `risk_counts`, không gọi API 3 lần) và
  **Mẫu duyệt Cổng D** (`sample=true`, = Đỏ + mẫu Vàng + mẫu Xanh).
- Lưới overlay 24 ảnh/trang, đã sắp `qc_score` tăng dần (Backend). Chuyển trang giữ ảnh cũ mờ đi tới khi có trang mới
  (`keepPreviousData`), ảnh `loading="lazy"`.
- Nút **CVAT ↗** (từ `in_cvat`): mở tab trống ngay trong cú bấm (tránh chặn popup) → lấy link `#10` → chuyển tab tới đó.
- Chi tiết ảnh: overlay PNG của Backend + bảng object xếp đáng ngờ trước (`p_wrong`, SAM). Rê chuột vào object → khung
  sáng trên ảnh (SVG theo `bbox`). Batch thí nghiệm có thêm nút **Mở Baseline** (ảnh không thuộc nửa Baseline → 404 → toast).

### 5. So sánh

- 4 ô số: time saved %, mIoU, clicks/object, giây/object (Pilot) + % so với Baseline; nguồn mốc Baseline
  (`this_batch` / `reference` → link sang batch đó / không có).
- Biểu đồ "Từ Baseline đến Pilot" (3 chỉ số), mIoU theo lớp, giây/object theo màu, **AI so với nhãn cuối**
  (giữ/sửa/xóa/thêm theo màu) + banner cảnh báo Xanh khi `green_alert`.
- **Kiểm chứng Pipeline**: mIoU mask AI theo màu (kiểm tra Đỏ < Vàng < Xanh), đường công sức – sai sót (luật vs learned),
  oracle box. File chưa có (404) → "Chưa có số liệu".
- **Xuất CSV** làm ở trình duyệt từ dữ liệu `#16` (UTF-8 có BOM để Excel đọc đúng tiếng Việt).
- `null` luôn hiện "–" hoặc câu giải thích ("Chưa có GT", "Chưa có log"), **không bao giờ thành 0**.

### 6. Model và Cài đặt (chỉ xem)

- Model: thẻ điểm test vàng `gold_v0_v1` (v0 → model đang dùng: mIoU, lớp khó, SAM oracle, chênh lệch so với v0) + `GET /models`.
- Ngưỡng Cổng C (`learned_red_below` / `learned_green_from`) và tỉ lệ mẫu duyệt 100/20/5 % **chỉ hiển thị**: theo quy trình,
  ngưỡng chốt từ seed và giữ cố định, không chỉnh trên web.

## Khác với bản vẽ Figma (và lý do)

| Chỗ trong Figma | Làm thế nào | Lý do |
|---|---|---|
| Thẻ CVAT "Token giữ ở Backend", Cài đặt không có ô token | Ô nhập token + trạng thái kết nối riêng từng người | SRS 2.5: mỗi người nối CVAT của mình (FR-F13) |
| Ô tìm kiếm "Ctrl K" ở TopBar | Thay bằng tên người dùng + Đăng xuất | Backend chưa có API tìm kiếm; FR-F01 cần nút Đăng xuất |
| Bước Validation · YOLO · QC1 · SAM2 · QC2 · CVAT | 6 bước theo trạng thái batch (SRS 4.2) | Backend chỉ trả `status` + `progress`, không trả từng bước AI |
| Khung log chạy (`GET /runs/{id}`) | Bảng task CVAT (FR-F05) | Backend chưa có API log – xem đề xuất ở `backend/README.md` |
| Form tạo batch: chọn lớp, ngân sách | Nguồn ảnh: split / tải lên / thư mục + batch thí nghiệm H1/H2 | Backend không nhận lớp/ngân sách; 8 lớp cố định |
| Bộ lọc Lớp / Sắp xếp / Trạng thái duyệt ở Phân loại | Không làm | API #7 chỉ lọc `risk`, `sample`, thứ tự cố định |
| Bật/tắt lớp Box/Mask AI/Mask đã sửa/GT, trang "So sánh trượt" | Không làm | Backend chỉ có một overlay PNG – đề xuất ở `backend/README.md` |
| Clicks theo lớp, bảng theo annotator | mIoU theo lớp, giây/object theo màu | `#16` chưa có số theo lớp/annotator cho clicks |
| Nút "Triển khai" model, sửa ngưỡng/tỉ lệ mẫu | Chỉ xem | Nhận model do Pipeline quyết theo thẻ điểm; ngưỡng cố định (không tự chỉnh) |
| Nhãn ưu tiên P0/P1/P2 cạnh tiêu đề | Không hiện | Là chú thích thiết kế, không phải nội dung sản phẩm |

## Hiệu năng

- TanStack Query: cache theo khóa, `staleTime` 15 s, không refetch khi đổi tab; chỉ hỏi lại định kỳ khi `ai_running` (3 s)
  hoặc `in_cvat` (30 s); không thử lại lỗi 4xx.
- Mock nạp động và bị loại khỏi bản build thật. Ảnh overlay `loading="lazy"` + `decoding="async"`.
- Theme đặt trước khi React vẽ (script trong `index.html`) → không nháy màu.
