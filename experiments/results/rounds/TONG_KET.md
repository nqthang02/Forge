# Tổng kết 7 vòng (sơ đồ chốt 07/12) – test vàng 200 ảnh, chỉ chấm

Model đang dùng sau 7 vòng: **v8** (QC mới nhất qc-8) → bộ dùng cho test thật: v8 + sam_v8 + qc-8 (Drive `Vong7/`). Ngưỡng Cổng C cố định từ seed: Đỏ < 0.3729, Xanh ≥ 0.5076.

| Vòng | Ứng viên | mIoU | Lớp khó | Lớp khó (test lớp khó 160 ảnh) | SAM2 oracle | Nhận? | Test vàng: cần người | Đỏ | Xanh | mIoU Đỏ/Xanh | Ảnh xấu thật |
|---|---|---|---|---|---|---|---|---|---|---|---|
| – | v0 (gốc) | 0.529 | 0.125 | – | 0.822 | – | – | – | – | – | – |
| 0 | v1 | 0.614 | 0.152 | – | 0.871 | ✅ | 55.5% | 19.5% | 44.5% | 0.51/0.66 | 43.5% |
| 1 | v2 | 0.629 | 0.132 | – | 0.869 | ✅ | 54.5% | 22.0% | 45.5% | 0.51/0.68 | 40.0% |
| 2 | v3 | 0.616 | 0.157 | – | 0.869 | ✅ | 57.5% | 17.0% | 42.5% | 0.49/0.67 | 42.0% |
| 3 | v4 | 0.645 | 0.189 | 0.202 | 0.874 | ✅ | 45.5% | 11.5% | 54.5% | 0.50/0.70 | 39.0% |
| 4 | v5 | 0.588 | 0.166 | – | 0.870 | ❌ | 47.5% | 12.0% | 52.5% | 0.49/0.70 | 39.0% |
| 5 | v6 | 0.636 | 0.213 | – | 0.875 | ❌ | 49.0% | 14.0% | 51.0% | 0.49/0.71 | 39.0% |
| 6 | v7 | 0.646 | 0.205 | 0.205 | 0.872 | ❌ | 49.0% | 13.0% | 51.0% | 0.49/0.71 | 39.0% |
| 7 | **v8** | **0.658** | 0.213 | **0.244** | 0.875 | ✅ | 48.5% | 13.5% | 51.5% | 0.56/0.73 | **33.5%** |

Cột 'Test vàng' = model ĐANG DÙNG sau vòng + QC của vòng đó. Vòng 1–2 học lại từ v0 (30 epoch); vòng ≥ 3 học tiếp từ model
đang dùng (15 epoch), batch 50/50, nhận model có kiểm chứng nhiễu (bootstrap 90%). GĐ3 mô phỏng bằng GT BDD100K.
Lớp hiếm trên test vàng rất ít mẫu (rider 5 ảnh, motorcycle 7, bicycle 7, train 3) → số theo lớp này dao động mạnh.

Từ vòng 6 (07/12 tối): pool +3.864 ảnh, YOLO-World train ảnh 960, thêm **test lớp khó** 160 ảnh (chỉ chấm). v7: mọi chênh
lệch trong mức nhiễu → không nhận. **v8 được nhận**: lớp khó trên test lớp khó +0,041 (khoảng tin cậy 90% [+0,019; +0,063]),
bicycle +0,092 và rider +0,046 tốt hơn thật; pedestrian +0,044 tốt hơn thật trên test vàng; không chỉ số nào kém đi thật.
v0 → v8: mIoU 0,529 → 0,658 (+24%).
