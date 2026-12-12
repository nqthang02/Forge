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
  /** 12/12: batch thí nghiệm (có nhánh Baseline vẽ tay) + nửa Baseline. */
  baseline?: boolean;
  baseline_half?: Half | null;
  /** 12/12: số ảnh người phải xem (Đỏ + mẫu Vàng/Xanh của nhánh Pilot), Backend đếm đúng. */
  review_count?: number | null;
}

/** GET /metrics/history (#30): mỗi batch đã đo một điểm, cũ → mới – sparkline thẻ KPI trang Tổng quan. */
export interface MetricsHistoryPoint {
  batch_id: number;
  name: string;
  measured_at: string;
  baseline: boolean;
  time_saved_pct: number | null;
  miou_pilot: number | null;
  clicks_per_object_pilot: number | null;
  seconds_per_object_pilot: number | null;
  review_share: number | null;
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
  /** Số ảnh từng màu lên task Pilot (batch thí nghiệm: trừ nửa Baseline); batch thường = risk_counts. */
  risk_counts_pilot?: RiskCounts | null;
  cvat_server?: CvatServerInfo | null;
  /** Số ảnh vẽ tay (nửa Baseline) – 0 với batch thường. */
  baseline_image_count?: number;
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
  /** Batch thí nghiệm: ảnh nửa Baseline lên task baseline (vẽ tay), không có mẫu duyệt. */
  branch?: Branch;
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
  /** Góc nhìn "ảnh đã mở": chỉ object ở ảnh người làm đã mở (ảnh Xanh tự nhận không tính). */
  images?: number | null;
  images_touched?: number | null;
  images_auto_accepted?: number | null;
  objects_touched?: number | null;
  clicks_per_object_touched?: number | null;
  seconds_per_object_touched?: number | null;
}

/** Server CVAT của batch, Backend tự ghi lúc đẩy / nhập task / lấy kết quả. sam2 null = không rõ. */
export interface CvatServerInfo {
  url: string | null;
  version: string | null;
  sam2: boolean | null;
  checked_at?: string | null;
  /** Có khi server đổi bản giữa chừng. */
  version_first?: string | null;
}

export type ServerMatch = "same" | "compatible" | "mixed" | "unknown";

export type CompareScope = "experiment_single" | "normal_with_reference" | "normal_no_reference";

export interface PreflightIssue {
  code: string;
  kind: Kind | null;
  text: string;
}

/** Kiểm tra trước khi Đo: errors chặn Đo (409), warnings vẫn đo và được ghi vào báo cáo. */
export interface Preflight {
  ok: boolean;
  errors: PreflightIssue[];
  warnings: PreflightIssue[];
  checks: { code: string; passed: boolean; text: string }[];
}

/** Chất lượng dữ liệu đo của một nhánh (khung "Nguồn số liệu"). */
export interface DataQuality {
  tasks: Kind[];
  jobs_total: number;
  jobs_accepted: number;
  events_total: number;
  events_client: number;
  annotators: string[];
  images: number;
  images_touched: number;
  images_auto_accepted: number;
  objects_touched: number;
  frames_unmapped: number;
  images_without_events: string[];
  images_without_events_count: number;
  idle_gap_s: number;
  click_rule: string;
  preflight_warnings?: PreflightIssue[];
}

export interface PerImageRow {
  image_id: number;
  file_name: string;
  half: Half | null;
  branch: Branch;
  risk: Risk | null;
  in_review_sample: boolean | null;
  touched: boolean;
  annotators: string[];
  seconds: number;
  clicks: number;
  objects: number | null;
  seconds_per_object: number | null;
  clicks_per_object: number | null;
  miou: number | null;
  ai_vs_final: { kept: number; edited: number; deleted: number; added: number } | null;
}

export interface ExperimentBranch {
  images: number;
  images_touched: number;
  objects: number;
  objects_touched: number;
  seconds: number;
  clicks: number;
  seconds_per_object: number | null;
  clicks_per_object: number | null;
  seconds_per_object_touched: number | null;
  clicks_per_object_touched: number | null;
  miou: number | null;
  annotators: string[];
}

export interface ExperimentSummary {
  baseline: ExperimentBranch;
  pilot: ExperimentBranch;
  time_saved_pct: number | null;
  time_saved_pct_touched: number | null;
  clicks_change_pct: number | null;
  miou_delta: number | null;
}

export type Verdict = "not_ready" | "fail_quality" | "fail_effort" | "pass_partial" | "pass_consistent";

export interface Spread {
  p25: number;
  median: number;
  p75: number;
  min: number;
  max: number;
}

/** Báo cáo thí nghiệm gộp A + B (experiments/results/experiment_<tên>.json – scripts/report_experiment). */
export interface ExperimentReport {
  name: string;
  created_at: string;
  batches: number[];
  images: number;
  annotators: string[];
  model_version: string;
  qc_model: string | null;
  pooled: ExperimentSummary;
  by_annotator: Record<string, ExperimentSummary & { batch_id: number; baseline_half: Half; warnings: string[] }>;
  verdict: { result: Verdict; reasons: string[] };
  paired_images: {
    file_name: string;
    objects: number | null;
    risk: Risk | null;
    baseline: { annotator: string; seconds_per_object: number | null; clicks_per_object: number | null; miou: number | null };
    pilot: {
      annotator: string;
      seconds_per_object: number | null;
      clicks_per_object: number | null;
      miou: number | null;
      touched: boolean;
      in_review_sample: boolean | null;
    };
  }[];
  share_images_faster: number | null;
  comparable_images: number;
  spread: { baseline_spo: Spread | null; pilot_spo: Spread | null };
  pilot_by_risk: Record<Risk, { images: number; objects: number; seconds_per_object: number | null; miou: number | null;
    ai_vs_final: AiFinalCounts }>;
  data_quality: { issues: string[]; pairs: number; comparable_pairs: number };
  cvat_servers?: { level: ServerMatch; allowed_mixed: boolean; batches: Record<string, CvatServerInfo | null> };
  caveats: string[];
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
  time_saved_pct_touched?: number | null;
  scope?: CompareScope;
  warnings?: string[];
  data_quality?: Partial<Record<Branch, DataQuality>>;
  /** Tên báo cáo gộp có chứa batch này (đọc qua GET /experiments/<tên>). */
  experiment_report?: string | null;
  cvat_server?: CvatServerInfo | null;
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

// ---------------- Ảnh của tôi (GET /me/storage, lưu ảnh cloud 12/12) ----------------
export interface StorageBatch {
  id: number;
  name: string;
  status: Status;
  created_at: string;
  image_count: number;
  bytes: number;
  /** `/images/{id}/original` – Backend trả file hoặc chuyển hướng tới link cloud ký tạm. */
  cover_url: string | null;
}

export interface StorageOverview {
  storage: "local" | "s3";
  used_bytes: number;
  /** 0 = không giới hạn */
  quota_bytes: number;
  batches: StorageBatch[];
}
