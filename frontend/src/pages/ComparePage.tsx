// So sánh Baseline vs Pilot ★ (FR-F08–F10): 3 chỉ số của đề + time saved, theo lớp, theo màu,
// AI so với nhãn cuối, và file kết quả Pipeline (qc_by_risk, effort_curve, oracle_box).
import { useState } from "react";
import { Link } from "react-router-dom";
import { perImageCsvUrl, useCompare, useExperimentReport } from "../api/hooks";
import { RISKS, type Branch, type Compare, type DataQuality } from "../api/types";
import { BatchPicker, RiskChip } from "../components/domain";
import { Page } from "../components/Layout";
import { Reveal } from "../components/motion";
import { EmptyPanel, QueryState } from "../components/StatePanel";
import { Button, ButtonLink, Card, Chip, SkeletonChart, SkeletonPage, SkeletonStatStrip, StatCell, StatStrip, TONE_BG } from "../components/ui";
import { GREEN_SAMPLE_MIN, greenAlertReliable, RISK_LABEL } from "../labels";
import { serverLabel } from "../lib/cvatServer";
import { fmtNum, fmtRatio, fmtSigned, pctChange } from "../lib/format";
import { useSelectedBatch } from "../lib/useSelectedBatch";
import { ExperimentReportView } from "./ExperimentReportView";
import { ExperimentsSection } from "./ExperimentsSection";

export function ComparePage() {
  const { query, eligible, selected, select } = useSelectedBatch("measured");
  const compare = useCompare(selected?.id);
  return (
    <QueryState query={query} skeleton={<SkeletonPage />} errorCrumbs={[{ label: "So sánh" }]}>
      {() =>
        !selected ? (
          <Page crumbs={[{ label: "So sánh" }]} title="Baseline vs Pilot">
            <EmptyPanel
              title="Chưa có batch nào đã đo"
              text="Làm xong một batch tới bước Đo chỉ số (nên là batch thí nghiệm có Baseline) để xem so sánh."
              action={<ButtonLink variant="primary" icon="arrow-right" to="/batches">Tới trang Batch</ButtonLink>}
            />
            <ExperimentsSection />
          </Page>
        ) : (
          <Page
            crumbs={[{ label: "So sánh" }]}
            title="Baseline vs Pilot"
            subtitle={`Ba chỉ số của đề trên ${selected.name} · ${selected.image_count} ảnh`}
            actions={
              <>
                <BatchPicker batches={eligible} value={selected.id} onChange={select} />
                <Button variant="primary" icon="download" disabled={!compare.data} onClick={() => compare.data && downloadCsv(compare.data, selected.name)}>
                  Xuất CSV
                </Button>
              </>
            }
          >
            <QueryState
              query={compare}
              skeleton={
                <div className="flex flex-col gap-6">
                  <SkeletonStatStrip count={3} />
                  <SkeletonChart height={240} bars={8} />
                </div>
              }
            >
              {(data) => <CompareTabs data={data} batchId={selected.id} />}
            </QueryState>
            <ExperimentsSection />
          </Page>
        )
      }
    </QueryState>
  );
}

// ---------- Hai tab: Thí nghiệm gộp (con số báo cáo) · Batch này ----------
type Tab = "experiment" | "batch";

