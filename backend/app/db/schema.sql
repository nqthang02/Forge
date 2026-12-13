-- Bảng PostgreSQL của Backend M26 (SRS 6.4, bản 2.4). Chạy mỗi lần khởi động, an toàn khi chạy lại.
-- Đổi bảng → sửa file này + SRS 6.4. Không Alembic.

CREATE TABLE IF NOT EXISTS batches (
  id             serial PRIMARY KEY,
  name           text NOT NULL,
  split          text NULL,
  image_dir      text NOT NULL,
  status         text NOT NULL CHECK (status IN ('created','validated','ai_running','ai_done',
                                                 'in_cvat','results_pulled','measured','failed')),
  model_version  text NOT NULL DEFAULT 'v0',
  qc_model       text NULL,
  thresholds     jsonb NOT NULL DEFAULT '{}'::jsonb,
  progress_done  int NOT NULL DEFAULT 0,
  progress_total int NOT NULL DEFAULT 0,
  error          text NULL,
  created_at     timestamptz NOT NULL DEFAULT now(),
  updated_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS images (
  id               serial PRIMARY KEY,
  batch_id         int NOT NULL REFERENCES batches(id),
  file_name        text NOT NULL,
  path             text NOT NULL,
  width            int NULL,
  height           int NULL,
  valid            bool NOT NULL,
  invalid_reason   text NULL,
  risk             text NULL CHECK (risk IN ('red','yellow','green')),
  qc_score         real NULL,
  qc_mode          text NULL CHECK (qc_mode IN ('learned','rule')),
  reasons          jsonb NOT NULL DEFAULT '[]'::jsonb,
  night            bool NOT NULL DEFAULT false,
  in_review_sample bool NOT NULL DEFAULT false,
  overlay_path     text NULL,
  error            text NULL,
  half             text NULL CHECK (half IN ('H1','H2')),
  pilot_frame      int NULL,
  baseline_frame   int NULL,
  UNIQUE (batch_id, file_name)
);
CREATE INDEX IF NOT EXISTS images_batch_risk ON images (batch_id, risk, qc_score);

CREATE TABLE IF NOT EXISTS predictions (
  id           serial PRIMARY KEY,
  image_id     int NOT NULL REFERENCES images(id) ON DELETE CASCADE,
  label        text NOT NULL,
  bbox         jsonb NOT NULL,
  mask_rle     jsonb NOT NULL,
  score        real NOT NULL,
  flag         text NOT NULL CHECK (flag IN ('ok','suspect')),
  source       text NOT NULL CHECK (source IN ('detected','recovered')),
  sam_score    real NOT NULL,
  box_mask_iou real NOT NULL,
  p_wrong      real NULL
);
CREATE INDEX IF NOT EXISTS predictions_image ON predictions (image_id);

CREATE TABLE IF NOT EXISTS cvat_tasks (
  id              serial PRIMARY KEY,
  batch_id        int NOT NULL REFERENCES batches(id),
  kind            text NOT NULL CHECK (kind IN ('pilot_red','pilot_yellow','pilot_green','baseline')),
  cvat_task_id    int NOT NULL,
  jobs            jsonb NOT NULL DEFAULT '[]'::jsonb,   -- [{id, start_frame, stop_frame, stage, state}]
  url             text NOT NULL,
  export_path     text NULL,
  events_path     text NULL,
  jobs_checked_at timestamptz NULL,
  UNIQUE (batch_id, kind)
);

CREATE TABLE IF NOT EXISTS annot_stats (
  id          serial PRIMARY KEY,
  batch_id    int NOT NULL REFERENCES batches(id),
  branch      text NOT NULL CHECK (branch IN ('pilot','baseline')),
  kind        text NOT NULL,
  cvat_job_id int NOT NULL,
  image_id    int NULL REFERENCES images(id),
  frame       int NOT NULL,
  annotator   text NOT NULL,
  seconds     real NOT NULL,
  clicks      int NOT NULL,
  objects     int NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_results (
  id            serial PRIMARY KEY,
  batch_id      int NOT NULL REFERENCES batches(id),
  branch        text NOT NULL CHECK (branch IN ('pilot','baseline')),
  model_version text NOT NULL,
  miou          real NULL,
  per_class     jsonb NOT NULL DEFAULT '{}'::jsonb,
  objects       int NOT NULL DEFAULT 0,
  created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS model_versions (
  id      serial PRIMARY KEY,
  name    text UNIQUE NOT NULL,
  kind    text NOT NULL CHECK (kind IN ('detector','qc')),
  path    text NOT NULL,
  metrics jsonb NOT NULL DEFAULT '{}'::jsonb,
  active  bool NOT NULL DEFAULT false
);

-- ======================================================================
-- SRS 2.5 – tài khoản người dùng + kết nối CVAT cá nhân (mục 6.4, 10.1)
-- Cột mới của bảng cũ thêm bằng ADD COLUMN IF NOT EXISTS → DB bản 2.4 tự nâng cấp.
-- ======================================================================
CREATE TABLE IF NOT EXISTS users (
  id            serial PRIMARY KEY,
  email         text UNIQUE NOT NULL CHECK (email = lower(email)),
  password_hash text NOT NULL,                       -- argon2id (SEC-01)
  display_name  text NOT NULL DEFAULT '',
  created_at    timestamptz NOT NULL DEFAULT now(),
  last_login_at timestamptz NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  id           serial PRIMARY KEY,
  user_id      int NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash   text UNIQUE NOT NULL,                 -- SHA-256 của token phiên, không lưu token gốc (SEC-02)
  created_at   timestamptz NOT NULL DEFAULT now(),
  expires_at   timestamptz NOT NULL,
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  user_agent   text NULL
);

CREATE TABLE IF NOT EXISTS cvat_connections (
  user_id       int PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  url           text NOT NULL,
  token_enc     text NOT NULL,                       -- Fernet (SEC-06), không bao giờ lưu token rõ
  token_last4   text NOT NULL,
  cvat_user_id  int NOT NULL,
  cvat_username text NOT NULL,
  status        text NOT NULL CHECK (status IN ('ok','invalid')),
  verified_at   timestamptz NOT NULL,
  updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS login_attempts (
  id    serial PRIMARY KEY,
  email text NOT NULL,
  ip    text NOT NULL,
  at    timestamptz NOT NULL DEFAULT now(),
  ok    bool NOT NULL
);
CREATE INDEX IF NOT EXISTS login_attempts_email_at ON login_attempts (email, at);

ALTER TABLE batches ADD COLUMN IF NOT EXISTS user_id int NULL REFERENCES users(id);
ALTER TABLE batches ADD COLUMN IF NOT EXISTS baseline bool NOT NULL DEFAULT false;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS baseline_half text NULL CHECK (baseline_half IN ('H1','H2'));
CREATE INDEX IF NOT EXISTS batches_user ON batches (user_id, id DESC);

ALTER TABLE eval_results ADD COLUMN IF NOT EXISTS ai_vs_final jsonb NOT NULL DEFAULT '{}'::jsonb;

-- ======================================================================
-- Kế hoạch UX 2026-12-08 (UX-02 Cổng B + UX-09 AI vs nhãn cuối từng ảnh)
-- ======================================================================
ALTER TABLE images ADD COLUMN IF NOT EXISTS boxes_detected int NULL;
ALTER TABLE images ADD COLUMN IF NOT EXISTS boxes_kept     int NULL;
ALTER TABLE images ADD COLUMN IF NOT EXISTS boxes_suspect  int NULL;

CREATE TABLE IF NOT EXISTS image_ai_final (
  image_id    int PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE,
  kept        int NOT NULL,
  edited      int NOT NULL,
  deleted     int NOT NULL,
  added       int NOT NULL,
  measured_at timestamptz NOT NULL DEFAULT now()
);

-- 10/12: mỗi batch một project CVAT mang tên batch; task Pilot nhớ đã import nhãn gợi ý chưa (bấm lại sau lỗi thì import tiếp)
ALTER TABLE batches ADD COLUMN IF NOT EXISTS cvat_project_id int NULL;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS cvat_project_url text NULL;
ALTER TABLE cvat_tasks ADD COLUMN IF NOT EXISTS annotations_imported bool NOT NULL DEFAULT false;

-- 11/12 giai đoạn cuối: chất lượng dữ liệu đo (theo nhánh), mIoU nhãn cuối theo ảnh
ALTER TABLE eval_results ADD COLUMN IF NOT EXISTS data_quality jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE images ADD COLUMN IF NOT EXISTS miou_final real NULL;
ALTER TABLE images ADD COLUMN IF NOT EXISTS objects_final int NULL;
-- 4.2: server CVAT của batch (url, version, sam2, checked_at, version_first) – báo cáo gộp so hai batch
ALTER TABLE batches ADD COLUMN IF NOT EXISTS cvat_server jsonb NULL;

-- 12/12: lưu ảnh lên cloud (M26_STORAGE=s3, services/blob.py). Dung lượng file ảnh để tính hạn mức mỗi tài khoản.
ALTER TABLE images ADD COLUMN IF NOT EXISTS bytes bigint NULL;

-- 13/12: DB Postgres cloud dùng chung nhiều máy host. Ghi máy nào đang chạy AI cho batch, để khi một máy khởi động lại
-- chỉ đánh failed batch CỦA MÁY ĐÓ (runner.recover_interrupted), không cắt oan batch đang chạy trên máy khác.
ALTER TABLE batches ADD COLUMN IF NOT EXISTS runner_host text NULL;
