/* Lucian UX/UI Prompt #072 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/#072 */
// Danh sách cảnh báo trong thẻ (lỗi kiểm tra trước khi Đo, cảnh báo dữ liệu…). Port từ "Collapsing inline alerts":
// giữ hàng cảnh báo có vạch màu + biểu tượng, nút "Chi tiết" mở log, và hiệu ứng gập chiều cao khi một cảnh báo biến mất.
// [Labelpilot] cảnh báo đến từ dữ liệu (không có nút ×): khi dữ liệu hết lỗi, hàng tự gập lại; hàng mới mở ra.
import { useEffect, useRef, useState } from "react";

export type AlertTone = "danger" | "warn" | "accent" | "mint";

export interface AlertItem {
  key: string;
  tone: AlertTone;
  title: string;
  text?: string;
  /** Nội dung dài (log, danh sách ảnh) – ẩn sau nút "Chi tiết". */
  details?: string;
}

const COLOR: Record<AlertTone, string> = {
  danger: "var(--ux-danger)",
  warn: "var(--ux-warn)",
  accent: "var(--ux-accent)",
  mint: "var(--ux-mint)",
};

const ICON: Record<AlertTone, string> = {
  danger: "M8 4.5v4M8 11.2h.01",
  warn: "M8 2.5l6 10.5H2zM8 7v2.5M8 11.3h.01",
  accent: "M8 7.5v4M8 4.8h.01",
  mint: "M4 8.4l2.6 2.6L12 5.5",
};

interface Shown {
  item: AlertItem;
  gone: boolean;
}

const GONE_MS = 600; // .45s gập + .12s trễ trong CSS

export function InlineAlerts({ items, className = "" }: { items: AlertItem[]; className?: string }) {
  const [shown, setShown] = useState<Shown[]>(() => items.map((item) => ({ item, gone: false })));
  const first = useRef(true);
  const latest = useRef(items);
  latest.current = items;
  // chỉ chạy lại khi NỘI DUNG đổi (cha tạo mảng mới mỗi lần render)
  const sig = items.map((i) => `${i.key}\u0001${i.title}\u0001${i.text ?? ""}\u0001${i.details ?? ""}`).join("\u0002");

  useEffect(() => {
    const items = latest.current;
    if (first.current) {
      first.current = false;
      return;
    }
    const keys = new Set(items.map((i) => i.key));
    setShown((prev) => {
      const prevKeys = new Set(prev.map((s) => s.item.key));
      const kept = prev.map((s) =>
        keys.has(s.item.key) ? { item: items.find((i) => i.key === s.item.key)!, gone: false } : { ...s, gone: true },
      );
      const added = items.filter((i) => !prevKeys.has(i.key)).map((item) => ({ item, gone: true }));
      return [...kept, ...added];
    });
    // hàng mới: vẽ ở trạng thái gập rồi mở ra ở khung hình sau (dùng lại transition của .u072-it)
    const raf = requestAnimationFrame(() =>
      requestAnimationFrame(() => setShown((prev) => prev.map((s) => (keys.has(s.item.key) ? { ...s, gone: false } : s)))),
    );
    const t = window.setTimeout(() => setShown((prev) => prev.filter((s) => keys.has(s.item.key))), GONE_MS);
    return () => {
      cancelAnimationFrame(raf);
      clearTimeout(t);
    };
  }, [sig]);

  if (shown.length === 0) return null;
  return (
    <div className={`ux u072 ${className}`}>
      <ul className="u072-list">
        {shown.map(({ item, gone }) => (
          <li key={item.key} className={`u072-it${gone ? " gone" : ""}`} inert={gone || undefined}>
            <div>
              <AlertRow item={item} />
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function AlertRow({ item }: { item: AlertItem }) {
  const [open, setOpen] = useState(false);
  return (
    <div
      className="u072-a"
      role={item.tone === "danger" ? "alert" : "status"}
      style={{ ["--c" as string]: COLOR[item.tone] }}
    >
      <span className="u072-ic" aria-hidden="true">
        <svg viewBox="0 0 16 16">
          <path d={ICON[item.tone]} />
        </svg>
      </span>
      <div className="u072-tx">
        <b>{item.title}</b>
        {item.text && <p>{item.text}</p>}
        {item.details && (
          <>
            <button className="u072-more" type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
              {open ? "Ẩn " : "Chi tiết "}
              <svg viewBox="0 0 12 12" aria-hidden="true">
                <path d="M3 4.5l3 3 3-3" />
              </svg>
            </button>
            <div className={`u072-log${open ? " on" : ""}`}>
              <div>
                <code>{item.details}</code>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
