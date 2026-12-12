// Số liệu tính sẵn cho trang Tổng quan (kế hoạch tổng thể 12/12, Phần B). Chỉ dùng dữ liệu của GET /batches + /models.
import type { BatchSummary, ModelVersion, RiskCounts } from "../api/types";
import { REVIEW_SAMPLE_PCT } from "../labels";

/** Ảnh người phải xem của một batch.
 *  Có `review_count` (Backend đếm đúng ảnh trong mẫu duyệt nhánh Pilot) thì dùng; không thì ước theo luật lấy mẫu
 *  Cổng D: Đỏ 100 %, Vàng 20 %, Xanh 5 % (làm tròn lên, tối thiểu 1 ảnh Xanh khi có Xanh – SRS 3.2). */
export function reviewCount(b: Pick<BatchSummary, "risk_counts"> & { review_count?: number | null }): number {
  if (b.review_count != null) return b.review_count;
  return estimateReview(b.risk_counts);
}

export function estimateReview(c: RiskCounts): number {
  const y = Math.ceil((c.yellow * REVIEW_SAMPLE_PCT.yellow) / 100);
  const g = c.green > 0 ? Math.max(1, Math.ceil((c.green * REVIEW_SAMPLE_PCT.green) / 100)) : 0;
  return c.red + y + g;
}

export const routed = (c: RiskCounts) => c.red + c.yellow + c.green;

export interface ReviewLoad {
  routed: number;
  review: number;
  auto: number;
  share: number | null;
  risk: RiskCounts;
}

/** Tổng ảnh AI đã phân luồng, ảnh người phải xem, ảnh tự nhận (gộp nhiều batch). */
export function reviewLoad(batches: BatchSummary[]): ReviewLoad {
  const risk = { red: 0, yellow: 0, green: 0 };
  let review = 0;
  for (const b of batches) {
    const c = b.risk_counts;
    if (routed(c) === 0) continue;
    risk.red += c.red;
    risk.yellow += c.yellow;
    risk.green += c.green;
    review += reviewCount(b);
  }
  const total = routed(risk);
  return { routed: total, review, auto: Math.max(0, total - review), share: total ? review / total : null, risk };
}

export interface DayPoint {
  day: string; // yyyy-mm-dd theo giờ máy người dùng
  label: string; // dd/mm
  review: number;
  auto: number;
  batches: number;
}

const pad = (n: number) => String(n).padStart(2, "0");
export const localDay = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** Khối lượng ảnh theo ngày tạo batch, `days` ngày gần nhất tính tới `today` (mặc định hôm nay). */
export function byDay(batches: BatchSummary[], days = 14, today = new Date()): DayPoint[] {
  const out: DayPoint[] = [];
  const idx = new Map<string, DayPoint>();
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - i);
    const p = { day: localDay(d), label: `${pad(d.getDate())}/${pad(d.getMonth() + 1)}`, review: 0, auto: 0, batches: 0 };
    out.push(p);
    idx.set(p.day, p);
  }
  for (const b of batches) {
    const p = idx.get(localDay(new Date(b.created_at)));
    if (!p) continue;
    const r = reviewCount(b);
    p.batches += 1;
    p.review += r;
    p.auto += Math.max(0, routed(b.risk_counts) - r);
  }
  return out;
}

/** Model detector có mIoU test vàng, theo thứ tự phiên bản (v0, v1, … v8). */
export function detectorScores(models: ModelVersion[]): { name: string; miou: number; active: boolean }[] {
  const num = (n: string) => Number(n.replace(/\D+/g, "")) || 0;
  return models
    .filter((m) => m.kind === "detector" && typeof m.metrics.miou === "number")
    .map((m) => ({ name: m.name, miou: m.metrics.miou as number, active: m.active }))
    .sort((a, b) => num(a.name) - num(b.name));
}

/** % thay đổi giữa hai số (null khi thiếu). */
export function changePct(prev: number | null | undefined, cur: number | null | undefined): number | null {
  if (prev == null || cur == null || prev === 0) return null;
  return ((cur - prev) / Math.abs(prev)) * 100;
}
