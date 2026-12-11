// Thành phần cơ bản theo hệ "Labelpilot v3" (Figma: Button v3, Chip v3, Field, StatCell).
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link, type LinkProps } from "react-router-dom";
import type { Tone } from "../labels";
import { Icon, type IconName } from "./Icon";

// ---------- Button ----------
type Variant = "primary" | "secondary" | "ghost";

const VARIANT: Record<Variant, string> = {
  primary: "bg-accent text-on-accent shadow-[inset_0_1px_0_rgba(255,255,255,0.18),0_1px_2px_rgba(16,24,40,0.12)] hover:bg-accent-ink",
  secondary: "bg-surface text-ink border border-line shadow-card hover:border-line-strong hover:bg-sunken",
  ghost: "text-ink-2 hover:bg-surface-2",
};

export const buttonClass = (variant: Variant = "secondary", extra = "") =>
  `inline-flex items-center justify-center gap-[7px] rounded-[9px] px-3.5 py-[7px] t-body font-medium whitespace-nowrap transition-all duration-150
   active:scale-[0.99] disabled:pointer-events-none disabled:opacity-50 ${VARIANT[variant]} ${extra}`;

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  icon?: IconName;
  loading?: boolean;
}

export function Button({ variant, icon, loading, className, children, disabled, type = "button", ...rest }: ButtonProps) {
  return (
    <button type={type} className={buttonClass(variant, className)} disabled={disabled || loading} {...rest}>
      {icon && <Icon name={loading ? "refresh" : icon} className={loading ? "animate-spin" : ""} />}
      {children}
    </button>
  );
}

export function ButtonLink({ variant, icon, className, children, ...rest }: LinkProps & { variant?: Variant; icon?: IconName }) {
  return (
    <Link className={buttonClass(variant, className)} {...rest}>
      {icon && <Icon name={icon} />}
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
export function Card({
  title,
  aside,
  hoverable = false,
  className = "",
  children,
}: {
  title?: ReactNode;
  aside?: ReactNode;
  hoverable?: boolean;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section
      className={`rounded-[14px] border border-line bg-surface px-5 pb-5 pt-[18px] ${hoverable ? "card-hover" : ""} ${className}`}
    >
      {(title || aside) && (
        <header className="mb-3.5 flex items-center gap-2">
          <h2 className="flex-1 t-h3">{title}</h2>
          {aside}
        </header>
      )}
      {children}
    </section>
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
        <div className={`h-full rounded-[3px] transition-[width] duration-300 ${TONE_BG[tone]}`} style={{ width: `${pct}%` }} />
      </div>
    );
  }
  const rPct = Math.max(0, Math.min(100, redBelow * 100));
  const gPct = Math.max(rPct, Math.min(100, greenFrom * 100));
  return (
    <div
      className={`relative h-2 overflow-hidden rounded-[4px] bg-surface-2 ${className}`}
      title={`Ngưỡng Đỏ < ${redBelow.toFixed(2)} · Xanh ≥ ${greenFrom.toFixed(2)}`}
    >
      <div className="absolute inset-y-0 left-0 bg-red-soft/80" style={{ width: `${rPct}%` }} />
      <div className="absolute inset-y-0 bg-yellow-soft/80" style={{ left: `${rPct}%`, width: `${gPct - rPct}%` }} />
      <div className="absolute inset-y-0 right-0 bg-green-soft/80" style={{ left: `${gPct}%` }} />
      <div
        className={`relative h-full rounded-[3px] transition-[width] duration-300 ${TONE_BG[tone]}`}
        style={{ width: `${pct}%` }}
      />
      <span className="absolute inset-y-0 w-[2px] bg-red/80" style={{ left: `${rPct}%` }} />
      <span className="absolute inset-y-0 w-[2px] bg-green/80" style={{ left: `${gPct}%` }} />
    </div>
  );
}

// ---------- Skeleton loaders ----------
export function Skeleton({ className = "h-4 w-full" }: { className?: string }) {
  return <div aria-hidden className={`skeleton rounded-md ${className}`} />;
}

export function SkeletonStatStrip({ count = 4 }: { count?: number }) {
  return (
    <div className="flex divide-x divide-line overflow-hidden rounded-[14px] border border-line bg-surface shadow-card">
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
    <div className="rounded-[14px] border border-line bg-surface shadow-card px-5 py-4">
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
        <div key={i} className="overflow-hidden rounded-[14px] border border-line bg-surface shadow-card">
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
    <div className="anim-fade-up flex flex-1 flex-col gap-5 px-8 pb-7 pt-6">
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
export function StatCell({ label, value, unit, delta }: { label: string; value: ReactNode; unit?: string; delta?: ReactNode }) {
  return (
    <div className="relative flex min-w-0 flex-1 flex-col items-start gap-2 px-5 py-[18px]">
      <p className="t-small text-ink-2">{label}</p>
      <p className="flex items-baseline gap-2">
        <span className="t-stat tabular-nums">{value}</span>
        {unit && <span className="t-small text-ink-3">{unit}</span>}
      </p>
      {delta}
    </div>
  );
}

export function StatStrip({ children }: { children: ReactNode }) {
  return (
    <div className="grid grid-cols-2 divide-line overflow-hidden rounded-[14px] border border-line bg-surface sm:flex sm:divide-x">{children}</div>
  );
}

// ---------- Form ----------
export const inputClass =
  "w-full rounded-[10px] border border-line-strong bg-surface px-3 py-2.5 t-body text-ink outline-none placeholder:text-ink-3 focus:border-accent focus:ring-2 focus:ring-accent-soft";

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
  return (
    <div className="flex gap-0.5 rounded-[9px] bg-surface-2 p-[3px]">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          onClick={() => onChange(o.value)}
          className={`flex flex-1 items-center justify-center gap-1.5 rounded-[7px] py-1.5 t-label transition ${
            value === o.value ? "bg-surface text-ink shadow-[0_1px_3px_rgba(15,23,41,0.12)]" : "text-ink-3 hover:text-ink"
          }`}
        >
          {o.icon && <Icon name={o.icon} size={15} />}
          {o.label}
        </button>
      ))}
    </div>
  );
}
