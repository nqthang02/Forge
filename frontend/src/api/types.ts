// Kiểu dữ liệu theo hợp đồng H2 (backend/app/schemas.py, backend/api-examples/).

export type Risk = "red" | "yellow" | "green";
export type Kind = "pilot_red" | "pilot_yellow" | "pilot_green" | "baseline";
export type Branch = "pilot" | "baseline";
export type Half = "H1" | "H2";
export type Status =
  | "created"
  | "validated"
  | "ai_running"
  | "ai_done"
  | "in_cvat"
  | "results_pulled"
  | "measured"
  | "failed";

export const RISKS: readonly Risk[] = ["red", "yellow", "green"];
export const SPLITS = ["experiment", "gold_calib", "gold_report", "train"] as const;
export type Split = (typeof SPLITS)[number];

export interface Health {
  status: string;
  contract_version: string;
  allow_signup: boolean;
  cvat_allowed_hosts: string[];
  /** URL CVAT đầy đủ để chọn (có http://localhost:8080 khi Backend bật CVAT local). Backend cũ không có trường này. */
  cvat_servers?: string[];
}

/** Nối CVAT: access token, hoặc tài khoản + mật khẩu (Backend tự tạo token, không lưu mật khẩu). */
export type CvatConnectBody = { url: string; token: string } | { url: string; username: string; password: string };

export interface CvatStatus {
  connected: boolean;
  url: string | null;
  cvat_username: string | null;
  token_last4: string | null;
  status: "ok" | "invalid" | null;
  verified_at: string | null;
}

export interface User {
  id: number;
  email: string;
  display_name: string;
  cvat: CvatStatus;
}

export interface CvatTask {
  kind: Kind;
  cvat_task_id: number;
  job_ids: number[];
  url: string;
  stage: string | null;
  state: string | null;
}

export type RiskCounts = Record<Risk, number>;

export interface BatchSummary {
  id: number;
  name: string;
  status: Status;
  split: string | null;
  image_count: number;
  risk_counts: RiskCounts;
  created_at: string;
}

export interface BatchDetail extends BatchSummary {
  progress: { done: number; total: number };
  invalid_count: number;
  sample_counts: { yellow: number; green: number };
  model_version: string;
  qc_model: string | null;
  error: string | null;
  baseline: boolean;
  baseline_half: Half | null;
  /** Project CVAT mang tên batch, chứa các task Đỏ/Vàng/Xanh (+ Baseline); null trước khi đẩy. */
  cvat_project_url?: string | null;
  cvat_tasks: CvatTask[];
}

export interface BatchCreate {
  name: string;
  split?: Split;
  image_dir?: string;
  baseline?: boolean;
  baseline_half?: Half;
}

export interface InvalidImage {
  file_name: string;
  reason: string;
}

export interface StatusOut {
  batch_id: number;
  status: Status;
}

export interface UploadOut extends StatusOut {
  uploaded_kinds: Kind[];
}

export interface ImageItem {
  id: number;
  file_name: string;
  risk: Risk;
  qc_score: number;
  reasons: string[];
  object_count: number;
  night: boolean;
  in_review_sample: boolean;
  changed: boolean | null;
  overlay_url: string;
}

export interface ImagePage {
  total: number;
  page: number;
  size: number;
  items: ImageItem[];
}

export interface ImageObject {
  id: number;
  label: string;
  bbox: [number, number, number, number];
  score: number;
  flag: "ok" | "suspect";
  source: "detected" | "recovered";
  sam_score: number;
  box_mask_iou: number;
  p_wrong: number | null;
}

export interface ImageAiFinal {
  kept: number;
  edited: number;
  deleted: number;
  added: number;
  changed: boolean;
}

export interface ImageDetail {
  id: number;
  batch_id: number;
  file_name: string;
  width: number;
  height: number;
  risk: Risk;
  qc_score: number;
  qc_mode: "learned" | "rule";
  objects: ImageObject[];
  ai_vs_final: ImageAiFinal | null;
}