function CompareTabs({ data, batchId }: { data: Compare; batchId: number }) {
  const report = useExperimentReport(data.experiment_report);
  const hasReport = !!report.data;
  const [tab, setTab] = useState<Tab | null>(null);
  const active: Tab = tab ?? (hasReport ? "experiment" : "batch");
  const isExperiment = data.scope === "experiment_single" || !!data.experiment_report;
  return (
    <>
      {isExperiment && (
        <div role="tablist" className="flex gap-1 border-b border-line">
          {(
            [
              ["experiment", "Thí nghiệm gộp (A + B)"],
              ["batch", "Batch này"],
            ] as [Tab, string][]
          ).map(([k, label]) => (
            <button
              key={k}
              role="tab"
              type="button"
              aria-selected={active === k}
              onClick={() => setTab(k)}
              className={`-mb-px border-b-2 px-4 py-2 t-label ${active === k ? "border-accent text-accent-ink" : "border-transparent text-ink-2 hover:text-ink"}`}
            >
              {label}
            </button>
          ))}
        </div>
      )}
      {active === "experiment" && isExperiment ? (
        report.isPending && data.experiment_report ? (
          <p className="t-small text-ink-3">Đang tải báo cáo gộp…</p>
        ) : report.data ? (
          <ExperimentReportView rep={report.data} batchId={batchId} />
        ) : (
          <NoReportPanel batchId={batchId} />
        )
      ) : (
        <CompareView data={data} batchId={batchId} />
      )}
    </>
  );
}

function NoReportPanel({ batchId }: { batchId: number }) {
  return (
    <section className="glass rounded-2xl px-5 py-4">
      <p className="t-h3">Chưa có báo cáo gộp</p>
      <p className="mt-1 t-body text-ink-2">
        Một batch thí nghiệm chỉ có một người làm Baseline trên một nửa ảnh và Pilot trên nửa còn lại, nên chưa tách được
        hiệu ứng của AI khỏi tay nghề người và độ khó ảnh. Khi cả hai người (A làm Baseline nửa 1, B làm Baseline nửa 2) đã đo
        xong, nhóm kỹ thuật sẽ gộp hai batch thành một báo cáo và báo cáo sẽ hiện ở đây.
      </p>
      <details className="mt-3 t-small text-ink-3">
        <summary className="cursor-pointer select-none">Dành cho nhóm kỹ thuật: lệnh tạo báo cáo gộp</summary>
        <pre className="mt-2 overflow-x-auto rounded-lg bg-sunken px-4 py-3 t-code">
          cd backend && python -m scripts.report_experiment --batches {batchId} &lt;id batch còn lại&gt; --name exp1
        </pre>
      </details>
      <p className="mt-2 t-small text-ink-3">Số trong tab “Batch này” chỉ để theo dõi tiến độ, không dùng làm kết luận.</p>
    </section>
  );
}

// ---------- Số chính ----------
interface MetricRow {
  label: string;
  unit: string;
  better: "higher" | "lower";
  baseline: number | null;
  pilot: number | null;
  missing: string;
  digits: number;
  /** Cách đọc khi Pilot giảm được (vd. "nhanh hơn 2,8×"). */
  gain?: string;
}

function metricRows(d: Compare): MetricRow[] {
  const b = d.branches.baseline;
  const p = d.branches.pilot;
  return [
    { label: "mIoU", unit: "", better: "higher", baseline: b?.miou ?? null, pilot: p?.miou ?? null, missing: "Chưa có GT", digits: 2 },
    { label: "Clicks / object", unit: "", better: "lower", baseline: b?.clicks_per_object ?? null, pilot: p?.clicks_per_object ?? null, missing: "Chưa có log", digits: 1, gain: "ít thao tác hơn" },
    { label: "Giây / object", unit: "s", better: "lower", baseline: b?.seconds_per_object ?? null, pilot: p?.seconds_per_object ?? null, missing: "Chưa có log", digits: 1, gain: "nhanh hơn" },
  ];
}

