# Backend + PostgreSQL M26 – Kế hoạch triển khai theo giai đoạn và commit

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> **Cách đọc:** kế hoạch có 7 giai đoạn (GĐ0–GĐ6). Mỗi giai đoạn gồm nhiều **commit**, mỗi commit là một task (viết test → thấy test hỏng → cài đặt → test qua → commit). Cuối mỗi giai đoạn có **CỔNG KIỂM TRA**: chưa qua hết thì **không** bắt đầu giai đoạn sau. **Chỉ commit trên máy, KHÔNG push** – người dùng tự push tối nay.

> ⚠ **Cập nhật SRS 2.5 (2026-12-06):** GĐ0–GĐ2 của file này đã xong. **GĐ3–GĐ6 bị thay bằng** `2026-12-06-backend-db-phan2.md` (người dùng cá nhân, đăng nhập, kết nối CVAT riêng, bảo mật SEC-01…14). Phần GĐ3–GĐ6 bên dưới chỉ để tham khảo.

**Goal:** Dựng PostgreSQL + FastAPI cho M26: đủ 18 endpoint của hợp đồng H2 (SRS 6.3), JSON khớp `backend/api-examples/`, chạy trọn luồng batch `created → measured` với Pipeline giả và CVAT giả, sau đó nối Pipeline thật và CVAT 2.76.

**Architecture:** 3 tầng: `routers/` (HTTP, mã 404/409/422/502) → `services/` (máy trạng thái batch, adapter `m26pipeline`, adapter `cvat-sdk`, file `data/`) → `db/` (SQL thuần qua psycopg 3, bảng tạo bằng `schema.sql` khi khởi động). Phản hồi đi qua model Pydantic; test hợp đồng so khóa phản hồi với file JSON mẫu. Pipeline và CVAT nằm sau adapter để test thay bằng bản giả.

**Tech Stack:** Python 3.12 · FastAPI · Pydantic v2 + pydantic-settings · psycopg 3 (`psycopg[binary,pool]`) · PostgreSQL 16 (docker compose) · `cvat-sdk==2.76.0` · pytest + httpx · Pillow · `m26pipeline` (`pip install -e ../pipeline`, hợp đồng 1.1.0)

**Spec:** `docs/SRS_M26.md` (v2.3, sẽ nâng 2.4 ở GĐ0) · `pipeline/m26pipeline/types.py` · `pipeline/configs/default.yaml` · `pipeline/m26pipeline/config.py`

---

## Phần A. Kết quả kiểm tra mô tả công việc

Mô tả công việc Backend trong SRS **đủ để bắt đầu**. Các chỗ lệch/thiếu dưới đây được xử lý trong kế hoạch (cột cuối). Mục ⚠ đổi SRS → làm ở GĐ0 trước khi viết code.

| # | Vấn đề | Ở đâu | Xử lý |
|---|---|---|---|
| G1 | `backend/README.md` còn ghi SQLite/JSON, 6 API | README | Commit 1.1 viết lại |
| G2 | `cvat-sdk>=2.10` (SRS chốt `==2.76.0`); thiếu driver Postgres, `pydantic-settings`, `python-multipart` (endpoint 14 lỗi khi khởi động), pytest/httpx | requirements | Commit 1.1 |
| G3 ⚠ | `images.frame_index` 1 cột, nhưng ảnh nằm ở 2 task (Pilot theo màu + Baseline), thứ tự frame khác nhau → không map log → ảnh, link Baseline sai | SRS 6.4 | 2 cột `pilot_frame`, `baseline_frame` |
| G4 ⚠ | SRS 9.2 chia nửa H1/H2 chéo người, SRS 8.2 không nói job theo nửa, DB không có cột nửa | SRS 8.2, 9.2, 6.4 | `images.half`; Pipeline cấp `data/splits/experiment_H1.txt`, `experiment_H2.txt` (**phải là `.txt`** vì `.gitignore` chỉ cho commit `data/splits/*.txt`); mỗi task 2 job theo nửa qua `job_file_mapping` |
| G5 ⚠ | `cvat_tasks.job_ids` là list số, task nhiều job thì không biết frame thuộc job nào | SRS 6.4 | Cột `jobs jsonb` `[{id,start_frame,stop_frame,stage,state}]`; API vẫn trả `job_ids: [int]` |
| G6 | Batch từ `image_dir` không có GT | FR-B09 | `miou: null` |
| G7 | Khởi động lại khi `ai_running` | NFR-04 | → `failed`, `error="server_restarted"`; Chạy lại chỉ chạy ảnh chưa có `risk` |
| G8 | Thiếu `updated_at`, lỗi từng ảnh, index, CHECK | SRS 6.4 | Thêm `batches.updated_at`, `images.error`, index, CHECK |
| G9 | Không có biến CORS cho domain demo | SRS 6.2 | `CORS_ORIGINS` trong `.env.example` |
| G10 | `objects`, `annotators` của compare không rõ nguồn | SRS 6.3 | `objects` = số annotation trong COCO cuối; `annotators` = các `annot_stats.annotator` khác nhau |
| G11 | Endpoint 17 nhận tên tự do | FR-B11 | Danh sách trắng 5 tên + `compare_<số>` |
| G12 | Lỗi CVAT/mạng chưa có mã | SRS 6.2 | 502 `{"detail"}` |

Đã bị gạt (không làm): Alembic, Celery/Redis, R2/S3, đăng nhập, vẽ mask trên web, webhook CVAT, API xóa batch.

---

## Global Constraints

- PostgreSQL 16 qua `docker compose` ở gốc repo; `DATABASE_URL` mặc định `postgresql://m26:m26@localhost:5432/m26`; test dùng `TEST_DATABASE_URL` mặc định `postgresql://m26:m26@localhost:5432/m26_test`.
- Bảng tạo bằng `backend/app/db/schema.sql` (`CREATE TABLE IF NOT EXISTS`) khi khởi động. **Không Alembic.** Không tạo file `.sql` nào khác (`.gitignore` chặn `*.sql` trừ `schema.sql`).
- Chỉ `from m26pipeline import ...`; ngoại lệ được phép: `from m26pipeline.types import to_dict, ImageQC, MaskResult, Box, RLE, ValidationResult, AnnotStats, EvalResult` và `from m26pipeline.config import SPLIT_IMAGE_DIRS, PROCESSED_DIR, SPLITS_DIR, PRETRAINED_DIR, FINETUNED_DIR, QC_MODELS_DIR` (README Pipeline cho phép `types.to_dict`; `config` cần cho đường dẫn – ghi vào CHANGELOG nhờ Pipeline xác nhận ở GĐ0).
- `cvat-sdk==2.76.0`. Token chỉ đọc `.env` (`CVAT_URL`, `CVAT_TOKEN`); không log, không lưu DB, không in ra lỗi.
- JSON `snake_case`; thời gian ISO 8601 UTC dạng `2026-12-08T09:00:00Z`. Lỗi luôn `{"detail": "..."}`: 404 không có · 409 sai trạng thái · 422 dữ liệu vào sai · 502 CVAT lỗi.
- Trạng thái batch: `created, validated, ai_running, ai_done, in_cvat, results_pulled, measured, failed`.
- Kind task: `pilot_red, pilot_yellow, pilot_green, baseline`; tên task `<tên batch>_<kind>`; project CVAT `M26`; COCO 1.0.
- Thứ tự frame Pilot: `qc_score` tăng dần; Baseline: `file_name` tăng dần; có nửa → `(half, khóa trên)`. Link `{CVAT_URL}/tasks/{task}/jobs/{job}?frame={n}`.
- Ngưỡng lấy từ `m26pipeline.load_config()`; không viết số cứng.
- `M26_FAKE_PIPELINE=1` → hàm Pipeline báo `NotImplementedError` thì dùng kết quả giả xác định (theo md5 tên ảnh).
- Overlay: `data/outputs/<batch_id>/overlay/<tên ảnh không đuôi>.png`; COCO đẩy CVAT: `data/outputs/<batch_id>/coco_<kind>.json`; export: `data/cvat_exports/<batch_id>/<kind>_annotations.json`, `<kind>_events.json`.
- CORS: `http://localhost:5173` + các giá trị `CORS_ORIGINS` (phân cách dấu phẩy).
- Backend viết theo hợp đồng `"1.1.0"`; lệch `m26pipeline.CONTRACT_VERSION` → `logging.warning` khi khởi động.
- Git: nhánh `nam/backend-db-api` (SRS 11.6: `<tên>/<thư mục>-<việc>`); commit dạng `type(backend): mô tả`; **chỉ `git add` đúng các file trong mục Files của commit**, không `git add -A`/`git add .`, không `git add -f`; **không push**.

## Review Focus

1. **Server tắt khi đang chạy AI rồi bật lại** → batch không kẹt `ai_running`; Chạy lại không nhân đôi `predictions`. Test: Commit 2.3 `test_restart_marks_failed_and_resume_no_duplicates`.
2. **Bấm nút 2 lần / sai thứ tự** → 409, không tạo task CVAT trùng. Test: Commit 2.2 `test_transition_matrix`, Commit 3.2 `test_push_twice_409`.
3. **Batch thư mục ảnh không có GT** → Đo vẫn xong, `miou` null. Test: Commit 4.2 `test_measure_without_gt`.
4. **Ảnh không có object** (`objects=[]`, đỏ) → vẫn lưu, có overlay, không 500. Test: Commit 2.3 `test_image_without_objects`.
5. **Upload tay thiếu kind / JSON hỏng** → 422, giữ `in_cvat` đến khi đủ kind. Test: Commit 4.1 `test_upload_partial_then_complete`, `test_upload_invalid_json_422`.

---

## Cấu trúc file đích

```
docker-compose.yml
backend/
├── README.md · requirements.txt · pytest.ini
├── app/
│   ├── main.py            app, CORS, handler lỗi, lifespan (init schema, recover, seed models, cảnh báo contract)
│   ├── config.py          Settings + get_settings()
│   ├── errors.py          NotFound, Conflict, BadGateway + đăng ký handler
│   ├── schemas.py         model Pydantic mọi phản hồi/đầu vào
│   ├── db/  schema.sql · session.py · repo_batches.py · repo_images.py · repo_cvat.py · repo_metrics.py · repo_models.py
│   ├── routers/  health.py · batches.py · images.py · cvat.py · metrics.py · experiments.py
│   └── services/ states.py · storage.py · pipeline.py · fake_pipeline.py · runner.py
│                 cvat_client.py · cvat_flow.py · measure.py · models_seed.py
├── api-examples/  01-health.json … 18-models.json
└── tests/  conftest.py · helpers.py · fakes.py · data/ · test_*.py
```

## Tổng quan giai đoạn và commit

