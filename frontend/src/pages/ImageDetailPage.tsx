// Chi tiết ảnh (FR-F07, UX-08, UX-10): overlay lớn có thanh độ đậm lớp tô, chỉ vật thể hai chiều (ảnh ↔ danh sách),
// danh sách vật thể gọn cuộn trong khung, thanh QC có vạch ngưỡng, khối AI vs nhãn cuối, InfoTip.
import { useEffect, useMemo, useRef, useState, type CSSProperties, type Dispatch, type MouseEvent as ReactMouseEvent, type SetStateAction } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import * as m from "motion/react-m";
import { useBatch, useBatchGates, useImage, useImageSequence, useOverlaySrc, usePrefetchImage } from "../api/hooks";
import { RISKS, type ImageAiFinal, type ImageDetail, type ImageObject, type Risk } from "../api/types";
import { MissingImage, OpenCvatButton, RiskChip } from "../components/domain";
import { InfoTip } from "../components/InfoTip";
import { Page } from "../components/Layout";
import { Reveal } from "../components/motion";
import { Icon } from "../components/Icon";
import { QueryState } from "../components/StatePanel";
import { Card, Chip, Meter, Skeleton, SkeletonPage } from "../components/ui";
import { RISK_LABEL, reached } from "../labels";
import { fmtNum } from "../lib/format";
import { DUR, EASE_OUT, prefersReducedMotion } from "../lib/motion";

/** Cài đặt lớp tô giữ nguyên khi bấm ‹ › sang ảnh khác. */
interface StageTools {
  maskOpacity: number;
  showBoxes: boolean;
  spotlight: boolean;
}
type ToolsState = [StageTools, Dispatch<SetStateAction<StageTools>>];

export function ImageDetailPage() {
  const query = useImage(Number(useParams().imageId));
  const tools = useState<StageTools>({ maskOpacity: 100, showBoxes: false, spotlight: true });
  return (
    <QueryState query={query} skeleton={<SkeletonPage />} errorCrumbs={[{ label: "Phân loại (Cổng C)", to: "/review" }, { label: "Chi tiết ảnh" }]}>
      {(image) => <ImageView key={image.id} image={image} tools={tools} />}
    </QueryState>
  );
}

type Group = Risk | "sample";

/** Ảnh trước/sau trong cùng nhóm đang xem ở trang Phân loại (?tab=red|yellow|green|sample, &changed=1). */
function useGroupNav(image: ImageDetail) {
  const [sp] = useSearchParams();
  const navigate = useNavigate();
  const prefetch = usePrefetchImage();
  const raw = sp.get("tab");
  const group: Group = raw === "sample" || RISKS.includes(raw as Risk) ? (raw as Group) : image.risk;
  const changed = sp.get("changed") === "1";
  const seq = useImageSequence(image.batch_id, {
    ...(group === "sample" ? { sample: true } : { risk: group }),
    ...(changed ? { changed: true } : {}),
  }).data;
  const idx = seq ? seq.indexOf(image.id) : -1;
  const prevId = seq && idx > 0 ? seq[idx - 1] : null;
  const nextId = seq && idx >= 0 && idx < seq.length - 1 ? seq[idx + 1] : null;
  const search = `?tab=${group}${changed ? "&changed=1" : ""}`;
  const go = (id: number | null) => id !== null && navigate(`/review/images/${id}${search}`, { replace: true });

  useEffect(() => {
    if (prevId !== null) void prefetch(prevId);
    if (nextId !== null) void prefetch(nextId);
  }, [prevId, nextId]);

  // Phím ← → để chuyển ảnh (bỏ qua khi đang gõ hoặc kéo thanh trượt).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      if (e.altKey || e.ctrlKey || e.metaKey || t?.closest("input, textarea, select, [contenteditable=true]")) return;
      if (e.key === "ArrowLeft" && prevId !== null) go(prevId);
      if (e.key === "ArrowRight" && nextId !== null) go(nextId);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  });

  const label = group === "sample" ? "Mẫu duyệt" : `Ảnh ${RISK_LABEL[group]}`;
  return { group, idx, total: seq?.length ?? 0, prev: prevId !== null ? () => go(prevId) : null, next: nextId !== null ? () => go(nextId) : null, label, search };
}

