# Tổng kết 12 vòng (sơ đồ chốt 07/12) – test vàng 200 ảnh, chỉ chấm

Model **ACTIVE MẶC ĐỊNH** (đã cài trên web + pipeline): **`v13` Gói A (`YOLO26-X · 25ep @ 1280`, suy luận tối ưu `imgsz=960` + 8 ngưỡng `conf`) + `sam_v13` (`SAM2.1-S` 3ep) + `qc-13` (6 đặc trưng)** (`Vong12_v13/`, giữ nguyên toàn bộ backup `v12` và `YOLO-World`). Ngưỡng Cổng C cố định từ seed (`qc-13`): Đỏ < `0.4561`, Xanh ≥ `0.5996`.

| Vòng | Ứng viên | mIoU | Lớp khó | Lớp khó (test lớp khó 160 ảnh) | SAM2 oracle | Nhận? | Test vàng: cần người | Đỏ | Xanh | mIoU Đỏ/Xanh | Ảnh xấu thật |
|---|---|---|---|---|---|---|---|---|---|---|---|
| – | v0 (gốc) | 0.529 | 0.125 | – | 0.822 | – | – | – | – | – | – |
| 0 | v1 | 0.614 | 0.152 | – | 0.871 | ✅ | 55.5% | 19.5% | 44.5% | 0.51/0.66 | 43.5% |
| 1 | v2 | 0.629 | 0.132 | – | 0.869 | ✅ | 54.5% | 22.0% | 45.5% | 0.51/0.68 | 40.0% |
| 2 | v3 | 0.616 | 0.157 | – | 0.869 | ✅ | 57.5% | 17.0% | 42.5% | 0.49/0.67 | 42.0% |
| 3 | v4 | 0.645 | 0.189 | 0.202 | 0.874 | ✅ | 45.5% | 11.5% | 54.5% | 0.50/0.70 | 39.0% |
| 4 | v5 | 0.588 | 0.166 | – | 0.870 | ❌ | 47.5% | 12.0% | 52.5% | 0.49/0.70 | 39.0% |
| 5 | v6 | 0.636 | 0.213 | – | 0.875 | ❌ | 49.0% | 14.0% | 51.0% | 0.49/0.71 | 39.0% |
| 6 | v7 | 0.646 | 0.205 | 0.205 | 0.872 | ❌ | 49.0% | 13.0% | 51.0% | 0.49/0.71 | 39.0% |
| 7 | v8 | 0.658 | 0.213 | 0.244 | 0.875 | ✅ | 48.5% | 13.5% | 51.5% | 0.56/0.73 | 33.5% |
| 8 (BDD+IDD) | **v9** | 0.647 | **0.273** | 0.233 | 0.877 | ✅ | 53.0% | 18.5% | 47.0% | 0.58/0.71 | 39.0% |
| 9 (IDD đợt 2) | v10 | 0.643 | 0.226 | 0.242 | 0.8774 | ❌ | **45.5%** | 13.5% | **54.5%** | 0.53/0.71 | 39.0% |
| 10 (BDD khó 600) | v11 | 0.641 | 0.255 | 0.257 | 0.8777 | ❌* | 45.5% | 13.5% | 54.5% | 0.53/0.71 | 39.0% |
| 11a (YOLO26-L · 18ep) | v12 (18ep) | **0.679** | **0.287** | **0.281** | 0.8777 | ✅ | **31.5%** | 9.0% | **68.5%** | 0.57/0.70 | 32.5% |
| 11b (YOLO26-L · 40ep) | v12 (40ep) | 0.667 | 0.273 | 0.274 | **0.8787** | ✅ | 32.0% | **4.5%** | 68.0% | 0.48/0.71 | 32.5% |
| 12 (Gói A · YOLO26-X + SAM2.1-S) | **v13 (Gói A)** | **0.688** | **0.293** | 0.265 | 0.8779 | ✅ | **30.5%** | 5.0% | **69.5%** | **0.50/0.72** | **31.0%** |

Cột 'Test vàng' = model ĐANG DÙNG sau vòng + QC của vòng đó. Vòng 1–2 học lại từ v0 (30 epoch); vòng ≥ 3 học tiếp từ model
đang dùng (15 epoch), batch 50/50, nhận model có kiểm chứng nhiễu (bootstrap 90%). GĐ3 mô phỏng bằng GT BDD100K.
Lớp hiếm trên test vàng rất ít mẫu (rider 5 ảnh, motorcycle 7, bicycle 7, train 3) → số theo lớp này dao động mạnh.

