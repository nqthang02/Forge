# Nhật ký phiên làm việc 2026-12-06 (Claude Code)

Ghi lại **diễn biến, quyết định và lý do** của phiên thứ hai, để phiên sau (kể cả khi mở ở thư mục/repo khác) hiểu đúng ngữ cảnh.
Đọc theo thứ tự: `CLAUDE.md` → `docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md` → nhật ký này → `nhat-ky-phien-2026-12-05.md`.

> **Nhật ký này THAY THẾ một số điểm của nhật ký 05/12:** sơ đồ cũ `.drawio` (đã có sơ đồ chốt mới),
> SQLite/JSON (nay là **PostgreSQL**), 6 API và 2 task CVAT (nay là **13 API, 4 task**). Chỗ nào mâu thuẫn thì theo file này và SRS.

---

## 1. Diễn biến theo thứ tự

| # | Người dùng hỏi / nói | Claude trả lời / làm | Kết quả |
|---|---|---|---|
| 1 | Gửi sơ đồ Archify (`m26-pipeline-v2.html` + PDF), hỏi đã đúng, đủ, sáng tạo, thực tế chưa | Chỉ ra 4 chỗ thiếu: fine-tune chưa có đầu vào, đo lường chưa có GT, GĐ0 thiếu tập thí nghiệm, model v0 chưa nối sang YOLO/SAM2; đề xuất thêm learned QC, kho phản hồi, Grounding DINO | — |
| 2 | "Mô hình càng ngày càng phức tạp" | Thừa nhận các đề xuất làm phức tạp thêm; đề xuất bản gọn khoảng 15 khối + ô "Hướng mở rộng" | — |
| 3 | Hỏi bản gọn có bước train không; "chỉ fine-tune thôi à" | Chỉ 2 chỗ học: **model chấm nhãn** (train mới, hồi quy logistic, CPU) và **fine-tune YOLO-World** (Kaggle). SAM2 không fine-tune: lỗi chủ yếu ở box, `ultralytics` không có lệnh fine-tune SAM2, 8 ngày chỉ cần 1 vòng v0→v1 | Chốt |
| 4 | Gửi `m26-pipeline.html` (bản có Grounding DINO + Learned QC + 3 vòng): "bản này dễ hiểu, dễ tiếp cận" | Đồng ý dùng làm nền; chỉ 3 chỗ phải sửa: **thiếu nhánh Baseline**, "upload R2", fine-tune cả DINO/SAM2 | — |
| 5 | Web có cần R2 không, hay CVAT cũng được | Demo **không cần R2**: overlay PNG trong `data/outputs/`, FastAPI phục vụ file tĩnh. CVAT là nơi gán nhãn, không phải kho ảnh cho web. R2 để mở rộng (CVAT hỗ trợ cloud storage kiểu S3) | Chốt |
| 6 | Chỉ fine-tune YOLO-World có đủ để học tốt hơn không | Phụ thuộc lỗi nằm ở box hay mask → đề xuất **oracle box** (SAM2 + box GT) để quyết định bằng số. Cải thiện SAM2 không cần fine-tune: thêm điểm prompt, multimask, model lớn hơn | Thêm việc 4.4 |
| 7 | "Học ở 2 chỗ này đã đủ wow chưa" | Wow đến từ **bằng chứng**, không từ số model: **đường công sức – sai sót** (rule vs learned QC), 3 con số chính, oracle box. Không thêm model thứ 3. Báo số bằng cross-validation | Thêm việc 5.2b |
| 8 | Gửi bản sửa (`M26_Pipeline_sua_6_cho.pdf`) | Đạt yêu cầu; còn 2 chỗ: "Fine-tune v0" ở GĐ0 → đổi thành **Model v0 = YOLO-World gốc zero-shot**; "test vàng ẩn" ở Cổng D → **mẫu kiểm tra có GT** (tránh rò test vàng vào train) | — |
| 9 | "Quy trình hơi dài, 5 ngày có kịp không" | Không kịp làm hết; kịp phần lõi. Nhiều khối là thao tác tay trên CVAT, không phải code. Nặng nhất: Grounding DINO | — |
| 10 | "**Bỏ tạm Grounding DINO**, khi nào thừa thời gian thì làm" | Cổng B chỉ còn lọc box YOLO-World; learned QC còn 4 đặc trưng (bỏ `disagree`); DINO vào Hướng mở rộng | Chốt |
| 11 | Gửi `M26_Pipeline_BoDino.pdf`; "chốt sơ đồ này, lưu nó vào" | Lưu `docs/02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf/.html` (sửa tiêu đề HTML còn chữ DINO, thêm DINO vào thẻ mở rộng); cập nhật CLAUDE.md §2 §6 §7 §8 và checklist | **Sơ đồ chốt** |
| 12 | Thư mục đã có SRS chưa | Chưa; chỉ có đặc tả cũ (quá phức tạp) và README từng nhóm | — |
| 13 | Quy trình có liên kết CVAT không | Có, 6 điểm (cài SAM2+log, tạo task, import mask, annotator, Cổng D = stage validation, export nhãn+log). Đề xuất **4 task/batch**: `pilot_red/yellow/green` + `baseline` | Chốt |
| 14 | "Mọi thứ đều chạy ngầm hết à" | Không: AI chạy ngầm; tạo task/import/export **tự động được qua `cvat-sdk`**; annotator và người duyệt **phải làm tay**. Chọn: **tự động + luôn có đường làm tay dự phòng** | Chốt |
| 15 | "Sau này model tốt có còn làm tay không" | Giảm dần nhưng **không về 0**: Đỏ ít đi, Xanh nhiều lên; vẫn cần mẫu 5% để bắt lỗi khi dữ liệu thay đổi, và cần nhãn người để học tiếp | — |
| 16 | "Viết SRS chung cho Core, Backend, Frontend; **database dùng PostgreSQL** để làm chung" | Viết `docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md`; sửa `cvat/labels.json` sang kiểu `any` (Baseline cần vẽ polygon), `cvat/README.md` (4 task), `.env.example` (`DATABASE_URL`), CLAUDE.md, `docs/README.md` | **SRS v1.0** |
| 17 | CVAT online cũng cần phiên bản à | Là phiên bản phần mềm của server tự host; `cvat-sdk` phải khớp. Không cần CVAT local | — |
| 18 | "Tự ghi phiên bản CVAT vào SRS" | Gọi `GET https://cvat.edufun.ai/api/server/about` → **v2.76.0**; ghi `cvat-sdk==2.76.0` vào SRS mục 7 | **SRS v1.1** |
| 19 | Chỉ gửi SRS cho Backend/Frontend là đủ chưa | Gần đủ; còn cần repo (SRS trỏ tới `types.py`, `labels.json`…), chốt Postgres chung hay riêng, tài khoản CVAT cho Backend, ảnh mẫu; README cũ của 2 nhóm đang mâu thuẫn SRS | — |
| 20 | "Đã có repo nhưng repo đó viết mẫu lúc đầu; pull về rồi chép những gì đã làm sang" | Kế hoạch: clone vào thư mục riêng → so sánh → chép phần Core/docs → commit nhánh mới. Đang chờ link repo | Đang làm |
| 21 | "Chuyển cả lịch sử chat sang đó, hoặc viết vào file" | Lịch sử chat gắn với đường dẫn thư mục, không chuyển được → viết nhật ký này | — |
| 22 | Gửi link repo nhóm `github.com/NamhocFPT/Labelpilot` | Clone vào `../Labelpilot` (không sửa). Phát hiện đây là dự án khác hẳn: SRS rev 13, 31 FR, 3 tuần, CONSTITUTION, editor SAM2 ONNX trên web, đăng nhập CVAT, hàng đợi khóa, **không** train/fine-tune, Baseline vs Pilot chỉ là "Should" | Dừng, không chép |
| 23 | So với quy trình mình thì repo đó thế nào | Repo tốt hơn về sản phẩm và tổ chức nhóm; kém thực tế (8 ngày), lệch thứ đề chấm. Lỗi kỹ thuật: `decoder.ts` dùng đầu vào kiểu SAM1, thiếu `high_res_feats` của SAM2; editor web làm lại thứ CVAT đã có và làm thí nghiệm không sạch (Pilot web, Baseline CVAT) | – |
| 24 | "Viết thật kỹ SRS xoay quanh tôi; **lấy thư mục này làm repo bài làm**; chưa chuẩn thì tái cấu trúc, chia việc rõ" | Dọn cấu trúc (bản nháp → `docs/diagrams/nhap/`, đặc tả cũ + drawio → `docs/luu-tru/`, xóa cache), viết lại **SRS v2.0**, thêm ngưỡng vào `core/configs/default.yaml`, viết lại README gốc + `docs/README.md` | **SRS v2.0** |