function NavButton({ dir, onClick, className = "" }: { dir: "prev" | "next"; onClick: (() => void) | null; className?: string }) {
  return (
    <button
      type="button"
      onClick={onClick ?? undefined}
      disabled={!onClick}
      aria-label={dir === "prev" ? "Ảnh trước (←)" : "Ảnh sau (→)"}
      title={dir === "prev" ? "Ảnh trước (←)" : "Ảnh sau (→)"}
      className={`grid size-8 shrink-0 place-items-center rounded-lg text-ink-2 transition hover:bg-surface hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-35 ${className}`}
    >
      <Icon name="chevron" size={16} className={dir === "prev" ? "rotate-90" : "-rotate-90"} />
    </button>
  );
}

/** Object đáng ngờ nhất lên đầu (P(mask sai) cao, rồi SAM thấp). */
const byRisk = (a: ImageObject, b: ImageObject) => (b.p_wrong ?? 1 - b.sam_score) - (a.p_wrong ?? 1 - a.sam_score);

function ImageView({ image, tools }: { image: ImageDetail; tools: ToolsState }) {
  const nav = useGroupNav(image);
  const batch = useBatch(image.batch_id).data;
  const gates = useBatchGates(image.batch_id, batch?.status).data?.gates;
  const redBelow = gates?.C.thresholds.red_below;
  const greenFrom = gates?.C.thresholds.green_from;

  const objects = useMemo(() => [...image.objects].sort(byRisk), [image.objects]);
  const suspectCount = objects.filter((o) => o.flag === "suspect").length;
  const [filter, setFilter] = useState<"all" | "suspect">("all");
  const shown = filter === "suspect" ? objects.filter((o) => o.flag === "suspect") : objects;

  // Vật thể đang chỉ: hover (từ ảnh hoặc từ danh sách) ưu tiên hơn vật thể đã ghim bằng click.
  const [hover, setHover] = useState<{ id: number; from: "image" | "list" } | null>(null);
  const [pinned, setPinned] = useState<number | null>(null);
  const activeId = hover?.id ?? pinned;
  const active = objects.find((o) => o.id === activeId) ?? null;

  const shortName = image.file_name.replace(/\.\w+$/, "");
  const inCvat = batch ? reached(batch.status, "in_cvat") : false;

  // Chỉ trên ảnh (hoặc ghim) → cuộn danh sách tới đúng dòng, chỉ cuộn trong khung danh sách, không kéo cả trang.
  const listRef = useRef<HTMLUListElement>(null);
  const scrollToRow = (id: number) => {
    const box = listRef.current;
    const row = box?.querySelector<HTMLElement>(`[data-object="${id}"]`);
    if (!box || !row) return;
    const top = row.offsetTop;
    if (top < box.scrollTop || top + row.offsetHeight > box.scrollTop + box.clientHeight) {
      box.scrollTo({ top: top - box.clientHeight / 2 + row.offsetHeight / 2, behavior: prefersReducedMotion() ? "auto" : "smooth" });
    }
  };
  const imageHoverId = hover?.from === "image" ? hover.id : null;
  useEffect(() => {
    if (imageHoverId !== null) scrollToRow(imageHoverId);
  }, [imageHoverId]);
  useEffect(() => {
    if (pinned !== null) scrollToRow(pinned);
  }, [pinned]);

  return (
    <Page
      crumbs={[
        { label: batch?.name ?? `Batch ${image.batch_id}`, to: `/batches/${image.batch_id}` },
        { label: "Phân loại (Cổng C)", to: `/review?batch=${image.batch_id}&tab=${nav.group}` },
        { label: shortName },
      ]}
      title={shortName}
      helpAnchor="cong-c"
      subtitle={`${image.width}×${image.height} · điểm QC ${fmtNum(image.qc_score)} · QC ${image.qc_mode === "learned" ? "học (learned)" : "theo luật"}`}
      actions={
        <>
          {nav.idx >= 0 && nav.total > 1 && (
            <div className="flex items-center gap-1 rounded-xl border border-line bg-surface-2/60 p-1" role="group" aria-label="Chuyển ảnh trong nhóm">
              <NavButton dir="prev" onClick={nav.prev} />
              <span className="px-1.5 t-small whitespace-nowrap text-ink-2">
                {nav.label} <span className="t-code tabular-nums text-ink">{nav.idx + 1}/{nav.total}</span>
              </span>
              <NavButton dir="next" onClick={nav.next} />
            </div>
          )}
          <RiskChip risk={image.risk} text={`Luồng ${RISK_LABEL[image.risk]}`} />
          {batch?.baseline && inCvat && <OpenCvatButton imageId={image.id} branch="baseline" label="Mở Baseline" />}
          {inCvat && <OpenCvatButton imageId={image.id} variant="primary" label="Mở trong CVAT" />}
        </>
      }
    >
      {/* Thanh điểm QC có vạch ngưỡng (UX-08) */}
      <Card>
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-1 t-label text-ink">
            Điểm QC ảnh <InfoTip term="qc_score" />
          </span>
          <Meter tone={image.risk} value={image.qc_score} redBelow={redBelow} greenFrom={greenFrom} className="flex-1" />
          <span className="t-code font-medium">{fmtNum(image.qc_score)}</span>
        </div>
        <p className="mt-2 t-small text-ink-2">
          Điểm QC ảnh = 1 − trung bình P(sai) của các object trong ảnh · thấp = nghi sai
          {redBelow !== undefined && greenFrom !== undefined && (
            <> · &lt; {redBelow.toFixed(2)} → Đỏ, ≥ {greenFrom.toFixed(2)} → Xanh</>
          )}
          .
        </p>
      </Card>

      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_360px]">
        <div className="flex min-w-0 flex-col gap-3 lg:sticky lg:top-20">
          <ImageStage
            image={image}
            objects={objects}
            active={active}
            onHover={(id) => setHover(id === null ? null : { id, from: "image" })}
            onPick={(id) => setPinned((p) => (p === id ? null : id))}
            tools={tools}
            onPrev={nav.idx >= 0 ? nav.prev : null}
            onNext={nav.idx >= 0 ? nav.next : null}
          />
        </div>

        <div className="flex min-w-0 flex-col gap-5">
          <section className="glass flex flex-col rounded-2xl p-4">
            <header className="mb-3 flex flex-wrap items-center gap-2">
              <h2 className="flex-1 t-h3">Vật thể</h2>
              <div className="flex gap-0.5 rounded-lg border border-line bg-surface-2 p-0.5" role="group" aria-label="Lọc vật thể">
                {([
                  ["all", `Tất cả ${objects.length}`],
                  ["suspect", `Đáng ngờ ${suspectCount}`],
                ] as const).map(([v, label]) => (
                  <button
                    key={v}
                    type="button"
                    aria-pressed={filter === v}
                    onClick={() => setFilter(v)}
                    className={`rounded-md px-2.5 py-1 t-small transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                      filter === v ? "bg-brand font-semibold" : "text-ink-3 hover:text-ink"
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </header>
            {shown.length === 0 ? (
              <p className="rounded-lg border border-dashed border-line px-3 py-6 text-center t-small text-ink-3">Không có vật thể đáng ngờ.</p>
            ) : (
              <ul ref={listRef} className="relative -mr-2 flex max-h-[min(62dvh,560px)] flex-col gap-1.5 overflow-y-auto overscroll-contain pr-2">
                {shown.map((o) => (
                  <ObjectRow
                    key={o.id}
                    object={o}
                    active={o.id === activeId}
                    pinned={o.id === pinned}
                    onHover={(id) => setHover(id === null ? null : { id, from: "list" })}
                    onPick={() => setPinned((p) => (p === o.id ? null : o.id))}
                  />
                ))}
              </ul>
            )}
            <p className="mt-3 t-small text-ink-3">Sửa mask trong CVAT (tab mới, đúng job + frame của ảnh này). Web không chỉnh mask.</p>
          </section>

          {image.ai_vs_final && (
            <Reveal>
              <AiVsFinalCard risk={image.risk} data={image.ai_vs_final} />
            </Reveal>
          )}
        </div>
      </div>
    </Page>
  );
}

/** Vật thể nhỏ nhất có khung chứa điểm (x, y) – ưu tiên vật nhỏ khi các khung chồng nhau. */
export function objectAt(objects: ImageObject[], x: number, y: number): ImageObject | null {
  let best: ImageObject | null = null;
  for (const o of objects) {
    const [bx, by, bw, bh] = o.bbox;
    if (x >= bx && x <= bx + bw && y >= by && y <= by + bh && (!best || bw * bh < best.bbox[2] * best.bbox[3])) best = o;
  }
  return best;
}

/** Ảnh + lớp tô: ảnh gốc bên dưới, overlay (mask AI) bên trên với độ đậm kéo được; di chuột tìm vật thể, click để ghim. */
function ImageStage({
  image,
  objects,
  active,
  onHover,
  onPick,
  tools: [{ maskOpacity, showBoxes, spotlight }, setTools],
  onPrev,
  onNext,
}: {
  image: ImageDetail;
  objects: ImageObject[];
  active: ImageObject | null;
  onHover: (id: number | null) => void;
  onPick: (id: number) => void;
  tools: ToolsState;
  onPrev: (() => void) | null;
  onNext: (() => void) | null;
}) {
  const setMaskOpacity = (v: number | ((v: number) => number)) =>
    setTools((t) => ({ ...t, maskOpacity: typeof v === "function" ? v(t.maskOpacity) : v }));
  const setShowBoxes = (f: (v: boolean) => boolean) => setTools((t) => ({ ...t, showBoxes: f(t.showBoxes) }));
  const setSpotlight = (f: (v: boolean) => boolean) => setTools((t) => ({ ...t, spotlight: f(t.spotlight) }));
  const overlaySrc = useOverlaySrc(`/images/${image.id}/overlay`);
  const originalSrc = useOverlaySrc(`/images/${image.id}/original`);
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);
  // Chỉ tải ảnh gốc khi người dùng giảm độ đậm lớp tô (tiết kiệm băng thông).
  const [needOriginal, setNeedOriginal] = useState(maskOpacity < 100);
  const [origFailed, setOrigFailed] = useState(false);
  useEffect(() => {
    if (maskOpacity < 100) setNeedOriginal(true);
  }, [maskOpacity]);

  const lastHover = useRef<number | null>(null);
  const toImage = (e: ReactMouseEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    return [((e.clientX - r.left) / r.width) * image.width, ((e.clientY - r.top) / r.height) * image.height] as const;
  };
  const W = image.width;
  const H = image.height;
  const stroke = Math.max(2, Math.round(W / 320));

  return (
    <>
      <div
        className={`relative overflow-hidden rounded-xl bg-toast ${objects.length ? "cursor-crosshair" : ""}`}
        style={{ aspectRatio: `${W} / ${H}` }}
        onMouseMove={(e) => {
          const [x, y] = toImage(e);
          const id = objectAt(objects, x, y)?.id ?? null;
          if (id !== lastHover.current) {
            lastHover.current = id;
            onHover(id);
          }
        }}
        onMouseLeave={() => {
          lastHover.current = null;
          onHover(null);
        }}
        onClick={(e) => {
          const [x, y] = toImage(e);
          const o = objectAt(objects, x, y);
          if (o) onPick(o.id);
        }}
      >
        {!loaded && !failed && <Skeleton className="absolute inset-0 rounded-none" />}
        {failed && <MissingImage />}
        {needOriginal && !origFailed && (
          <img src={originalSrc} alt="" aria-hidden onError={() => setOrigFailed(true)} className="absolute inset-0 size-full object-contain" />
        )}
        <m.img
          src={overlaySrc}
          alt={image.file_name}
          width={W}
          height={H}
          decoding="async"
          onLoad={() => setLoaded(true)}
          onError={() => setFailed(true)}
          initial={{ opacity: 0 }}
          animate={{ opacity: loaded ? (origFailed ? 1 : maskOpacity / 100) : 0 }}
          transition={{ duration: DUR.fast, ease: EASE_OUT }}
          className="relative size-full object-contain"
        />
        <svg className="pointer-events-none absolute inset-0 size-full" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet">
          {spotlight && active && (
            <path
              d={`M0 0H${W}V${H}H0Z M${active.bbox[0]} ${active.bbox[1]}h${active.bbox[2]}v${active.bbox[3]}h${-active.bbox[2]}Z`}
              fillRule="evenodd"
              className="fill-toast/60"
            />
          )}
          {showBoxes &&
            objects.map(({ id, bbox: [x, y, w, h], flag }) => (
              <rect key={id} x={x} y={y} width={w} height={h} fill="none" strokeWidth={1.5} vectorEffect="non-scaling-stroke" strokeDasharray="5 4" className={flag === "suspect" ? "stroke-red" : "stroke-surface/80"} />
            ))}
          {active && (
            <rect
              x={active.bbox[0]}
              y={active.bbox[1]}
              width={active.bbox[2]}
              height={active.bbox[3]}
              fill="none"
              strokeWidth={stroke}
              className={active.flag === "suspect" ? "stroke-red" : "stroke-accent"}
            />
          )}
        </svg>
        {active && (
          <span
            className={`pointer-events-none absolute -translate-y-full whitespace-nowrap rounded-md px-1.5 py-0.5 t-caption font-semibold shadow-md ${
              active.flag === "suspect" ? "bg-red text-on-accent" : "bg-accent text-on-accent"
            }`}
            style={{
              left: `${Math.min((active.bbox[0] / W) * 100, 80)}%`,
              top: `${Math.max((active.bbox[1] / H) * 100, 7)}%`,
            }}
          >
            {active.label} · SAM {fmtNum(active.sam_score)}
          </span>
        )}
        {(onPrev || onNext) && (
          <>
            {(["prev", "next"] as const).map((dir) => {
              const fn = dir === "prev" ? onPrev : onNext;
              if (!fn) return null;
              return (
                <button
                  key={dir}
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    fn();
                  }}
                  onMouseMove={(e) => e.stopPropagation()}
                  aria-label={dir === "prev" ? "Ảnh trước" : "Ảnh sau"}
                  className={`absolute top-1/2 grid size-10 -translate-y-1/2 place-items-center rounded-full bg-toast/70 text-on-brand opacity-70 backdrop-blur-sm transition hover:scale-105 hover:bg-toast/90 hover:opacity-100 focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent motion-reduce:transform-none ${
                    dir === "prev" ? "left-3" : "right-3"
                  }`}
                >
                  <Icon name="chevron" size={18} className={dir === "prev" ? "rotate-90" : "-rotate-90"} />
                </button>
              );
            })}
          </>
        )}
      </div>

      {/* Thanh công cụ lớp tô */}
      <div className="glass flex flex-wrap items-center gap-x-5 gap-y-2.5 rounded-2xl px-4 py-3">
        <label className="flex min-w-[220px] flex-1 items-center gap-3 t-small text-ink-2">
          <span className="shrink-0 font-medium text-ink">Độ đậm lớp tô</span>
          <input
            type="range"
            min={0}
            max={100}
            step={5}
            value={maskOpacity}
            onChange={(e) => setMaskOpacity(Number(e.target.value))}
            aria-label="Độ đậm lớp tô vật thể"
            className="range-brand min-w-0 flex-1"
            style={{ "--fill": `${maskOpacity}%` } as CSSProperties}
          />
          <span className="w-10 shrink-0 text-right t-code tabular-nums">{maskOpacity}%</span>
        </label>
        <div className="flex flex-wrap items-center gap-1.5">
          <ToolToggle on={maskOpacity > 0} onClick={() => setMaskOpacity((v) => (v > 0 ? 0 : 100))} label="Lớp tô" />
          <ToolToggle on={showBoxes} onClick={() => setShowBoxes((v) => !v)} label="Khung" />
          <ToolToggle on={spotlight} onClick={() => setSpotlight((v) => !v)} label="Làm tối nền" />
        </div>
        {origFailed && <p className="w-full t-caption text-yellow-ink">Không tải được ảnh gốc nên chưa làm mờ được lớp tô.</p>}
        <p className="w-full t-caption text-ink-3">Di chuột lên ảnh để tìm vật thể trong danh sách, bấm để ghim. Kéo về 0% để xem ảnh gốc. Phím ← → để chuyển ảnh trong nhóm.</p>
      </div>
    </>
  );
}

function ToolToggle({ on, onClick, label }: { on: boolean; onClick: () => void; label: string }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 t-small transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
        on ? "border-accent/50 bg-accent-soft text-accent-ink" : "border-line text-ink-3 hover:text-ink"
      }`}
    >
      <span className={`size-1.5 rounded-full ${on ? "bg-accent" : "bg-ink-3"}`} />
      {label}
    </button>
  );
}

function AiVsFinalCard({ risk, data }: { risk: Risk; data: ImageAiFinal }) {
  const verdict =
    risk === "red" && data.changed
      ? { cls: "bg-green-soft text-green-ink", text: "Cổng C đoán đúng: ảnh này cần sửa." }
      : risk === "green" && data.changed
        ? { cls: "bg-yellow-soft text-yellow-ink", text: "Cổng C bỏ sót: ảnh Xanh nhưng phải sửa." }
        : risk === "green" && !data.changed
          ? { cls: "bg-green-soft text-green-ink", text: "Cổng C đoán đúng: tự nhận được." }
          : { cls: "bg-sunken text-ink-2", text: data.changed ? "Ảnh đã được chỉnh sửa khi duyệt." : "Giữ nguyên toàn bộ mask AI." };

  return (
    <Card title="AI vs nhãn cuối">
      <div className="grid grid-cols-4 gap-2 text-center">
        {[
          { label: "Giữ", val: data.kept },
          { label: "Sửa", val: data.edited },
          { label: "Xóa", val: data.deleted },
          { label: "Thêm", val: data.added },
        ].map((c) => (
          <div key={c.label} className="rounded-lg border border-line bg-sunken px-2 py-2">
            <p className="t-caption text-ink-3">{c.label}</p>
            <p className="t-h3 text-ink">{c.val}</p>
          </div>
        ))}
      </div>
      <p className={`mt-3 rounded-lg px-3 py-2 t-label ${verdict.cls}`}>{verdict.text}</p>
    </Card>
  );
}

function ObjectRow({
  object: o,
  active,
  pinned,
  onHover,
  onPick,
}: {
  object: ImageObject;
  active: boolean;
  pinned: boolean;
  onHover: (id: number | null) => void;
  onPick: () => void;
}) {
  const suspect = o.flag === "suspect";
  return (
    <li
      data-object={o.id}
      onMouseEnter={() => onHover(o.id)}
      onMouseLeave={() => onHover(null)}
      className={`rounded-lg border transition-colors duration-150 ${
        active ? (suspect ? "border-red bg-red-soft" : "border-accent bg-accent-soft") : suspect ? "border-red/40 bg-sunken" : "border-transparent bg-sunken hover:border-line-strong"
      }`}
    >
      <button
        type="button"
        onClick={onPick}
        onFocus={() => onHover(o.id)}
        onBlur={() => onHover(null)}
        aria-pressed={pinned}
        className="flex w-full items-center gap-2 px-3 py-2 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent rounded-lg"
      >
        <span className={`size-2 shrink-0 rounded-full ${suspect ? "bg-red" : "bg-green"}`} aria-hidden />
        <span className="min-w-0 flex-1 truncate t-label text-ink">{o.label}</span>
        {o.source === "recovered" && <Chip tone="neutral" dot={false}>khôi phục</Chip>}
        <span className="w-14 shrink-0">
          <Meter tone={o.sam_score >= 0.8 ? "green" : o.sam_score >= 0.6 ? "yellow" : "red"} value={o.sam_score} />
        </span>
        <span className="w-9 shrink-0 text-right t-code tabular-nums">{fmtNum(o.sam_score)}</span>
        {pinned && <Icon name="check" size={12} className="shrink-0 text-accent" />}
      </button>
      {active && (
        <div className="flex flex-wrap items-center gap-x-1.5 gap-y-1 px-3 pb-2 pl-7 t-small text-ink-2">
          <span className={suspect ? "font-semibold text-red-ink" : "text-green-ink"}>{suspect ? "Đáng ngờ" : "Ổn"}</span>
          <span>·</span>
          <span className="inline-flex items-center gap-1">
            det <InfoTip term="det" /> {fmtNum(o.score)}
          </span>
          <span>·</span>
          <span className="inline-flex items-center gap-1">
            IoU box–mask <InfoTip term="box_mask_iou" /> {fmtNum(o.box_mask_iou)}
          </span>
          <span>·</span>
          <span className="inline-flex items-center gap-1">
            P(sai) <InfoTip term="p_wrong" /> {fmtNum(o.p_wrong)}
          </span>
        </div>
      )}
    </li>
  );
}
