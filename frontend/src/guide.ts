// Nội dung trang Hướng dẫn (bản 3 tab, 12/12): chi tiết từng bước, lỗi thường gặp, câu hỏi nhanh, mục Tra cứu và tour lần đầu.
// Nghiệp vụ gốc vẫn ở flow.ts (8 bước, 4 cổng) và glossary.ts (thuật ngữ); file này chỉ thêm phần "làm thế nào".
import type { BatchSummary, User } from "./api/types";
import { CURRENT_WEB_STEP, type FlowStep } from "./flow";
import { GLOSSARY, GLOSSARY_GROUPS } from "./glossary";

export type StepKey = FlowStep["key"];

export interface StepGuide {
  /** Làm gì (1 câu, bắt đầu bằng động từ). */
  doWhat: string;
  /** Dấu hiệu bước đã xong. */
  doneWhen: string;
  /** Lưu ý quan trọng nhất. */
  note: string;
  cta: string;
}

export const STEP_GUIDE: Record<StepKey, StepGuide> = {
  prepare: {
    doWhat: "Train detector và model QC trên Kaggle từ Seed GT, chọn ngưỡng Đỏ/Xanh.",
    doneWhen: "Model mới hiện ở trang Model với nhãn Đang dùng.",
    note: "Làm ngoài web, thường do người phụ trách model.",
    cta: "Xem Model",
  },
  validate: {
    doWhat: "Vào Batch → Tạo batch mới: chọn split có sẵn hoặc tải 4–50 ảnh .jpg/.png.",
    doneWhen: "Cổng A báo số ảnh hợp lệ, batch sang trạng thái Đã kiểm tra.",
    note: "Ảnh mờ, hỏng, sai kích thước hoặc thuộc test vàng bị loại kèm lý do.",
    cta: "Tạo batch",
  },
  run: {
    doWhat: "Mở batch, bấm Chạy AI và chờ thanh tiến độ chạy xong.",
    doneWhen: "Batch hiện số ảnh Đỏ / Vàng / Xanh.",
    note: "Lỗi giữa chừng thì bấm Chạy AI lại, ảnh đã xong được bỏ qua.",
    cta: "Mở batch",
  },
  push: {
    doWhat: "Trong chi tiết batch, bấm Đẩy lên CVAT.",
    doneWhen: "Có 3–4 task (Đỏ, Vàng, Xanh, Baseline) kèm link mở CVAT.",
    note: "Phải nối CVAT ở Cài đặt trước, nếu không nút bị khoá.",
    cta: "Mở batch",
  },
  review: {
    doWhat: "Mở task trên CVAT: sửa hết ảnh Đỏ trước, rồi Vàng và mẫu Xanh.",
    doneWhen: "Mọi job trên CVAT chuyển sang acceptance.",
    note: "Ảnh Xanh ngoài mẫu được tự nhận, không cần sửa.",
    cta: "Xem phân loại",
  },
  pull: {
    doWhat: "Bấm Lấy kết quả để kéo nhãn cuối (COCO) và log thao tác về.",
    doneWhen: "Batch sang trạng thái Đã lấy kết quả.",
    note: "Báo thiếu task/log: chuyển job sang acceptance hoặc upload tay.",
    cta: "Mở batch",
  },
  measure: {
    doWhat: "Bấm Đo để tính mIoU, clicks/object, giây/object, time saved.",
    doneWhen: "Trang So sánh có số liệu của batch.",
    note: "Lỗi mẫu Xanh trên 5% thì Cổng D báo động, nên siết ngưỡng.",
    cta: "Xem So sánh",
  },
  retrain: {
    doWhat: "Dùng nhãn người đã xác nhận để train model mới trên Kaggle.",
    doneWhen: "Model mới tốt hơn trên test vàng thì thay model cũ.",
    note: "Test vàng chỉ để chấm, không bao giờ dùng để train.",
    cta: "Xem Model",
  },
};

/** Vị trí người dùng trên sơ đồ 8 bước (chỉ số trong FLOW) theo batch mới nhất. */
export function currentFlowIndex(latest: BatchSummary | undefined): number {
  if (!latest) return 1;
  // WEB_STEPS = FLOW[1..6] nên chỉ số web + 1 = chỉ số FLOW; đã Đo (6) → bước Học lại (7).
  return CURRENT_WEB_STEP[latest.status] + 1;
}

export interface NextAction {
  title: string;
  desc: string;
  to: string;
  cta: string;
  tone: "accent" | "red" | "yellow" | "green";
}

