// Tab "Thí nghiệm gộp" của trang So sánh (kế hoạch giai đoạn cuối, mục 5.3): con số báo cáo chính, gộp 2 batch A + B.
// Khối: 1 kết luận · 2 ba chỉ số · 3 theo người · 4 phân tán theo ảnh · 5 phân bố · 6–8 vì sao · 9 nguồn số liệu.
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { ExperimentReport, ExperimentSummary, Risk, Spread, Verdict } from "../api/types";
import { RiskChip } from "../components/domain";
import { InfoTip } from "../components/InfoTip";
import { CountUp, Reveal } from "../components/motion";
import { Card, Chip } from "../components/ui";
import { RISK_LABEL } from "../labels";
import { SERVER_MATCH, serverLabel } from "../lib/cvatServer";
import { fmtNum, fmtRatio, fmtSigned } from "../lib/format";

const VERDICT: Record<Verdict, { label: string; box: string; text: string }> = {
  pass_consistent: { label: "Đạt · nhất quán", box: "border-green bg-green-soft", text: "text-green-ink" },
  pass_partial: { label: "Đạt có điều kiện", box: "border-yellow bg-yellow-soft", text: "text-yellow-ink" },
  fail_effort: { label: "Không đạt · công sức", box: "border-red bg-red-soft", text: "text-red-ink" },
  fail_quality: { label: "Không đạt · chất lượng", box: "border-red bg-red-soft", text: "text-red-ink" },
  not_ready: { label: "Chưa đủ dữ liệu để kết luận", box: "border-line-strong bg-sunken", text: "text-ink-2" },
};
const RISKS: Risk[] = ["red", "yellow", "green"];
const RISK_COLOR: Record<Risk, string> = { red: "var(--red)", yellow: "var(--yellow)", green: "var(--green)" };

export function ExperimentReportView({ rep, batchId }: { rep: ExperimentReport; batchId: number }) {
  return (
    <div className="flex flex-col gap-5">
      <VerdictBanner rep={rep} />
      <KpiCards s={rep.pooled} />
      <Reveal>
        <ByPersonCard rep={rep} />
      </Reveal>
      <Reveal className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <PairScatter rep={rep} />
        <SpreadCard rep={rep} />
      </Reveal>
      <Reveal>
        <RiskCard rep={rep} batchId={batchId} />
      </Reveal>
      <Reveal>
        <SourceCard rep={rep} />
      </Reveal>
    </div>
  );
}