function CompareView({ data, batchId }: { data: Compare; batchId: number }) {
  const rows = metricRows(data);
  const source = data.baseline_source;
  return (
    <>
      {data.scope === "experiment_single" && (
        <p className="rounded-xl border border-yellow bg-yellow-soft px-5 py-3 t-label text-yellow-ink">
          Batch thí nghiệm của một người: Baseline và Pilot là hai nửa ảnh khác nhau, số dưới đây chỉ để theo dõi. Con số báo
          cáo nằm ở tab “Thí nghiệm gộp”.
        </p>
      )}
      {data.scope === "normal_with_reference" && (
        <p className="rounded-xl border border-line bg-sunken px-5 py-3 t-label text-ink-2">
          Baseline mượn từ batch thí nghiệm khác (ảnh khác, có thể người khác) – chỉ để tham khảo.
        </p>
      )}
      <StatStrip>
        <StatCell
          label="Thời gian tiết kiệm"
          numeric={{ value: data.time_saved_pct, format: (n) => fmtNum(n, 1) }}
          unit={data.time_saved_pct == null ? "Chưa có mốc Baseline" : "%"}
          delta={
            <span className="flex flex-col items-start gap-1">
              <BaselineSource data={data} />
              {data.time_saved_pct_touched != null && (
                <span className="t-caption text-ink-3">Chỉ ảnh đã mở: {fmtNum(data.time_saved_pct_touched, 1)}%</span>
              )}
            </span>
          }
        />
        {rows.map((r) => {
          const change = pctChange(r.baseline, r.pilot);
          const good = change != null && (r.better === "higher" ? change >= 0 : change <= 0);
          return (
            <StatCell
              key={r.label}
              label={`${r.label} · Pilot`}
              numeric={{ value: r.pilot, format: (n) => fmtNum(n, r.digits) }}
              unit={r.pilot == null ? r.missing : r.unit}
              delta={change != null && <Chip tone={good ? "green" : "yellow"} dot={false}>{fmtSigned(change)} so với Baseline</Chip>}
            />
          );
        })}
      </StatStrip>

      {data.ai_vs_final && greenAlertReliable(data.ai_vs_final.green_alert, data.ai_vs_final.green_sample_images) && (
        <p className="rounded-xl border border-red bg-red-soft px-5 py-3 t-label text-red-ink">
          Lỗi trong mẫu Xanh {fmtRatio(data.ai_vs_final.green_sample_error_rate)} &gt; 5% – đề xuất siết ngưỡng Xanh.
        </p>
      )}

      <Reveal>
        <Card
          title="Từ Baseline đến Pilot"
          aside={
            <span className="flex items-center gap-4 t-small text-ink-2">
              <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full border-2 border-ink-3" />Baseline · vẽ tay</span>
              <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-accent" />Pilot · AI gợi ý</span>
            </span>
          }
        >
          {source ? (
            rows.map((r) => <DumbbellRow key={r.label} row={r} />)
          ) : (
            <p className="t-small text-ink-3">Chưa có mốc Baseline – chạy và đo một batch thí nghiệm (split experiment) để có cột Baseline.</p>
          )}
        </Card>
      </Reveal>

      <Reveal className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <PerClassCard data={data} />
        <RiskTimeCard data={data} />
      </Reveal>

      <Reveal>
        <AiVsFinalCard data={data} />
      </Reveal>
      <Reveal>
        <DataSourceCard data={data} batchId={batchId} />
      </Reveal>
    </>
  );
}

// ---------- Nguồn số liệu (kế hoạch mục 5.3 khối 9) ----------
const BRANCH_LABEL: Record<Branch, string> = { pilot: "Pilot", baseline: "Baseline" };

