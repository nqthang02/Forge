# Kế hoạch cải thiện giai đoạn cuối: Sửa trên CVAT → Lấy kết quả → Đo → So sánh → Báo cáo

- **Bản 2 – 2026-12-11** (thay bản 1 ngày 10/12) · Áp dụng cho SRS 4.1, hợp đồng Pipeline 1.2.0, code `e516700` + phần sửa
  đẩy CVAT ngày 10/12 (chưa commit)
- **Người lập:** Nam (Backend) · **Liên quan:** Frontend, Pipeline
- **Mục tiêu:** sau khi người sửa và duyệt xong trên CVAT, web lấy về đủ dữ liệu, tính đúng 3 chỉ số của đề (mIoU,
  clicks/object, time saved) trên một phép so sánh **công bằng**, và trình bày để người đọc **tự kiểm** được con số.

> Sơ đồ viết bằng Mermaid: xem trực tiếp trên GitHub, hoặc VS Code (extension "Markdown Preview Mermaid Support").

### Thay đổi so với bản 1

| Mục | Bản 1 (10/12) | Bản 2 (11/12) |
|---|---|---|
| Phiên bản CVAT | Chỉ nhắc 2.76 vs 2.84 | Có **4 phiên bản** đang dùng (2.76 · 2.82 local · 2.84 · sdk 2.76) → chốt **một** server cho thí nghiệm (G7) |
| Mẫu số object của Pilot | Không nhắc | **Phát hiện mới:** Pilot đang tính cả object ở ảnh Xanh tự nhận mà không ai mở → báo **hai góc nhìn** (G9) |
| Đếm cho batch thí nghiệm | Không nhắc | Cổng D và mẫu duyệt đang đếm cả nửa Baseline (G8) |
| Trước khi Đo | Không có | Thêm **kiểm tra trước khi Đo** (preflight) + thẻ "Hoàn tất & đo" trên trang batch |
| Giao diện | Bảng 11 khối | Sơ đồ luồng màn hình, wireframe 2 tab, đặc tả từng biểu đồ, trạng thái rỗng/lỗi |
| Sơ đồ | 1 khối chữ | 9 sơ đồ Mermaid |

---

## 1. Bức tranh tổng của giai đoạn cuối

```mermaid
flowchart LR
    subgraph CVAT["CVAT – người làm"]
        A1["Sửa task Đỏ, rồi Vàng"] --> A2["Duyệt Đỏ + mẫu Vàng/Xanh<br/>(Cổng D)"]
        A2 --> A3["Chuyển job sang acceptance"]
        B1["Baseline: vẽ polygon tay<br/>(chỉ batch thí nghiệm)"] --> A3
    end
    subgraph WEB["Web – Backend"]
        C0{"Kiểm tra trước khi Đo<br/>(preflight)"}
        C1["Lấy kết quả<br/>export COCO + log sự kiện"]
        C2["Đo chỉ số<br/>measure.run"]
        C3["So sánh 1 batch<br/>/metrics/compare"]
    end
    subgraph ADMIN["Admin – sau khi 2 người cùng Đo xong"]
        D1["report_experiment<br/>gộp batch A + B"]
        D2["experiment_*.json + .md"]
    end
    subgraph KAGGLE["Pipeline – Kaggle"]
        E1["Học lại từ ảnh người xác nhận<br/>confirmed_images.txt"]
    end
    A3 --> C1 --> C0 --> C2 --> C3
    C2 --> D1 --> D2
    C3 -. "tab Thí nghiệm gộp" .-> D2
    C2 --> E1
```

| Bước | Ai | Ở đâu | Đầu ra |
|---|---|---|---|
| Sửa, duyệt, chuyển acceptance | Người làm | CVAT | Nhãn cuối + log thao tác nằm trên CVAT |
| Lấy kết quả | Người làm bấm, Backend chạy | Web | `data/cvat_exports/<batch>/<kind>.json` + `<kind>_events.json` |
| Kiểm tra trước khi Đo | Backend | Web | Danh sách đạt / cảnh báo / lỗi (mục 4.2) |
| Đo chỉ số | Backend (gọi 3 hàm Pipeline) | Web | `annot_stats`, `eval_results`, `image_ai_final`, `confirmed_images.txt` |
| So sánh 1 batch | Backend | Web | `GET /metrics/compare` |
| Gộp thí nghiệm | Admin chạy script | Máy có quyền DB | `experiments/results/experiment_<tên>.json` + `.md` |
| Học lại | Pipeline | Kaggle | Model v(N+1), chỉ nhận nếu tốt hơn trên test vàng |

---

## 2. Phân tích logic hiện tại

### 2.1 Dữ liệu chảy từ đâu tới chỉ số nào

