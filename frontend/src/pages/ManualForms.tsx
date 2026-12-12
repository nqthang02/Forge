// Đường "Làm tay" khi CVAT/mạng lỗi (FR-B06, FR-B08): nhập id task đã tạo tay · tải file export + log từng task.
import { useState, type FormEvent } from "react";
import * as m from "motion/react-m";
import { useManualTasks, useUploadResults } from "../api/hooks";
import type { BatchDetail, Kind } from "../api/types";
import { useErrorToast, useToast } from "../components/Toast";
import { Button, inputClass } from "../components/ui";
import { KIND_LABEL } from "../labels";
import { DUR, EASE_OUT } from "../lib/motion";

const box = "mt-5 flex flex-col gap-3 rounded-[10px] border border-dashed border-line-strong bg-sunken p-4";

export function ManualTasksForm({ batch, kinds }: { batch: BatchDetail; kinds: Kind[] }) {
  const save = useManualTasks(batch.id);
  const toast = useToast();
  const showError = useErrorToast();
  const [ids, setIds] = useState<Partial<Record<Kind, string>>>({});

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const items = kinds.filter((k) => ids[k]).map((k) => ({ kind: k, cvat_task_id: Number(ids[k]) }));
    save.mutate(items, {
      onSuccess: (r) => toast({ tone: "ok", text: r.status === "in_cvat" ? "Đã nhận đủ task, batch sang bước sửa" : "Đã lưu, còn thiếu task" }),
      onError: showError,
    });
  };

  return (
    <m.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: DUR.base, ease: EASE_OUT }}
    >
      <form onSubmit={submit} className={box}>
        <p className="t-label">Nhập id task đã tạo tay trên CVAT (tài khoản đã nối). Có thể gửi từng phần.</p>
        <div className="grid grid-cols-2 gap-3">
          {kinds.map((k) => (
            <label key={k} className="flex items-center gap-3">
              <span className="w-36 t-small text-ink-2">{KIND_LABEL[k]}</span>
              <input
                className={`${inputClass} py-1.5 font-mono`}
                type="number"
                min={1}
                placeholder="task id"
                value={ids[k] ?? ""}
                onChange={(e) => setIds({ ...ids, [k]: e.target.value })}
              />
            </label>
          ))}
        </div>
        <Button type="submit" className="self-end" loading={save.isPending} disabled={!kinds.some((k) => ids[k])}>
          Lưu task
        </Button>
      </form>
    </m.div>
  );
}

export function ManualUploadForm({ batchId, kinds }: { batchId: number; kinds: Kind[] }) {
  const [uploaded, setUploaded] = useState<Kind[]>([]);
  return (
    <m.div
      className={box}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: DUR.base, ease: EASE_OUT }}
    >
      <p className="t-label">
        Tải file của từng task: <code>annotations</code> = export COCO 1.0 (.json), <code>events</code> = log sự kiện (.json / .jsonl / .csv). Đủ
        mọi task thì batch chuyển sang "Đã lấy kết quả".
      </p>
      {kinds.map((k) => (
        <UploadRow key={k} batchId={batchId} kind={k} done={uploaded.includes(k)} onDone={setUploaded} />
      ))}
    </m.div>
  );
}

function UploadRow({ batchId, kind, done, onDone }: { batchId: number; kind: Kind; done: boolean; onDone: (kinds: Kind[]) => void }) {
  const upload = useUploadResults(batchId);
  const showError = useErrorToast();
  const [files, setFiles] = useState<{ annotations?: File; events?: File }>({});

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!files.annotations || !files.events) return;
    const form = new FormData();
    form.set("kind", kind);
    form.set("annotations", files.annotations);
    form.set("events", files.events);
    upload.mutate(form, { onSuccess: (r) => onDone(r.uploaded_kinds), onError: showError });
  };

  const fileInput = (key: "annotations" | "events", accept: string) => (
    <label className="flex min-w-0 flex-1 flex-col gap-0.5">
      <span className="t-caption text-ink-3">{key}</span>
      <input
        type="file"
        accept={accept}
        className="t-small file:mr-2 file:rounded-md file:border file:border-line-strong file:bg-surface file:px-2 file:py-1 file:text-ink"
        onChange={(e) => setFiles({ ...files, [key]: e.target.files?.[0] })}
      />
    </label>
  );

  return (
    <form onSubmit={submit} className="flex items-center gap-3">
      <span className="w-36 shrink-0 t-small text-ink-2">{KIND_LABEL[kind]}</span>
      {fileInput("annotations", ".json")}
      {fileInput("events", ".json,.jsonl,.csv")}
      <Button type="submit" icon={done ? "check" : "upload"} loading={upload.isPending} disabled={!files.annotations || !files.events}>
        {done ? "Đã tải" : "Tải lên"}
      </Button>
    </form>
  );
}