Từ vòng 6 (07/12 tối): pool +3.864 ảnh, YOLO-World train ảnh 960, thêm **test lớp khó** 160 ảnh (chỉ chấm). v7: mọi chênh
lệch trong mức nhiễu → không nhận. **v8 được nhận**: lớp khó trên test lớp khó +0,041 (khoảng tin cậy 90% [+0,019; +0,063]),
bicycle +0,092 và rider +0,046 tốt hơn thật; pedestrian +0,044 tốt hơn thật trên test vàng; không chỉ số nào kém đi thật.
v0 → v8: mIoU 0,529 → 0,658 (+24%).

## Vòng 8 (08/12): thêm IDD (đường phố Ấn Độ, đông xe máy) – Colab T4 ≈ 120 phút
Batch = 3.000 ảnh IDD train (60% ca khó ≥ 3 xe hai bánh/người lái), pool BDD 3.500 ảnh đã học giữ nguyên; thêm **test IDD**
300 ảnh từ IDD val (chỉ chấm). Luật nhận vòng IDD: test vàng BDD không kém đi thật VÀ test IDD tốt hơn thật.

- GĐ2 trên batch IDD (v8): Đỏ 21% / Vàng 39% / Xanh 40%, mIoU 0,32 / 0,37 / 0,40 – v8 yếu rõ trên miền mới.
- Cổng D: mẫu Xanh sai 52,8% → **báo động, duyệt hết Xanh** (quy trình chặn đúng). 3.000 ảnh được người xác nhận.
- **v9 được nhận**:

| Chỉ số | v8 | v9 | Chênh (CI 90%) |
|---|---|---|---|
| Test IDD mIoU | 0.400 | **0.529** | +0.129 [+0.114; +0.144] |
| Test IDD lớp khó | 0.211 | **0.321** | tốt hơn thật |
| Test vàng BDD mIoU | 0.658 | 0.647 | −0.010 [−0.032; +0.013] – trong nhiễu |
| Test vàng BDD lớp khó | 0.213 | **0.273** | +0.061 [+0.009; +0.119] |
| Test lớp khó 160 ảnh | 0.244 | 0.233 | −0.011 [−0.035; +0.013] – trong nhiễu |

Theo lớp: rider IDD 0,27 → 0,45, motorcycle IDD 0,26 → 0,46, rider BDD 0,15 → 0,35. Car BDD −0,014 (kém đi thật nhưng nhỏ,
dưới ngưỡng 0,05/lớp) → theo dõi vòng sau. QC-9 AUC 0,858; Cổng C trên test IDD: Đỏ 0,47 < Vàng 0,54 < Xanh 0,63 (đúng thứ tự).
v0 → v9: test vàng BDD 0,529 → 0,647; test IDD 0,381 → 0,529.

## Vòng 9 (09/12): IDD đợt 2 (+2.000 ảnh mới, tổng train 8.492 ảnh) – Colab ≈ 160 phút
Batch = 2.000 ảnh IDD train mới (không trùng đợt 1; 60% ca khó xe hai bánh, 40% ưu tiên ≥ 3 ô tô), học tiếp từ v9 (`warm-epochs 30`, `patience 10`, `sam-epochs 3`, `batch 16`, `imgsz 960`). Cả 2.000 ảnh được xác nhận (Cổng D báo động mẫu Xanh sai 44,6% → duyệt hết Xanh).

- **v10 KHÔNG được nhận** do `hard_miou` trên test vàng BDD giảm (`0,273 → 0,226`, CI 90% `[-0,097; -0,009]`, chỉ 5 ảnh rider / 7 motorcycle / 7 bicycle), dù các tập đo lớn hơn đều cải thiện rõ:

| Chỉ số | v9 | v10 | Chênh (CI 90%) |
|---|---|---|---|
| Test IDD (300 ảnh) mIoU | 0.529 | **0.574** | +0.045 [+0.033; +0.056] – tốt hơn thật |
| Test IDD (300 ảnh) lớp khó | 0.321 | **0.351** | +0.030 [+0.017; +0.043] – tốt hơn thật |
| Test lớp khó BDD (160 ảnh) | 0.233 | **0.242** | +0.009 [−0.012; +0.032] (motorcycle +0.056 thật) |
| Test vàng BDD mIoU | 0.647 | 0.643 | −0.005 [−0.030; +0.018] – trong nhiễu |
| Test vàng BDD `car` | 0.840 | **0.854** | +0.014 (hồi phục hoàn toàn về đỉnh v8) |
| Test vàng BDD lớp khó | **0.273** | 0.226 | −0.047 [−0.097; −0.009] – bị cổng chặn |

