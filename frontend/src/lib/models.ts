// Diễn giải tên model / chỉ số kỹ thuật thành chữ người dùng hiểu được (không hiện khóa DB thô).

/** Số phiên bản của detector "vN" (null nếu tên không theo mẫu). */
function versionNo(name: string): number | null {
  const m = /^v(\d+)/.exec(name);
  return m ? Number(m[1]) : null;
}

/** Công nghệ rút gọn theo phiên bản: v0–v11 dùng YOLO-World, từ v12 dùng YOLO26; mask luôn do SAM2. */
export function detectorTech(name: string): string {
  const n = versionNo(name);
  return n != null && n >= 12 ? "YOLO26 + SAM2" : "YOLO-World + SAM2";
}

/** Thành phần chi tiết của bộ model detector (phát hiện vật thể + vẽ mask). */
export function detectorParts(name: string): { detector: string; segmenter: string } {
  if (name === "v13") return { detector: "YOLO26-X", segmenter: "SAM2.1-S (tinh chỉnh)" };
  if (name === "v12") return { detector: "YOLO26-L", segmenter: "SAM2.1-T (tinh chỉnh)" };
  if (name === "v0") return { detector: "YOLO-World", segmenter: "SAM2 gốc" };
  return { detector: "YOLO-World (tinh chỉnh)", segmenter: "SAM2 (tinh chỉnh)" };
}

/** "qc-13" → "QC-13"; không có → chấm theo luật. */
export function qcLabel(name: string | null | undefined): string {
  return name ? name.toUpperCase() : "QC theo luật";
}

/** Dòng ngắn cho tiêu đề: "Model v13 · YOLO26 + SAM2 · QC-13". */
export function modelLine(detector: string, qc?: string | null): string {
  return [`Model ${detector}`, detectorTech(detector), qc ? qcLabel(qc) : null].filter(Boolean).join(" · ");
}

/** Tên tiếng Việt cho các chỉ số trong bảng model_versions.metrics / gold_v0_v1.json. */
export const METRIC_LABEL: Record<string, { label: string; hint: string; kind: "score" | "count" }> = {
  miou: { label: "Độ chính xác mask", hint: "mIoU trên test vàng 200 ảnh, càng gần 1 càng tốt", kind: "score" },
  hard_miou: { label: "Lớp khó", hint: "mIoU trên các loại khó (xe đạp, người lái, tàu…)", kind: "score" },
  vn_miou: { label: "Ảnh Việt Nam", hint: "mIoU trên 150 ảnh đường phố Việt Nam nhóm tự gán", kind: "score" },
  idd_miou: { label: "Ảnh Ấn Độ (IDD)", hint: "mIoU trên ảnh đường phố Ấn Độ", kind: "score" },
  sam_oracle_miou: { label: "Trần của SAM", hint: "mIoU nếu box hoàn hảo, cho biết giới hạn của khâu vẽ mask", kind: "score" },
  auc_cv: { label: "Độ tin cậy chấm rủi ro", hint: "AUC: khả năng phân biệt mask đúng và sai, càng gần 1 càng tốt", kind: "score" },
  objects: { label: "Số vật thể đã học", hint: "Số mask dùng để huấn luyện bộ chấm", kind: "count" },
};

/** Lấy các chỉ số đáng hiển thị (đã biết tên), theo thứ tự trong METRIC_LABEL. */
export function readableMetrics(metrics: Record<string, unknown>): { key: string; label: string; hint: string; value: number; kind: "score" | "count" }[] {
  return Object.entries(METRIC_LABEL)
    .filter(([k]) => typeof metrics[k] === "number")
    .map(([k, m]) => ({ key: k, ...m, value: metrics[k] as number }));
}
