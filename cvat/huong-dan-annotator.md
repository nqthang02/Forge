# Hướng dẫn annotator – thí nghiệm Baseline vs Pilot

## Quy định chung
- Gán nhãn **mask** cho 8 lớp: pedestrian, rider, car, truck, bus, train, motorcycle, bicycle.
- Bỏ qua vật thể nhỏ hơn khoảng 10×10 pixel hoặc bị che quá 80%.
- Làm liên tục từng ảnh, **không bỏ dở giữa chừng**: thời gian được đo từ log, khoảng nghỉ > 60 giây không tính.
- Làm xong ảnh nào thì bấm *Save* rồi mới chuyển ảnh tiếp theo.
- Trước khi bắt đầu, làm thử 3 ảnh luyện tập (không tính).

## Task Baseline (`<batch>_baseline_h1`, `<batch>_baseline_h2`)
- Vẽ tay bằng công cụ polygon hoặc brush.
- **Không dùng** công cụ AI (SAM2, interactors) trong task này. Log có ghi lại; vi phạm thì job bị loại khỏi số liệu.

## Task Pilot (`<batch>_pilot_h1`, `<batch>_pilot_h2`)
- Chỉ gồm ảnh **Đỏ và Vàng**, đã xếp ảnh rủi ro nhất lên trước. Ảnh Xanh được hệ thống tự nhận, không có trong task.
- Mask gợi ý có sẵn. Chỉ **sửa** mask sai, **xóa** mask thừa, **vẽ thêm** vật thể bị bỏ sót.
- Được dùng công cụ SAM2 của CVAT để sửa.
- Làm xong cả job thì chuyển job sang *validation* (nộp cho người duyệt).

## Thứ tự làm (để so sánh công bằng)
| Người | Làm trước | Làm sau |
|---|---|---|
| Annotator A | `baseline_h1` | `pilot_h2` |
| Annotator B | `pilot_h1` | `baseline_h2` |

Không ai làm cùng một ảnh hai lần.

## Người duyệt (Cổng D)
- Job Pilot: xem **mọi ảnh Đỏ** và ảnh Vàng thuộc mẫu duyệt (danh sách trên web, công tắc "chỉ mẫu duyệt").
- Task `review_green`: xem từng ảnh, ảnh sai thì tạo **Issue** trên frame đó.
- Ảnh đạt khi mọi object khớp nhãn đúng (IoU ≥ 0.9; vật nhỏ hoặc bị che ≥ 0.8) và không thiếu object rõ ràng.
- Job đạt → *acceptance / completed*. Không đạt → *rejected*, annotator sửa lại.
