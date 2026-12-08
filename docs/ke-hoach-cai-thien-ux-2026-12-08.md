# Kế hoạch cải thiện: luồng dễ hiểu + kết quả từng cổng rõ ràng

- **Ngày lập:** 2026-12-08 · **Áp dụng cho:** SRS 4.1, hợp đồng Pipeline 1.2.0
- **Người lập:** Nam (Backend) · **Liên quan:** Frontend, Pipeline
- **Mục tiêu một câu:** người dùng mở web là biết mình đang ở bước nào của quy trình, mỗi cổng (A, B, C, D) đã ra kết quả gì, và bước tiếp theo là gì, mà không phải đọc SRS.

---

## 0. Nguyên tắc (đọc trước khi làm)

1. **Bám đúng sơ đồ chốt 07/12** (`docs/diagrams/M26_quy_trinh_chot.pdf`). Kế hoạch này chỉ làm cho quy trình **hiện ra** trên web, không đổi quy trình, không đổi ngưỡng, không đổi model.
2. **Không thêm hạ tầng:** không Alembic, không hàng đợi, không R2. DB chỉ thêm cột/bảng bằng `ALTER TABLE ... IF NOT EXISTS` trong `backend/app/db/schema.sql`.
3. **Web không làm công cụ vẽ mask.** Sửa và duyệt vẫn ở CVAT.
4. **Sửa SRS trước, code sau** (quy ước nhóm). Mọi API mới thêm vào SRS 6.3 + `backend/api-examples/` + `frontend/src/mocks/` trong cùng ngày.
5. **Mỗi người chỉ sửa thư mục của mình.** Việc của Pipeline chỉ là **đề xuất**; người làm Pipeline quyết định hợp đồng.
6. **Không chặn thí nghiệm Baseline vs Pilot.** Mọi thay đổi P0 phải xong và ổn định trước buổi thí nghiệm (dự kiến 11/12). Sau mốc đó chỉ sửa lỗi.

---

## 1. Hiện trạng (đã đọc code ngày 08/12)

### 1.1 Ba bộ tên gọi chưa nối với nhau

| Nơi | Cách gọi hiện tại |
|---|---|
| SRS 4.1, sơ đồ chốt | GĐ0 → GĐ4, Cổng A, B, C, D |
| Thanh bước web (`frontend/src/components/domain.tsx` → `STEPS`) | Kiểm tra ảnh → Chạy AI → Đẩy lên CVAT → Sửa trên CVAT → Lấy kết quả → Đo chỉ số |
| Menu (`Layout.tsx` → `NAV`) | Tổng quan · Batch · Phân loại QC · So sánh · Model · Cài đặt |

Hệ quả: người dùng không biết "Phân loại QC" = Cổng C, Cổng D nằm ở bước "Sửa trên CVAT"; GĐ0 và "Học lại" (chạy trên Kaggle) không xuất hiện ở đâu trên web.

### 1.2 Kết quả từng cổng

| Cổng | Pipeline trả gì | Backend lưu / trả gì | Frontend hiện gì | Thiếu |
|---|---|---|---|---|
| A – Kiểm tra ảnh | `validate_images` → hợp lệ / loại + lý do | `images.valid`, `invalid_reason`; `GET /batches/{id}/invalid` | Thẻ "Kiểm tra ảnh & phân loại", danh sách lý do | Đếm theo lý do (nhỏ) |
| B – Lọc box | `qc_boxes(boxes)` → chỉ danh sách box **giữ lại** | **Không lưu gì** (`services/pipeline.py::process_image` bỏ số box trước lọc) | **Không có** | Số box AI tìm / giữ / đáng ngờ; lý do bỏ |
| C – Phân luồng | `qc_masks` → `risk`, `qc_score`, `reasons`, `p_wrong` | `images.risk/qc_score/reasons/in_review_sample`; `predictions.*`; ngưỡng ở `batches.thresholds` | Trang Phân loại 3 tab, chi tiết ảnh | **Ngưỡng không trả qua API**; `qc_score` (ảnh) và `P(sai)` (object) không có chú thích; hướng điểm chỉ ghi chữ nhỏ |
| D – Duyệt | – (làm trong CVAT) | `ai_vs_final` theo màu sau Đo; `per_image` **tính xong rồi bỏ** (`services/ai_final.py`) | Khối "AI so với nhãn cuối" ở So sánh | Tiến độ duyệt trong lúc đang ở CVAT; kết quả AI vs nhãn cuối **của từng ảnh** |

