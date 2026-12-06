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