| GĐ | Ngày | Commit | Cổng |
|---|---|---|---|
| 0 | 1 (sáng) | 0.1 `docs(srs)`: SRS 2.4 + `.env.example` | Nhóm đọc được SRS 2.4 |
| 1 | 1 | 1.1 hạ tầng · 1.2 DB + health · 1.3 hợp đồng H2 | Postgres chạy, schema, `/health`, 18 JSON mẫu |
| 2 | 2 | 2.1 adapter Pipeline · 2.2 batch · 2.3 chạy AI · 2.4 ảnh | Luồng `validated → ai_done` (giả) |
| 3 | 3 | 3.1 CVAT client · 3.2 push/tay/link | 4 task trên CVAT thật (5 ảnh) |
| 4 | 4–5 | 4.1 pull/upload · 4.2 đo/so sánh · 4.3 test toàn luồng | `created → measured` (giả) |
| 5 | 5–6 | 5.1 experiments/models/job | 18/18 endpoint |
| 6 | 5–7 | 6.1 chạy Pipeline thật · 6.2 deploy | Nghiệm thu SRS 12.1 phần Backend |

---

## Bước chuẩn bị (agent làm 1 lần trước GĐ0)

- [ ] **P1. Kiểm tra cây làm việc.** Chạy `git status --short` (trên Windows, bằng Git Bash). Nếu thấy hàng loạt file `M`, chạy `git diff --ignore-cr-at-eol --stat`: kết quả rỗng nghĩa là chỉ khác ký tự xuống dòng (CRLF/LF), không phải thay đổi thật → **không stage các file đó**. Nếu có thay đổi thật ở file kế hoạch sẽ sửa (`docs/SRS_M26.md`, `.env.example`, `pipeline/CHANGELOG.md`, `backend/README.md`, `backend/app/main.py`, `backend/requirements.txt`) → **DỪNG và hỏi người dùng** commit trước (hoặc cho phép gộp). Không tự commit hộ, không `git stash`, không `git checkout --`, không `git add -A`.
- [ ] **P2. Tạo nhánh:** `git switch -c nam/backend-db-api`. Kỳ vọng: `git branch --show-current` in `nam/backend-db-api`.
- [ ] **P3. Kiểm tra công cụ:** `docker --version`, `docker compose version`, `py -3.12 --version` (hoặc `python --version` = 3.12.x). Thiếu Docker → hỏi người dùng (phương án: cài PostgreSQL 16 bản Windows, tạo user/db `m26`). Không tự cài phần mềm hệ thống.
- [ ] **P4. Môi trường backend:** `cd backend && py -3.12 -m venv .venv` (`.venv/` đã bị `.gitignore` chặn). Các lệnh sau dùng `backend/.venv/Scripts/python`.

---

## GĐ0 – Chốt hợp đồng (SRS 2.4)

### Commit 0.1: `docs(srs): v2.4 – frame theo nhánh, job theo nửa, CORS, 502`

**Files:** Modify `docs/SRS_M26.md` (mục 6.2, 6.4, 8.2, 9.2, 14 + bảng phiên bản đầu file), `.env.example`, `pipeline/CHANGELOG.md` (dòng ghi chú Backend import `m26pipeline.config`/`types`).

- [ ] **Step 1:** SRS 6.4 – bảng `images`: bỏ `frame_index`, thêm `pilot_frame int null`, `baseline_frame int null`, `half text null (H1|H2)`, `error text null`; `batches` thêm `updated_at timestamptz`; `cvat_tasks`: thay `job_ids jsonb, stage text, state text` bằng `jobs jsonb` (`[{id,start_frame,stop_frame,stage,state}]`). Thêm câu "API vẫn trả `job_ids` và `stage/state` của job đầu".
- [ ] **Step 2:** SRS 8.2 thêm: "Batch có nửa (H1/H2): mỗi task chia 2 job theo nửa (`job_file_mapping`), frame sắp theo (nửa, khóa)". SRS 9.2 thêm: "Pipeline ghi `data/splits/experiment_H1.txt`, `experiment_H2.txt`".
- [ ] **Step 3:** SRS 6.2 thêm: "CVAT/mạng lỗi → 502 `{detail}`"; "CORS thêm `CORS_ORIGINS`".
- [ ] **Step 4:** Mục 14 thêm dòng `2.4 | 2026-12-06 | G3–G5, G8, G9, G12 từ kế hoạch Backend`. Đầu file đổi `Phiên bản` → 2.4.
- [ ] **Step 5:** `.env.example` thêm dưới mục Backend: `# Domain web demo thêm vào CORS, phân cách dấu phẩy` và `CORS_ORIGINS=`; thêm `TEST_DATABASE_URL=postgresql://m26:m26@localhost:5432/m26_test`.
- [ ] **Step 6: Kiểm tra:** `grep -n "pilot_frame\|experiment_H1\|CORS_ORIGINS\|502" docs/SRS_M26.md .env.example` → có kết quả ở cả 2 file; `grep -n "frame_index" docs/SRS_M26.md` → không còn trong bảng 6.4.
- [ ] **Step 7:** `git add docs/SRS_M26.md .env.example pipeline/CHANGELOG.md && git commit -m "docs(srs): v2.4 – frame theo nhanh, job theo nua, CORS, 502"`

### ✅ CỔNG GĐ0
- [ ] `git log --oneline -1` là commit 0.1; `git status --short` không còn file nào của commit 0.1.
- [ ] Người dùng xác nhận nội dung SRS 2.4 (hỏi 1 câu, chờ trả lời). Không xác nhận → dừng.

---

## GĐ1 – Nền tảng (ngày 1)

### Commit 1.1: `chore(backend): docker compose postgres, requirements, README`

**Files:** Create `docker-compose.yml`, `backend/pytest.ini`. Modify `backend/requirements.txt`, `backend/README.md`.

- [ ] **Step 1:** `docker-compose.yml`:

```yaml
services:
  db:
    image: postgres:16
    environment: {POSTGRES_USER: m26, POSTGRES_PASSWORD: m26, POSTGRES_DB: m26}
    ports: ["5432:5432"]
    volumes: [pgdata:/var/lib/postgresql/data]
    healthcheck: {test: ["CMD-SHELL", "pg_isready -U m26"], interval: 3s, retries: 20}
volumes: {pgdata: {}}
```
(DB `m26_test` do `conftest.py` tự tạo – không dùng file init `.sql` vì bị `.gitignore` chặn.)
- [ ] **Step 2:** `requirements.txt` đúng các dòng: `fastapi>=0.110`, `uvicorn[standard]>=0.29`, `pydantic-settings>=2.2`, `psycopg[binary,pool]>=3.1`, `python-multipart>=0.0.9`, `cvat-sdk==2.76.0`, `pillow>=10`, `pytest>=8`, `httpx>=0.27`, dòng chú thích `# Pipeline: pip install -e ../pipeline`.
- [ ] **Step 3:** `pytest.ini`: `[pytest]` · `testpaths = tests` · `markers = real: chạy với Pipeline/CVAT thật (bỏ qua mặc định)` · `addopts = -m "not real"`.
- [ ] **Step 4:** Viết lại `backend/README.md`: vai trò (lớp mỏng, PostgreSQL, 18 API theo SRS 6.3), cấu trúc thư mục (như trên), cách chạy (`docker compose up -d db` ở gốc; `.venv/Scripts/python -m pip install -r requirements.txt -e ../pipeline`; `.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000`; test `.venv/Scripts/python -m pytest`), biến `.env` dùng tới, quy tắc (chỉ import `m26pipeline`, token không log, chế độ giả).
- [ ] **Step 5: Kiểm tra:** `docker compose up -d db` rồi `docker compose ps` → `db` ở trạng thái `healthy`. `cd backend && .venv/Scripts/python -m pip install -r requirements.txt -e ../pipeline` → không lỗi; `.venv/Scripts/python -c "import fastapi, psycopg, cvat_sdk, m26pipeline; print(cvat_sdk.__version__, m26pipeline.CONTRACT_VERSION)"` → in `2.76.0 1.1.0`.
- [ ] **Step 6:** `git add docker-compose.yml backend/requirements.txt backend/pytest.ini backend/README.md && git commit -m "chore(backend): docker compose postgres, requirements, README"`

### Commit 1.2: `feat(backend): config, postgres schema, error handlers, /health`

**Files:** Create `backend/app/config.py`, `backend/app/errors.py`, `backend/app/db/__init__.py`, `backend/app/db/schema.sql`, `backend/app/db/session.py`, `backend/app/routers/health.py`, `backend/tests/__init__.py`, `backend/tests/conftest.py`, `backend/tests/test_schema.py`, `backend/tests/test_health.py`. Modify `backend/app/main.py`.

**Interfaces – Produces:**
- `class Settings(BaseSettings)`: `database_url: str`, `cvat_url: str = "https://cvat.edufun.ai"`, `cvat_token: str = ""`, `fake_pipeline: bool = True` (env `M26_FAKE_PIPELINE`), `cors_origins: list[str] = []` (tách dấu phẩy), `data_dir: Path` (env `M26_DATA_DIR`, mặc định `<repo>/data`), `repo_root: Path`. Đọc `.env` ở gốc repo. `get_settings() -> Settings` có `lru_cache`.
- `init_pool(url: str) -> None`, `close_pool()`, `get_conn()` (dependency `yield` connection `row_factory=dict_row`, commit khi xong, rollback khi lỗi), `connect(url) -> psycopg.Connection` (dùng cho thread nền và test), `init_schema(conn) -> None`.
- `class NotFound(Exception)`, `class Conflict(Exception)`, `class BadGateway(Exception)`; `register_handlers(app)` → 404/409/502 `{"detail": str(e)}`; `RequestValidationError` → 422 `{"detail": "<thông báo tiếng Việt ngắn + lỗi gốc>"}`.
- `create_app() -> FastAPI` trong `main.py`; biến `app = create_app()`.
- Fixture `conftest.py`: `db` (session: tạo `m26_test` nếu chưa có bằng kết nối autocommit tới DB `m26` + `CREATE DATABASE m26_test`; mỗi test: `init_schema` rồi `TRUNCATE batches, images, predictions, cvat_tasks, annot_stats, eval_results, model_versions RESTART IDENTITY CASCADE`), `tmp_data_dir` (thư mục tạm, set `M26_DATA_DIR`, xóa cache `get_settings`), `client` (`TestClient(create_app())` với `DATABASE_URL=TEST_DATABASE_URL`).

- [ ] **Step 1: Viết test**

