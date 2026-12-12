# Nhật ký phiên 06–07/12 (đêm): chốt sơ đồ "fine-tune ở 3 điểm", chạy vòng trên Kaggle

## 1. Quyết định đã chốt
1. **Sơ đồ chốt mới (07/12): "Quy trình M26 thêm fine-tune ở 3 điểm, gộp 5 ô"**. Thay sơ đồ 06/12. Mô tả đầy đủ: SRS 4.0 mục 4.1.
   - 3 điểm mới: Fine-tune v1 ở GĐ0 (YOLO-World + **decoder SAM2**, seed GT, box nhiễu ±5–10%) · Khởi động QC từ seed
     (IoU < 0,7 = sai) · Học lại sau batch (YOLO-World + SAM2 + QC, chỉ nhãn người xác nhận: Đỏ, Vàng, mẫu kiểm tra).
   - 5 chỗ gộp: Tạo batch + kiểm tra · YOLO-World v1 (ngưỡng thấp + lọc box nhỏ) · một kho GT chia seed / pool / test vàng
     · Học lại sau batch · Cài CVAT + Nuclio (deploy SAM2 v1, log).
   - Vòng phản hồi: QC mới → Cổng C; v2 chỉ khi tốt hơn trên test vàng; vòng tiếp ưu tiên ảnh khó.
2. **Kho GT:** seed = `train.txt` (1.500) · pool = `pool.txt` (1.476, ảnh 10K-train có box 100K + mask) ·
   test vàng = `gold_calib` + `gold_report` (200, chỉ đánh giá). `experiment` (50) giữ cho thí nghiệm người.
3. **Một vòng = trọn GĐ1 → GĐ4.** Anh giao em chạy 3–4 vòng (GĐ3 do em làm = mô phỏng bằng GT BDD100K) để giảm Đỏ/Vàng,
   sau đó anh mới QC bằng người thật. Baseline hoãn đến cuối (gán vài ảnh lấy số báo cáo).
4. **Đánh giá theo cả quá trình**, không ép mỗi vòng mIoU tổng phải tăng: thẻ điểm test vàng (mIoU tổng, mIoU lớp khó,
   số lớp bắt được, SAM2 oracle). Nhận model mới khi không sụt quá 0,02 tổng VÀ (tổng tăng HOẶC ca khó tốt hơn).
5. **Train trên Kaggle GPU (T4) mặc định**, không train trên máy anh. Sao lưu sau mỗi giai đoạn; lỗi thì tự sửa, chạy tiếp.
6. Ngưỡng Đỏ/Xanh lấy từ seed (phân vị 30/70 điểm ảnh cross-validation), **giữ cố định** qua các vòng để thấy Đỏ/Vàng giảm thật.

## 2. Cài đặt
- `pipeline/scripts/p6_rounds.py` (`prepare`, `run --rounds N --epochs 30 --sam-epochs 2 [--resume]`).
- `pipeline/m26pipeline/training/sam_finetune.py` (decoder SAM2); `segment(..., sam_version)` (hợp đồng 1.2.0).
- Kaggle: dataset riêng tư `mrquocthang9112/m26-data` (ảnh seed + gold_report + model gốc), `mrquocthang9112/m26-rounds`
  (ảnh pool + gold_calib + GT + code mới nhất, đóng gói bằng `data/kaggle/build_rounds_zip.py`); notebook
  `mrquocthang9112/m26-rounds-run` (đẩy từ `data/kaggle/kernel_rounds/`). Token: `~/.kaggle/access_token` (không commit).
- Khôi phục: `data/kaggle/resume.sh` (tải output → dataset `m26-ckpt` → đẩy lại notebook; notebook tự `--resume`).
- Colab Pro: `pipeline/notebooks/rounds_colab.ipynb` – cần bấm Run all 1 lần (Colab không có API chạy từ xa); sao lưu ở
  Google Drive `MyDrive/m26_rounds`, đẩy `m26-ckpt` lên Kaggle sau mỗi vòng.

