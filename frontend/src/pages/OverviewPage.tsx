// Tổng quan (FR-F11, UX-06) – bố cục dashboard theo kế hoạch tổng thể 12/12 (Phần B):
// hàng 1 khối lượng ảnh 14 ngày + model theo phiên bản · hàng 2 phân bổ rủi ro + 6 thẻ KPI ·
// hàng 3 luồng batch 6 bước · hàng 4 batch gần đây + việc tiếp theo. Lưới 12 cột, mọi khối cách nhau 24 px.
import { useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useBatches, useCompare, useMe, useMetricsHistory, useModels } from "../api/hooks";
import type { BatchSummary, Compare, MetricsHistoryPoint, Risk, Status } from "../api/types";
import { AreaChart, ChartLegend } from "../components/charts/AreaChart";
import { Donut } from "../components/charts/Donut";
import { GradientBars } from "../components/charts/GradientBars";
import { MiniBars } from "../components/charts/MiniBars";
import { Icon, type IconName } from "../components/Icon";
import { InfoTip } from "../components/InfoTip";
import { RiskMix, StatusChip } from "../components/domain";
import { Page } from "../components/Layout";
import { GlowGroup } from "../components/lucian/GlowGroup";
import { Aurora } from "../components/lucian/Aurora";
import { InlineAlerts } from "../components/lucian/InlineAlerts";
import { CountUp } from "../components/motion";
import { EmptyPanel, QueryState } from "../components/StatePanel";
import { ButtonLink, Card, Segmented, Skeleton, SkeletonHero, SkeletonOverview } from "../components/ui";
import { CURRENT_WEB_STEP, WEB_STEPS, stepLabelWithGate } from "../flow";
import { RISK_LABEL, REVIEW_SAMPLE_PCT } from "../labels";
import { fmtDate, fmtInt, fmtNum, pctChange } from "../lib/format";
import { byDay, changePct, detectorScores, reviewCount, reviewLoad, routed } from "../lib/overview";

const RISK_COLOR: Record<Risk, string> = { red: "var(--red)", yellow: "var(--yellow)", green: "var(--green)" };
const RISKS: Risk[] = ["red", "yellow", "green"];

export function OverviewPage() {
  const query = useBatches();
  const batches = query.data ?? [];
  const measured = batches.find((b) => b.status === "measured");
  const compare = useCompare(measured?.id);
  const waiting = batches.filter((b) => b.status === "results_pulled").length;
  const active = useModels().data?.find((m) => m.kind === "detector" && m.active);
  const qc = useModels().data?.find((m) => m.kind === "qc" && m.active);

  const subtitle = batches.length
    ? [
        `${batches.length} batch`,
        waiting ? `${waiting} chờ đo` : null,
        active ? `model ${active.name}` : null,
        qc ? `QC ${qc.name}` : null,
      ]
        .filter(Boolean)
        .join(" · ")
    : "Tạo batch → Chạy AI → Phân loại → Sửa trên CVAT → So sánh";

  return (
    <Page
      crumbs={[{ label: "Tổng quan" }]}
      title="Tổng quan"
      subtitle={subtitle}
      actions={
        <>
          <ButtonLink icon="arrow-right" to="/review">
            Phân loại (Cổng C)
          </ButtonLink>
          <ButtonLink variant="primary" icon="plus" to="/batches?new=1">
            Tạo batch
          </ButtonLink>
        </>
      }
    >
      {query.isPending ? <SkeletonHero /> : <WelcomeCard batches={batches} />}
      <QueryState query={query} className="grid grid-cols-12 gap-6 [&>*]:min-w-0" skeleton={<SkeletonOverview />}>
        {(list) =>
          list.length === 0 ? (
            <div className="col-span-12">
              <EmptyPanel
                title="Chưa có batch nào"
                text="Tạo batch đầu tiên để AI bắt đầu gợi ý mask. Các biểu đồ ở trang này sẽ hiện khi có dữ liệu."
                action={
                  <ButtonLink variant="primary" icon="plus" to="/batches?new=1">
                    Tạo batch
                  </ButtonLink>
                }
              />
            </div>
          ) : (
            <>
              <VolumeCard batches={list} />
              <ModelCard />
              <RiskCard batches={list} />
              <KpiGrid batches={list} compare={compare.data} measuredName={measured?.name} measuredId={measured?.id} />
              <PipelineCard batches={list} />
              <RecentBatches batches={list.slice(0, 6)} />
              <NextActionsCard batches={list} />
            </>
          )
        }
      </QueryState>
    </Page>
  );
}

