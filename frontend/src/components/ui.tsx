// Thành phần cơ bản theo hệ "Labelpilot v3" (Figma: Button v3, Chip v3, Field, StatCell).
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link, type LinkProps } from "react-router-dom";
import type { Tone } from "../labels";
import { Icon, type IconName } from "./Icon";

// ---------- Button ----------
type Variant = "primary" | "secondary" | "ghost";

const VARIANT: Record<Variant, string> = {
  primary: "bg-accent text-on-accent shadow-[0_2px_3px_rgba(51,84,255,0.25)] hover:brightness-110",
  secondary: "bg-surface text-ink border border-line-strong hover:bg-sunken",
  ghost: "text-ink-2 hover:bg-surface-2",
};

export const buttonClass = (variant: Variant = "secondary", extra = "") =>
  `inline-flex items-center justify-center gap-[7px] rounded-lg px-3.5 py-2 t-body font-medium whitespace-nowrap transition
   disabled:pointer-events-none disabled:opacity-50 ${VARIANT[variant]} ${extra}`;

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
export function Card({ title, aside, className = "", children }: { title?: ReactNode; aside?: ReactNode; className?: string; children: ReactNode }) {
  return (
    <section className={`rounded-xl border border-line bg-surface px-5 pb-5 pt-[18px] ${className}`}>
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

// ---------- Thanh mức 0..1 ----------
export function Meter({ value, tone, className = "" }: { value: number; tone: Tone; className?: string }) {
  return (
    <div className={`h-1.5 overflow-hidden rounded-[3px] bg-surface-2 ${className}`}>
      <div className={`h-full rounded-[3px] ${TONE_BG[tone]}`} style={{ width: `${Math.round(value * 100)}%` }} />
    </div>
  );
}

// ---------- Ô số (StatCell) ----------
export function StatCell({ label, value, unit, delta }: { label: string; value: ReactNode; unit?: string; delta?: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-1 flex-col items-start gap-1.5 px-5 py-4">
      <p className="t-small text-ink-2">{label}</p>
      <p className="flex items-baseline gap-2">
        <span className="t-stat">{value}</span>
        {unit && <span className="t-small text-ink-3">{unit}</span>}
      </p>
      {delta}
    </div>
  );
}

export function StatStrip({ children }: { children: ReactNode }) {
  return (
    <div className="flex divide-x divide-line overflow-hidden rounded-xl border border-line bg-surface">{children}</div>
  );
}

// ---------- Form ----------
export const inputClass =
  "w-full rounded-lg border border-line-strong bg-surface px-3 py-2.5 t-body text-ink outline-none placeholder:text-ink-3 focus:border-accent focus:ring-2 focus:ring-accent-soft";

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
