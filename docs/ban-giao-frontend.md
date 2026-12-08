# Bàn giao Backend → Frontend – M26 (SRS 2.5)

Ngày: 2026-12-07 · Nhánh Backend: `nam` · Contract `1.1.0` · 26 endpoint · 223 test tự động + 540 kiểm tra Postman PASS.

Tài liệu này đủ để Frontend dựng toàn bộ web **mà không cần hỏi Backend**. Thứ tự tin cậy khi có chỗ lệch:

1. `backend/api-examples/*.json` – JSON mẫu **khớp code** (có test tự động bảo đảm), mỗi file có `note`.
2. Tài liệu này.
3. SRS mục 6.3 / 7 – **JSON mẫu trong SRS 6.3 đã cũ** (thiếu `baseline`, `baseline_half`, `baseline_source`,
   `ai_vs_final`). Dùng `api-examples/` thay cho các mẫu đó.

Tài liệu tự sinh: `http://localhost:8000/docs` (Swagger) · `http://localhost:8000/openapi.json` (sinh kiểu TypeScript được).

---

## 1. Chạy Backend để làm Frontend

| Cách | Khi nào | Lệnh (thư mục `backend`, Windows Git Bash) |
|---|---|---|
| Mock thuần | Chưa có DB | `VITE_USE_MOCK=1`, copy `backend/api-examples/*.json` → `frontend/src/mocks/` |
| **API thật + DB cloud dùng chung + dữ liệu mẫu** (khuyên dùng) | Dựng mọi trang với dữ liệu đủ trạng thái, không cần máy Backend bật | `.env` lấy 3 giá trị từ chủ Backend (`DATABASE_URL`, `CVAT_TOKEN_KEY`, `M26_DEMO_PASSWORD`) → `.venv/Scripts/python -m scripts.seed_demo` → `.venv/Scripts/python -m uvicorn app.main:app --port 8000`. Đăng nhập `demo@m26.vn`. Chi tiết: `backend/README.md` mục "PostgreSQL cloud" và "Dữ liệu mẫu" |
| API thật + **CVAT giả** | Làm trọn luồng, không cần tài khoản CVAT | `.venv/Scripts/python postman/make_import_images.py` (1 lần) rồi `.venv/Scripts/python postman/run_api_mockcvat.py` |
| API thật + CVAT thật | Kiểm tra cuối | `.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000` |

Với **CVAT giả**: trang Kết nối CVAT nhập URL `http://localhost:8081` và token bất kỳ bắt đầu bằng `good`
(≥ 10 ký tự, ví dụ `good-token-ABCD`). Tạo batch bằng thư mục `manual5` (6 ảnh hợp lệ + 3 ảnh bị loại).
Pipeline đang ở **chế độ giả** (`M26_FAKE_PIPELINE=1`): box/mask/rủi ro ngẫu nhiên nhưng cố định theo tên ảnh.

Dữ liệu mẫu (`scripts.seed_demo`) có sẵn 6 batch: `demo-1-moi-tao` (validated, có ảnh bị loại) ·
`demo-2-ai-xong` (ai_done) · `demo-3-tren-cvat` (in_cvat) · `demo-4-thi-nghiem` (measured, Baseline cùng batch) ·
`demo-5-thuong-da-do` (measured, mốc Baseline `reference`) · `demo-6-loi` (failed). Kết nối CVAT của tài khoản demo
ở trạng thái `invalid` → dùng để dựng banner "nối lại CVAT" và nút Đẩy bị khóa.

Kiểm thử bằng tay: `backend/postman/` (collection + 2 environment, hướng dẫn trong README ở đó).

---

## 2. Quy tắc gọi API (bắt buộc)

