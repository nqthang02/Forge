# Nhật ký phiên 2026-12-10 – Hoàn tất `v12 (YOLO26-L)` & Đặt làm mặc định toàn hệ thống

## 1. Kết quả Vòng 11: nâng cấp Detector sang `YOLO26-L` (`v12 + sam_v12 + qc-12`)
Chạy trên Colab GPU trên trọn **9.092 ảnh** đã xác nhận (4.092 BDD + 5.000 IDD), giữ nguyên 100% khung 3 model (`Detector → SAM2 → QC`) và toàn bộ backup YOLO-World (`Vong10/`).

- **Mốc 18 epoch (`experiments/results/rounds/Vong11_18e/`):** tái dùng `sam_v11`, học lại `qc-12` (AUC CV `0.8576`). **NHẬN ✅** vs cả `v11` và `v9`:
  - BDD vàng 200: **0.6793** (lớp khó 0.2865) · `hard_set` 160: **0.2813** · IDD 300: **0.5921** (lớp khó 0.3967) · Gộp 500: **0.6270**.
- **Mốc 40 epoch (`experiments/results/rounds/Vong11_40e/`):** warm-start +22ep (`lr0=0.0004`, cosine LR, `imgsz=960`, `batch=16`) + 2ep `sam_v12` + học lại `qc-12` (AUC CV `0.8571`, 141.356 object). **NHẬN ✅** vs cả `v11` và `v9`:
  - BDD vàng 200: **0.6667** (lớp khó 0.2732) · `hard_set` 160: **0.2740** · IDD 300: **0.6043** (lớp khó **0.3969**) · SAM2 oracle: **0.8787** · Gộp 500: **0.6293** (+18,94% so với `v0`).
  - Cổng C (ngưỡng cố định từ seed): BDD Đỏ 4,5% (`0.4819`) < Vàng 27,5% (`0.5876`) < Xanh 68,0% (`0.7109`, cần người **32,0%**); IDD Đỏ 33,0% (`0.5393`) < Vàng 36,0% (`0.6176`) < Xanh 31,0% (`0.6580`, cần người **69,0%**).

## 2. Đặt `v12 + sam_v12 + qc-12` làm bộ model mặc định khi test
- Đặt 3 file trọng số trên máy local (không commit):
  - `models/finetuned/v12.pt` (YOLO26-L 40ep)
  - `models/finetuned/sam_v12/sam2.1_t.pt` (SAM2.1-t decoder fine-tune)
  - `models/qc/qc-12.joblib` (Learned QC)
- Cập nhật nguồn chân lý **`experiments/results/gold_v0_v1.json`** (`active: "v12"`, `active_sam: "sam_v12"`, `active_qc: "qc-12"`) và **`experiments/results/qc_by_risk.json`** (`v12 + qc-12`) để Backend (`models_seed.py` → bảng `model_versions` → mọi batch mới) và Frontend (`ModelsPage.tsx`) tự dùng mặc định.
- Thêm helper `m26pipeline.config.active_models()` đọc từ `gold_v0_v1.json` và gắn làm mặc định cho toàn bộ script chạy/test pipeline:
  - `pipeline/scripts/p2_run_pipeline.py` (đồng thời sửa gọi `segment(..., sam_version=args.model)`)
  - `pipeline/scripts/p3_export_cvat.py` (mặc định `--qc-model qc-12`)
  - `pipeline/scripts/p8_demo_compare.py` (mặc định đối chứng `v0` vs `v12`)
  - `pipeline/scripts/p9_eval_vn.py` (mặc định `--models v0 v12 --qc qc-12`)
- Sửa `frontend/src/pages/ModelsPage.tsx` hiển thị rõ `Detector (YOLO26-L + SAM2)` cho `v12` và lọc bỏ field object lồng nhau (`per_class`, `hard_set`, `idd_set`) khỏi chuỗi chỉ số bảng để không bị `[object Object]`.

## 3. Ghi chú kỹ thuật cần làm tiếp
- **Ngưng train thêm trên BDD/IDD** (đã chạm trần ~63% gộp 500).
- **Lỗi tương thích CVAT Mask (RLE) `"iscrowd": 1`:** Khi kiểm tra file mẫu 50 ảnh Việt Nam (`THAO_instances_default.json`), phát hiện CVAT tự gán `"iscrowd": 1` cho toàn bộ 799/799 mask RLE dù chỉ có 4/799 có `"attributes": {"crowd": true}`. Cần cập nhật `miou.py`, `ai_final.py`, `finetune.py`, `p9_eval_vn.py` ưu tiên đọc `attributes.crowd` trước khi chấm bộ 200 ảnh Việt Nam.
