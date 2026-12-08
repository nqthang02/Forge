// Tooltip giải thích thuật ngữ tại chỗ (UX-07), lấy nội dung từ glossary.ts.
import { useState } from "react";
import { Link } from "react-router-dom";
import { GLOSSARY, type GlossaryKey } from "../glossary";

export function InfoTip({ term, className = "" }: { term: GlossaryKey; className?: string }) {
  const [open, setOpen] = useState(false);
  const item = GLOSSARY[term];
  if (!item) return null;
  return (
    <span
      className={`relative inline-flex items-center ${className}`}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        aria-label={`Giải thích ${item.label}`}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onClick={(e) => {
          e.stopPropagation();
          setOpen((v) => !v);
        }}
        className="inline-grid size-[15px] place-items-center rounded-full border border-line-strong bg-surface-2 text-[10px] font-semibold leading-none text-ink-2 transition hover:border-accent hover:bg-accent-soft hover:text-accent-ink focus:border-accent focus:outline-none"
      >
        i
      </button>
      {open && (
        <span
          role="tooltip"
          className="anim-pop absolute bottom-full left-1/2 z-50 mb-2 w-64 -translate-x-1/2 rounded-xl border border-line-strong bg-surface p-3 text-left shadow-lg"
        >
          <span className="block t-label text-ink">{item.label}</span>
          <span className="mt-1 block t-small text-ink-2">{item.summary}</span>
          <Link
            to="/guide#thuat-ngu"
            onClick={(e) => e.stopPropagation()}
            className="mt-2 inline-block t-caption text-accent-ink hover:underline"
          >
            Xem trong Hướng dẫn →
          </Link>
        </span>
      )}
    </span>
  );
}
