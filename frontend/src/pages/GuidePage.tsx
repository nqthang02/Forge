// Trang Hướng dẫn (/guide), bản 3 tab (12/12): Bắt đầu (sơ đồ 8 bước + việc tiếp theo + chi tiết từng bước),
// Cổng kiểm tra (A–D), Tra cứu (thuật ngữ + lỗi + hỏi nhanh, một ô tìm kiếm). Nội dung: flow.ts, glossary.ts, guide.ts.
import { Fragment, useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { AnimatePresence } from "motion/react";
import * as m from "motion/react-m";
import { useBatches, useBatchGates, useExperiment, useMe } from "../api/hooks";
import { RISKS, type BatchSummary } from "../api/types";
import { ForgeMascot } from "../components/ForgeMascot";
import { StepArt } from "../components/guide/StepArt";
import { startGuideTour } from "../components/guide/GuideTour";
import { Icon, type IconName } from "../components/Icon";
import { Page } from "../components/Layout";
import { TextLink } from "../components/TextLink";
import { Button, ButtonLink, Card, Chip, Segmented, SkeletonCard, inputClass } from "../components/ui";
import { FLOW, GATES, type FlowStep, type GateId } from "../flow";
import {
  LOOKUP,
  LOOKUP_KIND_LABEL,
  STEP_GUIDE,
  currentFlowIndex,
  fold,
  nextAction,
  searchLookup,
  stepHref,
  type LookupEntry,
  type LookupKind,
  type NextAction,
} from "../guide";
import { REVIEW_SAMPLE_PCT, RISK_LABEL } from "../labels";
import { DUR, EASE_OUT, prefersReducedMotion } from "../lib/motion";

type Tab = "start" | "gates" | "lookup";

const TABS: { value: Tab; label: string; icon: IconName }[] = [
  { value: "start", label: "Bắt đầu", icon: "rocket" },
  { value: "gates", label: "Cổng kiểm tra", icon: "traffic" },
  { value: "lookup", label: "Tra cứu", icon: "search" },
];

const WHERE: Record<FlowStep["where"], { text: string; tone: "accent" | "yellow" | "neutral" }> = {
  web: { text: "Trên web", tone: "accent" },
  cvat: { text: "Trên CVAT", tone: "yellow" },
  kaggle: { text: "Trên Kaggle", tone: "neutral" },
};

/** Link cũ /guide#cong-a, #thuat-ngu-<key>, #loi-… vẫn mở đúng tab. */
function tabFromHash(hash: string): Tab | null {
  if (hash.startsWith("#cong-") || hash === "#bon-cong") return "gates";
  if (hash.startsWith("#thuat-ngu") || hash.startsWith("#loi") || hash.startsWith("#hoi")) return "lookup";
  if (hash === "#so-do-luong" || hash === "#bat-dau-nhanh") return "start";
  return null;
}

function scrollAndFlash(id: string) {
  const el = document.getElementById(id);
  if (!el) return;
  el.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "center" });
  el.classList.remove("anim-flash");
  void el.offsetWidth;
  el.classList.add("anim-flash");
}

export function GuidePage() {
  const { hash } = useLocation();
  const [params, setParams] = useSearchParams();
  const requested = params.get("tab");
  const fromParam: Tab | null = requested === "gates" || requested === "lookup" || requested === "start" ? requested : null;
  const tab: Tab = fromParam ?? tabFromHash(hash) ?? "start";
  const setTab = (t: Tab) => setParams({ tab: t }, { replace: true });

  return (
    <Page
      crumbs={[{ label: "Hướng dẫn" }]}
      title="Hướng dẫn sử dụng"
      subtitle="8 bước từ chuẩn bị model tới học lại, 4 cổng kiểm tra chất lượng. Chọn một bước để xem cách làm."
      actions={
        <Button variant="secondary" icon="play" onClick={startGuideTour}>
          Xem tour
        </Button>
      }
    >
      <div className="sticky top-16 z-20 w-full max-w-md self-start">
        <Segmented value={tab} options={TABS} onChange={setTab} />
      </div>
      <AnimatePresence mode="wait" initial={false}>
        <m.div
          key={tab}
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0 }}
          transition={{ duration: DUR.base, ease: EASE_OUT }}
          className="flex flex-col gap-6"
        >
          {tab === "start" && <StartTab onOpenGates={() => setTab("gates")} />}
          {tab === "gates" && <GatesTab hash={hash} />}
          {tab === "lookup" && <LookupTab hash={hash} />}
        </m.div>
      </AnimatePresence>
    </Page>
  );
}

