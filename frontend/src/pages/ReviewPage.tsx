// Phân loại QC (FR-F06): 3 tab Đỏ/Vàng/Xanh + tab mẫu duyệt Cổng D, lưới overlay 24 ảnh/trang, sắp điểm QC thấp → cao.
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { PAGE_SIZE, useBatch, useImages, useOverlaySrc } from "../api/hooks";
import { RISKS, type BatchDetail, type ImageItem, type Risk } from "../api/types";
import { BatchPicker, OpenCvatButton, RiskChip } from "../components/domain";
import { Page } from "../components/Layout";
import { EmptyPanel, LoadingPanel, QueryState } from "../components/StatePanel";
import { Button, ButtonLink, Chip, Meter, TONE_BG } from "../components/ui";
import { QC_REASON, RISK_HINT, RISK_LABEL, reached } from "../labels";
import { fmtNum } from "../lib/format";
import { useSelectedBatch } from "../lib/useSelectedBatch";

type Tab = Risk | "sample";

export function ReviewPage() {
  const { query, eligible, selected, select } = useSelectedBatch("ai_done");
  const batch = useBatch(selected?.id);
  return (
    <QueryState query={query}>
      {() =>
        !selected ? (
          <Page crumbs={[{ label: "Phân loại QC" }]} title="Phân loại QC">
            <EmptyPanel
              title="Chưa có batch nào chạy AI xong"
              text="Tạo batch và bấm Chạy AI; khi xong, ảnh được chia Đỏ / Vàng / Xanh ở đây."
              action={<ButtonLink variant="primary" icon="arrow-right" to="/batches">Tới trang Batch</ButtonLink>}
            />
          </Page>
        ) : (
          <Page
            crumbs={[{ label: selected.name, to: `/batches/${selected.id}` }, { label: "Phân loại QC" }]}
            title="Phân loại QC"
            subtitle={`${selected.name} · ${selected.image_count} ảnh · sửa Đỏ trước, rồi tới Vàng`}
            actions={
              <>
                <BatchPicker batches={eligible} value={selected.id} onChange={select} />
                <RedTaskButton batch={batch.data} />
              </>
            }
          >
            {batch.data ? <ReviewBoard key={selected.id} batch={batch.data} /> : <LoadingPanel />}
          </Page>
        )
      }
    </QueryState>
  );
}