## 2. Quyết định đã chốt trong phiên này
- **Sơ đồ quy trình:** `docs/02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf`. Không thêm khối mới.
- **Model v0 = YOLO-World gốc zero-shot.** Chỉ fine-tune **YOLO-World** (Kaggle), v1 chỉ dùng khi tốt hơn trên **phần báo cáo** của test vàng.
- **Test vàng** chia 2 phần: hiệu chỉnh (train model chấm nhãn) / báo cáo (chỉ đánh giá, không đụng).
- **Learned QC (Cổng C):** hồi quy logistic, 4 đặc trưng `box_mask_iou`, `sam_score`, kích thước, `suspect`; nhãn "sai" = IoU < 0.5 với GT; train 1 lần; báo bằng cross-validation.
- **Cổng D** dùng mẫu kiểm tra có GT, **không** dùng ảnh test vàng.
- **Database: PostgreSQL 16** (docker compose). Chỉ Backend ghi DB; Core không đụng DB, không gọi CVAT.
- **CVAT:** server `cvat.edufun.ai` **v2.76.0** → `cvat-sdk==2.76.0`. 4 task/batch. Nhãn kiểu `any`. Tự động qua API + luôn có đường làm tay.
- **Thí nghiệm:** 50 ảnh chia H1/H2; annotator A: Baseline H1 rồi Pilot H2; annotator B: ngược lại.
- **Thứ tự ưu tiên khi trễ:** bắt buộc (v0, QC kiểm chứng bằng GT, Baseline vs Pilot) → nên có (learned QC, đường công sức, oracle) → nếu kịp (fine-tune v1).

