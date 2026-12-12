# Hướng dẫn Deploy máy Host (FE + BE + AI Pipeline thật) qua Cloudflare Tunnel

Tài liệu này dành cho **máy chủ riêng (máy thành viên trong nhóm / máy có GPU)** đảm nhận việc chạy toàn bộ hệ thống **Forge (M26)** gồm Frontend, Backend, và Pipeline AI thật (`YOLO + SAM2 + QC`, `M26_FAKE_PIPELINE=0`) rồi public ra link HTTPS bằng **Cloudflare Tunnel** (miễn phí).

---

## Kiến trúc vận hành trên máy Host

```text
[Người dùng / Giám khảo]
         │  HTTPS (1 domain duy nhất từ Cloudflare Tunnel)
         ▼
   [cloudflared] ──▶ [Caddy :8088]
                       ├── /       → Frontend static (frontend/dist)
                       └── /api/*  → FastAPI Backend (127.0.0.1:8000)
                                       ├── Pipeline AI thật (v8.pt + sam2.1_t.pt + qc-8.joblib)
                                       ├── Ổ đĩa thật (data/ giữ ảnh & mask bền vững)
                                       ├── Neon PostgreSQL Cloud (hoặc Postgres local)
                                       └── CVAT Cloud (https://app.cvat.ai / cvat.edufun.ai)
```

> **Tại sao đi qua Caddy trên 1 cổng duy nhất (`8088`)?**
> - Frontend và Backend chạy **cùng 1 domain (Same-Origin)** → cookie đăng nhập `m26_session` (`SameSite=Lax`) hoạt động ổn định trên mọi trình duyệt (Chrome, Safari, Edge).
> - Không xung đột đường dẫn `/batches`, `/models` giữa React Router và FastAPI vì mọi API đều có tiền tố `/api`.
> - Không bị giới hạn dung lượng upload 4.5 MB hay timeout ngắn như Vercel/Render Free.

---

## 0. Yêu cầu phần mềm trên máy Host

- **Git**, **Python 3.11 hoặc 3.12**, **Node.js 20+**
- **Cấu hình khuyến nghị:** RAM ≥ 8 GB, ổ đĩa trống ≥ 10 GB. Có GPU NVIDIA (CUDA) sẽ chạy AI rất nhanh (~0.3–1s/ảnh); không có GPU vẫn chạy được trên CPU (~3–8s/ảnh).
- **Caddy** (reverse proxy nhẹ, 1 file thực thi):
  - Windows (PowerShell): `winget install CaddyServer.Caddy`
  - Ubuntu/Debian: `sudo apt install -y caddy`
- **Cloudflare Tunnel (`cloudflared`)**:
  - Windows (PowerShell): `winget install Cloudflare.cloudflared`
  - Ubuntu/Debian:
    ```bash
    curl -L https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb -o cloudflared.deb
    sudo dpkg -i cloudflared.deb
    ```

*(Sau khi cài bằng `winget` trên Windows, mở lại cửa sổ PowerShell mới để nhận lệnh `caddy` và `cloudflared`).*

---

## Bước 1: Clone mã nguồn và chép bộ model AI thật

```powershell
git clone https://github.com/nqthang02/Forge.git
cd Forge
git checkout main
```

Đảm bảo trên máy Host đã có đủ 3 file model thật (nhận từ thành viên giữ model vì file nặng không push lên Git):
- `models/finetuned/v8.pt` (~25 MB)
- `models/finetuned/sam_v8/sam2.1_t.pt` (~75 MB)
- `models/qc/qc-8.joblib`

---

## Bước 2: Cài đặt môi trường Python (Backend + Pipeline AI thật)

