# models/ – trọng số model (KHÔNG commit)

```
models/
├── pretrained/      ← v0: yolov8s-worldv2.pt, yolov8s-worldv2-bdd8.pt (đã gắn 8 lớp), sam2.1_t.pt, clip/
├── qc/              ← model chấm nhãn của Cổng C: qc-1.joblib (khởi động từ seed, IoU < 0,7 = sai), qc-2… (học lại sau mỗi vòng)
├── finetuned/       ← YOLO-World sau fine-tune: v1.pt, v2.pt… + decoder SAM2: sam_v1/sam2.1_t.pt, sam_v2/…
└── ultralytics/     ← cấu hình riêng của ultralytics (tự sinh)
```

## Thành viên mới lấy model thế nào
| Model | Cách lấy |
|---|---|
| v0 (YOLO-World, SAM2) | Chạy `pipeline/scripts/p1_download_models.py` – tự tải và gắn 8 lớp |
| `qc/qc-1.joblib` | Pipeline sinh (việc C-10), chia sẻ qua link dưới đây |
| `finetuned/v1.pt` | Pipeline sinh trên Kaggle (việc C-12), chia sẻ qua link dưới đây |

Link chia sẻ (Google Drive / Kaggle Dataset, chỉ thành viên nhóm): _Pipeline điền khi có_.
Không đặt token hay mật khẩu trong link hoặc trong file này.

`v0` là model gốc trong `pretrained/`. Đổi vị trí bằng biến `M26_MODELS_DIR` trong `.env`.
