// Thành phần cơ bản theo hệ "Labelpilot v3" (Figma: Button v3, Chip v3, Field, StatCell).
import { useEffect, useId, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { GlowGroup, useGlow } from "./lucian/GlowGroup";
import { Link, type LinkProps } from "react-router-dom";
import * as m from "motion/react-m";
import type { Tone } from "../labels";
import { DUR, EASE_OUT } from "../lib/motion";
import { Icon, type IconName } from "./Icon";
import { CountUp } from "./motion";

// ---------- Button ----------
type Variant = "primary" | "secondary" | "ghost";

const VARIANT: Record<Variant, string> = {
  primary: "bg-brand shadow-accent hover:brightness-110 hover:shadow-glow",
  secondary: "bg-surface/70 text-ink border border-line-strong backdrop-blur-sm hover:border-accent/60 hover:bg-surface",
  ghost: "text-ink-2 hover:bg-surface-2 hover:text-ink",
};

export const buttonClass = (variant: Variant = "secondary", extra = "") =>
  `inline-flex items-center justify-center gap-[7px] rounded-lg px-4 py-2 t-body font-semibold whitespace-nowrap transition-all duration-150
   active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-1 disabled:pointer-events-none disabled:opacity-50 ${VARIANT[variant]} ${extra}`;

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  icon?: IconName;
  loading?: boolean;
}

