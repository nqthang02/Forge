# experiments/ – thí nghiệm Baseline vs Pilot

```
experiments/
├── runs/            ← log thô mỗi lần chạy (KHÔNG commit): export CVAT, log sự kiện
└── results/         ← bảng số liệu cuối cùng (commit): metrics_<batch>.csv, biểu đồ
```

Mỗi lần chạy thí nghiệm, ghi lại trong `results/`:
- batch, số ảnh, model version, danh sách annotator;
- mIoU, clicks/object, thời gian/ảnh cho **Baseline** và **Pilot**;
- ghi chú bất thường (ảnh bỏ dở, lỗi CVAT…).