function DataSourceCard({ data, batchId }: { data: Compare; batchId: number }) {
  const dq = data.data_quality ?? {};
  const branches = (["pilot", "baseline"] as Branch[]).filter((b) => dq[b]);
  const warnings = data.warnings ?? [];
  return (
    <Card
      title="Nguồn số liệu"
      aside={
        <a href={perImageCsvUrl(batchId)} className="t-label text-accent-ink hover:underline">
          Tải số liệu theo ảnh (.csv)
        </a>
      }
    >
      <p className="mb-3 t-small text-ink-2">
        Server CVAT: <span className="t-code">{serverLabel(data.cvat_server)}</span>
        {data.cvat_server?.version_first && <> (đổi từ bản {data.cvat_server.version_first} giữa chừng)</>}
      </p>
      {branches.length === 0 ? (
        <p className="t-small text-ink-3">Batch đo trước phiên bản này – bấm “Đo lại” ở trang batch để có thông tin nguồn số liệu.</p>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {branches.map((b) => (
            <QualityBlock key={b} name={BRANCH_LABEL[b]} q={dq[b]!} />
          ))}
        </div>
      )}
      {warnings.length > 0 && (
        <div className="mt-4 rounded-lg bg-yellow-soft px-4 py-3">
          <p className="t-label text-yellow-ink">Cảnh báo ({warnings.length})</p>
          <ul className="mt-1 list-disc pl-5 t-small text-yellow-ink">
            {warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}

function QualityBlock({ name, q }: { name: string; q: DataQuality }) {
  const rows: [string, string][] = [
    ["Task", q.tasks.join(", ")],
    ["Job đã duyệt", `${q.jobs_accepted}/${q.jobs_total}`],
    ["Người làm", q.annotators.join(", ") || "–"],
    ["Sự kiện log", `${q.events_client} thao tác client / ${q.events_total} tổng`],
    ["Ảnh đã mở", `${q.images_touched}/${q.images}${q.images_auto_accepted ? ` · ${q.images_auto_accepted} ảnh Xanh tự nhận` : ""}`],
    ["Ảnh cần làm mà không có log", String(q.images_without_events_count)],
    ["Frame không khớp ảnh", String(q.frames_unmapped)],
  ];
  return (
    <div>
      <p className="mb-2 t-label text-ink">{name}</p>
      <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-1 t-small">
        {rows.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-ink-2">{k}</dt>
            <dd className="text-right t-code">{v}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 t-caption text-ink-3">
        Bỏ khoảng nghỉ &gt; {q.idle_gap_s}s · click = {q.click_rule}
      </p>
    </div>
  );
}

function BaselineSource({ data }: { data: Compare }) {
  const s = data.baseline_source;
  if (!s) return <Chip tone="neutral" dot={false}>Không có Baseline</Chip>;
  if (s.kind === "this_batch") return <Chip tone="accent" dot={false}>Baseline cùng batch</Chip>;
  return (
    <Link to={`/compare?batch=${s.batch_id}`}>
      <Chip tone="accent" dot={false}>Baseline từ batch #{s.batch_id}</Chip>
    </Link>
  );
}

function DumbbellRow({ row }: { row: MetricRow }) {
  const { baseline: b, pilot: p } = row;
  const change = pctChange(b, p);
  const good = change != null && (row.better === "higher" ? change >= 0 : change <= 0);
  const max = row.label === "mIoU" ? 1 : Math.max(b ?? 0, p ?? 0) * 1.15 || 1;
  const pos = (v: number) => `${(v / max) * 100}%`;
  const verdict = change == null ? row.missing : row.better === "higher" ? (good ? "tốt hơn" : "giảm nhẹ, cần xem") : good ? (b && p ? `${row.gain} ${fmtNum(b / p, 1)}×` : "tốt hơn") : "tệ hơn";

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-6 gap-y-2 border-t border-line py-4 first:border-0 first:pt-0 sm:grid-cols-[160px_minmax(0,1fr)_160px]">
      <div>
        <p className="t-h3">{row.label}</p>
        <p className="t-small text-ink-3">{row.better === "higher" ? "cao hơn là tốt" : "thấp hơn là tốt"}</p>
      </div>
      <div className="relative col-span-2 h-12 max-sm:order-last sm:col-span-1">
        <span className="absolute inset-x-0 top-[25px] h-px bg-line" />
        {b != null && p != null && (
          <span
            className={`absolute top-6 h-[3px] ${good ? "bg-green" : "bg-yellow"}`}
            style={{ left: pos(Math.min(b, p)), width: `${(Math.abs(b - p) / max) * 100}%` }}
          />
        )}
        {b != null && <Marker at={pos(b)} label={`${fmtNum(b, row.digits)}${row.unit}`} kind="baseline" />}
        {p != null && <Marker at={pos(p)} label={`${fmtNum(p, row.digits)}${row.unit}`} kind="pilot" />}
      </div>
      <div className="text-right">
        <p className={`t-title ${change == null ? "text-ink-3" : good ? "text-green-ink" : "text-yellow-ink"}`}>{fmtSigned(change)}</p>
        <p className="t-small text-ink-2">{verdict}</p>
      </div>
    </div>
  );
}

/** Pilot: nhãn trên chấm; Baseline: nhãn dưới chấm → hai số gần nhau không đè lên nhau. */
function Marker({ at, label, kind }: { at: string; label: string; kind: "baseline" | "pilot" }) {
  const pilot = kind === "pilot";
  return (
    <span
      className={`absolute flex -translate-x-1/2 items-center gap-1 ${pilot ? "top-0 flex-col" : "top-5 flex-col-reverse"}`}
      style={{ left: at }}
    >
      <span className={`t-code ${pilot ? "text-accent-ink" : "text-ink-3"}`}>{label}</span>
      <span className={`size-3 rounded-full ${pilot ? "bg-accent" : "border-2 border-ink-3 bg-surface"}`} />
    </span>
  );
}

function PerClassCard({ data }: { data: Compare }) {
  const classes = Object.entries(data.per_class);
  return (
    <Card title="mIoU theo lớp" aside={<span className="t-small text-ink-3">Baseline → Pilot</span>}>
      {classes.length === 0 ? (
        <p className="t-small text-ink-3">Chưa có số liệu theo lớp.</p>
      ) : (
        <ul className="flex flex-col gap-2.5">
          {classes.map(([name, v]) => (
            <li key={name} className="grid grid-cols-[96px_1fr_96px] items-center gap-3">
              <span className="t-body">{name}</span>
              <span className="flex flex-col gap-1">
                <span className="h-1 rounded bg-line-strong" style={{ width: `${(v.baseline ?? 0) * 100}%` }} />
                <span className="h-1.5 rounded bg-accent" style={{ width: `${(v.pilot ?? 0) * 100}%` }} />
              </span>
              <span className="text-right t-code text-ink-3">
                {fmtNum(v.baseline)} → <span className="text-accent-ink">{fmtNum(v.pilot)}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function RiskTimeCard({ data }: { data: Compare }) {
  const values = RISKS.map((r) => data.pilot_by_risk[r]?.seconds_per_object ?? null);
  const max = Math.max(...values.map((v) => v ?? 0)) || 1;
  return (
    <Card title="Pilot theo màu" aside={<span className="t-small text-ink-3">giây / object</span>}>
      <ul className="flex flex-col gap-3">
        {RISKS.map((r, i) => (
          <li key={r} className="grid grid-cols-[96px_1fr_56px] items-center gap-3">
            <RiskChip risk={r} />
            <span className="h-2 rounded bg-surface-2">
              <span className={`block h-full rounded ${TONE_BG[r]}`} style={{ width: `${((values[i] ?? 0) / max) * 100}%` }} />
            </span>
            <span className="text-right t-code">{values[i] == null ? <span className="t-small text-ink-3">0 ảnh</span> : `${fmtNum(values[i], 1)}s`}</span>
          </li>
        ))}
      </ul>
      <p className="mt-3 t-small text-ink-3">
        {values[0] == null
          ? "Nửa Pilot của batch này không có ảnh Đỏ. Thời gian theo màu chỉ để tham khảo; cần đủ ảnh mỗi màu để kết luận."
          : values[0] >= max
            ? "Đỏ tốn nhiều thời gian nhất là đúng kỳ vọng: Cổng C dồn công sức người vào ảnh khó."
            : "Ở batch này Đỏ chưa phải màu tốn thời gian nhất – cần thêm ảnh để kết luận."}
      </p>
    </Card>
  );
}

const PARTS = [
  { key: "kept", label: "Giữ", cls: "bg-green" },
  { key: "edited", label: "Sửa", cls: "bg-yellow" },
  { key: "deleted", label: "Xóa", cls: "bg-red" },
  { key: "added", label: "Thêm", cls: "bg-accent" },
] as const;

function AiVsFinalCard({ data }: { data: Compare }) {
  const avf = data.ai_vs_final;
  return (
    <Card
      title="AI so với nhãn cuối"
      aside={
        <span className="flex gap-3 t-small text-ink-2">
          {PARTS.map((p) => (
            <span key={p.key} className="flex items-center gap-1.5"><span className={`size-2 rounded-sm ${p.cls}`} />{p.label}</span>
          ))}
        </span>
      }
    >
      {!avf ? (
        <p className="t-small text-ink-3">Chưa có số liệu.</p>
      ) : (
        <>
          <ul className="flex flex-col gap-3">
            {RISKS.map((r) => {
              const c = avf.by_risk[r];
              const sum = c ? c.kept + c.edited + c.deleted + c.added : 0;
              return (
                <li key={r} className="grid grid-cols-[96px_1fr_150px] items-center gap-3">
                  <RiskChip risk={r} />
                  <span className="flex h-3 overflow-hidden rounded bg-surface-2">
                    {sum > 0 && PARTS.map((p) => <span key={p.key} className={p.cls} style={{ flexGrow: c[p.key] }} title={`${p.label} ${c[p.key]}`} />)}
                  </span>
                  <span className="text-right t-small text-ink-2">
                    {c && c.objects_ai > 0 ? `${c.objects_ai} object AI · sửa ${fmtRatio(c.edit_rate, 0)}` : "không có ảnh"}
                  </span>
                </li>
              );
            })}
          </ul>
          {(avf.green_sample_images >= GREEN_SAMPLE_MIN || greenEditLowest(avf)) && (
            <p className="mt-3 t-small text-ink-3">
              {avf.green_sample_images >= GREEN_SAMPLE_MIN &&
                `Mẫu Xanh đã duyệt: ${avf.green_sample_images} ảnh · tỉ lệ lỗi ${fmtRatio(avf.green_sample_error_rate)}.`}
              {greenEditLowest(avf) && " Xanh có tỉ lệ sửa thấp nhất = Cổng C phân loại đúng."}
            </p>
          )}
        </>
      )}
    </Card>
  );
}

// ---------- Xuất CSV ----------
function downloadCsv(d: Compare, batchName: string) {
  const cell = (v: number | null) => (v == null ? "" : String(v));
  const lines = [
    ["chi_so", "baseline", "pilot", "chenh_lech_pct"],
    ...metricRows(d).map((r) => [r.label, cell(r.baseline), cell(r.pilot), cell(pctChange(r.baseline, r.pilot))]),
    ["time_saved_pct", "", cell(d.time_saved_pct), ""],
    ...Object.entries(d.per_class).map(([k, v]) => [`miou_${k}`, cell(v.baseline), cell(v.pilot), cell(pctChange(v.baseline, v.pilot))]),
    ...RISKS.map((r) => [`giay_object_pilot_${RISK_LABEL[r]}`, "", cell(d.pilot_by_risk[r]?.seconds_per_object ?? null), ""]),
  ];
  const csv = "﻿" + lines.map((l) => l.join(",")).join("\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: `so-sanh-${batchName}.csv` });
  a.click();
  URL.revokeObjectURL(url);
}

/** Xanh có tỉ lệ sửa thấp nhất trong các màu có object AI (điều kiện để kết luận Cổng C phân loại đúng). */
function greenEditLowest(avf: NonNullable<Compare["ai_vs_final"]>): boolean {
  const rate = (r: (typeof RISKS)[number]) => {
    const c = avf.by_risk[r];
    return c && c.objects_ai > 0 ? c.edit_rate : null;
  };
  const g = rate("green");
  if (g == null) return false;
  return RISKS.every((r) => r === "green" || rate(r) == null || g <= (rate(r) as number));
}