export function Button({ variant, icon, loading, className, children, disabled, type = "button", ...rest }: ButtonProps) {
  const isArrow = icon === "arrow-right";
  // Đang xử lý: luôn hiện vòng xoay (kể cả nút không có icon) và giữ nút đủ rõ thay vì mờ 50% như disabled.
  const extra = [isArrow ? "group" : "", loading ? "!opacity-90 cursor-progress" : "", className ?? ""].filter(Boolean).join(" ");
  const iconClass = [
    loading ? "animate-spin motion-reduce:animate-none" : "",
    isArrow && !loading ? "transition-transform duration-150 group-hover:translate-x-0.5 motion-reduce:transform-none" : "",
  ]
    .filter(Boolean)
    .join(" ");
  return (
    <button
      type={type}
      className={buttonClass(variant, extra)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {(icon || loading) && <Icon name={loading ? "refresh" : icon!} className={iconClass} />}
      {children}
    </button>
  );
}

export function ButtonLink({ variant, icon, className, children, ...rest }: LinkProps & { variant?: Variant; icon?: IconName }) {
  const isArrow = icon === "arrow-right";
  const extra = [isArrow ? "group" : "", className ?? ""].filter(Boolean).join(" ");
  return (
    <Link className={buttonClass(variant, extra)} {...rest}>
      {icon && (
        <Icon
          name={icon}
          className={isArrow ? "transition-transform duration-150 group-hover:translate-x-0.5 motion-reduce:transform-none" : ""}
        />
      )}
      {children}
    </Link>
  );
}

// ---------- Chip ----------
const CHIP: Record<Tone, { box: string; dot: string }> = {
  red: { box: "bg-red-soft text-red-ink", dot: "bg-red" },
  yellow: { box: "bg-yellow-soft text-yellow-ink", dot: "bg-yellow" },
  green: { box: "bg-green-soft text-green-ink", dot: "bg-green" },
  accent: { box: "bg-accent-soft text-accent-ink", dot: "bg-accent" },
  neutral: { box: "bg-surface-2 text-ink-2", dot: "bg-ink-3" },
};

export const TONE_BG: Record<Tone, string> = {
  red: "bg-red",
  yellow: "bg-yellow",
  green: "bg-green",
  accent: "bg-accent",
  neutral: "bg-ink-3",
};

export function Chip({ tone = "neutral", dot = true, children }: { tone?: Tone; dot?: boolean; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-md py-[3px] pl-2 pr-[9px] t-label whitespace-nowrap ${CHIP[tone].box}`}>
      {dot && <span className={`size-1.5 rounded-full ${CHIP[tone].dot}`} />}
      {children}
    </span>
  );
}

// ---------- Card ----------
export interface CardMenuItem {
  label: string;
  onSelect?: () => void;
  to?: string;
}

/** Thẻ chung. Header: tiêu đề + `aside` (1 nhãn/nút ngắn, tự xuống dòng khi chật) + nút ⋯ (`menu`).
 *  `meta`: dòng phụ dưới tiêu đề cho dữ liệu dài. `divider`: vạch ngăn dưới header (thẻ biểu đồ).
 *  `fill`: cao bằng ô lưới (các thẻ cùng hàng cao bằng nhau), thân thẻ giãn theo. */
export function Card({
  title,
  aside,
  meta,
  menu,
  divider = false,
  fill = false,
  hoverable = false,
  className = "",
  bodyClassName = "",
  children,
}: {
  title?: ReactNode;
  aside?: ReactNode;
  meta?: ReactNode;
  menu?: CardMenuItem[];
  divider?: boolean;
  fill?: boolean;
  hoverable?: boolean;
  className?: string;
  bodyClassName?: string;
  children: ReactNode;
}) {
  const hasHeader = Boolean(title || aside || menu?.length);
  const ref = useRef<HTMLElement>(null);
  useGlow(ref);
  return (
    <section
      ref={ref}
      className={`u228-glow glass min-w-0 rounded-2xl ${fill ? "flex h-full flex-col" : ""} ${
        hoverable ? "card-hover" : ""
      } ${className}`}
    >
      {hasHeader && (
        <header className={`relative flex items-start gap-3 px-5 pt-5 pb-3.5`}>
          <div className="flex min-w-0 flex-1 flex-wrap items-start gap-x-3 gap-y-1.5">
            <div className="min-w-0 flex-1 basis-[12rem]">
              <h2 className="t-h3 [overflow-wrap:anywhere]">{title}</h2>
              {meta && <div className="mt-0.5 truncate t-small text-ink-3">{meta}</div>}
            </div>
            {aside && <div className="flex min-w-0 max-w-full flex-wrap items-center justify-end gap-x-3 gap-y-1">{aside}</div>}
          </div>
          {menu && menu.length > 0 && <CardMenu items={menu} />}
          {divider && <span aria-hidden className="divider-glow absolute inset-x-5 bottom-0" />}
        </header>
      )}
      <div className={`min-w-0 px-5 pb-5 ${hasHeader && divider ? "pt-4" : hasHeader ? "" : "pt-[18px]"} ${fill ? "flex flex-1 flex-col" : ""} ${bodyClassName}`}>
        {children}
      </div>
    </section>
  );
}

function CardMenu({ items }: { items: CardMenuItem[] }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const id = useId();
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);
  return (
    <div ref={ref} className="relative -mr-1.5 -mt-1">
      <button
        type="button"
        aria-label="Tuỳ chọn"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen(!open)}
        className="grid size-8 place-items-center rounded-lg text-ink-2 transition hover:bg-surface-2 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
      >
        <span aria-hidden className="flex gap-[3px]">
          <span className="size-1 rounded-full bg-current" />
          <span className="size-1 rounded-full bg-current" />
          <span className="size-1 rounded-full bg-current" />
        </span>
      </button>
      {open && (
        <div
          id={id}
          role="menu"
          className="anim-pop absolute right-0 top-9 z-20 min-w-44 rounded-xl border border-line-strong bg-surface p-1 shadow-md"
        >
          {items.map((it) =>
            it.to ? (
              <Link key={it.label} role="menuitem" to={it.to} onClick={() => setOpen(false)} className="block rounded-lg px-3 py-2 t-body hover:bg-surface-2">
                {it.label}
              </Link>
            ) : (
              <button
                key={it.label}
                role="menuitem"
                type="button"
                onClick={() => {
                  setOpen(false);
                  it.onSelect?.();
                }}
                className="block w-full rounded-lg px-3 py-2 text-left t-body hover:bg-surface-2"
              >
                {it.label}
              </button>
            ),
          )}
        </div>
      )}
    </div>
  );
}

// ---------- Thanh mức 0..1 (có tùy chọn vạch ngưỡng Đỏ/Xanh cho UX-08) ----------
export function Meter({
  value,
  tone,
  redBelow,
  greenFrom,
  className = "",
}: {
  value: number;
  tone: Tone;
  redBelow?: number;
  greenFrom?: number;
  className?: string;
}) {
  const pct = Math.max(0, Math.min(100, Math.round(value * 100)));
  const hasThresholds = redBelow !== undefined && greenFrom !== undefined && greenFrom > redBelow;
  if (!hasThresholds) {
    return (
      <div className={`h-1.5 overflow-hidden rounded-[3px] bg-surface-2 ${className}`}>
        <m.div
          initial={{ scaleX: 0 }}
          animate={{ scaleX: 1 }}
          transition={{ duration: DUR.slow, ease: EASE_OUT }}
          className={`h-full origin-left rounded-[3px] transition-[width] duration-300 ${TONE_BG[tone]}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    );
  }
  const rPct = Math.max(0, Math.min(100, redBelow * 100));
  const gPct = Math.max(rPct, Math.min(100, greenFrom * 100));
  const zone = value < redBelow ? "Đỏ" : value >= greenFrom ? "Xanh" : "Vàng";
  // Ba vùng Đỏ / Vàng / Xanh theo ngưỡng Cổng C + kim chỉ vị trí điểm: nhìn là biết điểm rơi vào vùng nào.
  return (
    <div
      className={`relative h-3 ${className}`}
      role="meter"
      aria-valuemin={0}
      aria-valuemax={1}
      aria-valuenow={value}
      aria-label={`Điểm ${value.toFixed(2)} – vùng ${zone}`}
      title={`Điểm ${value.toFixed(2)} → vùng ${zone} (Đỏ < ${redBelow.toFixed(2)} · Xanh ≥ ${greenFrom.toFixed(2)})`}
    >
      <div className="absolute inset-x-0 top-1/2 h-1.5 -translate-y-1/2 overflow-hidden rounded-full">
        <m.div
          initial={{ scaleX: 0 }}
          animate={{ scaleX: 1 }}
          transition={{ duration: DUR.slow, ease: EASE_OUT }}
          className="flex h-full w-full origin-left gap-[2px]"
        >
          <span className={`h-full bg-red ${tone === "red" ? "opacity-70" : "opacity-25"}`} style={{ width: `${rPct}%` }} />
          <span className={`h-full bg-yellow ${tone === "yellow" ? "opacity-70" : "opacity-25"}`} style={{ width: `${gPct - rPct}%` }} />
          <span className={`h-full flex-1 bg-green ${tone === "green" ? "opacity-70" : "opacity-25"}`} />
        </m.div>
      </div>
      <span
        aria-hidden
        className={`absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface shadow-sm transition-[left] duration-300 ${TONE_BG[tone]}`}
        style={{ left: `${Math.min(Math.max(pct, 3), 97)}%` }}
      />
    </div>
  );
}

