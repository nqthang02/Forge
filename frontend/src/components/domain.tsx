// Thành phần nghiệp vụ dùng lại giữa các trang: chip trạng thái, phân bổ rủi ro, thanh 6 bước, nút mở CVAT, chọn batch.
import { useState } from "react";
import * as m from "motion/react-m";
import { fetchCvatUrl } from "../api/hooks";
import { RISKS, type BatchDetail, type BatchSummary, type Branch, type Risk, type RiskCounts, type Status } from "../api/types";
import { CURRENT_WEB_STEP, WEB_STEPS, stepLabelWithGate } from "../flow";
import { RISK_LABEL, STATUS_META } from "../labels";
import { DUR, EASE_OUT } from "../lib/motion";
import { Icon } from "./Icon";
import { useErrorToast } from "./Toast";
import { Button, Chip, TONE_BG, inputClass } from "./ui";

export const StatusChip = ({ status }: { status: Status }) => (
  <Chip tone={STATUS_META[status].tone}>{STATUS_META[status].label}</Chip>
);

export const RiskChip = ({ risk, text }: { risk: Risk; text?: string }) => <Chip tone={risk}>{text ?? RISK_LABEL[risk]}</Chip>;

/** Thanh phân bổ Đỏ/Vàng/Xanh (Figma "Risk mix"). */
export function RiskMix({ counts }: { counts: RiskCounts }) {
  const total = counts.red + counts.yellow + counts.green;
  if (total === 0) return <span className="t-small text-ink-3">chưa chạy AI</span>;
  return (
    <m.div
      initial={{ scaleX: 0 }}
      animate={{ scaleX: 1 }}
      transition={{ duration: DUR.slow, ease: EASE_OUT }}
      className="flex w-full max-w-[166px] origin-left gap-0.5"
      title={RISKS.map((r) => `${RISK_LABEL[r]} ${counts[r]}`).join(" · ")}
    >
      {RISKS.filter((r) => counts[r] > 0).map((r) => (
        <span key={r} className={`h-1.5 rounded-[2px] ${TONE_BG[r]}`} style={{ flexGrow: counts[r] }} />
      ))}
    </m.div>
  );
}

// ---------- Thanh 6 bước (lấy từ flow.ts, UX-01 & UX-05) ----------
export type StepState = "done" | "active" | "running" | "error" | "todo";

export function stepStates(status: Status): StepState[] {
  const current = CURRENT_WEB_STEP[status];
  return WEB_STEPS.map((_, i) => {
    if (i < current) return "done";
    if (i > current) return "todo";
    return status === "ai_running" || status === "in_cvat" ? "running" : status === "failed" ? "error" : "active";
  });
}

function stepNote(batch: BatchDetail, i: number, state: StepState): string {
  if (state === "todo") return "đang chờ";
  if (i === 0) return `${batch.image_count} hợp lệ · ${batch.invalid_count} loại`;
  if (i === 1) return state === "error" ? "lỗi – chạy lại" : `${batch.progress.done} / ${batch.progress.total} ảnh`;
  if (i === 2) return state === "done" ? `${batch.cvat_tasks.length} task` : "sẵn sàng";
  if (i === 3) return state === "running" ? "đang sửa & duyệt" : "xong";
  return state === "done" ? "xong" : "sẵn sàng";
}

const DOT: Record<StepState, string> = {
  done: "border-green text-green bg-green-soft",
  running: "border-accent bg-accent text-on-accent",
  active: "border-accent text-accent bg-accent-soft",
  error: "border-red text-red bg-red-soft",
  todo: "border-line-strong text-ink-3 bg-surface",
};

const NOTE: Record<StepState, string> = {
  done: "text-green-ink",
  running: "text-accent-ink",
  active: "text-accent-ink",
  error: "text-red-ink",
  todo: "text-ink-3",
};