```python
# tests/test_schema.py
TABLES = {"batches","images","predictions","cvat_tasks","annot_stats","eval_results","model_versions"}
def test_schema_creates_7_tables(db):
    rows = db.execute("select table_name from information_schema.tables where table_schema='public'").fetchall()
    assert TABLES <= {r["table_name"] for r in rows}
def test_schema_idempotent(db):
    init_schema(db); init_schema(db)
def test_status_check_rejects_unknown(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute("insert into batches(name,image_dir,status) values('x','d','bogus')")
def test_unique_image_per_batch(db):
    db.execute("insert into batches(name,image_dir,status) values('b','d','created')")
    db.execute("insert into images(batch_id,file_name,path,valid) values(1,'a.jpg','p',true)")
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.execute("insert into images(batch_id,file_name,path,valid) values(1,'a.jpg','p',true)")

# tests/test_health.py
def test_health(client):
    r = client.get("/health"); body = r.json()
    assert r.status_code == 200 and body["status"] == "ok"
    assert body["contract_version"] == "1.1.0" and isinstance(body["cvat_reachable"], bool)
def test_unknown_route_detail(client):
    assert client.get("/khong-co").json() == {"detail": "Not Found"}
def test_cors_header(client):
    r = client.options("/health", headers={"Origin":"http://localhost:5173","Access-Control-Request-Method":"GET"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
```
- [ ] **Step 2:** `.venv/Scripts/python -m pytest tests/test_schema.py tests/test_health.py -v` → FAIL (ImportError).
- [ ] **Step 3:** Viết `schema.sql` đúng nguyên văn:

```sql
CREATE TABLE IF NOT EXISTS batches (
  id serial PRIMARY KEY, name text NOT NULL, split text NULL, image_dir text NOT NULL,
  status text NOT NULL CHECK (status IN ('created','validated','ai_running','ai_done','in_cvat','results_pulled','measured','failed')),
  model_version text NOT NULL DEFAULT 'v0', qc_model text NULL, thresholds jsonb NOT NULL DEFAULT '{}'::jsonb,
  progress_done int NOT NULL DEFAULT 0, progress_total int NOT NULL DEFAULT 0, error text NULL,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS images (
  id serial PRIMARY KEY, batch_id int NOT NULL REFERENCES batches(id),
  file_name text NOT NULL, path text NOT NULL, width int NULL, height int NULL,
  valid bool NOT NULL, invalid_reason text NULL,
  risk text NULL CHECK (risk IN ('red','yellow','green')), qc_score real NULL,
  qc_mode text NULL CHECK (qc_mode IN ('learned','rule')), reasons jsonb NOT NULL DEFAULT '[]'::jsonb,
  night bool NOT NULL DEFAULT false, in_review_sample bool NOT NULL DEFAULT false,
  overlay_path text NULL, error text NULL, half text NULL CHECK (half IN ('H1','H2')),
  pilot_frame int NULL, baseline_frame int NULL, UNIQUE (batch_id, file_name));
CREATE INDEX IF NOT EXISTS images_batch_risk ON images (batch_id, risk, qc_score);
CREATE TABLE IF NOT EXISTS predictions (
  id serial PRIMARY KEY, image_id int NOT NULL REFERENCES images(id) ON DELETE CASCADE,
  label text NOT NULL, bbox jsonb NOT NULL, mask_rle jsonb NOT NULL, score real NOT NULL,
  flag text NOT NULL CHECK (flag IN ('ok','suspect')), source text NOT NULL CHECK (source IN ('detected','recovered')),
  sam_score real NOT NULL, box_mask_iou real NOT NULL, p_wrong real NULL);
CREATE INDEX IF NOT EXISTS predictions_image ON predictions (image_id);
CREATE TABLE IF NOT EXISTS cvat_tasks (
  id serial PRIMARY KEY, batch_id int NOT NULL REFERENCES batches(id),
  kind text NOT NULL CHECK (kind IN ('pilot_red','pilot_yellow','pilot_green','baseline')),
  cvat_task_id int NOT NULL, jobs jsonb NOT NULL DEFAULT '[]'::jsonb, url text NOT NULL,
  export_path text NULL, events_path text NULL, jobs_checked_at timestamptz NULL, UNIQUE (batch_id, kind));
CREATE TABLE IF NOT EXISTS annot_stats (
  id serial PRIMARY KEY, batch_id int NOT NULL REFERENCES batches(id),
  branch text NOT NULL CHECK (branch IN ('pilot','baseline')), kind text NOT NULL, cvat_job_id int NOT NULL,
  image_id int NULL REFERENCES images(id), frame int NOT NULL, annotator text NOT NULL,
  seconds real NOT NULL, clicks int NOT NULL, objects int NOT NULL);
CREATE TABLE IF NOT EXISTS eval_results (
  id serial PRIMARY KEY, batch_id int NOT NULL REFERENCES batches(id),
  branch text NOT NULL CHECK (branch IN ('pilot','baseline')), model_version text NOT NULL,
  miou real NULL, per_class jsonb NOT NULL DEFAULT '{}'::jsonb, objects int NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS model_versions (
  id serial PRIMARY KEY, name text UNIQUE NOT NULL, kind text NOT NULL CHECK (kind IN ('detector','qc')),
  path text NOT NULL, metrics jsonb NOT NULL DEFAULT '{}'::jsonb, active bool NOT NULL DEFAULT false);
```
- [ ] **Step 4:** Viết `config.py`, `errors.py`, `session.py`, `health.py` (`cvat_reachable`: `httpx.get(f"{cvat_url}/api/server/about", timeout=2)` trả 200 → True; cache 60 s trong biến module; mọi exception → False), `main.py` (`create_app`: CORS `["http://localhost:5173", *cors_origins]`, `register_handlers`, router health; lifespan: `init_pool`, `init_schema`, so contract → warning, `close_pool`).
- [ ] **Step 5:** Chạy lại lệnh Step 2 → 7 test PASS.
- [ ] **Step 6:** `git add backend/app/config.py backend/app/errors.py backend/app/db/__init__.py backend/app/db/schema.sql backend/app/db/session.py backend/app/routers/health.py backend/app/main.py backend/tests/__init__.py backend/tests/conftest.py backend/tests/test_schema.py backend/tests/test_health.py && git commit -m "feat(backend): config, postgres schema, error handlers, /health"`

### Commit 1.3: `feat(backend): hop dong H2 – 18 JSON mau + schema Pydantic`

**Files:** Create `backend/api-examples/01-health.json … 18-models.json`, `backend/app/schemas.py`, `backend/tests/helpers.py`, `backend/tests/test_contract.py`.

**Tên file mẫu (đúng thứ tự SRS 6.3):** `01-health`, `02-batch-create`, `03-batches`, `04-batch-detail`, `05-batch-invalid`, `06-batch-run`, `07-batch-images`, `08-image-detail`, `09-image-overlay`, `10-cvat-url`, `11-cvat-push`, `12-cvat-tasks`, `13-cvat-pull`, `14-cvat-upload`, `15-measure`, `16-metrics-compare`, `17-experiment`, `18-models`.

**Nội dung mỗi file:** `{"request": {...hoặc null}, "response": {...}}` để Frontend thấy cả body gửi đi. Quy định response:
- 01 `{status, contract_version, cvat_reachable}`.
- 02 request `{"name":"exp01","split":"experiment"}` (ghi thêm `"request_alt": {"name":"thu","image_dir":"D:/anh"}`), response = BatchDetail trạng thái `validated`.
- 03 list `BatchSummary` = `{id,name,status,split,image_count,risk_counts,created_at}`, 2 phần tử.
- 04, 07, 08, 16 = **nguyên văn** JSON mẫu SRS 6.3.
- 05 `[{"file_name":"x.jpg","reason":"blurry"}]`.
- 06, 11, 13, 15: `{"batch_id":3,"status":"ai_running|in_cvat|results_pulled|measured"}`.
- 09 `{"content_type":"image/png","note":"Trả file PNG, dùng trực tiếp làm src của <img>"}`.
- 10 `{"url":"https://cvat.edufun.ai/tasks/141/jobs/301?frame=0"}`.
- 12 request `[{"kind":"pilot_red","cvat_task_id":141}, …4 kind]`, response `{"batch_id":3,"status":"in_cvat"}`.
- 14 request `{"multipart": {"kind":"baseline","annotations":"<file COCO json>","events":"<file log json>"}}`, response `{"batch_id":3,"status":"in_cvat","uploaded_kinds":["baseline"]}`.
- 17 ví dụ `qc_by_risk` SRS 5.4 (thêm `generated_at`, `model_version`).
- 18 `[{"name":"v0","kind":"detector","active":true,"metrics":{}},{"name":"qc-1","kind":"qc","active":true,"metrics":{"auc":0.81}}]`.
- Mọi ví dụ lỗi: thêm file `00-error.json` `{"examples":{"404":{"detail":"Không có batch 999"},"409":{"detail":"Batch 3 đang ở trạng thái ai_running, cần validated hoặc failed"},"422":{"detail":"..."},"502":{"detail":"CVAT không phản hồi"}}}`.

**Interfaces – Produces (`schemas.py`):** `Health`, `Progress{done,total}`, `RiskCounts{red,yellow,green}`, `SampleCounts{yellow,green}`, `CvatTaskOut{kind,cvat_task_id,job_ids:list[int],url,stage:str|None,state:str|None}`, `BatchCreate{name: str (1..100 ký tự); image_dir: str|None; split: Literal[*SPLITS]|None}` + validator đúng-một-nguồn, `BatchSummary`, `BatchDetail`, `InvalidImage{file_name,reason}`, `ImageItem`, `ImagePage{total,page,size,items}`, `ObjectOut{id,label,bbox,score,flag,source,sam_score,box_mask_iou,p_wrong}`, `ImageDetail`, `CvatUrl{url}`, `ManualTask{kind: Literal[4 kind], cvat_task_id: int>0}`, `StatusOut{batch_id,status}`, `UploadOut(StatusOut){uploaded_kinds}`, `BranchMetrics{miou:float|None,clicks_per_object:float|None,seconds_per_object:float|None,objects:int,annotators:list[str]}`, `Compare{batch_id,model_version,qc_model,branches:dict[str,BranchMetrics],time_saved_pct:float|None,pilot_by_risk,per_class,measured_at}`, `ModelOut{name,kind,active,metrics}`.

**Helper (`tests/helpers.py`):** `load_example(name) -> dict` (trả `response`); `keys_tree(obj)` – tập đường dẫn khóa đệ quy (list → lấy phần tử đầu, ký hiệu `[]`); `assert_matches_example(actual, name)` → `keys_tree(actual) == keys_tree(example)`, báo lỗi liệt kê khóa thừa/thiếu.

- [ ] **Step 1: Test**