```mermaid
flowchart LR
    subgraph SRC["Nguồn"]
        S1["Export COCO 1.0<br/>(CVAT, mỗi task)"]
        S2["Log sự kiện<br/>(CVAT, mỗi task)"]
        S3["Mask AI + màu + mẫu<br/>(DB web)"]
        S4["GT BDD100K<br/>(gt_coco_split.json)"]
    end
    subgraph FN["Hàm tính"]
        F1["compute_miou<br/>(Pipeline)"]
        F2["parse_cvat_logs<br/>(Pipeline)"]
        F3["compare_ai_final<br/>(Pipeline)"]
        F4["measure.compare<br/>(Backend)"]
    end
    subgraph OUT["Chỉ số"]
        O1["mIoU nhãn cuối<br/>Baseline · Pilot · theo lớp"]
        O2["giây, click / object<br/>Baseline · Pilot · theo màu"]
        O3["time saved %"]
        O4["AI so với nhãn cuối<br/>giữ/sửa/xoá/thêm · lỗi mẫu Xanh"]
    end
    S1 --> F1
    S4 --> F1 --> O1
    S2 --> F2 --> F4
    S1 -- "số object" --> F4
    F4 --> O2 --> O3
    S1 --> F3
    S3 --> F3 --> O4
```

Model AI (YOLO-World, SAM2, QC) **không** chạy ở giai đoạn này.

### 2.2 Thiết kế thí nghiệm: vì sao một batch đơn lẻ không đủ

```mermaid
flowchart TB
    subgraph EXP["50 ảnh split experiment – Pipeline chia sẵn H1 (25) · H2 (25), cân số object"]
        direction LR
        subgraph A["Người A · batch A · baseline_half = H1"]
            A1["H1 → Baseline (vẽ tay)<br/>làm TRƯỚC"]
            A2["H2 → Pilot (sửa mask AI)<br/>làm SAU"]
        end
        subgraph B["Người B · batch B · baseline_half = H2"]
            B1["H1 → Pilot<br/>làm TRƯỚC"]
            B2["H2 → Baseline<br/>làm SAU"]
        end
    end
    A1 -. "cùng ảnh H1" .- B1
    A2 -. "cùng ảnh H2" .- B2
```

- **Trong một batch:** Baseline và Pilot là **hai nửa ảnh khác nhau**, cùng một người. Chênh lệch có thể do nửa ảnh này dễ
  hơn, không phải do AI.
- **Gộp A + B:** mỗi ảnh có đủ hai nhánh, mỗi người làm cả hai cách, thứ tự đảo nhau (khử hiệu ứng quen tay). Đây là
  **con số báo cáo chính**.

### 2.3 Cách tính giây và click từ log (`pipeline/m26pipeline/metrics/cvat_logs.py`)

```mermaid
flowchart LR
    L["Log CVAT<br/>(1 dòng / sự kiện)"] --> F1{"source = server?"}
    F1 -- "có" --> X["Bỏ<br/>(import, save, working_time)"]
    F1 -- "không" --> G["Nhóm theo (job, người)<br/>sắp theo thời gian"]
    G --> FR["Gán frame đang mở<br/>load:job = 0 · change:frame from → to"]
    FR --> T{"Khoảng tới sự kiện trước<br/>≤ 60 giây?"}
    T -- "có" --> SEC["Cộng vào giây của frame"]
    T -- "không" --> IDLE["Bỏ (nghỉ)"]
    FR --> V{"Động từ của scope"}
    V -- "load · zoom · change · fit · save · send…" --> NOP["Không tính click"]
    V -- "create · update · delete · draw · merge · split…" --> CLK["Click += count"]
    SEC --> OUT["annot_stats<br/>(job, frame, người, giây, click)"]
    CLK --> OUT
```

Tử số (giây, click) lấy từ log. **Mẫu số (object)** lấy từ **file export nhãn cuối** của cả nhánh
(`_branch_metrics` → `ev["objects"] = len(final["annotations"])`).

### 2.4 Những vấn đề tìm thấy

| Mã | Vấn đề | Bằng chứng trong code | Hậu quả | Mức | Trạng thái |
|---|---|---|---|---|---|
| G1 | Không lấy lại / upload lại / đo lại được | `states.py`: `pull`, `upload` = {`in_cvat`}; `measure` = {`results_pulled`} – SRS 4.2 cho cả `results_pulled`, `measured` | Lấy xong mới thấy thiếu log → 409, không sửa được | **P0** | ⬜ |
| G7 | **4 phiên bản CVAT cùng lúc**: server nhóm 2.76 (SRS), CVAT local 2.82 (`cvat/local`, merge 10/12), bộ tách log xác nhận trên 2.84, `cvat-sdk==2.76.0` | `cvat_logs.py` docstring · `cvat/local/setup-cvat-local.ps1` · `requirements.txt` | Tên sự kiện / API export log khác nhau → clicks = 0 hoặc giây sai; sdk lệch bản server có thể lỗi khi tạo task | **P0** | ⬜ |
| G9 | **Mẫu số Pilot gồm cả object ở ảnh Xanh tự nhận** (không ai mở, 0 giây, 0 click) | `_branch_metrics` chia cho mọi object nhãn cuối của nhánh | giây/object Pilot thấp hơn **công sức thật trên mỗi object người đã xem**. Đúng với lợi ích phân luồng nhưng phải **nói rõ**, nếu không dễ bị hỏi vặn | **P0** (trình bày) | ⬜ |
| G8 | Batch thí nghiệm: Cổng D, mẫu duyệt, tab Đỏ đếm **cả nửa Baseline** | `gates.py`: `required_images = red + s_yellow + s_green` trên cả batch | "mẫu duyệt 15 ảnh" trong khi task Pilot Đỏ chỉ có 8 | P1 | ⬜ |
| G3 | Không có số gộp A + B trên web; 2 batch thuộc 2 tài khoản | `/metrics/compare` chỉ nhận 1 `batch_id`, chỉ chủ batch đọc được | Không có con số báo cáo chính | **P0** (sau thí nghiệm) | ⬜ |
| G10 | Đo được dù job **chưa acceptance** hoặc log rỗng | `measure.run` không kiểm tra | Số đo từ dữ liệu dở dang | P1 | ⬜ |
| G4 | Không có số liệu theo từng ảnh | Không có API | Không vẽ được phân tán theo ảnh; thiếu phụ lục | P1 | ⬜ |
| G5 | Không có "chất lượng dữ liệu đo" | – | Người đọc không biết số có đủ dữ liệu không | P1 | ⬜ |
| G6 | Trang So sánh chỉ hiện trung bình, không cảnh báo phạm vi | `ComparePage.tsx` | Dễ đọc sai | P1 | ⬜ |
| G11 | Batch thường lấy mốc Baseline từ batch thí nghiệm khác ảnh | `latest_reference` | Time saved chỉ là **ước tính** – phải ghi rõ | P2 | ⬜ |
| – | Đẩy CVAT: project theo batch, frame đọc từ CVAT, import lại khi lỗi | `cvat_flow.push` | Đã sửa 10/12 | – | ✅ (chưa commit) |