// ---------- Skeleton loaders ----------
export function Skeleton({ className = "h-4 w-full" }: { className?: string }) {
  return <div aria-hidden className={`skeleton rounded-md ${className}`} />;
}

export function SkeletonStatStrip({ count = 4 }: { count?: number }) {
  return (
    <div className="flex gap-4 [&>*]:glass [&>*]:rounded-2xl">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="flex flex-1 flex-col gap-2 px-5 py-4">
          <Skeleton className="h-3 w-20" />
          <Skeleton className="h-7 w-24" />
          <Skeleton className="h-3 w-16" />
        </div>
      ))}
    </div>
  );
}

export function SkeletonCard({ rows = 3 }: { rows?: number }) {
  return (
    <div className="glass rounded-2xl px-5 py-4">
      <Skeleton className="mb-4 h-4 w-40" />
      <div className="flex flex-col gap-2.5">
        {Array.from({ length: rows }).map((_, i) => (
          <Skeleton key={i} className={`h-3.5 ${i === rows - 1 ? "w-2/3" : "w-full"}`} />
        ))}
      </div>
    </div>
  );
}

export function SkeletonGrid({ count = 6 }: { count?: number }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="overflow-hidden glass rounded-2xl">
          <Skeleton className="aspect-video w-full rounded-none" />
          <div className="flex flex-col gap-2.5 p-3.5">
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="h-2 w-full" />
            <Skeleton className="h-3 w-1/2" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function SkeletonPage() {
  return (
    <div className="flex flex-1 flex-col gap-5 px-8 pb-7 pt-6">
      <div className="flex flex-col gap-2">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-4 w-96 max-w-full" />
      </div>
      <SkeletonStatStrip count={4} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <SkeletonCard rows={4} />
        <SkeletonCard rows={4} />
      </div>
    </div>
  );
}

// ---------- Ô số (StatCell) ----------
export interface StatNumeric {
  value: number | null;
  format: (n: number) => string;
  duration?: number;
}

export function StatCell({
  label,
  value,
  numeric,
  unit,
  delta,
}: {
  label: string;
  value?: ReactNode;
  numeric?: StatNumeric;
  unit?: string;
  delta?: ReactNode;
}) {
  const content = numeric ? (
    <CountUp value={numeric.value} format={numeric.format} duration={numeric.duration} />
  ) : (
    value
  );
  return (
    <div className="u228-glow glass card-hover relative flex min-w-0 flex-1 flex-col items-start gap-2 rounded-2xl px-5 py-[18px]">
      <p className="t-small text-ink-2">{label}</p>
      <p className="flex items-baseline gap-2">
        <span className="t-stat tabular-nums">{content}</span>
        {unit && <span className="t-small text-ink-3">{unit}</span>}
      </p>
      {delta}
    </div>
  );
}

export function StatStrip({ children }: { children: ReactNode }) {
  return (
    <GlowGroup className="grid grid-cols-2 gap-3 sm:flex sm:gap-4">{children}</GlowGroup>
  );
}

// ---------- Form ----------
export const inputClass =
  "w-full rounded-xl border border-line-strong bg-surface px-3.5 py-2.5 t-body text-ink outline-none placeholder:text-ink-3 transition-[border-color,box-shadow] duration-150 focus:border-accent focus:ring-2 focus:ring-accent-soft";

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="t-label text-ink">{label}</span>
      {children}
      {hint && <span className="t-small text-ink-3">{hint}</span>}
    </label>
  );
}