// ---------- Tab 1: Bắt đầu ----------

function StartTab({ onOpenGates }: { onOpenGates: () => void }) {
  const me = useMe().data;
  const batches = useBatches().data;
  const latest: BatchSummary | undefined = batches?.[0];
  const current = currentFlowIndex(latest);
  const [selected, setSelected] = useState(current);
  useEffect(() => setSelected(current), [current]);
  // Màn < lg: chi tiết nằm dưới danh sách bước nên cuộn tới để thấy ngay.
  const select = (i: number) => {
    setSelected(i);
    if (window.innerWidth < 1024) {
      window.setTimeout(() => document.getElementById("chi-tiet-buoc")?.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" }), 30);
    }
  };

  return (
    <>
      <NextActionCard action={nextAction(me, latest)} />
      <Card title="Quy trình 8 bước" aside={<span className="t-small text-ink-3">Bấm một bước để xem cách làm</span>}>
        <Stepper current={current} selected={selected} onSelect={select} hasBatch={Boolean(latest)} />
        <p className="mt-4 flex items-center gap-2 t-small text-ink-3">
          <Icon name="refresh" size={14} className="shrink-0 text-accent" />
          Nhãn người đã duyệt ở bước 6–7 được dùng để học lại, cho ra model mới ở bước 0.
        </p>
      </Card>
      <StepDetail
        step={FLOW[selected]}
        index={selected}
        latestBatchId={latest?.id}
        onPrev={() => setSelected(Math.max(0, selected - 1))}
        onNext={() => setSelected(Math.min(FLOW.length - 1, selected + 1))}
        onOpenGates={onOpenGates}
      />
    </>
  );
}

const ACTION_TONE: Record<NextAction["tone"], string> = {
  accent: "bg-accent-soft text-accent-ink",
  red: "bg-red-soft text-red-ink",
  yellow: "bg-yellow-soft text-yellow-ink",
  green: "bg-green-soft text-green-ink",
};

function NextActionCard({ action }: { action: NextAction }) {
  return (
    <section className="glass relative flex flex-col gap-4 overflow-hidden rounded-2xl p-5 sm:flex-row sm:items-center">
      <span aria-hidden className="pointer-events-none absolute -right-16 -top-16 size-48 rounded-full bg-brand opacity-20 blur-3xl" />
      {/* Mỗi màn một mascot: ở lg sidebar đã có mascot (HelpCard) nên thẻ này dùng icon. */}
      <span className="max-lg:contents lg:hidden">
        <ForgeMascot size={84} className="shrink-0 max-sm:self-center" />
      </span>
      <span aria-hidden className="relative grid size-14 shrink-0 place-items-center rounded-2xl bg-brand shadow-glow max-lg:hidden">
        <Icon name="rocket" size={26} />
      </span>
      <div className="relative min-w-0 flex-1">
        <span className={`inline-flex rounded-md px-2 py-0.5 t-caption font-semibold ${ACTION_TONE[action.tone]}`}>
          Việc tiếp theo của bạn
        </span>
        <h2 className="mt-1.5 t-title text-ink [overflow-wrap:anywhere]">{action.title}</h2>
        <p className="mt-0.5 t-body text-ink-2">{action.desc}</p>
      </div>
      <ButtonLink to={action.to} variant="primary" icon="arrow-right" className="relative shrink-0 max-sm:w-full">
        {action.cta}
      </ButtonLink>
    </section>
  );
}

function Stepper({
  current,
  selected,
  onSelect,
  hasBatch,
}: {
  current: number;
  selected: number;
  onSelect: (i: number) => void;
  hasBatch: boolean;
}) {
  return (
    <ol className="grid grid-cols-1 gap-1 lg:grid-cols-8 lg:gap-0" aria-label="Các bước quy trình">
      {FLOW.map((s, i) => {
        const done = hasBatch && i < current;
        const now = hasBatch && i === current;
        const isSel = i === selected;
        return (
          <li key={s.key} className="relative">
            {/* đường nối: dọc ở mobile, ngang ở lg */}
            {i < FLOW.length - 1 && (
              <span
                aria-hidden
                className={`absolute left-[27px] top-11 h-[calc(100%-28px)] w-0.5 lg:left-1/2 lg:top-[27px] lg:h-0.5 lg:w-full ${
                  done ? "bg-brand" : "bg-line-strong"
                }`}
              />
            )}
            <button
              type="button"
              onClick={() => onSelect(i)}
              aria-pressed={isSel}
              aria-current={now ? "step" : undefined}
              className={`group relative flex w-full items-center gap-3 rounded-xl p-2 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent lg:flex-col lg:gap-2 lg:text-center ${
                isSel ? "bg-surface-2/80" : "hover:bg-surface-2/50"
              }`}
            >
              <span
                className={`relative z-10 grid size-10 shrink-0 place-items-center rounded-full t-label font-bold transition-transform duration-150 group-hover:scale-105 motion-reduce:transform-none ${
                  done
                    ? "bg-green text-on-accent"
                    : now
                      ? "bg-brand shadow-glow"
                      : !s.inWeb
                        ? "border-2 border-dashed border-brand-2/70 bg-surface text-ink-2"
                        : "border border-line-strong bg-surface text-ink-2"
                } ${isSel && !now ? "ring-2 ring-accent ring-offset-2 ring-offset-surface" : ""}`}
              >
                {done ? <Icon name="check" size={16} /> : i}
                {now && <span aria-hidden className="absolute inset-0 animate-ping rounded-full bg-brand opacity-30 motion-reduce:hidden" />}
              </span>
              <span className="flex min-w-0 flex-1 flex-col lg:items-center">
                <span className={`t-label ${isSel ? "text-ink" : "text-ink-2"}`}>{s.label}</span>
                <span className="t-caption text-ink-3">
                  {s.stage}
                  {s.gates.length > 0 && ` · ◆${s.gates.join(" ◆")}`}
                </span>
                {now && <span className="t-caption font-semibold text-accent-ink lg:mt-0.5">Bạn ở đây</span>}
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

function StepDetail({
  step,
  index,
  latestBatchId,
  onPrev,
  onNext,
  onOpenGates,
}: {
  step: FlowStep;
  index: number;
  latestBatchId: number | undefined;
  onPrev: () => void;
  onNext: () => void;
  onOpenGates: () => void;
}) {
  const g = STEP_GUIDE[step.key];
  const where = WHERE[step.where];
  const rows: { icon: IconName; label: string; text: string }[] = [
    { icon: "play", label: "Làm gì", text: g.doWhat },
    { icon: "check", label: "Xong khi", text: g.doneWhen },
    { icon: "alert", label: "Lưu ý", text: g.note },
  ];
  return (
    <section id="chi-tiet-buoc" className="glass scroll-mt-20 overflow-hidden rounded-2xl" aria-live="polite">
      <AnimatePresence mode="wait" initial={false}>
        <m.div
          key={step.key}
          initial={{ opacity: 0, x: 16 }}
          animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: -16 }}
          transition={{ duration: DUR.slow, ease: EASE_OUT }}
          className="grid grid-cols-1 gap-5 p-5 md:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] md:items-center"
        >
          <div className="rounded-xl border border-line bg-sunken/60 p-3">
            <StepArt step={step.key} />
          </div>
          <div className="flex min-w-0 flex-col gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="t-caption text-ink-3">
                Bước {index} · {step.stage}
              </span>
              <Chip tone={where.tone} dot={false}>
                {where.text}
              </Chip>
              {step.gates.map((gid) => (
                <button
                  key={gid}
                  type="button"
                  onClick={onOpenGates}
                  className="rounded-md border border-accent/30 bg-accent-soft px-2 py-0.5 t-caption text-accent-ink hover:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  ◆ Cổng {gid}
                </button>
              ))}
            </div>
            <h2 className="t-title text-ink">{step.label}</h2>
            <ul className="flex flex-col gap-2">
              {rows.map((r) => (
                <li key={r.label} className="flex gap-2.5">
                  <span className="mt-0.5 grid size-6 shrink-0 place-items-center rounded-md bg-surface-2 text-accent">
                    <Icon name={r.icon} size={13} />
                  </span>
                  <p className="t-body text-ink-2">
                    <span className="font-semibold text-ink">{r.label}: </span>
                    {r.text}
                  </p>
                </li>
              ))}
            </ul>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <ButtonLink to={stepHref(step, latestBatchId)} variant="primary" icon="arrow-right">
                {g.cta}
              </ButtonLink>
              <span className="flex-1" />
              <Button variant="secondary" onClick={onPrev} disabled={index === 0}>
                Trước
              </Button>
              <Button variant="secondary" onClick={onNext} disabled={index === FLOW.length - 1}>
                Sau
              </Button>
            </div>
          </div>
        </m.div>
      </AnimatePresence>
    </section>
  );
}

// ---------- Tab 2: Cổng kiểm tra ----------

const GATE_STEP: Record<GateId, string> = {
  A: "Bước 1 · Kiểm tra ảnh",
  B: "Bước 2 · Chạy AI",
  C: "Bước 2 · Chạy AI",
  D: "Bước 4 · Sửa và duyệt, bước 6 · Đo",
};

const GATE_IDS = Object.keys(GATES) as GateId[];

function GatesTab({ hash }: { hash: string }) {
  useEffect(() => {
    if (!hash.startsWith("#cong-")) return;
    const t = window.setTimeout(() => scrollAndFlash(hash.slice(1)), 60);
    return () => window.clearTimeout(t);
  }, [hash]);

  return (
    <>
      <nav className="flex flex-wrap items-center gap-2 t-small text-ink-2" aria-label="Thứ tự 4 cổng">
        {GATE_IDS.map((gid, i) => (
          <Fragment key={gid}>
            {i > 0 && <Icon name="arrow-right" size={14} className="text-ink-3" />}
            <button
              type="button"
              onClick={() => scrollAndFlash(`cong-${gid.toLowerCase()}`)}
              className="glass inline-flex items-center gap-2 rounded-lg px-2.5 py-1 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              <span className="t-label font-bold text-accent-ink">{gid}</span>
              {GATES[gid].name.split("–")[1]?.trim()}
            </button>
          </Fragment>
        ))}
      </nav>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {GATE_IDS.map((gid) => {
          const g = GATES[gid];
          return (
            <section key={gid} id={`cong-${gid.toLowerCase()}`} className="glass flex scroll-mt-28 flex-col gap-3 rounded-2xl p-5">
              <header className="flex items-start gap-3">
                <span aria-hidden className="mt-0.5 grid size-8 shrink-0 rotate-45 place-items-center rounded-md bg-brand shadow-accent">
                  <span className="-rotate-45 t-label font-bold">{gid}</span>
                </span>
                <div className="min-w-0 flex-1">
                  <h2 className="t-h3 text-ink">{g.name}</h2>
                  <p className="t-caption text-ink-3">{GATE_STEP[gid]}</p>
                </div>
                <Chip tone={g.kind === "auto" ? "accent" : "yellow"}>{g.kind === "auto" ? "Tự động" : "Người duyệt"}</Chip>
              </header>
              <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1.5 t-small">
                <dt className="text-ink-3">Kiểm tra</dt>
                <dd className="text-ink-2">{g.checks}</dd>
                <dt className="text-ink-3">Không đạt</dt>
                <dd className="text-ink-2">{g.onFail}</dd>
                <dt className="text-ink-3">Xem ở</dt>
                <dd className="text-ink-2">{g.pageLabel}</dd>
              </dl>
              {gid === "C" && <RiskScale />}
            </section>
          );
        })}
      </div>
      <RealExampleCard />
    </>
  );
}

/** Thanh điểm QC 0 → 1 chia 3 vùng theo ngưỡng thật (nếu Backend có), kèm tỉ lệ duyệt mẫu. */
function RiskScale() {
  const gold = useExperiment("gold_v0_v1").data;
  const calib = useExperiment("qc_calibration").data;
  const red = gold?.thresholds?.learned_red_below ?? calib?.red_below;
  const green = gold?.thresholds?.learned_green_from ?? calib?.green_from;
  const r = red ?? 0.5;
  const gr = Math.max(green ?? 0.8, r);
  const zones = [
    { key: "red", w: r, cls: "bg-red" },
    { key: "yellow", w: gr - r, cls: "bg-yellow" },
    { key: "green", w: 1 - gr, cls: "bg-green" },
  ];
  return (
    <div className="mt-1 rounded-xl border border-line bg-sunken/60 p-3">
      <div className="mb-1.5 flex justify-between t-caption text-ink-3">
        <span>Điểm QC 0 · dễ sai</span>
        <span>1 · tin cậy</span>
      </div>
      <div className="flex h-3 overflow-hidden rounded-full">
        {zones.map((z) => (
          <span key={z.key} className={z.cls} style={{ width: `${z.w * 100}%` }} />
        ))}
      </div>
      {red !== undefined && green !== undefined && (
        <div className="relative mt-1 h-4 t-caption tabular-nums text-ink-3">
          <span className="absolute -translate-x-1/2" style={{ left: `${r * 100}%` }}>{red.toFixed(2)}</span>
          <span className="absolute -translate-x-1/2" style={{ left: `${gr * 100}%` }}>{green.toFixed(2)}</span>
        </div>
      )}
      <div className="mt-2 grid grid-cols-3 gap-2">
        {RISKS.map((k) => (
          <div key={k} className="flex flex-col items-center gap-1 rounded-lg bg-surface/60 px-2 py-1.5 text-center">
            <Chip tone={k}>{RISK_LABEL[k]}</Chip>
            <span className="t-small text-ink-2">duyệt {REVIEW_SAMPLE_PCT[k]}%</span>
          </div>
        ))}
      </div>
      {red === undefined && <p className="mt-2 t-caption text-ink-3">Vị trí ngưỡng chỉ để minh hoạ, chưa có số liệu hiệu chỉnh.</p>}
    </div>
  );
}

function RealExampleCard() {
  const batches = useBatches().data;
  const measured = useMemo(() => batches?.find((b) => b.status === "measured"), [batches]);
  const gates = useBatchGates(measured?.id, measured?.status);
  if (!measured) return null;
  if (gates.isPending) return <SkeletonCard rows={2} />;
  const g = gates.data?.gates;
  if (!g) return null;
  const bText = g.B.boxes_detected !== null ? `${g.B.boxes_kept}/${g.B.boxes_detected} box` : "chưa có số liệu";
  const errRate = g.D.green_sample_error_rate !== null ? `${(g.D.green_sample_error_rate * 100).toFixed(1)}%` : "—";
  return (
    <Card title={`Ví dụ thật từ batch “${measured.name}”`} hoverable>
      <div className="flex flex-wrap items-center gap-2 t-body">
        <Chip tone="green">A: giữ {g.A.valid}/{g.A.valid + g.A.invalid} ảnh</Chip>
        <Icon name="arrow-right" size={14} className="text-ink-3" />
        <Chip tone="accent">B: giữ {bText}</Chip>
        <Icon name="arrow-right" size={14} className="text-ink-3" />
        <Chip tone="yellow">
          C: {g.C.counts.red} Đỏ / {g.C.counts.yellow} Vàng / {g.C.counts.green} Xanh
        </Chip>
        <Icon name="arrow-right" size={14} className="text-ink-3" />
        <Chip tone={g.D.green_alert ? "red" : "green"}>D: lỗi mẫu Xanh {errRate}</Chip>
      </div>
      <div className="mt-3">
        <TextLink to={`/batches/${measured.id}`} effect="arrow" className="t-label text-accent-ink">
          Mở chi tiết batch này
        </TextLink>
      </div>
    </Card>
  );
}

// ---------- Tab 3: Tra cứu ----------

const KIND_FILTERS: { value: LookupKind | "all"; label: string }[] = [
  { value: "all", label: "Tất cả" },
  { value: "term", label: LOOKUP_KIND_LABEL.term },
  { value: "error", label: LOOKUP_KIND_LABEL.error },
  { value: "faq", label: LOOKUP_KIND_LABEL.faq },
];

const KIND_DOT: Record<LookupKind, string> = { term: "bg-accent", error: "bg-red", faq: "bg-green" };

/** Tô sáng phần khớp (so khớp không dấu; fold giữ nguyên độ dài chuỗi tiếng Việt dựng sẵn). */
function Highlight({ text, q }: { text: string; q: string }): ReactNode {
  const fq = fold(q.trim());
  if (!fq) return text;
  const ft = fold(text);
  const i = ft.length === text.length ? ft.indexOf(fq) : -1;
  if (i < 0) return text;
  return (
    <Fragment>
      {text.slice(0, i)}
      <mark className="rounded-sm bg-yellow-soft px-0.5 text-ink">{text.slice(i, i + fq.length)}</mark>
      {text.slice(i + fq.length)}
    </Fragment>
  );
}

function LookupTab({ hash }: { hash: string }) {
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<LookupKind | "all">("all");
  const [openId, setOpenId] = useState<string | null>(null);

  // Mở từ InfoTip (/guide#thuat-ngu-<key>) hoặc link lỗi: mở thẻ đó, cuộn tới và nháy viền.
  useEffect(() => {
    const id = hash.slice(1);
    if (!LOOKUP.some((e) => e.id === id)) return;
    setQuery("");
    setKind("all");
    setOpenId(id);
    const t = window.setTimeout(() => scrollAndFlash(id), 80);
    return () => window.clearTimeout(t);
  }, [hash]);

  const results = useMemo(() => searchLookup(LOOKUP, query, kind), [query, kind]);
  const counts = useMemo(() => {
    const base = searchLookup(LOOKUP, query, "all");
    return {
      all: base.length,
      term: base.filter((e) => e.kind === "term").length,
      error: base.filter((e) => e.kind === "error").length,
      faq: base.filter((e) => e.kind === "faq").length,
    };
  }, [query]);
  const grouped = useMemo(
    () =>
      (["term", "error", "faq"] as const)
        .map((k) => ({ kind: k, items: results.filter((e) => e.kind === k) }))
        .filter((g) => g.items.length > 0),
    [results],
  );
  // Ít kết quả khi đang tìm: mở sẵn để đọc ngay.
  const autoOpen = query.trim() !== "" && results.length <= 3;

  return (
    <Card>
      <div className="flex flex-col gap-3">
        <label className="relative block">
          <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-3">
            <Icon name="search" size={16} />
          </span>
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Gõ để tìm: mIoU, token, 409, Đỏ…"
            aria-label="Tìm trong Tra cứu"
            className={`${inputClass} py-2.5 pl-9`}
          />
        </label>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Lọc theo loại">
          {KIND_FILTERS.map((f) => {
            const active = kind === f.value;
            return (
              <button
                key={f.value}
                type="button"
                aria-pressed={active}
                onClick={() => setKind(f.value)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 t-small transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                  active ? "border-transparent bg-brand font-semibold" : "border-line text-ink-2 hover:border-line-strong hover:text-ink"
                }`}
              >
                {f.label}
                <span className={`tabular-nums ${active ? "opacity-80" : "text-ink-3"}`}>{counts[f.value]}</span>
              </button>
            );
          })}
        </div>
      </div>

      {results.length === 0 ? (
        <div className="mt-4 rounded-xl border border-dashed border-line px-4 py-8 text-center">
          <p className="t-body text-ink-2">Không tìm thấy “{query.trim()}”.</p>
          <button type="button" onClick={() => setQuery("")} className="mt-2 t-label text-accent-ink hover:underline">
            Xoá từ khoá
          </button>
        </div>
      ) : (
        <div className="mt-4 flex flex-col gap-4">
          {grouped.map((g) => (
            <div key={g.kind}>
              {kind === "all" && <h3 className="mb-1.5 t-caption font-semibold uppercase tracking-wide text-ink-3">{LOOKUP_KIND_LABEL[g.kind]}</h3>}
              <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line">
                {g.items.map((e) => (
                  <LookupItem
                    key={e.id}
                    entry={e}
                    query={query}
                    open={autoOpen || openId === e.id}
                    onToggle={() => setOpenId(openId === e.id ? null : e.id)}
                  />
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

function LookupItem({ entry: e, query, open, onToggle }: { entry: LookupEntry; query: string; open: boolean; onToggle: () => void }) {
  return (
    <li id={e.id} className="scroll-mt-28">
      <button
        type="button"
        aria-expanded={open}
        onClick={onToggle}
        className="flex w-full items-center gap-3 px-3.5 py-2.5 text-left transition-colors hover:bg-surface-2/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent"
      >
        <span className={`size-1.5 shrink-0 rounded-full ${KIND_DOT[e.kind]}`} />
        <span className="min-w-0 flex-1 t-label text-ink">
          <Highlight text={e.title} q={query} />
        </span>
        {e.kind === "term" && <span className="shrink-0 t-caption text-ink-3 max-sm:hidden">{e.group}</span>}
        <Icon name="chevron" size={14} className={`shrink-0 text-ink-3 transition-transform duration-150 ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <div className="anim-fade-up flex flex-col gap-1.5 bg-sunken/50 px-3.5 pb-3 pl-8 pt-1">
          {e.lines.map((l, k) => (
            <p key={k} className="t-small text-ink-2">
              {l.label && <span className="font-semibold text-ink">{l.label}: </span>}
              <Highlight text={l.text} q={query} />
            </p>
          ))}
          {e.link && (
            <Link to={e.link.to} className="mt-0.5 inline-flex w-fit items-center gap-1 t-small font-semibold text-accent-ink hover:underline">
              {e.link.label} <Icon name="arrow-right" size={12} />
            </Link>
          )}
        </div>
      )}
    </li>
  );
}
