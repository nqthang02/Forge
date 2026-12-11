// Sparkline dạng cột mảnh trong thẻ KPI (kế hoạch tổng thể B5). Cột cuối = giá trị mới nhất (đậm hơn).
export function MiniBars({ values, color = "var(--accent)", height = 30, label }: { values: (number | null)[]; color?: string; height?: number; label: string }) {
  const nums = values.map((v) => v ?? 0);
  const max = Math.max(...nums.map(Math.abs), 0);
  if (values.length === 0 || max === 0) {
    return <div aria-hidden className="border-b border-dashed border-line" style={{ height }} />;
  }
  return (
    <div className="flex items-end gap-[3px]" style={{ height }} role="img" aria-label={`${label}: ${values.map((v) => v ?? "–").join(", ")}`}>
      {values.map((v, i) => (
        <span
          key={i}
          className="chart-minibar w-[5px] min-w-[3px] flex-1 rounded-t-[2px]"
          style={{
            height: `${v == null ? 6 : Math.max(8, (Math.abs(v) / max) * 100)}%`,
            background: v == null ? "var(--border)" : color,
            opacity: i === values.length - 1 ? 1 : 0.55,
            animationDelay: `${i * 25}ms`,
            maxWidth: 10,
          }}
        />
      ))}
    </div>
  );
}
