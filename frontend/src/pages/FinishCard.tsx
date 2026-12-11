// Thẻ "Hoàn tất & đo" (kế hoạch giai đoạn cuối, mục 5.2): 3 bước Trên CVAT → Lấy kết quả → Đo, kèm kiểm tra trước
// khi Đo (preflight). Lỗi chặn Đo; cảnh báo vẫn cho đo và được ghi vào báo cáo.
import { useState, type ReactNode } from "react";
import { useBatchAction, usePreflight } from "../api/hooks";
import type { BatchDetail, Kind } from "../api/types";
import { Icon } from "../components/Icon";
import { TextLink } from "../components/TextLink";
import { useErrorToast, useToast } from "../components/Toast";
import { AsyncButton } from "../components/lucian/AsyncButton";
import { InlineAlerts, type AlertItem } from "../components/lucian/InlineAlerts";
import { Button, Card, Skeleton } from "../components/ui";
import { KIND_LABEL, jobStateLabel, reached } from "../labels";
import { ManualUploadForm } from "./ManualForms";

const SHOW_ON = new Set<BatchDetail["status"]>(["in_cvat", "results_pulled", "measured"]);

export function FinishCard({ batch, kinds }: { batch: BatchDetail; kinds: Kind[] }) {
  const pulled = reached(batch.status, "results_pulled");
  const preflight = usePreflight(batch.id, pulled);
  const act = useBatchAction(batch.id);
  const toast = useToast();
  const showError = useErrorToast();
  const [upload, setUpload] = useState(false);
  const [confirmRepull, setConfirmRepull] = useState(false);

  if (!SHOW_ON.has(batch.status)) return null;
  const measured = batch.status === "measured";
  const pf = preflight.data;
  const blocked = !!pf && !pf.ok;

  // Lỗi: báo bằng toast rồi ném lại để AsyncButton giãn về trạng thái đầu (không hiện ✓).
  const runAction = async (action: "pull" | "measure", done: string) => {
    try {
      await act.mutateAsync(action);
      toast({ tone: "ok", text: done });
    } catch (e) {
      showError(e as Error);
      throw e;
    }
  };
  const pull = () => {
    setConfirmRepull(false);
    return runAction("pull", measured ? "Đã lấy lại kết quả – số đo cũ đã xoá, bấm Đo lại" : "Đã lấy nhãn + log từ CVAT");
  };
  const measure = () => runAction("measure", measured ? "Đã đo lại" : "Đã đo chỉ số");
  const measureBlockedWhy = !pulled
    ? "Cần lấy kết quả trước"
    : blocked
      ? "Còn lỗi ở bước 2 – sửa rồi lấy lại kết quả"
      : preflight.isPending
        ? "Đang kiểm tra dữ liệu"
        : undefined;
  const issues: AlertItem[] = pf
    ? [
        ...pf.errors.map((i, k) => ({
          key: `e-${i.code}-${i.kind ?? ""}-${k}`,
          tone: "danger" as const,
          title: i.kind ? `${KIND_LABEL[i.kind]}: chặn Đo` : "Chặn Đo",
          text: i.text,
        })),
        ...pf.warnings
          .filter((w) => w.code !== "job_not_accepted")
          .map((i, k) => ({
            key: `w-${i.code}-${i.kind ?? ""}-${k}`,
            tone: "warn" as const,
            title: i.kind ? `${KIND_LABEL[i.kind]}: cảnh báo` : "Cảnh báo",
            text: i.text,
          })),
      ]
    : [];

  const accepted = batch.cvat_tasks.filter((t) => t.stage === "acceptance").length;
  const highlight = batch.status === "in_cvat" || batch.status === "results_pulled";

  return (
    <Card
      title="Hoàn tất & đo"
      className={highlight ? "ring-1 ring-accent/30" : ""}
      aside={<span className="t-small text-ink-3">{accepted}/{batch.cvat_tasks.length} task đã duyệt xong</span>}
    >
      <ol className="flex flex-col gap-5">
        {/* 1. Trên CVAT */}
        <Section n={1} title="Trên CVAT: sửa, duyệt, chuyển job sang acceptance">
          <ul className="flex flex-col gap-1.5">
            {batch.cvat_tasks.map((t) => {
              const ok = t.stage === "acceptance";
              return (
                <li key={t.kind} className="flex items-center gap-2.5 t-body">
                  <StatusIcon state={ok ? "ok" : "warn"} />
                  <span className="w-32 font-medium">{KIND_LABEL[t.kind]}</span>
                  <span className="flex-1 t-small text-ink-2">
                    #{t.cvat_task_id} · {jobStateLabel(t.stage, t.state)}
                  </span>
                  {!ok && (
                    <TextLink href={t.url} effect="wavy" external className="t-label text-accent-ink">
                      Mở CVAT
                    </TextLink>
                  )}
                </li>
              );
            })}
          </ul>
        </Section>

        {/* 2. Lấy kết quả */}
        <Section n={2} title="Lấy kết quả: nhãn cuối (COCO 1.0) + log thao tác của từng task">
          {!pulled ? (
            <p className="t-small text-ink-2">Chưa lấy. Khi mọi task đã duyệt xong, bấm “Lấy kết quả” (hoặc Upload tay nếu CVAT lỗi).</p>
          ) : preflight.isPending ? (
            <Skeleton className="h-4 w-2/3" />
          ) : pf ? (
            <div className="flex flex-col gap-1.5">
              {pf.checks.map((c) => (
                <p key={c.code} className="flex items-center gap-2 t-small text-ink">
                  <StatusIcon state={c.passed ? "ok" : "warn"} />
                  {c.text}
                </p>
              ))}
              <InlineAlerts items={issues} className="mt-2" />
            </div>
          ) : null}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {measured && !confirmRepull ? (
              <Button icon="download" onClick={() => setConfirmRepull(true)}>
                Lấy lại kết quả
              </Button>
            ) : (
              <AsyncButton
                label={confirmRepull ? "Xoá số đo cũ & lấy lại" : pulled ? "Lấy lại kết quả" : "Lấy kết quả"}
                busyLabel="Đang lấy nhãn và log từ CVAT"
                doneLabel="Đã lấy kết quả"
                run={pull}
                disabled={act.isPending}
              />
            )}
            <Button variant="ghost" icon="upload" onClick={() => setUpload(!upload)}>
              {upload ? "Ẩn upload tay" : "Upload tay"}
            </Button>
            {confirmRepull && (
              <button type="button" className="t-small text-ink-3 hover:underline" onClick={() => setConfirmRepull(false)}>
                Huỷ
              </button>
            )}
          </div>
          {upload && <ManualUploadForm batchId={batch.id} kinds={kinds} />}
        </Section>

        {/* 3. Đo */}
        <Section n={3} title="Đo chỉ số: mIoU, clicks/object, giây/object, time saved, AI so với nhãn cuối">
          {!pulled ? (
            <p className="t-small text-ink-2">Cần lấy kết quả trước.</p>
          ) : blocked ? (
            <p className="t-small text-red-ink">Chưa đo được – sửa các lỗi ở bước 2 rồi lấy lại kết quả.</p>
          ) : pf && pf.warnings.length > 0 ? (
            <p className="t-small text-yellow-ink">
              Có {pf.warnings.length} cảnh báo – vẫn đo được, cảnh báo sẽ hiện trong khung “Nguồn số liệu” của trang So sánh.
            </p>
          ) : (
            <p className="t-small text-ink-2">Dữ liệu đủ để đo.</p>
          )}
          <div className="mt-3">
            <AsyncButton
              label={measured ? "Đo lại" : "Đo chỉ số"}
              busyLabel="Đang đo chỉ số"
              doneLabel="Đã đo xong"
              run={measure}
              disabled={!!measureBlockedWhy || act.isPending}
              title={measureBlockedWhy}
            />
          </div>
        </Section>
      </ol>
    </Card>
  );
}

function Section({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <li className="grid grid-cols-[28px_1fr] gap-3">
      <span className="grid size-7 place-items-center rounded-full bg-surface-2 t-label text-ink-2">{n}</span>
      <div>
        <p className="mb-2 t-label text-ink">{title}</p>
        {children}
      </div>
    </li>
  );
}

function StatusIcon({ state }: { state: "ok" | "warn" | "error" }) {
  const cls = state === "ok" ? "text-green" : state === "warn" ? "text-yellow" : "text-red";
  return <Icon name={state === "ok" ? "check" : "alert"} size={15} className={cls} />;
}