### 1.3 Những thứ đã tốt, giữ nguyên
- Nút chính đổi theo trạng thái batch (`BatchDetailPage.tsx` → `ACTION`), đường "Làm tay" dự phòng.
- Máy trạng thái 409 rõ ràng (`services/states.py`).
- Trạng thái tải / rỗng / lỗi dùng chung, chặn đẩy CVAT khi chưa nối token.

---

## 2. Bảng map luồng dùng chung (nguồn sự thật duy nhất)

Mọi trang, trang Hướng dẫn và SRS dùng **đúng** bảng này. Frontend đặt thành hằng số `frontend/src/flow.ts`; SRS thêm vào mục 4.1.

| # | Bước trên web | Giai đoạn | Cổng | Làm ở đâu | Đầu vào | Kết quả ra | Xem ở đâu (trang · API) |
|---|---|---|---|---|---|---|---|
| 0 | (ngoài web) Chuẩn bị model | GĐ0 | – | Kaggle | Seed GT | Model v1, QC qc-1, ngưỡng Đỏ/Xanh | Model · `GET /models` |
| 1 | Kiểm tra ảnh | GĐ1 | A | Web | Ảnh từ pool / upload | Số hợp lệ / loại + lý do | Batch chi tiết · `/gates` A, `/invalid` |
| 2 | Chạy AI | GĐ2 | B, C | Web (máy backend) | Ảnh hợp lệ | Box giữ/bỏ, mask, Đỏ/Vàng/Xanh, mẫu duyệt | Phân loại QC · `/gates` B, C, `/images` |
| 3 | Đẩy lên CVAT | GĐ3 | – | Web → CVAT | Mask AI | Task `pilot_red/yellow/green` (+ `baseline`) | Batch chi tiết · `cvat_tasks` |
| 4 | Sửa và duyệt | GĐ3 | D | CVAT | Task | Nhãn cuối; job ở acceptance | CVAT · `/gates` D (tiến độ job) |
| 5 | Lấy kết quả | GĐ4 | – | Web ← CVAT | Job xong | Nhãn cuối + log click/thời gian | Batch chi tiết |
| 6 | Đo chỉ số | GĐ4 | D (kiểm chứng) | Web | Nhãn cuối, GT | mIoU, clicks, time saved, AI vs nhãn cuối | So sánh · `/metrics/compare`, `/gates` D |
| 7 | (ngoài web) Học lại | GĐ4 → GĐ0 | – | Kaggle | Nhãn người xác nhận (Đỏ, Vàng, mẫu) | Model vN+1 nếu tốt hơn trên test vàng | Model · `GET /models` |

---

## 3. Danh sách hạng mục

Mức: **P0** = phải có trước thí nghiệm · **P1** = nên có · **P2** = nếu còn thời gian.
Chủ: **BE** = Backend (Nam) · **FE** = Frontend · **PL** = Pipeline.

| ID | Hạng mục | Mức | Chủ | Ước lượng | Phụ thuộc |
|---|---|---|---|---|---|
| UX-01 | Bảng map luồng dùng chung (`flow.ts` + SRS 4.1) | P0 | FE + BE (SRS) | 1 giờ | – |
| UX-02 | Lưu số box Cổng B | P0 | BE | 1 giờ | – |
| UX-03 | API `GET /batches/{id}/gates` | P0 | BE | 3 giờ | UX-02 |
| UX-04 | Trang Hướng dẫn `/guide` | P0 | FE | 4 giờ | UX-01 |
| UX-05 | Thanh bước gắn cổng + panel "kết quả bước" | P0 | FE | 4 giờ | UX-01, UX-03 |
| UX-06 | Thẻ "Việc tiếp theo" ở Tổng quan | P1 | FE | 1,5 giờ | UX-01 |
| UX-07 | `InfoTip` + bộ thuật ngữ | P1 | FE | 2 giờ | UX-04 (dùng chung nội dung) |
| UX-08 | Thanh điểm QC có vạch ngưỡng Đỏ/Xanh | P1 | FE | 1,5 giờ | UX-03 |
| UX-09 | Lưu + trả "AI vs nhãn cuối" từng ảnh | P1 | BE | 3 giờ | – |
| UX-10 | Khối "AI vs nhãn cuối" ở chi tiết ảnh | P1 | FE | 2 giờ | UX-09 |
| UX-11 | Lý do box bị bỏ ở Cổng B (đề xuất hợp đồng 1.3.0) | P1 | PL (quyết) + BE | 2 giờ PL + 1 giờ BE | – |
| UX-12 | Nhật ký batch (`batch_events`) + timeline | P2 | BE + FE | 3 giờ + 2 giờ | – |
| UX-13 | Cập nhật SRS, `api-examples`, mock, Postman | P0 | BE | 1,5 giờ | UX-03, UX-09 |

---

