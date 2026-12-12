// Khung "Tạo batch mới" (FR-F03): nguồn ảnh = tập split | tải ảnh lên | thư mục trên server.
// Backend chạy Cổng A ngay trong request → hiện số hợp lệ / bị loại và lý do.
import { useEffect, useRef, useState, type FormEvent } from "react";
import { AnimatePresence } from "motion/react";
import * as m from "motion/react-m";
import { useCreateBatch, useInvalidImages } from "../api/hooks";
import { SPLITS, type BatchDetail, type Half, type Split } from "../api/types";
import { Icon } from "../components/Icon";
import { Pagination, usePaged } from "../components/Pagination";
import { Button, ButtonLink, Card, Field, FormError, Segmented, inputClass } from "../components/ui";
import { INVALID_REASON, SPLIT_LABEL } from "../labels";
import { fmtInt, fmtNum } from "../lib/format";
import { DUR, EASE_OUT } from "../lib/motion";

type Source = "split" | "upload" | "dir";

// Giới hạn tải lên của Backend (SEC-09).
const MAX_FILES = 200;
const MAX_MB = 15;

function checkFiles(files: File[]): string | null {
  if (files.length === 0) return "Chọn ít nhất một ảnh";
  if (files.length > MAX_FILES) return `Tối đa ${MAX_FILES} ảnh mỗi lần`;
  const big = files.find((f) => f.size > MAX_MB * 1024 * 1024);
  if (big) return `Ảnh ${big.name} quá ${MAX_MB} MB`;
  const names = new Set<string>();
  for (const f of files) {
    if (names.has(f.name)) return `Trùng tên ảnh ${f.name}`;
    names.add(f.name);
  }
  return null;
}

const fmtMB = (bytes: number) => fmtNum(bytes / 1024 / 1024, 1);

/** Thanh tiến trình tải ảnh lên: % + số ảnh đã gửi + MB; xong phần gửi thì chuyển sang "Đang kiểm tra (Cổng A)". */
function UploadProgressPanel({ files, loaded, total }: { files: File[]; loaded: number; total: number }) {
  const pct = total > 0 ? Math.min(100, Math.round((loaded / total) * 100)) : 0;
  const sent = loaded >= total && total > 0;
  // Ước lượng số ảnh đã gửi xong theo thứ tự trong FormData (cộng dồn dung lượng).
  let acc = 0;
  let done = 0;
  for (const f of files) {
    acc += f.size;
    if (acc <= loaded) done++;
    else break;
  }
  const current = files[Math.min(done, files.length - 1)];
  return (
    <div role="status" aria-live="polite" className="anim-fade-up flex flex-col gap-2.5 rounded-md border border-accent/40 bg-accent-soft/60 px-3.5 py-3">
      <div className="flex items-center gap-2.5">
        <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-brand">
          <Icon name={sent ? "refresh" : "upload"} size={15} className={sent ? "animate-spin motion-reduce:animate-none" : "upload-bob"} />
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="t-label text-ink">{sent ? "Đang kiểm tra ảnh (Cổng A)…" : `Đang tải lên… ${pct}%`}</span>
          <span className="truncate t-small text-ink-2">
            {sent
              ? `Đã gửi đủ ${fmtInt(files.length)} ảnh · máy chủ đang kiểm tra định dạng, kích thước`
              : `${fmtInt(done)}/${fmtInt(files.length)} ảnh · ${fmtMB(loaded)}/${fmtMB(total)} MB${current ? ` · ${current.name}` : ""}`}
          </span>
        </span>
        {!sent && <span className="t-label tabular-nums text-accent-ink">{pct}%</span>}
      </div>
      <div
        className="relative h-2 overflow-hidden rounded-full bg-surface-2"
        role="progressbar"
        aria-label="Tiến trình tải ảnh lên"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={sent ? undefined : pct}
      >
        {sent ? (
          <span className="progress-indeterminate absolute inset-y-0 rounded-full bg-brand" />
        ) : (
          <span
            className="progress-fill absolute inset-y-0 left-0 rounded-full bg-brand transition-[width] duration-200 ease-out"
            style={{ width: `${Math.max(pct, 2)}%` }}
          />
        )}
      </div>
    </div>
  );
}

