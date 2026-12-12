# Nhật ký tuần 2 – 12/12/2026 đến ngày nộp

> Dựng từ lịch sử git (commit `4db9970` → `8fe2a59`, PR #11 → #19) và nhật ký phiên
> [`../context/nhat-ky-phien-2026-12-12.md`](../noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-12.md). Phần `[…]` do nhóm điền.

## 1. Mục tiêu tuần
- Nâng model lên vòng mới, kiểm chứng ngoài miền (ảnh đường phố Việt Nam).
- Đưa sản phẩm lên mạng (MVP live) và lưu ảnh trên cloud.
- Hoàn thiện giao diện LabelForge.
- Chạy thí nghiệm người thật Baseline vs Pilot.
- Chuẩn bị bài nộp: README, kiến trúc, đặc tả, kiểm thử, nhật ký tuần, video, slide.

## 2. Việc đã làm theo ngày

| Ngày | Phần | Việc chính | Bằng chứng |
|---|---|---|---|
| 12/12 | Backend | API lịch sử chỉ số (`/metrics/history`), tăng tốc lấy job CVAT, giữ pool DB ấm | `4db9970`, `9ea91fc` |
| 12/12 | Pipeline | Vòng 12 – Gói A: **`v13`** = YOLO26-X + SAM2.1-S + 8 ngưỡng conf + `qc-13`; sửa lỗi CVAT RLE `iscrowd`; gộp và kiểm chứng 150 ảnh test vàng Việt Nam; đặt `v13` làm mặc định toàn hệ thống | `5a70ea0`, `de2b97a`, PR #12 |
| 12/12 | Backend + Frontend | Lưu ảnh cloud chuẩn S3 (Backblaze B2), trang **Ảnh của tôi**, script chuyển ảnh lên cloud, hướng dẫn cập nhật server | `826a058`, PR #13 |
| 12/12 | Deploy | Hướng dẫn deploy host + Caddyfile + Cloudflare Tunnel; tự cập nhật máy host Windows khi `main` có code mới; sửa lỗi đệ quy PowerShell và PID cũ khi khởi động lại | `0d25881`, `292809f`, `38519f6`, `5f22372`, PR #11, #16, #18, #19 |
| 12/12 | Frontend | Đổi tên hiển thị thành **LabelForge**, logo/favicon mới, thanh tiến độ tải ảnh (huỷ được), phân trang, trang Hướng dẫn tương tác, chỉnh giao diện các trang | `77069be`, `ece2698`, `b8b3c52`, `8fe2a59`, PR #14, #15, #17 |
| 12/12 | Tài liệu | Sổ tay tiến hóa dự án `anti.md`, khung báo cáo và slide, tài liệu nộp bài (README, kiến trúc, đặc tả & thiết kế, kiểm thử, nhật ký tuần) | `fdc5b9c`, `docs/` |
| `[dd/12]` | `[…]` | Thí nghiệm người thật Baseline vs Pilot | `[…]` |
| `[dd/12]` | `[…]` | Quay video demo, làm slide, thumbnail | `[…]` |

## 3. Đóng góp theo thành viên (theo git, tính đến 12/12)

| Thành viên | Commit (không tính merge) | Phần chính |
|---|---|---|
| Nguyễn Đức Thắng (`nqthang02`) | 5 | Model `v13`, kiểm chứng ảnh Việt Nam, sửa script tự cập nhật host |
| Nguyễn Hoài Nam (`NamhocFPT`) | 9 | Lưu trữ cloud, giao diện LabelForge, deploy host |
| Đinh Đức Hiếu (`hieudd04268`) | – | `[…]` |
| Doãn Thị Phương Thảo | – | `[…]` |
| Nguyễn Quang Thức | – | Chuẩn bị dữ liệu cho demo |

## 4. Kết quả đo được

| Chỉ số | Đầu tuần (`v12`) | Hiện tại (`v13`) |
|---|---|---|
| Test vàng BDD – mIoU | 0,667 | **0,688** |
| Test vàng BDD – lớp khó | 0,273 | **0,293** |
| IDD 300 ảnh – mIoU | 0,604 | **0,618** |
| Đường phố Việt Nam 150 ảnh – mIoU | 0,505 (`v12 @ 640`) | **0,562** |
| Ảnh cần người xem (Đỏ + Vàng) | 32,0 % | **30,5 %** |
| Test tự động (qua / tổng) | – | **371 / 374** (2 lỗi Backend, 1 bỏ qua) – xem [`../KIEM_THU.md`](../03-kiem-thu/KIEM_THU.md) |
| Baseline vs Pilot: clicks/object, time saved | – | `[…]` |

## 5. Khó khăn và cách xử lý

| Vấn đề | Cách xử lý |
|---|---|
| Nhãn crowd từ CVAT (`iscrowd: 1`, RLE chưa nén) bị đọc sai khi chấm ảnh Việt Nam | Thêm `is_crowd()` đọc `attributes.crowd`, hỗ trợ RLE chưa nén trên toàn pipeline, kiểm chứng 150/150 ảnh khớp |
| Máy host không có IP tĩnh, cookie phiên lỗi khi web và API khác cổng | Gom web + `/api` về một cổng Caddy, public qua Cloudflare Tunnel |
| Ảnh nằm trên một máy, các máy khác không xem được | Lưu ảnh/overlay lên Backblaze B2 (chuẩn S3) |
| Cập nhật host phải làm tay mỗi lần merge | Script `auto-update.ps1` chạy qua Task Scheduler mỗi 2 phút |
| Script tự cập nhật bị đệ quy vô hạn (PowerShell không phân biệt hoa/thường giữa hàm `Git` và lệnh `git`) | Gọi thẳng `git.exe` |
| `[…]` | `[…]` |

## 6. Việc còn lại trước khi nộp
- [ ] Sửa 2 test Backend đang lỗi ([`../KIEM_THU.md`](../03-kiem-thu/KIEM_THU.md) mục 3) và merge nhánh giao diện vào `main`.
- [ ] Chạy thí nghiệm Baseline vs Pilot, điền số vào README và báo cáo.
- [ ] Điền link MVP, video, slide, thumbnail vào [`README.md`](../../README.md).
- [ ] `[…]`