// ---------- 1. Kết luận ----------
function VerdictBanner({ rep }: { rep: ExperimentReport }) {
  const v = VERDICT[rep.verdict.result];
  const p = rep.pooled;
  const summary =
    p.time_saved_pct == null
      ? "Chưa tính được time saved."
      : `Pilot nhanh hơn ${fmtNum(p.time_saved_pct, 0)}% (ảnh đã mở: ${fmtNum(p.time_saved_pct_touched, 0)}%), ` +
        `clicks/object ${fmtSigned(p.clicks_change_pct)}, mIoU ${p.miou_delta == null ? "–" : (p.miou_delta >= 0 ? "+" : "") + fmtNum(p.miou_delta, 3)}.`;
  return (
    <section className={`rounded-xl border px-5 py-4 ${v.box}`}>
      <p className={`t-h3 ${v.text}`}>{v.label}</p>
      <p className="mt-1 t-body text-ink">{summary}</p>
      {rep.verdict.reasons.length > 0 && (
        <ul className="mt-2 list-disc pl-5 t-small text-ink-2">
          {rep.verdict.reasons.slice(0, 6).map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
      <p className="mt-2 t-small text-ink-3">
        {rep.annotators.length} người · {rep.images} ảnh · batch {rep.batches.map((b) => `#${b}`).join(" + ")} · model {rep.model_version} ·{" "}
        tạo {rep.created_at.replace("T", " ").replace("Z", " UTC")}
      </p>
    </section>
  );
}

// ---------- 2. Ba chỉ số ----------
function KpiCards({ s }: { s: ExperimentSummary }) {
  const b = s.baseline;
  const p = s.pilot;
  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
      <Kpi
        title="Giây / object"
        term="time_saved"
        from={b.seconds_per_object}
        to={p.seconds_per_object}
        unit="s"
        change={s.time_saved_pct == null ? null : -s.time_saved_pct}
        better="lower"
        extra={
          <>
            Chỉ ảnh đã mở: {fmtNum(p.seconds_per_object_touched, 1)}s ({fmtSigned(s.time_saved_pct_touched == null ? null : -s.time_saved_pct_touched)})
          </>
        }
        n={`${b.objects} → ${p.objects} object · Pilot mở ${p.images_touched}/${p.images} ảnh`}
      />
      <Kpi
        title="Clicks / object"
        term="clicks_per_object"
        from={b.clicks_per_object}
        to={p.clicks_per_object}
        unit=""
        change={s.clicks_change_pct}
        better="lower"
        extra={<>Chỉ ảnh đã mở: {fmtNum(p.clicks_per_object_touched, 1)}</>}
        n={`${b.clicks} → ${p.clicks} thao tác sửa`}
      />
      <Kpi
        title="mIoU so GT"
        term="miou"
        from={b.miou}
        to={p.miou}
        unit=""
        digits={3}
        change={s.miou_delta == null ? null : s.miou_delta * 100}
        changeLabel={s.miou_delta == null ? "–" : `${s.miou_delta >= 0 ? "+" : ""}${fmtNum(s.miou_delta, 3)}`}
        better="higher"
        extra={<>Ngưỡng chấp nhận: không thấp hơn Baseline quá 0,02</>}
        n={`trung bình ${b.images} + ${p.images} ảnh`}
      />
    </div>
  );
}

function Kpi(props: {
  title: string;
  term: Parameters<typeof InfoTip>[0]["term"];
  from: number | null;
  to: number | null;
  unit: string;
  digits?: number;
  change: number | null;
  changeLabel?: string;
  better: "lower" | "higher";
  extra: ReactNode;
  n: string;
}) {
  const d = props.digits ?? 1;
  const good = props.change != null && (props.better === "lower" ? props.change <= 0 : props.change >= 0);
  return (
    <section className="rounded-xl border border-line bg-surface px-5 py-4">
      <p className="flex items-center gap-1.5 t-label text-ink-2">
        {props.title} <InfoTip term={props.term} />
      </p>
      <p className="mt-1.5 flex items-baseline gap-2">
        <span className="t-code text-ink-3">{fmtNum(props.from, d)}{props.unit}</span>
        <span className="text-ink-3">→</span>
        <span className="t-stat text-ink">
          <CountUp value={props.to} format={(n) => `${fmtNum(n, d)}${props.unit}`} />
        </span>
        <span className={`ml-auto t-label ${props.change == null ? "text-ink-3" : good ? "text-green-ink" : "text-red-ink"}`}>
          {props.changeLabel ?? fmtSigned(props.change)}
        </span>
      </p>
      <p className="mt-1 t-small text-ink-2">{props.extra}</p>
      <p className="mt-1 t-caption text-ink-3">{props.n}</p>
    </section>
  );
}

// ---------- 3. Theo người (dumbbell) ----------
function ByPersonCard({ rep }: { rep: ExperimentReport }) {
  const rows: { who: string; s: ExperimentSummary; half?: string }[] = [
    ...Object.entries(rep.by_annotator).map(([who, s]) => ({ who, s, half: s.baseline_half })),
    { who: "Gộp", s: rep.pooled },
  ];
  const max = Math.max(...rows.flatMap((r) => [r.s.baseline.seconds_per_object ?? 0, r.s.pilot.seconds_per_object ?? 0]), 1) * 1.1;
  const consistent = Object.values(rep.by_annotator).every((s) => (s.time_saved_pct ?? 0) > 0);
  return (
    <Card
      title="Theo người · giây / object"
      aside={
        <span className="flex items-center gap-3 t-small text-ink-2">
          <Legend kind="baseline" /> <Legend kind="pilot" />
          <Chip tone={consistent ? "green" : "yellow"}>{consistent ? "Cả hai người cùng chiều" : "Không cùng chiều"}</Chip>
        </span>
      }
    >
      <ul className="flex flex-col">
        {rows.map(({ who, s, half }) => {
          const b = s.baseline.seconds_per_object;
          const p = s.pilot.seconds_per_object;
          const pos = (v: number) => `${(v / max) * 100}%`;
          return (
            <li key={who} className={`grid grid-cols-[150px_1fr_90px] items-center gap-4 py-3 ${who === "Gộp" ? "border-t border-line" : ""}`}>
              <div>
                <p className={`t-body ${who === "Gộp" ? "font-semibold" : "font-medium"}`}>{who}</p>
                {half && <p className="t-caption text-ink-3">Baseline nửa {half}</p>}
              </div>
              <div className="relative h-8">
                <span className="absolute inset-x-0 top-4 h-px bg-line" />
                {b != null && p != null && (
                  <span className="absolute top-[15px] h-[3px] rounded bg-green/60" style={{ left: pos(Math.min(b, p)), width: `${(Math.abs(b - p) / max) * 100}%` }} />
                )}
                {b != null && <Dot at={pos(b)} kind="baseline" label={`${fmtNum(b, 1)}s`} />}
                {p != null && <Dot at={pos(p)} kind="pilot" label={`${fmtNum(p, 1)}s`} />}
              </div>
              <p className={`text-right t-label ${(s.time_saved_pct ?? 0) > 0 ? "text-green-ink" : "text-red-ink"}`}>
                {s.time_saved_pct == null ? "–" : `−${fmtNum(s.time_saved_pct, 0)}%`}
              </p>
            </li>
          );
        })}
      </ul>
      <p className="mt-2 t-small text-ink-3">
        Mỗi người làm cả hai cách trên hai nửa ảnh khác nhau, thứ tự đảo nhau. Hai hàng cùng chiều thì kết quả không phụ thuộc một người.
      </p>
    </Card>
  );
}

function Legend({ kind }: { kind: "baseline" | "pilot" }) {
  return (
    <span className="flex items-center gap-1.5">
      <span className={`size-2.5 rounded-full ${kind === "pilot" ? "bg-accent" : "border-2 border-ink-3"}`} />
      {kind === "pilot" ? "Pilot · AI gợi ý" : "Baseline · vẽ tay"}
    </span>
  );
}

function Dot({ at, kind, label }: { at: string; kind: "baseline" | "pilot"; label: string }) {
  const pilot = kind === "pilot";
  return (
    <span className={`absolute flex -translate-x-1/2 items-center gap-1 ${pilot ? "-top-1 flex-col" : "top-2.5 flex-col-reverse"}`} style={{ left: at }}>
      <span className={`t-caption ${pilot ? "text-accent-ink" : "text-ink-3"}`}>{label}</span>
      <span className={`size-3 rounded-full ${pilot ? "bg-accent" : "border-2 border-ink-3 bg-surface"}`} />
    </span>
  );
}

// ---------- 4. Phân tán theo ảnh ----------
function PairScatter({ rep }: { rep: ExperimentReport }) {
  const pts = rep.paired_images.filter((p) => p.baseline.seconds_per_object != null && p.pilot.seconds_per_object != null);
  const W = 520;
  const H = 320;
  const M = { l: 48, r: 16, t: 16, b: 40 };
  const max = Math.max(...pts.flatMap((p) => [p.baseline.seconds_per_object!, p.pilot.seconds_per_object!]), 10) * 1.08;
  const x = (v: number) => M.l + (v / max) * (W - M.l - M.r);
  const y = (v: number) => H - M.b - (v / max) * (H - M.t - M.b);
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(f * max));
  const below = pts.filter((p) => p.pilot.seconds_per_object! < p.baseline.seconds_per_object!).length;
  return (
    <Card title="Theo từng ảnh · giây / object" aside={<span className="t-small text-ink-3">{pts.length} ảnh có đủ 2 nhánh</span>}>
      {pts.length === 0 ? (
        <p className="t-small text-ink-3">Chưa có ảnh nào đủ số liệu ở cả hai nhánh.</p>
      ) : (
        <>
          <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`${below} trên ${pts.length} ảnh Pilot nhanh hơn Baseline`}>
            {ticks.map((t) => (
              <g key={t}>
                <line x1={x(0)} x2={x(max)} y1={y(t)} y2={y(t)} stroke="var(--line)" />
                <text x={M.l - 6} y={y(t) + 4} textAnchor="end" fontSize="11" fill="var(--ink-3)">{t}</text>
                <text x={x(t)} y={H - M.b + 16} textAnchor="middle" fontSize="11" fill="var(--ink-3)">{t}</text>
              </g>
            ))}
            <line x1={x(0)} y1={y(0)} x2={x(max)} y2={y(max)} stroke="var(--ink-3)" strokeDasharray="4 4" />
            <text x={x(max) - 4} y={y(max) + 14} textAnchor="end" fontSize="11" fill="var(--ink-3)">bằng nhau</text>
            {pts.map((p) => {
              const c = p.risk ? RISK_COLOR[p.risk] : "var(--accent)";
              return (
                <circle
                  key={p.file_name}
                  cx={x(p.baseline.seconds_per_object!)}
                  cy={y(p.pilot.seconds_per_object!)}
                  r={5}
                  fill={p.pilot.touched ? c : "transparent"}
                  stroke={c}
                  strokeWidth={1.5}
                  opacity={0.85}
                >
                  <title>
                    {`${p.file_name} · ${p.risk ? RISK_LABEL[p.risk] : ""}\nBaseline (${p.baseline.annotator}): ${p.baseline.seconds_per_object}s/object\nPilot (${p.pilot.annotator}): ${p.pilot.seconds_per_object}s/object`}
                  </title>
                </circle>
              );
            })}
            <text x={(W + M.l) / 2} y={H - 6} textAnchor="middle" fontSize="11" fill="var(--ink-2)">Baseline (vẽ tay) · giây / object</text>
            <text x={12} y={(H - M.b) / 2} textAnchor="middle" fontSize="11" fill="var(--ink-2)" transform={`rotate(-90 12 ${(H - M.b) / 2})`}>
              Pilot · giây / object
            </text>
          </svg>
          <p className="mt-2 t-body text-ink">
            <b>{below}/{pts.length}</b> ảnh ({fmtRatio(pts.length ? below / pts.length : null, 0)}) nằm dưới đường chéo: Pilot nhanh hơn Baseline trên chính ảnh đó.
          </p>
          <p className="t-small text-ink-3">Màu = luồng Cổng C của ảnh. Chấm rỗng = ảnh người làm Pilot không mở (tự nhận).</p>
        </>
      )}
    </Card>
  );
}

