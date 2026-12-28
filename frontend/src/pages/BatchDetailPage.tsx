// Chi tiết batch (FR-F04, F05, F14): thanh 6 bước, nút chính theo trạng thái, đường "Làm tay", bảng task CVAT.
import { useEffect, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { useBatch, useBatchAction, useBatchGates, useInvalidImages, useMe, type BatchAction } from "../api/hooks";
import { RISKS, type BatchDetail, type GatesOut, type Kind } from "../api/types";
import { BatchStepper, OtherCvatNotice, StatusChip } from "../components/domain";
import type { IconName } from "../components/Icon";
import { Page } from "../components/Layout";
import { Reveal, Stagger } from "../components/motion";
import { Pagination, usePaged } from "../components/Pagination";
import { QueryState } from "../components/StatePanel";
import { useErrorToast, useToast } from "../components/Toast";
import { Button, ButtonLink, Card, Meter, Skeleton, SkeletonPage } from "../components/ui";
import { CURRENT_WEB_STEP, WEB_STEPS } from "../flow";
import { GREEN_SAMPLE_MIN, INVALID_REASON, KIND_LABEL, SPLIT_LABEL, STATUS_META, jobStateLabel, reached } from "../labels";
import { serverLabel } from "../lib/cvatServer";
import { fmtDate, fmtInt } from "../lib/format";
import { qcLabel } from "../lib/models";
import { FinishCard } from "./FinishCard";
import { ManualTasksForm } from "./ManualForms";

export function BatchDetailPage() {
  const id = Number(useParams().id);
  const query = useBatch(id);
  return <QueryState query={query} skeleton={<SkeletonPage />} errorCrumbs={[{ label: "Batch", to: "/batches" }, { label: "Chi tiết batch" }]}>{(batch) => <BatchDetailView batch={batch} />}</QueryState>;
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
  const counts = batch.risk_counts_pilot ?? batch.risk_counts; // batch thí nghiệm: chỉ ảnh của nửa Pilot
  const pilot = RISKS.filter((r) => counts[r] > 0).map((r) => `pilot_${r}` as Kind);
  return batch.baseline ? [...pilot, "baseline"] : pilot;
}

function StepResultPanel({
  batch,
  gates,
  loadingGates,
  stepIdx,
  actionButton,
}: {
  batch: BatchDetail;
  gates: GatesOut | undefined;
  loadingGates: boolean;
  stepIdx: number;
  actionButton: ReactNode;
}) {
  const step = WEB_STEPS[stepIdx] ?? WEB_STEPS[0];
  const g = gates?.gates;

  const renderOutcome = () => {
    if (loadingGates || !g) return <Skeleton className="h-4 w-3/4" />;
    if (stepIdx === 0) {
      const reasons = Object.entries(g.A.by_reason)
        .map(([k, n]) => `${INVALID_REASON[k] ?? k}: ${n}`)
        .join(" · ");
      return (
        <p className="t-body text-ink">
          Cổng A: giữ <b>{fmtInt(g.A.valid)}</b> ảnh hợp lệ, loại <b>{fmtInt(g.A.invalid)}</b>
          {reasons ? ` (${reasons})` : ""}.
        </p>
      );
    }
    if (stepIdx === 1) {
      if (g.B.status === "pending") return <p className="t-body text-ink-2">Chưa chạy AI (đang chờ bấm Chạy AI).</p>;
      const bLine =
        g.B.boxes_detected !== null && g.B.boxes_kept !== null
          ? `AI tìm ${fmtInt(g.B.boxes_detected)} box · Cổng B giữ ${fmtInt(g.B.boxes_kept)} (bỏ ${fmtInt(g.B.dropped ?? 0)}, đáng ngờ ${fmtInt(g.B.boxes_suspect ?? 0)})`
          : "Cổng B chưa có số liệu (batch chạy trước bản cập nhật 09/12)";
      const cLine = `Cổng C: ${g.C.counts.red} Đỏ / ${g.C.counts.yellow} Vàng / ${g.C.counts.green} Xanh · mẫu duyệt ${
        g.C.sample.red + g.C.sample.yellow + g.C.sample.green
      } ảnh · ngưỡng Đỏ < ${g.C.thresholds.red_below.toFixed(2)}, Xanh ≥ ${g.C.thresholds.green_from.toFixed(2)}`;
      return (
        <div className="flex flex-col gap-1 t-body text-ink">
          <p>{bLine}</p>
          <p>{cLine}</p>
        </div>
      );
    }
    if (stepIdx === 2) {
      return (
        <p className="t-body text-ink">
          {batch.cvat_tasks.length > 0
            ? `Đã tạo ${batch.cvat_tasks.length} task trên CVAT (${batch.cvat_tasks.map((t) => KIND_LABEL[t.kind]).join(", ")}).`
            : "Chưa đẩy task lên CVAT."}
        </p>
      );
    }
    if (stepIdx === 3) {
      return (
        <div className="flex flex-col gap-1.5 t-body text-ink">
          <p>
            Cần duyệt <b>{fmtInt(g.D.required_images)}</b> ảnh trên tổng{" "}
            {fmtInt(g.C.counts.red + g.C.counts.yellow + g.C.counts.green)} ảnh:
          </p>
          <ul className="list-disc pl-5 flex flex-col gap-0.5">
            <li>Đỏ: duyệt tất cả <b>{g.C.sample.red}</b> ảnh</li>
            <li>
              Vàng: lấy mẫu <b>{g.C.sample.yellow}</b> trong {g.C.counts.yellow} ảnh (khoảng{" "}
              {Math.round((g.C.thresholds.sample_yellow ?? 0.2) * 100)}%, ít nhất 1 nếu nhóm có ảnh)
            </li>
            <li>
              Xanh: lấy mẫu <b>{g.C.sample.green}</b> trong {g.C.counts.green} ảnh (khoảng{" "}
              {Math.round((g.C.thresholds.sample_green ?? 0.05) * 100)}%, ít nhất 1 nếu nhóm có ảnh)
            </li>
          </ul>
          <p className="text-ink-2">
            Ảnh Vàng/Xanh không vào mẫu vẫn có trong task CVAT, chỉ không bắt buộc duyệt. Job CVAT đã duyệt xong:{" "}
            {g.D.jobs.accepted}/{g.D.jobs.total}.
          </p>
          {reached(batch.status, "ai_done") && (
            <Link to={`/review?batch=${batch.id}&sample=true`} className="t-label text-accent-ink hover:underline self-start">
              Xem danh sách ảnh cần duyệt →
            </Link>
          )}
        </div>
      );
    }
    if (stepIdx === 4) {
      return (
        <p className="t-body text-ink">
          {reached(batch.status, "results_pulled") ? "Đã tải nhãn cuối & log thao tác từ CVAT." : "Chờ hoàn tất sửa & duyệt trên CVAT rồi lấy kết quả."}
        </p>
      );
    }
    return (
      <div className="flex flex-col gap-1.5 t-body text-ink">
        {g.D.measured ? (
          <p>
            Cổng D: mẫu Xanh {g.D.green_sample_images ?? 0} ảnh
            {(g.D.green_sample_images ?? 0) < GREEN_SAMPLE_MIN
              ? ` – chưa đủ ${GREEN_SAMPLE_MIN} ảnh để kết luận tỉ lệ lỗi`
              : ` · tỉ lệ lỗi ${g.D.green_sample_error_rate !== null ? `${(g.D.green_sample_error_rate * 100).toFixed(1)}%` : "—"}${g.D.green_alert ? " (Báo động: đề xuất siết ngưỡng Xanh)" : " (Đạt)"}`}
          </p>
        ) : (
          <p className="text-ink-2">Chưa đo chỉ số.</p>
        )}
        {batch.status === "measured" && (
          <Link to={`/compare?batch=${batch.id}`} className="t-label text-accent-ink hover:underline self-start">
            Mở bảng So sánh chi tiết →
          </Link>
        )}
      </div>
    );
  };

  const nextHint =
    batch.status === "validated"
      ? "Bấm Chạy AI để tạo mask và phân loại rủi ro Đỏ / Vàng / Xanh."
      : batch.status === "ai_running"
        ? "Đang xử lý AI ở nền – trang tự làm mới mỗi 3 giây."
        : batch.status === "failed"
          ? "Kiểm tra thông báo lỗi rồi bấm Chạy AI lại (hệ thống bỏ qua ảnh đã xong)."
          : batch.status === "ai_done"
            ? "Bấm Đẩy lên CVAT (hoặc dùng Làm tay nếu tự tạo task)."
            : batch.status === "in_cvat"
              ? "Mở task Đỏ trên CVAT, sửa hết Đỏ rồi tới Vàng và mẫu Xanh; xong thì bấm Lấy kết quả."
              : batch.status === "results_pulled"
                ? "Bấm Đo chỉ số để tính mIoU, time saved và đối chiếu AI với nhãn cuối."
                : "Batch đã hoàn tất. Xem kết quả ở So sánh hoặc dùng nhãn xác nhận để học lại.";

  return (
    <div className="anim-fade-up mt-5 grid grid-cols-1 gap-3 rounded-xl border border-line bg-sunken p-4 md:grid-cols-3">
      <div>
        <p className="t-caption text-ink-3">BƯỚC NÀY LÀM GÌ ({step.stage})</p>
        <p className="mt-1 t-small text-ink-2">
          Đầu vào: <span className="text-ink">{step.input}</span>
        </p>
        <p className="mt-0.5 t-small text-ink-2">{step.output}</p>
      </div>
      <div>
        <p className="t-caption text-ink-3">ĐÃ RA GÌ</p>
        <div className="mt-1">{renderOutcome()}</div>
      </div>
      <div className="flex flex-col items-start justify-between gap-2">
        <div>
          <p className="t-caption text-ink-3">VIỆC TIẾP THEO</p>
          <p className="mt-1 t-small text-ink-2">{nextHint}</p>
        </div>
        {actionButton}
      </div>
    </div>
  );
}

function BatchDetailView({ batch }: { batch: BatchDetail }) {
  const me = useMe().data;
  const act = useBatchAction(batch.id);
  const gates = useBatchGates(batch.id, batch.status);
  const toast = useToast();
  const showError = useErrorToast();
  const [manual, setManual] = useState(false);
  const defaultStep = Math.min(CURRENT_WEB_STEP[batch.status], WEB_STEPS.length - 1);
  const [selectedStep, setSelectedStep] = useState(defaultStep);
  useEffect(() => {
    setSelectedStep(Math.min(CURRENT_WEB_STEP[batch.status], WEB_STEPS.length - 1));
  }, [batch.status]);

  const step = ACTION[batch.status];
  const cvatOk = me?.cvat.connected === true && me.cvat.status === "ok";
  const blockedByCvat = step?.action === "push" && !cvatOk;
  const hasManual = batch.status === "ai_done"; // upload tay kết quả nằm trong thẻ "Hoàn tất & đo"

  const run = () =>
    step &&
    act.mutate(step.action, {
      onSuccess: () => toast({ tone: "ok", text: step.done }),
      onError: showError,
    });

  const actionBtn = step ? (
    <Button variant="primary" icon={step.icon} loading={act.isPending} disabled={blockedByCvat} onClick={run}>
      {step.label}
    </Button>
  ) : null;

  return (
    <Page
      crumbs={[{ label: "Batch", to: "/batches" }, { label: batch.name }]}
      title={batch.name}
      helpAnchor="cong-a"
      subtitle={[
        `${fmtInt(batch.image_count)} ảnh hợp lệ`,
        `tạo ${fmtDate(batch.created_at)}`,
        batch.split && `bộ ảnh ${SPLIT_LABEL[batch.split as keyof typeof SPLIT_LABEL] ?? batch.split}`,
        `Model ${batch.model_version} · ${qcLabel(batch.qc_model)}`,
        batch.baseline && `thí nghiệm · Baseline ${batch.baseline_half}`,
      ]
        .filter(Boolean)
        .join(" · ")}
      actions={
        <>
          <StatusChip status={batch.status} />
          {reached(batch.status, "ai_done") && (
            <ButtonLink icon="arrow-right" to={`/review?batch=${batch.id}`}>
              Phân loại (Cổng C)
            </ButtonLink>
          )}
          {batch.status === "measured" && (
            <ButtonLink variant="primary" icon="chart" to={`/compare?batch=${batch.id}`}>
              Xem so sánh
            </ButtonLink>
          )}
          {actionBtn}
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
        <BatchStepper batch={batch} selectedStep={selectedStep} onSelectStep={setSelectedStep} />
        <StepResultPanel
          batch={batch}
          gates={gates.data}
          loadingGates={gates.isPending}
          stepIdx={selectedStep}
          actionButton={actionBtn}
        />

        {batch.status === "ai_running" && (
          <div className="mt-5 flex items-center gap-4 rounded-lg bg-accent-soft px-4 py-3">
            <span className="t-body font-medium text-accent-ink">AI đang tạo mask</span>
            <Meter tone="accent" className="flex-1 bg-surface" value={batch.progress.total ? batch.progress.done / batch.progress.total : 0} />
            <span className="t-code text-accent-ink">
              {batch.progress.done}/{batch.progress.total} ảnh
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

        {step?.action === "push" && cvatOk && me?.cvat.url && (
          <p className="mt-5 flex flex-wrap items-center gap-x-2 rounded-lg bg-accent-soft px-4 py-3 t-label text-accent-ink">
            Sẽ đẩy lên CVAT đang nối: <span className="t-code">{me.cvat.url}</span>
            {me.cvat.url.startsWith("http://") && <span>(CVAT local)</span>}· tài khoản {me.cvat.cvat_username ?? "–"}.
            <Link to="/settings" className="underline">
              Đổi CVAT
            </Link>
          </p>
        )}

        {manual && batch.status === "ai_done" && <ManualTasksForm batch={batch} kinds={requiredKinds(batch)} />}
      </Card>

      {(batch.status === "in_cvat" || batch.status === "results_pulled" || batch.status === "measured") && (
        <Reveal>
          <FinishCard batch={batch} kinds={requiredKinds(batch)} />
        </Reveal>
      )}

      <div className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-5">
        <Reveal>
          <ValidationCard batch={batch} />
        </Reveal>
        <Reveal delay={0.06}>
          <CvatTasksCard batch={batch} />
        </Reveal>
      </div>
    </Page>
  );
}

function ValidationCard({ batch }: { batch: BatchDetail }) {
  const invalid = useInvalidImages(batch.id, batch.invalid_count > 0);
  return (
    <Card title="Kiểm tra ảnh (Cổng A)">
      <div className="grid grid-cols-2 overflow-hidden rounded-md border border-line bg-sunken">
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
          <InvalidList items={invalid.data ?? []} />
        </>
      )}
    </Card>
  );
}

/** Danh sách ảnh bị loại (Cổng A) – phân trang 8 dòng thay vì khung cuộn trong thẻ. */
function InvalidList({ items }: { items: { file_name: string; reason: string }[] }) {
  const paged = usePaged(items, 8);
  return (
    <>
      <Stagger as="ul">
        {paged.items.map((img) => (
          <li key={img.file_name} className="row-hover flex items-center justify-between gap-3 border-b border-line py-2 last:border-0">
            <span className="truncate t-code">{img.file_name}</span>
            <span className="shrink-0 rounded-md bg-red-soft px-2 py-0.5 t-label text-red-ink">{INVALID_REASON[img.reason] ?? img.reason}</span>
          </li>
        ))}
      </Stagger>
      <Pagination className="mt-2" page={paged.page} pages={paged.pages} total={paged.total} perPage={paged.perPage} onPage={paged.setPage} unit="ảnh bị loại" />
    </>
  );
}

function CvatTasksCard({ batch }: { batch: BatchDetail }) {
  const tasks = batch.cvat_tasks;
  const connected = useMe().data?.cvat.url;
  return (
    <Card
      title="Task CVAT"
      aside={
        tasks.length > 0 && (
          <span className="flex items-center gap-3 t-small text-ink-3">
            {STATUS_META[batch.status].label} · cập nhật mỗi 30 giây
            {batch.cvat_server && <span title="Backend tự ghi lúc đẩy / lấy kết quả">{serverLabel(batch.cvat_server)}</span>}
            {batch.cvat_project_url && (
              <a href={batch.cvat_project_url} target="_blank" rel="noopener noreferrer" className="t-label text-accent-ink hover:underline">
                Mở project “{batch.name}” ↗
              </a>
            )}
          </span>
        )
      }
    >
      {tasks.length === 0 ? (
        <p className="rounded-md bg-sunken px-4 py-6 text-center t-small text-ink-3">
          Chưa có task. Sau khi AI xong, bấm "Đẩy lên CVAT" để tạo project “{batch.name}” chứa {requiredKinds(batch).length || "các"} task trong tài khoản CVAT của bạn.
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
          <Stagger as="tbody">
            {tasks.map((t) => (
              <tr key={t.kind} className="row-hover border-b border-line last:border-0">
                <td className="py-2.5 t-body font-medium">{KIND_LABEL[t.kind]}</td>
                <td className="t-code">
                  Task #{t.cvat_task_id} · {t.job_ids.length} phần việc
                </td>
                <td className="t-small text-ink-2">{jobStateLabel(t.stage, t.state)}</td>
                <td className="text-right">
                  <a href={t.url} target="_blank" rel="noopener noreferrer" className="t-label text-accent-ink hover:underline">
                    Mở CVAT ↗
                  </a>
                </td>
              </tr>
            ))}
          </Stagger>
        </table>
      )}
      {tasks.length > 0 && (
        <div className="mt-3">
          <OtherCvatNotice taskUrls={tasks.map((t) => t.url)} connected={connected} />
        </div>
      )}
      {tasks.length > 0 && <p className="mt-3 t-small text-ink-3">Sửa mask và duyệt (Cổng D) làm trong CVAT; xong thì bấm "Lấy kết quả".</p>}
    </Card>
  );
}