export function CreateBatchPanel({ onClose }: { onClose: () => void }) {
  const create = useCreateBatch();
  const [source, setSource] = useState<Source>("split");
  const [name, setName] = useState("");
  const [split, setSplit] = useState<Split>("experiment");
  const [dir, setDir] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [baseline, setBaseline] = useState(true);
  const [half, setHalf] = useState<Half>("H1");
  const [localError, setLocalError] = useState<string | null>(null);
  const [progress, setProgress] = useState<{ loaded: number; total: number } | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  useEffect(() => () => abortRef.current?.abort(), []);
  const busy = create.isPending;
  const uploading = busy && source === "upload";

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const experiment = { baseline, baseline_half: half };
    if (source === "upload") {
      const problem = checkFiles(files);
      setLocalError(problem);
      if (problem) return;
      const form = new FormData();
      form.set("name", name.trim());
      files.forEach((f) => form.append("files", f));
      form.set("baseline", String(baseline));
      form.set("baseline_half", half);
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      const total = files.reduce((s, f) => s + f.size, 0);
      setProgress({ loaded: 0, total });
      create.mutate(
        { form, signal: ctrl.signal, onUploadProgress: (p) => setProgress({ loaded: p.loaded, total: p.total }) },
        { onSettled: () => setProgress(null) },
      );
    } else if (source === "split") {
      create.mutate({ name: name.trim(), split, ...experiment });
    } else {
      create.mutate({ name: name.trim(), image_dir: dir.trim(), ...experiment });
    }
  };

  return (
    <m.div
      initial={{ opacity: 0, height: 0 }}
      animate={{ opacity: 1, height: "auto" }}
      exit={{ opacity: 0, height: 0 }}
      transition={{ duration: DUR.base, ease: EASE_OUT }}
      className="shrink-0 overflow-hidden"
    >
      {create.data ? (
        <CreatedResult batch={create.data} onAgain={() => create.reset()} />
      ) : (
        <Card className="w-[420px] shrink-0">
          <form onSubmit={submit} className="flex flex-col gap-4" aria-busy={busy || undefined}>
            <fieldset disabled={busy} className="contents">
            <div>
              <h2 className="t-title">Tạo batch mới</h2>
              <p className="t-small text-ink-2">Ảnh được kiểm tra (Cổng A) ngay khi tạo</p>
            </div>

            <Field label="Tên batch">
              <input className={inputClass} required maxLength={100} placeholder="vd. lo-12-08" value={name} onChange={(e) => setName(e.target.value)} />
            </Field>

            <div className="flex flex-col gap-1.5">
              <span className="t-label">Nguồn ảnh</span>
              <Segmented<Source>
                value={source}
                onChange={setSource}
                options={[
                  { value: "split", label: "Tập BDD100K" },
                  { value: "upload", label: "Tải ảnh lên" },
                  { value: "dir", label: "Thư mục server" },
                ]}
              />
            </div>

            {source === "split" && (
              <Field label="Tập dữ liệu (split)">
                <select
                  className={inputClass}
                  value={split}
                  onChange={(e) => {
                    const next = e.target.value as Split;
                    setSplit(next);
                    setBaseline(next === "experiment");
                  }}
                >
                  {SPLITS.map((s) => (
                    <option key={s} value={s}>
                      {SPLIT_LABEL[s]}
                    </option>
                  ))}
                </select>
              </Field>
            )}

            {source === "upload" && (
              <label className="flex cursor-pointer items-center gap-3 rounded-md border-[1.5px] border-dashed border-accent bg-accent-soft px-3.5 py-3">
                <span className="grid size-9 place-items-center rounded-lg bg-surface text-accent">
                  <Icon name="upload" />
                </span>
                <span className="flex flex-col">
                  <span className="t-body font-medium">{files.length ? `${files.length} ảnh đã chọn` : "Chọn ảnh từ máy"}</span>
                  <span className="t-small text-ink-2">JPG/PNG · tối đa {MAX_FILES} ảnh, {MAX_MB} MB/ảnh</span>
                </span>
                <input
                  type="file"
                  multiple
                  accept=".jpg,.jpeg,.png"
                  className="sr-only"
                  onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
                />
              </label>
            )}

            {source === "dir" && (
              <Field label="Thư mục ảnh" hint="Tên thư mục con trong data/import/ trên server (M26_IMPORT_ROOT)">
                <input className={`${inputClass} font-mono`} required placeholder="lo-12-08" value={dir} onChange={(e) => setDir(e.target.value)} />
              </Field>
            )}

            <div className="flex flex-col gap-2.5 rounded-md border border-line bg-sunken p-3">
              <label className="flex items-center gap-2 t-label">
                <input type="checkbox" className="size-4 accent-[var(--accent)]" checked={baseline} onChange={(e) => setBaseline(e.target.checked)} />
                Batch thí nghiệm (có Baseline)
              </label>
              <AnimatePresence initial={false}>
                {baseline && (
                  <m.div
                    key="baseline-half"
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: "auto" }}
                    exit={{ opacity: 0, height: 0 }}
                    transition={{ duration: DUR.base, ease: EASE_OUT }}
                    className="overflow-hidden"
                  >
                    <div className="flex items-center gap-3">
                      <span className="t-small text-ink-2">Nửa làm Baseline (vẽ tay)</span>
                      <div className="w-32">
                        <Segmented<Half> value={half} onChange={setHalf} options={[{ value: "H1", label: "H1" }, { value: "H2", label: "H2" }]} />
                      </div>
                    </div>
                  </m.div>
                )}
              </AnimatePresence>
              <p className="t-small text-ink-3">
                Nửa Baseline vào task <code>baseline</code>, nửa còn lại vào task Pilot. Batch thường chỉ chạy Pilot.
              </p>
            </div>

            </fieldset>

            {uploading && progress && <UploadProgressPanel files={files} loaded={progress.loaded} total={progress.total} />}

            <FormError error={localError ? new Error(localError) : create.error} />

            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={uploading ? () => abortRef.current?.abort() : onClose}>
                {uploading ? "Hủy tải lên" : "Hủy"}
              </Button>
              <Button type="submit" variant="primary" loading={busy}>
                {!busy
                  ? "Tạo batch & kiểm tra"
                  : uploading && progress && progress.loaded < progress.total
                    ? "Đang tải lên…"
                    : "Đang kiểm tra…"}
              </Button>
            </div>
          </form>
        </Card>
      )}
    </m.div>
  );
}