### UX-01 · Bảng map luồng dùng chung

- **Vì sao:** gốc của sự rối là 3 bộ tên. Có một bảng là mọi trang nói cùng một ngôn ngữ.
- **FE:** tạo `frontend/src/flow.ts`:
  ```ts
  export type GateId = "A" | "B" | "C" | "D";
  export interface FlowStep {
    key: "prepare" | "validate" | "run" | "push" | "review" | "pull" | "measure" | "retrain";
    label: string;          // "Kiểm tra ảnh"
    stage: string;          // "GĐ1"
    gates: GateId[];        // ["A"]
    where: "web" | "cvat" | "kaggle";
    input: string;
    output: string;
    page?: string;          // "/batches/:id"
    inWeb: boolean;         // false cho bước 0 và 7
  }
  export const FLOW: FlowStep[] = [ /* đúng 8 dòng của bảng mục 2 */ ];
  export const GATES: Record<GateId, { name: string; checks: string; onFail: string; kind: "auto" | "human" }> = { /* mục 6.2 */ };
  ```
  `STEPS` trong `domain.tsx` lấy từ `FLOW.filter(s => s.inWeb)` thay vì mảng chữ riêng.
- **Đổi tên menu:** "Phân loại QC" → **"Phân loại (Cổng C)"**; thêm mục **"Hướng dẫn"** (icon `help`) ở cuối nhóm "Luồng làm việc".
- **BE:** chép bảng mục 2 vào SRS 4.1 (mục con "Bản đồ bước web ↔ giai đoạn ↔ cổng").
- **Nghiệm thu:** grep cả `frontend/src` không còn chuỗi bước nào viết tay ngoài `flow.ts`; SRS có bảng.

### UX-02 · Lưu số box Cổng B

- **Vì sao:** Cổng B hiện là "hộp đen"; backend đang có đủ số liệu nhưng bỏ đi.
- **DB** (`schema.sql`, cuối file):
  ```sql
  ALTER TABLE images ADD COLUMN IF NOT EXISTS boxes_detected int NULL;
  ALTER TABLE images ADD COLUMN IF NOT EXISTS boxes_kept     int NULL;
  ALTER TABLE images ADD COLUMN IF NOT EXISTS boxes_suspect  int NULL;
  ```
- **BE:** trong `services/pipeline.py::process_image`, trả thêm `gate_b = {"detected": len(boxes), "kept": len(kept), "suspect": sum(b.flag == "suspect" for b in kept)}`; `runner.py` ghi 3 cột. `fake_pipeline.process_image` trả số giả cùng dạng để chế độ giả vẫn chạy.
- **Không đổi hợp đồng Pipeline** (chỉ đếm độ dài danh sách).
- **Test:** `tests/` thêm 1 test chạy batch giả → mọi ảnh hợp lệ có `boxes_kept <= boxes_detected`.
- **Nghiệm thu:** batch chạy lại sau khi deploy có 3 cột khác NULL; batch cũ để NULL và API trả `null` (UI hiện "chưa có số liệu – chạy lại AI để có").

### UX-03 · API `GET /batches/{id}/gates`

- **Vì sao:** một chỗ duy nhất trả lời "mỗi cổng ra gì" cho cả thanh bước, trang Hướng dẫn (ví dụ thật) và Tổng quan.
- **Quyền:** chỉ chủ batch (như `GET /batches/{id}`). **Trạng thái cần:** không (cổng chưa tới thì trả `status: "pending"`).
- **Response mẫu** (`backend/api-examples/gates.json`):
  ```json
  {
    "batch_id": 12,
    "batch_status": "in_cvat",
    "gates": {
      "A": {
        "status": "done",
        "valid": 50, "invalid": 2,
        "by_reason": {"blurry": 1, "wrong_size": 1}
      },
      "B": {
        "status": "done",
        "boxes_detected": 412, "boxes_kept": 371, "boxes_suspect": 23,
        "dropped": 41,
        "dropped_by_reason": null,
        "rules": {"nms_iou": 0.6, "min_area_ratio": 0.0002, "suspect_below": 0.3, "cross_class_iou": 0.7}
      },
      "C": {
        "status": "done",
        "qc_mode": "learned", "qc_model": "qc-8",
        "thresholds": {"red_below": 0.3729, "green_from": 0.5076, "sample_yellow": 0.2, "sample_green": 0.05},
        "counts": {"red": 6, "yellow": 18, "green": 26},
        "sample": {"red": 6, "yellow": 4, "green": 2},
        "errors": 0
      },
      "D": {
        "status": "running",
        "required_images": 12,
        "jobs": {"total": 4, "in_validation": 1, "accepted": 2},
        "measured": false,
        "green_sample_images": null,
        "green_sample_error_rate": null,
        "green_alert": false,
        "escalated_all_green": false,
        "edit_rate_by_risk": null
      }
    }
  }
  ```
