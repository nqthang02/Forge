# TÀI LIỆU ĐẶC TẢ YÊU CẦU PHẦN MỀM
## (Software Requirement Specification – SRS)

### Hệ thống LabelForge – Gán nhãn segmentation có AI hỗ trợ (Đề M26 · SAM2 Assisted Segmentation)

| | |
|---|---|
| Phiên bản | 1.0 · 12/12/2026 |
| Soạn bởi | **Nhóm Chill Cùng AI**: Nguyễn Hoài Nam (2A202603186), Nguyễn Đức Thắng (2A202603158), Đinh Đức Hiếu (2A202603327), Nguyễn Quang Thức (2A202603116), Doãn Thị Phương Thảo (2A202603255) |
| Căn cứ | Đặc tả kỹ thuật nội bộ [`DAC_TA_KY_THUAT.md`](DAC_TA_KY_THUAT.md) v4.4, mã nguồn nhánh `main` |

---

## Mục lục

1. [Giới thiệu](#1-giới-thiệu)
   1.1 Mục đích · 1.2 Phạm vi · 1.3 Từ điển thuật ngữ · 1.4 Tài liệu tham khảo · 1.5 Tổng quát
2. [Các yêu cầu chức năng](#2-các-yêu-cầu-chức-năng)
   2.1 Các tác nhân · 2.2 Các chức năng của hệ thống · 2.3 Biểu đồ use case tổng quan · 2.4 Biểu đồ use case phân rã ·
   2.5 Quy trình nghiệp vụ · 2.6 Đặc tả các use case
3. [Các yêu cầu phi chức năng](#3-các-yêu-cầu-phi-chức-năng)
   3.1 Giao diện người dùng · 3.2 Tính bảo mật · 3.3 Hiệu năng và độ tin cậy · 3.4 Chất lượng AI · 3.5 Ràng buộc
4. [Phụ lục: tài liệu thiết kế liên quan](#4-phụ-lục-tài-liệu-thiết-kế-liên-quan)

## Danh mục hình ảnh, bảng biểu

| Hình | Tên |
|---|---|
| Hình 2-1 | Biểu đồ use case tổng quan |
| Hình 2-2 | Biểu đồ use case phân rã “Tài khoản và kết nối CVAT” |
| Hình 2-3 | Biểu đồ use case phân rã “Xử lý batch” |
| Hình 2-4 | Quy trình sử dụng phần mềm |
| Hình 2-5 | Quy trình tạo batch và chạy AI |
| Hình 2-6 | Quy trình gán nhãn trên CVAT và đo chỉ số |
| Hình 2-7 | Quy trình học lại và nhận model mới |

| Bảng | Tên |
|---|---|
| Bảng 1-1 | Từ điển thuật ngữ |
| Bảng 2-1 → 2-15 | Đặc tả use case UC001 → UC015 |
| Bảng 2-16 → 2-19 | Dữ liệu đầu vào của Đăng ký, Đăng nhập, Kết nối CVAT, Tạo batch |
| Bảng 3-1 | Các yêu cầu bảo mật |

---

## 1. Giới thiệu

### 1.1 Mục đích
Tài liệu này mô tả đầy đủ và dễ hiểu các yêu cầu của hệ thống **LabelForge**: ai dùng hệ thống, hệ thống làm được gì,
từng chức năng chạy theo luồng nào, và các ràng buộc về giao diện, bảo mật, hiệu năng, chất lượng AI.
Tài liệu dành cho thành viên phát triển (Pipeline, Backend, Frontend), người kiểm thử, giảng viên chấm và các bên liên quan.

### 1.2 Phạm vi
LabelForge là ứng dụng web hỗ trợ **gán nhãn segmentation** (vẽ mask từng vật thể) cho ảnh giao thông đô thị với 8 lớp:
`pedestrian, rider, car, truck, bus, train, motorcycle, bicycle`. AI (YOLO26-X + SAM2.1-S) tạo mask gợi ý và tự chấm
rủi ro từng ảnh **Đỏ / Vàng / Xanh**; người gán nhãn chỉ dồn công vào ảnh khó trên **CVAT**. Hệ thống đo bằng số
mức tiết kiệm so với gán tay (**Baseline vs Pilot**: mIoU, clicks/object, giây/object, time saved) và cải tiến model qua
các vòng học lại có kiểm chứng.

**Trong phạm vi:** tài khoản cá nhân, kết nối CVAT riêng của từng người, tạo batch, chạy AI, phân loại rủi ro, đẩy/lấy dữ liệu
CVAT, đo chỉ số, báo cáo, lưu ảnh trên cloud, xem version model.
**Ngoài phạm vi:** công cụ vẽ/sửa mask trên web (làm trên CVAT), vai trò quản trị trên web, giao job/mời thành viên,
đăng nhập Google/GitHub, quên mật khẩu, tự chỉnh ngưỡng QC, xuất YOLO-Seg.

### 1.3 Từ điển thuật ngữ

| Thuật ngữ | Giải thích |
|---|---|
| SRS | Software Requirements Specification – đặc tả yêu cầu phần mềm |
| Use case (UC) | Một chức năng mà tác nhân thực hiện với hệ thống |
| Segmentation / mask | Vùng điểm ảnh đánh dấu chính xác hình dạng một vật thể |
| CVAT | Computer Vision Annotation Tool – công cụ gán nhãn bên ngoài, nơi người dùng sửa mask |
| Batch | Một lô ảnh đi qua toàn bộ quy trình, thuộc về đúng một người dùng |
| Batch thí nghiệm | Batch có nhánh Baseline: một nửa ảnh gán tay để so sánh với nửa có AI |
| Pilot / Baseline | Nhánh có AI gợi ý / nhánh vẽ tay không dùng AI |
| Cổng A, B, C, D | 4 bước kiểm soát chất lượng: kiểm tra ảnh, kiểm tra box, chấm rủi ro (learned QC), người tự duyệt |
| Đỏ / Vàng / Xanh | Mức rủi ro của ảnh: sửa kỹ, duyệt 100% / xem nhanh, duyệt mẫu 20% / tự nhận, duyệt mẫu 5% |
| Test vàng | 200 ảnh có nhãn chuẩn, chỉ dùng để chấm model, không dùng để train hay chỉnh ngưỡng |
| mIoU | Độ trùng khớp trung bình giữa mask và nhãn chuẩn (0–1) |
| Time saved | Phần trăm thời gian tiết kiệm của Pilot so với Baseline |
| Split | Tập ảnh cố định có sẵn (`experiment`, `gold_calib`, `gold_report`, …) |
| Preflight | Bước kiểm tra dữ liệu trước khi đo |

<p align="center"><i>Bảng 1-1: Từ điển thuật ngữ</i></p>

### 1.4 Tài liệu tham khảo
- IEEE Recommended Practice for Software Requirements Specifications, IEEE Std 830-1998.
- IEEE Guide for Developing System Requirements Specifications, IEEE Std 1233-1996.
- Mẫu SRS tham khảo: Nguyễn Đình Quang, “Tài liệu đặc tả yêu cầu phần mềm – Hệ thống E-learning”, 2020.
- Đề bài M26 – AI-assisted Annotation: [`de-bai-M26.md`](de-bai-M26.md).
- Đặc tả kỹ thuật nội bộ của nhóm (API, bảng dữ liệu, hợp đồng giữa các phần): [`DAC_TA_KY_THUAT.md`](DAC_TA_KY_THUAT.md).
- Sơ đồ quy trình đã chốt: [`diagrams/M26_quy_trinh_chot.pdf`](hinh/M26_quy_trinh_chot.pdf).

### 1.5 Tổng quát
Tài liệu viết theo chuẩn IEEE 830, gồm ba phần chính:
1. **Phần 1** – Giới thiệu: mục đích, phạm vi, thuật ngữ, tài liệu tham khảo.
2. **Phần 2** – Yêu cầu chức năng: tác nhân, danh sách chức năng, biểu đồ use case, quy trình nghiệp vụ và đặc tả chi tiết từng use case.
3. **Phần 3** – Yêu cầu phi chức năng: giao diện, bảo mật, hiệu năng, chất lượng AI và ràng buộc.

Chi tiết ở mức lập trình (hơn 30 API REST, lược đồ CSDL, quy ước CVAT, định nghĩa chỉ số) nằm trong [`DAC_TA_KY_THUAT.md`](DAC_TA_KY_THUAT.md).

---

## 2. Các yêu cầu chức năng

### 2.1 Các tác nhân

| Tác nhân | Mô tả |
|---|---|
| **Khách** | Người chưa đăng nhập; chỉ đăng ký hoặc đăng nhập được |
| **Người dùng** | Người đã đăng nhập: vừa là chủ batch vừa là người gán nhãn. Chỉ thấy và thao tác trên batch của mình |
| **CVAT** | Hệ thống bên ngoài, nơi tạo task, sửa mask, duyệt job, xuất nhãn và log sự kiện |
| **Kỹ sư AI** | Thành viên vận hành model ngoài giao diện web: học lại model trên GPU, chấm test vàng, đặt model mặc định |

### 2.2 Các chức năng của hệ thống
1. **Đăng ký, đăng nhập, đăng xuất**: xác thực người dùng bằng email + mật khẩu, phiên cookie.
2. **Kết nối CVAT**: mỗi người nối tài khoản CVAT của mình (access token hoặc tài khoản/mật khẩu); token được mã hoá.
3. **Tạo batch**: tải ảnh lên hoặc chọn tập ảnh có sẵn; Cổng A loại ảnh lỗi.
4. **Chạy AI gán nhãn**: phát hiện vật thể, tạo mask, Cổng B kiểm tra box, Cổng C chấm rủi ro Đỏ/Vàng/Xanh.
5. **Xem phân loại**: duyệt ảnh theo mức rủi ro, xem overlay và lý do rủi ro từng ảnh.
6. **Đẩy lên CVAT / lấy kết quả**: tạo project và task theo màu, import mask gợi ý; lấy nhãn cuối và log về; có đường làm tay dự phòng.
7. **Đo chỉ số và báo cáo**: kiểm tra trước khi đo, tính mIoU, clicks/object, giây/object, time saved, so sánh AI với nhãn cuối, báo cáo gộp 2 người.
8. **Tổng quan, Ảnh của tôi, Version model, Hướng dẫn**: theo dõi lịch sử chỉ số, dung lượng lưu trữ, model đang dùng.
9. **Học lại model** (ngoài web): dùng nhãn người đã xác nhận để cải tiến model, chỉ nhận khi tốt hơn trên test vàng.

### 2.3 Biểu đồ use case tổng quan

![Hình 2-1](hinh/H2-1-usecase-tong-quan.png)
<p align="center"><i>Hình 2-1: Biểu đồ use case tổng quan</i></p>

### 2.4 Biểu đồ use case phân rã

#### 2.4.1 Phân rã use case “Tài khoản và kết nối CVAT”
![Hình 2-2](hinh/H2-2-usecase-tai-khoan.png)
<p align="center"><i>Hình 2-2: Biểu đồ use case phân rã “Tài khoản và kết nối CVAT”</i></p>

#### 2.4.2 Phân rã use case “Xử lý batch”
![Hình 2-3](hinh/H2-3-usecase-batch.png)
<p align="center"><i>Hình 2-3: Biểu đồ use case phân rã “Xử lý batch”</i></p>

### 2.5 Quy trình nghiệp vụ

#### 2.5.1 Quy trình sử dụng phần mềm
![Hình 2-4](hinh/H2-4-quy-trinh-tong-the.png)
<p align="center"><i>Hình 2-4: Quy trình sử dụng phần mềm</i></p>

#### 2.5.2 Quy trình tạo batch và chạy AI
![Hình 2-5](hinh/H2-5-quy-trinh-batch-ai.png)
<p align="center"><i>Hình 2-5: Quy trình tạo batch và chạy AI</i></p>

#### 2.5.3 Quy trình gán nhãn trên CVAT và đo chỉ số
![Hình 2-6](hinh/H2-6-quy-trinh-cvat-do.png)
<p align="center"><i>Hình 2-6: Quy trình gán nhãn trên CVAT và đo chỉ số</i></p>

#### 2.5.4 Quy trình học lại và nhận model mới
![Hình 2-7](hinh/H2-7-quy-trinh-hoc-lai.png)
<p align="center"><i>Hình 2-7: Quy trình học lại và nhận model mới</i></p>

Trạng thái batch: `validated → ai_running → ai_done → in_cvat → results_pulled → measured` (lỗi: `failed`, chạy lại được).
Gọi một chức năng khi batch không ở đúng trạng thái thì hệ thống từ chối (HTTP 409). Sơ đồ trạng thái: [`ARCHITECTURE.md`](../01-kien-truc/ARCHITECTURE.md#4-trạng-thái-batch).

### 2.6 Đặc tả các use case

#### 2.6.1 Đăng ký (UC001)

| Mã Use case | UC001 | **Tên Use case** | Đăng ký |
|---|---|---|---|
| Tác nhân | Khách | | |
| Mô tả | Khách tạo tài khoản để dùng hệ thống | | |
| Sự kiện kích hoạt | Bấm “Đăng ký” trên màn hình đăng nhập | | |
| Tiền điều kiện | Hệ thống đang cho phép đăng ký (`ALLOW_SIGNUP=1`) | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Khách | Chọn chức năng Đăng ký |
| 2 | Hệ thống | Hiển thị form đăng ký |
| 3 | Khách | Nhập email, mật khẩu, tên hiển thị (Bảng 2-16) và gửi |
| 4 | Hệ thống | Kiểm tra định dạng email và độ dài mật khẩu |
| 5 | Hệ thống | Chuẩn hoá email (chữ thường), băm mật khẩu argon2id, lưu tài khoản |
| 6 | Hệ thống | Tạo phiên đăng nhập, chuyển tới trang Tổng quan |
| **Luồng thay thế** | | |
| 1a | Hệ thống | Hệ thống tắt đăng ký → ẩn nút Đăng ký, từ chối yêu cầu (403) |
| 4a | Hệ thống | Email sai định dạng hoặc mật khẩu ngoài 8–128 ký tự → báo lỗi (422) |
| 5a | Hệ thống | Email đã được dùng → báo lỗi |

**Hậu điều kiện:** tài khoản được tạo, người dùng ở trạng thái đã đăng nhập.
<p align="center"><i>Bảng 2-1: Đặc tả use case “Đăng ký”</i></p>

#### 2.6.2 Đăng nhập / Đăng xuất (UC002)

| Mã Use case | UC002 | **Tên Use case** | Đăng nhập / Đăng xuất |
|---|---|---|---|
| Tác nhân | Khách (đăng nhập), Người dùng (đăng xuất) | | |
| Mô tả | Xác thực để vào hệ thống; kết thúc phiên khi xong việc | | |
| Sự kiện kích hoạt | Mở web khi chưa đăng nhập, hoặc bấm “Đăng xuất” | | |
| Tiền điều kiện | Đã có tài khoản | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Khách | Nhập email và mật khẩu (Bảng 2-17), bấm Đăng nhập |
| 2 | Hệ thống | Kiểm tra số lần đăng nhập sai gần đây của email/IP |
| 3 | Hệ thống | So khớp mật khẩu, tạo phiên mới (cookie HttpOnly, hạn 7 ngày) |
| 4 | Hệ thống | Chuyển tới trang Tổng quan |
| 5 | Người dùng | Bấm Đăng xuất → hệ thống xoá phiên, quay về màn hình đăng nhập |
| **Luồng thay thế** | | |
| 2a | Hệ thống | Sai quá 5 lần trong 15 phút → tạm khoá đăng nhập (429) |
| 3a | Hệ thống | Sai email hoặc mật khẩu → một thông báo chung “Email hoặc mật khẩu không đúng” (401) |

**Hậu điều kiện:** người dùng đăng nhập được và chỉ thấy dữ liệu của mình; khi đăng xuất, phiên bị huỷ.
<p align="center"><i>Bảng 2-2: Đặc tả use case “Đăng nhập / Đăng xuất”</i></p>

#### 2.6.3 Kết nối CVAT (UC003)

| Mã Use case | UC003 | **Tên Use case** | Kết nối CVAT |
|---|---|---|---|
| Tác nhân | Người dùng, CVAT | | |
| Mô tả | Người dùng nối tài khoản CVAT của mình để hệ thống tạo task và lấy kết quả thay họ | | |
| Sự kiện kích hoạt | Vào Cài đặt → Kết nối CVAT, hoặc bấm link khi nút “Đẩy lên CVAT” bị khoá | | |
| Tiền điều kiện | Đã đăng nhập | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Người dùng | Chọn máy chủ CVAT trong danh sách cho phép, nhập access token **hoặc** tài khoản/mật khẩu CVAT (Bảng 2-18) |
| 2 | Hệ thống | Kiểm tra URL: chỉ `https`, host trong danh sách cho phép, không theo redirect |
| 3 | Hệ thống | Gọi CVAT kiểm tra; với tài khoản/mật khẩu thì tự xin token, không lưu mật khẩu |
| 4 | Hệ thống | Mã hoá token (Fernet), lưu kèm 4 ký tự cuối và tên tài khoản CVAT |
| 5 | Hệ thống | Hiển thị “Đã kết nối”, tên tài khoản CVAT, `••••` + 4 ký tự cuối |
| 6 | Người dùng | (Tuỳ chọn) bấm “Kiểm tra lại” để xác minh lại hoặc “Xoá kết nối” để huỷ |
| **Luồng thay thế** | | |
| 2a | Hệ thống | URL không được phép hoặc trỏ tới IP nội bộ → báo lỗi |
| 3a | Hệ thống | CVAT từ chối hoặc không phản hồi → báo lỗi, không lưu (502) |

**Hậu điều kiện:** kết nối được lưu an toàn; token không bao giờ hiển thị lại hay ghi vào log.
<p align="center"><i>Bảng 2-3: Đặc tả use case “Kết nối CVAT”</i></p>

#### 2.6.4 Tạo batch (UC004)

| Mã Use case | UC004 | **Tên Use case** | Tạo batch |
|---|---|---|---|
| Tác nhân | Người dùng | | |
| Mô tả | Tạo một lô ảnh mới để gán nhãn | | |
| Sự kiện kích hoạt | Bấm “Tạo batch” ở trang Batch | | |
| Tiền điều kiện | Đã đăng nhập | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Người dùng | Nhập tên batch, chọn **tải ảnh lên** hoặc **chọn split có sẵn** (Bảng 2-19) |
| 2 | Người dùng | (Tuỳ chọn) bật “Batch thí nghiệm” và chọn nửa Baseline H1/H2 |
| 3 | Hệ thống | Kiểm tra dữ liệu, lưu ảnh (máy chủ hoặc Backblaze B2), hiện thanh tiến độ tải lên |
| 4 | Hệ thống | Chạy **Cổng A** trên từng ảnh: loại ảnh hỏng, mờ, sai định dạng/kích thước, ảnh thuộc tập test |
| 5 | Hệ thống | Hiện số ảnh hợp lệ, số ảnh bị loại và lý do; batch chuyển `validated` |
| **Luồng thay thế** | | |
| 3a | Hệ thống | File không phải `.jpg/.png`, quá 15 MB hoặc quá 200 ảnh → báo lỗi (413/422) |
| 3b | Người dùng | Huỷ tải lên giữa chừng → không tạo batch |

**Hậu điều kiện:** batch thuộc về người tạo, sẵn sàng chạy AI.
<p align="center"><i>Bảng 2-4: Đặc tả use case “Tạo batch”</i></p>

#### 2.6.5 Chạy AI gán nhãn (UC005)

| Mã Use case | UC005 | **Tên Use case** | Chạy AI gán nhãn |
|---|---|---|---|
| Tác nhân | Người dùng | | |
| Mô tả | AI tạo mask gợi ý và chấm rủi ro từng ảnh | | |
| Sự kiện kích hoạt | Bấm “Chạy AI” ở chi tiết batch | | |
| Tiền điều kiện | Batch ở trạng thái `validated` hoặc `failed` | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Người dùng | Bấm Chạy AI |
| 2 | Hệ thống | Nhận yêu cầu (202), chạy nền, batch chuyển `ai_running` |
| 3 | Hệ thống | YOLO26-X phát hiện vật thể với ngưỡng riêng từng lớp |
| 4 | Hệ thống | **Cổng B**: NMS, bỏ box quá nhỏ, luật rider + xe hai bánh, gắn cờ nghi vấn |
| 5 | Hệ thống | SAM2.1-S tạo mask cho từng box |
| 6 | Hệ thống | **Cổng C**: model `qc-13` dự đoán xác suất mask sai → ảnh Đỏ / Vàng / Xanh, chọn ảnh mẫu duyệt, vẽ overlay |
| 7 | Hệ thống | Cập nhật tiến độ; xong thì batch chuyển `ai_done` |
| **Luồng thay thế** | | |
| 3a | Hệ thống | Một ảnh lỗi → ghi lỗi của ảnh đó, các ảnh khác vẫn chạy |
| 7a | Hệ thống | Lỗi toàn batch hoặc máy chủ khởi động lại → `failed`; chạy lại chỉ xử lý ảnh chưa xong |

**Hậu điều kiện:** mỗi ảnh hợp lệ có mask gợi ý, điểm QC, mức rủi ro và lý do.
<p align="center"><i>Bảng 2-5: Đặc tả use case “Chạy AI gán nhãn”</i></p>

#### 2.6.6 Xem phân loại Đỏ/Vàng/Xanh (UC006)

| Mã Use case | UC006 | **Tên Use case** | Xem phân loại Đỏ/Vàng/Xanh |
|---|---|---|---|
| Tác nhân | Người dùng | | |
| Mô tả | Duyệt ảnh theo mức rủi ro để biết chỗ nào cần sửa kỹ | | |
| Sự kiện kích hoạt | Mở trang Phân loại hoặc tab trong chi tiết batch | | |
| Tiền điều kiện | Batch đã `ai_done` trở đi | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Người dùng | Chọn tab Đỏ / Vàng / Xanh, có thể lọc “chỉ ảnh mẫu duyệt” |
| 2 | Hệ thống | Hiển thị lưới ảnh overlay có phân trang, số đếm từng màu |
| 3 | Người dùng | Bấm một ảnh |
| 4 | Hệ thống | Hiện overlay lớn, điểm QC, lý do rủi ro, bảng object (lớp, điểm, xác suất sai, cờ), nút “Mở trong CVAT” |
| **Luồng thay thế** | | |
| 2a | Hệ thống | Không có ảnh ở màu đã chọn → hiện trạng thái rỗng |

**Hậu điều kiện:** không thay đổi dữ liệu.
<p align="center"><i>Bảng 2-6: Đặc tả use case “Xem phân loại”</i></p>

#### 2.6.7 Đẩy lên CVAT (UC007)

| Mã Use case | UC007 | **Tên Use case** | Đẩy lên CVAT |
|---|---|---|---|
| Tác nhân | Người dùng, CVAT | | |
| Mô tả | Tạo project và task trên CVAT của chủ batch, kèm mask gợi ý | | |
| Sự kiện kích hoạt | Bấm “Đẩy lên CVAT” ở chi tiết batch | | |
| Tiền điều kiện | Batch `ai_done`; người dùng đã nối CVAT (nếu chưa, nút bị khoá kèm link tới UC003) | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Người dùng | Bấm Đẩy lên CVAT |
| 2 | Hệ thống | Tạo một project CVAT mang tên batch |
| 3 | Hệ thống | Tạo task `pilot_red`, `pilot_yellow`, `pilot_green` (ảnh rủi ro cao xếp trước) và task `baseline` nếu là batch thí nghiệm |
| 4 | Hệ thống | Import mask gợi ý dạng COCO vào task Pilot; đọc lại thứ tự frame từ CVAT |
| 5 | Hệ thống | Batch chuyển `in_cvat`, hiện link mở từng task và trạng thái job |
| **Luồng thay thế** | | |
| 1a | Người dùng | Làm tay: tự tạo task trên CVAT rồi nhập id task vào form dự phòng |
| 3a | Hệ thống | CVAT lỗi giữa chừng → giữ task đã tạo, lần bấm sau tạo/import tiếp phần còn thiếu |

**Hậu điều kiện:** các task sẵn sàng trên CVAT của người dùng.
<p align="center"><i>Bảng 2-7: Đặc tả use case “Đẩy lên CVAT”</i></p>

#### 2.6.8 Lấy kết quả từ CVAT (UC008)

| Mã Use case | UC008 | **Tên Use case** | Lấy kết quả từ CVAT |
|---|---|---|---|
| Tác nhân | Người dùng, CVAT | | |
| Mô tả | Lấy nhãn cuối và log sự kiện (click, thời gian) về hệ thống | | |
| Sự kiện kích hoạt | Bấm “Lấy kết quả” sau khi sửa và duyệt xong | | |
| Tiền điều kiện | Batch `in_cvat`, `results_pulled` hoặc `measured` | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Người dùng | Bấm Lấy kết quả |
| 2 | Hệ thống | Export nhãn COCO và log sự kiện từng task qua CVAT |
| 3 | Hệ thống | Lưu file; batch chuyển `results_pulled` khi đủ mọi task |
| **Luồng thay thế** | | |
| 2a | Người dùng | Không lấy tự động được → upload tay file nhãn + log (≤ 50 MB/file) |
| 3a | Hệ thống | Lấy lại khi đã `measured` → xoá số đo cũ, phải Đo lại |

**Hậu điều kiện:** hệ thống có đủ dữ liệu để đo.
<p align="center"><i>Bảng 2-8: Đặc tả use case “Lấy kết quả từ CVAT”</i></p>

#### 2.6.9 Đo chỉ số (UC009)

| Mã Use case | UC009 | **Tên Use case** | Đo chỉ số |
|---|---|---|---|
| Tác nhân | Người dùng | | |
| Mô tả | Tính các chỉ số chất lượng và công sức | | |
| Sự kiện kích hoạt | Bấm “Đo” ở thẻ Hoàn tất & đo | | |
| Tiền điều kiện | Batch `results_pulled` hoặc `measured` | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Hệ thống | Chạy **kiểm tra trước khi đo**: đủ file, nhãn hợp lệ, log không rỗng; liệt kê cảnh báo |
| 2 | Người dùng | Xem kết quả kiểm tra, bấm Đo |
| 3 | Hệ thống | Tính mIoU (theo lớp, theo màu), clicks/object, giây/object, time saved, AI so với nhãn cuối |
| 4 | Hệ thống | Lưu số liệu từng ảnh, ghi danh sách ảnh người đã xác nhận (dùng cho học lại); batch chuyển `measured` |
| **Luồng thay thế** | | |
| 1a | Hệ thống | Có lỗi chặn → từ chối đo (409) và nêu lỗi cụ thể |
| 3a | Hệ thống | Mẫu Xanh sai quá 5% → báo động, yêu cầu duyệt toàn bộ ảnh Xanh |

**Hậu điều kiện:** có số đo cho trang So sánh; đo lại được nhiều lần.
<p align="center"><i>Bảng 2-9: Đặc tả use case “Đo chỉ số”</i></p>

#### 2.6.10 Xem so sánh và báo cáo (UC010)

| Mã Use case | UC010 | **Tên Use case** | Xem so sánh và báo cáo |
|---|---|---|---|
| Tác nhân | Người dùng | | |
| Mô tả | Xem kết quả Baseline vs Pilot và các số liệu cải tiến model | | |
| Sự kiện kích hoạt | Mở trang So sánh | | |
| Tiền điều kiện | Có ít nhất một batch `measured` (số liệu model luôn xem được) | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Người dùng | Chọn một batch (tab batch đơn) hoặc 2 batch của 2 người (tab báo cáo gộp) |
| 2 | Hệ thống | Hiện 4 thẻ số mIoU, clicks/object, giây/object, time saved (ghi rõ nguồn mốc Baseline), biểu đồ, mIoU theo lớp và theo màu |
| 3 | Hệ thống | Hiện khối “AI so với nhãn cuối”, chất lượng dữ liệu và cảnh báo |
| 4 | Người dùng | (Tuỳ chọn) tải bảng số liệu từng ảnh dạng CSV |
| **Luồng thay thế** | | |
| 2a | Hệ thống | Thiếu số liệu → hiện “Chưa có số liệu” thay vì số 0 |

**Hậu điều kiện:** không thay đổi dữ liệu.
<p align="center"><i>Bảng 2-10: Đặc tả use case “Xem so sánh và báo cáo”</i></p>

#### 2.6.11 Xem tổng quan (UC011)

| Mã Use case | UC011 | **Tên Use case** | Xem tổng quan |
|---|---|---|---|
| Tác nhân | Người dùng | | |
| Mô tả | Trang đầu: thẻ số của batch đo gần nhất, lịch sử chỉ số các batch, lối tắt tới các trang | | |
| Sự kiện kích hoạt | Đăng nhập xong hoặc bấm “Tổng quan” | | |
| Tiền điều kiện | Đã đăng nhập | | |
| Luồng chính | 1. Hệ thống lấy lịch sử chỉ số (tối đa 20 batch đã đo). 2. Hệ thống vẽ thẻ số và biểu đồ xu hướng | | |
| Luồng thay thế | Chưa có batch nào → hiện hướng dẫn bắt đầu | | |
| Hậu điều kiện | Không thay đổi dữ liệu | | |

<p align="center"><i>Bảng 2-11: Đặc tả use case “Xem tổng quan”</i></p>

#### 2.6.12 Quản lý ảnh và dung lượng (UC012)

| Mã Use case | UC012 | **Tên Use case** | Quản lý ảnh và dung lượng |
|---|---|---|---|
| Tác nhân | Người dùng | | |
| Mô tả | Xem các batch kèm ảnh bìa, dung lượng đã dùng so với hạn mức; xem ảnh gốc; xoá batch của mình | | |
| Sự kiện kích hoạt | Mở trang “Ảnh của tôi” | | |
| Tiền điều kiện | Đã đăng nhập | | |
| Luồng chính | 1. Hệ thống hiện dung lượng và danh sách batch. 2. Người dùng xem ảnh gốc hoặc chọn Xoá batch. 3. Hệ thống hỏi xác nhận rồi xoá dữ liệu, overlay, export và ảnh riêng của batch (local và cloud) | | |
| Luồng thay thế | Batch không thuộc người dùng → 404. Task trên CVAT **không** bị xoá | | |
| Hậu điều kiện | Batch và file liên quan bị xoá, dung lượng được giải phóng | | |

<p align="center"><i>Bảng 2-12: Đặc tả use case “Quản lý ảnh và dung lượng”</i></p>

#### 2.6.13 Xem version model (UC013)

| Mã Use case | UC013 | **Tên Use case** | Xem version model |
|---|---|---|---|
| Tác nhân | Người dùng | | |
| Mô tả | Xem model đang dùng (detector, SAM2, QC) và thẻ điểm các vòng trên test vàng | | |
| Sự kiện kích hoạt | Mở trang “Version model” | | |
| Tiền điều kiện | Đã đăng nhập | | |
| Luồng chính | Hệ thống đọc danh sách model và kết quả thí nghiệm, hiển thị model active, mIoU v0 so với hiện tại, oracle box, đường công sức | | |
| Hậu điều kiện | Không thay đổi dữ liệu | | |

<p align="center"><i>Bảng 2-13: Đặc tả use case “Xem version model”</i></p>

#### 2.6.14 Học lại và nhận model mới (UC014)

| Mã Use case | UC014 | **Tên Use case** | Học lại và nhận model mới |
|---|---|---|---|
| Tác nhân | Kỹ sư AI | | |
| Mô tả | Cải tiến model bằng nhãn người đã xác nhận, chỉ nhận khi tốt hơn thật | | |
| Sự kiện kích hoạt | Kết thúc một vòng batch | | |
| Tiền điều kiện | Có danh sách ảnh người đã xác nhận; có GPU Kaggle/Colab | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Kỹ sư AI | Gom nhãn Đỏ, Vàng và ảnh mẫu đã duyệt (không lấy ảnh Xanh tự nhận) |
| 2 | Kỹ sư AI | Fine-tune detector + decoder SAM2, học lại QC trên GPU |
| 3 | Hệ thống (script) | Chấm trên test vàng, tập lớp khó, IDD, ảnh Việt Nam; so với model đang dùng bằng bootstrap CI 90% |
| 4 | Kỹ sư AI | Nếu tốt hơn: cập nhật `gold_v0_v1.json`, đặt model mới làm mặc định, đẩy lên `main` |
| 5 | Hệ thống | Máy host tự cập nhật và nạp model mới |
| **Luồng thay thế** | | |
| 3a | Hệ thống | Không tốt hơn có ý nghĩa thống kê → giữ model cũ, ghi lý do vào báo cáo vòng |

**Hậu điều kiện:** model mặc định chỉ thay đổi khi có bằng chứng cải tiến; test vàng không bao giờ dùng để train.
<p align="center"><i>Bảng 2-14: Đặc tả use case “Học lại và nhận model mới”</i></p>

#### 2.6.15 Sửa và tự duyệt nhãn – Cổng D (UC015)

| Mã Use case | UC015 | **Tên Use case** | Sửa và tự duyệt nhãn (Cổng D) |
|---|---|---|---|
| Tác nhân | Người dùng, CVAT | | |
| Mô tả | Người dùng sửa mask gợi ý trên CVAT (được dùng SAM2 hỗ trợ ở nhánh Pilot) rồi tự duyệt | | |
| Sự kiện kích hoạt | Bấm “Mở trong CVAT” từ web | | |
| Tiền điều kiện | Batch `in_cvat` | | |

| STT | Thực hiện bởi | Hành động |
|---|---|---|
| **Luồng chính** | | |
| 1 | Người dùng | Mở task Pilot theo màu, sửa kỹ ảnh Đỏ, xem nhanh ảnh Vàng |
| 2 | Người dùng | Ở batch thí nghiệm: vẽ polygon tay trên task Baseline, **không** dùng công cụ AI |
| 3 | Người dùng | Chuyển job sang duyệt, kiểm tra toàn bộ ảnh Đỏ và ảnh mẫu Vàng/Xanh |
| 4 | Người dùng | Ảnh đạt (IoU ≥ 0,9; vật nhỏ hoặc bị che ≥ 0,8) → chấp nhận job |
| **Luồng thay thế** | | |
| 2a | Hệ thống | Log cho thấy dùng công cụ AI ở task Baseline → job bị loại khi đo |
| 4a | Người dùng | Ảnh chưa đạt → sửa tiếp rồi duyệt lại |

**Hậu điều kiện:** job ở trạng thái `acceptance / completed`, sẵn sàng cho UC008.
<p align="center"><i>Bảng 2-15: Đặc tả use case “Sửa và tự duyệt nhãn”</i></p>

#### 2.6.16 Dữ liệu đầu vào

| STT | Trường | Mô tả | Bắt buộc | Điều kiện hợp lệ | Ví dụ |
|---|---|---|---|---|---|
| 1 | Email | Ô nhập email | Có | Đúng định dạng email, lưu chữ thường | `an.nguyen@example.com` |
| 2 | Mật khẩu | Ô mật khẩu | Có | 8–128 ký tự | `••••••••` |
| 3 | Tên hiển thị | Ô văn bản | Không | Tối đa 60 ký tự | `An` |

<p align="center"><i>Bảng 2-16: Dữ liệu đầu vào “Đăng ký”</i></p>

| STT | Trường | Mô tả | Bắt buộc | Điều kiện hợp lệ | Ví dụ |
|---|---|---|---|---|---|
| 1 | Email | Ô nhập email | Có | Đúng định dạng email | `an.nguyen@example.com` |
| 2 | Mật khẩu | Ô mật khẩu | Có | 1–128 ký tự | `••••••••` |

<p align="center"><i>Bảng 2-17: Dữ liệu đầu vào “Đăng nhập”</i></p>

| STT | Trường | Mô tả | Bắt buộc | Điều kiện hợp lệ | Ví dụ |
|---|---|---|---|---|---|
| 1 | URL CVAT | Chọn từ danh sách | Có | 8–200 ký tự, `https`, host được phép | `https://app.cvat.ai` |
| 2 | Access token | Ô mật khẩu | Chọn 1 trong 2 cách | 10–300 ký tự | `••••a1b2` |
| 3 | Tài khoản CVAT | Ô văn bản | Chọn 1 trong 2 cách | 1–150 ký tự | `an_nguyen` |
| 4 | Mật khẩu CVAT | Ô mật khẩu | Đi cùng tài khoản | 1–200 ký tự, không lưu lại | `••••••••` |

<p align="center"><i>Bảng 2-18: Dữ liệu đầu vào “Kết nối CVAT”</i></p>

| STT | Trường | Mô tả | Bắt buộc | Điều kiện hợp lệ | Ví dụ |
|---|---|---|---|---|---|
| 1 | Tên batch | Ô văn bản | Có | 1–100 ký tự | `Pho-co-HN-01` |
| 2 | Ảnh tải lên | Chọn nhiều file | Chọn 1 trong 2 nguồn | `.jpg/.jpeg/.png`, ≤ 15 MB/ảnh, ≤ 200 ảnh/lần, mở được bằng PIL | `img_001.jpg` |
| 3 | Split | Danh sách cố định | Chọn 1 trong 2 nguồn | `experiment`, `gold_calib`, `gold_report`, … | `experiment` |
| 4 | Batch thí nghiệm | Ô chọn | Không | Bật/tắt | Bật |
| 5 | Nửa Baseline | Chọn H1/H2 | Khi bật thí nghiệm | `H1` hoặc `H2` (mặc định H1) | `H2` |

<p align="center"><i>Bảng 2-19: Dữ liệu đầu vào “Tạo batch”</i></p>

---

## 3. Các yêu cầu phi chức năng

### 3.1 Giao diện người dùng
- Giao diện web theo quy chuẩn **“Aurora Glass”** ([`../frontend/DESIGN.md`](../../frontend/DESIGN.md)): nền tối dạng kính, chỉ dùng token màu, chữ không tràn khung, hiển thị tốt trên máy tính và máy tính bảng.
- Bố cục: thanh điều hướng bên trái (Tổng quan, Batch, Phân loại, Ảnh của tôi, So sánh, Model, Cài đặt, Hướng dẫn); phần đầu có tên người dùng, chấm trạng thái CVAT, nút Đăng xuất; phần thân là nội dung trang.
- Mỗi trang có trạng thái **đang tải / rỗng / lỗi** dùng chung; phiên hết hạn (401) tự chuyển về đăng nhập.
- Độ tương phản chữ ≥ 4,5:1 (kiểm tra tự động `check:contrast`).
- Thuật ngữ khó có chú thích tại chỗ; trang Hướng dẫn và tour lần đầu giải thích quy trình 4 cổng.

### 3.2 Tính bảo mật

| Mã | Yêu cầu |
|---|---|
| SEC-01 | Mật khẩu băm argon2id; không trả mật khẩu/hash qua API |
| SEC-02 | Token phiên ngẫu nhiên 32 byte, CSDL chỉ lưu SHA-256; cookie HttpOnly, SameSite=Lax, Secure khi chạy HTTPS |
| SEC-03 | Chống CSRF: request ghi phải có `Origin` hợp lệ hoặc header riêng của web |
| SEC-04 | Chống dò mật khẩu: 5 lần sai/15 phút → 429; thông báo lỗi chung |
| SEC-05 | Phân quyền theo chủ: người dùng chỉ thấy và thao tác dữ liệu của mình (tài nguyên người khác → 404) |
| SEC-06 | Token CVAT mã hoá Fernet, chỉ hiện 4 ký tự cuối, không ghi log |
| SEC-07 | Chống SSRF khi nối CVAT: chỉ `https`, host cho phép, không theo redirect, timeout 30 s |
| SEC-08 | Không lộ đường dẫn tuyệt đối trên máy chủ; file chỉ phục vụ qua API đã kiểm chủ |
| SEC-09 | Giới hạn tải lên: ảnh ≤ 15 MB, ≤ 200 ảnh/lần; file nhãn/log ≤ 50 MB |
| SEC-10 | CORS chỉ origin khai báo, không dùng `*` |
| SEC-11 | Bí mật chỉ nằm trong `.env`, không commit lên repo |
| SEC-12 | Không ghi mật khẩu, cookie, token vào log hay phản hồi lỗi |
| SEC-13 | Header bảo mật `nosniff`, `Referrer-Policy: same-origin`, `X-Frame-Options: DENY` |
| SEC-14 | Bật/tắt đăng ký bằng cấu hình `ALLOW_SIGNUP` |

<p align="center"><i>Bảng 3-1: Các yêu cầu bảo mật (có test tự động, xem <a href="../03-kiem-thu/KIEM_THU.md">KIEM_THU.md</a>)</i></p>

### 3.3 Hiệu năng và độ tin cậy
- Chạy AI 50 ảnh trên CPU trong ≤ 45 phút; việc train và đánh giá chạy trên GPU Kaggle/Colab.
- Trang Phân loại tải 24 ảnh overlay trong ≤ 2 giây (overlay sinh sẵn).
- Tắt và bật lại máy chủ không mất dữ liệu (PostgreSQL + lưu trữ ảnh); batch đang chạy dở được đánh dấu `failed` để chạy lại.
- Kết quả xác định: cùng ảnh + model + cấu hình → cùng rủi ro, cùng ảnh mẫu, cùng cách chia nửa.
- Luôn có đường làm tay dự phòng khi CVAT lỗi (nhập id task, upload file).

### 3.4 Chất lượng AI
- Model chỉ được nhận khi tốt hơn có ý nghĩa thống kê trên test vàng (bootstrap CI 90%) và không sụt quá 0,02 mIoU tổng.
- Cổng C phải đúng thứ tự trên nhãn chuẩn: mIoU ảnh Đỏ < Vàng < Xanh (hiện tại 0,50 < 0,65 < 0,72).
- Test vàng chỉ dùng để chấm: cấm train, cấm chỉnh ngưỡng; mọi ngưỡng nằm trong `pipeline/configs/default.yaml`.

### 3.5 Ràng buộc
- LabelForge là ứng dụng web; người dùng cần trình duyệt hiện đại (Chrome, Edge, Firefox bản mới) có JavaScript và kết nối Internet.
- Người dùng cần tài khoản CVAT (`cvat.edufun.ai`, `app.cvat.ai` hoặc CVAT tự cài) để sửa nhãn.
- Máy chủ: Python 3.10+, PostgreSQL 16, Node 20+ để build giao diện; truy cập công khai qua HTTPS (Cloudflare Tunnel).
- Dữ liệu: BDD100K, IDD và ảnh tự thu thập; dữ liệu và trọng số model không đưa lên repo.
- Thời gian phát triển 8 ngày: không dùng Alembic, Celery/Redis; sản phẩm ở mức demo, trọng tâm là quy trình.

---

## 4. Phụ lục: tài liệu thiết kế liên quan

| Tài liệu | Nội dung |
|---|---|
| [`ARCHITECTURE.md`](../01-kien-truc/ARCHITECTURE.md) | Kiến trúc hệ thống: tổng quan, thành phần, luồng AI 4 cổng, trạng thái batch, mô hình dữ liệu, triển khai (có hình vẽ) |
| [`DAC_TA_KY_THUAT.md`](DAC_TA_KY_THUAT.md) | Đặc tả kỹ thuật: API REST, bảng CSDL, hợp đồng Pipeline–Backend–CVAT, định nghĩa chỉ số, chia việc |
| [`../frontend/DESIGN.md`](../../frontend/DESIGN.md) | Thiết kế giao diện “Aurora Glass” |
| [`../backend/api-examples/`](../../backend/api-examples/) | JSON mẫu cho từng API |
| [`../backend/app/db/schema.sql`](../../backend/app/db/schema.sql) | Lược đồ PostgreSQL |
| [`../cvat/huong-dan-annotator.md`](../../cvat/huong-dan-annotator.md) | Hướng dẫn người gán nhãn trên CVAT |
| [`KIEM_THU.md`](../03-kiem-thu/KIEM_THU.md) | Tài liệu kiểm thử |

Mã nguồn các hình vẽ (Mermaid) nằm ở [`diagrams/dac-ta/`](hinh/): sửa file `.mmd` rồi xuất lại PNG bằng `npx @mermaid-js/mermaid-cli`.