export function BatchStepper({
  batch,
  selectedStep,
  onSelectStep,
}: {
  batch: BatchDetail;
  selectedStep?: number;
  onSelectStep?: (idx: number) => void;
}) {
  const states = stepStates(batch.status);
  return (
    <ol className="grid grid-cols-2 gap-y-4 sm:grid-cols-6">
      {WEB_STEPS.map((step, i) => {
        const s = states[i];
        const clickable = Boolean(onSelectStep && s !== "todo");
        const isSelected = selectedStep === i;
        return (
          <li key={step.key} className="relative flex flex-col items-center gap-0.5 text-center">
            {i > 0 && (
              <span
                className={`hidden sm:block absolute right-[calc(50%+28px)] top-4 h-0.5 w-[calc(100%-56px)] rounded ${
                  s === "todo" ? "bg-line" : states[i - 1] === "done" && s === "done" ? "bg-green" : "bg-accent"
                }`}
              />
            )}
            <button
              type="button"
              disabled={!clickable}
              onClick={() => clickable && onSelectStep?.(i)}
              className={`group flex flex-col items-center gap-0.5 rounded-xl px-2 py-1 transition ${
                clickable ? "cursor-pointer hover:bg-sunken" : "cursor-default"
              } ${isSelected ? "bg-sunken ring-1 ring-accent/40" : ""}`}
            >
              <span className={`relative mb-1.5 grid size-8 place-items-center rounded-full border-[1.5px] transition-transform ${clickable ? "group-hover:scale-105" : ""} ${DOT[s]}`}>
                {(s === "active" || s === "running") && (
                  <span
                    aria-hidden
                    className="pointer-events-none absolute -inset-1 rounded-full border border-accent/50 animate-pulse motion-reduce:animate-none"
                  />
                )}
                {s === "done" ? (
                  <Icon name="check" size={16} />
                ) : s === "running" ? (
                  <Icon name="refresh" size={16} className="animate-spin motion-reduce:animate-none" />
                ) : s === "error" ? (
                  <Icon name="alert" size={16} />
                ) : (
                  <span className="size-1.5 rounded-full bg-current" />
                )}
              </span>
              <span className="t-body font-medium">{step.label}</span>
              <span className="t-caption text-ink-3">{stepLabelWithGate(step)}</span>
              <span className={`t-small ${NOTE[s]}`}>{stepNote(batch, i, s)}</span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

/** Thanh bước thu nhỏ (Figma "Mini track" ở Tổng quan). */
export function MiniStepper({ status }: { status: Status }) {
  const states = stepStates(status);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center">
        {states.map((s, i) => (
          <div key={i} className={`flex items-center ${i ? "flex-1" : ""}`}>
            {i > 0 && <span className={`h-0.5 flex-1 rounded-[1px] ${s === "todo" ? "bg-line" : s === "done" ? "bg-green" : "bg-accent"}`} />}
            <span
              className={`rounded-full border-[1.5px] ${s === "running" || s === "active" ? "size-3" : "size-2.5"} ${
                s === "done" ? "border-green bg-green" : s === "todo" ? "border-line-strong bg-surface" : s === "error" ? "border-red bg-red" : "border-accent bg-accent"
              }`}
            />
          </div>
        ))}
      </div>
      <div className="flex justify-between t-caption text-ink-3">
        {WEB_STEPS.map((s) => (
          <span key={s.key}>{s.shortLabel}</span>
        ))}
      </div>
    </div>
  );
}

// ---------- Mở ảnh trong CVAT (tab mới) ----------
export function OpenCvatButton({ imageId, branch = "pilot", label = "CVAT", variant = "secondary", className }: {
  imageId: number;
  branch?: Branch;
  label?: string;
  variant?: "primary" | "secondary";
  className?: string;
}) {
  const [busy, setBusy] = useState(false);
  const showError = useErrorToast();

  const open = async () => {
    // Mở tab ngay trong cú bấm (tránh bị chặn popup), sau đó mới gán link lấy từ Backend.
    const tab = window.open("", "_blank");
    setBusy(true);
    try {
      const url = await fetchCvatUrl(imageId, branch);
      if (tab) {
        tab.opener = null;
        tab.location.href = url;
      }
    } catch (e) {
      tab?.close();
      showError(e as Error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Button variant={variant} icon="external" loading={busy} className={className} onClick={(e) => { e.stopPropagation(); void open(); }}>
      {label}
    </Button>
  );
}

// ---------- Chọn batch ----------
export function BatchPicker({ batches, value, onChange }: { batches: BatchSummary[]; value: number; onChange: (id: number) => void }) {
  return (
    <label className="relative flex items-center">
      <span className="sr-only">Chọn batch</span>
      <select className={`${inputClass} min-w-52 appearance-none py-2 pr-9`} value={value} onChange={(e) => onChange(Number(e.target.value))}>
        {batches.map((b) => (
          <option key={b.id} value={b.id}>
            Batch: {b.name}
          </option>
        ))}
      </select>
      <Icon name="chevron" className="pointer-events-none absolute right-3 text-ink-2" />
    </label>
  );
}

/** Ảnh/overlay không tải được (404): DB cloud dùng chung chỉ lưu ĐƯỜNG DẪN, file nằm trong data/ của máy đã tạo batch. */
export function MissingImage({ compact = false }: { compact?: boolean }) {
  return (
    <div className="absolute inset-0 flex flex-col items-center justify-center gap-1.5 px-4 text-center text-white/80">
      <Icon name="alert" size={compact ? 18 : 24} />
      <p className={compact ? "t-caption" : "t-label"}>Không có file ảnh trên máy này</p>
      {!compact && (
        <p className="max-w-md t-small text-white/60">
          Database dùng chung chỉ lưu đường dẫn; ảnh và overlay nằm trong thư mục data/ của máy đã tạo batch. Batch demo không có ảnh thật.
          Tạo batch mới trên máy này (tải ảnh lên) để xem ảnh và đẩy lên CVAT.
        </p>
      )}
    </div>
  );
}

/** Gốc CVAT của link task: "https://cvat.edufun.ai/tasks/12" → "https://cvat.edufun.ai". */
export const taskServer = (url: string) => url.split("/tasks/")[0];

/** Task của batch nằm trên CVAT khác CVAT đang nối (vd batch demo seed trỏ cvat.edufun.ai, bạn nối local). */
export function OtherCvatNotice({ taskUrls, connected }: { taskUrls: string[]; connected: string | null | undefined }) {
  const others = [...new Set(taskUrls.map(taskServer))].filter((s) => s !== connected);
  if (!others.length) return null;
  return (
    <p className="rounded-lg bg-yellow-soft px-4 py-3 t-label text-yellow-ink">
      Task của batch này nằm trên <span className="t-code">{others.join(", ")}</span>
      {connected ? (
        <>
          , còn bạn đang nối <span className="t-code">{connected}</span>
        </>
      ) : null}
      . Nút "Mở" dẫn tới CVAT cũ. Batch demo (tạo bằng dev_db --seed) có id task giả, không mở được. Muốn làm trên CVAT đang nối: tạo batch mới trên
      máy chạy Backend rồi bấm Đẩy lên CVAT.
    </p>
  );
}
