# Backend – API M26 (SRS 2.5)

Phụ trách: **nhóm Backend**. Chỉ sửa trong thư mục này (và `docker-compose.yml` ở gốc repo).
Yêu cầu: `docs/SRS_M26.md` **bản 2.5** – mục 6 (API, bảng), 8 (CVAT), 9.1 (chỉ số), **10.1 (bảo mật SEC-01…14)**.
Kế hoạch: `docs/superpowers/plans/2026-12-06-backend-db.md` (phần 1) và `…-backend-db-phan2.md` (phần 2).
Bàn giao: `docs/ban-giao-backend.md`.

Backend là lớp **mỏng**: người dùng đăng nhập (email + mật khẩu), nối CVAT của mình bằng access token
(lưu mã hóa), tạo batch → gọi `m26pipeline` chạy AI → đẩy task lên **CVAT của chính họ** → lấy kết quả → đo.
PostgreSQL 16 (hoặc 17), không hàng đợi, không Alembic.

## Cấu trúc

```
backend/
├── app/
│   ├── main.py          tạo app, CORS, middleware bảo mật, khởi động (tạo/nâng cấp bảng, nạp model, khôi phục batch)
│   ├── config.py        đọc .env ở gốc repo
│   ├── errors.py        lỗi → {"detail": "..."}: 401 403 404 409 413 422 429 502
│   ├── security.py      argon2id, token phiên, Fernet cho token CVAT, chống SSRF, giới hạn thư mục, lọc bí mật
│   ├── auth.py          phiên cookie m26_session + dependency CurrentUser
│   ├── middleware.py    chống CSRF (Origin / X-Requested-With) + header bảo mật
│   ├── schemas.py       model Pydantic cho mọi đầu vào/đầu ra (khớp api-examples/)
│   ├── db/              schema.sql · session.py · repo_*.py (SQL thuần, mọi truy vấn lọc theo chủ)
│   ├── routers/         health · auth · me · batches · images · cvat · metrics · experiments
│   └── services/        batches · runner (chạy AI nền) · pipeline (+ fake_pipeline) · storage · uploads
│                        cvat_conn (kết nối CVAT) · cvat_client (cvat-sdk theo người dùng) · cvat_flow
│                        measure · ai_final · models_seed · states
├── api-examples/        00-error … 26-batch-upload.json  ← hợp đồng H2 cho Frontend
├── scripts/             dev_db.py (tạo bảng, tạo tài khoản) · seed_demo.py (dữ liệu mẫu đầy đủ cho FE)
│                        smoke_pipeline.py (Pipeline thật qua API) · check_cvat_events.py (A-03) · push_merge_main.sh
├── postman/             collection Postman + CVAT giả để test tay (xem postman/README.md)
└── tests/               230 test (xem docs/ban-giao-backend.md)
```

## API (26 endpoint)

Công khai: **1, 19, 20**. Còn lại cần cookie phiên (thiếu → 401). Tài nguyên của người khác → 404.

| # | Endpoint | # | Endpoint |
|---|---|---|---|
| 1 | `GET /health` | 14 | `POST /batches/{id}/cvat/upload` |
| 2 | `POST /batches` | 15 | `POST /batches/{id}/measure` |
| 3 | `GET /batches` | 16 | `GET /metrics/compare?batch_id=` |
| 4 | `GET /batches/{id}` | 17 | `GET /experiments/{name}` |
| 5 | `GET /batches/{id}/invalid` | 18 | `GET /models` |
| 6 | `POST /batches/{id}/run` | 19 | `POST /auth/register` |
| 7 | `GET /batches/{id}/images?risk=&sample=&page=&size=` | 20 | `POST /auth/login` |
| 8 | `GET /images/{id}` | 21 | `POST /auth/logout` |
| 9 | `GET /images/{id}/overlay` | 22 | `GET /auth/me` |
| 10 | `GET /images/{id}/cvat-url?branch=pilot\|baseline` | 23 | `PUT /me/cvat` |
| 11 | `POST /batches/{id}/cvat/push` | 24 | `GET /me/cvat` |
| 12 | `PUT /batches/{id}/cvat/tasks` | 25 | `DELETE /me/cvat` |
| 13 | `POST /batches/{id}/cvat/pull` | 26 | `POST /batches/upload` (P1) |

