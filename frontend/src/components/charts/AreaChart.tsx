// Biểu đồ vùng 2 chuỗi (kế hoạch tổng thể B2): đường cong mượt, vùng tô gradient mờ dần, rê để xem số từng ngày.
import { useId, useState } from "react";
import { fmtInt } from "../../lib/format";
import { monotonePath, niceMax, useWidth } from "./useWidth";

export interface AreaSeries {
  key: string;
  label: string;
  /** Màu CSS (biến token), vd. "var(--accent)". */
  color: string;
  values: number[];
}

export function AreaChart({
  labels,
  series,
  height = 260,
  unit = "",
  extra,
}: {
  labels: string[];
  series: AreaSeries[];
  height?: number;
  unit?: string;
  /** Dòng thêm trong tooltip theo chỉ số điểm. */
  extra?: (i: number) => string | null;
}) {
  const [ref, w] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const uid = useId().replace(/:/g, "");
  const M = { l: 36, r: 12, t: 12, b: 28 };
  const n = labels.length;
  const top = Math.max(1, ...series.flatMap((s) => s.values));
  const { max, step } = niceMax(top);
  const x = (i: number) => M.l + (n <= 1 ? 0 : (i * (w - M.l - M.r)) / (n - 1));
  const y = (v: number) => M.t + (1 - v / max) * (height - M.t - M.b);
  const ticks = Array.from({ length: Math.round(max / step) + 1 }, (_, k) => k * step);
  const labelEvery = Math.max(1, Math.ceil(n / Math.max(2, Math.floor((w - M.l) / 56))));

  const onMove = (e: React.PointerEvent<SVGRectElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - box.left;
    const i = Math.round(((px - 0) / box.width) * (n - 1));
    setHover(Math.max(0, Math.min(n - 1, i)));
  };

  return (
    <div ref={ref} className="relative w-full">
      <svg width={w} height={height} role="img" aria-label={`Biểu đồ ${series.map((s) => s.label).join(" và ")} theo ngày`} className="block overflow-visible">
        <defs>
          {series.map((s) => (
            <linearGradient key={s.key} id={`${uid}-${s.key}`} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" style={{ stopColor: s.color, stopOpacity: 0.32 }} />
              <stop offset="100%" style={{ stopColor: s.color, stopOpacity: 0 }} />
            </linearGradient>
          ))}
        </defs>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={M.l} x2={w - M.r} y1={y(t)} y2={y(t)} className="stroke-line" strokeDasharray={t === 0 ? undefined : "3 4"} />
            <text x={M.l - 8} y={y(t) + 4} textAnchor="end" className="fill-ink-3 t-caption">
              {fmtInt(t)}
            </text>
          </g>
        ))}
        {labels.map((l, i) =>
          (i % labelEvery === 0 && n - 1 - i >= labelEvery) || i === n - 1 ? (
            <text key={l + i} x={x(i)} y={height - 8} textAnchor="middle" className="fill-ink-3 t-caption">
              {l}
            </text>
          ) : null,
        )}
        {series.map((s, k) => {
          const pts = s.values.map((v, i) => [x(i), y(v)] as [number, number]);
          const line = monotonePath(pts);
          const area = `${line} L${x(n - 1)},${y(0)} L${x(0)},${y(0)} Z`;
          return (
            <g key={s.key}>
              <path d={area} fill={`url(#${uid}-${s.key})`} className="chart-area-in" style={{ animationDelay: `${120 + k * 80}ms` }} />
              <path d={line} fill="none" stroke={s.color} strokeWidth={2.5} strokeLinecap="round" pathLength={1} className="chart-line-draw" style={{ animationDelay: `${k * 80}ms` }} />
            </g>
          );
        })}
        {hover != null && (
          <g pointerEvents="none">
            <line x1={x(hover)} x2={x(hover)} y1={M.t} y2={y(0)} className="stroke-line-strong" />
            {series.map((s) => (
              <circle key={s.key} cx={x(hover)} cy={y(s.values[hover])} r={4.5} fill="var(--surface)" stroke={s.color} strokeWidth={2.5} />
            ))}
          </g>
        )}
        <rect
          x={M.l}
          y={M.t}
          width={Math.max(0, w - M.l - M.r)}
          height={height - M.t - M.b}
          fill="transparent"
          onPointerMove={onMove}
          onPointerLeave={() => setHover(null)}
        />
      </svg>
      {hover != null && (
        <div
          className="pointer-events-none absolute top-2 z-10 min-w-40 rounded-xl border border-line bg-surface px-3 py-2 shadow-md"
          style={{ left: Math.min(Math.max(x(hover) - 80, 0), Math.max(0, w - 180)) }}
        >
          <p className="t-label">{labels[hover]}</p>
          {series.map((s) => (
            <p key={s.key} className="flex items-center gap-2 t-small text-ink-2">
              <span className="size-2 rounded-full" style={{ background: s.color }} />
              <span className="flex-1">{s.label}</span>
              <span className="t-code text-ink">
                {fmtInt(s.values[hover])}
                {unit}
              </span>
            </p>
          ))}
          {extra?.(hover) && <p className="mt-0.5 t-caption text-ink-3">{extra(hover)}</p>}
        </div>
      )}
      <table className="sr-only">
        <thead>
          <tr>
            <th>Ngày</th>
            {series.map((s) => (
              <th key={s.key}>{s.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {labels.map((l, i) => (
            <tr key={l + i}>
              <td>{l}</td>
              {series.map((s) => (
                <td key={s.key}>{s.values[i]}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ChartLegend({ items }: { items: { label: string; color: string }[] }) {
  return (
    <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 t-small text-ink-2">
      {items.map((it) => (
        <li key={it.label} className="flex items-center gap-1.5">
          <span className="h-2.5 w-5 rounded-[3px] border-2" style={{ borderColor: it.color }} />
          {it.label}
        </li>
      ))}
    </ul>
  );
}
