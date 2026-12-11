// Tooltip giải thích thuật ngữ tại chỗ (UX-07), lấy nội dung từ glossary.ts.
// Vẽ qua portal ra <body> để không bị cắt bởi thẻ cha có overflow-hidden; tự canh trong màn hình
// (lật xuống dưới khi phía trên không đủ chỗ, kẹp trái/phải cách mép 8px).
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router-dom";
import { GLOSSARY, type GlossaryKey } from "../glossary";

const WIDTH = 272;
const GAP = 8;
const MARGIN = 8;

type Pos = { top: number; left: number; arrowLeft: number; below: boolean };

export function InfoTip({ term, className = "" }: { term: GlossaryKey; className?: string }) {
  const [open, setOpen] = useState(false);
  const [pos, setPos] = useState<Pos | null>(null);
  const btnRef = useRef<HTMLButtonElement>(null);
  const tipRef = useRef<HTMLSpanElement>(null);
  const closeTimer = useRef<number | undefined>(undefined);
  const item = GLOSSARY[term];

  const show = () => {
    window.clearTimeout(closeTimer.current);
    setOpen(true);
  };
  // Trễ một chút để kịp đưa chuột từ nút sang tooltip (bấm link "Xem trong Hướng dẫn").
  const hide = () => {
    window.clearTimeout(closeTimer.current);
    closeTimer.current = window.setTimeout(() => setOpen(false), 120);
  };

  const place = useCallback(() => {
    const btn = btnRef.current;
    const tip = tipRef.current;
    if (!btn || !tip) return;
    const r = btn.getBoundingClientRect();
    const h = tip.offsetHeight;
    const vw = window.innerWidth;
    const center = r.left + r.width / 2;
    const left = Math.min(Math.max(center - WIDTH / 2, MARGIN), vw - WIDTH - MARGIN);
    const below = r.top - h - GAP < MARGIN;
    const top = below ? r.bottom + GAP : r.top - h - GAP;
    setPos({ top, left, arrowLeft: Math.min(Math.max(center - left, 14), WIDTH - 14), below });
  }, []);

  useLayoutEffect(() => {
    if (open) place();
    else setPos(null);
  }, [open, place]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("scroll", place, true);
    window.addEventListener("resize", place);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("scroll", place, true);
      window.removeEventListener("resize", place);
      window.removeEventListener("keydown", onKey);
    };
  }, [open, place]);

  useEffect(() => () => window.clearTimeout(closeTimer.current), []);

  if (!item) return null;
  return (
    <span className={`inline-flex items-center ${className}`} onMouseEnter={show} onMouseLeave={hide}>
      <button
        ref={btnRef}
        type="button"
        aria-label={`Giải thích ${item.label}`}
        aria-expanded={open}
        onFocus={show}
        onBlur={hide}
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOpen((v) => !v);
        }}
        className={`inline-grid size-[15px] place-items-center rounded-full border text-[10px] font-semibold leading-none transition focus:outline-none ${
          open
            ? "border-accent bg-accent-soft text-accent-ink"
            : "border-line-strong bg-surface-2 text-ink-2 hover:border-accent hover:bg-accent-soft hover:text-accent-ink"
        }`}
      >
        i
      </button>
      {open &&
        createPortal(
          <span
            ref={tipRef}
            role="tooltip"
            onMouseEnter={show}
            onMouseLeave={hide}
            style={{ top: pos?.top ?? -9999, left: pos?.left ?? -9999, width: WIDTH, visibility: pos ? "visible" : "hidden" }}
            className="anim-pop fixed z-[1000] block rounded-xl border border-line-strong bg-surface p-3 text-left shadow-xl"
          >
            <span
              aria-hidden
              style={{ left: (pos?.arrowLeft ?? WIDTH / 2) - 5 }}
              className={`absolute size-2.5 rotate-45 border-line-strong bg-surface ${
                pos?.below ? "-top-[6px] border-l border-t" : "-bottom-[6px] border-b border-r"
              }`}
            />
            <span className="block t-label text-ink">{item.label}</span>
            <span className="mt-1 block t-small leading-relaxed text-ink-2">{item.summary}</span>
            <Link
              to={`/guide#thuat-ngu-${term}`}
              onClick={(e) => {
                e.stopPropagation();
                setOpen(false);
              }}
              className="mt-2 inline-block t-caption font-medium text-accent-ink hover:underline"
            >
              Xem trong Hướng dẫn →
            </Link>
          </span>,
          document.body,
        )}
    </span>
  );
}