```ts
// src/api/client.ts
const API = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, public detail: string) { super(detail); }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const write = init.method && init.method !== "GET";
  const isForm = init.body instanceof FormData;
  const res = await fetch(API + path, {
    ...init,
    credentials: "include",                                  // cookie phiên m26_session
    headers: {
      ...(write ? { "X-Requested-With": "m26-web" } : {}),   // SEC-03, thiếu → 403
      ...(init.body && !isForm ? { "Content-Type": "application/json" } : {}), // FormData: KHÔNG tự đặt Content-Type
      ...init.headers,
    },
  });
  if (res.status === 204) return undefined as T;
  if (!res.ok) {
    const detail = (await res.json().catch(() => ({}))).detail ?? `HTTP ${res.status}`;
    if (res.status === 401 && !path.startsWith("/auth/login")) location.assign("/login");
    throw new ApiError(res.status, detail);
  }
  return res.json();
}
```

- **Thời gian**: ISO 8601 UTC dạng `2026-12-08T09:00:00Z` → hiển thị giờ Việt Nam bằng `toLocaleString("vi-VN")`.
- **JSON** `snake_case`. Mọi lỗi có dạng `{"detail": "..."}` (tiếng Việt, hiển thị thẳng được).
- **Ảnh overlay**: `overlay_url` là đường dẫn tương đối (`/images/501/overlay`) → `<img src={API + overlay_url}>`.
  Endpoint này cần cookie: chạy được khi web và API **cùng site** (xem mục 9).
- **Link CVAT**: luôn mở tab mới (`target="_blank" rel="noopener"`), web không nhúng CVAT.

---

## 3. Quy trình người dùng và các trang

```
Đăng ký/Đăng nhập ─► Kết nối CVAT ─► Batch: Tạo ─► Chạy AI ─► Phân loại Đỏ/Vàng/Xanh
                                                     │
                     ┌───────────────────────────────┘
                     ▼
        Đẩy lên CVAT (hoặc Nhập task tay) ─► người dùng sửa trên CVAT ─► Lấy kết quả (hoặc Upload tay)
                     ─► Đo ─► So sánh Baseline vs Pilot
```

| Trang (route gợi ý) | Mã SRS | Endpoint dùng |
|---|---|---|
| Đăng nhập `/login`, Đăng ký `/register` | F12 | `GET /health` (ẩn Đăng ký khi `allow_signup=false`), 19, 20 |
| Khung chung (navbar) | F01 | 22 (`/auth/me` lấy tên + chấm trạng thái CVAT), 21 (Đăng xuất) |
| Kết nối CVAT `/cvat` | F13 | `/health` (`cvat_allowed_hosts`), 23, 24, 25 |
| Batch – danh sách `/batches` | F02 | 3 |
| Batch – tạo (modal) | F03 | 2 (từ split / thư mục), 26 (tải ảnh lên), 5 (bảng ảnh bị loại) |
| Batch – chi tiết `/batches/:id` | F04, F05, F14 | 4 (hỏi lại khi đang chạy), 6, 11, 12, 13, 14, 15 |
| Phân loại `/batches/:id/review` | F06, F07 | 7, 8, 9, 10 |
| So sánh `/batches/:id/compare` | F08–F10 | 16, 17 |
| Tổng quan `/` (P2) | F11 | 3 + 16 của batch `measured` mới nhất |

Khi khởi động app: gọi `GET /auth/me` → 200 thì vào app, 401 thì sang `/login`.

### 3.1 Trạng thái batch → nút được bật (trang chi tiết)

```
created ─► validated ─► ai_running ─► ai_done ─► in_cvat ─► results_pulled ─► measured
                             └──► failed (hiện `error`, cho Chạy AI lại)
```

| `status` | Nút chính | Đường làm tay | Phân loại (7–9) | Link CVAT (10) | So sánh (16) |
|---|---|---|---|---|---|
| `validated` | **Chạy AI** (6) | – | 409 | 409 | 409 |
| `ai_running` | – (thanh tiến độ `progress.done/total`, hỏi lại 4 mỗi 3 giây) | – | 409 | 409 | 409 |
| `failed` | **Chạy AI lại** (6), hiện `error` | – | 409 | 409 | 409 |
| `ai_done` | **Đẩy lên CVAT** (11) – khóa khi chưa nối CVAT (F14) | Nhập id task (12) | ✔ | 409 | 409 |
| `in_cvat` | **Lấy kết quả** (13) | Upload file (14) | ✔ | ✔ | 409 |
| `results_pulled` | **Đo** (15) | – | ✔ | ✔ | 409 |
| `measured` | Xem **So sánh** | – | ✔ | ✔ | ✔ |

