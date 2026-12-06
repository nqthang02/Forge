# CVAT – cấu hình và hướng dẫn

Pipeline quản lý thư mục này.

| File | Dùng để |
|---|---|
| `labels.json` | Danh sách nhãn dán vào ô *Labels → Raw* khi tạo task trên CVAT (Pilot và Baseline dùng chung) |
| `huong-dan-annotator.md` | Hướng dẫn cho người gán nhãn khi làm thí nghiệm |

## Task mỗi batch (chi tiết: `docs/SRS_M26.md` mục 8.2)
Ảnh hợp lệ chia 2 nửa H1/H2 (xen kẽ theo `qc_score`) để chia chéo 2 annotator.

| Task | Ảnh | Nhãn gợi ý | Người làm |
|---|---|---|---|
| `<batch>_pilot_h1` / `_pilot_h2` | Ảnh **Đỏ + Vàng** của nửa đó, rủi ro nhất trước | Có (COCO từ `m26pipeline.to_coco`) | B / A – **sửa** mask |
| `<batch>_baseline_h1` / `_baseline_h2` | **Mọi** ảnh của nửa đó | Không | A / B – **vẽ tay**, không dùng AI |
| `<batch>_review_green` | Ảnh Xanh thuộc mẫu duyệt | Có | Người duyệt |

- Ảnh Xanh còn lại được **tự nhận** (không ai sửa).
- Task rỗng thì không tạo. Mỗi task 1 job.
- Khi tạo task tay: **Advanced → Sorting method = Predefined**, upload ảnh đúng thứ tự trong `data/outputs/scripts/p3/<batch>/tasks/<kind>.txt`.
- Trước khi làm thật: import thử 1 file `<kind>_coco.json` (COCO 1.0) xem CVAT có nhận các khóa thừa `score`, `p_wrong` không.
- Nhãn kiểu `any` để task Pilot nhận mask và task Baseline vẽ được polygon.
- Project `M26` trên CVAT dùng `labels.json`; id project ghi vào `CVAT_PROJECT_ID` trong `.env`.

Import/export dùng định dạng **COCO 1.0**.