### Trên Windows (PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -e "..\pipeline[ai]"
cd ..
```

### Trên Linux / Ubuntu
```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install -e "../pipeline[ai]"
cd ..
```

> **Nếu máy có GPU NVIDIA:** cài lại PyTorch bản CUDA để chạy trên GPU thay vì CPU (ví dụ CUDA 12.1):
> ```bash
> # Windows: .\backend\.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
> # Linux:   backend/.venv/bin/python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
> ```
> Kiểm tra GPU đã nhận chưa:
> ```bash
> # Windows: .\backend\.venv\Scripts\python.exe -c "import torch; print('CUDA:', torch.cuda.is_available())"
> # Linux:   backend/.venv/bin/python -c "import torch; print('CUDA:', torch.cuda.is_available())"
> ```

---

## Bước 3: Tạo file `.env` ở thư mục gốc repo

Sao chép `.env.example` thành `.env` rồi điền các giá trị thực tế:

```env
# --- Thư mục dữ liệu và model ---
M26_DATA_DIR=./data
M26_MODELS_DIR=./models
M26_IMPORT_ROOT=./data/import

# --- Database (Neon PostgreSQL Cloud của nhóm) ---
# Nên dùng 1 branch riêng trên Neon cho bản deploy để không lẫn dữ liệu dev
DATABASE_URL=postgresql://<user>:<password>@<neon-host>/neondb?sslmode=require

# --- Khóa mã hóa token CVAT (PHẢI giống hệt khóa đang dùng với Neon DB này) ---
CVAT_TOKEN_KEY=<nhập_khóa_Fernet_của_nhóm>

# --- CVAT ---
CVAT_URL=https://cvat.edufun.ai
CVAT_ALLOWED_HOSTS=cvat.edufun.ai,app.cvat.ai
ALLOW_INSECURE_CVAT=0

# --- Backend Production + Pipeline AI thật ---
API_PORT=8000
M26_FAKE_PIPELINE=0
ALLOW_SIGNUP=1
SESSION_COOKIE_SECURE=1

# Điền đúng domain HTTPS public từ Cloudflare Tunnel (KHÔNG có dấu / ở cuối)
CORS_ORIGINS=https://<domain-tunnel-cua-ban>