Trạng thái `created` chỉ tồn tại thoáng qua trong lúc tạo, API không trả về.
Bấm nút sai trạng thái → **409**. Xử lý chung: hiện `detail` rồi **tải lại** `GET /batches/{id}`.

### 3.2 Batch thường và batch thí nghiệm

| | Batch thường | Batch thí nghiệm |
|---|---|---|
| Tạo | `baseline` bỏ trống/false | `baseline: true` (mặc định bật khi `split = "experiment"`), `baseline_half: "H1" \| "H2"` |
| Task CVAT | 1–3 task `pilot_red/yellow/green` (màu không có ảnh thì không có task) | thêm task `baseline` (nửa ảnh `baseline_half` vẽ tay, nửa còn lại vào Pilot) |
| So sánh | Mốc Baseline lấy từ **batch thí nghiệm đã đo gần nhất của chính người dùng** (`baseline_source.kind = "reference"`), chưa có thì `null` | `baseline_source.kind = "this_batch"` |

Bảng task CVAT (F05) và form làm tay phải đọc **`cvat_tasks` / danh sách kind thực tế**, không giả định luôn đủ 4 task.

---

## 4. Đặc tả từng endpoint

Ký hiệu: 🔓 công khai · 🔒 cần cookie · ✏️ request ghi (cần `X-Requested-With`). Mọi endpoint 🔒 thiếu/hết phiên → 401.
"Mẫu" = file trong `backend/api-examples/`.

### Tài khoản và kết nối CVAT

| # | Endpoint | Body | Thành công | Lỗi riêng | Mẫu |
|---|---|---|---|---|---|
| 1 🔓 | `GET /health` | – | 200 `{status, contract_version, allow_signup, cvat_allowed_hosts[]}` | – | 01 |
| 19 🔓✏️ | `POST /auth/register` | `{email, password, display_name?}` | 201 `User` + đặt cookie | 403 tắt đăng ký · 409 email đã dùng · 422 | 19 |
| 20 🔓✏️ | `POST /auth/login` | `{email, password}` | 200 `User` + đặt cookie | 401 "Email hoặc mật khẩu không đúng" · 429 sau 5 lần sai/15 phút | 20 |
| 21 ✏️ | `POST /auth/logout` | – | 204 (kể cả khi không có phiên) | – | 21 |
| 22 🔒 | `GET /auth/me` | – | 200 `User` | 401 | 22 |
| 23 🔒✏️ | `PUT /me/cvat` | `{url, token}` | 200 `CvatStatus` | 422 URL sai / CVAT từ chối token · 502 CVAT không phản hồi hoặc chuyển hướng | 23 |
| 24 🔒 | `GET /me/cvat` | – | 200 `CvatStatus` (`connected=false` nếu chưa nối) | – | 24 |
| 25 🔒✏️ | `DELETE /me/cvat` | – | 204 | – | 25 |

```ts
type CvatStatus = { connected: boolean; url: string | null; cvat_username: string | null;
                    token_last4: string | null; status: "ok" | "invalid" | null; verified_at: string | null };
type User = { id: number; email: string; display_name: string; cvat: CvatStatus };
```

- `url` của 23: ghép `"https://" + host` từ `cvat_allowed_hosts` (chỉ là tên host, không có `https://`). Backend bỏ `/` cuối.
- Hiện token dưới dạng `•••• ` + `token_last4`. **Không bao giờ** lưu token vào state/localStorage; xóa ô nhập sau khi gửi.
- `status = "invalid"`: token bị thu hồi/hết hạn (Backend tự đánh dấu khi CVAT trả 401) → hiện cảnh báo + nút "Nối lại".
- Chấm trạng thái CVAT trên navbar: xanh `connected && status==="ok"`, đỏ `invalid`, xám chưa nối.