```python
SCHEMA_OF = {"01-health":Health,"02-batch-create":BatchDetail,"03-batches":list[BatchSummary],"04-batch-detail":BatchDetail,
  "05-batch-invalid":list[InvalidImage],"06-batch-run":StatusOut,"07-batch-images":ImagePage,"08-image-detail":ImageDetail,
  "10-cvat-url":CvatUrl,"11-cvat-push":StatusOut,"12-cvat-tasks":StatusOut,"13-cvat-pull":StatusOut,"14-cvat-upload":UploadOut,
  "15-measure":StatusOut,"16-metrics-compare":Compare,"18-models":list[ModelOut]}
@pytest.mark.parametrize("name,model", SCHEMA_OF.items())
def test_example_validates(name, model): TypeAdapter(model).validate_python(load_example(name))
def test_18_files_exist(): assert len(list(EXAMPLES_DIR.glob("[01][0-9]-*.json"))) == 19   # 00..18
def test_04_keys_exact(): assert set(load_example("04-batch-detail")) == {"id","name","status","split","progress","image_count",
  "invalid_count","risk_counts","sample_counts","model_version","qc_model","error","cvat_tasks","created_at"}
def test_batch_create_requires_one_source():
    for bad in ({"name":"x"}, {"name":"x","split":"experiment","image_dir":"d"}, {"name":"x","split":"nope"}):
        with pytest.raises(ValidationError): BatchCreate(**bad)
```
- [ ] **Step 2:** chạy `pytest tests/test_contract.py -v` → FAIL. **Step 3:** viết 19 file JSON + `schemas.py` + `helpers.py`. **Step 4:** → PASS.
- [ ] **Step 5:** `git add backend/api-examples backend/app/schemas.py backend/tests/helpers.py backend/tests/test_contract.py && git commit -m "feat(backend): hop dong H2 – 18 JSON mau + schema Pydantic"`
- [ ] **Step 6:** Ghi vào báo cáo cuối giai đoạn: "Frontend copy `backend/api-examples/*.json` sang `frontend/src/mocks/`" (không sửa `frontend/`).

### ✅ CỔNG GĐ1 (tất cả phải đạt)
- [ ] `docker compose ps` → `db` healthy.
- [ ] `cd backend && .venv/Scripts/python -m pytest -q` → toàn bộ PASS, 0 skip ngoài mark `real`.
- [ ] Khởi động `uvicorn app.main:app --port 8000`, `curl -s localhost:8000/health` → `{"status":"ok","contract_version":"1.1.0","cvat_reachable":...}`; mở `http://localhost:8000/docs` thấy trang Swagger.
- [ ] `docker compose exec db psql -U m26 -c "\dt"` → 7 bảng.
- [ ] `git log --oneline` có đủ 1.1, 1.2, 1.3; `git status --short` không còn file của GĐ1.

---

## GĐ2 – Batch và chạy AI với Pipeline giả (ngày 2)

### Commit 2.1: `feat(backend): adapter m26pipeline + che do gia + storage`

**Files:** Create `backend/app/services/__init__.py` (nếu chưa), `backend/app/services/storage.py`, `backend/app/services/fake_pipeline.py`, `backend/app/services/pipeline.py`, `backend/tests/test_pipeline_adapter.py`, `backend/tests/test_storage.py`. Fixture thêm vào `conftest.py`: `sample_jpg` (Pillow tạo ảnh 1280×720 có nhiễu ngẫu nhiên seed 0 để không bị coi là mờ), `small_jpg` (320×200).

**Interfaces – Produces:**
- `storage.split_files(split: str) -> list[str]` – đọc `<data_dir>/splits/<split>.txt` (bỏ dòng trống), ghép `SPLIT_IMAGE_DIRS[split]`; không có file → `NotFound`.
- `storage.dir_files(image_dir: str) -> list[str]` – ảnh `.jpg/.jpeg/.png` trong thư mục (không đệ quy), sắp tên; không tồn tại/rỗng → `ValueError`.
- `storage.gold_names() -> set[str]`, `storage.halves() -> dict[str, str] | None` (tên ảnh → `H1`/`H2`, đọc `experiment_H1.txt`/`experiment_H2.txt`; thiếu một trong hai → `None`), `storage.gt_coco_path(split: str | None) -> Path | None`, `storage.overlay_path(batch_id, file_name) -> Path`, `storage.coco_path(batch_id, kind) -> Path`, `storage.export_paths(batch_id, kind) -> tuple[Path, Path]`. Hàm tạo thư mục cha khi cần.
- `pipeline.validate(paths: list[str], forbidden: set[str]) -> ValidationResult` – gọi `validate_images(paths, min_size=(cfg.validate.min_height, cfg.validate.min_width), blur_threshold=cfg.validate.blur_threshold, forbidden_names=forbidden)`.
- `pipeline.process_image(path: str, model_version: str, qc_model: str | None, thresholds: dict, overlay_out: Path) -> tuple[ImageQC, tuple[int, int]]` – `(h, w)` đọc bằng Pillow; chuỗi `detect(path, model_version, CLASSES)` → `qc_boxes(boxes, (h,w))` → `segment(path, kept)` → `qc_masks(file_name, masks, kept, thresholds, qc_model)` → `render_overlay(path, {"pred": qc.objects}, str(overlay_out))`.
- `pipeline.build_coco(results: list[ImageQC], image_files: dict[str,str]) -> dict`, `pipeline.miou(pred: dict, gt: dict) -> EvalResult`, `pipeline.parse_logs(events: list[dict]) -> list[AnnotStats]`.
- Mỗi hàm trên: bắt `NotImplementedError` **chỉ khi** `get_settings().fake_pipeline` → gọi bản cùng tên trong `fake_pipeline.py`; ngược lại ném tiếp.
- `fake_pipeline.process_image(...)`: `rng = random.Random(int(md5(file_name),16))`; số box `rng.randint(0, 6)`; box trong ảnh; mask = chữ nhật trong box → `mask_to_rle_string`; `sam_score`, `box_mask_iou`, `score` ∈ [0.2, 0.99]; `p_wrong = 1 - box_mask_iou`; `risk` theo `score = 1 - max(p_wrong)` và `thresholds` (`< red_below` đỏ, `≥ green_from` xanh); không box → `score 0.0`, đỏ, `reasons=["no_objects"]`; `in_review_sample`: đỏ luôn True, vàng/xanh `int(md5,16) % 100 < sample_* × 100`; `qc_mode="rule"`; overlay: ảnh thu về rộng 640 + viền box màu theo `cvat/labels.json`, lưu PNG.
- `fake_pipeline.build_coco`: COCO 1.0 tối thiểu (`images`, `annotations` với `segmentation` RLE, `categories` 8 lớp `id = vị trí + 1`). `fake_pipeline.miou`: trả `EvalResult(miou=0.0, per_class={})` nếu không có ảnh chung, ngược lại so số annotation (chỉ để chạy luồng). `fake_pipeline.parse_logs`: mỗi sự kiện có `job_id`, `frame`, `user`, `timestamp` → gom theo (job, frame), giây = tổng khoảng ≤ 60 s, `clicks` = số sự kiện `"click"`, `objects` = 0.

- [ ] **Step 1: Test**

```python
def test_fake_process_is_deterministic(tmp_path, sample_jpg, fake_on):
    a, size = process_image(sample_jpg, "v0", None, DEFAULT_THRESHOLDS, tmp_path/"a.png")
    b, _ = process_image(sample_jpg, "v0", None, DEFAULT_THRESHOLDS, tmp_path/"b.png")
    assert to_dict(a) == to_dict(b) and size == (720, 1280) and a.risk in ("red","yellow","green")
    assert (tmp_path/"a.png").stat().st_size <= 300_000 and Image.open(tmp_path/"a.png").width == 640
def test_red_always_in_sample(...): ...  # lặp 30 tên giả → mọi ảnh đỏ có in_review_sample True
def test_fake_off_reraises(monkeypatch, sample_jpg, tmp_path):
    monkeypatch.setenv("M26_FAKE_PIPELINE", "0"); get_settings.cache_clear()
    with pytest.raises(NotImplementedError): process_image(sample_jpg, "v0", None, DEFAULT_THRESHOLDS, tmp_path/"x.png")
def test_validate_real_rejects_small(small_jpg, sample_jpg):
    r = validate([sample_jpg, small_jpg], set()); assert r.invalid[0]["reason"] == "wrong_size" and len(r.valid) == 1
def test_validate_test_leak(sample_jpg): assert validate([sample_jpg], {Path(sample_jpg).name}).invalid[0]["reason"] == "test_leak"
# test_storage.py
def test_split_files(tmp_data_dir, monkeypatch): ...   # splits/experiment.txt 2 dòng + 1 dòng trống → 2 đường dẫn tuyệt đối
def test_halves_needs_both_files(tmp_data_dir): ...     # chỉ có H1.txt → None; có cả hai → dict 2 nhóm
def test_dir_files_missing_raises(): ...
```
(Lưu ý cho agent: nếu Pipeline đã cài xong `detect` khi chạy test này thì `test_fake_off_reraises` sẽ hỏng – khi đó đổi test thành monkeypatch `m26pipeline.detect` ném `NotImplementedError`. Chọn ngay cách monkeypatch để không phụ thuộc tiến độ Pipeline.)
- [ ] **Step 2:** FAIL → **Step 3:** cài đặt → **Step 4:** `pytest tests/test_pipeline_adapter.py tests/test_storage.py -v` PASS.
- [ ] **Step 5:** `git add <đúng các file ở mục Files> && git commit -m "feat(backend): adapter m26pipeline + che do gia + storage"`

### Commit 2.2: `feat(backend): may trang thai + batch create/list/detail/invalid`

**Files:** Create `backend/app/services/states.py`, `backend/app/db/repo_batches.py`, `backend/app/db/repo_images.py`, `backend/app/db/repo_models.py`, `backend/app/routers/batches.py`, `backend/tests/test_states.py`, `backend/tests/test_batches.py`. Modify `backend/app/main.py` (include router).

