# Postman – kiểm tra thủ công API Backend M26

Collection `M26-Backend.postman_collection.json`: 123 request / ~540 kiểm tra, phủ đủ 26 endpoint theo đúng luồng
đăng ký → nối CVAT → tạo batch → Chạy AI → Phân loại → CVAT → Đo → So sánh, kèm các ca lỗi
(401, 403 CSRF, 404 IDOR, 409 sai trạng thái, 422 dữ liệu sai, 429 dò mật khẩu, 502 CVAT redirect).

| File | Dùng để |
|---|---|
| `M26-Backend.postman_collection.json` | Import vào Postman |
| `M26-local-cvat-gia.postman_environment.json` | Chạy với CVAT giả (`run_api_mockcvat.py`) – chạy được trọn luồng không cần mạng |
| `M26-local-cvat-that.postman_environment.json` | Chạy với `cvat.edufun.ai` – **tự điền `cvatToken` trong Postman**, không commit token |
| `run_api_mockcvat.py` | API thật + PostgreSQL thật, chỉ CVAT là giả (chỉ dùng khi dev) |
| `make_import_images.py` | Tạo `data/import/manual5` (6 ảnh hợp lệ + 3 ảnh Cổng A loại) |
| `fixtures/` | File COCO/log sự kiện mẫu cho upload tay (endpoint 14), ảnh cho endpoint 26 |
| `build_collection.py` | Sinh lại collection sau khi sửa (`python build_collection.py`) |

## Chạy (Windows, Git Bash, thư mục `backend`)

```bash
.venv/Scripts/python postman/make_import_images.py     # 1 lần
.venv/Scripts/python postman/run_api_mockcvat.py       # thay cho uvicorn khi test với CVAT giả
```

Trong Postman:
1. **Import** collection + environment `M26-local (CVAT giả)`.
2. **Settings → General → Working directory** = thư mục `backend/postman` (để các request upload tìm thấy `fixtures/`).
3. Chọn environment → chuột phải collection → **Run collection** (chạy đúng thứ tự, không xáo).

Hoặc dòng lệnh (cần Node): `npx newman run M26-Backend.postman_collection.json -e M26-local-cvat-gia.postman_environment.json`
(chạy trong `backend/postman`).

Ghi chú:
- Mỗi lần chạy tạo email mới (`nam.a.<timestamp>@m26.vn`), không cần xóa DB. Batch tạo ra nằm lại trong DB → dùng DB dev, không dùng DB demo.
- Request ghi tự gắn `X-Requested-With: m26-web` (script cấp collection); request tên `[CSRF]` cố ý bỏ header để thử 403.
- Thư mục 09 cố ý đăng nhập sai 6 lần với một email riêng → email đó bị khóa 15 phút (đúng SEC-04).
- Với CVAT thật: thư mục 04/05 sẽ **tạo task thật** trong tài khoản CVAT của bạn; endpoint 13 (pull) cần CVAT trả được log.
