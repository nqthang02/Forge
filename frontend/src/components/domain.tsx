// Thành phần nghiệp vụ dùng lại giữa các trang: chip trạng thái, phân bổ rủi ro, thanh 6 bước, nút mở CVAT, chọn batch.
import { useState } from "react";
import { fetchCvatUrl } from "../api/hooks";
import { RISKS, type BatchDetail, type BatchSummary, type Branch, type Risk, type RiskCounts, type Status } from "../api/types";
import { RISK_LABEL, STATUS_META } from "../labels";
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
    <div className="flex w-full max-w-[166px] gap-0.5" title={RISKS.map((r) => `${RISK_LABEL[r]} ${counts[r]}`).join(" · ")}>
      {RISKS.filter((r) => counts[r] > 0).map((r) => (
        <span key={r} className={`h-1.5 rounded-[2px] ${TONE_BG[r]}`} style={{ flexGrow: counts[r] }} />
      ))}
    </div>
  );
}

// ---------- Thanh 6 bước (SRS 4.2) ----------
export const STEPS = ["Kiểm tra ảnh", "Chạy AI", "Đẩy lên CVAT", "Sửa trên CVAT", "Lấy kết quả", "Đo chỉ số"] as const;

type StepState = "done" | "active" | "running" | "error" | "todo";

/** Bước hiện tại theo trạng thái batch; các bước trước đó coi là xong. */
const CURRENT_STEP: Record<Status, number> = {
  created: 0,
  validated: 1,
  ai_running: 1,
  failed: 1,
  ai_done: 2,
  in_cvat: 3,
  results_pulled: 5,
  measured: 6,
};

export function stepStates(status: Status): StepState[] {
  const current = CURRENT_STEP[status];
  return STEPS.map((_, i) => {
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

export function BatchStepper({ batch }: { batch: BatchDetail }) {
  const states = stepStates(batch.status);
  return (
    <ol className="grid grid-cols-6">
      {STEPS.map((label, i) => {
        const s = states[i];
        return (
          <li key={label} className="relative flex flex-col items-center gap-1 text-center">
            {i > 0 && (
              <span
                className={`absolute right-[calc(50%+28px)] top-4 h-0.5 w-[calc(100%-56px)] rounded ${
                  s === "todo" ? "bg-line" : states[i - 1] === "done" && s === "done" ? "bg-green" : "bg-accent"
                }`}
              />
            )}
            <span className={`mb-2 grid size-8 place-items-center rounded-full border-[1.5px] ${DOT[s]}`}>
              {s === "done" ? (
                <Icon name="check" size={16} />
              ) : s === "running" ? (
                <Icon name="refresh" size={16} className="animate-spin" />
              ) : s === "error" ? (
                <Icon name="alert" size={16} />
              ) : (
                <span className="size-1.5 rounded-full bg-current" />
              )}
            </span>
            <span className="t-body font-medium">{label}</span>
            <span className={`t-small ${NOTE[s]}`}>{stepNote(batch, i, s)}</span>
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
        {["Kiểm tra", "AI", "Đẩy", "Sửa", "Kết quả", "Đo"].map((s) => (
          <span key={s}>{s}</span>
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