# --- Frontend Production (dùng khi npm run build) ---
VITE_API_URL=/api
VITE_USE_MOCK=0
```

> **Lưu ý quan trọng:**
> - **Không** commit file `.env` lên Git.
> - `SESSION_COOKIE_SECURE=1` bắt buộc vì Cloudflare Tunnel chạy HTTPS.
> - `CORS_ORIGINS` phải khớp **từng ký tự** với link HTTPS công khai, nếu sai sẽ bị lỗi `403 Nguồn gửi không hợp lệ` khi đăng nhập hoặc tạo batch.

---

## Bước 4: Build Frontend bản Production

```powershell
cd frontend
npm ci
npm run build
cd ..
```

Kết quả build nằm ở `frontend/dist/`. *(Mỗi lần `git pull` có thay đổi Frontend, chỉ cần chạy lại `npm run build`).*

---

## Bước 5: Tạo file `Caddyfile` ở thư mục gốc repo

Tạo file tên `Caddyfile` (không có đuôi `.txt`) tại thư mục gốc `Forge/Caddyfile`:

```caddyfile
:8088 {
    handle_path /api/* {
        reverse_proxy 127.0.0.1:8000
    }
    handle {
        root * ./frontend/dist
        try_files {path} /index.html
        file_server
    }
}
```

---

## Bước 6: Khởi chạy hệ thống (3 cửa sổ terminal)

### Terminal 1 — Chạy Backend + AI Pipeline (cổng 8000)
- Windows:
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
- Linux:
  ```bash
  cd backend
  .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
*(Chờ thấy `Application startup complete.`)*

### Terminal 2 — Chạy Caddy (cổng 8088)
Tại thư mục gốc `Forge`:
```powershell
caddy run --config Caddyfile
```

### Terminal 3 — Mở Cloudflare Tunnel ra Internet

Chọn **1 trong 2** cách dưới đây:

#### Cách 6A: Quick Tunnel (Nhanh nhất, không cần tài khoản/tên miền)
```powershell
cloudflared tunnel --url http://localhost:8088
```
1. Terminal sẽ in ra một link dạng:
   ```text
   https://random-words-here.trycloudflare.com
   ```
2. **Bắt buộc:** Copy đúng link đó dán vào `CORS_ORIGINS` trong file `.env`:
   ```env
   CORS_ORIGINS=https://random-words-here.trycloudflare.com
   ```
3. **Khởi động lại Terminal 1 (Backend)** (`Ctrl+C` rồi chạy lại lệnh `uvicorn`) để Backend nhận `CORS_ORIGINS` mới.
4. Gửi link `https://random-words-here.trycloudflare.com` cho nhóm / giảng viên.

*(Lưu ý: Mỗi lần tắt và mở lại Quick Tunnel, link sẽ đổi sang tên ngẫu nhiên mới → phải cập nhật lại `CORS_ORIGINS` và restart Backend).*

#### Cách 6B: Named Tunnel (Link cố định vĩnh viễn — Khuyên dùng khi nộp bài)
Nếu bạn có 1 tên miền quản lý trên Cloudflare (ví dụ `forge.tenmiencuaban.com`):
1. Vào [Cloudflare Zero Trust](https://one.dash.cloudflare.com) → **Networks** → **Tunnels** → **Create a tunnel** → chọn **Cloudflared**.
2. Đặt tên tunnel (ví dụ `forge-host`) → copy lệnh `cloudflared service install <TOKEN>` chạy trên máy Host (tự chạy nền luôn, bật máy là tự lên mạng).
3. Ở tab **Public Hostname**, thêm:
   - **Subdomain / Domain:** `forge.tenmiencuaban.com`
   - **Service:** `HTTP` → `localhost:8088`
4. Điền cố định `CORS_ORIGINS=https://forge.tenmiencuaban.com` trong `.env` 1 lần duy nhất.

---

## Bước 7: Checklist kiểm tra & Vận hành ổn định

### Kiểm tra sau khi mở link public
- [ ] Mở `https://<link-public>/api/health` → trả về `200 OK`, `"fake_pipeline": false`.
- [ ] Mở `https://<link-public>` → đăng ký / đăng nhập tài khoản → nhấn **F5** vẫn giữ trạng thái đã đăng nhập.
- [ ] F5 ở trang `/batches` hoặc `/compare` không bị lỗi `404`.
- [ ] Vào **Cài đặt** → nối thử CVAT (`https://app.cvat.ai` hoặc `https://cvat.edufun.ai`).
- [ ] Tạo 1 batch nhỏ (3–5 ảnh) → bấm **Chạy AI** → xác nhận pipeline chạy thật, hiện ảnh & mask dự đoán bình thường.

### Lưu ý giữ máy Host hoạt động mượt khi demo/chấm bài
- **Tắt chế độ ngủ (Sleep):** Trên Windows vào *Settings → System → Power & battery → Screen and sleep* đặt **When plugged in, put my device to sleep after: Never**.
- **Cắm sạc & mạng dây (LAN)** nếu có thể để tránh rớt Wi-Fi.

### Xử lý nhanh các lỗi thường gặp
| Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|
| Đăng nhập báo `403 Nguồn gửi không hợp lệ` | `CORS_ORIGINS` trong `.env` chưa khớp link Tunnel hoặc chưa restart Backend | Sửa `CORS_ORIGINS` đúng `https://...` (bỏ `/` cuối) rồi restart `uvicorn` |
| Đăng nhập xong F5 bị đá ra `/login` | Mở bằng `http://` thay vì `https://` khi `SESSION_COOKIE_SECURE=1` | Luôn truy cập qua link `https://` của Cloudflare Tunnel |
| Backend không khởi động, báo lỗi `CVAT_TOKEN_KEY` | Thiếu hoặc sai định dạng khóa Fernet trong `.env` | Copy đúng `CVAT_TOKEN_KEY` từ máy đã tạo DB |
| Bấm Chạy AI báo thiếu model / lỗi import `ultralytics` | Chưa cài `pipeline[ai]` hoặc thiếu file `.pt` trong `models/` | Kiểm tra lại Bước 1 và Bước 2 |
