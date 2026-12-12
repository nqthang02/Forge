# CVAT local (Docker) – thay cho CVAT online

CVAT là mã nguồn mở, tự cài bằng Docker thì miễn phí và có đủ thứ M26 cần (task, import COCO mask, log sự kiện để đo clicks/thời gian).
Mỗi máy là **một CVAT riêng**: tài khoản, task và log nằm trên máy đó.

## Yêu cầu
- Docker Desktop (Windows: bật WSL2), **RAM ≥ 8 GB**, trống ~10 GB đĩa.
- Cổng 8080 và 8090 còn trống.

## Cài lần đầu / bật lại
```powershell
powershell -ExecutionPolicy Bypass -File cvat/local/setup-cvat-local.ps1
```
Script: kiểm tra Docker → nếu CVAT đã chạy thì dùng luôn → nếu có bản cài cũ thì bật lại → nếu chưa có thì clone
CVAT `v2.82.0` vào `../cvat-local` (ngoài repo) và `docker compose up -d` → chờ server → lần đầu hỏi tạo tài khoản admin.

Mở http://localhost:8080 để đăng nhập thử.

## Nối M26 với CVAT local
1. `.env` ở gốc repo:
   ```
   ALLOW_INSECURE_CVAT=1
   CVAT_LOCAL_URL=http://localhost:8080
   CVAT_URL=http://localhost:8080        # cho script pipeline/backend/scripts
   ```
2. Khởi động lại backend. Web → **Cài đặt → Kết nối CVAT** → chọn `http://localhost:8080 (CVAT local)`.
3. Chọn một trong hai:
   - **Đăng nhập** (mặc định): gõ tài khoản + mật khẩu CVAT. Backend dùng một lần để tạo access token tên `M26 web`
     (hạn 90 ngày), lưu token đã mã hóa và **không lưu mật khẩu**.
   - **Access token**: tự tạo trong CVAT → Profile → Access tokens → Create, rồi dán vào.

## Script dòng lệnh (pipeline/scripts/p3_cvat_push.py)
- Có `CVAT_TOKEN` trong `.env` → dùng token.
- Không có → dùng `CVAT_USERNAME` / `CVAT_PASSWORD` trong `.env`, hoặc script hỏi tài khoản + mật khẩu khi chạy.

## Lưu ý
- Tắt máy không mất dữ liệu (nằm trong Docker volume). **Đổi máy thì mất** → sau mỗi thí nghiệm xuất nhãn + log về `data/cvat_exports/`
  (`p3_cvat_push.py archive ...` hoặc nút tải trên web).
- SAM2 tương tác trong CVAT (Nuclio) **không bắt buộc**: Pilot dùng mask v8 do pipeline import sẵn.
- Backend chỉ chấp nhận `http://` với `localhost`/`127.0.0.1`. Dùng chung một CVAT qua LAN cần sửa `check_cvat_url` (backend).