- **Quy tắc `status` từng cổng:** `pending` (chưa tới) · `running` · `done` · `failed`.
  - A: `done` khi batch ≥ `validated`.
  - B, C: `running` khi `ai_running`; `done` khi ≥ `ai_done`; `failed` khi batch `failed`.
  - D: `pending` trước `in_cvat`; `running` khi `in_cvat` / `results_pulled`; `done` khi `measured`.
- **Nguồn dữ liệu:**
  - A: `count(*) group by valid, invalid_reason` trên `images`.
  - B: `sum(boxes_*)` trên `images`; `rules` đọc `pipeline.config()["qc_boxes"]`; `dropped_by_reason` = `null` cho tới khi có UX-11.
  - C: `batches.thresholds` (chọn cặp `learned_red_below/learned_green_from` khi `qc_mode = learned`, `red_below/green_from` khi `rule`, trả ra **đúng cặp đang áp dụng**), `batches.qc_model`, đếm `images.risk`, `in_review_sample`; `errors` = số ảnh có `images.error`.
  - D: `cvat_tasks.stage/state` (đã đồng bộ mỗi 30 giây) cho `jobs`; `required_images` = Đỏ + mẫu Vàng + mẫu Xanh; phần sau Đo lấy từ `eval_results.ai_vs_final` (pilot).
- **Code:** `routers/batches.py` thêm route; `services/gates.py` (mới) ghép; `db/repo_batches.py` thêm 2 truy vấn đếm; `schemas.py` thêm `GateStatus`, `GateA..GateD`, `Gates`.
- **Test:** 4 test – batch mới (`validated`) chỉ A `done`; sau chạy AI giả B, C `done`; sau đẩy CVAT D `running`; sau Đo D `done` có `green_alert`. Thêm 1 test 404 khi batch của người khác.
- **Nghiệm thu:** gọi được ở mọi trạng thái, không 409; thời gian < 200 ms với batch 100 ảnh.

### UX-04 · Trang Hướng dẫn `/guide`

- **Vì sao:** người mới (giảng viên chấm, annotator thí nghiệm) cần hiểu tổng quan trong 2 phút.
- **Route:** `/guide`, có trong menu; mỗi trang có nút **?** ở `Page` header dẫn tới đúng mục (`/guide#cong-c`...).
- **Bố cục (từ trên xuống):**
  1. **Sơ đồ luồng** (SVG tĩnh hoặc component từ `FLOW`): 8 ô theo thứ tự mục 2; ô ngoài web (0, 7) nét đứt màu tím; 4 cổng là hình thoi đặt giữa các ô; mỗi ô có nhãn nơi làm (Web / CVAT / Kaggle); bấm ô → mở trang tương ứng (nếu đang chọn batch thì mở đúng batch). Có mũi tên vòng phản hồi "Học lại → Model".
  2. **Bảng 4 cổng** (từ `GATES`): kiểm tra gì · không đạt thì sao · tự động hay người · xem ở trang nào. Nội dung mục 6.2.
  3. **Bắt đầu nhanh** (6 bước đánh số, mỗi bước 1 câu + nút đi tới): Nối CVAT → Tạo batch → Chạy AI → Đẩy CVAT → Sửa Đỏ trước rồi Vàng, duyệt mẫu → Lấy kết quả và Đo.
  4. **Ví dụ thật** (nếu người dùng có batch đã Đo): gọi `/gates` của batch đó và hiện "Batch X: Cổng A giữ 50/52 ảnh → Cổng B giữ 371/412 box → Cổng C chia 6/18/26 → Cổng D: lỗi mẫu Xanh 0%". Không có batch → ẩn khối này.
  5. **Thuật ngữ** (mục 6.3), có ô tìm.
  6. **Lỗi thường gặp** (mục 6.4).
- **Nghiệm thu:** người chưa dùng đọc trang và nói lại được thứ tự 6 bước + Cổng C chia màu dựa vào gì trong ≤ 3 phút (thử với 1 bạn ngoài nhóm).

### UX-05 · Thanh bước gắn cổng + panel "kết quả bước"

- **Vì sao:** trả lời tại chỗ "bước này làm gì, đã ra gì, làm gì tiếp".
- **Thay đổi `BatchStepper`:**
  - Dưới tên mỗi bước thêm nhãn phụ: `GĐ1 · Cổng A`, `GĐ2 · Cổng B + C`, `GĐ3`, `GĐ3 · Cổng D`, `GĐ4`, `GĐ4 · kiểm chứng D`.
  - Bấm vào bước (đã xong hoặc đang làm) → panel mở bên dưới, mặc định mở bước hiện tại.