## 3. Những thứ người dùng ĐÃ GẠT ĐI hoặc HOÃN (đừng đề xuất lại)
- **Grounding DINO** (hoãn, nằm ở Hướng mở rộng).
- **Fine-tune SAM2**, fine-tune DINO.
- **R2 / S3** cho bản demo.
- Thêm model học thứ 3, thêm khối mới vào sơ đồ.
- Tự chỉnh ngưỡng QC sau mỗi batch (cận trên Wilson…), kho phản hồi có trọng số theo tỉ lệ lấy mẫu: để Hướng mở rộng.

## 4. Chi tiết lý do từng quyết định

### 4.1 Các phiên bản sơ đồ (file nháp trong `Quy trình/`)
| File | Nội dung | Vấn đề |
|---|---|---|
| `M26_Pipeline_Baseline_vs_Pilot.pdf` + `m26-pipeline-v2.html` | Bản Archify đầu, khoảng 29 khối, GĐ0–GĐ5 | Fine-tune thiếu đầu vào; đo lường thiếu GT; GĐ0 thiếu tập thí nghiệm; v0 không nối sang YOLO/SAM2 |
| `m26-pipeline.html` (Desktop) | Grounding DINO + Learned QC + 3 vòng, 4 cổng A/B/C/D | **Thiếu nhánh Baseline**; "upload R2"; fine-tune cả YOLO-World·DINO·SAM2 |
| `M26_Pipeline_sua_6_cho.pdf` + `m26-pipeline-v3.html` | Đã sửa 6 chỗ: Baseline, log CVAT → Báo cáo, GT BDD100K, bỏ R2, fine-tune chỉ YOLO-World, test vàng chia 2 phần | "Fine-tune v0" ở GĐ0; "test vàng ẩn" ở Cổng D |
| `M26_Pipeline_BoDino.pdf` + `m26-pipeline-NoDino.html` | Bỏ DINO, v0 zero-shot, mẫu kiểm tra có GT | **Bản chốt** → `docs/diagrams/M26_quy_trinh_chot.*` |

### 4.2 Cấu trúc sơ đồ chốt (để đọc nhanh, không cần mở PDF)
```
GĐ0  Chốt phạm vi → Model v0 (YOLO-World zero-shot) → Cài SAM2 + log (CVAT · Nuclio)      Test vàng (hiệu chỉnh / báo cáo)
GĐ1  Admin tạo batch (upload CVAT) → Cổng A (kiểm tra, loại ảnh lỗi) ── cùng bộ ảnh ──► Baseline
GĐ2  YOLO-World → Cổng B (lọc box nhỏ, ngưỡng) → SAM2 → Cổng C (learned QC, P(sai)) ◄── Model chấm nhãn ◄── Test vàng (hiệu chỉnh)
       → Xanh (tự nhận, mẫu 5%) · Vàng (xem nhanh, mẫu 20%) · Đỏ (sửa kỹ 100%)
GĐ3  Annotator (CVAT, SAM2 hỗ trợ) → Cổng D (duyệt theo rủi ro + mẫu kiểm tra có GT)
     Baseline (polygon tay, CVAT, không AI)
GĐ4  Xuất dataset (COCO RLE) · Báo cáo (mIoU · clicks · thời gian) ◄── log Annotator, log+nhãn Baseline, GT BDD100K
     Kho phản hồi (kết quả duyệt + log sửa) → Học lại QC (demo: 1 vòng) → Model chấm nhãn   [vòng 1]
     Báo cáo (lỗi theo điều kiện) + Xuất dataset (tập train + nhãn đã sửa) → Fine-tune vN+1 (YOLO-World, Kaggle)
       → YOLO-World chỉ khi tốt hơn trên test vàng                                              [vòng 2]
     Báo cáo → Admin tạo batch tiếp (ảnh khó, lớp hiếm)                                           [vòng 3]
Thẻ: Learned QC · Ba vòng quay lại · Hướng mở rộng (DINO, fine-tune SAM2, R2, tự chỉnh ngưỡng)
```