**Interfaces – Produces:**
- `STATUSES: tuple[str, ...]`; `ALLOWED: dict[str, set[str]]` = `run:{validated,failed}`, `images:{ai_done,in_cvat,results_pulled,measured}`, `cvat_url:{in_cvat,results_pulled,measured}`, `push:{ai_done}`, `manual_tasks:{ai_done}`, `pull:{in_cvat}`, `upload:{in_cvat}`, `measure:{results_pulled}`, `compare:{measured}`.
- `require(batch: dict, action: str) -> None` → `Conflict(f"Batch {id} đang ở trạng thái {status}, cần {' hoặc '.join(sorted(ok))}")`.
- `set_status(conn, batch_id: int, status: str, error: str | None = None) -> None` (cập nhật `updated_at = now()`).
- `repo_batches.insert(conn, name, split, image_dir, model_version, qc_model, thresholds) -> int`, `get(conn, id) -> dict` (`NotFound("Không có batch {id}")`), `get_detail(conn, id) -> dict` (đúng `BatchDetail`; `risk_counts` luôn đủ 3 khóa; `sample_counts` chỉ yellow/green; `cvat_tasks` từ `repo_cvat` – tới GĐ3 mới có, trước đó trả `[]`), `list_summaries(conn) -> list[dict]` (`id DESC`).
- `repo_images.insert_many(conn, batch_id, rows: list[dict]) -> None`, `list_invalid(conn, batch_id) -> list[dict]`.
- `repo_models.active(conn, kind) -> dict | None`.
- Router: `POST /batches` (201, body `BatchCreate`) · `GET /batches` · `GET /batches/{id}` · `GET /batches/{id}/invalid`.

**Quy tắc `POST /batches`:** nguồn ảnh: `split_files(split)` hoặc `dir_files(image_dir)` (lỗi → 422); `forbidden = set()` nếu `split in ("gold_calib","gold_report")`, ngược lại `gold_names()`; `validate`; `half` theo `halves()` chỉ khi `split == "experiment"`; `thresholds = load_config()["qc_masks"]`; `model_version` = tên detector active hoặc `"v0"`; `qc_model` = tên qc active hoặc `None`; ghi batch `validated`, `progress_total = số ảnh hợp lệ`; `image_dir` lưu thư mục thật (split → `str(SPLIT_IMAGE_DIRS[split])`). Tất cả trong 1 transaction.

- [ ] **Step 1: Test**

```python
def test_transition_matrix():
    for action, ok in ALLOWED.items():
        for s in STATUSES:
            if s in ok: require({"id":1,"status":s}, action)
            else:
                with pytest.raises(Conflict, match=s): require({"id":1,"status":s}, action)
def test_create_from_split(client, split_experiment_3_images_1_small):
    r = client.post("/batches", json={"name":"exp01","split":"experiment"}); b = r.json()
    assert r.status_code == 201 and b["status"] == "validated" and b["image_count"] == 2 and b["invalid_count"] == 1
    assert client.get(f"/batches/{b['id']}/invalid").json() == [{"file_name": ANY, "reason": "wrong_size"}]
    assert_matches_example(b, "04-batch-detail")
def test_create_marks_halves(client, split_experiment_with_halves, db):
    client.post("/batches", json={"name":"e","split":"experiment"})
    assert {r["half"] for r in db.execute("select half from images where valid")} == {"H1","H2"}
def test_create_rejects_gold_in_non_gold_batch(client, image_dir_with_gold_name):
    b = client.post("/batches", json={"name":"x","image_dir":image_dir_with_gold_name}).json()
    assert client.get(f"/batches/{b['id']}/invalid").json()[0]["reason"] == "test_leak"
def test_gold_batch_allows_gold(client, split_gold_report): assert client.post("/batches", json={"name":"g","split":"gold_report"}).json()["invalid_count"] == 0
def test_create_bad_dir_422(client): assert client.post("/batches", json={"name":"x","image_dir":"Z:/khong-co"}).status_code == 422
def test_list_newest_first(client, two_batches): assert [b["id"] for b in client.get("/batches").json()] == [2, 1]
def test_detail_404(client): assert client.get("/batches/999").json() == {"detail": "Không có batch 999"}
```
(Fixture split ghi file vào `tmp_data_dir/splits/` và monkeypatch `SPLIT_IMAGE_DIRS` trỏ về thư mục ảnh tạm.)
- [ ] **Step 2–4:** FAIL → cài đặt → `pytest tests/test_states.py tests/test_batches.py -v` PASS.
- [ ] **Step 5:** commit `feat(backend): may trang thai + batch create/list/detail/invalid` (chỉ add file trong mục Files).

### Commit 2.3: `feat(backend): chay AI nen, tien do, khoi phuc khi khoi dong lai`

**Files:** Create `backend/app/services/runner.py`, `backend/tests/test_runner.py`. Modify `backend/app/routers/batches.py`, `backend/app/db/repo_images.py`, `backend/app/main.py` (lifespan gọi `recover_interrupted`).

**Interfaces – Produces:**
- `run_batch(batch_id: int) -> None` – mở kết nối riêng bằng `connect(settings.database_url)`.
- `recover_interrupted(conn) -> int`.
- `repo_images.pending(conn, batch_id) -> list[dict]` (ảnh `valid` và `risk IS NULL`, sắp `file_name`), `repo_images.save_result(conn, image_id: int, qc: ImageQC, size: tuple[int,int], overlay: Path) -> None`, `repo_images.save_error(conn, image_id, msg: str) -> None`.
- Router `POST /batches/{id}/run` → `require(batch,"run")`, `set_status(ai_running)` **trước** khi thêm `BackgroundTasks.add_task(run_batch, id)`, trả 202 `StatusOut`.

**Thuật toán `run_batch`:** đọc batch; `progress_done = số ảnh valid có risk`; với mỗi ảnh `pending`: `try: qc,size = process_image(...)` → **1 transaction**: `DELETE FROM predictions WHERE image_id=%s`, insert 1 dòng/`MaskResult` (`bbox`, `mask_rle = to_dict(mask)` dạng jsonb), update ảnh (`risk, qc_score, qc_mode, reasons, night, in_review_sample, overlay_path, width=w, height=h, error=NULL`), `progress_done += 1`. `except Exception as e:` → `save_error(str(e)[:500])`, `progress_done += 1`, tiếp tục. Ngoài vòng lặp có lỗi (vd đọc batch) → `failed` + `error`. Hết vòng: nếu không ảnh nào có `risk` → `failed`, `error="Mọi ảnh đều lỗi"`; ngược lại `ai_done`, `error=NULL`. Ảnh lỗi (có `error`, không `risk`) **không** chặn `ai_done`; chúng không vào task CVAT.

- [ ] **Step 1: Test** (fixture `run_sync`: monkeypatch `BackgroundTasks.add_task` gọi hàm ngay)

```python
def test_run_returns_202_and_finishes(client, validated_batch, run_sync):
    r = client.post("/batches/1/run"); assert r.status_code == 202 and r.json() == {"batch_id":1,"status":"ai_running"}
    d = client.get("/batches/1").json()
    assert d["status"] == "ai_done" and d["progress"] == {"done": d["image_count"], "total": d["image_count"]}
    assert sum(d["risk_counts"].values()) == d["image_count"]
def test_run_while_running_409(client, running_batch): assert client.post("/batches/1/run").status_code == 409
def test_run_from_ai_done_409(client, ai_done_batch): assert client.post("/batches/1/run").status_code == 409
def test_one_image_error_continues(client, validated_batch_3, run_sync, monkeypatch):  # process_image ném lỗi với ảnh thứ 2
    client.post("/batches/1/run"); d = client.get("/batches/1").json()
    assert d["status"] == "ai_done" and d["progress"]["done"] == 3 and sum(d["risk_counts"].values()) == 2
def test_all_images_error_failed(...): ... # → status failed, error "Mọi ảnh đều lỗi"; POST run lại → 202
def test_restart_marks_failed_and_resume_no_duplicates(db, validated_batch_3, monkeypatch):
    # lần 1: process_image ném SystemExit ở ảnh 2 → run_batch dừng giữa chừng, batch kẹt ai_running
    with pytest.raises(SystemExit): run_batch(1)
    n1 = count_predictions(db, image_id=1)
    assert recover_interrupted(db) == 1 and get_batch(db,1)["status"] == "failed" and get_batch(db,1)["error"] == "server_restarted"
    monkeypatch.undo_failure(); run_batch(1)
    assert count_predictions(db, image_id=1) == n1 and get_batch(db,1)["status"] == "ai_done"
def test_image_without_objects(db, validated_batch, monkeypatch):   # process_image trả ImageQC(objects=[], risk="red", score=0.0, reasons=["no_objects"])
    run_batch(1); img = get_image(db,1)
    assert img["risk"] == "red" and img["overlay_path"] and count_predictions(db, 1) == 0
```
- [ ] **Step 2–4:** FAIL → cài đặt → `pytest tests/test_runner.py -v` PASS.
- [ ] **Step 5:** commit `feat(backend): chay AI nen, tien do, khoi phuc khi khoi dong lai`.

### Commit 2.4: `feat(backend): danh sach anh theo rui ro, chi tiet anh, overlay`

**Files:** Create `backend/app/routers/images.py`, `backend/tests/test_images.py`. Modify `backend/app/db/repo_images.py`, `backend/app/routers/batches.py` (endpoint 7), `backend/app/main.py`.

**Interfaces – Produces:** `repo_images.page(conn, batch_id, risk: str|None, sample: bool|None, page: int, size: int) -> tuple[int, list[dict]]` (chỉ `valid AND risk IS NOT NULL`, `ORDER BY qc_score ASC, id ASC`, `object_count` = `count(predictions)`, `overlay_url=f"/images/{id}/overlay"`); `repo_images.detail(conn, image_id) -> dict` (kèm `objects` sắp `p_wrong DESC NULLS LAST`); `repo_images.get(conn, image_id) -> dict` (`NotFound("Không có ảnh {id}")`).
- Endpoint 7: query `risk: Literal["red","yellow","green"]|None`, `sample: bool|None`, `page: int ≥1 = 1`, `size: int 1..100 = 24`; `require(batch,"images")`.
- Endpoint 8, 9: ảnh → batch → `require(batch,"images")`; 9 trả `FileResponse(overlay_path, media_type="image/png")`; file mất → `NotFound("Chưa có overlay cho ảnh {id}")`.

- [ ] **Step 1: Test**

```python
def test_list_red_sorted_and_paged(client, ai_done_batch_30_red):
    r = client.get("/batches/1/images?risk=red&page=2&size=24").json()
    assert (r["total"], r["page"], r["size"], len(r["items"])) == (30, 2, 24, 6)
    s = [i["qc_score"] for i in client.get("/batches/1/images?risk=red&size=100").json()["items"]]; assert s == sorted(s)
    assert_matches_example(r, "07-batch-images")
def test_sample_filter(client, ai_done_batch):
    items = client.get("/batches/1/images?sample=true&size=100").json()["items"]; assert items and all(i["in_review_sample"] for i in items)
def test_images_before_ai_done_409(client, validated_batch): assert client.get("/batches/1/images").status_code == 409
def test_bad_query_422(client, ai_done_batch):
    for q in ("risk=blue", "page=0", "size=101"): assert client.get(f"/batches/1/images?{q}").status_code == 422
def test_detail_matches_example(client, ai_done_batch): assert_matches_example(client.get("/images/1").json(), "08-image-detail")
def test_overlay_png(client, ai_done_batch):
    r = client.get("/images/1/overlay"); assert r.status_code == 200 and r.headers["content-type"] == "image/png"
def test_overlay_missing_404(client, ai_done_batch, db): ...  # xóa file overlay → 404 {"detail": "Chưa có overlay cho ảnh 1"}
```
- [ ] **Step 2–4:** FAIL → cài đặt → PASS. **Step 5:** commit `feat(backend): danh sach anh theo rui ro, chi tiet anh, overlay`.