- **Nội dung panel (3 khối cố định):**
  | Khối | Nội dung | Nguồn |
  |---|---|---|
  | Bước này làm gì | 1–2 câu từ `FLOW[i].input/output` | `flow.ts` |
  | Đã ra gì | Số liệu cổng: ví dụ bước 2 → "AI tìm 412 box · Cổng B giữ 371 (bỏ 41, đáng ngờ 23) · Cổng C: 6 Đỏ / 18 Vàng / 26 Xanh · mẫu duyệt 12 ảnh · ngưỡng Đỏ < 0,37, Xanh ≥ 0,51" | `/gates` |
  | Việc tiếp theo | Nút chính hiện có (`ACTION`) + 1 câu, ví dụ "Mở task Đỏ trên CVAT, sửa hết Đỏ rồi tới Vàng" | `ACTION`, `cvat_tasks` |
- **Bước 4 (Cổng D) đang chạy:** hiện "Cần duyệt 12 ảnh (6 Đỏ + 4 mẫu Vàng + 2 mẫu Xanh) · job: 2/4 đã acceptance" + link "Xem danh sách ảnh cần duyệt" (`/review?batch=&tab=sample`).
- **Bỏ trùng lặp:** thẻ "Kiểm tra ảnh & phân loại" chỉ giữ danh sách lý do loại ảnh; phần đếm màu chuyển vào panel bước 2.
- **Nghiệm thu:** ở mọi trạng thái batch, panel bước hiện tại có đủ 3 khối, không có ô trống không giải thích.

### UX-06 · Thẻ "Việc tiếp theo" ở Tổng quan

- Thay `FocusCard` bằng danh sách tối đa 3 batch cần hành động, mỗi dòng: tên batch · bước hiện tại (theo `FLOW`) · 1 câu việc cần làm · nút. Ví dụ: "Batch exp-01 · Sửa và duyệt (Cổng D) · còn 2/4 job chưa acceptance · Mở CVAT".
- Thứ tự: `failed` → `in_cvat` → `ai_done` → `results_pulled` → `validated`.
- Khi chưa nối CVAT: dòng đầu luôn là "Nối CVAT trước khi đẩy task".

### UX-07 · `InfoTip` + bộ thuật ngữ

- Component `InfoTip({ term })`: icon ⓘ 14px, rê chuột / focus bàn phím hiện tooltip ≤ 2 câu + link "Xem trong Hướng dẫn".
- Nội dung lấy từ `frontend/src/glossary.ts` (cũng dùng cho mục Thuật ngữ của `/guide`), không viết lại ở từng trang.
- Gắn ở: `QC` (thẻ ảnh), `P(sai)`, `det`, `IoU box–mask`, `SAM`, "Mẫu duyệt", "Tự nhận", "khôi phục", "time saved", "clicks/object", "mIoU", "Baseline H1/H2", "test vàng".

### UX-08 · Thanh điểm QC có vạch ngưỡng

- `Meter` ở thẻ ảnh và chi tiết ảnh vẽ thêm 2 vạch dọc tại `red_below` và `green_from` (từ `/gates` C), nền 3 đoạn Đỏ / Vàng / Xanh nhạt.
- Dòng phụ dưới thanh: "Điểm QC = độ tin cậy mask cả ảnh · thấp = nghi sai · < 0,37 → Đỏ, ≥ 0,51 → Xanh" (số lấy từ API, không viết cứng).
- Ở chi tiết ảnh, thêm 1 câu nối hai thang: "Điểm QC ảnh = 1 − trung bình P(sai) của các object trong ảnh" (công thức trong `pipeline/configs/default.yaml` → `qc_masks`). **Việc của BE:** ghi rõ công thức này vào SRS 5.x.

### UX-09 · Lưu + trả "AI vs nhãn cuối" từng ảnh (BE)

- **Vì sao:** chứng minh tại từng ảnh rằng Cổng C xếp màu đúng (điểm phải làm tốt số 1); hiện `per_image` đã tính trong `services/ai_final.py` nhưng bị bỏ.
- **DB:**
  ```sql
  CREATE TABLE IF NOT EXISTS image_ai_final (
    image_id int PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE,
    kept int NOT NULL, edited int NOT NULL, deleted int NOT NULL, added int NOT NULL,
    measured_at timestamptz NOT NULL DEFAULT now()
  );
  ```
