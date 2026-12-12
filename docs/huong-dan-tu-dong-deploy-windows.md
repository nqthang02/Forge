# Tự động cập nhật máy Host (Windows) khi `main` có code mới

Sau khi cài một lần, máy host sẽ **tự kiểm tra GitHub mỗi 2 phút**. Khi leader merge PR vào `main`, trong vòng ~2 phút máy host tự:

1. `git pull` (chỉ fast-forward, không đè thay đổi tay).
2. Cài thêm thư viện nếu `backend/requirements.txt` hoặc `pipeline/pyproject.toml` đổi.
3. Build lại frontend nếu `frontend/` đổi. Build ra `frontend/dist-new` rồi mới đổi chỗ với `dist`, nên web không bao giờ trắng trang giữa chừng.
4. Khởi động lại backend nếu `backend/` hoặc `pipeline/` đổi, rồi kiểm tra `http://127.0.0.1:8000/health`.
5. **Nếu bất kỳ bước nào lỗi**: quay về commit cũ và frontend cũ, chạy lại backend cũ, ghi lỗi vào log. Commit lỗi sẽ được bỏ qua cho tới khi `main` có commit mới.

**Không ngắt batch đang chạy AI:** nếu bản mới cần restart backend mà đang có batch chạy, script hoãn cập nhật tới khi batch chạy xong (backend đánh dấu bằng file `deploy\state\running\batch-<id>.running`). Chờ quá 60 phút (batch treo) thì vẫn cập nhật; đổi bằng `-MaxWaitMinutes`. Thay đổi chỉ ở frontend thì cập nhật ngay vì không cần restart backend.

**Caddy và cloudflared không bị đụng tới**, nên link Cloudflare Tunnel giữ nguyên.

Script nằm ở `deploy/windows/`. Không cần GitHub Actions, không cần mở cổng hay SSH vào máy host.

---

## Cài đặt (làm 1 lần trên máy host)

Yêu cầu: máy host đã chạy được theo [huong-dan-deploy-host-cloudflare.md](huong-dan-deploy-host-cloudflare.md) (có `backend\.venv`, `.env`, Caddy, cloudflared).

1. **Tắt uvicorn đang chạy tay** (Ctrl+C ở terminal Backend). Từ giờ script sẽ tự chạy backend ở chế độ ẩn. *Giữ nguyên* cửa sổ Caddy và cloudflared.
2. Đảm bảo repo trên host đang ở `main` và sạch:
   ```powershell
   cd <đường-dẫn>\Forge
   git checkout main
   git pull origin main
   git status      # không được có file "modified"
   ```
3. Cài tác vụ tự động:
   ```powershell
   powershell -ExecutionPolicy Bypass -File deploy\windows\install-auto-update.ps1
   ```
   Lệnh này đăng ký tác vụ `LabelForge-AutoUpdate` trong Task Scheduler và chạy thử một lần ngay. Thấy dòng `Backend đã lên lại.` hoặc không có dòng `LỖI` là xong.
4. Mở link tunnel kiểm tra `/api/health` như bình thường.

Đổi chu kỳ (ví dụ 5 phút): thêm `-IntervalMinutes 5` vào lệnh ở bước 3.

---

## Vận hành hằng ngày

| Việc | Cách làm |
|---|---|
| Xem đã cập nhật chưa / có lỗi không | Mở `deploy\state\auto-update.log` |
| Xem log backend | `deploy\state\backend.log` và `deploy\state\backend.err.log` |
| Cập nhật ngay, không chờ 2 phút | `powershell -ExecutionPolicy Bypass -File deploy\windows\auto-update.ps1` |
| Ép build lại + restart dù không có commit mới (hoặc thử lại commit từng lỗi) | thêm `-Force` vào lệnh trên |
| Restart máy | Không cần làm gì: đăng nhập Windows xong, tác vụ tự chạy và bật lại backend. (Caddy/cloudflared vẫn cần bật như trước, hoặc cài cloudflared dạng service theo Cách 6B.) |
| Tạm dừng tự cập nhật | Task Scheduler → `LabelForge-AutoUpdate` → Disable |
| Gỡ hẳn | `powershell -ExecutionPolicy Bypass -File deploy\windows\install-auto-update.ps1 -Uninstall` |

## Lưu ý

- **Không sửa code trực tiếp trên máy host.** Nếu có file tracked bị sửa, script sẽ dừng tự cập nhật (và ghi lý do vào log) để khỏi đè mất.
- **Không chạy uvicorn tay song song** với script: trùng cổng 8000. Nếu cần chạy tay để debug, Disable tác vụ trước.
- Máy host phải **đăng nhập Windows** (tác vụ chạy dưới tài khoản đang đăng nhập để dùng được git credential đã lưu). Nhớ tắt Sleep như hướng dẫn deploy.
- Thay đổi `.env` không đi qua git: sửa `.env` xong thì chạy `auto-update.ps1 -Force` để restart backend.
- Khi PR thêm migration DB: backend tự chạy `init_schema` lúc khởi động như hiện tại; quay lui code **không** quay lui schema DB.
