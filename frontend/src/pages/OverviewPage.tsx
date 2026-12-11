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
      <div className="overflow-hidden rounded-xl border border-line bg-surface">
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
