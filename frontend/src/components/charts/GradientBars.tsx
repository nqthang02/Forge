// Cột bo tròn đầu, tô gradient dọc (kế hoạch tổng thể B3 – mIoU test vàng theo phiên bản model).
import { useId } from "react";
import { useWidth } from "./useWidth";

export interface Bar {
  key: string;
  label: string;
  value: number;
  /** Cột nổi bật (model đang dùng). */
  highlight?: boolean;
  /** Nhãn nhỏ dưới tên cột (vd. "đang dùng"). */
  note?: string;
}

export function GradientBars({
  bars,
  max = 1,
  height = 240,
  format = (v: number) => v.toFixed(2),
  refLine,
}: {
  bars: Bar[];
  max?: number;
  height?: number;
  format?: (v: number) => string;
  /** Vạch ngang nét đứt (vd. mIoU của v0, trần oracle). */
  refLine?: { value: number; label: string }[];
}) {
  const [ref, w] = useWidth<HTMLDivElement>(320);
  const uid = useId().replace(/:/g, "");
  const M = { l: 34, r: 8, t: 22, b: 40 };
  const ih = height - M.t - M.b;
  const n = Math.max(1, bars.length);
  const slot = (w - M.l - M.r) / n;
  const bw = Math.max(10, Math.min(30, slot * 0.42));
  const y = (v: number) => M.t + (1 - Math.min(v, max) / max) * ih;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * max);
  return (
    <div ref={ref} className="w-full">
      <svg width={w} height={height} role="img" aria-label={bars.map((b) => `${b.label} ${format(b.value)}`).join(", ")} className="block overflow-visible">
        <defs>
          <linearGradient id={`${uid}-on`} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" style={{ stopColor: "var(--accent)" }} />
            <stop offset="100%" style={{ stopColor: "var(--accent-ink)" }} />
          </linearGradient>
          <linearGradient id={`${uid}-off`} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" style={{ stopColor: "var(--accent)", stopOpacity: 0.45 }} />
            <stop offset="100%" style={{ stopColor: "var(--accent)", stopOpacity: 0.15 }} />
          </linearGradient>
        </defs>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={M.l} x2={w - M.r} y1={y(t)} y2={y(t)} className="stroke-line" strokeDasharray={t === 0 ? undefined : "3 4"} />
            <text x={M.l - 8} y={y(t) + 4} textAnchor="end" className="fill-ink-3 t-caption">
              {format(t)}
            </text>
          </g>
        ))}
        {refLine?.map((r) => (
          <g key={r.label}>
            <line x1={M.l} x2={w - M.r} y1={y(r.value)} y2={y(r.value)} className="stroke-ink-3" strokeDasharray="6 4" />
            {r.label && (
              <text x={M.l + 4} y={y(r.value) - 5} className="fill-ink-2 t-caption">
                {r.label}
              </text>
            )}
          </g>
        ))}
        {bars.map((b, i) => {
          const cx = M.l + slot * (i + 0.5);
          const top = y(b.value);
          const h = Math.max(2, y(0) - top);
          return (
            <g key={b.key}>
              <rect
                x={cx - bw / 2}
                y={top}
                width={bw}
                height={h}
                rx={bw / 2}
                fill={`url(#${uid}-${b.highlight ? "on" : "off"})`}
                className="chart-bar-grow"
                style={{ animationDelay: `${i * 60}ms` }}
              />
              <text x={cx} y={top - 7} textAnchor="middle" className={`t-caption ${b.highlight ? "fill-ink font-semibold" : "fill-ink-2"}`}>
                {format(b.value)}
              </text>
              <text x={cx} y={height - 20} textAnchor="middle" className={`t-caption ${b.highlight ? "fill-ink" : "fill-ink-3"}`}>
                {b.label}
              </text>
              {b.note && (
                <text x={cx} y={height - 6} textAnchor="middle" className="fill-accent-ink t-caption">
                  {b.note}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