### ✅ CỔNG GĐ2
- [ ] `pytest -q` toàn bộ PASS.
- [ ] **Chạy tay với Pipeline giả** (`M26_FAKE_PIPELINE=1`, ảnh mẫu A-06 hoặc 10 ảnh tự tạo trong `data/raw/sample/`): `uvicorn` →
  `curl -X POST localhost:8000/batches -H "content-type: application/json" -d "{\"name\":\"smoke\",\"image_dir\":\"<thư mục>\"}"` → 201 `validated`;
  `curl -X POST localhost:8000/batches/1/run` → 202; gọi `GET /batches/1` mỗi 3 giây đến `ai_done`;
  `GET /batches/1/images?risk=red` có item; mở `http://localhost:8000/images/<id>/overlay` thấy PNG.
- [ ] **Thử khôi phục:** tạo batch 30 ảnh, Chạy AI, tắt uvicorn (Ctrl+C) khi `progress.done` ~10, bật lại → `GET /batches/{id}` là `failed`/`server_restarted`; `POST run` → `ai_done`; `docker compose exec db psql -U m26 -c "select image_id, count(*) from predictions group by 1 having count(*) > 6"` → 0 dòng (bản giả tối đa 6 box/ảnh).
- [ ] Ghi kết quả 3 mục trên vào tin nhắn bàn giao cho Frontend: "API batch + ảnh dùng thật được (F-05)".

---

## GĐ3 – CVAT (ngày 3; cần A-02 project M26 + tài khoản, C-06 COCO import được)

### Commit 3.1: `feat(backend): CvatClient (cvat-sdk 2.76) + ban gia cho test`

**Files:** Create `backend/app/services/cvat_client.py`, `backend/tests/fakes.py`, `backend/tests/test_cvat_client.py`.

**Interfaces – Produces:**

```python
class CvatClient(Protocol):
    def create_task(self, name: str, image_paths: list[str], job_file_mapping: list[list[str]] | None) -> int: ...
    def import_coco(self, task_id: int, coco_path: str) -> None: ...
    def get_jobs(self, task_id: int) -> list[dict]: ...          # [{"id","start_frame","stop_frame","stage","state"}] sắp start_frame
    def get_frame_names(self, task_id: int) -> list[str]: ...    # tên file theo thứ tự frame
    def export_coco(self, task_id: int, out_path: str) -> None: ...
    def export_events(self, task_id: int, out_path: str) -> None: ...
    def task_url(self, task_id: int) -> str: ...
def get_cvat_client() -> CvatClient: ...   # dependency FastAPI; token rỗng → Conflict("Chưa cấu hình CVAT_TOKEN trong .env")
```
- `SdkCvatClient(url, token)`: `cvat_sdk.make_client(host=url, access_token=token)`; tìm project tên `M26` (không có → `Conflict("Chưa có project M26 trên CVAT (việc A-02)")`); `create_task`: `client.tasks.create_from_data(spec={"name": name, "project_id": pid}, resources=image_paths, data_params={"sorting_method": "predefined", **({"job_file_mapping": [[Path(p).name for p in g] for g in job_file_mapping]} if job_file_mapping else {})})`; `import_coco`: `task.import_annotations("COCO 1.0", coco_path)`; `export_coco`: `task.export_dataset("COCO 1.0", out_path, include_images=False)` rồi giải nén lấy `annotations/instances_default.json` ghi ra `out_path` dạng JSON; `export_events`: gọi API events của CVAT 2.76 theo đúng cách người dùng/Pipeline chốt ở A-03 (ghi `pipeline/CHANGELOG.md`) – **nếu A-03 chưa chốt: ném `BadGateway("Chưa chốt cách export log (A-03), dùng upload tay")`**. Mọi lỗi HTTP/mạng của SDK → bọc `BadGateway("CVAT: <thông điệp không chứa token>")`.
- `FakeCvat` trong `tests/fakes.py`: ghi lại `created: dict[name, SimpleNamespace(id, images, job_file_mapping, coco)]`, `imported: dict[task_id, path]`; `get_jobs` tự sinh job theo mapping (1 job nếu None); `fail_on: set[str]` (tên method hoặc tên task) để ném `BadGateway`; `export_*` ghi file mẫu từ `tests/data/`.

- [ ] **Step 1: Test**

```python
def test_fake_jobs_follow_mapping():
    c = FakeCvat(); tid = c.create_task("b_baseline", ["a.jpg","b.jpg","c.jpg"], [["a.jpg","b.jpg"],["c.jpg"]])
    assert [(j["start_frame"], j["stop_frame"]) for j in c.get_jobs(tid)] == [(0,1),(2,2)]
def test_missing_token_conflict(monkeypatch):
    monkeypatch.setenv("CVAT_TOKEN",""); get_settings.cache_clear()
    with pytest.raises(Conflict): get_cvat_client()
def test_sdk_error_hides_token(monkeypatch): ...   # make_client ném lỗi chứa token → BadGateway, str(e) không chứa token
```
- [ ] **Step 2–4:** FAIL → cài đặt → PASS. **Step 5:** commit `feat(backend): CvatClient (cvat-sdk 2.76) + ban gia cho test`.

### Commit 3.2: `feat(backend): day len CVAT, nhap task tay, link mo dung frame`

**Files:** Create `backend/app/services/cvat_flow.py`, `backend/app/db/repo_cvat.py`, `backend/app/routers/cvat.py`, `backend/tests/test_cvat_push.py`. Modify `backend/app/db/repo_batches.py` (`cvat_tasks` trong detail), `backend/app/main.py`.

**Interfaces – Produces:** `repo_cvat.upsert(conn, batch_id, kind, cvat_task_id, jobs, url)`, `repo_cvat.list(conn, batch_id) -> list[dict]`, `repo_cvat.to_out(row) -> dict` (`job_ids=[j["id"]]`, `stage/state` của job đầu hoặc `None`); `cvat_flow.push(conn, batch_id, client) -> None`; `cvat_flow.attach_manual(conn, batch_id, items: list[ManualTask], client) -> None`; `cvat_flow.frame_url(conn, image_id, branch: Literal["pilot","baseline"]) -> str`.
- Endpoint 10 `GET /images/{id}/cvat-url?branch=pilot|baseline` (mặc định `pilot`; `require(batch,"cvat_url")`); 11 `POST /batches/{id}/cvat/push`; 12 `PUT /batches/{id}/cvat/tasks`.

**Thuật toán `push`:** `require(batch,"push")`. Ảnh dùng = `valid AND risk IS NOT NULL`. Danh sách cần tạo: `pilot_<màu>` cho màu có ≥1 ảnh, luôn có `baseline`. Với kind **đã có** dòng `cvat_tasks` → bỏ qua (chạy lại sau lỗi). Với mỗi kind còn lại theo thứ tự `pilot_red, pilot_yellow, pilot_green, baseline`:
1. sắp ảnh: Pilot `(half or "", qc_score, file_name)`, Baseline `(half or "", file_name)`;
2. `mapping` = 2 nhóm theo `half` nếu batch có `half`, bỏ nhóm rỗng; ngược lại `None`;
3. `tid = client.create_task(f"{batch.name}_{kind}", paths, mapping)`; ngay sau đó `upsert` (jobs tạm `[]`) và **commit** để lần sau không tạo trùng;
4. Pilot: `coco = build_coco([ImageQC dựng lại từ DB], {file_name: file_name})` → ghi `coco_path(batch, kind)` → `client.import_coco(tid, path)`;
5. `jobs = client.get_jobs(tid)`; ghi `pilot_frame`/`baseline_frame` = vị trí trong danh sách đã sắp; `upsert(..., jobs, client.task_url(tid))`.
Đủ các kind cần → `set_status(in_cvat)`. Lỗi `BadGateway` giữa chừng → giữ `ai_done`, trả 502 (lần sau tiếp tục từ kind còn thiếu). `push` khi đã `in_cvat` → 409 (do `require`).
- Dựng lại `ImageQC` từ DB: `MaskResult(label, bbox, RLE(**mask_rle), sam_score, box_mask_iou, "box", score, flag, source, p_wrong)`.

**`attach_manual`:** `require(batch,"manual_tasks")`; kind trùng trong body → 422; mỗi item: `jobs = client.get_jobs`, `names = client.get_frame_names` → map `file_name → frame` vào `pilot_frame` (kind pilot) hoặc `baseline_frame`; tên ảnh trong task không thuộc batch → bỏ qua; ghi `cvat_tasks`. Đủ kind cần (theo màu có ảnh + baseline) → `in_cvat`; thiếu → giữ `ai_done`, trả `StatusOut` hiện tại.

**`frame_url`:** frame = `pilot_frame` hoặc `baseline_frame`; `None` → `NotFound("Ảnh {id} không có trong task {branch}")`; kind = `pilot_<risk>` hoặc `baseline`; chọn job có `start_frame ≤ frame ≤ stop_frame`; trả `f"{CVAT_URL}/tasks/{tid}/jobs/{job}?frame={frame}"`.

- [ ] **Step 1: Test** (override dependency `get_cvat_client` → `FakeCvat`)

