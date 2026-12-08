# experiments/ – số liệu thí nghiệm (Pipeline giữ)

```
experiments/
├── runs/            ← file tạm khi phân tích (KHÔNG commit)
└── results/         ← số liệu cuối cùng (COMMIT) – Backend trả qua GET /experiments/{name}
    ├── compare_<batch>.json     Baseline vs Pilot (FR-C14)
    ├── qc_by_risk.json          mIoU mask AI theo Đỏ/Vàng/Xanh (batch thí nghiệm; qc_by_risk_gold_report.json = kiểm chứng trên test vàng phần báo cáo)
    ├── effort_curve.json        đường công sức – sai sót (rule vs learned)
    ├── oracle_box.json          SAM2 với box GT
    ├── gold_v0_v1.json          v0 vs v1 trên gold_report
    ├── qc_calibration.json      ngưỡng + AUC của model chấm nhãn
    ├── feedback_<batch>.jsonl   kho phản hồi (AI vs nhãn cuối)
    └── notes_<batch>.md         ghi chú bất thường khi làm thí nghiệm
```

Định dạng từng file: **SRS mục 5.4**. Mọi file JSON có `generated_at` và `model_version`.
File export và log thô từ CVAT **không** để ở đây mà ở `data/cvat_exports/<batch_id>/` (không commit).
