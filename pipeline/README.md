# Pipeline – AI pipeline

Phụ trách: **Pipeline**. Chỉ người phụ trách Pipeline sửa thư mục này.

## Cấu trúc (bám theo sơ đồ quy trình)

```
pipeline/
├── m26pipeline/                 ← package Python (Backend import từ đây)
│   ├── __init__.py          ← API công khai: 11 hàm
│   ├── types.py             ← kiểu dữ liệu dùng chung với Backend
│   ├── config.py            ← đường dẫn data/, models/
│   ├── data/                ← GĐ 0 + GĐ 1
│   │   ├── bdd100k.py       ·  chuyển nhãn BDD100K → COCO
│   │   ├── split.py         ·  chia experiment / gold_calib / gold_report / train
│   │   └── validate.py      ·  Data Validation ✅
│   ├── detection/           ← GĐ 2
│   │   ├── detect.py        ·  YOLO-World
│   │   └── qc_boxes.py      ·  Cổng B
│   ├── segmentation/
│   │   └── segment.py       ·  SAM2
│   ├── qc/
│   │   └── qc_masks.py      ·  Cổng C → Đỏ / Vàng / Xanh
│   ├── export/              ← GĐ 3
│   │   ├── coco.py          ·  xuất COCO cho CVAT
│   │   └── overlay.py       ·  ảnh có mask cho web
│   ├── metrics/             ← GĐ 4 (đo Baseline vs Pilot)
│   │   ├── miou.py
│   │   └── cvat_logs.py     ·  clicks, thời gian
│   ├── training/            ← GĐ 5
│   │   ├── finetune.py
│   │   └── evaluate.py      ·  đánh giá trên tập test vàng
│   └── utils/
│       └── rle.py           ·  mã hóa mask COCO RLE
├── scripts/                 ← chạy từng phần bằng dòng lệnh (p1 … p5)
├── configs/default.yaml     ← ngưỡng, tên model, số ảnh
├── notebooks/               ← thử nghiệm, phân tích
├── tests/
├── pyproject.toml
└── CHANGELOG.md             ← ghi mỗi lần đổi hợp đồng với Backend
```

## Kế hoạch 5 phần

| Phần | Ngày | Việc | Hàm / script | Trạng thái |
|---|---|---|---|---|
| **1. Dữ liệu** | 1 | 1.1 Cài môi trường · 1.2 BDD100K → COCO · 1.3 Chia dữ liệu · 1.4 Kiểm tra ảnh | `bdd100k_to_coco`, `make_splits`, `validate_images` · `p1_prepare_data.py` | 1.4 ✅ |
| **2. AI tạo nhãn** | 2 | 2.1 YOLO-World · 2.2 Cổng B · 2.3 SAM2 · 2.4 Chạy thử 20 ảnh | `detect`, `qc_boxes`, `segment` · `p2_run_pipeline.py` | ⏳ |
| **3. Lên CVAT** | 3 | 3.1 Xuất COCO · 3.2 Import CVAT · 3.3 Task Baseline · 3.4 Overlay | `to_coco`, `render_overlay` · `p3_export_cvat.py` | ⏳ |
| **4. Đo lường** ★ | 4 | 4.1 mIoU · 4.2 Log CVAT · 4.3 Thử 5+5 ảnh | `compute_miou`, `parse_cvat_logs` · `p4_measure.py` | ⏳ |
| **5. QC + model** | 5 | 5.1 Cổng C · 5.2 Hiệu chỉnh ngưỡng · 5.3 Fine-tune · 5.4 Test vàng | `qc_masks`, `finetune`, `evaluate_gold` · `p5_qc_and_train.py` | ⏳ |

**Mốc an toàn:** xong Phần 4 là đủ 3 chỉ số đề yêu cầu.

## Cài đặt

```bash
cd pipeline
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"        # Phần 1
pip install -e ".[ai,dev]"     # từ Phần 2 (chạy được trên CPU, chậm hơn)
pytest
```

## Chạy ở đâu (máy local không có GPU NVIDIA)

| Việc | Nơi chạy | Ghi chú |
|---|---|---|
| Phần 1, 3, 4 (dữ liệu, xuất COCO, đo lường) | **Máy local (CPU)** | Không cần GPU |
| Phần 2 trên 50–100 ảnh thí nghiệm | Máy local (CPU) | YOLO-World s + SAM2 tiny, vài giây mỗi ảnh |
| Phần 2 trên nhiều ảnh, Phần 5 fine-tune | **Kaggle Notebook (GPU miễn phí)** | Đổi `runtime.device: cuda` |

## Báo cho Backend

Mỗi khi xong một phần hoặc đổi `types.py`: cập nhật `CHANGELOG.md`, bảng trạng thái ở trên,
rồi nhắn nhóm Backend những hàm nào đã dùng được.
