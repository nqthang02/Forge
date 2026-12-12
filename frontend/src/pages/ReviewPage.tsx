// Phân loại (Cổng C) (FR-F06, UX-08, UX-10): 3 tab Đỏ/Vàng/Xanh + tab mẫu duyệt Cổng D, lọc ảnh có sửa, lazy loading + skeleton.
import { useRef, useState, type CSSProperties } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AnimatePresence } from "motion/react";
import * as m from "motion/react-m";
import { PAGE_SIZE, useBatch, useBatchGates, useImages, useMe, useOverlaySrc } from "../api/hooks";
import { RISKS, type BatchDetail, type ImageItem, type Risk } from "../api/types";
import { BatchPicker, MissingImage, OpenCvatButton, RiskChip, taskServer } from "../components/domain";
import { InfoTip } from "../components/InfoTip";
import { Page } from "../components/Layout";
import { Stagger } from "../components/motion";
import { Pagination } from "../components/Pagination";
import { EmptyPanel, QueryState } from "../components/StatePanel";
import { ButtonLink, Chip, Meter, Skeleton, SkeletonCard, SkeletonGrid, SkeletonPage, TONE_BG } from "../components/ui";
import { QC_REASON, RISK_HINT, RISK_LABEL, reached } from "../labels";
import { fmtNum } from "../lib/format";
import { DUR, EASE_OUT } from "../lib/motion";
import { useSelectedBatch } from "../lib/useSelectedBatch";

type Tab = Risk | "sample";

export function ReviewPage() {
  const { query, eligible, selected, select } = useSelectedBatch("ai_done");
  const batch = useBatch(selected?.id);
  return (
    <QueryState query={query} skeleton={<SkeletonPage />} errorCrumbs={[{ label: "Phân loại (Cổng C)" }]}>
      {() =>
        !selected ? (
          <Page crumbs={[{ label: "Phân loại (Cổng C)" }]} title="Phân loại (Cổng C)" helpAnchor="cong-c">
            <EmptyPanel
              title="Chưa có batch nào chạy AI xong"
              text="Tạo batch và bấm Chạy AI; khi xong, ảnh được chia Đỏ / Vàng / Xanh ở đây."
              action={<ButtonLink variant="primary" icon="arrow-right" to="/batches">Tới trang Batch</ButtonLink>}
            />
          </Page>
        ) : (
          <Page
            crumbs={[{ label: selected.name, to: `/batches/${selected.id}` }, { label: "Phân loại (Cổng C)" }]}
            title="Phân loại (Cổng C)"
            helpAnchor="cong-c"
            subtitle={`${selected.name} · ${selected.image_count} ảnh · sửa Đỏ trước, rồi tới Vàng`}
            actions={
              <>
                <BatchPicker batches={eligible} value={selected.id} onChange={select} />
                <RedTaskButton batch={batch.data} />
              </>
            }
          >
            {batch.data ? <ReviewBoard key={selected.id} batch={batch.data} /> : <SkeletonCard rows={4} />}
          </Page>
        )
      }
    </QueryState>
  );
}

/** Mở cả task Đỏ trên CVAT (nếu batch đã lên CVAT). */
function RedTaskButton({ batch }: { batch?: BatchDetail }) {
  const connected = useMe().data?.cvat.url;
  const task = batch?.cvat_tasks.find((t) => t.kind === "pilot_red");
  if (!task) return null;
  const server = taskServer(task.url);
  const other = server !== connected;
  return (
    <a
      href={task.url}
      target="_blank"
      rel="noopener noreferrer"
      title={other ? `Task nằm trên ${server}, khác CVAT bạn đang nối (${connected ?? "chưa nối"})` : task.url}
      className={`inline-flex items-center gap-[7px] rounded-lg px-3.5 py-2 t-body font-medium ${other ? "bg-yellow-soft text-yellow-ink" : "bg-accent text-on-accent"}`}
    >
      {other ? `Mở task Đỏ trên ${server.replace(/^https?:\/\//, "")} ↗` : "Mở task Đỏ trong CVAT ↗"}
    </a>
  );
}

