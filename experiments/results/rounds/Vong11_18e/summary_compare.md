# Đối chứng nâng cấp Detector: `v12 (/content/v12_ep3.pt)` vs `v11` vs `v9` vs `v0`

- Dữ liệu train: **9092 ảnh** (1.500 seed + 7.592 confirmed BDD+IDD), `imgsz=960`, `epochs=15`, `patience=8`, `batch=8`.
- `v12 vs v11`: **NHẬN ✅** — mIoU tổng BDD tốt hơn thật (ngoài mức nhiễu), không chỉ số nào kém đi
- `v12 vs v9`: **NHẬN ✅** — mIoU tổng BDD tốt hơn thật (ngoài mức nhiễu), không chỉ số nào kém đi

| Model | BDD vàng mIoU | BDD lớp khó | Lớp khó 160 (`hard_set`) | IDD 300 mIoU | IDD lớp khó | SAM2 oracle | Gộp 500 (BDD+IDD) |
|---|---:|---:|---:|---:|---:|---:|---:|
| v0 (YOLOv8s-World gốc) | 0.5286 | 0.1250 | 0.1924 | 0.3808 | 0.2052 | 0.8218 | 0.4399 |
| v9 (Vòng 8 – active) | 0.6474 | 0.2733 | 0.2328 | 0.5294 | 0.3213 | 0.8772 | 0.5766 |
| v11 (Vòng 10 – YOLOv8s-World) | 0.6407 | 0.2546 | 0.2569 | 0.5750 | 0.3615 | 0.8777 | 0.6013 |
| **v12 (YOLO26l + sam_v12)** | 0.6793 | 0.2865 | 0.2813 | 0.5921 | 0.3967 | 0.8777 | 0.6270 |

- **QC-12:** AUC CV `0.8576` (141568 object). Cổng C test vàng BDD: Đỏ 9.0% (0.5665) < Vàng 22.5% (0.6514) < Xanh 68.5% (0.7033) · cần người 31.5%.
- Cổng C test IDD: Đỏ 44.0% (0.5385) < Vàng 31.0% (0.6007) < Xanh 25.0% (0.6757) · cần người 75.0%.
