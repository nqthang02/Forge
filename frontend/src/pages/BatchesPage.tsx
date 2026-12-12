// Trang Batch (FR-F02, F03): danh sách + lọc trạng thái + khung "Tạo batch mới".
import { useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AnimatePresence } from "motion/react";
import { useBatches } from "../api/hooks";
import type { BatchSummary, Status } from "../api/types";
import { RiskMix, StatusChip } from "../components/domain";
import { Page } from "../components/Layout";
import { Stagger } from "../components/motion";
import { EmptyPanel, QueryState } from "../components/StatePanel";
import { Button } from "../components/ui";
import { fmtDate, fmtInt } from "../lib/format";
import { CreateBatchPanel } from "./CreateBatchPanel";

const FILTERS: { key: string; label: string; statuses?: Status[] }[] = [
  { key: "all", label: "Tất cả" },
  { key: "wait", label: "Chờ", statuses: ["created", "validated", "ai_done"] },
  { key: "running", label: "Đang chạy", statuses: ["ai_running"] },
  { key: "cvat", label: "Trên CVAT", statuses: ["in_cvat", "results_pulled"] },
  { key: "done", label: "Đã đo", statuses: ["measured"] },
  { key: "failed", label: "Lỗi", statuses: ["failed"] },
];

const PER_PAGE = 10;

export function BatchesPage() {
  const query = useBatches();
  const [params, setParams] = useSearchParams();
  const creating = params.has("new");
  const toggleCreate = () => setParams(creating ? {} : { new: "1" });

  const summary = query.data
    ? `${query.data.length} batch · ${fmtInt(query.data.reduce((s, b) => s + b.image_count, 0))} ảnh hợp lệ · bấm một dòng để xem tiến trình`
    : undefined;

  return (
    <Page
      crumbs={[{ label: "Batch" }]}
      title="Batch"
      subtitle={summary}
      actions={
        <Button variant="primary" icon={creating ? "x" : "plus"} onClick={toggleCreate}>
          {creating ? "Đóng" : "Tạo batch"}
        </Button>
      }
    >
      <div className="flex items-start gap-5">
        <div className="min-w-0 flex-1">
          <QueryState query={query}>
            {(batches) =>
              batches.length ? (
                <BatchTable batches={batches} />
              ) : (
                <EmptyPanel
                  title="Chưa có batch nào"
                  text="Tạo batch đầu tiên để AI bắt đầu gợi ý mask."
                  action={!creating && <Button variant="primary" icon="plus" onClick={toggleCreate}>Tạo batch</Button>}
                />
              )
            }
          </QueryState>
        </div>
        <AnimatePresence initial={false}>
          {creating && <CreateBatchPanel key="create-batch-panel" onClose={toggleCreate} />}
        </AnimatePresence>
      </div>
    </Page>
  );
}

function BatchTable({ batches }: { batches: BatchSummary[] }) {
  const navigate = useNavigate();
  const [filter, setFilter] = useState("all");
  const [page, setPage] = useState(0);

  const counts = useMemo(
    () => Object.fromEntries(FILTERS.map((f) => [f.key, f.statuses ? batches.filter((b) => f.statuses!.includes(b.status)).length : batches.length])),
    [batches],
  );
  const statuses = FILTERS.find((f) => f.key === filter)?.statuses;
  const rows = statuses ? batches.filter((b) => statuses.includes(b.status)) : batches;
  const pages = Math.max(1, Math.ceil(rows.length / PER_PAGE));
  const current = Math.min(page, pages - 1);
  const visible = rows.slice(current * PER_PAGE, (current + 1) * PER_PAGE);

  const choose = (key: string) => {
    setFilter(key);
    setPage(0);
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2">
        {FILTERS.filter((f) => f.key === "all" || counts[f.key] > 0).map((f) => (
          <button
            key={f.key}
            type="button"
            onClick={() => choose(f.key)}
            className={`rounded-full border px-3 py-1 t-label ${
              filter === f.key ? "border-ink bg-ink text-surface" : "border-line-strong bg-surface text-ink-2 hover:text-ink"
            }`}
          >
            {f.label} · {counts[f.key]}
          </button>
        ))}
      </div>

      <div className="overflow-hidden rounded-[14px] border border-line bg-surface">
        <table className="w-full">
          <thead className="border-b border-line bg-sunken text-left t-caption text-ink-3">
            <tr>
              <th className="px-[18px] py-2.5 font-medium">Batch</th>
              <th className="w-24 px-3 text-right font-medium">Ảnh hợp lệ</th>
              <th className="w-48 px-3 font-medium">Phân bổ rủi ro</th>
              <th className="w-40 px-3 font-medium">Trạng thái</th>
              <th className="w-20 px-[18px] text-right font-medium">Tạo</th>
            </tr>
          </thead>
          <Stagger as="tbody">
            {visible.map((b) => (
              <tr
                key={b.id}
                tabIndex={0}
                onClick={() => navigate(`/batches/${b.id}`)}
                onKeyDown={(e) => e.key === "Enter" && navigate(`/batches/${b.id}`)}
                className="row-hover cursor-pointer border-b border-line last:border-0 focus:bg-sunken focus:outline-none"
              >
                <td className="px-[18px] py-3">
                  <p className="t-body font-medium">{b.name}</p>
                  {b.split && <p className="t-small text-ink-3">split {b.split}</p>}
                </td>
                <td className="px-3 text-right t-code">{fmtInt(b.image_count)}</td>
                <td className="px-3">
                  <RiskMix counts={b.risk_counts} />
                </td>
                <td className="px-3">
                  <StatusChip status={b.status} />
                </td>
                <td className="px-[18px] text-right t-code">{fmtDate(b.created_at)}</td>
              </tr>
            ))}
          </Stagger>
        </table>
        {visible.length === 0 && <p className="px-5 py-8 text-center t-small text-ink-3">Không có batch ở trạng thái này.</p>}
      </div>

      <div className="flex items-center gap-2">
        <p className="flex-1 t-small text-ink-3">
          {rows.length ? `${current * PER_PAGE + 1}–${current * PER_PAGE + visible.length} trong ${rows.length} batch` : ""}
        </p>
        <Button disabled={current === 0} onClick={() => setPage(current - 1)}>
          Trước
        </Button>
        <Button disabled={current >= pages - 1} onClick={() => setPage(current + 1)}>
          Sau
        </Button>
      </div>
    </div>
  );
}
