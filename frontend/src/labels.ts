// Nhãn tiếng Việt cho mọi mã trả về từ Backend (docs/noi-bo/ban-giao/ban-giao-frontend.md mục 4).
import type { Kind, Risk, Split, Status } from "./api/types";

export type Tone = "red" | "yellow" | "green" | "accent" | "neutral";

export const RISK_LABEL: Record<Risk, string> = { red: "Đỏ", yellow: "Vàng", green: "Xanh" };

export const RISK_HINT: Record<Risk, string> = {
  red: "cần sửa · kiểm 100%",
  yellow: "nên xem · kiểm 20%",
  green: "tin cậy · kiểm 5%",
};

/** Thứ tự trạng thái để bật/tắt tính năng theo tiến trình. */
export const STATUS_ORDER: Status[] = [
  "created",
  "validated",
  "ai_running",
  "ai_done",
  "in_cvat",
  "results_pulled",
  "measured",
];

/** Trạng thái đã qua mốc `min` chưa (failed coi như chưa có kết quả AI). */
export function reached(status: Status, min: Status): boolean {
  return status !== "failed" && STATUS_ORDER.indexOf(status) >= STATUS_ORDER.indexOf(min);
}

export const STATUS_META: Record<Status, { label: string; tone: Tone }> = {
  created: { label: "Mới tạo", tone: "neutral" },
  validated: { label: "Chờ chạy AI", tone: "neutral" },
  ai_running: { label: "Đang chạy AI", tone: "accent" },
  ai_done: { label: "AI xong", tone: "yellow" },
  in_cvat: { label: "Đang sửa CVAT", tone: "accent" },
  results_pulled: { label: "Đã lấy kết quả", tone: "accent" },
  measured: { label: "Đã đo", tone: "green" },
  failed: { label: "Lỗi", tone: "red" },
};

export const KIND_LABEL: Record<Kind, string> = {
  pilot_red: "Pilot · Đỏ",
  pilot_yellow: "Pilot · Vàng",
  pilot_green: "Pilot · Xanh",
  baseline: "Baseline · vẽ tay",
};

export const SPLIT_LABEL: Record<Split, string> = {
  experiment: "experiment · 50 ảnh thí nghiệm",
  gold_calib: "gold_calib · test vàng",
  gold_report: "gold_report · test vàng",
  train: "train · seed",
};

export const INVALID_REASON: Record<string, string> = {
  not_found: "Không tìm thấy",
  corrupt: "Ảnh hỏng",
  wrong_format: "Sai định dạng",
  wrong_size: "Ảnh quá nhỏ",
  blurry: "Ảnh mờ/đơn sắc",
  test_leak: "Thuộc tập test vàng",
};

export const QC_REASON: Record<string, string> = {
  no_objects: "Không có object",
  suspect_box: "Box đáng ngờ",
  low_sam_score: "SAM2 kém tự tin",
  low_box_mask_iou: "Mask lệch box",
  small_object: "Object nhỏ",
  night: "Ảnh đêm",
  rider_by_rule: "Rider suy từ luật",
  recovered: "Object khôi phục",
};

/** stage/state job CVAT → chữ hiển thị (SRS 8.4). */
export function jobStateLabel(stage: string | null, state: string | null): string {
  if (!stage) return "–";
  const key = `${stage}/${state ?? ""}`;
  const map: Record<string, string> = {
    "annotation/new": "Chưa làm",
    "annotation/in progress": "Đang sửa",
    "validation/new": "Đã nộp, chờ duyệt",
    "validation/in progress": "Đang duyệt",
    "validation/rejected": "Bị trả lại",
    "acceptance/completed": "Đã duyệt",
  };
  return map[key] ?? `${stage} · ${state ?? "–"}`;
}

/** Ngưỡng lấy mẫu duyệt Cổng D – cố định theo quy trình (SRS 4.1). */
export const REVIEW_SAMPLE_PCT: Record<Risk, number> = { red: 100, yellow: 20, green: 5 };

/** Mẫu Xanh dưới ngưỡng này thì tỉ lệ lỗi chưa đủ tin cậy để báo động siết ngưỡng (1 ảnh lỗi = 100%). */
export const GREEN_SAMPLE_MIN = 5;
export const greenAlertReliable = (alert: boolean, images: number | null | undefined) =>
  alert && (images ?? 0) >= GREEN_SAMPLE_MIN;