function ReviewBoard({ batch }: { batch: BatchDetail }) {
  const [params, setParams] = useSearchParams();
  const raw = params.get("tab");
  const tab: Tab = raw === "sample" || RISKS.includes(raw as Risk) ? (raw as Tab) : "red";
  const [onlyChanged, setOnlyChanged] = useState(false);
  const [page, setPage] = useState(1);
  const gridTop = useRef<HTMLDivElement>(null);

  const gates = useBatchGates(batch.id, batch.status).data?.gates;
  const redBelow = gates?.C.thresholds.red_below;
  const greenFrom = gates?.C.thresholds.green_from;

  const total = RISKS.reduce((s, r) => s + batch.risk_counts[r], 0);
  // Mẫu duyệt chỉ có ở nhánh Pilot (batch thí nghiệm: nửa Baseline vẽ tay, không duyệt mẫu).
  const pilotRed = (batch.risk_counts_pilot ?? batch.risk_counts).red;
  const sampleCount = pilotRed + batch.sample_counts.yellow + batch.sample_counts.green;
  const filter = {
    ...(tab === "sample" ? { sample: true } : { risk: tab }),
    ...(batch.status === "measured" && onlyChanged ? { changed: true } : {}),
    page,
  };
  const images = useImages(batch.id, filter, true);

  const choose = (next: Tab) => {
    setPage(1);
    setParams({ batch: String(batch.id), tab: next });
  };

  return (
    <>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-[repeat(3,minmax(0,1fr))_220px]">
        {RISKS.map((r) => (
          <TabCard key={r} active={tab === r} tone={r} title={`${RISK_LABEL[r]} · ${RISK_HINT[r]}`} count={batch.risk_counts[r]} share={total ? batch.risk_counts[r] / total : 0} onClick={() => choose(r)} />
        ))}
        <TabCard active={tab === "sample"} tone="accent" title="Mẫu duyệt Cổng D" count={sampleCount} share={total ? sampleCount / total : 0} onClick={() => choose("sample")} />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="t-small text-ink-3">
          {tab === "sample" ? "Ảnh người duyệt phải xem lần cuối (Đỏ 100%, Vàng 20%, Xanh 5%)" : `Ảnh ${RISK_LABEL[tab]}`} · sắp điểm QC thấp → cao
          {redBelow !== undefined && greenFrom !== undefined && (
            <> · ngưỡng Đỏ &lt; {redBelow.toFixed(2)}, Xanh ≥ {greenFrom.toFixed(2)}</>
          )}
        </p>
        {batch.status === "measured" && (
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 t-label text-ink hover:border-line-strong">
            <input
              type="checkbox"
              checked={onlyChanged}
              onChange={(e) => {
                setPage(1);
                setOnlyChanged(e.target.checked);
              }}
              className="accent-accent"
            />
            Chỉ ảnh có sửa
          </label>
        )}
      </div>

      <div ref={gridTop} aria-hidden className="-mt-3 scroll-mt-24" />
      {images.isPending ? (
        <SkeletonGrid count={6} />
      ) : (
        <QueryState query={images}>
          {(data) =>
            data.items.length === 0 ? (
              <EmptyPanel title="Không có ảnh trong nhóm này" />
            ) : (
              <>
                <AnimatePresence mode="wait" initial={false}>
                  <m.div
                    key={`${tab}-${onlyChanged}`}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: images.isPlaceholderData ? 0.6 : 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: DUR.fast, ease: EASE_OUT }}
                  >
                    <Stagger className="grid grid-cols-[repeat(auto-fill,minmax(240px,1fr))] gap-4">
                      {data.items.map((img) => (
                        <ImageTile
                          key={img.id}
                          image={img}
                          inCvat={reached(batch.status, "in_cvat")}
                          context={`tab=${tab}${batch.status === "measured" && onlyChanged ? "&changed=1" : ""}`}
                          redBelow={redBelow}
                          greenFrom={greenFrom}
                        />
                      ))}
                    </Stagger>
                  </m.div>
                </AnimatePresence>
                <Pagination page={data.page} pages={Math.max(1, Math.ceil(data.total / PAGE_SIZE))} total={data.total} perPage={PAGE_SIZE} onPage={setPage} unit="ảnh" scrollTo={gridTop} />
              </>
            )
          }
        </QueryState>
      )}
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
    <button type="button" onClick={onClick} className={`card-hover flex flex-col gap-2 rounded-xl border px-4 py-3 text-left ${active ? ring[tone] : "border-line bg-surface hover:border-line-strong"}`}>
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

