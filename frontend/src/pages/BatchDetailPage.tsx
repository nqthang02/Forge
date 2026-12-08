// Chi tiết batch (FR-F04, F05, F14): thanh 6 bước, nút chính theo trạng thái, đường "Làm tay", bảng task CVAT.
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useBatch, useBatchAction, useInvalidImages, useMe, type BatchAction } from "../api/hooks";
import { RISKS, type BatchDetail, type Kind } from "../api/types";
import { BatchStepper, RiskChip, StatusChip } from "../components/domain";
import type { IconName } from "../components/Icon";
import { Page } from "../components/Layout";
import { QueryState } from "../components/StatePanel";
import { useErrorToast, useToast } from "../components/Toast";
import { Button, ButtonLink, Card, Meter } from "../components/ui";
import { INVALID_REASON, KIND_LABEL, STATUS_META, jobStateLabel, reached } from "../labels";
import { fmtDate, fmtInt } from "../lib/format";
import { ManualTasksForm, ManualUploadForm } from "./ManualForms";

export function BatchDetailPage() {
  const id = Number(useParams().id);
  const query = useBatch(id);
  return <QueryState query={query}>{(batch) => <BatchDetailView batch={batch} />}</QueryState>;
}

const ACTION: Partial<Record<BatchDetail["status"], { action: BatchAction; label: string; icon: IconName; done: string }>> = {
  validated: { action: "run", label: "Chạy AI", icon: "play", done: "Đã bắt đầu chạy AI" },
  failed: { action: "run", label: "Chạy AI lại", icon: "refresh", done: "Đã chạy lại AI (bỏ qua ảnh đã xong)" },
  ai_done: { action: "push", label: "Đẩy lên CVAT", icon: "upload", done: "Đã tạo task trên CVAT" },
  in_cvat: { action: "pull", label: "Lấy kết quả", icon: "download", done: "Đã lấy nhãn + log từ CVAT" },
  results_pulled: { action: "measure", label: "Đo chỉ số", icon: "chart", done: "Đã đo chỉ số" },
};

/** Các kind task batch cần (màu có ảnh + baseline nếu là batch thí nghiệm). */
export function requiredKinds(batch: BatchDetail): Kind[] {
  const pilot = RISKS.filter((r) => batch.risk_counts[r] > 0).map((r) => `pilot_${r}` as Kind);
  return batch.baseline ? [...pilot, "baseline"] : pilot;
}

function BatchDetailView({ batch }: { batch: BatchDetail }) {
  const me = useMe().data;
  const act = useBatchAction(batch.id);
  const toast = useToast();
  const showError = useErrorToast();
  const [manual, setManual] = useState(false);

  const step = ACTION[batch.status];
  const cvatOk = me?.cvat.connected === true && me.cvat.status === "ok";
  const blockedByCvat = step?.action === "push" && !cvatOk;
  const hasManual = batch.status === "ai_done" || batch.status === "in_cvat";

  const run = () =>
    step &&
    act.mutate(step.action, {
      onSuccess: () => toast({ tone: "ok", text: step.done }),
      onError: showError,
    });

  return (
    <Page
      crumbs={[{ label: "Batch", to: "/batches" }, { label: batch.name }]}
      title={batch.name}
      subtitle={[
        `${fmtInt(batch.image_count)} ảnh hợp lệ`,
        `tạo ${fmtDate(batch.created_at)}`,
        batch.split && `split ${batch.split}`,
        `model ${batch.model_version} · ${batch.qc_model ?? "QC theo luật"}`,
        batch.baseline && `thí nghiệm · Baseline ${batch.baseline_half}`,
      ]
        .filter(Boolean)
        .join(" · ")}
      actions={
        <>
          <StatusChip status={batch.status} />
          {reached(batch.status, "ai_done") && (
            <ButtonLink icon="arrow-right" to={`/review?batch=${batch.id}`}>
              Phân loại QC
            </ButtonLink>
          )}
          {batch.status === "measured" && (
            <ButtonLink variant="primary" icon="chart" to={`/compare?batch=${batch.id}`}>
              Xem so sánh
            </ButtonLink>
          )}
          {step && (
            <Button variant="primary" icon={step.icon} loading={act.isPending} disabled={blockedByCvat} onClick={run}>
              {step.label}
            </Button>
          )}
        </>
      }
    >
      <Card
        title="Tiến trình"
        aside={
          hasManual && (
            <button type="button" className="t-label text-accent-ink hover:underline" onClick={() => setManual(!manual)}>
              {manual ? "Ẩn làm tay" : "Làm tay"}
            </button>
          )
        }
      >
        <BatchStepper batch={batch} />

        {batch.status === "ai_running" && (
          <div className="mt-5 flex items-center gap-4 rounded-lg bg-accent-soft px-4 py-3">
            <span className="t-body font-medium text-accent-ink">AI đang tạo mask</span>
            <Meter tone="accent" className="flex-1 bg-surface" value={batch.progress.total ? batch.progress.done / batch.progress.total : 0} />
            <span className="t-code text-accent-ink">
              {batch.progress.done}/{batch.progress.total} · tự làm mới mỗi 3 giây
            </span>
          </div>
        )}

        {batch.status === "failed" && batch.error && (
          <p className="mt-5 rounded-lg bg-red-soft px-4 py-3 t-label text-red-ink">Lỗi: {batch.error}</p>
        )}

        {blockedByCvat && (
          <p className="mt-5 rounded-lg bg-yellow-soft px-4 py-3 t-label text-yellow-ink">
            Cần nối CVAT của bạn trước khi đẩy task.{" "}
            <Link to="/settings" className="underline">
              Vào Kết nối CVAT
            </Link>
          </p>
        )}

        {manual && batch.status === "ai_done" && <ManualTasksForm batch={batch} kinds={requiredKinds(batch)} />}
        {manual && batch.status === "in_cvat" && <ManualUploadForm batchId={batch.id} kinds={requiredKinds(batch)} />}
      </Card>

      <div className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-5">
        <ValidationCard batch={batch} />
        <CvatTasksCard batch={batch} />
      </div>
    </Page>
  );
}

