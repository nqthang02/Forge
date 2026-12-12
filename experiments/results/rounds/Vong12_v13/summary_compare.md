# Đối chứng Gói A: `v13 (yolo26x.pt @ 1280 + sam2.1_s.pt + qc-13 6 đặc trưng)`

- 8 ngưỡng `conf` (tối ưu trên seed+IDD): `{'pedestrian': 0.3, 'rider': 0.3, 'car': 0.3, 'truck': 0.2, 'bus': 0.3, 'train': 0.1, 'motorcycle': 0.2, 'bicycle': 0.3}`
| Model | BDD vàng 200 | BDD lớp khó | hard_set 160 | IDD 300 | IDD lớp khó | SAM2 oracle | Gộp 500 |
|---|---:|---:|---:|---:|---:|---:|---:|
| v0 (YOLOv8s-World gốc) | 0.5286 | 0.1250 | 0.1924 | 0.3808 | 0.2052 | 0.8218 | 0.4399 |
| v12 (YOLO26-L · 40ep + SAM2.1-t) | 0.6667 | 0.2732 | 0.2740 | 0.6043 | 0.3969 | 0.8787 | 0.6293 |
| **v13 Gói A (yolo26x.pt 1280 + sam2.1_s.pt + 8-conf)** | 0.6876 | 0.2933 | 0.2648 | 0.6181 | 0.4018 | 0.8779 | 0.6459 |

## Kết quả trên tập Test Vàng Việt Nam
- **v12 @ 640**: mIoU **0.5053** · lớp khó 0.3229 · SAM oracle 0.8502
- **v12 @ 960**: mIoU **0.5426** · lớp khó 0.3634 · SAM oracle 0.8502
- **v12 @ 960 + 8-conf**: mIoU **0.5619** · lớp khó 0.3542 · SAM oracle 0.8502
- **v13 @ 1280 + 8-conf**: mIoU **0.5565** · lớp khó 0.3643 · SAM oracle 0.8520
- **v13 @ 960 + 8-conf (laptop CPU)**: mIoU **0.5623** · lớp khó 0.3768

- **QC-13 (6 đặc trưng):** AUC CV `0.8504` (38427 object) · ngưỡng seed 30/70 `{'learned_red_below': 0.4561, 'learned_green_from': 0.5996}`.
- Cổng C BDD: Đỏ 5.0% (0.4955) < Vàng 25.5% (0.6468) < Xanh 69.5% (0.7164) · cần người 30.5%.
- Cổng C IDD: Đỏ 37.7% (0.5637) < Vàng 37.0% (0.6429) < Xanh 25.3% (0.6628) · cần người 74.7%.
- Cổng C VN: Đỏ 35.3% (0.5632) < Vàng 30.7% (0.537) < Xanh 34.0% (0.5674) · cần người 66.0%.
