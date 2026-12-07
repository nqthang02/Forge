# CVAT – cấu hình và hướng dẫn

Pipeline quản lý thư mục này.

| File | Dùng để |
|---|---|
| `labels.json` | Danh sách nhãn dán vào ô *Labels → Raw* khi tạo task trên CVAT (Pilot và Baseline dùng chung) |
| `huong-dan-annotator.md` | Hướng dẫn cho người gán nhãn khi làm thí nghiệm |

## Task mỗi batch (SRS 4.1 mục 8.2 – mô hình người dùng cá nhân, Backend 2.5)
Mỗi người dùng web tự nối CVAT của mình; Backend tạo task **trong tài khoản CVAT của chủ batch**, mỗi task 1 job.

| Task | Ảnh | Nhãn gợi ý | Ai làm |
|---|---|---|---|
| `<batch>_pilot_red` / `_pilot_yellow` / `_pilot_green` | Ảnh Đỏ / Vàng / Xanh (batch thí nghiệm: chỉ nửa Pilot), rủi ro nhất trước | Có (`m26pipeline.to_coco`) | Chủ batch – **sửa** mask; Xanh chỉ xem ảnh mẫu duyệt |
| `<batch>_baseline` | **Chỉ batch thí nghiệm**: nửa `baseline_half` (H1 hoặc H2, file `data/splits/experiment_H1/H2.txt`) | Không | Chủ batch – **vẽ tay**, không dùng AI |

- Thí nghiệm: người A tạo batch `experiment` với `baseline_half = H1`, người B với `H2` → mỗi ảnh có cả Baseline lẫn
  Pilot, không ai làm một ảnh hai lần. Hướng dẫn cho người làm: `huong-dan-annotator.md`.
- Cổng D: chủ batch **tự duyệt** (mọi ảnh Đỏ + ảnh mẫu duyệt; toàn bộ Xanh nếu mẫu Xanh lỗi > 5%).
- Màu không có ảnh thì không tạo task. Đường làm tay: tạo task theo đúng tên trên rồi nhập id task trên web (#12).
- Nhãn `labels.json` kiểu `any` để task Pilot nhận mask và task Baseline vẽ được polygon.

Import/export dùng định dạng **COCO 1.0**.