// ---------- 5. Phân bố ----------
function SpreadCard({ rep }: { rep: ExperimentReport }) {
  const rows: [string, Spread | null, string][] = [
    ["Baseline", rep.spread.baseline_spo, "var(--ink-3)"],
    ["Pilot", rep.spread.pilot_spo, "var(--accent)"],
  ];
  const max = Math.max(...rows.map(([, s]) => s?.max ?? 0), 1) * 1.05;
  const pct = (v: number) => `${(v / max) * 100}%`;
  return (
    <Card title="Phân bố giây / object" aside={<span className="t-small text-ink-3">min · 25% · trung vị · 75% · max</span>}>
      <ul className="flex flex-col gap-6 pt-2">
        {rows.map(([name, s, color]) => (
          <li key={name} className="grid grid-cols-[70px_1fr] items-center gap-3">
            <span className="t-label">{name}</span>
            {s ? (
              <div className="relative h-8">
                <span className="absolute top-4 h-px" style={{ left: pct(s.min), width: `calc(${pct(s.max)} - ${pct(s.min)})`, background: color }} />
                <span
                  className="absolute top-1.5 h-5 rounded-sm border"
                  style={{ left: pct(s.p25), width: `calc(${pct(s.p75)} - ${pct(s.p25)})`, borderColor: color, background: "var(--surface-2)" }}
                />
                <span className="absolute top-1 h-6 w-[2px]" style={{ left: pct(s.median), background: color }} />
                <span className="absolute -top-3 -translate-x-1/2 t-caption" style={{ left: pct(s.median), color }}>
                  {fmtNum(s.median, 1)}s
                </span>
              </div>
            ) : (
              <span className="t-small text-ink-3">–</span>
            )}
          </li>
        ))}
      </ul>
      <p className="mt-3 t-small text-ink-3">Hộp hẹp và lệch trái = Pilot vừa nhanh vừa ổn định giữa các ảnh.</p>
    </Card>
  );
}