export function FormError({ error }: { error: Error | null }) {
  return error ? <p className="rounded-lg bg-red-soft px-3 py-2 t-label text-red-ink">{error.message}</p> : null;
}

/** Chọn 1 trong nhiều (segmented control). */
interface SegmentedProps<T extends string> {
  value: T;
  options: { value: T; label: string; icon?: IconName }[];
  onChange: (v: T) => void;
}

export function Segmented<T extends string>({ value, options, onChange }: SegmentedProps<T>) {
  const id = useId();
  const layoutId = `seg-${id}`;
  return (
    <div className="flex gap-0.5 rounded-xl border border-line bg-surface-2 p-[3px]">
      {options.map((o) => {
        const active = value === o.value;
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(o.value)}
            className={`relative flex flex-1 items-center justify-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 t-label transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-1 ${
              active ? "text-on-brand" : "text-ink-3 hover:text-ink"
            }`}
          >
            {active && (
              <m.span
                layoutId={layoutId}
                data-layout-id={layoutId}
                aria-hidden
                transition={{ duration: DUR.base, ease: EASE_OUT }}
                className="absolute inset-0 rounded-lg bg-brand shadow-accent"
              />
            )}
            <span className="relative z-10 inline-flex items-center gap-1.5">
              {o.icon && <Icon name={o.icon} size={15} />}
              {o.label}
            </span>
          </button>
        );
      })}
    </div>
  );
}
