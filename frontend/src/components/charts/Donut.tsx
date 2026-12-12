// Vòng phân bổ (kế hoạch tổng thể B4): các phần có khe hở, giữa vòng là tổng; rê một phần để xem số của nó.
import { useState, type ReactNode } from "react";

export interface Slice {
  key: string;
  label: string;
  value: number;
  color: string;
}

export function Donut({
  slices,
  size = 200,
  thickness = 22,
  center,
}: {
  slices: Slice[];
  size?: number;
  thickness?: number;
  center: (active: Slice | null, total: number) => ReactNode;
}) {
  const [active, setActive] = useState<string | null>(null);
  const total = slices.reduce((s, x) => s + x.value, 0);
  const r = (size - thickness - 8) / 2;
  const c = 2 * Math.PI * r;
  const visible = slices.filter((s) => s.value > 0);
  const gap = visible.length > 1 ? Math.min(6, c * 0.012) : 0;
  let offset = 0;
  const cur = slices.find((s) => s.key === active) ?? null;
  return (
    <div className="relative mx-auto" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={slices.map((s) => `${s.label} ${s.value}`).join(", ")}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" className="stroke-surface-2" strokeWidth={thickness} />
        <g transform={`rotate(-90 ${size / 2} ${size / 2})`}>
          {total > 0 &&
            visible.map((s, i) => {
              const len = (s.value / total) * c;
              const dash = Math.max(0.001, len - gap);
              const el = (
                <circle
                  key={s.key}
                  cx={size / 2}
                  cy={size / 2}
                  r={r}
                  fill="none"
                  stroke={s.color}
                  strokeWidth={active === s.key ? thickness + 6 : thickness}
                  strokeDasharray={`${dash} ${c - dash}`}
                  strokeDashoffset={-offset}
                  strokeLinecap="butt"
                  className="chart-donut-in cursor-pointer transition-[stroke-width] duration-200"
                  style={{ animationDelay: `${i * 90}ms`, opacity: active && active !== s.key ? 0.45 : 1 }}
                  onPointerEnter={() => setActive(s.key)}
                  onPointerLeave={() => setActive(null)}
                />
              );
              offset += len;
              return el;
            })}
        </g>
      </svg>
      <div className="pointer-events-none absolute inset-0 grid place-items-center text-center">{center(cur, total)}</div>
    </div>
  );
}
