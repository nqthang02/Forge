# Hướng dẫn annotator – thí nghiệm Baseline vs Pilot

## Quy định chung
- Gán nhãn **mask** cho 8 lớp: pedestrian, rider, car, truck, bus, train, motorcycle, bicycle.
- Bỏ qua vật thể nhỏ hơn khoảng 10×10 pixel hoặc bị che quá 80%.
- Làm liên tục từng ảnh, **không bỏ dở giữa chừng** (thời gian được đo từ log).
- Làm xong ảnh nào thì bấm *Save* rồi mới chuyển ảnh tiếp theo.

## Task Baseline (`*_baseline`)
- Vẽ tay bằng công cụ polygon hoặc brush.
- **Không dùng** công cụ AI (SAM2, interactors) trong task này.

## Task Pilot (`*_pilot`)
- Mask gợi ý đã có sẵn. Chỉ **sửa** mask sai, **xóa** mask thừa, **vẽ thêm** vật thể bị bỏ sót.
- Được dùng công cụ SAM2 của CVAT để sửa.
- Làm ảnh nhóm **Đỏ trước**, rồi đến **Vàng**.

## Thứ tự làm (để so sánh công bằng)
- Người A: làm nửa đầu bộ ảnh ở Baseline trước, nửa sau ở Pilot trước.
- Người B: làm ngược lại.
