import { describe, expect, it } from "vitest";
import type { BatchSummary } from "../api/types";
import { byDay, detectorScores, estimateReview, reviewLoad } from "./overview";

const b = (id: number, red: number, yellow: number, green: number, created = "2026-12-10T09:00:00Z", extra = {}): BatchSummary =>
  ({ id, name: `b${id}`, status: "ai_done", split: null, image_count: red + yellow + green, risk_counts: { red, yellow, green }, created_at: created, ...extra }) as BatchSummary;

describe("reviewLoad", () => {
  it("ước số ảnh phải xem theo luật Cổng D (làm tròn lên, tối thiểu 1 Xanh)", () => {
    expect(estimateReview({ red: 15, yellow: 5, green: 0 })).toBe(15 + 1);
    expect(estimateReview({ red: 0, yellow: 0, green: 3 })).toBe(1);
    expect(estimateReview({ red: 2, yellow: 11, green: 40 })).toBe(2 + 3 + 2);
  });
  it("ưu tiên review_count do Backend đếm", () => {
    const r = reviewLoad([b(1, 10, 10, 10, undefined, { review_count: 14 }), b(2, 0, 0, 0)]);
    expect(r).toMatchObject({ routed: 30, review: 14, auto: 16 });
    expect(r.share).toBeCloseTo(14 / 30);
  });
  it("không có ảnh nào thì share null", () => expect(reviewLoad([b(1, 0, 0, 0)]).share).toBeNull());
});

describe("byDay", () => {
  it("gom theo ngày, đủ số ngày, ngày trống = 0", () => {
    const days = byDay([b(1, 4, 0, 0, "2026-12-10T09:00:00"), b(2, 0, 0, 20, "2026-12-10T10:00:00")], 3, new Date(2026, 11, 11));
    expect(days.map((d) => d.label)).toEqual(["09/12", "10/12", "11/12"]);
    expect(days[1]).toMatchObject({ batches: 2, review: 4 + 1, auto: 19 });
    expect(days[0].batches).toBe(0);
  });
});

describe("detectorScores", () => {
  it("lọc detector có mIoU, sắp theo số phiên bản", () => {
    const s = detectorScores([
      { name: "v8", kind: "detector", active: true, metrics: { miou: 0.658 } },
      { name: "qc-8", kind: "qc", active: true, metrics: { auc: 0.79 } },
      { name: "v0", kind: "detector", active: false, metrics: { miou: 0.529 } },
      { name: "v1", kind: "detector", active: false, metrics: {} },
    ]);
    expect(s.map((x) => x.name)).toEqual(["v0", "v8"]);
  });
});