---

## 3. Nghiệp vụ chốt (đưa vào SRS mục 9)

### 3.1 Ba chỉ số của đề

| Chỉ số | Công thức | Nguồn | Ghi chú |
|---|---|---|---|
| mIoU | SRS 9.1 (hợp mask theo lớp, bỏ vùng `iscrowd`) | Export COCO + GT | So nhãn cuối từng nhánh với GT |
| Clicks / object | Σ click ÷ Σ object nhãn cuối | Log + export | Click = thao tác **sửa nhãn** phía client (mục 2.3) |
| Giây / object | Σ giây ÷ Σ object nhãn cuối | Log + export | Bỏ khoảng nghỉ > 60 giây |
| Time saved % | (1 − giây/object Pilot ÷ giây/object Baseline) × 100 | – | Gộp = tổng giây ÷ tổng object, **không** trung bình các tỉ lệ |

### 3.2 Hai góc nhìn cho Pilot (giải quyết G9)

| Góc nhìn | Mẫu số | Trả lời câu hỏi | Dùng làm |
|---|---|---|---|
| **Toàn quy trình** (chính) | Mọi object nhãn cuối của nhánh, gồm cả ảnh Xanh tự nhận | "Để có cùng một bộ nhãn, quy trình mới tốn bao nhiêu công?" | Con số time saved chính – đúng ý đề "time saved" |
| **Chỉ ảnh người đã mở** | Object ở ảnh có ≥ 1 sự kiện log của người làm | "Khi người thực sự xem/sửa, mask AI giúp nhanh hơn bao nhiêu?" | Con số phụ, hiện ngay cạnh, chứng minh lợi ích không chỉ đến từ việc bỏ qua ảnh Xanh |

Cả hai luôn hiện cùng nhau. Chênh lệch giữa hai số chính là **phần lợi từ phân luồng Cổng C**.

### 3.3 Khi nào kết luận "Pilot tốt hơn"

```mermaid
flowchart TD
    S["Có báo cáo gộp A + B"] --> Q0{"Dữ liệu đủ?<br/>mọi job acceptance,<br/>mỗi ảnh có log ở cả 2 nhánh"}
    Q0 -- "không" --> R0["Chưa kết luận<br/>sửa dữ liệu, lấy lại, đo lại"]
    Q0 -- "có" --> Q1{"mIoU Pilot ≥ mIoU Baseline − 0,02?"}
    Q1 -- "không" --> R1["Không đạt<br/>nhanh hơn nhưng kém chất lượng"]
    Q1 -- "có" --> Q2{"time saved gộp > 0<br/>và clicks/object Pilot thấp hơn?"}
    Q2 -- "không" --> R2["Không đạt về công sức"]
    Q2 -- "có" --> Q3{"Cả A và B cùng chiều?"}
    Q3 -- "không" --> R3["Đạt có điều kiện<br/>ghi rõ chỉ 1 người cải thiện"]
    Q3 -- "có" --> R4["Đạt · nhất quán"]
```

### 3.4 Ba cấp xem số liệu

| Cấp | Thành phần | Công bằng? | Hiện ở đâu |
|---|---|---|---|
| Batch thí nghiệm đơn | 1 người, hai nửa ảnh khác nhau | Không | Tab "Batch này" + băng cảnh báo vàng |
| **Thí nghiệm gộp** | 2 người, mỗi ảnh đủ 2 nhánh | **Có** | Tab "Thí nghiệm gộp" (mặc định nếu có) |
| Batch thường | Chỉ Pilot, mốc Baseline từ batch thí nghiệm khác | Ước tính | Tab "Batch này" + nhãn "ước tính" |

---

## 4. Thiết kế logic mới

### 4.1 Máy trạng thái sau khi sửa (G1)

```mermaid
stateDiagram-v2
    direction LR
    in_cvat --> results_pulled: Lấy kết quả (đủ mọi task)
    in_cvat --> in_cvat: Upload tay 1 task (chưa đủ)
    results_pulled --> results_pulled: Lấy lại / upload lại (ghi đè file)
    results_pulled --> measured: Đo
    measured --> measured: Đo lại (ghi đè số đo)
    measured --> results_pulled: Lấy lại / upload lại (xoá số đo cũ)
```