### Batch

| # | Endpoint | Body / query | Thành công | Lỗi riêng | Mẫu |
|---|---|---|---|---|---|
| 2 🔒✏️ | `POST /batches` | `{name, split}` **hoặc** `{name, image_dir}` + `baseline?`, `baseline_half?` | 201 `BatchDetail` (`validated`) | 404 chưa có file split · 422 (cả hai/không nguồn, split sai, thư mục ngoài `M26_IMPORT_ROOT`, không tồn tại, không có ảnh) | 02 |
| 26 🔒✏️ | `POST /batches/upload` | multipart: `name`, `files` (nhiều), `baseline?` (`"true"`), `baseline_half?` | 201 `BatchDetail` | 413 ảnh > 15 MB · 422 > 200 file / không phải ảnh / trùng tên | 26 |
| 3 🔒 | `GET /batches` | – | 200 `BatchSummary[]` (mới nhất trước, chỉ của mình) | – | 03 |
| 4 🔒 | `GET /batches/{id}` | – | 200 `BatchDetail` | 404 | 04 |
| 5 🔒 | `GET /batches/{id}/invalid` | – | 200 `[{file_name, reason}]` | 404 | 05 |
| 6 🔒✏️ | `POST /batches/{id}/run` | – | **202** `{batch_id, status:"ai_running"}` | 409 sai trạng thái (kể cả bấm 2 lần) | 06 |

```ts
type Risk = "red" | "yellow" | "green";
type Kind = "pilot_red" | "pilot_yellow" | "pilot_green" | "baseline";
type Status = "created"|"validated"|"ai_running"|"ai_done"|"in_cvat"|"results_pulled"|"measured"|"failed";
type CvatTask = { kind: Kind; cvat_task_id: number; job_ids: number[]; url: string;
                  stage: string | null; state: string | null };
type BatchDetail = {
  id: number; name: string; status: Status; split: string | null;
  progress: { done: number; total: number }; image_count: number; invalid_count: number;
  risk_counts: Record<Risk, number>; sample_counts: { yellow: number; green: number };
  model_version: string; qc_model: string | null; error: string | null;
  baseline: boolean; baseline_half: "H1" | "H2" | null; cvat_tasks: CvatTask[]; created_at: string };
type BatchSummary = Pick<BatchDetail, "id"|"name"|"status"|"split"|"image_count"|"risk_counts"|"created_at">;
```

- Danh sách `split` cố định cho form: `experiment` (50 ảnh thí nghiệm), `gold_calib`, `gold_report`, `gold_hard`
  (test lớp khó – chỉ để chấm điểm), `train`.
- `image_dir`: tên thư mục **tương đối** trong `data/import/` của server (ví dụ `lo-12-08`).
- `image_count` = số ảnh **hợp lệ**; `invalid_count` = số bị Cổng A loại. Sau khi tạo, nếu `invalid_count > 0` gọi 5 để hiện bảng lý do.
- Lý do loại ảnh (`reason`): `not_found` Không tìm thấy · `corrupt` Ảnh hỏng · `wrong_format` Sai định dạng ·
  `wrong_size` Ảnh quá nhỏ (< 640×360) · `blurry` Ảnh mờ/đơn sắc · `test_leak` Ảnh thuộc tập test (vàng hoặc lớp khó).
- `sample_counts`: số ảnh Vàng/Xanh rơi vào mẫu duyệt Cổng D (Vàng 20 %, Xanh 5 %; Đỏ luôn duyệt 100 % nên không đếm).
- `escalated_all_green` (sau khi Đo): lỗi mẫu Xanh > 5 % → **mọi ảnh Xanh phải duyệt**. Trang Phân loại hiện banner
  "Mẫu Xanh lỗi quá 5% – duyệt toàn bộ ảnh Xanh"; lúc này `sample=true` trả cả mọi ảnh Xanh, `in_review_sample = true`
  với mọi ảnh Xanh, `sample_counts.green = risk_counts.green`.