- **BE:** trong `measure.py`, sau `ai_final.compute(...)`, ghi `per_image` (upsert; đo lại thì ghi đè). Sửa `compute` trả thêm `per_image` (khóa theo `file_name` → map sang `image_id`).
- **API:** `GET /images/{id}` thêm trường tùy chọn:
  ```json
  "ai_vs_final": {"kept": 5, "edited": 1, "deleted": 0, "added": 1, "changed": true}
  ```
  `null` nếu batch chưa Đo. Trang danh sách ảnh (`GET /batches/{id}/images`) thêm `changed: bool | null` để lọc "ảnh AI sai thật".
- **Test:** batch giả đã Đo → tổng `kept+edited+deleted` theo màu khớp `ai_vs_final.by_risk`.

### UX-10 · Khối "AI vs nhãn cuối" ở chi tiết ảnh (FE)

- Dưới danh sách vật thể: 4 ô số (Giữ / Sửa / Xoá / Thêm) + câu kết luận:
  - Ảnh Đỏ có sửa → "Cổng C đoán đúng: ảnh này cần sửa".
  - Ảnh Xanh có sửa → nền vàng: "Cổng C bỏ sót: ảnh Xanh nhưng phải sửa" (đây là lỗi mẫu Xanh).
  - Ảnh Xanh không sửa → "Cổng C đoán đúng: tự nhận được".
- Trang Phân loại: thêm bộ lọc "Chỉ ảnh có sửa" (sau Đo).

### UX-11 · Lý do box bị bỏ ở Cổng B (đề xuất cho Pipeline)

- **Đề xuất hợp đồng 1.3.0** (PL quyết, BE không tự sửa `pipeline/`): thêm hàm **mới, không đổi hàm cũ**:
  ```python
  def qc_boxes_report(boxes, image_size) -> tuple[list[Box], dict[str, int]]:
      """Như qc_boxes, trả thêm đếm box bị bỏ theo lý do: too_small, ego_hood, nms, cross_class."""
  ```
- **BE khi có:** thêm cột `images.boxes_dropped jsonb`, điền `dropped_by_reason` trong `/gates` B.
- **Nếu PL không kịp:** giữ `dropped_by_reason: null`, UI hiện "bỏ 41 box (NMS, quá nhỏ, nắp capo xe)" lấy danh sách luật từ `rules`.

### UX-12 · Nhật ký batch (P2)

- **DB:**
  ```sql
  CREATE TABLE IF NOT EXISTS batch_events (
    id serial PRIMARY KEY,
    batch_id int NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
    user_id int NULL REFERENCES users(id),
    action text NOT NULL,          -- create | run | push | manual_tasks | pull | upload | measure | fail
    from_status text NULL, to_status text NULL,
    detail jsonb NOT NULL DEFAULT '{}'::jsonb,
    at timestamptz NOT NULL DEFAULT now()
  );
  ```
- **BE:** ghi 1 dòng trong `states.set_status` (truyền thêm `user_id`, `action`); `GET /batches/{id}/events` trả mới nhất trước.
- **FE:** thẻ "Nhật ký" ở trang chi tiết batch: thời gian · người · hành động · trạng thái trước → sau · chi tiết lỗi.

### UX-13 · Cập nhật tài liệu (BE, làm cùng ngày với code)

- SRS: 4.1 thêm bảng map (mục 2); 6.3 thêm `#27 GET /batches/{id}/gates`, sửa `#8` (thêm `ai_vs_final`), `#7` (thêm `changed`), P2 `#28 GET /batches/{id}/events`; 6.4 thêm cột/bảng; 7.2 thêm FR-F15 (Hướng dẫn), FR-F16 (panel kết quả bước), FR-F17 (Việc tiếp theo); 14 ghi lịch sử → **SRS 4.2**.
- `backend/api-examples/gates.json`, `image_detail.json` (cập nhật); copy sang `frontend/src/mocks/`.
- `backend/postman/`: thêm request mới.
- `docs/ban-giao-frontend.md`: thêm mục "API mới 08/12" + nhãn tiếng Việt cho trạng thái cổng.

---

## 4. Lịch làm (09/12 → 12/12)

> Giả định: thí nghiệm Baseline vs Pilot vào **11/12**; nộp/demo **12/12**. Nếu lịch khác, giữ nguyên thứ tự, dời ngày.