JSON mẫu từng endpoint: `api-examples/` (Frontend copy sang `frontend/src/mocks/`). Tài liệu tự sinh: `/docs`.

**Frontend cần biết** (đầy đủ: `docs/ban-giao-frontend.md`): gọi API với `credentials: "include"`; mọi request ghi gửi kèm header
`X-Requested-With: m26-web` (hoặc chạy đúng origin trong `CORS_ORIGINS`); 401 → trang Đăng nhập;
409 có chữ "Kết nối CVAT" → dẫn sang trang Kết nối CVAT.

## Chạy (Windows, Git Bash, trong thư mục `backend`)

```bash
# 1. PostgreSQL: docker compose up -d db (ở gốc repo) HOẶC PostgreSQL cài sẵn (xem DATABASE_URL)
# 2. Môi trường (1 lần)
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt -e ../pipeline
# 3. Kiểm tra
.venv/Scripts/python -m pytest -q                       # 230 passed (không cần model AI)
# 4. Chạy API → http://localhost:8000/docs
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

### Chạy với Pipeline THẬT (máy thí nghiệm/demo)

1. `.venv/Scripts/python -m pip install -e "../pipeline[ai]"` (torch, ultralytics, pycocotools…; CPU chạy được).
2. Bộ model (leader Pipeline gửi, không có trong repo), đi **cùng nhau**:
   `models/finetuned/v8.pt` · `models/finetuned/sam_v8/sam2.1_t.pt` · `models/qc/qc-8.joblib`;
   v0 (dự phòng): `cd ../pipeline && ../backend/.venv/Scripts/python scripts/p1_download_models.py`.
3. `.env`: `M26_FAKE_PIPELINE=0`. Khởi động lại API → log không có dòng "thiếu file …" và `GET /models` thấy
   `v8` + `qc-8` là `active` (lấy theo `experiments/results/gold_v0_v1.json`: `active`, `active_qc`).
4. Kiểm tra cả chuỗi Backend ↔ Pipeline **qua API** (YOLO-World → Cổng B → SAM2 → Cổng C → overlay → COCO →
   đo `compute_miou` / `parse_cvat_logs` / `compare_ai_final`), CVAT giả trong script:
   ```bash
   .venv/Scripts/python -m scripts.smoke_pipeline --split experiment -n 5    # có GT → có mIoU
   .venv/Scripts/python -m scripts.smoke_pipeline --image-dir lo-thu         # ảnh trong data/import/lo-thu/
   ```
   In bảng PASS/FAIL theo yêu cầu Pipeline 08/12 (model active, mask thật, ảnh đêm, overlay, `ai_vs_final` đủ 3 màu
   theo mask, `confirmed_images.txt`, gold_hard bị chặn), thoát mã 1 nếu có FAIL. Batch `smoke-…` của tài khoản
   `smoke@m26.vn` / `SmokeTest@2026` giữ lại để xem trên web (`localhost:5173`).
5. Thử tay trên web/Postman: tạo batch split `experiment` → Chạy AI (CPU vài giây/ảnh, `progress` tăng dần) →
   Phân loại: overlay có mask, ảnh đêm có lý do `night` → Đẩy CVAT thật → sửa → Lấy kết quả → Đo → So sánh
   (`ai_vs_final.approx = false`).

Thiếu `CVAT_TOKEN_KEY` trong `.env` → backend **dừng ngay khi khởi động** kèm lệnh tạo khóa (SEC-06).

## Biến `.env` (copy `.env.example` ở gốc repo → `.env`)

| Biến | Dùng cho |
|---|---|
| `DATABASE_URL`, `TEST_DATABASE_URL` | PostgreSQL chính / cho pytest (pytest tự tạo DB test) |
| `CVAT_TOKEN_KEY` | **Bắt buộc.** Khóa Fernet mã hóa token CVAT của người dùng. Mất/đổi → mọi người nối lại CVAT |
| `CVAT_ALLOWED_HOSTS` | Server CVAT được phép nối (mặc định `cvat.edufun.ai,app.cvat.ai`) |
| `ALLOW_INSECURE_CVAT` | `1` = cho phép `http://localhost` (CVAT cài trên máy, chỉ dev) |
| `SESSION_COOKIE_SECURE` | `1` khi chạy HTTPS (deploy) |
| `ALLOW_SIGNUP` | `0` = tắt tự đăng ký (tạo tài khoản bằng `scripts.dev_db --create-user`) |
| `M26_IMPORT_ROOT` | Gốc duy nhất cho `image_dir` và ảnh tải lên (mặc định `data/import`) |
| `CORS_ORIGINS` | Domain web demo (phân cách dấu phẩy) |
| `M26_FAKE_PIPELINE` | `1` = **luôn** Pipeline giả (máy FE/dev, dữ liệu mẫu); `0` = **luôn** Pipeline thật (thí nghiệm/demo – thiếu thư viện/model thì báo lỗi, không lặng lẽ dùng số giả) |
| `CVAT_URL`, `CVAT_TOKEN` | Chỉ cho `scripts/check_cvat_events.py` (A-03). API không dùng |
| `M26_STORAGE`, `S3_*`, `M26_USER_QUOTA_MB` | Lưu ảnh lên cloud – xem mục dưới |
| `M26_DEMO_PASSWORD` | Mật khẩu tài khoản `demo@m26.vn` do `scripts.seed_demo` tạo (≥ 8 ký tự) |

