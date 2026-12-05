# CVAT – cấu hình và hướng dẫn

Pipeline quản lý thư mục này.

| File | Dùng để |
|---|---|
| `labels.json` | Danh sách nhãn dán vào ô *Labels → Raw* khi tạo task trên CVAT (Pilot và Baseline dùng chung) |
| `huong-dan-annotator.md` | Hướng dẫn cho người gán nhãn khi làm thí nghiệm |

## Mỗi batch tạo 4 task (xem `docs/SRS_M26.md` mục 7)
- `<batch>_pilot_red`, `<batch>_pilot_yellow`, `<batch>_pilot_green`: import nhãn gợi ý (COCO do `m26pipeline.to_coco` xuất ra), annotator **chỉnh** mask, làm theo thứ tự Đỏ → Vàng → Xanh.
- `<batch>_baseline`: cùng bộ ảnh, **không** có nhãn gợi ý, annotator **vẽ tay**, không dùng công cụ AI.
- Nhãn kiểu `any` để task Pilot nhận mask và task Baseline vẽ được polygon.

Import/export dùng định dạng **COCO 1.0**.