- Sửa `backend/app/services/states.py`:
  ```python
  "pull":    {"in_cvat", "results_pulled", "measured"},
  "upload":  {"in_cvat", "results_pulled", "measured"},
  "measure": {"results_pulled", "measured"},
  ```
- Lấy lại khi đang `measured` → `repo_metrics.clear` + về `results_pulled` (số đo cũ không còn khớp file mới).

### 4.2 Kiểm tra trước khi Đo (preflight – G10)

**API mới:** `GET /batches/{id}/measure/preflight` (chủ batch; trạng thái ≥ `results_pulled`). `POST /measure` gọi lại
cùng hàm: có mục **lỗi** → 409; chỉ có **cảnh báo** → vẫn đo, cảnh báo ghi vào `data_quality`.

| Kiểm tra | Mức | Cách kiểm |
|---|---|---|
| Mọi task có đủ 2 file export + log | Lỗi | `cvat_tasks.export_path`, `events_path` |
| File nhãn đọc được, đúng COCO 1.0 | Lỗi | `_parse_annotations` |
| Log mỗi task có ≥ 1 sự kiện client | Lỗi | Đếm dòng `source != server` |
| Mọi job ở `acceptance` | Cảnh báo | `cvat_tasks.jobs[].stage` |
| Frame trong log nối được ảnh | Cảnh báo | `pilot_frame` / `baseline_frame` |
| Ảnh Đỏ / mẫu duyệt không có sự kiện nào (chưa ai mở) | Cảnh báo | Ảnh cần duyệt mà không có dòng `annot_stats` |
| Batch thí nghiệm: mỗi nhánh đúng 1 người | Cảnh báo | `annotator` khác nhau trong một nhánh |
| Phiên bản CVAT ≠ phiên bản đã chốt cho thí nghiệm | Cảnh báo | `GET /api/server/about` lúc lấy kết quả, lưu `cvat_version` |

```json
{
  "ok": true,
  "errors": [],
  "warnings": [{"code": "job_not_accepted", "kind": "pilot_yellow", "text": "Job #312 (Vàng) chưa chuyển acceptance"}],
  "checks": [{"code": "files_present", "passed": true, "text": "4/4 task có nhãn + log"}],
  "cvat_version": "2.82.0"
}
```

### 4.3 Thay đổi trong `measure.run` / `measure.compare`

1. **Hai góc nhìn Pilot (G9):** `compare.branches.pilot` thêm
   `seconds_per_object_touched`, `clicks_per_object_touched`, `objects_touched`, `images_touched`, `images_auto_accepted`;
   `time_saved_pct_touched`. Ảnh "đã mở" = có ≥ 1 dòng `annot_stats`.
2. **`data_quality`** lưu theo nhánh (`eval_results.data_quality jsonb`): kết quả preflight + `events_total`, `events_client`,
   `annotators`, `frames_unmapped`, `images_without_events`, `idle_gap_s`, `click_rule`, `cvat_version`, `measured_at`.
3. **Số liệu theo ảnh (G4):** cột `images.miou_final` (gọi `pipeline.miou` với COCO lọc 1 ảnh; ≤ 50 ảnh nên rẻ) và
   API `GET /metrics/per_image?batch_id=`.
4. **`scope` + `warnings`** trong `compare`: `experiment_single` | `normal_with_reference` | `normal_no_reference`.
5. **Batch thí nghiệm (G8):** mọi số đếm phục vụ Cổng D (`required_images`, mẫu duyệt, tab Đỏ) chỉ tính **nửa Pilot**;
   thêm `risk_counts_pilot` bên cạnh `risk_counts` (cả batch).

### 4.4 Báo cáo thí nghiệm gộp (G3)

Hai batch thuộc hai tài khoản, API web không đọc chéo được → **admin chạy script**, kết quả là file tĩnh đọc qua
endpoint #17 đã có (thêm mẫu `^experiment_[a-z0-9_]+$` vào whitelist).

```mermaid
sequenceDiagram
    participant A as Người A (web)
    participant B as Người B (web)
    participant AD as Admin (máy có DB)
    participant S as report_experiment.py
    participant DB as PostgreSQL
    participant F as experiments/results
    A->>DB: Đo batch A (H1 Baseline, H2 Pilot)
    B->>DB: Đo batch B (H1 Pilot, H2 Baseline)
    AD->>S: --batches A B --name exp1
    S->>DB: Đọc 2 batch, annot_stats, eval_results, images
    S->>S: Kiểm tra: cùng split experiment, half đảo nhau,<br/>2 người khác nhau, cùng tập ảnh, cùng cvat_version
    alt Không hợp lệ
        S-->>AD: Dừng, in lý do
    else Hợp lệ
        S->>S: Ghép cặp theo file_name, tính gộp + theo người + 2 góc nhìn
        S->>F: experiment_exp1.json + .md + experiment_index.json
        A->>F: Tab "Thí nghiệm gộp" đọc qua GET /experiments/experiment_exp1
    end
```