## Dữ liệu và tài khoản

```bash
.venv/Scripts/python -m scripts.dev_db                       # tạo/nâng cấp bảng (an toàn, chạy lại được)
.venv/Scripts/python -m scripts.seed_demo                    # DỮ LIỆU MẪU ĐẦY ĐỦ (khuyên dùng, xem dưới)
.venv/Scripts/python -m scripts.seed_demo --reset            # xóa dữ liệu mẫu (DB + file) rồi nạp lại
.venv/Scripts/python -m scripts.dev_db --seed                # (cũ) dòng DB để xem cấu trúc, không có file ảnh
.venv/Scripts/python -m scripts.dev_db --clear-demo          # xóa dữ liệu mẫu, giữ dữ liệu thật
.venv/Scripts/python -m scripts.dev_db --create-user a@b.vn  # tạo tài khoản (mật khẩu ngẫu nhiên in 1 lần)
.venv/Scripts/python -m scripts.check_cvat_events            # A-03: token có tải được log sự kiện CVAT không
```

Xem/sửa dữ liệu bằng pgAdmin: database `m26`, user `m26`. Bảng `cvat_connections.token_enc` là bản mã –
token gốc không bao giờ nằm trong DB.

### Dữ liệu mẫu cho Frontend (`scripts.seed_demo`)

Nạp **qua đúng các API** (Pipeline giả + CVAT giả trong script, xác định theo tên ảnh – chạy lại ra y hệt):
tài khoản `demo@m26.vn` (mật khẩu = `M26_DEMO_PASSWORD` trong `.env`) và 6 batch phủ mọi trạng thái:

