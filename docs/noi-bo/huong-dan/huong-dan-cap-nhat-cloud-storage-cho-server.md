# Hướng dẫn cập nhật tính năng Lưu ảnh Cloud (S3 / Backblaze B2) cho máy Server đang Deploy

Tài liệu này dành cho **người đang vận hành máy Server / Host** (chạy Backend FastAPI + Caddy + Cloudflare Tunnel) để cập nhật bản cải tiến **lưu ảnh lên cloud chuẩn S3 (Backblaze B2)** và trang **Ảnh của tôi (`/my-images`)** mà **không làm đổi link Cloudflare Tunnel**.

---

## 1. Bản cập nhật này gồm những gì?

### File & thành phần mới
- **Backend:**
  - `backend/app/services/blob.py` — đẩy/tải file từ bucket S3 riêng tư (`data/` làm bộ đệm local) và sinh link xem ảnh ký tạm (`presign`).
  - `backend/app/services/library.py` — thống kê dung lượng, hạn mức tài khoản (`M26_USER_QUOTA_MB`) và xóa batch kèm dọn file trên cloud.
  - `backend/scripts/migrate_to_cloud.py` — script đưa ảnh của các batch cũ đang nằm trên ổ đĩa lên bucket cloud (an toàn, không xóa file local).
  - `backend/tests/test_cloud_storage.py` — 10 test tự động cho lưu trữ cloud.
  - `backend/requirements.txt` — thêm `boto3>=1.34` (và `moto[s3]>=5` cho test).
  - `backend/app/db/schema.sql` — tự động thêm cột `images.bytes` khi Backend khởi động (`init_schema`).
- **Frontend:**
  - `frontend/src/pages/MyImagesPage.tsx` — trang **Ảnh của tôi** (`/my-images`) hiển thị dung lượng đã dùng, hạn mức và cho xóa batch.
  - Cập nhật router, sidebar và API hooks (`frontend/src/App.tsx`, `Layout.tsx`, `api/hooks.ts`, `api/types.ts`).

---

## 2. Chuẩn bị trước khi cập nhật

Bạn cần nhận **9 dòng cấu hình Backblaze B2** từ người quản trị bucket qua kênh nhắn tin riêng *(tuyệt đối không commit vào Git)*:
- `M26_STORAGE=s3`
- `S3_ENDPOINT`
- `S3_REGION`
- `S3_BUCKET`
- `S3_ACCESS_KEY_ID`
- `S3_SECRET_ACCESS_KEY`
- `S3_PREFIX` (để trống nếu dùng gốc bucket — **mọi máy dùng chung DB phải dùng cùng bucket và `S3_PREFIX`**)
- `S3_URL_TTL=600`
- `M26_USER_QUOTA_MB=2048`

---

## 3. Quy trình cập nhật trên máy Server (mất ~2 phút)

> **Mẹo giữ nguyên link public:** Chỉ cần tắt **Terminal Backend (`uvicorn`)**. **Không cần tắt** cửa sổ `caddy` và `cloudflared` (đặc biệt nếu đang dùng Quick Tunnel `trycloudflare.com` thì link sẽ không bị đổi).

### Bước 1: Dừng Backend
Ở cửa sổ terminal đang chạy `uvicorn`, nhấn `Ctrl + C`.

### Bước 2: Kéo code mới nhất từ GitHub
Tại thư mục gốc `Forge`:
```powershell
git fetch origin
git pull origin main
```
*(Nếu code mới đang ở nhánh `nam` chưa kịp merge vào `main`, tạm thời chạy: `git checkout nam` rồi `git pull origin nam`).*

### Bước 3: Cài thêm thư viện Python mới (`boto3`)
- **Windows (PowerShell):**
  ```powershell
  .\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
  ```
- **Linux / Ubuntu:**
  ```bash
  backend/.venv/bin/python -m pip install -r backend/requirements.txt
  ```

### Bước 4: Thêm cấu hình Cloud Storage vào `.env`
Mở file `.env` ở thư mục gốc `Forge/.env` và dán khối cấu hình Backblaze B2 đã nhận ở Mục 2 vào cuối file:

```env
# --- Lưu ảnh lên cloud (Backblaze B2) ---
M26_STORAGE=s3
S3_ENDPOINT=https://s3.us-east-005.backblazeb2.com
S3_REGION=us-east-005
S3_BUCKET=forge-m26-images-2026
S3_ACCESS_KEY_ID=<nhập_keyID_được_gửi_riêng>
S3_SECRET_ACCESS_KEY=<nhập_applicationKey_được_gửi_riêng>
S3_PREFIX=
S3_URL_TTL=600
M26_USER_QUOTA_MB=2048
```

*(Đảm bảo `M26_IMPORT_ROOT=./data/import` nằm trong thư mục `data/` để ảnh tải lên được đẩy lên cloud).*

### Bước 5: Build lại Frontend
```powershell
cd frontend
npm run build
cd ..
```
*(Caddy tự động phục vụ thư mục `frontend/dist` mới ngay khi build xong, không cần khởi động lại Caddy).*

### Bước 6: Khởi động lại Backend
- **Windows (PowerShell):**
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
- **Linux / Ubuntu:**
  ```bash
  cd backend
  .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
Chờ terminal báo `Application startup complete.` (Backend tự động nâng cấp schema DB và kiểm tra cấu hình S3).

### Bước 7: Đẩy ảnh các batch cũ trên máy Server lên Cloud *(chỉ chạy 1 lần)*
Mở một cửa sổ terminal mới tại thư mục `backend/`:
- **Windows (PowerShell):**
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m scripts.migrate_to_cloud           # chạy thử: xem danh sách file sẽ đẩy
  .\.venv\Scripts\python.exe -m scripts.migrate_to_cloud --apply   # đẩy thật lên Backblaze B2
  ```
- **Linux / Ubuntu:**
  ```bash
  cd backend
  .venv/bin/python -m scripts.migrate_to_cloud
  .venv/bin/python -m scripts.migrate_to_cloud --apply
  ```
> Script chỉ đẩy các file đang có trên máy này, **không xóa file local** và tự bỏ qua các file đã có trên cloud cùng dung lượng nên chạy lại nhiều lần đều an toàn.

---

## 4. Checklist kiểm tra sau khi cập nhật

- [ ] Mở `https://<link-public>/api/health` → trả về `200 OK`.
- [ ] Mở trang web → bấm F5 (hoặc `Ctrl + Shift + R` xóa cache trình duyệt) → thấy mục **Ảnh của tôi** ở thanh bên trái (`/my-images`).
- [ ] Vào **Ảnh của tôi** → hiển thị danh sách batch, dung lượng đã dùng và thanh hạn mức (`2048 MB`).
- [ ] Tạo thử 1 batch upload 1–2 ảnh → mở chi tiết ảnh thấy hiển thị bình thường (và máy khác dùng chung DB + bucket cũng xem được ảnh này).
- [ ] Chạy AI trên batch mới → ảnh overlay tự động được đẩy lên cloud.

---

## 5. Xử lý nhanh lỗi thường gặp

| Lỗi gặp phải | Nguyên nhân | Cách khắc phục |
|---|---|---|
| `ModuleNotFoundError: No module named 'boto3'` | Chưa chạy lại `pip install -r backend/requirements.txt` | Chạy lại Bước 3 rồi bật lại Backend |
| Backend báo thiếu biến `S3_*` khi khởi động | Thiếu 1 trong các biến `S3_ENDPOINT`, `S3_REGION`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` trong `.env` | Kiểm tra lại Bước 4, không để khoảng trắng thừa |
| Một số batch cũ vẫn lỗi ảnh `404` | Batch đó được tạo trên một máy khác chưa chạy `migrate_to_cloud --apply` | Nhờ máy đã tạo batch đó cấu hình chung bucket và chạy `python -m scripts.migrate_to_cloud --apply` |
| Không thấy mục **Ảnh của tôi** trên web | Chưa chạy `npm run build` ở `frontend/` hoặc trình duyệt còn cache cũ | Chạy lại Bước 5 rồi bấm `Ctrl + Shift + R` trên trình duyệt |