**JSON** (rút gọn; khoá đầy đủ ghi vào `backend/api-examples/experiment_exp1.json`):
```json
{
  "name": "exp1", "batches": [21, 22], "images": 50, "annotators": ["A", "B"], "cvat_version": "2.82.0",
  "pooled": {
    "baseline": {"miou": 0.712, "clicks_per_object": 9.8, "seconds_per_object": 41.2, "objects": 610},
    "pilot":    {"miou": 0.731, "clicks_per_object": 3.1, "seconds_per_object": 18.6, "objects": 618,
                 "seconds_per_object_touched": 27.4, "objects_touched": 402},
    "time_saved_pct": 54.9, "time_saved_pct_touched": 33.5, "clicks_change_pct": -68.4, "miou_delta": 0.019
  },
  "by_annotator": {"A": {"order": "baseline_first", "...": "..."}, "B": {"order": "pilot_first", "...": "..."}},
  "verdict": {"result": "pass_consistent", "reasons": []},
  "paired_images": [{"file_name": "b1c66a42-6f7d68ca.jpg", "objects": 9, "risk": "red",
                     "baseline": {"annotator": "A", "seconds_per_object": 52.1, "clicks_per_object": 11.0, "miou": 0.70},
                     "pilot": {"annotator": "B", "seconds_per_object": 21.4, "clicks_per_object": 3.2, "miou": 0.74,
                               "touched": true}}],
  "share_images_faster": 0.86,
  "spread": {"baseline_spo": {"p25": 30.1, "median": 39.8, "p75": 50.2}, "pilot_spo": {"p25": 12.0, "median": 17.5, "p75": 24.9}},
  "pilot_by_risk": {"red": {"seconds_per_object": 32.0}, "yellow": {"...": "..."}, "green": {"...": "..."}},
  "ai_vs_final": {"...": "..."},
  "data_quality": {"jobs_not_accepted": 0, "frames_unmapped": 0, "images_without_events": 0, "warnings": []},
  "caveats": ["Pilot gồm cả thời gian tự duyệt Cổng D", "2 người × 50 ảnh: chưa đủ để kiểm định thống kê"]
}
```
`verdict.result` theo sơ đồ 3.3: `not_ready` · `fail_quality` · `fail_effort` · `pass_partial` · `pass_consistent`.

### 4.5 Tổng hợp API

| # | Method · Path | Mới / sửa | Trạng thái cần | Dùng cho |
|---|---|---|---|---|
| 13 | `POST /batches/{id}/cvat/pull` | Sửa: cho lấy lại; lưu `cvat_version` | `in_cvat`, `results_pulled`, `measured` | Lấy kết quả |
| 14 | `POST /batches/{id}/cvat/upload` | Sửa: cho upload lại | như trên | Làm tay |
| 29 | `GET /batches/{id}/measure/preflight` | **Mới** | ≥ `results_pulled` | Thẻ "Hoàn tất & đo" |
| 15 | `POST /batches/{id}/measure` | Sửa: chạy preflight; đo lại | `results_pulled`, `measured` | Đo |
| 16 | `GET /metrics/compare?batch_id=` | Sửa: 2 góc nhìn, `scope`, `warnings`, `data_quality`, `experiment_report` | `measured` | Tab "Batch này" |
| 30 | `GET /metrics/per_image?batch_id=` (+ `.csv`) | **Mới** | `measured` | Box plot, phụ lục |
| 17 | `GET /experiments/experiment_<tên>` | Sửa whitelist | – | Tab "Thí nghiệm gộp" |
| 27 | `GET /batches/{id}/gates` | Sửa: D chỉ tính nửa Pilot | – | Panel bước |

### 4.6 Thay đổi DB (`schema.sql`, chỉ `ADD COLUMN IF NOT EXISTS`)

```sql
ALTER TABLE eval_results ADD COLUMN IF NOT EXISTS data_quality jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE images       ADD COLUMN IF NOT EXISTS miou_final real NULL;
ALTER TABLE cvat_tasks   ADD COLUMN IF NOT EXISTS cvat_version text NULL;
```

---

## 5. Thiết kế giao diện

### 5.1 Luồng màn hình

```mermaid
flowchart LR
    BD["Trang batch<br/>thanh bước · panel bước"] -->|"in_cvat"| CV["Mở task trên CVAT ↗"]
    CV -->|"xong, quay lại web"| BD
    BD -->|"Lấy kết quả"| PF["Thẻ Hoàn tất & đo<br/>danh sách preflight"]
    PF -->|"có lỗi"| FIX["Sửa: mở CVAT / Lấy lại / Upload tay"]
    FIX --> PF
    PF -->|"đạt hoặc chỉ cảnh báo"| M["Đo chỉ số"]
    M --> CP1["So sánh · tab Batch này"]
    CP1 -->|"có báo cáo gộp"| CP2["So sánh · tab Thí nghiệm gộp"]
    CP2 -->|"bấm điểm ảnh"| IMG["Chi tiết ảnh<br/>AI vs nhãn cuối của ảnh"]
    CP1 -->|"bấm màu Đỏ/Vàng/Xanh"| RV["Phân loại · lọc sẵn"]
```

### 5.2 Trang batch: thẻ "Hoàn tất & đo"

Hiện khi batch ở `in_cvat`, `results_pulled` hoặc `measured`, thay cho khối "Việc tiếp theo" của bước 4–6.

