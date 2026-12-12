# Nhật ký tuần 1 – 05/12 đến 11/12/2026

> Dựng từ lịch sử git (commit `e4735c8` → `62b4f9c`, PR #1 → #9) và nhật ký phiên [`../context/`](../noi-bo/nhat-ky-phien/).
> Phần `[…]` do nhóm điền.

## 1. Mục tiêu tuần
- Chốt quy trình gán nhãn có AI hỗ trợ (sơ đồ, SRS) và chia việc Pipeline / Backend / Frontend.
- Có Pipeline AI chạy thật trên BDD100K: Cổng A–C, đo mIoU, learned QC, ít nhất 1 vòng cải tiến v0 → v1.
- Backend đủ API theo SRS, có tài khoản người dùng và tự động hoá CVAT; Frontend có các trang chính.
- Ghép full-stack và chuẩn bị thí nghiệm Baseline vs Pilot.

## 2. Việc đã làm theo ngày

| Ngày | Phần | Việc chính | Bằng chứng |
|---|---|---|---|
| 05/12 | Cả nhóm | Phân tích đề M26, vẽ và chốt sơ đồ quy trình ban đầu, đặc tả Backend/Frontend bản đầu, kế hoạch Pipeline 5 phần × 5 ngày | `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-05.md` |
| 06/12 | Pipeline | Khởi tạo repo; chốt sơ đồ (bỏ Grounding DINO), SRS 2.0 → 3.2; **chạy thật Phần 1–5** trên BDD100K: v0 mIoU 0,522 (gold_report), oracle box 0,822, qc-1 AUC 0,79, kiểm chứng Đỏ < Vàng < Xanh | `e4735c8`, `7988a0e` |
| 06/12 | Backend | Schema PostgreSQL, 18 JSON mẫu hợp đồng H2, máy trạng thái batch, chạy AI nền, danh sách ảnh theo rủi ro; SRS 2.5: tài khoản web, phiên cookie, chống CSRF, mã hoá token CVAT, chống SSRF, phân quyền chống IDOR; đẩy/lấy kết quả CVAT; đo mIoU, clicks, giây/object, time saved; tải ảnh lên | 25 commit, `ffc083d` → `20acbcb` |
| 07/12 | Pipeline | Chốt sơ đồ mới **“fine-tune ở 3 điểm”** (SRS 4.0, hợp đồng H1 1.2.0); chạy vòng 1–7 trên Kaggle/Colab; **nhận v8**: mIoU test vàng 0,529 → 0,658 | `c313f98`, `experiments/results/rounds/` |
| 07/12 | Backend | Lưu đường dẫn tương đối cho DB cloud dùng chung (Neon), script dữ liệu mẫu, Postman 26 endpoint, bàn giao Frontend; test tự chặn khi trỏ nhầm DB thật | `ba98cae`, `d42c146`, `5ea3294`, PR #2 |
| 08/12 | Pipeline | `compare_ai_final`, ngưỡng Cổng C chốt từ seed, chuẩn bị thí nghiệm (chia nửa H1/H2), danh sách 7 việc Backend cần sửa | `155d090`, `2cfdd25`, PR #1, #3 |
| 08/12 | Backend | Sửa đủ 7 việc theo yêu cầu Pipeline (sam_version, model active theo `gold_v0_v1.json`, Cổng A chặn `gold_hard`, Cổng D duyệt hết Xanh khi báo động…), script chạy Pipeline thật, smoke test | `cf32a5a` → `713fed5`, PR #6 |
| 08/12 | Frontend | Giao diện frontend cho ứng dụng; hoàn thiện Cổng A–D, trang Hướng dẫn, skeleton và animation | `4443948`, `5b19eac`, PR #4, #7 |
| 08–09/12 | Pipeline | Vòng 8–10: thêm 5.000 ảnh IDD + 600 ảnh BDD khó (tổng 9.092 ảnh); sửa Cổng B (cặp rider + xe hai bánh); thêm tiling, script chấm ảnh Việt Nam; bắt đầu gán tay 200 ảnh đường phố VN | `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-09.md` |
| 10/12 | Pipeline | Vòng 11: đổi detector sang **YOLO26-L** (`v12`), IDD 0,604, gộp 500 ảnh 0,629 | `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-10.md` |
| 10/12 | Frontend | CVAT local (Docker) + nối CVAT bằng tài khoản/mật khẩu | `5de62da`, `71ac237`, PR #8 |
| 11/12 | Backend + Frontend | Mỗi batch một project CVAT; tự nhận diện server CVAT; giai đoạn cuối: lấy lại/đo lại, preflight, hai góc nhìn Pilot, số liệu từng ảnh, báo cáo gộp A+B; trang So sánh 2 tab; design system Mercury + motion + test UI | `a296227` → `435ad4f`, PR #9 |

## 3. Đóng góp theo thành viên (theo git)

| Thành viên | Commit (không tính merge) | Phần chính |
|---|---|---|
| Nguyễn Đức Thắng (`nqthang02`) | 6 | Pipeline, thí nghiệm trên Kaggle/Colab, SRS, admin CVAT |
| Nguyễn Hoài Nam (`NamhocFPT`) | 53 | Backend, tích hợp Frontend |
| Đinh Đức Hiếu (`hieudd04268`) | 4 | Frontend, CVAT local |
| Doãn Thị Phương Thảo | – | Gán nhãn tay bộ ảnh Việt Nam |
| Nguyễn Quang Thức | – | Chuẩn bị dữ liệu cho demo |

> Số commit không phản ánh khối lượng: phần lớn việc train model chạy trên Kaggle/Colab và được gộp vào ít commit lớn.

## 4. Kết quả đo được

| Chỉ số (test vàng BDD 200 ảnh) | Đầu tuần (v0) | Cuối tuần |
|---|---|---|
| mIoU tổng | 0,529 | 0,667 (`v12`) |
| mIoU lớp khó | 0,125 | 0,273 |
| SAM2 oracle | 0,822 | 0,879 |
| Test tự động | 0 | `[…]` |

## 5. Khó khăn và cách xử lý

| Vấn đề | Cách xử lý |
|---|---|
| Máy cá nhân không có GPU NVIDIA | Chạy suy luận 50–100 ảnh trên CPU; mọi việc train chuyển sang Kaggle/Colab GPU miễn phí |
| Grounding DINO và repo SAM2 gốc khó cài trên Windows | Dùng `ultralytics` cho cả detector và SAM2 |
| YOLO-World chạm trần trên lớp khó và đường phố đông xe máy | Thêm dữ liệu IDD; đổi detector sang YOLO26 (`v12`) |
| v10, v11 tốt hơn trên tập lớn nhưng bị chặn vì 5 ảnh `rider` trên test vàng | Giữ đúng luật nhận model (không nới luật), thêm tập `gold_hard` 160 ảnh để đo lớp khó ổn định hơn |
| Cổng B xoá nhầm một trong hai vật khi `rider` chồng lên xe máy | Miễn trừ cặp (rider, motorcycle/bicycle) khỏi luật chồng box khác lớp |
| Nhiều người dùng chung một DB cloud | Lưu đường dẫn tương đối; test tự chặn khi `TEST_DATABASE_URL` trỏ DB thật |
| `[…]` | `[…]` |

## 6. Kế hoạch tuần 2
- Huấn luyện vòng tiếp (`v13`) và kiểm chứng trên ảnh đường phố Việt Nam.
- Chạy thí nghiệm người thật Baseline vs Pilot trên CVAT.
- Deploy web công khai cho demo; lưu ảnh trên cloud.
- Hoàn thiện giao diện và tài liệu nộp bài.