| Batch | Trạng thái | Dùng để dựng |
|---|---|---|
| `demo-1-moi-tao` | `validated` | Nút Chạy AI, bảng 2 ảnh bị Cổng A loại (`blurry`, `wrong_size`) |
| `demo-2-ai-xong` | `ai_done` | Phân loại Đỏ/Vàng/Xanh, overlay, chi tiết ảnh |
| `demo-3-tren-cvat` | `in_cvat` | Bảng task CVAT (2 job/task), link mở CVAT, nút Lấy kết quả / Upload tay |
| `demo-4-thi-nghiem` | `measured` | So sánh có Baseline cùng batch (`this_batch`), time saved ≈ 75 %, `ai_vs_final` |
| `demo-5-thuong-da-do` | `measured` | Batch thường, mốc Baseline lấy từ demo-4 (`reference`) |
| `demo-6-loi` | `failed` | Thông báo lỗi + nút Chạy AI lại |

- Ảnh tổng hợp nằm ở `data/import/demo-m26/`; link CVAT trỏ `cvat.edufun.ai` nhưng task **không tồn tại**;
  kết nối CVAT của demo ở trạng thái `invalid` (web hiện "nối lại"). Không có GT → `miou = null`.
- DB đã có dữ liệu mẫu (vd DB cloud do máy khác nạp) → script **chỉ tạo file** trong `data/` của máy đang chạy.

## Lưu ảnh lên cloud (Backblaze B2 / Cloudflare R2, miễn phí dưới 10 GB)

Vấn đề cũ: DB dùng chung chỉ lưu đường dẫn, ảnh/overlay nằm trong `data/` của máy đã tạo batch → máy khác 404.
Bật `M26_STORAGE=s3`: ảnh tải lên, overlay, COCO, export CVAT được đẩy lên bucket riêng tư; máy thiếu file tự tải về
`data/` khi cần; web xem ảnh qua link ký tạm (bucket không public). Code dùng chuẩn S3 nên B2 và R2 như nhau.

**Tạo bucket Backblaze B2 (0 đ, không cần thẻ):**
1. <https://www.backblaze.com/sign-up/cloud-storage> → đăng ký → **Buckets → Create a Bucket**: tên vd `m26-images`,
   **Private**, tắt mã hóa/khóa object (không cần).
2. Ghi lại **Endpoint** của bucket (vd `s3.us-west-004.backblazeb2.com`) → vùng là phần giữa (`us-west-004`).
3. **Application Keys → Add a New Application Key**: chỉ cho bucket `m26-images`, quyền **Read and Write** →
   copy `keyID` và `applicationKey` (chỉ hiện 1 lần).
4. `.env`:
   ```env
   M26_STORAGE=s3
   S3_ENDPOINT=https://s3.us-west-004.backblazeb2.com
   S3_REGION=us-west-004
   S3_BUCKET=m26-images
   S3_ACCESS_KEY_ID=<keyID>
   S3_SECRET_ACCESS_KEY=<applicationKey>
   ```
   (Cloudflare R2: `S3_ENDPOINT=https://<account_id>.r2.cloudflarestorage.com`, `S3_REGION=auto`, token R2 quyền
   Object Read & Write cho 1 bucket.)
5. `pip install -r requirements.txt` (thêm `boto3`) → khởi động lại Backend. Thiếu biến → Backend dừng và báo thiếu gì.
6. Đưa ảnh batch cũ lên (chạy trên **từng máy** đã tạo batch, không xóa file local):
   ```bash
   .venv/Scripts/python -m scripts.migrate_to_cloud            # chạy thử: liệt kê
   .venv/Scripts/python -m scripts.migrate_to_cloud --apply    # đẩy thật
   ```

Lưu ý: `M26_IMPORT_ROOT` phải nằm trong `data/` (mặc định `data/import`) thì ảnh tải lên mới lên cloud. Mọi máy dùng
chung một DB phải dùng chung bucket và `S3_PREFIX`. Trang web **Ảnh của tôi** (`/my-images`) hiện dung lượng, hạn mức
(`M26_USER_QUOTA_MB`, mặc định 2 GB) và cho xóa batch (`DELETE /batches/{id}`, không xóa task trên CVAT).

## PostgreSQL cloud dùng chung (Neon, miễn phí)