```
┌ Hoàn tất & đo ─────────────────────────────────────────────── CVAT 2.82.0 ┐
│ 1. Trên CVAT                                                              │
│    ✓ pilot_red     8 ảnh · job #301 acceptance                             │
│    ⚠ pilot_yellow  2 ảnh · job #302 đang annotation      [Mở CVAT ↗]       │
│    ✓ baseline     10 ảnh · job #303 acceptance                             │
│ 2. Lấy kết quả                         lần cuối 09:40 · 4/4 task có file  │
│    ✓ Nhãn COCO đọc được   ✓ Log: 1.512 sự kiện thao tác                    │
│    ⚠ 1 ảnh Đỏ chưa có thao tác nào (b1c6…jpg)                             │
│                                        [Lấy lại kết quả]  [Upload tay]    │
│ 3. Đo                                                                     │
│    Có 2 cảnh báo – vẫn đo được, cảnh báo sẽ ghi vào báo cáo                │
│                                                       [ Đo chỉ số ▶ ]     │
└───────────────────────────────────────────────────────────────────────────┘
```

| Thành phần | Dữ liệu | Quy tắc |
|---|---|---|
| Dòng task | `cvat_tasks.jobs` (cập nhật 30 giây) | ✓ khi `acceptance`; ⚠ kèm nút mở đúng job |
| Khối Lấy kết quả | `preflight.checks` | Lỗi (✗ đỏ) khoá nút Đo; cảnh báo (⚠ vàng) không khoá |
| Nút Lấy lại kết quả | API #13 | Đang `measured` → hỏi "Số đo hiện tại sẽ bị xoá" |
| Nút Đo / Đo lại | API #15 | `measured` → chữ "Đo lại" |

### 5.3 Trang So sánh

