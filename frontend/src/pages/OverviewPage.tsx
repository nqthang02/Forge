// Tổng quan (FR-F11, UX-06): số của batch đo gần nhất, batch gần đây, thẻ Việc tiếp theo.
import { useNavigate } from "react-router-dom";
import { useBatches, useCompare, useMe } from "../api/hooks";
import type { BatchSummary, Compare, Status } from "../api/types";
import { InfoTip } from "../components/InfoTip";
import { RiskMix, StatusChip } from "../components/domain";
import { Page } from "../components/Layout";
import { Reveal, Stagger } from "../components/motion";
import { EmptyPanel, QueryState } from "../components/StatePanel";
import { ButtonLink, Card, Chip, StatCell, StatStrip } from "../components/ui";
import { CURRENT_WEB_STEP, WEB_STEPS, stepLabelWithGate } from "../flow";
import { fmtDate, fmtInt, fmtNum, fmtSigned, pctChange } from "../lib/format";

export function OverviewPage() {
  const query = useBatches();
  const batches = query.data ?? [];
  const measured = batches.find((b) => b.status === "measured");
  const compare = useCompare(measured?.id);

  return (
    <Page
      crumbs={[{ label: "Tổng quan" }]}
      title="Tổng quan"
      subtitle={compare.data ? `Model ${compare.data.model_version} · QC ${compare.data.qc_model ?? "theo luật"} · số đo từ batch ${measured?.name}` : "Tạo batch → Chạy AI → Phân loại → Sửa trên CVAT → So sánh"}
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
      <QueryState query={query}>
        {(list) =>
          list.length === 0 ? (
            <EmptyPanel
              title="Chưa có batch nào"
              text="Tạo batch đầu tiên để AI bắt đầu gợi ý mask."
              action={<ButtonLink variant="primary" icon="plus" to="/batches?new=1">Tạo batch</ButtonLink>}
            />
          ) : (
            <>
              <Kpis batches={list} compare={compare.data} />
              <PipelineRoad batches={list} />
              <Reveal className="flex flex-col items-start gap-5 lg:flex-row">
                <RecentBatches batches={list.slice(0, 5)} />
                <NextActionsCard batches={list} />
              </Reveal>
            </>
          )
        }
      </QueryState>
    </Page>
  );
}

function Kpis({ batches, compare }: { batches: BatchSummary[]; compare?: Compare }) {
  const pilot = compare?.branches.pilot;
  const base = compare?.branches.baseline;
  const miouDelta = pilot?.miou != null && base?.miou != null ? pilot.miou - base.miou : null;
  const clicks = pctChange(base?.clicks_per_object, pilot?.clicks_per_object);
  const totalImages = batches.reduce((s, b) => s + b.image_count, 0);
  return (
    <StatStrip>
      <StatCell label="Tổng batch" numeric={{ value: batches.length, format: (n) => fmtInt(Math.round(n)) }} unit="batch" />
      <StatCell label="Ảnh hợp lệ" numeric={{ value: totalImages, format: (n) => fmtInt(Math.round(n)) }} unit="ảnh" />
      <StatCell
        label={
          (
            <span className="inline-flex items-center gap-1">
              Thời gian tiết kiệm <InfoTip term="time_saved" />
            </span>
          ) as unknown as string
        }
        numeric={{ value: compare?.time_saved_pct ?? null, format: (n) => fmtNum(n, 0) }}
        unit="%"
        delta={<Chip tone="accent" dot={false}>so với vẽ tay</Chip>}
      />
      <StatCell
        label={
          (
            <span className="inline-flex items-center gap-1">
              mIoU Pilot <InfoTip term="miou" />
            </span>
          ) as unknown as string
        }
        numeric={{ value: pilot?.miou ?? null, format: (n) => fmtNum(n) }}
        unit="so GT"
        delta={miouDelta != null && <Chip tone={miouDelta >= 0 ? "green" : "yellow"} dot={false}>{miouDelta >= 0 ? "+" : "−"}{fmtNum(Math.abs(miouDelta))} so với Baseline</Chip>}
      />
      <StatCell
        label={
          (
            <span className="inline-flex items-center gap-1">
              Clicks / object <InfoTip term="clicks_per_object" />
            </span>
          ) as unknown as string
        }
        numeric={{ value: pilot?.clicks_per_object ?? null, format: (n) => fmtNum(n, 1) }}
        unit="click"
        delta={clicks != null && <Chip tone={clicks <= 0 ? "green" : "yellow"} dot={false}>{fmtSigned(clicks)} so với Baseline</Chip>}
      />
    </StatStrip>
  );
}

