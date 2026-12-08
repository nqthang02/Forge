// Tổng quan (FR-F11, Figma Trang 1): số của batch đo gần nhất, batch gần đây, batch đang chạy + hàng đợi sửa.
import { useNavigate } from "react-router-dom";
import { useBatch, useBatches, useCompare } from "../api/hooks";
import { RISKS, type BatchSummary, type Compare } from "../api/types";
import { MiniStepper, RiskChip, RiskMix, StatusChip } from "../components/domain";
import { Page } from "../components/Layout";
import { EmptyPanel, QueryState } from "../components/StatePanel";
import { ButtonLink, Card, Chip, Meter, StatCell, StatStrip } from "../components/ui";
import { RISK_HINT, RISK_LABEL, reached } from "../labels";
import { fmtDate, fmtInt, fmtNum, fmtSigned, pctChange } from "../lib/format";

export function OverviewPage() {
  const query = useBatches();
  const batches = query.data ?? [];
  const measured = batches.find((b) => b.status === "measured");
  const compare = useCompare(measured?.id);
  const focus = batches.find((b) => b.status === "ai_running") ?? batches.find((b) => b.risk_counts.red + b.risk_counts.yellow + b.risk_counts.green > 0);

  return (
    <Page
      crumbs={[{ label: "Tổng quan" }]}
      title="Tổng quan"
      subtitle={compare.data ? `Model ${compare.data.model_version} · QC ${compare.data.qc_model ?? "theo luật"} · số đo từ batch ${measured?.name}` : "Tạo batch → Chạy AI → Phân loại → Sửa trên CVAT → So sánh"}
      actions={
        <>
          <ButtonLink icon="arrow-right" to="/review">
            Mở phân loại QC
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
              <div className="flex items-start gap-5">
                <RecentBatches batches={list.slice(0, 5)} />
                {focus && <FocusCard id={focus.id} />}
              </div>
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
  return (
    <StatStrip>
      <StatCell label="Tổng batch" value={batches.length} unit="batch" />
      <StatCell label="Ảnh hợp lệ" value={fmtInt(batches.reduce((s, b) => s + b.image_count, 0))} unit="ảnh" />
      <StatCell
        label="Thời gian tiết kiệm"
        value={compare?.time_saved_pct == null ? "–" : fmtNum(compare.time_saved_pct, 0)}
        unit="%"
        delta={<Chip tone="accent" dot={false}>so với vẽ tay</Chip>}
      />
      <StatCell
        label="mIoU Pilot"
        value={fmtNum(pilot?.miou)}
        unit="so GT"
        delta={miouDelta != null && <Chip tone={miouDelta >= 0 ? "green" : "yellow"} dot={false}>{miouDelta >= 0 ? "+" : "−"}{fmtNum(Math.abs(miouDelta))} so với Baseline</Chip>}
      />
      <StatCell
        label="Clicks / object"
        value={fmtNum(pilot?.clicks_per_object, 1)}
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
          <tbody>
            {batches.map((b) => (
              <tr key={b.id} onClick={() => navigate(`/batches/${b.id}`)} className="cursor-pointer border-b border-line last:border-0 hover:bg-sunken">
                <td className="px-[18px] py-3 t-body font-medium">{b.name}</td>
                <td className="px-3 text-right t-code">{b.image_count}</td>
                <td className="px-3"><RiskMix counts={b.risk_counts} /></td>
                <td className="px-3"><StatusChip status={b.status} /></td>
                <td className="px-[18px] text-right t-code">{fmtDate(b.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

/** Batch đang chạy (hỏi lại 3 giây) hoặc batch mới nhất có kết quả AI: thanh bước + hàng đợi Đỏ/Vàng/Xanh. */
function FocusCard({ id }: { id: number }) {
  const batch = useBatch(id).data;
  if (!batch) return null;
  const total = RISKS.reduce((s, r) => s + batch.risk_counts[r], 0) || 1;
  return (
    <Card
      className="w-[380px] shrink-0"
      title={`${batch.status === "ai_running" ? "Đang chạy" : "Mới nhất"} · ${batch.name}`}
      aside={batch.status === "ai_running" ? <Chip tone="accent">AI {batch.progress.done}/{batch.progress.total}</Chip> : <StatusChip status={batch.status} />}
    >
      <MiniStepper status={batch.status} />
      <hr className="my-3.5 border-line" />
      <p className="mb-3 t-label text-ink-2">Hàng đợi cần sửa</p>
      <ul className="flex flex-col gap-3">
        {RISKS.map((r) => (
          <li key={r} className="flex items-center gap-2.5">
            <span className="w-[150px]">
              <RiskChip risk={r} text={`${RISK_LABEL[r]} · ${RISK_HINT[r].split(" · ")[1]}`} />
            </span>
            <Meter tone={r} value={batch.risk_counts[r] / total} className="flex-1" />
            <span className="w-8 text-right t-code font-medium">{batch.risk_counts[r]}</span>
          </li>
        ))}
      </ul>
      {reached(batch.status, "ai_done") && (
        <ButtonLink variant="primary" icon="arrow-right" className="mt-4 w-full" to={`/review?batch=${batch.id}&tab=red`}>
          Mở hàng đợi Đỏ
        </ButtonLink>
      )}
    </Card>
  );
}
