# data/ – dữ liệu (KHÔNG commit, trừ danh sách split)

```
data/
├── raw/bdd100k/     ← BDD100K tải về, giữ nguyên, không sửa                  (không commit)
│   ├── images/10k/{train,val}
│   └── labels/        nhãn instance segmentation gốc
├── processed/       ← nhãn đã chuyển sang COCO (gt_coco_*.json)            (không commit, tự sinh lại)
├── splits/          ← danh sách ảnh cố định                               ✅ COMMIT
│                      experiment.txt · gold_calib.txt + gold_report.txt (test vàng, chỉ đánh giá) · train.txt (seed) · pool.txt (kho ảnh cho các vòng) · roundN.txt
├── outputs/         ← kết quả sinh ra (không commit)
│   ├── <batch_id>/overlay/<tên ảnh>.png   Backend (khi chạy AI)
│   ├── <batch_id>/coco/<kind>.json        Backend (khi đẩy lên CVAT)
│   └── scripts/<p2|p3…>/                  script Pipeline (không đụng thư mục của Backend)
└── cvat_exports/<batch_id>/<kind>/  ← file export + log từ CVAT (Backend lưu, không commit)
```

## Thành viên mới lấy dữ liệu thế nào
1. Tải BDD100K **10K Images** + **Instance Segmentation labels** từ bdd-data.berkeley.edu, giải nén vào `data/raw/bdd100k/`.
2. Chạy `pipeline/scripts/p1_prepare_data.py` để sinh `processed/`. Danh sách split **đã có sẵn trong repo**, không chia lại.
3. Chỉ cần thử nhanh (Backend/Frontend): xin Pipeline **gói 10 ảnh mẫu** (gửi ngoài repo).

Đổi vị trí thư mục bằng biến `M26_DATA_DIR` trong `.env`.
