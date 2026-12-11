import type { CvatServerInfo, ServerMatch } from "../api/types";

/** "cvat.edufun.ai · CVAT 2.76.0 · có SAM2" */
export function serverLabel(s: CvatServerInfo | null | undefined): string {
  if (!s) return "chưa rõ server";
  const host = (s.url ?? "?").replace(/^https?:\/\//, "");
  const sam = s.sam2 === true ? "có SAM2" : s.sam2 === false ? "không có SAM2" : "chưa rõ SAM2";
  return `${host} · CVAT ${s.version ?? "?"} · ${sam}`;
}

export const SERVER_MATCH: Record<ServerMatch, { text: string; tone: "green" | "yellow" | "red" | "neutral" }> = {
  same: { text: "Cùng server, cùng bản", tone: "green" },
  compatible: { text: "Khác server/bản · cùng công cụ", tone: "yellow" },
  mixed: { text: "Khác công cụ SAM2", tone: "red" },
  unknown: { text: "Chưa đủ thông tin server", tone: "neutral" },
};