/** Việc tiếp theo của người dùng: ưu tiên nối CVAT, rồi theo trạng thái batch mới nhất. */
export function nextAction(me: User | null | undefined, latest: BatchSummary | undefined): NextAction {
  if (me && me.cvat.status === "invalid") {
    return { title: "Token CVAT đã hỏng", desc: "Nối lại CVAT để đẩy task và lấy kết quả.", to: "/settings", cta: "Nối lại CVAT", tone: "red" };
  }
  if (me && !me.cvat.connected) {
    return { title: "Nối CVAT trước", desc: "Đăng nhập CVAT hoặc dán access token, mất khoảng 1 phút.", to: "/settings", cta: "Mở Cài đặt", tone: "accent" };
  }
  if (!latest) {
    return { title: "Tạo batch đầu tiên", desc: "Chọn split có sẵn hoặc tải 4–50 ảnh lên để bắt đầu.", to: "/batches", cta: "Tạo batch", tone: "accent" };
  }
  const at = `/batches/${latest.id}`;
  const name = `Batch “${latest.name}”`;
  switch (latest.status) {
    case "created":
      return { title: `${name} đang kiểm tra ảnh`, desc: "Cổng A đang lọc ảnh hỏng, mờ, sai kích thước.", to: at, cta: "Mở batch", tone: "accent" };
    case "validated":
      return { title: `${name} sẵn sàng chạy AI`, desc: "Bấm Chạy AI để chia ảnh thành Đỏ / Vàng / Xanh.", to: at, cta: "Chạy AI", tone: "accent" };
    case "ai_running":
      return { title: `${name} đang chạy AI`, desc: "Có thể rời trang, kết quả tự cập nhật.", to: at, cta: "Xem tiến độ", tone: "accent" };
    case "failed":
      return { title: `${name} chạy AI bị lỗi`, desc: "Bấm Chạy AI lại, ảnh đã xong được bỏ qua.", to: at, cta: "Chạy lại", tone: "red" };
    case "ai_done":
      return { title: `${name} đã chạy AI xong`, desc: "Xem phân loại rồi đẩy task lên CVAT để sửa.", to: at, cta: "Đẩy lên CVAT", tone: "yellow" };
    case "in_cvat":
      return { title: `${name} đang chờ sửa trên CVAT`, desc: "Sửa ảnh Đỏ trước, rồi Vàng và mẫu Xanh.", to: "/review", cta: "Mở phân loại", tone: "red" };
    case "results_pulled":
      return { title: `${name} đã lấy kết quả`, desc: "Bấm Đo để tính mIoU, clicks và time saved.", to: at, cta: "Đo chỉ số", tone: "yellow" };
    case "measured":
      return { title: `${name} đã hoàn tất`, desc: "Xem kết quả hoặc tạo batch tiếp theo.", to: "/compare", cta: "Xem So sánh", tone: "green" };
  }
}

export function stepHref(step: FlowStep, latestBatchId: number | undefined): string {
  const page = step.page ?? "/";
  if (!page.includes(":id")) return page;
  return latestBatchId ? page.replace(":id", String(latestBatchId)) : "/batches";
}

// ---------- Tra cứu: thuật ngữ + lỗi + câu hỏi nhanh ----------

export type LookupKind = "term" | "error" | "faq";

export interface LookupEntry {
  /** id DOM, cũng là đích của link /guide#<id> (InfoTip dùng thuat-ngu-<key>). */
  id: string;
  kind: LookupKind;
  title: string;
  /** Nhãn nhỏ: nhóm thuật ngữ / "Lỗi" / "Hỏi nhanh". */
  group: string;
  lines: { label?: string; text: string }[];
  link?: { to: string; label: string };
}

export const LOOKUP_KIND_LABEL: Record<LookupKind, string> = {
  term: "Thuật ngữ",
  error: "Lỗi thường gặp",
  faq: "Hỏi nhanh",
};

const COMMON_ERRORS: { id: string; symptom: string; cause: string; fix: string; to?: string; toLabel?: string }[] = [
  { id: "loi-day-cvat", symptom: "Nút “Đẩy lên CVAT” bị khoá", cause: "Chưa nối CVAT hoặc token đã hết hạn.", fix: "Vào Cài đặt → Kết nối CVAT, dán access token mới.", to: "/settings", toLabel: "Mở Cài đặt" },
  { id: "loi-409", symptom: "Báo 409 khi bấm nút hành động", cause: "Batch chưa tới bước cho phép.", fix: "Xem thanh bước ở chi tiết batch, làm xong bước trước.", to: "/batches", toLabel: "Mở Batch" },
  { id: "loi-batch-loi", symptom: "Batch chuyển sang “Lỗi”", cause: "Chạy AI lỗi giữa chừng hoặc backend vừa khởi động lại.", fix: "Bấm “Chạy AI lại”, ảnh đã xong được bỏ qua.", to: "/batches", toLabel: "Mở Batch" },
  { id: "loi-lay-ket-qua", symptom: "“Lấy kết quả” báo thiếu task / log", cause: "Job CVAT chưa sang acceptance hoặc thiếu file sự kiện.", fix: "Chuyển job sang acceptance, hoặc dùng đường “Làm tay” để upload." },
  { id: "loi-cong-b", symptom: "Cổng B báo “chưa có số liệu”", cause: "Batch chạy AI trước bản cập nhật 09/12.", fix: "Tạo batch mới hoặc chạy lại AI cho batch đó." },
  { id: "loi-tai-anh", symptom: "Tải ảnh lên bị từ chối", cause: "Ít hơn 4 hoặc nhiều hơn 50 ảnh, hoặc sai định dạng.", fix: "Chọn 4–50 ảnh .jpg/.png; ảnh lỗi được liệt kê kèm lý do.", to: "/batches", toLabel: "Tạo batch" },
];