Để Frontend chạy Backend trên máy họ mà vẫn thấy cùng dữ liệu. Gói Free của Neon: 1 GB/project, 100 CU-giờ/tháng,
tự ngủ sau 5 phút không dùng (request đầu tiên sau đó chậm thêm vài trăm ms).

**Một người làm (chủ Backend):**
1. Vào <https://console.neon.tech/signup> → đăng ký (GitHub/Google) → **Create project**: tên `m26`,
   Postgres **17**, region **AWS Asia Pacific (Singapore)**.
2. **Connect** → tắt **Connection pooling** (Backend đã có pool riêng) → copy chuỗi `postgresql://…?sslmode=require…`.
3. Tạo khóa CVAT chung (nếu chưa có): `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
4. `.env` của mình: `DATABASE_URL=<chuỗi Neon>`, `CVAT_TOKEN_KEY=<khóa chung>`, `M26_DEMO_PASSWORD=<mật khẩu demo>`.
   **Giữ** `TEST_DATABASE_URL` ở `localhost` (pytest xóa sạch bảng – đã có chốt chặn).
5. Tạo bảng + dữ liệu mẫu:
   ```bash
   .venv/Scripts/python -m scripts.dev_db          # in "Đã tạo/kiểm tra các bảng trong ep-…neon.tech/neondb"
   .venv/Scripts/python -m scripts.seed_demo
   ```
6. Gửi 3 giá trị `DATABASE_URL`, `CVAT_TOKEN_KEY`, `M26_DEMO_PASSWORD` cho thành viên qua kênh riêng
   (tin nhắn riêng / trình quản lý mật khẩu) – **không** commit, không dán vào issue/chat nhóm.
   Có thể tạo role riêng cho từng người trong Neon (Roles) để thu hồi khi cần.

**Mỗi thành viên (Frontend):** clone repo → `.env` từ `.env.example` + 3 giá trị trên → cài `backend/.venv` theo
mục "Chạy" → `.venv/Scripts/python -m scripts.seed_demo` (DB đã có dữ liệu → chỉ tạo ảnh/overlay/file kết quả
trong `data/` của máy họ) → `.venv/Scripts/python -m uvicorn app.main:app --port 8000` → web `localhost:5173`.

Lưu ý:
- DB lưu đường dẫn file **tương đối theo `data/`** nên máy nào cũng mở được overlay của dữ liệu mẫu. Batch thật
  một người tự tạo thì ảnh chỉ có trên máy người đó (máy khác thấy dòng trong danh sách nhưng overlay 404) –
  dữ liệu dùng chung nên giới hạn ở dữ liệu mẫu; demo chính thức chạy **một** Backend.
- Mọi máy trỏ cùng DB phải cùng `CVAT_TOKEN_KEY`, nếu không token CVAT người khác lưu sẽ không giải mã được.
- Muốn mang cả dữ liệu đang có trên máy lên Neon: làm **thay cho bước 5**, khi DB Neon còn trống
  `pg_dump --no-owner --no-acl -d "postgresql://m26:…@localhost:5432/m26" | psql "<chuỗi Neon>"`
  (dùng `pg_dump`/`psql` bản 17 đi kèm PostgreSQL đã cài), sau đó mới `scripts.seed_demo`. File trong `data/`
  không đi theo – chỉ dữ liệu mẫu tạo lại được bằng script.

## Quy tắc

- Chỉ `from m26pipeline import ...`; ngoại lệ `m26pipeline.types`, `m26pipeline.config` (SRS 6.2).
- Mọi truy vấn batch/ảnh/task/chỉ số dùng `get_owned(…, user_id)`; `get_any` chỉ cho việc chạy nền.
- Endpoint dùng DB qua `conn: Conn` (commit trước khi trả phản hồi) và người dùng qua `user: CurrentUser`.
- Đổi bảng → sửa `app/db/schema.sql` (thêm cột bằng `ADD COLUMN IF NOT EXISTS`) **và** SRS 6.4.
- Không log/trả mật khẩu, cookie, token. Lỗi từ CVAT đi qua `redact`.

## Deploy demo (HTTPS bắt buộc – NFR-11)

1. Máy demo: Python 3.12, PostgreSQL, repo + `.env` riêng (tự điền, không gửi qua chat); sao lưu `CVAT_TOKEN_KEY` an toàn.
2. Copy `data/outputs/`, `data/splits/`, `data/processed/gt_coco_*.json`, `models/` nếu cần.
3. `.env`: `SESSION_COOKIE_SECURE=1`, `CORS_ORIGINS=https://<web demo>`, `ALLOW_SIGNUP=0` nếu demo công khai.
4. Chạy `uvicorn app.main:app --host 127.0.0.1 --port 8000` sau một reverse proxy HTTPS (Caddy, hoặc Cloudflare Tunnel cho domain demo).
5. Kiểm tra từ máy khác: `GET https://<api>/health` → 200; đăng nhập → cookie có `Secure`.