function RecentBatches({ batches }: { batches: BatchSummary[] }) {
  const navigate = useNavigate();
  return (
    <section className="flex min-w-0 flex-1 flex-col gap-3">
      <div className="flex items-center">
        <h2 className="flex-1 t-h3">Batch gần đây</h2>
        <ButtonLink variant="ghost" icon="arrow-right" to="/batches">
          Xem tất cả
        </ButtonLink>
      </div>
      <div className="overflow-hidden rounded-[14px] border border-line bg-surface">
        <table className="w-full">
          <thead className="border-b border-line bg-sunken text-left t-caption text-ink-3">
            <tr>
              <th className="px-[18px] py-2.5 font-medium">Batch</th>
              <th className="w-16 px-3 text-right font-medium">Ảnh</th>
              <th className="w-48 px-3 font-medium">Phân bổ rủi ro</th>
              <th className="w-36 px-3 font-medium">Trạng thái</th>
              <th className="w-16 px-[18px] text-right font-medium">Tạo</th>
            </tr>
          </thead>
          <Stagger as="tbody">
            {batches.map((b) => (
              <tr key={b.id} onClick={() => navigate(`/batches/${b.id}`)} className="row-hover cursor-pointer border-b border-line last:border-0">
                <td className="px-[18px] py-3 t-body font-medium">{b.name}</td>
                <td className="px-3 text-right t-code">{b.image_count}</td>
                <td className="px-3"><RiskMix counts={b.risk_counts} /></td>
                <td className="px-3"><StatusChip status={b.status} /></td>
                <td className="px-[18px] text-right t-code">{fmtDate(b.created_at)}</td>
              </tr>
            ))}
          </Stagger>
        </table>
      </div>
    </section>
  );
}

const PRIORITY: Partial<Record<Status, { rank: number; task: string; cta: string }>> = {
  failed: { rank: 0, task: "Chạy AI bị lỗi – mở batch để chạy lại", cta: "Chạy lại" },
  in_cvat: { rank: 1, task: "Sửa ảnh Đỏ/Vàng & duyệt mẫu trên CVAT", cta: "Mở batch" },
  ai_done: { rank: 2, task: "Đã chạy AI xong – đẩy task lên CVAT", cta: "Đẩy CVAT" },
  results_pulled: { rank: 3, task: "Đã kéo kết quả – bấm Đo chỉ số", cta: "Đo chỉ số" },
  validated: { rank: 4, task: "Ảnh đã kiểm tra – sẵn sàng Chạy AI", cta: "Chạy AI" },
};