const FAQ: { id: string; q: string; a: string; to?: string; toLabel?: string }[] = [
  { id: "hoi-sua-anh-nao", q: "Phải sửa những ảnh nào?", a: "Toàn bộ ảnh Đỏ, 20% ảnh Vàng và 5% ảnh Xanh được chọn làm mẫu. Ảnh còn lại được tự nhận.", to: "/review", toLabel: "Xem phân loại" },
  { id: "hoi-bao-lau", q: "Chạy AI mất bao lâu?", a: "Tuỳ số ảnh, thường vài phút cho 50 ảnh. Có thể rời trang, trạng thái tự cập nhật." },
  { id: "hoi-cvat-nao", q: "Dùng CVAT nào?", a: "CVAT bạn đã nối ở Cài đặt (local hoặc online). Task được tạo đúng trên CVAT đó.", to: "/settings", toLabel: "Mở Cài đặt" },
  { id: "hoi-thi-nghiem", q: "Batch thí nghiệm khác gì batch thường?", a: "Có thêm nhánh Baseline vẽ tay trên một nửa ảnh (H1 hoặc H2) để so thời gian có AI và không AI." },
  { id: "hoi-xem-lai-tour", q: "Xem lại tour giới thiệu ở đâu?", a: "Bấm “Xem tour” ở đầu trang Hướng dẫn này." },
];

export const LOOKUP: LookupEntry[] = [
  ...GLOSSARY_GROUPS.flatMap((g) =>
    g.keys.map<LookupEntry>((k) => ({
      id: `thuat-ngu-${k}`,
      kind: "term",
      title: GLOSSARY[k].term,
      group: g.title,
      lines: [{ text: GLOSSARY[k].summary }],
    })),
  ),
  ...COMMON_ERRORS.map<LookupEntry>((e) => ({
    id: e.id,
    kind: "error",
    title: e.symptom,
    group: "Lỗi",
    lines: [
      { label: "Nguyên nhân", text: e.cause },
      { label: "Cách xử lý", text: e.fix },
    ],
    link: e.to ? { to: e.to, label: e.toLabel ?? "Mở trang" } : undefined,
  })),
  ...FAQ.map<LookupEntry>((f) => ({
    id: f.id,
    kind: "faq",
    title: f.q,
    group: "Hỏi nhanh",
    lines: [{ text: f.a }],
    link: f.to ? { to: f.to, label: f.toLabel ?? "Mở trang" } : undefined,
  })),
];

/** Bỏ dấu tiếng Việt + chữ thường để gõ "loi" vẫn khớp "Lỗi". */
export function fold(s: string): string {
  return s
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "D")
    .toLowerCase();
}

export function searchLookup(entries: LookupEntry[], query: string, kind: LookupKind | "all"): LookupEntry[] {
  const q = fold(query.trim());
  return entries.filter((e) => {
    if (kind !== "all" && e.kind !== kind) return false;
    if (!q) return true;
    return fold(`${e.title} ${e.group} ${e.lines.map((l) => l.text).join(" ")}`).includes(q);
  });
}

// ---------- Tour lần đầu ----------

export interface TourStep {
  /** Giá trị data-tour của phần tử cần chỉ (mục sidebar); bỏ trống = thẻ ở giữa màn hình. */
  target?: string;
  title: string;
  body: string;
}

export const TOUR_STORAGE_KEY = "labelforge-tour-done";
export const TOUR_START_EVENT = "labelforge:tour";

export const TOUR: TourStep[] = [
  { title: "Chào mừng tới LabelForge", body: "AI gán nhãn trước, bạn chỉ sửa chỗ AI dễ sai. Tour 6 bước, khoảng 1 phút." },
  { target: "/settings", title: "Nối CVAT", body: "Đăng nhập CVAT hoặc dán access token. Task sửa nhãn sẽ được tạo trên CVAT này." },
  { target: "/batches", title: "Tạo batch và chạy AI", body: "Tải 4–50 ảnh, bấm Chạy AI, rồi Đẩy lên CVAT. Mọi nút nằm trong chi tiết batch." },
  { target: "/review", title: "Sửa theo màu", body: "Đỏ sửa hết, Vàng và Xanh chỉ sửa ảnh mẫu. Mở thẳng CVAT từ đây." },
  { target: "/compare", title: "Xem kết quả", body: "Sau khi Lấy kết quả và Đo: mIoU, clicks/object, thời gian tiết kiệm." },
  { target: "/guide", title: "Cần thì xem lại", body: "Trang Hướng dẫn cho biết bạn đang ở bước nào và việc tiếp theo." },
];