- `stage/state` của job: Backend đọc lại từ CVAT **tối đa 30 giây một lần**; CVAT lỗi thì giữ giá trị cũ (trang không hỏng).
  Dịch theo SRS 8.4:

| stage | state | Hiển thị |
|---|---|---|
| annotation | new | Chưa làm |
| annotation | in progress | Đang sửa |
| validation | new | Đã nộp, chờ duyệt |
| validation | in progress | Đang duyệt |
| validation | rejected | Bị trả lại |
| acceptance | completed | Đã duyệt |

### Phân loại

| # | Endpoint | Query | Thành công | Lỗi riêng | Mẫu |
|---|---|---|---|---|---|
| 7 🔒 | `GET /batches/{id}/images` | `risk?` (`red\|yellow\|green`), `sample?` (`true`), `page` ≥ 1 (mặc định 1), `size` 1–100 (mặc định 24) | 200 `{total, page, size, items: ImageItem[]}` sắp `qc_score` tăng dần (rủi ro cao trước) | 409 trước `ai_done` · 422 tham số sai | 07 |
| 8 🔒 | `GET /images/{id}` | – | 200 `ImageDetail` | 404 (không có / chưa có kết quả AI / của người khác) | 08 |
| 9 🔒 | `GET /images/{id}/overlay` | – | 200 `image/png` | 404 | 09 |
| 10 🔒 | `GET /images/{id}/cvat-url` | `branch=pilot\|baseline` (mặc định pilot) | 200 `{url}` = `{CVAT}/tasks/{t}/jobs/{j}?frame={n}` | 409 trước `in_cvat` · 404 ảnh không có trong task của nhánh đó | 10 |

```ts
type ImageItem = { id: number; file_name: string; risk: Risk; qc_score: number; reasons: string[];
                   object_count: number; night: boolean; in_review_sample: boolean; overlay_url: string };
type ObjectOut = { id: number; label: string; bbox: [number, number, number, number]; score: number;
                   flag: "ok" | "suspect"; source: "detected" | "recovered";
                   sam_score: number; box_mask_iou: number; p_wrong: number | null };
type ImageDetail = { id: number; batch_id: number; file_name: string; width: number; height: number;
                     risk: Risk; qc_score: number; qc_mode: "learned" | "rule"; objects: ObjectOut[] };
```

- Số đếm trên 3 tab lấy từ `risk_counts` của 4 (không cần gọi 7 ba lần).
- `bbox` = `[x, y, w, h]` pixel trên ảnh gốc (`width × height`, thường 1280×720). Điểm số trong 0..1.
- `qc_score`: càng thấp càng đáng ngờ. `p_wrong`: xác suất mask sai (null khi QC theo luật).
- `reasons` (hiển thị dạng nhãn): `no_objects` Không có object · `suspect_box` Box đáng ngờ · `low_sam_score` SAM2 kém tự tin ·
  `low_box_mask_iou` Mask lệch box · `small_object` Object nhỏ · `night` Ảnh đêm · `rider_by_rule` Rider suy từ luật ·
  `recovered` Object được khôi phục.
- Nút "Mở trong CVAT ↗": nhánh **Pilot** luôn có; nhánh **Baseline** chỉ ở batch thí nghiệm và chỉ với ảnh thuộc nửa Baseline
  → gọi 10, nhận 404 thì ẩn/khóa nút đó.

### CVAT, đo và so sánh