| Ngày | Backend (Nam) | Frontend | Pipeline |
|---|---|---|---|
| **09/12** sáng | Sửa 7 lỗi đang chặn (`yeu-cau-sua-backend-2026-12-08.docx`) – **ưu tiên trước kế hoạch này** | UX-01 `flow.ts`, đổi tên menu | Đọc UX-11, trả lời có làm 1.3.0 không |
| **09/12** chiều | UX-02, UX-03, UX-13 (SRS 4.2, api-examples, mock) | UX-04 trang Hướng dẫn (dùng mock) | Xác nhận cặp ngưỡng learned đang dùng cho bộ v8 + qc-8 |
| **10/12** | UX-09 (per-image) + test; deploy lên DB chung (Neon) | UX-05 thanh bước + panel; UX-08 | (nếu làm) UX-11 `qc_boxes_report` |
| **11/12** sáng | **Đóng băng tính năng.** Chạy lại 1 batch thật từ đầu đến Đo, kiểm `/gates` | UX-06, UX-07; sửa lỗi theo batch thật | – |
| **11/12** | Thí nghiệm Baseline vs Pilot – chỉ sửa lỗi chặn | Chỉ sửa lỗi chặn | Thí nghiệm |
| **12/12** | UX-12 nếu còn giờ; chụp màn hình cho báo cáo | UX-10; chụp màn hình | Báo cáo |

---

## 5. Kiểm thử và nghiệm thu

### 5.1 Backend
- `cd backend && pytest` qua hết test cũ + test mới (UX-02: 1, UX-03: 5, UX-09: 1, UX-12: 2).
- Chạy chế độ Pipeline giả (`fake_pipeline`) và thật trên 1 batch 10 ảnh: `/gates` đủ 4 cổng ở mọi trạng thái.
- Kiểm tra quyền: người dùng B gọi `/gates` batch của A → 404.

### 5.2 Frontend
- `npm run build` không lỗi kiểu; chạy với `VITE_USE_MOCK=1` và với backend thật.
- Đi hết 1 batch từ Tạo → Đo, ở mỗi bước chụp màn hình panel "kết quả bước".

### 5.3 Kịch bản kiểm tra "hiểu được không" (5 phút, 1 người ngoài nhóm)
1. Mở `/guide`, hỏi: "Ảnh Đỏ là gì, vì sao bị Đỏ?" → trả lời được ngưỡng và lý do.
2. Mở batch đang `in_cvat`, hỏi: "Còn phải làm gì?" → chỉ được panel bước 4 và nút mở CVAT.
3. Mở 1 ảnh Xanh đã Đo, hỏi: "Cổng C đoán ảnh này đúng không?" → đọc được khối AI vs nhãn cuối.
- **Đạt:** trả lời đúng 3/3 không cần người trong nhóm giải thích.

### 5.4 Gắn vào kịch bản demo (SRS 12.3)
- Mở đầu demo bằng `/guide` (30 giây, sơ đồ luồng) thay cho slide giải thích quy trình.
- Mỗi bước demo đứng ở panel "kết quả bước" để đọc số của cổng.

---

## 6. Nội dung soạn sẵn (Frontend chép vào `flow.ts` / `glossary.ts`)

### 6.1 Câu mô tả từng bước

| Bước | Làm gì | Ra gì |
|---|---|---|
| Kiểm tra ảnh | Loại ảnh hỏng, mờ, sai kích thước, ảnh thuộc test vàng | Danh sách ảnh hợp lệ và lý do từng ảnh bị loại |
| Chạy AI | YOLO-World tìm vật thể, Cổng B lọc box, SAM2 tạo mask, Cổng C chấm rủi ro từng ảnh | Mask gợi ý; ảnh chia Đỏ / Vàng / Xanh; danh sách mẫu duyệt |
| Đẩy lên CVAT | Tạo task trong CVAT của bạn, mỗi màu một task (+ Baseline nếu là batch thí nghiệm) | 3–4 task, mở được từ web |
| Sửa và duyệt | Sửa ảnh Đỏ trước, rồi Vàng; duyệt toàn bộ Đỏ và các ảnh mẫu (Cổng D) | Nhãn cuối, job chuyển acceptance |
| Lấy kết quả | Tải nhãn cuối và log thao tác từ CVAT | Dữ liệu để đo |
| Đo chỉ số | So nhãn với GT và giữa Pilot với Baseline; so mask AI với nhãn cuối | mIoU, clicks/object, giây/object, time saved, tỉ lệ AI đúng theo màu |

### 6.2 Bốn cổng

| Cổng | Kiểm tra gì | Không đạt thì | Loại |
|---|---|---|---|
| A | Ảnh đọc được, đủ kích thước, không mờ/đơn sắc, không thuộc test vàng | Loại ảnh, ghi lý do | Tự động |
| B | Box quá nhỏ (< 0,02% diện tích ảnh), box trùng (NMS 0,6; khác lớp 0,7), box nắp capo xe mình, người trên xe → rider, box điểm < 0,3 gắn "đáng ngờ" | Bỏ box hoặc gắn cờ | Tự động |
| C | Model QC chấm xác suất mask sai cho từng object, gộp thành điểm QC ảnh | Đỏ: duyệt 100% · Vàng: mẫu 20% · Xanh: tự nhận, mẫu 5% | Tự động |
| D | Người duyệt toàn bộ Đỏ + mẫu Vàng/Xanh; đạt khi IoU ≥ 0,9 (vật nhỏ/bị che ≥ 0,8), không thiếu object | Sửa tiếp rồi duyệt lại; lỗi mẫu Xanh > 5% → báo động, đề xuất siết ngưỡng (không tự đổi) | Người + tự tính |