**Tab "Thí nghiệm gộp"** (mặc định khi có báo cáo gộp chứa batch này):

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ [Thí nghiệm gộp · exp1] [Batch này]          2 người · 50 ảnh · CVAT 2.82.0 │
├──────────────────────────────────────────────────────────────────────────────┤
│ ● ĐẠT · NHẤT QUÁN  Pilot nhanh hơn 55%, mIoU +0,02, cả A và B cùng chiều     │  ← khối 1
├──────────────────┬──────────────────┬────────────────────────────────────────┤
│ Giây / object    │ Clicks / object  │ mIoU so GT                             │  ← khối 2
│ 41,2 → 18,6      │ 9,8 → 3,1        │ 0,712 → 0,731                          │
│ −55% · ảnh đã mở │ −68%             │ +0,019                                 │
│ −34% (27,4)      │                  │                                        │
│ 610 / 618 object │                  │                                        │
├──────────────────┴──────────────────┴────────────────────────────────────────┤
│ Theo người (giây/object)        Baseline ○────────● Pilot                    │  ← khối 3
│   A  ○──────────●  51%   B  ○────────────●  58%   Gộp  ○───────────●  55%    │
├──────────────────────────────────────┬───────────────────────────────────────┤
│ Mỗi ảnh: Baseline (x) vs Pilot (y)   │ Phân bố giây/object                   │  ← khối 4, 5
│  y│      .  /                         │   Baseline ├──[▓▓▓|▓▓]──┤            │
│   │  ● ●  /    86% ảnh dưới đường chéo│   Pilot  ├─[▓|▓]─┤                   │
│   │ ●●● /                             │                                       │
│   └──────── x                         │                                       │
├──────────────────────────────────────┴───────────────────────────────────────┤
│ Vì sao nhanh hơn: mIoU AI theo màu · AI vs nhãn cuối · giây theo màu          │  ← khối 6–8
├──────────────────────────────────────────────────────────────────────────────┤
│ Nguồn số liệu: 8 task · 3.021 sự kiện · 0 frame lạc · click = thao tác sửa…  │  ← khối 9
│ [Tải CSV theo ảnh] [Tải báo cáo .md]                                          │
└──────────────────────────────────────────────────────────────────────────────┘
```

| # | Khối | Loại hiển thị | Dữ liệu | Vì sao chọn cách này |
|---|---|---|---|---|
| 1 | Kết luận | Băng màu + 1 câu | `verdict` | Người đọc biết ngay kết quả; màu theo sơ đồ 3.3 (xanh đạt · vàng có điều kiện · đỏ không đạt · xám chưa đủ dữ liệu) |
| 2 | 3 thẻ KPI | Số trước → sau, % thay đổi, dòng `n` | `pooled` | Đúng 3 chỉ số của đề; thẻ giây có thêm góc nhìn "ảnh đã mở" (G9) |
| 3 | Theo người | Biểu đồ quả tạ (dumbbell), 3 hàng A · B · Gộp | `by_annotator` | Thấy ngay hai người có cùng chiều không; khách quan hơn một con số trung bình |
| 4 | Theo ảnh | Phân tán x = Baseline, y = Pilot, đường y = x, chấm tô màu Cổng C, chấm rỗng = ảnh tự nhận | `paired_images` | Mỗi ảnh là một bằng chứng; % dưới đường chéo khó "làm đẹp" |
| 5 | Phân bố | Box plot 2 hộp | `spread` | Thấy độ dao động, không chỉ trung bình |
| 6 | mIoU AI theo màu | Cột Đỏ / Vàng / Xanh + huy hiệu "Đỏ < Vàng < Xanh ✓" | `qc_by_risk` | Chứng minh Cổng C chia đúng (đã có) |
| 7 | AI so với nhãn cuối | Thanh 100% chồng theo màu + cảnh báo Xanh | `ai_vs_final` | Đã có; thêm `n` ảnh mẫu |
| 8 | Giây/object Pilot theo màu | Cột ngang | `pilot_by_risk` | Đỏ tốn công nhất là đúng kỳ vọng (đã có) |
| 9 | Nguồn số liệu | Danh sách + nút tải | `data_quality` | Người đọc tự kiểm; đỏ nếu có cảnh báo |

**Tab "Batch này":** giữ khối 2, 6, 7, 8, 9 cho riêng batch; thêm **băng cảnh báo phạm vi** theo `scope`:

| `scope` | Băng | Màu |
|---|---|---|
| `experiment_single` | "Batch đơn: Baseline và Pilot làm trên hai nửa ảnh khác nhau. Xem tab Thí nghiệm gộp để có số công bằng." | Vàng |
| `normal_with_reference` | "Batch thường: mốc Baseline lấy từ batch #N – time saved là ước tính." | Vàng |
| `normal_no_reference` | "Chưa có batch thí nghiệm nào đã đo – chưa tính được time saved." | Xám |

Bấm vào cột màu ở khối 6–8 → mở trang Phân loại đã lọc màu đó. Bấm chấm ở khối 4 → mở chi tiết ảnh.

### 5.4 Trạng thái rỗng / lỗi

| Tình huống | Hiển thị |
|---|---|
| Chưa có báo cáo gộp | Tab gộp hiện "Cần cả 2 batch thí nghiệm đã Đo, rồi admin chạy `python -m scripts.report_experiment --batches A B --name exp1`" |
| Báo cáo gộp có `verdict = not_ready` | Băng xám + danh sách lý do từ `data_quality.warnings` |
| Chỉ số `null` (không có log) | Thẻ hiện "–" + "Chưa có log thao tác – kiểm tra bước Lấy kết quả" |
| Không có GT | Thẻ mIoU hiện "Không có GT cho ảnh của batch này" |
| Dữ liệu cũ (đo trước khi lấy lại) | Không xảy ra: lấy lại xoá số đo (mục 4.1) |

### 5.5 Thư viện và quy ước

- Recharts (SRS 7.1). Baseline = xám, Pilot = màu nhấn; Đỏ / Vàng / Xanh **chỉ** dùng cho rủi ro.
- Mọi tên chỉ số có `InfoTip` lấy từ `glossary.ts`; thêm thuật ngữ "ảnh đã mở", "nhất quán", "ước tính".
- Mỗi biểu đồ có câu kết luận một dòng ngay dưới (ví dụ "86% ảnh Pilot nhanh hơn Baseline").

---

## 6. Hạng mục, ưu tiên, lịch

| ID | Hạng mục | Mức | Chủ | Ước lượng | Giải quyết |
|---|---|---|---|---|---|
| DO-00 | ✅ 11/12 **tự động**: Backend ghi server/bản/SAM2 của từng batch (`batches.cvat_server`); báo cáo gộp chỉ chặn khi hai bên khác công cụ SAM2 (SRS 8.1). Việc còn lại của nhóm: đảm bảo cả hai cùng có (hoặc cùng không có) SAM2 trong CVAT | P0 | Backend | – | G7 |
| DO-01 | Lấy lại / upload lại / đo lại | **P0** | BE | 30 phút | G1 |
| DO-02 | Chạy thử khép kín trên đúng server đã chốt (mục 7.2) | **P0** | BE + PL | 1 giờ | G7 |
| DO-03 | Preflight + thẻ "Hoàn tất & đo" | P1 | BE + FE | 2 giờ + 2 giờ | G10 |
| DO-04 | Hai góc nhìn Pilot ("toàn quy trình" / "ảnh đã mở") | **P0** | BE | 1,5 giờ | G9 |
| DO-05 | `data_quality`, `scope`, `warnings` trong compare | P1 | BE | 1,5 giờ | G5, G6, G11 |
| DO-06 | Số liệu theo ảnh + CSV | P1 | BE | 2 giờ | G4 |
| DO-07 | Script báo cáo gộp + whitelist | **P0** | BE | 3 giờ | G3 |
| DO-08 | Trang So sánh 2 tab (khối 1–3, 9 là P0; 4–5 là P1) | **P0/P1** | FE | 6 giờ | G3, G6 |
| DO-09 | Đếm theo nửa Pilot cho batch thí nghiệm | P1 | BE + FE | 1,5 giờ | G8 |
| DO-10 | SRS 4.2, 6.3, 8.1, 9 + file mẫu + mock | **P0** | BE | 1 giờ | – |

```mermaid
gantt
    title Lịch giai đoạn cuối (giả định thí nghiệm chiều 11/12, nộp 12/12)
    dateFormat  YYYY-MM-DD HH:mm
    axisFormat  %d/%m %H:%M
    section Trước thí nghiệm
    DO-00 Chốt server CVAT            :crit, a0, 2026-12-11 09:30, 30m
    DO-01 Lấy lại / đo lại            :crit, a1, after a0, 45m
    DO-02 Chạy thử khép kín           :crit, a2, after a1, 90m
    DO-04 Hai góc nhìn Pilot          :a4, after a1, 90m
    DO-10 SRS + file mẫu              :a10, after a4, 60m
    section Thí nghiệm
    Thí nghiệm A + B                  :crit, e1, 2026-12-11 14:00, 3h
    DO-03 Preflight (BE)              :a3, 2026-12-11 14:00, 2h
    DO-05 data_quality / scope        :a5, after a3, 90m
    section Sau thí nghiệm
    DO-07 Báo cáo gộp                 :crit, a7, 2026-12-11 17:30, 3h
    DO-06 Số liệu theo ảnh            :a6, 2026-12-12 08:00, 2h
    section Frontend
    DO-08 Tab gộp (mock)              :f1, 2026-12-11 10:00, 4h
    DO-08 Nối dữ liệu thật + khối 4–5 :f2, 2026-12-12 08:00, 3h
    DO-03 Thẻ Hoàn tất & đo           :f3, 2026-12-11 14:00, 2h