| # | Endpoint | Body | Thành công | Lỗi riêng | Mẫu |
|---|---|---|---|---|---|
| 11 🔒✏️ | `POST /batches/{id}/cvat/push` | – | 200 `{batch_id, status:"in_cvat"}` | 409 sai trạng thái / **chưa nối CVAT** / token hỏng · 502 CVAT lỗi (bấm lại được, hoặc làm tay) | 11 |
| 12 🔒✏️ | `PUT /batches/{id}/cvat/tasks` | `[{kind, cvat_task_id}]` | 200 `{batch_id, status}` – thành `in_cvat` khi đủ mọi kind của batch | 409 · 422 kind trùng / kind batch không có / task không thuộc tài khoản CVAT | 12 |
| 13 🔒✏️ | `POST /batches/{id}/cvat/pull` | – | 200 `{batch_id, status:"results_pulled"}` | 409 · 502 (gợi ý upload tay) | 13 |
| 14 🔒✏️ | `POST /batches/{id}/cvat/upload` | multipart: `kind`, `annotations` (COCO 1.0 .json), `events` (.json / JSON Lines / CSV) | 200 `{batch_id, status, uploaded_kinds[]}` – thành `results_pulled` khi đủ mọi kind | 409 · 413 > 50 MB · 422 JSON hỏng / kind batch không có | 14 |
| 15 🔒✏️ | `POST /batches/{id}/measure` | – | 200 `{batch_id, status:"measured"}` | 409 | 15 |
| 16 🔒 | `GET /metrics/compare?batch_id=` | – | 200 `Compare` | 404 · 409 chưa `measured` · 422 thiếu `batch_id` | 16 |
| 17 🔒 | `GET /experiments/{name}` | `name` ∈ `qc_by_risk`, `effort_curve`, `oracle_box`, `gold_v0_v1`, `qc_calibration`, `compare_<batch_id>` | 200 JSON | 404 → hiện "Chưa có số liệu" | 17 |
| 18 🔒 | `GET /models` | – | 200 `[{name, kind:"detector"\|"qc", active, metrics}]` | – | 18 |

- Form "Nhập task tay" (12): một dòng cho **mỗi kind batch cần** – lấy danh sách từ batch (màu có ảnh trong `risk_counts`,
  thêm `baseline` nếu `baseline=true`). Có thể gửi từng phần nhiều lần.
- Form "Upload tay" (14): gửi **lần lượt từng kind**, hiện `uploaded_kinds` để đánh dấu kind nào đã xong.

```ts
type Branch = { miou: number | null; clicks_per_object: number | null; seconds_per_object: number | null;
                objects: number; annotators: string[] };
type AiFinal = { objects_ai: number; kept: number; edited: number; deleted: number; added: number; edit_rate: number | null };
type Compare = {
  batch_id: number; model_version: string; qc_model: string | null;
  baseline_source: { kind: "this_batch" | "reference"; batch_id: number } | null;
  branches: { baseline: Branch | null; pilot: Branch | null };
  time_saved_pct: number | null;
  pilot_by_risk: Record<Risk, { seconds_per_object: number | null }>;
  per_class: Record<string, { baseline: number | null; pilot: number | null }>;
  ai_vs_final: { by_risk: Record<Risk, AiFinal>; green_sample_images: number;
                 green_sample_error_rate: number | null; green_alert: boolean } | null;
  measured_at: string };
```

---

## 5. Mã lỗi và cách xử lý trên giao diện

**Rẽ nhánh theo mã HTTP, chỉ dùng `detail` để hiển thị.** Mẫu đủ các biến thể: `api-examples/00-error.json`.

| Mã | Khi nào | Giao diện |
|---|---|---|
| 401 | Chưa đăng nhập / phiên hết hạn (7 ngày) · đăng nhập sai | Chuyển `/login` (trừ chính form đăng nhập: hiện `detail`) |
| 403 | Thiếu `X-Requested-With` / Origin lạ · đăng ký đang tắt | Lỗi lập trình → kiểm tra client; với đăng ký: hiện `detail` |
| 404 | Không có, **hoặc của người khác** | Trang "Không tìm thấy" |
| 409 | `detail` chứa **"Kết nối CVAT"** | Dẫn sang trang Kết nối CVAT |
| 409 | Email đã dùng (đăng ký) | Lỗi dưới ô email |
| 409 | Sai trạng thái batch | Toast `detail` + tải lại batch |
| 413 | File quá lớn | Toast `detail` |
| 422 | Dữ liệu sai | Hiện `detail` ở form (dạng `Dữ liệu không hợp lệ – <trường>: <lý do>` hoặc câu tiếng Việt) |
| 429 | Sai mật khẩu 5 lần/15 phút | Khóa nút Đăng nhập, ghi "thử lại sau 15 phút" |
| 502 | CVAT hoặc mạng lỗi | Toast `detail` + gợi ý link "Làm tay" (12 / 14) |