/** Mở cả task Đỏ trên CVAT (nếu batch đã lên CVAT). */
function RedTaskButton({ batch }: { batch?: BatchDetail }) {
  const task = batch?.cvat_tasks.find((t) => t.kind === "pilot_red");
  if (!task) return null;
  return (
    <a href={task.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-[7px] rounded-lg bg-accent px-3.5 py-2 t-body font-medium text-on-accent">
      Mở task Đỏ trong CVAT ↗
    </a>
  );
}

function ReviewBoard({ batch }: { batch: BatchDetail }) {
  const [params, setParams] = useSearchParams();
  const raw = params.get("tab");
  const tab: Tab = raw === "sample" || RISKS.includes(raw as Risk) ? (raw as Tab) : "red";
  const [page, setPage] = useState(1);

  const total = RISKS.reduce((s, r) => s + batch.risk_counts[r], 0);
  const sampleCount = batch.risk_counts.red + batch.sample_counts.yellow + batch.sample_counts.green;
  const filter = tab === "sample" ? { sample: true, page } : { risk: tab, page };
  const images = useImages(batch.id, filter, true);

  const choose = (next: Tab) => {
    setPage(1);
    setParams({ batch: String(batch.id), tab: next });
  };

  return (
    <>
      <div className="grid grid-cols-[repeat(3,minmax(0,1fr))_220px] gap-3">
        {RISKS.map((r) => (
          <TabCard key={r} active={tab === r} tone={r} title={`${RISK_LABEL[r]} · ${RISK_HINT[r]}`} count={batch.risk_counts[r]} share={total ? batch.risk_counts[r] / total : 0} onClick={() => choose(r)} />
        ))}
        <TabCard active={tab === "sample"} tone="accent" title="Mẫu duyệt Cổng D" count={sampleCount} share={total ? sampleCount / total : 0} onClick={() => choose("sample")} />
      </div>

      <p className="t-small text-ink-3">
        {tab === "sample" ? "Ảnh người duyệt phải xem lần cuối (Đỏ 100%, Vàng 20%, Xanh 5%)" : `Ảnh ${RISK_LABEL[tab]}`} · sắp điểm QC thấp → cao (đáng ngờ trước)
      </p>

      <QueryState query={images}>
        {(data) =>
          data.items.length === 0 ? (
            <EmptyPanel title="Không có ảnh trong nhóm này" />
          ) : (
            <>
              <div className={`grid grid-cols-[repeat(auto-fill,minmax(240px,1fr))] gap-4 transition-opacity ${images.isPlaceholderData ? "opacity-60" : ""}`}>
                {data.items.map((img) => (
                  <ImageTile key={img.id} image={img} inCvat={reached(batch.status, "in_cvat")} />
                ))}
              </div>
              <Pager page={data.page} pages={Math.ceil(data.total / PAGE_SIZE)} total={data.total} onPage={setPage} />
            </>
          )
        }
      </QueryState>
    </>
  );
}

function TabCard({ active, tone, title, count, share, onClick }: { active: boolean; tone: Risk | "accent"; title: string; count: number; share: number; onClick: () => void }) {
  const ring: Record<Risk | "accent", string> = {
    red: "border-red bg-red-soft",
    yellow: "border-yellow bg-yellow-soft",
    green: "border-green bg-green-soft",
    accent: "border-accent bg-accent-soft",
  };
  return (
    <button type="button" onClick={onClick} className={`flex flex-col gap-2 rounded-xl border px-4 py-3 text-left transition ${active ? ring[tone] : "border-line bg-surface hover:border-line-strong"}`}>
      <span className="flex items-center gap-2 t-label">
        <span className={`size-1.5 rounded-full ${TONE_BG[tone]}`} />
        <span className="flex-1">{title}</span>
        <span className="t-small text-ink-3">{Math.round(share * 100)}%</span>
      </span>
      <span className="t-title">{count}</span>
      <Meter tone={tone} value={share} className="h-1 bg-transparent" />
    </button>
  );
}

function ImageTile({ image, inCvat }: { image: ImageItem; inCvat: boolean }) {
  const src = useOverlaySrc(image.overlay_url);
  return (
    <article className="group overflow-hidden rounded-xl border border-line bg-surface transition hover:border-line-strong hover:shadow-md">
      <Link to={`/review/images/${image.id}`} className="block">
        <div className="relative aspect-video bg-[#151b2b]">
          <img src={src} alt={image.file_name} loading="lazy" decoding="async" className="size-full object-cover" />
          <span className="absolute left-2.5 top-2.5">
            <RiskChip risk={image.risk} />
          </span>
          <span className="absolute right-2.5 top-2.5 rounded-md bg-black/60 px-2 py-0.5 t-caption text-white">{image.object_count} vật thể</span>
        </div>
        <div className="flex flex-col gap-2 px-3.5 pt-3">
          <p className="truncate t-code text-ink-2">{image.file_name}</p>
          <div className="flex items-center gap-2">
            <span className="t-small text-ink-3">QC</span>
            <Meter tone={image.risk} value={image.qc_score} className="flex-1" />
            <span className="t-code">{fmtNum(image.qc_score)}</span>
          </div>
          <p className="min-h-4 truncate t-small text-ink-3">{image.reasons.map((r) => QC_REASON[r] ?? r).join(" · ") || "Không có cờ"}</p>
        </div>
      </Link>
      <div className="flex items-center gap-2 px-3.5 pb-3 pt-2">
        {image.in_review_sample ? <Chip tone="accent">Mẫu duyệt</Chip> : <Chip tone="neutral">Tự nhận</Chip>}
        {image.night && <span className="t-small text-ink-3">đêm</span>}
        <span className="flex-1" />
        {inCvat && <OpenCvatButton imageId={image.id} className="px-2.5 py-1" />}
      </div>
    </article>
  );
}

function Pager({ page, pages, total, onPage }: { page: number; pages: number; total: number; onPage: (p: number) => void }) {
  return (
    <div className="flex items-center gap-2">
      <p className="flex-1 t-small text-ink-3">
        Trang {page}/{pages} · {total} ảnh
      </p>
      <Button disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Trước
      </Button>
      <Button disabled={page >= pages} onClick={() => onPage(page + 1)}>
        Sau
      </Button>
    </div>
  );
}