### 4.3 Vì sao chỉ fine-tune YOLO-World
1. Có box tốt thì SAM2 gốc đã tách mask khá tốt; lỗi pipeline chủ yếu ở **box** (bỏ sót, sai lớp, lệch).
2. `ultralytics` chạy được SAM2 nhưng **không có lệnh fine-tune SAM2**; repo SAM2 gốc khó cài trên Windows, tốn GPU.
3. Đề chỉ cần **1 vòng v0 → v1 có số liệu** trên test vàng.
4. Kiểm chứng bằng **oracle box** (việc 4.4): chạy SAM2 với box GT trên phần hiệu chỉnh. Khoảng cách oracle − pipeline lớn → lỗi do box → fine-tune YOLO-World đúng hướng. Oracle thấp ở lớp nào → SAM2 là điểm nghẽn lớp đó → cải thiện không cần fine-tune: thêm điểm prompt ở tâm, multimask chọn điểm cao nhất, đổi `sam2.1_b/l` trên Kaggle.

### 4.4 Learned QC: vì sao, làm thế nào
- Thay ngưỡng viết tay (0.50 / 0.85) bằng **P(mask sai)** học từ dữ liệu có GT.
- Đặc trưng: `box_mask_iou`, `sam_score`, kích thước object, cờ `suspect` từ Cổng B. (`disagree` chỉ có khi thêm DINO.)
- Dữ liệu train: chạy pipeline trên ~100 ảnh phần hiệu chỉnh của test vàng; mỗi **object** (không phải ảnh) là một mẫu; IoU < 0.5 với GT → "sai". Khoảng vài trăm–1.000 object, đủ cho hồi quy logistic 4 đặc trưng; báo bằng cross-validation để tránh bị hỏi overfit.
- Điểm ảnh = 1 − P(sai) lớn nhất trong ảnh → Đỏ/Vàng/Xanh theo ngưỡng (giữ `DEFAULT_THRESHOLDS` trong `types.py` làm mặc định).
- Kiểm chứng bắt buộc: **mIoU trung bình ảnh Đỏ phải thấp hơn ảnh Xanh rõ rệt**.

### 4.5 "Đủ wow chưa": cái gì tạo ấn tượng
Không phải số model được train, mà là **bằng chứng vòng học có tác dụng**:
- **Đường công sức – sai sót** (5.2b): trục X = % object người phải xem, trục Y = % lỗi lọt qua (đo bằng GT); 2 đường rule-based vs learned QC. Câu kết luận mẫu: *"Giữ lỗi lọt < 2%, rule-based bắt người xem 45% object, learned QC chỉ 25%."*
- Ba con số slide đầu: **time saved** Baseline vs Pilot · **mIoU v0 → v1** (phần báo cáo test vàng) · **% object tự chấp nhận** khi lỗi lọt < X%.
- **Oracle box** để trả lời "sao không fine-tune SAM2?" bằng số.

### 4.6 Người có còn phải làm tay khi model tốt lên?
Có, nhưng giảm dần, không về 0. Quy tắc không đổi (Đỏ 100%, Vàng mẫu 20%, Xanh mẫu 5%), chỉ phân bố thay đổi, ví dụ batch đầu 40/40/20% → về sau 10/30/60%.
Không bỏ người vì: (1) dữ liệu thay đổi (đêm, mưa, thành phố mới) – mẫu 5% bắt lỗi model tự tin mà sai; (2) vòng học cần nhãn người; (3) muốn biết tỉ lệ lỗi lọt phải có người kiểm tra mẫu.
Trong 8 ngày: người vẫn làm toàn bộ phần thí nghiệm vì đề yêu cầu **đo thời gian người**.

### 4.7 CVAT: chỗ nào tự động, chỗ nào tay
| Việc | Cách làm |
|---|---|
| Chạy AI | Ngầm (Backend gọi `m26core`) |
| Tạo task, upload ảnh, import mask gợi ý | Tự động qua `cvat-sdk`; dự phòng: admin làm tay rồi nhập id task |
| Annotator sửa / vẽ | **Tay**, trên giao diện CVAT. Web chỉ mở link tab mới |
| Cổng D duyệt | **Tay**, stage validation của job |
| Export nhãn + log | Tự động qua API; dự phòng: upload file tay. Export log cần kiểm tra trên server 2.76.0 |

