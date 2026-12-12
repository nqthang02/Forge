import { describe, expect, it } from "vitest";
import type { BatchSummary, User } from "./api/types";
import { FLOW } from "./flow";
import { GLOSSARY } from "./glossary";
import { LOOKUP, STEP_GUIDE, currentFlowIndex, fold, nextAction, searchLookup } from "./guide";

const batch = (status: BatchSummary["status"]): BatchSummary => ({
  id: 7,
  name: "b7",
  status,
  split: null,
  image_count: 10,
  risk_counts: { red: 1, yellow: 2, green: 7 },
  created_at: "2026-12-12T00:00:00Z",
});

const user = (connected: boolean, status: "ok" | "invalid" | null = connected ? "ok" : null): User => ({
  id: 1,
  email: "a@b.c",
  display_name: "A",
  cvat: { connected, url: null, cvat_username: null, token_last4: null, status, verified_at: null },
});

describe("guide content", () => {
  it("có hướng dẫn cho đủ 8 bước", () => {
    expect(FLOW).toHaveLength(8);
    for (const s of FLOW) expect(STEP_GUIDE[s.key].doWhat.length).toBeGreaterThan(0);
  });

  it("mọi thuật ngữ có trong Tra cứu với id thuat-ngu-<key> (link InfoTip)", () => {
    for (const k of Object.keys(GLOSSARY)) expect(LOOKUP.some((e) => e.id === `thuat-ngu-${k}`)).toBe(true);
    expect(new Set(LOOKUP.map((e) => e.id)).size).toBe(LOOKUP.length);
  });

  it("tìm không dấu và lọc theo loại", () => {
    expect(fold("Lỗi Đỏ")).toBe("loi do");
    expect(searchLookup(LOOKUP, "token", "error").length).toBeGreaterThan(0);
    expect(searchLookup(LOOKUP, "miou", "term").map((e) => e.id)).toContain("thuat-ngu-miou");
    expect(searchLookup(LOOKUP, "", "faq").every((e) => e.kind === "faq")).toBe(true);
  });

  it("vị trí và việc tiếp theo theo batch mới nhất", () => {
    expect(currentFlowIndex(undefined)).toBe(1);
    expect(currentFlowIndex(batch("ai_done"))).toBe(3);
    expect(currentFlowIndex(batch("measured"))).toBe(7);
    expect(nextAction(user(false), undefined).to).toBe("/settings");
    expect(nextAction(user(true, "invalid"), batch("ai_done")).to).toBe("/settings");
    expect(nextAction(user(true), undefined).to).toBe("/batches");
    expect(nextAction(user(true), batch("ai_done")).to).toBe("/batches/7");
    expect(nextAction(user(true), batch("in_cvat")).to).toBe("/review");
  });
});