function CreatedResult({ batch, onAgain }: { batch: BatchDetail; onAgain: () => void }) {
  const invalid = useInvalidImages(batch.id, batch.invalid_count > 0);
  const total = batch.image_count + batch.invalid_count;
  return (
    <Card className="w-[420px] shrink-0" title={`Đã tạo ${batch.name}`}>
      <div className="flex flex-col gap-3 rounded-md border border-line bg-sunken p-3">
        <div className="flex items-center justify-between">
          <span className="t-label">Kiểm tra ảnh</span>
          <span className="t-small text-ink-2">
            {fmtInt(batch.image_count)} hợp lệ · {fmtInt(batch.invalid_count)} bị loại
          </span>
        </div>
        <div className="flex h-1.5 gap-0.5">
          <span className="rounded-[2px] bg-green" style={{ flexGrow: batch.image_count }} />
          {batch.invalid_count > 0 && <span className="rounded-[2px] bg-red" style={{ flexGrow: batch.invalid_count }} />}
        </div>
        <InvalidLines items={invalid.data ?? []} />
        {total === 0 && <p className="t-small text-ink-3">Không có ảnh nào.</p>}
      </div>
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="ghost" onClick={onAgain}>
          Tạo batch khác
        </Button>
        <ButtonLink variant="primary" icon="arrow-right" to={`/batches/${batch.id}`}>
          Mở batch
        </ButtonLink>
      </div>
    </Card>
  );
}

function InvalidLines({ items }: { items: { file_name: string; reason: string }[] }) {
  const paged = usePaged(items, 6);
  return (
    <>
      {paged.items.map((img) => (
        <p key={img.file_name} className="truncate t-code text-red-ink" title={img.file_name}>
          {img.file_name} — {INVALID_REASON[img.reason] ?? img.reason}
        </p>
      ))}
      <Pagination page={paged.page} pages={paged.pages} total={paged.total} perPage={paged.perPage} onPage={paged.setPage} unit="ảnh" />
    </>
  );
}