function ValidationCard({ batch }: { batch: BatchDetail }) {
  const invalid = useInvalidImages(batch.id, batch.invalid_count > 0);
  const hasRisk = reached(batch.status, "ai_done") || batch.status === "ai_running";
  return (
    <Card title="Kiểm tra ảnh & phân loại">
      <div className="grid grid-cols-2 overflow-hidden rounded-[10px] border border-line bg-sunken">
        <div className="border-r border-line px-4 py-3">
          <p className="t-small text-ink-2">Hợp lệ</p>
          <p className="t-stat text-green-ink">{fmtInt(batch.image_count)}</p>
        </div>
        <div className="px-4 py-3">
          <p className="t-small text-ink-2">Bị loại</p>
          <p className="t-stat text-red-ink">{fmtInt(batch.invalid_count)}</p>
        </div>
      </div>

      {batch.invalid_count > 0 && (
        <>
          <p className="mb-1 mt-4 t-label text-ink-2">Lý do bị loại</p>
          <ul className="max-h-48 overflow-auto">
            {invalid.data?.map((img) => (
              <li key={img.file_name} className="flex items-center justify-between gap-3 border-b border-line py-2 last:border-0">
                <span className="truncate t-code">{img.file_name}</span>
                <span className="shrink-0 rounded-md bg-red-soft px-2 py-0.5 t-label text-red-ink">{INVALID_REASON[img.reason] ?? img.reason}</span>
              </li>
            ))}
          </ul>
        </>
      )}

      {hasRisk && (
        <>
          <p className="mb-2 mt-4 t-label text-ink-2">Cổng C · số ảnh theo màu (mẫu duyệt)</p>
          <div className="flex flex-wrap gap-2">
            {RISKS.map((r) => (
              <RiskChip
                key={r}
                risk={r}
                text={`${batch.risk_counts[r]} ${r === "red" ? "Đỏ · duyệt hết" : r === "yellow" ? `Vàng · mẫu ${batch.sample_counts.yellow}` : `Xanh · mẫu ${batch.sample_counts.green}`}`}
              />
            ))}
          </div>
        </>
      )}
    </Card>
  );
}

function CvatTasksCard({ batch }: { batch: BatchDetail }) {
  const tasks = batch.cvat_tasks;
  return (
    <Card title="Task CVAT" aside={tasks.length > 0 && <span className="t-small text-ink-3">{STATUS_META[batch.status].label} · cập nhật mỗi 30 giây</span>}>
      {tasks.length === 0 ? (
        <p className="rounded-[10px] bg-sunken px-4 py-6 text-center t-small text-ink-3">
          Chưa có task. Sau khi AI xong, bấm "Đẩy lên CVAT" để tạo {requiredKinds(batch).length || "các"} task trong tài khoản CVAT của bạn.
        </p>
      ) : (
        <table className="w-full">
          <thead className="text-left t-caption text-ink-3">
            <tr className="border-b border-line">
              <th className="py-2 font-medium">Loại</th>
              <th className="py-2 font-medium">Task</th>
              <th className="py-2 font-medium">Trạng thái job</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {tasks.map((t) => (
              <tr key={t.kind} className="border-b border-line last:border-0">
                <td className="py-2.5 t-body font-medium">{KIND_LABEL[t.kind]}</td>
                <td className="t-code">
                  #{t.cvat_task_id} · {t.job_ids.length} job
                </td>
                <td className="t-small text-ink-2">{jobStateLabel(t.stage, t.state)}</td>
                <td className="text-right">
                  <a href={t.url} target="_blank" rel="noopener noreferrer" className="t-label text-accent-ink hover:underline">
                    Mở CVAT ↗
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {tasks.length > 0 && <p className="mt-3 t-small text-ink-3">Sửa mask và duyệt (Cổng D) làm trong CVAT; xong thì bấm "Lấy kết quả".</p>}
    </Card>
  );
}