### 6.3 Thuật ngữ

| Từ | Giải thích ngắn |
|---|---|
| Đỏ / Vàng / Xanh | Mức rủi ro mask AI của cả ảnh do Cổng C chấm. Đỏ = nhiều khả năng sai, phải sửa kỹ |
| Điểm QC | Độ tin cậy mask của ảnh, 0–1 = 1 − trung bình P(sai) của các object. Thấp = nghi sai |
| P(sai) | Xác suất mask của **một object** bị sai, do model QC dự đoán |
| det | Điểm tự tin của YOLO-World khi tìm thấy box |
| SAM | Điểm SAM2 tự đánh giá mask của nó |
| IoU box–mask | Mask khớp với box tới đâu; thấp = mask lệch hoặc tràn |
| Mẫu duyệt | Ảnh được chọn ngẫu nhiên để người kiểm tra ở Cổng D |
| Tự nhận | Ảnh Xanh không nằm trong mẫu: dùng thẳng mask AI |
| Khôi phục | Object AI tìm lại ở lần chạy thứ hai |
| Pilot / Baseline | Pilot = sửa trên mask AI; Baseline = vẽ polygon tay, không AI |
| H1 / H2 | Nửa ảnh làm Baseline của batch thí nghiệm (nửa kia làm Pilot) |
| Test vàng | 200 ảnh có GT chỉ dùng để chấm model, không train, không chỉnh ngưỡng |
| mIoU | Mức trùng trung bình giữa mask và GT, 0–1 |
| Clicks / object | Số thao tác trung bình để xong một object (từ log CVAT) |
| Time saved | Phần trăm thời gian Pilot tiết kiệm so với Baseline |

### 6.4 Lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Nút "Đẩy lên CVAT" bị khoá | Chưa nối CVAT hoặc token hỏng | Cài đặt → Kết nối CVAT, dán access token mới |
| Báo 409 khi bấm nút | Batch không ở đúng bước | Xem thanh bước; làm bước trước đó |
| Batch "Lỗi" | Chạy AI hỏng giữa chừng hoặc backend khởi động lại | Bấm "Chạy AI lại" (bỏ qua ảnh đã xong) |
| "Lấy kết quả" báo thiếu task | Job CVAT chưa xong hoặc thiếu log | Mở CVAT, chuyển job sang acceptance; hoặc "Làm tay" → upload file |
| Khối Cổng B "chưa có số liệu" | Batch chạy trước bản cập nhật 09/12 | Tạo batch mới hoặc chạy lại AI |

---

## 7. Rủi ro

| Rủi ro | Ảnh hưởng | Cách giảm |
|---|---|---|
| 7 lỗi backend đang chặn chưa xong | Không có batch thật để kiểm `/gates` | Làm 7 lỗi trước (sáng 09/12); kế hoạch này làm song song bằng chế độ giả |
| Frontend quá tải | Thiếu trang Hướng dẫn | UX-04 dùng nội dung soạn sẵn mục 6; có thể làm trang tĩnh trước, sơ đồ bấm được sau |
| Đổi DB khi người khác đang dùng Neon chung | Lỗi cột | Chỉ `ADD COLUMN IF NOT EXISTS`, không đổi/xoá cột cũ; báo nhóm trước khi chạy |
| PL không làm 1.3.0 | Thiếu lý do bỏ box | Đã có phương án dự phòng (UX-11) |
| Sửa sát ngày thí nghiệm gây lỗi | Hỏng thí nghiệm | Đóng băng tính năng sáng 11/12 |

## 8. Không làm (tránh lạc luồng)

- Không làm công cụ vẽ/sửa mask trên web, không làm giao việc cho annotator.
- Không cho người dùng chỉnh ngưỡng Cổng C trên web (ngưỡng chốt từ seed, giữ cố định qua các vòng).
- Không thêm hàng đợi, websocket, R2, Alembic.
- Không hiện GT cho người đang sửa nhãn; GT chỉ dùng khi Đo.
- Không đưa fine-tune / học lại vào web (vẫn chạy trên Kaggle); web chỉ **hiện** kết quả qua trang Model.
