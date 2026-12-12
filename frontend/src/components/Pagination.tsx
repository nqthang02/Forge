// Phân trang dùng chung cho bảng / danh sách / lưới (giao diện Aurora Glass).
// - usePaged: cắt mảng theo trang ở phía client, tự lùi về trang hợp lệ khi danh sách ngắn lại, về trang 1 khi đổi bộ lọc (resetKey).
// - Pagination: "11–20 trong 57 batch" + nút trang có dấu … + Trước/Sau (+ chọn số dòng/trang nếu cần).
//   Ẩn hoàn toàn khi chỉ có 1 trang (trừ khi showInfo) để không thêm rác giao diện.
import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { Icon } from "./Icon";

export interface Paged<T> {
  page: number; // 1-based
  pages: number;
  total: number;
  items: T[];
  setPage: (p: number) => void;
  perPage: number;
  setPerPage: (n: number) => void;
}

export function usePaged<T>(all: T[], perPageInit = 10, resetKey?: unknown): Paged<T> {
  const [page, setPageRaw] = useState(1);
  const [perPage, setPerPageRaw] = useState(perPageInit);
  const pages = Math.max(1, Math.ceil(all.length / perPage));
  const current = Math.min(page, pages);
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    setPageRaw(1);
  }, [resetKey]);
  const items = useMemo(() => all.slice((current - 1) * perPage, current * perPage), [all, current, perPage]);
  return {
    page: current,
    pages,
    total: all.length,
    items,
    perPage,
    setPage: (p) => setPageRaw(Math.max(1, Math.min(pages, p))),
    setPerPage: (n) => {
      setPerPageRaw(n);
      setPageRaw(1);
    },
  };
}

/** Dãy số trang gọn: 1 … 4 5 6 … 12 (luôn có trang đầu, cuối và 1 trang mỗi bên trang hiện tại). */
export function pageList(page: number, pages: number): (number | "…")[] {
  if (pages <= 7) return Array.from({ length: pages }, (_, i) => i + 1);
  const out: (number | "…")[] = [1];
  const lo = Math.max(2, page - 1);
  const hi = Math.min(pages - 1, page + 1);
  if (lo > 2) out.push("…");
  for (let i = lo; i <= hi; i++) out.push(i);
  if (hi < pages - 1) out.push("…");
  out.push(pages);
  return out;
}

const btn =
  "inline-grid h-8 min-w-8 place-items-center rounded-lg px-2 t-label tabular-nums transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-40";

export function Pagination({
  page,
  pages,
  total,
  perPage,
  onPage,
  unit = "mục",
  perPageOptions,
  onPerPage,
  scrollTo,
  showInfo = false,
  className = "",
}: {
  page: number;
  pages: number;
  total: number;
  perPage: number;
  onPage: (p: number) => void;
  unit?: string;
  perPageOptions?: number[];
  onPerPage?: (n: number) => void;
  /** Khi đổi trang, nếu đầu danh sách đã cuộn khuất thì cuộn về đó. */
  scrollTo?: RefObject<HTMLElement | null>;
  /** Vẫn hiện dòng "x–y trong N" khi chỉ có 1 trang. */
  showInfo?: boolean;
  className?: string;
}) {
  if (total === 0 || (pages <= 1 && !showInfo && !perPageOptions)) return null;
  const from = (page - 1) * perPage + 1;
  const to = Math.min(total, page * perPage);
  const go = (p: number) => {
    onPage(p);
    const el = scrollTo?.current;
    if (el && el.getBoundingClientRect().top < 72) el.scrollIntoView({ block: "start", behavior: "smooth" });
  };
  return (
    <nav aria-label="Phân trang" className={`flex flex-wrap items-center gap-x-3 gap-y-2 ${className}`}>
      <p className="flex-1 t-small text-ink-3" aria-live="polite">
        {from}–{to} trong {total} {unit}
      </p>
      {perPageOptions && onPerPage && (
        <label className="flex items-center gap-1.5 t-small text-ink-3">
          Mỗi trang
          <select
            value={perPage}
            onChange={(e) => onPerPage(Number(e.target.value))}
            className="h-8 rounded-lg border border-line-strong bg-surface px-2 t-label text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {perPageOptions.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
      )}
      {pages > 1 && (
        <div className="glass flex items-center gap-0.5 rounded-xl p-1">
          <button type="button" className={`${btn} text-ink-2 hover:bg-surface-2 hover:text-ink`} disabled={page <= 1} onClick={() => go(page - 1)} aria-label="Trang trước">
            <Icon name="chevron" size={16} className="rotate-90" />
          </button>
          {pageList(page, pages).map((p, i) =>
            p === "…" ? (
              <span key={`e${i}`} aria-hidden className="inline-grid h-8 min-w-6 place-items-center t-label text-ink-3">
                …
              </span>
            ) : (
              <button
                key={p}
                type="button"
                aria-current={p === page ? "page" : undefined}
                aria-label={`Trang ${p}`}
                onClick={() => go(p)}
                className={`${btn} ${p === page ? "bg-brand shadow-accent" : "text-ink-2 hover:bg-surface-2 hover:text-ink"} max-sm:[&:not([aria-current])]:hidden`}
              >
                {p}
              </button>
            ),
          )}
          <span className="hidden t-small text-ink-3 max-sm:inline">/ {pages}</span>
          <button type="button" className={`${btn} text-ink-2 hover:bg-surface-2 hover:text-ink`} disabled={page >= pages} onClick={() => go(page + 1)} aria-label="Trang sau">
            <Icon name="chevron" size={16} className="-rotate-90" />
          </button>
        </div>
      )}
    </nav>
  );
}