---

## 6. Kiểm tra dữ liệu ở form (khớp Backend)

| Trường | Ràng buộc |
|---|---|
| email | định dạng email; Backend tự `trim` + chữ thường |
| password | 8–128 ký tự (đăng ký); đăng nhập chỉ cần khác rỗng |
| display_name | ≤ 60 ký tự, không bắt buộc |
| CVAT url | chọn từ `cvat_allowed_hosts`; 8–200 ký tự |
| CVAT token | 10–300 ký tự, ô `type="password"` |
| Tên batch | 1–100 ký tự |
| Nguồn batch | đúng **một** trong `split` / `image_dir` / tải ảnh lên |
| Tải ảnh lên (26) | ≤ 200 file, mỗi file ≤ 15 MB, `.jpg/.jpeg/.png`, tên không trùng |
| Upload tay (14) | mỗi file ≤ 50 MB, `annotations` là COCO 1.0 (có khóa `images`, `annotations`) |
| `size` phân trang | 1–100 (dùng 24 theo SRS) |

---

## 7. Hỏi lại định kỳ (polling)

| Khi | Gọi | Chu kỳ | Dừng khi |
|---|---|---|---|
| `status = "ai_running"` | `GET /batches/{id}` | 3 giây | `ai_done` hoặc `failed` |
| `in_cvat` (bảng task) | `GET /batches/{id}` | 30–60 giây hoặc nút "Làm mới" | rời trang |

Pipeline thật chạy CPU khoảng vài giây/ảnh → batch 50 ảnh mất vài phút; tắt server giữa chừng thì Backend tự chạy tiếp khi bật lại.

---

## 8. Trang So sánh – hiển thị số

| Ô | Lấy từ | Khi `null` |
|---|---|---|
| mIoU Baseline / Pilot | `branches.*.miou` (0..1, hiện %) | "Chưa có GT" (batch không thuộc split có GT) |
| Clicks/object | `branches.*.clicks_per_object` | "Chưa có log" (log sự kiện CVAT rỗng) |
| Giây/object | `branches.*.seconds_per_object` | "Chưa có log" |
| Time saved % | `time_saved_pct` | "Chưa có mốc Baseline" – gợi ý chạy 1 batch thí nghiệm |
| Mốc Baseline | `baseline_source` | `this_batch`: "Cùng batch"; `reference`: "Lấy từ batch #`batch_id`" (link); null: không hiện cột Baseline |
| Pilot theo màu | `pilot_by_risk.*.seconds_per_object` | "–" (màu không có task hoặc chưa có log) |
| mIoU theo lớp | `per_class` (8 lớp, giá trị 0..1) | ô trống |
| AI so với nhãn cuối | `ai_vs_final.by_risk` – cột stacked giữ/sửa/xóa/thêm; `edit_rate` | Khối "Chưa có số liệu" |
| Cảnh báo Xanh (Cổng D) | `ai_vs_final.escalated_all_green = true` → banner "Mẫu Xanh lỗi `green_sample_error_rate`% > 5% – duyệt toàn bộ ảnh Xanh" | – |
| mIoU mask AI theo màu (F09) | `GET /experiments/qc_by_risk` | "Chưa có số liệu" |
| Đường công sức, v0/v1, oracle (F10) | `GET /experiments/effort_curve` / `gold_v0_v1` / `oracle_box` | "Chưa có số liệu" |

**Phân biệt `null` và `0`:** từ bản này Backend trả `null` khi chưa có dữ liệu (không có log, không có GT, chia cho 0);
`0` là số đo thật. Đừng hiển thị `null` thành `0`.

Hình dạng file thí nghiệm (Pipeline viết, SRS 5.4 – mới có mẫu đầy đủ cho `qc_by_risk`, các file khác dựng theo khung này):

