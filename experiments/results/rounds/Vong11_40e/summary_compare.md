# Đối chứng nâng cấp Detector: `v12 (/content/drive/MyDrive/m26_rounds/Vong11_yolo26/v12.pt)` vs `v11` vs `v9` vs `v0`

- Dữ liệu train: **9092 ảnh** (1.500 seed + 7.592 confirmed BDD+IDD), `imgsz=960`, `epochs=22`, `patience=10`, `batch=16`.
- `v12 vs v11`: **NHẬN ✅** — test IDD tốt hơn thật (ngoài mức nhiễu), BDD vàng & lớp khó không kém đi
- `v12 vs v9`: **NHẬN ✅** — lớp khó BDD tốt hơn thật (ngoài mức nhiễu), không chỉ số nào kém đi

| Model | BDD vàng mIoU | BDD lớp khó | Lớp khó 160 (`hard_set`) | IDD 300 mIoU | IDD lớp khó | SAM2 oracle | Gộp 500 (BDD+IDD) |
|---|---:|---:|---:|---:|---:|---:|---:|
| v0 (YOLOv8s-World gốc) | 0.5286 | 0.1250 | 0.1924 | 0.3808 | 0.2052 | 0.8218 | 0.4399 |
| v9 (Vòng 8 – active) | 0.6474 | 0.2733 | 0.2328 | 0.5294 | 0.3213 | 0.8772 | 0.5766 |
| v11 (Vòng 10 – YOLOv8s-World) | 0.6407 | 0.2546 | 0.2569 | 0.5750 | 0.3615 | 0.8777 | 0.6013 |
| v12 (YOLO26l · 18 epoch) | 0.6793 | 0.2865 | 0.2813 | 0.5921 | 0.3967 | 0.8777 | 0.6270 |
| **v12 (YOLO26l · +22ep = 40ep + sam_v12)** | 0.6667 | 0.2732 | 0.2740 | 0.6043 | 0.3969 | 0.8787 | 0.6293 |

- **QC-12:** AUC CV `0.8571` (141356 object). Cổng C test vàng BDD: Đỏ 4.5% (0.4819) < Vàng 27.5% (0.5876) < Xanh 68.0% (0.7109) · cần người 32.0%.
- Cổng C test IDD: Đỏ 33.0% (0.5393) < Vàng 36.0% (0.6176) < Xanh 31.0% (0.658) · cần người 69.0%.