// ---------- 6–8. Vì sao ----------
function RiskCard({ rep, batchId }: { rep: ExperimentReport; batchId: number }) {
  const maxS = Math.max(...RISKS.map((r) => rep.pilot_by_risk[r]?.seconds_per_object ?? 0), 1);
  const mious = RISKS.map((r) => rep.pilot_by_risk[r]?.miou ?? null);
  return (
    <Card title="Vì sao nhanh hơn · Pilot theo luồng Cổng C" aside={<Link to={`/review?batch=${batchId}`} className="t-label text-accent-ink hover:underline">Mở Phân loại →</Link>}>
      <table className="w-full">
        <thead className="text-left t-caption text-ink-3">
          <tr className="border-b border-line">
            <th className="py-2 font-medium">Luồng</th>
            <th className="py-2 font-medium">Ảnh · object</th>
            <th className="w-[38%] py-2 font-medium">Giây / object</th>
            <th className="py-2 font-medium">mIoU nhãn cuối</th>
            <th className="py-2 font-medium">AI phải sửa / xoá</th>
          </tr>
        </thead>
        <tbody>
          {RISKS.map((r) => {
            const d = rep.pilot_by_risk[r];
            return (
              <tr key={r} className="border-b border-line last:border-0">
                <td className="py-2.5"><RiskChip risk={r} /></td>
                <td className="t-code">{d?.images ?? 0} · {d?.objects ?? 0}</td>
                <td>
                  <span className="flex items-center gap-2">
                    <span className="h-2 flex-1 rounded bg-surface-2">
                      <span className="block h-full rounded" style={{ width: `${((d?.seconds_per_object ?? 0) / maxS) * 100}%`, background: RISK_COLOR[r] }} />
                    </span>
                    <span className="w-12 text-right t-code">{d?.seconds_per_object == null ? "–" : `${fmtNum(d.seconds_per_object, 1)}s`}</span>
                  </span>
                </td>
                <td className="t-code">{fmtNum(d?.miou, 3)}</td>
                <td className="t-code">{fmtRatio(d?.ai_vs_final.edit_rate, 0)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="mt-3 t-small text-ink-3">
        Kỳ vọng: Đỏ tốn công nhất và AI phải sửa nhiều nhất, Xanh gần như giữ nguyên
        {mious.every((m) => m != null) ? "" : ""}. Nếu Xanh bị sửa nhiều, Cổng C đang xếp sai.
      </p>
    </Card>
  );
}

// ---------- 9. Nguồn số liệu ----------
function SourceCard({ rep }: { rep: ExperimentReport }) {
  const dq = rep.data_quality;
  const download = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(rep, null, 2)], { type: "application/json" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `experiment_${rep.name}.json` });
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <Card
      title="Nguồn số liệu"
      aside={
        <button type="button" className="t-label text-accent-ink hover:underline" onClick={download}>
          Tải báo cáo (.json)
        </button>
      }
    >
      {rep.cvat_servers && (
        <div className="mb-3 flex flex-col gap-1.5 rounded-lg bg-sunken px-4 py-3">
          <p className="flex items-center gap-2 t-label">
            Server CVAT <Chip tone={SERVER_MATCH[rep.cvat_servers.level].tone}>{SERVER_MATCH[rep.cvat_servers.level].text}</Chip>
          </p>
          {Object.entries(rep.cvat_servers.batches).map(([id, s]) => (
            <p key={id} className="t-small text-ink-2">
              Batch #{id}: <span className="t-code">{serverLabel(s)}</span>
            </p>
          ))}
        </div>
      )}
      <ul className="flex flex-col gap-1.5 t-small text-ink-2">
        <li>Báo cáo <code>{rep.name}</code> gộp batch {rep.batches.map((b) => `#${b}`).join(" + ")} · {dq.pairs} cặp ảnh · {dq.comparable_pairs} cặp so được thời gian.</li>
        <li>Giây/object gộp = tổng giây ÷ tổng object của hai người (không lấy trung bình các tỉ lệ). Bỏ khoảng nghỉ &gt; 60 giây.</li>
        <li>Click = thao tác sửa nhãn phía client (tạo/sửa/xoá/vẽ); không tính chuyển ảnh, zoom, lưu.</li>
        {rep.caveats.map((c) => (
          <li key={c}>{c}</li>
        ))}
      </ul>
      {dq.issues.length > 0 && (
        <div className="mt-3 rounded-lg bg-yellow-soft px-4 py-3">
          <p className="t-label text-yellow-ink">Cảnh báo dữ liệu ({dq.issues.length})</p>
          <ul className="mt-1 list-disc pl-5 t-small text-yellow-ink">
            {dq.issues.slice(0, 8).map((i) => (
              <li key={i}>{i}</li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}
