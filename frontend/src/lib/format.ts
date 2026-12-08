// Định dạng số/ngày kiểu Việt Nam. `null` luôn hiện thành ký hiệu thiếu, không bao giờ thành 0.

const DASH = "–";

export const fmtInt = (n: number) => n.toLocaleString("vi-VN");

export const fmtNum = (n: number | null | undefined, digits = 2) =>
  n == null ? DASH : n.toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits });

/** 0..1 → "74,0%". */
export const fmtRatio = (n: number | null | undefined, digits = 1) =>
  n == null ? DASH : `${fmtNum(n * 100, digits)}%`;

/** "06/12" như Figma (giờ địa phương). */
export const fmtDate = (iso: string) => {
  const d = new Date(iso);
  return `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}`;
};

export const fmtDateTime = (iso: string) =>
  new Date(iso).toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" });

/** % thay đổi Pilot so với Baseline; null khi thiếu một trong hai. */
export function pctChange(baseline: number | null | undefined, pilot: number | null | undefined): number | null {
  if (baseline == null || pilot == null || baseline === 0) return null;
  return ((pilot - baseline) / baseline) * 100;
}

export const fmtSigned = (n: number | null, digits = 0) =>
  n == null ? DASH : `${n > 0 ? "+" : n < 0 ? "−" : ""}${fmtNum(Math.abs(n), digits)}%`;

export const clamp01 = (n: number) => Math.min(1, Math.max(0, n));