function ImageTile({
  image,
  inCvat,
  context,
  redBelow,
  greenFrom,
  style,
}: {
  image: ImageItem;
  inCvat: boolean;
  /** Nhóm đang xem (tab + lọc) để Chi tiết ảnh có nút ‹ › trong đúng nhóm này. */
  context?: string;
  redBelow?: number;
  greenFrom?: number;
  style?: CSSProperties;
}) {
  const src = useOverlaySrc(image.overlay_url);
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  return (
    <article style={style} className="anim-fade-up card-hover glass group overflow-hidden rounded-2xl">
      <Link to={`/review/images/${image.id}${context ? `?${context}` : ""}`} className="block">
        <div className="relative aspect-video overflow-hidden bg-toast">
          {!loaded && !failed && <Skeleton className="absolute inset-0 rounded-none" />}
          {failed && <MissingImage compact />}
          <img
            src={src}
            alt={image.file_name}
            loading="lazy"
            decoding="async"
            onLoad={() => setLoaded(true)}
            onError={() => setFailed(true)}
            className={`size-full object-cover transition-all duration-300 group-hover:scale-[1.03] ${loaded ? "opacity-100" : "opacity-0"}`}
          />
          <span className="absolute left-2.5 top-2.5">
            <RiskChip risk={image.risk} />
          </span>
          <span className="absolute right-2.5 top-2.5 rounded-md bg-black/60 px-2 py-0.5 t-caption text-white">{image.object_count} vật thể</span>
        </div>
        <div className="flex flex-col gap-2 px-3.5 pt-3">
          <p className="truncate t-code text-ink-2">{image.file_name}</p>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1 t-small text-ink-3">
              QC <InfoTip term="qc_score" />
            </span>
            <Meter tone={image.risk} value={image.qc_score} redBelow={redBelow} greenFrom={greenFrom} className="flex-1" />
            <span className="t-code">{fmtNum(image.qc_score)}</span>
          </div>
          <p className="min-h-4 truncate t-small text-ink-3">{image.reasons.map((r) => QC_REASON[r] ?? r).join(" · ") || "Không có cờ"}</p>
        </div>
      </Link>
      <div className="flex items-center gap-2 px-3.5 pb-3 pt-2">
        <span className="inline-flex items-center gap-1">
          {image.branch === "baseline" ? (
            <Chip tone="neutral">Baseline · vẽ tay</Chip>
          ) : (
            <>
              {image.in_review_sample ? <Chip tone="accent">Mẫu duyệt</Chip> : <Chip tone="neutral">Tự nhận</Chip>}
              <InfoTip term={image.in_review_sample ? "review_sample" : "auto_accept"} />
            </>
          )}
        </span>
        {image.changed === true && <Chip tone="yellow" dot={false}>Có sửa</Chip>}
        {image.night && <span className="t-small text-ink-3">đêm</span>}
        <span className="flex-1" />
        {inCvat && <OpenCvatButton imageId={image.id} className="px-2.5 py-1" />}
      </div>
    </article>
  );
}

