// Bộ thuật ngữ dùng chung cho InfoTip và mục Thuật ngữ của trang Hướng dẫn (UX-07).
export interface GlossaryItem {
  term: string;
  label: string;
  summary: string;
}

export const GLOSSARY: Record<string, GlossaryItem> = {
  risk_colors: {
    term: "Đỏ / Vàng / Xanh",
    label: "Mức rủi ro Đỏ / Vàng / Xanh",
    summary: "Mức rủi ro mask AI của cả ảnh do Cổng C chấm. Đỏ = nhiều khả năng sai, phải sửa kỹ; Xanh = độ tin cậy cao.",
  },
  qc_score: {
    term: "Điểm QC",
    label: "Điểm QC ảnh",
    summary: "Độ tin cậy mask của cả ảnh (0–1), bằng 1 − trung bình P(sai) của các object. Điểm thấp = nghi sai.",
  },
  p_wrong: {
    term: "P(sai)",
    label: "Xác suất sai P(sai)",
    summary: "Xác suất mask của một object bị sai so với thực tế, do model QC dự đoán.",
  },
  det: {
    term: "det",
    label: "Điểm det (YOLO-World)",
    summary: "Độ tự tin của bộ phát hiện YOLO-World khi tìm thấy bounding box ban đầu.",
  },
  sam: {
    term: "SAM",
    label: "Điểm SAM",
    summary: "Điểm tự tin do SAM2 tự đánh giá chất lượng mask mà nó tạo ra cho object.",
  },
  box_mask_iou: {
    term: "IoU box–mask",
    label: "IoU box–mask",
    summary: "Mức độ khớp giữa khung bao (box) và mask SAM2; giá trị thấp báo hiệu mask bị lệch hoặc tràn.",
  },
  review_sample: {
    term: "Mẫu duyệt",
    label: "Mẫu duyệt",
    summary: "Ảnh được chọn ngẫu nhiên (100% Đỏ, 20% Vàng, 5% Xanh) để người kiểm tra chất lượng ở Cổng D.",
  },
  auto_accept: {
    term: "Tự nhận",
    label: "Tự nhận (Auto-accept)",
    summary: "Ảnh Xanh không nằm trong mẫu duyệt: hệ thống tin tưởng dùng thẳng mask AI mà không cần người sửa.",
  },
  recovered: {
    term: "Khôi phục",
    label: "Object khôi phục",
    summary: "Object AI tìm lại được ở lượt suy luận bổ sung sau khi Cổng B rà soát.",
  },
  pilot_baseline: {
    term: "Pilot / Baseline",
    label: "Nhánh Pilot / Baseline",
    summary: "Pilot = người sửa trên mask gợi ý của AI; Baseline = người tự vẽ polygon hoàn toàn bằng tay (không AI).",
  },
  halves: {
    term: "H1 / H2",
    label: "Nửa H1 / H2",
    summary: "Cách chia đôi batch thí nghiệm: một nửa làm Baseline, nửa còn lại làm Pilot để so sánh công bằng.",
  },
  gold_test: {
    term: "Test vàng",
    label: "Tập Test vàng",
    summary: "200 ảnh có Ground Truth chuẩn chỉ dùng để chấm model, không bao giờ dùng để train hay chỉnh ngưỡng.",
  },
  miou: {
    term: "mIoU",
    label: "mIoU",
    summary: "Mean Intersection over Union (0–1): mức độ trùng khớp trung bình giữa mask dự đoán và Ground Truth.",
  },
  clicks_per_object: {
    term: "Clicks / object",
    label: "Clicks / object",
    summary: "Số thao tác chuột trung bình để hoàn thành một object trên CVAT (trích xuất từ log sự kiện).",
  },
  time_saved: {
    term: "Time saved",
    label: "Time saved (%)",
    summary: "Phần trăm thời gian thao tác trên mỗi object mà nhánh Pilot tiết kiệm được so với Baseline.",
  },
};

export type GlossaryKey = keyof typeof GLOSSARY;

/** Nhóm thuật ngữ theo chỗ người dùng gặp chúng trong luồng (trang Hướng dẫn hiện theo nhóm). */
export const GLOSSARY_GROUPS: { id: string; title: string; hint: string; keys: GlossaryKey[] }[] = [
  { id: "phan-luong", title: "Phân luồng · Cổng C", hint: "AI chấm ảnh nào cần người xem", keys: ["risk_colors", "qc_score", "p_wrong"] },
  { id: "diem-object", title: "Điểm của từng object", hint: "Hiện ở trang chi tiết ảnh", keys: ["det", "sam", "box_mask_iou", "recovered"] },
  { id: "duyet", title: "Duyệt · Cổng D", hint: "Ảnh nào người phải kiểm tra", keys: ["review_sample", "auto_accept"] },
  { id: "thi-nghiem", title: "Thí nghiệm", hint: "Cách so sánh có AI và không AI", keys: ["pilot_baseline", "halves", "gold_test"] },
  { id: "chi-so", title: "Chỉ số đánh giá", hint: "Hiện ở trang So sánh", keys: ["miou", "clicks_per_object", "time_saved"] },
];
