// Bảng map luồng dùng chung – nguồn sự thật duy nhất giữa Hướng dẫn, Thanh bước, Tổng quan (UX-01).
import type { Status } from "./api/types";

export type GateId = "A" | "B" | "C" | "D";

export interface FlowStep {
  key: "prepare" | "validate" | "run" | "push" | "review" | "pull" | "measure" | "retrain";
  label: string;
  shortLabel: string;
  stage: string;
  gates: GateId[];
  where: "web" | "cvat" | "kaggle";
  input: string;
  output: string;
  page?: string;
  inWeb: boolean;
}

export const FLOW: FlowStep[] = [
  {
    key: "prepare",
    label: "Chuẩn bị model",
    shortLabel: "Chuẩn bị",
    stage: "GĐ0",
    gates: [],
    where: "kaggle",
    input: "Seed GT",
    output: "Model detector, model QC, ngưỡng Đỏ/Xanh",
    page: "/models",
    inWeb: false,
  },
  {
    key: "validate",
    label: "Kiểm tra ảnh",
    shortLabel: "Kiểm tra",
    stage: "GĐ1",
    gates: ["A"],
    where: "web",
    input: "Ảnh từ pool / upload",
    output: "Loại ảnh hỏng, mờ, sai kích thước, ảnh thuộc test vàng; giữ danh sách ảnh hợp lệ",
    page: "/batches/:id",
    inWeb: true,
  },
  {
    key: "run",
    label: "Chạy AI",
    shortLabel: "AI",
    stage: "GĐ2",
    gates: ["B", "C"],
    where: "web",
    input: "Ảnh hợp lệ",
    output: "YOLO-World tìm vật thể, Cổng B lọc box, SAM2 tạo mask, Cổng C chấm rủi ro Đỏ/Vàng/Xanh",
    page: "/review",
    inWeb: true,
  },
  {
    key: "push",
    label: "Đẩy lên CVAT",
    shortLabel: "Đẩy",
    stage: "GĐ3",
    gates: [],
    where: "web",
    input: "Mask AI",
    output: "Tạo 3–4 task trong CVAT của bạn (pilot_red/yellow/green + baseline nếu là batch thí nghiệm)",
    page: "/batches/:id",
    inWeb: true,
  },
  {
    key: "review",
    label: "Sửa và duyệt",
    shortLabel: "Sửa",
    stage: "GĐ3",
    gates: ["D"],
    where: "cvat",
    input: "Task trên CVAT",
    output: "Sửa ảnh Đỏ trước, rồi Vàng; duyệt toàn bộ Đỏ và các ảnh mẫu (Cổng D) → job acceptance",
    page: "/review",
    inWeb: true,
  },
  {
    key: "pull",
    label: "Lấy kết quả",
    shortLabel: "Kết quả",
    stage: "GĐ4",
    gates: [],
    where: "web",
    input: "Job CVAT đã xong",
    output: "Tải nhãn cuối (COCO) và log thao tác (events) từ CVAT về Backend",
    page: "/batches/:id",
    inWeb: true,
  },
  {
    key: "measure",
    label: "Đo chỉ số",
    shortLabel: "Đo",
    stage: "GĐ4",
    gates: ["D"],
    where: "web",
    input: "Nhãn cuối, GT (nếu có)",
    output: "mIoU, clicks/object, giây/object, time saved, tỉ lệ AI đúng theo màu",
    page: "/compare",
    inWeb: true,
  },
  {
    key: "retrain",
    label: "Học lại",
    shortLabel: "Học lại",
    stage: "GĐ4 → GĐ0",
    gates: [],
    where: "kaggle",
    input: "Nhãn người xác nhận (Đỏ, Vàng, mẫu)",
    output: "Model vN+1 nếu tốt hơn trên test vàng",
    page: "/models",
    inWeb: false,
  },
];

export const WEB_STEPS = FLOW.filter((s) => s.inWeb);

export const GATES: Record<
  GateId,
  { name: string; checks: string; onFail: string; kind: "auto" | "human"; pageLabel: string }
> = {
  A: {
    name: "Cổng A – Kiểm tra ảnh",
    checks: "Ảnh đọc được, đủ kích thước, không mờ/đơn sắc, không thuộc test vàng",
    onFail: "Loại ảnh, ghi lý do (not_found, corrupt, blurry, test_leak…)",
    kind: "auto",
    pageLabel: "Batch chi tiết",
  },
  B: {
    name: "Cổng B – Lọc box",
    checks: "Box quá nhỏ (< 0,02% diện tích), trùng (NMS 0,6; khác lớp 0,7), nắp capo xe mình; box < 0,3 gắn đáng ngờ",
    onFail: "Bỏ box nhiễu hoặc gắn cờ suspect",
    kind: "auto",
    pageLabel: "Panel bước Chạy AI",
  },
  C: {
    name: "Cổng C – Phân luồng rủi ro",
    checks: "Model QC chấm xác suất mask sai P(sai) từng object, gộp thành điểm QC ảnh",
    onFail: "Đỏ: duyệt 100% · Vàng: mẫu 20% · Xanh: tự nhận, mẫu 5%",
    kind: "auto",
    pageLabel: "Phân loại (Cổng C)",
  },
  D: {
    name: "Cổng D – Duyệt & kiểm chứng",
    checks: "Người duyệt toàn bộ Đỏ + mẫu Vàng/Xanh trên CVAT; đạt khi IoU ≥ 0,9 (vật nhỏ/che ≥ 0,8), không thiếu object",
    onFail: "Sửa tiếp rồi duyệt lại; lỗi mẫu Xanh > 5% → báo động, đề xuất siết ngưỡng",
    kind: "human",
    pageLabel: "CVAT · So sánh",
  },
};

/** Chỉ số bước trong WEB_STEPS (0..5, hoặc 6 = hoàn tất) theo trạng thái batch. */
export const CURRENT_WEB_STEP: Record<Status, number> = {
  created: 0,
  validated: 1,
  ai_running: 1,
  failed: 1,
  ai_done: 2,
  in_cvat: 3,
  results_pulled: 5,
  measured: 6,
};

export function stepLabelWithGate(step: FlowStep): string {
  if (step.gates.length === 0) return step.stage;
  if (step.key === "measure") return `${step.stage} · kiểm chứng ${step.gates.join("+")}`;
  return `${step.stage} · Cổng ${step.gates.join("+")}`;
}