// ---------------------------------------------------------------- B1 thẻ chào (nền cực quang – Lucian UX/UI Prompt #319)
function WelcomeCard({ batches }: { batches: BatchSummary[] }) {
  const me = useMe().data;
  const name = me?.display_name || me?.email?.split("@")[0];
  const load = reviewLoad(batches);
  const waiting = batches.filter((b) => b.status === "results_pulled").length;
  const hour = new Date().getHours();
  const hello = hour < 11 ? "Chào buổi sáng" : hour < 18 ? "Chào buổi chiều" : "Chào buổi tối";
  return (
    <Aurora className="anim-fade-up glass rounded-2xl">
      {/* Lớp phủ trái → phải giữ chữ luôn đọc rõ trên các quầng sáng */}
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-linear-to-r from-bg/90 via-bg/60 to-bg/10" />
      <div className="relative flex flex-wrap items-end gap-5 px-6 py-6 sm:px-8 sm:py-7">
        <div className="flex min-w-0 flex-1 basis-[22rem] flex-col gap-1.5">
          <p className="t-small font-medium text-ink-2">{hello},</p>
          <h2 className="t-display [overflow-wrap:anywhere]">{name ?? "Chào mừng trở lại"}</h2>
          <p className="max-w-[60ch] t-body text-ink-2">
            {batches.length === 0
              ? "Bắt đầu bằng một batch ảnh – AI sẽ gợi ý mask và tự phân luồng Đỏ / Vàng / Xanh."
              : load.routed > 0
                ? `AI đã phân luồng ${fmtInt(load.routed)} ảnh; người chỉ cần xem ${fmtInt(load.review)} ảnh.${waiting ? ` Còn ${waiting} batch chờ đo chỉ số.` : ""}`
                : `Bạn có ${batches.length} batch. Chạy AI để bắt đầu phân luồng ảnh.`}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <ButtonLink icon="arrow-right" to={waiting ? "/batches" : "/review"}>
            {waiting ? "Xem batch chờ đo" : "Mở Cổng C"}
          </ButtonLink>
        </div>
      </div>
    </Aurora>
  );
}

// ---------------------------------------------------------------- B2 khối lượng ảnh theo ngày
const RANGES = [7, 14, 30] as const;

function VolumeCard({ batches }: { batches: BatchSummary[] }) {
  const [days, setDays] = useState<(typeof RANGES)[number]>(14);
  const points = useMemo(() => byDay(batches, days), [batches, days]);
  const activeDays = points.filter((p) => p.batches > 0).length;
  const total = points.reduce((s, p) => s + p.review + p.auto, 0);
  const review = points.reduce((s, p) => s + p.review, 0);
  const series = [
    { key: "review", label: "Người phải xem", color: "var(--accent)", values: points.map((p) => p.review) },
    { key: "auto", label: "AI tự nhận", color: "var(--brand-3)", values: points.map((p) => p.auto) },
  ];
  const csv = () => {
    const rows = [["ngay", "nguoi_xem", "ai_tu_nhan", "so_batch"], ...points.map((p) => [p.day, p.review, p.auto, p.batches])];
    const url = URL.createObjectURL(new Blob(["﻿" + rows.map((r) => r.join(",")).join("\n")], { type: "text/csv" }));
    Object.assign(document.createElement("a"), { href: url, download: `khoi-luong-${days}-ngay.csv` }).click();
    URL.revokeObjectURL(url);
  };
  return (
    <div className="col-span-12 lg:col-span-7 xl:col-span-8">
      <Card
        fill
        divider
        title="Khối lượng ảnh theo ngày"
        meta={`${days} ngày gần nhất · ${fmtInt(total)} ảnh đã phân luồng · người xem ${fmtInt(review)}`}
        menu={[
          ...RANGES.filter((r) => r !== days).map((r) => ({ label: `Xem ${r} ngày`, onSelect: () => setDays(r) })),
          { label: "Tải CSV", onSelect: csv },
        ]}
      >
        <div className="mb-3 flex justify-center">
          <ChartLegend items={series.map((s) => ({ label: s.label, color: s.color }))} />
        </div>
        {activeDays === 0 ? (
          <ChartEmpty text={`Chưa có batch nào chạy AI trong ${days} ngày qua.`} />
        ) : (
          <AreaChart
            labels={points.map((p) => p.label)}
            series={series}
            height={260}
            extra={(i) => (points[i].batches ? `${points[i].batches} batch tạo ngày này` : null)}
          />
        )}
      </Card>
    </div>
  );
}