```python
def test_push_creates_tasks_in_risk_order(client, ai_done_batch, fake_cvat, db):
    assert client.post("/batches/1/cvat/push").json() == {"batch_id":1,"status":"in_cvat"}
    red = fake_cvat.created["exp01_pilot_red"]
    assert [score_of(db, p) for p in red.images] == sorted(score_of(db, p) for p in red.images)
    assert fake_cvat.created["exp01_baseline"].coco is None and len(fake_cvat.imported) == colors_with_images(db)
    assert all(r["pilot_frame"] is not None and r["baseline_frame"] is not None for r in valid_images(db))
def test_push_skips_empty_color(client, ai_done_batch_no_green, fake_cvat): assert "exp01_pilot_green" not in fake_cvat.created
def test_push_twice_409(client, ai_done_batch, fake_cvat):
    client.post("/batches/1/cvat/push"); n = len(fake_cvat.created)
    assert client.post("/batches/1/cvat/push").status_code == 409 and len(fake_cvat.created) == n
def test_push_partial_failure_resumes(client, ai_done_batch, fake_cvat):
    fake_cvat.fail_on = {"exp01_baseline"}; assert client.post("/batches/1/cvat/push").status_code == 502
    assert client.get("/batches/1").json()["status"] == "ai_done"
    fake_cvat.fail_on = set(); client.post("/batches/1/cvat/push")
    assert list(fake_cvat.created).count("exp01_pilot_red") == 1 and client.get("/batches/1").json()["status"] == "in_cvat"
def test_push_with_halves_uses_job_mapping(client, ai_done_batch_with_halves, fake_cvat):
    m = fake_cvat.created["exp01_baseline"].job_file_mapping; assert len(m) == 2 and not set(m[0]) & set(m[1])
def test_cvat_url_picks_job_by_frame(client, in_cvat_batch_two_jobs):   # baseline 30 ảnh, job 401: 0–14, job 402: 15–29
    assert client.get("/images/30/cvat-url?branch=baseline").json()["url"].endswith("/jobs/402?frame=29")
def test_cvat_url_before_push_409(client, ai_done_batch): assert client.get("/images/1/cvat-url").status_code == 409
def test_manual_tasks(client, ai_done_batch, fake_cvat_with_existing_tasks):
    body = [{"kind":k,"cvat_task_id":t} for k,t in fake_cvat_with_existing_tasks.ids.items()]
    assert client.put("/batches/1/cvat/tasks", json=body).json()["status"] == "in_cvat"
def test_manual_duplicate_kind_422(client, ai_done_batch, fake_cvat): ...
def test_detail_lists_tasks(client, in_cvat_batch): assert_matches_example(client.get("/batches/1").json(), "04-batch-detail")
```
- [ ] **Step 2–4:** FAIL → cài đặt → PASS.
- [ ] **Step 5:** commit `feat(backend): day len CVAT, nhap task tay, link mo dung frame`.

### ✅ CỔNG GĐ3
- [ ] `pytest -q` PASS.
- [ ] **Thử thật** (cần người dùng điền `CVAT_TOKEN` trong `.env` – agent **không** tự nhập token, không đọc ra màn hình): batch 5 ảnh (Pipeline giả được), `POST /batches/{id}/cvat/push` → 200 `in_cvat`; trên `cvat.edufun.ai` project `M26` có task `<batch>_pilot_*` và `<batch>_baseline`; mở task Pilot thấy mask đúng chỗ; `GET /images/{id}/cvat-url?branch=baseline` mở đúng ảnh. Nếu import COCO giả bị CVAT từ chối → ghi lỗi, báo Pipeline (C-06), **vẫn qua cổng** nếu đường nhập tay (12) chạy được với task tạo tay.
- [ ] Người dùng xác nhận đã xóa (hoặc giữ) task thử trên CVAT – agent không tự xóa task CVAT.

---

## GĐ4 – Lấy kết quả và đo (ngày 4–5; cần A-03 log mẫu, C-08 `compute_miou`/`parse_cvat_logs`)

### Commit 4.1: `feat(backend): lay ket qua CVAT tu dong + upload tay`

**Files:** Modify `backend/app/services/cvat_flow.py`, `backend/app/routers/cvat.py`. Create `backend/tests/test_cvat_pull.py`, `backend/tests/data/coco_pilot_red.json`, `coco_pilot_yellow.json`, `coco_pilot_green.json`, `coco_baseline.json`, `events_pilot_red.json`, `events_pilot_yellow.json`, `events_pilot_green.json`, `events_baseline.json` (nhỏ, 2–3 ảnh, tên ảnh khớp fixture).

**Interfaces – Produces:** `cvat_flow.pull(conn, batch_id, client) -> None`; `cvat_flow.store_upload(conn, batch_id, kind: str, annotations: bytes, events: bytes) -> list[str]` (trả các kind đã có file); `cvat_flow.required_kinds(conn, batch_id) -> set[str]` (các kind có dòng `cvat_tasks`).
- Endpoint 13: `require(batch,"pull")`; với mỗi kind cần: `export_coco`, `export_events` vào `export_paths`; ghi `export_path`, `events_path`; xong hết → `results_pulled`. Lỗi → 502, giữ `in_cvat`, file đã tải giữ lại.
- Endpoint 14: multipart `kind: Form`, `annotations: UploadFile`, `events: UploadFile`; `require(batch,"upload")`; `kind` ∉ `required_kinds` → 422; `annotations` phải là JSON object có khóa `images` và `annotations`; `events` phải là JSON list **hoặc** JSON Lines (mỗi dòng một object) → lưu lại dạng JSON list; sai → 422 `{"detail":"File events không phải JSON list/JSON Lines"}`. Đủ → `results_pulled`. Trả `UploadOut`.

- [ ] **Step 1: Test**

```python
def test_pull_writes_files(client, in_cvat_batch_4_kinds, fake_cvat, tmp_data_dir):
    assert client.post("/batches/1/cvat/pull").json()["status"] == "results_pulled"
    assert len(list((tmp_data_dir/"cvat_exports"/"1").glob("*.json"))) == 8
def test_pull_failure_keeps_in_cvat(client, in_cvat_batch_4_kinds, fake_cvat):
    fake_cvat.fail_on = {"export_events"}; r = client.post("/batches/1/cvat/pull")
    assert r.status_code == 502 and "detail" in r.json() and client.get("/batches/1").json()["status"] == "in_cvat"
def test_upload_partial_then_complete(client, in_cvat_batch_4_kinds):
    for i, kind in enumerate(KINDS):
        r = client.post("/batches/1/cvat/upload", data={"kind": kind},
              files={"annotations": ("a.json", b'{"images":[],"annotations":[]}'), "events": ("e.json", b"[]")})
        assert r.json()["status"] == ("results_pulled" if i == 3 else "in_cvat")
def test_upload_jsonlines_events(client, in_cvat_batch_4_kinds): ...  # b'{"a":1}\n{"a":2}\n' → file lưu là list 2 phần tử
def test_upload_invalid_json_422(client, in_cvat_batch_4_kinds):
    r = client.post("/batches/1/cvat/upload", data={"kind":"baseline"}, files={"annotations":("a.json",b"{"),"events":("e.json",b"[]")})
    assert r.status_code == 422 and client.get("/batches/1").json()["status"] == "in_cvat"
def test_upload_unknown_kind_422(client, in_cvat_batch_no_green): ...  # kind pilot_green không có task → 422
```
- [ ] **Step 2–4:** FAIL → cài đặt → PASS. **Step 5:** commit `feat(backend): lay ket qua CVAT tu dong + upload tay`.

### Commit 4.2: `feat(backend): do mIoU, clicks, giay/object, time saved + bang so sanh`

**Files:** Create `backend/app/services/measure.py`, `backend/app/db/repo_metrics.py`, `backend/app/routers/metrics.py`, `backend/tests/test_measure.py`. Modify `backend/app/routers/batches.py` (endpoint 15), `backend/app/main.py`.

**Interfaces – Produces:** `measure.merge_coco(parts: list[dict]) -> dict` (đánh lại `image.id`, `annotation.id`, `annotation.image_id`; giữ `categories` của phần đầu); `measure.filter_gt(gt: dict, file_names: set[str]) -> dict`; `measure.run(conn, batch_id) -> None`; `measure.compare(conn, batch_id) -> dict`; `repo_metrics.replace(conn, batch_id, stats_rows, eval_rows)`, `repo_metrics.load(conn, batch_id)`.

**`measure.run`** (1 transaction, `require(batch,"measure")`):
1. `pilot = merge_coco([đọc export pilot_*])`, `baseline = đọc export baseline`.
2. `gt_path = gt_coco_path(batch.split)`; có → `gt = filter_gt(json, tên ảnh valid của batch)`, `eval = miou(pred, gt)`; không có → `miou=None, per_class={}`.
3. `eval_results`: 2 dòng (`pilot`, `baseline`), `model_version = batch.model_version`, `objects = len(coco["annotations"])`.
4. Với mỗi kind: `stats = parse_logs(events)` → mỗi `AnnotStats` 1 dòng `annot_stats` (`branch`, `kind`, `image_id` tra theo `pilot_frame`/`baseline_frame` + kind; không tìm thấy → `NULL`).
5. Xóa `annot_stats`, `eval_results` cũ của batch trước khi ghi; `set_status(measured)`.

**`measure.compare`** (`require(batch,"compare")`): với mỗi nhánh `objects = eval.objects`; `clicks_per_object = round(Σclicks/objects, 1)`, `seconds_per_object = round(Σseconds/objects, 1)` (objects = 0 → `None`); `miou = round(eval.miou, 3)` hoặc `None`; `annotators = sorted(distinct annotator)`; `time_saved_pct = round((1 - pilot_spo/baseline_spo)*100, 1)` khi cả hai khác `None` và `baseline_spo > 0`; `pilot_by_risk[c] = {"seconds_per_object": Σseconds kind pilot_c / Σobjects kind pilot_c}` (thiếu → `None`); `per_class[l] = {"baseline": x, "pilot": y}` (hợp các lớp, thiếu → `None`); `measured_at` = `eval_results.created_at`; `qc_model = batch.qc_model`.

- [ ] **Step 1: Test** (fixture `stub_metrics`: monkeypatch `pipeline.miou` trả 0.74 cho pilot / 0.71 cho baseline + `per_class {"car":…}`; `pipeline.parse_logs` trả `AnnotStats` tổng: baseline 15656 s, 9310 click; pilot 5801.6 s, 2391 click; COCO fixture baseline 380 annotation, pilot 392)

```python
def test_measure_and_compare(client, pulled_batch, stub_metrics):
    assert client.post("/batches/1/measure").json() == {"batch_id":1,"status":"measured"}
    c = client.get("/metrics/compare?batch_id=1").json(); assert_matches_example(c, "16-metrics-compare")
    b, p = c["branches"]["baseline"], c["branches"]["pilot"]
    assert (b["seconds_per_object"], b["clicks_per_object"], b["objects"]) == (41.2, 24.5, 380)
    assert (p["seconds_per_object"], p["clicks_per_object"], p["objects"]) == (14.8, 6.1, 392)
    assert c["time_saved_pct"] == pytest.approx(64.1, abs=0.1)
def test_measure_without_gt(client, pulled_image_dir_batch, stub_metrics):
    client.post("/batches/1/measure"); c = client.get("/metrics/compare?batch_id=1").json()
    assert c["branches"]["pilot"]["miou"] is None and c["time_saved_pct"] is not None
def test_zero_objects_no_division_error(client, pulled_batch_empty_coco, stub_metrics): ...  # *_per_object None, time_saved None
def test_compare_before_measured_409(client, pulled_batch): assert client.get("/metrics/compare?batch_id=1").status_code == 409
def test_measure_twice_409(client, measured_batch): assert client.post("/batches/1/measure").status_code == 409
def test_annot_stats_mapped_to_images(db, measured_batch): assert db.execute("select count(*) n from annot_stats where image_id is null").fetchone()["n"] == 0
def test_merge_coco_unique_ids(): ...  # 2 phần có id trùng → sau gộp id duy nhất, annotation trỏ đúng ảnh
```
(Số liệu kiểm tra: 15656/380 = 41.2; 9310/380 = 24.5; 5801.6/392 = 14.8; 2391/392 = 6.1; (1 − 14.8/41.2)×100 = 64.1 – tính `time_saved` từ giá trị **chưa làm tròn**: (1 − 14.8000/41.2000) → 64.08 → 64.1.)
- [ ] **Step 2–4:** FAIL → cài đặt → PASS. **Step 5:** commit `feat(backend): do mIoU, clicks, giay/object, time saved + bang so sanh`.