```json
// effort_curve
{"generated_at": "…", "model_version": "v0",
 "rule":    [{"review_pct": 10, "leak_pct": 8.1}, …],
 "learned": [{"review_pct": 10, "leak_pct": 5.2}, …]}
// oracle_box
{"generated_at": "…", "model_version": "v0", "pipeline_miou": 0.61, "oracle_miou": 0.83,
 "per_class": {"car": {"pipeline": 0.7, "oracle": 0.9}}}
// gold_v0_v1
{"generated_at": "…", "model_version": "v1", "v0": {"miou": 0.58, "per_class": {}},
 "v1": {"miou": 0.63, "per_class": {}}, "active": "v1"}
```

---

## 9. Deploy (ảnh hưởng trực tiếp tới Frontend)

- Cookie phiên: `HttpOnly; SameSite=Lax; Path=/`, `Secure` khi `SESSION_COOKIE_SECURE=1`, hạn 7 ngày.
  **`SameSite=Lax` → web và API phải cùng site** (cùng tên miền gốc, ví dụ `m26.example.com` và `api.m26.example.com`,
  hoặc cùng một domain với reverse proxy `/api`). Khác site (ví dụ web trên `*.vercel.app`, API trên `*.trycloudflare.com`)
  thì trình duyệt **không gửi cookie** → mọi request 401 và ảnh overlay không hiện.
- Local: `http://localhost:5173` gọi `http://localhost:8000` là cùng site → chạy được. Dùng đúng `localhost`, đừng trộn `127.0.0.1`.
- Domain web demo phải nằm trong `CORS_ORIGINS` của Backend (phân cách dấu phẩy); `localhost:5173` luôn được phép.
- Không gọi thẳng CVAT từ trình duyệt; không lưu token CVAT phía client.

---

## 10. Hạn chế hiện tại (đến khi Pipeline xong – GĐ7)

| Điểm | Ảnh hưởng tới giao diện |
|---|---|
| `M26_FAKE_PIPELINE=1`: box/mask/rủi ro là số giả | Dựng giao diện bình thường; số không có ý nghĩa |
| `ai_vs_final.approx = true` khi Backend chạy Pipeline giả (so box, không so mask) | Ghi chú nhỏ "số xấp xỉ" cạnh khối AI so với nhãn cuối |
| `qc_model = null` khi chưa train model chấm nhãn | Hiện "QC theo luật" |
| `experiments/results/*.json` chưa có | 17 trả 404 → "Chưa có số liệu" |
| Log sự kiện CVAT (việc A-03) chưa xác nhận | clicks/giây có thể `null` |

---

## 11. Checklist nghiệm thu Frontend

- [ ] Mọi request `credentials: "include"`; request ghi có `X-Requested-With: m26-web`.
- [ ] 401 ở bất kỳ đâu → về `/login`; sau đăng nhập quay lại trang trước.
- [ ] Ẩn Đăng ký khi `allow_signup = false`.
- [ ] Trang Kết nối CVAT: không bao giờ hiện lại token; trạng thái `invalid` có cảnh báo.
- [ ] Nút "Đẩy lên CVAT" khóa + link sang Kết nối CVAT khi chưa nối (F14).
- [ ] Mỗi nút chỉ bật theo bảng mục 3.1; 409 → toast + tải lại batch.
- [ ] `ai_running` → thanh tiến độ, hỏi lại 3 giây, dừng khi xong/failed; `failed` hiện `error`.
- [ ] Bảng task CVAT và form làm tay dựa vào kind thực tế (batch thường không có `baseline`).
- [ ] Phân loại: 3 tab có số đếm, lọc mẫu duyệt, 24 ảnh/trang, sắp rủi ro cao trước, mở CVAT ở tab mới.
- [ ] So sánh: `null` hiển thị đúng thông báo, không thành `0`; ghi rõ nguồn mốc Baseline; banner cảnh báo Xanh.
- [ ] Chạy trọn luồng với `postman/run_api_mockcvat.py` (đăng ký → nối CVAT giả → batch `manual5` → … → So sánh).