function ChartEmpty({ text }: { text: string }) {
  return (
    <div className="grid flex-1 place-items-center rounded-xl border border-dashed border-line-strong bg-sunken px-6 py-14 text-center">
      <p className="max-w-xs t-small text-ink-2">{text}</p>
    </div>
  );
}

// ---------------------------------------------------------------- B3 model theo phiên bản
function ModelCard() {
  const models = useModels();
  const scores = detectorScores(models.data ?? []);
  const v0 = scores.find((s) => s.name === "v0");
  const cur = scores.find((s) => s.active);
  const qc = models.data?.find((m) => m.kind === "qc" && m.active);
  const worse = !!(v0 && cur && cur.name !== v0.name && cur.miou < v0.miou);
  const gain = v0 && cur ? cur.miou - v0.miou : null;
  return (
    <div className="col-span-12 lg:col-span-5 xl:col-span-4">
      <Card
        fill
        divider
        title={
          <span className="inline-flex items-center gap-1.5">
            Model theo phiên bản <InfoTip term="miou" />
          </span>
        }
        meta="mIoU trên test vàng (không dùng để train)"
        menu={[{ label: "Xem các phiên bản", to: "/models" }]}
        className={worse ? "border-red" : ""}
      >
        {models.isPending ? (
          <Skeleton className="h-[230px] w-full rounded-xl" />
        ) : scores.length === 0 ? (
          <ChartEmpty text="Chưa có số mIoU test vàng của model nào." />
        ) : (
          <>
            {gain != null && cur && cur.name !== "v0" && (
              <p className="mb-2 t-small text-ink-2">
                <b className={gain >= 0 ? "text-green-ink" : "text-red-ink"}>
                  {gain >= 0 ? "+" : "−"}
                  {fmtNum(Math.abs(gain), 3)}
                </b>{" "}
                mIoU so với v0 · đang dùng <b className="text-ink">{cur.name}</b>
              </p>
            )}
            <GradientBars
              bars={scores.map((s) => ({ key: s.name, label: s.name, value: s.miou, highlight: s.active, note: s.active ? "đang dùng" : undefined }))}
              max={1}
              height={230}
              format={(v) => fmtNum(v, 2)}
              refLine={v0 && scores.length > 1 ? [{ value: v0.miou, label: "" }] : undefined}
            />
            {v0 && scores.length > 1 && <p className="t-caption text-ink-3">Nét đứt = mIoU của v0 (zero-shot, chưa fine-tune)</p>}
            {worse && (
              <InlineAlerts
                className="mt-3"
                items={[{ key: "worse", tone: "danger", title: "Model đang dùng kém v0", text: "Kiểm tra gold_v0_v1.json – quy trình chỉ nhận model tốt hơn trên test vàng." }]}
              />
            )}
            {qc && (
              <p className="mt-auto pt-2 t-caption text-ink-3">
                QC {qc.name}
                {typeof qc.metrics.auc === "number" ? ` · AUC ${fmtNum(qc.metrics.auc as number, 2)}` : ""}
              </p>
            )}
          </>
        )}
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- B4 phân bổ rủi ro
type Scope = "all" | "experiment" | "normal";

function RiskCard({ batches }: { batches: BatchSummary[] }) {
  const [scope, setScope] = useState<Scope>("all");
  const list = batches.filter((b) => scope === "all" || (scope === "experiment" ? b.baseline : !b.baseline));
  const load = reviewLoad(list);
  const slices = RISKS.map((r) => ({ key: r, label: RISK_LABEL[r], value: load.risk[r], color: RISK_COLOR[r] }));
  return (
    <div className="col-span-12 lg:col-span-5 xl:col-span-4">
      <Card
        fill
        divider
        title="Phân bổ rủi ro (Cổng C)"
        meta="Ảnh AI đã phân luồng Đỏ / Vàng / Xanh"
      >
        <div className="mb-4 flex justify-center">
          <Segmented<Scope>
            value={scope}
            onChange={setScope}
            options={[
              { value: "all", label: "Tất cả" },
              { value: "experiment", label: "Thí nghiệm" },
              { value: "normal", label: "Thường" },
            ]}
          />
        </div>
        {load.routed === 0 ? (
          <ChartEmpty text="Chưa có ảnh nào được AI phân luồng ở nhóm này." />
        ) : (
          <>
            <Donut
              slices={slices}
              size={180}
              center={(a, total) =>
                a ? (
                  <div>
                    <p className="t-stat">{fmtInt(a.value)}</p>
                    <p className="t-small text-ink-2">
                      ảnh {a.label} · {fmtNum((a.value / total) * 100, 0)}%
                    </p>
                  </div>
                ) : (
                  <div>
                    <p className="t-stat">{fmtInt(total)}</p>
                    <p className="t-small text-ink-2">ảnh đã phân luồng</p>
                  </div>
                )
              }
            />
            <ul className="mt-4 flex flex-col divide-y divide-line border-t border-line">
              {RISKS.map((r) => (
                <li key={r} className="flex items-center gap-2.5 py-2">
                  <span className="size-2.5 rounded-full" style={{ background: RISK_COLOR[r] }} />
                  <span className="flex-1 t-body">
                    {RISK_LABEL[r]} <span className="t-small text-ink-3">· duyệt {REVIEW_SAMPLE_PCT[r]}%</span>
                  </span>
                  <span className="min-w-9 rounded-full bg-surface-2 px-2 py-0.5 text-center t-label tabular-nums">{fmtInt(load.risk[r])}</span>
                </li>
              ))}
            </ul>
            <Link to="/review" className="mt-auto block rounded-xl bg-accent-soft px-3.5 py-2.5 t-small text-accent-ink transition hover:brightness-95">
              Người chỉ phải xem{" "}
              <b>
                {fmtInt(load.review)}/{fmtInt(load.routed)} ảnh ({fmtNum((load.share ?? 0) * 100, 0)}%)
              </b>{" "}
              – phần còn lại AI tự nhận →
            </Link>
          </>
        )}
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- B5 6 thẻ KPI
interface KpiProps {
  label: ReactNode;
  icon: IconName;
  value: number | null;
  format: (n: number) => string;
  unit?: string;
  spark: (number | null)[];
  sparkLabel: string;
  color: string;
  change?: { text: string; good: boolean | null } | null;
  foot?: ReactNode;
  empty?: ReactNode;
}

function KpiCard({ label, icon, value, format, unit, spark, sparkLabel, color, change, foot, empty }: KpiProps) {
  return (
    <section className="u228-glow glass card-hover flex min-w-0 flex-col gap-2 rounded-2xl px-4 pb-3.5 pt-4">
      <div className="flex items-start gap-3">
        <p className="min-w-0 flex-1 t-small text-ink-2">{label}</p>
        <span className="grid size-8 shrink-0 place-items-center rounded-lg" style={{ background: `color-mix(in srgb, ${color} 14%, transparent)`, color }}>
          <Icon name={icon} size={16} />
        </span>
      </div>
      {value == null && empty ? (
        <div className="min-h-[52px] t-small text-ink-2">{empty}</div>
      ) : (
        <p className="flex items-baseline gap-1.5">
          <span className="t-stat tabular-nums">
            <CountUp value={value} format={format} />
          </span>
          {unit && value != null && <span className="t-small text-ink-3">{unit}</span>}
        </p>
      )}
      <div className="mt-auto flex items-end gap-3">
        <div className="min-w-0 flex-1">
          <MiniBars values={spark} color={color} label={sparkLabel} height={64} />
        </div>
        {change && (
          <span className={`shrink-0 t-label tabular-nums ${change.good == null ? "text-ink-3" : change.good ? "text-green-ink" : "text-red-ink"}`}>
            {change.text}
          </span>
        )}
      </div>
      {foot && <p className="truncate t-caption text-ink-3">{foot}</p>}
    </section>
  );
}

const signed = (n: number, digits = 0, suffix = "%") => `${n >= 0 ? "+" : "−"}${fmtNum(Math.abs(n), digits)}${suffix}`;

function KpiGrid({ batches, compare, measuredName, measuredId }: { batches: BatchSummary[]; compare?: Compare; measuredName?: string; measuredId?: number }) {
  const history = useMetricsHistory(batches.some((b) => b.status === "measured")).data ?? [];
  const old = [...batches].reverse(); // cũ → mới
  const recent = old.slice(-12);
  const weekAgo = Date.now() - 7 * 86400_000;
  const newThisWeek = batches.filter((b) => new Date(b.created_at).getTime() >= weekAgo).length;
  const load = reviewLoad(batches);
  const routedOld = old.filter((b) => routed(b.risk_counts) > 0);
  const shares = routedOld.map((b) => reviewCount(b) / routed(b.risk_counts));
  const shareChange = shares.length > 1 ? (shares[shares.length - 1] - shares[shares.length - 2]) * 100 : null;
  let acc = 0;
  const cumulative = recent.map((b) => (acc += b.image_count));

  const pilot = compare?.branches.pilot;
  const base = compare?.branches.baseline;
  const h = history.slice(-12);
  const pick = (f: (p: MetricsHistoryPoint) => number | null) => (h.length ? h.map(f) : [compare ? f(fromCompare(compare)) : null]);
  const lastTwo = (f: (p: MetricsHistoryPoint) => number | null) => (h.length > 1 ? changePct(f(h[h.length - 2]), f(h[h.length - 1])) : null);
  const miouDelta = pilot?.miou != null && base?.miou != null ? pilot.miou - base.miou : null;
  const clicks = pctChange(base?.clicks_per_object, pilot?.clicks_per_object);

  const waiting = batches.find((b) => b.status === "results_pulled");
  const empty = waiting ? (
    <Link to={`/batches/${waiting.id}`} className="text-accent-ink hover:underline">
      Chưa đo – còn {batches.filter((b) => b.status === "results_pulled").length} batch chờ Đo chỉ số →
    </Link>
  ) : (
    <span>Chưa có batch nào đã đo. Làm xong một batch tới bước Đo chỉ số để có số này.</span>
  );
  const source = measuredName && measuredId ? (
    <>
      từ{" "}
      <Link to={`/compare?batch=${measuredId}`} className="hover:underline">
        {measuredName}
      </Link>
    </>
  ) : undefined;
  const timeSavedChange = lastTwo((p) => p.time_saved_pct);

  return (
    <GlowGroup className="col-span-12 grid grid-cols-2 gap-3 sm:gap-4 lg:col-span-7 xl:col-span-8 xl:grid-cols-3">
      <KpiCard
        label="Batch"
        icon="box"
        value={batches.length}
        format={(n) => fmtInt(Math.round(n))}
        unit="batch"
        spark={recent.map((b) => b.image_count)}
        sparkLabel="Số ảnh mỗi batch"
        color="var(--accent)"
        change={{ text: `+${newThisWeek} tuần này`, good: null }}
      />
      <KpiCard
        label="Ảnh hợp lệ"
        icon="check"
        value={batches.reduce((s, b) => s + b.image_count, 0)}
        format={(n) => fmtInt(Math.round(n))}
        unit="ảnh"
        spark={cumulative}
        sparkLabel="Ảnh hợp lệ cộng dồn"
        color="var(--accent-ink)"
      />
      <KpiCard
        label="Ảnh người phải xem"
        icon="search"
        value={load.share == null ? null : load.share * 100}
        format={(n) => fmtNum(n, 0)}
        unit={`% · ${fmtInt(load.review)}/${fmtInt(load.routed)} ảnh`}
        spark={shares.slice(-12).map((s) => s * 100)}
        sparkLabel="% ảnh phải xem mỗi batch"
        color="var(--yellow)"
        change={shareChange == null ? null : { text: signed(shareChange, 0, " điểm"), good: shareChange <= 0 }}
        empty={<span>Chưa có batch nào chạy AI.</span>}
      />
      <KpiCard
        label={
          <span className="inline-flex items-center gap-1">
            Thời gian tiết kiệm <InfoTip term="time_saved" />
          </span>
        }
        icon="clock"
        value={compare?.time_saved_pct ?? null}
        format={(n) => fmtNum(n, 0)}
        unit="% so với vẽ tay"
        spark={pick((p) => p.time_saved_pct)}
        sparkLabel="Time saved mỗi batch đã đo"
        color="var(--green)"
        change={timeSavedChange == null ? null : { text: signed(timeSavedChange), good: timeSavedChange >= 0 }}
        foot={compare ? source : undefined}
        empty={empty}
      />
      <KpiCard
        label={
          <span className="inline-flex items-center gap-1">
            mIoU Pilot <InfoTip term="miou" />
          </span>
        }
        icon="chart"
        value={pilot?.miou ?? null}
        format={(n) => fmtNum(n)}
        unit="so GT"
        spark={pick((p) => p.miou_pilot)}
        sparkLabel="mIoU Pilot mỗi batch đã đo"
        color="var(--accent)"
        change={miouDelta == null ? null : { text: `${signed(miouDelta, 2, "")} vs Baseline`, good: miouDelta >= -0.02 }}
        foot={compare ? source : undefined}
        empty={empty}
      />
      <KpiCard
        label={
          <span className="inline-flex items-center gap-1">
            Clicks / object <InfoTip term="clicks_per_object" />
          </span>
        }
        icon="sliders"
        value={pilot?.clicks_per_object ?? null}
        format={(n) => fmtNum(n, 1)}
        unit="click"
        spark={pick((p) => p.clicks_per_object_pilot)}
        sparkLabel="Clicks/object Pilot mỗi batch đã đo"
        color="var(--ink-2)"
        change={clicks == null ? null : { text: `${signed(clicks)} vs Baseline`, good: clicks <= 0 }}
        foot={compare ? source : undefined}
        empty={empty}
      />
    </GlowGroup>
  );
}

function fromCompare(c: Compare): MetricsHistoryPoint {
  const p = c.branches.pilot;
  return {
    batch_id: c.batch_id,
    name: "",
    measured_at: c.measured_at,
    baseline: false,
    time_saved_pct: c.time_saved_pct,
    miou_pilot: p?.miou ?? null,
    clicks_per_object_pilot: p?.clicks_per_object ?? null,
    seconds_per_object_pilot: p?.seconds_per_object ?? null,
    review_share: null,
  };
}

// ---------------------------------------------------------------- B7 luồng batch 6 bước
const WAIT_WORD: Partial<Record<Status, string>> = {
  created: "mới tạo",
  validated: "chờ chạy AI",
  ai_running: "đang chạy",
  failed: "lỗi",
  ai_done: "chờ đẩy",
  in_cvat: "đang sửa",
  results_pulled: "chờ đo",
};

function PipelineCard({ batches }: { batches: BatchSummary[] }) {
  const last = WEB_STEPS.length - 1;
  const at = WEB_STEPS.map((_, i) => batches.filter((b) => b.status !== "measured" && Math.min(CURRENT_WEB_STEP[b.status], last) === i));
  const done = batches.filter((b) => b.status === "measured").length;
  const waiting = batches.filter((b) => b.status === "results_pulled").length;
  const furthest = Math.max(-1, ...at.map((h, i) => (h.length ? i : -1)), done ? last : -1);
  const pct = furthest <= 0 ? 0 : (furthest / last) * 100;
  const words = (list: BatchSummary[]) => {
    const n: Record<string, number> = {};
    list.forEach((b) => {
      const w = WAIT_WORD[b.status] ?? "";
      n[w] = (n[w] ?? 0) + 1;
    });
    return Object.entries(n).map(([w, k]) => `${k} ${w}`).join(" · ");
  };
  return (
    <div className="col-span-12">
      <Card title="Batch theo từng bước" aside={<span className="t-small text-ink-3">{waiting} chờ đo · {done} đã đo xong</span>}>
        <div className="relative mt-2">
          <div aria-hidden className="absolute left-[calc(100%/12)] right-[calc(100%/12)] top-[15px] hidden h-0.5 rounded bg-line md:block">
            <div className="h-full rounded bg-accent transition-[width] duration-700" style={{ width: `${pct}%` }} />
          </div>
          <ol className="relative grid grid-cols-1 gap-3 sm:grid-cols-3 sm:gap-y-6 md:grid-cols-6">
            {WEB_STEPS.map((step, i) => {
              const here = at[i];
              const has = here.length > 0;
              const err = here.some((b) => b.status === "failed");
              return (
                <li key={step.key} aria-label={`${step.label}: ${has ? words(here) : "không có batch"}`} className="flex items-center gap-3 sm:flex-col sm:items-center sm:gap-0 sm:text-center">
                  <span
                    className={`relative grid size-[31px] shrink-0 place-items-center rounded-full t-label tabular-nums ${
                      err
                        ? "bg-red-soft text-red-ink ring-1 ring-red/50"
                        : has
                          ? "bg-accent text-on-accent ring-4 ring-accent-soft"
                          : i <= furthest
                            ? "bg-accent-soft text-accent-ink"
                            : "bg-surface text-ink-3 ring-1 ring-line"
                    }`}
                  >
                    {has && !err && <span aria-hidden className="absolute inset-0 animate-ping rounded-full bg-accent opacity-20 motion-reduce:hidden" />}
                    {err ? "!" : here.length}
                  </span>
                  <div className="min-w-0 sm:mt-2.5">
                    <p className={`t-label ${has ? "text-ink" : "text-ink-2"}`}>{step.label}</p>
                    <p className="t-small text-ink-3">{has ? <span className={err ? "text-red-ink" : "text-accent-ink"}>{words(here)}</span> : stepLabelWithGate(step)}</p>
                    {has && (
                      <div className="mt-1.5 flex flex-wrap gap-1 sm:justify-center">
                        {here.slice(0, 2).map((b) => (
                          <Link key={b.id} to={`/batches/${b.id}`} title={b.name} className="max-w-[9rem] truncate rounded-md bg-surface-2 px-1.5 py-0.5 t-caption text-ink-2 hover:bg-accent-soft hover:text-accent-ink">
                            {b.name}
                          </Link>
                        ))}
                        {here.length > 2 && <span className="rounded-md px-1 py-0.5 t-caption text-ink-3">+{here.length - 2}</span>}
                      </div>
                    )}
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- B8 batch gần đây
function RecentBatches({ batches }: { batches: BatchSummary[] }) {
  const navigate = useNavigate();
  return (
    <div className="col-span-12 max-lg:order-last lg:col-span-7 xl:col-span-8">
      <Card fill title="Batch gần đây" bodyClassName="!px-0 !pb-0" menu={[{ label: "Xem tất cả", to: "/batches" }, { label: "Tạo batch", to: "/batches?new=1" }]}>
        {/* Màn ≥ SM: bảng (cuộn ngang khi chật) */}
        <div className="hidden overflow-x-auto sm:block">
          <table className="w-full min-w-[640px]">
            <thead className="border-y border-line bg-sunken text-left t-caption text-ink-3">
              <tr>
                <th className="px-5 py-2.5 font-medium">Batch</th>
                <th className="w-16 px-3 text-right font-medium">Ảnh</th>
                <th className="w-44 px-3 font-medium">Phân bổ rủi ro</th>
                <th className="w-40 px-3 font-medium">Tiến độ</th>
                <th className="w-20 px-5 text-right font-medium">Tạo</th>
              </tr>
            </thead>
            <tbody>
              {batches.map((b) => (
                <tr key={b.id} onClick={() => navigate(`/batches/${b.id}`)} className="row-hover cursor-pointer border-b border-line last:border-0">
                  <td className="max-w-0 px-5 py-2.5">
                    <Link to={`/batches/${b.id}`} onClick={(e) => e.stopPropagation()} title={b.name} className="block truncate t-body font-medium hover:underline">
                      {b.name}
                    </Link>
                    <p className="truncate t-caption text-ink-3">{batchKind(b)}</p>
                  </td>
                  <td className="px-3 text-right t-code">{b.image_count}</td>
                  <td className="px-3">
                    <RiskMix counts={b.risk_counts} />
                    {routed(b.risk_counts) > 0 && (
                      <p className="mt-1 t-caption tabular-nums text-ink-3">
                        <span className="text-red-ink">{b.risk_counts.red}</span> · <span className="text-yellow-ink">{b.risk_counts.yellow}</span> ·{" "}
                        <span className="text-green-ink">{b.risk_counts.green}</span>
                      </p>
                    )}
                  </td>
                  <td className="px-3">
                    <StatusChip status={b.status} />
                    <p className="mt-1 t-caption text-ink-3">bước {Math.min(CURRENT_WEB_STEP[b.status] + (b.status === "measured" ? 0 : 1), 6)}/6</p>
                  </td>
                  <td className="px-5 text-right t-code">{fmtDate(b.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {/* Màn XS: mỗi batch một thẻ */}
        <ul className="flex flex-col divide-y divide-line border-t border-line sm:hidden">
          {batches.map((b) => (
            <li key={b.id}>
              <Link to={`/batches/${b.id}`} className="flex flex-col gap-1.5 px-5 py-3">
                <span className="flex items-center gap-2">
                  <span className="min-w-0 flex-1 truncate t-body font-medium">{b.name}</span>
                  <StatusChip status={b.status} />
                </span>
                <span className="t-caption text-ink-3">
                  {batchKind(b)} · {b.image_count} ảnh · {fmtDate(b.created_at)}
                </span>
                <RiskMix counts={b.risk_counts} />
              </Link>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}

const batchKind = (b: BatchSummary) =>
  b.baseline ? `Thí nghiệm · Baseline ${b.baseline_half ?? ""}`.trim() : b.split ? `Batch thường · split ${b.split}` : "Batch thường";

// ---------------------------------------------------------------- B9 việc tiếp theo
const PRIORITY: Partial<Record<Status, { rank: number; task: string; cta: string; icon: IconName }>> = {
  failed: { rank: 0, task: "Chạy AI bị lỗi – mở batch để chạy lại", cta: "Chạy lại", icon: "alert" },
  in_cvat: { rank: 1, task: "Sửa ảnh Đỏ/Vàng và duyệt mẫu trên CVAT, xong thì Lấy kết quả", cta: "Mở batch", icon: "external" },
  ai_done: { rank: 2, task: "AI chạy xong – đẩy task lên CVAT", cta: "Đẩy CVAT", icon: "upload" },
  results_pulled: { rank: 3, task: "Đã lấy kết quả – bấm Đo chỉ số", cta: "Đo chỉ số", icon: "chart" },
  validated: { rank: 4, task: "Ảnh đã kiểm tra – sẵn sàng Chạy AI", cta: "Chạy AI", icon: "play" },
};

function NextActionsCard({ batches }: { batches: BatchSummary[] }) {
  const me = useMe().data;
  const cvatOk = me?.cvat.connected === true && me.cvat.status === "ok";
  const todo = batches
    .filter((b) => PRIORITY[b.status] !== undefined)
    .sort((a, b) => PRIORITY[a.status]!.rank - PRIORITY[b.status]!.rank);
  return (
    <div id="viec-tiep-theo" className="col-span-12 scroll-mt-24 lg:col-span-5 xl:col-span-4">
      <Card
        fill
        title="Việc tiếp theo"
        aside={todo.length > 0 && <span className="rounded-full bg-red px-2 py-0.5 t-caption font-semibold text-on-accent">{todo.length}</span>}
      >
        <div className="flex flex-col gap-3">
          {me && !cvatOk && (
            <InlineAlerts items={[{ key: "cvat", tone: "warn", title: "Nối CVAT trước khi đẩy task", text: "Cần access token CVAT cá nhân – vào Cài đặt." }]} />
          )}
          {todo.length === 0 ? (
            <p className="t-body text-ink-2">Không có việc nào chờ bạn: các batch đã đo xong hoặc đang chạy AI.</p>
          ) : (
            todo.slice(0, 3).map((b) => {
              const info = PRIORITY[b.status]!;
              const step = WEB_STEPS[Math.min(CURRENT_WEB_STEP[b.status], WEB_STEPS.length - 1)];
              const err = b.status === "failed";
              return (
                <div key={b.id} className={`card-hover flex gap-3 rounded-xl border px-3.5 py-3 ${err ? "border-red/60 bg-red-soft" : "border-line bg-sunken"}`}>
                  <span className={`mt-0.5 grid size-7 shrink-0 place-items-center rounded-lg ${err ? "bg-red text-on-accent" : "bg-accent-soft text-accent-ink"}`}>
                    <Icon name={info.icon} size={14} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate t-label text-ink" title={b.name}>
                      {b.name}
                    </p>
                    <p className="t-caption text-ink-3">
                      {step.label} · {stepLabelWithGate(step)}
                    </p>
                    <p className="mt-1 line-clamp-2 t-small text-ink-2">{info.task}</p>
                    <ButtonLink to={`/batches/${b.id}`} variant="secondary" className="mt-2 !px-3 !py-1.5">
                      {info.cta}
                    </ButtonLink>
                  </div>
                </div>
              );
            })
          )}
          {todo.length > 3 && (
            <Link to="/batches" className="t-small text-accent-ink hover:underline">
              Còn {todo.length - 3} việc nữa →
            </Link>
          )}
        </div>
      </Card>
    </div>
  );
}