`cvat.edufun.ai` là CVAT **tự host** (người dùng là admin). "Online" vẫn có phiên bản phần mềm; không cần CVAT local.

### 4.8 R2 / lưu trữ ảnh cho web
Web chỉ cần ảnh overlay PNG (Core sinh bằng `render_overlay`) → để trong `data/outputs/`, FastAPI phục vụ tĩnh. CVAT tự lưu ảnh của task, là nơi lấy nhãn ra, không phải kho ảnh cho web. Deploy server khác máy thì copy `data/outputs/` (vài chục MB). R2 chỉ khi nhiều người, dữ liệu lớn.

### 4.9 Ước lượng thời gian (5 ngày Core)
| Ngày | Việc |
|---|---|
| N1 | Dữ liệu BDD100K + YOLO-World + SAM2, chạy 20 ảnh |
| N2 | Xuất COCO, lên CVAT, task Pilot + Baseline, kiểm tra log CVAT |
| N3 | mIoU + đọc log + thử 5+5 ảnh → **đủ 3 chỉ số đề yêu cầu** |
| N4 | Learned QC (train 1 lần) + đường công sức + oracle box |
| N5 | Fine-tune YOLO-World (Kaggle), v0 vs v1 trên test vàng |
| 6–8 | Thí nghiệm thật (annotator ngày 7), báo cáo |
Tốc độ CPU đo được: YOLO-World ~0,3 s/ảnh, SAM2 ~1,8 s/box → 50 ảnh khoảng 30–45 phút. Grounding DINO (nếu làm lại) cần `transformers` + `grounding-dino-tiny`, chậm hơn YOLO-World vài lần trên CPU.

### 4.10 Câu trả lời sẵn cho mentor
- *Sao không fine-tune SAM2?* → "Oracle box cho thấy lỗi chủ yếu nằm ở box; fine-tune SAM2 là hướng mở rộng cho lớp mask khó như rider, bicycle."
- *Sao không có Grounding DINO?* → "Là bước mở rộng; nhóm ưu tiên hoàn thành vòng đo Baseline vs Pilot và v0 → v1."
- *Có cần R2?* → "Demo lưu local; khi mở rộng, CVAT và web cùng đọc từ R2 vì R2 tương thích S3."
- *AI có thay người không?* → "Không thay, mà dồn công sức người vào chỗ khó. Model càng tốt, luồng Đỏ càng nhỏ, người chỉ còn kiểm tra mẫu."