/** Thẻ Việc tiếp theo (UX-06): tối đa 3 batch cần hành động theo thứ tự ưu tiên + cảnh báo nối CVAT. */
function NextActionsCard({ batches }: { batches: BatchSummary[] }) {
  const me = useMe().data;
  const cvatOk = me?.cvat.connected === true && me.cvat.status === "ok";
  const todo = batches
    .filter((b) => PRIORITY[b.status] !== undefined)
    .sort((a, b) => PRIORITY[a.status]!.rank - PRIORITY[b.status]!.rank)
    .slice(0, 3);

  return (
    <Card className="w-full shrink-0 lg:w-[400px]" title="Việc tiếp theo">
      <div className="flex flex-col gap-3">
        {me && !cvatOk && (
          <div className="flex items-center justify-between gap-3 rounded-xl border border-yellow bg-yellow-soft px-3.5 py-2.5">
            <div>
              <p className="t-label text-yellow-ink">Nối CVAT trước khi đẩy task</p>
              <p className="t-small text-yellow-ink/90">Cần access token CVAT cá nhân.</p>
            </div>
            <ButtonLink to="/settings" variant="secondary" className="shrink-0">
              Cài đặt CVAT
            </ButtonLink>
          </div>
        )}
        {todo.length === 0 ? (
          <p className="t-body text-ink-2">Tất cả batch hiện tại đã hoàn tất hoặc đang chạy AI.</p>
        ) : (
          todo.map((b) => {
            const info = PRIORITY[b.status]!;
            const step = WEB_STEPS[Math.min(CURRENT_WEB_STEP[b.status], WEB_STEPS.length - 1)];
            return (
              <div key={b.id} className="card-hover flex items-center justify-between gap-3 rounded-xl border border-line bg-sunken px-3.5 py-2.5">
                <div className="min-w-0">
                  <p className="truncate t-label text-ink">
                    {b.name} · <span className="text-ink-2">{step.label} ({stepLabelWithGate(step)})</span>
                  </p>
                  <p className="mt-0.5 t-small text-ink-2">{info.task}</p>
                </div>
                <ButtonLink to={`/batches/${b.id}`} variant="secondary" className="shrink-0">
                  {info.cta}
                </ButtonLink>
              </div>
            );
          })
        )}
      </div>
    </Card>
  );
}

/** Trang Tổng quan: 6 bước quy trình nối bằng một đường mảnh, mỗi bước đếm số batch đang dừng ở đó.
 *  Bấm một bước có batch → mở batch đầu tiên. */
function PipelineRoad({ batches }: { batches: BatchSummary[] }) {
  const navigate = useNavigate();
  const last = WEB_STEPS.length - 1;
  const at = WEB_STEPS.map((_, i) =>
    batches.filter((b) => b.status !== "measured" && Math.min(CURRENT_WEB_STEP[b.status], last) === i),
  );
  const done = batches.filter((b) => b.status === "measured").length;
  // Đoạn đường đã có batch đi qua: tới bước xa nhất còn batch.
  const furthest = Math.max(-1, ...at.map((h, i) => (h.length ? i : -1)), done ? last : -1);
  const pct = furthest <= 0 ? 0 : (furthest / last) * 100;
  return (
    <section aria-label="Batch theo từng bước quy trình" className="rounded-[14px] border border-line bg-surface px-6 pb-6 pt-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="t-h3">Batch theo từng bước</h2>
        <p className="t-small text-ink-3">
          {done} batch đã đo xong · bấm một bước để mở batch đang ở đó
        </p>
      </div>
      <div className="relative mt-6">
        <div aria-hidden className="absolute left-[calc(100%/12)] right-[calc(100%/12)] top-[15px] hidden h-px bg-line sm:block">
          <div className="h-full bg-accent/60 transition-[width] duration-500" style={{ width: `${pct}%` }} />
        </div>
        <ol className="relative grid grid-cols-3 gap-y-6 sm:grid-cols-6">
          {WEB_STEPS.map((step, i) => {
            const here = at[i];
            const active = here.length > 0;
            const hasError = here.some((b) => b.status === "failed");
            return (
              <li key={step.key} className="flex flex-col items-center text-center">
                <button
                  type="button"
                  disabled={!active}
                  onClick={() => active && navigate(`/batches/${here[0].id}`)}
                  title={active ? here.map((b) => b.name).join(", ") : "Không có batch ở bước này"}
                  className={`grid size-[31px] place-items-center rounded-full t-label tabular-nums transition ${
                    hasError
                      ? "bg-red-soft text-red-ink ring-1 ring-red/40 hover:ring-red"
                      : active
                        ? "bg-accent-soft text-accent-ink ring-1 ring-accent/40 hover:ring-accent"
                        : "bg-surface text-ink-3 ring-1 ring-line"
                  }`}
                >
                  {here.length}
                </button>
                <span className={`mt-2.5 t-label ${active ? "text-ink" : "text-ink-2"}`}>{step.label}</span>
                <span className="mt-0.5 t-small text-ink-3">{stepLabelWithGate(step)}</span>
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}
