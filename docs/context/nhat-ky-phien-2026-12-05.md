# Nhật ký phiên làm việc 2026-12-05 (Claude Code)

Ghi lại **diễn biến, quyết định và lý do** của phiên chat đầu tiên, để phiên sau hiểu đúng ngữ cảnh.
Đọc kèm `CLAUDE.md` (tóm tắt) và `CLAUDE.local.md` (cách làm việc).

---

## 1. Diễn biến theo thứ tự

| # | Người dùng yêu cầu / nói | Claude đã làm / trả lời | Kết quả |
|---|---|---|---|
| 1 | Gửi sơ đồ quy trình ban đầu (ảnh), hỏi "sơ đồ này là gì" | Giải thích 4 GĐ, chỉ ra lỗ hổng: 2 vòng cùng tên "VÒNG 2", thiếu mũi tên cho Xanh 95% và Vàng 80%, QC 1 fail đi đâu, SAM2 không có vòng cải thiện | — |
| 2 | "Sơ đồ là tôi tự nghiên cứu; đề tài còn cần **train model** để ngày càng chính xác" | Đề xuất thêm **GĐ 0** (fine-tune ban đầu từ nhãn BDD100K) và **GĐ 5** (train lại có cổng đánh giá), **tập test vàng cố định**, champion/challenger, active learning; mẹo giả lập annotator bằng GT | Được chấp nhận |
| 3 | Gửi đề M26 | Chỉ ra thiếu sót lớn nhất: **chưa có nhánh Baseline**, nên không tính được time saved. Lưu ý BDD100K có semantic (19 lớp) và instance (10 lớp); SAM + box hợp với vật thể, vùng nền cần point prompt; CVAT có tích hợp SAM2 qua Nuclio | — |
| 4 | Hỏi cần sửa gì so với sơ đồ gốc | Liệt kê thay đổi theo từng GĐ (thêm GĐ 0, nhánh Baseline, ghi log, Tự chấp nhận, Kho nhãn, GĐ 5, đánh số lại vòng lặp) | — |
| 5 | "Vẽ quy trình dễ hiểu dễ làm nhưng đầy đủ" | Vẽ `docs/diagrams/M26_quy_trinh_SAM2.drawio` (cùng phong cách, bảng màu với bản gốc) + bản xem `.html`; chụp kiểm tra và sửa đường chéo | **Sơ đồ chốt** |
| 6 | Hỏi "có quá dài, phức tạp không" | Lúc đầu tưởng là bài lab nên khuyên rút gọn | — |
| 7 | "Đây là bài **build phase**, không phải lab" | Đổi đánh giá: độ phức tạp hợp lý; chia mốc M1 (lõi chạy) → M2 (đo lường ★) → M3 (QC) → M4 (train lại) | Giữ nguyên sơ đồ |
| 8 | Hỏi làm trong 8 ngày được không | M1–M2 chắc chắn, M3 khả thi, M4 bản rút gọn 1 vòng; rủi ro: Nuclio, thời gian vẽ tay Baseline, GPU | — |
| 9 | Muốn làm **web app nhưng bên dưới vẫn gọi CVAT** | Kiến trúc: web điều phối + dashboard, CVAT là nơi gán nhãn; **không tự làm công cụ vẽ mask**; mở CVAT ở tab mới (iframe thường bị chặn) | Được chấp nhận |
| 10 | Hỏi có cần database | SQLite là đủ; không sao chép nhãn từ CVAT | — |
| 11 | Hỏi làm sao tránh xung đột giữa core / backend / frontend | Ranh giới thư mục, hợp đồng trước, dữ liệu giả, Git flow | — |
| 12 | Yêu cầu đặc tả frontend + bản vẽ text từng trang + xuất file | `docs/specs/M26_Frontend_Spec.html/.pdf`: 8 trang, wireframe ASCII, API, phân công 2 FE | Đã gửi nhóm |
| 13 | Yêu cầu đặc tả backend xoay quanh core | `docs/specs/M26_Backend_Spec.html/.pdf`: hợp đồng core (kiểu dữ liệu, 11 hàm), quy ước dữ liệu, luồng, CVAT, 6 bảng, 17 API + JSON mẫu | Sau đó bị đánh giá **quá phức tạp** |
| 14 | Chia core làm 5 ngày, 3 ngày còn lại cho test, ghép frontend, deploy, sáng tạo | Kế hoạch 5 phần (xem CLAUDE.md §6) | **Kế hoạch chốt** |
| 15 | "**Không cần họp gì hết.** Cứ tự làm rồi báo backend" | Sửa đặc tả: core quản lý hợp đồng, backend chỉ đọc; trao đổi qua nhóm chat | Quy tắc chốt |
| 16 | Ngắt giữa chừng: "Backend không cần phức tạp vậy, **chỉ là sản phẩm demo**; quan trọng là **quy trình và bài toán**" | Rút backend còn khoảng 6 API, JSON/SQLite, import/export CVAT bằng tay được; frontend 3–4 trang; dồn sức vào core | **Nguyên tắc chính của dự án** |
| 17 | "Chuẩn rồi, dồn sức vào quy trình" (gửi lại sơ đồ) | Ánh xạ từng khối sơ đồ → ngày làm → bằng chứng demo | — |
| 18 | Hỏi chia bao nhiêu phần mỗi ngày | 5 phần, 19 việc nhỏ (CLAUDE.md §6) | — |
| 19 | Tạo thư mục dự án chuyên nghiệp trong `Build Phase`, mỗi người một thư mục | Tạo repo này | — |
| 20 | Ngắt: "**Tạo riêng, không tạo chung vào cái đã có**" | Xác nhận repo mới nằm riêng; xóa mọi nhắc đến `m26-sam-annotator` trong code | Không trộn với dự án cũ |
| 21 | "Xóa nháp đi" | Xóa `Lab\m26-sam2` (5 file nháp, đã có bản trong repo này) | — |
| 22 | Không có GPU NVIDIA, chưa tải BDD100K | Local CPU cho Phần 1–4; Kaggle cho fine-tune; hướng dẫn tải BDD100K 10K | — |
| 23 | Train ở máy hay Colab? Có nên trả phí Kaggle? | Kaggle (chạy nền, 30 giờ/tuần) tốt hơn; **không cần trả phí** (Kaggle theo hiểu biết không có gói GPU trả phí; Colab Pro chỉ khi thật cần) | — |
| 24 | Có cần cài SAM ở cả 2 nơi | Có; **dùng `ultralytics` cho cả YOLO-World và SAM2** | Đã cập nhật config |
| 25 | Mở thư mục dự án, lưu ngữ cảnh | Tạo `CLAUDE.md`, `CLAUDE.local.md`, nhật ký này; mở VS Code | — |