// ---- Cổng kiểm tra (GET /batches/{id}/gates, UX-03) ----
export type GateStatus = "pending" | "running" | "done" | "failed";

export interface GateA {
  status: GateStatus;
  valid: number;
  invalid: number;
  by_reason: Record<string, number>;
}

export interface GateB {
  status: GateStatus;
  boxes_detected: number | null;
  boxes_kept: number | null;
  boxes_suspect: number | null;
  dropped: number | null;
  dropped_by_reason: Record<string, number> | null;
  rules: Record<string, number>;
}

export interface GateC {
  status: GateStatus;
  qc_mode: "learned" | "rule" | null;
  qc_model: string | null;
  thresholds: Record<string, number>;
  counts: RiskCounts;
  sample: RiskCounts;
  errors: number;
}

export interface GateD {
  status: GateStatus;
  required_images: number;
  jobs: { total: number; in_validation: number; accepted: number };
  measured: boolean;
  green_sample_images: number | null;
  green_sample_error_rate: number | null;
  green_alert: boolean;
  escalated_all_green: boolean;
  edit_rate_by_risk: Record<Risk, number | null> | null;
}

export interface GatesOut {
  batch_id: number;
  batch_status: Status;
  gates: { A: GateA; B: GateB; C: GateC; D: GateD };
}

export interface BranchMetrics {
  miou: number | null;
  clicks_per_object: number | null;
  seconds_per_object: number | null;
  objects: number;
  annotators: string[];
}

export interface AiFinalCounts {
  objects_ai: number;
  kept: number;
  edited: number;
  deleted: number;
  added: number;
  edit_rate: number | null;
}

export interface Compare {
  batch_id: number;
  model_version: string;
  qc_model: string | null;
  baseline_source: { kind: "this_batch" | "reference"; batch_id: number } | null;
  branches: Record<Branch, BranchMetrics | null>;
  time_saved_pct: number | null;
  pilot_by_risk: Record<Risk, { seconds_per_object: number | null }>;
  per_class: Record<string, Record<Branch, number | null>>;
  ai_vs_final: {
    by_risk: Record<Risk, AiFinalCounts>;
    green_sample_images: number;
    green_sample_error_rate: number | null;
    green_alert: boolean;
  } | null;
  measured_at: string;
}

export interface ModelVersion {
  name: string;
  kind: "detector" | "qc";
  active: boolean;
  metrics: Record<string, unknown>;
}

// ---- File kết quả Pipeline (GET /experiments/{name}, SRS 5.4) ----
export interface QcByRisk {
  model_version: string;
  qc_model?: string;
  red: { miou: number; images: number };
  yellow: { miou: number; images: number };
  green: { miou: number; images: number };
}

export interface EffortPoint {
  review_pct: number;
  leak_pct: number;
}

export interface EffortCurve {
  model_version: string;
  rule: EffortPoint[];
  learned: EffortPoint[];
}

export interface OracleBox {
  model_version: string;
  pipeline_miou: number;
  oracle_miou: number;
  per_class: Record<string, { pipeline: number; oracle: number }>;
}

export interface GoldModelScore {
  miou: number;
  hard_miou?: number;
  sam_oracle_miou?: number;
  per_class?: Record<string, number>;
}

/** gold_v0_v1.json: khóa động = tên model (v0 + model đang dùng). */
export interface GoldScorecard {
  generated_at: string;
  model_version: string;
  split?: string;
  active: string;
  active_sam?: string;
  active_qc?: string;
  thresholds?: { learned_red_below: number; learned_green_from: number };
  [model: string]: unknown;
}

export interface QcCalibration {
  qc_model: string;
  objects: number;
  auc_cv: number;
  red_below: number;
  green_from: number;
  features: string[];
}

export interface Experiments {
  qc_by_risk: QcByRisk;
  effort_curve: EffortCurve;
  oracle_box: OracleBox;
  gold_v0_v1: GoldScorecard;
  qc_calibration: QcCalibration;
}
export type ExperimentName = keyof Experiments;