## 3. Đề xuất đã bị gạt (đừng đề xuất lại)
- Mỗi vòng chia lại ngưỡng theo phân vị (làm tỉ lệ Đỏ luôn ≈ 30%, không thấy giảm).
- Cổng nhận model chỉ theo mIoU tổng.
- Train trên máy local CPU.
- Tự động hóa Colab bằng bot đăng nhập Google.

## 4. Lưu ý trung thực cho báo cáo
- GĐ3 mô phỏng: không có thời gian/click; chỉ khối lượng (ảnh, object phải sửa). Số thời gian/click lấy khi QC người thật.
- GT là "vùng liền nhau" từ semantic seg_maps: mIoU chính xác; nhãn đúng/sai theo object là xấp xỉ khi hai vật chạm nhau.
- Khởi động QC chạy v1 trên chính seed (v1 đã học seed) → tỉ lệ lỗi trên seed thấp hơn thực tế; QC học thêm từ phản hồi các vòng.
- Vòng ≥ 2 batch ưu tiên ảnh khó → tỉ lệ Đỏ trong batch cao là chủ ý; chỉ số giảm Đỏ/Vàng đọc trên **test vàng**.

## 5. Còn chờ
- Kết quả chạy Kaggle (`experiments/results/rounds/`: `round_*.json`, `summary.json`; model ở `ckpt/models`).
- ✅ Sơ đồ mới đã ở `docs/02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf`; bản 06/12 → `docs/diagrams/nhap/M26_quy_trinh_chot_2026-12-06.*`.
- Cài CVAT + Nuclio deploy SAM2 v1 (admin CVAT).
- Commit + PR các thay đổi (nhánh `nop/...`, commit ngắn, không nhắc Claude).

## 6. Kết quả chạy Colab + quyết định sau vòng 2 (07/12 sáng)
- Vòng 1 (Colab T4/L4): v0 0,529 → v1 0,614 → v2 0,629 mIoU test vàng; SAM2 oracle 0,822 → 0,871.
- Vòng 2 (ưu tiên lớp khó 60%): v3 tổng 0,616, lớp khó 0,157 (cao nhất; rider 0,057 → 0,168), car 0,849 → 0,826,
  motorcycle sụt dần 0,318 → 0,191 (cần kiểm tra riêng). Kết quả: `experiments/results/rounds/vong_N/`.
- Anh yêu cầu train "chắc chắn học được, không hên xui" nhưng giữ đúng quy trình → từ vòng 3: học tiếp từ model đang
  dùng (vẫn học lại toàn bộ dữ liệu), batch 50/50, luật nhận model có kiểm chứng nhiễu (bootstrap). CHANGELOG 0.7.2.
- Colab: anh tự chạy `pipeline/notebooks/colab_1_vong.ipynb`; Kaggle chỉ là kho dữ liệu + code; mỗi vòng tự lưu
  `MyDrive/m26_rounds/VongN/`. Bỏ cơ chế Kaggle điều phiên Colab (đừng đề xuất lại).

## 7. Tối 07/12: train thêm trước khi chuyển sang test thật (CHANGELOG 0.7.3)
- Kết quả 5 vòng: v0 0,529 → **v4 0,6455** (bộ tốt nhất: v4 + sam_v4 + qc-6). v5 bị loại (sụt thật), v6 bị loại (nhiễu). Pool hết.
- 750 ảnh val chưa dùng **không có** rider/xe đạp/xe máy/tàu nên không làm test lớp khó từ val được → lấy từ 4.024 ảnh
  10K-train chưa dùng: 160 ảnh = **test lớp khó** (chỉ chấm), 3.864 ảnh nối vào pool (box = khung bao mask GT).
- YOLO-World train ở ảnh 960 (`IMGSZ` trong notebook); model cũ tự chạy 640 (ultralytics lưu imgsz trong `.pt`).
- Anh chạy `colab_1_vong.ipynb` với `ROUNDS = 7` (vòng 6, 7). Ngày 8–12/12 dùng để test thật (Baseline vs Pilot trên CVAT).