## 5. File đã tạo / sửa trong phiên
| File | Thay đổi |
|---|---|
| Cấu trúc | `Quy trình/` → `docs/diagrams/nhap/`; `docs/specs/` + `.drawio` cũ → `docs/luu-tru/`; `README.md` gốc viết lại |
| `core/configs/default.yaml` | Thêm `rider_iou`, `sample_yellow/green`, `wrong_iou`, `small_px`, `review.*`, `metrics.idle_gap_s`, `recover.*` |
| `docs/02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf`, `.html` | Mới: sơ đồ chốt (HTML sửa tiêu đề, thêm DINO vào thẻ Hướng mở rộng) |
| `docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md` | SRS chung **v2.0** (viết lại; v1.1 (13 API, 8 bảng PostgreSQL, quy ước CVAT, định nghĩa chỉ số, nghiệm thu, lịch, rủi ro) |
| `docs/noi-bo/nhat-ky-phien/nhat-ky-phien-2026-12-06.md` | Mới: file này |
| `CLAUDE.md` | §2 quy trình chốt, §3 SRS + PostgreSQL + CVAT 2.76.0, §6 việc 4.4 và 5.2b, §7 tiến độ, §8 tài liệu |
| `docs/ke-hoach-core-checklist.md` | 4.4 oracle, 5.1–5.4 learned QC + fine-tune chỉ YOLO-World, 5.2b, mục Hướng mở rộng |
| `cvat/labels.json` | Kiểu nhãn `mask` → `any` |
| `cvat/README.md` | 2 task → 4 task/batch |
| `.env.example` | Thêm `DATABASE_URL` |
| `docs/README.md` | Thêm SRS, trỏ sơ đồ chốt |

## 6. Việc đang chờ (cuối phiên)
- Người dùng gửi **link repo** → clone vào thư mục riêng, so sánh, chép phần đã làm, commit nhánh mới (chưa push).
  Không chép: `data/`, `models/`, `.env`, `core/.venv`, `.cache/`. `CLAUDE.local.md` chép tay vào máy, không commit.
- Nhắc nhóm Backend: sửa `backend/requirements.txt` → `cvat-sdk==2.76.0`; sửa `backend/README.md`, `frontend/README.md` theo SRS.
- Người dùng chốt: Postgres chung trên server hay mỗi người một bản; tài khoản CVAT cho Backend; gói ảnh mẫu.
- Người dùng: tải BDD100K, kiểm tra log sự kiện CVAT, đặt lịch annotator ngày 7.
- Core tiếp theo: **Phần 2** (`detect`, `qc_boxes`, `segment`, chạy thử 20 ảnh).

## 7. Quyết định sau cùng của phiên
- **Repo bài làm = thư mục `M26-SAM2-Assisted-Segmentation`**, không theo repo Labelpilot.
- SRS v2.0 lấy thêm từ Labelpilot: luật rider (IoU > 0.3), `test_leak` ở Cổng A, tiêu chí duyệt IoU ≥ 0.9 (vật nhỏ/che ≥ 0.8), map stage/state job CVAT, lỗi Xanh > 5% → đề xuất siết ngưỡng, tìm lại vật bỏ sót (P2).
- Hợp đồng Core sẽ lên **1.1.0** (việc C-04): `Box.source`, `MaskResult.p_wrong`, `ImageQC.in_review_sample/qc_mode/night`.
- Chia việc theo mã C-/B-/F-/A- trong SRS mục 11; Backend phải nộp `backend/api-examples/` ngày 1 để Frontend không phải chờ.
- **Đổi tên (cuối phiên):** `core/` → `pipeline/`, package `m26core` → `m26pipeline`, vai trò "Core" → "Pipeline" (SRS v2.1). Hai nhật ký phiên vẫn giữ tên cũ "Core" vì là lịch sử; đọc "Core" = "Pipeline".

## 8. ✅ ĐÃ XONG (cuối ngày 06/12): SRS 3.0 + các README – danh sách quyết định bên dưới đã đưa hết vào SRS 3.0
Đã cho 2 agent đóng vai Backend/Frontend đọc repo → ~75 góp ý. **Pipeline đã sửa xong** (19 test qua):
hợp đồng `types.py` **1.1.0** (CHANGELOG 0.3.0), split `experiment/gold_calib/gold_report/train`, `test_leak`,
`load_config()`, export RLE, docstring rõ cho các hàm, `M26_DATA_DIR` tương đối tính từ gốc repo,
`default.yaml` detect.model = `yolov8s-worldv2-bdd8.pt`.

**CHƯA làm: viết lại SRS thành v3.0** (SRS hiện là 2.3, còn LỆCH với code ở: tên split, 4 task theo màu, hợp đồng 1.0.0). Các quyết định đã chốt để đưa vào SRS 3.0:
1. **Task CVAT mỗi batch (thay 4 task theo màu):** `pilot_h1`, `pilot_h2` (chỉ ảnh Đỏ+Vàng của nửa đó, xếp `qc_score` tăng dần), `baseline_h1`, `baseline_h2` (mọi ảnh của nửa), `review_green` (ảnh Xanh có `in_review_sample`). Bỏ task rỗng. Mỗi task 1 job. Ảnh Xanh tự nhận = 0 giây người.
2. **Chia nửa H1/H2:** Backend sắp ảnh hợp lệ theo `qc_score`, gán xen kẽ H1,H2,H1… (cân rủi ro); lưu `images.half`. Push nhận `{annotator_a, annotator_b, reviewer}` (username CVAT, tùy chọn) để gán job: A = baseline_h1 + pilot_h2; B = pilot_h1 + baseline_h2.
3. **DB:** bỏ `images.frame_index` → bảng `task_frames(batch_id, kind, frame, image_id)`; thêm `images.half`, `images.error`; `cvat_tasks.kind` theo mục 1, thêm `has_annotations`, `has_events`; `eval_results` unique `(batch_id, branch)` ghi đè khi đo lại; `annot_stats` xóa-rồi-ghi theo batch; thêm `created_at`.
4. **Trạng thái:** khởi động lại mà batch `ai_running` → `failed`; chạy lại bỏ qua ảnh đã có `risk`; ảnh lỗi ghi `images.error`, vẫn tính vào tiến độ. Pull cho phép ở `in_cvat|results_pulled|measured`; measure ở `results_pulled|measured`. `in_cvat` khi đủ các task đã tạo.
5. **HTTP:** POST /batches → 201 + object batch; run → 202; push/pull/measure **đồng bộ** → 200 + batch (có thể 1–3 phút), 502 khi CVAT lỗi; 400 thư mục sai; 404 không có / file kết quả chưa có; 409 sai trạng thái; 422 batch không có GT; `detail` tiếng Việt.
6. **Endpoint 7:** `risk` bỏ trống = tất cả; `sample=true|false`; `page` từ 1; `size` mặc định 24, tối đa 100; sắp `qc_score` tăng. `GET /images/{id}` = item danh sách + `objects` + `cvat` `{pilot:{task_id,job_id,frame}|null, baseline:{…}}`. cvat-url 404 nếu ảnh không có trong task nhánh đó; URL kèm `?frame=`.
7. **Thêm endpoint `GET /meta`:** classes + màu (từ `cvat/labels.json`), splits, enum (lý do loại, lý do QC, trạng thái), thresholds (`load_config`), `page_size`. `GET /batches/{id}` thêm `thresholds`, `valid_count`; `progress.total` = số ảnh hợp lệ. `GET /batches` không phân trang, có `measured_at`.
8. **Viết JSON mẫu đủ 19 endpoint trong SRS** (kể cả request body #2, #12, #14 và lỗi), danh sách tên file `backend/api-examples/NN-ten.json`.
9. **compare:** GT = `data/processed/gt_coco_<split>.json` (batch từ split) hoặc tra trong `bdd_ins_seg_val_coco.json`; không có GT → 422. mIoU Pilot = nhãn đã sửa (Đỏ/Vàng) + mask AI (Xanh). Thêm `review_seconds_per_object`; time saved tính (Pilot + duyệt) so Baseline; `per_class` thiếu lớp thì bỏ khóa; `pilot_by_risk` có seconds/clicks/objects.
10. **Experiments:** tên hợp lệ `qc_by_risk, effort_curve, oracle_box, gold_v0_v1, qc_calibration`; viết mẫu đủ (có `generated_at`, `model_version`, đường cong ~10 điểm); chưa có → 404 → FE hiện "Chưa có số liệu".
11. **CVAT:** thêm `CVAT_PROJECT_ID`, `CORS_ORIGINS` vào `.env.example`; upload ảnh local qua cvat-sdk theo đúng thứ tự frame; `file_name` COCO = tên ảnh. Log sự kiện: Backend thử API events của CVAT 2.76 cùng admin ở A-03; không được thì admin export tay + upload (#14). Upload: mỗi request 1 `kind`; `annotations` = file zip/json COCO 1.0 export từ CVAT; `events` = file log (định dạng chốt ở A-03).
12. **Chế độ giả:** `M26_FAKE_PIPELINE=1` = dùng kết quả giả CHỈ khi hàm báo `NotImplementedError` (cả overlay, mIoU, log); RLE giả dùng `mask_to_rle_string`.
13. **Frontend:** `.env` ở gốc repo, `vite.config` đặt `envDir: '..'`; màu rủi ro cố định Đỏ #dc2626 / Vàng #d97706 / Xanh #16a34a luôn kèm chữ; bảng nhãn tiếng Việt cho mọi enum; số: mIoU 2 chữ số, giây 1 chữ số, % 1 chữ số, giờ VN; mock giả lập đổi trạng thái trong bộ nhớ; overlay khi mock = ô xám kèm tên file; ghép `VITE_API_URL + overlay_url`; lỗi 422 dạng mảng → "Dữ liệu không hợp lệ"; bảng thanh 6 bước ↔ trạng thái ↔ nút ↔ endpoint.
14. **Thư mục output:** `data/outputs/<batch_id>/overlay/<tên ảnh>.png`, `data/outputs/<batch_id>/coco/<kind>.json`; script Pipeline ghi `data/outputs/scripts/…`. Ảnh mẫu test Backend: tối đa 5 ảnh trong `backend/tests/fixtures/`.

**Sau SRS 3.0 còn:** viết lại `backend/README.md`, `frontend/README.md` (trỏ về SRS), `experiments/README.md` (JSON thay CSV, log ở `data/cvat_exports/`), `cvat/README.md` + `cvat/huong-dan-annotator.md` (task mới), `data/README.md` (cấu trúc outputs); `backend/requirements.txt`: `cvat-sdk==2.76.0`, thêm `psycopg[binary]`, `python-multipart`; `.env.example` thêm 2 biến; cập nhật checklist (C-04 ✅). Sau đó: đẩy lên nhánh mới của repo Labelpilot (chờ username GitHub + tên nhánh) và chọn tên web (đề xuất SegLight).

- **Đã làm hết mục 8:** SRS **3.0** viết lại toàn bộ; sửa `backend/README.md`, `frontend/README.md`, `experiments/README.md`, `cvat/README.md`, `cvat/huong-dan-annotator.md`, `data/README.md`, `backend/requirements.txt` (`cvat-sdk==2.76.0`, psycopg, python-multipart), `.env.example` (`CVAT_PROJECT_ID`, `CORS_ORIGINS`), checklist, CLAUDE.md; thống nhất tên "Cổng B/C" thay "QC 1/2". Còn chờ người dùng: username GitHub + tên nhánh để đẩy repo; chốt tên web (đề xuất SegLight).

## 9. Đêm 06/12: chạy thật Phần 1–5 trên BDD100K (người dùng giao toàn quyền, "làm đúng sơ đồ chốt")
**Dữ liệu (Phần 1):** trang tải không có ins_seg → GT từ `bdd100k_seg_maps.zip` (semantic; mỗi vùng liền = 1 object,
255 = crowd), box train từ `bdd100k_labels.zip` (100K). Split: experiment 50 · gold_calib 100 · gold_report 100 · train 1.500.

**Số liệu chính (v0 = YOLO-World zero-shot):**
| Việc | Kết quả | File |
|---|---|---|
| mIoU pipeline v0 | experiment 0,555 · gold_calib 0,535 · **gold_report 0,522** | `gold_v0_v1*.json` |
| Oracle box (SAM2 + box GT, gold_calib) | **0,822** vs 0,535 → lỗi chủ yếu ở box → fine-tune YOLO-World đúng hướng | `oracle_box.json` |
| Model chấm nhãn qc-1 (gold_calib) | 710 object, sai 24,4%, AUC CV 0,79 | `qc_calibration.json` |
| Cổng C kiểm chứng (qc-1) | gold_report: Đỏ 0,463 < Vàng 0,542 < Xanh 0,573 · experiment: Đỏ 0,499 ≈ Vàng 0,500 < Xanh 0,686 | `qc_by_risk*.json` |
| Đường công sức (gold_report) | xem 30% object: learned lọt 45% lỗi, rule 55%; xem 50%: 23% vs 27% | `effort_curve.json` |
| Fine-tune thử CPU (300 ảnh, 3 epoch) | v1cpu 0,550 > v0 0,522 (car 0,75→0,82; bicycle/motorcycle/pedestrian giảm) | `gold_v0_v1cpu.json` |
| Fine-tune CPU đầy đủ (1.500 ảnh, 10 epoch, 2 giờ) | **v1 0,614 > v0 0,522** → active v1 (bicycle, train vẫn ~0) | `gold_v0_v1.json` |

**Quyết định trong đêm (đều nằm trong khối của sơ đồ, không thêm khối):**
1. Điểm ảnh Cổng C = 1 − **trung bình** P(sai) (max làm gần như mọi ảnh thành Đỏ; tương quan với mIoU ảnh 0,37 vs 0,26).
2. Ngưỡng Đỏ/Xanh = phân vị 30/70 trên **gold_calib**, mỗi chế độ một cặp: rule 0,803/0,86 · learned 0,524/0,643. `train-qc` tự tính.
3. Cổng B thêm lọc box trùng khác lớp (IoU > 0,7) và box nắp capo xe mình.
4. Fine-tune dùng prompt "person" như v0 → v0/v1 chỉ khác trọng số. Fine-tune chạy được trên CPU local (~13 phút/epoch/1.500 ảnh), Kaggle vẫn là đường chính thức.
5. Ghi vào báo cáo: ở cấp **ảnh**, rule tương quan với mIoU cao hơn learned (0,334 vs 0,245 trên gold_report); ở cấp **object** learned tốt hơn (đường công sức). Vẫn dùng learned theo sơ đồ.

**Review Phần 3–5 (agent):** 15 điểm, đã sửa 1–13 (CHANGELOG 0.6.1, SRS 3.2): log CVAT tính theo người, click đếm giống
nhau 2 nhánh, thứ tự frame lấy từ export CVAT, loại job Baseline dùng AI, crowd chỉ ở GT, effort-curve dùng rule thật,
lệnh `retrain-qc` (vòng V1), `train-qc` chỉ gold_calib, mẫu Xanh ≥ 1 ảnh. Điểm 14–15 ghi chú (nhãn đã sửa cho fine-tune; thử import COCO có khóa thừa).

**Còn chờ người (không tự làm được):** import COCO + tạo 5 task trên CVAT (Sorting = Predefined) · A-03 bật/xuất log sự kiện ·
thử 5+5 ảnh (4.3) → `p4_measure.py` · export Pilot → `feedback` → `retrain-qc` (vòng V1 thật) · lịch annotator ngày 7 ·
username GitHub + tên nhánh · tên web.