## 2. Những thứ người dùng ĐÃ GẠT ĐI (đừng đề xuất lại)
- Backend phức tạp: Alembic, R2 trong backend, hàng đợi worker, 6 bảng, 17 API, core giả + contract test, quy trình PR duyệt hợp đồng.
- Họp định kỳ / họp chốt hợp đồng.
- Trộn hoặc chuyển code từ `../m26-sam-annotator` vào repo này.
- Rút gọn sơ đồ quy trình (sơ đồ đầy đủ được **giữ nguyên**).

## 3. Kiến trúc web demo (bản rút gọn đang áp dụng)
```
frontend (React+Vite, 3–4 trang) ──REST──▶ backend (FastAPI mỏng) ──import──▶ m26core
                                              └──CVAT API (hoặc thao tác tay)──▶ CVAT
```
API demo: `POST /batches` · `POST /batches/{id}/run` · `GET /batches/{id}/images?risk=` ·
`GET /images/{id}/overlay` · `GET /images/{id}/cvat-url` · `GET /metrics/compare?batch_id=`.

## 4. Bản vẽ text các trang chính (tóm tắt; bản đủ ở docs/specs/M26_Frontend_Spec.html)
```
PHÂN LOẠI  [🔴 Đỏ (12)] [🟡 Vàng (30)] [🟢 Xanh (36)] [QC3 mẫu]
           lưới ảnh + mask · IoU · số vật thể · trạng thái · [Mở CVAT ↗]

SO SÁNH ★  Chỉ số         Baseline  Pilot   Chênh
           mIoU            0.85     0.83    -2%
           Clicks/object   24.0     6.5    -73%
           Thời gian/ảnh   180s     75s    -58%     (số minh họa)
```

## 5. Chi tiết 5 phần của Core (bổ sung cho CLAUDE.md §6)
- **Phần 1:** cài PyTorch CPU + ultralytics + pycocotools; BDD100K ins_seg → `data/processed/gt_coco_*.json`; chia cố định seed 42 → `data/splits/{experiment,gold,train}.txt`; `validate_images` ✅.
- **Phần 2:** `detect` ngưỡng thấp (0.10), tiling tùy chọn cho vật nhỏ; `qc_boxes` NMS 0.6, bỏ box < 0.02% diện tích ảnh, `suspect` nếu điểm < 0.30; `segment` SAM2 box prompt (vùng nền dùng point để sau); chạy thử 20 ảnh, ghi thời gian.
- **Phần 3:** `to_coco` (COCO 1.0, RLE) → **tự import thử bằng giao diện CVAT** trước; tạo task `<batch>_pilot` (có nhãn gợi ý) và `<batch>_baseline` (không nhãn) với `cvat/labels.json`; `render_overlay`.
- **Phần 4:** `compute_miou` = IoU theo lớp trên từng ảnh (gộp mask cùng lớp), lấy trung bình, có kết quả theo lớp, ghi rõ cách tính; `parse_cvat_logs` từ log sự kiện CVAT; **dự phòng nếu CVAT không có log click**: đếm số đỉnh polygon / số lần sửa trong nhãn export và ghi rõ giới hạn; tự thử 5 ảnh Baseline + 5 ảnh Pilot.
- **Phần 5:** `qc_masks` chấm điểm từ `box_mask_iou`, `sam_score`, kích thước, cờ `suspect`; hiệu chỉnh ngưỡng bằng GT trên tập thí nghiệm; fine-tune YOLO-World trên Kaggle (v0 → v1); `evaluate_gold` v0 so với v1.
- **Ngày 6–8:** ghép backend với core thật; thí nghiệm thật với annotator (30–50 ảnh, hoán đổi thứ tự); deploy (Docker Compose cho backend/frontend); chọn 1–2 điểm sáng tạo: point prompt cho vùng nền, active learning, tự chỉnh ngưỡng QC, phân tích lỗi theo lớp.

## 6. Việc đang chờ (tính đến cuối phiên)
1. Người dùng **tải BDD100K 10K** (Images + Instance Segmentation) vào `data/raw/bdd100k/`.
2. Claude **tạo venv + cài thư viện** cho core (việc 1.1). Đang chờ người dùng đồng ý vì PyTorch CPU khoảng 200 MB.
3. Viết `bdd100k_to_coco` (1.2) và `make_splits` (1.3).
4. Kiểm tra server CVAT đã bật ghi log sự kiện chưa.
5. Đặt lịch annotator cho ngày 7.