## API Frontend đề xuất thêm (theo Figma, chưa bắt buộc)

Frontend (`frontend/README.md` mục "Khác với bản vẽ Figma") **đã chạy đủ với 26 API hiện có**. Các phần dưới đây của Figma
đang bị bỏ vì thiếu API; Backend thêm cái nào thì Frontend bật phần đó. Mọi API mới vẫn theo quy tắc trên: `get_owned`,
lỗi `{detail}`, không trả token.

| Ưu tiên | API đề xuất | Trả về | Dùng cho (Figma) |
|---|---|---|---|
| P1 | `GET /batches/{id}/events?after=<id>` | `[{id, at, level: info\|warn\|error, step, message}]` – nhật ký chạy batch (bắt đầu/xong từng bước, số ảnh, lỗi đã `redact`) | Khung log ở Trang 3 "Tiến trình batch" |
| P1 | Thêm `step` vào `StatusOut`/`BatchDetail` khi `ai_running`: `detect \| qc_boxes \| segment \| qc_masks` | chuỗi | Thanh bước chi tiết Validation · YOLO · QC1 · SAM2 · QC2 |
| P2 | `GET /images/{id}/overlay?layers=box,ai,fixed,gt` | PNG như #9, chỉ vẽ các lớp được chọn (`fixed` = mask cuối sau CVAT, có từ `results_pulled`; `gt` nếu có GT) | Nút bật/tắt lớp ở Trang 5 và trang "So sánh trượt" AI ↔ đã sửa |
| P2 | `GET /batches/{id}/images` nhận thêm `cls=<lớp>`, `order=qc_score\|n_objects`, `reviewed=true\|false` | như #7 | Bộ lọc Lớp / Sắp xếp / Trạng thái duyệt ở Trang 4 |
| P2 | Thêm vào `#16`: `per_class[].clicks_per_object` (Pilot, Baseline) và `per_annotator: [{user, branch, objects, sec_per_object, clicks_per_object}]` (tên người làm lấy từ log CVAT) | số, `null` khi chưa có log | Biểu đồ clicks theo lớp, bảng theo annotator ở Trang 6 |
| P3 | `GET /stats/overview` | `{batches_by_status, images_total, objects_total, last_measured_batch_id}` | Tổng quan: thay vì Frontend tự gộp từ `/batches` + `#16` |
| P3 | `invalid_count` trong `BatchSummary` | số | Cột "ảnh loại" ở danh sách batch mà không gọi #5 cho từng batch |
| P3 | `POST /models/{name}/activate` | 409 nếu model không tốt hơn model đang dùng trên test vàng (`gold_v0_v1`) | Nút "Triển khai" ở Trang 7 – **chỉ làm nếu nhóm đồng ý**; hiện model do Pipeline chốt |

Không đề xuất API sửa ngưỡng Cổng C hay tỉ lệ mẫu duyệt: theo quy trình, ngưỡng chốt từ seed và giữ cố định.