### Commit 4.3: `test(backend): toan luong created → measured voi Pipeline va CVAT gia`

**Files:** Create `backend/tests/test_flow_fake.py`.

- [ ] **Step 1: Viết test** gọi lần lượt qua `client`: `POST /batches` (split `experiment` 6 ảnh, có nửa) → `POST run` (run_sync) → `GET images?risk=red` → `POST cvat/push` (FakeCvat) → `GET /images/{id}/cvat-url?branch=pilot` và `baseline` → `POST cvat/pull` (FakeCvat ghi file từ `tests/data/`, tên ảnh khớp) → `POST measure` (dùng `fake_pipeline.miou/parse_logs`) → `GET /metrics/compare`. Kiểm tra từng bước đúng trạng thái SRS 4.2 và mỗi phản hồi `assert_matches_example` với file mẫu tương ứng.
- [ ] **Step 2:** `pytest tests/test_flow_fake.py -v` → PASS (nếu FAIL: sửa code ở commit trước bằng commit `fix(backend): ...` riêng, không sửa test cho qua).
- [ ] **Step 3:** commit `test(backend): toan luong created → measured voi Pipeline va CVAT gia`.

### ✅ CỔNG GĐ4
- [ ] `pytest -q` PASS, có `test_flow_fake`.
- [ ] Đã có file log mẫu thật từ A-03: thay `tests/data/events_*.json` bằng bản cắt từ log thật (bỏ thông tin cá nhân), chạy lại `pytest` → PASS; nếu `parse_cvat_logs` thật đã xong (C-08), chạy thêm 1 lần với `M26_FAKE_PIPELINE=0` cho riêng `test_measure.py` (bỏ `stub_metrics`) và ghi số ra.
- [ ] Chạy tay batch thử GĐ3: làm vài object trên CVAT → `POST cvat/pull` (hoặc upload tay) → `POST measure` → `GET /metrics/compare` trả đủ trường.

---

## GĐ5 – Kết quả thí nghiệm, model, trạng thái job (ngày 5–6)

### Commit 5.1: `feat(backend): experiments, models, trang thai job CVAT`

**Files:** Create `backend/app/routers/experiments.py`, `backend/app/services/models_seed.py`, `backend/tests/test_experiments.py`, `backend/tests/test_models.py`. Modify `backend/app/services/cvat_flow.py`, `backend/app/db/repo_batches.py`, `backend/app/main.py`.

**Interfaces – Produces:**
- `EXPERIMENT_NAMES = {"qc_by_risk","effort_curve","oracle_box","gold_v0_v1","qc_calibration"}`; regex `^compare_\d+$`; đọc `<repo_root>/experiments/results/<name>.json`; tên khác → 404 `{"detail":"Không có kết quả {name}"}`; file thiếu → 404 cùng thông điệp.
- `seed_models(conn) -> None` (lifespan): upsert `v0` → `PRETRAINED_DIR/"yolov8s-worldv2-bdd8.pt"`, mỗi `FINETUNED_DIR/v*.pt` → detector tên = stem, mỗi `QC_MODELS_DIR/qc-*.joblib` → qc; `metrics` của detector lấy từ `gold_v0_v1.json[name]` nếu có; detector active = `gold_v0_v1.json["active"]` nếu tồn tại trong danh sách, ngược lại `v0`; qc active = bản số lớn nhất; chỉ 1 active mỗi kind.
- `GET /models` → list `ModelOut` sắp `kind, name`.
- `cvat_flow.refresh_jobs(conn, batch_id, client) -> None`: gọi trong `GET /batches/{id}` khi `status ∈ {in_cvat, results_pulled, measured}` và `jobs_checked_at` cũ hơn 30 s; cập nhật `jobs` (stage/state); **mọi lỗi CVAT bị nuốt** (log warning, giữ dữ liệu cũ) – trang chi tiết không được hỏng vì CVAT.

- [ ] **Step 1: Test**

```python
def test_experiment_ok(client, results_dir_qc_by_risk): assert "red" in client.get("/experiments/qc_by_risk").json()
def test_experiment_missing_404(client): assert client.get("/experiments/oracle_box").status_code == 404
def test_experiment_traversal_rejected(client):
    for n in ("..%2F..%2F.env", "secrets", "compare_abc"): assert client.get(f"/experiments/{n}").status_code == 404
def test_experiment_compare_name(client, results_dir_compare_3): assert client.get("/experiments/compare_3").status_code == 200
def test_models_seeded(client, models_dir_v0_v1_qc1, gold_active_v1):
    m = {x["name"]: x for x in client.get("/models").json()}
    assert m["v1"]["active"] and not m["v0"]["active"] and m["qc-1"]["kind"] == "qc" and m["qc-1"]["active"]
def test_models_default_v0(client, models_dir_v0_only): assert client.get("/models").json()[0] == {"name":"v0","kind":"detector","active":True,"metrics":{}}
def test_batch_detail_shows_job_stage(client, in_cvat_batch, fake_cvat):
    fake_cvat.set_job_state(stage="validation", state="new")
    t = client.get("/batches/1").json()["cvat_tasks"][0]; assert (t["stage"], t["state"]) == ("validation","new")
def test_batch_detail_survives_cvat_down(client, in_cvat_batch, fake_cvat):
    fake_cvat.fail_on = {"get_jobs"}; assert client.get("/batches/1").status_code == 200
```
- [ ] **Step 2–4:** FAIL → cài đặt → PASS. **Step 5:** commit `feat(backend): experiments, models, trang thai job CVAT`.

### ✅ CỔNG GĐ5
- [ ] `pytest -q` PASS.
- [ ] Đủ 18 endpoint: mở `/docs`, đếm path (`GET /openapi.json` → 18 cặp method+path theo SRS 6.3, không thừa ngoài `/docs`, `/openapi.json`). Lệnh: `curl -s localhost:8000/openapi.json | python -c "import json,sys; p=json.load(sys.stdin)['paths']; print(sum(len(v) for v in p.values()))"` → `18`.
- [ ] So từng endpoint với file mẫu: chạy `pytest -k matches_example -v` → mọi test PASS.

---

## GĐ6 – Pipeline thật, chạy 50 ảnh, deploy (ngày 5–7; cần C-05, C-07 trong `pipeline/CHANGELOG.md`)

### Commit 6.1: `test(backend): kiem thu voi Pipeline that (mark real)`

**Files:** Create `backend/tests/test_e2e_real.py`.

- [ ] **Step 1:** Test đánh dấu `@pytest.mark.real`: dùng `DATABASE_URL` thật (DB `m26_test`), `M26_FAKE_PIPELINE=0`, batch split `experiment` (cần `data/splits/experiment.txt` và ảnh BDD100K thật). Kiểm tra: `ai_done`; `progress.done == image_count`; số ảnh có `error` = 0; mỗi ảnh `qc_mode` ∈ {`rule`,`learned`}; mỗi overlay tồn tại; thời gian chạy in ra (`time.perf_counter`).
- [ ] **Step 2:** `pytest -m real -s` (cho phép chạy lâu, ≤ 45 phút theo NFR-01). Kỳ vọng PASS; ghi thời gian thật vào commit message phần thân.
- [ ] **Step 3:** Thử khôi phục với Pipeline thật như Cổng GĐ2.
- [ ] **Step 4:** `.env` của người dùng đặt `M26_FAKE_PIPELINE=0` – **agent không sửa `.env`**, nhắc người dùng tự sửa.
- [ ] **Step 5:** commit `test(backend): kiem thu voi Pipeline that (mark real)` (thân commit ghi: số ảnh, phút chạy, số đỏ/vàng/xanh).

### Commit 6.2: `docs(backend): huong dan deploy demo`

**Files:** Modify `backend/README.md` (thêm mục Deploy).

- [ ] **Step 1:** Mục Deploy ghi: máy demo cần Docker + Python 3.12; copy repo + `.env` (tự điền, không gửi qua chat); copy `data/outputs/`, `data/splits/`, `data/processed/gt_coco_*.json`, `models/`; `docker compose up -d db`; `uvicorn app.main:app --host 0.0.0.0 --port 8000`; `CORS_ORIGINS` = domain web demo; kiểm tra `GET /health`.
- [ ] **Step 2:** Thực hiện deploy theo hướng dẫn trên máy demo người dùng chỉ định (hỏi trước nếu chưa có); từ máy khác gọi `GET http://<máy demo>:8000/health` → 200.
- [ ] **Step 3:** commit `docs(backend): huong dan deploy demo`.

### ✅ CỔNG GĐ6 – NGHIỆM THU PHẦN BACKEND (SRS 12.1)
- [ ] `pytest -q` (giả) PASS và `pytest -m real` PASS.
- [ ] Trên web (Frontend nối thật): tạo batch 50 ảnh → Chạy AI → 3 tab Đỏ/Vàng/Xanh có overlay, trang Phân loại tải 24 ảnh ≤ 2 giây (NFR-05).
- [ ] Đẩy lên CVAT (tự động hoặc tay) → đủ task; task Pilot có mask.
- [ ] Sau thí nghiệm: Lấy kết quả → Đo → trang So sánh đủ mIoU, clicks/object, giây/object, time saved.
- [ ] `git log --oneline main..HEAD` liệt kê đúng 16 commit (0.1, 1.1–1.3, 2.1–2.4, 3.1–3.2, 4.1–4.3, 5.1, 6.1–6.2 + các `fix` nếu có); `git status --short` sạch phần backend.

---

## Bàn giao tối nay (người dùng tự làm)

```bash
git switch nam/backend-db-api
git log --oneline main..HEAD          # xem lại danh sách commit
git push -u origin nam/backend-db-api # rồi mở pull request vào main (SRS 11.6)
```
Trước khi push: `git diff main --stat` không có `.env`, `data/`, `models/`, file `.sql` ngoài `schema.sql` (SRS 11.7).