```

---

## 7. Kiểm thử và nghiệm thu

### 7.1 Test tự động (Backend)

| File | Nội dung |
|---|---|
| `test_states.py` | Lấy lại khi `measured` → 200, về `results_pulled`; đo lại → 200; lấy khi `ai_done` vẫn 409 |
| `test_measure.py` | Preflight: thiếu log → lỗi; job chưa acceptance → cảnh báo. Hai góc nhìn: ảnh Xanh tự nhận không vào `objects_touched` |
| `test_measure.py` (dữ liệu biết trước) | Log giả: ảnh 1 có 3 thao tác sửa cách nhau 10 giây; ảnh 2 có khoảng nghỉ 120 giây → giây = 20 / 0, click = 3 / 0 |
| `test_report_experiment.py` | 2 batch giả → số gộp đúng tay (tổng giây ÷ tổng object); lỗi khi cùng `baseline_half`, khi 1 batch chưa Đo, khi khác `cvat_version`; `verdict` đúng 5 nhánh |
| `test_contract.py` | Khoá mới trong `16-compare.json`, `29-preflight.json`, `30-per-image.json` |

### 7.2 Chạy thử khép kín (DO-02, trên server đã chốt)

1. Batch 3–5 ảnh split `experiment` (có Baseline) → Chạy AI → Đẩy CVAT (kiểm project mang tên batch, task đủ màu).
2. Một người: sửa 3 object ở task Đỏ (thêm điểm, xoá 1 object, vẽ 1 polygon), vẽ 2 polygon ở task Baseline, duyệt,
   chuyển acceptance. **Ghi tay số thao tác và bấm giờ.**
3. `python -m scripts.check_cvat_events --task-id <id>`: có sự kiện `source=client`, có `job_id`, liệt kê các `scope`.
4. Lấy kết quả → preflight → Đo. So `annot_stats` với số ghi tay: **click lệch ≤ 20%, giây lệch ≤ 20%**.
5. Lệch nhiều → gửi danh sách `scope` cho Pipeline sửa `cvat_logs.py`, ghi `pipeline/CHANGELOG.md`, lặp lại bước 4.
6. Ghi kết quả vào `experiments/results/notes_dry_run_<ngày>.md`.

### 7.3 Nghiệm thu "đọc hiểu được"

Người ngoài nhóm mở tab "Thí nghiệm gộp", trả lời trong 1 phút: Pilot nhanh hơn bao nhiêu? chất lượng có giữ không? hai người
có cùng kết quả không? bao nhiêu phần đến từ việc bỏ qua ảnh Xanh? dữ liệu có thiếu gì không? Đạt khi đúng 5/5.

---

## 8. Rủi ro

| Rủi ro | Khả năng | Ảnh hưởng | Cách giảm |
|---|---|---|---|
| Log của server thí nghiệm khác bản 2.84 → click sai | Cao | Hỏng 2/3 chỉ số | DO-00 + DO-02 **trước** thí nghiệm |
| `cvat-sdk 2.76` lỗi với server 2.82 | Trung bình | Không đẩy / lấy được | DO-02 thử cả đẩy và lấy; lỗi thì nâng sdk đúng bản server hoặc dùng đường làm tay |
| Bị hỏi "Pilot nhanh vì bỏ qua ảnh Xanh" | Cao | Kết luận bị nghi ngờ | Hai góc nhìn (DO-04), luôn hiện cạnh nhau |
| Người làm quên chuyển acceptance / quên lưu | Trung bình | Thiếu dữ liệu | Thẻ "Hoàn tất & đo" + cảnh báo preflight; nhắc trong `cvat/huong-dan-annotator.md` |
| 25 ảnh/nhánh/người → dao động lớn | Chắc chắn | Kết luận yếu | Hiện theo người, dữ liệu cặp, `caveats`; không tuyên bố ý nghĩa thống kê |
| Admin quên chạy script gộp | Trung bình | Không có số chính | Tab gộp hiện sẵn lệnh cần chạy |

## 9. Không làm

- Không cho web đọc chéo batch của người khác (gộp qua file do admin tạo).
- Không đổi công thức chỉ số đã chốt; không tự chỉnh ngưỡng Cổng C theo kết quả đo.
- Không kiểm định thống kê (p-value) với 2 người × 50 ảnh.
- Không hiện GT cho người đang sửa nhãn.
- Không chặn Đo vì cảnh báo (chỉ chặn vì lỗi): dữ liệu thiếu được ghi rõ trong báo cáo thay vì giấu.