- **QC-10 được nhận** (133.680 object, AUC CV 0,858): ghép với v9 giúp tỷ lệ cần người trên test vàng BDD giảm **53,0% → 45,5%** (Đỏ 13,5% mIoU 0,533 < Vàng 32,0% mIoU 0,585 < Xanh 54,5% mIoU 0,712); trên test IDD: Đỏ 0,450 < Vàng 0,544 < Xanh 0,632.
- **Kế hoạch Vòng 10:** quay lại pool BDD lấy 600 ảnh khó (cân bằng ~4.092 BDD + 5.000 IDD ≈ 9.092 ảnh) để giữ IDD ~0,57+ và kéo lớp khó BDD vượt cổng `accept_boot`.

## Vòng 10 (09/12): cân bằng lại BDD + IDD (+600 ảnh BDD khó, tổng train 9.092 ảnh) – Colab ≈ 286 phút
Quay lại pool BDD (còn 3.264 ảnh), quét 1.200 ảnh chọn **600 ảnh BDD khó** (300 ảnh có lớp khó + 300 ảnh điểm QC thấp nhất), 6 ảnh mờ bị Cổng A loại. Cả 600 ảnh được xác nhận (Cổng D báo động mẫu Xanh sai 82,8% → duyệt hết Xanh). Tổng train = **9.092 ảnh** (4.092 BDD + 5.000 IDD).

- **`v11` đạt kỷ lục cao nhất mọi vòng trên toàn bộ các tập đo cỡ mẫu lớn** (gộp 500 ảnh BDD+IDD: **60,1%** mIoU vs v0 44,0%; gộp 660 ảnh gồm cả `gold_hard`: **57,2%** vs v0 42,6%):

| Chỉ số | v9 | v11 | Chênh (CI 90%) |
|---|---|---|---|
| Test IDD (300 ảnh) mIoU | 0.5294 | **0.5750** | +0.0456 [+0.0346; +0.0560] – tốt hơn thật |
| Test IDD (300 ảnh) lớp khó | 0.3213 | **0.3615** | +0.0402 [+0.0189; +0.0626] – tốt hơn thật |
| Test lớp khó BDD (160 ảnh) | 0.2328 | **0.2569** | +0.0241 [+0.0041; +0.0468] – tốt hơn thật (moto +0.071, rider +0.040 trên 72 ảnh) |
| Test vàng BDD mIoU | 0.6474 | 0.6407 | −0.0067 [−0.0335; +0.0178] – trong nhiễu |
| Test vàng BDD lớp khó | 0.2733 | 0.2546 | −0.0187 [−0.0808; +0.0415] – trong nhiễu (`bicycle` 0.211 → 0.386) |
| SAM2 oracle | 0.8772 | **0.8777** | cao nhất mọi vòng |

- **\*Ghi chú cổng `accept_boot`:** `v11` bị cổng tự động từ chối duy nhất vì lớp `rider` trên **5 ảnh** của test vàng BDD (`-0,155`, CI `[-0,381; -0,007]`), trong khi trên **72 ảnh `rider` ở `gold_hard`** và **300 ảnh IDD** thì `rider` đều tăng thật `+0,040` đến `+0,046`. **QC-11 được nhận** (142.814 object, AUC CV `0,8576`).
- **Bước tiếp theo (`v12`):** đường cong 10 vòng cho thấy `yolov8s-worldv2` (13M) đã chạm trần ~64% BDD / 57,5% IDD → chốt nhánh nâng cấp ô Detector sang **`yolo26l.pt` (`v12` + `sam_v12` + `qc-12`)** trên trọn 9.092 ảnh (`p6_v12_yolo26.py`, giữ nguyên 100% backup YOLO-World).

## Vòng 11 (10/12): Nâng cấp Detector `YOLO26-L` trên trọn 9.092 ảnh BDD+IDD (`Vong11_18e/` & `Vong11_40e/`)
Thay thế đúng ô Detector từ `yolov8s-worldv2` (13M) sang **`yolo26l.pt`** (26.2M, NMS-free), giữ nguyên 100% khung 3 model (`Detector → SAM2 → QC`) và 4 Cổng A/B/C/D. Cả 2 mốc 18 epoch (tái dùng `sam_v11`) và 40 epoch (+22ep warm-start `lr0=0.0004`, +2ep `sam_v12`, học lại `qc-12`) đều **NHẬN ✅** trước cả `v11` lẫn `v9`:

| Model | BDD vàng 200 | BDD lớp khó | Lớp khó 160 (`hard_set`) | IDD 300 mIoU | IDD lớp khó | SAM2 oracle | Gộp 500 (BDD+IDD) | Cổng C IDD (cần người) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v0 (YOLOv8s-World gốc) | 0.5286 | 0.1250 | 0.1924 | 0.3808 | 0.2052 | 0.8218 | 0.4399 | – |
| v9 (Vòng 8 – YOLO-World) | 0.6474 | 0.2733 | 0.2328 | 0.5294 | 0.3213 | 0.8772 | 0.5766 | – |
| v11 (Vòng 10 – YOLO-World) | 0.6407 | 0.2546 | 0.2569 | 0.5750 | 0.3615 | 0.8777 | 0.6013 | ~75.0% |
| v12 (YOLO26-L · 18ep) | **0.6793** | **0.2865** | **0.2813** | 0.5921 | 0.3967 | 0.8777 | 0.6270 | 75.0% |
| **v12 (YOLO26-L · 40ep + sam_v12)** | 0.6667 | 0.2732 | 0.2740 | **0.6043** | **0.3969** | **0.8787** | **0.6293** | **69.0%** |

- **Chốt active mặc định (`gold_v0_v1.json`):** chọn **`v12 (40ep) + sam_v12 + qc-12`** vì đạt kỷ lục cao nhất trên **IDD 300 (lần đầu vượt mốc 60,43% — giống đường phố Việt Nam nhất)**, **Gộp 500 (62,93%, +18,94% so với v0)**, **SAM2 oracle (87,87%)**, và giảm tỷ lệ cần người trên IDD xuống **69,0%** (Đỏ 33,0% mIoU `0.5393` < Vàng 36,0% `0.6176` < Xanh 31,0% `0.6580`; BDD Đỏ 4,5% `0.4819` < Vàng 27,5% `0.5876` < Xanh 68,0% `0.7109`, cần người **32,0%**).
- **Chính thức ngưng train trên BDD/IDD** (đã chạm trần ~63% gộp 500); giữ cả bản 18ep trên Drive để chấm đối chứng trực tiếp khi nhóm hoàn thành bộ 200 ảnh Việt Nam.

## Vòng 12 (12/12): Gói A – `v13 (YOLO26-X @ 1280 + SAM2.1-S 3ep + 8-conf + QC-13 6 đặc trưng)` (`Vong12_v13/`)
Nâng cấp trọn bộ Gói A trên đúng 9.092 ảnh BDD+IDD (0 rò test), giữ nguyên backup `v12` và `v0..v11`. Vượt cổng kiểm định **Bootstrap 90% CI (`NHẬN ✅`)** trước `v12 (40ep)` (`idd_miou +0.0138 [+0.0043; +0.0240]`, BDD vàng `+0.0209`, lớp khó BDD `+0.0202`, `hardset_rider +0.0564` thật):

- **BDD vàng 200:** **`0.6876`** (lớp khó **`0.2933`**) · **IDD 300:** **`0.6181`** (`0.6184` ở `imgsz=960`, lớp khó **`0.4018`**) · **Gộp 500:** **`0.6459`** (**+20.60%** vs `v0`, **+1.66%** vs `v12`).
- **Kiểm chứng trên 150 ảnh Test Vàng Đường Phố Việt Nam (0 ảnh VN trong train · đã sửa lỗi `iscrowd` CVAT):**
  - `v12 @ 640 (cũ)`: `0.5053` (lớp khó `0.3229`, SAM oracle `0.8502`).
  - `v12 @ 960`: `0.5426` (+3.73%) → `v12 @ 960 + 8-conf`: `0.5619` (+5.66%, lớp khó `0.3542`).
  - **`v13 @ 960 + 8-conf`:** **`0.5623`** · lớp khó **`0.3768`** (`motorcycle 0.6639`, `rider 0.6632`, `car 0.7652`, `bus 0.5577`, `bicycle 0.2133`) · SAM2.1-S oracle **`0.8520`** (`0.29s/ảnh` GPU; thắng cả `v13 @ 1280` `0.5565` do `1280` bắt quá nhạy vật quá xa mà annotator không gán).
- **Cổng C `qc-13` (6 đặc trưng: `+class_id` OneHot + `neighbor_iou`, AUC CV `0.8504`, 38.427 object, ngưỡng seed 30/70 `0.4561 / 0.5996`):**
  - BDD: Đỏ `5.0%` (`0.4955`) < Vàng `25.5%` (`0.6468`) < Xanh `69.5%` (`0.7164`) · cần người **`30.5%`**.
  - IDD: Đỏ `37.7%` (`0.5637`) < Vàng `37.0%` (`0.6429`) < Xanh `25.3%` (`0.6628`) · cần người `74.7%`.
  - VN 150 (zero-shot): Đỏ `35.3%` (`0.5632`), Vàng `30.7%` (`0.5370`), Xanh `34.0%` (`0.5674`) · cần người `66.0%`.
- **Chốt mặc định toàn hệ thống:** `v13.pt` + `sam_v13/sam2.1_s.pt` + `qc-13.joblib` + `imgsz=960` + 8 ngưỡng `conf` (`default.yaml`, `gold_v0_v1.json`, `qc_by_risk.json`).
